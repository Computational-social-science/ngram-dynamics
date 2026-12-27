'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
const docs = path.resolve(__dirname, '../docs/i18n');
const model = require(path.join(docs, 'lab-model.js'));
const pair = require(path.join(docs, 'pair-values.js'));

function asset(filename, key) {
  const context = { window: {} };
  vm.runInNewContext(fs.readFileSync(path.join(docs, filename), 'utf8'), context, { filename, timeout: 1500 });
  return JSON.parse(JSON.stringify(context.window[key]));
}

function specimen(rows, info = {}) {
  return model.series({
    language: 'en', corpus: 'en', edition: 'current', terms: ['word A', 'word B'],
    start: 2000, end: 2006, denominator: 'unknown', source: { manifest_sha256: 'fixture' },
    rows, ...info
  });
}

function rational(text) {
  const [fixed, exp = '0'] = text.toLowerCase().split('e');
  const [whole, fraction = ''] = fixed.split('.');
  const integer = BigInt(whole + fraction);
  const power = Number(exp) - fraction.length;
  return power < 0 ? [integer, 10n ** BigInt(-power)] : [integer * 10n ** BigInt(power), 1n];
}

// Independent exact comparison via cross multiplication, rather than digit-string order.
function observed(values, counts) {
  const [a, b] = values;
  if (a === null || b === null || a === '' || b === '') return { reason: 'missing', leader: null };
  const [an, ad] = counts ? [BigInt(a), 1n] : rational(a);
  const [bn, bd] = counts ? [BigInt(b), 1n] : rational(b);
  if (an === 0n || bn === 0n) return { reason: 'zero', leader: null };
  const left = an * bd, right = bn * ad;
  return left === right ? { reason: 'tie', leader: null } : { reason: null, leader: Number(right > left) };
}

test('literal fractions retain exact ranking, representation-equivalent ties and abstentions', () => {
  const first = '.123456789012345678901', second = '.123456789012345678902';
  assert.equal(Number(first), Number(second));
  assert.deepEqual(pair.strictOrder([first, second].map(pair.decimal)), [1, 0]);
  assert.deepEqual(pair.strictOrder(['1.20e-8', '.000000012'].map(pair.decimal)), []);
  assert.deepEqual(pair.strictOrder(['0', second].map(pair.decimal)), []);
  assert.deepEqual(pair.strictOrder([null, second].map(pair.decimal)), []);
  assert.equal(pair.decimal('2.50e-7').display, '0.25');
  assert.throws(() => pair.decimal('1.0000000000000000001'), /one/);
  assert.throws(() => pair.decimal('NaN'), /fraction/);
});

test('count ranks use BigInt and require a positive verified denominator', () => {
  const a = (2n ** 60n - 1n).toString(), b = (2n ** 60n).toString(), total = (2n ** 61n).toString();
  assert.equal(Number(a), Number(b));
  const rows = [[2000, a, b, total], [2001, '0', b, total], [2002, null, b, total],
    [2003, b, b, total], [2004, null, null, null]];
  const s = specimen(rows, { edition: 'v3', denominator: 'verified' });
  assert.equal(s.points.get(2000).leader, 1);
  assert.deepEqual([2001, 2002, 2003, 2004].map(y => s.points.get(y).reason),
    ['zero', 'missing', 'tie', 'denominator']);
  assert.deepEqual(s.points.get(2001).rates, [0, 500000]);
  assert.deepEqual(s.points.get(2002).rates, [null, 500000]);
  for (const denominator of ['unknown', 'mismatch']) {
    const point = specimen(rows, { edition: 'v3', denominator }).points.get(2000);
    assert.deepEqual([point.reason, point.leader, point.rates], ['denominator', null, [null, null]]);
  }
  assert.throws(() => specimen([[2000, '11', '0', '10']], { edition: 'v3', denominator: 'verified' }), /exceeds/);
  assert.throws(() => specimen([[2000, '0', '1']], { denominator: 'verified' }), /Invalid/);
});

