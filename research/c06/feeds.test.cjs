// Run from the repository root with Node 24 after npm ci --prefix tests.
// No login, network, real records or wall clock. Only this checkout's markup and app are executed.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { JSDOM } = require('../../tests/node_modules/jsdom');
const read = path => readFileSync(require.resolve('../../' + path), 'utf8');
const seed = '20261216';
const day = new Date(Date.UTC(+seed.slice(0, 4), +seed.slice(4, 6) - 1, +seed.slice(6)));
const isoDay = offset => new Date(+day + offset * 86400000).toISOString().slice(0, 10);

function desk(t, tab, view = '') {
  const { window: w } = new JSDOM(read('site/index.html'), {
    url: 'https://example.invalid/?view=' + view, runScripts: 'outside-only', pretendToBeVisual: true,
  });
  t.after(() => w.close());
  const $ = sel => w.document.querySelector(sel);
  let now = +day;
  w.Date.now = () => now;
  w.setInterval = () => {};
  w.matchMedia = () => ({});
  w.HTMLCanvasElement.prototype.getContext = () => ({});
  const sources = { dash_index: () => ({ digests: [] }) };
  const rpc = async (name, args) => ({ data: await sources[name](args) });
  w.DASH_CONFIG = {};
  w.supabase = { createClient: () => ({ auth: { onAuthStateChange() {} }, rpc }) };
  w.eval(read('site/app.js').replace(/\n  boot\(\);\s*\n\}\)\(\);\s*$/,
    '\n  window.api = {state, render, refreshIndex, syncChrome};\n})();'));
  Object.assign(w.api.state, { tab, index: sources.dash_index() });
  w.api.syncChrome();
  return { ...w.api, $, sources, advance: () => { now += 11 * 60000; } };
}

for (const [tab, response] of [
  ['questions', id => ({ questions: [{ model: 'fable', status: 'open', qid: id }] })],
  ['voices', id => ({ coverage: { last_bar: id } })],
  ['review', id => ({ rules: [{ rid: id, status: 'in_force' }] })],
]) {
  test(tab + ' follows the visible refresh, expires on return and retries after failure', async t => {
    const { sources, $, render, advance, refreshIndex } = desk(t, tab);
    const key = 'dash_' + tab;
    sources[key] = () => response('sentinelOld');
    await render();
    assert.match($('#scoresBody').textContent, /sentinelOld/);
    sources[key] = () => response('updated');
    advance();
    await refreshIndex();
    assert.match($('#scoresBody').textContent, /updated/);
    sources[key] = () => response('returned');
    advance();
    await render();
    assert.match($('#scoresBody').textContent, /returned/);
    sources[key] = () => null;
    advance();
    await refreshIndex();
    assert.doesNotMatch($('#scoresBody').textContent, /returned/);
    sources[key] = () => response('retried');
    await $('#scoresBody [role=alert] button').onclick();
    assert.match($('#scoresBody').textContent, /retried/);
  });
}

test('an old request cannot replace a more recent cache entry or a different tab', async t => {
  const { sources, $, state, render } = desk(t, 'review');
  const review = id => ({ rules: [{ rid: id, status: 'proposed' }] });
  const slow = Promise.withResolvers();
  sources.dash_review = () => slow.promise;
  const old = render();
  sources.dash_review = () => review('current');
  await render();
  slow.resolve(review('superseded'));
  await old;
  await render();
  assert.match($('#scoresBody').textContent, /current/);
  state.tab = 'questions';
  const failed = Promise.withResolvers();
  sources.dash_questions = () => failed.promise;
  const pending = render();
  state.tab = 'trend';
  $('#scoresBody').textContent = 'different tab';
  failed.reject(new Error('offline'));
  await pending;
  assert.equal($('#scoresBody').textContent, 'different tab');
});

const { parseGeminiTrades, geminiProxy } = require('../../supabase/functions/_shared/gemini.ts');
const levels = (base = +seed.slice(-2)) =>
  'Entry ' + base + ' | Stop ' + (base - 1) + ' | Target ' + (base + 2);
