// Trade ideas: checks, entry, stop, target, time, change of mind, options, count of past cases. Made-up prices only.
// Run: node --test supabase/functions/_shared/ideas.test.ts
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { type Bar, HOUR } from './marks.ts';
import { advance, shutAt, atRisk, bars, baseRate, book, bs, CAL, change, CURVES, checkComment, checkIdea, DAY, endOf, fixText, type Idea, indexQuote, missed, onceADay, quote, spreadQuote, market, MARKETS, overnight, reviewDue, seen, sessions, spreadBars, type Row, sizeBad, unpriceable, usable, weekdays } from './ideas.ts';

const T0 = Date.parse('2027-01-04T00:00:00Z');
const near = (a: number, b: number, e = 1e-9) => assert.ok(Math.abs(a - b) < e, `${a} is not ${b}`);
const idea = (x: Partial<Idea> = {}): Idea => ({ id: 'test-one', size: 1, bet: 'long zebras', market: 'HSI', side: 'long', until: '2027-02-01', stop: { atr: 1 }, target: { atr: 2 }, odds: { target: .45, stop: .4, time: .15, time_r: 0 }, why: { fundamental: 'A made-up reason that is long enough.' }, wrong: 'A made-up event.', ...x });
const hour = (i: number, c: number, h = c + 5, l = c - 5): Bar => ({ ts: T0 + i * HOUR, o: c - 1, h, l, c, live: true });
// Past sessions of range 100, all closed before T0.
const daily: Bar[] = Array.from({ length: 45 }, (_, i) => ({ ts: T0 - (45 - i) * DAY, o: 1000, h: 1050, l: 950, c: 1000, sd: new Date(T0 - (45 - i) * DAY).toISOString().slice(0, 10), ce: T0 - (45 - i) * DAY + 8 * HOUR }));
const HSI = market('HSI')!, row = (b = idea()): Row => ({ status: 'waiting', body: b, posted: T0 + HOUR / 2, s: {} });
const go = (h: Bar[], r = row(), now = T0 + 100 * HOUR) => advance(r, HSI, { h, d: daily }, now) as Row;

