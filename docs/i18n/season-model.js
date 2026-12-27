// All values in one series share an integer scale. Equal window lengths cancel.
((root, make) => {
  if (typeof module === 'object' && module.exports) module.exports = make(require('./pair-values.js'));
  else root.SeasonRanks = make(root.NgramPair);
})(globalThis, decimal => {
  'use strict';
  function ranks(rows, radius = 0) {
    if (![0, 1, 3].includes(radius)) throw RangeError('Unexpected radius');
    let scale = 0;
    const parsed = rows.map(([y,...v], k) => {
      if (v.length !== 4 || !Number.isInteger(y) || (k && rows[k-1][0] >= y)) throw RangeError('Invalid annual row');
      return v.map(text => {
        const x = decimal.decimal(text);
        if (!x?.digits) return null;
        const power = x.position - x.digits.length;
        scale = Math.min(scale, power);
        return { n: BigInt(x.digits), power };
      });
    });
    const ints = parsed.map(v => v.map(x => x && x.n * 10n ** BigInt(x.power-scale)));
    return rows.map(([year], k) => {
      const left = k-radius, right = k+radius;
      if (rows[left]?.[0] !== year-radius || rows[right]?.[0] !== year+radius)
        return { year, reason: 'edge' };
      const sums = [0n, 0n, 0n, 0n];
      for (let j=left; j<=right; j++) {
        if (ints[j].includes(null)) return { year, reason: 'missing' };
        ints[j].forEach((x,i) => { sums[i] += x; });
      }
      if (new Set(sums).size !== 4) return { year, reason: 'tie' };
      const order = [0,1,2,3].sort((i,j) => sums[i] > sums[j] ? -1 : 1);
      return { year, order, rank: sums.map((_,i) => order.indexOf(i)+1) };
    });
  }

  function measure(points) {
    const occupants = Array.from({length:4}, () => new Set());
    const matrix = occupants.map(() => [0,0,0,0]);
    const movement = [0,0,0,0], runs = [], edges = [];
    let previous, years = 0;
    for (const p of points) {
      if (!p.rank) { previous = null; continue; }
      years++;
      p.order.forEach((id,i) => occupants[i].add(id));
      const adjacent = previous && previous.year+1 === p.year;
      const changed = adjacent && previous.order[0] !== p.order[0];
      if (!adjacent || changed) runs.push({ id:p.order[0], from:p.year, to:p.year, onset:!!changed });
      else runs.at(-1).to = p.year;
      if (adjacent) {
        let distance = 0;
        for (let i=0; i<4; i++) {
          movement[i] += Math.abs(previous.rank[i]-p.rank[i]);
          for (let j=i+1; j<4; j++) {
            if ((previous.rank[i]-previous.rank[j])*(p.rank[i]-p.rank[j]) < 0) {
              distance++; matrix[i][j]++; matrix[j][i]++;
            }
          }
        }
        edges.push({year:p.year, distance, changed});
      }
      previous=p;
    }
    return { years, edges, matrix, movement, runs, distinct:occupants.map(s => s.size) };
  }

  // Retain exact year identities. No rate is defined on empty support.
  function compare(groups) {
    const maps = groups.map(points => new Map(measure(points).edges.map(e => [e.year,e])));
    const common = maps.length ? [...maps[0].keys()].filter(y => maps.every(m => m.has(y))) : [];
    return { common, values:maps.map(m => {
      const edges=common.map(y => m.get(y));
      const count=predicate => edges.length ? edges.filter(predicate).length : null;
      return { reorder:count(e=>e.distance>0), leaders:count(e=>e.changed),
        disagree:count(e=>e.changed!==maps[0].get(e.year).changed) };
    }) };
  }
  return {ranks, measure, compare};
});
