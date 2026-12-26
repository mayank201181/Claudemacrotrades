// Node 24. Supply a local checkout as argv[2] after npm ci --prefix tests.
// The actual page boots in jsdom with a fake client. No scripts, images or styles are fetched.
// Output contains only synthetic dates, counts and pass/fail observations.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { createRequire } = require('node:module');
const root = path.resolve(process.argv[2] || '.');
const rootFile = s => path.join(root, s);
const read = s => fs.readFileSync(rootFile(s), 'utf8');
const { JSDOM } = createRequire(rootFile('tests/package.json'))('jsdom');
const shared = name => rootFile('supabase/functions/_shared/' + name);
const { parseDigest, parseTradeBook } = require(shared('parse.ts'));
const { parseFeed } = require(shared('feeds.ts'));
const { parseGeminiTrades } = require(shared('gemini.ts'));
const { dateNear, extractQuestions } = require(shared('questions.ts'));
const seed = '20261216', hour = 3600000;
const start = Date.UTC(+seed.slice(0, 4), +seed.slice(4, 6) - 1, +seed.slice(-2));
const day = offset => new Date(start + offset * 24 * hour).toISOString().slice(0, 10);
const stamp = new Date(start - hour).toISOString(); // SGT day after UTC date
const local = new Date(stamp).toLocaleDateString('en-GB', { timeZone: 'Asia/Singapore', dateStyle: 'medium' });
const message = (subject, htmlBody) => ({ subject, htmlBody, date: stamp, id: 'synthetic' });
const report = { seed, localDay: day(0), utcDay: stamp.slice(0, 10) };