test('the list of markets is sound', () => {
  assert.equal(new Set(MARKETS.map((m) => m.code)).size, MARKETS.length);
  for (const m of MARKETS) assert.ok(!/=F$/.test(m.sym), `${m.code}: no rolling future`);
  for (const m of MARKETS) if (/^[A-Z]{2,3}[FGHJKMNQUVXZ]\d\d\./.test(m.sym)) assert.ok(m.last, `${m.code} has a last day`);
  assert.equal(market('usd/jpy')!.sym, 'JPY=X');
});
test('checks: his limits and nothing else', () => {
  assert.equal(checkIdea(idea(), '2027-01-04'), '');
  assert.match(checkIdea(idea({ until: '2027-01-05' }), '2027-01-04'), /2 days and 3 months/);
  assert.equal(checkIdea(idea({ until: '2027-04-06' }), '2027-01-04'), '');
  assert.match(checkIdea(idea({ until: '2027-04-07' }), '2027-01-04'), /2 days and 3 months/);
  assert.match(checkIdea(idea({ market: 'ESH27', until: '2027-03-30' }), '2027-01-04'), /must end by/);
  assert.match(checkIdea(idea({ odds: { target: .5, stop: .4, time: .3 } }), '2027-01-04'), /add up to 1/);
  assert.match(checkIdea(idea({ target: { atr: 1 }, stop: { atr: 1 }, odds: { target: .4, stop: .5, time: .1 } }), '2027-01-04'), /EV is not positive/);
  assert.equal(checkIdea(idea({ target: { atr: .5 }, stop: { atr: 1 }, odds: { target: .75, stop: .2, time: .05 } }), '2027-01-04'), '', 'half to one is fine when the odds carry it');
  assert.match(checkIdea(idea({ stop: undefined }), '2027-01-04'), /stop needs/);
});
test('without a live price for hours: the close of the first full hour that starts after the post', () => {
  const r = go([hour(0, 990), hour(1, 1000), hour(2, 1010)]);
  assert.equal(r.status, 'open'); assert.equal(r.s.entry, 1000); assert.equal(r.s.entry_at, T0 + 2 * HOUR);
  near(r.s.atr!, 100); assert.deepEqual([r.s.lv![0].stop, r.s.lv![0].target], [900, 1200]); near(r.s.r!, .1); near(r.s.loss!, 1.3); near(r.s.ev!, .38);
  const w = seen(row(), HSI, [hour(0, 990), hour(1, 995)], T0 + 90 * 60000); // the second hour is still running
  assert.deepEqual([w.status, w.s], ['waiting', { last: 990, last_at: T0 + HOUR }]); assert.equal(seen(w, HSI, [hour(0, 990)], T0 + 9 * HOUR), w, 'nothing new, nothing to write');
  assert.equal(go([hour(1, 1000)], w).s.last_at, T0 + 2 * HOUR); assert.equal(seen({ ...w, status: 'open' }, HSI, [hour(5, 1)], T0 + 90 * HOUR).s.last, 990);
  assert.match(advance(row(), HSI, { h: [hour(0, 990)], d: daily }, T0 + 9 * HOUR) as string, /waiting/);
  assert.match(advance(row(), HSI, { h: [hour(1, 990)], d: daily }, T0 + 2 * HOUR + 60000) as string, /waiting/, 'the hour is over but its quote may still be late');
});
test('target on touch, stop on the hourly close, both in one hour = the stop', () => {
  let r = go([hour(1, 1000), hour(2, 1100, 1200)]);
  assert.deepEqual([r.status, r.s.exit, r.s.exit_why], ['closed', 1200, 'target']); near(r.s.r!, 2);
  r = go([hour(1, 1000), hour(2, 950, 960, 880)]); assert.equal(r.status, 'open', 'a wick through the stop does not stop');
  r = go([hour(1, 1000), hour(2, 890)]); assert.deepEqual([r.s.exit, r.s.exit_why], [890, 'stop']); near(r.s.r!, -1.1);
  r = go([hour(1, 1000), hour(2, 890, 1210)]); assert.equal(r.s.exit_why, 'stop');
  r = go([hour(1, 1000), hour(2, 1100)], row(idea({ side: 'short' }))); assert.deepEqual([r.s.exit_why, r.s.r], ['stop', -1]);
});
test('a target the market opens beyond is booked at the price after the open, never better than both open and close, never worse than the target', () => {
  const at = (o: number, c: number, side: 'long' | 'short' = 'long') => {
    const s = side === 'long' ? 1 : -1, b = { ts: T0 + 20 * HOUR, o, c, h: Math.max(o, c) + 5, l: Math.min(o, c) - 5 };
    const x = go([hour(1, 1000), b], row(idea(s > 0 ? {} : { side: 'short' })), T0 + 90 * HOUR); return [x.s.exit_why, x.s.exit];
  };
  assert.deepEqual(at(1230, 1260), ['target', 1230]); assert.deepEqual(at(1230, 1215), ['target', 1215]); assert.deepEqual(at(1230, 1150), ['target', 1200]);
  assert.deepEqual(at(1150, 1260), ['target', 1200], 'reached in trading: the target itself'); assert.deepEqual(at(770, 760, 'short'), ['target', 770]);
});
test('the last day closes it at the last price, and a dead idea is void with a reason', () => {
  const end = endOf('2027-02-01'), late = { ...hour(0, 1050), ts: end - HOUR }, after = { ...hour(0, 1300, 1400), ts: end };
  let r = go([hour(1, 1000), late, after], row(), end + HOUR);
  assert.deepEqual([r.s.exit, r.s.exit_why], [1050, 'time']);
  r = go([hour(1, 1000)], row(idea({ stop: { level: 1005 } }))); assert.equal(r.status, 'void'); assert.match(r.s.void_why!, /past the stop/);
  r = go([hour(1, 1000)], row(idea({ stop: { level: 700 }, target: { level: 1010 } }))); assert.match(r.s.void_why!, /no longer pay/);
});
test('running again on the same prices changes nothing', () => {
  const h = [hour(1, 1000), hour(2, 1010), hour(3, 1020)], a = go(h);
  assert.deepEqual(go(h, a), a);
  assert.deepEqual(go([...h, hour(4, 890)], a), go([...h, hour(4, 890)]), 'step by step gives the same as in one go');
});
test('a change of mind counts from the next hour on, and a stop may only be tightened', () => {
  const r = go([hour(1, 1000), hour(2, 1050)]), at = T0 + 3.5 * HOUR;
  assert.match(change(r, HSI, { n: 1, do: 'stop', level: 880, why: 'x' }, at) as string, /tightened/);
  assert.match(change(r, HSI, { n: 1, do: 'stop', level: 1060, why: 'x' }, at) as string, /already past/);
  assert.match(change(r, HSI, { n: 1, do: 'target', level: 1300, why: '' }, at) as string, /why/);
  const t = change(r, HSI, { n: 1, do: 'target', level: 1080, why: 'x' }, at) as { s: Row['s']; was: number };
  assert.equal(t.was, 1200);
  let q = go([hour(1, 1000), hour(2, 1050), hour(3, 1060, 1090)], { ...r, s: t.s }); assert.equal(q.status, 'open', 'the hour under way keeps the old target');
  q = go([hour(1, 1000), hour(2, 1050), hour(3, 1060, 1090), hour(4, 1070, 1085)], { ...r, s: t.s }); assert.deepEqual([q.s.exit, q.s.exit_why], [1080, 'target']);
  const s = change(r, HSI, { n: 1, do: 'stop', level: 1020, why: 'x' }, at) as { s: Row['s'] };
  q = go([hour(4, 1010)], { ...r, s: s.s }); near(q.s.r!, .1); assert.equal(q.s.exit_why, 'stop');
  const c = change(r, HSI, { n: 1, do: 'close', why: 'x' }, at) as { s: Row['s'] };
  q = go([hour(3, 1040), hour(4, 1030)], { ...r, s: c.s }); assert.deepEqual([q.s.exit, q.s.exit_why], [1030, 'model']);
  assert.equal(go([hour(1, 1000)], { ...row(), s: { ask: at } }).status, 'void');
  assert.match(change(r, HSI, { n: 1, do: 'until', until: '2027-04-20', why: 'x' }, at) as string, /3 months/);
  assert.equal((change(r, HSI, { n: 1, do: 'until', until: '2027-03-20', why: 'x' }, at) as { to: string }).to, '2027-03-20');
});
test('options: textbook price, spread, expiry, premium is the most that can be lost', () => {
  near(bs('call', 100, 100, 1, .2, .05, 0), 10.4506, 1e-3); near(bs('put', 100, 100, 1, .2, .05, 0), 5.5735, 1e-3);
  const FXI = market('FXI')!, o = idea({ market: 'FXI', stop: undefined, target: undefined, odds: undefined, option: { quoted_at: new Date(T0 + HOUR).toISOString(), legs: [{ cp: 'call', side: 'buy', level: 40, iv: .32 }, { cp: 'call', side: 'sell', level: 44, iv: .28 }], ends: [{ p: .3, pct: 92 }, { p: .3, pct: 102 }, { p: .4, pct: 112 }] } });
  const now = Date.now; Date.now = () => T0 + 2 * HOUR; // the quote must be fresh
  assert.equal(checkIdea(o, '2027-01-04'), '');
  assert.match(checkIdea({ ...o, option: { ...o.option!, legs: [{ cp: 'call', side: 'buy', level: 40 } as never] } }, '2027-01-04'), /needs iv/);
  assert.match(checkIdea({ ...o, market: 'HSI' }, '2027-01-04'), /priced only on/);
  assert.match(checkIdea({ ...o, option: { ...o.option!, legs: [{ cp: 'call', side: 'sell', level: 42, iv: .3 }] } }, '2027-01-04'), /bought options only/); Date.now = now;
  const b = (i: number, c: number): Bar => ({ ts: T0 + i * HOUR, o: c, h: c + .1, l: c - .1, c, live: true }), vol = [b(0, 30)], p = { d: [], vol, rate: .04, div: .02 };
  const r = advance(row(o), FXI, { ...p, h: [b(1, 40), b(2, 41)] }, T0 + 9 * HOUR) as Row;
  assert.deepEqual(r.s.K!.map((k) => k.k), [40, 44]); near(r.s.K![0].dv, .02); near(r.s.K![1].dv, -.02);
  const jump = advance(row(o), FXI, { ...p, vol: [...vol, b(2, 60)], h: [b(1, 40)] }, T0 + 9 * HOUR) as Row; near(jump.s.prem!, r.s.prem!, 1e-12); // the hour after the entry is not known yet
  assert.ok(r.s.prem! > .5 && r.s.prem! < 1.5 && r.s.r! > 0 && r.s.ev! > 0);
  const end = endOf('2027-02-01'), at = (c: number) => advance(r, FXI, { ...p, h: [{ ...b(0, c), ts: end - 2 * HOUR }] }, end + HOUR) as Row;
  near(at(35).s.r!, -1); near(at(60).s.val!, 4); assert.equal(at(60).s.exit_why, 'time');
});
test('past cases: shares add up, overlapping cases are counted once, a rising market favours the long', () => {
  let c = 1000;
  const d: Bar[] = Array.from({ length: 900 }, (_, i) => { c *= 1 + .001 + .01 * Math.sin(i * 1.7); return { ts: T0 - (900 - i) * DAY, o: c, h: c * 1.006, l: c * .994, c }; });
  const L = baseRate(d, 'long', 1, 1, 10, market('EURUSD')!)!, S = baseRate(d, 'short', 1, 1, 10, market('EURUSD')!)!;
  near(L.all.target + L.all.stop + L.all.time, 1); assert.ok(L.all.target > L.all.stop && S.all.stop > S.all.target);
  assert.ok(L.all.apart <= Math.ceil(L.all.n / 10) && L.all.apart > L.all.n / 12); assert.ok(L.season!.n < L.all.n); assert.match(L.alike_is, /above its 50-day/);
  assert.equal(baseRate(d.slice(0, 100), 'long', 1, 1, 5, HSI), null); assert.equal(weekdays('2027-01-01', '2027-01-08'), 5);
});
test('a closing snapshot off the hour grid is not a bar', () => {
  const t = Array.from({ length: 8 }, (_, i) => T0 / 1000 + i * 3600), p = t.map((_, i) => 100 + i);
  const j = { chart: { result: [{ timestamp: [...t, t[7] + 1500], meta: {}, indicators: { quote: [{ open: [...p, 1], high: [...p, 1], low: [...p, 1], close: [...p, 1] }] } }] } };
  assert.equal(bars(j, '^HSI', false).length, 8);
});
test('risk budget: 50R a book, sizes cut after 25R lost, a stop at the entry frees its risk', () => {
  const closed = (r: number, size: number): Row => ({ ...row(idea({ size })), status: 'closed', s: { r } });
  assert.match(checkIdea(idea({ size: 3 }), '2027-01-04'), /size is the risk/); assert.match(checkIdea(idea({ bet: '' }), '2027-01-04'), /bet is empty/);
  let b = book([]); assert.deepEqual([b.left, b.max, sizeBad(b, 2)], [50, 2, '']);
  b = book([closed(-1, 2), closed(1.5, 1), row(idea({ size: .5 }))]); near(b.net, -.5); near(b.risk, .5); near(b.left, 49);
  b = book(Array.from({ length: 13 }, () => closed(-1, 2))); assert.equal(b.max, 1); assert.match(sizeBad(b, 2), /1R is the largest size now and 0.5R the rule/); assert.equal(sizeBad(b, 1), '');
  b = book([...Array.from({ length: 20 }, () => closed(-1, 2)), ...Array.from({ length: 10 }, () => row())]); near(b.left, 0); assert.match(sizeBad(b, .5), /only 0.0R/);
  assert.equal(book([closed(5, 2)]).left, 50, 'profit does not add to the budget');
  const o = go([hour(1, 1000), hour(2, 1050)], row(idea({ size: 2 }))); near(atRisk(o), 2);
  near(atRisk({ ...o, s: { ...o.s, lv: [...o.s.lv!, { at: T0, stop: 950, target: 1200 }] } }), 1); near(atRisk({ ...o, s: { ...o.s, lv: [...o.s.lv!, { at: T0, stop: 1010, target: 1200 }] } }), 0);
});
test('a hedge may cost money, says what it is for, and must be decided on after its review', () => {
  const h = { covers: 'Ideas 1 and 2', cost: '0.2R if nothing happens', saves: 'About 2R', review: '2027-01-13T14:00:00Z', plan: 'Close after the number.' }, bad = { stop: { atr: 1 }, target: { atr: 1 }, odds: { target: .4, stop: .5, time: .1 } };
  assert.equal(checkIdea(idea({ ...bad, hedge: h }), '2027-01-04'), ''); assert.match(checkIdea(idea({ ...bad, hedge: { ...h, saves: '' } }), '2027-01-04'), /missing: saves/); assert.match(checkIdea(idea({ hedge: { ...h, review: '2027-03-01T00:00:00Z' } }), '2027-01-04'), /review/);
  const r = go([hour(1, 1000)], row(idea({ ...bad, hedge: h }))); assert.equal(r.status, 'open'); const at = Date.parse(h.review);
  assert.equal(reviewDue({ ...r, log: [] }, at - 1), false); assert.equal(reviewDue({ ...r, log: [{ at: at - 5 }] }, at), true); assert.equal(reviewDue({ ...r, log: [{ at: at + 5 }] }, at + 9), false);
  assert.equal(typeof change(r, HSI, { n: 1, do: 'keep', why: 'x' }, at), 'object'); assert.match(change(go([hour(1, 1000)]), HSI, { n: 1, do: 'keep', why: 'x' }, at) as string, /for a hedge/);
});
test('a feed that is down ends nothing at an old price, and a flat requote is no price', () => {
  const end = endOf('2027-02-01'), one = go([hour(1, 1000)]), last = { ...hour(0, 1040), ts: end - 14 * HOUR }, next = { ...hour(0, 1300), ts: end + 3 * HOUR };
  assert.equal(go([hour(1, 1000)], one, end + 9 * DAY).status, 'open'); assert.equal(go([last], one, end + HOUR).status, 'open');
  assert.deepEqual([go([last, next], one, end + 5 * HOUR).s.exit, go([last], one, end + 6 * DAY).s.exit], [1040, 1040]);
  assert.equal(go([hour(1, 1000), last, next], one, end + 9 * DAY).s.exit, 1040, 'recovered prices are used');
  assert.match(go([], row(), end + DAY) as unknown as string, /waiting/); assert.equal(go([next], row(), end + DAY).status, 'void');
  const flat = go([hour(1, 1000), { ...hour(5, 500, 500, 500), live: false }]); assert.deepEqual([flat.status, flat.s.last_at], ['open', T0 + 2 * HOUR]);
});
test('a stop is counted at what it loses on average under the hourly-close rule, not at 1R', () => {
  const fair = { stop: { atr: 1 }, target: { atr: 1 }, odds: { target: .52, stop: .48, time: 0 } };
  assert.match(checkIdea(idea({ ...fair, market: 'EURUSD' }), '2027-01-04'), /a stop loses 1.13R on average/); assert.match(checkIdea(idea({ ...fair, market: 'EURUSD', odds: { target: .54, stop: .46, time: 0 } }), '2027-01-04'), /^$/);
});
test('two legs: a curve in basis points at equal DV01, a ratio, only common hours, closes only', () => {
  const C = market('us2s10s')!, a = CAL.ZTH27, b = CAL.TNH27; assert.equal(CURVES.length, 6); for (const m of CURVES) assert.ok(m.legs!.every((l) => l && CAL[l.code]) && m.last, m.code);
  const px = (i: number, c: number): Bar => ({ ...hour(i, c), h: c + 9, l: c - 9 });
  // Both yields up 10 bp: no change. The 10-year yield alone up 5 bp: 5 bp steeper.
  let h = spreadBars(C, [px(1, a.p), px(2, a.p - 10 * a.dv), px(3, a.p - 10 * a.dv), px(5, a.p)], [px(1, b.p), px(2, b.p - 10 * b.dv), px(3, b.p - 15 * b.dv), px(4, 1)]);
  assert.equal(h.length, 3, 'only hours in which both traded'); near(h[0].c, 22, 1e-6); near(h[1].c, 22, 1e-6); near(h[2].c, 27, 1e-6); near(h[2].h, 27, 1e-6); near(h[2].l, 22, 1e-6);
  const P = market('NQH27/ESH27')!; assert.deepEqual([P.code, P.last, P.cls], ['NQH27/ESH27', '2027-03-17', 'Equities']); assert.equal(market('eur/usd')!.code, 'EURUSD');
  for (const x of ['ESH27/ESH27', 'ZTH27/TNH27', 'ESH27/XX', 'US2S10S/ESH27', 'A/B/C']) assert.equal(market(x), undefined, x);
  assert.equal(checkIdea(idea({ market: 'US2S10S', until: '2027-02-05' }), '2027-01-04'), ''); assert.match(checkIdea(idea({ market: 'US2S10S', until: '2027-03-05' }), '2027-01-04'), /must end by/);
  // From a level below zero: flattener, target needs an hourly close, a stop is booked at the close.
  const flat = Array.from({ length: 40 * 24 }, (_, i): Bar => { const c = -3 + (i % 24 === 12 ? 1 : i % 24 === 18 ? -1 : 0); return { ts: T0 - (40 * 24 - i) * HOUR, o: c, h: c, l: c, c, live: true }; });
  const bar = (i: number, c: number, o: number): Bar => ({ ts: T0 + i * HOUR, o, h: Math.max(o, c), l: Math.min(o, c), c, live: true }), run = (x: Bar[]) => advance(row(idea({ market: 'US2S10S', side: 'short', stop: { atr: 1 }, target: { level: -9 } })), C, { h: [...flat, ...x], d: [] }, T0 + 50 * HOUR) as Row;
  let r = run([bar(1, -3, -3), bar(2, -9.5, -3)]); near(r.s.atr!, 2); assert.deepEqual([r.s.entry, r.s.exit, r.s.exit_why], [-3, -9, 'target']); near(r.s.r!, 3);
  r = run([bar(1, -3, -3), bar(2, .2, -3)]); assert.equal(r.s.exit_why, 'stop'); near(r.s.r!, -1.6);
  assert.equal(typeof change(run([bar(1, -3, -3)]), C, { n: 1, do: 'stop', level: -2, why: 'x' }, T0 + 60 * HOUR), 'object');
  assert.ok(sessions(flat, [], C.sym, T0).every((x) => new Date(x.ts).getUTCDay() % 6), 'no weekend sessions');
  const lag = run([bar(1, -3, -3)]), late: Row = { ...lag, s: { ...lag.s, lv: [...lag.s.lv!, { at: T0 + 3 * HOUR, stop: -1, target: -5 }] } };
  assert.equal((advance(late, C, { h: [...flat, bar(1, -3, -3), bar(2, -6, -3), bar(3, -4, -6)], d: [] }, T0 + 50 * HOUR) as Row).status, 'open', 'an earlier close is no hit of a target set later');
  const tiny = market('EURUSD/USDIDR')!, q = flat.map((x) => ({ ...x, o: 6.25e-5 + x.o * 1e-7, h: 6.25e-5 + x.h * 1e-7, l: 6.25e-5 + x.l * 1e-7, c: 6.25e-5 + x.c * 1e-7 })), e = advance(row(idea({ market: tiny.code, stop: { atr: 1 }, target: { atr: 2 } })), tiny, { h: [...q, { ...bar(1, 1, 1), o: 6.25e-5, h: 6.25e-5, l: 6.25e-5, c: 6.25e-5 }], d: [] }, T0 + 50 * HOUR) as Row; near(e.s.rr!, 2, 1e-3);
  assert.equal(sessions([...flat, bar(1, 5, 5)], [], C.sym, T0 + 90 * HOUR).length, sessions(flat, [], C.sym, T0 + 90 * HOUR).length, 'a day with one common hour is no session');
  const summer = sessions([19, 20, 21, 22].map((x) => ({ ts: Date.parse(`2026-07-01T${x}:00:00Z`), o: 1, h: 1, l: 1, c: x, live: true })), [], 'EURUSD=X/GBPUSD=X', T0); assert.deepEqual(summer.map((x) => [x.sd, x.c]), [['2026-07-01', 20], ['2026-07-02', 22]], '17:00 New York in summer too');
  const d: Bar[] = Array.from({ length: 900 }, (_, i) => { const c = 3 + Math.sin(i / 9); return { ts: T0 - (900 - i) * DAY, o: c, h: c, l: c, c }; }), n = baseRate(d, 'long', 1, 1, 20, P)!; near(n.all.target + n.all.stop + n.all.time, 1); assert.equal(baseRate(d, 'long', .3, 1, 20, P), null);
});
// Hours of the last `n` days; `from` to `to` in UTC, `min` past the hour, every bar a real trade unless told otherwise.
const feed = (from: number, to: number, x: Partial<Bar> = {}, min = 0, n = 40): Bar[] => Array.from({ length: n * 24 }, (_, i) => T0 - (n * 24 - i) * HOUR + min * 60000)
  .filter((ts) => new Date(ts).getUTCDay() % 6 && new Date(ts).getUTCHours() >= from && new Date(ts).getUTCHours() < to).map((ts) => ({ ts, o: 100, h: 101, l: 99, c: 100.5, live: true, ...x }));