const row = (id, status) => id + ' Long AAA/BBB Spot (0.5R) ' + levels() + ' | ' + status;

test('a partial card cannot acquire another instrument’s levels across a new or malformed ID', () => {
  const lead = '<p>P98 Long XXX/YYY (0.5R) no levels yet</p>';
  for (const title of ['S99 — Long AAA/BBB', 'P100: Long AAA/BBB', 'S99 | Long AAA/BBB']) {
    const cards = parseGeminiTrades(lead + '<p>' + title + ' (0.5R) ' + levels() + '</p>');
    assert.deepEqual(cards.map(x => x.pid), [title.split(/[ :]/)[0]]);
    assert.equal(cards[0].proxy, 'AAABBB=X');
  }
  for (const title of ['S99 | UNKNOWN', 'S99 Long ?']) {
    assert.deepEqual(parseGeminiTrades(lead + '<p>' + title + ' | ' + levels() + '</p>'), []);
  }
  const [held] = parseGeminiTrades(row('P98', 'OPEN') + ' S99 | UNKNOWN | WHY: other');
  assert.equal(held.thesis, null);
  const [linked] = parseGeminiTrades(row('P98', 'WHY: linked to S83 · KILL: break · PENDING'));
  assert.equal(linked.status, 'pending');
  assert.equal(linked.invalidation, 'break');
});

test('an explicit missed first-hour fill or void is never auto-filled on the edition date', () => {
  for (const status of ['MISSED at first-hour fill', 'VOID', 'PENDING FIRST-HOUR FILL · MISSED at first-hour fill']) {
    const [card] = parseGeminiTrades(row('P98', status), isoDay(0));
    assert.equal(card.status, status === 'VOID' ? 'void' : 'missed');
    assert.equal(card.filled, null);
    assert.equal(card.meta.filled_basis, null);
  }
  for (const status of ['PENDING FIRST-HOUR FILL · VOID IF late', 'OPEN — HOLD · missed earlier entry', 'OPEN · add-on MISSED']) {
    const [card] = parseGeminiTrades(row('P98', status), isoDay(0));
    assert.equal(card.status, status.split(' ')[0].toLowerCase());
    assert.equal(card.filled, status.startsWith('OPEN') ? isoDay(0) : null);
  }
});

test('a two-leg instrument or FX option never inherits the first underlying’s spot proxy', () => {
  for (const s of ['AAA/BBB put spread', 'AAA/BBB Option', 'AAA/BBB vs CCC/DDD (DDD=X)',
    'Fund (ABC) / SHORT Fund (DEF)', 'AAA/BBB 1M ' + seed.slice(-2) + '.00 Call']) {
    assert.equal(geminiProxy(s).proxy, null);
    const [card] = parseGeminiTrades('P98 · Long ' + s + ' ' + levels());
    assert.equal(card.proxy, null);
    assert.equal(card.meta.proxy_unmapped, true);
  }
  assert.equal(geminiProxy('AAA/BBB Spot (0.5R · long-vol)').proxy, 'AAABBB=X');
  assert.equal(geminiProxy('AAA/BBB (1M NDF)').proxy, 'AAABBB=X');
});

const { parseFeed } = require('../../supabase/functions/_shared/feeds.ts');
const { parseDigest } = require('../../supabase/functions/_shared/parse.ts');
const dayLabel = d => new Date(d).toLocaleDateString('en-GB', { dateStyle: 'medium', timeZone: 'UTC' });
const message = (subject, htmlBody) => ({
  id: 'synthetic', subject, htmlBody, date: new Date(+day - 3600000).toISOString(),
});

