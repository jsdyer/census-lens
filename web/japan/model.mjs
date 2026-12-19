export const metrics = ['population', 'households'];
export const count = n => n == null ? '—' : n.toLocaleString('en-CA');
export const signed = n => (n > 0 ? '+' : '') + count(n);

export function measure(row, key) {
  const base = row[key], change = row[key + 'Change'];
  // Only Futaba has dashes for 2020. Both 2025 counts are given in table 1-1.
  const current = base == null ? (key === 'population' ? 211 : 160) : base + change;
  if (base == null && row.id !== '07546') throw new Error('Unexpected baseline');
  return {base, change, current, rate: base > 0 ? change / base * 100 : null};
}

export function percent(rate) {
  if (rate == null) return '—';
  if (rate !== 0 && Math.abs(rate) < 0.05) return (rate > 0 ? '+' : '−') + '<0.05%';
  return rate.toLocaleString('en-CA', {signDisplay:'exceptZero', minimumFractionDigits:1, maximumFractionDigits:1}) + '%';
}

export function fold(text) {
  return text.normalize('NFKC').toLowerCase().replace(/[ōū]/gu, c => c === 'ō' ? 'o' : 'u')
    .replace(/[-\s]+/gu, ' ').trim();
}

export function choices(data) {
  const regions = new Map(data.regions.map(r => [r.id.slice(0, 2), r]));
  return data.places.map(row => {
    const region = regions.get(row.id.slice(0, 2));
    const label = [row.name, row.ja, region.name, row.id].join(' · ');
    return {...row, region, label, search:fold(label + ' ' + region.ja),
      opposite:row.populationChange < 0 && row.householdsChange > 0};
  }).sort((a,b) => a.label.localeCompare(b.label, 'en'));
}

export function filter(rows, text, opposite) {
  const terms = fold(text).split(' ');
  return rows.filter(r => (!opposite || r.opposite) && terms.every(term => r.search.includes(term)));
}

export function chartRows(pair, national) {
  const seen = new Set();
  return [...pair, ...pair.map(row => row.region), national].filter(row => {
    if (seen.has(row.id)) return false;
    seen.add(row.id);
    return true;
  }).map(row => ({
    name: row.name + (pair.some(p => p.id !== row.id && p.name === row.name) ? ' · ' + row.id : ''),
    rates: metrics.map(metric => measure(row, metric).rate)
  }));
}

function csvCell(value) {
  const raw = String(value ?? '');
  const safe = typeof value === 'string' && /^\s*[=+@-]/.test(raw) ? "'" + raw : raw;
  return '"' + safe.replaceAll('"', '""') + '"';
}

export function comparisonCSV(pair, data) {
  const lines = [['municipal_code','name','name_ja','prefecture','measure','2020_adjusted','2025',
    'change','percent_change','published','checked_utc','source','credit']];
  for (const row of pair) for (const key of metrics) {
    const {base, current, change, rate} = measure(row, key);
    lines.push([row.id,row.name,row.ja,row.region.name,key,base,current,change,
      rate == null ? null : +rate.toFixed(5),data.published,data.checkedAt,data.source,data.credit]);
  }
  return lines.map(line => line.map(csvCell).join(',')).join('\r\n') + '\r\n';
}