test('what cannot be priced is refused before it is stored', () => {
  const NQ = market('NQH27/SPX')!, ES = market('NQH27/ESH27')!, fut = feed(0, 21), cash = feed(14, 21, {}, 30);
  assert.match(unpriceable(NQ, spreadBars(NQ, fut, cash), [], T0), /only 0 full days of hours in which both legs/, 'bars on the hour and at half past never meet');
  assert.equal(unpriceable(ES, spreadBars(ES, fut, fut), [], T0), '');
  assert.match(unpriceable(ES, spreadBars(ES, fut, []), [], T0), /only 0 full days/, 'one leg missing');
  assert.equal(unpriceable(HSI, feed(1, 8), daily, T0), '');
  assert.match(unpriceable(HSI, feed(1, 2), daily, T0), /hours with real trades a day/); assert.match(unpriceable(HSI, feed(1, 8, { live: false }), daily, T0), /only 0.0 hours/, 'requotes are no trades');
  assert.match(unpriceable(HSI, feed(1, 8), daily.slice(0, -8), T0), /behind/);
  assert.match(advance(row(), HSI, { h: [...feed(1, 8), hour(1, 1000)], d: daily.slice(0, -8) }, T0 + 9 * HOUR) as string, /behind/, 'no entry on an old ATR');
});
test('one rule for every hourly price: a real trade whose own hour is over', () => {
  const h = [hour(1, 1000), { ...hour(2, 1000), live: false }, hour(3, 1000)];
  assert.deepEqual(usable(h, HSI.sym, T0 + 4 * HOUR + 60000).map((b) => b.ts), [T0 + HOUR]); assert.equal(usable(h, HSI.sym, T0 + 4 * HOUR + 21 * 60000).length, 2);
});
test('a currency that trades part of the day has an ATR of its latest days', () => {
  const INR = market('USDINR')!, h = feed(3, 11), dead = feed(11, 24, { h: 100, l: 100, o: 100, c: 100, live: false }), all = [...h, ...dead].sort((a, b) => a.ts - b.ts), s = sessions(all, [], INR.sym, T0);
  assert.ok(s.length >= 21); assert.equal(s.at(-1)!.sd, '2027-01-01'); assert.equal(unpriceable(INR, all, [], T0), '');
  const eur = sessions(feed(0, 24), [], 'EURUSD=X', T0); assert.ok(eur.length >= 21 && eur.every((b) => b.h === 101));
});

