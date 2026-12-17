// Offline, Node 24 after npm ci --prefix tests. From the repo root run
// node research/c07/g10/spot.cjs /path/to/flows.json
// Use flows.json from public flows-data at 37558dd7f471d0a14d110c57810a7044052e6bc5.
// No private payloads. The public flow series exercises join, sign and unit
// arithmetic only. It is neither the book nor historical question / voice data.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { createHash } = require('node:crypto');
const { JSDOM } = require('../../../tests/node_modules/jsdom');
const read = path => fs.readFileSync(path, 'utf8');
const seed = '20261217';
const at = seed.replace(/(....)(..)(..)/, '$1-$2-$3');
const bytes = fs.readFileSync(process.argv[2] || process.env.C07_CACHE + '/flows/flows.json');
assert.equal(createHash('sha256').update(bytes).digest('hex'),
  '4c2f7cfa71e9202cc8474e3864005302841f235f95b48fc7a9deaef835d0cfc9');
const flows = JSON.parse(bytes);
const { window: w } = new JSDOM(read('site/index.html'), { runScripts: 'outside-only', url: 'https://offline.invalid/' });
w.Date.now = () => Date.parse(at);
w.matchMedia = () => ({});
w.setInterval = () => {};
w.HTMLCanvasElement.prototype.getContext = () => ({});
w.DASH_CONFIG = {};
let sent;
w.supabase = { createClient: () => ({ auth: { onAuthStateChange() {} }, rpc: async name => {
  assert.equal(name, 'dash_digest');
  return { data: sent };
} }) };
w.eval(read('site/app.js').replace(/\n  boot\(\);\s*\n\}\)\(\);\s*$/,
  '\n  window.api = { state, editions, receipts, editionStatus, questionPairs, marketGroups, voicePairs, openCoverage, ruleTest, ruleWindow, landingSample, forecastBlock };\n})();'));
const app = w.api;

