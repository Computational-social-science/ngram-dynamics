// All values in one series share an integer scale. Equal window lengths cancel.
((root, make) => {
  if (typeof module === 'object' && module.exports) module.exports = make(require('./pair-values.js'));
  else root.SeasonRanks = make(root.NgramPair);
})(globalThis, decimal => {
  'use strict';
  function scaled(rows) {
    const width = rows.length ? rows[0].length-1 : 4;
    if (width < 4 || width > 20) throw RangeError('Expected 4–20 terms');
    let scale = 0;
    const parsed = rows.map(([y,...v], k) => {
      if (v.length !== width || !Number.isInteger(y) || (k && rows[k-1][0] >= y))
        throw RangeError('Invalid annual row');
      return v.map(text => {
        const x = decimal.decimal(text);
        if (!x) return null;
        if (!x.digits) return { n:0n, power:0 };
        const power = x.position - x.digits.length;
        scale = Math.min(scale, power);
        return { n:BigInt(x.digits), power };
      });
    });
    const ints = parsed.map(v => v.map(x => x && x.n * 10n ** BigInt(x.power-scale)));
    return { width, ints, scale };
  }

  function ranks(rows, radius = 0) {
    if (![0, 1, 3].includes(radius)) throw RangeError('Unexpected radius');
    const { width, ints } = scaled(rows);
    return rows.map(([year], k) => {
      const left = k-radius, right = k+radius;
      if (rows[left]?.[0] !== year-radius || rows[right]?.[0] !== year+radius)
        return { year, width, reason:'edge' };
      const sums = Array(width).fill(0n);
      const absent = new Set(), zeros = new Set();
      for (let j=left; j<=right; j++) {
        ints[j].forEach((x,i) => {
          if (x === null) absent.add(i);
          else if (x === 0n) zeros.add(i);
          else sums[i] += x;
        });
      }
      if (absent.size || zeros.size)
        return { year, width, reason:'missing', absent:[...absent], zeros:[...zeros] };
      if (new Set(sums).size !== width) return { year, width, reason:'tie' };
      const order = sums.map((_,i) => i).sort((i,j) => sums[i] > sums[j] ? -1 : 1);
      return { year, order, rank:sums.map((_,i) => order.indexOf(i)+1) };
    });
  }

  function perMillion(n,power) {
    if (!n) return '0';
    const digits = String(n < 0n ? -n : n);
    const places = -power-6;
    const padded = digits.padStart(places+1,'0');
    const value = places > 0
      ? (padded.slice(0,-places)+'.'+padded.slice(-places)).replace(/0+$/,'').replace(/\.$/,'')
      : digits+'0'.repeat(-places);
    return (n < 0n ? '-' : '')+value;
  }

  // Decompose only a resolved calendar edge, with no rounding of the four inputs.
  function gapChange(rows,k,i,j) {
    if (i===j || !rows[k] || !rows[k-1] || rows[k][0]-rows[k-1][0]!==1) return null;
    const pair=rows.slice(k-1,k+1);
    const {width,ints:[old,now],scale}=scaled(pair);
    if (![i,j].every(id=>Number.isInteger(id) && id>=0 && id<width)) return null;
    if (![old,now].every(v=>v.every(x=>x>0n) && new Set(v).size===width)) return null;
    const a=now[i]-old[i], b=now[j]-old[j], before=old[i]-old[j], after=now[i]-now[j];
    const fmt = n=>perMillion(n,scale);
    return {a:fmt(a), b:fmt(b), before:fmt(before), after:fmt(after), change:fmt(a-b),
      reversal:(before>0n)!==(after>0n)};
  }

  // Null is an ineligible transition. A resolved, stable order returns an empty list.
  function reversedPairs(previous,current) {
    if (!previous?.rank || !current?.rank || current.year!==previous.year+1) return null;
    const before=previous.rank, after=current.rank;
    if (before.length!==after.length) throw RangeError('Inconsistent roster size');
    const pairs=[];
    for (let i=0;i<before.length;i++) {
      for (let j=i+1;j<before.length;j++)
        if ((before[i]-before[j])*(after[i]-after[j])<0) pairs.push([i,j]);
    }
    return pairs;
  }

  function measure(points) {
    const width = points[0]?.rank?.length ?? points[0]?.width ?? 4;
    const occupants = Array.from({length:width}, () => new Set());
    const matrix = occupants.map(() => Array(width).fill(0));
    const movement = Array(width).fill(0), runs = [], edges = [];
    let previous, years = 0;
    for (const p of points) {
      if (!p.rank) { previous = null; continue; }
      if (p.rank.length !== width) throw RangeError('Inconsistent roster size');
      years++;
      p.order.forEach((id,i) => occupants[i].add(id));
      const adjacent = previous && previous.year+1 === p.year;
      const changed = adjacent && previous.order[0] !== p.order[0];
      if (!adjacent || changed) runs.push({ id:p.order[0], from:p.year, to:p.year, onset:!!changed });
      else runs.at(-1).to = p.year;
      if (adjacent) {
        previous.rank.forEach((old,i)=>{movement[i]+=Math.abs(old-p.rank[i]);});
        const pairs=reversedPairs(previous,p);
        for (const [i,j] of pairs) { matrix[i][j]++; matrix[j][i]++; }
        edges.push({year:p.year,distance:pairs.length,changed});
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
  return {ranks, measure, compare, gapChange, reversedPairs};
});
