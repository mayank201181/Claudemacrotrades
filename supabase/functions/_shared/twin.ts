// The option twin of a cash FX card (rule R18, a four-week trial from November 2026): the R01 structure that
// expresses the same view, bought at the card's own fill, with the premium as 1R. The digest writes one terms
// line in the card's block and nothing else; the premium at the fill, every mark, a touch, the settlement at
// the cut and an early close are all computed here from hourly bars with the convexity code, so no arithmetic
// of record is done by a model. A twin never touches the book, its caps or its scorecard.
//
//   TWIN: <struct> · strike <K, H or Kn/Kf> · cut <YYYY-MM-DD> · pay <ccy or -> · iv <x.x%> <source> · rr <±x.xx or -> · bf <x.xx or -> · carry <±x.xx%>
//
// struct is dig-up, dig-dn, ot-up, ot-dn, cs or ps (a twin is a directional view, so no no-touch). A cut given
// as a date is the 10:00 New York cut of that day; "YYYY-MM-DD HH:MM SGT" is taken as written. iv is an annual
// at-the-money implied vol; rr and bf are the 25-delta risk reversal (+ = base-currency calls over) and the
// smile butterfly, in vol points, as the market pack prints them (25-delta call vol = atm + bf + rr/2, put vol
// = atm + bf − rr/2). With rr given, the twin is priced and marked on that three-pillar smile, fixed for its
// life (first-order vanna-volga, the method fxopt.py uses): a digital and a spread directly; a touch as its
// at-the-money-vol value plus an overhedge, which is that value times what the smile does to the digital
// struck at its barrier, weighted by the chance of no touch. Against a vanna-volga touch with the same weight
// that is within about a point of payout for barriers priced 8% to 60%; a flat at-the-money vol misses by up
// to eight, and the 25-delta vol on the structure's own side by up to seven. It is a model's mid, not a
// dealer's quote. Without rr the twin is priced flat at the at-the-money vol.
// carry is the terms-currency rate less the base-currency rate, a year (the forward drift the market pack prints).
//
// THE TERMS PRICED ARE THE TERMS PRINTED (9 Dec 2026 desk review, "twin terms equal to the printed structure").
// Until then a line that left a term out, or wrote one in a form this file did not expect, was priced on a
// default with nothing said: no carry was a flat forward, no pay on a touch or a digital was a terms-currency
// payout, "iv 1M 7.8" was a 1% vol and "strike 1M 156.50" a strike of 1 (the first number in the field), a cut
// written "10:00 NY" was read as 10:00 Singapore, a second "strike" replaced the first, and a term under another
// name ("barrier", "expiry", "tenor") was dropped. Now every term the line prints must be read whole or the twin
// is skipped with the reason (twins_skipped, and twin_state "skipped: ..." on the dashboard):
//   - strike, cut, iv and carry are required on every twin, pay on a touch or a digital (a spread has none);
//   - a number is the field's first word (after an optional K, H, Kn or Kf label, or "~" on a vol), never a
//     number picked out of other text;
//   - a cut with a clock time names SGT or New York; a Tokyo or London cut is refused, since only the 10:00 New
//     York cut and a stated time are priced;
//   - a term given twice, a term this file does not know and a field with no value are refused ("barrier" is
//     read as strike and "expiry" as cut, each only when the other is not also printed).
// What R18 lets a line leave unprinted is still priced, and is said in `notes` (twins_notes): no rr is a flat
// at-the-money vol, no bf with an rr is a zero butterfly, "pay -" on a touch or a digital is the terms currency.
// The terms are those of the card's first priced line (twin_terms): R18 writes the line once, so a book copy
// that later prints another line does not re-strike the twin, and that too is a note. structureNotes compares
// the terms with the card's STRUCTURE line, which R18 does not make equal (a spread twin is struck REF/target
// with a 21- or 10-weekday cut whatever tenor and strikes STRUCTURE prefers): a difference is reported, not fixed.
import { type Bar, HOUR, zonedTime } from './marks.ts';
import {
  call, type ConvexCard, digital, earlyCloseR, forward, isBinary, liveSinceFill, markConvexity, normPdf, nyClose, oneTouch, parseSgt, premium, scoreR,
  type Struct, valueAtTime,
} from './convexity.ts';

