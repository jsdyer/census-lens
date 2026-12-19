"""Collect annual, whole-municipality population from Statistics Poland's BDL."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import time
from threading import Lock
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
        self._lock = Lock()
        self._remaining = 180
        self._deadline = time.monotonic() + 620
        self._next = 0

    def throttle(self):
        # Bound the entire run, including retries. Keep below five requests/sec
        # even when the three page readers all finish at once.
        with self._lock:
            if self._remaining <= 0 or time.monotonic() > self._deadline:
                raise Failure("upstream", "Collection time or request budget reached")
            self._remaining -= 1
            time.sleep(max(0, self._next - time.monotonic()))
            self._next = time.monotonic() + 0.25

    def get(self, path, **params):
        query = urlencode({"lang": "en", **params}, doseq=True)
        request = Request(BASE + path + "?" + query, headers={
            "Accept": "application/json", "X-ClientId": self._key,
            "User-Agent": "CoolCode Census Lens (https://coolcode.ca/census-lens/)",
            "Cache-Control": "no-cache",
        })
        for delay in (0, 3, 9, 18):
            if delay:
                time.sleep(delay)
            self.throttle()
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
                reason = f"HTTP {exc.code}"
            except TimeoutError:
                reason = "Timed out"
            except (OSError, HTTPException):
                reason = "Connection failed"
            # Log the fixed route and page number only. Never log raw exceptions.
            print(f"{reason} on {path}, level {params.get('unit-level', '-')}, "
                  f"page {params.get('page', '-')}", flush=True)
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


def verify_rows(rows, official, years):
    for code, (name, values) in rows.items():
        check(re.fullmatch("[0-9]{11}[123]", code) and label(name), "Invalid municipality")
        check(len(values) == len(years) and all(
            n is None or type(n) is int and 0 <= n <= 50_000_000 for n in values
        ), "Invalid counts")
    for i, national in enumerate(official):
        available = [values[i] for _, values in rows.values() if values[i] is not None]
        check(2400 <= len(available) <= 2600, "Municipality coverage changed")
        check(sum(available) == national, "Municipal sum differs from national count")


def series(api, variable, years, saved=None):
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
    first = fetch(6, 0)
    total = first["totalRecords"]
    check(2400 <= total <= 5000, "Unexpected page count")
    pages = (total + PAGE - 1) // PAGE

    # Even an unchanged edition needs a fresh national check and live municipal
    # observations. Discard the cache if the source no longer agrees with it.
    if saved and saved["national"] == official:
        cached = saved["rows"]
        sample = {r["id"]: [r["name"], observations(r, years)]
                  for r in first["results"] if r["id"][-1] in "123"}
        if len(sample) >= 20 and all(cached.get(k) == v for k, v in sample.items()):
            verify_rows(cached, official, years)
            return cached, official

    def ordered_pages():
        yield first
        with ThreadPoolExecutor(max_workers=3) as pool:
            for start in range(1, pages, 6):
                batch = range(start, min(start + 6, pages))
                yield from pool.map(lambda page: fetch(6, page), batch)

    for page, data in enumerate(ordered_pages()):
        check(total == data["totalRecords"], "Unstable page count")
        check(len(data["results"]) == min(PAGE, total - page * PAGE), "Incomplete page")
        for row in data["results"]:
            code = row["id"]
            check(re.fullmatch("[0-9]{12}", code) and code not in seen, "Bad or repeated BDL ID")
            seen.add(code)
            # Only entire gminas. Types 4/5 and 8/9 subdivide other units.
            if code[-1] in "123":
                rows[code] = (label(row["name"]), observations(row, years))
    check(len(seen) == total, "Incomplete series")
    verify_rows(rows, official, years)
    return rows, official


def candidates(web, old, updated, years):
    """Only reuse the same BDL edition. Refresh the oldest full series weekly."""
    today = datetime.now(timezone.utc).date()
    saved = {}
    if old.get("sourceUpdated") == updated and old.get("years") == years:
        for i, variable in enumerate(old["variables"]):
            saved[variable] = {
                "retrieved": old["retrieved"][i], "national": old["national"][i],
                "rows": {row["id"]: [row["name"], row["counts"][i]] for row in old["places"]},
            }
        if saved:
            del saved[min(saved, key=lambda v: saved[v]["retrieved"])]
    result = {key: item for key, item in saved.items()
              if today - timedelta(days=23) <= date.fromisoformat(item["retrieved"]) <= today}
    # A failed prior run can supply fully reconciled series. No raw responses,
    # headers or incomplete pages are ever saved.
    for variable in VARIABLES:
        file = web.parent / ".bdl-retry" / f"{variable}.json"
        if file.is_file() and file.stat().st_size < 1_000_000:
            record = json.loads(file.read_text())
            if (record["variable"] == variable and record["sourceUpdated"] == updated
                    and record["years"] == years
                    and today - timedelta(days=2) <= date.fromisoformat(record["retrieved"]) <= today):
                result[variable] = record
    return result


def collect(api, web, old):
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
    print("BDL metadata and registered quota verified.", flush=True)
    check(6 <= len(years) <= 16 and years == set(range(2020, max(years) + 1)), "Unexpected year range")
    years = sorted(map(str, years))
    units = api.get("units", level=2, **{"page-size": PAGE})["results"]
    provinces = {unit["id"][:4]: label(unit["name"]).lower().capitalize()
                 for unit in units if unit["level"] == 2}
    check(len(provinces) == 16, "Missing voivodeship")
    places, national, retrieved = {}, [], []
    saved = candidates(web, old, published.isoformat(), years)
    for variable in VARIABLES:
        print(f"Checking BDL variable {variable}", flush=True)
        prior = saved.get(variable)
        rows, country = series(api, variable, years, prior)
        if prior and prior["rows"] is rows:
            retrieved.append(prior["retrieved"])
        else:
            retrieved.append(datetime.now(timezone.utc).date().isoformat())
            stage = web.parent / ".bdl-retry" / f"{variable}.json"
            stage.parent.mkdir(exist_ok=True)
            stage.write_text(json.dumps({
                "rows": rows, "national": country, "variable": variable,
                "years": years, "sourceUpdated": published.isoformat(), "retrieved": retrieved[-1]
            }))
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
            "variables": list(VARIABLES), "retrieved": retrieved, "years": years, "provinces": provinces,
            "national": national, "count": len(places), "places": list(places.values())}


def refresh(web, key):
    path = web / "data/poland.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    try:
        data = collect(BDL(key), web, old)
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
    health = web / "api-health.json"
    other = [r for r in json.loads(health.read_text()) if r["key"] != KEY] if health.exists() else []
    health.write_text(json.dumps([receipt, *other], indent=2) + "\n")
    print(f"Statistics Poland BDL {status}. {reason}.")


if __name__ == "__main__":
    refresh(WEB, os.environ.get(KEY, ""))
