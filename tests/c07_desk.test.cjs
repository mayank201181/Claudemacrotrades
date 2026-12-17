// C07 gated screens, offline. All clocks, service replies and identifiers are local.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync, readdirSync } = require('node:fs');
const { JSDOM } = require('jsdom');
const read = path => readFileSync(require.resolve('../' + path), 'utf8');
const seed = '20261217';
const epoch = Date.UTC(+seed.slice(0, 4), +seed.slice(4, 6) - 1, +seed.slice(6));
const instant = (day, minute = 480) => new Date(epoch + (day * 1440 + minute - 480) * 60000).toISOString();
const day = offset => instant(offset).slice(0, 10);
const flush = () => new Promise(done => setImmediate(done));
function desk(t, tab, share = '') {
  const { window: w } = new JSDOM(read('site/index.html'), {
    url: 'https://example.invalid/?view=' + share, runScripts: 'outside-only', pretendToBeVisual: true,
  });
  t.after(() => w.close());
  const $ = s => w.document.querySelector(s);
  let now = epoch;
  w.Date.now = () => now;
  w.setInterval = () => {};
  w.matchMedia = () => ({});
  w.HTMLCanvasElement.prototype.getContext = () => ({});
  w.DASH_CONFIG = {};
  const src = { dash_index: () => ({ digests: [] }) };
  const rpc = async (name, args) => ({ data: await src[name](args) });
  w.supabase = { createClient: () => ({ auth: { onAuthStateChange() {} }, rpc }) };
  w.eval(read('site/ytd.js'));
  w.eval(read('site/app.js').replace(/\n  boot\(\);\s*\n\}\)\(\);\s*$/,
    '\n  window.api = {state, render, refreshIndex, syncChrome, questionPairs, voicePairs, ruleSample, ruleTest, ruleWindow};\n})();'));
  Object.assign(w.api.state, { tab, index: src.dash_index() });
  w.api.syncChrome();
  return { ...w.api, $, src, advance: m => { now += m * 60000; } };
}

test('G10-14 paired directions reconcile each horizon independently and isolate the selected model', async t => {
  const { render, src, $, state } = desk(t, 'questions');
  const common = { model: 'fable', status: 'resolved', outcome: 'NO', closed: day(-1), opened: day(-8),
    first_arrow: day(-7), resolves: day(-1), verdict: 'HIT', verdict_lead2: 'MISS', verdict_early: 'FLAT' };
  const questions = [{}, { outcome: 'YES', verdict: 'MISS', verdict_lead2: 'HIT', verdict_early: 'HIT' },
    { verdict: 'FLAT', verdict_lead2: null, verdict_early: null }, { status: 'open' }, { status: 'retired' },
    { status: 'awaiting' }, { model: 'opus', verdict: 'MISS' }].map((x, id) => ({ ...common, ...x, qid: 'X' + id }));
  src.dash_questions = () => ({ questions });
  await render();
  const rows = () => [...$('#scoresBody .dgrid').children].map(e => e.textContent);
  const [opening, lead, final] = rows();
  assert.match(opening, /Opening \+2d · \+100\.0 pp · sparse/);
  assert.match(opening, /5 eligible · 3 resolved · 1 scored \(33% of resolved\)/);
  assert.match(opening, /1 flat · 1 no lean · 0 withheld/);
  assert.match(lead, /Calls 1\/2 \(50%\) · always-NO 1\/2 \(50%\)/);
  assert.match(final, /Final · 0\.0 pp/);
  assert.ok(final.includes(day(-1)));
  state.model = 'opus';
  await render();
  assert.match(rows()[2], /Final · -100\.0 pp/);
  state.model = 'gemini';
  src.dash_feed_index = () => [{ d: day(0), sources: ['carbon'] }];
  src.dash_feed = () => [{ d: day(0), source: 'carbon', sections: [{ title: 'Questions', html: '' }] }];
  await render();
  assert.match($('#feedBody').textContent, /not scored here/);
});

test('G10-14 withholds wrong windows, future closes and unresolved outcomes', t => {
  const { questionPairs } = desk(t, 'questions');
  const good = { closed: day(-1), first_arrow: day(-4), opened: day(-4), resolves: day(-1),
    verdict_early: 'HIT', verdict_lead2: 'HIT', status: 'resolved', outcome: 'NO' };
  const qs = [good, { ...good, closed: day(1) }, { ...good, closed: null }, { ...good, outcome: '?' },
    { ...good, first_arrow: day(-1) }, { ...good, opened: day(-3), resolves: day(3) }];
  for (const grade of ['verdict_early', 'verdict_lead2']) {
    const pair = questionPairs(qs, grade, day(0));
    assert.equal(pair.scored, 1);
    assert.equal(pair.withheld, 5);
  }
  const final = { ...good, verdict: 'HIT', state_as_of: day(0), last_move: null };
  for (const field of ['days', 'state_days']) {
    const q = [day(-2), day(0), '?'].map(d => ({ ...final, [field]: [{ d }] }));
    const x = questionPairs(q, 'verdict', day(0));
    assert.deepEqual([x.scored, x.withheld], [1, 2]);
    assert.equal(questionPairs(q, 'verdict_early', day(0)).scored, 3);
  }
  const early = questionPairs([{ ...good, resolves: day(-2) }], 'verdict_early', day(0));
  assert.equal(early.withheld, 1);
  const lead = questionPairs([{ ...good, resolves: null, verdict_lead2: null }], 'verdict_lead2', day(0));
  assert.equal(lead.withheld, 1);
});

const call = { tier: 'market', d: day(-90), ref_d: day(-89), dir: -1, counted10: true, counted42: true,
  series: 'RT_UST2.CLOSE', z10: 1, z42: -1, contrarian: false, retro: false };