test('adjacent unknowns, zero and ties remove edges without bridging; rates abstain', () => {
  const s = specimen([[2000, '.2', '.1'], [2001, '0', '.1'], [2003, null, '.1'],
    [2004, '.1', '.1'], [2005, '.1', '.2'], [2006, '.2', '.1']]);
  const cal = model.calendar([s]);
  assert.deepEqual([...cal.blocked].map(([y, bad]) => [y, bad[0].reason]),
    [[2001, 'zero'], [2002, 'missing'], [2003, 'missing'], [2004, 'tie']]);
  assert.deepEqual([...cal.edges], [2006]);
  assert.deepEqual(model.summarize(s, cal).changes, [2006]);
  const early = model.summarize(s, model.calendar([s], [2000, 2005]));
  assert.equal(early.count, null);
  assert.equal(early.rate, null);
  for (const window of [[1999, 2002], [2001, 2000], [2003, 2003], [2004, 2007], [2000.5, 2002], []]) {
    assert.throws(() => model.calendar([s], window), /outside common coverage/);
  }
  assert.throws(() => model.bounds([s, s]), /comparison set/);
  assert.throws(() => specimen([[2001, '.1', '.2'], [2000, '.2', '.1']]), /in order/);
});

test('five-year persistence distinguishes reversal, missing follow-up and reaching five', () => {
  const choices = [0, 1, 1, 0, 1, null, 1, 1, 0, 0, 0, 0, 0];
  const s = specimen(choices.flatMap((winner, i) => winner === null ? [] :
    [[2000 + i, ...(winner ? ['.1', '.2'] : ['.2', '.1'])]]), { end: 2012 });
  const changed = model.summarize(s, model.calendar([s])).runs.filter(r => r.changed);
  assert.deepEqual(changed.map(r => [r.start, r.length, r.stop, r.five]), [
    [2001, 2, 'reversed', 'reversed'], [2003, 1, 'reversed', 'reversed'],
    [2004, 1, 'gap', 'incomplete'], [2008, 5, 'boundary', 'reached']
  ]);
});

function readCsv(raw) {
  assert.equal(raw[0], '\ufeff');
  assert.ok(raw.endsWith('\r\n'));
  const [header, ...lines] = raw.slice(1, -2).split('\r\n');
  return lines.map(line => {
    const fields = line.match(/"(?:[^"]|"")*"/g);
    assert.equal(fields.join(','), line);
    assert.equal(header.split(',').length, fields.length);
    return Object.fromEntries(header.split(',').map((field, i) => [field, fields[i].slice(1, -1).replaceAll('""', '"')]));
  });
}

test('CSV round-trips escaped labels, original fractions and exact counts', () => {
  const terms = ['word "A", exact', 'word B'];
  const s = specimen([[2000, '1.20e-8', '0'], [2002, '.2', '.1']], { terms, end: 2002 });
  const data = readCsv(model.csv(s, model.calendar([s]), 'individual'));
  assert.deepEqual(data.map(row => [row.term_a, row.fraction_a, row.fraction_b, row.pair_exclusion,
    row.eligible_from_previous, row.leader_changed]), [
    [terms[0], '1.20e-8', '0', 'zero', '', ''],
    [terms[0], '', '', 'missing', '0', ''],
    [terms[0], '.2', '.1', '', '0', '']
  ]);
  const c = specimen([[2000, '1152921504606846976', '1152921504606846975', '2305843009213693952']],
    { edition: 'v3', denominator: 'verified', end: 2001 });
  const [record] = readCsv(model.csv(c, model.calendar([c]), 'individual'));
  assert.deepEqual([record.count_a, record.count_b, record.onegram_total, record.fraction_a],
    ['1152921504606846976', '1152921504606846975', '2305843009213693952', '']);
});

const archived = asset('lab-data.js', 'NGRAM_LAB_DATA');
const counts = asset('lab-counts.js', 'NGRAM_LAB_COUNTS');
const review = asset('review-data.js', 'NGRAM_LAB_REVIEW');

function oracle(record) {
  const rows = new Map(record.rows.map(([year, a, b]) => [year, observed([a, b], record.edition === 'v3')]));
  return year => rows.get(year) ?? { reason: 'missing', leader: null };
}

test('published Viewer years and shared edges match an independent rational oracle', () => {
  assert.equal(archived.schema, 'language-lab/1');
  assert.equal(archived.series.length, 24);
  const series = archived.series.map(model.series), accepted = { current: 52, '2019': 37, '2012': 38 };
  for (const s of series) {
    const expected = oracle(s);
    for (let year = s.start; year <= s.end; year++) {
      const { leader, reason } = s.points.get(year);
      assert.deepEqual({ leader, reason }, expected(year), s.id + ' ' + year);
    }
  }
  const all = model.calendar(series);
  assert.equal(all.edges.size, 34);
  for (const [edition, size] of Object.entries(accepted)) {
    const group = series.filter(s => s.edition === edition), cal = model.calendar(group);
    assert.equal(group.length, 8);
    assert.equal(cal.edges.size, size);
    assert.ok([...all.edges].every(y => cal.edges.has(y)));
    for (const s of group) {
      const available = model.calendar([s]).edges;
      assert.ok([...cal.edges].every(y => available.has(y)));
    }
    const expected = [], lookups = group.map(oracle);
    for (let later = cal.start + 1; later <= cal.end; later++) {
      if (lookups.every(at => at(later - 1).leader !== null && at(later).leader !== null)) expected.push(later);
    }
    assert.deepEqual([...cal.edges], expected);
    for (const s of group) {
      const at = oracle(s);
      assert.deepEqual(model.summarize(s, cal).changes,
        expected.filter(y => at(y - 1).leader !== at(y).leader), s.id);
    }
  }
});

