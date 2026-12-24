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
const aliases = {
  population: 'people residents dwelling counts city town village municipality neighbourhood',
  age: 'seniors children kids ages dwelling types homes apartments houses',
  income: 'earnings wages salary salaries pay marriage family household',
  housing: 'rent renters owners homes language veterans military',
  mobility: 'moving moves migration first nations inuit métis metis low income',
  immigration: 'immigrants newcomers ethnicity religion citizenship health',
  employment: 'work job jobs labour labor school university college students commute commuting',
};
for (const row of rows) {
  const time = row.querySelector('time');
  // Compare calendar dates in Eastern time, independent of daylight saving.
  const days = (Date.parse(time.dateTime) - Date.parse(today)) / 86400000;
  const remaining = document.createElement('small');
  remaining.textContent = days > 0 ? 'In ' + days + (days === 1 ? ' day' : ' days') :
    days === 0 ? 'Scheduled today' : 'Scheduled date passed';
  time.after(remaining);
}
const input = document.querySelector('#topic-search');
function filter() {
  const words = input.value.toLowerCase().trim().split(/\s+/);
  let count = 0;
  for (const row of rows) {
    const text = [row.querySelector('time').textContent, row.querySelector('span').textContent,
      row.querySelector('time').dateTime, aliases[row.id] || ''].join(' ').toLowerCase();
    row.hidden = !words.every(word => text.includes(word));
    if (!row.hidden) count++;
  }
  document.querySelector('#match').textContent = count ? count + ' of ' + rows.length + ' dates' : 'No matching topic. Try a shorter word or show all dates.';
}
function reset() { input.value = ''; filter(); }
document.querySelector('#show-all').onclick = () => { reset(); input.focus(); };
document.addEventListener('click', e => {
  const link = e.target.closest('a[href^="#"]');
  if (link && rows.some(row => '#' + row.id === link.hash)) reset();
});
// Clicking a shortcut resets immediately. A queued hashchange must not
// erase a search typed after that click, even on a slow browser.
let editedAt = null;
window.addEventListener('hashchange', () => {
  if (editedAt !== location.hash) reset();
  editedAt = null;
});
input.addEventListener('input', () => { editedAt = location.hash; filter(); });
document.querySelector('#finder').hidden = false;
filter();