export const TWIN_STRUCTS: readonly Struct[] = ['dig-up', 'dig-dn', 'ot-up', 'ot-dn', 'cs', 'ps'];
// R01's floor: a premium under 10% of the payout is not carded, and a model price is least reliable there.
export const TWIN_MIN_PREMIUM = 0.1;
const UP = new Set<string>(['dig-up', 'ot-up', 'cs']);
const G10 = new Set(['USD', 'EUR', 'JPY', 'GBP', 'CHF', 'CAD', 'AUD', 'NZD', 'SEK', 'NOK']);
// Rule R07's non-deliverable currencies, and onshore CNY: Yahoo's bars do not see their offshore hours, so a
// touch there would go unrecorded. A twin on them is a digital or a spread, which settle on one price at the cut.
const NDF = new Set(['INR', 'KRW', 'TWD', 'IDR', 'PHP', 'MYR', 'CNY']);
const DAY = 24 * HOUR;
const SGT = 8 * HOUR;

const num = (s: string | undefined | null): number | null => {
  const m = (s ?? '').replace(/[−–]/g, '-').replace(/(\d),(?=\d{3}(?!\d))/g, '$1').match(/[+-]?(?:\d+(?:\.\d*)?|\.\d+)/); // TS-07: leading-dot decimals
  const v = m ? parseFloat(m[0]) : NaN;
  return Number.isFinite(v) ? v : null;
};

// [base, terms] of an '=X' symbol: EURUSD=X → EUR, USD; a 3-letter symbol (JPY=X) is quoted against USD.
export function fxPair(proxy: string): [string, string] | null {
  const m = (proxy ?? '').trim().toUpperCase().match(/^([A-Z]{3})([A-Z]{3})?=X$/);
  return m ? (m[2] ? [m[1], m[2]] : ['USD', m[1]]) : null;
}

// R01's dealing-cost tier: 1 when both currencies are G10, else 2 (Asia and EM).
export function twinTier(proxy: string): 1 | 2 {
  const p = fxPair(proxy);
  return p && G10.has(p[0]) && G10.has(p[1]) ? 1 : 2;
}

const TERMS = new Set(['strike', 'cut', 'pay', 'iv', 'rr', 'bf', 'carry']);
const ALIAS: Record<string, string> = { barrier: 'strike', expiry: 'cut' };

// The terms line as a key/value record (its "TWIN:" label is optional); an error string when it cannot be read.
// Every field after the struct is "<term> <value>" with a term this file prices; nothing printed is dropped.
export function parseTwin(line: string): Record<string, string> | string {
  const toks = (line ?? '').replace(/^\s*TWIN:\s*/i, '').split(/\s+·\s+/).map((t) => t.trim()).filter(Boolean);
  if (!toks.length) return 'empty';
  const out: Record<string, string> = { struct: toks[0].toLowerCase() };
  for (const t of toks.slice(1)) {
    const sp = t.search(/\s/);
    const word = (sp > 0 ? t.slice(0, sp) : t).toLowerCase(), key = ALIAS[word] ?? word;
    if (!TERMS.has(key)) return `term "${word.slice(0, 20)}" not read`;
    if (sp <= 0) return `${key} has no value`;
    if (key in out) return `${key} given twice`;
    out[key] = t.slice(sp + 1).trim();
  }
  for (const k of ['strike', 'cut', 'iv', 'carry']) if (!out[k]) return `${k} missing`;
  return out;
}

