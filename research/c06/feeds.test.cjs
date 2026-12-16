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

function desk(t, tab) {
  const { window: w } = new JSDOM(read('site/index.html'), {
    url: 'https://example.invalid/', runScripts: 'outside-only', pretendToBeVisual: true,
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
