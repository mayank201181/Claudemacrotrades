// Gemini Takeaways editions: sections and the book's trades (made-up levels in the three layouts seen 28 Nov 2026).
// Run: npx -y tsx --test supabase/functions/_shared/gemini.test.ts
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { geminiProxy, parseGeminiExits, parseGeminiProposals, parseGeminiTrades, settleGeminiExit } from './gemini.ts';
import { feedFamily, feedSource, parseFeed } from './feeds.ts';
import { setPrivateTerms } from './parse.ts';

setPrivateTerms({ scrub: 'zzqqnomatch', drop: 'zzqqnomatch' });

test('the three Gemini editions are takeaways feeds with their own source', () => {
  assert.equal(feedFamily('MACRO TAKEAWAYS [Gemini] — Sat 28 Nov 2026 [Carbon]'), 'takeaways');
  assert.equal(feedSource('MACRO TAKEAWAYS [Gemini] — Sat 28 Nov 2026 [Carbon]'), 'carbon');
  assert.equal(feedSource('MACRO TAKEAWAYS [Gemini] — Sat 28 Nov 2026 [Neon]'), 'neon');
  assert.equal(feedSource('MACRO TAKEAWAYS [Pipeline · Neon] — Sat 28 Nov 2026'), 'pipeline_neon');
  assert.equal(feedFamily('MACRO TAKEAWAYS [Fable 5.2] — Sat 28 Nov 2026'), null);
  assert.equal(feedSource('YouTube Digest [Gemini] — 2026-11-11: Macro'), 'gemini');
});

test('Neon on Antigravity is its own takeaways edition; its test mails and replies are not', () => {
  const s = 'ANTIGRAVITY THEMES [Neon] — Fri 25 Dec 2026';
  assert.equal(feedFamily(s), 'takeaways');
  assert.equal(feedSource(s), 'antigravity_neon');
  assert.equal(feedFamily(`TEST ${s}`), null);
  assert.equal(feedFamily(`Re: ${s}`), null);
  const T = '<div style="font-weight:700;font-size:16px;margin-top:28px">';
  const page = '<div style="font-size:24px;font-weight:700">Themes of the day</div><h3>New in the last 24 hours (1)</h3>'
    + `<p><b>1. A headline.</b> ${'Text. '.repeat(400)}<br><small>why</small></p>`;
  const fd = parseFeed({ id: 'a1', subject: s, date: '2026-12-25T01:30:00Z',
    htmlBody: `${page}${T}1. TRADE BOOK</div><p>x</p>${T}2. TAPE</div><p>y</p>${T}3. ADMIN FLAGS</div><p>z</p>${T}4. OPEN QUESTIONS</div><p>q</p>` })!;
  assert.equal(fd.d, '2026-12-25');
  assert.deepEqual(fd.sections.map((x) => x.title), ['Overview', '1. TRADE BOOK', '2. TAPE', '4. OPEN QUESTIONS']);
});

test('a page one model writes from another one\'s notes is an edition of its own', () => {
  for (const [who, source] of [['ANTIGRAVITY THEMES [Neon', 'antigravity_neon_writer'], ['ANTIGRAVITY THEMES [Opus', 'antigravity_opus_writer'], ['ANTIGRAVITY THEMES [Opus max', 'antigravity_opus_max_writer'],
    ['ANTIGRAVITY THEMES [Grok', 'grok_writer'], ['ANTIGRAVITY THEMES [Codex', 'codex_writer'],
    ['GEMINI THEMES [Opus', 'gemini_opus_writer']]) {
    const s = `${who} writes] — Fri 25 Dec 2026`;
    assert.equal(feedFamily(s), 'takeaways');
    assert.equal(feedSource(s), source);
    assert.equal(feedFamily(`TEST ${s}`), null);
  }
  assert.equal(feedFamily('ANTIGRAVITY THEMES [Other] — Fri 25 Dec 2026'), null);
  for (const who of ['Grok', 'Codex', 'Neon', 'Carbon', 'Antigravity', 'Opus', 'Fable']) {
    const s = `SIX WRITERS [${who}] — Mon 28 Dec 2026`;
    assert.equal(feedFamily(s), 'takeaways');
    assert.equal(feedSource(s), `${who.toLowerCase()}_writer`);
    assert.equal(feedFamily(`Re: ${s}`), null);
  }
  assert.equal(feedFamily('SIX WRITERS [Other] — Mon 28 Dec 2026'), null);
});

test('Carbon layout: table cells glued, forward shifted to spot by its spot ref, prose mention skipped', () => {
  const html = `<div>Banner: HOLD across P41 and S12. Tactical P41 Short ABC (+0.50R / +0.50R sized).</div>
    <table><tr><td>P41: Short Some Fund ETF (ABC) Size: 1.0R | Opened: 2026-11-02</td><td>Entry: $50.00 | Mark: $49.00</td>
    <td>Stop: $51.00 (1h close) | Target: $47.00</td><td>OPEN — HOLD</td></tr>
    <tr><td>S12: Long USD/XYZ 3M Outright Fwd (0.5R, opened 2026-11-03) thesis words</td><td>Entry: 100.00 (Spot ref 101.00) | Mark: 102.00</td>
    <td>Fri wStop: 96.00 | Target: 110.00</td><td>OPEN — HOLD</td></tr></table>`;
  const t = parseGeminiTrades(html);
  assert.deepEqual(t.map((x) => x.pid), ['P41', 'S12']);
  const [p, s] = t;
  assert.equal(p.proxy, 'ABC'); assert.equal(p.direction, -1); assert.equal(p.entry, 50); assert.equal(p.stop, 51); assert.equal(p.target, 47);
  assert.equal(p.opened, '2026-11-02'); assert.equal(p.meta.size_r, 1); assert.equal(p.status, 'open'); assert.equal(p.tclass, 'tactical');
  assert.equal(s.proxy, 'XYZ=X'); assert.equal(s.direction, 1); assert.equal(s.tclass, 'structural');
  assert.equal(s.entry, 101); assert.equal(s.stop, 97); assert.equal(s.target, 111); // +1.00 basis
  assert.equal(s.meta.gemini_entry, 100); assert.equal(s.meta.size_r, 0.5);
});

