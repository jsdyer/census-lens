from datetime import datetime, timezone
import csv
import gzip
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import re
from urllib.error import HTTPError
from public_download import download_bytes
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]


def rows(code, url, *, source_dir=None, report=False):
    if source_dir is not None:
        source = source_dir / code
        if report:
            size = source.stat().st_size
    else:
        if report:
            print(f'{datetime.now(timezone.utc).isoformat(timespec="seconds")} GET {url}', flush=True)
        try:
            body = download_bytes(url, limit=250_000_000, timeout=160, stop_on_challenge=True)
        except HTTPError as error:
            headers = error.headers or {}
            if headers.get('cf-mitigated') != 'challenge':
                raise
            ray = headers.get('cf-ray', '')
            detail = f', cf-ray={ray}' if re.fullmatch(r'[a-fA-F0-9]+-[A-Z]{3}', ray) else ''
            raise OSError(f'Profile {code}: HTTP {error.code}, cf-mitigated=challenge{detail}') from None
        size = len(body)
        source = io.BytesIO(body)
    try:
        with ZipFile(source) as archive:
            if report:
                members = {m.filename: m.file_size for m in archive.infolist()}
                print(f'ZIP bytes: {size}. Uncompressed member sizes: {json.dumps(members)}')
            names = [name for name in archive.namelist() if name.endswith('_data.csv')]
            if len(names) != 1:
                raise ValueError(f'Profile {code}: expected exactly one *_data.csv member')
            with archive.open(names[0]) as data, io.TextIOWrapper(data, encoding='latin-1') as text:
                yield from csv.reader(text)
    except BadZipFile as error:
        raise ValueError(f'Profile {code}: invalid or incomplete ZIP') from error


def publish(data, status, *, local=False):
    target = ROOT / 'web/data'
    target.mkdir(exist_ok=True)
    checked = datetime.now(timezone.utc)
    status['retrieved'] = checked.date().isoformat()
    if local:
        status['bulk_method'] = 'local-import'
        status['verification'] = {'method': 'local-bulk-import'}
    else:
        status['checked_at'] = checked.isoformat(timespec='seconds')
        status['bulk_method'] = 'download'
        status['verification'] = {'method': 'statcan-bulk-download'}
    body = json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
    with TemporaryDirectory(dir=target) as tmp:
        snap = Path(tmp) / 'edition.json.gz'
        snap.write_bytes(gzip.compress(body, compresslevel=9, mtime=0))
        meta = Path(tmp) / 'status.json'
        meta.write_text(json.dumps(status, ensure_ascii=False, indent=2)+'\n')
        snap.replace(target / snap.name)
        meta.replace(target / meta.name)
    print(json.dumps(status, ensure_ascii=False))
