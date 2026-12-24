import test from 'node:test';
import assert from 'node:assert/strict';
import {rate,delta,calculate,rank,csv,fold} from '../web/growth/model.mjs';
test('rates preserve missing and zero, home comparison changes scope',()=>{
 const row=[1,2,3,[10,20,40,60,20,50],[],[]];
 assert.equal(rate(0,5),null);assert.equal(rate(null,4),null);assert.equal(delta(7,0),-7);
 assert.equal(calculate(row,2).lead,-50);assert.equal(calculate(row,4).lead,50);
 row[5]=['3'];assert.equal(calculate(row,4).lead,null);
});
test('rank excludes caution and incomplete rows, accepts new subdivisions',()=>{
 const rows=[['5400123',['City','','',[10,20,40,80],[],[]]],['5400124',['Area','','',[10,20,40,60],['r,E'],[]]],['5400125',['Test','','',[10,20,40,60],[],['2']]]];
 assert.equal(rank(rows,2,'54',10,1).length,1);assert.equal(rank(rows,2,'55',10,1).length,0);
 assert.equal(fold("Trois-Rivières"),'troisrivieres');assert.match(csv([["=A2",null,"city,place"]]),/^"'=A2","","city,place"/);
});
