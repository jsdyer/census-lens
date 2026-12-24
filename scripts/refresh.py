"""Compact selected characteristics from the official bulk 2021 Census Profile files."""
import argparse
from pathlib import Path
from source import rows, publish

CODES = ('001', '002', *(f'{n:03}' for n in range(16, 29)))
# Only archive 001 has a direct filename supplied by Statistics Canada.
DIRECT_001 = 'https://www12.statcan.gc.ca/open-gc-ouvert/2021/CSV/98-401-X2021001_eng_CSV.zip'
HANDLER = 'https://www12.statcan.gc.ca/census-recensement/2021/dp-pd/prof/details/download-telecharger/comp/GetFile.cfm?Lang=E&FILETYPE=CSV&GEONO='

# characteristic ID, user label, unit, source cell, section
INDICATORS = [
 ('1','Residents in 2021','people','count','Population'), ('2','Residents in 2016','people','count','Population'), ('3','Population change, 2016–21','%','count','Population'),
 ('4','Private dwellings','dwellings','count','Housing'),('5','Dwellings occupied by usual residents','dwellings','count','Housing'),
 ('6','Population density','people/km²','count','Population'),('7','Land area','km²','count','Population'),
 ('40','Median age','years','count','Population'),('57','Average household size','people','count','Housing'),
 ('243','Median household income in 2020','CAD','count','Income'),('244','Median after-tax household income in 2020','CAD','count','Income'),
 ('1416','Tenant households','%','rate','Housing'),('1494','Median monthly shelter costs for rented dwellings','CAD','count','Housing'),
 ('386','Knowledge of English and French','%','rate','Language'),('1529','Immigrants in private households','%','rate','Population'),
 ('2008','Bachelor’s degree or higher, age 15+','%','rate','Education')]
PROVINCES={'10':'NL','11':'PE','12':'NS','13':'NB','24':'QC','35':'ON','46':'MB','47':'SK','48':'AB','59':'BC','60':'YT','61':'NT','62':'NU'}


def read_profile(code, places, flags, *, source_dir=None, report=False):
    url = DIRECT_001 if code == '001' else HANDLER + code
    stream = rows(code, url, source_dir=source_dir, report=report)
    head = next(stream, [])
    fields = ('DGUID', 'GEO_LEVEL', 'GEO_NAME', 'ALT_GEO_CODE', 'TNR_SF', 'TNR_LF',
              'DATA_QUALITY_FLAG', 'CHARACTERISTIC_ID', 'C1_COUNT_TOTAL', 'C10_RATE_TOTAL')
    if any(head.count(field) != 1 for field in fields):
        raise ValueError(f'Profile {code}: missing or duplicate Census Profile columns')
    at = {k: head.index(k) for k in fields}
    if max(at['C1_COUNT_TOTAL'], at['C10_RATE_TOTAL']) + 1 >= len(head):
        raise ValueError(f'Profile {code}: missing flag column')
    wanted = {i[0]: (pos, i[3]) for pos, i in enumerate(INDICATORS)}
    seen = {}
    for r in stream:
        if len(r) != len(head):
            continue
        char = r[at['CHARACTERISTIC_ID']]
        if char not in wanted:
            continue
        gid = r[at['DGUID']]
        if gid not in seen:
            if not gid or gid in places:
                raise ValueError(f'Profile {code}: empty or repeated geography')
            seen[gid] = set()
            level = r[at['GEO_LEVEL']]
            region = PROVINCES.get(gid[9:11], '') if level in ('Census subdivision', 'Province', 'Territory') else ''
            places[gid] = [r[at['GEO_NAME']], level, region, r[at['TNR_SF']], r[at['TNR_LF']],
                           r[at['DATA_QUALITY_FLAG']], [None] * len(INDICATORS)]
        if char in seen[gid]:
            raise ValueError(f'Profile {code}: duplicate indicator for {gid}')
        seen[gid].add(char)
        pos, which = wanted[char]
        col = at['C10_RATE_TOTAL' if which == 'rate' else 'C1_COUNT_TOTAL']
        raw, flag = r[col].strip(), r[col+1].strip()
        if flag:
            flags.setdefault(gid, {})[char] = flag
        places[gid][-1][pos] = float(raw) if '.' in raw else int(raw) if raw else None
    if not seen or any(len(chars) != len(wanted) for chars in seen.values()):
        raise ValueError(f'Profile {code}: missing selected indicators')
    if code == '001':
        expected = {'2021A000011124'} | {'2021A0002' + region for region in PROVINCES}
        if seen.keys() != expected or places['2021A000011124'][-1][0] != 36991981:
            raise ValueError('Profile 001: expected Canada and 13 provinces and territories')
    return len(seen)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--source-dir', type=Path, help='Read all 15 local ZIPs named by three-digit code')
    mode.add_argument('--check-001', action='store_true', help='Test the direct national ZIP without publishing')
    args = parser.parse_args(argv)
    places, flags = {}, {}
    if args.check_001:
        count = read_profile('001', places, flags, report=True)
        print(f'Validated profile 001, {count} geographies and {len(INDICATORS)} indicators each. No files changed.')
        return
    for code in CODES:
        read_profile(code, places, flags, source_dir=args.source_dir)
    if len(places) < 5200 or places['2021A00055915001'][-1][0] != 132603 or '2021A00051209034' not in places:
        raise ValueError('Incomplete census collection')
    publish({'metrics': INDICATORS, 'places': places, 'flags': flags},
            dict(start='2016', end='2021', count=len(places)), local=args.source_dir is not None)


if __name__ == '__main__':
    main()
