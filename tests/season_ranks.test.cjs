const {test}=require('node:test');
const assert=require('node:assert/strict');
const {ranks,measure,compare}=require('../docs/i18n/season-model.js');
const a=['.4','.3','.2','.1'], b=a.slice().reverse(), c=['.3','.4','.2','.1'];
const series=(...v)=>v.map((x,i)=>[2000+i,...x]);

test('Four-way reversal counts once as a leader change and six times in the upper triangle',()=>{
  const x=measure(ranks(series(a,b,b)));
  assert.deepEqual(x.edges.map(e=>e.distance),[6,0]);
  assert.deepEqual(x.distinct,[2,2,2,2]);
  assert.deepEqual(x.movement,[3,1,1,3]);
  assert.deepEqual(x.runs.map(r=>[r.to-r.from+1,r.onset]),[[1,false],[2,true]]);
  assert.deepEqual(x.matrix,a.map((_,i)=>a.map((_,j)=>Number(i!==j))));
  assert.equal(measure(ranks(series(a,c))).edges[0].distance,1);
});
test('Incomplete rankings and missing calendar years break both edges and runs',()=>{
  for (const v of [null,'0','.20']){
    const rows=series(a,['.4',v,'.2','.1'],a);
    const x=measure(ranks(rows));
    assert.equal(x.edges.length,0);
    assert.equal(x.runs.length,2);
    assert.equal(ranks(rows)[1].reason,v==='.20'?'tie':'missing');
    if (v==='.20') assert.deepEqual(ranks(rows,1)[1].rank,[1,2,3,4]);
    else assert.equal(ranks(rows,1)[1].reason,'missing');
    assert.equal(compare([ranks(rows),ranks(series(a,c,a))]).values[1].leaders,null);
  }
  assert.equal(measure(ranks([[2000,...a],[2002,...b]])).edges.length,0);
  assert.throws(()=>ranks([[1,...a],[1,...b]]));
});
test('Centered full windows preserve decimal ordering beyond binary precision',()=>{
  const vals=['1.000000000000000000001e-1','.1','.05','1e-40'];
  const rows=series(...Array(10).fill(vals));
  assert.deepEqual(ranks(rows,3)[3].rank,[1,2,3,4]);
  const v=compare([0,1,3].map(r=>ranks(rows,r)));
  assert.deepEqual(v.common,[2004,2005,2006]);
  assert.equal(v.values[2].leaders,0);
  assert.equal(ranks(series(a,c,['.35','.35','.2','.1']),1)[1].reason,'tie');
});
test('Leader-change disagreements are matched by year, not just totals',()=>{
  const x=compare([ranks(series(a,a,c)),ranks(series(a,c,c))]);
  assert.deepEqual(x.values.map(v=>v.leaders),[1,1]);
  assert.equal(x.values[1].disagree,2);
});
test('Archived calendar comparisons keep both the year and the rank identity',()=>{
  const fs=require('node:fs'), path=require('node:path');
  const raw=fs.readFileSync(path.join(__dirname,'../docs/i18n/seasons-data.js'),'utf8').trim();
  const data=JSON.parse(raw.slice(raw.indexOf('{'),-1)).series;
  assert.equal(data.length,24);
  for(const s of data){
    const out=measure(ranks(s.rows));
    const total=out.matrix.flat().reduce((a,b)=>a+b,0);
    assert.equal(total,2*out.edges.reduce((sum,e)=>sum+e.distance,0));
    assert.equal(out.runs.reduce((sum,r)=>sum+r.to-r.from+1,0),out.years);
    assert.equal(out.edges.filter(e=>e.changed).length,out.runs.filter(r=>r.onset).length);
  }
  const rows=data.find(s=>s.language==='zh-CN'&&s.edition==='current').rows;
  const study=compare([0,1,3].map(r=>ranks(rows,r)));
  assert.deepEqual(study.common,Array.from({length:46},(_,i)=>1974+i));
  assert.deepEqual(study.values.map(v=>[v.reorder,v.leaders]),[[17,3],[9,1],[3,1]]);
  const shared=data.filter(s=>s.language==='zh-CN').map(s=>ranks(s.rows.slice(0,39)));
  assert.deepEqual(compare(shared).values.map(v=>v.reorder),[11,13,12]);
});

test('Identical regional weights cannot recover the pooled direction pair',()=>{
  const fs=require('node:fs'),path=require('node:path');
  const raw=fs.readFileSync(path.join(__dirname,'../docs/i18n/english-four.js'),'utf8').trim();
  const data=JSON.parse(raw.slice(raw.indexOf('{'),-1)).series;
  const range=(a,b)=>[a-.002,a+.002].flatMap(x=>[x*(b-.002),x*(b+.002)]);
  for(const year of [2019,2020,2021]){
    const [pooled,us,gb]=['en','en-US','en-GB'].map(code=>data.find(s=>s.corpus===code)
      .rows.find(([y])=>y===year).slice(1).map(v=>Number(v)*1e6));
    pooled.forEach((v,i)=>assert.ok(v>=Math.min(us[i],gb[i])&&v<=Math.max(us[i],gb[i])));
    const left=range(pooled[0]-gb[0],us[1]-gb[1]);
    const right=range(pooled[1]-gb[1],us[0]-gb[0]);
    assert.ok(Math.max(...left)<Math.min(...right));
  }
});
