// The Gemini Macro Takeaways editions (Carbon, Neon, Pipeline Neon) in the app (28 Nov 2026).
// Each edition is stored whole as a 'takeaways' feed row (sections split on its numbered headings), and the
// Gemini book's open trades (Pxx tactical, Sxx structural) are lifted from the Carbon and Pipeline Neon
// trade-book lines so dash-mark can mark them with our own prices. Gemini's own marks and R are kept in meta
// only: its levels are often wrong, so the app's R for an open Gemini trade is ours.
import { stripTags } from './parse.ts';

export interface GeminiTrade {
  pid: string; title: string; status: string; direction: number; tclass: string; asset_class: string | null;
  proxy: string | null; opened: string | null; filled: string | null; entry: number | null; ref: number | null;
  stop: number | null; target: number | null; rr: number | null; structure: string; meta: Record<string, unknown>;
  thesis: string | null; invalidation: string | null;
}

// R66 (7 Dec 2026, owner's ask): every Gemini card carries "WHY: <one line> · KILL: <what invalidates it>". Read them
// when printed; structural lines from the Marker carry "SIGNPOSTS ..." which stands in for KILL.
const clip = (s: string | undefined) => {
  const v = (s ?? '').replace(/\s+/g, ' ').trim().replace(/[\s·|—-]+$/, '');
  return v ? v.slice(0, 400) : null;
};
export function geminiRationale(seg: string): { thesis: string | null; invalidation: string | null } {
  const why = seg.match(/\b(?:WHY|RATIONALE|THESIS)\s*:\s*(.+?)(?=\s*(?:·|\||\bKILL\s*:|\bINVALIDATION\s*:|\bSIGNPOSTS\b|\bOPEN\b\s*[—-]|$))/i)?.[1];
  const kill = seg.match(/\b(?:KILL|INVALIDATION|INVALIDATED IF)\s*:\s*(.+?)(?=\s*(?:·|\||\bOPEN\b\s*[—-]|\bWHY\s*:|$))/i)?.[1]
    ?? seg.match(/\bSIGNPOSTS\s*:?\s*(.+?)(?=\s*(?:—\s*OPEN\b|\|)|$)/i)?.[1];
  return { thesis: clip(why), invalidation: clip(kill) };
}

const num = (s: string | undefined): number | null => {
  if (!s) return null;
  const v = Number(s.replace(/[$,]/g, ''));
  return Number.isFinite(v) ? v : null;
};

// Yahoo symbol for the instrument as Gemini names it; null when we cannot mark it (a pair trade, an unknown name).
// 9 Dec 2026 review: the old fallback took the first capitalised word as a US ticker ("WTI Crude" -> the equity WTI,
// "US 10Y Note" -> US, "SPX" -> SPX). Now, in this order: (1) a symbol the card prints in parentheses wins; (2) a
// currency pair; (3) the explicit allow-list below; anything else gets NO proxy and `unmapped: true`, never a guess.
// `entry` (the card's printed level) settles a rates name that could be a yield or a futures price.
type Px = { proxy: string | null; asset_class: string | null; unmapped?: boolean };
// Words in parentheses that are never a ticker.
const NOT_TICKER = /^(ETF|ETN|ADR|USD|EUR|JPY|GBP|AUD|NZD|CAD|CHF|CNH|CNY|SGD|HKD|KRW|INR|TWD|IDR|MYR|THB|PHP|UST|JGB|OIS|NDF|FWD|OTC|ATM|OTM|ITM|FX|NEW|OPEN|HOLD|LONG|SHORT|CALL|PUT|SPOT|CASH|FUT|TBD|NA|EM|DM|US|UK|EU|ECB|FED|BOJ|BOE|PBOC|RBA|CPI|GDP|PMI|NFP|WHY|KILL)$/;
// ETFs the Gemini book prints as a bare ticker; each marks as itself.
const ETFS = new Set(['HYG', 'LQD', 'JNK', 'EMB', 'TLT', 'IEF', 'SHY', 'TIP', 'SPY', 'QQQ', 'IWM', 'DIA', 'EEM', 'EFA', 'FXI', 'KWEB', 'MCHI', 'EWJ',
  'EWY', 'EWT', 'EWZ', 'EWW', 'EWG', 'EWU', 'EWA', 'EWH', 'EWS', 'INDA', 'GLD', 'SLV', 'USO', 'BNO', 'UNG', 'CPER', 'GDX', 'XLE', 'XLF', 'XLK',
  'XLU', 'XLV', 'XLI', 'XLP', 'XLY', 'XLB', 'SMH', 'SOXX', 'KRE', 'XBI', 'UUP', 'VXX']);
