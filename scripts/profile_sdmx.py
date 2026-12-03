"""Verify the saved bulk edition against Statistics Canada's 2021 Census Profile SDMX data."""
import csv
from datetime import datetime, timezone
from decimal import Decimal
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

from public_download import download_bytes

BASE = "https://api.statcan.gc.ca/census-recensement/profile/sdmx/rest/"
GUIDE = "https://www12.statcan.gc.ca/wds-sdw/2021profile-profil2021-eng.cfm"
ROOT = Path(__file__).resolve().parents[1]
# Bulk and SDMX identifiers are independent. Check the v1.3 characteristic
# codelist for these exact members before comparing the recorded cells.
CHARACTERISTICS = {
    "1": ("1", "Population, 2021"),
    "2": ("2", "Population, 2016"),
    "3": ("3", "Population percentage change, 2016 to 2021"),
    "4": ("4", "Total private dwellings"),
    "5": ("5", "Private dwellings occupied by usual residents"),
    "6": ("6", "Population density per square kilometre"),
    "7": ("7", "Land area in square kilometres"),
    "40": ("40", "Median age of the population"),
    "57": ("56", "Average household size"),
    "243": ("229", "Median total income of household in 2020 ($)"),
    "244": ("230", "Median after-tax income of household in 2020 ($)"),
    "1416": ("1402", "Renter"),
    "1494": ("1480", "Median monthly shelter costs for rented dwellings ($)"),
    "386": ("372", "English and French"),
    "1529": ("1515", "Immigrants"),
    "2008": ("2008", "Bachelor’s degree or higher"),
}
LEVELS = {"1": "Country", "2": "Province", "3": "Territory", "4": "Census subdivision",
          "6": "Census metropolitan area", "7": "Census agglomeration",
          "8": "Census metropolitan area part", "9": "Census agglomeration part"}
FLOW_LEVELS = {"PR": {"1", "2", "3"}, "CSD": {"4"}, "CMACA": {"6", "7", "8", "9"}}
FLAGS = {"": "", "1": "..", "2": "...", "3": "E", "4": "F", "5": "r", "6": "x", "7": "rE"}
LANG = "{http://www.w3.org/XML/1998/namespace}lang"


def get(route):
    return download_bytes(BASE + route, limit=12_000_000, timeout=120,
                          user_agent="CoolCode Census Lens (+https://coolcode.ca/census-lens/)")


def english(node, tag):
    return next(child.text for child in node.findall("{*}" + tag) if child.get(LANG) == "en")


def code_entries(document, name):
    lists = ET.fromstring(document).findall(f".//{{*}}Codelist[@id='{name}']")
    if len(lists) != 1:
        raise ValueError(f"Missing or ambiguous SDMX codelist {name}")
    entries = {}
    for node in lists[0].findall("{*}Code"):
        key = node.attrib["id"]
        if key in entries:
            raise ValueError(f"Duplicate {name} member {key}")
        entries[key] = node
    return entries


def validate_names(flow, document, places):
    entries = code_entries(document, "CL_GEO_" + flow)
    if places.keys() != entries.keys():
        raise ValueError(f"SDMX {flow} geography membership differs from the bulk edition")
    for gid, node in entries.items():
        # SDMX writes English geographic names without the bulk file's type abbreviations.
        name = english(node, "Description" if flow == "CSD" else "Name")
        if name.startswith('"') and name.endswith('"'):
            name = next(csv.reader([name]))[0]
        if flow == "CSD":
            name = name.partition(" [")[0]
        expected = places[gid][0]
        if flow == "CSD":
            expected = re.sub(r" \([^()]+\)$", "", expected)
        if name.replace("’", "'") != expected.replace("’", "'"):
            raise ValueError(f"SDMX {flow} geography name differs for {gid}")


