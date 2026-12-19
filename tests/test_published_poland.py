"""Check the files that will actually be served, independent of network access."""
import json
from pathlib import Path
import unittest

WEB = Path(__file__).resolve().parents[1] / "web"


class TestPolishEdition(unittest.TestCase):
    def test_public_receipt_matches_snapshot(self):
        data = json.loads((WEB / "data/poland.json").read_text())
        rows = json.loads((WEB / "api-health.json").read_text())
        rows = [r for r in rows if r["key"] == "PL_BDL_CLIENT_ID"]
        self.assertEqual(len(rows), 1)
        receipt = rows[0]
        self.assertEqual(set(receipt), {"key", "status", "checkedAt", "lastSuccessAt"})
        self.assertEqual(receipt["key"], "PL_BDL_CLIENT_ID")
        self.assertEqual(receipt["lastSuccessAt"], data["checkedAt"])
        if receipt["status"] == "ok":
            self.assertEqual(receipt["checkedAt"], data["checkedAt"])
        self.assertEqual(data["variables"], [72305, 454048, 72240])
        self.assertEqual(data["count"], len(data["places"]))
        ids = {row["id"] for row in data["places"]}
        self.assertEqual(len(ids), data["count"])
        self.assertTrue({"011212001011", "011212001022"}.issubset(ids))
        self.assertTrue(all(len(code) == 12 and code[-1] in "123" for code in ids))
        self.assertTrue(all(code[:4] in data["provinces"] for code in ids))

    def test_national_counts_match_municipal_data_on_disk(self):
        data = json.loads((WEB / "data/poland.json").read_text())
        for index, year in enumerate(data["years"]):
            current = [row["counts"] for row in data["places"] if row["counts"][0][index] is not None]
            self.assertGreaterEqual(len(current), 2400)
            for metric in range(3):
                with self.subTest(year=year, variable=data["variables"][metric]):
                    self.assertEqual(sum(item[metric][index] for item in current),
                                     data["national"][metric][index])