// The number a field starts with (a typographic minus and thousands commas allowed), or null: a number further
// into the field is never taken ("iv 1M 7.8" is not a 1% vol).
const NUM_HEAD = /^[+\-−–]?(?:\d[\d,]*(?:\.\d*)?|\.\d+)(?=\s|%|$)/;
const head = (s: string | undefined | null): number | null => {
  const m = (s ?? '').trim().match(NUM_HEAD);
  return m ? num(m[0]) : null;
};

// The cut in ms UTC, or null. A date alone is the 10:00 New York cut of that weekday; with a clock time the
// field must name SGT or New York (NY, ET, EST, EDT). Another named cut (Tokyo, London) is not priced.
function twinCut(s: string): number | null {
  if (/\b(tokyo|tky|london|ldn)\b/i.test(s)) return null;
  const tm = s.match(/(\d{4}-\d{2}-\d{2})\D{1,3}(\d{1,2}):(\d{2})/);
  if (!tm) return /\d{1,2}:\d{2}/.test(s) ? null : nyCut(s);
  if (/\bSGT\b/i.test(s)) return parseSgt(s);
  if (!/\b(NY|New York|ET|EST|EDT)\b/i.test(s)) return null;
  const day = Date.parse(tm[1] + 'T00:00:00Z'), hh = Number(tm[2]), mm = Number(tm[3]);
  if (!Number.isFinite(day) || new Date(day).toISOString().slice(0, 10) !== tm[1] || hh > 23 || mm > 59) return null;
  return zonedTime(tm[1], hh, mm, 'America/New_York');
}

// 10:00 New York on a weekday date, in ms UTC.
function nyCut(s: string): number | null {
  const m = s.match(/\d{4}-\d{2}-\d{2}/);
  const t = m ? Date.parse(m[0] + 'T00:00:00Z') : NaN;
  // A16 TS09: a date that does not round-trip (2027-02-30 became 2 March) is refused
  if (!Number.isFinite(t) || new Date(t).toISOString().slice(0, 10) !== m![0] || new Date(t).getUTCDay() % 6 === 0) return null;
  return nyClose(m![0]) - 6 * HOUR;
}

// ---------- the smile ----------

// A twin is a convexity card priced at its at-the-money vol (`vol`), plus the 25-delta call and put vols when
// the terms line carried a risk reversal: σ per session, like `vol`, fixed for the twin's life.
export interface TwinCard extends ConvexCard { wings: { c: number; p: number } | null }

const Q25 = 0.6744897501960817; // Φ⁻¹(0.75): a 25-delta strike sits this many sd from the forward

// The undiscounted call on the forward F at strike K on a vanna-volga smile (Castagna and Mercurio, first order)
// through three pillars: the 25-delta put, the delta-neutral at-the-money straddle and the 25-delta call, forward
// deltas. sdA, sdC and sdP are the pillars' σ√n. It is what fxopt.py's Smile prices a vanilla at.
export function vvCall(F: number, K: number, sdA: number, sdC: number, sdP: number): number {
  const k1 = F * Math.exp(-Q25 * sdP + (sdP * sdP) / 2), k2 = F * Math.exp((sdA * sdA) / 2), k3 = F * Math.exp(Q25 * sdC + (sdC * sdC) / 2);
  const L = Math.log, vega = (k: number) => normPdf((L(F / k) + (sdA * sdA) / 2) / sdA);
  const x1 = ((vega(K) / vega(k1)) * (L(k2 / K) * L(k3 / K))) / (L(k2 / k1) * L(k3 / k1));
  const x3 = ((vega(K) / vega(k3)) * (L(K / k1) * L(K / k2))) / (L(k3 / k1) * L(k3 / k2));
  const bs = (k: number, sd: number) => call('lognormal', F, k, sd);
  return bs(K, sdA) + x1 * (bs(k1, sdP) - bs(k1, sdA)) + x3 * (bs(k3, sdC) - bs(k3, sdA));
}

