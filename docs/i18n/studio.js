(() => {
  'use strict';
  const $=id=>document.getElementById(id);
  const labels=window.STUDIO_TEXT, input=window.StudioInput;
  const model=window.SeasonRanks, chart=window.StudioChart;
  if (!labels || !input || !model || !chart || !window.NGRAM_TOPICS || !window.NGRAM_SEASONS || !window.NGRAM_ENGLISH) return;
  const {put,table}=chart;
  const names={en:'English','zh-CN':'简体中文',fr:'Français',de:'Deutsch',es:'Español',it:'Italiano',ru:'Русский',he:'עברית'};
  const themes=['seasons','colors','emotions','technology','politics','society'];
  const seasons=window.NGRAM_SEASONS.series.filter(s=>s.edition==='current').map(s=>({...s,theme:'seasons'}));
  const panels=[...seasons,...window.NGRAM_TOPICS.series];
  const four={...window.NGRAM_ENGLISH.series.find(s=>s.corpus==='en'),terms:window.NGRAM_ENGLISH.terms,language:'en',edition:'current'};
  const query=new URLSearchParams(location.search);
  const valid=(key,choices,otherwise)=>choices.includes(query.get(key))?query.get(key):otherwise;
  const loopback=location.protocol==='http:' && location.hostname==='127.0.0.1';
  const publicSite='https://computational-social-science.github.io/ngram-dynamics/i18n/';
  const route=file=>loopback?publicSite+file:file;
  const fmt=new Intl.NumberFormat('en',{maximumSignificantDigits:6,useGrouping:false});
  const ppm=v=>v==null?'—':fmt.format(Number(v)*1e6);
  const sign=n=>n>0?'+'+n:String(n);
  const isolate=value=>'\u2066'+value+'\u2069';
  const yearsOf=g=>isolate(g.rows[0][0]+'–'+g.rows.at(-1)[0]);
  // The focus may be any of the eight rows. Only the affected collection is replaced.
  let trial, activeArm, baseArm, testArm, drawForms, failedForms=false;
  const tabNames={'he-space':'heGap','he-ascii':'heAscii','he-tokens':'heTokens'};
  const variantModel=window.StudioVariants;
  const originalGroup=(target=theme)=>panels.filter(p=>p.theme===target);
  const studies=new Map(), variantThemes=['colors','politics','society'];
  function studyFor(target) {
    if (!studies.has(target)) {
      try {
        studies.set(target,variantModel.study(originalGroup(target),window.NGRAM_TOPIC_VARIANTS.series));
      } catch {
        studies.set(target,null);
      }
    }
    return studies.get(target);
  }
  // Only offer validated lists to custom word selection, including when an asset is stale.
  const archive=()=>[...panels,four,...variantThemes.flatMap(target=>
    studyFor(target)?.arms.slice(1).map(a=>a.panel) || [])];
  const themeGroup=()=>activeArm?.panels||originalGroup();

  function setStudy(id='original',against,compared) {
    trial=activeArm=baseArm=testArm=drawForms=null;
    failedForms=false;
    if (!variantThemes.includes(theme)) return;
    trial=studyFor(theme);
    if (!trial) { failedForms=true; return; }
    const [original,first]=trial.arms;
    activeArm=trial.arms.find(a=>a.id===id)||original;
    testArm=activeArm===original?(trial.arms.slice(1).find(a=>a.id===compared)||first):activeArm;
    baseArm=trial.arms.find(a=>a.id===against && a!==testArm)||original;
    if (activeArm===original) baseArm=original;
  }
  const armName=arm=>{
    if (arm.id==='original') return trial.language==='he'?t.heMa:t.literal;
    return t[tabNames[arm.id]]||t.replacement;
  };
  const termList=arm=>trial.slots.map(i=>arm.panel.terms[i]);
  const quoted=term=>'‘'+term+'’';
  const armText=arm=>armName(arm)+' · '+termList(arm).map(quoted).join(' / ');
  function switchArm(arm,ref=trial.arms[0]) {
    stop();
    activeArm=arm;
    testArm=arm.id==='original'?trial.arms[1]:arm;
    baseArm=ref===testArm || arm.id==='original'?trial.arms[0]:ref;
    lang=trial.language;
    display(null);
  }
  function releaseUrl(id) {
    if (urls[id]) URL.revokeObjectURL(urls[id]);
    delete urls[id];
    $(id).removeAttribute('href');
  }
  function saveUrl(id,content,name) {
    releaseUrl(id);
    urls[id]=URL.createObjectURL(new Blob([content],{type:'text/csv;charset=utf-8'}));
    $(id).href=urls[id];
    $(id).download=name+'.csv';
  }
  function formTools() {
    drawForms=null;
    releaseUrl('compare-csv');
    $('form-tools').hidden=custom;
    $('form-detail').hidden=custom || !trial;
    $('form-switch').hidden=!trial;
    $('form-shortcuts').hidden=!!trial || failedForms;
    $('form-error').hidden=!failedForms;
    if (custom || failedForms) return;
    if (!trial) {
      const box=$('form-shortcuts');
      box.replaceChildren();
      put(box,'span',t.formStart);
      for (const [target,language] of [['colors','ru'],['politics','zh-CN'],['society','he']]) {
        const btn=put(box,'button',t[target]+' · '+names[language]);
        btn.dataset.theme=target;
        btn.onclick=()=>{
          $('theme').value=theme=target;
          lang=language;
          setStudy();
          display(null);
          $('form-options').querySelector('button')?.focus({preventScroll:true});
        };
      }
      return;
    }
    $('form-title').textContent=t.spellings+' · '+names[trial.language];
    $('form-kicker').textContent=names[trial.language]+' · '+t[theme]+' · '+yearsOf(activeArm.panel);
    const box=$('form-options');
    box.replaceChildren();
    for (const arm of trial.arms) {
      const btn=put(box,'button');
      btn.dataset.variant=arm.id;
      btn.setAttribute('aria-pressed',activeArm===arm);
      put(btn,'span',armName(arm));
      const text=put(btn,'bdi',termList(arm).map(quoted).join(' / '));
      text.dir=trial.language==='he'?'rtl':'auto';
      btn.onclick=()=>{
        switchArm(arm);
        $('form-options').querySelector('[aria-pressed=true]').focus({preventScroll:true});
      };
    }
    const caveat=trial.language==='ru'?t.ruHint:t.spaceHint;
    $('form-warning').textContent=caveat;
    const results=trial.arms.map(arm=>{
      const btn=document.createElement('button');
      btn.type='button';
      btn.dataset.variant=arm.id;
      btn.title=t.expanded;
      for (const [i,term] of termList(arm).entries()) {
        if (i) btn.append(' / ');
        put(btn,'i',term).dir='auto';
      }
      btn.onclick=()=>{
        switchArm(arm);
        $('form-results').querySelector('[aria-pressed=true]').focus({preventScroll:true});
      };
      btn.setAttribute('aria-pressed',activeArm===arm);
      return [btn,arm.years,arm.edges.size,arm.common.length,arm.reversals,arm.leaders];
    });
    const resultsTable=table($('form-results'),names[trial.language]+' · '+t.formCalendar+' / 53 · '+t.formEdges+' / 52',
      [t.forms,t.formCalendar,t.formEdges,t.formEight,t.formPair,t.leaders],results);
    for (const row of resultsTable.tBodies[0].rows) {
      [...row.cells].forEach((cell,i)=>{cell.dataset.head=resultsTable.tHead.rows[0].cells[i].textContent;});
    }
    const shortcut=$('he-contrast');
    shortcut.hidden=trial.language!=='he';
    if (!shortcut.hidden) {
      shortcut.textContent=t.heGap+' ↔ '+t.heTokens;
      shortcut.onclick=()=>switchArm(trial.arms.find(a=>a.id==='he-tokens'),trial.arms.find(a=>a.id==='he-space'));
    }
    options('form-a',trial.arms.filter(a=>a!==testArm).map(a=>[a.id,armText(a)]),baseArm.id);
    options('form-b',trial.arms.slice(1).map(a=>[a.id,armText(a)]),testArm.id);
    for (const id of ['form-a','form-b']) $(id).disabled=$(id).options.length<2;
    const baseline=trial.arms[0];
    $('form-a').onchange=()=>switchArm(testArm,trial.arms.find(a=>a.id===$('form-a').value));
    $('form-b').onchange=()=>switchArm(trial.arms.find(a=>a.id===$('form-b').value),baseArm);
    const comparison=variantModel.contrast(baseArm,testArm);
    const readings=[baseArm,testArm].map((arm,i)=>({language:i?'B':'A',terms:arm.panel.terms,
      points:arm.points,edgeMap:arm.edges}));
    const draw=chart.overview($('form-lines'),readings,{A:'A',B:'B'},{...t,collection:t.forms},(row,y)=>{
      stop();
      const arm=row===readings[0]?baseArm:testArm;
      // Both comparison traces always move together. Selecting a year never swaps their identities.
      if (y!=null) { showYear(y); return; }
      if (arm===testArm) switchArm(testArm,baseArm);
      else if (arm===baseline) {
        activeArm=baseline; lang=trial.language; display(null);
      } else switchArm(baseArm,testArm);
    });
    const stats=$('form-stats');
    stats.replaceChildren();
    for (const [key,value] of [['formGain',comparison.gained.length],['formLoss',comparison.lost.length],
        ['formShared',comparison.shared.length],['formDelta',comparison.delta===null?'—':sign(comparison.delta)]]) {
      const item=put(stats,'div');
      put(item,'strong',value).dir='ltr';
      put(item,'span',t[key]);
    }
    $('form-interpretation').textContent=comparison.delta===null?t.noEstimate:
      t.formDelta+' · '+isolate('B − A = '+sign(comparison.delta));
    const jumps=$('form-jumps');
    jumps.replaceChildren();
    for (const y of comparison.different) {
      const btn=put(jumps,'button');
      btn.dataset.year=y;
      put(btn,'b',y);
      put(btn,'span',baseArm.edges.get(y).distance+' → '+testArm.edges.get(y).distance);
      btn.onclick=()=>{stop();showYear(y);};
    }
    drawForms=y=>{
      $('form-year').textContent=y;
      const box=$('form-flips');
      box.replaceChildren();
      for (const [i,arm] of [baseArm,testArm].entries()) {
        const row=put(box,'div',null,'arm-flips');
        const pairs=variantModel.pairsAt(arm,y);
        put(row,'b',(i?'B':'A')+' · '+(pairs?.length??'—')).dir='ltr';
        if (!pairs?.length) put(row,'span',pairs?t.stable:y===arm.points[0].year?t.initial:t.gap);
        else for (const [j,k] of pairs) {
          const item=put(row,'span');
          item.dir='ltr';
          put(item,'i',arm.panel.terms[j]).dir='auto';
          item.append(' ⇄ ');
          put(item,'i',arm.panel.terms[k]).dir='auto';
        }
      }
      draw(y-baseArm.points[0].year,readings[activeArm===baseArm?0:1]);
      for (const btn of jumps.children) btn.setAttribute('aria-pressed',Number(btn.dataset.year)===y);
    };
    saveUrl('compare-csv',variantModel.csv(baseArm,testArm),'ngram-'+theme+'-'+baseArm.id+'-vs-'+testArm.id);
    const provenance=$('form-provenance');
    provenance.replaceChildren();
    put(provenance,'p',t.sameCheck);
    for (const arm of trial.arms) {
      const {source,rows}=arm.panel;
      const record=put(provenance,'div',null,'form-record');
      const url=new URL(source.url);
      if (url.origin!=='https://books.google.com' || url.pathname!=='/ngrams/json') continue;
      const link=put(record,'a',armName(arm)+' ↗');
      link.href=url.href;
      link.rel='noreferrer';
      const expressions=url.searchParams.get('content').split(',');
      for (const i of trial.slots) {
        const line=put(record,'div');
        put(line,'code',expressions[i]).dir='auto';
        line.append(' · '+(rows.every(r=>r[i+1]===null)?t.notReturned:t.direct));
      }
      if (source.excluded_response_labels?.length)
        put(record,'p',t.otherReturned+' · '+source.excluded_response_labels.map(quoted).join(' / '));
      const overlap=source.baseline_comparison?.excluded_overlap||[];
      if (overlap.length && overlap.every(o=>o.changed_years?.length===0)) put(record,'p',t.overlapSame);
      for (const o of overlap) if (o.changed_years?.length)
        put(record,'p',quoted(o.label)+' · '+t.overlapDiff+' · '+o.changed_years.join(', '));
      put(record,'code',source.sha256).dir='ltr';
    }
  }
  const formPanel=()=>themeGroup().find(g=>g.language===$('lang').value);
  const request=()=>input.request(formPanel().corpus,$('terms').value,$('from').valueAsNumber,$('to').valueAsNumber);
  let ui=valid('ui',Object.keys(labels),'en'), t=labels[ui];
  let theme=valid('theme',themes,'seasons'), lang=valid('lang',Object.keys(names),ui);
  let focus,groups,match,drawOverview,drawDetail,timer,locked=false,custom=false,customResult;
  let token=null,sequence=0,imports=[],year=Number(query.get('year')),auto=true;
  const urls={};
  function options(id,items,value) {
    const el=$(id);
    el.replaceChildren();
    items.forEach(([key,label])=>{
      const opt=new Option(label,String(key));
      opt.dir='auto';
      el.add(opt);
    });
    if (value!=null) el.value=String(value);
  }
  function translate() {
    t=labels[ui];
    document.documentElement.lang=ui;
    document.documentElement.dir=ui==='he'?'rtl':'ltr';
    document.title=t.title+' · Ngram Dynamics';
    for (const el of document.querySelectorAll('[data-i]')) el.textContent=t[el.dataset.i];
    for (const id of ['ui','year','back','forward']) $(id).setAttribute('aria-label',t[id]);
    $('play').textContent=timer?t.pause:t.play;
    options('ui',Object.entries(names).filter(([id])=>labels[id]),ui);
    options('theme',themes.map(k=>[k,t[k]]),theme);
    options('lang',Object.entries(names),lang);
    $('home').href=route('index.html');
    $('english').href=$('regions').href=route('english.html?ui='+(ui==='zh-CN'?ui:'en'));
  }
  function address() {
    const data={lang,ui,theme};
    if (!custom) {
      data.year=year;
      if (activeArm && activeArm.id!=='original') data.variant=activeArm.id;
      if (baseArm && baseArm.id!=='original') data.against=baseArm.id;
      if (activeArm?.id==='original' && testArm!==trial.arms[1]) data.compared=testArm.id;
    }
    else if (focus.example) Object.assign(data,{example:'english',year});
    else data.mode='custom';
    if (location.protocol!=='file:') {
      try { history.replaceState(null,'','?'+new URLSearchParams(data)+location.hash); } catch { /* sandboxed frame */ }
    }
    const selected=Math.max(1970,year);
    $('lab').href=route('lab.html?'+new URLSearchParams({lang,ui,edition:'current',scope:'eight',mode:'rank',from:1970,to:2022,year:selected}));
    $('seasons').href=route('seasons.html?'+new URLSearchParams({lang,ui:ui==='zh-CN'?ui:'en',year:selected}));
  }
  function analyze(item) {
    const points=model.ranks(item.rows), report=model.measure(points);
    const edgeMap=new Map(report.edges.map(e=>[e.year,e]));
    return {...item,points,report,edgeMap,group:item.group||[item.corpus,item.theme||'custom',item.variant].filter(Boolean).join('/'),
      origin:item.origin||'archive',sources:item.sources||(item.source?[item.source]:[])};
  }
  function downloads() {
    const result=input.serialize(groups,match?.common);
    for (const [id,content] of [['csv',result.annual],['edges',result.edges]]) {
      const suffix=!custom && activeArm && activeArm.id!=='original'?'-'+activeArm.id:'';
      saveUrl(id,content,'ngram-'+(custom?'custom':theme)+suffix+'-'+(id==='csv'?'annual':'transitions'));
    }
  }
  function evidence() {
    const box=$('records');
    box.replaceChildren();
    for (const src of focus.sources) {
      const row=put(box,'div',null,'record');
      const url=src.url||src.request_url;
      if (url?.startsWith('https://books.google.com/ngrams/json?')) {
        const a=put(row,'a','Google Books ↗');
        a.href=url;
        a.rel='noreferrer';
      }
      if (src.retrieved_utc) put(row,'span',src.retrieved_utc.slice(0,10));
      put(row,'code',src.sha256||src.raw_sha256);
      if (src.excluded_response_labels?.length) put(row,'p',t.omitted+' · '+src.excluded_response_labels.join(' / '));
    }
    if (!focus.sources.length) put(box,'p',t.user+' · '+focus.group);
  }
  function support() {
    $('support').hidden=custom;
    if (custom) return;
    const common=match.common.length;
    $('matched').textContent=common?t.common+' · '+common+' / '+(focus.rows.length-1):t.noCommon;
    const rows=groups.map((g,i)=>{
      const m=match.values[i], signal=g.report.edges.length;
      return [names[g.language],signal,signal?g.report.edges.filter(e=>e.distance>0).length:null,
        signal?g.report.edges.filter(e=>e.changed).length:null,m.reorder,m.leaders];
    });
    table($('support-table'),t.common+' · '+common,[t.collection,t.supported,t.change,t.leaders,
      t.matched+' · '+t.change,t.matched+' · '+t.leaders],rows);
  }
  function summary() {
    const {terms,report}=focus;
    const edges=report.edges, n=edges.length;
    const root=$('summary');
    root.replaceChildren();
    for (const [label,value] of [[t.supported,n+' / '+(focus.rows.length-1)],
        [t.change,n?edges.filter(e=>e.distance).length:'—'],[t.leaders,n?edges.filter(e=>e.changed).length:'—']]) {
      const stat=put(root,'div');
      put(stat,'strong',value).dir='ltr';
      put(stat,'span',label);
    }
    const ranked=report.matrix.map((counts,id)=>[terms[id],...counts.map((v,j)=>!n || id===j?null:v)]);
    const matrix=table($('matrix'),t.supported+' · '+n,[t.word,...terms],ranked);
    const max=Math.max(...report.matrix.flat());
    if (max) for (const row of matrix.tBodies[0].rows) {
      for (const cell of [...row.cells].slice(1)) {
        const value=Number(cell.textContent);
        if (value) {
          cell.style.backgroundColor='rgba(23,123,124,'+(.08+.26*value/max)+')';
          if (value===max) cell.className='peak';
        }
      }
    }
  }
  function showPair(i) {
    const {terms,points,rows}=focus;
    const p=points[i], prev=points[i-1], namesAB=[$('a'),$('b')];
    if (auto) {
      let a=p.order?.[0]??0,b=p.order?.[1]??1;
      if (p.rank && prev?.rank) {
        outer: for (const x of p.order) {
          for (const y of prev.order) {
            if (p.rank[x]<p.rank[y] && prev.rank[x]>prev.rank[y]) {
              a=x; b=y; break outer;
            }
          }
        }
      }
      $('a').value=a;
      $('b').value=b;
    }
    const [a,b]=namesAB.map(el=>Number(el.value));
    namesAB.forEach((el,j)=>[...el.options].forEach(opt=>opt.disabled=Number(opt.value)===[b,a][j]));
    const changes=model.gapChange(rows,i,a,b);
    $('edge-label').textContent=isolate((prev?prev.year+' → ':'')+year)+' · '+(names[focus.language]||focus.group);
    $('deltas').replaceChildren();
    $('verdict').textContent=changes?(changes.reversal?t.reverse:t.steady):t.noEdge;
    if (!changes) return;
    const exact=(k,id)=>window.NgramPair.decimal(rows[k][id+1]).display;
    table($('deltas'),t.units,[t.word,prev.year,year,t.diff],[
      ['A · '+terms[a],exact(i-1,a),exact(i,a),changes.a],
      ['B · '+terms[b],exact(i-1,b),exact(i,b),changes.b],
      [t.pairGap,changes.before,changes.after,changes.change]]);
  }
  function showYear(y) {
    const {terms,rows,points,edgeMap}=focus;
    const start=rows[0][0],end=rows.at(-1)[0];
    year=Number.isInteger(y) && y>=start && y<=end?y:end;
    const k=year-start, p=points[k], prev=points[k-1], edge=edgeMap.get(year);
    $('year').value=year;
    $('at').textContent=year;
    $('back').disabled=!k;
    $('forward').disabled=year===end;
    const failure=point=>input.status(point).split('+').map(s=>s==='missing'?t.absent:t[s]).join(' + ');
    $('notice').textContent=edge?
      (edge.changed?t.changed:edge.distance?t.internal:t.stable)+' · '+t.events+' '+edge.distance+'/'+(terms.length*(terms.length-1)/2):
      !p.rank?failure(p):prev?prev.year+' · '+failure(prev):t.initial;
    $('where').textContent=(names[focus.language]||focus.group)+' · '+year;
    $('chosen').textContent=(names[focus.language]||focus.group)+' · '+t.ranking;
    $('selection').textContent=p.rank?year+' · '+terms[p.order[0]]+'  #1':year+' · '+t.gap;
    if (!custom) {
      drawOverview(k,focus);
      drawForms?.(year);
    }
    drawDetail(k);
    const ids=p.order||terms.map((_,i)=>i);
    const body=ids.map(i=>[terms[i],p.rank?.[i],k?ppm(rows[k-1][i+1]):null,ppm(rows[k][i+1]),
      p.rank && prev?.rank?sign(prev.rank[i]-p.rank[i]):null]);
    table($('annual'),t.units,[t.word,t.rank,k?year-1:t.old,year,t.move],body);
    table($('raw'),t.raw,[t.word,k?year-1:t.old,year],
      ids.map(i=>[terms[i],rows[k-1]?.[i+1],rows[k][i+1]]));
    showPair(k);
    address();
  }
  function choose(g,y=year) {
    stop();
    focus=g;
    if (!custom) $('lang').value=lang=g.language;
    auto=true;
    const choices=focus.terms.map((term,j)=>[j,term]);
    options('a',choices,0);
    options('b',choices,1);
    $('year').min=g.rows[0][0];
    $('year').max=g.rows.at(-1)[0];
    $('next').disabled=!g.report.edges.some(e=>e.distance);
    $('scope').textContent=(custom?t.selection:t[theme])+' · '+(names[g.language]||g.group)+' · '+yearsOf(g)+' · '+t[g.origin]+(g.variant?' · '+(t[tabNames[g.variant]]||t.replacement):'');
    drawDetail=chart.detail($('chart-traces'),$('key'),g,t,y=>{stop();showYear(y);});
    summary();
    evidence();
    showYear(y);
  }
  function display(result,y=year) {
    stop();
    custom=!!result;
    $('inputs').hidden=!custom;
    $('heat').hidden=custom;
    $('compare').setAttribute('aria-pressed',!custom);
    $('custom').setAttribute('aria-pressed',custom);
    formTools();
    if (custom) {
      customResult=result;
      groups=[analyze(result)];
      match=null;
      choose(groups[0],y);
    } else {
      groups=themeGroup().map(analyze);
      match=model.compare(groups.map(g=>g.points));
      drawOverview=chart.overview($('board'),groups,names,t,(g,target)=>{
        if (g===focus) { stop(); showYear(target??year); }
        else choose(g,target);
      });
      choose(groups.find(g=>g.language===lang),y);
    }
    downloads();
    support();
  }
  function stop() {
    clearInterval(timer);
    timer=null;
    $('play').textContent=t.play;
  }
  function step(n) { stop(); showYear(year+n); }
  $('year').oninput=()=>{stop();showYear(Number($('year').value));};
  $('back').onclick=()=>step(-1);
  $('forward').onclick=()=>step(1);
  $('play').onclick=()=>{
    if (timer) return stop();
    const last=focus.rows.at(-1)[0];
    if (year===last) showYear(focus.rows[0][0]);
    $('play').textContent=t.pause;
    timer=setInterval(()=>{showYear(year+1);if (year===last) stop();},620);
  };
  document.addEventListener('visibilitychange',()=>{if (document.hidden) stop();});
  $('next').onclick=()=>{
    stop();
    const changes=focus.report.edges.filter(e=>e.distance>0);
    if (!changes.length) return;
    showYear((changes.find(e=>e.year>year)??changes[0]).year);
  };
  $('auto').onclick=()=>{stop();auto=true;showPair(year-focus.rows[0][0]);};
  for (const id of ['a','b']) $(id).onchange=()=>{
    stop();
    auto=false;
    showPair(year-focus.rows[0][0]);
  };

  function note(msg='',error=false) {
    $('message').textContent=msg;
    $('message').classList.toggle('error',error);
  }
  function report(e) {
    const code=['termErr','badFile','notFound','yearErr'].includes(e.message)?e.message:'failure';
    note(t[code],true);
    if (code==='notFound') $('help').open=true;
  }
  function chips() {
    const host=$('chips');
    host.replaceChildren();
    const available=archive().filter(s=>s.language===lang).flatMap(s=>s.terms);
    for (const term of new Set(available)) {
      const btn=put(host,'button',term);
      btn.dir='auto';
      btn.onclick=()=>{
        const words=$('terms').value.split(/[,，\r\n]+/).map(t=>t.trim()).filter(Boolean);
        if (words.includes(term)) words.splice(words.indexOf(term),1);
        else if (words.length<20) words.push(term);
        else return note(t.termErr,true);
        $('terms').value=words.join(', ');
        edit();
      };
    }
    highlightChips();
  }
  function highlightChips() {
    const selected=new Set($('terms').value.split(/[,，\r\n]+/).map(t=>t.trim()));
    for (const btn of $('chips').children) btn.setAttribute('aria-pressed',selected.has(btn.textContent));
  }
  function edit() {
    sequence++;
    note();
    highlightChips();
  }
  function fill(g) {
    $('terms').value=g.terms.join(', ');
    $('from').value=g.rows[0][0];
    $('to').value=g.rows.at(-1)[0];
    $('lang').value=lang=g.language;
    chips();
    edit();
  }
  function example(y=2020) {
    fill(four);
    display({...four,example:true,group:'en/english-four'},y);
  }
  function accept(item,origin) {
    display({...item,origin});
    note(t.ready+' · '+item.terms.length+' · '+yearsOf(item));
  }
  $('ui').onchange=()=>{
    const old=[$('a').value,$('b').value], pin=!auto;
    ui=$('ui').value;
    translate();
    note();
    display(custom?customResult:null);
    if (pin) {
      $('a').value=old[0]; $('b').value=old[1]; auto=false;
      showPair(year-focus.rows[0][0]);
    }
  };
  $('theme').onchange=()=>{
    theme=$('theme').value;
    setStudy();
    if (custom) {
      fill(formPanel());
      display(formPanel());
    } else display(null);
  };
  $('lang').onchange=()=>{
    lang=$('lang').value;
    if (custom) { chips(); edit(); address(); }
    else choose(groups.find(g=>g.language===lang));
  };
  $('compare').onclick=()=>{if (custom) {sequence++; display(null);}};
  $('custom').onclick=()=>{
    if (!custom) {
      if (trial && trial.language===lang && customResult?.variant!==activeArm.panel.variant) customResult=null;
      if (!customResult) fill(formPanel());
      else chips();
      display(customResult||formPanel());
    }
  };
  $('fill').onclick=()=>{fill(formPanel());display(formPanel());};
  $('example').onclick=()=>example();
  for (const id of ['from','to','terms']) $(id).oninput=edit;
  $('build').onclick=()=>{
    edit();
    try { accept({...input.archive(request(),archive()),language:lang},'archive'); }
    catch (e) { report(e); }
  };
  $('open').onclick=()=>{
    try { window.open(input.queryURL(request()),'_blank','noopener,noreferrer'); }
    catch (e) { report(e); }
  };
  function loadGroup() {
    const item=imports[Number($('group').value)];
    if (!item) return;
    edit();
    accept(item,'user');
  }
  $('run-import').onclick=loadGroup;
  $('import').onchange=async()=>{
    const file=$('import').files[0];
    if (!file) return;
    $('import').value='';
    imports=[];
    $('groups').hidden=$('run-import').hidden=true;
    const id=++sequence;
    try {
      if (file.size>2_000_000) throw Error('badFile');
      const text=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
      if (id!==sequence) return;
      if (text.trimStart().startsWith('[')) {
        accept({...input.viewer(text,request()),language:lang},'user');
      } else {
        imports=input.csv(text);
        options('group',imports.map((s,i)=>[i,s.group]),0);
        $('groups').hidden=$('run-import').hidden=imports.length===1;
        if (imports.length===1) loadGroup();
        else note(t.group+' · '+imports.length);
      }
    } catch (e) {
      if (id===sequence) report(e instanceof TypeError?Error('badFile'):e);
    }
  };
  if (loopback) {
    fetch('/api/capabilities',{cache:'no-store',redirect:'error'}).then(res=>res.json()).then(body=>{
      if (body.studio===1 && typeof body.token==='string') {
        token=body.token;
        $('fetch').hidden=false;
      }
    }).catch(()=>{ /* A static preview has no local retrieval service. */ });
  }
  $('fetch').onclick=async()=>{
    if (!token || locked) return;
    const id=++sequence;
    try {
      const body=request();
      locked=$('fetch').disabled=true;
      note(t.busy);
      const response=await fetch('/api/ranks',{method:'POST',cache:'no-store',redirect:'error',
        headers:{'Content-Type':'application/json','X-Ngram-Token':token},body:JSON.stringify(body)});
      const result=await response.json();
      if (id!==sequence) return;
      if (!response.ok || result.corpus!==body.corpus || JSON.stringify(result.terms)!==JSON.stringify(body.terms) ||
          result.rows.length!==body.end-body.start+1 || result.rows.some(([y],i)=>y!==body.start+i)) throw Error('failure');
      accept({...result,language:lang},'local');
    } catch (e) { if (id===sequence) report(e); }
    finally { locked=$('fetch').disabled=false; }
  };
  setStudy(query.get('variant'),query.get('against'),query.get('compared'));
  if (!query.has('lang') && activeArm?.panel.variant) lang=trial.language;
  translate();
  if (query.get('example')==='english') example(year||2020);
  else if (query.get('mode')==='custom') {fill(formPanel());display(formPanel());}
  else display(null);
  $('unavailable').hidden=true;
  $('workspace').hidden=$('reading').hidden=false;
})();