test('Neon triple and Pipeline Neon glued id, labelled with middots', () => {
  const neon = parseGeminiTrades('<tr><td>S07 Short AUD/USD</td><td>0.7000 / 0.7200 / 0.6600 (1R=0.0200)</td><td>HOLD</td></tr>');
  assert.equal(neon[0].proxy, 'AUDUSD=X'); assert.equal(neon[0].entry, 0.7); assert.equal(neon[0].stop, 0.72); assert.equal(neon[0].target, 0.66);
  assert.equal(neon[0].meta.size_r, null); // "(1R=" is the risk unit, not the size
  const pn = parseGeminiTrades('<b>P42</b><b>SHORT</b>EUR/CHF (+0.30R | +0.30R 1x) Entry 0.9300 &middot; Mark 0.9250 &middot; Stop 0.9400 &middot; Tgt 0.9100 &middot; 1.0R (long-vol) &middot; OPEN — HOLD');
  assert.equal(pn[0].pid, 'P42'); assert.equal(pn[0].proxy, 'EURCHF=X'); assert.equal(pn[0].stop, 0.94); assert.equal(pn[0].target, 0.91);
  assert.equal(pn[0].meta.size_r, 1);
});

test('a closed line is closed; a pair trade has no proxy', () => {
  const c = parseGeminiTrades('P43 Long USD/SGD (0.5R) Entry 1.3000 | Stop 1.2900 | Target 1.3200 | CLOSED — TIME-STOP EXECUTED');
  assert.equal(c[0].status, 'closed-view');
  assert.equal(geminiProxy('INDA / SHORT EWY').proxy, null);
  assert.equal(geminiProxy('Dec Gold Fut (GCZ26.CMX)').proxy, 'GCZ26.CMX');
  assert.equal(geminiProxy('USD/INR 3M NDF').proxy, 'INR=X');
});

test('an edition splits on its numbered bold headings and drops the admin block', () => {
  const html = `<div style="font-weight:700">MACRO TAKEAWAYS [Gemini] header</div><div>Top line text</div>
    <div style="font-weight:800;font-size:16px">1. TRADE BOOK [Gemini] &mdash; BOOK</div><div>P44 Long ABC Entry 1.00 Stop 0.90 Target 1.20</div>
    <div style="font-weight:800">2. THE LAST 24H IN 60 SECONDS</div><div>news</div>
    <div style="font-weight:800">7. ADMIN FLAGS</div><div>file ids</div>
    <div style="font-weight:800">9. OPEN QUESTIONS (Qxx) TRACKER</div><div>Q1 60%</div>`;
  const f = parseFeed({ id: 'x', subject: 'MACRO TAKEAWAYS [Gemini] — Sat 28 Nov 2026 [Carbon]', date: '2026-11-27T23:49:14Z', htmlBody: html })!;
  assert.equal(f.family, 'takeaways'); assert.equal(f.source, 'carbon'); assert.equal(f.d, '2026-11-28');
  assert.deepEqual(f.sections.map((s) => s.title), ['1. TRADE BOOK [Gemini] — BOOK', '2. THE LAST 24H IN 60 SECONDS', '9. OPEN QUESTIONS (Qxx) TRACKER']);
});

test('a vetoed line with no levels never takes the next card\'s levels (layout seen 30 Nov 2026, made-up levels)', () => {
  const html = `<p><b>Veto Lock:</b> <code>P45 Long USD/XYZ 1M 120.00/125.00 Call Spread</code> remains <code>VETOED BY USER (0.00R)</code>.</p>
    <p>• <b><code>S13</code> · SHORT ABC/USD Spot (0.5R)</b> · Entry <code>0.5000</code> (Opened 2026-11-01) · wStop <code>0.5200</code> / Target <code>0.4600</code> (<code>1R = 0.0200</code>)</p>`;
  const t = parseGeminiTrades(html);
  assert.deepEqual(t.map((x) => x.pid), ['S13']);
  assert.equal(t[0].entry, 0.5); assert.equal(t[0].stop, 0.52); assert.equal(t[0].direction, -1);
});

test('levels on the wrong side for the direction are refused', () => {
  assert.deepEqual(parseGeminiTrades('<p>P46: Long USD/XYZ Entry: 0.5000 | Stop: 0.5200 | Target: 0.4600</p>'), []);
  assert.equal(parseGeminiTrades('<p>P47: Long USD/XYZ Entry: 100.00 | Stop: 98.00 | Target: 104.00</p>').length, 1);
});

test('the last card of a table stays open when closed-ledger prose follows it (S08, 7 Dec 2026)', () => {
  const html = '<table><tr><td><b>S09</b> · LONG USD/XYZ 3M Fwd<br>(0.5R · long-vol)</td><td>Entry 10.00 spot · wStop 9.50 · Tgt 11.00</td>'
    + '<td>0.00R<br>OPEN — NEW</td></tr></table><p><b>Locked Closed Ledger (P01–P18):</b> 9W / 7L. TIME-STOP REACHED on another card.</p>';
  const [t] = parseGeminiTrades(html);
  assert.equal(t.pid, 'S09');
  assert.equal(t.status, 'open');
});

