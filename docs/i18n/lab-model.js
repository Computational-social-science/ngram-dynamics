// Counts have a within-corpus denominator. Viewer shares retain their supplied precision.
((root, make) => {
  if (typeof module === 'object' && module.exports) module.exports = make(require('./pair-values.js'));
  else root.NgramLab = make(root.NgramPair);
})(globalThis, pair => {
  'use strict';
  const { decimal, strictOrder } = pair;

  function integer(text) {
    if (text === null) return null;
    if (typeof text !== 'string' || !/^(0|[1-9]\d*)$/.test(text)) throw new TypeError('Bad integer count');
    return BigInt(text);
  }

  function countPoint(row, status) {
    const [, x, y, total] = row;
    const [a, b, n] = [x, y, total].map(integer);
    const none = { rates: [null, null], leader: null, total };
    if (status !== 'verified' || !n) return { ...none, reason: 'denominator' };
    if (a > n || b > n) throw new RangeError('Count exceeds the annual total');
    const rates = [a, b].map(v => v === null ? null : 1e6 * Number(v) / Number(n));
    const reason = a === null || b === null ? 'missing' : !a || !b ? 'zero' : a === b ? 'tie' : null;
    return { rates, reason, total, leader: reason ? null : Number(b > a) };
  }

  function viewerPoint(values) {
    const parsed = values.map(decimal);
    const order = strictOrder(parsed);
    const reason = parsed.some(v => v === null) ? 'missing' :
      parsed.some(v => !v.digits) ? 'zero' : !order.length ? 'tie' : null;
    return { rates: parsed.map(v => v?.value ?? null), reason, total: null, leader: order[0] ?? null };
  }

  function series(record) {
    const { language, corpus, edition, terms, rows, start, end, denominator } = record;
    const counts = edition === 'v3';
    if (!language || !corpus || !['current', '2019', '2012', 'v3'].includes(edition) ||
        !Number.isInteger(start) || !Number.isInteger(end) || start >= end || end - start > 1000 ||
        !Array.isArray(terms) || terms.length !== 2 || terms.some(t => typeof t !== 'string' || !t) ||
        terms[0] === terms[1] || !Array.isArray(rows) ||
        (!counts && denominator !== 'unknown') || !['verified', 'unknown', 'mismatch'].includes(denominator)) {
      throw new TypeError('Invalid corpus, edition, calendar or pair');
    }
    const points = new Map();
    let previous = start - 1;
    for (const row of rows) {
      const year = row[0];
      if (row.length !== (counts ? 4 : 3) || !Number.isInteger(year) || year <= previous || year > end) {
        throw new TypeError('Annual rows must be distinct, in order and in range');
      }
      const values = row.slice(1, 3);
      const point = counts ? countPoint(row, denominator) : viewerPoint(values);
      points.set(year, { year, values, ...point });
      previous = year;
    }
    for (let year = start; year <= end; year++) {
      if (!points.has(year)) points.set(year, {
        year, values: [null, null], rates: [null, null], total: null, leader: null, reason: 'missing'
      });
    }
    return { ...record, id: corpus + '/' + edition, points, counts };
  }

  function bounds(group) {
    if (!group.length || new Set(group.map(s => s.id)).size !== group.length ||
        new Set(group.map(s => s.counts)).size !== 1) throw new TypeError('Invalid comparison set');
    const start = Math.max(...group.map(s => s.start));
    const end = Math.min(...group.map(s => s.end));
    if (end <= start) throw new RangeError('No shared interval');
    return [start, end];
  }

  // An edge is indexed by the later year. A gap removes both adjacent edges.
  function calendar(group, window = bounds(group)) {
    const [lo, hi] = bounds(group);
    const [start, end] = window;
    if (!Number.isInteger(start) || !Number.isInteger(end) || start >= end || start < lo || end > hi) {
      throw new RangeError('Requested window lies outside common coverage');
    }
    const blocked = new Map(), edges = new Set();
    for (let year = start; year <= end; year++) {
      const failures = [];
      for (const s of group) {
        const reason = s.points.get(year).reason;
        if (reason) failures.push({ id: s.id, reason });
      }
      if (failures.length) blocked.set(year, failures);
      else if (year > start && !blocked.has(year - 1)) edges.add(year);
    }
    return { start, end, blocked, edges, group, possible: end - start };
  }

  function summarize(s, cal) {
    if (!cal.group.includes(s)) throw new TypeError('Series absent from comparison set');
    const runs = [], changes = [], streak = new Map();
    let current;
    for (let year = cal.start; year <= cal.end; year++) {
      const leader = s.points.get(year).leader;
      if (cal.blocked.has(year)) {
        current = null;
        continue;
      }
      if (!current || current.leader !== leader) {
        const changed = cal.edges.has(year);
        if (changed) {
          changes.push(year);
          current.stop = 'reversed';
        }
        current = { start: year, end: year, leader, changed, stop: 'gap' };
        runs.push(current);
      }
      current.end = year;
      if (year === cal.end) current.stop = 'boundary';
      current.length = year - current.start + 1;
      streak.set(year, current.length);
    }
    for (const run of runs) {
      run.five = !run.changed ? null : run.length >= 5 ? 'reached' :
        run.stop === 'reversed' ? 'reversed' : 'incomplete';
    }
    const count = cal.edges.size ? changes.length : null;
    return { runs, streak, changes, count, rate: count === null ? null : count / cal.edges.size };
  }

  function csv(s, cal, scope) {
    const summary = summarize(s, cal);
    const columns = ['language', 'corpus', 'edition', 'scope', 'series_in_scope', 'from', 'to',
      'term_a', 'term_b', 'year', 'fraction_a', 'fraction_b', 'count_a', 'count_b', 'onegram_total',
      'denominator_status', 'pair_leader', 'pair_exclusion', 'calendar_exclusions', 'eligible_from_previous',
      'leader_changed', 'observed_run_years', 'source_manifest_sha256'];
    const field = value => '"' + String(value ?? '').replaceAll('"', '""') + '"';
    const lines = [columns.join(',')];
    for (let year = cal.start; year <= cal.end; year++) {
      const p = s.points.get(year), valid = cal.edges.has(year);
      const blanks = [null, null];
      const blockers = cal.blocked.get(year)?.map(b => b.id + ' ' + b.reason).join(' | ');
      lines.push([s.language, s.corpus, s.edition, scope, cal.group.length, cal.start, cal.end, ...s.terms, year,
        ...s.counts ? blanks : p.values, ...s.counts ? p.values : blanks, p.total, s.denominator,
        p.leader === null ? null : s.terms[p.leader], p.reason, blockers, year === cal.start ? null : Number(valid),
        valid ? Number(summary.changes.includes(year)) : null, summary.streak.get(year), s.source.manifest_sha256
      ].map(field).join(','));
    }
    return '\ufeff' + lines.join('\r\n') + '\r\n';
  }

  return Object.freeze({ series, bounds, calendar, summarize, csv });
});
