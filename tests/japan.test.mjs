import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {choices, chartRows, comparisonCSV, filter, measure, percent} from '../web/japan/model.mjs';
import {providerNote} from '../web/provider.mjs';

const data = JSON.parse(readFileSync(new URL('../web/data/japan.json', import.meta.url)));
const rows = choices(data);
const pair = ['40130','40100'].map(id => rows.find(row => row.id === id));

test('Bilingual search and place codes, independent of prefecture', () => {
  for (const text of ['横浜市', 'Yokohama Kanagawa', '１４１００']) {
    assert.deepEqual(filter(rows,text,false).map(p=>p.id), ['14100']);
  }
  assert.equal(filter(rows,'Tōkyō 新宿区',false)[0].id, '13104');
  assert.equal(filter(rows,'',true).length, 637);
  assert.equal(filter(rows,'40100',true)[0].name, 'Kitakyushu-shi');
  assert.equal(filter(rows,'40130',true).length, 0);
});

test('National figures and the single shared prefecture appear once', () => {
  const chart = chartRows(pair,data.national);
  assert.equal(chart.length, 4);
  assert.equal(chart[2].name, 'Fukuoka-ken');
  assert.equal(percent(chart[3].rates[0]), '-2.5%');
  assert.equal(percent(chart[3].rates[1]), '+2.7%');
  assert.equal(measure(pair[0],'population').current,1662793);
  assert.equal(measure(pair[1],'households').current,438769);
  assert.equal(measure(pair[1],'population').change,-35437);
  assert.equal(chartRows([pair[0],pair[0]],data.national).length,3);
  assert.equal(percent(0.01), '+<0.05%');
});

test('Futaba has published 2025 counts and no invented 2020 values or growth rates', () => {
  const futaba = rows.find(row => row.id === '07546');
  assert.deepEqual(measure(futaba,'population'),{base:null,change:211,current:211,rate:null});
  assert.equal(measure(futaba,'households').current,160);
  assert.equal(percent(null),'—');
  assert.throws(()=>measure({...futaba,id:'40130'},'population'));
  const csv = comparisonCSV([futaba,{...pair[0],name:'=formula'}],data);
  assert.match(csv,/"07546"/);
  assert.match(csv,/"population","","211","211",""/);
  assert.match(csv,/"'=formula"/);
  assert.match(csv,/e-Stat/);
  assert.equal(csv.trim().split('\r\n').length,5);
});

test('One failed check does not mask or contaminate the other receipt', () => {
  const at = data.checkedAt;
  const jp = {key:'ESTAT_APP_ID',status:'ok',checkedAt:at,lastSuccessAt:at};
  const pl = {...jp,key:'PL_BDL_CLIENT_ID',status:'rejected'};
  assert.equal(providerNote(jp.key,[pl,jp],at,Date.parse(at)),'');
  assert.match(providerNote(pl.key,[jp,pl],at),/failed/);
  assert.match(providerNote(jp.key,[jp,jp],at),/could not/);
  assert.match(providerNote(jp.key,[pl],at),/could not/);
  assert.match(providerNote(jp.key,[jp],at,Date.parse(at)+193*3600000),/overdue/);
});