// V on the smile as a share of the maximum payout, with the spot short of a touch's barrier; null where the
// smile gives nothing usable (far outside the pillars a first-order smile can leave 0 to 1).
export function smileShare(c: Pick<ConvexCard, 'struct' | 'k' | 'kf' | 'basePay'>, S: number, F: number, sdA: number, sdC: number, sdP: number): number | null {
  const cv = (k: number) => vvCall(F, k, sdA, sdC, sdP);
  // Pays 1 beyond K on the upside: −dC/dK with the smile's slope in it; in the base currency, the
  // asset-or-nothing call over the forward.
  const digUp = (k: number) => {
    const h = 1e-4 * k, t = -(cv(k + h) - cv(k - h)) / (2 * h);
    return c.basePay ? (cv(k) + k * t) / F : t;
  };
  const dig = (up: boolean, k: number) => (up ? digUp(k) : 1 - digUp(k));
  let v: number;
  switch (c.struct) {
    case 'dig-up': v = dig(true, c.k); break;
    case 'dig-dn': v = dig(false, c.k); break;
    case 'ot-up': case 'ot-dn': {
      // The overhedge: the smile's proportional effect on the digital struck at the barrier, applied to the
      // touch and weighted by the chance of no touch (the hedge comes off when the barrier trades).
      const up = c.struct === 'ot-up', flat = digital('lognormal', up, F, c.k, sdA, c.basePay);
      if (!(flat > 1e-4)) return null;
      const tv = oneTouch('lognormal', S, F, c.k, sdA, c.basePay);
      v = tv * (1 + (1 - tv) * (dig(up, c.k) / flat - 1));
      break;
    }
    case 'cs': v = (cv(c.k) - cv(c.kf!)) / (c.kf! - c.k); break;
    case 'ps': v = (cv(c.k) - (F - c.k) - (cv(c.kf!) - (F - c.kf!))) / (c.k - c.kf!); break;
    default: return null;
  }
  return Number.isFinite(v) && v > -0.02 && v < 1.02 ? Math.min(1, Math.max(0, v)) : null;
}

// V of a twin at `spot` and time t0: on its smile when it has one, else at the at-the-money vol. tv is the
// at-the-money-vol value, the desk's theoretical value, kept beside the premium.
export function twinValue(c: TwinCard, spot: number, t0: number): { v: number; tv: number; n: number } {
  const flat = valueAtTime(c, spot, t0);
  const w = c.wings;
  // No smile, under half a session left, or a touch already through its barrier: the flat value stands.
  if (!w || !(flat.n >= 0.5) || (c.struct.startsWith('ot') && flat.v >= 1)) return { v: flat.v, tv: flat.v, n: flat.n };
  const rt = Math.sqrt(flat.n);
  const sv = smileShare(c, spot, forward(spot, c.carry, flat.d), c.vol * rt, w.c * rt, w.p * rt);
  return { v: sv ?? flat.v, tv: flat.v, n: flat.n };
}

