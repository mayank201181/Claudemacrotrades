// Gemini editions through dash-ingest against a throwaway local PostgreSQL (made-up levels). Skipped unless PG_TEST_URL is set.
// Run: PG_TEST_URL=postgres://postgres@localhost:5433/postgres deno test -A --no-check supabase/functions/dash-ingest/gemini_db.test.ts
import postgres from 'npm:postgres@3.4.4';

const url = Deno.env.get('PG_TEST_URL');
const SCHEMA = `drop schema if exists dash cascade; create schema dash;
create table dash.config (key text primary key, value jsonb not null);
create table dash.raw (id bigserial primary key, kind text not null, model text, d date, source_id text, received_at timestamptz not null default now(), payload jsonb not null, unique (kind, source_id));
create table dash.feeds (gmail_id text primary key, family text not null check (family in ('youtube','podcast','grok','substack','takeaways','intraday','deepdive')), source text, d date, subject text,
  sent_at timestamptz, intro text, sections jsonb, stances text, parsed_at timestamptz);
create table dash.trades (model text not null, pid text not null, title text, status text, asset_class text, direction smallint, tclass text, proxy text, opened text,
  filled text, closed text, ref numeric, entry numeric, stop numeric, target numeric, rr numeric, p numeric, p0 numeric, ev numeric, result_r numeric, exit_reason text,
  review text, thesis text, invalidation text, structure text, meta jsonb not null default '{}', first_seen date, last_seen date, updated_at timestamptz default now(), primary key (model, pid));
create table dash.live_marks (model text, pid text, r numeric, as_of timestamptz, price numeric, primary key (model, pid));
create table dash.book_state (model text primary key, updated text, scorecard text, rules text, ingested_at timestamptz not null default now());
insert into dash.config values ('ingest_token', '"t0k"'), ('private_terms', '{"scrub": "zzqqnomatch", "drop": "zzqqnomatch"}');`;

const H = (t: string) => `<div style="font-weight:800">${t}</div>`;
const edition = (lines: string) => `${H('1. TRADE BOOK [Gemini]')}<div>${lines}</div>${H('2. THE LAST 24H IN 60 SECONDS')}<div>x</div>${H('3. THEMES')}<div>y</div>`;
const msg = (id: string, day: string, date: string, lines: string, tag = 'Carbon') =>
  ({ id, subject: `MACRO TAKEAWAYS [Gemini] — ${day} Nov 2026 [${tag}]`, date, htmlBody: edition(lines) });
const P1 = 'P51: Short ABC Size: 1.0R | Opened: 2026-11-20 | Entry: $50.00 | Stop: $51.00 | Target: $47.00 | OPEN — HOLD';
const S1 = 'S21: Long USD/XYZ 3M NDF (0.5R, opened 2026-11-21) Entry: 100.00 (Spot ref 99.00) | Fri wStop: 96.00 | Target: 110.00 | HOLD';

