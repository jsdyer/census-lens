export const delta=(a,b)=>a==null||b==null?null:b-a;
export const rate=(a,b)=>a>0&&b!=null?100*(b-a)/a:null;
export const fold=s=>s.normalize('NFKD').toLowerCase().replace(/[\p{M}\p{P}\s]/gu,'');
export const title=r=>[r[0],r[1],r[2]].filter(Boolean).join(' · ');
export function calculate(row,offset){
  const v=row[3],flags=row[4],notes=row[5];
  const person=rate(...v.slice(0,2)), home=rate(...v.slice(offset,offset+2));
  const incomplete=notes.includes('3')||notes.includes('2');
  const cautious=flags.some(f=>f.includes('E'));
  const lead=person===null||home===null||notes.includes('3')?null:home-person;
  return {person,home,lead,incomplete,cautious};
}
export function rank(entries,offset,region,min,dir){
  return entries.filter(([key,row])=>key.length===7&&key.startsWith(region)&&row[3][0]>=min)
    .map(([key,row])=>({key,row,...calculate(row,offset)})).filter(x=>!x.incomplete&&!x.cautious&&x.lead!==null)
    .sort((x,y)=>dir*(y.lead-x.lead)||x.key.localeCompare(y.key));
}
export function csv(data){
 return data.map(row=>row.map(v=>{
   const s=v==null?'':String(v);
   return '"'+(typeof v==='string'&&/^\s*[=+@-]/.test(s)?"'":'')+s.replaceAll('"','""')+'"';
 }).join(',')).join('\r\n')+'\r\n';
}