// The twin as a convexity card, before its premium is known (markTwin sets p0fill from the fill).
// `direction` is the linear card's: +1 long the proxy's own number, −1 short.
// `notes`, when given, collects what the line left unprinted and the value priced in its place.
export function twinCard(proxy: string, line: string, direction: number, notes: string[] = []): TwinCard | string {
  const pair = fxPair(proxy);
  if (!pair) return 'a twin needs a single FX proxy';
  const kv = parseTwin(line);
  if (typeof kv === 'string') return kv;
  const struct = kv.struct as Struct;
  if (!TWIN_STRUCTS.includes(struct)) return `struct ${kv.struct}`;
  if (direction !== 0 && UP.has(struct) !== direction > 0) return `struct ${struct} on a ${direction > 0 ? 'long' : 'short'} card`;
  if (struct.startsWith('ot') && pair.some((c) => NDF.has(c))) return `struct ${struct}: the bars cannot see an offshore touch on ${pair.join('')}`;
  const spread = struct === 'cs' || struct === 'ps';
  // Each strike is a number alone, after an optional K, H, Kn or Kf label.
  const ks = kv.strike.split('/').map((x) => { const m = x.trim().match(/^(?:(?:K|H|Kn|Kf)\s*=?\s*)?([\d.,]+)$/i); return m ? num(m[1]) : null; });
  if (ks.length !== (spread ? 2 : 1) || ks.some((x) => x == null || !(x > 0))) return `strike ${kv.strike}`;
  const [k, kf] = ks as number[];
  if (spread && (struct === 'cs' ? !(k < kf) : !(k > kf))) return `strike ${kv.strike}: Kn is the strike nearer the spot`;
  const cut = twinCut(kv.cut);
  if (cut == null) return `cut ${kv.cut}`;
  const iv = head(kv.iv.replace(/^\s*~\s*/, ''));
  if (iv == null || !(iv >= 0.5 && iv <= 80)) return `iv ${kv.iv}`;
  const blank = (x: string | undefined) => x == null || /^(-|n\/a)?$/i.test(x.trim());
  const rr = blank(kv.rr) ? null : head(kv.rr), bf = blank(kv.bf) ? 0 : head(kv.bf);
  if (kv.rr == null) notes.push('rr not printed: priced flat at the at-the-money vol');
  else if (rr != null && kv.bf == null) notes.push('bf not printed: priced with a zero butterfly');
  if (!blank(kv.rr) && (rr == null || !(Math.abs(rr) <= 15))) return `rr ${kv.rr}`;
  if (bf == null || !(bf >= -1 && bf <= 5)) return `bf ${kv.bf}`;
  // The 25-delta vols; a wing under a quarter of the at-the-money vol is a misprint, not a smile.
  const wc = rr == null ? iv : iv + bf + rr / 2, wp = rr == null ? iv : iv + bf - rr / 2;
  if (!(Math.min(wc, wp) >= iv / 4)) return `rr ${kv.rr} against iv ${kv.iv}`;
  const perSession = (annualPct: number) => annualPct / 100 / Math.sqrt(252);
  // "carry -" is not a rate: the forward drift is a term of the twin. A57-006: the number must carry its unit,
  // % a year or bp (converted); a bare or other-unit number is refused, never read as a percentage.
  const cm = (kv.carry ?? '').trim().match(/^([+\-−–]?(?:\d+(?:\.\d*)?|\.\d+))\s*(%|bps?\b)/i);
  const cv = cm ? num(cm[1]) : null;
  const cy = cv == null ? null : /^bp/i.test(cm![2]) ? cv / 100 : cv;
  if (cy == null || !(Math.abs(cy) <= 25)) return `carry ${kv.carry} (needs a unit: % a year or bp)`;
  // A touch or a digital pays in a currency the line must name; a spread has no payout currency.
  if (!spread && kv.pay == null) return 'pay missing';
  const pay = ((kv.pay ?? '-').trim().toUpperCase().match(/^(?:[A-Z]{3}|-)(?=\s|$)/) ?? ['?'])[0];
  if (pay !== '-' && !pair.includes(pay)) return `pay ${kv.pay}`;
  if (!spread && pay === '-') notes.push(`pay -: paid in the terms currency (${pair[1]})`);
  return {
    struct, k, kf: spread ? kf : null, model: 'lognormal', fx: true, basePay: pay === pair[0], carry: cy / 100, cut,
    vol: perSession(iv), p0: null, p0fill: 0, wings: rr == null ? null : { c: perSession(wc), p: perSession(wp) },
  };
}

// The end of the hourly bar a view or reader close was dealt on: among the bars ending on the closed SGT date,
// the one whose close is nearest the book's closing mark, when it is within 5 parts in 10,000; else null.
export function exitBar(hourly: Bar[], closedDate: string, px: number | null): number | null {
  const d0 = Date.parse(closedDate + 'T00:00:00Z') - SGT;
  if (px == null || !(px > 0) || !Number.isFinite(d0)) return null;
  let best: Bar | null = null;
  for (const b of hourly) {
    const end = b.ts + HOUR;
    if (end < d0 || end >= d0 + DAY) continue; // A14 TS-11: the Singapore close date as a half-open day
    if (!best || Math.abs(b.c - px) < Math.abs(best.c - px)) best = b;
  }
  return best && Math.abs(best.c / px - 1) <= 5e-4 ? best.ts + HOUR : null;
}

