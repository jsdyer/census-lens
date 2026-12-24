"""Archive paired Census counts, official flags and the next-release product list."""
import csv
import datetime as dt
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile

from public_download import download_bytes

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT/'growth.json').read_text())
OUT = ROOT/'web/data/growth'
sha = lambda data: hashlib.sha256(data).hexdigest()


def pack(x):
    return (json.dumps(x, ensure_ascii=False, separators=(',',':'))+'\n').encode()


def get(url):
    return download_bytes(url, limit=24_000_000, timeout=70)


def catalogue(data, year):
    cubes = json.loads(data)
    if not any(str(c['productId'])=='98100002' for c in cubes):
        raise ValueError('Incomplete Census catalogue')
    return sorted([{'id': str(r['productId']), 'title':r['cubeTitleEn'], 'date':r['releaseTime']}
                   for r in cubes if str(r['productId']).startswith('98') and
                   (r.get('cubeEndDate') or '')[:4] >= str(year) and
                   re.fullmatch(r'\d{8}', str(r['productId']))], key=lambda r:r['id'])


def cell(value, flag):
    if value == '' and flag in ('..','...','x','F'): return None
    if not value.isdigit() or flag not in ('','r','E','r,E'): raise ValueError('Review count or flag')
    return int(value)


def parse(raw, product):
    code, year = product['id'], product['year']
    prior = year-5
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        def table(name):
            if z.getinfo(name).file_size > 45_000_000: raise ValueError('Unexpected table size')
            return list(csv.reader(io.TextIOWrapper(z.open(name),encoding='utf-8-sig')))
        rows = table(code+'.csv')
        meta = table(code+'_MetaData.csv')
    if meta[1][1] != code or 'subdivision' not in meta[1][0].lower():
        raise ValueError('Incorrect geography or table ID')
    dims, attrs = {}, {}
    for r in meta:
        if len(r)>6 and r[0]=='1' and r[2].startswith('['):
            dims[r[3]]=r[6]
        elif len(r)>6 and r[0]=='1' and r[3] in {'DGUID','GEO_TYPE_DESC','PROV_ABBR'}:
            attrs.setdefault(r[1],{})[r[3]]=r[6]
    if rows[0][:4]!=['REF_DATE','GEO','DGUID','Coordinate']: raise ValueError('Unexpected dimensions')
    pairs=['Population','Total private dwellings','Private dwellings occupied by usual residents']
    cols=[]
    for i,title in enumerate(pairs):
        for j,y in enumerate((prior,year)):
            col=6*i+6-2*j
            if ': '+title+', '+str(y)+' [' not in rows[0][col] or rows[0][col+1]!='Symbols':
                raise ValueError('Count columns changed')
            cols.append(col)
    places={}
    for r in rows[1:]:
        if not r:continue
        if len(r)!=len(rows[0]) or r[0]!=str(year):raise ValueError('Truncated table or mixed periods')
        _,name,duid,coord = r[:4]
        if duid.startswith(f'{year}A0003'):continue
        if not re.fullmatch(fr'{year}A000(?:5\d{{7}}|2\d{{2}}|011124)',duid): raise ValueError('Unknown geography '+duid)
        key=duid[9:]
        info=attrs[coord]
        if key in places or info['DGUID']!=duid:raise ValueError('DGUID collision or mismatch')
        values=[cell(r[c],r[c+1]) for c in cols]
        flags=[r[c+1] for c in cols]
        notes=dims[coord].split(';') if dims[coord] else []
        if set(notes)-set('234567'): raise ValueError('Unreviewed geography note')
        places[key]=[name,info['GEO_TYPE_DESC'],info.get('PROV_ABBR',''),values,flags,notes,duid]
    if len(places)<product['minimum'] or sum(len(k)==2 for k in places)!=13 or '11124' not in places:
        raise ValueError('Insufficient geographic coverage')
    for i in (1,3,5):
        if places['11124'][3][i]!=sum(r[3][i] for k,r in places.items() if len(k)==2):
            raise ValueError('National count disagrees with provinces')
    return places


def check(out=OUT):
    index=json.loads((out/'status.json').read_text())
    if not index['editions'] or not index['watches']:raise ValueError('Empty archive')
    for item in index['editions']+index['watches']:
        if not re.fullmatch(r'[a-z0-9-]+\.json',item['file']):raise ValueError('Invalid path')
        data=(out/item['file']).read_bytes()
        if sha(data)!=item['digest'] or len(json.loads(data))!=item['count']:raise ValueError('Archive mismatch')


def append(out, rows, label, now, data, **fields):
    encoded=pack(data)
    digest=sha(encoded)
    last=next((r for r in reversed(rows) if r['label']==label),None)
    if last and last['digest']==digest and all(last.get(k)==v for k,v in fields.items()):return
    file=label+'-'+digest[:18]+'.json'
    path=out/file
    if path.exists() and path.read_bytes()!=encoded:raise ValueError('Existing archive conflict')
    path.write_bytes(encoded)
    rows.append(dict(label=label, file=file, digest=digest, captured=now, count=len(data),**fields))


def collect(out=OUT, cfg=CONFIG, fetch=get):
    out.mkdir(exist_ok=True,parents=True)
    file=out/'status.json'
    if file.exists():check(out)
    idx=json.loads(file.read_text()) if file.exists() else dict(editions=[],watches=[])
    watch=catalogue(fetch(cfg['catalogue']), cfg['watch_year'])
    poster=fetch(cfg['poster'])
    if not poster.startswith(b'%PDF-') or len(poster)<1000:raise ValueError('Invalid schedule file')
    pending=[]
    for p in cfg['products']:
        if not re.fullmatch('[0-9]{8}',p['id']):raise ValueError('Invalid product')
        link=f"https://www150.statcan.gc.ca/n1/tbl/csv/{p['id']}-eng.zip"
        raw=fetch(link)
        data=parse(raw,p)
        pending.append((p,link,sha(raw),data))
    now=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    append(out, idx['watches'],'watch',now,watch,poster_hash=sha(poster),poster=cfg['poster'])
    for p,link,checksum,data in pending:
        append(out,idx['editions'],p['id'],now,data,year=p['year'],zip_hash=checksum,source=link)
    idx.update(checked_at=now, count=len(pending[-1][-1]), latest=pending[-1][0]['id'], defaults=cfg['defaults'],
               catalogue=cfg['catalogue'], watch_year=cfg['watch_year'], release_day=cfg['release_day'])
    file.write_bytes(pack(idx))
    check(out)
    if len(idx['watches'])>1: print('::notice::Review changed census release metadata before publishing new tables.')
    print(now,idx['count'],'areas,',len(watch),'future products')


if __name__=='__main__':
    collect()