test('G10-16 matched gains keep pre-signed z, cluster curve legs and skip unavailable trends', t => {
  const { voicePairs } = desk(t, 'voices');
  const calls = [call, { ...call, series: 'RT_UST10.CLOSE', contrarian: true },
    { ...call, series: 'EUR', contrarian: null }, { ...call, series: 'JPY', retro: true },
    { ...call, series: 'GBP', counted10: false, counted42: false },
    { ...call, tier: 'forecast' }, { ...call, cond: true }, { ...call, conflicted: true }];
  const v = { n10: 3, clusters10: 2, hit10: 3, trend_n10: 2, trend_hit10: 1, n42: 3, clusters42: 2 };
  const latest = day(-1);
  for (const h of [10, 42]) {
    const x = voicePairs(calls, v, 'live', latest, h);
    assert.deepEqual([x.matched, x.hits, x.trend, x.clusters, x.count], [2, h === 10 ? 2 : 0, 1, 1, 3]);
    assert.equal(voicePairs(calls, v, 'all', latest, h), null);
    assert.equal(voicePairs(calls, v, 'live', day(1), h), null);
  }
  const flatPossible = { ...v, trend_n10: 1, trend_hit10: 0 };
  assert.equal(voicePairs(calls, flatPossible, 'live', latest, 10).matched, 1);
  calls[1].z42 = 0; // no sign identifiable in this rounded detail
  assert.equal(voicePairs(calls, flatPossible, 'live', latest, 42).matched, 0);
  calls[1].ref_d = call.d;
  assert.equal(voicePairs(calls, flatPossible, 'live', latest, 42), null);
});
test('G10-16 non-flat counts and opposite calls certify only identifiable 42-session matches', t => {
  const { voicePairs } = desk(t, 'voices');
  const rows = ['A','B','C'].map((series, i) => ({ ...call, series, z10: i ? -1 : 1, z42: i ? 1 : -1 }));
  const v = { n10: 3, clusters10: 3, trend_n10: 2, trend_hit10: 1, hit10: 1, n42: 3, clusters42: 3, hit42: 2 };
  const result = (calls, leader) => voicePairs(calls, leader, 'live', day(-1), 42);
  const x = result(rows, v);
  assert.deepEqual([x.matched, x.hits, x.trend], [1, 0, 0]);
  assert.equal(result([{ ...rows[0], z10: 0 }, { ...rows[1], z10: 0 }, rows[2]], v).matched, 0);
  assert.equal(result(rows, { ...v, trend_hit10: 2 }), null);
  const dual = [{ ...call, counted10: false }, { ...call, counted42: false, dir: 1, z10: -1, contrarian: true }];
  const one = { n10: 1, clusters10: 1, trend_n10: 1, trend_hit10: 1, hit10: 0, n42: 1, clusters42: 1, hit42: 0 };
  assert.equal(result(dual, one).matched, 1);
  assert.equal(result([{ ...dual[0], series: 'foreign' }, dual[1]], one).matched, 0);
  assert.equal(result([dual[0], { ...dual[1], ref_d: call.d }], one), null);
  for (const hit42 of [0, 1]) {
    const y = result([{ ...call, z42: 0 }], { ...one, hit42, hit10: 1 });
    assert.deepEqual([y.matched, y.hits, y.trend], [1, hit42, hit42]);
  }
});
test('G10-16 thin evidence stays alphabetical and the drawer checks the selected scope', async t => {
  const { render, src, $ } = desk(t, 'voices');
  const calls = Array.from({ length: 3 }, (_, i) => ({ ...call, d: day(-90+i*7), ref_d: day(-89+i*7), contrarian: true }));
  const v = { voice: 'b', name: 'B', n10: 3, clusters10: 3, hit10: 3, trend_n10: 3, trend_hit10: 0,
    n42: 3, clusters42: 3, calls: 3 };
  src.dash_voices = () => ({ scope: 'all', coverage: { last_bar: day(-1) },
    leaders: [v, { ...v, name: 'A', voice: 'a', hit10: 0 }] });
  src.dash_voice = ({ p_scope }) => { assert.equal(p_scope, 'all'); return calls; };
  await render();
  assert.equal($('#scoresBody [data-voice]').dataset.voice, 'a');
  assert.match($('#scoresBody [data-voice=b]').textContent, /unranked/);
  $('#scoresBody [data-voice=b]').click();
  await flush();
  assert.match($('#vd-b').textContent, /10 sessions · \+100\.0 pp/);
  assert.match($('#vd-b').textContent, /42 sessions · -100\.0 pp/);
  $('#vscopeSeg [data-s=live]').click();
  await flush();
  assert.ok($('#scoresBody [role=alert]')); // RPC replied with a different scope
});
test('G10-16 unknown, flat, aligned and opposing trends preserve exact aggregate signs and market-week bounds', t => {
  const { voicePairs } = desk(t, 'voices');
  const signs = [null, 0, 1, -1];
  for (let mask = 0; mask < 512; mask++) {
    const series = ['RT_UST2.CLOSE', 'RT_UST10.CLOSE', 'EUR'];
    const rows = series.map((id, i) => {
      const relative = signs[(mask >> (2 * i)) & 3];
      return { ...call, series: id, z10: mask & (64 << i) ? 1 : -1, retro: i === 2,
        contrarian: relative === null ? null : relative < 0, relative };
    });
    const actual = rows.filter(x => x.relative);
    const v = { n10: 3, hit10: rows.filter(x => x.z10 > 0).length, clusters10: 2, trend_n10: actual.length,
      trend_hit10: actual.filter(x => x.z10 * x.relative > 0).length };
    const x = voicePairs(rows, v, 'all', day(-1), 10);
    assert.equal(x.matched, actual.length);
    assert.equal(x.hits, actual.filter(r => r.z10 > 0).length);
    assert.equal(x.trend, v.trend_hit10);
    const independent = new Set(actual.map(r => r.retro ? 'fx' : 'rates')).size;
    assert.ok(x.clusters <= independent && independent <= (x.max ?? x.clusters));
    assert.deepEqual(Array.from(x.origins, o => o.n), [2, 1]);
  }
});

const card = (pid, extra = {}) => ({ pid, status: 'open', tclass: 'tactical', proxy: 'X',
  opened: day(-14), filled: day(-12), marks: [], log: [], meta: {}, ...extra });
