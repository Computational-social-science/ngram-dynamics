'use strict';
const assert = require('node:assert/strict');
const { test } = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const folder = path.resolve(__dirname, '../docs/i18n');
const { analyze, splitChanges, transitions, guidePreset, guideLayer } = require(path.join(folder, 'english.js'));
const context = { window: {} };
vm.runInNewContext(fs.readFileSync(path.join(folder, 'english-four.js'), 'utf8'), context, { timeout: 1500 });
const data = JSON.parse(JSON.stringify(context.window.NGRAM_ENGLISH));
const expected = {
  en: { 1800: [7, 5, 51, 16], 1900: [7, 0, 29, 16] },
  'en-US': { 1800: [5, 9, 48, 22], 1900: [0, 0, 15, 15] },
  'en-GB': { 1800: [0, 0, 11, 10], 1900: [0, 0, 9, 8] }
};

test('Four-term ordering, pair leaders and the top rank are separate events', () => {
  const rows = [[2000, '.9', '.6', '.5', '.2'], [2001, '.9', '.4', '.7', '.2'],
    [2002, '.5', '.6', '.8', '.2']];
  const full = analyze(rows, 'all');
  assert.deepEqual(full.changes, [2001, 2002]);
  assert.deepEqual(full.leaders, [2002]);
  assert.deepEqual(analyze(rows, 'direction').changes, [2002]);
  assert.deepEqual(analyze(rows, 'spelling').changes, []);
});

test('Missing, tied, zero and skipped years cannot be bridged', () => {
  for (const invalid of [null, '0', '.6']) {
    const rows = [[2000, '.9', '.6', '.5', '.2'], [2001, invalid, '.6', '.2', '.7'],
      [2002, '.5', '.6', '.3', '.2']];
    assert.equal(analyze(rows, 'all').eligible, 0);
    assert.deepEqual(analyze(rows, 'direction').changes, []);
    assert.deepEqual(analyze(rows, 'spelling').changes, [2001, 2002]);
    assert.equal(analyze([rows[0], rows[2]], 'all').eligible, 0);
  }
});

test('Calendar and corpus controls reproduce all six rows of the published comparison', () => {
  assert.deepEqual(data.terms, ['toward', 'towards', 'color', 'colour']);
  assert.deepEqual(data.series.map(s => s.corpus), Object.keys(expected));
  for (const s of data.series) {
    assert.equal(s.denominator, 'unknown');
    assert.equal(s.rows.length, 223);
    for (const start of [1800, 1900]) {
      const rows = s.rows.filter(([year]) => year >= start);
      const all = analyze(rows, 'all');
      assert.equal(all.eligible, 2022 - start);
      const csv = transitions(all, data.terms, s.corpus, 'all').trim().split('\r\n').slice(1).map(r => r.split(','));
      assert.equal(csv.length, rows.length);
      assert.deepEqual(csv[0].slice(-3), ['', '', '']);
      assert.equal(csv.filter(r => r.at(-2) === '1').length, expected[s.corpus][start][2]);
      assert.equal(csv.filter(r => r.at(-1) === '1').length, expected[s.corpus][start][3]);
      // Separate oracle. Check strict separation before using binary numbers for this fixed data.
      const oracle = rows.map(([year, ...values], i) => {
        assert.equal(year, start + i);
        const v = values.map(Number);
        assert.ok(v.every(x => x > 0 && x < 1));
        assert.equal(new Set(v).size, 4);
        return [0, 1, 2, 3].sort((a, b) => v[b] - v[a]);
      });
      assert.deepEqual(all.points.map(r => r.order), oracle);
      assert.deepEqual([analyze(rows, 'direction').changes.length, analyze(rows, 'spelling').changes.length,
        all.changes.length, all.leaders.length], expected[s.corpus][start]);
    }
  }
  assert.deepEqual(analyze(data.series[0].rows, 'direction').changes, [1907, 1908, 1909, 1910, 1912, 2020, 2021]);
  assert.deepEqual(analyze(data.series[0].rows, 'spelling').changes, [1879, 1881, 1883, 1884, 1885]);
});