test('the automatic edition choice advances on same-day delivery but a manual choice and older date stick', async t => {
  const { sources, $, state, render, advance, refreshIndex } = desk(t, 'themes');
  state.model = 'gemini';
  const first = 'Neon', preferred = 'Carbon';
  let editions = [first];
  sources.dash_feed_index = () => [0, -1].map(k => ({ d: isoDay(k) }));
  sources.dash_feed = ({ p_d }) => editions.map(x => ({ family: 'takeaways', source: x.toLowerCase(), d: p_d,
    sections: [{ title: 'Edition', html: '<p>' + x + '</p>' }] }));
  await render();
  assert.match($('#feedBody').textContent, /Neon/);
  editions.push(preferred);
  advance();
  await refreshIndex();
  assert.match($('#feedBody').textContent, /Carbon/);
  $('#sourceSeg [data-src=neon]').click();
  advance();
  await refreshIndex();
  assert.match($('#feedBody').textContent, /Neon/);
  $('#feedPrev').click();
  advance();
  await refreshIndex();
  assert.equal($('#feedDate').value, isoDay(-1));
});

test('a browser that saved the removed Pre-London / Pre-NY choice falls back to Fable', t => {
  const { $, state, syncChrome } = desk(t, 'themes');
  assert.equal($('#modelSeg [data-model=intraday]'), null);
  state.model = 'intraday';
  syncChrome();
  assert.equal(state.model, 'fable');
  assert.ok($('#modelSeg [data-model=fable]').classList.contains('active'));
});

test('an empty selected day never renders an undefined source or a white panel', async t => {
  const { sources, $, render, advance, refreshIndex } = desk(t, 'substack');
  sources.dash_feed_index = () => [{ d: isoDay(0) }];
  sources.dash_feed = () => [];
  await render();
  assert.doesNotMatch($('#feedMeta').textContent, /undefined/);
  assert.match($('#feedBody').textContent, /Nothing for this date/);
  sources.dash_feed = () => [parseFeed(message('Email Digest ' + isoDay(0), '<h2>Noise</h2><p>omitted</p>'))];
  advance();
  await refreshIndex();
  assert.match($('#feedBody').textContent, /No displayable sections/);
  assert.doesNotMatch($('#feedBody').textContent, /omitted/);
});

test('a delayed click on old date controls cannot strand the new family on Loading', async t => {
  const { sources, $, state, render } = desk(t, 'youtube');
  const first = [{ d: isoDay(0) }, { d: isoDay(-1) }];
  sources.dash_feed_index = () => first;
  sources.dash_feed = ({ p_family }) => [{ source: 'opus', sections: [{ title: p_family, html: '' }] }];
  await render();
  const oldNext = $('#feedPrev').onclick;
  const deferred = Promise.withResolvers();
  sources.dash_feed_index = () => deferred.promise;
  state.tab = 'podcast';
  const pending = render();
  oldNext();
  deferred.resolve(first);
  await pending;
  assert.match($('#feedBody').textContent, /podcast/);
});

test('Themes shows the sanitized unnumbered section the parser preserved', async t => {
  const { sources, $, state, render } = desk(t, 'themes');
  const body = '<h2>THEMES</h2><p>Unnumbered example section with enough words to be saved.</p>';
  const digest = parseDigest(message('MACRO TAKEAWAYS [Fable] ' + dayLabel(day), body));
  assert.equal(digest.sections[0].key, 'themes_intro');
  state.index.digests.push({ model: digest.model, d: digest.d });
  sources.dash_digest = () => digest;
  await render();
  assert.match($('#themesBody').textContent, /Unnumbered example/);
});

test('daily linear chips and the headline respect the scorecard flat band and cancellation status', async t => {
  const { sources, $, render } = desk(t, 'trades');
  const band = +read('docs/weekly_review.md').match(/win is a card closed at \+([\d.]+)R/)[1];
  const results = [-band, -band / 2, 0, band / 2, band, null];
  const trades = [...results.map(result_r => ({ status: 'closed-view', result_r })),
    ...['missed', 'void', 'vetoed'].map(status => ({ status }))].map((x, pid) => ({
    model: 'fable', pid: 'X' + pid, tclass: 'tactical', ...x,
  }));
  sources.dash_trades = () => ({ trades });
  await render();
  const chipCount = name => Number($('[data-f="' + name + '"] span').textContent);
  assert.equal(chipCount('won'), results.filter(x => x >= band).length);
  assert.equal(chipCount('lost'), results.filter(x => x <= -band).length);
  assert.equal(chipCount('flat'), results.filter(x => x != null && Math.abs(x) < band).length);
  const first = $('#analytics .stat').textContent;
  assert.match(first, /1 win · 3 flat · 1 missed · 1 void · 1 vetoed · 1 no result/);
  assert.match($('#tradesBody').textContent, /hourly close/);
  assert.doesNotMatch($('#tradesBody').textContent, /official exits use daily closes/);
});

