const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const variants=require('../docs/i18n/studio-variants.js');
const input=require('../docs/i18n/studio-input.js');
const file=s=>fs.readFileSync(path.join(__dirname,'../docs/i18n',s),'utf8');
function series(name) {
  const raw=file(name).trim();
  return JSON.parse(raw.slice(raw.indexOf('{'),-1)).series;
}
const originals=series('topics-data.js');
const alternatives=series('topic-variants-data.js');
const study=theme=>variants.study(originals.filter(p=>p.theme===theme),alternatives);

test('Restoring observations cannot manufacture a paired effect',()=>{
  const a={edges:new Map(),common:[]};
  const b={edges:new Map([[2010,{distance:0,changed:false}],[2011,{distance:4,changed:true}]]),common:[2011]};
  const {gained,lost,shared,delta,different}=variants.contrast(a,b);
  assert.deepEqual(gained,[2010,2011]);
  assert.deepEqual(lost,[]);
  assert.deepEqual(shared,[]);
  assert.deepEqual(different,[]);
  assert.equal(delta,null);
  assert.deepEqual(variants.contrast(b,a).lost,gained);
  const c={edges:new Map([[2011,{distance:0,changed:false}],[2012,{distance:0,changed:false}]]),common:[]};
  assert.equal(variants.contrast(b,c).delta,-4);
  assert.deepEqual(variants.contrast(b,c).different,[2011]);
  assert.equal(variants.contrast(c,c).delta,0);
});
test('Maqaf, space and both hyphen spellings retain separate exact labels on the wire and in a CSV',()=>{
  const terms=['בית־ספר','בית ספר','בית-ספר','בית - ספר'];
  const q=input.request('iw',terms.join(','),1970,2022);
  assert.equal(new URL(input.queryURL(q)).searchParams.get('content'),'בית־ספר,בית ספר,[בית-ספר],[בית - ספר]');
  assert.deepEqual(q.terms,terms);
  const imported=input.csv(file('data/topic-variants.csv'));
  assert.equal(imported.length,5);
  for (const arm of alternatives) {
    const match=imported.find(p=>p.group===arm.corpus+'/'+arm.theme+'/'+arm.variant);
    assert.deepEqual(match.terms,arm.terms);
    assert.deepEqual(match.rows,arm.rows);
  }
  for (const bad of ['-word','a -b','a- b','a -  b','[a-b]','a -- b','a - - b','a/b']) {
    assert.throws(()=>input.request('en','b,c,d,'+bad,2000,2010),/termErr/);
  }
});
test('Each variant switches exactly one full panel, with a verified reference and explicit calendar',()=>{
  const before=JSON.stringify(originals);
  const expected={'ru-e':[52,52,3,0],'zh-space':[51,49,0,0],'he-space':[52,52,16,9],
    'he-ascii':[0,0,null,null],'he-tokens':[52,52,9,9]};
  for(const v of alternatives) {
    const experiment=study(v.theme);
    const control=experiment.arms[0],arm=experiment.arms.find(a=>a.id===v.variant);
    assert.equal(control.id,'original');
    assert.equal(control.edges.size,0);
    assert.equal(control.common.length,0);
    assert.equal(arm.panels.filter((p,i)=>p!==control.panels[i]).length,1);
    assert.equal(arm.panel,v);
    assert.deepEqual([arm.edges.size,arm.common.length,arm.reversals,arm.leaders],expected[v.variant]);
    const cmp=variants.contrast(control,arm);
    assert.equal(cmp.shared.length,0); assert.equal(cmp.delta,null);
    assert.equal(cmp.gained.length,arm.edges.size);
    assert.equal(cmp.lost.length,0);
    const lines=variants.csv(control,arm).trim().split('\r\n');
    assert.equal(lines.length,53);
    const head=lines[0].split(',');
    assert.ok(lines.slice(1).every(s=>s.split(',')[head.indexOf('delta_reversals')]===''));
    assert.equal(lines.slice(1).filter(s=>s.split(',')[head.indexOf('candidate_shared_eight')]==='1').length,arm.common.length);
    assert.deepEqual(arm.common,Array.from({length:52},(_,i)=>1971+i).filter(y=>
      v.variant!=='he-ascii' && (v.variant!=='zh-space'||![1971,2016,2017].includes(y))));
  }
  assert.equal(JSON.stringify(originals),before);
  assert.equal(study('technology'),null);
});
test('Only seven Hebrew edges change their reversal count on the 52 shared endpoints',()=>{
  const {arms}=study('society');
  const spaced=arms.find(a=>a.id==='he-space'), tokenized=arms.find(a=>a.id==='he-tokens');
  const comparison=variants.contrast(spaced,tokenized);
  assert.equal(comparison.shared.length,52);
  assert.equal(comparison.delta,-7);
  assert.deepEqual(comparison.different,[1995,1996,2000,2004,2006,2008,2010]);
  assert.equal(variants.contrast(tokenized,spaced).delta,7);
  assert.deepEqual([...spaced.edges].filter(([,e])=>e.changed).map(([y])=>y),
    [...tokenized.edges].filter(([,e])=>e.changed).map(([y])=>y));
});
test('A different calendar, changed anchor, duplicate arm or wrong baseline cannot enter a comparison',()=>{
  const list=originals.filter(p=>p.theme==='colors');
  for (const damage of [
    v=>v.rows[0][1]='.000001', v=>v.rows.shift(),v=>v.edition='2019',v=>v.terms[1]='cyan',
    v=>v.source.baseline_comparison.sha256='0'.repeat(64),v=>v.corpus='zh'
  ]) {
    const copy=structuredClone(alternatives);
    damage(copy.find(p=>p.variant==='ru-e'));
    assert.throws(()=>variants.study(list,copy));
  }
  assert.throws(()=>variants.study(list,[...alternatives,alternatives.find(p=>p.variant==='ru-e')]));
});

test('Labels, query syntax and identifiers cannot trade places',()=>{
  const list=originals.filter(p=>p.theme==='society');
  const altered=change=>{
    const copy=structuredClone(alternatives);
    const space=copy.find(v=>v.variant==='he-space'),hyphen=copy.find(v=>v.variant==='he-tokens');
    change(space,hyphen);
    return copy;
  };
  for (const change of [
    (a,b)=>{[a.variant,b.variant]=[b.variant,a.variant];},
    (a,b)=>{a.terms[1]=b.terms[1];a.source.url=b.source.url;},
    (a,b)=>{a.source.url=b.source.url;},
    (a,b)=>{b.source.url=input.queryURL({terms:[...b.terms,b.source.control],corpus:'iw',start:1970,end:2022}).replace('%5B','').replace('%5D','');},
    a=>{a.source.url+='&smoothing=3';},
    a=>{a.source.url=a.source.url.replace('year_start=1970','year_start=1971');}
  ]) assert.throws(()=>variants.study(list,altered(change)),/Incompatible spelling archive/);
});
