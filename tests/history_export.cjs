// Run with node alone, or through history_export.py for spreadsheet reader checks.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
global.window = {};
require('../site/history-export.js');
const {workbook,csvFile} = window.MacroDeskHistoryExport;
function fixture(id,j) {
  const data = {id,d:[],o:[],h:[],l:[],c:[],rolls:[]};
  const meta = {id,name:'Generated ' + id,source:'=Fixture & <source>',symbol:'Mock',unit:['price','bp','%'][j],
    source_url:'https://example.org/fixture/'+id+'/primary?sample=1&units=raw',source_note:'Choose "Sample", daily',
    second:j===2 ? '' : 'Fixture check',checked:j===0 ? 'Fixture check' : '',
    second_source_url:j===2 ? '' : 'https://example.org/fixture/'+id+'/second',second_source_note:'Compare close',
    bar_type:j===1 ? 'close' : 'ohlc',prefix:j===2 ? '' : 'Alternate fixture',
    prefix_url:j===2 ? '' : 'https://example.org/fixture/'+id+'/prefix',prefix_note:'Select the earlier file',
    roll_note:j===0 ? 'Generated, no adjustment' : '',splice:j===0 ? '2006-02-03' : j===1 ? '2026-01-02' : ''};
  const end = '2026-12-11', begin = j === 0 ? '1976-12-11' : '2025-10-01';
  let seed = 20261213 + j;
  for (let t=Date.parse(begin); t<=Date.parse(end); t+=86400000) {
    const day = new Date(t);
    if (!(day.getUTCDay()%6) || (j && day.getUTCDate() === j)) continue;
    seed = Math.imul(seed,1664525) + 1013904223 >>> 0;
    const stamp = day.toISOString().slice(0,10);
    const close = ((seed % 50000) - 2000)/1024;
    const full = j===2 || (!j && stamp>=meta.splice);
    data.d.push(stamp);
    data.o.push(full ? close-.125 : null);
    data.h.push(full ? close+.5 : null);
    data.l.push(full ? close-.25 : null);
    data.c.push(close);
  }
  meta.last = data.d.at(-1);
  meta.primary_first = meta.splice || data.d[0];
  meta.prefix_last = meta.splice ? data.d[data.d.indexOf(meta.splice)-1] : '';
  return {meta,data,from:'2025-12-11',to:end};
}
async function test(destination) {
  const items = ['TEST_A','TEST_B','TEST_C'].map(fixture);
  const cases = {year:items,max:[{...items[0],from:items[0].data.d[0]}]};
  for (const [name,selection] of Object.entries(cases)) {
    const blob = workbook(selection), bytes = Buffer.from(await blob.arrayBuffer());
    assert.equal(bytes.readUInt32LE(0),0x04034b50);
    assert.equal(bytes.readUInt32LE(bytes.length-22),0x06054b50);
    if (destination) {
      await fs.writeFile(path.join(destination,name+'.xlsx'),bytes);
      await fs.writeFile(path.join(destination,name+'.json'),JSON.stringify(selection));
    }
    for (const item of selection) {
      const csv = Buffer.from(await csvFile(item).arrayBuffer());
      const text = csv.toString('utf8');
      assert.ok(text.includes(item.meta.source_url));
      assert.ok(text.includes(`"'=Fixture`));
      if (item.meta.second) assert.ok(text.includes(item.meta.second_source_url));
      if (item.meta.prefix) assert.ok(text.includes(item.meta.prefix_url));
      assert.equal(text.trimEnd().split('\r\n').length,13 + item.data.d.filter(d => d>=item.from && d<=item.to).length);
      if (destination) await fs.writeFile(path.join(destination,name+'-'+item.meta.id+'.csv'),csv);
    }
  }
  assert.throws(() => workbook([{...items[0],data:items[1].data}]),/Mismatched/);
  assert.throws(() => workbook([]),/at least one/);
  console.log('History workbook and CSV checks passed.');
}
test(process.argv[2]).catch(e => { console.error(e); process.exitCode=1; });
