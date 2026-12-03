const measure = document.querySelector('#measure');
if (measure) {
  const update = () => document.querySelector('#trend').classList.toggle('counts', measure.value === 'count');
  document.querySelector('#measure-box').hidden = false;
  measure.addEventListener('change', update);
  window.addEventListener('pageshow', update);
  update();
}

const search = document.querySelector('#find-area');
if (search) {
  const normalize = value => value.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim();
  const items = [...document.querySelectorAll('.area-list a')].map(a => [a.closest('li'), normalize(a.textContent)]);
  function filter() {
    const terms = normalize(search.value).split(/\s+/);
    let count = 0;
    for (const [item, name] of items) {
      item.hidden = !terms.every(term => name.includes(term));
      if (!item.hidden) count++;
    }
    for (const list of document.querySelectorAll('.area-list')) {
      list.closest('section').hidden = !list.querySelector('li:not([hidden])');
    }
    document.querySelector('#matches').textContent = count
      ? count + ' of ' + items.length + ' areas shown.'
      : 'No matching areas. Try the name of a larger nearby city or the province.';
  }
  document.querySelector('#filter-box').hidden = false;
  search.addEventListener('input', filter);
  window.addEventListener('pageshow', filter);
  filter();
}