test('WHY and KILL are read into thesis and invalidation (R66)', () => {
  const [t] = parseGeminiTrades('<p>P48 · Short USD/XYZ Spot (1.0R) · Entry 1.5000 · Stop 1.5200 · Target 1.4600 · WHY: made-up policy gap, central bank hikes Wed · KILL: daily close above 1.5200 or the hike is skipped · OPEN — NEW</p>');
  assert.equal(t.thesis, 'made-up policy gap, central bank hikes Wed');
  assert.equal(t.invalidation, 'daily close above 1.5200 or the hike is skipped');
  const [u] = parseGeminiTrades('<p>S10 · LONG XYZ/ABC Spot (0.5R) · Entry 2.00 · wStop 1.90 · Target 2.30 · SIGNPOSTS Dec 19 (made-up meeting) — OPEN — HOLD</p>');
  assert.equal(u.thesis, null);
  assert.equal(u.invalidation, 'Dec 19 (made-up meeting)');
});

test('Neon ENTRY PROPOSALS rows give the reason and the kill (R66)', () => {
  const p = parseGeminiProposals('<p>ENTRY PROPOSALS (for the 06:10 Marker)<br>PROPOSAL | Short USD/XYZ Spot | USDXYZ=X | 1.4241 (made-up close) | 1.4385 | 1.3980 | 56% | 1.81 | +0.57R | 1.0R | made-up central bank hikes Wed | Daily close above 1.4385<br>PROPOSAL | Long Made-up Crude | ABCG27.NYM | 95.33 | 91.40 | 102.50 | 55% | 1.82 | +0.55R | 0.5R | made-up supply shock | settle below 91.40</p><p>Cross-Asset Correlation stuff</p>');
  assert.equal(p.length, 2);
  assert.deepEqual(p[0], { proxy: 'XYZ=X', direction: -1, why: 'made-up central bank hikes Wed', kill: 'Daily close above 1.4385' });
  assert.equal(p[1].proxy, 'ABCG27.NYM');
  assert.equal(p[1].kill, 'settle below 91.40');
});

// ---- 9 Dec 2026 review fixes (made-up cards and levels throughout) ----

test('A1: a card with no printed open date takes the edition date as opened and filled, flagged', () => {
  const line = 'P61 Long USD/XYZ Spot (1.0R) Entry 100.00 | Stop 98.00 | Target 104.00 | OPEN — NEW';
  const [t] = parseGeminiTrades(line, '2026-12-03');
  assert.equal(t.opened, '2026-12-03'); assert.equal(t.filled, '2026-12-03'); assert.equal(t.meta.filled_basis, 'edition date');
  const [p] = parseGeminiTrades(line.replace('(1.0R)', '(1.0R, opened 2026-12-01)'), '2026-12-03');
  assert.equal(p.filled, '2026-12-01'); assert.equal(p.meta.filled_basis, null);
  const [n] = parseGeminiTrades(line); // no edition date known: as before
  assert.equal(n.filled, null); assert.equal(n.meta.filled_basis, null);
});

test('A2: a time-stop is never the price stop; a stop over 50% from entry skips the card with a warning', () => {
  const [a] = parseGeminiTrades('P62 Long USD/XYZ Spot (1.0R) Entry 100.00 · Time-Stop 10 sessions · Stop 98.00 · Target 104.00 · OPEN');
  assert.equal(a.stop, 98);
  const [b] = parseGeminiTrades('P63 Long USD/XYZ Spot (1.0R) Entry 100.00 · Time-stop: 2026-12-19 · Hard Stop: 97.00 · Target 104.00 · OPEN');
  assert.equal(b.stop, 97);
  const [c] = parseGeminiTrades('P64 Short USD/XYZ Spot (1.0R) Entry 100.00 · TIME STOP 12 sessions · wStop 103.00 · Tgt 95.00 · OPEN');
  assert.equal(c.stop, 103);
  // only a time-stop: no price stop, so no card (it used to be a card with stop 10)
  assert.deepEqual(parseGeminiTrades('P65 Long USD/XYZ Spot Entry 100.00 · Time-Stop 10 sessions · Target 104.00 · OPEN'), []);
  assert.deepEqual(parseGeminiTrades('P65 Short USD/XYZ Spot Entry 100.00 · Stop: 2026-12-19 · Target 90.00 · OPEN'), []);
  const w: string[] = [];
  assert.deepEqual(parseGeminiTrades('P66 Long USD/XYZ Spot Entry 100.00 · Stop 10.00 · Target 104.00 · OPEN', null, w), []);
  assert.equal(w.length, 1); assert.match(w[0], /^P66: stop 10 is more than 50% from entry 100/);
  const w2: string[] = [];
  assert.equal(parseGeminiTrades('P67 Long USD/XYZ Spot Entry 100.00 · Stop 51.00 · Target 104.00 · OPEN', null, w2).length, 1);
  assert.deepEqual(w2, []);
});

