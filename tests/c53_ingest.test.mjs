// node --test tests/c53_ingest.test.mjs (Node 24, offline)
// Invented units, labels and dates. TODO tests run and state the desired invariant.
// Paired passing tests pin the observed behaviour until each fault is addressed.
import assert from 'node:assert/strict';
import { AsyncLocalStorage } from 'node:async_hooks';
import { registerHooks } from 'node:module';
import { test } from 'node:test';
import { parseGeminiTrades } from '../supabase/functions/_shared/gemini.ts';
import { parseTradeBook } from '../supabase/functions/_shared/parse.ts';

const first = [
  'SECTION TRADES',
  '## P9901 — toy marble',
  'META: open · proxy MARBLE · long · entry 10 · stop 9 · target 13',
];
function adjacent(heading) {
  const text = [...first, heading, 'META: pending · proxy CUBE · short · entry 80 · stop 84 · target 72'];
  return parseTradeBook(text.join('\n')).trades.map(t => [t.pid, t.proxy, t.entry, t.stop, t.target]);
}

test('two adjacent cards keep their own levels in the printed order', () => {
  assert.deepEqual(adjacent('## P9902 — toy cube'), [
    ['P9901', 'MARBLE', 10, 9, 13], ['P9902', 'CUBE', 80, 84, 72],
  ]);
});

test('today an extra heading mark assigns the second set of levels to the first ID', () => {
  assert.deepEqual(adjacent('### P9902 — toy cube'), [['P9901', 'CUBE', 80, 84, 72]]);
});

test.todo('a malformed second heading must never change the first card’s levels', () => {
  assert.deepEqual(adjacent('### P9902 — toy cube')[0], ['P9901', 'MARBLE', 10, 9, 13]);
});

function forward(label) {
  const [card] = parseGeminiTrades(
    'P9910 LONG AAA/BBB ' + label + ' | Entry 100 (Spot ref 99) | Stop 98 | Target 104 | OPEN',
  );
  return [card.meta.gemini_forward, card.meta.spot_ref, card.entry, card.stop, card.target];
}

test('today the same forward shifts to spot only with the first label layout', () => {
  assert.deepEqual(forward('(3M NDF)'), [true, 99, 99, 97, 103]);
  assert.deepEqual(forward('| 3M NDF'), [true, 99, 100, 98, 104]);
});

test.todo('a forward label after a separator should still shift all three levels by the printed basis', () => {
  assert.deepEqual(forward('| 3M NDF'), [true, 99, 99, 97, 103]);
});

// Let the actual handler construct each operation. The driver only records tagged
// template calls and supplies scripted read replies. No query is executed. A
// rejected callback is observable here, persistence and rollback need a real DB.
const context = new AsyncLocalStorage();
const lock = "select pg_advisory_xact_lock(hashtext('dash.ingest_book_digest'))";
function driver(parts) {
  const text = parts.join('?');
  assert.match(text, /^select value from dash\.config/); // no write outside begin
  if (text.includes('private_terms')) return [{value: {scrub: 'TOY_HIDE', drop: 'TOY_HIDE'}}];
  assert.match(text, /ingest_token/);
  return [{value: true}];
}

driver.begin = async work => {
  const {txs, winner, ledger, held, stored, fail, stopped} = context.getStore();
  const trace = {calls: [], completed: false};
  txs.push(trace);
  function tag(parts, ...values) {
    if (!Array.isArray(parts)) return parts; // row constructor
    const text = parts.join('?').replace(/\s+/g, ' ').trim();
    trace.calls.push({text, values});
    if (fail?.(text, txs.length)) throw new Error('injected child failure');
    if (text === lock) return [];
    if (text.startsWith('select jsonb_array_length(themes) > 0')) return stored ? [stored] : [];
    if (text.startsWith('select exists (select 1 from dash.config where key = \'trade_upkeep_stopped\')')) return [{off: !!stopped}];
    if (text.startsWith('select gmail_id from dash.digests')) return [{gmail_id: winner}];
    if (text.startsWith('select count(*)::int n from dash.tested')) return [{n: ledger}];
    if (text.startsWith('select updated from dash.book_state')) return held ? [{updated: held}] : [];
    assert.match(text, /^(insert into|delete from|update) dash\./);
    return [];
  }
  tag.json = value => value;
  const result = await work(tag);
  trace.completed = true;
  return result;
};

// Intercept just the database import. Deno.serve captures the callback without
// opening a socket and the fake environment passes the driver directly.
let handler;
const hooks = registerHooks({
  resolve(name, info, next) {
    if (name === 'npm:postgres@3.4.4') {
      return {url: 'data:text/javascript,export default injected => injected', shortCircuit: true};
    }
    return next(name, info);
  },
});
const previous = Object.getOwnPropertyDescriptor(globalThis, 'Deno');
try {
  globalThis.Deno = {env: {get: () => driver}, serve: fn => { handler = fn; }};
  await import('../supabase/functions/dash-ingest/index.ts');
} finally {
  hooks.deregister();
  if (previous) Object.defineProperty(globalThis, 'Deno', previous);
  else delete globalThis.Deno;
}

