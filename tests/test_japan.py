from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from scripts import japan as jp
from scripts import poland as pl


def sample():
    edition = json.loads((jp.WEB / "data/japan.json").read_text())
    entries = [edition["national"], *edition["regions"], *edition["places"]]
    areas = [{"@code": str(i), "@name": "Former municipality"} for i in range(4082)]
    values = []
    for row in entries:
        code = str(int(row["sequence"]) - 1)
        areas[int(code)]["@name"] = row["name"]
        for i, field in enumerate(jp.FIELDS):
            value = row[field]
            values.append({"@area": code, "@tab": str(i), "$": "-" if value is None else str(value)})
    return edition, dict(TABLE_INF={"@id": jp.TABLE, "UPDATED_DATE": edition["sourceUpdated"]},
                         CLASS_INF={"CLASS_OBJ": [
                             {"@id": "tab", "CLASS": [{"@code": str(i), "@name": name}
                                                      for i, name in enumerate(jp.MEASURES)]},
                             {"@id": "area", "CLASS": areas}]},
                         DATA_INF={"VALUE": values}, RESULT_INF={"TOTAL_NUMBER": len(values)})


class TestJapan(unittest.TestCase):
    def test_reconciliation_and_order_independence(self):
        data, raw = sample()
        raw["DATA_INF"]["VALUE"].reverse()
        actual = jp.collect(raw, deepcopy(data))
        self.assertEqual(actual["places"], data["places"])
        self.assertEqual(actual["verifiedBy"], "api")
        indexed = {row["id"]: row for row in actual["places"]}
        self.assertEqual(indexed["40130"]["name"], "Fukuoka-shi")
        self.assertEqual(indexed["40130"]["populationChange"], 50401)
        self.assertEqual(indexed["40100"]["householdsChange"], 2524)
        self.assertIsNone(indexed["07546"]["population"])
        self.assertEqual(sum(code.startswith("131") for code in indexed), 23)
        self.assertNotIn("13100", indexed)
        self.assertNotIn("40101", indexed)

    def test_published_health(self):
        data = json.loads((jp.WEB / "data/japan.json").read_text())
        jp.validate(data)
        health = json.loads((jp.WEB / "api-health.json").read_text())
        self.assertEqual(len(health), len({r["key"] for r in health}))
        matches = [r for r in health if r["key"] == jp.KEY]
        if data["verifiedBy"] == "api":
            self.assertEqual(matches[0]["lastSuccessAt"], data["checkedAt"])
        if matches:
            receipt = matches[0]
            self.assertEqual(set(receipt), {"key", "status", "checkedAt", "lastSuccessAt"})
            if receipt["status"] == "ok":
                self.assertEqual(data["verifiedBy"], "api")
                self.assertEqual(receipt["checkedAt"], data["checkedAt"])

    def test_bad_editions_are_rejected(self):
        for damage in ("truncated", "totals", "duplicate", "wrong area", "wrong tab", "wrong table", "old"):
            with self.subTest(damage), self.assertRaises(jp.Failure):
                data, raw = sample()
                values = raw["DATA_INF"]["VALUE"]
                if damage == "totals":
                    values[-1]["$"] = "200"
                elif damage == "truncated":
                    raw["RESULT_INF"]["NEXT_KEY"] = 1
                elif damage == "duplicate":
                    values[-1] = values[-2]
                elif damage == "wrong area":
                    raw["CLASS_INF"]["CLASS_OBJ"][1]["CLASS"][0]["@name"] = "Other"
                elif damage == "wrong tab":
                    raw["CLASS_INF"]["CLASS_OBJ"][0]["CLASS"][0]["@name"] = "Other"
                elif damage == "wrong table":
                    raw["TABLE_INF"]["@id"] = "0004065883"
                else:
                    raw["TABLE_INF"]["UPDATED_DATE"] = "2020-01-01"
                jp.collect(raw, data)

    @patch("scripts.japan.time.sleep")
    @patch("scripts.japan.build_opener")
    def test_no_leaks_no_bad_overwrites_and_independent_health(self, opener, _):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as output:
            root = Path(tmp)
            (root / "data").mkdir()
            path = root / "data/japan.json"
            old = '{"checkedAt":"2026-09-30T05:00:00Z","verifiedBy":"api"}'
            path.write_text(old)
            health = root / "api-health.json"
            pl.refresh(root, "")
            poland, = json.loads(health.read_text())
            dummy = "test-app-id"
            for code, expected in [(None, "missing"), (301, "invalid"), (401, "rejected"), (403, "rejected"),
                                   (429, "quota"), (503, "upstream"), (200, "rejected")]:
                method = opener.return_value.open
                method.side_effect = None
                if code == 200:
                    method.return_value = io.BytesIO(json.dumps({"GET_STATS_DATA": {
                        "RESULT": {"STATUS": 100, "ERROR_MSG": dummy}}}).encode())
                    method.return_value.status = 200
                else:
                    method.side_effect = HTTPError(dummy, code, dummy, {}, None)
                jp.refresh(root, dummy if code else "")
                pl.refresh(root, "")
                prior, receipt = json.loads(health.read_text())
                self.assertEqual(prior, poland)
                self.assertEqual(receipt["status"], expected)
                self.assertEqual(receipt["lastSuccessAt"], json.loads(old)["checkedAt"])
                self.assertNotIn(dummy, output.getvalue() + health.read_text())
                self.assertEqual(path.read_text(), old)