const live = (r, daily_r = 0, minute = 450) => ({ as_of: instant(0, minute), r, daily_r, daily_close_d: day(-1) });
test('G10-15 contribution split excludes lag and unpriced, dates the weekly sleeve and isolates premium', async t => {
  const { src, render, $ } = desk(t, 'trades');
  src.dash_trades = () => ({ trades: [
    card('A', { live: live(1, -1), meta: { size: 0.5 } }),
    card('B', { live: live(3, 8), filled: day(0) }),
    card('C', { live: live(-2, 8, 300) }),
    card('D', { live: live(1, 8, 500) }),
    card('E', { proxy: null, meta: { proxy_unmapped: true } }),
    card('F', { closed: day(0), status: 'closed-stop', result_r: -1 }),
    card('G', { tclass: 'macro', marks: [{ d: day(-9), r: 1 }, { d: day(-2), r: -1 }] }),
    card('H', { tclass: 'structural', live: live(2, 1) }),
    card('I', { tclass: 'convexity', live: { ...live(3, 3, 200), touched_at: instant(0, 180) } }),
    card('J', { tclass: 'convexity', live: live(-1, -0.5) }),
  ] });
  await render();
  const [linear, model, durable] = [...$('#analytics').querySelectorAll('.open-coverage')].map(e => e.textContent);
  assert.match(linear, /2\/5 included/);
  assert.match(linear, /Hourly · 2 · \+4.00R · sized \+3.50R/);
  assert.match(linear, /1 matched · Δ \+2.00R · sized \+1.00R/);
  assert.match(linear, /1 excluded for lag · 2 unpriced/);
  assert.match(linear, /1 unmapped/);
  assert.match(linear, /Lag · C/);
  assert.match(linear, /Unpriced or invalid · D, E/);
  assert.match(linear, /Unmapped · E/);
  assert.match(linear, /1 new · 1 left/);
  assert.match(model, /Modeled · 2 · \+2.00R/);
  assert.match(model, /1 frozen/);
  assert.match(model, /1 matched · Δ -0.50R/);
  assert.match(durable, /Hourly · 1 · \+2.00R/);
  assert.match(durable, /Weekly · 1 · -1.00R/);
  assert.ok(durable.includes('oldest ' + day(-2)));
  assert.match(durable, /vs prior book · 1 matched · Δ -2.00R/);
});

test('G10-15 settlement, pre-fill clocks and the retained spot basis govern the split', async t => {
  const { src, render, $ } = desk(t, 'trades');
  const settled = { tclass: 'convexity', proxy: 'AAABBB=X', live: { ...live(1), settled_px: 1 } };
  const forward = { model: 'gemini', title: 'AAA 1M NDF', entry: 2, live: live(1), proxy: 'AAA=X' };
  src.dash_trades = () => ({ trades: [
    card('F', { live: live(1), filled: day(0) + ' 09:30 SGT' }),
    card('G', { live: live(1), filled: day(0) + ' 07:31 SGT' }),
    card('X', { ...settled, meta: { cut: day(-2) + ' 23:00 SGT' } }), card('Y', settled),
    card('P', { ...forward, title: 'AAA', meta: { gemini_forward: true } }), card('Q', { ...forward, meta: { spot_ref: 1 } }),
    card('R', { ...forward, meta: { spot_ref: 2, proxy_unmapped: true } }),
  ] });
  await render();
  const [linear, model] = [...$('#analytics').querySelectorAll('.open-coverage')].map(el => el.textContent);
  assert.match(linear, /1\/5 included.*1 matched.*2 missing or inconsistent forward spot basis · P, Q/s);
  assert.match(linear, /Unpriced or invalid · F, G/);
  assert.match(model, /1\/2 included/);
  assert.ok(model.includes('oldest ' + day(-2) + ' 23:00 SGT'));
  assert.match(model, /Settlement time unavailable · Y/);
});

test('G10-15 YTD split leaves out unknown basis, future marks and book changes across a roll', async t => {
  const { src, render, $, state } = desk(t, 'trades');
  state.period = 'ytd';
  src.dash_trades = () => ({ trades: [
    card('A', { opened: day(-400), filled: day(-370), live: live(8) }),
    card('B', { live: live(1), marks: [{ d: day(-3), r: 0 }, { d: day(-2), r: -1 }, { d: day(-1), r: 2 }],
      log: [{ d: day(-2), text: 'rolled' }] }),
    card('C', { live: { ...live(2), daily_close_d: day(1) } }),
  ] });
  await render();
  assert.match($('.open-coverage').textContent, /Hourly · 2 · \+3.00R/);
  assert.match($('.open-coverage').textContent, /1 missing period basis/);
  assert.match($('.open-coverage').textContent, /1 matched/);
  state.asof = day(-2);
  await render();
  assert.match($('.open-coverage').textContent, /Book · 1 · -1.00R/);
  assert.doesNotMatch($('.open-coverage').textContent, /Hourly|Δ/);
});

test('G10-13 SGT cadence uses only preceding same-source editions and survives date browsing privately', async t => {
  const { src, render, $ } = desk(t, 'podcast');
  const data = [0, -1, -2, -3, -4];
  src.dash_feed_index = () => data.map(i => ({ d: day(i), sources: ['opus', 'chatgpt', 'fable', ...(i < -1 ? ['gemini'] : [])] }));
  src.dash_feed = ({ p_d }) => {
    const i = data.find(k => day(k) === p_d);
    return ['opus', ...(i < -1 ? ['gemini'] : [])].map(source => ({
      source, d: p_d, family: 'podcast', subject: 'private subject', sent_at: instant(i, 350),
      parsed_at: instant(i, !i ? 450 : source === 'gemini' ? 360 : i === -4 ? 390 : 380),
      sections: [{ title: 'OK', html: '<p>private body</p>' }],
    }));
  };
  await render();
  await flush();
  const at = source => $('[data-edition=' + source + ']').textContent;
  assert.match(at('opus'), /accepted/);
  assert.match(at('opus'), /07:30 SGT/);
  assert.match(at('opus'), /usual parse 06:20 · \+70 min · median n=4/);
  assert.match(at('gemini'), /delayed/);
  assert.match(at('gemini'), /skipped .*in index/);
  assert.match(at('gemini'), /now \+120 min/);
  assert.doesNotMatch($('#feedMeta').textContent, /private|ChatGPT|Fable/);
  $('#feedPrev').click();
  await flush();
  assert.equal($('#feedDate').value, day(-1));
  assert.ok(at('opus').includes('Expected ' + day(0)));
  assert.match(at('opus'), /\+70 min/);
});

