import {title,calculate,csv,rank,delta,fold} from './model.mjs';
const el=id=>document.getElementById(id);
const make=(tag,text,cls)=>{const n=document.createElement(tag);if(text!=null)n.textContent=text;if(cls)n.className=cls;return n};
const fmt=n=>n==null?'—':n.toLocaleString('en-CA');
const amount=n=>n==null?'—':(n>0?'+':'')+fmt(n);
const pct=(n,suffix='%')=>n==null?'—':(n>0?'+':'')+n.toFixed(1)+suffix;
const params=new URLSearchParams(location.hash.slice(1)), keys=['left','right'];
const metrics=['Residents','Private dwellings','Occupied¹'];
let index,current,entries,areas,limit=8,token=0;
const note={2:'Excludes one or more incompletely enumerated reserves or settlements.',3:'Incomplete enumeration. This comparison is unavailable.',4:'Earlier counts were revised after a formal review.',5:'Boundary correction after formal review.',6:'Earlier boundaries and coverage were corrected.',7:'Earlier counts were adjusted to reflect a boundary change.'};
const base='../data/growth/';
async function load(file){
 const res=await fetch(base+file);
 if(!res.ok)throw Error('Missing data');
 return res.json();
}
function options(id,value){
 const terms=el(id+'Find').value.split(/\s+/).map(fold);
 const choices=entries.filter(([key,row])=>terms.every(t=>fold(title(row)+key).includes(t)));
 el(id).replaceChildren(...choices.map(([key,row])=>new Option(title(row)+' · '+key,key)));
 if(choices.some(x=>x[0]===value))el(id).value=value;
 el(id+'Info').textContent=choices.length?fmt(choices.length)+' matches':'No matches. Try a shorter place name or code.';
}
function choose(i,key){
 el(keys[i]+'Find').value='';
 options(keys[i],key);
}
function render(){
 const a=el('left').value,b=el('right').value;
 const offset=Number(el('measure').value);
 const both=[areas[a],areas[b]];
 const valid=both.every(Boolean);
 for(const k of ['share','swap','save'])el(k).disabled=!valid;
 el('profile').hidden=!valid||current.year!==2021;
 el('cards').replaceChildren();el('copied').textContent='';
 if(!valid){el('notice').textContent='Choose a match in both lists.';return;}
 el('notice').textContent=a===b?'Both places are the same. Try another match.':'';
 el('profile').href='../?left='+both[0][6]+'&right='+both[1][6];
 const comparisons=both.map(r=>calculate(r,offset));
 const rates=comparisons.flatMap(x=>[x.person,x.home]).filter(x=>x!=null);
 const min=Math.min(0,...rates),max=Math.max(0,...rates),span=max-min||1;
 for(const [i,row] of both.entries()){
  const [name,type,pr,values,flags,notes,dguid]=row;
  const c=comparisons[i], card=make('article');
  card.append(make('p',[type,pr].filter(Boolean).join(' · '),'eyebrow'),make('h3',name),make('small',dguid+' · '+(current.year-5)+' to '+current.year));
  for(const [n,label,style]of [[c.person,'Residents','people'],[c.home,offset===4?'Occupied dwellings':'Private dwellings','homes']]){
   const plot=make('div','','plot '+style),desc=make('div','','bar-label'),track=make('div','','track');
   desc.append(make('b',label),make('strong',pct(n)));
   const zero=make('span','','zero'),bar=make('span','','fill');
   zero.style.left=(-100*min/span)+'%';bar.style.left=100*(Math.min(0,n??0)-min)/span+'%';
   bar.style.width=100*Math.abs(n??0)/span+'%';track.append(zero,bar);plot.append(desc,track);card.append(plot);
  }
  card.append(make('p',c.lead==null?'No comparable growth rates.':Math.abs(c.lead)<0.05?'Changes were within 0.05 percentage points.':(c.lead>0?'Dwelling':'Population')+' growth led by '+Math.abs(c.lead).toFixed(1)+' percentage points.','lead'));
  const table=make('table');
  table.setAttribute('aria-label','Counts for '+name);
  for(const [j,label] of ['Measure',...metrics].entries()){
   const tr=make('tr'),k=(j-1)*2;
   tr.append(make('th',label));
   for(const t of j===0?[current.year-5,current.year,'Change']:[fmt(values[k]),fmt(values[k+1]),amount(delta(values[k],values[k+1]))])tr.append(make(j?'td':'th',t));
   table.append(tr);
  }
  card.append(table,make('small','¹ Private dwellings occupied by usual residents.'));
  const alerts=notes.map(n=>note[n]);if(flags.some(f=>f.includes('r')))alerts.push('Revised counts are included.');
  if(c.cautious)alerts.push('Use with caution.');
  if(flags.some(f=>f==='x'))alerts.push('Suppressed values are hidden.');
  if(alerts.length)card.append(make('p',alerts.join(' '),'warning'));
  el('cards').append(card);
 }
 const state=new URLSearchParams({left:a,right:b,year:current.year,edition:current.file,measure:offset});
 history.replaceState(null,'','#'+state);
}
function board(){
 const data=rank(entries,Number(el('measure').value),el('region').value,Number(el('size').value),Number(el('sort').value));
 el('sample').textContent=fmt(data.length)+' comparable communities · '+(current.year-5)+'–'+current.year+'. Lead = dwelling change minus population change, in percentage points.';
 el('board').replaceChildren();el('more').hidden=data.length<=limit;
 data.slice(0,limit).forEach(x=>{
  const btn=make('button','','rank');
  btn.append(...[title(x.row),pct(x.person),pct(x.home),pct(x.lead,' pp')].map(t=>make('span',t)));
  btn.onclick=()=>{choose(1,x.key);render();el('controls').scrollIntoView();el('right').focus({preventScroll:true})};
  el('board').append(btn);
 });
}
async function edition(initial=false){
 const t=++token, ed=index.editions[Number(el('edition').value)];
 el('app').hidden=true;el('load').hidden=false;
 const data=await load(ed.file);
 if(t!==token)return;
 if(Object.keys(data).length!==ed.count)throw Error('Incomplete');
 current=ed;areas=data;
 entries=Object.entries(data).sort((a,b)=>a[1][0].localeCompare(b[1][0]));
 let changed=false;
 keys.forEach((id,i)=>{
   const wanted=initial?params.get(id):el(id).value;
   if(wanted&&!Object.hasOwn(data,wanted))changed=true;
   choose(i,Object.hasOwn(data,wanted)?wanted:index.defaults[i]);
 });
 el('region').replaceChildren(new Option('Across Canada',''),...entries.filter(([k])=>k.length===2).map(([k,r])=>new Option(r[0],k)));
 el('table').href='https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid='+ed.label+'02';el('source').href=ed.source;
 el('stamp').textContent=fmt(ed.count)+' areas, including '+fmt(entries.filter(([k])=>k.length===7).length)+' subdivisions. Edition saved '+ed.captured.slice(0,10)+'. Sources checked '+index.checked_at.slice(0,10)+'.';
 el('flags').textContent=fmt(entries.filter(([k,r])=>r[5].includes('7')).length)+' areas have a boundary adjustment flag. The earlier counts here may differ from their original release.';
 limit=8;render();board();
 if(changed||(initial&&params.has('edition')&&params.get('edition')!==ed.file))el('notice').textContent='A place or edition from your link is unavailable. Review the replacement selections and boundaries.';
 el('load').hidden=true;el('app').hidden=false;
}
function error(){el('load').hidden=false;el('load').textContent='Unable to load this release. Try reloading or open the official sources from Census Lens.'}
async function run(){
 index=await load('status.json');
 for(const [i,k] of keys.entries()){
  const wrap=make('div'),label=make('label',i?'Second area':'First area');label.htmlFor=k+'Find';
  const input=make('input');input.type='search';input.id=k+'Find';input.placeholder='Name, province or code';
  const list=make('select');list.id=k;list.setAttribute('aria-label',label.textContent+' matches');
  const info=make('small');info.id=k+'Info';info.setAttribute('aria-live','polite');
  input.oninput=()=>{options(k,list.value);render()};list.onchange=render;
  wrap.append(label,input,list,info);el('pickers').append(wrap);
 }
 const optionsByTime=index.editions.map((d,i)=>new Option((d.year-5)+'–'+d.year+' · saved '+d.captured.slice(0,10),i)).reverse();
 el('edition').replaceChildren(...optionsByTime);
 let j=index.editions.findLastIndex(d=>params.has('edition')?d.file===params.get('edition'):d.label===index.latest);
 if(j>=0)el('edition').value=j;
 el('edition').onchange=()=>edition().catch(error);
 if(params.get('measure')==='4')el('measure').value='4';
 el('measure').onchange=()=>{render();board()};
 for(const [id,pair]of [['coasts',index.defaults],['reset',['5915001','5915002']]])el(id).onclick=()=>{pair.forEach((v,i)=>choose(i,v));render()};
 el('country').onclick=()=>{choose(1,'11124');render()};
 el('swap').onclick=()=>{const a=el('left').value;choose(0,el('right').value);choose(1,a);render()};
 for(const k of ['region','size','sort'])el(k).onchange=()=>{limit=8;board()};
 el('more').onclick=()=>{limit+=20;board()};
 el('share').onclick=async()=>{try{await navigator.clipboard.writeText(location.href);el('copied').textContent='Link copied.'}catch{el('copied').textContent='Copy the link from the address bar.'}};
 el('save').onclick=()=>{
  const out=[['DGUID','Name','Type','Province','Measure','Year','Count','Flag','Area notes','Capture UTC','Source']];
  for(const k of keys){
   const [n,t,p,values,flags,notes,id]=areas[el(k).value];
   values.forEach((v,i)=>out.push([id,n,t,p,metrics[Math.floor(i/2)],i%2?current.year:current.year-5,v,flags[i],notes.map(x=>note[x]).join(' '),current.captured,current.source]));
  }
  const a=make('a');a.href=URL.createObjectURL(new Blob([csv(out)],{type:'text/csv;charset=utf-8'}));a.download='census-changes-'+current.year+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
 };
 const watch=index.watches.at(-1), list=await load(watch.file);
 el('watch').textContent='Last catalogue check '+index.checked_at.slice(0,10)+'. '+list.length+' new census product records for '+index.watch_year+' onward. Each table must pass a geography and counts review before it enters the comparison.';
 if(list.length)el('future').textContent='New tables detected. Only reviewed editions appear in the comparison.';
 else if(index.checked_at.slice(0,10)>=index.release_day)el('future').textContent='Awaiting a reviewed release. Check the official calendar for publication details.';
 for(const item of list){const a=make('a',item.title);a.href='https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid='+item.id+'01';const p=make('p');p.append(a);el('releases').append(p)}
 await edition(true);
}
run().catch(error);