Deno.test({ name: 'gemini editions against local PostgreSQL', ignore: !url, sanitizeOps: false, sanitizeResources: false, fn: async () => {
  const db = postgres(url!, { max: 1, onnotice: () => {} });
  await db.unsafe(SCHEMA);
  Deno.env.set('SUPABASE_DB_URL', url!);
  let handler: ((r: Request) => Promise<Response>) | null = null;
  // deno-lint-ignore no-explicit-any
  (Deno as any).serve = (h: (r: Request) => Promise<Response>) => { handler = h; return { finished: Promise.resolve(), shutdown() {} }; };
  await import('./index.ts');
  const post = async (body: unknown) => (await handler!(new Request('http://x', { method: 'POST', body: JSON.stringify({ token: 't0k', ...body as object }) }))).json();
  const ok = (c: boolean, m: string) => { if (!c) throw new Error(m); };
  const trade = async (pid: string) => (await db`select * from dash.trades where model = 'gemini' and pid = ${pid}`)[0];

  let r = await post({ kind: 'gmail_thread', data: { messages: [msg('c25', '25', '2026-11-24T23:40:00Z', `${P1} ${S1}`)] } });
  ok(r.ok, JSON.stringify(r));
  ok((await db`select count(*)::int n from dash.feeds where family = 'takeaways' and source = 'carbon'`)[0].n === 1, 'feed row stored');
  const s = await trade('S21');
  ok(Number(s.entry) === 99 && Number(s.stop) === 95 && Number(s.target) === 109 && s.proxy === 'XYZ=X' && s.status === 'open', `S21 shifted to spot: ${JSON.stringify(s)}`);
  ok((await db`select updated from dash.book_state where model = 'gemini'`)[0].updated === '2026-11-25 07:40 SGT', 'book stamp in SGT');

  // Neon and Pipeline Neon never write the book.
  r = await post({ kind: 'gmail_thread', data: { messages: [msg('n26', '26', '2026-11-25T23:05:00Z', 'P52: Long DEF Entry: 1.00 | Stop: 0.90 | Target: 1.20', 'Neon')] } });
  ok(r.ok && !(await trade('P52')), 'Neon wrote no trade');

  // A newer Carbon closes P51; an older copy cannot reopen it; a trade unlisted for 3+ days closes as dropped at our mark.
  await db`insert into dash.live_marks values ('gemini', 'S21', 0.4, '2026-11-29T00:00:00Z')`;
  r = await post({ kind: 'gmail_thread', data: { messages: [msg('c26', '26', '2026-11-25T23:40:00Z', P1.replace('OPEN — HOLD', 'CLOSED — TARGET HIT'))] } });
  ok((await trade('P51')).status === 'closed-view', 'P51 closed');
  r = await post({ kind: 'gmail_thread', data: { messages: [msg('c25b', '25', '2026-11-24T23:50:00Z', `${P1} P53: Long GHI Entry: 2.00 | Stop: 1.80 | Target: 2.40`)] } });
  ok((await trade('P51')).status === 'closed-view', 'older copy did not reopen P51');
  ok((await trade('P53'))?.status === 'open', 'older copy may add a trade not yet known');
  ok((await trade('S21')).status === 'open', 'S21 listed 25 Nov, not yet dropped');
  r = await post({ kind: 'gmail_thread', data: { messages: [msg('c29', '29', '2026-11-28T23:40:00Z', P1)] } });
  const s2 = await trade('S21');
  ok(s2.status === 'closed-view' && Number(s2.result_r) === 0.4 && s2.closed === '2026-11-29', `S21 dropped at our mark: ${JSON.stringify(s2)}`);
  ok((await trade('P51')).status === 'closed-view', 'a closed trade stays closed when printed again');

  // 9 Dec 2026 review (NOT yet run: needs deno and PG_TEST_URL). A card printed closed has no result; a pending card
  // has no fill and is promoted, filled on the edition date, by the edition that prints it OPEN; a held fill stands.
  const p51 = await trade('P51');
  ok(p51.result_r === null && /no exit price/.test(p51.meta.close_basis ?? ''), `P51 closed with no result: ${JSON.stringify(p51)}`);
  const P4 = 'P54: Long USD/XYZ Entry: 10.00 | Stop: 9.00 | Target: 12.00 |';
  r = await post({ kind: 'gmail_thread', data: { messages: [msg('c30', '30', '2026-11-29T23:40:00Z', `${P1} ${P4} PENDING`)] } });
  let p54 = await trade('P54');
  ok(p54.status === 'pending' && p54.filled === null && p54.closed === null && Number(p54.rr) === 2 && !('filled_basis' in p54.meta), `P54 pending: ${JSON.stringify(p54)}`);
  r = await post({ kind: 'gmail_thread', data: { messages: [msg('c30b', '30', '2026-11-29T23:50:00Z', `${P1} ${P4} OPEN — NEW`)] } });
  p54 = await trade('P54');
  ok(p54.status === 'open' && p54.filled === '2026-11-30' && p54.meta.filled_basis === 'edition date', `P54 promoted: ${JSON.stringify(p54)}`);
  r = await post({ kind: 'gmail_thread', data: { messages: [msg('c30c', '30', '2026-11-29T23:55:00Z', `${P1} ${P4.replace('Entry:', '(opened 2026-11-12) Entry:')} OPEN — HOLD`)] } });
  ok((await trade('P54')).filled === '2026-11-30', 'a held fill is never replaced');
  // 14 Dec 2026: a card pending its first-hour fill opens at the fill, not at the ref it was decided on.
  const P5 = 'P55: Short USD/XYZ Entry: 20.00 | Stop: 21.00 | Target: 18.00 |';
  r = await post({ kind: 'gmail_thread', data: { messages: [msg('c30d', '30', '2026-11-30T00:00:00Z', `${P1} ${P5} PENDING FIRST-HOUR FILL`)] } });
  let p55 = await trade('P55');
  ok(p55.status === 'pending' && Number(p55.ref) === 20 && p55.filled === null, `P55 pending: ${JSON.stringify(p55)}`);
  r = await post({ kind: 'gmail_thread', data: { messages: [msg('c30e', '30', '2026-11-30T00:10:00Z', `${P1} ${P5.replace('Entry: 20.00', '(opened 2026-11-30 07:00 SGT) Entry: 19.90')} OPEN`)] } });
  p55 = await trade('P55');
  ok(p55.status === 'open' && Number(p55.entry) === 19.9 && Number(p55.ref) === 20 && p55.filled === '2026-11-30 07:00 SGT' && Number(p55.rr) === 1.73, `P55 filled at the first-hour close: ${JSON.stringify(p55)}`);
  r = await post({ kind: 'gmail_thread', data: { messages: [msg('c30f', '30', '2026-11-30T00:20:00Z', `${P1} ${P5.replace('Entry: 20.00', '(opened 2026-11-30 07:00 SGT) Entry: 19.95')} OPEN`)] } });
  ok(Number((await trade('P55')).entry) === 19.9, 'an open card keeps its fill');

  // 22 Dec 2026: new Gemini trades are paused and the open ones run off. A trade waiting for its first-hour exit stays
  // open; the edition that prints the price closes it there, before a row that repeats the old levels can close it blank.
  const P6 = 'P56: Long USD/XYZ (0.5R, opened 2026-11-27) Entry: 10.00 | Stop: 9.00 | Target: 12.00 |';
  const dec = (id: string, day: string, date: string, lines: string) => ({ ...msg(id, day, date, lines), subject: `MACRO TAKEAWAYS [Gemini] — ${day} Dec 2026 [Carbon]` });
  await post({ kind: 'gmail_thread', data: { messages: [dec('d01', '1', '2026-11-30T23:40:00Z', `${P1} ${P6} OPEN — HOLD`)] } });
  await post({ kind: 'gmail_thread', data: { messages: [dec('d02', '2', '2026-12-01T23:40:00Z', `${P1} ${P6} PENDING FIRST-HOUR EXIT`)] } });
  let p56 = await trade('P56');
  ok(p56.status === 'open' && p56.closed === null && p56.filled === '2026-11-27', `P56 waits to exit, still open: ${JSON.stringify(p56)}`);
  r = await post({ kind: 'gmail_thread', data: { messages: [dec('d03', '3', '2026-12-02T23:40:00Z', `${P1} P56 Long USD/XYZ exited at 10.40 (+0.90R/+0.45R, W). ${P4} OPEN`)] } });
  ok(/P56: exit 10.4 gives 0.4R, Gemini prints 0.9R/.test(JSON.stringify(r)) && (await trade('P56')).status === 'open', `an exit that contradicts its printed R is refused: ${JSON.stringify(r)}`);
  // A close is final, so prose that says "exited" while the table still lists the trade open waits for the next edition.
  r = await post({ kind: 'gmail_thread', data: { messages: [dec('d02d', '3', '2026-12-02T23:35:00Z', `${P1} P56 Long USD/XYZ exited at 10.40 (+0.40R). ${P6} OPEN — HOLD`)] } });
  ok(/P56: exit printed, but the same edition also lists it as live/.test(JSON.stringify(r)) && (await trade('P56')).status === 'open', `an edition of two minds closes nothing: ${JSON.stringify(r)}`);
  await post({ kind: 'gmail_thread', data: { messages: [dec('d02e', '3', '2026-12-02T23:38:00Z', `${P1} P56: Long USD/XYZ Entry 10.00 | Exit 10.40 (+0.40R, Wed 2 Dec) | Stop 9.00 | Target 12.00 ${P6} OPEN — HOLD`)] } });
  ok((await trade('P56')).status === 'open', 'nor when the exit row comes first');
  // The same misprint as a whole row: the row is not taken as a close without a price either.
  r = await post({ kind: 'gmail_thread', data: { messages: [dec('d03a', '3', '2026-12-02T23:45:00Z', `${P1} P56: Long USD/XYZ Entry 10.00 | Exit 10.40 (+0.90R, Wed 2 Dec) | Stop 9.00 | Target 12.00 ${P4} OPEN`)] } });
  p56 = await trade('P56');
  ok(p56.status === 'open' && p56.closed === null && p56.exit_reason === null && !('close_basis' in p56.meta), `a refused row leaves the trade open: ${JSON.stringify(p56)}`);
  r = await post({ kind: 'gmail_thread', data: { messages: [dec('d03b', '3', '2026-12-02T23:50:00Z', `${P1} P56 · LONG USD/XYZ · 0.5R · CLOSED 2026-12-02 · Entry 10.00 · Exit 10.40 (+0.40R) · Stop 9.00 · Target 12.00 ${P4} OPEN`)] } });
  p56 = await trade('P56');
  ok(p56.status === 'closed-view' && Number(p56.result_r) === 0.4 && p56.closed === '2026-12-02' && p56.exit_reason === 'view' && Number(p56.meta.exit_px) === 10.4 && /exit price printed/.test(p56.meta.close_basis),
    `P56 closed at its printed exit: ${JSON.stringify(p56)}`);
  ok(/closed at the printed exit P56 0.4R/.test(JSON.stringify(r)), JSON.stringify(r));
  // A card printed closed without a price gets it from a later line, and the last trade can close in an edition with no cards.
  r = await post({ kind: 'gmail_thread', data: { messages: [dec('d04', '4', '2026-12-03T23:40:00Z', 'P51 Short ABC exited at 47.00 (+3.00R, W)')] } });
  const p51b = await trade('P51');
  ok(p51b.status === 'closed-target' && Number(p51b.result_r) === 3 && p51b.closed === '2026-12-03', `P51 settled by a later line: ${JSON.stringify(p51b)} ${JSON.stringify(r)}`);
  // An older edition posted again settles a trade still held open; an unlisted trade waiting to exit is never voided.
  await db`insert into dash.trades (model, pid, title, status, direction, entry, stop, target, opened, filled, meta, first_seen, last_seen) values
    ('gemini', 'P57', 'x', 'pending', 1, 10, 9, 12, '2026-11-20', '2026-11-20', '{"last_listed": "2026-11-28"}', '2026-11-20', '2026-11-28'),
    ('gemini', 'P58', 'x', 'pending', 1, 10, 9, 12, '2026-11-20', '2026-11-20', '{"last_listed": "2026-11-28"}', '2026-11-20', '2026-11-28'),
    ('gemini', 'P59', 'x', 'pending', 1, 10, 9, 12, '2026-11-20', null, '{"last_listed": "2026-11-28"}', '2026-11-20', '2026-11-28')`;
  await post({ kind: 'gmail_thread', data: { messages: [dec('d02c', '2', '2026-12-02T00:10:00Z', `${P1} P57 Long USD/XYZ exited at 9.50 (-0.50R)`)] } });
  const p57 = await trade('P57');
  ok(p57.status === 'closed-view' && Number(p57.result_r) === -0.5 && p57.closed === '2026-12-01', `P57 settled by an older edition: ${JSON.stringify(p57)}`);
  await db`insert into dash.live_marks (model, pid, r, as_of) values ('gemini', 'P58', 0.3, '2026-12-04T21:00:00Z')`;
  await post({ kind: 'gmail_thread', data: { messages: [dec('d05', '5', '2026-12-04T23:40:00Z', `${P4} OPEN`)] } });
  ok((await trade('P58')).status === 'closed-view' && (await trade('P59')).status === 'void', 'a filled trade closes as dropped, an unfilled order is void');
  // P58 went at our mark (0.3R): the edition that printed its exit, posted again, puts it right, once.
  ok(Number((await trade('P58')).result_r) === 0.3, 'P58 dropped at our mark');
  await post({ kind: 'gmail_thread', data: { messages: [dec('d02f', '2', '2026-12-02T00:20:00Z', `${P1} P58 Long USD/XYZ exited at 9.80 (-0.20R)`)] } });
  await post({ kind: 'gmail_thread', data: { messages: [dec('d02g', '2', '2026-12-02T00:30:00Z', `${P1} P58 Long USD/XYZ exited at 9.90 (-0.10R)`)] } });
  const p58 = await trade('P58');
  ok(p58.status === 'closed-view' && Number(p58.result_r) === -0.2 && p58.closed === '2026-12-01' && !('exit_note' in p58.meta) && !('close_mark_stale' in p58.meta), `P58 at its printed exit: ${JSON.stringify(p58)}`);
  // S21 is a forward and our spot price of that day is gone: forward or spot exit cannot be told, so our mark stands.
  r = await post({ kind: 'gmail_thread', data: { messages: [msg('c27', '27', '2026-11-26T23:40:00Z', `${P1} S21 Long USD/XYZ 3M NDF exited at 97.00 (-0.75R)`)] } });
  ok(Number((await trade('S21')).result_r) === 0.4 && /S21: exit 97 of a forward, no spot price/.test(JSON.stringify(r)), `S21 stays at our mark: ${JSON.stringify(r)}`);
  // The exit is settled on the held fill, not on a level a later edition reprinted (P55 filled at 19.90, reprinted 19.95);
  // a forward keeps the printed levels it was filled on, so a drifting reprint cannot move its spot shift.
  await post({ kind: 'gmail_thread', data: { messages: [dec('d06', '6', '2026-12-05T23:40:00Z', `${P4} OPEN P55 Short USD/XYZ exited at 18.00 (+1.73R)`)] } });
  ok(Number((await trade('P55')).result_r) === 1.73, `P55 on its fill: ${JSON.stringify(await trade('P55'))}`);
  const S2 = 'S22: Short USD/XYZ 3M NDF (0.5R, opened 2026-12-05) Entry: 100.00 (Spot ref 99.00) | Fri wStop: 104.00 | Target: 90.00 |';
  await post({ kind: 'gmail_thread', data: { messages: [dec('d06b', '6', '2026-12-05T23:50:00Z', `${S2} OPEN`)] } });
  await post({ kind: 'gmail_thread', data: { messages: [dec('d07', '7', '2026-12-06T23:40:00Z', `${S2.replace('Entry: 100.00', 'Entry: 100.60')} OPEN`)] } });
  await db`insert into dash.live_marks (model, pid, r, as_of, price) values ('gemini', 'S22', 0.5, '2026-12-07T21:00:00Z', 97.1)`;
  await post({ kind: 'gmail_thread', data: { messages: [dec('d08', '8', '2026-12-07T23:40:00Z', `${P4} OPEN S22 · SHORT USD/XYZ 3M NDF · 0.5R · CLOSED 2026-12-07 at the time limit · Entry 100.00 · Exit 98.00 (+0.50R)`)] } });
  const s22 = await trade('S22');
  ok(Number(s22.entry) === 99 && Number(s22.meta.gemini_entry) === 100 && s22.status === 'closed-time' && Number(s22.result_r) === 0.5 && s22.closed === '2026-12-07', `S22 on its forward: ${JSON.stringify(s22)}`);
  // Such a card printed out on spot beside its forward entry: our own mark (98.20) tells, and its spot result is kept.
  await post({ kind: 'gmail_thread', data: { messages: [dec('d08b', '8', '2026-12-07T23:45:00Z', `${P4} OPEN ${S2.replace('S22', 'S23')} OPEN`)] } });
  await db`insert into dash.live_marks (model, pid, r, as_of, price) values ('gemini', 'S23', 0.2, '2026-12-08T21:00:00Z', 98.2)`;
  await post({ kind: 'gmail_thread', data: { messages: [dec('d09a', '9', '2026-12-08T23:35:00Z', `${P4} OPEN S23 · SHORT USD/XYZ 3M NDF · 0.5R · CLOSED 2026-12-08 at the kill · Entry 100.00 · Exit 98.00 (+0.50R)`)] } });
  const s23 = await trade('S23');
  ok(s23.status === 'closed-view' && Number(s23.result_r) === 0.25 && Number(s23.meta.exit_px) === 98 && Number(s22.meta.exit_px) === 97 && Number(s22.meta.gemini_exit) === 98, `S23 on spot: ${JSON.stringify(s23)}`);
  // A planned exit on an open row leaves the trade open.
  await post({ kind: 'gmail_thread', data: { messages: [dec('d09', '9', '2026-12-08T23:40:00Z', 'P54: Long USD/XYZ Entry: 10.00 | Exit 12.00 at target | Stop: 9.00 | Target: 12.00 | OPEN — HOLD')] } });
  ok((await trade('P54')).status === 'open', 'a planned exit is not an exit');
  await db.end();
} });
