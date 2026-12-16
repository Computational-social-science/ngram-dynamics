(() => {
  'use strict';

  const data = window.NGRAM_EXAMPLE;
  if (!data?.rows.length) return;

  const { forms, rows } = data;
  const observations = new Map(rows.map(row => [row.year, row]));
  const formIndices = forms.map((_, index) => index);
  const colors = ['#096987', '#b34c1a', '#237454'];
  const dashes = ['', '8 5', '1 5'];
  const fullStart = rows[0].year;
  const fullEnd = rows.at(-1).year;
  const explorer = document.getElementById('explore');
  const charts = {
    rank: { svg: document.getElementById('plot'), panel: document.getElementById('rankPanel') },
    frequency: { svg: document.getElementById('rawPlot'), panel: document.getElementById('rawPanel') }
  };
  const slider = document.getElementById('year');
  const zeros = document.getElementById('zeros');
  const play = document.getElementById('play');
  const previous = document.getElementById('previous');
  const next = document.getElementById('next');
  const orderBody = document.getElementById('order');
  const windowButtons = document.querySelectorAll('[data-window]');
  const modeButtons = document.querySelectorAll('[data-mode]');
  const depthButtons = document.querySelectorAll('[data-depth]');
  const svgNamespace = 'http://www.w3.org/2000/svg';
  let start = 1955;
  let end = 1964;
  let selected = 1960;
  let mode = 'both';
  let depth = 3;
  let playback = null;
  let changeYears = [];

  function write(id, value) {
    document.getElementById(id).textContent = value;
  }

  function orderAt(year) {
    const observation = observations.get(year);
    return (zeros.checked ? observation?.observed : observation?.positive) ?? [];
  }

  function fractionAt(year, form) {
    const value = observations.get(year)?.values[form];
    return value == null ? null : Number(value) * 1e9;
  }

  function plotValue(kind, year, form) {
    if (kind === 'frequency') return fractionAt(year, form);
    const rank = orderAt(year).indexOf(form) + 1;
    return rank > 0 && rank <= depth ? rank : null;
  }

  function addSvg(parent, tag, attrs, content) {
    const element = document.createElementNS(svgNamespace, tag);
    for (const [name, value] of Object.entries(attrs)) element.setAttribute(name, value);
    if (content !== undefined) element.textContent = content;
    parent.append(element);
    return element;
  }

  function marker(parent, form, x, y, size, description, active = false) {
    const attributes = {
      fill: colors[form],
      stroke: 'white',
      'stroke-width': active ? 1.6 : 0.8
    };
    let point;
    if (form === 0) {
      point = addSvg(parent, 'circle', { ...attributes, cx: x, cy: y, r: size });
    } else if (form === 1) {
      const points = [`${x},${y - size}`, `${x + size},${y}`, `${x},${y + size}`, `${x - size},${y}`];
      point = addSvg(parent, 'polygon', { ...attributes, points: points.join(' ') });
    } else {
      point = addSvg(parent, 'rect', {
        ...attributes, x: x - size, y: y - size, width: size * 2, height: size * 2
      });
    }
    addSvg(point, 'title', {}, description);
  }

  function pointDescription(kind, year, form, value) {
    if (kind === 'rank') return `${year} · ${forms[form]} · Rank ${value}`;
    return `${year} · ${forms[form]} · Viewer fraction ${observations.get(year).values[form]}`;
  }

  function axisLabel(parent, x, y, label, anchor) {
    return addSvg(parent, 'text', {
      x, y, 'text-anchor': anchor, 'font-size': 12, fill: '#53636b'
    }, label);
  }

  function regularStep(target, preferred) {
    const power = 10 ** Math.floor(Math.log10(target));
    return (preferred.find(step => step >= target / power) ?? 10) * power;
  }

  function drawChart(kind) {
    const panel = charts[kind];
    if (panel.panel.hidden) return;
    const chart = panel.svg;
    const bounds = chart.getBoundingClientRect();
    const width = Math.max(1, bounds.width || chart.parentElement.clientWidth);
    const height = bounds.height || (mode === 'both' ? 165 : 250);
    const showYears = mode !== 'both' || kind === 'rank';
    const left = 42;
    const right = Math.max(left + 1, width - 22);
    const top = 14;
    const bottom = height - (showYears ? 29 : 13);
    const years = Array.from({ length: end - start + 1 }, (_, index) => start + index);
    const series = formIndices.map(form => years.map(year => plotValue(kind, year, form)));
    const x = year => left + (year - start) / (end - start) * (right - left);
    let y;
    let yTicks;
    if (kind === 'rank') {
      yTicks = Array.from({ length: depth }, (_, index) => index + 1);
      y = depth === 1
        ? () => (top + bottom) / 2
        : rank => top + (rank - 1) / (depth - 1) * (bottom - top - 13);
    } else {
      const maximum = Math.max(...series.flat().filter(value => value !== null), 0) || 1;
      const step = regularStep(maximum / 4, [1, 2, 2.5, 5, 10]);
      const tickCount = Math.ceil(maximum / step);
      yTicks = Array.from({ length: tickCount + 1 }, (_, index) => Number((index * step).toPrecision(12)));
      y = value => bottom - (value / (tickCount * step)) * (bottom - top);
    }

    chart.setAttribute('viewBox', `0 0 ${width} ${height}`);
    chart.setAttribute('preserveAspectRatio', 'none');
    chart.replaceChildren();
    const grid = addSvg(chart, 'g', { 'aria-hidden': 'true' });
    for (const tick of yTicks) {
      addSvg(grid, 'line', { x1: left, x2: right, y1: y(tick), y2: y(tick), stroke: '#dce4e4' });
      axisLabel(grid, left - 9, y(tick) + 4, tick, 'end');
    }
    addSvg(grid, 'line', { x1: left, x2: right, y1: bottom, y2: bottom, stroke: '#c2cbce' });
    const tickStep = (right - left) / (end - start) >= 35
      ? 1
      : regularStep((end - start) * 57 / (right - left), [1, 2, 2.5, 5, 10]);
    const xTicks = [start];
    for (const year of years.slice(1, -1)) {
      if (year % tickStep === 0 && x(year) - x(xTicks.at(-1)) >= 35 && right - x(year) >= 35) {
        xTicks.push(year);
      }
    }
    xTicks.push(end);
    for (const year of xTicks) {
      addSvg(grid, 'line', { x1: x(year), x2: x(year), y1: bottom, y2: bottom + 5, stroke: '#a6b4b9' });
      if (showYears) axisLabel(grid, x(year), bottom + 20, year, 'middle');
    }

    const cursor = addSvg(chart, 'line', {
      y1: top - 8, y2: bottom, stroke: '#76888e', 'stroke-width': 1.1, 'aria-hidden': 'true'
    });
    const points = [];
    const markEachYear = start === 1955 && end === 1964;
    for (const form of formIndices) {
      const values = series[form];
      const commands = [];
      for (const [index, value] of values.entries()) {
        if (value === null) continue;
        const year = years[index];
        const px = x(year);
        const py = y(value);
        const isolated = values[index - 1] == null && values[index + 1] == null;
        if (!isolated) {
          commands.push(`${values[index - 1] == null ? 'M' : 'L'}${px.toFixed(2)},${py.toFixed(2)}`);
        }
        if (isolated || markEachYear) points.push({ form, year, px, py, value, isolated });
      }
      if (commands.length) {
        addSvg(chart, 'path', {
          d: commands.join(' '), fill: 'none', stroke: colors[form], 'stroke-width': 2.6,
          'stroke-dasharray': dashes[form], 'stroke-linecap': 'round', 'stroke-linejoin': 'round'
        });
      }
    }
    for (const { form, year, px, py, value, isolated } of points) {
      marker(chart, form, px, py, isolated ? 4.6 : 3.3, pointDescription(kind, year, form, value));
    }
    const selection = addSvg(chart, 'g', {});
    panel.geometry = { width, left, right, x, y, cursor, selection };
  }

  function drawSelection() {
    for (const [kind, panel] of Object.entries(charts)) {
      if (panel.panel.hidden || !panel.geometry) continue;
      const { x, y, cursor, selection } = panel.geometry;
      const px = x(selected);
      cursor.setAttribute('x1', px);
      cursor.setAttribute('x2', px);
      selection.replaceChildren();
      const values = formIndices.map(form => plotValue(kind, selected, form));
      for (const [form, value] of values.entries()) {
        if (value === null) continue;
        const overlapsLater = values.some((other, index) => index > form && other !== null && Math.abs(y(value) - y(other)) < 4);
        const size = overlapsLater ? 10 - form * 2 : 5.5;
        marker(selection, form, px, y(value), size, pointDescription(kind, selected, form, value), true);
      }
    }
  }

  function drawCharts() {
    drawChart('frequency');
    drawChart('rank');
    drawSelection();
  }

  function updateWindow() {
    changeYears = [];
    let ranked = 0;
    let comparisons = 0;
    let flux = 0;
    let prior = [];
    for (let year = start; year <= end; year++) {
      const order = orderAt(year);
      if (order.length) ranked++;
      if (prior.length && order.length) {
        comparisons++;
        if (prior[0] !== order[0]) changeYears.push(year);
        const currentList = order.slice(0, depth);
        flux += prior.slice(0, depth).filter(form => !currentList.includes(form)).length / depth;
      }
      prior = order;
    }
    write('changes', changeYears.length);
    write('comparisons', comparisons);
    write('flux', comparisons ? `${Number((100 * flux / comparisons).toFixed(1))}%` : '—');
    write('coverage', `${ranked} of ${end - start + 1} years ranked`);
    explorer.dataset.view = mode;
    charts.rank.panel.hidden = mode === 'frequency';
    charts.frequency.panel.hidden = mode === 'rank';

    for (const button of windowButtons) button.setAttribute('aria-pressed', String(button.dataset.window === `${start}:${end}`));
    for (const button of modeButtons) button.setAttribute('aria-pressed', String(button.dataset.mode === mode));
    for (const button of depthButtons) button.setAttribute('aria-pressed', String(Number(button.dataset.depth) === depth));
    drawCharts();
    select(selected);
  }

  function movementText(order) {
    const row = observations.get(selected);
    if (!order.length) {
      if (!row || row.values.some(value => value == null)) return `Rank unresolved in ${selected}. A Viewer fraction is missing.`;
      if (!zeros.checked && row.values.some(value => Number(value) === 0)) return `Rank unresolved in ${selected}. At least one measured fraction is zero.`;
      return `Rank unresolved in ${selected}. Two or more Viewer fractions are tied.`;
    }

    if (selected === start) return `First year in this window. Move forward to compare with ${selected}.`;
    const prior = orderAt(selected - 1);
    if (!prior.length) return `No ranked prior year is available for ${selected}.`;
    const changes = order.map((form, index) => ({ form, rank: index + 1, before: prior.indexOf(form) + 1 }))
      .filter(({ rank, before }) => rank !== before)
      .map(({ form, rank, before }) => `${forms[form]} ${before} → ${rank}`);
    if (prior[0] !== order[0]) {
      return `${selected - 1} → ${selected} · ${forms[order[0]]} overtook ${forms[prior[0]]}.`;
    }
    return changes.length
      ? `${selected - 1} → ${selected} · ${changes.join(' · ')}`
      : `Ranks unchanged since ${selected - 1}.`;
  }

  function drawTable(order) {
    const values = observations.get(selected)?.values ?? [];
    const orderedForms = [...order, ...formIndices.filter(form => !order.includes(form))];
    const tableRows = orderedForms.map((form, index) => {
      const row = document.createElement('tr');
      if (depth === 1 && (index >= depth || index >= order.length)) row.classList.add('outside');
      const rank = row.insertCell();
      rank.textContent = index < order.length ? index + 1 : '—';
      const name = row.insertCell();
      const symbol = document.createElement('i');
      symbol.classList.add('symbol', `s${form}`);
      symbol.setAttribute('aria-hidden', 'true');
      name.append(symbol, forms[form]);
      const frequency = row.insertCell();
      const value = fractionAt(selected, form);
      frequency.textContent = value === null ? '—' : value.toFixed(2);
      if (value !== null) frequency.title = values[form];
      return row;
    });
    orderBody.replaceChildren(...tableRows);
  }

  function select(year) {
    selected = Math.max(start, Math.min(end, year));
    slider.value = selected;
    slider.setAttribute('aria-valuetext', String(selected));
    write('picked', selected);
    const order = orderAt(selected);
    drawTable(order);
    write('movement', movementText(order));
    previous.disabled = !changeYears.some(change => change < selected);
    next.disabled = !changeYears.some(change => change > selected);
    drawSelection();
  }

  function setWindow(first, last, year = selected) {
    start = first;
    end = last;
    slider.min = start;
    slider.max = end;
    selected = Math.max(start, Math.min(end, year));
    updateWindow();
  }

  function stopPlayback() {
    if (playback === null) return;
    window.clearInterval(playback);
    playback = null;
    play.textContent = 'Play';
  }

  function onControl(control, event, action) {
    control.addEventListener(event, () => {
      stopPlayback();
      action();
    });
  }

  for (const button of windowButtons) {
    onControl(button, 'click', () => setWindow(...button.dataset.window.split(':').map(Number)));
  }
  for (const button of modeButtons) {
    onControl(button, 'click', () => {
      mode = button.dataset.mode;
      updateWindow();
    });
  }
  for (const button of depthButtons) {
    onControl(button, 'click', () => {
      depth = Number(button.dataset.depth);
      updateWindow();
    });
  }
  onControl(zeros, 'change', updateWindow);
  onControl(slider, 'input', () => select(Number(slider.value)));
  onControl(previous, 'click', () => {
    const year = changeYears.findLast(change => change < selected);
    if (year !== undefined) select(year);
  });
  onControl(next, 'click', () => {
    const year = changeYears.find(change => change > selected);
    if (year !== undefined) select(year);
  });
  onControl(document.getElementById('swap'), 'click', () => select(selected === 1960 ? 1959 : 1960));
  onControl(document.getElementById('latest'), 'click', () => setWindow(fullStart, fullEnd, fullEnd));

  play.addEventListener('click', () => {
    if (playback !== null) {
      stopPlayback();
      return;
    }
    if (selected === end) select(start);
    play.textContent = 'Pause';
    playback = window.setInterval(() => {
      select(selected + 1);
      if (selected === end) stopPlayback();
    }, 850);
  });

  function selectFromPointer(event, { svg: chart, geometry }) {
    if (!geometry) return;
    const bounds = chart.getBoundingClientRect();
    const { width, left, right } = geometry;
    const px = (event.clientX - bounds.left) / bounds.width * width;
    if (!Number.isFinite(px) || px < left - 8 || px > right + 8) return;
    stopPlayback();
    const year = Math.round(start + (px - left) / (right - left) * (end - start));
    if (year !== selected) select(year);
  }

  for (const panel of Object.values(charts)) {
    panel.svg.addEventListener('pointermove', event => {
      if (event.pointerType === 'mouse' || event.buttons === 1) selectFromPointer(event, panel);
    });
    panel.svg.addEventListener('pointerdown', event => selectFromPointer(event, panel));
  }
  window.addEventListener('resize', drawCharts);
  if ('ResizeObserver' in window) {
    const observer = new ResizeObserver(drawCharts);
    for (const panel of Object.values(charts)) observer.observe(panel.svg);
  }
  setWindow(1955, 1964);
})();