test('S&P overnight: the future less the gap at the cash close, marked as an estimate', () => {
  // Winter: cash 14:30 to 21:00 UTC, Monday to Wednesday; the future every hour but 22:00 UTC, always 60 above.
  const b = (ts: number, c: number): Bar => ({ ts, o: c, h: c + 2, l: c - 2, c, live: true }), cash: Bar[] = [], fut: Bar[] = [], until = '2027-01-29';
  for (let d = 0; d < 3; d++) for (let k = 0; k < 7; k++) cash.push(b(T0 + d * DAY + (14.5 + k) * HOUR, 7000 + 10 * d));
  for (let i = 0; i < 82; i++) if (i % 24 !== 22) fut.push(b(T0 + i * HOUR, 7060 + 10 * Math.floor(i / 24)));
  const all = overnight(cash, fut, until), est = all.filter((x) => x.est);
  assert.equal(all.length - est.length, cash.length); assert.equal(est[0].ts, T0 + 21 * HOUR, 'nothing before the first cash close');
  assert.equal(est[0].c, 7000); assert.equal(est.at(-1)!.c, 7030);
  assert.ok(est.every((x) => { const h = new Date(x.ts).getUTCHours(); return h >= 21 || h < 14; }), 'never an hour that touches the cash session');
  assert.deepEqual(overnight(cash, fut, '2027-01-05').filter((x) => x.est && x.ts >= T0 + DAY + 21 * HOUR), [], 'an expiry settles at the cash close');
  assert.equal(overnight(cash, fut.map((x) => ({ ...x, c: 8000 })), until).length, cash.length, 'a gap that cannot be: no estimate');
  assert.equal(overnight(cash, fut.map((x) => ({ ...x, ts: x.ts + 7 * DAY })), until).length, cash.length, 'no estimate without the gap at the close');
  const SPX = market('SPX')!, posted = T0 + 72.5 * HOUR, vol = [b(T0 + 60 * HOUR, 17), b(T0 + 72 * HOUR, 17)];
  const o = idea({ market: 'SPX', until, stop: undefined, target: undefined, odds: undefined, option: { quoted_at: new Date(T0 + 69 * HOUR).toISOString(), legs: [{ cp: 'put', side: 'buy', level: 6900, iv: .16 }], ends: [{ p: .5, pct: 102 }, { p: .5, pct: 90 }] } });
  const r = advance({ ...row(o), posted, s: { q: { px: 7029, at: T0 + 73.9 * HOUR, est: true } } }, SPX, { h: all, d: daily, vol, rate: .04, div: .012, q: { px: 7030, at: T0 + 74 * HOUR, est: true } }, T0 + 74.5 * HOUR) as Row;
  assert.equal(r.status, 'open'); assert.equal(r.s.entry, 7030); assert.equal(r.s.entry_at, T0 + 74 * HOUR); assert.equal(r.s.entry_est, true);
  const c = advance(r, SPX, { h: [...all, b(T0 + 86.5 * HOUR, 7000)], d: daily, vol: [...vol, b(T0 + 86 * HOUR, 17)] }, T0 + 88 * HOUR) as Row;
  assert.equal(c.s.last, 7000); assert.equal(c.s.last_est, false, 'the cash price takes over'); assert.ok(c.s.r! > 0);
});

