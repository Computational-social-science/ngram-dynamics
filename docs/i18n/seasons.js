(() => {
  'use strict';
  const { ranks, measure, compare } = window.SeasonRanks;
  const data = window.NGRAM_SEASONS?.series;
  if (!data?.length) return;
  const $ = id => document.getElementById(id);
  const q = new URLSearchParams(location.search);
  const zh = q.get('ui') === 'zh-CN';
  const say = (en,cn) => zh ? cn : en;
  const names = { en:'English','zh-CN':'简体中文',fr:'Français',de:'Deutsch',es:'Español',it:'Italiano',ru:'Русский',he:'עברית' };
  const palette = ['#007365','#af4321','#805400','#215da6'];
  const patterns=['none','8 3','3 3','10 3 2 3'];
  const fields = ['lang','edition','radius','period'];
  const editions = ['current','2019','2012'];
  const show = x => x ?? '—';
  const mean = (n,d) => d ? (n/d).toFixed(2) : '—';
  const label = t => '‘' + t + '’';
  let points, terms, report, active, timer, cursor, download, x, y, source, edges;
  if (zh) {
    document.documentElement.lang='zh-CN';
    document.title='四季排名 · Ngram Dynamics';
    for (const el of document.querySelectorAll('[data-zh]')) el.textContent=el.dataset.zh;
    $('locale').textContent='English';
    $('english').href='english.html?ui=zh-CN';
    $('year').setAttribute('aria-label','年份');
    $('plot').setAttribute('aria-label','逐年排名');
  }
  function make(parent,tag,content,cls) {
    const el=document.createElement(tag);
    if (cls) el.className=cls;
    if (content != null) el.textContent=content;
    parent.append(el);
    return el;
  }
  function table(id,caption,head,rows) {
    const box=$(id);
    box.replaceChildren();
    const t=make(box,'table');
    make(t,'caption',caption);
    const hr=make(make(t,'thead'),'tr');
    head.forEach(v=>{make(hr,'th',v).scope='col';});
    const body=make(t,'tbody');
    for (const row of rows) {
      const tr=make(body,'tr');
      row.forEach((d,i)=>{
        const el=make(tr,i?'td':'th',show(d),id==='matrix' && i && d>0?'matrix-value':'');
        if (!i) el.scope='row';
        el.dir='auto';
      });
    }
  }
  function stability(id,title,groups,labels) {
    const {common,values}=compare(groups);
    const span=common.length?' · '+(common[0]-1)+'–'+common.at(-1):'';
    const caption=title+span+' · '+common.length+say(' shared transitions',' 对共同可比年份');
    table(id,caption,[say('Setting','设置'),say('Order changes','排序变化'),say('Leader changes','首位更替'),say('Disagreements','分歧')],
      values.map((v,i)=>[labels[i],v.reorder,v.leaders,i?v.disagree:null]));
  }
  function summary() {
    const n=report.edges.length;
    const stats=$('statistics');
    stats.replaceChildren();
    for (const [name,value] of [
      [say('Eligible transitions','可比过渡'),n+' / '+(points.length-1)],
      [say('Leader changes','首位更替'),n?report.edges.filter(e=>e.changed).length:null],
      [say('Mean Kendall distance','平均 Kendall 距离'),mean(report.edges.reduce((s,e)=>s+e.distance,0),n)]
    ]) {
      const box=make(stats,'div');
      make(box,'strong',show(value)); make(box,'span',name);
    }
    const reasons=['edge','missing','tie'].map(r=>points.filter(p=>p.reason===r).length);
    $('exclusions').textContent=say('Selected series · resolved years ','所选序列 · 有效年份 ')+report.years+'/'+points.length+
      say(' · incomplete windows ',' · 窗口不完整 ')+reasons[0]+say(' · missing or zero ',' · 缺失或零值 ')+reasons[1]+say(' · tied ',' · 并列 ')+reasons[2];
    table('matrix',say('Pair reversals and movement','两两换位与平均移动名次'),[say('Word','词形'),'A','B','C','D',say('Move','移动')],
      terms.map((t,i)=>['ABCD'[i]+' · '+label(t),...report.matrix[i].map((v,j)=>i===j||!n?null:v),mean(report.movement[i],n)]));
    table('diversity',say('Diversity by position','各名次的多样性'),
      [say('Rank','名次'),say('Distinct words','不同词数'),say('Years','年数'),say('Words / years','词数 / 年数')],
      report.distinct.map((v,i)=>[i+1,v,report.years,report.years?(v/report.years).toFixed(3):null]));
    table('runs',say('Observed runs, including the first year','连续领先时长，含首年'),
      [say('Leader','领先词'),say('Period','时段'),say('Years','年数'),say('Onset observed','看到起点')],
      report.runs.map(r=>[label(terms[r.id]),r.from+'–'+r.to,r.to-r.from+1,r.onset?say('Yes','是'):say('No','否')]));
  }
  function svg(parent,tag,attrs,text) {
    const el=document.createElementNS('http://www.w3.org/2000/svg',tag);
    for (const [k,v] of Object.entries(attrs)) el.setAttribute(k,v);
    if (text!=null) el.textContent=text;
    parent.append(el);
    return el;
  }
  function draw(animate) {
    const plot=$('plot'), w=Math.max(230,plot.clientWidth), h=w>700?340:252;
    plot.setAttribute('viewBox',[0,0,w,h].join(' '));
    plot.replaceChildren();
    x=i=>34+(w-53)*i/(points.length-1);
    y=r=>30+(h-74)*(r-1)/3;
    for (let r=1;r<=4;r++) {
      svg(plot,'line',{x1:30,x2:w-15,y1:y(r),y2:y(r),stroke:'#d5e1ed'});
      svg(plot,'text',{x:13,y:y(r)+4},r);
    }
    const clip=svg(svg(plot,'defs',{}),'clipPath',{id:'trace'});
    svg(clip,'rect',{width:w,height:h,class:animate?'ink':''});
    const g=svg(plot,'g',{'clip-path':'url(#trace)'});
    const ticks=w>630?6:3;
    for(let i=0;i<=ticks;i++){
      const j=Math.round(i*(points.length-1)/ticks);
      svg(plot,'text',{x:x(j),y:h-13,'text-anchor':'middle'},points[j].year);
    }
    terms.forEach((t,id)=>{
      let d='';
      points.forEach((p,k)=>{
        if (!p.rank) return;
        const drawLine=points[k-1]?.rank && p.year===points[k-1].year+1;
        d+=(drawLine?'L':'M')+x(k)+' '+y(p.rank[id]);
        svg(g,'circle',{cx:x(k),cy:y(p.rank[id]),r:1.8,fill:palette[id]});
      });
      svg(g,'path',{d,stroke:palette[id],fill:'none','stroke-width':2.3,'stroke-dasharray':patterns[id]});
    });
    cursor=svg(plot,'g',{});
    read();
  }
  function reflect() {
    $('studio').href='studio.html?'+new URLSearchParams({lang:$('lang').value,ui:zh?'zh-CN':'en',
      theme:'seasons',year:points[active].year});
    const args=new URLSearchParams(fields.map(k=>[k,$(k).value]));
    args.set('ui',zh?'zh-CN':'en'); args.set('year',points[active].year);
    try { history.replaceState(null,'','?'+args+location.hash); } catch {}
    args.set('ui',zh?'en':'zh-CN');
    $('locale').href='?'+args;
  }
  function read() {
    const p=points[active];
    $('year').value=p.year; $('at').textContent=p.year;
    const list=$('order-year');
    list.replaceChildren(); cursor.replaceChildren();
    svg(cursor,'line',{x1:x(active),x2:x(active),y1:16,y2:y(4)+13,stroke:'#355976','stroke-dasharray':'3 4'});
    (p.order||[0,1,2,3]).forEach(i=>{
      const el=make(list,'div',null,'term');
      el.style.color=palette[i];
      const key=svg(el,'svg',{viewBox:'0 0 24 10','aria-hidden':'true'});
      svg(key,'line',{x1:0,x2:24,y1:5,y2:5,stroke:palette[i],'stroke-width':2.5,'stroke-dasharray':patterns[i]});
      make(el,'span',(p.rank?.[i]??'—')+'  ');
      make(el,'bdi',label(terms[i])).lang=source.language;
      if (p.rank) svg(cursor,'circle',{cx:x(active),cy:y(p.rank[i]),r:5,stroke:'white',fill:palette[i]});
    });
    $('domain').textContent=points[0].year+'–'+points.at(-1).year+' · '+(p.rank ?
      say('Kendall distance ','Kendall 距离 ')+show(edges.get(p.year)?.distance) :
      ({edge:say('Incomplete window','窗口不完整'),tie:say('Tied','并列'),missing:say('Missing or zero','缺失或零值')})[p.reason]);
    if (!timer) reflect();
  }
  function stop() {
    clearInterval(timer); timer=null;
    $('play').textContent=say('Play','播放');
    $('order-year').setAttribute('aria-live','polite');
    if (points) reflect();
  }
  function update(keepYear) {
    const prior=points?.[active]?.year;
    stop();
    const [lang,edition,r,period]=fields.map(id=>$(id).value);
    const series=editions.map(ed=>data.find(s=>s.language===lang&&s.edition===ed));
    source=series[editions.indexOf(edition)];
    terms=source.terms;
    const end=period==='shared'?2008:source.rows.at(-1)[0];
    const start=period==='recent'?end-19:1970;
    const slice=s=>s.rows.filter(row=>row[0]>=start&&row[0]<=end);
    const byRadius=[0,1,3].map(radius=>ranks(slice(source),radius));
    points=byRadius[[0,1,3].indexOf(+r)];
    report=measure(points);
    edges=new Map(report.edges.map(e=>[e.year,e]));
    const changes=report.edges.filter(e=>e.distance).map(e=>e.year-start);
    $('next').disabled=!changes.length;
    $('next').onclick=()=>{stop();active=changes.find(k=>k>active)??changes[0];read();};
    $('year').min=start; $('year').max=end;
    const wanted=keepYear?prior:Number(q.get('year'));
    active=points.findIndex(p=>p.year===wanted);
    if (active<0) active=points.findLastIndex(p=>p.rank);
    if (active<0) active=0;
    $('source').href=source.source.url;
    $('lab').href='lab.html?lang='+lang+'&ui='+(zh?'zh-CN':'en');
    stability('smooth',say('Window','平滑窗口'),byRadius,[say('Annual','逐年'),say('3 years','3 年'),say('7 years','7 年')]);
    const last=Math.min(end,2008);
    const subset=s=>s.rows.filter(row=>row[0]>=start&&row[0]<=last);
    stability('editions',say('Edition','版本'),series.map(s=>ranks(subset(s),+r)),[say('Current','当前'),'2019','2012']);
    summary();
    if (download) URL.revokeObjectURL(download);
    const csv=[['corpus','edition','radius','year',...terms.map(t=>'rank_'+t),'excluded','kendall','leader_changed']];
    points.forEach(p=>{
      const e=edges.get(p.year);
      csv.push([source.corpus,edition,r,p.year,...(p.rank||['','','','']),p.reason||'',e?.distance??'',e?Number(e.changed):'']);
    });
    download=URL.createObjectURL(new Blob([csv.map(row=>row.join(',')).join('\r\n')+'\r\n'],{type:'text/csv;charset=utf-8'}));
    $('save').href=download; $('save').download=[lang,edition,start,end,r,'ranks.csv'].join('-');
    draw(true);
  }
  Object.entries(names).forEach(([key,name])=>$('lang').add(new Option(name,key)));
  for (const id of fields) {
    const value=q.get(id) || (id==='lang'&&zh?'zh-CN':'');
    if ([...$(id).options].some(o=>o.value===value)) $(id).value=value;
    $(id).onchange=()=>update(true);
  }
  $('year').oninput=()=>{stop();active=+$('year').value-points[0].year;read();};
  $('play').onclick=()=>{
    if (timer) return stop();
    $('play').textContent=say('Pause','暂停');
    $('order-year').setAttribute('aria-live','off');
    if (active===points.length-1) active=0;
    timer=setInterval(()=>{active++; read();if(active===points.length-1) stop();},540);
    read();
  };
  $('plot').onclick=e=>{
    stop(); const px=e.clientX-$('plot').getBoundingClientRect().left;
    active=Math.max(0,Math.min(points.length-1,Math.round((px-x(0))/(x(1)-x(0)))));
    read();
  };
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stop();});
  $('workspace').hidden=false;
  $('unavailable').hidden=true;
  update(false);
  let width=$('chart').clientWidth;
  new ResizeObserver(()=>{
    if(width!==$('chart').clientWidth){width=$('chart').clientWidth;draw(false);}
  }).observe($('chart'));
})();