async function post(kind, data, options = {}) {
  const txs = [];
  const response = await context.run({txs, winner: 'toy-new', ledger: 0, ...options}, () =>
    handler({json: async () => ({kind, data, token: true, fileId: 'toy-box'})}));
  const body = await response.json();
  assert.equal(response.status, options.fail ? 500 : 200, JSON.stringify(body));
  assert.equal(body.ok, !options.fail);
  if (options.fail) assert.match(body.error, /injected child failure/);
  for (const tx of txs) assert.equal(tx.calls[0]?.text, lock);
  return txs;
}
const writes = tx => tx.calls.filter(c => !c.text.startsWith('select '));
const operations = tx => writes(tx).map(c => c.text.match(/^(.+? dash\.\w+)/)[1]);
const inserts = (tx, table) => tx.calls.filter(c => c.text.startsWith('insert into dash.' + table + ' '));
const row = (tx, table) => inserts(tx, table)[0].values[0];
const thread = (messages, options) => post('gmail_thread', {messages}, options);

const newest = {
  id: 'toy-new', subject: 'MACRO TAKEAWAYS [Opus] 2098-01-02', date: '2098-01-01T16:00:59Z',
  htmlBody: '<p>built 00:00 SGT</p><h2>60 SECONDS</h2><ul><li>toy</li></ul>' +
    '<h2>TRADE BOOK</h2><p>long toy marble · MARBLE → not carded: demo</p>' +
    '<h2>ADMIN FLAGS</h2><p>TOY_HIDE</p>',
};
const older = {...newest, id: 'toy-old', date: '2098-01-01T15:58:00Z'};

test('a late copy and a duplicate see the current ID before changing child rows', async () => {
  const [fresh, late, replay] = await thread([newest, older, newest]);
  assert.deepEqual([fresh.completed, late.completed, replay.completed], [true, true, true]);
  const [raw, parent] = writes(fresh);
  assert.match(raw.text, /on conflict \(kind, source_id\) do update/);
  assert.doesNotMatch(raw.values[3].htmlBody, /ADMIN FLAGS|TOY_HIDE/);
  assert.deepEqual(parent.values.slice(0,6), ['opus', '2098-01-02', newest.subject, newest.id, newest.date, '00:00']);
  assert.deepEqual(parent.values[7], ['toy']);
  assert.equal(row(fresh, 'tested').idea, 'long toy marble');
  assert.equal(row(fresh, 'tested').source, 'email');
  assert.deepEqual(operations(fresh), [
    'insert into dash.raw', 'insert into dash.digests', 'delete from dash.tested', 'insert into dash.tested',
    'delete from dash.q_moves', 'delete from dash.q_events', 'delete from dash.q_scorecard',
  ]);
  assert.deepEqual(operations(late), ['insert into dash.raw', 'insert into dash.digests']);
  assert.match(inserts(late, 'digests')[0].text,
    /where excluded\.sent_at >= dash\.digests\.sent_at or dash\.digests\.gmail_id = excluded\.gmail_id/);
  assert.deepEqual(replay.calls, fresh.calls);
});

test('ledger lines take priority over the current email, including on an HTML-only copy', async () => {
  const {htmlBody: html, ...base} = newest;
  const [tx] = await thread([{...base, html}], {ledger: 1});
  assert.match(inserts(tx, 'raw')[0].values[3].htmlBody, /^<p>built/);
  assert.deepEqual(operations(tx), ['insert into dash.raw', 'insert into dash.digests',
    'delete from dash.q_moves', 'delete from dash.q_events', 'delete from dash.q_scorecard']);
});

test('a split tail, impossible date, missing edition and empty list offer no writes', async () => {
  const txs = await thread([
    {...newest, subject: newest.subject + ' part 2 of 2'},
    {...newest, subject: newest.subject.replace('01-02', '02-30')},
    {...newest, subject: 'MACRO TAKEAWAYS [Opus]'},
  ]);
  assert.deepEqual(txs.map(operations), [[], [], []]);
  assert.deepEqual(await thread([]), []);
});

const empty = {...newest, htmlBody: ''};
test('an empty body must not replace a complete edition or clear its children', async () => {
  const [, tx] = await thread([newest, empty], {stored: {full: false, size: 9000, filled: true}});
  assert.deepEqual(operations(tx), ['insert into dash.raw']);
});