test('no flat band is silently imposed on the independent books', async t => {
  const { sources, $, state, render } = desk(t, 'trades');
  const half = +read('docs/weekly_review.md').match(/win is a card closed at \+([\d.]+)R/)[1] / 2;
  for (const [model, tclass, expected] of [
    ['gemini', 'tactical', [1, 1, 1]], ['gemini', 'structural', [1, 1, 1]],
    ['opus', 'macro', [1, 1, 1]], ['fable', 'convexity', [1, 1, 1]],
    ['opus', 'tactical', [0, 0, 3]],
  ]) {
    state.model = model;
    sources.dash_trades = () => ({ trades: [-half, 0, half].map((result_r, pid) => ({
      pid: 'X' + pid, model, tclass, status: 'closed-view', result_r,
    })) });
    await render();
    assert.deepEqual(['won', 'lost', 'flat'].map(k => Number($('[data-f=' + k + '] span')?.textContent || 0)),
      expected, model + ' ' + tclass);
    if (model === 'gemini') assert.match($('#tradesBody').textContent, /Pipeline Neon/);
    assert.doesNotMatch($('#tradesBody').textContent, /official exits use daily closes/);
  }
});

const { extractQuestions } = require('../../supabase/functions/_shared/questions.ts');

test('HTML entity variants preserve question direction, evidence and the explicit deadline', () => {
  const deadline = isoDay(25);
  const tag = '<span style="background-color:#fff0a0">[1] Q98 NET ↑ Example? · resolves ' + deadline +
    ' · Implied: unknown · ↑↑ item (policy · official) · ↓ item (data · print) · Priced: sample</span>';
  for (const html of [tag, tag.replaceAll('↑', '&#8593;').replaceAll('↓', '&#x2193;'),
    tag.replaceAll(' · ', '&nbsp;&middot;&nbsp;').replaceAll('↑', '&uarr;').replaceAll('↓', '&darr;')]) {
    const { moves } = extractQuestions(html, isoDay(0));
    assert.equal(moves.length, 1);
    const [m] = moves;
    assert.equal(m.net_val, 1);
    assert.deepEqual(m.evidence.map(e => e.val), [2, -1]);
    assert.equal(m.implied, 'unknown');
    assert.equal(m.priced, 'sample');
    assert.equal(m.resolves, deadline);
  }
});

test('the subject edition date wins over a later ISO reference and UTC delivery date', () => {
  const subject = 'Grok Bot — GROK FULL CONSOLIDATED — ' + dayLabel(day) + ' | prior ' + isoDay(-1);
  const fixture = message(subject, '<h2>Coverage</h2><p>test</p>');
  assert.notEqual(fixture.date.slice(0, 10), isoDay(0));
  assert.equal(parseFeed(fixture).d, isoDay(0));
  const digest = parseDigest(message('MACRO TAKEAWAYS [Opus] ' + isoDay(0) + ' | prior ' + dayLabel(isoDay(-1)), ''));
  assert.equal(digest.d, isoDay(0));
});

test('the weekly sleeve fallback carries its observation date and cannot use undated or future R', async t => {
  const { sources, $, render } = desk(t, 'trades');
  const r = 1 / 4;
  for (const d of [isoDay(-10), undefined, isoDay(1)]) {
    sources.dash_trades = () => ({ trades: [{ pid: 'X', tclass: 'macro', status: 'open',
      opened: isoDay(-12), marks: [{ d, r }] }] });
    await render();
    const text = $('#tradesBody tr.click').textContent;
    const totals = $('#analytics').textContent;
    if (d && d < isoDay(0)) {
      assert.ok(text.includes('weekly mark ' + d));
      assert.ok(totals.includes('weekly mark ' + d));
    } else {
      assert.ok(!text.includes(r.toFixed(2) + 'R'));
      assert.ok(!totals.includes(r.toFixed(2) + 'R'));
    }
  }
});

