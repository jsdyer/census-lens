"""Cross-check Japan's 2025 Census, table 1-1-3, against its bilingual workbook index."""
from datetime import date, datetime, timezone
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

WEB = Path(__file__).resolve().parents[1] / "web"
KEY = "ESTAT_APP_ID"
TABLE = "0004065882"
TABLE_URL = "https://www.e-stat.go.jp/en/stat-search/database?statdisp_id=" + TABLE
API = "https://api.e-stat.go.jp/rest/3.0/app/json/getStatsData"
CREDIT = "This service uses API functions from e-Stat, however its contents are not guaranteed by government."
MEASURES = {
    "Population in 2020 (readjusted)": "population",
    "Population change number for 5 years": "populationChange",
    "Number of households in 2020 (readjusted)": "households",
    "Number of households change number for 5 years": "householdsChange",
}
FIELDS = tuple(MEASURES.values())


class Failure(Exception):
    """Only fixed diagnostics may be printed."""
    def __init__(self, status, reason):
        self.status, self.reason = status, reason


def check(ok, reason):
    if not ok:
        raise Failure("invalid", reason)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def download(key):
    if not key.strip():
        raise Failure("missing", "App ID is missing")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{8,128}", key):
        raise Failure("rejected", "App ID format")
    # e-Stat requires appId as a query parameter. Never log the URL, follow
    # redirects, save the raw response, or forward provider error messages.
    params = urlencode(dict(appId=key, lang="E", statsDataId=TABLE, metaGetFlg="Y",
                            explanationGetFlg="N", annotationGetFlg="N", limit=50000))
    request = Request(API + "?" + params, headers={"Accept": "application/json",
                      "User-Agent": "CoolCode Census Lens (https://coolcode.ca/census-lens/)"})
    opener = build_opener(NoRedirect())
    for wait in (0, 5):
        if wait:
            time.sleep(wait)
        try:
            with opener.open(request, timeout=45) as response:
                check(response.status == 200, "Unexpected response")
                raw = response.read(16_000_001)
                check(len(raw) <= 16_000_000, "Oversize response")
                result = json.loads(raw)["GET_STATS_DATA"]
                status = str(result["RESULT"]["STATUS"])
                if status == "100":
                    raise Failure("rejected", "App ID rejected")
                check(status == "0", "Provider reported a table error")
                return result["STATISTICAL_DATA"]
        except HTTPError as exc:
            if exc.code in (401, 403):
                raise Failure("rejected", "App ID rejected") from None
            if exc.code == 429:
                raise Failure("quota", "Rate limited") from None
            check(exc.code >= 500, "Unexpected HTTP status")
        except (OSError, HTTPException):
            pass
    raise Failure("upstream", "Provider unavailable")


def integer(raw, code, field):
    # The workbook has no numeric 2020 baseline for Futaba. Its changes
    # equal the independently published 2025 counts. Never show a rate.
    if code == "07546" and field in ("population", "households") and raw == "-":
        return None
    check(re.fullmatch(r"-?[0-9]{1,9}", raw), "Non-integer or missing value")
    return int(raw)


def validate(data):
    places, regions, national = data["places"], data["regions"], data["national"]
    check(len(places) == data["count"] == 1741 and len(regions) == 47, "Coverage changed")
    all_rows = [national, *regions, *places]
    check(national["id"] == "00000" and national["name"] == "Japan", "Wrong country")
    for field in ("id", "sequence"):
        check(len({r[field] for r in all_rows}) == len(all_rows), "Duplicate identifier")
    prefectures = {r["id"][:2]: r for r in regions}
    check(set(prefectures) == {f"{i:02d}" for i in range(1, 48)}, "Missing prefecture")
    for row in all_rows:
        check(re.fullmatch("[0-9]{5}", row["id"]), "Area code changed")
        if row["id"] == "07546":
            check(row["population"] is row["households"] is None and
                  (row["populationChange"], row["householdsChange"]) == (211, 160),
                  "Review Futaba counts")
        else:
            check(0 < row["households"] <= row["population"], "Invalid baseline")
        people = (row["population"] or 0) + row["populationChange"]
        households = (row["households"] or 0) + row["householdsChange"]
        check(0 < households <= people, "Invalid 2025 counts")
    for region, members in [(national, regions), *(
            (r, [p for p in places if p["id"][:2] == code]) for code, r in prefectures.items())]:
        for field in FIELDS:
            check(sum(p[field] for p in members if p[field] is not None) == region[field],
                  "Municipal and national totals do not reconcile")
    check([national[f] for f in FIELDS] == [126146099, -3173571, 55830154, 1494465],
          "National totals changed, review workbook")


def collect(raw, old):
    table = raw["TABLE_INF"]
    check(table["@id"] == TABLE, "Wrong census table")
    edition = date.fromisoformat(table.get("UPDATED_DATE", table.get("OPEN_DATE", ""))[:10])
    check(edition.isoformat() >= old["sourceUpdated"], "Older edition")
    info = raw["RESULT_INF"]
    values = raw["DATA_INF"]["VALUE"]
    check(not info.get("NEXT_KEY") and int(info["TOTAL_NUMBER"]) == len(values),
          "Incomplete response")
    axes = {a["@id"]: a["CLASS"] for a in raw["CLASS_INF"]["CLASS_OBJ"]}
    tabs = {c["@code"]: MEASURES[c["@name"]] for c in axes["tab"] if c["@name"] in MEASURES}
    check(set(tabs.values()) == set(FIELDS) and len(tabs) == 4, "Measure definitions changed")
    # The table also lists pre-merger areas and wards within designated cities.
    # Resolve the workbook sequence AND the English label, never the name alone.
    areas = axes.get("area")
    check(areas and len(areas) == 4082, "Area classification changed")
    current = [old["national"], *old["regions"], *old["places"]]
    by_code = {}
    for row in current:
        region = areas[int(row["sequence"]) - 1]
        check(region["@name"] == row["name"], "Area labels or ordering changed")
        by_code[region["@code"]] = row["id"]
    check(len(by_code) == len(current), "Repeated area code")
    counts = {r["id"]: {} for r in current}
    for cell in values:
        place, field = by_code.get(cell["@area"]), tabs.get(cell["@tab"])
        if place and field:
            check(field not in counts[place], "Duplicate observation")
            counts[place][field] = integer(cell["$"], place, field)
    for row in current:
        check(counts[row["id"]].keys() == set(FIELDS), "Incomplete municipal data")
        row.update(counts[row["id"]])
    validate(old)
    return {**old, "sourceUpdated": edition.isoformat(), "verifiedBy": "api"}


def refresh(web, key):
    path = web / "data/japan.json"
    data = json.loads(path.read_text())
    health = web / "api-health.json"
    rows = [r for r in json.loads(health.read_text()) if r["key"] != KEY]
    last = data["checkedAt"] if data["verifiedBy"] == "api" else None
    try:
        data = collect(download(key), data)
        check(key not in json.dumps(data), "Reflected credential")
        status, reason = "ok", "Municipal, prefectural and national counts reconcile"
    except Failure as failure:
        status, reason = failure.status, failure.reason
    except Exception:
        status, reason = "invalid", "Unexpected provider response or collector error"
    at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    if status == "ok":
        data["checkedAt"] = last = at
        path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
    rows.append({"key": KEY, "status": status, "checkedAt": at, "lastSuccessAt": last})
    health.write_text(json.dumps(rows, indent=2) + "\n")
    print(f"Japan e-Stat {status}. {reason}.")


if __name__ == "__main__":
    refresh(WEB, os.environ.get(KEY, ""))
