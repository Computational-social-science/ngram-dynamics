const {test}=require('node:test');
const assert=require('node:assert/strict');
const {ranks,measure,compare,gapChange}=require('../docs/i18n/season-model.js');
const rows=(...annual)=>annual.map((values,i)=>[2000+i,...values]);

test('All supported list lengths use the full upper triangle, even with no usable edge',()=>{
  for (let n=4;n<=20;n++) {
    const a=Array.from({length:n},(_,i)=>String(i+1)+'e-5');
    const points=ranks(rows(a,a.slice().reverse(),a));
    const m=measure(points);
    assert.deepEqual(m.edges.map(e=>e.distance),[n*(n-1)/2,n*(n-1)/2]);
    assert.equal(m.matrix.flat().reduce((x,y)=>x+y,0),2*n*(n-1));
    const invalid=measure(ranks(rows(a.map(()=>'0'),a.map(()=>null))));
    assert.equal(invalid.matrix.length,n);
    assert.equal(invalid.edges.length,0);
    assert.equal(invalid.years,0);
  }
  for(const n of [3,21]) assert.throws(()=>ranks(rows(Array(n).fill('.1'))));
  assert.throws(()=>ranks(rows(Array(4).fill('.1'),Array(5).fill('.2'))));
});

test('Reasons and support survive missing cells and a lower-ranked exchange',()=>{
  const a=['.4','.3','.2','.1'], b=['.4','.3','.1','.2'];
  const v=ranks(rows(a,b,[null,'0','.10','.1'],b,a));
  assert.deepEqual(v[2].absent,[0]);
  assert.deepEqual(v[2].zeros,[1]);
  assert.deepEqual(measure(v).edges,[{year:2001,distance:1,changed:false},{year:2004,distance:1,changed:false}]);
  const u=ranks(rows(a,b,a,a,['.40','.4','.3','.1']));
  assert.deepEqual(compare([u,v]).common,[2001]);
  assert.equal(gapChange(rows(a,b,[null,'0','.10','.1']),2,0,1),null);
  assert.equal(gapChange([[2000,...a],[2002,...b]],1,2,3),null);
});

test('A relative gain is possible while both terms decline, with exact decimal subtraction',()=>{
  const raw=rows(['.000009','.000008','.000002','.000001'],['.000005','.000007','.000002','.000001']);
  assert.deepEqual(gapChange(raw,1,0,1),{a:'-4',b:'-1',before:'1',after:'-2',change:'-3',reversal:true});
  const close=rows(['1.00000000000000000001e-6','1e-6','.01','.02'],['1e-6','1.00000000000000000001e-6','.01','.02']);
  assert.equal(gapChange(close,1,0,1).change,'-0.00000000000000000002');
  assert.equal(gapChange(close,1,0,1).reversal,true);
  assert.equal(gapChange(raw,0,0,1),null);
  assert.equal(gapChange(raw,1,1,1),null);
  assert.equal(gapChange(rows(raw[0].slice(1),['.3','.2','.1','.10']),1,0,1),null);
});

const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const input=require('../docs/i18n/studio-input.js');
const source=name=>fs.readFileSync(path.join(__dirname,'../docs/i18n',name),'utf8');
const snapshot=name=>{
  const raw=source(name).trim();
  return JSON.parse(raw.slice(raw.indexOf('{'),-1));
};

