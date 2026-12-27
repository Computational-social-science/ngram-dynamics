(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const model = window.NgramLab;
  const labels = window.NGRAM_LAB_LABELS;
  const links = [...$('languages').querySelectorAll('a[lang]')];
  const names = new Map(links.map(a => [a.lang, a.textContent]));
  const modes = [...document.querySelectorAll('[data-mode]')];
  const viewer = window.NGRAM_LAB_DATA.series.map(model.series);
  const counts = window.NGRAM_LAB_COUNTS.series.map(model.series);
  const review = window.NGRAM_LAB_REVIEW.cases;
  const sources = [...viewer, ...counts];
  const args = new URLSearchParams(location.search);
  const valid = (key, choices, fallback) => choices.includes(args.get(key)) ? args.get(key) : fallback;
  let lang = valid('lang', [...names.keys()], 'zh-CN');
  let locale = valid('ui', [...names.keys()], args.has('lang') ? lang : 'en');
  let edition = valid('edition', ['current', '2019', '2012', 'v3'], 'current');
  let scope = valid('scope', ['pair', 'eight', 'three', 'all'], 'eight');
  let mode = valid('mode', ['frequency', 'rank'], 'frequency');
  let year = Number(args.get('year'));
  let t, fmt, focus, cal, result, limits, chart, timer, fileURL;
  const interval = () => [Number($('from').value), Number($('to').value)];
  const label = e => e === 'current' ? t.current : e === 'v3' ? t.counts : 'Viewer · ' + e;
  const caption = s => names.get(s.language) + ' · ' + label(s.edition);
  const quote = value => '‘' + value + '’';
  const years = (a, b) => a === b ? String(a) : a + '–' + b;
  const duration = n => new Intl.NumberFormat(locale, { style: 'unit', unit: 'year', unitDisplay: 'long' }).format(n);
  const colors = ['#75afff', '#58ebcd'];
  const ns = 'http://www.w3.org/2000/svg';

  function el(name, text, css) {
    const item = document.createElement(name);
    if (text !== undefined) item.textContent = text;
    if (css) item.className = css;
    return item;
  }
  function svg(parent, name, attrs, text) {
    const item = document.createElementNS(ns, name);
    for (const [key, value] of Object.entries(attrs)) item.setAttribute(key, String(value));
    if (text !== undefined) item.textContent = text;
    parent.append(item);
    return item;
  }
  function term(text) {
    const bdi = el('bdi', quote(text));
    bdi.dir = 'auto';
    return bdi;
  }
  function numberRun(text) {
    const item = el('bdi', text);
    item.dir = 'ltr';
    return item;
  }
  function pair(s) {
    const text = el('span');
    text.dir = 'ltr';
    text.append(term(s.terms[0]), ' / ', term(s.terms[1]));
    return text;
  }
  function link(parent, href, title) {
    const a = el('a', title);
    a.href = href;
    parent.append(a);
  }
  function stat(parent, name, value) {
    const line = el('div', undefined, 'stat-line');
    line.append(typeof name === 'string' ? el('span', name) : name, el('bdi', value));
    parent.append(line);
  }

  function setLocale() {
    t = labels[locale];
    fmt = new Intl.NumberFormat(locale, { maximumSignificantDigits: 5, useGrouping: false });
    document.documentElement.lang = locale;
    document.documentElement.dir = locale === 'he' ? 'rtl' : 'ltr';
    document.title = t.lab + ' · Ngram Dynamics';
    for (const node of document.querySelectorAll('[data-m]')) node.textContent = t[node.dataset.m];
    $('ui').setAttribute('aria-label', t.ui);
    $('languages').setAttribute('aria-label', t.corpus);
    $('year').setAttribute('aria-label', t.year);
    $('ui').value = locale;
    seasonLink();
    $('four-words').href = 'english.html?ui=' + (locale === 'zh-CN' ? 'zh-CN' : 'en');
  }

  function encode(language, selectedYear) {
    const q = new URLSearchParams({ lang: language, ui: locale, edition, scope, mode });
    if (language === lang || scope === 'eight' || scope === 'all') {
      q.set('from', cal.start);
      q.set('to', cal.end);
      q.set('year', selectedYear);
    }
    return '?' + q;
  }
  function reflect() {
    $('studio').href = 'studio.html?' + new URLSearchParams({lang, ui:locale, theme:'seasons',
      year:Math.max(1970,Math.min(2022,year))});
    const query = encode(lang, year);
    if (location.search !== query) {
      try { history.replaceState(null, '', query + location.hash); }
      catch { /* Some file viewers prohibit URL updates. Local controls stay active. */ }
    }
    for (const a of links) a.href = 'lab.html' + encode(a.lang, year);
  }
  function selectedGroup() {
    if (scope === 'all') return viewer;
    if (scope === 'three') return viewer.filter(s => s.language === lang);
    if (scope === 'eight') return sources.filter(s => s.edition === edition);
    return [focus];
  }

  const seasonNames = {en:'Four seasons','zh-CN':'四季排名',fr:'Quatre saisons',de:'Vier Jahreszeiten',es:'Cuatro estaciones',it:'Quattro stagioni',ru:'Времена года',he:'ארבע עונות'};
  function seasonLink() {
    $('seasons').textContent = seasonNames[locale];
    $('seasons').href = 'seasons.html?' + new URLSearchParams({lang, ui:locale === 'zh-CN' ? locale : 'en',
      edition:edition === 'v3' ? 'current' : edition});
  }
  function changeSeries(requested, keepYear) {
    stop();
    if (edition === 'v3' && ['three', 'all'].includes(scope)) scope = scope === 'three' ? 'pair' : 'eight';
    for (const opt of $('scope').options) {
      opt.disabled = edition === 'v3' && ['three', 'all'].includes(opt.value);
    }
    $('scope').value = scope;
    seasonLink();
    $('edition').value = edition;
    $('guide').href = lang === 'en' ? 'index.html' : 'README.' + lang + '.html';
    for (const a of links) {
      if (a.lang === lang) a.setAttribute('aria-current', 'true');
      else a.removeAttribute('aria-current');
    }
    focus = sources.find(s => s.language === lang && s.edition === edition);
    const group = selectedGroup();
    limits = model.bounds(group);
    const [start, end] = requested || [];
    const validRange = Number.isInteger(start) && Number.isInteger(end) &&
      limits[0] <= start && start < end && end <= limits[1];
    cal = model.calendar(group, validRange ? requested : limits);
    result = model.summarize(focus, cal);
    $('range-error').hidden = true;
    $('from').min = limits[0];
    $('from').max = limits[1] - 1;
    $('to').min = limits[0] + 1;
    $('to').max = limits[1];
    $('from').value = cal.start;
    $('to').value = cal.end;
    $('year').min = cal.start;
    $('year').max = cal.end;
    if (!keepYear || !Number.isInteger(year) || year < cal.start || year > cal.end) {
      year = result.changes[0] ?? cal.end;
    }
    $('next').disabled = !result.changes.length;
    $('chart-series').textContent = caption(focus);
    for (const id of ['settings', 'panel', 'results']) $(id).hidden = false;
    $('ui').parentElement.hidden = false;
    $('fallback').hidden = true;
    renderComparison();
    renderRuns();
    renderSources();
    showChart(true);
    reflect();
  }

  function renderComparison() {
    $('window').replaceChildren(numberRun(years(cal.start, cal.end)), '  /  ', $('scope').selectedOptions[0].textContent);
    const support = el('strong');
    support.append(numberRun(cal.edges.size + ' / ' + cal.possible));
    const changes = el('span');
    changes.append(t.changes + '  ', el('strong', result.count ?? '—'));
    $('support').replaceChildren(t.eligible + '  ', support, '　', changes);
    const list = $('tracks');
    list.replaceChildren();
    for (const s of cal.group) {
      const summary = model.summarize(s, cal);
      const track = el('button', undefined, 'track');
      track.type = 'button';
      track.dataset.series = s.id;
      track.setAttribute('aria-pressed', String(s === focus));
      const name = names.get(s.language);
      const title = cal.group.length > 8 || scope === 'three' ? name + ' · ' +
        (s.edition === 'current' ? t.currentTag : s.edition) : name;
      track.append(el('bdi', title), pair(s));
      const n = cal.possible + 1;
      const icon = svg(track, 'svg', { viewBox: '0 0 ' + n + ' 1', preserveAspectRatio: 'none', 'aria-hidden': 'true', dir: 'ltr' });
      const stripe = 'stripe-' + s.corpus + '-' + s.edition;
      const pattern = svg(svg(icon, 'defs', {}), 'pattern',
        { id: stripe, width: .7, height: 1, patternUnits: 'userSpaceOnUse' });
      svg(pattern, 'rect', { width: .7, height: 1, fill: '#08796f' });
      svg(pattern, 'path', { d: 'M-.35 1L0 0 M0 1L.35 0 M.35 1L.7 0 M.7 1L1.05 0', stroke: '#70c0b4', 'stroke-width': .086 });
      svg(icon, 'rect', { width: n, height: 1, fill: '#d3dbe5' });
      for (const run of summary.runs) {
        svg(icon, 'rect', { x: run.start - cal.start, y: 0, width: run.length, height: 1,
          fill: run.leader === 0 ? '#2867b4' : 'url(#' + stripe + ')' });
      }
      const count = el('strong', summary.count ?? '—');
      count.title = t.changes;
      track.append(count);
      track.setAttribute('aria-label', [title, ...s.terms.map(quote), t.changes, summary.count ?? t.undefined,
        summary.changes.join(', ')].join(' '));
      track.addEventListener('click', () => {
        if (s === focus) return;
        lang = s.language;
        edition = s.edition;
        changeSeries([cal.start, cal.end], true);
        list.querySelector('[aria-pressed=true]').focus({ preventScroll: true });
      });
      list.append(track);
    }
    $('gaps').hidden = !cal.blocked.size;
    $('gap-list').replaceChildren();
    for (const [y, failures] of cal.blocked) {
      const descriptions = failures.map(b => caption(sources.find(s => s.id === b.id)) + ' · ' + t[b.reason]);
      const button = el('button', y);
      button.addEventListener('click', () => visit(y));
      const item = el('li');
      item.append(button, '  ' + descriptions.join(' / '));
      $('gap-list').append(item);
    }
    if (fileURL) URL.revokeObjectURL(fileURL);
    fileURL = URL.createObjectURL(new Blob([model.csv(focus, cal, scope)], { type: 'text/csv;charset=utf-8' }));
    $('csv').href = fileURL;
    $('csv').download = ['ngram', focus.corpus, edition, scope, cal.start, cal.end].join('-') + '.csv';
  }

  function renderRuns() {
    $('focus').replaceChildren(names.get(lang) + '  /  ', pair(focus));
    $('changes').replaceChildren(t.changes + '  ', el('strong', result.count ?? '—'));
    if (result.changes.length) $('changes').append('  ·  ', numberRun(result.changes.join(' / ')));
    const runs = $('runs');
    runs.replaceChildren();
    if (!cal.edges.size) runs.append(el('p', t.undefined));
    for (const r of result.runs) {
      const line = el('div', undefined, 'run');
      const jump = el('button', years(r.start, r.end));
      jump.dir = 'ltr';
      jump.addEventListener('click', () => visit(r.start));
      const status = { reached: t.held, reversed: t.lost, incomplete: t.incomplete }[r.five] || t.prior;
      line.append(jump, term(focus.terms[r.leader]), el('span', duration(r.length)), el('span', status));
      runs.append(line);
    }
  }

  function renderSources() {
    const s = focus.source;
    $('edition-label').textContent = focus.counts ? 'Google Books · v3 · ' + s.release : label(edition);
    $('denominator').textContent = focus.counts ? (focus.denominator === 'verified' ? t.verified : t.unknown) : t.viewer;
    const details = $('provenance');
    details.replaceChildren();
    if (focus.counts) {
      link(details, s.index_url, t.index + ' ↗');
      link(details, 'counts/' + focus.corpus + '.json', t.receipt);
    } else {
      link(details, s.request_url, t.query + ' ↗');
      details.append(el('div', s.retrieved_utc));
    }
    for (const [key, value] of Object.entries(s)) {
      if (key.endsWith('_sha256')) details.append(el('div', key), el('code', value));
    }
    const record = review.find(v => v.corpus === focus.corpus);
    $('review-note').textContent = t.questions[lang];
    function describe(parent, terms) {
      for (const form of terms) {
        const clue = [t.word + ' ' + form.word];
        for (const k of ['embedded', 'split', 'multiword']) {
          if (form[k]) clue.push(t[k === 'multiword' ? 'joined' : k] + ' ' + form[k]);
        }
        stat(parent, term(form.form), clue.join(' · '));
      }
    }
    $('words').replaceChildren(el('strong', t.sample + ' · ' + record.source.treebank));
    describe($('words'), record.terms);
    const samples = window.NGRAM_LAB_SUPPLEMENTS.samples.filter(row => row.case_id === record.case_id);
    $('extras').hidden = !samples.length;
    $('samples').replaceChildren();
    $('dependence').textContent = t.aid + (lang === 'zh-CN' ? ' ' + t.derived : '');
    for (const row of samples) {
      link($('samples'), row.release_repository_url, row.treebank + ' · ' + row.split + ' ↗');
      describe($('samples'), row.terms);
    }
    $('ud').textContent = record.source.release + ' · ' + record.source.treebank + ' · ' + t.more + ' ↗';
    $('ud').href = record.source.release_repository_url;
  }

  function tickStep(max) {
    const power = 10 ** Math.floor(Math.log10(max / 4));
    return [1, 2, 2.5, 5, 10].find(x => x * power >= max / 4) * power;
  }
  function marker(parent, i, x, y, active) {
    const size = active ? 5.2 : 2.6;
    const style = { class: active ? 'moving' : 'dot', fill: colors[i], color: colors[i] };
    return i === 0 ? svg(parent, 'circle', { ...style, cx: x, cy: y, r: size }) :
      svg(parent, 'rect', { ...style, x: x - size, y: y - size, width: size * 2, height: size * 2,
        transform: 'rotate(45 ' + x + ' ' + y + ')' });
  }
  function showChart(animate) {
    const plot = $('history');
    plot.replaceChildren();
    for (const button of modes) button.setAttribute('aria-pressed', String(button.dataset.mode === mode));
    const rank = mode === 'rank';
    const unit = rank ? t.rank : focus.counts ? t.perMCount : t.perM;
    $('axis-unit').textContent = unit;
    const width = Math.max(210, Math.round($('chart-area').getBoundingClientRect().width));
    const height = Math.max(174, Math.min(244, Math.round(width * .42)));
    plot.setAttribute('viewBox', '0 0 ' + width + ' ' + height);
    plot.style.height = height + 'px';
    svg(plot, 'title', { id: 'chart-title' }, [caption(focus), ...focus.terms.map(quote), unit, years(cal.start, cal.end)].join(' · '));
    svg(plot, 'desc', { id: 'chart-desc' }, t.changes + ' ' + (result.count ?? '—') + ' · ' + result.changes.join(', '));
    const data = Array.from({ length: cal.possible + 1 }, (_, i) => focus.points.get(cal.start + i));
    const max = Math.max(0, ...data.flatMap(row => row.rates.filter(v => v !== null))) || 1;
    const step = tickStep(max);
    const steps = Math.ceil(max / step);
    const high = step * steps;
    const tick = new Intl.NumberFormat(locale, { maximumSignificantDigits: 4, useGrouping: false });
    const ticks = rank ? [1, 2] : Array.from({ length: steps + 1 }, (_, i) => i * step);
    const left = Math.max(21, ...ticks.map(v => 12 + 7 * tick.format(v).length));
    const right = width - 17, top = rank ? 25 : 11, bottom = height - (rank ? 46 : 29);
    const x = y => left + (right - left) * (y - cal.start) / cal.possible;
    const y = v => rank ? top + (v - 1) * (bottom - top) : bottom - (bottom - top) * v / high;
    const value = (row, i) => rank ? (row.leader === null ? null : row.leader === i ? 1 : 2) : row.rates[i];
    for (const v of ticks) {
      svg(plot, 'line', { class: 'axis-rule', x1: left, x2: right, y1: y(v), y2: y(v) });
      svg(plot, 'text', { x: left - 9, y: y(v) + 4, 'text-anchor': 'end' }, tick.format(v));
    }
    const count = Math.min(cal.possible, Math.max(1, Math.floor((right - left) / 66)));
    for (let i = 0; i <= count; i++) {
      const at = cal.start + Math.round(i * cal.possible / count);
      svg(plot, 'text', { x: x(at), y: height - 5, 'text-anchor': 'middle' }, at);
    }
    for (const yr of cal.blocked.keys()) {
      const l = Math.max(left, x(yr - .5)), r = Math.min(right, x(yr + .5));
      svg(plot, 'rect', { x: l, y: top - 5, width: r - l, height: bottom - top + 10, fill: '#c0d4ed', opacity: .12 });
    }
    // Animate a reveal only. The line vertices, hit regions and readouts are annual observations.
    const clip = svg(svg(plot, 'defs', {}), 'clipPath', { id: 'reveal', clipPathUnits: 'userSpaceOnUse' });
    svg(clip, 'rect', { x: 0, y: 0, width, height, class: animate ? 'trace' : '' });
    const marks = svg(plot, 'g', { 'clip-path': 'url(#reveal)' });
    for (const i of [0, 1]) {
      let d = '', previous = false;
      for (const point of data) {
        const v = value(point, i);
        if (v === null) { previous = false; continue; }
        const draw = previous && (!rank || cal.edges.has(point.year));
        d += (draw ? ' L' : ' M') + x(point.year) + ' ' + y(v);
        previous = true;
      }
      if (d) svg(marks, 'path', { class: 'stroke', d, stroke: colors[i], 'stroke-dasharray': i ? '6 4' : 'none' });
      for (const p of data) {
        const v = value(p, i);
        const isolated = rank ? !cal.edges.has(p.year) && !cal.edges.has(p.year + 1) :
          [p.year - 1, p.year + 1].every(k => k < cal.start || k > cal.end || focus.points.get(k)?.rates[i] == null);
        if (v !== null && (isolated || cal.possible <= 14 || result.changes.includes(p.year))) {
          marker(marks, i, x(p.year), y(v), false);
        }
      }
    }
    chart = { x, y, value, left, right, top, bottom, width, cursor: svg(plot, 'g', {}) };
    readYear();
  }

  function readYear() {
    const p = focus.points.get(year);
    $('year').value = year;
    $('picked-year').textContent = year;
    $('values').replaceChildren();
    $('raw-values').replaceChildren();
    const { cursor, x, y, value, top, bottom } = chart;
    cursor.replaceChildren();
    svg(cursor, 'line', { class: 'cursor', x1: x(year), x2: x(year), y1: top - 4, y2: bottom + 6 });
    for (let i = 0; i <= 1; i++) {
      const v = value(p, i);
      if (v !== null) marker(cursor, i, x(year), y(v), true);
      const row = el('div', undefined, 'value');
      const rate = p.rates[i] === null ? '—' : fmt.format(p.rates[i]);
      const rank = p.leader === null ? '—' : (p.leader === i ? '1' : '2');
      const first = t.rank + ' ' + rank;
      const second = rate + (mode === 'rank' ? ' / 10⁶' : '');
      row.append(el('span', undefined, 'marker'), term(focus.terms[i]),
        el('small', mode === 'rank' ? first + ' · ' + second : second + ' · ' + first));
      $('values').append(row);
      stat($('raw-values'), term(focus.terms[i]), p.values[i] ?? t.missing);
    }
    if (focus.counts) stat($('raw-values'), t.total, p.total ?? t.missing);
    $('raw-values').prepend(el('strong', String(year)));
    const reading = $('reading');
    reading.replaceChildren();
    if (p.reason) reading.append(t.unresolved + ' · ' + t[p.reason]);
    else {
      reading.append(t.leader + ' ', term(focus.terms[p.leader]));
      if (cal.blocked.has(year)) reading.append(' · ' + t.excluded);
      else reading.append(' · ' + duration(result.streak.get(year)));
    }
    $('year').setAttribute('aria-valuetext', year + ' · ' + reading.textContent);
  }

  function visit(y) {
    stop();
    year = y;
    readYear();
    reflect();
    $('year').focus({ preventScroll: true });
    $('panel').scrollIntoView({ block: 'center' });
  }
  function stop() {
    if (timer !== undefined) {
      clearInterval(timer);
      timer = undefined;
      $('play').textContent = t.play;
      $('reading').setAttribute('aria-live', 'polite');
      reflect();
    }
  }
  function play() {
    if (timer !== undefined) { stop(); return; }
    if (year === cal.end) year = cal.start;
    $('play').textContent = t.pause;
    $('reading').setAttribute('aria-live', 'off');
    readYear();
    timer = setInterval(() => {
      year++;
      readYear();
      if (year === cal.end) stop();
    }, 460);
  }
  function changeDates() {
    const [start, end] = interval();
    if (!Number.isInteger(start) || !Number.isInteger(end) || start >= end || start < limits[0] || end > limits[1]) {
      $('range-error').replaceChildren(t.range + ' ', numberRun(years(...limits)), ' · ', numberRun(t.from + ' < ' + t.to));
      $('range-error').hidden = false;
      return;
    }
    changeSeries([start, end], true);
  }
  function pointer(event) {
    const px = event.clientX - $('history').getBoundingClientRect().left;
    const ratio = Math.max(0, Math.min(1, (px - chart.left) / (chart.right - chart.left)));
    year = cal.start + Math.round(cal.possible * ratio);
    readYear();
  }

  for (const [id, name] of names) {
    const opt = el('option', name);
    opt.value = id;
    opt.lang = id;
    $('ui').append(opt);
  }
  setLocale();
  changeSeries([Number(args.get('from')), Number(args.get('to'))], true);
  $('ui').addEventListener('change', () => {
    stop();
    locale = $('ui').value;
    setLocale();
    changeSeries([cal.start, cal.end], true);
  });
  $('edition').addEventListener('change', () => {
    edition = $('edition').value;
    changeSeries(null, false);
  });
  $('scope').addEventListener('change', () => {
    scope = $('scope').value;
    changeSeries(null, false);
  });
  for (const a of links) a.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button) return;
    event.preventDefault();
    const shared = scope === 'eight' || scope === 'all';
    lang = a.lang;
    changeSeries(shared ? [cal.start, cal.end] : null, shared);
  });
  for (const input of [$('from'), $('to')]) {
    input.addEventListener('change', changeDates);
    input.addEventListener('keydown', e => { if (e.key === 'Enter') changeDates(); });
  }
  $('reset').addEventListener('click', () => changeSeries(null, true));
  for (const button of modes) button.addEventListener('click', () => {
    mode = button.dataset.mode;
    showChart(true);
    reflect();
  });
  $('year').addEventListener('input', () => {
    stop();
    year = Number($('year').value);
    readYear();
    reflect();
  });
  $('next').addEventListener('click', () => {
    stop();
    year = result.changes.find(y => y > year) ?? result.changes[0];
    readYear();
    reflect();
  });
  $('play').addEventListener('click', play);
  $('history').addEventListener('pointerdown', event => {
    if (event.button !== 0) return;
    stop();
    $('history').setPointerCapture(event.pointerId);
    pointer(event);
  });
  $('history').addEventListener('pointermove', event => {
    if ($('history').hasPointerCapture(event.pointerId)) pointer(event);
  });
  $('history').addEventListener('lostpointercapture', reflect);
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });
  window.addEventListener('pagehide', stop);
  new ResizeObserver(() => {
    if (Math.max(210, Math.round($('chart-area').getBoundingClientRect().width)) !== chart.width) showChart(false);
  }).observe($('chart-area'));
})();
