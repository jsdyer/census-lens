import test from 'node:test';
import assert from 'node:assert/strict';
import {match,difference,comparisonScale} from '../web/model.mjs';
test('geography and type search',()=>assert.deepEqual(match([['1','Montréal, Ville QC'],['2','Marieville, Ville QC']],'montreal qc'),[['1','Montréal, Ville QC']]));
test('missing values and percentage points',()=>{assert.equal(difference(18.1,42.5),24.4);assert.equal(difference(null,0),null);});

test('paired symbols have a common scale for small communities and national totals',()=>{
  for(const [a,b] of [[132603,439819],[0,0],[1.2,4.6],[0,36991981],[58,25]]){
    const s=comparisonScale(a,b,'people');
    assert.equal(s.count,20);
    assert.ok(s.step>=1 && Number.isInteger(s.step));
    s.shares.forEach((v,i)=>{
      assert.ok(v>=0 && v<=1);
      assert.ok(Math.abs(v*s.step*s.count-[a,b][i])<0.00001);
    });
  }
  assert.equal(comparisonScale(null,5,'dwellings'),null);
  assert.equal(comparisonScale(5,null,'%'),null);
});
test('the shared axis accommodates declines and growth above 100 percent',()=>{
  const delta=comparisonScale(-2,8,'%');
  assert.equal(delta.zero,0.2);
  assert.deepEqual(delta.shares,[0,1]);
  assert.equal(comparisonScale(30,1840,'%').limit,1840);
  assert.equal(comparisonScale(30,65,'%').limit,100);
  assert.equal(comparisonScale(0,0,'CAD').zero,0);
});
