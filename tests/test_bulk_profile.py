from contextlib import redirect_stdout
import csv
import io
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import public_download
import refresh
import source

DIRECT = 'https://www12.statcan.gc.ca/open-gc-ouvert/2021/CSV/98-401-X2021001_eng_CSV.zip'


def zipped(**members):
    output = io.BytesIO()
    with ZipFile(output, 'w') as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return output.getvalue()


def profile():
    text = io.StringIO()
    writer = csv.writer(text)
    writer.writerow(['DGUID', 'GEO_LEVEL', 'GEO_NAME', 'ALT_GEO_CODE', 'TNR_SF', 'TNR_LF',
                     'DATA_QUALITY_FLAG', 'CHARACTERISTIC_ID', 'C1_COUNT_TOTAL', 'SYMBOL',
                     'C10_RATE_TOTAL', 'SYMBOL'])
    for region in ['', *refresh.PROVINCES]:
        for char, *_ in refresh.INDICATORS:
            writer.writerow(['2021A0002' + region if region else '2021A000011124',
                             'Province' if region else 'Country', 'Test' if region else 'Canada',
                             '', '', '', '00000', char, 36991981, '', 17.4, 'E'])
    return text.getvalue()


class BulkProfileTests(unittest.TestCase):
    def test_direct_probe_checks_one_archive_and_never_publishes(self):
        data = zipped(**{'example_data.csv': profile(), 'metadata.csv': 'Notes'})
        log = io.StringIO()
        with patch.object(source, 'download_bytes', return_value=data) as get, \
                patch.object(refresh, 'publish') as publish, redirect_stdout(log):
            refresh.main(['--check-001'])
        get.assert_called_once_with(DIRECT, limit=250_000_000, timeout=160, stop_on_challenge=True)
        publish.assert_not_called()
        self.assertIn('14 geographies and 16 indicators', log.getvalue())
        self.assertIn('example_data.csv', log.getvalue())
        self.assertIn(f'ZIP bytes: {len(data)}', log.getvalue())

    def test_local_import_stays_offline_and_preserves_rate_and_symbol(self):
        places, flags = {}, {}
        with TemporaryDirectory() as tmp, patch.object(source, 'download_bytes') as get:
            directory = Path(tmp)
            (directory/'001').write_bytes(zipped(**{'example_data.csv': profile()}))
            refresh.read_profile('001', places, flags, source_dir=directory)
            with self.assertRaises(FileNotFoundError), patch.object(refresh, 'publish') as publish:
                refresh.main(['--source-dir', tmp])
            get.assert_not_called()
            publish.assert_not_called()
        self.assertEqual(places['2021A000011124'][-1][11], 17.4)
        self.assertEqual(flags['2021A000011124']['1416'], 'E')

    def test_challenge_retains_diagnostics_and_stops(self):
        error = HTTPError(DIRECT, 403, 'Forbidden', {'cf-mitigated': 'challenge',
                                                   'cf-ray': '123acb-ABC'}, None)
        with patch.object(public_download, 'urlopen', side_effect=error) as get, \
                patch.object(public_download.subprocess, 'run') as curl, \
                patch.object(refresh, 'publish') as publish:
            with self.assertRaisesRegex(OSError, 'HTTP 403, cf-mitigated=challenge, cf-ray=123acb-ABC'):
                refresh.main([])
            self.assertEqual(get.call_args.args[0].full_url, DIRECT)
            get.assert_called_once()
            curl.assert_not_called()
            publish.assert_not_called()

    def test_wrong_incomplete_or_ambiguous_data_stop_the_rebuild(self):
        csv_text = profile()
        for bad in (b'<html>challenge</html>', zipped(**{'notes.csv': ''}),
                    zipped(**{'a_data.csv': '', 'b_data.csv': ''}),
                    zipped(**{'a_data.csv': 'DGUID,OTHER'}),
                    zipped(**{'a_data.csv': csv_text.rsplit('\r\n', 2)[0]}),
                    zipped(**{'a_data.csv': csv_text.replace('2021A000011124', 'wrong')})):
            with self.subTest(size=len(bad)), patch.object(source, 'download_bytes', return_value=bad) as get, \
                    patch.object(refresh, 'publish') as publish:
                with self.assertRaises(ValueError):
                    refresh.main([])
                get.assert_called_once()
                publish.assert_not_called()
