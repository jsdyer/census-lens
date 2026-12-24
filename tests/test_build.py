import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import ROOT, build, metadata


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        shutil.copytree(ROOT / "web", self.root / "web")
        shutil.copyfile(ROOT / "tool.json", self.root / "tool.json")
        shutil.copyfile(ROOT / "README.md", self.root / "README.md")

    def edit(self, **changes):
        tool = json.loads((self.root / "tool.json").read_text())
        tool.update(changes)
        (self.root / "tool.json").write_text(json.dumps(tool))

    def test_build_is_scoped_to_web_and_escapes_metadata(self):
        (self.root / "private.txt").write_text("must not publish")
        self.edit(title='<img src=x onerror="bad()">')
        build(self.root)
        page = (self.root / "dist/index.html").read_text()
        self.assertIn('&lt;img', page)
        self.assertNotIn('<img', page)
        self.assertNotIn('{{', page)
        self.assertIn('href="./style.css"', page)
        self.assertFalse((self.root / "dist/private.txt").exists())
        self.assertTrue((self.root / "dist/.nojekyll").exists())

    def test_calendar_matches_all_seven_release_dates(self):
        build(self.root)
        raw = (self.root / 'dist/2026-census.ics').read_bytes()
        self.assertTrue(all(len(line) <= 75 for line in raw.split(b'\r\n')))
        text = raw.replace(b'\r\n ', b'').decode()
        self.assertEqual(text.count('BEGIN:VEVENT'), 7)
        starts = [line.split(':')[-1] for line in text.splitlines() if line.startswith('DTSTART;')]
        self.assertEqual(starts, ['20270210', '20270506', '20270714', '20270908',
                                  '20270928', '20271027', '20271201'])
        age = (self.root / 'dist/2026-census-age.ics').read_text()
        self.assertIn('DTSTART;VALUE=DATE:20270506', age)
        self.assertIn('DTEND;VALUE=DATE:20270507', age)
        self.assertIn('DTEND;VALUE=DATE:20271202', text)
        parts = sorted((self.root / 'dist').glob('2026-census-*.ics'))
        self.assertEqual(len(parts), 7)
        for part in parts:
            single = part.read_bytes()
            self.assertEqual(single.count(b'BEGIN:VEVENT'), 1)
            self.assertIn(single.split(b'BEGIN:VEVENT')[1].split(b'END:VEVENT')[0], raw)
        self.assertIn('place of birth', text)
        self.assertIn('minority official language instruction', text)

    def test_url_matches_tool_id(self):
        self.edit(url="/different/")
        with self.assertRaises(ValueError): metadata(self.root)

    def test_requires_a_source_sentence_and_a_guide_note(self):
        (self.root / "README.md").write_text("# A tool")
        with self.assertRaisesRegex(ValueError, "README note"):
            metadata(self.root)
        self.edit(data_info={"mode": "local", "detail": ""})
        with self.assertRaisesRegex(ValueError, "homepage card"):
            metadata(self.root)

    def test_browser_access_is_explicit(self):
        self.edit(access="install")
        with self.assertRaisesRegex(ValueError, "immediately usable"):
            metadata(self.root)

    def test_failed_build_keeps_existing_output(self):
        build(self.root)
        existing = (self.root / "dist/index.html").read_bytes()
        self.edit(source="javascript:bad()")
        with self.assertRaises(ValueError): build(self.root)
        self.assertEqual((self.root / "dist/index.html").read_bytes(), existing)


if __name__ == "__main__": unittest.main()
