// Interactive view of the embedded English Google Books observations.
(()=>{
'use strict';
const root=document.getElementById('nd-case');
const source=document.getElementById('nd-observations');
if(!root||!source)return;
const $=id=>root.querySelector('#nd-'+id);
const all=s=>Array.from(root.querySelectorAll(s));
const {words,pairs,observations}=JSON.parse(source.textContent);
const entries=observations.map(row=>row.slice(1));
// Compare stored shares on one decimal scale, including exact sums of case variants.
const decimals=entries.map(row=>row.map(value=>{
 const [coefficient,exponent='0']=String(value).split('e');
 const [whole,fraction='']=coefficient.split('.');
 return {digits:BigInt(whole+fraction),places:fraction.length-Number(exponent)};
}));
const places=Math.max(...decimals.map(row=>Math.max(...row.map(value=>value.places))));
const exact=decimals.map(row=>row.map(value=>value.digits*10n**BigInt(places-value.places)));
const start=1800,last=2022,span=last-start;
const forms=['all','lower','initial','sum'],views=['both','frequency','rank'];
const q=w=>'‘'+w+'’';
const families=pairs.map(([l,u])=>words[l??u]);
const solo=pairs.findIndex(([l])=>l===null);
const baseOf=i=>pairs.findIndex(([l,u])=>i===l||i===u);
const isUpper=i=>pairs[baseOf(i)][1]===i;
const summed=i=>state.mode==='sum'&&pairs[baseOf(i)][0]!==null;
const mate=i=>pairs[baseOf(i)][1];
const frac=x=>(x*100).toFixed(5)+'%';
const limit=(x,a,b)=>Math.max(a,Math.min(x,b));
const yr=y=>limit(Math.round(y),start,last);
const fmt=i=>summed(i)?q(words[i])+' + '+q(words[mate(i)]):q(words[i]);
const escapeMarkup=text=>String(text).replace(/[&<>"']/g,char=>({
 '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'
})[char]);
const head=i=>'<i>'+escapeMarkup(words[i])+'</i>';
const colors=['var(--blue)','var(--rust)'];
const storageKey='ngram-dynamics:case-rank:'+location.pathname;
function readSettings(){
 try{return JSON.parse(sessionStorage.getItem(storageKey))||{};}catch{return {};}
}
const settings=readSettings();
const familyIndex=(value,fallback)=>families.indexOf(families.includes(value)?value:fallback);
const defaultInspect=words.indexOf('are');
const state={
 year:Number.isInteger(settings.year)?yr(settings.year):2009,
 one:familyIndex(settings.first,'a'),
 two:familyIndex(settings.second,'in'),
 mode:forms.includes(settings.mode)?settings.mode:'all',
 view:views.includes(settings.view)?settings.view:'both',
 inspect:words.includes(settings.inspect)?words.indexOf(settings.inspect):defaultInspect,
};
if(state.one===state.two)state.two=(state.one+1)%families.length;
let playing=null,curves=[],focus=[],matchups=[],events=[],panels=[],timer=null;
const earlier=$('earlier'),later=$('later'),exchangeStatus=$('exchange-status');
let allExchanges=null;
function save(){
 try{
  sessionStorage.setItem(storageKey,JSON.stringify({
   year:state.year, first:families[state.one], second:families[state.two],
   mode:state.mode, view:state.view, inspect:words[state.inspect], roster:$('roster').open,
  }));
 }catch{/* Browser storage is optional. */}
}
const shareOrder=(a,b,t)=>Number(a.exact[t]>b.exact[t])-Number(a.exact[t]<b.exact[t]);
function setWords(){
 for(const [id,key,other] of [['one',state.one,state.two],['two',state.two,state.one]]){
  const sel=$(id);
  sel.replaceChildren(...families.map((w,i)=>{
   const omit=i===solo&&state.mode==='lower';
   const [lower,upper]=pairs[i];
   const text=state.mode==='initial'?q(words[upper])
    :state.mode==='sum'?fmt(lower??upper):q(w)+(omit?' —':'');
   const o=new Option(text,String(i),false,i===key);
   o.disabled=i===other||omit;
   return o;
  }));
  sel.value=String(key);
 }
}
function inspectionCurve(){
 return state.mode==='all'&&!focus.some(c=>c.i===state.inspect)
  ?curves.find(c=>c.i===state.inspect):undefined;
}
function highlightedCurves(){
 const inspected=inspectionCurve();
 return inspected?[...focus,inspected]:focus;
}
function color(i){
 return inspectionCurve()?.i===i?'var(--ink)':colors[Number(baseOf(i)===state.two)];
}
function marker(i,x,y,r,split=false){
 const ink=color(i),a='fill="'+ink+'" stroke="var(--page)" stroke-width="1"';
 if(inspectionCurve()?.i===i){
  const half=r*.9;
  return '<rect x="'+(x-half)+'" y="'+(y-half)+'" width="'+(2*half)+'" height="'+(2*half)+'" '+a+'/>';
 }
 if(split){
  const side=baseOf(i)===state.one?-1:1,dist=r+.75;
  const shape=isUpper(i)?'l'+(dist*side)+' '+dist+' '+(-dist*side)+' '+dist:'a'+dist+' '+dist+' 0 0 '+(side>0?1:0)+' 0 '+(2*dist);
  return '<path d="M'+x+' '+(y-dist)+shape+'Z" '+a+'/>';
 }
 if(isUpper(i))return '<path d="M'+x+' '+(y-r-1)+'l'+(r+1)+' '+(r+1)+' '+(-r-1)+' '+(r+1)+' '+(-r-1)+' '+(-r-1)+'Z" '+a+'/>';
 return '<circle cx="'+x+'" cy="'+y+'" r="'+r+'" '+a+'/>';
}
function swatch(i,small=false){
 const w=small?12:24;
 return '<svg aria-hidden="true" width="'+w+'" height="14" viewBox="0 0 '+w+' 14">'+(small?'':'<path d="M0 7H24" stroke="'+color(i)+'" stroke-width="1.8" '+(inspectionCurve()?.i!==i&&isUpper(i)?'stroke-dasharray="4 3"':'')+'/>')+marker(i,w/2,7,3.9)+'</svg>';
}
function name(i){return head(i)+(summed(i)?' + '+head(mate(i)):'');}
function series(){
 const mode=state.mode;
 const ids=mode==='all'?words.map((_,i)=>i):pairs.map(([l,u])=>mode==='initial'?u:mode==='sum'?(l??u):l).filter(i=>i!==null);
 curves=ids.map(i=>({
  i,word:words[i],
  values:entries.map(row=>summed(i)?row[i]+row[mate(i)]:row[i]),
  exact:exact.map(row=>summed(i)?row[i]+row[mate(i)]:row[i]),
  ranks:[],
 }));
 for(let t=0;t<=span;t++){
  const a=curves.slice().sort((u,v)=>shareOrder(v,u,t));
  for(const [j,c] of a.entries())c.ranks.push(j&&c.exact[t]===a[j-1].exact[t]?a[j-1].ranks[t]:j+1);
 }
 if(mode==='all'&&allExchanges===null)allExchanges=findExchanges(curves);
 const byId=i=>curves.find(c=>c.i===i);
 const groups=(mode==='all'?[0,1]:[mode==='initial'?1:0]).map(k=>[state.one,state.two].map(j=>byId(mode==='sum'?(pairs[j][0]??pairs[j][1]):pairs[j][k])));
 matchups=groups.filter(g=>g.every(Boolean));
 focus=groups.flat().filter(Boolean);
 events=[];
 for(let t=1;t<=span;t++){
  if(matchups.some(([a,b])=>shareOrder(a,b,t)!==shareOrder(a,b,t-1))) events.push(t+start);
 }
 $('denom').textContent=mode==='sum'?'22 sums + ‘I’':mode==='initial'?'Within 23 initial capitals':mode==='lower'?'Within 22 lowercase forms':'Within 45 forms';
 $('scope').textContent=mode==='sum'?'Only case variants are added. ‘I’ enters once. Gaps in percentage points (pp).':mode==='lower'?'‘I’ has no lowercase entry. Gaps in percentage points (pp).':'Share of all English unigrams. Gaps in percentage points (pp).';
 $('table').tHead.rows[0].innerHTML='<th scope="col">'+(mode==='sum'?'Base':'Form')+'</th>'+(mode==='sum'?'<th scope="col">Added</th>':'')+'<th scope="col">Rank</th><th scope="col">Share</th>';
}
function verbReadings(t){
 $('verb-year').textContent=t+start;
 $('verb-head').textContent=t?'Share · Rank ('+(t+start-1)+' → '+(t+start)+')':'Share · Rank in 1800';
 const cols=['am','is','are','was','were'].map(w=>curves.filter(c=>families[baseOf(c.i)]===w));
 const item=c=>{
  const prev=t?c.ranks[t-1]:null,now=c.ranks[t],moved=t>0&&prev!==now;
  const shift=t?prev+' → '+now:String(now);
  const accessible=t?'Rank '+prev+' in '+(t+start-1)+', rank '+now+' in '+(t+start):'Rank '+now+' in 1800';
  return '<div data-word="'+escapeMarkup(c.word)+'" data-value="'+c.values[t]+'" data-position="'+now+'"><span>'+name(c.i)+'</span><span class="nd-vfreq">'+frac(c.values[t])+'</span><span class="nd-vrank'+(moved?' nd-moved':'')+'" aria-label="'+accessible+'">'+shift+'</span></div>';
 };
 $('verb-values').innerHTML=cols.map(group=>'<div class="nd-verb-group">'+group.map(item).join('')+'</div>').join('');
}
function niceRange(lo,hi){
 const spread=Math.max(hi-lo,hi*.03);
 const power=Math.pow(10,Math.floor(Math.log10(spread/4)));
 const step=[1,2,2.5,5,10].map(x=>power*x).find(x=>x>=spread/4)||power*10;
 const min=Math.max(0,Math.floor((lo-spread*.04)/step)*step);
 const max=Math.ceil((hi+spread*.04)/step)*step;
 const ticks=Array.from({length:1+Math.round((max-min)/step)},(_,i)=>+(min+i*step).toPrecision(7));
 return {min,max,ticks};
}
function drawPanel(isRank){
 const el=$(isRank?'rank':'freq'),W=Math.round(el.getBoundingClientRect().width);
 if(W<1)return;
 const compact=W<400;
 const l=compact?48:51,r=W-(compact?14:17);
 const hasYearLabel=!isRank||state.view==='rank';
 const top=hasYearLabel?30:15;
 const hasDates=isRank||state.view!=='both';
 const H=(state.view==='both'?(isRank?184:148):270)+(hasDates?24:5)+(hasYearLabel?15:0);
 const bottom=H-(hasDates?26:7);
 el.setAttribute('viewBox','0 0 '+W+' '+H);
 el.setAttribute('height',H);el.style.height=H+'px';
 const x=t=>l+t*(r-l)/span;
 const N=curves.length;
 const useLog=!isRank&&state.mode==='all';
 let y,ys,shown=curves;
 if(isRank){
  y=v=>top+(v-1)/(N-1)*(bottom-top);
  ys=N===45?[1,5,10,15,20,25,30,35,40,45]:[1,5,10,15,20,N];
 }else if(useLog){
  const lo=-3.5,hi=.87;
  y=v=>top+(hi-Math.log10(v*100))/(hi-lo)*(bottom-top);
  ys=[.0005,.005,.05,.5,5];
  $('axis').textContent='Log scale · 45 forms';
 }else{
  const vals=focus.flatMap(c=>c.values).map(v=>v*100);
  const range=niceRange(Math.min(...vals),Math.max(...vals));ys=range.ticks;
  y=v=>top+(range.max-v*100)/(range.max-range.min)*(bottom-top);
  shown=focus;
  $('axis').textContent=focus.length===1?'Linear scale · One form':'Linear scale · Selected pair';
 }
 const text=(x,y,label,anchor='end')=>'<text x="'+x+'" y="'+y+'" fill="var(--muted)" text-anchor="'+anchor+'" dominant-baseline="middle">'+label+'</text>';
 const rule=(x1,y1,x2,y2,color='var(--grid)')=>'<path d="M'+x1+','+y1+'L'+x2+','+y2+'" fill="none" stroke="'+color+'" stroke-width="1"/>';
 const parts=[];
 for(const v of ys){
  const yy=y(isRank?v:v/100);
  parts.push(rule(l,yy,r,yy),rule(l-4,yy,l,yy,'var(--hair)'),text(l-8,yy,String(v)));
 }
 const dates=W<365?[1800,1875,1950,2022]:W<540?[1800,1850,1900,1950,2022]:[1800,1840,1880,1920,1960,2000,2022];
 for(const d of dates){
  const xx=x(d-start);
  if(hasDates)parts.push(rule(xx,bottom,xx,bottom+4,'var(--hair)'),text(xx,bottom+16,String(d),'middle'));
 }
 const path=c=>{
  const v=isRank?c.ranks:c.values;
  return v.map((n,t)=>(t?'L':'M')+x(t).toFixed(2)+','+y(n).toFixed(2)).join('');
 };
 const highlighted=highlightedCurves();
 for(const c of shown.filter(c=>!highlighted.includes(c)))parts.push('<path data-series="'+escapeMarkup(c.word)+'" d="'+path(c)+'" fill="none" stroke="var(--trace)" stroke-width=".8" opacity=".5" stroke-linejoin="round"/>');
 for(const c of highlighted){
  const inspected=inspectionCurve()===c;
  const width=inspected?2.4:isRank?1.9:2.05;
  parts.push('<path data-series="'+escapeMarkup(c.word)+'" d="'+path(c)+'" fill="none" stroke="'+color(c.i)+'" stroke-width="'+width+'" stroke-linejoin="round" stroke-linecap="round" '+(!inspected&&isUpper(c.i)?'stroke-dasharray="5 3"':'')+'/>');
 }
 parts.push('<g data-cursor="year" aria-hidden="true"></g>');
 el.innerHTML=parts.join('');
 el.setAttribute('aria-label',(isRank?'Rank among '+N+' entries':useLog?'Logarithmic frequency in percent':'Frequency in percent for the selected pair')+', 1800 to 2022. Highlighted forms '+highlighted.map(c=>fmt(c.i)).join(', ')+'.');
 panels.push({el,W,top,bottom,l,r,x,y,isRank,shown,hasYearLabel,g:el.querySelector('[data-cursor]')});
}
function draw(){
 $('key').innerHTML=highlightedCurves().map(c=>
  '<span class="nd-swatch">'+swatch(c.i)+escapeMarkup(fmt(c.i))+'</span>'
 ).join('');
 panels=[];
 for(const part of all('[data-panel]'))part.hidden=state.view!=='both'&&part.dataset.panel!==state.view;
 if(state.view!=='rank')drawPanel(false);
 if(state.view!=='frequency')drawPanel(true);
 show(state.year);
}
function orderText(t){
 if(!matchups.length)return '<strong>Lowercase only</strong><div>No lowercase query for ‘I’.</div>';
 const orders=matchups.map(([a,b])=>{
  const d=shareOrder(a,b,t);
  return {d,text:escapeMarkup(fmt(d<0?b.i:a.i))+(d?' &gt; ':' = ')+escapeMarkup(fmt(d<0?a.i:b.i))};
 });
 const name=state.mode==='all'&&orders.length===1?'Initial capitals only':orders.length===2?orders.some(x=>!x.d)?'Tie in one comparison':orders[0].d!==orders[1].d?'Opposite orders across cases':'Same order across cases':state.mode==='sum'?'Order after summing':'Order in this pair';
 return '<strong>'+name+'</strong>'+orders.map((d,i)=>{
  const [a,b]=matchups[i],diff=100*Math.abs(a.values[t]-b.values[t]);
  const amount=diff!==0&&diff<.000005?'&lt;0.00001':diff.toFixed(5);
  return '<div class="nd-row"><span>'+d.text+'</span><span>'+amount+' pp</span></div>';
 }).join('');
}
function setInspectedForms(){
 const select=$('inspect');
 if(!curves.some(c=>c.i===state.inspect)){
  const family=baseOf(state.inspect);
  state.inspect=(curves.find(c=>baseOf(c.i)===family)
   ??curves.find(c=>families[baseOf(c.i)]==='are')).i;
 }
 select.replaceChildren(...curves.map(c=>new Option(fmt(c.i),String(c.i),false,c.i===state.inspect)));
 select.value=String(state.inspect);
}
function strictlyAbove(form,others,t){
 return others.filter(c=>c.ranks[t]<form.ranks[t]);
}
function findExchanges(series){
 // The calendar and raw spelling order also determine the browsing order.
 const sorted=series.slice().sort((a,b)=>a.word<b.word?-1:a.word>b.word?1:0);
 const examples=[];
 for(let t=1;t<=span;t++){
  for(const form of sorted){
   if(form.ranks[t]!==form.ranks[t-1])continue;
   const before=strictlyAbove(form,sorted,t-1);
   const after=strictlyAbove(form,sorted,t);
   const entered=after.filter(c=>!before.includes(c));
   if(!entered.length)continue;
   const left=before.filter(c=>!after.includes(c));
   examples.push({year:start+t,inspect:form.i,entered,left});
  }
 }
 return examples;
}
function currentExchange(){
 return allExchanges.findIndex(item=>item.year===state.year&&item.inspect===state.inspect);
}
function showExchangeStatus(){
 if(!earlier||!later||!exchangeStatus)return;
 const available=state.mode==='all'&&Boolean(allExchanges?.length);
 earlier.disabled=later.disabled=!available;
 if(state.mode!=='all'){
  exchangeStatus.textContent='Choose all 45 forms to browse exchanges at unchanged rank.';
  return;
 }
 const count=allExchanges.length;
 const here=currentExchange();
 exchangeStatus.textContent=here<0
  ?count+' exchanges at unchanged rank'
  :'Exchange '+(here+1)+' of '+count+' · '+fmt(state.inspect)+' · '+(state.year-1)+' → '+state.year;
}
function browseExchange(direction){
 if(state.mode!=='all'||!allExchanges?.length)return;
 const count=allExchanges.length;
 const here=currentExchange();
 const index=here>=0?(here+direction+count)%count
  :direction>0?allExchanges.findIndex(item=>item.year>state.year)
   :allExchanges.findLastIndex(item=>item.year<state.year);
 const item=allExchanges[index<0?(direction>0?0:count-1):index];
 const entering=item.entered.map(c=>baseOf(c.i));
 const leaving=item.left.map(c=>baseOf(c.i));
 const one=entering.find(family=>leaving.some(other=>other!==family))??entering[0];
 const target=baseOf(item.inspect);
 const two=leaving.find(family=>family!==one)
  ??(target!==one?target:(one+1)%families.length);
 Object.assign(state,{year:item.year,inspect:item.inspect,one,two});
 render();announce();save();
}
earlier?.addEventListener('click',()=>browseExchange(-1));
later?.addEventListener('click',()=>browseExchange(1));
function showTransition(t){
 const out=$('transition');
 const inspected=curves.find(c=>c.i===state.inspect);
 const summary=document.createElement('div');
 if(!t){
  summary.textContent=fmt(inspected.i)+' · 1800 · Rank '+inspected.ranks[0]+' · No previous year';
  out.replaceChildren(summary);
  return;
 }
 const previous=t-1;
 const ranks=inspected.ranks;
 const delta=Number(inspected.exact[t]-inspected.exact[previous])*10**(2-places);
 const signed=(delta<0?'−':delta>0?'+':'')+Math.abs(delta).toFixed(9)+' percentage points';
 const crossings=(from,to)=>{
  const old=strictlyAbove(inspected,curves,from);
  return strictlyAbove(inspected,curves,to).filter(c=>!old.includes(c))
   .sort((a,b)=>a.ranks[to]-b.ranks[to]||a.i-b.i);
 };
 const list=group=>group.length?group.map(c=>fmt(c.i)).join(', '):'None';
 const entering=crossings(previous,t);
 const leaving=crossings(t,previous);
 const changes=document.createElement('div');
 summary.textContent=fmt(inspected.i)+' · '+(start+previous)+' → '+(start+t)+
  ' · Rank '+ranks[previous]+' → '+ranks[t]+' · Share '+signed;
 changes.textContent='Newly above ('+entering.length+'): '+list(entering)+
  ' · No longer above ('+leaving.length+'): '+list(leaving);
 out.replaceChildren(summary,changes);
}
function show(year){
 const t=year-start;
 $('year').value=String(year);
 $('year').setAttribute('aria-valuetext',String(year));
 $('current').textContent=year;$('date').textContent=year;
 showTransition(t);
 showExchangeStatus();
 for(const p of panels){
  const x=p.x(t);
  p.g.setAttribute('data-year',year);
  const selectedYear=p.hasYearLabel
   ?'<text data-selected-year="" x="'+x+'" y="13" text-anchor="middle" fill="var(--ink)">'+year+'</text>'
   :'';
  const highlighted=highlightedCurves();
  const positions=highlighted.map(c=>p.y(p.isRank?c.ranks[t]:c.values[t]));
  p.g.innerHTML='<line x1="'+x+'" x2="'+x+'" y1="'+(p.top-6)+'" y2="'+(p.bottom+4)+'" stroke="var(--hair)" stroke-width="1.1"/>'+selectedYear+highlighted.map((c,j)=>marker(c.i,x,positions[j],4,positions.some((v,k)=>j!==k&&Math.abs(v-positions[j])<10))).join('');
 }
 const picked=highlightedCurves();
 const sorted=curves.slice().sort((a,b)=>a.ranks[t]-b.ranks[t]||a.i-b.i);
 $('read').tBodies[0].innerHTML=sorted.filter(c=>picked.includes(c)).map(c=>'<tr><td><span class="nd-swatch">'+swatch(c.i,true)+name(c.i)+'</span></td><td>'+c.ranks[t]+'</td><td>'+frac(c.values[t])+'</td></tr>').join('');
 $('table').tBodies[0].innerHTML=sorted.map(c=>'<tr data-word="'+escapeMarkup(c.word)+'" data-rank="'+c.ranks[t]+'" data-value="'+c.values[t]+'"'+(picked.includes(c)?' class="nd-picked"':'')+'><td>'+head(c.i)+'</td>'+(state.mode==='sum'?'<td>'+(summed(c.i)?head(mate(c.i)):'—')+'</td>':'')+'<td>'+c.ranks[t]+'</td><td>'+frac(c.values[t])+'</td></tr>').join('');
 verbReadings(t);
 $('order').innerHTML=orderText(t);
 const edge=events.includes(year)?year
  :events.length?events.reduce((u,v)=>Math.abs(v-.5-year)<Math.abs(u-.5-year)?v:u):null;
 const toggle=$('swap');
 toggle.textContent=edge?(edge-1)+' ⇄ '+edge:'1800';
 toggle.dataset.jump=String(edge?(year===edge?edge-1:edge):start);
 toggle.setAttribute('aria-label',edge?'Compare '+(edge-1)+' with '+edge+'. Go to '+toggle.dataset.jump:'Go to 1800');
 $('jump').textContent=events.length?'Arrows · Changes in pair order':matchups.length?'No change in pair order':'No paired comparison';
 $('jump').removeAttribute('data-active');
 $('roster-title').textContent='All '+curves.length+(state.mode==='sum'?' entries':' forms')+' in '+year;
 $('prev').disabled=!events.some(y=>y<year);
 $('next').disabled=!events.some(y=>y>year);
}
function announce(){
 const t=state.year-start;
 const highlighted=highlightedCurves().map(c=>fmt(c.i)+', rank '+c.ranks[t]+', '+frac(c.values[t]));
 const transition=Array.from($('transition').children,part=>part.textContent);
 const exchange=state.mode==='all'&&currentExchange()>=0&&exchangeStatus
  ?[exchangeStatus.textContent]:[];
 $('live').textContent=[...exchange,...transition,...highlighted].join('. ');
}
function stop(){
 if(playing!==null)window.clearInterval(playing);playing=null;
 $('play').textContent='Play';
}
function commit(y,persist=true){
 stop();state.year=yr(y);show(state.year);
 if(persist){announce();save();}
}
function render(){
 stop();
 for(const b of all('[data-mode]'))b.setAttribute('aria-pressed',String(state.mode===b.dataset.mode));
 for(const b of all('[data-view]'))b.setAttribute('aria-pressed',String(state.view===b.dataset.view));
 setWords();series();setInspectedForms();draw();
}
const examples={
 exchange:[1801,'on','not','The'],
 case:[2009,'a','in','a'],
 move:[2009,'are','it','are'],
 hold:[2009,'are','were','were'],
};
function applyExample(key){
 if(!Object.hasOwn(examples,key))return false;
 const [year,first,second,inspected]=examples[key];
 Object.assign(state,{
  year,one:families.indexOf(first),two:families.indexOf(second),
  inspect:words.indexOf(inspected),mode:'all',view:'both',
 });
 return true;
}
for(const button of all('button[data-example]'))button.addEventListener('click',()=>{
 if(applyExample(button.dataset.example)){render();announce();save();}
});
for(const key of ['mode','view'])for(const b of all('[data-'+key+']'))b.addEventListener('click',()=>{
 state[key]=b.dataset[key];render();announce();save();
});
for(const id of ['one','two'])$(id).addEventListener('change',()=>{
 state[id]=Number($(id).value);render();announce();save();
});
$('inspect').addEventListener('change',()=>{
 stop();
 state.inspect=Number($('inspect').value);
 if(state.mode==='all')draw();
 else{showTransition(state.year-start);showExchangeStatus();}
 announce();save();
});
$('year').addEventListener('input',()=>commit($('year').valueAsNumber,false));
$('year').addEventListener('change',()=>{if(state.year!==$('year').valueAsNumber)commit($('year').valueAsNumber,false);announce();save();});
$('swap').addEventListener('click',()=>commit(Number($('swap').dataset.jump)));
for(const b of all('[data-endpoint]'))b.addEventListener('click',()=>commit(Number(b.dataset.endpoint)));
$('prev').addEventListener('click',()=>commit(events.filter(y=>y<state.year).at(-1)??state.year));
$('next').addEventListener('click',()=>commit(events.find(y=>y>state.year)??state.year));
$('play').addEventListener('click',()=>{
 if(playing!==null){stop();announce();save();return;}
 if(state.year>=last){state.year=start;show(start);}
 $('play').textContent='Pause';
 playing=window.setInterval(()=>{
  state.year=yr(state.year+1);show(state.year);
  if(state.year===last){stop();announce();save();}
 },window.matchMedia('(prefers-reduced-motion: reduce)').matches?300:140);
});
const hovered=(svg,e)=>{
 const p=panels.find(item=>item.el===svg);
 if(!p)return state.year;
 const rect=svg.getBoundingClientRect();
 return yr(start+span*((e.clientX-rect.left)/rect.width*p.W-p.l)/(p.r-p.l));
};
function inspect(svg,e,year){
 const p=panels.find(pt=>pt.el===svg);
 if(!p)return;
 const t=year-start,rect=svg.getBoundingClientRect(),h=(e.clientY-rect.top)*svg.viewBox.baseVal.height/rect.height;
 const position=c=>p.y(p.isRank?c.ranks[t]:c.values[t]);
 const c=p.shown.reduce((a,b)=>Math.abs(position(a)-h)<=Math.abs(position(b)-h)?a:b);
 if(Math.abs(position(c)-h)>9)return;
 const spot=document.createElementNS('http://www.w3.org/2000/svg','circle');
 for(const [k,v] of Object.entries({cx:p.x(t),cy:position(c),r:5.4,fill:'none',stroke:'var(--ink)','stroke-width':1.5}))spot.setAttribute(k,v);
 p.g.appendChild(spot);
 $('jump').setAttribute('data-active','true');
 $('jump').textContent=fmt(c.i)+' · '+year+' · '+frac(c.values[t])+' · Rank '+c.ranks[t];
}
for(const svg of [$('freq'),$('rank')]){
 // Horizontal gestures scrub the chart while vertical swipes scroll the page.
 svg.style.touchAction='pan-y';
 let pointer=null;
 svg.addEventListener('pointerdown',e=>{
  if(!e.isPrimary||e.button!==0||!panels.some(panel=>panel.el===svg))return;
  pointer={id:e.pointerId,x:e.clientX,y:e.clientY,dragging:e.pointerType!=='touch'};
  svg.setPointerCapture(e.pointerId);
  if(pointer.dragging)commit(hovered(svg,e),false);
 });
 svg.addEventListener('pointermove',e=>{
  if(pointer?.id===e.pointerId){
   const dx=Math.abs(e.clientX-pointer.x),dy=Math.abs(e.clientY-pointer.y);
   if(dx>5&&dx>dy)pointer.dragging=true;
   if(pointer.dragging)commit(hovered(svg,e),false);
  }else if(!pointer&&e.pointerType==='mouse'&&playing===null){
   state.year=hovered(svg,e);show(state.year);inspect(svg,e,state.year);
  }
 });
 svg.addEventListener('pointerleave',()=>{if(!pointer)show(state.year);});
 svg.addEventListener('pointerup',e=>{
  if(pointer?.id!==e.pointerId)return;
  const tap=Math.hypot(e.clientX-pointer.x,e.clientY-pointer.y)<=5;
  if(pointer.dragging||tap)commit(hovered(svg,e));
  pointer=null;
 });
 const clearPointer=e=>{if(pointer?.id===e.pointerId)pointer=null;};
 svg.addEventListener('pointercancel',clearPointer);
 svg.addEventListener('lostpointercapture',clearPointer);
}
$('roster').open=settings.roster===true;
$('roster').addEventListener('toggle',save);
function pauseForExit(){
 if(playing!==null)stop();
 save();
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)pauseForExit();});
window.addEventListener('pagehide',pauseForExit);
new IntersectionObserver(([entry])=>{
 if(!entry.isIntersecting&&playing!==null)pauseForExit();
}).observe(root.querySelector('.nd-charts'));
let width=-1;
new ResizeObserver(([entry])=>{
 const w=Math.round(entry.contentRect.width);
 if(w===width)return;
 width=w;
 window.cancelAnimationFrame(timer);
 if(w>0)timer=window.requestAnimationFrame(draw);
}).observe(root.querySelector('.nd-charts'));
const deepLink=new URLSearchParams(location.search).get('example');
if(!applyExample(deepLink)&&!Number.isInteger(settings.year))applyExample('exchange');
render();
})();