export interface TwinMark {
  state: 'open' | 'touch' | 'expiry' | 'view';
  r: number;            // R on the premium: V ÷ p0fill − 1 while open, the settled or early-close figure once closed
  v: number;            // value as a share of the maximum payout
  p0fill: number;       // premium paid at the fill, share of the payout (the smile price plus R01's dealing cost)
  tv: number;           // its value at the fill at the at-the-money vol, share of the payout
  vol: number;          // the annual at-the-money vol, per cent
  fill_px: number;      // spot at the fill: the open of the first hourly bar at or after the card's fill time
  as_of: number;        // ms UTC of the mark, touch, settlement or early close
  px: number | null;    // the price behind it
  left_n: number;       // sessions left to the cut (0 once closed)
}

export interface TwinOpts {
  // The linear card's own exit when it closed on a changed view or a reader's close: the twin closes with it
  // (R01 EARLY CLOSE). A stop, target or time exit is not passed, so the twin runs on to a touch or its cut.
  early?: { ts: number; px: number | null } | null;
  // The premium and fill price stored at the first mark; given, they are not recomputed (Yahoo revises old bars).
  frozen?: { p0fill: number; fill_px: number; tv: number } | null;
  // A16 TS01: only the live feed (dash-mark) may count the running hour's high and low.
  liveSnapshot?: boolean;
}

// Marks one twin. `hourly` carries `live` (liveSinceFill) and reaches back to the fill. Touches are judged on
// live hourly bars only: Yahoo's daily FX closes are too often stale to settle anything on.
// Returns an error string when the twin cannot be priced.
export function markTwin(card0: TwinCard, hourly: Bar[], fillTs: number, now: number, tier: 1 | 2, opts: TwinOpts = {}): TwinMark | string {
  let p0fill: number, fillPx: number, tv: number;
  if (opts.frozen && opts.frozen.p0fill > 0) ({ p0fill, fill_px: fillPx, tv } = opts.frozen);
  else {
    const fb = hourly.find((b) => b.ts >= fillTs);
    if (!fb || fb.ts - fillTs > 3 * DAY) return 'no hourly bar at the fill';
    const at = twinValue(card0, fb.o, fb.ts);
    if (!(at.n >= 1)) return 'cut within a session of the fill';
    p0fill = premium(at.v, isBinary(card0.struct), tier);
    fillPx = fb.o;
    tv = at.tv;
    if (!(p0fill >= TWIN_MIN_PREMIUM)) return `premium ${(p0fill * 100).toFixed(1)}% of payout at the fill, under the 10% floor`;
    if (!(p0fill <= 0.9)) return `premium ${(p0fill * 100).toFixed(1)}% of payout at the fill: already through its level`;
  }
  const card: TwinCard = { ...card0, p0fill };
  const e = opts.early;
  const end = e && e.ts > fillTs && e.ts < card.cut && e.ts <= now ? e.ts : null;
  // An early close at `end` sees only the bars that had ended by then; the last of them prices it (markConvexity
  // leaves out a bar still running at `end` when later bars exist, TS-01).
  const m = markConvexity(card, hourly, [], fillTs, end ?? now, end == null && opts.liveSnapshot === true);
  if (!m) return 'no live hourly bars';
  const base = { p0fill, tv, fill_px: fillPx, vol: card.vol * Math.sqrt(252) * 100 };
  if (m.paid != null) {
    const touch = m.touched_at != null;
    return { ...base, state: touch ? 'touch' : 'expiry', r: m.r, v: m.paid, as_of: touch ? m.touched_at! : card.cut, px: touch ? m.touched_px : m.settled_px, left_n: 0 };
  }
  if (end != null) {
    const px = e!.px ?? m.price;
    const v = twinValue(card, px, end).v;
    return { ...base, state: 'view', r: earlyCloseR(isBinary(card.struct), v, p0fill, tier), v, as_of: end, px, left_n: 0 };
  }
  // The running mark, on the smile: the last live bar's close, valued at that bar's end.
  const v = twinValue(card, m.price, Math.min(m.as_of + HOUR, now, card.cut)).v;
  return { ...base, state: 'open', r: scoreR(v, p0fill), v, as_of: m.as_of, px: m.price, left_n: m.left_n };
}