test('The rounded regional table follows the exact selected forms in the archive', () => {
  const html = fs.readFileSync(path.join(folder, 'english.html'), 'utf8');
  const cells = [...html.matchAll(/<td>([\d.]+)<\/td>/g)].map(match => match[1]);
  const series = data.series.map(s => s.rows.filter(([y]) => y >= 2019 && y <= 2021)
    .map(([, a, b]) => (Number(a) / Number(b)).toFixed(3)));
  assert.deepEqual(cells, series.flat());
  assert.ok(Number(series[0][0]) > 1 && Number(series[0][1]) < 1 && Number(series[0][2]) > 1);
  for (const row of series.slice(1)) assert.ok(Number(row[0]) < Number(row[1]));
});


function groupsOf(rows) {
  return Object.fromEntries(['all', 'direction', 'spelling'].map(key => [key, analyze(rows, key)]));
}

test('Breakdown counts simultaneous pair events once and excludes pair events across missing full rows', () => {
  const rows = [[2000, '.9', '.6', '.5', '.2'], [2001, '.5', '.6', '.2', '.7'],
    [2002, '.5', '.6', '.2', '.7'], [2003, null, '.6', '.8', '.2'], [2004, '.5', '.6', '.8', '.2']];
  const groups = groupsOf(rows);
  assert.deepEqual(groups.direction.changes, [2001]);
  assert.deepEqual(groups.spelling.changes, [2001, 2003]);
  assert.deepEqual(splitChanges(groups), { total: 1, withinPair: 1, crossPairOnly: 0 });
  assert.deepEqual(splitChanges(groupsOf(rows.slice(2))), { total: null, withinPair: null, crossPairOnly: null });
  assert.deepEqual(splitChanges(groupsOf(rows.slice(1, 3))), { total: 0, withinPair: 0, crossPairOnly: 0 });
});

test('Selected archive windows separate focal reversals from other crossings', () => {
  for (const [corpus, start, total, withinPair, crossPairOnly] of [
    ['en', 1800, 51, 12, 39], ['en-US', 1800, 48, 14, 34], ['en-GB', 1800, 11, 0, 11],
    ['en', 1900, 29, 7, 22], ['en-US', 1900, 15, 0, 15], ['en-GB', 1900, 9, 0, 9]
  ]) {
    const groups = groupsOf(data.series.find(s => s.corpus === corpus).rows.filter(([year]) => year >= start));
    assert.deepEqual(splitChanges(groups), { total, withinPair, crossPairOnly });
  }
  const pooled = groupsOf(data.series[0].rows.filter(([year]) => year === 1999 || year === 2000));
  assert.deepEqual(pooled.all.points.map(p => p.order), [[0, 2, 1, 3], [0, 1, 2, 3]]);
  assert.deepEqual(splitChanges(pooled), { total: 1, withinPair: 0, crossPairOnly: 1 });
});



test('The guide uses exact archived presets and keeps 2020 matched across regions', () => {
  const full = guidePreset('full');
  const direction = guidePreset('direction');
  const spelling = guidePreset('spelling');
  assert.deepEqual(full, { layer: 'full', corpus: 'en', roster: 'all', mode: 'rank', year: 2000, start: 1800 });
  assert.deepEqual(direction, { layer: 'pair', corpus: 'en', roster: 'direction', mode: 'frequency',
    year: 2020, start: 1800 });
  assert.deepEqual(spelling, { ...direction, roster: 'spelling', year: 1885 });
  assert.equal(guidePreset('toString'), null);
  for (const [key, corpus] of [['regions', 'en'], ['us', 'en-US'], ['gb', 'en-GB']]) {
    const preset = guidePreset(key);
    assert.deepEqual(preset, { ...direction, layer: 'regions', corpus });
    assert.equal(guideLayer(preset, preset.layer), 'regions');
    assert.ok(data.series.find(s => s.corpus === corpus).rows.some(([year]) => year === preset.year));
  }
  assert.equal(guideLayer(direction, 'pair'), 'pair');
  assert.equal(guideLayer({ ...full, mode: 'frequency' }, 'full'), null);
  const html = fs.readFileSync(path.join(folder, 'english.html'), 'utf8');
  assert.match(html, /id="slider"[^>]*value="2020"/);
  assert.match(html, /href="lab.html[?]lang=en&amp;edition=current&amp;scope=three&amp;mode=rank&amp;from=1900&amp;to=2008&amp;year=2008"/);
  assert.deepEqual(new Set([...html.matchAll(/data-guide="([^"]+)"/g)].map(match => match[1])),
    new Set(['full', 'direction', 'spelling', 'regions', 'us', 'gb']));
});