def verify_rows(raw, flow, places, flags, columns, statistic):
    seen = set()
    symbol_differences = 0
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        gid, characteristic = row["REF_AREA"], row["CHARACTERISTIC"]
        cell = (gid, characteristic)
        if (row["DATAFLOW"] != f"STC_CP:DF_{flow}(1.3)" or row["TIME_PERIOD"] != "2021"
                or row["FREQ"] != "A5" or row["GENDER"] != "1" or row["STATISTIC"] != statistic
                or gid not in places or characteristic not in columns or cell in seen):
            raise ValueError(f"Unexpected or duplicate SDMX cell {cell} in {flow}")
        seen.add(cell)
        place = places[gid]
        if (row["GEO_LEVEL"] not in FLOW_LEVELS[flow] or LEVELS[row["GEO_LEVEL"]] != place[1]
                or row["TNR_SF"] != place[3] or row["TNR_LF"] != place[4]
                or row["DATA_QUALITY_FLAG"] != place[5] or row["GEO_DESC"] != gid
                or (flow == "CSD" and row["PROV_TERR"] != gid[9:11])):
            raise ValueError(f"SDMX geography or response metadata differs for {gid}")
        idx, bulk_id = columns[characteristic]
        provided = Decimal(row["OBS_VALUE"]) if row["OBS_VALUE"] else None
        stored = place[-1][idx]
        if provided != (Decimal(str(stored)) if stored is not None else None):
            raise ValueError(f"SDMX observation differs from bulk {gid} / {bulk_id}")
        symbol = FLAGS[row["FLAG"]]
        bulk_symbol = flags.get(gid, {}).get(bulk_id, "")
        if symbol != bulk_symbol:
            # Both sources publish a blank here. Keep and disclose the different
            # publisher annotations; never apply this exception to a number or to x.
            if bulk_id != "1529" or provided is not None or (symbol, bulk_symbol) != ("E", "..."):
                raise ValueError(f"SDMX observation flag differs for {gid} / {bulk_id}")
            symbol_differences += 1
    if len(seen) != len(places) * len(columns):
        raise ValueError(f"Incomplete SDMX coverage for {flow}, characteristics {','.join(columns)}")
    return len(seen), symbol_differences


def verify(data, fetch=get):
    places, metrics = data["places"], data["metrics"]
    if {m[0] for m in metrics} != CHARACTERISTICS.keys() or len(metrics) != len(CHARACTERISTICS):
        raise ValueError("Review the SDMX mapping after bulk indicator changes")
    names = code_entries(fetch("codelist/STC_CP/CL_CHARACTERISTIC/1.3"), "CL_CHARACTERISTIC")
    groups = {"1": {}, "4": {}}
    for idx, metric in enumerate(metrics):
        bulk_id = metric[0]
        sdmx_id, label = CHARACTERISTICS[bulk_id]
        if english(names[sdmx_id], "Name") != label:
            raise ValueError(f"SDMX definition differs for {label}")
        statistic = {"count": "1", "rate": "4"}[metric[3]]
        groups[statistic][sdmx_id] = (idx, bulk_id)
    observations = symbol_differences = 0
    for flow, levels in FLOW_LEVELS.items():
        labels = {LEVELS[level] for level in levels}
        geography = {key: p for key, p in places.items() if p[1] in labels}
        validate_names(flow, fetch(f"codelist/STC_CP/CL_GEO_{flow}/latest"), geography)
        for statistic, all_columns in groups.items():
            # Six characteristics per request keeps the largest response below 4 MB.
            ids = list(all_columns)
            for start in range(0, len(ids), 6):
                columns = {key: all_columns[key] for key in ids[start:start + 6]}
                route = f"data/STC_CP,DF_{flow},1.3/A5..1.{'+'.join(columns)}.{statistic}?format=csv"
                count, diff = verify_rows(fetch(route), flow, geography, data["flags"], columns, statistic)
                observations += count
                symbol_differences += diff
    if observations != len(places) * len(metrics):
        raise ValueError("A geography or indicator was not verified")
    return {"method": "statcan-sdmx", "source": GUIDE, "geographies": len(places),
            "indicators": len(metrics), "observations": observations,
            "blank_immigrant_flag_differences": symbol_differences}


def main():
    directory = ROOT / "web/data"
    archive = (directory / "edition.json.gz").read_bytes()
    data = json.loads(gzip.decompress(archive))
    receipt = verify(data)
    receipt["bulk_snapshot_sha256"] = hashlib.sha256(archive).hexdigest()
    status_file = directory / "status.json"
    status = json.loads(status_file.read_bytes())
    if status["count"] != receipt["geographies"]:
        raise ValueError("Retained bulk status and edition counts differ")
    status["checked_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    status["verification"] = receipt
    with TemporaryDirectory(dir=directory) as work:
        tmp = Path(work) / status_file.name
        tmp.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(status_file)
    print(json.dumps(status, ensure_ascii=False))


if __name__ == "__main__":
    main()