// Name -> symbol. Commodities are the front futures (the card's levels are futures prices, not ETF prices).
const NAMED: [RegExp, string, string][] = [
  [/\bbrent\b/i, 'BZ=F', 'commodities'], [/\bWTI\b|\bcrude\b/i, 'CL=F', 'commodities'],
  [/\b(?:nat(?:ural)?\.?\s*gas|natgas)\b/i, 'NG=F', 'commodities'], [/\bgold\b|\bXAU\b/i, 'GC=F', 'commodities'],
  [/\bsilver\b|\bXAG\b/i, 'SI=F', 'commodities'], [/\bcopper\b/i, 'HG=F', 'commodities'],
  [/\b(?:DXY|dollar index)\b/i, 'DX-Y.NYB', 'G10 FX'],
  [/\b(?:E-?mini S&P|S&P 500 (?:e-?mini|fut\w*)|SPX fut\w*)/i, 'ES=F', 'equities'], [/\b(?:E-?mini Nasdaq|Nasdaq 100 fut\w*|NDX fut\w*)/i, 'NQ=F', 'equities'],
  [/\b(?:SPX|S&P ?500)\b/i, '^GSPC', 'equities'], [/\b(?:NDX|Nasdaq[- ]?100)\b/i, '^NDX', 'equities'],
  [/\b(?:DJIA|Dow Jones)\b/i, '^DJI', 'equities'], [/\b(?:RUT|Russell 2000)\b/i, '^RUT', 'equities'], [/\bVIX\b/, '^VIX', 'equities'],
  [/\b(?:SX5E|Euro ?Stoxx 50)\b/i, '^STOXX50E', 'equities'], [/\bDAX\b/, '^GDAXI', 'equities'], [/\bFTSE 100\b/i, '^FTSE', 'equities'],
  [/\bCAC 40\b/i, '^FCHI', 'equities'], [/\b(?:NKY|Nikkei(?: 225)?)\b/i, '^N225', 'equities'], [/\bTOPIX\b/i, '^TPX', 'equities'],
  [/\b(?:HSCEI)\b/, '^HSCE', 'equities'], [/\b(?:HSI|Hang Seng)\b/i, '^HSI', 'equities'], [/\bKOSPI\b/i, '^KS11', 'equities'],
  [/\b(?:TWSE|TAIEX)\b/i, '^TWII', 'equities'], [/\b(?:AS51|ASX 200)\b/i, '^AXJO', 'equities'], [/\bNifty(?: 50)?\b/i, '^NSEI', 'equities'],
  [/\bCSI ?300\b/i, '000300.SS', 'equities'], [/\b(?:STI|Straits Times)\b/, '^STI', 'equities'],
];
// US Treasury tenor -> [yield index, future]. Yahoo has no 2Y yield series, and none for JGB or Bund yields or
// futures, so those stay unmapped (as in scripts/apps_script/Sleeve.gs).
const UST: Record<string, [string | null, string]> = { '2': [null, 'ZT=F'], '5': ['^FVX', 'ZF=F'], '10': ['^TNX', 'ZN=F'], '30': ['^TYX', 'ZB=F'] };
function ratesProxy(s: string, entry: number | null | undefined): Px | null {
  if (/\b(?:JGB|Bund|Gilt|OAT|BTP|ACGB|KTB)s?\b/i.test(s)) return { proxy: null, asset_class: 'rates', unmapped: true };
  const m = s.match(/\b(?:UST|US|U\.S\.|Treasury|T-?Note|T-?Bond)\b[^0-9]{0,12}(2|5|10|30)\s*-?\s*(?:Y|yr|year)\b/i) ?? s.match(/\b(2|5|10|30)\s*-?\s*(?:Y|yr|year)\b[^0-9]{0,12}\b(?:UST|Treasury|T-?Note|T-?Bond)\b/i);
  if (!m) return null;
  const [yld, fut] = UST[m[1]];
  const wordY = /\byields?\b/i.test(s), wordF = /\b(?:fut\w*|note|bond)\b/i.test(s);
  // A yield prints below 20, a Treasury future above 50: the card's own level must agree with its wording.
  const lvl = entry == null ? null : entry < 20 ? 'y' : entry > 50 ? 'f' : 'x';
  const kind = wordY && !wordF ? 'y' : wordF && !wordY ? 'f' : lvl;
  if (kind == null || kind === 'x' || (lvl != null && lvl !== kind)) return { proxy: null, asset_class: 'rates', unmapped: true };
  const proxy = kind === 'y' ? yld : fut;
  return proxy ? { proxy, asset_class: 'rates' } : { proxy: null, asset_class: 'rates', unmapped: true };
}
function unsupportedStructure(s: string): boolean {
  // An explicit ticker can be just one leg. The book's "long-vol" classification is not a second leg.
  const name = s.replace(/\b(?:long|short)[- ](?:vol(?:atility)?|term)\b/gi, '');
  const symbols = [...name.matchAll(/\(([\^A-Z][A-Z\d.=-]{1,16})\)/g)].map(x => x[1]).filter(s => !NOT_TICKER.test(s));
  return /\/.*\b(?:LONG|SHORT)\b|(?:[·|]|\bhedged? (?:with|by))\s*(?:LONG|SHORT)\b|\b(?:vs|versus)\b/i.test(name)
    || (new Set(symbols).size > 1 && /\)\s*(?:[·|/+-]|and\b)/i.test(name))
    || new Set(name.match(/\b[A-Z]{3}\/[A-Z]{3}\b/g)).size > 1
    || /\b(?:calls?|puts?|spread|options?|straddle|strangle|digital|barrier|basket|swap\w*|ratio|variance|steepener|flattener|risk[- ]?reversals?|(?:one|no|double)[- ]?touch|knock[- ]?(?:in|out))\b/i.test(name)
    || (/\b[A-Z]{3}\/[A-Z]{3}\b/.test(name) && /\b(?:implied|realised|realized) vol(?:atility)?\b/i.test(name));
}
export function geminiProxy(instrument: string, entry?: number | null): Px {
  const s = instrument.trim();
  if (unsupportedStructure(s)) return { proxy: null, asset_class: null, unmapped: true };
  const fut = s.match(/\(([A-Z0-9]{2,6}[FGHJKMNQUVXZ]\d{2}\.(?:NYM|CMX|CBT|CME|NYB))\)/);
  if (fut) return { proxy: fut[1], asset_class: /CMX|NYM/.test(fut[1]) ? 'commodities' : /CBT/.test(fut[1]) ? 'rates' : 'equities' };
  for (const yh of s.matchAll(/\(([A-Z]{3,6}=X|[A-Z]{1,3}=F|\^[A-Z0-9]+|[A-Z]{2,5})\)/g)) {
    if (NOT_TICKER.test(yh[1])) continue;
    return { proxy: yh[1], asset_class: /=X$/.test(yh[1]) ? 'FX' : /=F$/.test(yh[1]) ? 'commodities' : 'equities' };
  }
  const fx = s.match(/\b([A-Z]{3})\/([A-Z]{3})\b/);
  if (fx) {
    // Yahoo has no dependable spot metal pair, and a future is not spot: no guess.
    if (/XAU|XAG|XPT|XPD/.test(fx[1] + fx[2])) return { proxy: null, asset_class: 'commodities', unmapped: true };
    const asia = /CNH|CNY|KRW|TWD|INR|IDR|SGD|MYR|PHP|THB|HKD/.test(fx[1] + fx[2]);
    return { proxy: fx[1] === 'USD' ? `${fx[2]}=X` : `${fx[1]}${fx[2]}=X`, asset_class: asia ? 'Asia FX' : 'G10 FX' };
  }
  // A name inside something else ("Gold Miners", "SPX put spread", "10Y curve steepener") is not that instrument.
  if (/\b(?:miners?|equit\w*|stocks?|ETF|option\w*|vol|variance|curve|steepener|flattener|ratio|breakeven)\b/i.test(s)) return { proxy: null, asset_class: null, unmapped: true };
  const rates = ratesProxy(s, entry);
  if (rates) return rates;
  for (const [re, proxy, ac] of NAMED) if (re.test(s)) return { proxy, asset_class: ac };
  const tk = s.match(/^([A-Z]{2,5})\b/);
  if (tk && ETFS.has(tk[1])) return { proxy: tk[1], asset_class: 'equities' };
  return { proxy: null, asset_class: null, unmapped: true };
}