test('a shorter mail without themes never replaces an edition that has them', async () => {
  const [tx] = await thread([newest], {stored: {full: true, size: 9000, filled: true}});
  assert.deepEqual(operations(tx), ['insert into dash.raw']);
});

test('a longer mail without parsed themes still replaces a short edition', async () => {
  const [tx] = await thread([newest], {stored: {full: true, size: 5, filled: true}});
  assert.equal(inserts(tx, 'digests').length, 1);
});

test('a mail without themes still updates a day that has none', async () => {
  const [tx] = await thread([newest], {stored: {full: false, size: 9000, filled: true}});
  assert.equal(inserts(tx, 'digests').length, 1);
});

test('an edition with themes replaces the stored one as before', async () => {
  const full = {...newest, htmlBody: '<h2>THEMES</h2><h3>1. Toy theme</h3><p>toy</p>' + newest.htmlBody};
  const [tx] = await thread([full], {stored: {full: true, size: 9000, filled: true}});
  assert.ok(inserts(tx, 'digests')[0].values[8].length > 0, 'fixture must parse to a theme');
});

test('a child failure rejects only its own transaction and stops the rest of the batch', async () => {
  const txs = await thread([newest, newest, older], {
    fail: (text, n) => n === 2 && text.startsWith('insert into dash.tested'),
  });
  assert.deepEqual(txs.map(t => t.completed), [true, false]);
  assert.deepEqual(operations(txs[1]), [
    'insert into dash.raw', 'insert into dash.digests', 'delete from dash.tested', 'insert into dash.tested',
  ]);
});

const stamp = '2098-01-02 10:00 SGT';
function book(time, cards = first) {
  return ['[Opus] toy drawer', time && 'Last updated: ' + time, ...cards,
    '- 2098-01-01 · mark 11 · demo · +1R', 'SECTION LOG', '- 2098-01-01 · P9901 · opened toy'].join('\n');
}

test('a dated book writes one card, a mark and a log, preserving a missing field as null', async () => {
  const [tx] = await post('trade_book', {fileContent: book(stamp)});
  assert.deepEqual(operations(tx), ['insert into dash.raw', 'insert into dash.book_state',
    'insert into dash.trades', 'insert into dash.trade_marks', 'insert into dash.trade_log']);
  const card = row(tx, 'trades');
  assert.deepEqual([card.pid, card.proxy, card.entry, card.opened, card.filled], ['P9901','MARBLE',10,'2098-01-01',null]);
  assert.equal(Object.hasOwn(card.meta, 'size'), false);
  assert.equal(row(tx, 'trade_marks').r, 1);
  assert.equal(inserts(tx, 'raw')[0].values[2], 'toy-box|' + stamp);
});

test('an older or undated book can add history but cannot replace the dated header or levels', async () => {
  const [now] = await post('trade_book', book(stamp));
  const held = inserts(now, 'book_state')[0].values[1];
  assert.equal(held, stamp);
  for (const time of ['2098-01-02 9:59 SGT', '2098-01-01 23:59 SGT', '']) {
    const [late] = await post('trade_book', book(time), {held});
    assert.deepEqual(operations(late), ['insert into dash.raw', 'insert into dash.trade_marks', 'insert into dash.trade_log']);
    for (const call of writes(late).slice(1)) assert.match(call.text, /on conflict .*do nothing/);
  }
});

test('book day follows Singapore midnight across the winter and summer New York boundaries', async t => {
  let instant;
  t.mock.method(Date, 'now', () => Date.parse(instant));
  for (const [clock, day] of [
    ['2098-01-01T15:59:59Z', '2098-01-01'], ['2098-01-01T16:00:00Z', '2098-01-02'],
    ['2098-01-01T23:59:59-05:00', '2098-01-02'], ['2098-01-02T00:00:00-05:00', '2098-01-02'],
    ['2098-07-01T23:59:59-04:00', '2098-07-02'], ['2098-07-02T00:00:00-04:00', '2098-07-02'],
  ]) {
    instant = clock;
    const [tx] = await post('trade_book', book(stamp));
    const card = row(tx, 'trades');
    assert.deepEqual([inserts(tx, 'raw')[0].values[1], card.first_seen, card.last_seen], [day,day,day], clock);
  }
});

test('a failure after the book header aborts before marks or log lines', async () => {
  const [tx] = await post('trade_book', book(stamp), {fail: text => text.startsWith('insert into dash.trades ')});
  assert.equal(tx.completed, false);
  assert.deepEqual(operations(tx), ['insert into dash.raw', 'insert into dash.book_state', 'insert into dash.trades']);
});

test('a log before its card still dates the opening and a stray field before the heading is ignored', () => {
  const source = ['SECTION LOG', '- 2098-01-01 · P9901 · opened toy',
    'SECTION TRADES', 'META: pending · entry 777', first[1], 'META: open · entry 10'];
  const {trades} = parseTradeBook(source.join('\n'));
  assert.deepEqual(trades.map(t => [t.pid, t.opened, t.entry, t.stop]), [['P9901', '2098-01-01', 10, null]]);
});

