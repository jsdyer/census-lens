import {TYPES, METRICS, comparisonCSV, describe, filterPlaces, fold, format, healthNote, sourceURL, value} from './model.mjs';

const find = id => document.getElementById(id);
const element = (tag, text = '') => {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
};
function warn(message) {
  find('warning').textContent = message;
  find('warning').hidden = !message;
}
async function read(path) {
  const response = await fetch(path, {cache: 'no-cache'});
  if (!response.ok) throw new Error('Edition unavailable');
  return response.json();
}
function card(place, data, i) {
  const article = element('article');
  article.className = 'kpi';
  const year = data.years[i];
  const source = element('a', 'BDL record for ' + year);
  source.href = sourceURL(place.id, year);
  article.append(element('h3', place.name + ' · ' + TYPES[place.id.at(-1)]),
    element('p', data.provinces[place.id.slice(0, 4)] + ' · ' + place.id));
  const metric = key => format(value(place.counts, i, key), key);
  const total = element('p', metric('total'));
  total.className = 'big';
  if (place.counts[0][i] === null) {
    article.append(element('p', 'No record for this identifier in ' + year + '. Choose another year or municipality.'));
  } else {
    const dl = element('dl');
    dl.append(element('dt', 'Ages 0–14'), element('dd', metric('youngCount') + ' · ' + metric('children')),
      element('dt', 'Ages 70+'), element('dd', metric('olderCount') + ' · ' + metric('older')));
    article.append(total, element('p', 'residents on 31 December ' + year), dl, source);
  }
  return article;
}

function launch(data) {
  const places = data.places.map(row => {
    const label = describe(row, data.provinces);
    return {...row, label, search: fold(label)};
  });
  const collator = new Intl.Collator('pl');
  places.sort((a, b) => collator.compare(a.label, b.label));
  const byID = new Map(places.map(place => [place.id, place]));
  const params = new URLSearchParams(location.hash.slice(1));
  const year = find('year'), metric = find('metric');
  for (const key of [...data.years].reverse()) year.add(new Option(key, key));
  for (const [key, label] of METRICS) metric.add(new Option(label, key));
  if (data.years.includes(params.get('year'))) year.value = params.get('year');
  if (METRICS.has(params.get('metric'))) metric.value = params.get('metric');
  const selected = () => ['a', 'b'].map(key => byID.get(find(key).value));
  const link = () => '#' + new URLSearchParams({
    a: find('a').value, b: find('b').value, year: year.value, metric: metric.value
  });
  function draw() {
    const pair = selected();
    const missing = pair.some(place => !place);
    find('results').hidden = missing;
    find('manual-link').hidden = true;
    find('copy-status').textContent = '';
    if (missing) {
      find('notice').textContent = 'No matching municipality. Try a shorter name or clear the search.';
      return;
    }
    const index = data.years.indexOf(year.value);
    const key = metric.value;
    find('notice').textContent = pair[0] === pair[1] ? 'Both selections refer to the same municipality.' : '';
    find('cards').replaceChildren(...pair.map(place => card(place, data, index)));
    find('measure').textContent = METRICS.get(key);
    find('reference').textContent = 'All of Poland in ' + year.value + ' · ' + format(value(data.national, index, key), key);
    ['first', 'second'].forEach((id, i) => {
      const row = pair[i];
      const name = row.name + ' · ' + TYPES[row.id.at(-1)];
      find(id).textContent = name + (pair[0].name === pair[1].name && pair[0].id.at(-1) === pair[1].id.at(-1) ? ' · ' + row.id : '');
    });
    const years = data.years.map((_, i) => pair.map(place => value(place.counts, i, key)));
    const max = Math.max(0, ...years.flat());
    find('series').replaceChildren(...years.map((values, i) => {
      const tr = element('tr');
      if (i === index) tr.className = 'selected';
      const th = element('th', data.years[i]);
      th.scope = 'row';
      tr.append(th);
      for (const number of values) {
        const td = element('td', format(number, key));
        const bar = element('span');
        bar.style.width = (max && number != null ? 100 * number / max : 0) + '%';
        td.append(bar);
        tr.append(td);
      }
      return tr;
    }));
    history.replaceState(null, '', link());
  }
  function options(id, preferred) {
    const select = find(id);
    const matches = filterPlaces(places, find('find-' + id).value);
    select.replaceChildren(...matches.map(place => new Option(place.label, place.id)));
    select.disabled = !matches.length;
    if (select.disabled) select.add(new Option('No matches', ''));
    else if (matches.some(place => place.id === preferred)) select.value = preferred;
  }
  const defaults = {a: '011212001011', b: '011212001022'};
  let changed = (params.has('year') && params.get('year') !== year.value) ||
    (params.has('metric') && params.get('metric') !== metric.value);
  for (const id of Object.keys(defaults)) {
    const preferred = params.get(id);
    if (params.has(id) && !byID.has(preferred)) changed = true;
    options(id, byID.has(preferred) ? preferred : defaults[id]);
    find('find-' + id).addEventListener('input', () => {
      options(id, find(id).value);
      draw();
    });
    find(id).addEventListener('change', draw);
  }
  year.addEventListener('change', draw);
  metric.addEventListener('change', draw);
  find('copy').addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(location.href);
      find('copy-status').textContent = 'Comparison link copied.';
    } catch {
      const input = find('manual-link');
      input.hidden = false;
      input.value = location.href;
      input.select();
      find('copy-status').textContent = 'Copy the selected link.';
    }
  });
  find('download').addEventListener('click', () => {
    const a = element('a');
    a.href = URL.createObjectURL(new Blob(['\uFEFF', comparisonCSV(selected(), data)], {type: 'text/csv;charset=utf-8'}));
    a.download = 'census-lens-poland.csv';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  });
  draw();
  if (changed) find('notice').textContent = 'Part of this link is unavailable. Default selections are shown for those fields.';
  find('status').textContent = data.years[0] + '–' + data.years.at(-1) + ' · ' +
    data.count.toLocaleString('en-CA') + ' municipal IDs across all years · Checked ' + data.checkedAt.slice(0, 10);
  find('edition').textContent = 'BDL series updated ' + data.sourceUpdated +
    '. CoolCode checked all national totals and a sample of municipalities on ' +
    data.checkedAt.replace('T', ' ').replace('Z', ' UTC') +
    '. Full downloads rotate weekly. Most recent downloads were ' + data.retrieved[0] +
    ' for total population, ' + data.retrieved[1] + ' for ages 0–14 and ' + data.retrieved[2] + ' for ages 70+.';
  find('comparison').hidden = false;
}

Promise.all([read('../data/poland.json'), read('../api-health.json').catch(() => null)])
  .then(([data, receipt]) => {
    launch(data);
    warn(healthNote(receipt, data.checkedAt));
  })
  .catch(() => {
    find('status').textContent = 'Population comparison unavailable.';
    warn('The verified edition could not be loaded. Try again or follow the source links below.');
  });