async function main() {
  // The recorded backstop check is an actual absence at a named time. Only
  // send times are public. An accepted parse time must remain unavailable.
  const status = read('STATUS.md');
  const [, monthDay, send, miss] = status.match(/(\d+ Dec) \(first morning under R83\/R84\): Fable sent (\d\d:\d\d) SGT[^\n]*\n[^\n]*Opus sent nothing by (\d\d:\d\d)/);
  const date = d => new Date(d + ' ' + at.slice(0, 4) + ' UTC').toISOString().slice(0, 10);
  const d = date(monthDay), checked = Date.parse(d + 'T' + miss + '+08:00');
  sent = { d, model: 'fable', sent_at: d + 'T' + send + '+08:00' };
  const publicClock = app.receipts('digest', d, [sent]);
  const arrival = app.editionStatus('digest', 'fable', [d], new Map([[d, publicClock]]), checked);
  assert.ok(arrival.includes('sent ' + d + ' ' + send + ' SGT'));
  assert.match(arrival, /Last accepted \(parse\) unknown/);
  assert.match(app.editionStatus('digest', 'opus', [], new Map(), checked), /delayed/);
  assert.ok(!Object.hasOwn(app.editions.podcast, 'chatgpt') && !Object.hasOwn(app.editions.youtube, 'fable'));
  console.log('G10-13 PASS · STATUS.md item 72 ·', d, 'SGT · Fable sent', send, '· Opus outstanding at', miss);

  const daily = flows.daily.filter(x => x.date <= flows.as_of);
  assert.ok(daily.every((row, i) => row.date <= at && (!i || row.date > daily[i - 1].date)));
  // Last observed total-flow z sign vs subsequent z change from next observation.
  // Passive direction uses exactly the preceding 20 observations. Grade the two
  // horizons independently. No annualization, prices, performance estimates or fit.
  const z = i => daily[i].series.total?.z;
  const sample = [];
  for (let i = daily.length - 44; i >= 21; i -= 60) {
    if (![i - 21, i - 1, i + 1, i + 11, i + 43].every(j => Number.isFinite(z(j)))) continue;
    const dir = Math.sign(z(i - 1)), passive = Math.sign(z(i - 1) - z(i - 21));
    const change = h => z(i + 1 + h) - z(i + 1);
    if (!dir || !passive || !change(10) || !change(42)) continue;
    sample.push({ dir, passive, change, d: daily[i].date, ref: daily[i + 1].date, close: daily[i + 11].date });
  }
  assert.ok(sample.length > 10);
  const qs = sample.map(v => ({ opened: v.d, first_arrow: v.d, resolves: v.close, closed: v.close, status: 'resolved',
    outcome: v.change(10) > 0 ? 'YES' : 'NO', verdict_early: v.dir === Math.sign(v.change(10)) ? 'HIT' : 'MISS' }));
  const pairs = app.questionPairs(qs, 'verdict_early', at);
  assert.equal(pairs.no, sample.filter(v => v.change(10) < 0).length);
  assert.equal(pairs.hits, sample.filter(v => v.dir * v.change(10) > 0).length);
  assert.equal(pairs.scored, sample.length);
  console.log('G10-14 PASS · public total-flow signs on matched dates ·', pairs.dates, '· n', pairs.scored);

  // Two independent regional weekly z series in normalized units. Check both
  // addition and subtraction on these actual observations, never real positions.
  const [prior, a, b] = flows.weekly.slice(-3);
  const regions = ['Japan', 'Europe'];
  const cards = regions.map(key => ({ pid: key, proxy: key, tclass: 'macro', status: 'open', filled: prior.date,
    marks: [a, b].map(obs => ({ d: obs.date, r: obs.series[key].z })) }));
  const split = app.openCoverage(cards, {});
  const total = obs => regions.reduce((sum, key) => sum + obs.series[key].z, 0);
  const signed = x => (x >= 0 ? '+' : '') + x.toFixed(2);
  assert.ok(split.includes('Weekly</b> · 2 · ' + signed(total(b)) + 'R · oldest ' + b.date));
  assert.ok(split.includes('2 matched · Δ ' + signed(total(b) - total(a)) + 'R'));
  console.log('G10-15 PASS · two normalized regional weekly series ·', a.date, '→', b.date);

  // Verify the public independent-market dictionary against its original text.
  const terms = read('supabase/migrations/007_scores_v2.sql').split('insert into dash.series_meta')[1].split('on conflict')[0];
  const groups = [...terms.matchAll(/\('([^']+)', '([^']+)', -?1,/g)];
  assert.equal(groups.length, app.marketGroups.size);
  for (const [, id, group] of groups) assert.equal(app.marketGroups.get(id), group, id);
  const calls = sample.map(v => ({ tier: 'market', counted10: true, counted42: true, series: 'total', retro: false,
    d: v.d, ref_d: v.ref, dir: v.dir, contrarian: v.dir !== v.passive, z10: v.dir * v.change(10), z42: v.dir * v.change(42) }));
  const hits = (key, h) => sample.filter(v => v[key] === Math.sign(v.change(h))).length;
  const count = sample.length;
  const leader = { n10: count, clusters10: count, trend_n10: count, hit10: hits('dir', 10), trend_hit10: hits('passive', 10),
    n42: count, clusters42: count, hit42: hits('dir', 42) };
  for (const h of [10, 42]) {
    const x = app.voicePairs(calls, leader, 'all', flows.as_of, h);
    assert.deepEqual([x.matched, x.clusters, x.hits, x.trend], [count, count, hits('dir', h), hits('passive', h)]);
  }
  console.log('G10-16 PASS · prior 20 vs 10 and 42 observations through', flows.as_of, '· n', count, '· grouped series', groups.length);

  // Read public rule JSON as text, never execute its enclosing script.
  const json = read('supabase/rules/R83_completeness_first.sql').match(/\$j\$\s*(\{.*?\})\s*\$j\$/s)[1];
  const [, start, clock] = status.match(/In force (\d+ Dec) (\d\d:\d\d) SGT on the owner[^\n]*R83 COMPLETENESS FIRST/);
  const r = { ...JSON.parse(json), rid: 'R83', status: 'in_force', decided_at: date(start) + 'T' + clock + '+08:00' };
  const check = app.ruleTest(r), window = app.ruleWindow(r, check, at);
  assert.equal(check.timing, true);
  assert.equal(window.after[0], d);
  app.state.index = { digests: [sent] };
  const result = await app.landingSample(r.scope, window.after, () => true, check);
  assert.equal(result.n, 1);
  assert.equal(result.incomplete, true);
  assert.match(result.text, /0\/1 late/);
  console.log('G10-17 PASS · public R83 activated', window.day, '·', result.text, '· too early');

  // Recorded first R10 date, clock and row count. Reconstruct the format with
  // blank forecasts, never imply that these fixtures are the archived report.
  const { TM1_ASSETS } = require('../../../supabase/functions/_shared/trend.ts');
  const { computeForecasts } = require('../../../supabase/functions/_shared/forecast.ts');
  const [, launch, utc, verified, countText] = read('docs/history.md').match(
    /CARVER block Tue (\d+ Oct) (\d\d:\d\d) UTC[^]*?Checked \1 (\d\d:\d\d)Z:[^]*?block \((\d+) FORECAST lines/);
  const then = date(launch), run_utc = then + 'T' + utc + ':00Z', n_assets = Number(countText);
  assert.equal(TM1_ASSETS.length, n_assets);
  const header = ['BEGIN_TREND_MONITOR|v2','META|'+then+'|'+run_utc+'|TM1|'+n_assets+'|'+n_assets+'|0|0|0|NA|server',
    ...TM1_ASSETS.map(a=>'STATE|'+then+'|'+a.asset_id+'|data'),'END_TREND_MONITOR'].join('\n');
  const text = computeForecasts(TM1_ASSETS, [], [], {}, then).text;
  const run = {run_utc, status:'OK', run_date:then, n_assets, computed_at:then+'T'+verified+':00Z',
    data_path:'server', report:header+'\n'+text};
  assert.equal(app.forecastBlock({run},then),true);
  assert.equal(app.forecastBlock({run:{...run,report:header}},then),false);
  assert.equal(app.forecastBlock({run:{...run,computed_at:sent.sent_at}},then),null);
  console.log('G10-17 PASS · R10 format replay ·',then,utc,'UTC ·',n_assets,'rows, later replay excluded');
}
main().finally(() => w.close());