test('A3: an explicit symbol in parentheses wins; names map through the allow-list; an unknown name gets no proxy', () => {
  const one = (s: string) => parseGeminiTrades(s)[0];
  assert.equal(one('P68 Long WTI Crude (CL=F) (0.5R) Entry 70.00 | Stop 66.00 | Target 78.00 | OPEN').proxy, 'CL=F');
  assert.equal(one('P68 Long Made-up Index (^MADE) Entry 70.00 | Stop 66.00 | Target 78.00 | OPEN').proxy, '^MADE');
  const u = one('P69 Long Zzqq Holdings (0.5R) Entry 70.00 | Stop 66.00 | Target 78.00 | OPEN');
  assert.equal(u.proxy, null); assert.equal(u.meta.proxy_unmapped, true); assert.equal(u.title, 'long Zzqq Holdings');
  const m = one('P69 Long HYG (0.5R) Entry 70.00 | Stop 66.00 | Target 78.00 | OPEN');
  assert.equal(m.proxy, 'HYG'); assert.equal(m.meta.proxy_unmapped, null);
  const px = (s: string, e?: number) => geminiProxy(s, e).proxy;
  assert.equal(px('WTI Crude'), 'CL=F'); assert.equal(px('Brent'), 'BZ=F'); assert.equal(px('Gold'), 'GC=F'); assert.equal(px('Copper'), 'HG=F');
  assert.equal(px('SPX'), '^GSPC'); assert.equal(px('S&P 500'), '^GSPC'); assert.equal(px('Nikkei 225'), '^N225'); assert.equal(px('Hang Seng'), '^HSI');
  assert.equal(px('KOSPI'), '^KS11'); assert.equal(px('DXY'), 'DX-Y.NYB'); assert.equal(px('HYG'), 'HYG');
  assert.equal(px('EUR/USD Spot'), 'EURUSD=X'); assert.equal(px('USD/JPY'), 'JPY=X'); assert.equal(px('USD/KRW 1M NDF'), 'KRW=X');
  assert.equal(geminiProxy('USD/KRW').asset_class, 'Asia FX'); assert.equal(geminiProxy('AUD/USD').asset_class, 'G10 FX');
  // the old first-capitalised-word guess is gone
  assert.equal(px('WTI'), 'CL=F'); assert.notEqual(px('US 10Y Note'), 'US'); assert.equal(px('ZZQQ'), null); assert.equal(px('Some Fund (ETF)'), null);
  // rates: the wording and the card's level must agree; no Yahoo series -> unmapped
  assert.equal(px('US 10Y Note', 110.5), 'ZN=F'); assert.equal(px('UST 10Y yield', 4.2), '^TNX'); assert.equal(px('UST 10Y', 4.2), '^TNX');
  assert.equal(px('UST 30Y yield', 4.6), '^TYX'); assert.equal(px('UST 5Y Note Fut', 108), 'ZF=F');
  assert.equal(px('US 10Y Note', 4.2), null); assert.equal(px('UST 10Y'), null); assert.equal(px('UST 2Y yield', 3.9), null);
  assert.equal(geminiProxy('JGB 10Y yield', 1.9).unmapped, true); assert.equal(px('Bund Fut', 130), null);
  // a name inside another instrument is not that instrument
  assert.equal(px('Gold Miners'), null); assert.equal(px('SPX put spread'), null); assert.equal(px('XAU/USD'), null);
});

test('A4: a pending or resting card is pending with no fill; an OPEN word first keeps it open', () => {
  const lv = 'Entry 100.00 · Stop 98.00 · Target 104.00';
  for (const w of ['PENDING', 'RESTING LIMIT', 'NOT FILLED', 'LIMIT AT 100.00']) {
    const [t] = parseGeminiTrades(`P70 Long USD/XYZ Spot (1.0R) ${lv} · ${w}`, '2026-12-03');
    assert.equal(t.status, 'pending', w); assert.equal(t.filled, null, w); assert.equal(t.meta.filled_basis, null, w);
  }
  const [o] = parseGeminiTrades(`P71 Long USD/XYZ Spot (1.0R) ${lv} · OPEN — HOLD · add-on RESTING LIMIT below`, '2026-12-03');
  assert.equal(o.status, 'open'); assert.equal(o.filled, '2026-12-03');
  // the later edition prints it OPEN: open, filled on that edition's date
  const [p] = parseGeminiTrades(`P70 Long USD/XYZ Spot (1.0R) ${lv} · OPEN — NEW`, '2026-12-04');
  assert.equal(p.status, 'open'); assert.equal(p.filled, '2026-12-04');
  // lower-case prose ("pending the meeting") is not a status
  const [q] = parseGeminiTrades(`P72 Long USD/XYZ Spot (1.0R) ${lv} · WHY: made-up, pending the meeting · OPEN — NEW`);
  assert.equal(q.status, 'open');
});

test('A5: a middot straight after the instrument, with no size in brackets, is still a card', () => {
  const [t] = parseGeminiTrades('P73 · LONG EUR/USD Spot · Entry 1.0800 · Stop 1.0700 · Target 1.1000');
  assert.equal(t.pid, 'P73'); assert.equal(t.proxy, 'EURUSD=X'); assert.equal(t.entry, 1.08); assert.equal(t.stop, 1.07); assert.equal(t.target, 1.1);
});

test('A6: rr is |target - entry| / |entry - stop| on the printed levels; null without a target', () => {
  const [t] = parseGeminiTrades('P74 · LONG EUR/USD Spot · Entry 1.0800 · Stop 1.0700 · Target 1.1000');
  assert.equal(t.rr, 2);
  const [f] = parseGeminiTrades('S22: Long USD/XYZ 3M NDF (0.5R) Entry: 100.00 (Spot ref 99.00) | Fri wStop: 96.00 | Target: 110.00 | HOLD');
  assert.equal(f.rr, 2.5); assert.equal(f.entry, 99);
  const [n] = parseGeminiTrades('P75 Long USD/XYZ Spot Entry 100.00 | Stop 98.00 | OPEN');
  assert.equal(n.rr, null);
});

test('A7: a card printed closed says on what basis and carries no result', () => {
  const [c] = parseGeminiTrades('P76 Long USD/XYZ (0.5R) Entry 1.3000 | Stop 1.2900 | Target 1.3200 | CLOSED — TIME-STOP EXECUTED', '2026-12-03');
  assert.equal(c.status, 'closed-view'); assert.match(String(c.meta.close_basis), /no exit price/);
  assert.equal('result_r' in c, false);
  const [o] = parseGeminiTrades('P77 Long USD/XYZ (0.5R) Entry 1.3000 | Stop 1.2900 | Target 1.3200 | OPEN');
  assert.equal(o.meta.close_basis, null);
});

