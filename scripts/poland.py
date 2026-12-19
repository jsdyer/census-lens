"""Collect annual, whole-municipality population from Statistics Poland's BDL."""
from datetime import date, datetime, timezone
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request

WEB = Path(__file__).resolve().parents[1] / "web"
KEY = "PL_BDL_CLIENT_ID"
BASE = "https://bdl.stat.gov.pl/api/v1/"
VARIABLES = {72305: "total", 454048: "0-14", 72240: "70 and more"}
# BDL User guide, API request limits by window. Public access can return HTTP 200.
ANONYMOUS = {"1s": 5, "15m": 100, "12h": 1000, "7d": 10000}
PAGE = 100


class Failure(Exception):
    """Only internal, fixed reason strings may reach the Actions log."""

    def __init__(self, status, reason):
        self.status, self.reason = status, reason


def check(condition, reason):
    if not condition:
        raise Failure("invalid", reason)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class BDL:
    def __init__(self, key):
        if not key.strip():
            raise Failure("missing", "No client ID configured")
        if not re.fullmatch(r"[!-~]{8,256}", key):
            raise Failure("rejected", "Client ID format")
        self._key = key
        self._open = build_opener(NoRedirect()).open
        self._registered = False

    def get(self, path, **params):
        query = urlencode({"lang": "en", **params}, doseq=True)
        request = Request(BASE + path + "?" + query, headers={
            "Accept": "application/json", "X-ClientId": self._key,
            "User-Agent": "CoolCode Census Lens (https://coolcode.ca/census-lens/)",
            "Cache-Control": "no-cache",
        })
        for attempt in range(2):
            time.sleep(0.22 if attempt == 0 else 3)
            try:
                with self._open(request, timeout=20) as response:
                    check(response.status == 200, "Unexpected response")
                    headers = response.headers
                    limit = ANONYMOUS.get(headers.get("X-Rate-Limit-Limit"))
                    remaining = headers.get("X-Rate-Limit-Remaining", "")
                    if limit and remaining.isdecimal() and int(remaining) > limit:
                        self._registered = True
                    raw = response.read(500001)
                    check(len(raw) <= 500000, "Oversize page")
                    result = json.loads(raw)
                    check(self._key not in json.dumps(result, ensure_ascii=False), "Reflected client ID")
                    return result
            except HTTPError as exc:
                if exc.code == 429:
                    raise Failure("quota", "Provider rate limit") from None
                if exc.code in (401, 403):
                    raise Failure("rejected", "Provider refused access") from None
                if exc.code < 500:
                    raise Failure("invalid", "Unexpected request or redirect") from None
            except (OSError, HTTPException):
                pass
        raise Failure("upstream", "Connection or service error")

    def require_registered(self):
        if not self._registered:
            raise Failure("invalid", "Registered access unconfirmed. Check client ID and BDL quota headers")


def label(name):
    check(isinstance(name, str) and name.strip() and len(name) <= 120
          and name.isprintable(), "Invalid place name")
    return name


def observations(row, years):
    numbers = [None] * len(years)
    for cell in row["values"]:
        year = cell["year"]
        check(year in years, "Unexpected year")
        n = years.index(year)
        value = cell["val"]
        check(numbers[n] is None and cell["attrId"] == 1, "Duplicate or flagged observation")
        check(type(value) is int and 0 <= value <= 50_000_000, "Bad person count")
        numbers[n] = value
    return numbers


