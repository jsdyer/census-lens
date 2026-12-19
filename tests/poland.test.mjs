import test from 'node:test';
import assert from 'node:assert/strict';
import {describe, filterPlaces, fold, format, healthNote, sourceURL, value} from '../web/poland/model.mjs';

test('distinguish namesakes and find Polish names with diacritics or IDs', () => {
  const rows = ['011212001011', '011212001022'].map(id => {
    const label = describe({name: 'Bochnia', id}, {'0112': 'Małopolskie'});
    return {id, search: fold(label)};
  });
  assert.equal(filterPlaces(rows, 'malopolskie Bochnia').length, 2);
  assert.equal(filterPlaces(rows, 'Bochnia rural')[0].id, rows[1].id);
  assert.equal(filterPlaces(rows, rows[0].id).length, 1);
  assert.equal(fold('Łódź'), 'lodz');
  assert.equal(new URL(sourceURL(rows[0].id, '2025')).searchParams.getAll('var-id').length, 3);
});
test('shares use each geography and year, real zero differs from missing', () => {
  const counts = [[100, 200, null], [15, 0, null], [20, 50, null]];
  assert.equal(value(counts, 0, 'children'), .15);
  assert.equal(format(value(counts, 1, 'older'), 'older'), '25.0%');
  assert.equal(format(value(counts, 1, 'youngCount'), 'youngCount'), '0');
  assert.equal(format(value(counts, 2, 'total'), 'total'), '—');
});
test('failed, stale, inconsistent and unreadable checks stay visible', () => {
  const at = '2026-12-19T00:00:00Z';
  const receipt = {key: 'PL_BDL_CLIENT_ID', status: 'ok', checkedAt: at, lastSuccessAt: at};
  assert.equal(healthNote([receipt], at, Date.parse(at)), '');
  assert.match(healthNote([{...receipt, status: 'rejected'}], at), /failed/);
  assert.match(healthNote([receipt], at, Date.parse(at) + 9*86400000), /overdue/);
  assert.match(healthNote([receipt], 'other'), /different/);
  assert.match(healthNote(null, at), /could not/);
});

test('CSV preserves leading zeros and empty years, quotes labels and includes attribution', async () => {
  const {comparisonCSV} = await import('../web/poland/model.mjs');
  const csv = comparisonCSV([{id: '011212001011', name: '=formula', counts: [[25,null],[0,null],[2,null]]}],
    {years: ['2020','2021'], provinces:{'0112':'Małopolskie'}, licence: 'CC BY', sourceUpdated: '2026-05-06'});
  assert.ok(csv.includes('"011212001011","\'=formula"'));
  assert.ok(csv.includes('"25","0","2"'));
  assert.ok(csv.includes('"2021","","",""'));
  assert.ok(csv.includes('Statistics Poland BDL'));
});
