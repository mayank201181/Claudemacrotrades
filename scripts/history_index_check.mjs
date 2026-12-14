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

// Why one series' accuracy block fails, as fixed codes and dates only.
function explain(a) {
  if (!a || typeof a !== 'object') return ['not_object'];
  const why = [];
  const strip = {...a}; delete strip.verdicts;
  if (!validAccuracy({...strip, checks: {}, prior: {}})) why.push('fields');
  if (!validAccuracy({...strip, prior: {}})) why.push('checks');
  if (!validAccuracy({...strip, checks: {}})) why.push('prior');
  const v = a.verdicts;
  if (v && Array.isArray(v.groups)) {
    for (const g of v.groups) {
      if (!validAccuracy({...strip, checks: {}, prior: {}, verdicts: {since: v.since, groups: [g]}}))
        why.push('group:' + [g.check, g.verdict, g.reason].join('/'));
    }
    const seen = new Map();
    for (const g of v.groups) for (const d of g.dates || []) {
      const k = g.check + '@' + d;
      if (seen.has(k)) why.push('dup:' + k);
      seen.set(k, 1);
    }
    for (const [name, map] of [['checks', a.checks], ['prior', a.prior]])
      for (const [code, r] of Object.entries(map || {}))
        if (r?.status === 'fail' && !seen.has(code + '@' + r.date)) why.push('uncovered:' + name + ':' + code + '@' + r.date);
  } else if (v) why.push('verdicts_shape');
  return why.slice(0, 12);
}

if (process.argv[2] === '--bad-accuracy') {
  // Used by history/run.py before upload: ids whose accuracy block the ingest would refuse.
  const doc = JSON.parse(gunzipSync(readFileSync(process.argv[3]), {maxOutputLength: 64_000_000}));
  const bad = doc.series.filter(s => Object.hasOwn(s, 'accuracy') && !validAccuracy(s.accuracy))
    .map(s => ({id: s.id, why: explain(s.accuracy)}));
  console.log(JSON.stringify(bad));
  process.exit(0);
}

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
  if (Object.hasOwn(s, 'accuracy') && !validAccuracy(s.accuracy)) acc.push(s.id + '[' + explain(s.accuracy).join(',') + ']');
}
out.push('clock_bad=' + clock.length + ' ' + clock.slice(0, 15).join(' '));
out.push('accuracy_bad=' + acc.length + ' ' + acc.slice(0, 15).join(' '));
if (doc.accuracy_report) out.push('report=' + (validReport(doc.accuracy_report, new Set(doc.series.map(s => s.id))) ? 'ok' : 'bad'));
console.log(out.join(' | ').replace(/[^A-Za-z0-9_:=.@|,/\[\] -]/g, ''));