test('A57-002: an NDF qualifier in parentheses still shifts the levels to spot', () => {
  const t = parseGeminiTrades('<tr><td>S13: Long USD/INR (3M NDF) (0.5R, opened 2026-12-02)</td><td>Entry: 90.00 (Spot ref 89.50)</td><td>Stop: 89.00 | Target: 92.00</td><td>OPEN — HOLD</td></tr>');
  assert.equal(t[0].proxy, 'INR=X');
  assert.equal(t[0].meta.gemini_forward, true);
  assert.equal(t[0].entry, 89.5); assert.equal(t[0].stop, 88.5); assert.equal(t[0].target, 91.5);
});

test('G10-15: a parenthesized forward without a spot basis stays identifiable', () => {
  const row = (suffix: string) => parseGeminiTrades('P91 Long USD/XYZ ' + suffix + ' Entry 10 | Stop 9 | Target 13 | OPEN')[0];
  const t = row('(3M NDF)');
  assert.equal(t.meta.gemini_forward, true);
  assert.equal(t.meta.spot_ref, null);
  assert.equal(t.entry, 10);
  assert.equal(row('Spot').meta.gemini_forward, undefined);
  for (const label of ['(3M) NDF', '(XYZ=X) 3M NDF', '(XYZ=X) (0.5R) (3M NDF)', '· 3M NDF', '| 3M Fwd',
    '(XYZ=X) Size: 0.5R | 3M NDF', 'Size: 1.0R · 3M Forward', '(XYZ=X) | Size 0.5R (1M Fwd)']) {
    assert.equal(row(label).meta.gemini_forward, true, label);
  }
  const spot = parseGeminiTrades('P92 Long USD/XYZ Entry 10 | Stop 9 | Target 13 | OPEN WHY: compare 3M NDF')[0];
  assert.equal(spot.meta.gemini_forward, undefined);
});

test('A57-009: a printed SGT entry time is kept on the fill', () => {
  const t = parseGeminiTrades('<tr><td>P50: Long ABC Size: 1.0R | Opened: 2026-12-11 08:15 SGT</td><td>Entry: $50.00</td><td>Stop: $49.00 | Target: $53.00</td><td>OPEN</td></tr>');
  assert.equal(t[0].opened, '2026-12-11'); assert.equal(t[0].filled, '2026-12-11 08:15 SGT');
});

// ---- 22 Dec 2026: new Gemini trades paused, the open ones run off (made-up cards and levels throughout) ----

test('a name that opens with a tenor is a card, open or pending', () => {
  const row = (status: string) => `P81 · LONG 10Y Made-up Treasury Futures (ZZH27.CBT) · 0.5R · ${status} Entry 110.000 (ref) · Mark 109.500 · Stop 108.00 (1R 2.0) · Target 112.00 (rr 1.00)`;
  const [t] = parseGeminiTrades(row('OPEN (Day 1/20)'), '2026-12-22');
  assert.equal(t.pid, 'P81'); assert.equal(t.status, 'open'); assert.equal(t.proxy, 'ZZH27.CBT'); assert.equal(t.asset_class, 'rates');
  assert.equal(t.entry, 110); assert.equal(t.stop, 108); assert.equal(t.target, 112); assert.equal(t.meta.size_r, 0.5);
  assert.equal(t.title, 'long 10Y Made-up Treasury Futures via ZZH27.CBT');
  assert.equal(parseGeminiTrades(row('PENDING FIRST-HOUR FILL'), '2026-12-22')[0].status, 'pending');
  for (const name of ['30-year Made-up Bond', '3M ABC/XYZ Fwd']) assert.equal(parseGeminiTrades(`P82 Short ${name} (0.5R) Entry 10.0 | Stop 11.0 | Target 8.0 | OPEN`).length, 1, name);
});

test('waiting to exit is an open trade, waiting to fill is not', () => {
  const st = (w: string) => parseGeminiTrades(`P83 · LONG ABC/XYZ Spot (ABCXYZ=X) · 0.5R · ${w} Entry 1.0000 · Mark 0.9900 · Stop 0.9800 · Target 1.0400`, '2026-12-22')[0];
  for (const w of ['PENDING FIRST-HOUR EXIT (Day 3/20 · KILL FIRED)', 'PENDING EXIT', 'TARGET HIT — PENDING FIRST-HOUR EXIT', 'EXIT PENDING · CLOSED at the next first hour']) {
    assert.equal(st(w).status, 'open', w); assert.equal(st(w).filled, '2026-12-22', w); assert.equal(st(w).meta.close_basis, null, w);
  }
  for (const w of ['PENDING FIRST-HOUR FILL', 'PENDING VERIFIED CLOSE PRINT']) assert.equal(st(w).status, 'pending', w);
});

