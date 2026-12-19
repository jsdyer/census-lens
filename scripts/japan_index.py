"""Bootstrap the bilingual city index from the public table 1-1 workbook and English labels."""
from datetime import datetime, timezone
from html import unescape
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from japan import CREDIT, FIELDS, TABLE_URL, check, integer, validate


def index(workbook, catalogue):
    labels = re.findall(r'<div style="flex-basis: 100%;">([^<]*)</div>', catalogue.read_text())[9:]
    check(len(labels) == 4082 and labels[0] == "Japan", "Review English area list")
    with ZipFile(workbook) as z:
        strings = ["".join(s.itertext()) for s in ET.fromstring(z.read("xl/sharedStrings.xml"))]
        rows = ET.fromstring(z.read("xl/worksheets/sheet1.xml")).find("{*}sheetData")[15:]
    data = {"source": TABLE_URL, "workbook": "https://www.e-stat.go.jp/en/stat-search/files?stat_infid=000040506651",
            "credit": "Statistics Bureau of Japan, 2025 Population Census. Edited by CoolCode. " + CREDIT,
            "published": "2026-09-29", "sourceUpdated": "2026-09-29", "verifiedBy": "workbook",
            "checkedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "regions": [], "places": []}
    for i, (row, name) in enumerate(zip(rows, labels, strict=True), 1):
        cols = {}
        for cell in row:
            v = cell.findtext("{*}v")
            cols[cell.get("r")[0]] = strings[int(v)] if cell.get("t") == "s" else v
        kind, code = cols["A"], cols["F"]
        # Former municipalities, Tokyo's ward aggregate, and subdivisions of
        # designated cities overlap other areas. Keep Tokyo's 23 special wards.
        if kind == "9" or code == "13100" or (kind == "0" and not code.startswith("13")):
            continue
        seq, local = cols["G"].split("_", 1)
        check(int(seq) == i and "2000)" not in name, "Workbook index changed")
        result = dict(id=code, sequence=seq, name=unescape(name), ja=local.strip())
        for field, col in zip(FIELDS, "KLTU"):
            result[field] = integer(cols[col], code, field)
        for field, col in [("population", "H"), ("households", "Q")]:
            check((result[field] or 0) + result[field + "Change"] == int(cols[col]),
                  "Independent 2025 count disagrees")
        if code == "00000":
            data["national"] = result
        else:
            data["regions" if kind == "a" else "places"].append(result)
    data["count"] = len(data["places"])
    validate(data)
    return data


if __name__ == "__main__":
    print(json.dumps(index(Path(sys.argv[1]), Path(sys.argv[2])), ensure_ascii=False, separators=(",", ":")))