test('G10-13 replayed parses cannot donate a clock or content to a newer empty message', async t => {
  const { src, render, $ } = desk(t, 'podcast');
  const row = { d: day(0), source: 'opus', sent_at: instant(0, 360), parsed_at: instant(0, 420), sections: [{ html: 'body' }] };
  src.dash_feed_index = () => [{ d: day(0), sources: ['opus'] }];
  src.dash_feed = () => [row, { ...row, sent_at: instant(0, 380), parsed_at: instant(0, 390), sections: [{ html: '<p></p>' }] }];
  await render();
  const text = $('[data-edition=opus]').textContent;
  assert.match(text, /unreadable/);
  assert.ok(text.includes('06:30 SGT') && text.includes('06:20 SGT') && !text.includes('07:00 SGT'));
});

test('G10-13 intraday weekends and failed or filtered editions are different delivery states', async t => {
  const { src, state, render, $, advance } = desk(t, 'themes');
  state.model = 'intraday';
  src.dash_feed_index = () => [];
  advance(2 * 1440 + 400); // Saturday afternoon
  await render();
  assert.ok($('[data-edition=preny]').textContent.includes('Expected ' + day(4)));
  assert.match($('[data-edition=preny]').textContent, /not due/);
  assert.match($('[data-edition=prelondon]').textContent, /delayed/);
  state.tab = 'substack';
  src.dash_feed_index = () => [{ d: day(2), sources: ['gemini', 'chatgpt'] }];
  src.dash_feed = () => [{ source: 'gemini', d: day(2), intro: '', sections: [] },
    { source: 'chatgpt', d: day(2), parsed_at: instant(3), sections: [{ title: 'None', html: '' }] }];
  await render();
  assert.match($('[data-edition=gemini]').textContent, /filtered/);
  assert.match($('[data-edition=chatgpt]').textContent, /unreadable/);
  src.dash_feed_index = () => { throw Error('private detail'); };
  advance(12);
  await render();
  assert.match($('#feedMeta').textContent, /unreadable index/);
  assert.doesNotMatch($('#feedMeta').textContent, /private detail|filtered/);
});

test('G10-13 digest deadline and stripped share without clocks, plus bounded history and late responses', async t => {
  const { src, state, render, $, advance } = desk(t, 'themes', 'themes');
  state.index.digests = [-1, -2, -3, -4].map(i => ({ model: 'fable', d: day(i) }));
  let reads = 0;
  src.dash_share_digest = ({ p_d }) => { reads++; return { d: p_d, model: 'fable', built: '07:20' }; };
  await render();
  assert.match($('#digestMeta').textContent, /not due/);
  assert.match($('#digestMeta').textContent, /Last accepted \(parse\) unknown/);
  advance(61);
  await render();
  assert.match($('#digestMeta').textContent, /delayed/);
  assert.equal(reads, 2);
  const owner = desk(t, 'themes'), later = Promise.withResolvers();
  const ds = Array.from({ length: 20 }, (_, i) => ({ d: day(-i), model: 'fable' }));
  owner.state.index.digests = ds;
  let count = 0;
  owner.src.dash_digest = ({ p_d }) => {
    count++;
    return p_d === day(0) ? { d: p_d, model: 'fable', built: '07:20', sixty: ['item'] } : later.promise;
  };
  await owner.render();
  assert.equal(count, 3); // one viewed, at most two past days reading concurrently
  owner.state.model = 'opus';
  await owner.render();
  later.resolve({ d: day(-1), model: 'fable', sent_at: instant(-1), sixty: ['old'] });
  await flush();
  assert.equal(count, 3);
  assert.doesNotMatch(owner.$('#digestMeta').textContent, /Fable/);
});

// Read public JSON declarations as text. Never execute the enclosing migration or rule script.
function rule(rid, extra = {}) {
  const file = readdirSync(__dirname + '/../supabase/rules').find(name => name.startsWith(rid + '_') && !name.includes('_amend'));
  const json = read('supabase/rules/' + file).match(/\$\w+\$\s*(\{.*?\})\s*\$\w+\$/s)[1];
  const { scope, revert_if, body } = JSON.parse(json);
  return { rid, scope, revert_if, body, decided_at: instant(-6, 10), review_due: day(9), status: 'in_force', ...extra };
}
const closed = (pid, date, result_r, extra = {}) => ({ pid, opened: day(date), closed: day(date + 1),
  tclass: 'tactical', status: 'closed-view', p: 60, result_r, ...extra });