test('a rationale ending in a cited ID retains the actual status and cannot borrow another row', () => {
  for (const [word, expected] of [['PENDING','pending'],['CLOSED','closed-view'],['VOID','void'],['OPEN','open']]) {
    const [t] = parseGeminiTrades(row('P98', 'WHY: hedge for S83 · ' + word), isoDay(0));
    assert.equal(t.status, expected);
    assert.equal(t.thesis, 'hedge for S83');
    if (expected === 'pending' || expected === 'void') assert.equal(t.filled, null);
  }
  for (const [start,end] of [['<p>','</p>'],['<tr><td>','</td></tr>'],['','<br>']]) {
    const previous = start + 'P98 Long XXX/YYY (0.5R) no levels' + end;
    for (const title of ['S99 UNKNOWN','<b>S99</b><b>UNKNOWN</b>', '• S99 AAA/BBB']) {
      assert.deepEqual(parseGeminiTrades(previous + start + title + ' ' + levels() + end), []);
    }
  }
});

test('terminal status words in commentary do not override the explicit decision', () => {
  for (const field of ['WHY', 'KILL', 'THESIS', 'INVALIDATION']) {
    for (const word of ['MISSED', 'VOID']) {
      const [t] = parseGeminiTrades(row('P98', field + ': previous attempt ' + word + ' · OPEN'), isoDay(0));
      assert.equal(t.status, 'open');
      assert.equal(t.filled, isoDay(0));
    }
  }
  for (const status of ['MISSED: first-hour fill', 'MISSED - first-hour fill', 'Status: VOID']) {
    const [t] = parseGeminiTrades(row('P98', status), isoDay(0));
    assert.equal(t.status, status.startsWith('MISSED') ? 'missed' : 'void');
    assert.equal(t.filled, null);
  }
  const [table] = parseGeminiTrades('<tr><td>P98 Long AAA/BBB</td><td>' + levels() +
    '</td><td><b>MISSED</b> at first-hour fill</td></tr>', isoDay(0));
  assert.equal(table.status, 'missed');
});

test('the whole instrument header controls proxy eligibility, including alternate leg separators', () => {
  for (const instrument of ['AAA/BBB One-Touch', 'AAA/BBB 1M Risk Reversal', 'AAA/BBB Variance',
    'AAA/BBB Implied Volatility', 'AAA/BBB | Put Spread', 'AAA/BBB (AAABBB=X) · SHORT CCC/DDD',
    'Fund (ABC) / Fund (DEF)', 'Fund (ABC) / Fund (DEF) Ratio', 'Fund (ABC) hedged with SHORT Fund (DEF)']) {
    const [t] = parseGeminiTrades('P98 · Long ' + instrument + ' ' + levels());
    assert.equal(t.proxy, null, instrument);
    assert.equal(t.meta.proxy_unmapped, true);
  }
  for (const instrument of ['AAA/BBB (0.5R · long-vol)', 'AAA/BBB (short-vol)', 'AAA/BBB (1M NDF)',
    'AAA/BBB Spot | Size 0.5R · long-vol']) {
    const [t] = parseGeminiTrades('P98 · Long ' + instrument + ' ' + levels() + ' · WHY: option hedge');
    assert.equal(t.proxy, 'AAABBB=X', instrument);
  }
  const [fund] = parseGeminiTrades('P98 Long Example Fund ETF (ABC) ' + levels() + ' · WHY: pair spread');
  assert.equal(fund.proxy, 'ABC');
});

