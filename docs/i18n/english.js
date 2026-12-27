// A changed permutation counts once, however many pairs reversed in that year.
((root, make) => {
  if (typeof module === 'object' && module.exports) module.exports = make(require('./pair-values.js'));
  else make(root.NgramPair).mount(root.NGRAM_ENGLISH);
})(globalThis, pair => {
  'use strict';
  const rosters = { all: [0, 1, 2, 3], direction: [0, 1], spelling: [2, 3] };

  const guidePresets = {
    full: ['full', 'en', 'all', 'rank', 2000],
    direction: ['pair', 'en', 'direction', 'frequency', 2020],
    spelling: ['pair', 'en', 'spelling', 'frequency', 1885],
    regions: ['regions', 'en', 'direction', 'frequency', 2020],
    us: ['regions', 'en-US', 'direction', 'frequency', 2020],
    gb: ['regions', 'en-GB', 'direction', 'frequency', 2020],
  };

  function guidePreset(key) {
    if (!Object.hasOwn(guidePresets, key)) return null;
    const [layer, corpus, roster, mode, year] = guidePresets[key];
    return { layer, corpus, roster, mode, year, start: 1800 };
  }

  function guideLayer({ corpus, roster, mode }, preferred) {
    if (roster === 'all') return corpus === 'en' && mode === 'rank' ? 'full' : null;
    if (roster === 'direction' && (corpus !== 'en' || preferred === 'regions')) return 'regions';
    return corpus === 'en' ? 'pair' : null;
  }

  function rank(row, ids) {
    if (ids.some(id => !row.values[id]?.digits)) return null;
    const sorted = [...ids].sort((i, j) => {
      const order = pair.strictOrder([row.values[i], row.values[j]]);
      return order.length ? (order[0] === 0 ? -1 : 1) : 0;
    });
    for (let i = 1; i < sorted.length; i++) {
      if (!pair.strictOrder([row.values[sorted[i - 1]], row.values[sorted[i]]]).length) return null;
    }
    return sorted;
  }

  function analyze(rows, roster) {
    const ids = rosters[roster];
    const points = rows.map(([year, ...raw]) => {
      const row = { year, raw, values: raw.map(pair.decimal) };
      return { ...row, order: rank(row, ids) };
    });
    let eligible = 0;
    const changes = [], leaders = [];
    for (let k = 1; k < points.length; k++) {
      const a = points[k - 1], b = points[k];
      if (b.year <= a.year) throw new RangeError('Annual observations must increase');
      if (b.year !== a.year + 1 || !a.order || !b.order) continue;
      eligible++;
      if (b.order.some((v, i) => a.order[i] !== v)) changes.push(b.year);
      if (b.order[0] !== a.order[0]) leaders.push(b.year);
    }
    return { points, ids, eligible, changes, leaders };
  }

  function splitChanges(groups) {
    const { eligible, changes } = groups.all;
    if (!eligible) return { total: null, withinPair: null, crossPairOnly: null };
    const pairYears = new Set([...groups.direction.changes, ...groups.spelling.changes]);
    const withinPair = changes.filter(year => pairYears.has(year)).length;
    return { total: changes.length, withinPair, crossPairOnly: changes.length - withinPair };
  }

  function transitions(report, terms, corpus, scope) {
    const columns = ['corpus', 'selection', 'year', ...report.ids.map(id => 'rank_' + terms[id]),
      'leader', 'comparable_to_previous', 'order_changed', 'leader_changed'];
    const lines = [columns.join(',')];
    report.points.forEach((p, i) => {
      const before = report.points[i - 1];
      const ok = before && before.year + 1 === p.year && before.order && p.order;
      const ranks = report.ids.map(id => p.order ? p.order.indexOf(id) + 1 : '');
      lines.push([corpus, scope, p.year, ...ranks, p.order ? terms[p.order[0]] : '',
        i === 0 ? '' : Number(Boolean(ok)), ok ? Number(report.changes.includes(p.year)) : '',
        ok ? Number(report.leaders.includes(p.year)) : ''].join(','));
    });
    return lines.join('\r\n') + '\r\n';
  }

  function mount(data) {
    const $ = id => document.getElementById(id);
    const q = new URLSearchParams(location.search);
    const zh = q.get('ui') === 'zh-CN';
    const say = (en, cn) => zh ? cn : en;
    const quote = i => '‘' + data.terms[i] + '’';
    const colors = ['#1758a8', '#ac3e31', '#007565', '#95520b'];
    const dashes = ['none', '7 3', '3 3', '9 3 2 3'];
    const views = [...document.querySelectorAll('[data-show]')];
    const guideButtons = [...document.querySelectorAll('[data-guide]')];
    const guidePanels = [...document.querySelectorAll('[data-guide-panel]')];
    const initial = guidePreset('full');
    let guide = q.get('guide');
    let at = Number(q.get('year')) || 2020;
    const requestedMode = q.get('mode');
    const requestedPair = ['direction', 'spelling'].includes(q.get('roster'));
    let format = ['rank', 'frequency'].includes(requestedMode) ? requestedMode :
      requestedPair ? 'frequency' : initial.mode;
    let groups, sample, source, start, scope, chart, timer, download;
    if (zh) {
      document.documentElement.lang = 'zh-CN';
      document.title = '四个英文词的排名变化 · Ngram Dynamics';
      for (const node of document.querySelectorAll('[data-zh]')) node.textContent = node.dataset.zh;
      $('seasons').href = 'seasons.html?ui=zh-CN&lang=zh-CN';
      $('locale').lang = 'en';
      $('locale').textContent = 'English';
      $('back').href = 'lab.html?lang=en&ui=zh-CN';
      $('slider').setAttribute('aria-label', '年份');
      $('reading-guide').setAttribute('aria-label', '分步导读');
      $('guide-editions').href = 'lab.html?lang=en&edition=current&scope=three&mode=rank&from=1900&to=2008&year=2008&ui=zh-CN';
    }
    for (const id of ['corpus', 'start', 'roster']) {
      const control = $(id);
      if ([...control.options].some(o => o.value === q.get(id))) control.value = q.get(id);
      control.addEventListener('change', update);
    }

    for (const button of guideButtons) button.addEventListener('click', () => {
      const preset = guidePreset(button.dataset.guide);
      $('corpus').value = preset.corpus;
      $('roster').value = preset.roster;
      $('start').value = preset.start;
      at = preset.year;
      format = preset.mode;
      guide = preset.layer;
      update();
    });

    function tag(parent, name, attrs, text) {
      const node = document.createElementNS('http://www.w3.org/2000/svg', name);
      for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
      if (text !== undefined) node.textContent = text;
      parent.append(node);
      return node;
    }
    function reflect() {
      $('studio').href = 'studio.html?' + new URLSearchParams({ui: zh ? 'zh-CN' : 'en',
        lang: 'en', example: 'english', year: at});
      const args = new URLSearchParams({ ui: zh ? 'zh-CN' : 'en', corpus: source.corpus,
        start, roster: scope, mode: format, year: at });
      guide = guideLayer({ corpus: source.corpus, roster: scope, mode: format }, guide);
      if (guide) args.set('guide', guide);
      for (const panel of guidePanels) panel.hidden = panel.dataset.guidePanel !== guide;
      for (const button of guideButtons) {
        const preset = guidePreset(button.dataset.guide);
        const active = preset.layer === guide && (button.parentElement.classList.contains('guide-steps') ||
          (preset.corpus === source.corpus && preset.roster === scope));
        button.setAttribute('aria-pressed', String(active));
      }
      try { history.replaceState(null, '', '?' + args + location.hash); }
      catch { /* Local reading also works in file viewers that block replaceState. */ }
      args.set('ui', zh ? 'en' : 'zh-CN');
      $('locale').href = '?' + args;
    }
    function eventList(title, roster, event, selectedMode) {
      const line = document.createElement('div');
      line.className = 'event-line';
      const name = document.createElement('strong');
      const group = groups[roster], list = group[event];
      name.textContent = title + ' · ' + (group.eligible ? list.length : '—');
      const body = document.createElement('div');
      if (!list.length) body.textContent = say('No reversal in this window', '本时段没有换位');
      for (const y of list) {
        const button = document.createElement('button');
        button.type = 'button';
        button.dataset.year = y;
        button.dataset.roster = roster;
        button.textContent = y;
        button.addEventListener('click', () => {
          $('roster').value = roster;
          format = selectedMode;
          at = y;
          update();
          $('slider').focus({ preventScroll: true });
          $('chart').scrollIntoView({ block: 'start' });
        });
        body.append(button);
      }
      line.append(name, body);
      $('events').append(line);
    }

    function update() {
      stop();
      scope = $('roster').value;
      start = Number($('start').value);
      source = data.series.find(s => s.corpus === $('corpus').value);
      const rows = source.rows.filter(row => row[0] >= start);
      groups = Object.fromEntries(Object.keys(rosters).map(k => [k, analyze(rows, k)]));
      sample = groups[scope];
      if (!Number.isInteger(at) || at < start || at > source.end) at = 2020;
      $('slider').min = start;
      $('slider').max = source.end;
      $('steps').textContent = sample.eligible;
      $('swaps').textContent = sample.eligible ? sample.changes.length : '—';
      $('winners').textContent = sample.eligible ? sample.leaders.length : '—';
      $('change').disabled = !sample.changes.length;
      if (download) URL.revokeObjectURL(download);
      download = URL.createObjectURL(new Blob([transitions(sample, data.terms, source.corpus, scope)],
        { type: 'text/csv;charset=utf-8' }));
      $('transition-csv').href = download;
      $('transition-csv').download = [source.corpus, scope, start, source.end, 'ranks'].join('-') + '.csv';
      $('official').href = 'https://books.google.com/ngrams/graph?' + new URLSearchParams({
        content: sample.ids.map(i => data.terms[i]).join(','), year_start: start, year_end: source.end,
        corpus: source.corpus, smoothing: 0
      });
      $('selected-source').textContent = $('corpus').selectedOptions[0].textContent + ' · ' + start + '–' + source.end;

      const breakdown = $('rank-breakdown');
      breakdown.hidden = scope !== 'all';
      if (!breakdown.hidden) {
        const { total, withinPair, crossPairOnly } = splitChanges(groups);
        breakdown.textContent = total === null
          ? say('No adjacent years have a complete four-word ranking to compare in this window.',
            '本时段没有相邻两年都能排出四词完整名次，无法比较。')
          : say('The four-word ranking changed ' + total + (total === 1 ? ' time. ' : ' times. ') +
            'Within-pair reversals occurred in ' + withinPair + ' of those transitions. ' +
            'Crossings between words from different pairs alone account for ' + crossPairOnly + '.',
            '四词排序共改变 ' + total + ' 次。其中 ' + withinPair +
            ' 次至少有一组词在组内换位，另外 ' + crossPairOnly + ' 次只有不同组的词交叉。');
      }
      $('events').replaceChildren();
      eventList(quote(0) + ' / ' + quote(1), 'direction', 'changes', 'frequency');
      eventList(quote(2) + ' / ' + quote(3), 'spelling', 'changes', 'frequency');
      eventList(say('Four-word leader', '四词首位更替'), 'all', 'leaders', 'rank');
      eventList(say('Any rank changed', '四词排序改变'), 'all', 'changes', 'rank');
      const record = $('record');
      record.replaceChildren();
      const a = document.createElement('a');
      a.href = source.source.request_url;
      a.textContent = source.corpus + ' · ' + source.source.retrieved_utc + ' ↗';
      const digest = document.createElement('code');
      digest.textContent = 'SHA-256  ' + source.source.raw_sha256;
      record.append(a, document.createElement('br'), digest);
      $('workspace').hidden = false;
      $('unavailable').hidden = true;
      draw(true);
      reflect();
    }

    function draw(animate) {
      const plot = $('lines');
      plot.replaceChildren();
      const rankMode = format === 'rank';
      for (const button of views) button.setAttribute('aria-pressed', String(button.dataset.show === format));
      $('measure').textContent = (rankMode ? say('Rank', '排名') : say('Annual frequency (%)', '年度频率（%）')) +
        say(' · case-sensitive · smoothing 0', ' · 区分大小写 · 平滑为 0');
      const width = Math.max(214, Math.round($('plot-area').getBoundingClientRect().width));
      const mobile = width < 480;
      const height = Math.round(Math.min(400, Math.max(mobile ? 272 : 300, width * .35)));
      plot.setAttribute('viewBox', '0 0 ' + width + ' ' + height);
      plot.style.height = height + 'px';
      const left = rankMode ? 20 : mobile ? 43 : 65, right = width - (mobile ? 67 : 90);
      const top = 21, bottom = height - 32;
      const x = year => left + (right - left) * (year - start) / (source.end - start);
      const rate = (row, i) => row.values[i].value / 1e4;
      const maximum = Math.max(...sample.points.flatMap(p => sample.ids.map(i => rate(p, i))));
      const power = 10 ** Math.floor(Math.log10(maximum / 5));
      const step = [1, 2, 2.5, 5, 10].find(k => k * power >= maximum / 5) * power;
      const steps = Math.ceil(maximum / step), max = steps * step;
      const y = v => rankMode ? top + (bottom - top) * (v - 1) / (sample.ids.length - 1) :
        bottom - (bottom - top) * v / max;
      const get = (row, i) => y(rankMode ? row.order.indexOf(i) + 1 : rate(row, i));
      const label = $('selected-source').textContent + ' · ' + $('measure').textContent;
      tag(plot, 'title', { id: 'title' }, label);
      tag(plot, 'desc', { id: 'desc' }, sample.ids.map(quote).join(' / ') + ' · ' +
        say('Rank changes', '排序改变') + ' ' + sample.changes.length);
      const ticks = rankMode ? sample.ids.map((_, i) => i + 1) : Array.from({ length: steps + 1 }, (_, i) => step * i);
      const digits = Math.max(3, -Math.floor(Math.log10(step)) + (String(step / power).startsWith('2.5') ? 1 : 0));
      for (const v of ticks) {
        tag(plot, 'line', { x1: left, x2: right, y1: y(v), y2: y(v), stroke: '#dce6ef' });
        tag(plot, 'text', { x: left - 7, y: y(v) + 4, 'text-anchor': 'end' },
          rankMode ? v : v.toFixed(digits) + (mobile ? '' : '%'));
      }
      const spacing = (right - left) / (source.end - start);
      const period = [10, 20, 25, 50, 100, 200].find(n => n * spacing >= 50) || 200;
      for (let year = start; year <= source.end; year += period) {
        if (year > start && x(source.end) - x(year) < 40) break;
        tag(plot, 'text', { x: x(year), y: height - 8, 'text-anchor': 'middle' }, year);
      }
      tag(plot, 'text', { x: right, y: height - 8, 'text-anchor': 'middle' }, source.end);
      const clip = tag(tag(plot, 'defs', {}), 'clipPath', { id: 'reveal-english' });
      tag(clip, 'rect', { width, height, class: animate ? 'ink' : '' });
      const group = tag(plot, 'g', { 'clip-path': 'url(#reveal-english)' });
      for (const i of sample.ids) {
        const d = sample.points.map((row, j) => (j ? 'L' : 'M') + x(row.year) + ' ' + get(row, i)).join(' ');
        tag(group, 'path', { d, fill: 'none', stroke: colors[i], 'stroke-width': mobile ? 1.65 : 2.05,
          'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'stroke-dasharray': dashes[i] });
      }
      // Direct labels follow the final rank. Keep neighbouring labels apart even at a near tie.
      const last = sample.points.at(-1);
      const endpoints = last.order.map(i => get(last, i));
      const levels = [...endpoints];
      for (let i = 1; i < levels.length; i++) levels[i] = Math.max(levels[i], levels[i - 1] + 19);
      levels[levels.length - 1] = Math.min(levels.at(-1), bottom);
      for (let i = levels.length - 2; i >= 0; i--) levels[i] = Math.min(levels[i], levels[i + 1] - 19);
      last.order.forEach((i, n) => {
        const dx = mobile ? 8 : 14;
        tag(plot, 'line', { x1: right, y1: endpoints[n], x2: right + dx, y2: levels[n], stroke: colors[i] });
        tag(plot, 'text', { class: 'end-label', color: colors[i], x: right + dx + 2, y: levels[n] + 4 }, quote(i));
      });
      chart = { left, right, top, bottom, width, get, x, cursor: tag(plot, 'g', {}) };
      read();
    }

    function read() {
      const { cursor, x, top, bottom, get } = chart;
      cursor.replaceChildren();
      const row = sample.points[at - start];
      tag(cursor, 'line', { x1: x(at), x2: x(at), y1: top - 9, y2: bottom + 3, stroke: '#526f8b', 'stroke-dasharray': '3 4' });
      $('slider').value = at;
      $('at').textContent = at;
      $('order-year').replaceChildren();
      row.order.forEach((id, i) => {
        tag(cursor, 'circle', { cx: x(at), cy: get(row, id), r: 4, stroke: 'white', fill: colors[id], 'stroke-width': 1.3 });
        const value = document.createElement('div');
        value.className = 'annual';
        value.dataset.term = data.terms[id];
        value.title = row.raw[id];
        const number = document.createElement('b');
        number.textContent = i + 1;
        const form = document.createElement('strong');
        form.textContent = quote(id);
        form.style.color = colors[id];
        const fraction = document.createElement('small');
        fraction.textContent = (row.values[id].value / 1e4).toFixed(6) + '%';
        value.append(number, form, fraction);
        $('order-year').append(value);
      });
      const previous = sample.points[at - start - 1];
      const movements = [];
      if (previous) {
        row.order.forEach((id, i) => {
          const last = previous.order.indexOf(id);
          if (last !== i) movements.push(quote(id) + ' ' + (last + 1) + ' → ' + (i + 1));
        });
      }
      $('transition').textContent = previous ? (at - 1) + ' → ' + at + '　' +
        (movements.join('　') || say('Order unchanged', '排序未变')) : say('First year of this window', '本时段的第一年');
      for (const button of $('events').querySelectorAll('button')) {
        button.setAttribute('aria-pressed', String(Number(button.dataset.year) === at && button.dataset.roster === scope));
      }
    }
    function stop() {
      if (!timer) return;
      clearInterval(timer);
      timer = undefined;
      $('play-years').textContent = say('Play', '播放');
      $('order-year').setAttribute('aria-live', 'polite');
      reflect();
    }
    function select(value) {
      at = Math.min(source.end, Math.max(start, value));
      read();
    }
    $('slider').addEventListener('input', () => { stop(); select(Number($('slider').value)); reflect(); });
    $('change').addEventListener('click', () => {
      stop();
      select(sample.changes.find(y => y > at) ?? sample.changes[0]);
      reflect();
    });
    $('play-years').addEventListener('click', () => {
      if (timer) { stop(); return; }
      $('play-years').textContent = say('Pause', '暂停');
      $('order-year').setAttribute('aria-live', 'off');
      if (at === source.end) select(start);
      timer = setInterval(() => {
        select(at + 1);
        if (at === source.end) stop();
      }, 380);
    });
    for (const button of views) button.addEventListener('click', () => {
      format = button.dataset.show;
      draw(true);
      reflect();
    });
    function pick(event) {
      const px = event.clientX - $('lines').getBoundingClientRect().left;
      const ratio = (px - chart.left) / (chart.right - chart.left);
      select(start + Math.round((source.end - start) * ratio));
    }
    $('lines').addEventListener('pointerdown', event => {
      if (event.button) return;
      stop();
      $('lines').setPointerCapture(event.pointerId);
      pick(event);
    });
    $('lines').addEventListener('pointermove', event => {
      if ($('lines').hasPointerCapture(event.pointerId)) pick(event);
    });
    $('lines').addEventListener('lostpointercapture', reflect);
    document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });
    window.addEventListener('pagehide', stop);
    update();
    new ResizeObserver(() => {
      if (Math.max(214, Math.round($('plot-area').getBoundingClientRect().width)) !== chart.width) draw(false);
    }).observe($('plot-area'));
  }

  return { analyze, splitChanges, transitions, guidePreset, guideLayer, mount };
});
