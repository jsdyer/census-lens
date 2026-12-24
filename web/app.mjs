import {el,node,edition,choices,cards,table,pretty,exportCsv,fail} from './ui.mjs';
import {match,difference,comparisonScale} from './model.mjs?v=paired';
let data,picker,rows=[];
const url='https://www12.statcan.gc.ca/census-recensement/2021/dp-pd/prof/details/page.cfm?Lang=E&DGUIDlist=';
function refreshPicker(q,id,preferred){
  const items=match(picker,el(q).value);
  choices(id,items,preferred);if(!items.length)el(id).add(new Option('No matching geography',''));
}
function value(id,i){
  const r=data.places[id],v=r[6][i],m=data.metrics[i],flag=data.flags[id]?.[m[0]];
  return pretty(v,m[2])+(flag?' ['+flag+']':'');
}
function comparisonLink(){
  const link=new URL(location.pathname,location.origin);
  link.search=new URLSearchParams({
    left:el('left').value,right:el('right').value,
    indicator:data.metrics[Number(el('feature').value)][0],topic:el('topic').value
  });
  return link.href;
}
async function copyComparison(){
  const link=comparisonLink();
  el('manual-link').hidden=true;
  try{
    await navigator.clipboard.writeText(link);
    if(!el('copy').disabled && comparisonLink()===link)el('copy-status').textContent='Comparison link copied.';
  }catch{
    if(el('copy').disabled || comparisonLink()!==link)return;
    const field=el('manual-link');
    field.value=link;field.hidden=false;field.focus();field.select();
    el('copy-status').textContent='Copy the selected comparison link.';
  }
}
const person = 'M8 0a3.6 3.6 0 1 1 0 7.2A3.6 3.6 0 0 1 8 0ZM1 14Q1 9 6 9h4q5 0 5 5v6h-3V14h-1v15H8.6v-9H7.4v9H5V14H4v6H1Z';
const house = 'M0 11 8 3l8 8v2h-2v11h-4v-7H6v7H2V13H0Z';

function drawValues(a,b,unit) {
  const scale = comparisonScale(a,b,unit);
  const guide = el('scale');
  guide.textContent = '';
  if (!scale) return;
  if (scale.step) {
    guide.textContent = 'Each full symbol represents ' + (scale.step === 1 ?
      (unit === 'people' ? 'one person' : 'one dwelling') : pretty(scale.step, unit)) + '.';
  } else {
    guide.textContent = 'Shared scale from ' + pretty(scale.bottom,unit) + ' to ' + pretty(scale.limit,unit) + '.';
  }
  for (const [i, share] of scale.shares.entries()) {
    const graphic = node('div', undefined, 'plot');
    graphic.setAttribute('aria-hidden','true');
    if (scale.step) {
      for (let j=0; j<scale.count; j++) {
        const glyph = document.createElementNS('http://www.w3.org/2000/svg','svg');
        glyph.setAttribute('viewBox','0 0 16 30');
        const path = document.createElementNS(glyph.namespaceURI,'path');
        path.setAttribute('d',unit === 'people' ? person : house);
        path.setAttribute('fill','var(--empty)');
        glyph.append(path);
        const fill = Math.min(1,Math.max(0,share*scale.count-j));
        if (fill > 0) {
          const mark = path.cloneNode();
          mark.setAttribute('fill','currentColor');
          if (fill < 1) mark.style.clipPath = 'inset(0 '+((1-fill)*100)+'% 0 0)';
          glyph.append(mark);
        }
        graphic.append(glyph);
      }
    } else {
      graphic.classList.add('bar');
      const fill = node('i');
      fill.style.left = 100 * Math.min(share,scale.zero)+'%';
      fill.style.width = 100 * Math.abs(share-scale.zero)+'%';
      const origin = node('b');
      origin.style.left = scale.zero * 100+'%';
      graphic.append(fill,origin);
    }
    el('cards').children[i].append(graphic);
  }
}

function swapPlaces() {
  const [from,to] = [el('find1'),el('find2')];
  const left = el('left').value, right = el('right').value;
  [from.value,to.value]=[to.value,from.value];
  refreshPicker('find1','left',right);
  refreshPicker('find2','right',left);
  update();
}