def series(api, variable, years):
    def fetch(level, page):
        data = api.get(f"data/by-variable/{variable}", year=years, page=page,
                       **{"unit-level": level, "page-size": PAGE})
        check(data["variableId"] == variable and data["measureUnitId"] == 26
              and data["aggregateId"] == 1, "Unexpected data measure")
        return data

    country = fetch(0, 0)["results"]
    check(len(country) == 1 and country[0]["id"] == "000000000000", "Missing Poland total")
    official = observations(country[0], years)
    check(all(official), "Incomplete national series")
    rows, seen = {}, set()
    total = None
    for page in range(50):
        data = fetch(6, page)
        if total is None:
            total = data["totalRecords"]
        check(total == data["totalRecords"] and 2400 <= total <= 5000, "Unstable page count")
        check(len(data["results"]) == min(PAGE, total - page * PAGE), "Incomplete page")
        for row in data["results"]:
            code = row["id"]
            check(re.fullmatch("[0-9]{12}", code) and code not in seen, "Bad or repeated BDL ID")
            seen.add(code)
            # Only entire gminas. Types 4/5 and 8/9 subdivide other units.
            if code[-1] in "123":
                rows[code] = (label(row["name"]), observations(row, years))
        if len(seen) == total:
            break
    check(len(seen) == total, "Incomplete series")
    for i, national in enumerate(official):
        available = [values[i] for _, values in rows.values() if values[i] is not None]
        check(2400 <= len(available) <= 2600, "Municipality coverage changed")
        check(sum(available) == national, "Municipal sum differs from national count")
    return rows, official


def collect(api):
    subject = api.get("subjects/P2137")
    check(subject["id"] == "P2137", "Unexpected subject")
    published = date.fromisoformat(subject["lastUpdate"][:10])
    years = set()
    for variable, age in VARIABLES.items():
        meta = api.get(f"variables/{variable}")
        check(meta["id"] == variable and meta["subjectId"] == "P2137" and meta["n1"] == age
              and meta["n2"] == "total" and meta["level"] == 6
              and meta["measureUnitId"] == 26, "Variable definition changed")
        available = {y for y in meta["years"] if 2020 <= y < datetime.now(timezone.utc).year}
        check(variable == 72305 or years == available, "Inconsistent series years")
        years = available
    api.require_registered()
    check(6 <= len(years) <= 16 and years == set(range(2020, max(years) + 1)), "Unexpected year range")
    years = sorted(map(str, years))
    units = api.get("units", level=2, **{"page-size": PAGE})["results"]
    provinces = {unit["id"][:4]: label(unit["name"]).lower().capitalize()
                 for unit in units if unit["level"] == 2}
    check(len(provinces) == 16, "Missing voivodeship")
    places, national = {}, []
    for variable in VARIABLES:
        rows, country = series(api, variable, years)
        if places:
            check(places.keys() == rows.keys(), "Different unit lists")
        for code, (name, counts) in rows.items():
            check(code[:4] in provinces, "Unknown voivodeship")
            place = places.setdefault(code, {"id": code, "name": name, "counts": []})
            check(place["name"] == name, "Inconsistent place names")
            place["counts"].append(counts)
        national.append(country)
    for place in places.values():
        for total, young, older in zip(*place["counts"]):
            check((total is None and young is None and older is None)
                  or (None not in (total, young, older) and 0 < total and young + older <= total),
                  "Inconsistent population by age")
    return {"credit": "Statistics Poland, Local Data Bank. Whole municipalities selected and reshaped by CoolCode.",
            "licence": "https://creativecommons.org/licenses/by/4.0/",
            "source": BASE + "subjects/P2137?lang=en", "sourceUpdated": published.isoformat(),
            "variables": list(VARIABLES), "years": years, "provinces": provinces,
            "national": national, "count": len(places), "places": list(places.values())}


def refresh(web, key):
    path = web / "data/poland.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    try:
        data = collect(BDL(key))
        check(set(old.get("years", [])) <= set(data["years"])
              and data["sourceUpdated"] >= old.get("sourceUpdated", ""), "Older source edition")
        status, reason = "ok", "Registered quota verified. All municipal sums match BDL national totals"
    except Failure as failure:
        status, reason = failure.status, failure.reason
    except Exception:
        # Never print a provider body, exception, request URL or headers.
        status, reason = "invalid", "Unexpected BDL response or collector error"
    at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    if status == "ok":
        data["checkedAt"] = at
        path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
    receipt = {"key": KEY, "status": status, "checkedAt": at,
               "lastSuccessAt": at if status == "ok" else old.get("checkedAt")}
    (web / "api-health.json").write_text(json.dumps([receipt], indent=2) + "\n")
    print(f"Statistics Poland BDL {status}. {reason}.")


if __name__ == "__main__":
    refresh(WEB, os.environ.get(KEY, ""))
