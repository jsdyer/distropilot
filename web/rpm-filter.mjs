const search = document.querySelector('#rpm-search');
const filter = document.querySelector('#rpm-filter');
const rows = Array.from(document.querySelectorAll('#rpm-rows tr'));
const url = new URL(location.href);
search.value = url.searchParams.get('q') || '';
const requested = url.searchParams.get('show');
if (Array.from(filter.options).some(option => option.value === requested)) filter.value = requested;
function render() {
  const term = search.value.trim().toLowerCase();
  let shown = 0;
  for (const row of rows) {
    row.hidden = !row.firstElementChild.textContent.toLowerCase().includes(term)
      || (filter.value !== 'all' && row.dataset.state !== filter.value);
    if (!row.hidden) shown++;
  }
  document.querySelector('#rpm-count').textContent = shown
    ? 'Showing ' + shown + ' of ' + rows.length + ' package names.'
    : 'No package names match these filters.';
}
function update() {
  const next = new URL(location.href);
  if (search.value) next.searchParams.set('q', search.value);
  else next.searchParams.delete('q');
  if (filter.value === 'all') next.searchParams.delete('show');
  else next.searchParams.set('show', filter.value);
  history.replaceState(null, '', next);
  render();
}
search.addEventListener('input', update);
filter.addEventListener('change', update);
document.querySelector('#rpm-controls').addEventListener('submit', event => event.preventDefault());
render();
document.querySelector('#rpm-controls').hidden = false;