// 23 Dec 2026: the first edition that prints no OPEN on its cards.
test('without the word OPEN, a reason or a heading that says closed does not close a trade', () => {
  const card = (name: string, levels: string, why: string, kill: string) => `<p><b>${name} · 0.5R · Day 2/20</b><br>${levels}<br><b>WHY:</b> ${why}<br><b>KILL:</b> ${kill}</p>\n`;
  const p91 = (why = 'DURATION: made-up 10Y cash closed 4.00% (-1bp) after a weak print', kill = 'NY close below 98.00') =>
    card('P91 · LONG 10Y Made-up Futures (ZZH27.CBT)', 'Entry: 100.50 (proxy fill) · Mark: 100.25 (-0.04% 1D) · MTM: -0.10R Unscaled · Stop: 98.00 · Target: 104.00', why, kill);
  const p92 = card('P92 · SHORT ABC/XYZ Spot (ABCXYZ=X)', 'Entry: 1.0500 · Mark: 1.0510 · Stop: 1.0700 · Target: 1.0100', 'GROWTH: slower than the other side', 'Daily NY close above 1.0700');
  const p90 = '<p><b>P90 · LONG Made-up Oil (ZZG27.NYM) · 0.5R · CLOSED 2026-12-22 at the target</b> · Entry $50.00 · Exit $55.00 (+1.25R)</p>\n';
  const st = (html: string) => Object.fromEntries(parseGeminiTrades(html, '2026-12-23').map((t) => [t.pid, t.status]));
  const heading = '<p><b>Closed Tactical (Last 3 Days: 2026-12-20 to 2026-12-23)</b></p>\n';
  const page = `<p><b>Active Tactical Positions (2 open · 1.0R / 3.0R cap)</b></p>\n${p91()}${p92}${heading}${p90}<p>Closed Tactical (P01-P90): +1.00R</p>\n<p>ENTRY PROPOSALS: none</p>`;
  assert.deepEqual(st(page), { P91: 'open', P92: 'open' });
  assert.equal(parseGeminiTrades(page, '2026-12-23')[1].invalidation, 'Daily NY close above 1.0700');
  assert.deepEqual(parseGeminiExits(page, '2026-12-23').map((x) => [x.pid, x.exit, x.closed, x.printed_r]), [['P90', 55, '2026-12-22', 1.25]]);
  // The other headings and remarks that can follow or fill a card.
  for (const h of ['CLOSED TACTICAL (LAST 3 DAYS)', 'CLOSED (LAST 3 DAYS): none', 'CLOSED IN THE LAST 3 DAYS: none', 'Closed P01-P90: +1.00R', 'PENDING FIRST-HOUR FILL: none', 'PENDING ORDERS: none'])
    assert.deepEqual(st(p92 + `<p>${h}</p>`), { P92: 'open' }, h);
  for (const w of ['the made-up strait is CLOSED to tankers', 'back in after the first try was stopped out', 'last target hit in March']) assert.deepEqual(st(p91(w)), { P91: 'open' }, w);
  // The status before the next card's id is the next card's.
  assert.deepEqual(st(p92 + '<p>CLOSED (STOP HIT) <b>P93 · SHORT USD/XYZ Spot (XYZ=X, 1.0R)</b><br>Entry 1.5000 (Fri 4 Dec) · Exit 1.5210 (Thu 10 Dec 17:00 ET)</p>'), { P92: 'open' });
  assert.deepEqual(st(p92 + '<table><tr><td>CLOSED</td><td>P93 · SHORT USD/XYZ Spot (XYZ=X, 1.0R)</td><td>exited last week</td></tr></table>'), { P92: 'open' });
  // A trade printed closed without an OPEN is still closed, before its reason or after it.
  for (const c of ['P94 · SHORT ABC (1.0R) · Entry $50.00 · Stop $51.00 · Target $47.00 · MTM +0.90R / +0.90R · <b>CLOSED (TIME STOP)</b>',
    'P94 · SHORT ABC (1.0R) · CLOSED · Entry $50.00 · Stop $51.00 · Target $47.00 · WHY: made up · KILL: Stop $51.00',
    'P94 · SHORT ABC (1.0R) · Entry $50.00 · Stop $51.00 · Target $47.00 · WHY: made up · KILL: Stop $51.00</td><td>+0.90R<br>CLOSED TO LEDGER (W)',
    'P94 · SHORT ABC (1.0R) · Entry $50.00 · Stop $51.00 · Target $47.00 · WHY: made up · KILL: Stop $51.00 · CLOSED',
    // A status in a table cell of its own, last or followed by another.
    '<table><tr><td>P94 · SHORT ABC (1.0R) · Entry $50.00 · Stop $51.00 · Target $47.00 · WHY: made up · KILL: Stop $51.00</td><td>CLOSED</td></tr></table>',
    '<table><tr><td>P94 · SHORT ABC (1.0R) · Entry $50.00 · Stop $51.00 · Target $47.00 · WHY: made up · KILL: Stop $51.00</td>\n<td style="x"><b>CLOSED</b></td><td>+0.90R</td></tr></table>'])
    for (const after of ['\n<p><b>P95 — VETOED</b></p>', '\n' + p92.replace('P92', 'P95'), '']) assert.equal(st(`<p>${c}</p>${after}`).P94, 'closed-view', c + after);
});

