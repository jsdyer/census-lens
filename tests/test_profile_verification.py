import csv
import io
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from profile_sdmx import verify_rows, validate_names


class ProfileVerificationTest(unittest.TestCase):
    gid = "2021A00055915001"

    def setUp(self):
        self.places = {self.gid: ["Langley, District municipality (DM)", "Census subdivision", "BC",
                                  "2.1", "3.1", "00000", [None]]}
        self.flags = {self.gid: {"1529": "..."}}
        self.columns = {"1515": (0, "1529")}
        self.row = dict(DATAFLOW="STC_CP:DF_CSD(1.3)", TIME_PERIOD="2021", FREQ="A5",
                        GENDER="1", STATISTIC="4", REF_AREA=self.gid, CHARACTERISTIC="1515",
                        GEO_LEVEL="4", TNR_SF="2.1", TNR_LF="3.1", DATA_QUALITY_FLAG="00000",
                        GEO_DESC=self.gid, PROV_TERR="59", OBS_VALUE="", FLAG="3")

    def check(self, rows):
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=self.row.keys())
        writer.writeheader()
        writer.writerows(rows)
        return verify_rows(output.getvalue().encode(), "CSD", self.places, self.flags, self.columns, "4")

    def test_count_disclosed_blank_symbol_difference(self):
        self.assertEqual(self.check([self.row]), (1, 1))
        self.assertEqual(self.flags[self.gid]["1529"], "...")
        self.assertEqual(self.check([{**self.row, "FLAG": "2"}]), (1, 0))

    def test_refuse_unexpected_suppression_coverage_or_value(self):
        for rows in ([], [self.row, self.row], [{**self.row, "FLAG": "6"}],
                     [{**self.row, "OBS_VALUE": "0"}], [{**self.row, "TNR_LF": "0"}],
                     [{**self.row, "REF_AREA": "unknown"}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.check(rows)

    def test_geo_name_and_dguid_must_match_the_source(self):
        doc = (f'<r><Codelist id="CL_GEO_CSD"><Code id="{self.gid}">'
               '<Description xml:lang="en">Langley, District municipality [Census subdivision], British Columbia'
               '</Description></Code></Codelist></r>').encode()
        validate_names("CSD", doc, self.places)
        for bad in (doc.replace(b"District municipality", b"City"), doc.replace(self.gid.encode(), b"other")):
            with self.assertRaises(ValueError):
                validate_names("CSD", bad, self.places)
