(() => {
  'use strict';

  const explorer = document.querySelector('#explore.guide-explorer');
  if (!explorer) return;
  const find = id => explorer.querySelector('#' + id);
  const interactive = find('guide-interactive');
  const namespace = 'http://www.w3.org/2000/svg';
  const colors = ['#096987', '#b34c1a'];
  const forms = [0, 1];

  function decimal(text) {
    if (text === null || text === '') return null;
    const match = typeof text === 'string' && /^(\d*)(?:\.(\d*))?(?:e([+-]?\d+))?$/i.exec(text);
    if (!match || !(match[1] || match[2]) || Math.abs(Number(match[3] || 0)) > 300) {
      throw new TypeError('Invalid archived decimal fraction');
    }
    const whole = match[1];
    const rawDigits = whole + (match[2] || '');
    const first = rawDigits.search(/[1-9]/);
    if (first < 0) return { value: 0, digits: '', position: 0, display: '0' };
    const digits = rawDigits.slice(first).replace(/0+$/, '');
    const position = whole.length + Number(match[3] || 0) - first;
    if (position > 1 || (position === 1 && digits !== '1')) throw new RangeError('Fraction exceeds one');
    const point = position + 6;
    let display;
    if (point <= 0) display = '0.' + '0'.repeat(-point) + digits;
    else if (point >= digits.length) display = digits + '0'.repeat(point - digits.length);
    else display = digits.slice(0, point) + '.' + digits.slice(point);
    return { value: Number(text) * 1e6, digits, position, display };
  }

  function strictOrder(values) {
    const [a, b] = values;
    if (!a?.digits || !b?.digits) return [];
    if (a.position !== b.position) return a.position > b.position ? forms : [1, 0];
    if (a.digits === b.digits) return [];
    return a.digits > b.digits ? forms : [1, 0];
  }

  function element(parent, tag, attributes, text) {
    const node = document.createElementNS(namespace, tag);
    for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
    if (text !== undefined) node.textContent = text;
    parent.append(node);
    return node;
  }

  function niceStep(target) {
    const scale = 10 ** Math.floor(Math.log10(target));
    return [1, 2, 2.5, 5, 10].find(value => value >= target / scale) * scale;
  }

  function load() {
    const model = JSON.parse(find('guide-explorer-model').textContent);
    const { terms, rows, focus, selected } = model;
    if (!Array.isArray(terms) || terms.length !== 2 || terms[0] === terms[1] ||
        terms.some(term => typeof term !== 'string' || !term)) throw new TypeError('Expected two forms');
    if (!Array.isArray(rows) || rows.length < 2 || !Array.isArray(focus) || focus.length !== 2 ||
        !Number.isInteger(selected)) throw new TypeError('Invalid calendar');
    const observations = new Map();
    let previous = -Infinity;
    for (const row of rows) {
      if (!Number.isInteger(row.year) || row.year <= previous || row.values?.length !== 2) {
        throw new TypeError('Invalid annual record');
      }
      const values = row.values.map(decimal);
      observations.set(row.year, { values, order: strictOrder(values) });
      previous = row.year;
    }
    const full = [rows[0].year, rows.at(-1).year];
    if (!focus.every(Number.isInteger) || focus[0] >= focus[1] ||
        focus[0] < full[0] || focus[1] > full[1] || full[1] - full[0] > 1000) {
      throw new RangeError('Invalid calendar window');
    }
    return { ...model, observations, full };
  }

  function start(model) {
    const { lang, labels, terms, observations, focus, full } = model;
    const windows = { focus, full };
    const modeButtons = [...explorer.querySelectorAll('[data-mode]')];
    const windowButtons = [...explorer.querySelectorAll('[data-window]')];
    const charts = [
      { kind: 'frequency', svg: find('rawPlot'), panel: find('rawPanel') },
      { kind: 'rank', svg: find('plot'), panel: find('rankPanel') }
    ];
    const slider = find('year');
    const play = find('play');
    const previous = find('previous');
    const next = find('next');
    const movement = find('movement');
    const readout = find('order');
    const number = new Intl.NumberFormat(lang, { maximumSignificantDigits: 5, useGrouping: false });
    const separator = number.formatToParts(1.2).find(part => part.type === 'decimal')?.value || '.';
    const digits = ['de', 'fr', 'it'].includes(lang) ? 3 : 2;
    const rounded = new Intl.NumberFormat(lang, { minimumFractionDigits: digits, maximumFractionDigits: digits, useGrouping: false });
    let [firstYear, lastYear] = focus;
    let selected = model.selected;
    let windowName = 'focus';
    let mode = 'both';
    let changeYears = [];
    let timer;
    let frame;
    let visible = true;

    const orderAt = year => observations.get(year)?.order || [];
    const fractionAt = (year, form) => observations.get(year)?.values[form];
    const quote = term => '‘' + term + '’';
    const displayed = value => value ? value.display.replace('.', separator) : '—';
    const plotValue = (kind, year, form) => {
      if (kind === 'frequency') return fractionAt(year, form)?.value ?? null;
      const rank = orderAt(year).indexOf(form);
      return rank < 0 ? null : rank + 1;
    };

    function marker(parent, form, size) {
      const attrs = { fill: colors[form], stroke: 'white', 'stroke-width': 1.6 };
      return form === 0
        ? element(parent, 'circle', { ...attrs, r: size })
        : element(parent, 'path', { ...attrs, d: 'M0,-' + size + ' L' + size + ',0 0,' + size + ' -' + size + ',0 Z' });
    }

    function draw(chart) {
      if (chart.panel.hidden) return;
      const { svg, kind } = chart;
      const width = svg.getBoundingClientRect().width;
      const height = svg.getBoundingClientRect().height;
      if (width < 120 || height < 70) return;
      const showYears = mode !== 'both' || kind === 'rank';
      const left = width < 360 ? 43 : 49;
      const right = width - 20;
      const top = 15;
      const bottom = height - (showYears ? 28 : 11);
      const years = Array.from({ length: lastYear - firstYear + 1 }, (_, index) => firstYear + index);
      const series = forms.map(form => years.map(year => plotValue(kind, year, form)));
      const x = year => left + (year - firstYear) / (lastYear - firstYear) * (right - left);
      let y, ticks;
      if (kind === 'rank') {
        ticks = [1, 2];
        y = rank => top + 9 + (rank - 1) * (bottom - top - 22);
      } else {
        const peak = Math.max(0, ...series.flat().filter(value => value !== null)) || 1;
        const step = niceStep(peak / 4);
        const count = Math.ceil(peak / step);
        ticks = Array.from({ length: count + 1 }, (_, index) => index * step);
        y = value => bottom - value / (step * count) * (bottom - top);
      }

      svg.setAttribute('viewBox', '0 0 ' + width + ' ' + height);
      svg.replaceChildren();
      const grid = element(svg, 'g', { 'aria-hidden': 'true', class: 'guide-grid' });
      for (const tick of ticks) {
        element(grid, 'line', { x1: left, x2: right, y1: y(tick), y2: y(tick) });
        element(grid, 'text', { x: left - 8, y: y(tick) + 4, 'text-anchor': 'end' }, number.format(tick));
      }
      element(grid, 'line', { class: 'guide-baseline', x1: left, x2: right, y1: bottom, y2: bottom });
      if (showYears) {
        const interval = niceStep((lastYear - firstYear) * 55 / (right - left));
        const calendar = [firstYear];
        for (const year of years.slice(1, -1)) {
          if (year % interval === 0 && x(year) - x(calendar.at(-1)) >= 34 && right - x(year) >= 34) calendar.push(year);
        }
        calendar.push(lastYear);
        for (const year of calendar) {
          const px = x(year);
          element(grid, 'line', { class: 'guide-tick', x1: px, x2: px, y1: bottom, y2: bottom + 5 });
          element(grid, 'text', { x: px, y: bottom + 19, 'text-anchor': 'middle' }, year);
        }
      }

      const cursor = element(svg, 'g', { class: 'guide-motion', 'aria-hidden': 'true' });
      element(cursor, 'line', { class: 'guide-cursor', x1: 0, x2: 0, y1: top - 6, y2: bottom });
      const dots = [];
      const markEachYear = (right - left) / (years.length - 1) >= 12;
      for (const form of forms) {
        const values = series[form];
        let path = '';
        for (const [index, value] of values.entries()) {
          if (value === null) continue;
          const point = x(years[index]).toFixed(2) + ',' + y(value).toFixed(2);
          path += (values[index - 1] == null ? 'M' : 'L') + point;
          const isolated = values[index - 1] == null && values[index + 1] == null;
          if (isolated || markEachYear) dots.push({ point, form, year: years[index], value, isolated });
        }
        element(svg, 'path', { class: 'guide-series', d: path, fill: 'none', stroke: colors[form],
          'stroke-dasharray': form ? '8 5' : '', 'data-form': form, 'aria-hidden': 'true' });
      }
      for (const { point, form, year, value, isolated } of dots) {
        const dot = marker(svg, form, isolated ? 4.6 : 3.3);
        dot.setAttribute('transform', 'translate(' + point + ')');
        dot.setAttribute('data-year', year);
        const measurement = kind === 'rank' ? labels.rank + ' ' + value : labels.fraction + ' · ' + displayed(fractionAt(year, form));
        element(dot, 'title', {}, year + ' · ' + quote(terms[form]) + ' · ' + measurement);
      }
      const active = forms.map(form => {
        const group = element(svg, 'g', { class: 'guide-motion', 'aria-hidden': 'true' });
        marker(group, form, form ? 6 : 5.5);
        return group;
      });
      chart.geometry = { width, left, right, x, y, cursor, active };
      drawSelection(chart);
      requestAnimationFrame(() => {
        if (chart.geometry?.cursor === cursor) {
          cursor.classList.add('guide-live');
          active.forEach(group => group.classList.add('guide-live'));
        }
      });
    }

    function drawSelection(chart) {
      if (chart.panel.hidden || !chart.geometry) return;
      const { x, y, cursor, active } = chart.geometry;
      const px = x(selected);
      cursor.style.transform = 'translateX(' + px + 'px)';
      for (const form of forms) {
        const value = plotValue(chart.kind, selected, form);
        const group = active[form];
        group.style.visibility = value === null ? 'hidden' : 'visible';
        if (value !== null) group.style.transform = 'translate(' + px + 'px,' + y(value) + 'px)';
      }
    }

    function paint() {
      frame = undefined;
      charts.forEach(draw);
    }

    function stop() {
      if (timer !== undefined) clearInterval(timer);
      timer = undefined;
      explorer.dataset.playing = 'false';
      play.textContent = labels.play;
      movement.setAttribute('aria-live', 'polite');
    }

    function moveTo(year, manual = true) {
      if (manual) stop();
      selected = Math.min(lastYear, Math.max(firstYear, year));
      explorer.dataset.year = selected;
      slider.value = selected;
      slider.setAttribute('aria-valuetext', String(selected));
      find('picked').value = selected;
      const order = orderAt(selected);
      readout.replaceChildren();
      for (const form of order.length ? order : forms) {
        const row = readout.insertRow();
        row.insertCell().textContent = order.length ? order.indexOf(form) + 1 : '—';
        const word = document.createElement('i');
        word.dir = 'auto';
        word.textContent = terms[form];
        row.insertCell().append(word);
        const cell = row.insertCell();
        cell.dir = 'ltr';
        const fraction = fractionAt(selected, form);
        cell.textContent = fraction ? rounded.format(fraction.value) : '—';
        if (fraction) cell.title = displayed(fraction);
      }
      const prior = orderAt(selected - 1);
      movement.replaceChildren();
      let description = labels.first;
      if (!order.length) description = labels.unranked;
      else if (selected !== firstYear) {
        description = !prior.length ? labels.gap : prior[0] === order[0] ? labels.same : labels.change;
      }
      movement.append(description);
      if (order.length && prior.length && selected !== firstYear) {
        const form = document.createElement('bdi');
        form.textContent = quote(terms[order[0]]);
        movement.append(' · ', form);
      }
      previous.disabled = !changeYears.some(year => year < selected);
      next.disabled = !changeYears.some(year => year > selected);
      charts.forEach(drawSelection);
    }

    function show() {
      stop();
      let comparable = 0;
      changeYears = [];
      for (let year = firstYear + 1; year <= lastYear; year++) {
        const before = orderAt(year - 1);
        const after = orderAt(year);
        if (!before.length || !after.length) continue;
        comparable += 1;
        if (before[0] !== after[0]) changeYears.push(year);
      }
      find('changes').textContent = changeYears.length;
      find('comparisons').textContent = comparable;
      explorer.dataset.view = mode;
      charts[0].panel.hidden = mode === 'rank';
      charts[1].panel.hidden = mode === 'frequency';
      for (const button of modeButtons) button.setAttribute('aria-pressed', String(button.dataset.mode === mode));
      for (const button of windowButtons) button.setAttribute('aria-pressed', String(button.dataset.window === windowName));
      slider.min = firstYear;
      slider.max = lastYear;
      moveTo(selected);
      paint();
    }

    function playToggle() {
      if (timer !== undefined) return stop();
      if (!visible || document.hidden) return;
      if (selected === lastYear) moveTo(firstYear, false);
      movement.setAttribute('aria-live', 'off');
      play.textContent = labels.pause;
      explorer.dataset.playing = 'true';
      timer = setInterval(() => {
        moveTo(selected + 1, false);
        if (selected === lastYear) stop();
      }, 390);
    }

    for (const button of modeButtons) button.addEventListener('click', () => {
      mode = button.dataset.mode;
      show();
    });
    for (const button of windowButtons) button.addEventListener('click', () => {
      windowName = button.dataset.window;
      [firstYear, lastYear] = windows[windowName];
      show();
    });
    slider.addEventListener('input', () => moveTo(slider.valueAsNumber));
    play.addEventListener('click', playToggle);
    previous.addEventListener('click', () => moveTo(changeYears.findLast(year => year < selected) ?? selected));
    next.addEventListener('click', () => moveTo(changeYears.find(year => year > selected) ?? selected));

    for (const chart of charts) {
      const { svg } = chart;
      function selectPointer(event) {
        const geom = chart.geometry;
        if (!geom) return;
        const bounds = svg.getBoundingClientRect();
        const px = (event.clientX - bounds.left) * geom.width / bounds.width;
        const fraction = (px - geom.left) / (geom.right - geom.left);
        moveTo(Math.round(firstYear + fraction * (lastYear - firstYear)));
      }
      svg.addEventListener('pointerdown', event => {
        if (!event.isPrimary || event.button !== 0) return;
        svg.setPointerCapture(event.pointerId);
        selectPointer(event);
      });
      svg.addEventListener('pointermove', event => {
        if (svg.hasPointerCapture(event.pointerId)) selectPointer(event);
      });
    }

    if ('IntersectionObserver' in window) {
      const observer = new IntersectionObserver(([entry]) => {
        visible = entry.isIntersecting;
        if (!visible) stop();
      });
      observer.observe(explorer.querySelector('.plotArea'));
    }
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) stop();
    });
    const redraw = () => {
      if (frame === undefined) frame = requestAnimationFrame(paint);
    };
    if ('ResizeObserver' in window) new ResizeObserver(redraw).observe(explorer.querySelector('.plotArea'));
    else window.addEventListener('resize', redraw);

    interactive.hidden = false;
    show();
  }

  try {
    start(load());
  } catch (error) {
    interactive.hidden = true;
    find('guide-error').hidden = false;
    console.error(error);
  }
})();
