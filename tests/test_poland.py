from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from scripts import poland as p


class TestBDL(unittest.TestCase):
    @patch("scripts.poland.time.sleep")
    def test_registered_header_is_required_even_for_valid_json(self, _sleep):
        api = p.BDL("test-client")
        response = io.BytesIO(b"{}")
        response.status = 200
        response.headers = {"X-Rate-Limit-Limit": "7d", "X-Rate-Limit-Remaining": "9999"}
        api._open = Mock(return_value=response)
        api.get("subjects/P2137")
        req = api._open.call_args.args[0]
        self.assertEqual(req.get_header("X-clientid"), "test-client")
        self.assertNotIn("test-client", req.full_url)
        with self.assertRaises(p.Failure):
            api.require_registered()
        response = io.BytesIO(b"{}")
        response.status = 200
        response.headers = {"X-Rate-Limit-Limit": "7d", "X-Rate-Limit-Remaining": "49999"}
        api._open.return_value = response
        api.get("subjects/P2137")
        api.require_registered()

    @patch("scripts.poland.time.sleep")
    def test_failures_are_public_without_sensitive_values_or_replacing_data(self, _sleep):
        with tempfile.TemporaryDirectory() as root:
            web = Path(root)
            (web / "data").mkdir()
            path = web / "data/poland.json"
            old = '{"checkedAt":"2026-01-01T12:00:00Z"}'
            path.write_text(old)
            for code, status in [(None, "missing"), (302, "invalid"), (401, "rejected"),
                                 (403, "rejected"), (429, "quota"), (502, "upstream")]:
                out = io.StringIO()
                with patch("scripts.poland.build_opener") as opener, redirect_stdout(out):
                    opener.return_value.open.side_effect = HTTPError(
                        "secret-example", code, "secret-example", {}, None)
                    p.refresh(web, "secret-example" if code else "")
                receipt = (web / "api-health.json").read_text()
                self.assertNotIn("secret-example", out.getvalue() + receipt)
                self.assertEqual(json.loads(receipt)[0]["status"], status)
                self.assertEqual(json.loads(receipt)[0]["lastSuccessAt"], json.loads(old)["checkedAt"])
                self.assertEqual(path.read_text(), old)

    @patch("scripts.poland.time.sleep")
    def test_timeout_recovers_and_logs_no_response(self, _sleep):
        api = p.BDL("test-client")
        response = io.BytesIO(b"{}")
        response.status = 200
        response.headers = {}
        api._open = Mock(side_effect=[TimeoutError("test-client"), response])
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(api.get("variables/72305"), {})
        self.assertEqual(api._open.call_count, 2)
        self.assertNotIn("test-client", out.getvalue())

    def test_missing_year_and_duplicate(self):
        row = {"values": [{"year": "2024", "val": 0, "attrId": 1}]}
        self.assertEqual(p.observations(row, ["2024", "2025"]), [0, None])
        row["values"] *= 2
        with self.assertRaises(p.Failure):
            p.observations(row, ["2024", "2025"])

    def test_whole_municipalities_reconcile_with_country(self):
        def record(code, count):
            return {"id": code, "name": "Bochnia",
                    "values": [{"year": "2025", "val": count, "attrId": 1}]}

        rows = [record(f"{n:011d}1", 10) for n in range(2400)]
        rows += [record(f"00000000001{kind}", 50) for kind in "4589"]
        official = [record("000000000000", 24000)]
        def get(_path, **kw):
            start = kw["page"] * p.PAGE
            items = official if kw["unit-level"] == 0 else rows
            return {"results": items[start:start+p.PAGE], "totalRecords": len(items),
                    "measureUnitId": 26, "aggregateId": 1, "variableId": 72305}
        api = Mock()
        api.get.side_effect = get
        self.assertEqual(len(p.series(api, 72305, ["2025"])[0]), 2400)
        rows[0]["values"][0]["val"] += 1
        with self.assertRaisesRegex(p.Failure, "sum"):
            p.series(api, 72305, ["2025"])
        rows[1] = rows[0]
        with self.assertRaisesRegex(p.Failure, "repeated"):
            p.series(api, 72305, ["2025"])

    def test_unaltered_edition_reuses_only_recent_series_and_rotates_full_reads(self):
        now = p.datetime.now(p.timezone.utc).date()
        dates = [(now - p.timedelta(days=lag)).isoformat() for lag in (14, 7, 0)]
        old = {"variables": list(p.VARIABLES), "sourceUpdated": "2026-05-06",
               "retrieved": dates, "years": ["2025"], "national": [[50], [20], [10]],
               "places": [{"name": "Bochnia", "id": "011212001011", "counts": [[50], [20], [10]]}]}
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "web"
            self.assertEqual(set(p.candidates(path, old, "2026-05-06", ["2025"])), {454048, 72240})
            self.assertEqual(p.candidates(path, old, "2026-05-07", ["2025"]), {})
            self.assertEqual(p.candidates(path, old, "2026-05-06", ["2024", "2025"]), {})