test('live entry: the first price after the post, never an earlier one, and no requote of a shut market', () => {
  const ES = market('ESH27')!, at = T0 + HOUR / 2, M = 60000, min = (ts: number, c: number, o = c - 1): Bar => ({ ts, o, h: Math.max(o, c), l: Math.min(o, c), c });
  const open = Array.from({ length: 50 }, (_, i) => min(T0 + i * M, 1000 + (i % 3))), run = (r: Row, m: typeof ES, q: { px: number; at: number } | null, now: number, h: Bar[] = []) => advance(r, m, { h, d: daily, q, m: open }, now);
  const w = row(idea({ market: 'ESH27' }));
  assert.match(run(w, ES, { px: 1000, at: at - 1 }, at + 5 * M) as string, /live price/, 'a late price from before the post');
  const r = run(w, ES, { px: 1000, at: at + M }, at + 15 * M) as Row;
  assert.deepEqual([r.status, r.s.entry, r.s.entry_at, r.s.read_at], ['open', 1000, at + M, at + 15 * M]); near(r.s.atr!, 100);
  // the hour of the entry: its high may be older, so only its close counts; the next hour counts in full
  let n = advance(r, ES, { h: [hour(0, 1010, 1300)], d: daily }, T0 + 2 * HOUR) as Row; assert.equal(n.status, 'open'); assert.equal(n.s.last, 1010);
  n = advance(n, ES, { h: [hour(0, 1010, 1300), hour(1, 1010, 1300)], d: daily }, T0 + 3 * HOUR) as Row; assert.equal(n.s.exit_why, 'target');
  // an index or a currency must have moved since the first price read
  const a = run(row(), HSI, { px: 1000, at: at + M }, at + 2 * M) as Row; assert.deepEqual([a.status, a.s.q!.px], ['waiting', 1000]);
  assert.match(run(a, HSI, { px: 1000, at: at + 9 * M }, at + 10 * M) as string, /live price/);
  const b = run(a, HSI, { px: 1001, at: at + 11 * M }, at + 12 * M) as Row; assert.deepEqual([b.s.entry, b.s.entry_at, b.s.q], [1001, at + 11 * M, undefined]);
});
test('orders: a limit at its level, a stop order at its level or worse, void when never reached', () => {
  const ES = market('ESH27')!, at = T0 + HOUR / 2, M = 60000, mk = (order: Idea['order'], x: Partial<Idea> = {}) => row(idea({ market: 'ESH27', order, ...x }));
  const go2 = (r: Row, px: number, t: number, h: Bar[] = [], now = at + t * M + 60000) => advance(r, ES, { h, d: daily, q: { px, at: at + t * M } }, now) as Row;
  let r = go2(mk({ when: 'below', level: 980 }), 1000, 1); assert.equal(r.status, 'waiting');
  r = go2(r, 975, 5); assert.deepEqual([r.status, r.s.entry, r.s.entry_at], ['open', 980, at + 5 * M]);
  assert.equal(go2(mk({ when: 'below', level: 980 }), 970, 1).s.entry, 970, 'already there: at the market');
  r = go2(go2(mk({ when: 'above', level: 1020 }), 1000, 1), 1025, 5); assert.equal(r.s.entry, 1025);
  r = go2(go2(mk({ when: 'below', level: 980 }), 1000, 1), 1000, 170, [hour(0, 1000, 1005, 900), hour(1, 1000, 1005, 978)]); assert.deepEqual([r.s.entry, r.s.entry_at], [980, T0 + 2 * HOUR - M], 'touched between two readings; the hour of the post does not count');
  r = go2(go2(mk({ when: 'below', level: 980 }), 1000, 1), 860, 200, [hour(0, 1000), { ...hour(1, 860, 1005, 855), o: 1000 }]); assert.deepEqual([r.status, r.s.exit, r.s.exit_why], ['closed', 860, 'stop'], 'the close of the hour that filled it counts'); near(r.s.r!, -1.2);
  const F = market('FXI')!, opt = { ...row(idea({ market: 'FXI', stop: undefined, target: undefined, odds: undefined, order: { when: 'above', level: 40 }, option: { quoted_at: new Date(T0).toISOString(), legs: [{ cp: 'call', side: 'buy', level: 40, iv: .3 }], ends: [{ p: .5, pct: 90 }, { p: .5, pct: 130 }] } })) }, bar = { ts: T0 + HOUR, o: 45, h: 46, l: 44, c: 45.5, live: true };
  assert.equal((advance(opt, F, { h: [bar], d: daily, vol: [{ ...bar, ts: T0 - HOUR, c: 30 }], rate: .04, div: 0 }, T0 + 3 * HOUR) as Row).s.entry, 45.5, 'opened beyond its level and no minutes known: the first sure price after the first minute is the close of the hour');
  const w0 = go2(mk({ when: 'below', level: 980 }), 1000, 1), q2 = { px: 870, at: T0 + 2 * HOUR + M }, at2 = (now: number) => advance(w0, ES, { h: [hour(0, 1000), { ...hour(1, 860, 1005, 855), o: 1000 }], d: daily, q: q2 }, now);
  assert.match(at2(T0 + 2.2 * HOUR) as string, /its level/, 'the hour before is not known yet'); assert.equal((at2(T0 + 2.5 * HOUR) as Row).s.exit_why, 'stop');
  const end = endOf('2027-01-05'), day = mk({ when: 'below', level: 980, until: '2027-01-05' }), q = (at: number) => advance(day, ES, { h: [{ ...hour(0, 1000), ts: end }], d: daily, q: { px: 975, at } }, end + 2 * HOUR) as Row;
  assert.equal(q(end + HOUR / 2).status, 'void', 'reached after the order ran out'); assert.equal(q(end - 1).status, 'open', 'reached before, read after');
  assert.match((go2(mk({ when: 'below', level: 980, until: '2027-01-05' }), 1000, 1, [{ ...hour(0, 1000), ts: end }], end + 2 * HOUR)).s.void_why!, /not reached/);
  assert.match(advance(day, ES, { h: [], d: daily, q: null }, end + 2 * HOUR) as string, /its level/, 'the feed is down: nothing is decided');
  assert.match(checkIdea(idea({ order: { when: 'below', level: 980, until: '2027-03-01' } }), '2027-01-04'), /order.until/);
  assert.match(checkIdea(idea({ order: { when: 'below', level: 980 }, stop: { level: 990 } }), '2027-01-04'), /between stop and target/);
  assert.equal(checkIdea(idea({ order: { when: 'below', level: 980 } }), '2027-01-04'), '');
});
test('a market that reopens: the close of its first minute, never a price from inside it', () => {
  // trading goes on after the minutes a case is about; one or two prices alone open no market
  const on3 = (k: Bar[]) => (k.length > 1 ? [...k, ...[1, 2].map((i) => { const z = k.at(-1)!, c = z.c + i / 10; return { ts: z.ts + i * M, o: c, h: c, l: c, c }; })] : k);
  const M = 60000, sat = T0 - 40 * HOUR, min = (i: number, c: number, o = c - 1): Bar => ({ ts: T0 + 90 * M + i * M, o, h: Math.max(o, c), l: Math.min(o, c), c }), at = T0 + 90 * M, fri = { ...hour(0, 1000), ts: T0 - 64 * HOUR };
  const w = (x: Partial<Idea> = {}): Row => ({ ...row(idea(x)), posted: sat }), run = (r: Row, k: Bar[], now: number, q: { px: number; at: number } | null = null, h: Bar[] = [fri]) => advance(r, HSI, { h, d: daily, q, m: on3(k) }, now) as Row;
  assert.match(run({ ...w(), s: { q: { px: 999, at: at + 1 } } }, [min(0, 1010)], at + M / 2, { px: 1010, at: at + 20000 }) as unknown as string, /first minute/, 'not over yet');
  let r = run(w(), [min(0, 1010), min(1, 1030)], at + 3 * M, { px: 1030, at: at + 2 * M }); assert.deepEqual([r.status, r.s.entry, r.s.entry_at], ['open', 1010, at + M]);
  r = run(w(), [min(0, 1000, 1000), min(1, 1000, 1000), min(2, 1010), min(3, 1020)], at + 5 * M); assert.deepEqual([r.s.entry, r.s.entry_at], [1010, at + 3 * M], 'a flat requote is no opening');
  assert.match(run({ ...w(), s: { q: { px: 999, at: at + 1 } } }, [], at + 3 * M, { px: 1030, at: at + 2 * M }) as unknown as string, /first minute/, 'no minutes, no live price');
  // posted while it trades: as before; posted in the lunch break: the first minute of the afternoon
  const day = Array.from({ length: 30 }, (_, i) => min(i, 1000 + i)), on = { ...row(), posted: at + 10 * M, s: { q: { px: 1011, at: at + 11 * M } } };
  assert.equal(run(on, day, at + 31 * M, { px: 1029, at: at + 29.5 * M }).s.entry, 1029);
  assert.equal(run({ ...on, posted: at + 40 * M, s: {} }, [...day, min(90, 1040), min(91, 1050)], at + 93 * M, { px: 1050, at: at + 92 * M }).s.entry, 1040);
  // opens beyond the stop or the target: no entry, and the model is asked again
  const lv = { stop: { level: 900 }, target: { level: 1100 } };
  r = run(w(lv), [min(0, 890), min(1, 950)], at + 3 * M); assert.equal(r.status, 'void'); assert.match(r.s.void_why!, /past the stop/); assert.equal(missed(r, at, at + DAY), true); assert.equal(missed(r, at, at + 4 * DAY), false);
  assert.match(run(w(lv), [min(0, 1120), min(1, 1050)], at + 3 * M).s.void_why!, /past the target/); assert.equal(run(w(lv), [min(0, 960), min(1, 950)], at + 3 * M).s.entry, 960, 'a smaller gap enters');
  // orders: a gap through the level fills at the close of the first minute; a level touched only inside that minute does not fill
  const buy = w({ order: { when: 'below', level: 980 } }); r = run(buy, [min(0, 970, 940), min(1, 975)], at + 3 * M); assert.deepEqual([r.s.entry, r.s.entry_at], [970, at + M]);
  const spike = [{ ...min(0, 1000), l: 950 }, min(1, 1005)], q = { px: 1005, at: at + 2 * M }; assert.equal(run(buy, spike, at + 3 * M, q).status, 'waiting');
  const first = { ...hour(0, 1005, 1010, 950), ts: at }; assert.equal(typeof run({ ...buy, s: { q } }, spike, at + 3 * HOUR, q, [fri, first]), 'string', 'nor from the hour, where the minutes are known');
  // a future has no minutes: nothing of 18:00 New York, then the first price after it
  const ES = market('ESH27')!, sun = T0 - HOUR, f = (r: Row, t: number, px: number, h: Bar[] = []) => advance(r, ES, { h, d: daily, q: { px, at: sun + t } }, sun + t + 10 * M) as Row, e = { ...w({ market: 'ESH27' }) };
  assert.equal(f(e, 30000, 1000).status, 'waiting'); r = f(e, 70000, 1005); assert.deepEqual([r.s.entry, r.s.entry_at], [1005, sun + 70000]);
  const g = { ...w({ market: 'ESH27', order: { when: 'below', level: 980 } }), s: { q: { px: 1000, at: sat + 1 } } }, bar = { ...hour(0, 970), ts: sun, o: 965 };
  assert.match(f(g, 30000, 960, [bar]) as unknown as string, /its level/); assert.equal(f(g, 70000, 970, [bar]).s.entry, 970, 'the level never traded');
  assert.equal(f({ ...g, posted: sun + 20 * M, s: { q: { px: 1000, at: sun + 21 * M } } }, 30 * M, 975, [bar]).s.entry, 980, 'posted after the open: a plain limit at its level');
  const dip = (c: number) => advance(g, ES, { h: [{ ...hour(0, c, 1010, 950), ts: sun, o: 1000 }], d: daily, q: null }, sun + 2 * HOUR); assert.match(dip(1000) as string, /its level/, 'perhaps only touched inside the first minute'); assert.equal((dip(975) as Row).s.entry, 975);
  // after a weekend the Taiwan dollar waits for 09:00 and the rupee for 11:30 Singapore, the won for nothing; on a working night none of them waits
  const k = Array.from({ length: 225 }, (_, i) => ({ ...min(0, 1000 + i), ts: T0 + i * M })), fxh = [...feed(0, 24).filter((b) => b.ts < T0 - 48 * HOUR), hour(0, 1000), hour(1, 1000), hour(2, 1000)].map((b) => ({ ...b, c: b.c }));
  const cur = (code: string, upTo: number, x: Partial<Idea> = {}, hours = fxh) => { const c = market(code)!, now = T0 + upTo * M; return advance({ ...w({ market: code, ...x }), s: { q: { px: 1, at: T0 - 1 } }, posted: T0 - 30 * HOUR }, c, { h: hours.filter((b) => b.ts < now), d: [], m: k.slice(0, upTo), q: { px: 1000 + upTo, at: now - 1000 } }, now) as Row; };
  assert.equal(cur('USDKRW', 5).s.entry_at, T0 + M); assert.match(cur('USDTWD', 55) as unknown as string, /first minute/); assert.equal(cur('USDTWD', 63).s.entry_at, T0 + 61 * M); assert.equal(cur('USDPHP', 63).s.entry_at, T0 + 61 * M);
  assert.match(cur('USDINR', 200) as unknown as string, /first minute/); assert.equal(cur('USDINR', 213).s.entry_at, T0 + 211 * M);
  assert.match(cur('USDTWD', 59, { order: { when: 'above', level: 1010 } }) as unknown as string, /its level/); assert.equal(cur('USDTWD', 64, { order: { when: 'above', level: 1010 } }).s.entry_at, T0 + 61 * M, 'an order waits for it too');
  const inr = Array.from({ length: 4 }, (_, i) => ({ ...min(i, 90 + i), ts: T0 + (210 + i) * M })); // its first minute stands in the middle of the hour
  assert.equal((advance({ ...w({ market: 'USDINR' }), s: {} }, market('USDINR')!, { h: [...feed(0, 24).filter((b) => b.ts < T0 - 48 * HOUR), hour(3, 90)], d: [], m: inr, q: null }, T0 + 215 * M) as Row).s.entry_at, T0 + 211 * M);
  const cross = [...inr, ...Array.from({ length: 24 }, (_, i) => ({ ...min(i, i === 6 ? 99 : 91), ts: T0 + (214 + i) * M }))], before = { ...hour(3, 91, 120, 85), o: 90 };
  const ord = (level: number) => advance({ ...w({ market: 'USDINR', order: { when: 'above', level } }), s: {} }, market('USDINR')!, { h: [...feed(0, 24).filter((b) => b.ts < T0 - 48 * HOUR), before], d: [], m: cross, q: null }, T0 + 250 * M) as Row;
  assert.equal(ord(98).s.entry, 98, 'crossed after the first minute and gone again: found in the minutes'); assert.match(ord(110) as unknown as string, /its level/, 'a level reached only before the home market opened');
  const tue = k.slice(0, 30).map((b) => ({ ...b, ts: b.ts + DAY })), t1 = T0 + DAY + 30 * M; // a Tuesday: it traded through the night before
  assert.ok((advance({ ...w({ market: 'USDTWD' }), s: { q: { px: 1, at: T0 + 20 * HOUR } }, posted: T0 + 20 * HOUR }, market('USDTWD')!, { h: [...feed(0, 24), ...Array.from({ length: 24 }, (_, i) => hour(i, 1000))], d: [], m: tue, q: { px: 1030, at: t1 - 1000 } }, t1) as Row).s.entry_at! < T0 + DAY + HOUR);
  // a request to close at the weekend waits for the home opening too, whatever the hours before it show
  const inrOpen: Row = { status: 'open', posted: T0 - 90 * HOUR, body: idea({ market: 'USDINR' }), s: { entry: 90, entry_at: T0 - 80 * HOUR, lv: [{ at: T0 - 80 * HOUR, stop: 80, target: 120 }], last: 90, last_at: T0 - 60 * HOUR, ask: T0 - 30 * HOUR } };
  const shut = (n: number, mm: Bar[]) => advance(inrOpen, market('USDINR')!, { h: [hour(0, 91, 92, 90), hour(1, 91, 92, 90), hour(2, 91, 92, 90)].filter((b) => b.ts < T0 + n * M), d: [], m: on3(mm), q: null }, T0 + n * M) as Row, early = [min(0, 91), min(1, 92)].map((b, i) => ({ ...b, ts: T0 + i * M }));
  assert.equal(shut(190, early).status, 'open'); const done = shut(215, [...early, ...inr]); assert.deepEqual([done.status, done.s.exit, done.s.exit_at], ['closed', 90, T0 + 211 * M]);
  // a request to close while it is shut
  const held = { ...go([hour(1, 1000)]), s: { ...go([hour(1, 1000)]).s, ask: T0 + 20 * HOUR } }, mon = Array.from({ length: 2 }, (_, i) => ({ ...min(i, 1010 + 10 * i), ts: T0 + 25.5 * HOUR + i * M }));
  r = advance(held, HSI, { h: [hour(1, 1000)], d: daily, q: { px: 1020, at: mon[1].ts + M }, m: on3(mon) }, mon[1].ts + 2 * M) as Row; assert.deepEqual([r.status, r.s.exit, r.s.exit_at], ['closed', 1010, mon[0].ts + M]);
});
test('a close is at the live price too, after every hour before it', () => {
  const ES = market('ESH27')!, r = go([hour(1, 1000), hour(2, 1050)]), ask = T0 + 3.2 * HOUR, c = { ...r, s: { ...r.s, ask } }, q = { px: 1040, at: T0 + 3.5 * HOUR }, h = [hour(1, 1000), hour(2, 1050)];
  const x = advance(c, ES, { h, d: daily, q }, T0 + 3.6 * HOUR) as Row; assert.deepEqual([x.status, x.s.exit, x.s.exit_at, x.s.exit_why], ['closed', 1040, q.at, 'model']);
  const late = { px: 1040, at: T0 + 4.1 * HOUR }, y = advance(c, ES, { h: [...h, hour(3, 890)], d: daily, q: late }, T0 + 4.2 * HOUR) as Row; assert.equal(y.status, 'open', 'the hour before is not known yet');
  assert.equal((advance(y, ES, { h: [...h, hour(3, 890)], d: daily, q: late }, T0 + 4.4 * HOUR) as Row).s.exit_why, 'stop');
});
test('quotes: session only, index from its future, pairs', () => {
  const j = (px: number, t: number) => ({ chart: { result: [{ meta: { regularMarketPrice: px, regularMarketTime: t, currentTradingPeriod: { regular: { start: 100, end: 200 } } } }] } });
  assert.deepEqual(quote(j(5, 150)), { px: 5, at: 150000 }); assert.equal(quote(j(5, 230)), null); assert.equal(quote(null), null);
  const b = (ts: number, c: number): Bar => ({ ts, o: c, h: c + 2, l: c - 2, c, live: true }), cash = Array.from({ length: 7 }, (_, k) => b(T0 + (14.5 + k) * HOUR, 7000)), fut = Array.from({ length: 22 }, (_, i) => b(T0 + i * HOUR, 7060)), f = { px: 7070, at: T0 + 21.5 * HOUR };
  assert.deepEqual(indexQuote({ px: 7000, at: T0 + 21 * HOUR }, f, cash, fut, '2027-01-29'), { px: 7010, at: f.at, est: true });
  assert.equal(indexQuote({ px: 7001, at: T0 + 20 * HOUR }, { px: 7070, at: T0 + 20.2 * HOUR }, cash, fut, '2027-01-29')!.px, 7001, 'in New York hours the index itself');
  const p = market('GCJ27/SIH27')!; near(spreadQuote(p, { px: 3500, at: 10 }, { px: 50, at: 20 })!.px, 70); assert.equal(spreadQuote(p, { px: 3500, at: 10 }, { px: 50, at: HOUR }), null);
});
test('a correction changes words only and keeps the old ones', () => {
  const c = { n: 1, do: 'fix' as const, why: 'A date was wrong.' }, f = fixText(idea(), { ...c, text: { why: { catalyst: 'New.' } } }) as { text: Idea; was: Idea };
  assert.deepEqual(Object.keys(f.text.why), ['fundamental', 'catalyst']); assert.deepEqual(f.was.why, idea().why);
  assert.match(fixText(idea(), { ...c, text: { stop: { level: 1 } } as never }) as string, /nothing else/); assert.match(fixText(idea(), c) as string, /nothing else/);
});

