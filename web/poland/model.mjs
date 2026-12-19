export const TYPES = {1: 'urban', 2: 'rural', 3: 'urban-rural'};
export const METRICS = new Map([
  ['children', 'Ages 0–14 · share'],
  ['older', 'Ages 70+ · share'],
  ['total', 'All residents · people'],
  ['youngCount', 'Ages 0–14 · people'],
  ['olderCount', 'Ages 70+ · people']
]);
const people = new Intl.NumberFormat('en-CA');
const percent = new Intl.NumberFormat('en-CA', {style: 'percent', minimumFractionDigits: 1, maximumFractionDigits: 1});

export function fold(value) {
  return value.toLowerCase().replaceAll('ł', 'l').normalize('NFD').replace(/\p{M}/gu, '');
}
export function describe(row, provinces) {
  return [row.name, TYPES[row.id.at(-1)], provinces[row.id.slice(0, 4)], row.id].join(' · ');
}
export function filterPlaces(places, query) {
  const terms = fold(query).trim().split(/\s+/);
  return places.filter(place => terms.every(term => place.search.includes(term)));
}
export function value(counts, i, metric) {
  const [total, young, older] = counts.map(row => row[i]);
  if (total == null || !total) return null;
  switch (metric) {
    case 'total': return total;
    case 'youngCount': return young;
    case 'olderCount': return older;
    case 'children': return young == null ? null : young / total;
    case 'older': return older == null ? null : older / total;
    default: throw new Error('Unknown population metric');
  }
}
export function format(n, metric) {
  if (n == null) return '—';
  return (metric === 'children' || metric === 'older' ? percent : people).format(n);
}

export function sourceURL(id, year) {
  const url = new URL('https://bdl.stat.gov.pl/api/v1/data/by-unit/' + id);
  url.search = new URLSearchParams([
    ['lang', 'en'], ['var-id', '72305'], ['var-id', '454048'], ['var-id', '72240'], ['year', year]
  ]);
  return url.href;
}

export function healthNote(receipts, checkedAt, now = Date.now()) {
  const receipt = receipts?.length === 1 && receipts[0];
  if (receipt?.key !== 'PL_BDL_CLIENT_ID' || !Number.isFinite(Date.parse(receipt.checkedAt))) {
    return 'The latest provider check could not be verified.';
  }
  if (receipt.status !== 'ok') return 'The latest provider check failed. Showing the last verified edition.';
  if (receipt.checkedAt !== checkedAt || receipt.lastSuccessAt !== checkedAt) {
    return 'The latest provider check and this edition have different dates. Reload to check for updates.';
  }
  return now - Date.parse(checkedAt) > 192 * 3600000 ? 'The weekly source check is overdue.' : '';
}

// Keep identifiers as strings and neutralize formulas from provider text fields.
function csvCell(input) {
  const raw = String(input ?? '');
  const safe = /^\s*[=+@-]/.test(raw) ? "'" + raw : raw;
  return '"' + safe.replaceAll('"', '""') + '"';
}
export function comparisonCSV(places, data) {
  const rows = [['BDL ID', 'Municipality', 'Type', 'Province', 'Year (31 Dec)',
    'Residents (72305)', 'Ages 0–14 (454048)', 'Ages 70+ (72240)', 'Source', 'Licence', 'Source updated']];
  for (const place of places) {
    data.years.forEach((year, i) => rows.push([
      place.id, place.name, TYPES[place.id.at(-1)], data.provinces[place.id.slice(0, 4)], year,
      ...place.counts.map(series => series[i]), 'Statistics Poland BDL · ' + sourceURL(place.id, year),
      data.licence, data.sourceUpdated
    ]));
  }
  return rows.map(row => row.map(csvCell).join(',')).join('\r\n') + '\r\n';
}
