// From a clean C53 tests checkout run node /path/to/risk_coverage.mjs <scratch> <deps>.
// Node 24. Put istanbul-lib-instrument@6.0.3 and istanbul-lib-coverage@3.2.2 by
// this script and run npm ci --ignore-scripts in copies of site/ and tests/
// under <deps>. No SQL. Only fresh scratch files are instrumented.
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { dirname, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createInstrumenter } from 'istanbul-lib-instrument';
import lib from 'istanbul-lib-coverage';
const { createCoverageMap, createCoverageSummary } = lib;

const [, , tmp, deps] = process.argv;
const work = fs.mkdtempSync(resolve(tmp, 'c53-coverage-'));
console.log('Scratch', work);
const git = (...args) => execFileSync('git', args, {encoding:'utf8'}).trim();
const fn = 'supabase/functions/';
const shared = names => names.split(' ').map(x => fn + '_shared/' + x + '.ts');
const edge = name => fn + 'dash-' + name + '/index.ts';
const site = names => names.split(' ').map(x => 'site/' + x + '.mjs');
const groups = {
  ingest: [edge('ingest'), ...shared('parse feeds questions gemini')],
  mark: [edge('mark'), ...shared('mark_session proxy_session marks yahoo convexity twin sleeve yearend')],
  history: site('api/history/ingest api/history/read lib/history-store lib/history-accuracy'),
  trend: [edge('trend'), ...shared('trend forecast monitor_lag')],
  charts: site('api/technicals/candles api/technicals/chart-ingest lib/chart-read lib/chart-store'),
};
const old = [
  ...git('ls-files', fn + '_shared/*.test.ts').split('\n'),
  ...['a57_trend_noon.test.mts', 'a59_order_timing.mjs', 'a59_mark_outages.mjs', 'a59_trend_health.mjs',
    'a68_private.test.cjs', 'technicals/chart_ingest_identity.mjs', 'technicals/chart_private_read.mjs',
    'history_accuracy_private.mjs', 'history_private.mjs', 'history_quarantine.mjs', 'history_release_clock.mjs',
    'history_retire.mjs'].map(x => 'tests/' + x),
];
const fresh = 'tests/c53_ingest.test.mjs';
const extra = 'research/c06/feeds.test.cjs';
const filter = '^(a partial card|an explicit missed|a two-leg|HTML entity variants|the subject edition|' +
  'a rationale ending|terminal status words|the whole instrument header|a missing or impossible subject)';
const selected = new Set(Object.values(groups).flat());
const map = createCoverageMap({});
const seen = new Set();
git('diff', '--exit-code', '42c1062', '--', ...selected, ...old, extra);
for (const p of new Set([...git('ls-files', fn, 'site/lib', 'site/api', 'site/*.js').split('\n'), ...old, fresh, extra,
    'site/package.json', 'tests/package.json', 'history/benchmarks.csv'])) {
  const scratch = resolve(work,p);
  fs.mkdirSync(dirname(scratch), {recursive:true});
  if (!selected.has(p)) { fs.copyFileSync(p,scratch); continue; }
  const raw = fs.readFileSync(p,'utf8');
  const i = createInstrumenter({esModules:true,compact:false});
  const text = p.endsWith('.ts') ? stripTypeScriptTypes(raw) : raw;
  let src = i.instrumentSync(text,p);
  map.addFileCoverage(i.lastFileCoverage()); // untouched code still counts
  // Keep the one-line initializer matched by the existing offline A59 stubs.
  if (p === edge('mark') || p === edge('trend')) {
    src = src.replace(/^const sql = \((cov_\w+\(\)\.s\[\d+\]\+\+), (postgres\([^;]+\))\);/m,
      (_,hit,call) => hit+';\nconst sql = '+call.replace(/\s+/g,' ')+';');
    assert.match(src,/^const sql = postgres.*;$/m);
  }
  fs.writeFileSync(scratch,src);
}
for (const root of ['site','tests']) fs.symlinkSync(resolve(deps,root,'node_modules'),resolve(work,root,'node_modules'),'dir');
const write = resolve(work,'capture.mjs');
fs.writeFileSync(write,`import {writeFileSync} from 'node:fs';
  process.on('exit',()=>{if(globalThis.__coverage__)writeFileSync(process.pid+'.json',JSON.stringify(globalThis.__coverage__))});`);
for (const [stage, files] of [
    ['baseline', ['--test-skip-pattern=a backfilled edition sees', ...old]],
    ['research', ['--test-name-pattern=' + filter, extra]],
    ['combined', [fresh]]]) {
  const run = spawnSync(process.execPath, ['--import',pathToFileURL(write).href,'--test','--test-concurrency=1',
    ...files], {cwd:work,encoding:'utf8',maxBuffer:8e6});
  fs.writeFileSync(resolve(work,stage + '.log'),run.stdout + run.stderr);
  if (run.status !== 0) throw new Error('Test failure in '+work);
  console.log(stage,run.stdout.match(/^ℹ .*/gm)?.join(', '));
  for (const f of fs.readdirSync(work).filter(x => /^\d+\.json$/.test(x) && !seen.has(x))) {
    map.merge(JSON.parse(fs.readFileSync(resolve(work,f))));
    seen.add(f);
  }
  for (const [name,paths] of Object.entries({...groups, handler:[edge('ingest')]})) {
    const total = createCoverageSummary();
    for (const p of paths) total.merge(map.fileCoverageFor(p).toSummary());
    const churn = (...args) => git('rev-list','--no-merges','--count',...args,'42c1062','--',...paths);
    console.log(name, churn(),churn('--since=2026-12-01T00:00:00+08:00'),
      ...[total.lines,total.branches].map(c => c.covered+'/'+c.total+' ('+c.pct+'%)'));
  }
}