test('a printed exit is read from the prose line and from the row, with its day', () => {
  // Tuesday's edition: no date printed, so the exit is Monday's.
  const [a] = parseGeminiExits('<p>Closed Monday: P84 Long ABC/XYZ exited at 0.9950 (-0.25R/-0.13R, L; made-up kill). Closed Tactical Ledger (P01-P22, P84): +1.00R.</p>', '2026-12-22');
  assert.deepEqual(a, { pid: 'P84', direction: 1, live: false, entry: null, exit: 0.995, basis: null, closed: '2026-12-21', printed_r: -0.25, reason: null });
  const [b] = parseGeminiExits('CLOSED (STOP HIT) P85 · SHORT USD/XYZ Spot (XYZ=X, 1.0R) Entry 1.5000 (Fri 4 Dec) · Exit 1.5210 (1.520987, Thu 10 Dec 17:00 ET NY Close, Day 4/20)', '2026-12-11');
  assert.deepEqual([b.pid, b.direction, b.exit, b.closed, b.printed_r], ['P85', -1, 1.521, '2026-12-10', null]);
  const [c] = parseGeminiExits('S31 · SHORT Made-up (ABC ETF) · Entry $50.00 (Opened 2026-11-16) / Exit $40.00 Target Touch on Fri 20 Nov 2026', '2026-11-22');
  assert.deepEqual([c.exit, c.closed], [40, '2026-11-20']);
  // The same row with its levels: closed, not a card still open, and the R printed further on is read too.
  const row = 'P85 · SHORT USD/XYZ Spot (XYZ=X, 1.0R) Entry 1.5000 (Fri 4 Dec) · Exit 1.5210 (Thu 10 Dec 17:00 ET NY Close) · Stop 1.5200 / Target 1.4600 (1R = 0.0200) Realized: -1.05R Unscaled / -1.05R Sized (Status: L)';
  assert.equal(parseGeminiExits(row, '2026-12-11')[0].printed_r, -1.05);
  const [bt] = parseGeminiTrades(row, '2026-12-11');
  assert.equal(bt.status, 'closed-view'); assert.match(String(bt.meta.close_basis), /not settled/);
  // The day beside CLOSED is the day it closed, however old the row; one still to come is a plan.
  const day = (d: string) => parseGeminiExits(`P84 · LONG ABC/XYZ · CLOSED ${d} at the stop · Entry 1.0000 · Exit 0.9800 (-1.00R)`, '2026-12-22')[0]?.closed;
  assert.deepEqual(['2026-12-01', '2026-12-21', '2026-12-31'].map(day), ['2026-12-01', '2026-12-21', undefined]);
  const [d] = parseGeminiExits('P86 · LONG ABC/XYZ Spot · 0.5R · CLOSED 2026-12-30 at the time limit · Entry 1.0000 · Exit 1.0100 (+0.50R) · Stop 0.9800 · Target 1.0400', '2027-01-02');
  assert.deepEqual([d.exit, d.closed, d.printed_r, d.reason], [1.01, '2026-12-30', 0.5, 'time']);
  // An entry quoted twice, as Gemini prints a forward: the first quote is the one the card is held on.
  const [e] = parseGeminiExits('S32 · LONG USD/XYZ 3M Forward · 0.5R · CLOSED 2026-12-18 at the target · Entry 50.00 Spot ref / 49.70 3M Fwd · Exit 52.00 (+2.00R)', '2026-12-20');
  assert.deepEqual([e.entry, e.exit, e.reason], [50, 52, 'target']);
  // On a forward the word after the level names the price it left at; the other price in a bracket does not.
  const on = (w: string) => { const [f] = parseGeminiExits(`S33 · LONG USD/XYZ 3M NDF · 0.5R · CLOSED 2026-12-18 at the stop · Entry 50.00 · Exit 48.00${w}`, '2026-12-20'); return [f.exit, f.basis, f.printed_r]; };
  for (const w of [' spot (-1.00R)', ' (spot, -1.00R)', ' on spot (-1.00R)']) assert.deepEqual(on(w), [48, 'spot', -1], w);
  for (const w of [' forward (-1.00R)', ' NDF (-1.00R)', ' 3M fwd (-1.00R)', ' (NDF, -1.00R)']) assert.deepEqual(on(w), [48, 'forward', -1], w);
  assert.deepEqual([' NDF (spot 47.60) (-1.00R)', ' (spot 47.60)', ' (3M fwd 48.40)', ' (-1.00R)', ' (-1.00R) after a forward sale'].map((w) => on(w)[1]), ['forward', null, null, null, null]);
  // Sunday's edition goes back to Friday; a December day printed in January is last year's.
  assert.equal(parseGeminiExits('P87 Short ABC exited at 9.00', '2026-12-20')[0].closed, '2026-12-18');
  assert.equal(parseGeminiExits('P87 Short ABC exited at 9.00 (Wed 30 Dec 17:00 ET)', '2027-01-01')[0].closed, '2026-12-30');
});

test('a plan, a clock, a date, a count or an open row is never read as an exit', () => {
  for (const t of [
    'P88 Long ABC/XYZ to be exited at 1.0100 on Monday',
    'P88 Long ABC/XYZ would have exited at 1.0100 under the old rule',
    'P88 Long ABC/XYZ half exited at 1.0100, the rest runs',
    'P88 Long ABC/XYZ, Entry 1.0000, Stop 0.9800; P87 exited at 1.0100 (+0.50R)',
    'P88 Long ABC/XYZ exited at 07:00 SGT',
    'P88 · LONG ABC/XYZ · Entry 21.00 · Exit 20 Jan at the latest',
    'P88 · LONG ABC/XYZ · Entry 21.00 · Exit 20 sessions after the fill',
    'P88 · LONG ABC/XYZ · 0.5R · PENDING FIRST-HOUR EXIT Entry 1.0000 · Exit 1.0100 implied · Stop 0.9800',
    'P88 · LONG ABC/XYZ · 0.5R · OPEN (Day 4/20) Entry 1.0000 · Exit 1.0400 at target · Stop 0.9800',
    'P88 · LONG ABC/XYZ · Entry 1.0000 · Mark 1.0050 · Stop 0.9800 · Target 1.0400 · OPEN',
    // the status can follow the levels, and an exit with a day still to come is a plan
    'P88 Long ABC/XYZ Entry 1.0000 | Exit 1.0400 at target | Stop 0.9800 | Target 1.0400 | OPEN — HOLD',
    'P88 Long ABC/XYZ Entry 1.0000 | Exit 1.0400 (Mon 21 Dec) | Stop 0.9800 | Target 1.0400 | HOLD',
    'P88 Long ABC/XYZ Entry 1.0000 | Exit 1.0400 (31 Dec) | Stop 0.9800 | Target 1.0400',
    'P88 Long ABC/XYZ Entry 1.0000 | Exit 1.0400 | Stop 0.9800 | Target 1.0400',
    // the ledger under the last card is not that card's
    'P88 Long ABC/XYZ Entry 1.0000 | Stop 0.9800 | Target 1.0400 Locked Closed Ledger: DEF/XYZ Entry 1.0100 · Exit 1.0200 (Mon 21 Dec)',
  ]) assert.deepEqual(parseGeminiExits(t, '2026-12-22'), [], t);
  const [open] = parseGeminiTrades('P88 Long ABC/XYZ Entry 1.0000 | Exit 1.0400 at target | Stop 0.9800 | Target 1.0400 | OPEN — HOLD', '2026-12-22');
  assert.equal(open.status, 'open');
});