test('a cut-off first card cannot borrow the next card’s stop, even across table cells', () => {
  const html = '<table><tr><td>P9911 SHORT AAA/BBB</td><td>Entry 7</td></tr>' +
    '<tr><td>P9912 SHORT CCC/DDD</td><td>Entry 8 | Stop 9 | Target 6 | OPEN</td></tr></table>';
  assert.deepEqual(parseGeminiTrades(html).map(t => [t.pid, t.entry, t.stop, t.target]), [['P9912',8,9,6]]);
});

test('a complete replacement without a trade block clears only the email lines for its day', async () => {
  const [tx] = await thread([{...newest, htmlBody: '<h2>60 SECONDS</h2><p>toy</p>'}]);
  const clear = writes(tx)[2];
  assert.match(clear.text, /^delete from dash\.tested where model = \? and d = \? and source = 'email'$/);
  assert.deepEqual(clear.values, ['opus', '2098-01-02']);
  assert.equal(inserts(tx, 'tested').length, 0);
});

const edition = {
  ...newest, subject: 'MACRO TAKEAWAYS [Pipeline] 2098-01-02',
  htmlBody: '<h2>TRADE BOOK</h2><p>P9910 LONG AAA/BBB | 3M NDF | ' +
    'Entry 100 (Spot ref 99) | Stop 98 | Target 104 | OPEN | WHY: toy</p>',
};

test('the wrong levels in both parser examples reach the actual write boundary', async () => {
  const bad = [...first, '### P9902 — toy cube', 'META: pending · proxy CUBE · short · entry 80 · stop 84 · target 72'];
  const [ledger] = await post('trade_book', book(stamp, bad));
  const a = row(ledger, 'trades');
  assert.deepEqual([a.pid, a.proxy, a.entry, a.stop, a.target], ['P9901','CUBE',80,84,72]);
  const [feed] = await thread([edition]);
  const b = row(feed, 'trades');
  assert.deepEqual([b.meta.gemini_forward, b.meta.spot_ref, b.entry, b.stop, b.target], [true,99,100,98,104]);
});

test('with trade upkeep stopped an edition is stored but no trade or book row is written', async () => {
  const [tx] = await thread([edition], {stopped: true});
  assert.deepEqual(operations(tx), ['insert into dash.raw', 'insert into dash.feeds']);
});

async function replayFeed(date) {
  const [latest] = await thread([edition]);
  const held = inserts(latest, 'book_state')[0].values[0];
  assert.equal(held, '2098-01-02 00:00 SGT');
  assert.equal(row(latest, 'trades').status, 'open');
  const htmlBody = edition.htmlBody.replace('| OPEN |', '| CLOSED |');
  const [replay] = await thread([{...edition, id: 'toy-old', date, htmlBody}], {held});
  return replay;
}

test('a feed one minute older can add unseen IDs only, but a delay inside the same minute is lost', async () => {
  const prior = await replayFeed('2098-01-01T15:59:59Z');
  assert.match(inserts(prior, 'trades')[0].text, /on conflict \(model, pid\) do nothing/);
  assert.deepEqual(operations(prior), ['insert into dash.raw', 'insert into dash.feeds', 'insert into dash.trades']);
  const earlier = await replayFeed('2098-01-01T16:00:01Z');
  assert.equal(row(earlier, 'trades').status, 'closed-view');
  assert.match(inserts(earlier, 'trades')[0].text, /do update set/);
  assert.equal(inserts(earlier, 'book_state').length, 1);
});

test.todo('an older feed in the same minute must not update known cards or the current book', async () => {
  const earlier = await replayFeed('2098-01-01T16:00:01Z');
  assert.equal(inserts(earlier, 'trades')[0].text.includes('do nothing'), true);
  assert.equal(inserts(earlier, 'book_state').length, 0);
});

test('each outgoing row keeps its own thesis and leaves absent optional text empty', async () => {
  const cards = [
    ...first, 'THESIS: toy rolls', 'INVALIDATION: toy stops', 'STRUCTURE: round',
    '## P9902 — toy cube', 'META: pending · proxy CUBE · short · entry 80 · stop 84 · target 72',
    'THESIS: toy stacks',
  ];
  const [tx] = await post('trade_book', book(stamp, cards));
  assert.deepEqual(inserts(tx, 'trades').map(({values: [t]}) =>
    [t.pid, t.thesis, t.invalidation, t.structure]), [
    ['P9901', 'toy rolls', 'toy stops', 'round'],
    ['P9902', 'toy stacks', null, null],
  ]);
});