// One trade per Pxx/Sxx in the book section text. The three editions lay it out differently and Gemini changes the
// layout from day to day, so this reads tokens, not a table: the id and side ("P19: Short HYG", "S02SHORTAUD/USD Spot"),
// then either labelled levels ("Entry: $77.28 | ... Stop: $78.35 | Target: $75.20", "Entry 0.6779 · wStop 0.6990 · Tgt
// 0.6420") or the Neon triple "0.6779 / 0.6990 / 0.6420 (1R=0.0211)". A mention without levels is skipped; the first
// mention with levels wins.
const N = String.raw`\$?([\d,]+(?:\.\d+)?)`;
const EXTRA: Record<string, string> = { middot: '·', ndash: '–', mdash: '—', rsquo: '’', lsquo: '‘', rdquo: '”', ldquo: '“', hellip: '…', ge: '≥', le: '≤' };
// Table cells and inline tags glue words together once stripped ("callEntry:", "P19SHORTHYG"): space every tag first.
const bookText = (html: string) => stripTags(html.replace(/</g, ' <')).replace(/&([a-z]+);/gi, (m, n) => EXTRA[n.toLowerCase()] ?? m);
export const cleanText = (html: string) => bookText(html).replace(/\s+/g, ' ');

// Upper case only, as the status words are printed: "pending the exit poll" in a reason is not a status.
const LEAVING = /\bPENDING (?:FIRST[- ]HOUR )?EXIT\b|\bEXIT PENDING\b/;
const CELL = '\u2003'; // stands where a table cell opens, as \n does for a row
const SHUT = String.raw`\b(?:CLOSED|TIME-STOP EXECUTED|STOPPED OUT|TARGET HIT)\b`;
const REASON = /\b(?:WHY|THESIS|RATIONALE|KILL|INVALIDATION|INVALIDATED IF)\s*:|\bSIGNPOSTS\b/i;
// Where a card says that it is closed, or -1. From the reason on, the word counts only as a field of its own ("... · CLOSED",
// a row or a table cell that opens with it, "CLOSED TO LEDGER", "CLOSED (TIME-STOP)"), not in "the strait is CLOSED to
// tankers". On 23 Dec 2026 the cards printed no OPEN, and in any case of letters "10Y cash closed 4.00%" in a reason and the
// heading "Closed Tactical (Last 3 Days ...)" under the last card closed two open trades.
function closedAt(rows: string): number {
  const why = rows.search(REASON), i = rows.search(new RegExp(SHUT));
  if (i < 0 || why < 0 || i < why) return i;
  const field = rows.slice(why).search(new RegExp(String.raw`[·|\n${CELL}]\s*` + SHUT + '|' + SHUT + String.raw`(?=\s*(?:\(|TO LEDGER|\d{4}-\d{2}))`));
  return field < 0 ? -1 : why + field;
}
// A heading under the last card of a table, as printed: in lower case the same words are part of a reason.
const HEADING = /\b(?:Closed|CLOSED) (?:Tactical|TACTICAL|Structural|STRUCTURAL|Realized|REALIZED|Trades|TRADES|Positions|POSITIONS|Totals?|TOTALS?|\(?(?:in the |IN THE )?(?:Last|LAST|last))\b|\bPENDING\b[^·|:]{0,30}: ?(?:none|None|NONE)\b/;

// The book text cut into one piece per card, each starting at its Pxx/Sxx. `rows` is the same text, character for
// character, with a mark in place of the space where a row or a table cell begins.
function cardTexts(sectionHtml: string): { seg: string; rows: string }[] {
  // Keep the row breaks until the cards are separated. Even an unreadable row must end the previous card.
  const text = bookText(sectionHtml.replace(/<t[dh]\b/gi, CELL + '$&')).replace(/\s+/g, (w) => ['\n', CELL].find((b) => w.includes(b)) ?? ' ');
  const starts = [...text.matchAll(/\b[PS]\d{2,}(?!\d)/gi)].filter(m => {
    if (/(?:^|\n)\s*[•*-]?\s*$/.test(text.slice(Math.max(0, m.index! - 12), m.index))) return true;
    const after = text.slice(m.index! + m[0].length, m.index! + m[0].length + 50);
    // "WHY: linked to S83 · PENDING" and "S83 · KILL: ..." belong to the current card.
    return /^\s*(?:[:·|—–-]|LONG|SHORT)/i.test(after) &&
      !/^\s*[:·|—–-]\s*(?:WHY|RATIONALE|THESIS|KILL|INVALIDATION|INVALIDATED IF|SIGNPOSTS|STATUS|OPEN|CLOSED|PENDING|RESTING LIMIT|NOT FILLED|LIMIT AT|MISSED|VOID|HOLD)\b/i.test(after);
  });
  return starts.map((start, i) => {
    const next = starts[i + 1]?.index, own = text.slice(start.index!, next);
    // A status printed before the next card's id, on its row ("CLOSED (STOP HIT) P85 · SHORT ..."), is that card's.
    const rows = (next == null ? own : own.replace(new RegExp(SHUT + String.raw`(?: ?\([^()\n]*\))?(?:[^\S\n]|[:·|—–-])*$`), '')).slice(0, 900);
    const seg = rows.replace(/\s/g, ' ');
    // The last card of a table runs on into the prose under it ("Locked Closed Ledger ...", "TIME-STOP REACHED" of a
    // card below): cut there, or that prose closes a new card on its first day (S08, 7 Dec 2026).
    const tails = [/\b(?:Locked Closed|Closed Ledger|Tested (?:&|and) Skipped|Shadow Book|ENTRY PROPOSALS|Realized Closed)\b/i, HEADING]
      .map((re) => seg.slice(20).search(re)).filter((n) => n >= 0);
    const end = Math.min(seg.length, ...tails.map((n) => n + 20));
    return { seg: seg.slice(0, end), rows: rows.slice(0, end) };
  });
}

// A trade Gemini has closed, with the price it left at (22 Dec 2026: new Gemini trades are paused and the open ones run
// off, so every one of them ends here). Two forms are printed: in prose the morning after, "P41 Long ABC/XYZ exited at
// 1.2345 (-0.19R/-0.09R ...)", or as a row whose Entry is followed by "Exit 1.2345 (Thu 10 Dec 17:00 ET ...)".
// `basis`: the word right after the level, asked for on a forward or NDF: "Exit 1.2345 spot (-0.19R)".
interface PrintedExit { entry: number | null; exit: number; basis: 'spot' | 'forward' | null; closed: string | null; printed_r: number | null; reason: 'stop' | 'target' | 'time' | null }
// `live`: the edition also lists the trade as open or pending somewhere, before or after the exit.
export interface GeminiExit extends PrintedExit { pid: string; direction: number; live: boolean }
const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
const STATUS_LIVE = /\b(?:OPEN|HOLD|PENDING)\b/;
const PRICED_ON = String.raw`(?:(?:on|at|the)\s+)*(?:\d{1,2}[ -]?[MWY]\s+)?(spot|forwards?|fwd|NDF|outright)\b`;
const shiftDay = (d: string, n: number) => new Date(Date.parse(`${d}T00:00:00Z`) + n * 86400000).toISOString().slice(0, 10);
// The first day printed in `text`; a day and month without a year is the latest such day not after the edition.
function printedDay(text: string, editionDate?: string | null): string | null {
  const iso = text.match(/\b(20\d{2}-\d{2}-\d{2})\b/)?.[1];
  const dm = text.match(/\b(\d{1,2}) (jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b/i);
  if (iso || !dm || !editionDate) return iso ?? null;
  const year = editionDate.slice(0, 4), md = `-${String(MONTHS.indexOf(dm[2].toLowerCase()) + 1).padStart(2, '0')}-${dm[1].padStart(2, '0')}`;
  return year + md > editionDate ? Number(year) - 1 + md : year + md;
}
// The weekday before the edition: it goes out at about 07:00 SGT, before that day's first hour is over.
function dayBefore(editionDate: string): string {
  let d = shiftDay(editionDate, -1);
  while ([0, 6].includes(new Date(`${d}T00:00:00Z`).getUTCDay())) d = shiftDay(d, -1);
  return d;
}
function printedExit(seg: string, editionDate?: string | null): PrintedExit | null {
  // "to be exited at" is a plan, "would have exited at" a what-if and "half exited at" leaves a position; "exited at 07:00",
  // "Exit 20 Jan" and "Exit 20 sessions" are a clock, a date and a count.
  const level = N + String.raw`(?![\d:]|\s*(?:${MONTHS.join('|')}|sessions?|days?)\b)`;
  const prose = seg.match(new RegExp(String.raw`(?<!\b(?:be|have|half|part|partly|partially) )\bexited at\s+` + level, 'i'));
  const x = prose ?? seg.match(new RegExp(String.raw`\bEntry:?\s*` + N + String.raw`[^·|/]{0,60}(?:/[^·|/]{0,60})?[·|/]?\s*Exit:?\s*` + level, 'i'));
  const exit = num(x?.at(-1));
  if (!x || exit == null) return null;
  if (prose && /\b[PS]\d{2,}(?!\d)/i.test(seg.slice(1, x.index!))) return null; // "P41 Long ABC ...; P42 exited at 1.2" is P42's
  const end = x.index! + x[0].length, near = seg.slice(end, end + 80);
  const said = seg.match(/\bCLOSED\b([^·|]{0,60})/), live = seg.search(STATUS_LIVE);
  // The day beside CLOSED counts whatever its age, unless it is still to come; another day near the exit only when it is
  // one of the ten up to the edition (it may be the entry's, or a review to come).
  const own = printedDay(said?.[1] ?? '', editionDate), by = printedDay(near, editionDate);
  if (own && editionDate && own > editionDate) return null;
  const day = own ?? (by && (!editionDate || (by <= editionDate && by >= shiftDay(editionDate, -10))) ? by : null);
  // Prose in the past tense is done, unless the card said it was live before. A row is done when it says CLOSED before
  // any live status, or prints the day it left and no live status at all: "Exit 1.04 at target | ... | OPEN" is a plan.
  if (prose ? live >= 0 && live < x.index! : said ? live >= 0 && live < said.index! : live >= 0 || !day) return null;
  // "97.10 NDF (spot 96.30)" left on the NDF; "97.10 (spot 96.30)" gives the other price without naming its own.
  const word = near.match(new RegExp(String.raw`^\s*(?:${PRICED_ON}|\(\s*${PRICED_ON}(?!\s*(?:ref:?\s*)?\$?\d))`, 'i'));
  const on = (word?.[1] ?? word?.[2])?.toLowerCase();
  const r = near.slice(word?.[0].length ?? 0).match(/^\s*[(,]?\s*([+−–-]?\d+(?:\.\d+)?)R\b/)?.[1] ?? seg.slice(end).match(/\bRealized:?\s*([+−–-]\d+(?:\.\d+)?)R\b/i)?.[1];
  const how = said?.[1] ?? '';
  return {
    entry: prose ? null : num(x[1]), exit, basis: !on ? null : on === 'spot' ? 'spot' : 'forward',
    closed: day ?? (editionDate ? dayBefore(editionDate) : null), printed_r: num(r?.replace(/[−–]/, '-').replace('+', '')),
    reason: /\btime\b/i.test(how) ? 'time' : /\btarget\b/i.test(how) ? 'target' : /\bstop/i.test(how) ? 'stop' : null,
  };
}
export function parseGeminiExits(sectionHtml: string, editionDate?: string | null): GeminiExit[] {
  const out = new Map<string, GeminiExit>(), listed = new Set<string>();
  for (const { seg } of cardTexts(sectionHtml)) {
    const m = seg.match(/^([PS]\d{2,})\s*[:·|—–-]?\s*(LONG|SHORT)\b/i);
    if (!m) continue;
    const pid = m[1].toUpperCase(), x = printedExit(seg, editionDate);
    if (!x) { if (STATUS_LIVE.test(seg)) listed.add(pid); continue; }
    if (!out.has(pid)) out.set(pid, { pid, direction: m[2].toUpperCase() === 'LONG' ? 1 : -1, live: false, ...x });
  }
  return [...out.values()].map((x) => ({ ...x, live: listed.has(x.pid) }));
}
// The result of a held trade at its printed exit, on the entry and stop it was marked with (meta.gemini_entry is the
// printed one). Refused when the line cannot be this trade's: another side, another entry, a result no stop or target
// allows, or an R that is not the one Gemini prints beside it. The trade then stays as held.
export interface HeldCard { direction: number | null; entry: unknown; stop: unknown; target: unknown; meta?: Record<string, unknown> | null }
export interface Settled { status: string; exit_reason: string; result_r: number; exit_px: number }
export function settleGeminiExit(h: HeldCard, x: GeminiExit): Settled | { refused: string } {
  const n = (v: unknown) => (v == null || v === '' || !Number.isFinite(Number(v)) ? null : Number(v));
  const entry = n(h.entry), stop = n(h.stop), target = n(h.target), dir = Number(h.direction);
  if (entry == null || stop == null || entry === stop) return { refused: `${x.pid}: exit ${x.exit} printed, but no entry and stop held` };
  if (dir !== x.direction) return { refused: `${x.pid}: exit printed for the other side` };
  const risk = Math.abs(entry - stop), printed = n(h.meta?.gemini_entry) ?? entry;
  const rr = (from: number, to: number) => Math.round(((to - from) * dir / risk) * 100) / 100;
  if (x.entry != null && Math.min(Math.abs(x.entry - entry), Math.abs(x.entry - printed)) > risk / 2) return { refused: `${x.pid}: exit printed beside entry ${x.entry}, held ${entry}` };
  // Every card is held on spot, a forward's levels shifted there by its spot ref. Gemini prints a forward's exit on the
  // forward or on spot, and only the word beside it says which: our own price of about that day cannot (22 Dec 2026).
  const forward = !!h.meta?.gemini_forward, basis = x.basis ?? (forward ? null : 'spot'), shift = forward ? entry - printed : 0;
  if (!basis) return { refused: `${x.pid}: exit ${x.exit} of a forward, without the word spot or forward beside it` };
  if (basis === 'forward' && Math.abs(shift) < 1e-6) return { refused: `${x.pid}: exit ${x.exit} is on a forward, and no spot ref is held to convert it` };
  const exit = Math.round((x.exit + (basis === 'forward' ? shift : 0)) * 1e6) / 1e6, r = rr(entry, exit);
  if (r < -3 || r > (target != null ? rr(entry, target) : 3) + 2) return { refused: `${x.pid}: exit ${x.exit} gives ${r}R, outside its stop and target` };
  // Gemini's R runs from the entry it prints, and may be the sized one.
  const size = n(h.meta?.size_r) ?? 1, own = [r, rr(printed, x.exit), rr(x.entry ?? printed, x.exit)].flatMap((v) => [v, v * size]);
  if (x.printed_r != null && !own.some((v) => Math.abs(v - x.printed_r!) <= 0.1)) return { refused: `${x.pid}: exit ${x.exit} gives ${r}R, Gemini prints ${x.printed_r}R` };
  const eps = 1e-9 * Math.abs(entry);
  const reason = (exit - stop) * dir <= eps ? 'stop' : target != null && (exit - target) * dir >= -eps ? 'target' : x.reason ?? 'view';
  return { status: `closed-${reason}`, exit_reason: reason, result_r: r, exit_px: exit };
}

// `editionDate`: the edition's digest date (Singapore), the opened/filled fallback for a card that prints no
// "opened: YYYY-MM-DD" (without a fill, marks.ts can flag no stop or target). `warnings` collects cards refused on a
// sanity bound, for the ingest log.
export function parseGeminiTrades(sectionHtml: string, editionDate?: string | null, warnings?: string[]): GeminiTrade[] {
  const out = new Map<string, GeminiTrade>();
  cardTexts(sectionHtml).forEach(({ seg, rows }) => {
    // The name may open with a tenor ("10Y Made-up Futures"): without it a rates card was dropped whole (22 Dec 2026).
    const m = seg.match(/^([PS]\d{2,})\s*[:·|—–-]?\s*(LONG|SHORT)\s*((?:\d{1,2}[ -]?(?:M|Y|yr|month|year)s?\s+)?[A-Za-z][A-Za-z0-9/ .&-]{0,50}?)(?=\s*(?:\(|·|Size\b|Entry\b|\||\$|\d[\d,]*\.\d))/i);
    if (!m) return;
    const pid = m[1].toUpperCase();
    if (out.has(pid)) return;
    let entry = num(seg.match(new RegExp(String.raw`\bEntry:?\s*` + N, 'i'))?.[1]);
    // "Time-Stop 10 sessions" / "Time-stop: 2026-12-19" is not a price stop (it gave stop 10 or 2026); a date is never a level.
    let stop = num(seg.match(new RegExp(String.raw`(?<!\btime[-\s]?)\b(?:wStop|Hard Stop|Stop)(?:\s*\(1R[^)]*\))?:?\s*(?!\d{4}-\d{2}-\d{2})` + N, 'i'))?.[1]);
    let target = num(seg.match(new RegExp(String.raw`\b(?:Target|Tgt)(?:\s*\(\+?[\d.]+R\))?:?\s*` + N, 'i'))?.[1]);
    const tri = seg.match(new RegExp(N + String.raw`\s*/\s*` + N + String.raw`\s*/\s*` + N + String.raw`\s*\(1R`, 'i'));
    if ((entry == null || stop == null) && tri) [entry, stop, target] = [num(tri[1]), num(tri[2]), num(tri[3])];
    if (entry == null || stop == null || entry === stop) return; // a mention in prose, not the trade line
    const instrument = m[3].trim().replace(/[\s:|-]+$/, '');
    const dir = m[2].toUpperCase() === 'LONG' ? 1 : -1;
    // Levels must sit the right way round for the side (a long's stop below entry, target above); otherwise they
    // belong to another line, and marking them would print nonsense R (seen 3 Dec 2026).
    if ((stop - entry) * dir >= 0 || (target != null && (target - entry) * dir <= 0)) return;
    // A stop more than half the entry away is a misread number, not a level: refuse the card and say so.
    if (Math.abs(stop - entry) / Math.abs(entry) > 0.5) {
      warnings?.push(`${pid}: stop ${stop} is more than 50% from entry ${entry}, card skipped`);
      return;
    }
    // A vetoed or cancelled card is not an open trade.
    if (/\bVETOED\b|\bCANCELL?ED\b/i.test(seg.slice(0, 300))) return;
    const size = num(seg.match(/(?:Size:?\s*|\(|·\s*)(\d(?:\.\d+)?)R\b(?!\s*=)/)?.[1]);
    const om = seg.match(/opened:?\s*(\d{4}-\d{2}-\d{2})(?:[ T,]+(\d{1,2}):(\d{2})\s*SGT)?/i);
    const printed = om?.[1] ?? null;
    // A57-009: keep a printed SGT clock on the fill ("2026-12-11 08:15 SGT"); dash-mark reads a date-only fill as
    // the end of that day and would miss an intraday stop after an 08:15 entry.
    const printedTime = om?.[2] ? `${om[2].padStart(2, '0')}:${om[3]} SGT` : null;
    const spotRef = num(seg.match(new RegExp(String.raw`Spot ref:?\s*` + N, 'i'))?.[1]);
    // Closed only when a closed marker comes before any OPEN status word in the card's own text.
    const cIdx = closedAt(rows);
    const oIdx = seg.search(/\bOPEN\b/);
    // "PENDING FIRST-HOUR EXIT" is a filled trade on its last night, whatever else the row says ("TARGET HIT"): it stays
    // open until an edition prints its exit price (22 Dec 2026).
    const leaving = LEAVING.test(seg);
    const gone = printedExit(seg, editionDate);
    const closed = !!gone || (!leaving && cIdx >= 0 && (oIdx < 0 || cIdx < oIdx) && !/\bHOLD\b/i.test(seg));
    // A resting order is not a position: pending when its (upper-case) status word comes before any OPEN word.
    const pIdx = seg.search(/\bPENDING\b|\bRESTING LIMIT\b|\bNOT FILLED\b|\bLIMIT AT\b/);
    const pending = !leaving && !closed && pIdx >= 0 && (oIdx < 0 || pIdx < oIdx);
    // The first-hour decision can leave the planned levels on a MISSED line. Keep it outside the live book.
    const skip = [...seg.matchAll(/\b(MISSED|VOID)\b(?=\s*(?:at first[- ]hour fill\b|[·|:—–-]|$))/g)]
      .find(x => !/\b(?:WHY|THESIS|RATIONALE|KILL|INVALIDATION|INVALIDATED IF|SIGNPOSTS)\b/i.test(seg.slice(0, x.index).split(/[·|]/).at(-1)!));
    const noFill = skip && (oIdx < 0 || skip.index! < oIdx) && !closed ? skip[1].toLowerCase() : null;
    const status = noFill ?? (closed ? 'closed-view' : pending ? 'pending' : 'open');
    // No printed open date: the edition's date stands in (flagged) only for a filled card.
    const opened = printed ?? editionDate ?? null;
    const filled = pending || noFill ? null : printed && printedTime ? `${printed} ${printedTime}` : opened;
    const { thesis, invalidation } = geminiRationale(seg);
    // The symbol may sit in parentheses straight after the name ("WTI Crude (CL=F) (0.5R)"), which the name capture stops at.
    const parens = seg.slice(m[0].length, m[0].length + 80).match(/^(?:\s*\([^()]{1,40}\)){1,2}/)?.[0] ?? '';
    // The name match stops at a parenthesis or decimal, before a possible second leg or option strike.
    const beforeLevels = seg.slice(pid.length).replace(/^\s*[:·|—–-]?/, '')
      .split(/\b(?:Entry|Mark|Stop|wStop|Target|Tgt|WHY|THESIS|RATIONALE|KILL|INVALIDATION|SIGNPOSTS)\b/i, 1)[0];
    const header = beforeLevels.split(/\bSize\b/i, 1)[0];
    const { proxy, asset_class, unmapped } = unsupportedStructure(header)
      ? { proxy: null, asset_class: null, unmapped: true } : geminiProxy(`${instrument}${parens}`, entry);
    // A forward or NDF entry is marked on spot: shift entry, stop and target by the card's own spot-minus-forward basis.
    // A57-002: the qualifier can sit in the parentheses ("USDINR (1M NDF)"); test the same text the proxy lookup saw.
    const fwd = /NDF|Forward|Fwd/i.test(`${instrument}${parens}`);
    if (fwd && spotRef == null && proxy) warnings?.push(`${pid}: forward/NDF levels with no spot ref, marked on spot unshifted`);
    const basis = spotRef != null && fwd ? spotRef - entry : 0;
    const sh = (v: number | null) => (v == null ? null : Math.round((v + basis) * 1e6) / 1e6);
    out.set(pid, {
      pid, title: `${dir > 0 ? 'long' : 'short'} ${instrument}${proxy ? ` via ${proxy}` : ''}`,
      status, direction: dir, tclass: pid.startsWith('S') ? 'structural' : 'tactical', asset_class,
      proxy, opened, filled, entry: sh(entry), ref: sh(entry), stop: sh(stop), target: sh(target),
      // Reward to risk on the levels as printed (a basis shift moves all three alike).
      rr: target != null ? Math.round((Math.abs(target - entry) / Math.abs(entry - stop)) * 100) / 100 : null,
      structure: `${instrument}${size != null ? ` · ${size}R` : ''}${basis ? ` · Gemini levels ${entry} / ${stop} / ${target} are on the forward, shifted by its spot ref ${spotRef} to mark on spot` : ''} · levels as printed by Gemini; R in the app is marked with our prices`,
      thesis, invalidation,
      meta: { source: 'gemini', size_r: size, gemini_entry: entry, gemini_stop: stop, gemini_target: target, spot_ref: spotRef,
        // A qualifier after a ticker, separator or size can disappear from the displayed name.
        // Keep the pre-level FX header signal separate from the original pricing convention.
        ...(fwd || (/=X$/.test(proxy ?? '') && /\b(?:NDF|Fwd|Forward)\b/i.test(beforeLevels.slice(0, 160)))
          ? { gemini_forward: true } : {}),
        gemini_mark: num(seg.match(new RegExp(String.raw`\bMark:?\s*` + N, 'i'))?.[1]),
        // null keys are stripped on write, so these appear only when they apply.
        filled_basis: filled && !printed && editionDate ? 'edition date' : null,
        proxy_unmapped: unmapped ? true : null,
        // The card itself carries no result_r: dash-ingest works it out from the held levels when an exit is printed.
        close_basis: gone ? 'printed closed by Gemini; its exit price is not settled, result_r not set'
          : closed ? 'printed closed by Gemini; no exit price, result_r not set' : null },
    });
  });
  return [...out.values()];
}

// The section that carries the book in each edition.
export const isBookSection = (title: string) => /TRADE BOOK|POSITIONS|PORTFOLIO/i.test(title);

// Neon's ENTRY PROPOSALS rows (since 3 Dec 2026): "PROPOSAL | Short EUR/USD Spot | EURUSD=X | ref | stop | target | p | rr |
// EV | size | catalyst and reason | invalidation". The 06:10 Marker books a proposal a day later under a new Pxx id and
// drops the reason, so dash-ingest gives a booked card without a WHY the reason of the newest proposal on the same
// proxy and side (R66, 7 Dec 2026).
export interface GeminiProposal { proxy: string; direction: number; why: string | null; kill: string | null }
export function parseGeminiProposals(sectionHtml: string): GeminiProposal[] {
  const text = cleanText(sectionHtml);
  const out: GeminiProposal[] = [];
  for (const m of text.matchAll(/\bPROPOSAL\s*\|([^\n]*?)(?=\bPROPOSAL\s*\||Cross-Asset|$)/g)) {
    const f = m[1].split('|').map((s) => s.trim());
    const side = f[0]?.match(/^(Long|Short)\b/i)?.[1];
    const proxy = f[1]?.match(/^([A-Z0-9^=.\-]{2,20})$/)?.[1];
    if (!side || !proxy || f.length < 11) continue;
    // Yahoo names USD-base pairs both ways (USDCAD=X, CAD=X); the book's proxy is the short form.
    out.push({ proxy: proxy.replace(/^USD([A-Z]{3}=X)$/, '$1'), direction: /long/i.test(side) ? 1 : -1, why: f[9] ? f[9].slice(0, 400) : null, kill: f[10] ? f[10].slice(0, 250) : null });
  }
  return out;
}
