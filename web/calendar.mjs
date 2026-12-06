// A scheduled date passing does not establish that Statistics Canada published.
const rows = [...document.querySelectorAll('.dates li')];
const today = new Intl.DateTimeFormat('sv-SE', {
  timeZone: 'America/Toronto', year: 'numeric', month: '2-digit', day: '2-digit',
}).format(new Date());
const next = rows.find(row => row.querySelector('time').dateTime >= today);
const status = document.querySelector('#next-release');
if (next) {
  const time = next.querySelector('time');
  const link = document.createElement('a');
  link.href = '#' + next.id;
  link.textContent = time.textContent + ' · ' + next.querySelector('span').textContent;
  status.append(time.dateTime === today ? 'Scheduled today, Eastern time · ' : 'Next scheduled release · ', link);
  next.classList.add('next');
} else {
  status.textContent = 'All scheduled dates have passed. Check Statistics Canada for the published results and any revisions.';
}
status.hidden = false;
const input = document.querySelector('#topic-search');
function filter() {
  const words = input.value.toLowerCase().trim().split(/\s+/);
  let count = 0;
  for (const row of rows) {
    const text = [row.querySelector('time').textContent, row.querySelector('span').textContent,
      row.id === 'employment' ? 'work jobs labour' : row.id === 'mobility' ? 'moving' : ''].join(' ').toLowerCase();
    row.hidden = !words.every(word => text.includes(word));
    if (!row.hidden) count++;
  }
  document.querySelector('#match').textContent = count ? count + ' of ' + rows.length + ' dates' : 'No matching topic. Try a shorter word or show all dates.';
}
function reset() { input.value = ''; filter(); }
document.querySelector('#show-all').onclick = () => { reset(); input.focus(); };
status.addEventListener('click', reset);
window.addEventListener('hashchange', reset);
input.addEventListener('input', filter);
document.querySelector('#finder').hidden = false;
filter();