test('future, missing or invalid hourly timestamps do not show a live price, return or touch', async t => {
  const { sources, $, render, state } = desk(t, 'trades');
  const now = day.toISOString(), ahead = new Date(+day + 3600000).toISOString();
  const r = 1 / 4, label = r.toFixed(2) + 'R';
  const sample = (tclass, live) => ({ pid:'X', model:'fable', status:'open', tclass,
    opened:isoDay(-4), filled:isoDay(-3), live:{r, price:+seed.slice(-2), ...live} });
  state.open.add('fable-X');
  for (const [tclass,live] of [
    ['tactical',{as_of:ahead}], ['macro',{as_of:isoDay(0)}], ['tactical',{as_of:'invalid'}],
    ['convexity',{as_of:now,touched_at:ahead}], ['convexity',{as_of:now,touched_at:'invalid'}],
    ['convexity',{as_of:ahead,settled_px:+seed.slice(-2)}], ['tactical',{}],
  ]) {
    sources.dash_trades = () => ({ trades: [sample(tclass, live)] });
    await render();
    assert.ok(!$('#analytics').textContent.includes(label));
    assert.ok(!$('#tradesBody').textContent.includes(label));
    assert.match($('#tradesBody tr.click').textContent, /hourly mark excluded/i);
    assert.doesNotMatch($('#tradesBody').textContent, /NaN|[−-]\d+m ago|Since fill/);
  }
  for (const as_of of [now, now.replace('Z', '000+00:00'), isoDay(0) + 'T08:00:00+08:00']) {
    sources.dash_trades = () => ({ trades: [sample('tactical', {as_of})] });
    await render();
    assert.ok($('#analytics').textContent.includes(label));
    assert.ok($('#tradesBody tr.click').textContent.includes(label));
  }
  const prior = new Date(+day - 6 * 3600000).toISOString();
  for (const frozen of [{ touched_at: prior }, { settled_px:+seed.slice(-2) }]) {
    sources.dash_trades = () => ({ trades: [sample('convexity', {as_of:prior, ...frozen})] });
    await render();
    assert.ok($('#analytics').textContent.includes(label));
  }
});

test('only a valid sleeve observation after the fill can stand in for a bad hourly mark', async t => {
  const { sources, $, render } = desk(t, 'trades');
  const label = (1 / 4).toFixed(2) + 'R';
  for (const d of [isoDay(-4), isoDay(-1) + 'oops', isoDay(-1)]) {
    const sleeve = {pid:'X',model:'fable',tclass:'macro',status:'open',opened:isoDay(-5),filled:isoDay(-3),
      marks:[{d,r:1/4}],live:{r:1/2,as_of:new Date(+day + 3600000).toISOString()}};
    sources.dash_trades = () => ({trades:[sleeve]});
    await render();
    assert.equal($('#analytics').textContent.includes(label), d === isoDay(-1));
    assert.equal($('#tradesBody tr.click').textContent.includes(label), d === isoDay(-1));
    assert.ok(!$('#analytics').textContent.includes((1/2).toFixed(2)+'R'));
  }
});

test('unnumbered Themes remain owner-only even if the heading also mentions the odds board', async t => {
  const body = '<h2>THEMES · ODDS BOARD</h2><p>Example unnumbered material long enough to retain as a complete section.</p>'
    + '<p>Admin flags: discardedExample</p><p>Parent portal discardedExample</p>';
  const digest = parseDigest(message('MACRO TAKEAWAYS [Fable] ' + dayLabel(day), body));
  for (const mode of ['themes', 'th', 'all', '']) {
    const { sources, state, $, render } = desk(t, 'themes', mode);
    state.index.digests.push({ model: digest.model, d: digest.d });
    sources.dash_share_all = sources.dash_share_digest = sources.dash_digest = () => digest;
    await render();
    const text = $('#themesBody').textContent;
    assert.equal((text.match(/Example unnumbered/g) || []).length, mode ? 0 : 1);
    assert.ok(!text.includes('discardedExample'));
    assert.ok(text.includes('The last 24h'));
  }
});

test('a missing or impossible subject date cannot become a delivery-day or reference-day edition', () => {
  const impossible = isoDay(0).slice(0, -2) + '00';
  for (const ending of ['', impossible, impossible + ' | prior ' + dayLabel(day)]) {
    assert.equal(parseFeed(message('GROK FULL CONSOLIDATED — ' + ending, '')), null);
    assert.equal(parseDigest(message('MACRO TAKEAWAYS [Opus] ' + ending, '')), null);
  }
});
