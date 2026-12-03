import csv
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from age_pages import build_ages, history


class AgePages(unittest.TestCase):
    def test_partial_year_rounding_and_evidence(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'data').mkdir()
            row = dict(children=12001, seniors=12000, total=100000)
            places = {
                'AA': dict(name='A & B', years={'2024':dict(row, children=8000), '2025':row}),
                'BB': dict(name='Older', years={'2024':row, '2025':dict(row, total=None)}),
                'CC': dict(name='Peer', years={'2025':dict(row, children=12000)})
            }
            (root/'data/age-estimates.json').write_text(json.dumps(dict(places=places, checked='2026-01-01')))
            build_ages(root)
            page = (root/'ages/aa/index.html').read_text()
            self.assertIn('A &amp; B', page)
            self.assertIn('more children in 2025', page)
            self.assertIn('href="../cc/"', page)
            self.assertNotIn('href="../bb/"', page)
            self.assertIn('href="#y2024"', page)
            self.assertIn('https://coolcode.ca/census-lens/ages/aa/', page)
            directory = (root/'ages/index.html').read_text()
            self.assertIn('1 of 2 areas', directory)
            self.assertIn('Equal counts', directory)
            self.assertIn('Other years', directory)
            with (root/'ages/bb/estimates.csv').open() as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[1][:6], ['BB','Older','2025','12001','12000',''])
            self.assertIn('1710014801', rows[1][6])

    def test_do_not_infer_crossover_across_missing_year(self):
        years = {'2020':dict(children=3,seniors=1,total=10), '2022':dict(children=1,seniors=3,total=10)}
        text = history(years, sorted(years))
        self.assertIn('10.0% to 30.0%', text)
        self.assertNotIn('switch', text)
