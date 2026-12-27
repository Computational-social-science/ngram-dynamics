// Literal forms and exact fractions only. An imported file never supplies a URL or executable markup.
((root, make) => {
  if (typeof module === 'object' && module.exports) module.exports = make(require('./pair-values.js'));
  else root.StudioInput = make(root.NgramPair);
})(globalThis, pair => {
  'use strict';
  const {decimal}=pair;
  function check(ok, code='badFile') {
    if (!ok) throw new RangeError(code);
  }
  function validTerms(terms) {
    check(Array.isArray(terms) && terms.length>=4 && terms.length<=20 &&
      terms.every(t=>typeof t==='string' && t.length<=128 &&
        /^[\p{L}\p{N}][\p{L}\p{N}\p{M}]*(?:(?:[ '\u2019\u05be-]| - )[\p{L}\p{N}][\p{L}\p{N}\p{M}]*)*$/u.test(t)) &&
      new Set(terms.map(t=>t.normalize('NFC'))).size===terms.length,'termErr');
    return terms;
  }
  function request(corpus,text,from,to) {
    const terms=validTerms(text.split(/[,，\r\n]+/).map(t=>t.trim()).filter(Boolean));
    check(Number.isInteger(from) && Number.isInteger(to) && from>=1800 && from<to && to<=2022,'yearErr');
    return {terms, corpus, start:from, end:to};
  }
  function fraction(value) {
    if (value===null || value==='') return null;
    check(typeof value==='string' && value.length<=100);
    try { decimal(value); } catch { throw new RangeError('badFile'); }
    return value;
  }
  function range(start,end) {
    return Array.from({length:end-start+1},(_,i)=>start+i);
  }
  function queryURL({terms,corpus,start,end}) {
    const url=new URL('https://books.google.com/ngrams/json');
    // A naked ASCII hyphen is an operator. Preserve the literal spaces inside brackets.
    const expressions=terms.map(term=>term.includes('-')?'['+term+']':term);
    url.search=new URLSearchParams({content:expressions.join(','),year_start:start,year_end:end,corpus,smoothing:0});
    return url.href;
  }

  // Only combine exact labels from the same collection and edition. Never splice years or fill gaps.
  function archive(q,series) {
    const {terms,corpus,start,end}=q, sources=new Set();
    const columns=terms.map(term=>{
      const panel=series.find(s=>s.corpus===corpus && s.edition==='current' && s.terms.includes(term)
        && s.rows[0][0]<=start && s.rows.at(-1)[0]>=end);
      check(panel,'notFound');
      sources.add(panel.source);
      const index=panel.terms.indexOf(term)+1;
      return range(start,end).map(year=>{
        const row=panel.rows[year-panel.rows[0][0]];
        check(row?.[0]===year,'notFound');
        return fraction(row[index]);
      });
    });
    return {terms, corpus, rows:range(start,end).map((y,k)=>[y,...columns.map(c=>c[k])]),sources:[...sources]};
  }

  // Quote every JSON number token before parsing so the source significand is never rounded.
  function viewer(text,q) {
    check(text.length<=2_000_000);
    const tokens=/"(?:[^"\\]|\\.)*"(?:\s*:)?|[{}]|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/g;
    const objects=[];
    let data;
    try {
      const encoded=text.replace(tokens,m=>{
        if (m==='{') objects.push(new Set());
        else if (m==='}') objects.pop();
        else if (m.startsWith('"')) {
          if (m.endsWith(':')) {
            const key=JSON.parse(m.slice(0,-1));
            check(!objects.at(-1).has(key));
            objects.at(-1).add(key);
          }
        } else return '"'+m+'"';
        return m;
      });
      data=JSON.parse(encoded);
    } catch { throw new RangeError('badFile'); }
    const {terms,start,end,corpus}=q, cols=new Map();
    check(Array.isArray(data) && data.length>0 && data.length<=terms.length);
    for (const item of data) {
      check(item && terms.includes(item.ngram) && !cols.has(item.ngram) &&
        Array.isArray(item.timeseries) && item.timeseries.length===end-start+1);
      cols.set(item.ngram,item.timeseries.map(fraction));
    }
    return {terms,corpus,rows:range(start,end).map((year,k)=>[year,...terms.map(t=>cols.get(t)?.[k]??null)])};
  }

  // Limited CSV dialect: a single line per record, optionally quoted cells, no embedded newlines.
  function record(line) {
    const fields=[];
    for (let i=0;i<=line.length;) {
      let text='';
      if (line[i]==='"') {
        i++;
        for (;;) {
          check(i<line.length);
          const ch=line[i++];
          if (ch!=='"') text+=ch;
          else if (line[i]==='"') { text+='"'; i++; }
          else break;
        }
        check(i===line.length || line[i]===',');
      } else {
        while (i<line.length && line[i]!==',') {
          check(line[i]!=='"');
          text+=line[i++];
        }
      }
      fields.push(text);
      check(fields.length<=12);
      i++;
    }
    return fields;
  }
  function csv(text) {
    check(typeof text==='string' && text.length<=2_000_000);
    const lines=text.replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/);
    check(lines.length>=2 && lines.length<=50001);
    const head=record(lines.shift());
    check(new Set(head).size===head.length && ['year','variant','frequency'].every(k=>head.includes(k)));
    const groups=new Map();
    for (const line of lines) {
      check(line.length<=1024);
      const fields=record(line);
      check(fields.length===head.length);
      const get=k=>fields[head.indexOf(k)];
      const group=get('group')??'custom', label=get('variant'), year=Number(get('year'));
      check(/^[\p{L}\p{N}][\p{L}\p{M}\p{N}._/ -]{0,79}$/u.test(group) &&
        /^\d{4}$/.test(get('year')) && year>=1800 && year<=2022 && label.length<=128);
      if (!groups.has(group)) groups.set(group,{terms:new Set(),years:new Map()});
      check(groups.size<=64);
      const {terms,years}=groups.get(group);
      terms.add(label);
      check(terms.size<=20);
      if (!years.has(year)) years.set(year,new Map());
      check(!years.get(year).has(label));
      years.get(year).set(label,fraction(get('frequency')));
    }
    return [...groups].map(([group,values])=>{
      const terms=validTerms([...values.terms]);
      const years=values.years;
      check(years.size>=2);
      const rows=range(Math.min(...years.keys()),Math.max(...years.keys()))
        .map(y=>[y,...terms.map(t=>years.get(y)?.get(t)??null)]);
      return {group,terms,rows};
    });
  }
  function status(p) {
    if (p.rank) return 'ok';
    if (p.reason!=='missing') return p.reason;
    return [p.absent.length?'missing':'',p.zeros.length?'zero':''].filter(Boolean).join('+');
  }
  function serialize(groups,common) {
    const annual=[['group','year','variant','frequency','rank','status']];
    const edges=[['group','from','to','from_status','to_status','eligible','reversals','pairs','leader_changed','shared']];
    const matched=common && new Set(common);
    for (const {group,terms,rows,points,edgeMap} of groups) {
      const n=terms.length;
      rows.forEach(([year,...values],k)=>{
        const p=points[k];
        terms.forEach((t,i)=>annual.push([group,year,t,values[i],p.rank?.[i],status(p)]));
        if (k) {
          const edge=edgeMap.get(year);
          edges.push([group,year-1,year,status(points[k-1]),status(p),Number(!!edge),
            edge?.distance,n*(n-1)/2,edge?Number(edge.changed):null,matched?Number(matched.has(year)):null]);
        }
      });
    }
    const format=lines=>lines.map(row=>row.join(',')).join('\r\n')+'\r\n';
    return {annual:format(annual),edges:format(edges)};
  }
  return {request,archive,queryURL,viewer,csv,validTerms,status,serialize};
});
