/* Link the reading prompts to the same controls a visitor can use by hand. */
(() => {
  'use strict';
  const byId = id => document.getElementById(id);
  const press = selector => document.querySelector(selector).click();
  const year = byId('year');
  function jump(range, date, mode, depth) {
    press('[data-window="' + range + '"]');
    press('[data-mode="' + mode + '"]');
    press('[data-depth="' + depth + '"]');
    if (byId('zeros').checked) byId('zeros').click();
    year.value = String(date);
    year.dispatchEvent(new Event('input', {bubbles:true}));
    year.focus({preventScroll:true});
    byId('explore').scrollIntoView({block:'start'});
  }
  byId('contrast').addEventListener('click', () => jump('1955:1964', 1960, 'both', 1));
  byId('history').addEventListener('click', () => jump('1800:2022', 1830, 'both', 3));
  const snippet = byId('snippet');
  const cli = snippet.textContent;
  const python = [
    'from ngram_dynamics import fetch, verify, analyze_viewer, diagnose',
    '',
    'path = "books-run-python"',
    'fetch(path, families=["over+correction"])',
    'verify(path)',
    'result = analyze_viewer(path, family="over+correction", start_year=1955, endpoint=1964)',
    'print(diagnose(result)["groups"][0]["leader_changes"])',
  ].join('\n');
  const copy = byId('copy');
  for (const id of ['cli','python']) {
    byId(id).addEventListener('click', () => {
      byId('cli').setAttribute('aria-pressed', String(id === 'cli'));
      byId('python').setAttribute('aria-pressed', String(id === 'python'));
      snippet.textContent = id === 'cli' ? cli : python;
      copy.textContent = 'Copy code';
    });
  }
  copy.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(snippet.textContent);
      copy.textContent = 'Copied';
    } catch {
      const range = document.createRange();
      range.selectNodeContents(snippet);
      window.getSelection().removeAllRanges();
      window.getSelection().addRange(range);
      copy.textContent = 'Text selected';
    }
  });
})();