// What dash-mark stores in the trade's meta (strings, like every other meta value). `line` is the terms line
// the mark was made from: it is kept as twin_terms, so a later edit of the book's line cannot re-strike the twin.
export function twinMeta(m: TwinMark | string, line: string): Record<string, string> {
  if (typeof m === 'string') return { twin_state: `skipped: ${m}` };
  return {
    twin_terms: line.replace(/^\s*TWIN:\s*/i, '').trim(), twin_state: m.state, twin_r: m.r.toFixed(2), twin_v: (m.v * 100).toFixed(1),
    twin_p0: (m.p0fill * 100).toFixed(1), twin_tv: (m.tv * 100).toFixed(1), twin_vol: m.vol.toFixed(2), twin_fill: String(+m.fill_px.toPrecision(8)),
    twin_px: m.px == null ? '-' : String(+m.px.toPrecision(8)), twin_asof: new Date(m.as_of).toISOString(), twin_left: m.left_n.toFixed(1),
  };
}

// The premium, theoretical value and fill price of an earlier mark, read back from the meta; null before the first mark.
export function twinFrozen(meta: Record<string, string>): { p0fill: number; fill_px: number; tv: number } | null {
  const p0 = num(meta.twin_p0), px = num(meta.twin_fill), tv = num(meta.twin_tv);
  if (!(p0 != null && p0 > 0 && px != null && px > 0)) return null;
  return { p0fill: Math.round(p0 * 10) / 1000, fill_px: px, tv: Math.round((tv ?? p0) * 10) / 1000 }; // tenths of a point, as premium() prints
}

// One card's twin, from the trade row to what dash-mark stores. `raw` is the proxy's hourly history (6 months),
// `closing` the book's closing mark when the card closed on a changed view or a reader's close (a spot price).
// A twin that already holds a mark keeps it through a failure (a Yahoo outage, say): `meta` is then null.
// `notes` (dash-mark's twins_notes) never changes the mark: see the head of this file.
export interface TwinTrade {
  proxy: string; direction: number | string | null; status: string; filled: string | null; closed: string | null;
  meta: Record<string, string> | null; structure?: string | null;
}
const sameLine = (a: string, b: string) => a.replace(/^\s*TWIN:\s*/i, '').replace(/\s+/g, ' ').trim() === b.replace(/^\s*TWIN:\s*/i, '').replace(/\s+/g, ' ').trim();
export function scoreTwin(t: TwinTrade, raw: Bar[], closing: number | null, now: number, liveSnapshot = false): { meta: Record<string, string> | null; skipped: string | null; notes: string[] } {
  const meta = t.meta ?? {};
  const line = meta.twin_terms ?? meta.twin ?? '';
  const frozen = twinFrozen(meta);
  const notes: string[] = [];
  const fail = (why: string) => ({ meta: frozen ? null : twinMeta(why, line), skipped: why, notes });
  if (meta.twin_terms && meta.twin && !sameLine(meta.twin, meta.twin_terms)) {
    notes.push('the book now prints another TWIN line; the twin stays on the terms it was first priced on (R18: written once)');
  }
  // The struct must point the card's way, so a card with no side cannot carry a twin.
  const dir = Number(t.direction ?? 0);
  if (dir !== 1 && dir !== -1) return fail('the card has no direction');
  const card = twinCard(t.proxy, line, dir, notes);
  if (typeof card === 'string') return fail(card);
  notes.push(...structureNotes(t.structure, card));
  const fillTs = parseSgt(t.filled ?? undefined);
  if (fillTs == null) return fail('no fill time');
  const h = liveSinceFill(raw, fillTs, true);
  let early: TwinOpts['early'] = null;
  if (t.status === 'closed-view' || t.status === 'closed-reader') {
    const d = (t.closed ?? '').match(/\d{4}-\d{2}-\d{2}/)?.[0];
    if (!d) return fail('closed date missing');
    // With no bar matching the closing mark, 09:00 SGT: the close of the first hour after a morning run.
    early = { ts: exitBar(h, d, closing) ?? Date.parse(d + 'T01:00:00Z'), px: closing };
  }
  const m = markTwin(card, h, fillTs, now, twinTier(t.proxy), { early, frozen, liveSnapshot });
  return typeof m === 'string' ? fail(m) : { meta: twinMeta(m, line), skipped: null, notes };
}