test('review audit joins each primary pair by exact form and keeps qualified scope', () => {
  assert.equal(review.schema, 'language-review/1');
  const ids = review.cases.map(c => c.case_id);
  assert.equal(new Set(ids).size, ids.length);
  for (const s of archived.series.filter(r => r.edition === 'current')) {
    const reviewLanguage = s.language === 'zh-CN' ? 'zh' : s.language;
    const record = review.cases.find(c => c.corpus === s.corpus);
    assert.ok(record, s.language);
    assert.equal(record.case_id, reviewLanguage + '/' + s.corpus);
    assert.equal(record.language, reviewLanguage);
    assert.equal(record.status, 'pending');
    assert.deepEqual(record.terms.map(t => t.form), s.terms);
    assert.equal(record.source.split, 'test');
    assert.match(record.source.sha256, /^[a-f0-9]{64}$/);
  }
  const primary = new Set(archived.series.map(s => s.corpus));
  assert.deepEqual(review.cases.filter(c => !primary.has(c.corpus)).map(c => c.case_id), ['en/en-US']);
});

test('pinned v3 order reconciles against Viewer 2019 within each corpus only', t => {
  assert.equal(counts.schema, 'language-counts/1');
  assert.equal(counts.series.length, 8);
  for (const raw of counts.series) {
    const viewer = archived.series.find(r => r.edition === '2019' && r.corpus === raw.corpus);
    assert.ok(viewer, raw.corpus);
    assert.deepEqual(raw.terms, viewer.terms);
    assert.equal(raw.denominator, 'verified');
    assert.deepEqual(raw.source.exact_keys, raw.terms);
    const v3 = model.series(raw), view = model.series(viewer), at = oracle(viewer);
    assert.throws(() => model.bounds([v3, view]), /comparison set/);
    const result = { missing: 0, zero: 0, positive: 0, viewerNull: [], v3Null: [], common: 0, disagree: [] };
    for (const [year, ...cells] of raw.rows) {
      const [a, b, total] = cells;
      assert.ok(BigInt(total) > 0n);
      for (const value of [a, b]) {
        assert.ok(value === null || BigInt(value) <= BigInt(total));
        result[value === null ? 'missing' : BigInt(value) === 0n ? 'zero' : 'positive']++;
      }
      const exact = observed([a, b], true), expectedViewer = at(year);
      assert.equal(v3.points.get(year).leader, exact.leader, raw.corpus + ' ' + year);
      assert.equal(v3.points.get(year).reason, exact.reason, raw.corpus + ' ' + year);
      assert.equal(view.points.get(year).leader, expectedViewer.leader, raw.corpus + ' ' + year);
      if (expectedViewer.leader === null) result.viewerNull.push(year);
      if (exact.leader === null) result.v3Null.push(year);
      if (exact.leader !== null && expectedViewer.leader !== null) {
        result.common++;
        if (exact.leader !== expectedViewer.leader) result.disagree.push(year);
      }
    }
    assert.equal(result.missing + result.zero + result.positive, raw.rows.length * 2);
    const absent = { zh: 4, iw: 6 }[raw.corpus] ?? 0;
    const nullYears = { zh: 4, iw: 5 }[raw.corpus] ?? 0;
    assert.equal(result.missing, absent, raw.corpus);
    assert.equal(result.zero, 0, raw.corpus);
    assert.equal(result.viewerNull.length, nullYears, raw.corpus);
    assert.equal(result.v3Null.length, nullYears, raw.corpus);
    assert.equal(result.common, raw.rows.length - nullYears, raw.corpus);
    assert.deepEqual(result.viewerNull, result.v3Null, raw.corpus);
    assert.deepEqual(result.disagree, [], raw.corpus);
    t.diagnostic(raw.corpus + ' ' + JSON.stringify(result));
  }
});