test('a holiday: the 1 January case of the won, and every market by its own calendar', () => {
  const t = (x: string) => Date.parse(x + ':00+08:00'), K = market('USDKRW')!, open = (code: string, x: string) => !shutAt(market(code)!, t(x));
  // the feed of that day: two stray prices, then one price for hours
  const jan1 = t('2027-01-01T08:36'), M = 60000, flat = (x: string, c: number): Bar => ({ ts: t(x), o: c, h: c, l: c, c }), stray = [flat('2027-01-01T11:33', 1331.4), ...Array.from({ length: 40 }, (_, i) => ({ ...flat('2027-01-01T11:35', 1326.8), ts: t('2027-01-01T11:35') + i * M }))];
  const r: Row = { ...row(idea({ market: 'USDKRW', side: 'short' })), posted: jan1, s: { q: { px: 1331.4, at: t('2027-01-01T11:33') } } }, q = { px: 1326.8, at: t('2027-01-01T11:35') + 48000 }, h = feed(0, 24).filter((b) => b.ts < jan1);
  for (const now of [t('2027-01-01T11:38'), t('2027-01-01T12:10'), t('2027-01-02T12:00')]) assert.match(advance(r, K, { h, d: [], q, m: stray }, now) as string, /waiting/);
  // the same feed on a day no calendar knows: still no market
  const D = 4 * DAY, tue = (b: Bar) => ({ ...b, ts: b.ts + D }), h2 = [...feed(0, 24).filter((b) => b.ts < T0 - 60 * HOUR), hour(0, 1330)], r2 = { ...r, posted: jan1 + D, s: { q: { px: 1331.4, at: r.s.q!.at + D } } };
  assert.equal(shutAt(K, r2.posted), false); assert.match(advance(r2, K, { h: h2, d: [], q: { ...q, at: q.at + D }, m: stray.map(tue) }, t('2027-01-05T11:38')) as string, /waiting/);
  // an open idea: no stop, target or current price from a holiday
  const o: Row = { ...r, status: 'open', s: { entry: 1330, entry_at: t('2026-12-31T20:00'), lv: [{ at: 0, stop: 1340, target: 1327 }], last: 1330, last_at: t('2026-12-31T20:00') } }, bar = { ts: t('2027-01-01T11:00'), o: 1331, h: 1345, l: 1320, c: 1344, live: true };
  const x = advance(o, K, { h: [bar], d: [] }, t('2027-01-01T13:00')) as Row; assert.deepEqual([x.status, x.s.last, x.s.last_at], ['open', 1330, o.s.last_at]);
  assert.equal((advance(o, K, { h: [{ ...bar, ts: t('2027-01-04T11:00') }], d: [] }, t('2027-01-04T13:00')) as Row).s.exit_why, 'stop');
  for (const [code, x] of [['USDKRW', '2027-01-04T08:00'], ['USDKRW', '2027-02-08T10:00'], ['USDKRW', '2026-12-31T23:00'], ['NIFTY', '2027-01-01T12:00'], ['USDJPY', '2027-01-11T10:00'], ['ESH27', '2027-01-18T10:00'], ['GCJ27', '2026-12-31T10:00'], ['BZJ27', '2027-01-04T07:05'], ['SPX', '2026-12-31T16:00'], ['SPX', '2027-01-01T01:30'], ['TLT', '2027-01-01T04:30'], ['USDTWD', '2027-02-03T10:00'], ['NIYH27', '2027-01-11T10:00']]) assert.ok(open(code, x), `${code} trades at ${x}`);
  for (const [code, x] of [['USDKRW', '2027-01-01T11:35'], ['EURUSD', '2027-01-01T12:00'], ['KOSPI', '2027-01-01T10:00'], ['KOSPI', '2027-02-08T10:00'], ['N225', '2027-01-11T10:00'], ['ESH27', '2027-01-01T10:00'], ['ESH27', '2027-03-26T10:00'], ['SPX', '2027-01-18T10:00'], ['TLT', '2027-01-18T23:00'], ['ZCH27', '2027-01-18T23:00'], ['USDTWD', '2027-02-04T10:00'], ['TAIEX', '2027-02-03T10:00'], ['USDIDR', '2027-03-10T10:00'], ['FTSE', '2027-05-03T18:00'], ['EURUSD', '2027-01-02T12:00'], ['NIYH27/ESH27', '2027-01-01T10:00'], ['CSI300', '2027-02-10T10:00']]) assert.ok(!open(code, x), `${code} is shut at ${x}`);
  // every market has a calendar that knows 2027: at least 7 weekdays shut for a stock market, and New Year except in India
  for (const m of MARKETS) { const n = Array.from({ length: 365 }, (_, i) => t('2027-01-01T12:00') + i * DAY).filter((z) => new Date(z).getUTCDay() % 6 && shutAt(m, z)).length; assert.ok(n >= (/=X$/.test(m.sym) && n < 7 ? 1 : 3) && n < 25, `${m.code}: ${n}`); }
});