test('Every interface has the same controls and every visible key has a translation',()=>{
  const context={window:{}};
  vm.runInNewContext(source('studio-labels.js'),context);
  const text=context.window.STUDIO_TEXT;
  assert.deepEqual(Object.keys(text).sort(),['de','en','es','fr','he','it','ru','zh-CN']);
  const keys=Object.keys(text.en).sort();
  for (const lang of Object.values(text)) {
    assert.deepEqual(Object.keys(lang).sort(),keys);
    assert.ok(Object.values(lang).every(v=>typeof v==='string' && v.trim()));
  }
  for (const [,key] of source('studio.html').matchAll(/data-i="([^"]+)"/g)) assert.ok(keys.includes(key),key);
});
test('A literal query preserves case, accents, maqaf, hyphens and spacing, with no operator or duplicate',()=>{
  const query=input.request('en','a, A, français, בית־ספר, thirty-two, space bar',1800,2022);
  assert.equal(query.terms.join(','),'a,A,français,בית־ספר,thirty-two,space bar');
  assert.equal(new URL(input.queryURL(query)).searchParams.get('content'),'a,A,français,בית־ספר,[thirty-two],space bar');
  assert.deepEqual(input.request('zh','冬天，夏天\n春天,秋天',1970,2000).terms,['冬天','夏天','春天','秋天']);
  for (const bad of ['a,b,c','a,b,c,a','a,é,e\u0301,b','a,b,c,=1+2','a,b,c,(x)','a,b,c,<b>','a,b,*,:','a,b,c,___']) {
    assert.throws(()=>input.request('en',bad,1900,2000),/termErr/);
  }
  assert.throws(()=>input.request('en','a,b,c,d',2022,2022),/yearErr/);
  assert.throws(()=>input.request('en','a,b,c,d',1799,2022),/yearErr/);
});
test('Imported Viewer number tokens retain every significant digit and exact returned label',()=>{
  const q=input.request('en','a,b,c,d',2019,2020);
  const raw='[{"ngram":"a","timeseries":[0.10000000000000000012,1.1e-8]},{"ngram":"c","timeseries":[0,0.9]}]';
  const item=input.viewer(raw,q);
  assert.deepEqual(item.rows,[[2019,'0.10000000000000000012',null,'0',null],[2020,'1.1e-8',null,'0.9',null]]);
  for (const bad of [raw.replace('"c"','"C"'),raw.replace('"c"','"a"'),raw.replace('0.9','2'),
    raw.replace('0.9','1e900'),raw.replace('0.9','-0.1'),raw.replace('0.9','true'),raw.replace('0,0.9','0'),raw+'1','{}','[]']) {
    assert.throws(()=>input.viewer(bad,q));
  }
});
test('CSV groups are isolated and absent years are explicit gaps',()=>{
  const head='year,variant,frequency\n';
  const body='1970,A,.2\n1970,"b",.30\n1970,c,.4\n1970,d,.1\n1972,A,.1\n1972,b,.2\n1972,c,.4\n1972,d,.3\n';
  const [item]=input.csv('\ufeff'+head+body);
  assert.deepEqual(item.rows[1],[1971,null,null,null,null]);
  assert.equal(measure(ranks(item.rows)).edges.length,0);
  assert.equal(input.csv(head+body.replace('.2\n',',\n').replace('A,,','A,'))[0].rows[0][1],null);
  for (const s of [body+'1970,d,.3',body.replace('1970','1780'),body.replace('.30','1.1'),
      body.replace('1970,A','1970,=A1'),body.replace('"b"','"wrong'),body.replace('1972,d','1972,ab\tcd')]) {
    assert.throws(()=>input.csv(head+s));
  }
  assert.equal(input.csv(source('data/topics.csv')).length,40);
  assert.equal(input.csv(source('data/seasons.csv')).length,24);
});
test('Eight-way support and both downloads agree with the frozen 48 panels',()=>{
  const seasons=snapshot('seasons-data.js').series.filter(s=>s.edition==='current').map(s=>({...s,theme:'seasons'}));
  const panels=[...seasons,...snapshot('topics-data.js').series];
  assert.equal(panels.length,48);
  const expected={seasons:52,colors:0,emotions:52,technology:50,politics:0,society:0};
  for (const [theme,n] of Object.entries(expected)) {
    const groups=panels.filter(g=>g.theme===theme).map(g=>{
      const points=ranks(g.rows);
      const edgeMap=new Map(measure(points).edges.map(e=>[e.year,e]));
      const item=input.archive({terms:g.terms,corpus:g.corpus,start:1970,end:2022},panels);
      assert.deepEqual(item.rows,g.rows);
      return {...g,group:g.corpus+'/'+theme,points,edgeMap};
    });
    assert.equal(groups.length,8);
    const intersection=compare(groups.map(g=>g.points)).common;
    assert.equal(intersection.length,n);
    const {annual,edges}=input.serialize(groups,intersection);
    assert.equal(edges.trim().split('\r\n').length,417);
    assert.equal(edges.trim().split('\r\n').filter(line=>line.endsWith(',1')).length,n*8);
    const imported=input.csv(annual);
    for(const [i,g] of groups.entries()) {
      assert.deepEqual(imported[i].rows,g.rows);
      assert.deepEqual(imported[i].terms,g.terms);
    }
  }
  const terms=panels.filter(g=>g.corpus==='en').flatMap(g=>g.terms).slice(0,20);
  const q={corpus:'en',terms,start:1970,end:2022};
  assert.equal(input.archive(q,panels).rows[0].length,21);
  for (const wrong of [{start:1969},{corpus:'de'},{terms:['spring','été','autumn','winter']}]) {
    assert.throws(()=>input.archive({...q,...wrong},panels),/notFound/);
  }
});

test('Repeated keys, including escaped spellings, cannot override a Viewer label or series',()=>{
  const q=input.request('en','a,b,c,d',2019,2020);
  for (const key of ['"ngram"','"\\u006egram"']) {
    assert.throws(()=>input.viewer('[{"ngram":"WRONG",'+key+':"a","timeseries":[0.1,0.3]}]',q),/badFile/);
  }
  assert.throws(()=>input.viewer('[{"ngram":"a","timeseries":[1,1],"timeseries":[0.1,0.2]}]',q),/badFile/);
  const value=input.viewer('[{"ngram":"a","timeseries":[0,1],"meta":{"label":"{ \\"ngram\\": 1 }"}}]',q);
  assert.equal(value.rows[1][1],'1');
});