test('G10-17 effective declarations only, SGT activation and overlap, independent daily target and cum R cuts', async t => {
  const { src, render, $, ruleTest } = desk(t, 'review');
  const r = rule('R85');
  assert.equal(ruleTest({ ...r, revert_if: r.revert_if.replace('20 closed', '10 closed') }), null);
  const proposed = rule('R85', { status: 'proposed', apply_after: instant(1), decided_at: null });
  const revised = { ...r, rid: 'changed', revert_if: 'owner only' };
  const future = { ...r, rid: 'unknown', decided_at: instant(1) };
  src.dash_review = () => ({ rules: [r, proposed, revised, future] });
  const entered = [
    closed('a', -10, 2, { status: 'closed-target' }), closed('b', -5, -1),
    closed('c', -5, 1, { status: 'closed-view' }), closed('d', -4, -1, { p: 50 }),
    closed('e', -6, 8), closed('f', -7, 8), closed('g', -1, 8),
    closed('h', -3, 8, { tclass: 'convexity' }), closed('i', -2, 8, { tclass: 'macro' }),
  ];
  let reads = 0;
  src.dash_trades = ({ p_model }) => {
    reads++;
    return { book: { ingested_at: instant(0) }, trades: entered.map(x => ({ ...x, model: p_model })) };
  };
  await render();
  assert.equal(reads, 0);
  assert.match($('#scoresBody').textContent, /Proposed · unscored/);
  const panels = [...$('#scoresBody').querySelectorAll('.rule-evidence')];
  assert.equal(panels.length, 3);
  assert.ok(panels[0].textContent.includes('Activated ' + day(-6) + ' 00:10 SGT'));
  assert.match(panels[0].textContent, /1 overlapping changes · 1 undated/);
  assert.match(panels[1].textContent, /No structured observations/);
  assert.match(panels[2].textContent, /Activation unknown/);
  const button = $('[data-check-rule]');
  await button.onclick();
  assert.equal(reads, 2);
  const out = button.nextElementSibling.textContent;
  assert.match(out, /fable · Too early/);
  assert.match(out, /opus · Too early/);
  assert.match(out, /n=1 · 1\/1 targets \(100%\) · gap \+55\.0 pp · 0 p unknown · total \+2\.00R/);
  assert.match(out, /n=3 · 0\/2 targets \(0%\) · gap -45.0 pp · 0 p unknown · total -1.00R · gap \+4.00R/);
  assert.ok(out.includes('After ' + day(-5) + ' – ' + day(-1)));
});
test('G10-17 rule-specific denominators, paired tested target labels, signed gaps and tied exits', t => {
  const { ruleSample, ruleTest } = desk(t, 'review');
  const span = [day(-6), day(-1)];
  const a = closed('A', -5, 1, { tclass: 'thematic', direction: 1, ref: 1, target: 4, status: 'closed-stop', title: '[laggard ' + day(-6) + ']',
    p: 50, rr: 2, ev: .2, meta: { crowd: 'with' }, log: [{ d: day(-4), text: 'filled (limit) at x' }] });
  const b = closed('B', -4, -1.5, { direction: 1, ref: 1, target: 2, tclass: 'thematic', status: 'closed-stop' });
  const tested = [a, b].map(x => ({ covered_by: x.pid, d: x.opened, verdict: 'carded', reason: 'near 2 rr a · judged 4 rr b' }));
  const book = { trades: [a, b], tested };
  const sample = (id, before = false) => {
    const r = rule(id);
    assert.ok(ruleTest(r));
    return ruleSample(r, [book], span, before).text;
  };
  assert.match(sample('R09', true), /n=1 · \+1.00R per card · gap \+0.50R/);
  assert.match(sample('R09'), /n=1 · \+0.80R per card · gap \+0.30R/);
  assert.match(sample('R60'), /n=1 · \+1.00R per card · gap \+1.30R/);
  assert.match(sample('R65'), /Far \+1.00R \(n=1\) · near -1.50R \(n=1\) · gap \+2.50R/);
  Object.assign(a, {model:'fable', proxy:'X'});
  for (const mismatch of [{direction:-1}, {model:'opus'}, {proxy:'Y'},
      {reason:tested[0].reason + ' · revised near 4 rr a · judged 6 rr b'}]) {
    book.tested = [{...tested[0], ...mismatch}, tested[1]];
    assert.match(sample('R65'), /1 unclassified/);
  }
  book.tested = tested;
  a.direction = -1;
  assert.match(sample('R65'), /1 unclassified/);
  a.direction = 1;
  assert.match(sample('R90'), /n=1 · \+1.00R · gap \+4.00R/);
  assert.match(sample('R30'), /2 stops · gap -3/);
  book.trades.push({ ...b, pid: 'C', status: 'closed-target' });
  assert.match(sample('R31'), /same-day ties/);
  b.meta = { twin: 'terms', twin_state: 'skipped: missing' };
  a.status = 'closed-target'; a.p = 60; b.exit_reason = 'indeterminate';
  assert.match(sample('R85'), /2\/2 targets.*total -2.00R.*1 indeterminate/);
  assert.match(sample('R18'), /1\/1 skipped · gap \+66.7 pp/);
  b.meta.twin_state = 'open';
  assert.match(sample('R18'), /gap — · 1 unscored/);
});
test('G10-17 R60 fill clock includes a still-open trial and excludes future and mismatched logs', async t => {
  const { src, render, $ } = desk(t,'review');
  src.dash_review = () => ({rules:[rule('R60')]});
  src.dash_trades = ({p_model}) => ({book:{updated:day(0),ingested_at:instant(0,450)},
    trades:Array.from({length:18},(_,i) => closed('P'+i, i ? -4 : -10, i >= 15 ? null : 1, {
      model:p_model, ...(i >= 15 ? {status:'open',closed:null} : {}),
      log:[{d:day(i===16 ? 0 : i ? -4 : -10),text:'P'+(i===17 ? 8 : i)+' filled (limit) at x'}]
    }))});
  await render(); await $('[data-check-rule]').onclick();
  const out = $('[data-check-rule] + div').textContent;
  assert.match(out,/Incomplete comparison.*After .*n=14 · \+1.00R.*15 limit fills · 1 without a scorable close/);
  assert.doesNotMatch(out,/Too early|Sample available/);
});
test('G10-17 R60 preserves signed gaps below 0.005R and the fill of a reader exit', t => {
  const {ruleSample} = desk(t,'review');
  const trades = Array.from({length:15},(_,i)=>closed('P'+i,-4,-.30,{log:[{d:day(-4),text:'filled (limit) at x'}]}));
  const read = () => ruleSample(rule('R60'),[{trades}],[day(-5),day(-1)],false);
  assert.match(read().text,/gap \+0.00R/);
  trades[0].result_r = -.29;
  assert.match(read().text,/gap \+0.00067R/);
  trades[0].result_r = -.31;
  assert.match(read().text,/gap -0.00067R/);
  trades[0].status = 'closed-reader';
  const result = read();
  assert.ok(result.incomplete && result.sample === 15 && result.n === 14);
  assert.match(result.text,/reader exits excluded from realised R 1/);
});
test('G10-17 R23 cumulative decision clock and comparable target Briers are separate', t => {
  const {ruleSample, ruleTest} = desk(t,'review'), r = rule('R23');
  assert.equal(ruleTest(r).cutoff,'2027-01-30');
  assert.equal(ruleTest({...r,body:r.body.replace('At 40','At 50')}),null);
  const f = {model:'fable', p:75};
  const trades = Array.from({length:38},(_,i)=>closed('P'+i,-30,1,f));
  trades.push(closed('A',-8,1,{...f,closed:day(-4),status:'closed-target'}), closed('B',-2,-1,{...f,p:25}));
  for (const [i,extra] of [{p:null},{model:'opus'},{tclass:'convexity'},{tclass:'macro'},
    {closed:day(0)},{exit_reason:'indeterminate'},{result_r:null}].entries()) trades.push(closed('Q'+i,-3,1,{...f,...extra}));
  const obs = ruleSample(r,[{trades}],[day(-5),day(-1)],false);
  assert.equal(obs.incomplete,true);
  assert.match(obs.text,/n=2 · p less target rate 0.0 pp · Brier 0.063 vs 0.250 · 40\/40 cumulative/);
});
test('G10-17 R10 counts only missing blocks on dated server reports, once per scheduled day', async t => {
  const { src, render, $ } = desk(t,'review');
  src.dash_review = () => ({rules:[rule('R10',{decided_at:instant(-9)})]});
  const calls = new Set();
  let mode;
  src.dash_trend = ({p_run_date:d}) => {
    assert.ok(new Date(d).getUTCDay() >= 2 && !calls.has(d));
    calls.add(d);
    const run_utc = d+'T00:30:00Z';
    const monitor = 'BEGIN_TREND_MONITOR|v2\nMETA|'+d+'|'+run_utc+'|TM1|1|1|0|0|0|NA|server\nSTATE|'+d+'|A|data\nEND_TREND_MONITOR';
    const block = '\nCARVER FORECASTS\nBEGIN_FORECASTS|v1\nFORECAST|'+d+'|A|NA|NA|NA|NA|NA|NA|NA|NA\nEND_FORECASTS';
    const edge = d >= day(-5);
    const report = monitor + (!edge ? block : mode === 'lost' ? '' : mode === 'broken' ? block.slice(0,-2) : block);
    return {run:{run_date:d,run_utc,computed_at:edge && mode==='replayed' ? instant(0,460) : d+'T00:31:00Z',
      status:edge ? 'PARTIAL' : 'OK',data_path:'server',n_assets:1,report}};
  };
  await render();
  assert.equal(calls.size,0);
  for (mode of ['lost','broken','replayed']) {
    calls.clear(); await $('[data-check-rule]').onclick();
    const out = $('[data-check-rule] + div').textContent;
    assert.equal(calls.size,10);
    assert.match(out,/Before .*0\/5 missing blocks/);
    assert.match(out,mode==='lost' ? /After .*3\/5 missing blocks · gap 0 to 3/ : /After .*0\/2 missing blocks.*3 unavailable or replayed/);
    assert.doesNotMatch(out,/FORECAST|STATE/);
  }
});
test('G10-17 delivery uses sent time, excludes operations failures and keeps timing separate from reversion', async t => {
  const { state, src, render, $, ruleTest } = desk(t, 'review');
  for (const id of ['R19', 'R21', 'R22', 'R24', 'R25', 'R27', 'R48', 'R49', 'R50', 'R55', 'R75', 'R82']) {
    const line = ruleTest(rule(id));
    assert.equal(line?.deadline, ['R75', 'R82'].includes(id) ? '07:45' : '08:15', id);
    assert.equal(line.fableOnly, ['R49', 'R50'].includes(id));
    assert.match(line.name, /cause unknown/);
  }
  const r = rule('R83', { decided_at: instant(-8) });
  src.dash_review = () => ({ rules: [r] });
  const days = Array.from({ length: 15 }, (_, i) => -i - 1);
  state.index.digests = days.map(i => ({ d: day(i), model: 'fable' }));
  src.dash_digest = ({ p_d, p_model }) => {
    assert.equal(p_model, 'fable');
    const i = days.find(k => day(k) === p_d);
    assert.notEqual(i, -8);
    return { d: p_d, model: p_model, sent_at: instant(i, i < -7 ? 540 : i === -7 ? 600 : 541), built: '06:00' };
  };
  await render();
  await $('[data-check-rule]').onclick();
  const shown = $('[data-check-rule] + div').textContent;
  assert.match(shown, /Incomplete comparison/);
  assert.match(shown, /0\/7 late/);
  assert.match(shown, /6\/6 late · gap 4 to 2 · 1 ≥ 1h late/);
  assert.match($('.rule-evidence').textContent, /start-time check only/);
});
test('G10-17 current week, rule-specific review date, and date changes without a new declaration', t => {
  const { ruleWindow, ruleTest, ruleSample } = desk(t, 'review');
  const r = rule('R84', { decided_at: instant(-20) });
  const span = ruleWindow(r, ruleTest(r), day(0));
  assert.equal(span.after.join(','), [day(-7), day(-1)].join(','));
  assert.equal(span.before.join(','), [day(-27), day(-21)].join(','));
  for (const id of ['R37','R39']) {
    const h = rule(id, { decided_at: instant(-23) });
    assert.equal(ruleWindow(h, ruleTest(h), day(0)).after.join(','), [day(-14), day(-1)].join(','));
  }
  for (const id of ['R48','R49','R75']) {
    const h = rule(id,{decided_at:instant(-20)});
    assert.equal(ruleWindow(h,ruleTest(h),day(0)).after.join(','),[day(-7),day(-1)].join(','));
  }
  const gate = rule('R52', {review_due: '2027-01-31'});
  assert.equal(ruleWindow(gate, ruleTest(gate), '2027-02-02').after[1], '2027-01-30');
  for (const [old, update] of [['40-close','50-close'], ['30 Jan','15 Jan']])
    assert.equal(ruleTest({...gate, revert_if:gate.revert_if.replace(old, update)}), null);
  assert.equal(ruleTest(rule('R68')).need, undefined);
  for (const rid of ['R60', 'R85']) {
    const actual = rule(rid);
    assert.ok(ruleTest(actual).alternative);
    assert.equal(ruleTest({ ...actual, revert_if: actual.revert_if.replace('31 Jan', '1 Jan') }), null);
  }
  const t1 = closed('P1', -4, 1, { log: [{ d: day(-2), text: 'filled (limit) at x' }] });
  assert.equal(ruleSample(rule('R60'), [{trades: [t1]}], span.after, false).n, 0);
  for (const [id, days] of [['R86',7],['R91',14],['R93',21],['R94',21]]) {
    const check = ruleTest(rule(id));
    assert.equal(check.days, days);
    assert.equal(check.deadline, id === 'R86' ? '09:00' : '08:30');
    const changed = rule(id).revert_if.replace('20 closes', '30 closes').replace(/(two|three) weeks/, 'twenty-$1 weeks');
    assert.equal(ruleTest({...rule(id),revert_if:changed}), null);
  }
});
test('G10-17 four-week SGT send differences use paired offsets only and disclose absent days', async t => {
  const { state, src, render, $ } = desk(t, 'review');
  const today = rule('R89', { decided_at: instant(-29) });
  const entries = Array.from({ length: 57 }, (_, i) => -i - 1);
  state.index.digests = entries.filter(i => i !== -1).map(i => ({ d: day(i), model: 'fable' }));
  src.dash_review = () => ({ rules: [today] });
  src.dash_digest = ({ p_model, p_d }) => {
    const i = entries.find(k => day(k) === p_d);
    return { d: p_d, model: p_model, sent_at: instant(i, i === -30 ? 700 : i < -29 ? 495 : 501) };
  };
  await render(); await $('[data-check-rule]').onclick();
  const shown = $('[data-check-rule] + div').textContent;
  assert.match(shown, /Incomplete comparison · 27\/28 paired · Δ 6.00 min · gap to \+5 min 1.00 min/);
  assert.match(shown, /08:15 SGT.*08:21 SGT/);
  assert.match(shown, /27 sends · 1 ≥ 1h late/);
});
test('G10-17 structured headings only, no message content, no misreading claim', async t => {
  const { state, src, render, $, ruleTest } = desk(t, 'review');
  const rules = [rule('R37'),rule('R39')];
  assert.equal(ruleTest(rules[1]).heading, 'ASIA RATES');
  state.index.digests = [-4,-3,-2,-1].map(i => ({ d: day(i), model: 'fable' }));
  src.dash_review = () => ({ rules });
  src.dash_digest = ({ p_model, p_d }) => ({ d: p_d, model: p_model, sent_at: p_d+'T00:10:00Z',
    sections: p_d === day(-2) ? [] : [{ title: p_d === day(-1) ? 'DOLLAR DRIVERS · am' : 'REVIEW OF DOLLAR DRIVERS', html: 'private-body' }] });
  await render(); await $('[data-check-rule]').onclick();
  const shown = $('[data-check-rule] + div').textContent;
  assert.match(shown, /2\/3 missing headings · gap -1 to 3 · 2 unknown/);
  assert.doesNotMatch(shown, /private-body/);
});
test('G10-17 current twin snapshots need a verified scoring date and disclose earlier overlaps', async t => {
  const { state, src, render, $ } = desk(t, 'review');
  const rules = [rule('R83', {decided_at: instant(-30)}), rule('R18', {decided_at:instant(-20),review_due:day(-4)})];
  state.index.digests = [];
  src.dash_review = () => ({rules});
  src.dash_trades = ({p_model}) => ({book: {ingested_at: instant(-4), updated: day(-4)}, trades: [-21,-5].map(i => ({
    pid: 'P' + -i, opened: day(i), status:'open', model:p_model,
    meta: {twin:'terms',twin_state:'open',twin_asof:instant(i === -5 ? 1 : -18)}
  }))});
  await render();
  assert.match($('.rule-evidence').textContent,/1 overlapping changes/);
  const b = $('[data-check-rule="1"]');
  await b.onclick();
  assert.match(b.nextElementSibling.textContent, /Incomplete comparison.*freshness unverified.*After .*0\/1 skipped · gap — · 1 unscored/);
});
test('G10-17 prior fix, reversals, Bundle and Angle sweep evidence require legible, consistent markers', async t => {
  const {state,src,render,$,ruleTest} = desk(t,'review');
  const rules = ['R06','R75','R82','R91','R94'].map(id=>rule(id,{scope:'fable'}));
  src.dash_review = () => ({rules});
  const days = Array.from({length:11},(_,i)=>day(-11+i));
  state.index.digests = days.map(d=>({d,model:'fable'}));
  let reads = 0;
  src.dash_digest = ({p_model,p_d}) => {
    reads++;
    const i = days.indexOf(p_d)-11;
    const prior = i === -1 ? 'prior estimate n/a' : 'prior +7';
    const t = day(i === -2 ? i : i === -3 ? i-11 : i-1);
    const fix = 'PBOC fix '+t+': 1.0020 vs est 1.0000 = +20 pips | '+prior;
    const lead = i === -3 ? 3 : +(i === -2);
    const sweep = 'Angle sweep: 06:11 SGT · angles 1/3 · blind spots 1 (explained 1) · leads 2 tested 1 carded '+lead;
    const footer = {key:'footer',title:'FOOTER',html:'<p>private</p>'+(i === -1 ? '' : '<p>Bundle: stale</p>')+
      '<p>'+(i === -4 ? 'Angle sweep: stale' : sweep.replaceAll('·','&middot;'))+'</p>'};
    const block = {key:'other',title:'REVERSALS TODAY',html:i === -2 ? 'Trend labels unavailable' : 'No reversals today.'};
    const fallback = {key:'other',title:'DOLLAR DRIVERS',html:'<p>private</p><p>REVERSALS TODAY: trend labels unavailable (feed)</p>'};
    return {model:p_model,d:p_d,sent_at:instant(i,494), themes:[{html:fix}],
      sections:i === -1 ? [footer] : i === -5 ? [block] : [i === -3 ? fallback : block,footer]};
  };
  const expected = [/1\/3 prior estimates unavailable · gap -2 to 3 · 2 unknown/,
    /3\/5 reversals absent or flagged/,/5\/5 past former target/,/1\/4 Bundle lines absent · gap -25.0 pp to 50% · 1 unknown/,
    /1\/2 days reporting a carded lead vs 0 · 3 unknown/];
  await render();
  assert.equal(reads,0);
  for (const [i,pattern] of expected.entries()) {
    const el = $('[data-check-rule="'+i+'"]');
    await el.onclick();
    const shown = el.nextElementSibling.textContent;
    assert.match(shown.split('After ')[1],pattern);
    assert.doesNotMatch(shown,/private|1\.0020|No reversals|06:11/);
    assert.equal(reads,10*(i+1));
  }
  assert.match(ruleTest(rules[1]).name,/withdrawn 14 Dec/);
  assert.equal(ruleTest({...rules[0],body:''}),null);
  assert.equal(ruleTest({...rules[3],revert_if:rules[3].revert_if.replace('half','a third')}).marker,'');
});