// Independent expectations from checked-in synthetic examples, without copying the input strings.
const fixture = name => fs.readFileSync(shared(name + '.test.ts'), 'utf8');
const subjects = [...fixture('feeds').matchAll(/feedSource\('([^']+)'\), '([^']+)'/g)];
const samples = new Map();
let matched = 0;
for (const [, subject, expected] of subjects) {
  const row = parseFeed(message(subject, '<h2>Markets</h2><p>sample</p>'));
  if (row?.source === expected) matched++;
  if (row) samples.set(row.family, row);
}
assert.ok(subjects.length >= 4);
assert.equal(matched, subjects.length);
const carbon = fixture('gemini').match(/const html = `(<div>Banner:[\s\S]+?)`;/)[1];
const examples = parseGeminiTrades(carbon);
const shifted = examples.filter(x => x.meta.spot_ref != null && x.meta.spot_ref !== x.meta.gemini_entry);
assert.ok(shifted.length);
const shiftOK = shifted.every(x => ['entry', 'stop', 'target'].every(k =>
  Math.abs((x[k] - x.meta['gemini_' + k]) - (x.meta.spot_ref - x.meta.gemini_entry)) < 1e-8));
const exampleBook = parseTradeBook(fixture('parse').match(/const BOOK = `([\s\S]+?)`;/)[1]);
report.samples = { subjects: matched, families: samples.size, shifted: shifted.length,
  shiftOK, bookCards: exampleBook.trades.length, bookMarks: exampleBook.marks.length };
assert.equal(shiftOK, true);

const n = Number(seed.slice(-2)) + 1;
const levels = ' Entry ' + n + ' | Stop ' + (n - 1) + ' | Target ' + (n + 2);
const prior = 'P91 Long XXX/YYY (0.5R) watch only. ';
const headers = ['S92 — LONG AAA/BBB', 'P101 Long AAA/BBB', 'S92 | Long AAA/BBB', 'P92 Long ?'];
const pairs = headers.map(title => parseGeminiTrades(prior + title + ' (0.5R)' + levels, day(0)));
for (const title of ['S92 UNKNOWN', '<b>S92</b><b>UNKNOWN</b>', '• S92 AAA/BBB']) {
  pairs.push(parseGeminiTrades('<p>' + prior + '</p><p>' + title + levels + '</p>', day(0)));
}
const skipped = ['MISSED at first-hour fill', 'VOID', 'PENDING FIRST-HOUR FILL · MISSED at first-hour fill',
  'MISSED: first-hour fill', 'MISSED - first-hour fill'];
const terminal = skipped.map(status => parseGeminiTrades('P91 Long AAA/BBB' + levels + ' | ' + status, day(0))[0]);
const controls = [['WHY: hedge for S92 · PENDING', 'pending'], ['WHY: hedge for S92 · CLOSED', 'closed-view'],
  ['WHY: previous attempt MISSED · KILL: break · OPEN', 'open'], ['OPEN · add-on MISSED', 'open'],
  ['PENDING FIRST-HOUR FILL · VOID IF late', 'pending']];
const structures = ['AAA/BBB put spread', 'AAA/BBB vs CCC/DDD (DDD=X)', 'Fund (ABC) / SHORT Fund (DEF)',
  'AAA/BBB 1M ' + n + '.00 Call', 'AAA/BBB One-Touch', 'AAA/BBB 1M Risk Reversal', 'AAA/BBB Variance',
  'AAA/BBB Implied Volatility', 'AAA/BBB | Put Spread', 'AAA/BBB (AAABBB=X) · SHORT CCC/DDD',
  'Fund (ABC) / Fund (DEF)', 'Fund (ABC) / Fund (DEF) Ratio', 'Fund (ABC) hedged with SHORT Fund (DEF)'];
const unsupported = structures.map(x => parseGeminiTrades('P91 Long ' + x + levels, day(0))[0]);
report.cards = { adjacentCases: pairs.length, borrowed: pairs.filter(p => p.some(t => t.pid === 'P91')).length,
  validNext: pairs.filter(p => p.some(t => t.proxy === 'AAABBB=X')).length,
  skippedCases: skipped.length, falseFills: terminal.filter(t => t.status === 'open' || t.filled != null).length,
  controls: controls.length, statusPreserved: controls.filter(([text, state]) =>
    parseGeminiTrades('P91 Long AAA/BBB' + levels + ' | ' + text, day(0))[0]?.status === state).length,
  structureCases: structures.length, singleLeg: unsupported.filter(t => t.proxy != null).length };
const entry = '<span style="background-color:#fff0a0">[1] Q99 NET ↑ Sample? · resolves ' + day(24)
  + ' · Implied: unknown · ↑↑ item (policy · official) · ↓ item (data · print)</span>';
const variants = [entry, entry.replaceAll('↑', '&#8593;').replaceAll('↓', '&#x2193;'),
  entry.replaceAll(' · ', '&nbsp;&middot;&nbsp;').replaceAll('↑', '&uarr;').replaceAll('↓', '&darr;')];
const decoded = variants.map(v => extractQuestions(v, day(0)).moves[0]);
report.questions = { variants: variants.length, parsed: decoded.filter(Boolean).length,
  intact: decoded.filter(q => q?.evidence.length === 2 && q.evidence[0].val === 2 &&
    q.evidence[1].val === -1 && q.implied === 'unknown').length,
  deadlines: decoded.filter(q => q?.resolves === day(24)).length,
  rolloverControl: dateNear(new Date(day(24)).toLocaleDateString('en-GB',
    { day: 'numeric', month: 'short', timeZone: 'UTC' }), day(0)) === day(24) };
const feed = parseFeed(message('GROK FULL CONSOLIDATED — ' + local + ' | prior ' + day(-1), ''));
const digest = parseDigest(message('MACRO TAKEAWAYS [Fable] ' + day(0) + ' | prior ' +
  new Date(day(-1)).toLocaleDateString('en-GB', { dateStyle: 'medium', timeZone: 'UTC' }), ''));
const badDate = day(0).slice(0,-2) + '00';
report.editions = { writtenFirst: feed.d, isoFirst: digest.d,
  impossibleAccepted: !!parseFeed(message('GROK FULL CONSOLIDATED — ' + badDate, '')),
  undatedAccepted: !!parseFeed(message('GROK FULL CONSOLIDATED', '')) };

const { window: w } = new JSDOM(read('site/index.html'), { url: 'https://example.invalid/',
  pretendToBeVisual: true, runScripts: 'outside-only' });
const $ = sel => w.document.querySelector(sel);
const flush = () => new Promise(resolve => setImmediate(resolve));
const click = async sel => { $(sel).click(); await flush(); };
const tab = name => click('#mainTabs [data-tab="' + name + '"]');
let now = start, tick;
w.Date.now = () => now;
w.setInterval = callback => { tick = callback; };
w.matchMedia = () => ({});
w.HTMLCanvasElement.prototype.getContext = () => ({});
w.DASH_CONFIG = {};
const source = {}, counts = {};
const rpc = async (name, args) => {
  counts[name] = (counts[name] || 0) + 1;
  assert.ok(source[name], name);
  return { data: await source[name](args) };
};
w.supabase = { createClient: () => ({ auth: {
  onAuthStateChange() {}, getSession: async () => ({ data: { session: {} } }),
}, rpc }) };
const refresh = async () => { now += 11 * 60000; await tick(); await flush(); };
const intraday = [];
const top = x => parseFeed(message('MACRO TOP LIST [PRE-' + x + '] ' + local,
  '<h2>Edition</h2><p>' + x + '</p>'));
source.dash_index = () => ({ digests: ['fable', 'opus'].map(model => ({ model, d: day(0) })) });
source.dash_digest = () => parseDigest(message('MACRO TAKEAWAYS [Fable] ' + local,
  '<h2>THEMES</h2><p>The unnumbered fallback should remain visible as a complete section.</p>'));
source.dash_feed_index = ({ p_family }) => [{ d: samples.get(p_family)?.d || day(0) }];
source.dash_feed = ({ p_family }) => p_family === 'intraday' ? intraday : [samples.get(p_family)];
const band = Number(read('docs/weekly_review.md').match(/win is a card closed at \+([\d.]+)R/)[1]);
const results = [-band, -band / 2, 0, band / 2, band];
source.dash_trades = () => ({ trades: [
  ...results.map(result_r => ({ status: 'closed-view', result_r })),
  ...['missed', 'void', 'vetoed'].map(status => ({ status })),
].map((v, i) => ({ ...v, pid: 'X' + i, tclass: 'tactical', model: 'fable' })) });
source.dash_questions = () => ({ questions: ['HIT', 'MISS', 'FLAT'].map((verdict, n) =>
  ({ qid: 'X' + n, model: 'fable', verdict, verdict_lead2: n < 2 ? verdict : null,
    status: 'resolved', outcome: n === 1 ? 'YES' : 'NO' })) });
const grades = [1, 1, 0, 1], independent = grades.length - 1;
source.dash_voices = ({ p_scope }) => ({ scope: p_scope, coverage: { last_bar: day(-1) },
  leaders: [{ voice: 'X', name: 'Example', calls: grades.length, n10: grades.length,
    hit10: grades.filter(Boolean).length, clusters10: independent,
    trend_n10: grades.length - 2, trend_hit10: 1 }] });
source.dash_review = () => ({ rules: [{ rid: 'X', status: 'proposed', apply_after: stamp }] });

async function exercise() {
  w.eval(read('site/app.js'));
  await flush();
  const seen = new Set(['themes']);
  report.themes = { kept: source.dash_digest().sections.filter(x => x.key === 'themes_intro').length,
    visible: $('#themesBody').textContent.includes('unnumbered fallback') };
  intraday.push(top('LONDON'));
  await click('[data-model=intraday]');
  intraday.push(top('NEW YORK'));
  await refresh();
  report.themes.followed = $('#feedBody').textContent.includes('NEW YORK');
  await click('[data-src=prelondon]');
  await refresh();
  report.themes.pinned = $('#feedBody').textContent.includes('LONDON');
  await tab('trades');
  seen.add('trades');
  const chip = key => Number($('[data-f="' + key + '"] span')?.textContent || 0);
  const tile = $('#analytics .stat .s').textContent;
  const note = $('#tradesBody').textContent;
  report.trades = { expected: [results.filter(x => x >= band).length, results.filter(x => x <= -band).length,
    results.filter(x => Math.abs(x) < band).length, 1], shown: ['won', 'lost', 'flat'].map(chip)
    .concat(Number(tile.match(/(\d+) missed/)[1])), dailyExitClaim: note.includes('official exits use daily closes') };
  const weekly = [];
  for (const d of [day(-10), undefined, day(1), day(-1)+'oops', day(-13)]) {
    source.dash_trades = () => ({ trades: [{ pid: 'X', model: 'fable', status: 'open', tclass: 'macro',
      filled: day(-12), marks: [{ d, r: 1 / 4 }] }] });
    await tab('trades');
    weekly.push($('#tradesBody tr.click').textContent);
  }
  const hourly = [];
  const asOf = h => new Date(now + h * hour).toISOString();
  for (const [tclass, live] of [['tactical',{as_of:asOf(1)}], ['macro',{as_of:day(0)}],
    ['convexity',{as_of:asOf(0), touched_at:asOf(1)}], ['convexity',{as_of:asOf(1),settled_px:n}],
    ['tactical',{as_of:asOf(-6)}], ['convexity',{as_of:asOf(-6),touched_at:asOf(-6)}]]) {
    source.dash_trades = () => ({trades: [{pid:'X', model:'fable', status:'open', tclass, live:{r:1/4,...live}}]});
    await tab('trades');
    hourly.push($('#analytics').textContent.includes((1 / 4).toFixed(2)+'R'));
  }
  report.weekly = { visibleDate: weekly[0].includes(day(-10)),
    invalidRetained: weekly.slice(1).filter(txt => txt.includes((1 / 4).toFixed(2) + 'R')).length,
    invalidHourlyRetained: hourly.slice(0,4).filter(Boolean).length, staleHourlyRetained: hourly[4], frozenTouchRetained: hourly[5] };
  const familyTabs = ['youtube', 'podcast', 'grok', 'substack'];
  const drawn = [];
  const context = { deliveryState: 0 };
  for (const name of familyTabs) {
    await tab(name);
    seen.add(name);
    if ($('#feedBody').textContent.includes('sample') && $('#feedDate').value === samples.get(name).d) drawn.push(name);
    context.deliveryState += Number(/awaited|due|accepted|delayed|overdue/i.test($('#feedMeta').textContent));
  }
  report.feeds = { drawn };
  source.dash_feed = () => [];
  await refresh();
  report.feeds.undefinedSource = $('#feedMeta').textContent.includes('undefined');
  source.dash_feed = () => [parseFeed(message('Email Digest ' + day(0), '<h2>Noise</h2><p>excluded</p>'))];
  await refresh();
  report.feeds.filteredBlank = $('#feedBody').textContent.trim() === '';
  assert.ok(!$('#feedBody').textContent.includes('excluded'));
  source.dash_feed = ({ p_family }) => [samples.get(p_family)];
  source.dash_feed_index = () => [{ d: day(0) }, { d: day(-1) }];
  await tab('youtube');
  const prev = $('#feedPrev').onclick;
  const delayed = Promise.withResolvers();
  source.dash_feed_index = () => delayed.promise;
  await tab('podcast');
  prev();
  delayed.resolve([{ d: day(0) }]);
  await flush();
  report.feeds.stranded = $('#feedBody').textContent.includes('Loading');
  report.scoreReads = {};
  for (const name of ['questions', 'voices', 'review']) {
    await tab(name);
    seen.add(name);
    if (name === 'questions') {
      const rates = $('#scoresBody .stat:nth-child(2)').textContent;
      const items = source.dash_questions().questions;
      const early = items.filter(q => q.verdict_lead2);
      context.early = { graded: early.length, alwaysNo: early.filter(q => q.outcome === 'NO').length,
        showsComparator: /always.NO|baseline/i.test($('#scoresBody .stat:nth-child(3)').textContent) };
      report.questions.baseline = [x => x.verdict === 'HIT', x => x.outcome === 'NO']
        .every(fn => rates.includes(Math.round(items.filter(fn).length / items.length * 100) + '%'));
    }
    if (name === 'voices') {
      const expected = Math.round(100 * (grades.filter(Boolean).length / grades.length * independent + 5) / (independent + 10));
      report.voiceShrink = $('#scoresBody tr.click td:nth-child(5)').textContent === expected + '%';
      const v = source.dash_voices({}).leaders[0];
      context.voices = { graded: v.n10, trendN: v.trend_n10,
        trendRateOnly: $('#scoresBody tr.click td:nth-child(7)').textContent === Math.round(100 * v.trend_hit10 / v.trend_n10) + '%' };
    }
    if (name === 'review') {
      const sgt = new Date(stamp).toLocaleString('en-GB', { weekday: 'short', day: 'numeric',
        month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Singapore' });
      report.reviewSGT = $('#scoresBody').textContent.includes(sgt + ' SGT');
      context.review = { revertText: /revert if/i.test($('#scoresBody').textContent),
        impactComparison: /before and after|paired outcomes|matched sample/i.test($('#scoresBody').textContent) };
    }
    await refresh();
    report.scoreReads[name] = counts['dash_' + name];
  }
  report.tabCount = seen.size;
  report.context = context;
  w.close();
  process.stdout.write('{\n' + Object.entries(report).map(([k, v]) =>
    '  ' + JSON.stringify(k) + ': ' + JSON.stringify(v)).join(',\n') + '\n}\n');
}
exercise().catch(err => { w.close(); throw err; });