test('an exit in an edition that also lists the trade as live is marked, whichever comes first', () => {
  const gone = '<p>P88 Long ABC/XYZ Entry 10.00 | Exit 10.40 (+0.40R, Mon 21 Dec) | Stop 9.00 | Target 12.00</p>';
  const open = '<p>P88 Long ABC/XYZ Entry 10.00 | Stop 9.00 | Target 12.00 | OPEN — HOLD</p>';
  for (const t of [gone + open, open + gone]) assert.deepEqual(parseGeminiExits(t, '2026-12-22').map((x) => [x.pid, x.live]), [['P88', true]]);
  assert.deepEqual(parseGeminiExits(gone + open.replaceAll('P88', 'P89') + '<p>P88: LONG ABC/XYZ closed as above</p>', '2026-12-22').map((x) => [x.pid, x.live]), [['P88', false]]);
});

test('the result is worked out from the held levels and refused when it cannot be right', () => {
  const held = { direction: 1, entry: '1.0000', stop: '0.9800', target: '1.0400', meta: {} };
  const x = (o: object) => ({ pid: 'P89', direction: 1, live: false, entry: null, exit: 1, basis: null, closed: null, printed_r: null, reason: null, ...o }) as Parameters<typeof settleGeminiExit>[1];
  assert.deepEqual(settleGeminiExit(held, x({ exit: 0.995, printed_r: -0.25 })), { status: 'closed-view', exit_reason: 'view', result_r: -0.25, exit_px: 0.995 });
  assert.deepEqual(settleGeminiExit(held, x({ exit: 0.979 })), { status: 'closed-stop', exit_reason: 'stop', result_r: -1.05, exit_px: 0.979 });
  assert.deepEqual(settleGeminiExit(held, x({ exit: 1.041 })), { status: 'closed-target', exit_reason: 'target', result_r: 2.05, exit_px: 1.041 });
  assert.deepEqual(settleGeminiExit(held, x({ exit: 1.01, reason: 'time' })), { status: 'closed-time', exit_reason: 'time', result_r: 0.5, exit_px: 1.01 });
  // A forward card is held on spot. An exit on the forward moves by the card's own shift, one on spot does not (the R
  // Gemini prints runs from its forward entry either way), and without the word the two cannot be told apart.
  const fwd = { direction: -1, entry: 99, stop: 101, target: 95, meta: { gemini_forward: true, gemini_entry: 100, spot_ref: 99 } };
  assert.deepEqual(settleGeminiExit(fwd, x({ direction: -1, exit: 97, basis: 'forward', printed_r: 1.5 })), { status: 'closed-view', exit_reason: 'view', result_r: 1.5, exit_px: 96 });
  assert.deepEqual(settleGeminiExit(fwd, x({ direction: -1, exit: 96, basis: 'forward' })), { status: 'closed-target', exit_reason: 'target', result_r: 2, exit_px: 95 });
  assert.deepEqual(settleGeminiExit(fwd, x({ direction: -1, exit: 97, basis: 'spot', printed_r: 1.5 })), { status: 'closed-view', exit_reason: 'view', result_r: 1, exit_px: 97 });
  assert.match((settleGeminiExit(fwd, x({ direction: -1, exit: 97, printed_r: 1.5 })) as { refused: string }).refused, /without the word spot or forward/);
  // A forward card that prints no spot ref is marked on spot as printed: nothing to convert a forward exit with.
  const bare = { ...fwd, entry: 100, meta: { gemini_forward: true, gemini_entry: 100 } };
  assert.equal((settleGeminiExit(bare, x({ direction: -1, exit: 99, basis: 'spot' })) as { result_r: number }).result_r, 1);
  for (const basis of ['forward', null]) assert.ok('refused' in settleGeminiExit(bare, x({ direction: -1, exit: 99, basis })), String(basis));
  // Not a forward: the held fill counts, whatever level a later edition printed.
  assert.deepEqual(settleGeminiExit({ ...held, meta: { gemini_entry: 1.005 } }, x({ exit: 1.01 })), { status: 'closed-view', exit_reason: 'view', result_r: 0.5, exit_px: 1.01 });
  // The R beside the exit may be the sized one.
  assert.equal((settleGeminiExit({ ...held, meta: { size_r: 0.5 } }, x({ exit: 1.01, printed_r: 0.25 })) as { result_r: number }).result_r, 0.5);
  // Another side, another trade's entry, a result beyond any stop or target, an R that does not fit. An entry reprinted
  // a little off is still this trade, and the R beside it runs from that entry.
  for (const bad of [x({ direction: -1 }), x({ entry: 1.02, exit: 1.01 }), x({ exit: 0.93 }), x({ exit: 1.09 }), x({ exit: 0.995, printed_r: 0.8 })]) assert.ok('refused' in settleGeminiExit(held, bad), JSON.stringify(bad));
  assert.equal((settleGeminiExit(held, x({ entry: 1.004, exit: 1.01, printed_r: 0.3 })) as { result_r: number }).result_r, 0.5);
  assert.ok('refused' in settleGeminiExit({ ...held, stop: null }, x({})));
});