test('G10-17 tagged card subsets require an unambiguous model, date, identifier and rationale', t => {
  const { ruleSample, ruleTest } = desk(t, 'review');
  const card = closed('P1', -4, -1, { rr: 2, p: 50, proxy:'ABC',direction:1,model: 'fable', meta: {crowd: 'with'} });
  const other = { ...card, model: 'opus', result_r: 4 };
  const tag = { covered_by: card.pid, d: card.opened, model: 'fable', verdict: 'carded', reason: 'cal-negative · crowd with (CFTC, no haircut, R68)' };
  for (const id of ['R52', 'R68']) {
    const r = rule(id);
    assert.ok(ruleTest(r));
    const sample = tested => ruleSample(r, [{trades: [card], tested}, {trades: [other], tested}], [day(-5),day(-1)], false);
    const x = sample([tag]);
    assert.ok(x.incomplete);
    assert.match(x.text, /1\/2 tagged and usable/);
    assert.match(x.text, id === 'R52' ? /-1\.00R per card · gap -0.70R/ : /-1.50R per card · gap -1.00R/);
    assert.equal(sample([tag,tag]).n,0);
    assert.equal(sample([{...tag,d: day(-3)}]).n,0);
    assert.equal(sample([{...tag,reason: 'not cal-negative · crowd with (CFTC and other sources)'}]).n,0);
    assert.equal(sample([{...tag,reason: 'not crowd with (CFTC, no haircut, R68)'}]).n,0);
    for (const change of [{proxy:'XYZ'}, {direction:-1}, {p:40}, {rr:3}]) assert.equal(sample([{...tag,...change}]).n,0);
    card.filled = day(-2);
    assert.equal(sample([tag]).n,0);
    delete card.filled;
  }
});
test('G10-17 parsed continuity compares the same days and shields unrelated digest content', async t => {
  const { state, src, render, $, ruleTest } = desk(t, 'review');
  for (const id of ['R33','R38','R92']) assert.equal(ruleTest(rule(id)).content,'sections');
  const rules = [rule('R33', {scope: 'fable'}), rule('R46', {scope: 'fable'})];
  const days = Array.from({length: 18},(_,i) => day(-18 + i));
  state.index.digests = days.map(d => ({d,model:'fable'}));
  src.dash_review = () => ({rules});
  src.dash_digest = ({p_model, p_d}) => ({
    d: p_d, model: p_model, sent_at: p_d + 'T00:12:00Z',
    sections: [{key:'other',html:'<span>[8]&nbsp;Q12 NET &#x2191;</span> private-body ' +
      '[9] Q13 NET <b>↓</b>&darr; [10] Q14 NET &#9999999999; [11] Q15 NET &#8596; [12] Q16 NET &uarr;'}],
    themes: [{html: p_d === day(-3) ? '<p>&nbsp;&#160;&#x200b;</p>' : 'private-theme'}],
    sixty: ['private-text'],
  });
  src.dash_questions = () => ({ questions: [
    {model:'fable',qid:'Q12', days:days.filter(d => d !== day(-1)).map(d => ({d,net:d === day(-3) ? 'D' : 'U'}))},
    ...[['Q13','DD'], ['Q15','N'], ['Q16','U']].map(([qid,net])=>({model:'fable',qid,days:days.map(d => ({d,net}))})),
    {model:'opus',qid:'Q12', days:[{d:day(-1),net:'U'}]},
  ] });
  await render();
  for (const i of [0,1]) {
    const el = $('[data-check-rule="' + i + '"]');
    await el.onclick();
    const shown = el.nextElementSibling.textContent;
    assert.match(shown,/5\/5 matched edition days/);
    assert.match(shown,/Before .*0\/5 days affected.*After .*1\/5 days affected/);
    assert.match(shown,i ? /1\/20 moves absent.*1 conflicting tags/ : /1\/10 stable sections absent/);
    assert.doesNotMatch(shown,/private-|Q12/);
  }
  assert.match($('.rule-evidence').textContent,/fable 5\/5 before, 5\/5 after/);
  const read = src.dash_digest;
  src.dash_digest = args => args.p_d !== day(-3) ? read(args) : {...read(args),themes:[],sixty:[],
    sections:[{key:'other',title:'DOLLAR DRIVERS',html:'<p>private-other</p>'}]};
  const el = $('[data-check-rule="0"]');
  await el.onclick();
  assert.match(el.nextElementSibling.textContent,/5\/5 matched edition days.*2\/10 stable sections absent/);
  src.dash_digest = args => args.p_d !== day(-3) ? read(args) : {...read(args),themes:[],sixty:[],sections:[]};
  await el.onclick();
  assert.match(el.nextElementSibling.textContent,/4\/5 matched edition days/);
});
