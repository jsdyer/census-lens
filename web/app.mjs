import {el,node,edition,choices,cards,table,pretty,exportCsv,fail} from './ui.mjs';
import {match,difference} from './model.mjs';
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
function update(){
  el('copy-status').textContent='';
  el('manual-link').hidden=true;
  el('link-warning').hidden=true;
  const a=el('left').value,b=el('right').value;
  el('copy').disabled=!a||!b;
  if(!a||!b){
    el('summary').textContent='Choose a matching place in both lists.';['cards','table'].forEach(id=>el(id).replaceChildren());el('download').disabled=true;el('quality').textContent='';el('source1').hidden=el('source2').hidden=true;return;
  }
  el('source1').hidden=el('source2').hidden=false;el('download').disabled=false;
  const first=data.places[a],second=data.places[b],i=Number(el('feature').value),m=data.metrics[i],diff=difference(first[6][i],second[6][i]);
  const label=(r,id)=>[r[0],r[2],first[0]===second[0] && first[2]===second[2] && a!==b?id:''].filter(Boolean).join(' · ');
  const leftName=label(first,a),rightName=label(second,b);
  cards([[leftName,value(a,i),m[1]],[rightName,value(b,i),m[1]]]);
  el('summary').textContent=diff==null?'A published value is unavailable for this comparison.':rightName+' minus '+leftName+' gives '+pretty(diff,m[2]==='%'?'percentage points':m[2])+'.';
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
