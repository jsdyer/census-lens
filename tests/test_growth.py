import sys, unittest, tempfile, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import growth as g


class TestGrowth(unittest.TestCase):
    def test_archive(self):
        g.check()
        index=json.loads((g.OUT/'status.json').read_text())
        d=json.loads((g.OUT/index['editions'][0]['file']).read_text())
        self.assertEqual(d['5915001'][3],[117285,132603,43720,49011,41982,46928])
        self.assertNotEqual(d['5915002'][1],d['5915001'][1])
        self.assertTrue(any('3' in r[5] and None in r[3] for r in d.values()))
        self.assertTrue(any('7' in r[5] for r in d.values()))
        self.assertEqual(g.cell('', 'x'),None)
        with self.assertRaises(ValueError):g.cell('','')

    def test_future_product(self):
        data=[dict(productId=98100002,cubeEndDate='2021'),dict(productId=98109999,cubeEndDate='2026',cubeTitleEn='New',releaseTime='2027')]
        self.assertEqual(g.catalogue(g.pack(data),2026)[0]['id'],'98109999')
        with self.assertRaises(ValueError):g.catalogue(b'[]',2026)

    def test_archive_with_new_products(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);rows=[]
            for n in [1,1,2,1]: g.append(out,rows,'counts','today',{'n':n})
            self.assertEqual(len(rows),3)
            self.assertEqual(rows[0]['digest'],rows[2]['digest'])
            self.assertEqual(json.loads((out/rows[1]['file']).read_text()),{'n':2})
