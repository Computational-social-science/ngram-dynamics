// Compare entire queries on actual calendar endpoints. No fallback between spellings.
((root, make) => {
  if (typeof module==='object' && module.exports) module.exports=make(require('./season-model.js'),require('./pair-values.js'),require('./studio-input.js'));
  else root.StudioVariants=make(root.SeasonRanks,root.NgramPair,root.StudioInput);
})(globalThis, (model, pair, input) => {
  'use strict';
  const registry={
    colors:{language:'ru',slots:[2,3],labels:{'ru-e':['зеленый','желтый']}},
    politics:{language:'zh-CN',slots:[3],labels:{'zh-space':['独裁 制']}},
    society:{language:'he',slots:[1],labels:{
      'he-space':['בית ספר'],'he-ascii':['בית-ספר'],'he-tokens':['בית - ספר']
    }}
  };

  function check(test) {
    if (!test) throw RangeError('Incompatible spelling archive');
  }
  function checkPanel(original,other,slots,replacements) {
    const prior=other.source.baseline_comparison;
    check(original.source.sha256===prior.sha256 && original.corpus===other.corpus &&
      original.language===other.language && original.edition===other.edition && other.edition==='current' &&
      original.source.control===other.source.control && other.terms.length===4 && new Set(other.terms).size===4);
    check(slots.every((slot,i)=>other.terms[slot]===replacements[i]));
    // The label and the actual Viewer expression must describe the same arm.
    const expected=input.queryURL({terms:[...other.terms,other.source.control],corpus:other.corpus,
      start:original.rows[0][0],end:original.rows.at(-1)[0]});
    const actual=new URL(other.source.url);
    actual.search=actual.searchParams.toString();
    check(actual.href===expected);
    const fixed=original.terms.filter((_,i)=>!slots.includes(i));
    check(JSON.stringify(fixed)===JSON.stringify(prior.unchanged_terms));
    original.terms.forEach((term,i)=>check((term!==other.terms[i])===slots.includes(i)));
    check(original.rows.length===other.rows.length);
    other.rows.forEach(([year,...row],k)=>{
      const baseline=original.rows[k];
      check(year===baseline[0] && row.length===4);
      row.forEach((v,j)=>{
        if (!slots.includes(j)) check(pair.decimal(v)?.display===pair.decimal(baseline[j+1])?.display);
      });
    });
  }

  function study(originals,all) {
    const theme=originals[0]?.theme, spec=registry[theme];
    if (!spec || !Object.hasOwn(registry,theme)) return null;
    const {language,slots,labels}=spec, ids=Object.keys(labels);
    const original=originals.find(g=>g.language===language);
    const alternatives=all.filter(g=>g.theme===theme);
    check(original && originals.length===8 && new Set(originals.map(g=>g.language)).size===8 &&
      originals.every(g=>g.theme===theme && g.edition==='current') && alternatives.length===ids.length);
    const panelsById=ids.map(id=>{
      const panel=alternatives.find(g=>g.variant===id);
      check(panel);
      checkPanel(original,panel,slots,labels[id]);
      return panel;
    });
    const fixed=originals.filter(p=>p!==original).map(p=>model.ranks(p.rows));
    const arms=[original,...panelsById].map(panel=>{
      const points=model.ranks(panel.rows), report=model.measure(points);
      const edges=new Map(report.edges.map(edge=>[edge.year,edge]));
      const common=model.compare([points,...fixed]).common;
      return {
        panel, id:panel.variant||'original', points, edges, common, years:report.years,
        panels:originals.map(g=>g===original?panel:g),
        reversals:edges.size?report.edges.reduce((n,e)=>n+e.distance,0):null,
        leaders:edges.size?report.edges.filter(e=>e.changed).length:null
      };
    });
    return {theme,language,arms,slots};
  }

  // The difference is undefined if no edge was eligible for both rosters.
  function contrast(first,last) {
    const old=[...first.edges.keys()], current=[...last.edges.keys()];
    const shared=old.filter(y=>last.edges.has(y));
    const gained=current.filter(y=>!first.edges.has(y));
    const lost=old.filter(y=>!last.edges.has(y));
    const deltaAt=y=>last.edges.get(y).distance-first.edges.get(y).distance;
    const different=shared.filter(y=>deltaAt(y)!==0);
    const delta=shared.length?shared.reduce((sum,y)=>sum+deltaAt(y),0):null;
    return {shared,gained,lost,different,delta};
  }

  function pairsAt(arm,year) {
    const k=year-arm.points[0].year;
    return model.reversedPairs(arm.points[k-1],arm.points[k]);
  }
  function pairList(arm,year) {
    return pairsAt(arm,year)?.map(([i,j])=>'p'+(i+1)+':p'+(j+1)).join('|')??'';
  }

  function csv(first,last) {
    const group=first.panel.corpus+'/'+first.panel.theme;
    const header=['group','reference','candidate','from','to','reference_eligible','candidate_eligible',
      'newly_eligible','lost','shared','reference_reversals','candidate_reversals','delta_reversals',
      'reference_leader_changed','candidate_leader_changed','reference_shared_eight','candidate_shared_eight',
      'both_shared_eight','reference_pairs','candidate_pairs','reference_terms','candidate_terms'];
    const rows=first.points.slice(1).map(({year})=>{
      const a=first.edges.get(year),b=last.edges.get(year);
      const ca=first.common.includes(year),cb=last.common.includes(year);
      return [group,first.id,last.id,year-1,year,+!!a,+!!b,+(!a && !!b),+(!!a && !b),+(!!a && !!b),
        a?.distance,b?.distance,a&&b?b.distance-a.distance:null,a?+a.changed:null,b?+b.changed:null,
        +ca,+cb,+(ca&&cb),pairList(first,year),pairList(last,year),
        first.panel.terms.join('|'),last.panel.terms.join('|')];
    });
    return [header,...rows].map(row=>row.join(',')).join('\r\n')+'\r\n';
  }
  return Object.freeze({study,contrast,pairsAt,csv});
});
