import {chartRows, choices, comparisonCSV, count, filter, measure, metrics, percent, signed} from './model.mjs';
import {providerNote} from '../provider.mjs';

const get = id => document.getElementById(id);
function element(tag, text = '', className = '') {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = className;
  return node;
}
function card(row) {
  const article = element('article', '', 'kpi');
  const title = element('h3', row.name + ' · ');
  const local = element('span', row.ja);
  local.lang = 'ja';
  title.append(local);
  article.append(title, element('p', row.region.name + ' · ' + row.id, 'fine'));
  for (const key of metrics) {
    const {base, change, current, rate} = measure(row, key);
    const baseText = base == null ? '2020 count unavailable' : count(base) + ' in 2020';
    article.append(element('p', count(current), 'big'),
      element('p', (key === 'population' ? 'residents' : 'households') + ' in 2025'),
      element('p', baseText + ' · ' + signed(change) + (rate == null ? '' : ' (' + percent(rate) + ')'), 'fine'));
  }
  return article;
}

function chart(pair, national) {
  const rows = chartRows(pair, national);
  const max = Math.max(1, ...rows.flatMap(row => row.rates).map(Math.abs));
  get('changes').replaceChildren(...rows.map(({name, rates}) => {
    const line = element('div', '', 'change');
    line.append(element('strong', name));
    rates.forEach((rate, i) => {
      const track = element('div', '', 'track ' + metrics[i]);
      track.setAttribute('aria-hidden', 'true');
      const bar = element('span');
      const width = rate == null ? 0 : 50 * Math.abs(rate) / max;
      bar.style.width = width + '%';
      bar.style.left = (rate < 0 ? 50 - width : 50) + '%';
      track.append(bar);
      const label = element('output', percent(rate));
      label.setAttribute('aria-label', name + ' ' + metrics[i] + ' change');
      line.append(track, label);
    });
    return line;
  }));
}

async function read(url) {
  const response = await fetch(url, {cache:'no-cache'});
  if (!response.ok) throw new Error('Unavailable');
  return response.json();
}

function launch(data, health) {
  const rows = choices(data);
  const byID = new Map(rows.map(row => [row.id,row]));
  const opposite = get('opposite');
  const defaults = {a:'40130', b:'40100'};
  const keys = Object.keys(defaults);
  const params = new URLSearchParams(location.search);
  const selected = () => keys.map(id => byID.get(get(id).value));
  function options(id, preferred) {
    const list = get(id);
    const matches = filter(rows, get('find-' + id).value, opposite.checked);
    list.replaceChildren(...matches.map(row => new Option(row.label,row.id)));
    list.disabled = !matches.length;
    if (list.disabled) list.add(new Option('No matches', ''));
    else if (matches.some(row => row.id === preferred)) list.value = preferred;
  }
  function draw() {
    const pair = selected();
    get('results').hidden = pair.some(p => !p);
    get('manual-link').hidden = true;
    get('copy-status').textContent = '';
    if (get('results').hidden) {
      get('notice').textContent = 'No matching municipality. Clear the search or the household filter.';
      return;
    }
    get('notice').textContent = pair[0] === pair[1] ? 'Both selections refer to the same municipality.' : '';
    get('cards').replaceChildren(...pair.map(card));
    chart(pair, data.national);
    history.replaceState(null, '', '?' + new URLSearchParams({a:pair[0].id, b:pair[1].id}));
  }
  let invalid = false;
  for (const id of keys) {
    const current = params.get(id);
    if (params.has(id) && !byID.has(current)) invalid = true;
    options(id, byID.has(current) ? current : defaults[id]);
    get('find-' + id).addEventListener('input', () => {
      options(id, get(id).value);
      draw();
    });
    get(id).addEventListener('change', draw);
  }
  get('pattern').textContent = 'Only show the ' + count(rows.filter(r => r.opposite).length)
    + ' places that gained households while losing residents';
  opposite.addEventListener('change', () => {
    for (const id of keys) options(id, get(id).value);
    draw();
  });
  get('copy').addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(location.href);
      get('copy-status').textContent = 'Comparison link copied.';
    } catch {
      const input = get('manual-link');
      input.value = location.href;
      input.hidden = false;
      input.select();
      get('copy-status').textContent = 'Copy the selected link.';
    }
  });
  get('download').addEventListener('click', () => {
    const link = element('a');
    link.href = URL.createObjectURL(new Blob(['\uFEFF', comparisonCSV(selected(), data)], {type:'text/csv;charset=utf-8'}));
    link.download = 'japan-census-2020-2025.csv';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 10000);
  });
  draw();
  if (invalid) get('notice').textContent = 'An unknown municipal code was replaced by the default selection.';
  get('status').textContent = count(data.count) + ' municipalities · 47 prefectures · Checked ' + data.checkedAt.slice(0,10);
  get('edition').textContent = (data.verifiedBy === 'api' ? 'API totals verified ' : 'Workbook checked ')
    + data.checkedAt.replace('T',' ').replace('Z',' UTC') + '. Source edition dated ' + data.sourceUpdated + '.';
  get('warning').textContent = providerNote('ESTAT_APP_ID', health, data.checkedAt);
  get('warning').hidden = !get('warning').textContent;
  get('comparison').hidden = false;
}

Promise.all([read('../data/japan.json'), read('../api-health.json').catch(() => null)])
  .then(([data, health]) => launch(data, health))
  .catch(() => {
    get('status').textContent = 'Comparison unavailable.';
    get('warning').textContent = 'The census edition could not be loaded. Try again or use the source links below.';
    get('warning').hidden = false;
  });