// Where the twin's terms differ from the card's STRUCTURE line, as far as that prose can be read: the kind of
// structure, a spread's two strikes or the level beside "one-touch" or "digital", and a "cut" or "exp" day.
// Nothing found in the prose gives no note. R18 strikes a twin on the card's own REF and target and sets its
// cut by weekday count, so a difference here is the rule at work, reported so that it is seen.
const MON = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
export function structureNotes(structure: string | null | undefined, card: Pick<TwinCard, 'struct' | 'k' | 'kf' | 'cut'>): string[] {
  const s = structure ?? '', out: string[] = [];
  if (!s.trim()) return out;
  const kind = /\bput spread\b/i.test(s) ? 'ps' : /\bcall spread\b/i.test(s) ? 'cs' : /\bone[- ]touch\b/i.test(s) ? 'ot' : /\bdigital\b/i.test(s) ? 'dig' : null;
  const mine = card.struct.replace(/-(up|dn)$/, '');
  if (kind && kind !== mine) out.push(`STRUCTURE names a ${kind}, the twin is a ${card.struct}`);
  const same = (a: number, b: number) => Math.abs(a - b) <= 1e-9 * Math.max(Math.abs(a), Math.abs(b), 1);
  if (kind === mine && card.kf != null) {
    const m = s.match(/(\d[\d,]*(?:\.\d+)?)\s*\/\s*(\d[\d,]*(?:\.\d+)?)\s+(?:put|call) spread/i);
    const a = m ? num(m[1]) : null, b = m ? num(m[2]) : null;
    if (a != null && b != null && !(same(a, card.k) && same(b, card.kf))) out.push(`STRUCTURE strikes ${m![1]}/${m![2]}, the twin's are ${card.k}/${card.kf}`);
  } else if (kind === mine) {
    const m = s.match(/(\d[\d,]*(?:\.\d+)?)\s+(?:one[- ]touch|digital)/i) ?? s.match(/(?:one[- ]touch|digital)\D{0,12}?(\d[\d,]*(?:\.\d+)?)/i);
    const a = m ? num(m[1]) : null;
    if (a != null && !same(a, card.k)) out.push(`STRUCTURE level ${m![1]}, the twin's is ${card.k}`);
  }
  const d = s.match(/\b(?:cut|exp(?:iry|ires)?)\.?\s+(\d{1,2})\s+([A-Za-z]{3})/i);
  const mo = d ? MON.indexOf(d[2].toLowerCase()) : -1;
  if (d && mo >= 0) {
    // the twin's cut as a New York calendar day (the cut is 10:00 New York, or a stated time)
    const ny = new Date(card.cut - 5 * HOUR);
    if (ny.getUTCDate() !== Number(d[1]) || ny.getUTCMonth() !== mo) out.push(`STRUCTURE says ${d[0].trim()}, the twin's cut is ${ny.toISOString().slice(0, 10)}`);
  }
  return out;
}