test('past cases from daily closes alone come close to those from full days', () => {
  let z = 12345, p = 1000;
  const u = () => { z = (z + 0x6D2B79F5) | 0; let t = Math.imul(z ^ (z >>> 15), 1 | z); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const full: Bar[] = Array.from({ length: 12000 }, (_, i) => {
    const o = p; let h = p, l = p;
    for (let k = 0; k < 96; k++) { p += .1 * Math.sqrt(-2 * Math.log(u() || 1e-9)) * Math.cos(6.2832 * u()); h = Math.max(h, p); l = Math.min(l, p); }
    return { ts: i * DAY, sd: new Date(i * DAY).toISOString().slice(0, 10), o, h, l, c: p };
  });
  const closes = full.map((b) => ({ ...b, o: b.c, h: b.c, l: b.c })), pct = (c: { target: number; stop: number }) => [c.target, c.stop];
  for (const [s, t, d] of [[1, 1, 5], [1.5, 1.5, 20], [1, 2, 10], [2, 4, 63]]) {
    const a = pct(baseRate(full, 'long', s, t, d, market('EURUSD')!)!.all), b = pct(baseRate(closes, 'long', s, t, d, market('USDCNH')!)!.all);
    a.forEach((x, i) => assert.ok(Math.abs(x - b[i]) < .05, `${s}/${t}/${d}: ${x} and ${b[i]}`));
  }
  assert.deepEqual(MARKETS.filter((m) => m.desk).map((m) => m.code), ['USDCNH', 'USDIDR', 'CNHJPY']);
});

test('one price a day (USD/IDR): entry, stop and target at the price of 16:00 to 18:00 SGT, never an old price', () => {
  const IDR = market('USDIDR')!, D0 = Date.parse('2026-11-16T00:00:00Z'), days: number[] = [];
  for (let t = D0; days.length < 50; t += DAY) if (!shutAt(IDR, t + 5 * HOUR)) days.push(t);
  // Every hour of a day shows the morning price; the last one is set apart. Flat rows, as in the feed.
  const flat = (t: number, c: number, live = false): Bar => ({ ts: t, o: c, h: c, l: c, c, live }), dayBars = (d: number, noon: number, last: number) => [flat(d + 3 * HOUR, noon), flat(d + 5 * HOUR, noon), flat(d + 8 * HOUR, last), flat(d + 9 * HOUR, last), flat(d + 14 * HOUR, last + 400)];
  const jan = days.findIndex((d) => d >= Date.parse('2027-01-11')), D = days[jan], past = days.slice(0, jan).flatMap((d, i) => dayBars(d, 18000 + (i % 2) * 10, 18000 + (i % 2) * 20));
  const i = idea({ market: 'USDIDR', side: 'long', until: '2027-02-10', stop: { level: 17900 }, target: { level: 18200 } }), at = (r: Row, h: Bar[], now: number) => advance(r, IDR, { h: onceADay(IDR, [...past, ...h]), d: [] }, now);
  const wait: Row = { status: 'waiting', body: i, posted: D + 3 * HOUR, s: {} }, d1 = dayBars(D, 18050, 18030), d2 = dayBars(days[jan + 1], 17800, 17950), d3 = dayBars(days[jan + 2], 18000, 17880), up = dayBars(days[jan + 2], 18250, 18230);
  assert.match(String(at(wait, d1, D + 9.9 * HOUR)), /16:00 to 18:00/, 'the two hours are not over');
  const r = at(wait, d1, D + 10.1 * HOUR) as Row;
  assert.deepEqual([r.status, r.s.entry, r.s.entry_at], ['open', 18030, D + 10 * HOUR]); near(r.s.atr!, 42, 1e-6);
  assert.match(String(at({ ...wait, posted: D + 8.5 * HOUR }, d1, D + 20 * HOUR)), /16:00 to 18:00/, 'posted at 16:30: not at a price of that day');
  assert.equal((at({ ...wait, posted: D + 8.5 * HOUR }, [...d1, ...d2], D + 2 * DAY - HOUR) as Row).s.entry, 17950);
  const two = at(r, [...d1, ...d2], days[jan + 1] + 11 * HOUR) as Row; // 17,800 at noon is beyond the stop, the afternoon is not
  assert.deepEqual([two.status, two.s.last], ['open', 17950]);
  const out = at(two, [...d1, ...d2, ...d3], days[jan + 2] + 11 * HOUR) as Row;
  assert.deepEqual([out.status, out.s.exit_why, out.s.exit, out.s.exit_at], ['closed', 'stop', 17880, days[jan + 2] + 10 * HOUR]);
  const won = at(two, [...d1, ...d2, ...up], days[jan + 2] + 11 * HOUR) as Row;
  assert.deepEqual([won.s.exit_why, won.s.exit], ['target', 18230]);
  // A wish to close at 15:00 takes that day's price, at 16:30 the next day's.
  const asked = (h: number) => at({ ...r, s: { ...r.s, ask: days[jan + 1] + h * HOUR } }, [...d1, ...d2], days[jan + 1] + 11 * HOUR) as Row;
  assert.deepEqual([asked(7).s.exit_why, asked(7).s.exit, asked(8.5).status], ['model', 17950, 'open']);
  // An order fills at the afternoon price, not at a level seen at noon.
  const o: Row = { ...wait, body: { ...i, order: { when: 'below', level: 18000 } } };
  assert.equal(at(o, d1, D + 11 * HOUR), 'waiting for its level'); assert.equal((at(o, [...d1, ...d2], D + 2 * DAY - HOUR) as Row).s.entry, 17950);
  // A feed that stands still gives no price; a holiday neither.
  assert.equal(onceADay(IDR, [...past, ...[3, 5, 8, 9].map((x) => flat(D + x * HOUR, past.at(-1)!.c))]).at(-1)!.ts, days[jan - 1] + 9 * HOUR);
  assert.equal(onceADay(IDR, dayBars(Date.parse('2027-01-05'), 1, 2)).length, 0);
  // On its last day it ends at that day's price without waiting for the next one.
  const end = days[jan + 1], last = at({ ...r, s: { ...r.s, until: new Date(end).toISOString().slice(0, 10) } }, [...d1, ...d2], end + 23 * HOUR) as Row;
  assert.deepEqual([last.s.exit_why, last.s.exit], ['time', 17950]);
  assert.equal(unpriceable(IDR, onceADay(IDR, [...past, ...d1]), [], D + 11 * HOUR), ''); assert.match(unpriceable(IDR, [], [], D), /full days/);
  assert.match(checkIdea(idea({ market: 'USDIDR', option: { quoted_at: '2027-01-04T01:00:00Z', legs: [], ends: [] } }), '2027-01-04'), /options are priced only/);
});

test('a comment of the day: short is enough, parts are checked, nothing is cut', () => {
  assert.deepEqual(checkComment({ short: ' Quiet. ', news: '', positions: [] }, [1]), { short: 'Quiet.' });
  assert.deepEqual((checkComment({ short: 'x', positions: [{ n: 1, say: 'holds' }, { n: [2, 3], say: 'no change' }] }, [1, 2, 3]) as { positions: unknown }).positions, [{ n: [1], say: 'holds' }, { n: [2, 3], say: 'no change' }]);
  assert.equal((checkComment({ question: ' What now? ', short: 'x' }, []) as { question: string }).question, 'What now?');
  const bad = (c: unknown, say: RegExp, desk = false) => assert.match(String(checkComment(c, [1], desk)), say);
  bad(null, /object/); bad({}, /short is empty/); bad({ short: 'x', view: 'y' }, /comment has view/); bad({ short: 'x', news: 3 }, /news is a text/); bad({ short: 'x', watch: 'y' }, /watch is a list/);
  bad({ short: 'x', positions: [{ n: 9, say: 'y' }] }, /name 9/); bad({ short: 'x', positions: [{ say: 'y' }] }, /needs n/); bad({ short: 'x', positions: [null] }, /needs n/); bad({ short: 'x', positions: [{ n: 1, say: 'y' }] }, /desk has no/, true);
  bad({ short: 'x', watch: [{ what: 'y' }] }, /then/); bad({ short: 'x', links: [{ u: 'javascript:1' }] }, /https/); bad({ short: 'x', table: { head: ['a', 'b'], rows: [['1']] } }, /as long as head/); bad({ short: 'x'.repeat(50000) }, /too long/);
});
