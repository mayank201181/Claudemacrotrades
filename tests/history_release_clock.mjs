// No observed prices or market data. Clock-only private index fixtures.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {gzipSync} from 'node:zlib';
import {JSDOM} from 'jsdom';
import {validateIndex, InvalidHistory} from '../site/lib/history-store.mjs';

function fixture() {
  const row = {id:'ESTR',name:'Fixture',aliases:'',asset_class:'Rates',sub_class:'Generated',
    region:'Test',unit:'bp',bar_type:'close',source:'ECB',symbol:'Synthetic',second:'',
    source_url:'',source_note:'',second_source_url:'',second_source_note:'',
    prefix_url:'',prefix_note:'',primary_first:'',prefix_last:'',prefix:'',
    convention:'',calendar:'XECB',roll_note:'',licence:'Fixture',first:'2026-12-09',last:'2026-12-10',
    rows:2,splice:'',checked:'',stale:0,bytes:100,status:'ok',sha256:'a'.repeat(64),
    expected:'2026-12-11',cadence:'daily',raw_lag:1,normal_lag:1,allowances:[1,1],
    next:['2026-12-14T17:00Z','2026-12-15T17:00Z'],
    release:{due:'2026-12-10',lag:1,at:[['2026-12-14T07:00Z',1],['2026-12-15T07:00Z',2]]}};
  return {version:1,asof:'2026-12-11',generated:'2026-12-14T00:30Z',run:'1-1',
    stale_count:0,failed_count:0,total_bytes:row.bytes,series:[row]};
}

const read = meta => validateIndex(gzipSync(JSON.stringify(meta)));
test('release schedule is optional, strictly bounded, dated and count-only', () => {
  const legacy = fixture();
  delete legacy.series[0].release;
  read(legacy);
  read(fixture());
  for (const change of [
    r => r.extra = 'unapproved', r => r.due = '2026-12-12', r => r.lag = 0,
    r => r.at.reverse(), r => r.at[0][0] = '2026-12-14T00:00Z',
    r => r.at[1][0] = '2026-12-16T07:00Z', r => r.at[1][1]++,
    r => r.at[1].push('extra'), r => r.at[0][1] = -1,
  ]) {
    const meta = fixture();
    change(meta.series[0].release);
    assert.throws(() => read(meta), InvalidHistory);
  }
});

test('release before market close changes overdue count exactly once including on an open page', t => {
  const dom = new JSDOM('<main/>',{runScripts:'outside-only'});
  t.after(() => dom.window.close());
  dom.window.eval(readFileSync(new URL('../site/history.js',import.meta.url),'utf8'));
  const {timing} = dom.window.MacroDeskHistory;
  const meta = fixture();
  const row = meta.series[0];
  const at = utc => timing(row,Date.parse(utc));
  assert.equal(at('2026-12-14T06:59:59Z').banner,'');
  assert.equal(at('2026-12-14T07:00Z').overdue,1);
  assert.equal(at('2026-12-14T07:00Z').raw,1);
  assert.match(at('2026-12-14T07:00Z').banner,/normal T\+1/);
  assert.equal(at('2026-12-14T22:07Z').raw,2);
  assert.equal(at('2026-12-14T22:07Z').overdue,1);
  assert.equal(at('2026-12-15T07:00Z').overdue,2);
  // A subsequent writer snapshot at release must agree with the open page.
  meta.generated = '2026-12-14T07:00Z';
  row.release = {due:'2026-12-11',lag:0,at:[['2026-12-15T07:00Z',1]]};
  assert.throws(() => read(meta),InvalidHistory);
  meta.stale_count = row.stale = 1;
  read(meta);
  assert.equal(at(meta.generated).overdue,1);
});
