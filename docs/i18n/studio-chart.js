// The traces, colored cells and readouts share one calendar coordinate.
(() => {
  'use strict';
  const palette=['#007365','#af4321','#805400','#215da6','#774d96','#a73058','#335a46','#5335ae',
    '#8b5012','#156b92','#955674','#3a6331','#664226','#285777','#6c6242','#2e3c85',
    '#116467','#964120','#5c5586','#604a58'];
  const pattern=['none','8 3','3 3','10 3 2 3','5 2 2 2','12 4'];
  const colors=['#e6f0f4','#a9d9d4','#70c3bc','#409c9b','#247980','#14546c','#102e50'];
  function put(parent,tag,content,cls) {
    const node=document.createElement(tag);
    if (cls) node.className=cls;
    if (content!=null) node.textContent=content;
    parent.append(node);
    return node;
  }
  function svg(parent,tag,attrs) {
    const node=document.createElementNS('http://www.w3.org/2000/svg',tag);
    for (const [key,value] of Object.entries(attrs)) node.setAttribute(key,value);
    parent.append(node);
    return node;
  }
  function table(parent,caption,headers,rows) {
    parent.replaceChildren();
    const t=put(parent,'table');
    put(t,'caption',caption);
    const head=put(put(t,'thead'),'tr');
    headers.forEach(value=>put(head,'th',value).scope='col');
    const body=put(t,'tbody');
    for (const row of rows) {
      const tr=put(body,'tr');
      row.forEach((cell,i)=>{
        const item=put(tr,i?'td':'th');
        if (!i) item.scope='row';
        if (cell instanceof Node) item.append(cell);
        else item.textContent=cell??'—';
        item.dir='auto';
      });
    }
    return t;
  }
  function axis(parent,years) {
    const labels=put(parent,'div',null,'ticks');
    const count=Math.min(4,years.length-1);
    for (let k=0;k<=count;k++) {
      const i=Math.round(k*(years.length-1)/count);
      const tick=put(labels,'span',years[i].year);
      tick.style.left=(100*i/(years.length-1))+'%';
    }
  }
  function traces(parent,series,mini,onYear,words) {
    const {points,terms,edgeMap}=series;
    const n=terms.length, width=1000, height=mini?42:Math.max(154,n*23);
    const root=put(parent,'div',null,'trace'+(mini?' mini':''));
    root.style.setProperty('--height',height+'px');
    const plot=svg(root,'svg',{viewBox:'0 0 '+width+' '+height,preserveAspectRatio:'none',
      role:'img','aria-label':words.ranking+' · '+terms.join(' / ')});
    const x=i=>width*i/(points.length-1), y=rank=>5+(rank-1)*(height-10)/(n-1);
    if (!mini) {
      for (let r=1;r<=n;r++) {
        const label=put(root,'span',r,'tick-rank');
        label.style.top=y(r)+'px';
        svg(plot,'line',{x1:0,x2:width,y1:y(r),y2:y(r),stroke:'#dae6ee'});
      }
    }
    const paths=terms.map((term,id)=>{
      const segments=[];
      let previous;
      points.forEach((p,i)=>{
        if (p.rank) {
          segments.push((previous?.rank && previous.year+1===p.year?'L':'M')+x(i)+' '+y(p.rank[id]));
          if (!previous?.rank && !points[i+1]?.rank) {
            segments.push('l0.1 0');
          }
        }
        previous=p;
      });
      const path=svg(plot,'path',{d:segments.join(' '),fill:'none',stroke:palette[id],
        'stroke-dasharray':mini?'none':pattern[id%pattern.length],
        'stroke-width':mini?1.65:2.5,'stroke-linejoin':'round','stroke-linecap':'round',
        'vector-effect':'non-scaling-stroke'});
      svg(path,'title',{}).textContent=term;
      return path;
    });
    const heat=put(root,'div',null,'cells');
    const cells=points.slice(1).map(({year})=>{
      const edge=edgeMap.get(year);
      const cell=put(heat,'span',null,edge?'cell':'cell gap');
      if (edge) {
        const fraction=edge.distance/(n*(n-1)/2);
        cell.style.backgroundColor=colors[Math.ceil(fraction*6)];
        cell.dataset.distance=edge.distance;
        if (edge.changed) cell.classList.add('leader');
      }
      cell.dataset.year=year;
      cell.title=(year-1)+' → '+year+' · '+(edge?words.events+' '+edge.distance+'/'+(n*(n-1)/2)
        +(edge.changed?' · '+words.changed:''):words.gap);
      return cell;
    });
    const marker=put(root,'div',null,'marker');
    const dots=terms.map((term,i)=>{
      const dot=put(marker,'i');
      dot.style.background=palette[i];
      dot.title=term;
      return dot;
    });
    function select(event) {
      const cell=event.target.closest('[data-year]');
      if (cell) return onYear(Number(cell.dataset.year));
      const rect=root.getBoundingClientRect();
      const t=Math.min(1,Math.max(0,(event.clientX-rect.left)/rect.width));
      onYear(points[Math.round(t*(points.length-1))].year);
    }
    root.addEventListener('click',select);
    let current;
    return {
      draw(i) {
        if (current===i) return;
        cells[current-1]?.classList.remove('here');
        cells[i-1]?.classList.add('here');
        current=i;
        marker.style.left=(100*i/(points.length-1))+'%';
        marker.classList.toggle('broken',!points[i].rank);
        dots.forEach((dot,k)=>{
          dot.hidden=!points[i].rank;
          if (!dot.hidden) dot.style.top=y(points[i].rank[k])+'px';
        });
      },
      highlight(id) {
        paths.forEach((path,k)=>path.style.opacity=id===null || id===k?'1':'.14');
        dots.forEach((dot,k)=>dot.style.opacity=id===null || id===k?'1':'.14');
      }
    };
  }
  function overview(panel,groups,names,t,pick) {
    panel.replaceChildren();
    const head=put(panel,'div',null,'line head');
    put(head,'span',t.collection);
    axis(head,groups[0].points);
    put(head,'span',t.order+' · 1 → 4');
    const rows=groups.map(g=>{
      const row=put(panel,'div',null,'line');
      const btn=put(row,'button',names[g.language]);
      btn.dir='auto';
      btn.setAttribute('aria-label',t.selectRow+' '+names[g.language]);
      btn.addEventListener('click',()=>pick(g));
      const trace=traces(row,g,true,year=>pick(g,year),t);
      const ordered=put(row,'div',null,'sequence');
      const missing=put(ordered,'span',t.gap,'unresolved');
      const labels=g.terms.map((term,j)=>{
        const label=put(ordered,'bdi',term);
        label.style.color=palette[j];
        return label;
      });
      return {g,row,trace,btn,missing,labels};
    });
    return function draw(i,focus) {
      for (const {g,row,trace,btn,missing,labels} of rows) {
        const p=g.points[i], selected=focus===g;
        row.classList.toggle('selected',selected);
        btn.setAttribute('aria-pressed',selected);
        trace.draw(i);
        missing.hidden=!!p.rank;
        labels.forEach((label,id)=>{
          label.hidden=!p.rank;
          if (p.rank) {
            label.style.order=p.rank[id];
            label.dataset.rank=p.rank[id];
          }
        });
      }
    };
  }
  function detail(parent,key,series,t,pick) {
    parent.replaceChildren();
    key.replaceChildren();
    const chart=traces(parent,series,false,pick,t);
    axis(parent,series.points);
    let selected=null;
    const items=series.terms.map((term,id)=>{
      const btn=put(key,'button',term);
      btn.dir='auto';
      btn.style.setProperty('--tone',palette[id]);
      btn.setAttribute('aria-pressed','false');
      btn.addEventListener('click',()=>{
        selected=selected===id?null:id;
        chart.highlight(selected);
        items.forEach((el,i)=>el.setAttribute('aria-pressed',selected===i));
      });
      return btn;
    });
    return chart.draw;
  }
  window.StudioChart={put,table,overview,detail};
})();
