// Diagnose a History index the ingest refused (HTTP 400). Prints only series ids,
// fixed check names and code line numbers, never values. Runs without npm install:
// the Blob client import is replaced by a stub in a temporary copy of the validator.
import {readFileSync, writeFileSync, mkdtempSync, copyFileSync} from 'node:fs';
import {gunzipSync, gzipSync} from 'node:zlib';
import {join, dirname} from 'node:path';
import {tmpdir} from 'node:os';
import {fileURLToPath, pathToFileURL} from 'node:url';

const lib = join(dirname(fileURLToPath(import.meta.url)), '..', 'site', 'lib');
const dir = mkdtempSync(join(tmpdir(), 'hidx-'));
copyFileSync(join(lib, 'history-accuracy.mjs'), join(dir, 'history-accuracy.mjs'));
const store = readFileSync(join(lib, 'history-store.mjs'), 'utf8')
  .replace("import {get, put, list, del} from '@vercel/blob';", 'const get = 0, put = 0, list = 0, del = 0;');
writeFileSync(join(dir, 'history-store.mjs'), store);
const {validateIndex} = await import(pathToFileURL(join(dir, 'history-store.mjs')));
const {validAccuracy, validReport} = await import(pathToFileURL(join(dir, 'history-accuracy.mjs')));

const raw = readFileSync(process.argv[2]);
const doc = JSON.parse(gunzipSync(raw, {maxOutputLength: 64_000_000}));
const pack = d => gzipSync(JSON.stringify(d));
const where = e => (e?.stack || '').split('\n').filter(l => /history-(store|accuracy)\.mjs:\d+/.test(l))
  .map(l => l.match(/(history-(?:store|accuracy)\.mjs:\d+)/)[1]).slice(0, 4).join(' ');
const out = [];
try { validateIndex(raw); out.push('index=ok'); } catch (e) { out.push('index=' + (e?.constructor?.name || 'Error') + ' at ' + where(e)); }
const down = doc.series.filter(x => ['blocked','failed','unavailable'].includes(x.status));
out.push('failed_count=' + doc.failed_count + ' status_down=' + down.length + ' ' + down.slice(0, 12).map(x => x.id + ':' + x.status).join(' '));
out.push('stale_count=' + doc.stale_count + ' stale_items=' + doc.series.filter(x => x.stale > 0).length);
out.push('total_bytes_ok=' + (doc.series.reduce((a, x) => a + x.bytes, 0) === doc.total_bytes));
out.push('json_bytes=' + Buffer.byteLength(JSON.stringify(doc)));
const bare = s => { const {accuracy, ...rest} = s; return rest; };
const header = {...doc}; delete header.accuracy_report;
const clock = [], acc = [];
for (const s of doc.series) {
  const one = bare(s);
  try { validateIndex(pack({...header, series: [one], total_bytes: one.bytes,
    stale_count: +(one.stale > 0), failed_count: +['blocked','failed','unavailable'].includes(one.status)})); }
  catch (e) { clock.push(s.id + '@' + where(e)); }
  if (Object.hasOwn(s, 'accuracy') && !validAccuracy(s.accuracy)) acc.push(s.id);
}
out.push('clock_bad=' + clock.length + ' ' + clock.slice(0, 15).join(' '));
out.push('accuracy_bad=' + acc.length + ' ' + acc.slice(0, 15).join(' '));
if (doc.accuracy_report) out.push('report=' + (validReport(doc.accuracy_report, new Set(doc.series.map(s => s.id))) ? 'ok' : 'bad'));
console.log(out.join(' | ').replace(/[^A-Za-z0-9_:=.@| -]/g, ''));