function update(){
  el('copy-status').textContent='';
  el('manual-link').hidden=true;
  el('link-warning').hidden=true;
  const a=el('left').value,b=el('right').value;
  const eligible=s=>/^2021A000(5[0-9]{7}|2[0-9]{2}|011124)$/.test(s);
  el('growth').href=eligible(a)&&eligible(b)?'./growth/#left='+a.slice(9)+'&right='+b.slice(9):'./growth/';
  el('copy').disabled=el('swap').disabled=!a||!b;
  el('scale').textContent='';
  if(!a||!b){
    el('summary').textContent='Choose a matching place in both lists.';['cards','table'].forEach(id=>el(id).replaceChildren());el('download').disabled=true;el('quality').textContent='';el('source1').hidden=el('source2').hidden=true;return;
  }
  el('source1').hidden=el('source2').hidden=false;el('download').disabled=false;
  const first=data.places[a],second=data.places[b],i=Number(el('feature').value),m=data.metrics[i],diff=difference(first[6][i],second[6][i]);
  const label=(r,id)=>[r[0],r[2],first[0]===second[0] && first[2]===second[2] && a!==b?id:''].filter(Boolean).join(' · ');
  const leftName=label(first,a),rightName=label(second,b);
  cards([[leftName,value(a,i),m[1]],[rightName,value(b,i),m[1]]]);
  drawValues(first[6][i],second[6][i],m[2]);
  const summary=el('summary');
  if (diff == null) {
    summary.textContent='A published value is unavailable for this comparison.';
  } else if (diff === 0) {
    summary.textContent='Both selections have the same published value.';
  } else if (m[0] === '1' || m[0] === '2') {
    const short = [first[0], second[0]].map(name => name.split(',')[0]);
    const [from,to] = short[0] === short[1] ? [leftName,rightName] : short;
    const year = m[0] === '1' ? '2021' : '2016';
    summary.textContent = 'In ' + year + ', ' + to + ' had ' + pretty(Math.abs(diff)) +
      (diff > 0 ? ' more ' : ' fewer ') + (Math.abs(diff) === 1 ? 'resident' : 'residents') + ' than ' + from + '.';
  } else {
    const units = {'%':'percentage points', people:'people', dwellings:'dwellings', years:'years'};
    const singular = {'%':'percentage point', people:'person', dwellings:'dwelling', years:'year'};
    const gap = pretty(Math.abs(diff), (Math.abs(diff) === 1 ? singular : units)[m[2]] || m[2]);
    summary.textContent = 'The value for B is ' + gap + (diff > 0 ? ' higher' : ' lower') + ' than for A.';
  }
  const indices=data.metrics.map((_,i)=>i).filter(i=>el('topic').value==='All indicators'||data.metrics[i][4]===el('topic').value);
  rows=indices.map(i=>[data.metrics[i][1],data.metrics[i][2],first[6][i],data.flags[a]?.[data.metrics[i][0]]||'',second[6][i],data.flags[b]?.[data.metrics[i][0]]||'']);
  table('table',['Indicator',leftName,rightName],indices.map(i=>[data.metrics[i][1],value(a,i),value(b,i)]));
  el('source1').href=url+a;el('source2').href=url+b;
  el('quality').textContent=[first,second].map((r,k)=>(k?rightName:leftName)+' · short-form / long-form total non-response rates: '+(r[3]||'unavailable')+'% / '+(r[4]||'unavailable')+'%; published quality flag '+r[5]+'.').join(' ')+ ' The original profiles explain the geographic flags. x means suppressed for confidentiality, … means not applicable and .. means unavailable.';
}
async function start(){
  let status;[data,status]=await edition();
  const statusLine=el('status');
  const cert=status.verification;
  const bulkLabel={download:'Bulk file retrieved ', 'local-import':'Bulk file imported '}[status.bulk_method] || 'Bulk edition dated ';
  statusLine.textContent=status.count.toLocaleString('en-CA')+' geographies · 2021 Census Profile · '+bulkLabel+status.retrieved+'.';
  if(cert?.method==='statcan-sdmx'){
    const link=document.createElement('a');
    link.href='https://www12.statcan.gc.ca/wds-sdw/2021profile-profil2021-eng.cfm';
    link.textContent='Statistics Canada’s Census Profile API';
    statusLine.append(' Verified '+cert.observations.toLocaleString('en-CA')+' observations on '+status.checked_at.slice(0,10)+' through ',link,'.');
    if(cert.blank_immigrant_flag_differences){
      statusLine.append(' Both sources leave '+cert.blank_immigrant_flag_differences.toLocaleString('en-CA')+' immigrant-share values blank. The bulk file marks them “...” (not applicable); the API marks them “E” (use with caution). The comparison displays the bulk symbols.');
    }
  }
  picker=Object.entries(data.places).map(([id,[name,level,region]])=>[id,[name,level,region,id].filter(Boolean).join(' · ')]).sort((a,b)=>a[1].localeCompare(b[1]));
  choices('feature',data.metrics.map((m,i)=>[String(i),m[1]]),'0');choices('topic',['All indicators',...new Set(data.metrics.map(m=>m[4]))]);
  const params=new URLSearchParams(location.search);
  let invalid=false;
  for(const [field,id,initial,name] of [['find1','left','2021A00055915001','Langley'],['find2','right','2021A00051209034','Halifax']]){
    const wanted=params.get(id);
    const valid=Object.hasOwn(data.places,wanted);
    if(params.has(id)&&!valid)invalid=true;
    el(field).value=valid?data.places[wanted][0].split(',')[0]:name;
    refreshPicker(field,id,valid?wanted:initial);
  }
  if(params.has('indicator')){
    const i=data.metrics.findIndex(m=>m[0]===params.get('indicator'));
    if(i>=0)el('feature').value=String(i);else invalid=true;
  }
  if(params.has('topic')){
    if([...el('topic').options].some(o=>o.value===params.get('topic')))el('topic').value=params.get('topic');
    else invalid=true;
  }
  el('swap').onclick=swapPlaces;
  el('copy').onclick=copyComparison;
  for(const [field,id] of [['find1','left'],['find2','right']])el(field).oninput=()=>{refreshPicker(field,id,el(id).value);update();};
  for(const id of ['feature','topic','left','right'])el(id).onchange=update;
  el('download').onclick=()=>exportCsv(['Indicator','Unit',el('left').value,'Source symbol',el('right').value,'Source symbol'],rows,'census-lens-comparison');
  el('content').hidden=false;update();
  if(invalid){
    el('link-warning').textContent='Some selections in this link are unavailable. Check the replacement selections before using this comparison.';
    el('link-warning').hidden=false;
  }
}
start().catch(fail);
