// Trade ideas (owner's ask, 30 Dec 2026, 15:21 SGT): the rules of the Trade ideas tab, in one place. Used by the edge
// function dash-ideas, by scripts/trade_ideas (the sheet the models read) and by the tests. No database and no network here.
//   - a cash idea names a market of MARKETS, a side, a stop and a target (each as ATR or as a level), a last day, three odds
//     (target first, stop first, time runs out) and its reasons; an option idea is a bought call, put or spread;
//   - entry is the first live price after the idea was posted, never an earlier one (his words 1 Jan 2027, 09:32 SGT: "enter it wherever the market is"),
//     or, if the model posts an order, the moment its level trades; never a price of the first minute after a market opens, only the close of that minute
//     (his words 1 Jan 2027, 10:33 SGT: "the first price may be very wide in terms of bid offer ... maybe use the close of the first minute");
//   - target on touch, stop on an hourly close and booked at that close, both in one hour = the stop (his decision of 23 Oct 2026);
//   - expected value counts a stop at what it loses on average under that rule (`lossOf`), not at 1R;
//   - the odds are the model's own judgment. The code only sets beside them what history gave for the same stop and target,
//     and stop/(stop+target), which is what a coin without an edge gives.
import { type Bar, barDate, completeDaily, dropBadTicks, fxNySessions, HOUR, isLive, markLive, median, stampDaily, tzOffset, zonedTime } from './marks.ts';
import { venueOpen } from './closures.ts';
import { normCdf } from './normal.ts';

export const DAY = 24 * HOUR;
export type Market = { code: string; name: string; sym: string; cls: 'Equities' | 'Bonds' | 'Rates' | 'Commodities' | 'FX'; dp: number; hist?: string; last?: string; vol?: string; divs?: string; fut?: string;
  legs?: [Market, Market]; curve?: [string, string]; note?: string; desk?: [string, string?]; once?: true };
// Dated futures, never the rolling front: a roll in the middle of a trade would be booked as profit or loss.
// `desk` = the desk's own daily closes (msd.observations; two of them: first over second), where Yahoo has no long history for the count of past cases.
// `once` = booked on one price a day (`onceADay`).
// `last` = the day by which an idea in it must end (before notice or expiry); `hist` = the series the count of past cases uses.
const fx = (code: string, sym: string, dp = 4): Market => ({ code, name: `${code.slice(0, 3)}/${code.slice(3)}`, sym, cls: 'FX', dp });
export const MARKETS: Market[] = [
  { code: 'ESH27', name: 'S&P 500 future, Mar 27', sym: 'ESH27.CME', cls: 'Equities', dp: 2, hist: '^GSPC', last: '2027-03-17' },
  { code: 'NQH27', name: 'Nasdaq 100 future, Mar 27', sym: 'NQH27.CME', cls: 'Equities', dp: 2, hist: '^NDX', last: '2027-03-17' },
  { code: 'RTYH27', name: 'Russell 2000 future, Mar 27', sym: 'RTYH27.CME', cls: 'Equities', dp: 1, hist: '^RUT', last: '2027-03-17' },
  { code: 'NIYH27', name: 'Nikkei 225 future (yen), Mar 27', sym: 'NIYH27.CME', cls: 'Equities', dp: 0, hist: '^N225', last: '2027-03-10' },
  { code: 'N225', name: 'Nikkei 225 index', sym: '^N225', cls: 'Equities', dp: 0 },
  { code: 'HSI', name: 'Hang Seng index', sym: '^HSI', cls: 'Equities', dp: 0 },
  { code: 'HSCEI', name: 'Hang Seng China Enterprises index', sym: '^HSCE', cls: 'Equities', dp: 0 },
  { code: 'CSI300', name: 'CSI 300 ETF (510300)', sym: '510300.SS', cls: 'Equities', dp: 3 },
  { code: 'KOSPI', name: 'KOSPI index', sym: '^KS11', cls: 'Equities', dp: 0 },
  { code: 'TAIEX', name: 'TAIEX index', sym: '^TWII', cls: 'Equities', dp: 0 },
  { code: 'NIFTY', name: 'Nifty 50 index', sym: '^NSEI', cls: 'Equities', dp: 0 },
  { code: 'ASX200', name: 'ASX 200 index', sym: '^AXJO', cls: 'Equities', dp: 0 },
  { code: 'STI', name: 'Straits Times index', sym: '^STI', cls: 'Equities', dp: 0 },
  { code: 'JCI', name: 'Jakarta Composite index', sym: '^JKSE', cls: 'Equities', dp: 0 },
  { code: 'SX5E', name: 'Euro Stoxx 50 index', sym: '^STOXX50E', cls: 'Equities', dp: 0 },
  { code: 'DAX', name: 'DAX index', sym: '^GDAXI', cls: 'Equities', dp: 0 },
  { code: 'FTSE', name: 'FTSE 100 index', sym: '^FTSE', cls: 'Equities', dp: 0 },
  { code: 'IBOV', name: 'Bovespa index', sym: '^BVSP', cls: 'Equities', dp: 0 },
  { code: 'SPX', name: 'S&P 500 index', sym: '^GSPC', cls: 'Equities', dp: 2, vol: '^VIX', divs: 'SPY', fut: 'ESH27.CME' },
  { code: 'NDX', name: 'Nasdaq 100 index', sym: '^NDX', cls: 'Equities', dp: 2, vol: '^VXN', divs: 'QQQ', fut: 'NQH27.CME' },
  { code: 'EEM', name: 'Emerging markets ETF (EEM)', sym: 'EEM', cls: 'Equities', dp: 2, vol: '^VXEEM', divs: 'EEM' },
  { code: 'FXI', name: 'China large caps ETF (FXI)', sym: 'FXI', cls: 'Equities', dp: 2, vol: '^VXFXI', divs: 'FXI' },
  { code: 'EWZ', name: 'Brazil ETF (EWZ)', sym: 'EWZ', cls: 'Equities', dp: 2, vol: '^VXEWZ', divs: 'EWZ' },
  { code: 'ZTH27', name: 'US 2Y note future, Mar 27', sym: 'ZTH27.CBT', cls: 'Rates', dp: 4, hist: 'ZT=F', last: '2027-02-25' },
  { code: 'ZFH27', name: 'US 5Y note future, Mar 27', sym: 'ZFH27.CBT', cls: 'Rates', dp: 4, hist: 'ZF=F', last: '2027-02-25' },
  { code: 'ZNH27', name: 'US 10Y note future, Mar 27', sym: 'ZNH27.CBT', cls: 'Bonds', dp: 4, hist: 'ZN=F', last: '2027-02-25' },
  { code: 'ZNM27', name: 'US 10Y note future, Jun 27', sym: 'ZNM27.CBT', cls: 'Bonds', dp: 4, hist: 'ZN=F', last: '2027-05-26' },
  { code: 'TNH27', name: 'US 10Y ultra note future, Mar 27', sym: 'TNH27.CBT', cls: 'Bonds', dp: 4, hist: 'TN=F', last: '2027-02-25' },
  { code: 'ZBH27', name: 'US bond future, Mar 27', sym: 'ZBH27.CBT', cls: 'Bonds', dp: 4, hist: 'ZB=F', last: '2027-02-25' },
  { code: 'UBH27', name: 'US ultra bond future, Mar 27', sym: 'UBH27.CBT', cls: 'Bonds', dp: 4, hist: 'UB=F', last: '2027-02-25' },
  { code: 'TLT', name: 'US 20Y+ Treasury ETF (TLT)', sym: 'TLT', cls: 'Bonds', dp: 2, vol: '^VXTLT', divs: 'TLT' },
  { code: 'BUND', name: 'German 10Y+ government bond ETF (EXX6)', sym: 'EXX6.DE', cls: 'Bonds', dp: 2 },
  { code: 'GILT', name: 'UK gilt ETF (IGLT)', sym: 'IGLT.L', cls: 'Bonds', dp: 3 },
  { code: 'EMLC', name: 'EM local bond ETF (EMLC)', sym: 'EMLC', cls: 'Bonds', dp: 2 },
  { code: 'HYG', name: 'US high yield ETF (HYG)', sym: 'HYG', cls: 'Bonds', dp: 2 },
  { code: 'LQD', name: 'US investment grade ETF (LQD)', sym: 'LQD', cls: 'Bonds', dp: 2 },
  { code: 'CLH27', name: 'WTI crude, Mar 27', sym: 'CLH27.NYM', cls: 'Commodities', dp: 2, hist: 'CL=F', last: '2027-02-17' },
  { code: 'CLK27', name: 'WTI crude, May 27', sym: 'CLK27.NYM', cls: 'Commodities', dp: 2, hist: 'CL=F', last: '2027-04-19' },
  { code: 'BZJ27', name: 'Brent crude, Apr 27', sym: 'BZJ27.NYM', cls: 'Commodities', dp: 2, hist: 'BZ=F', last: '2027-02-24' },
  { code: 'NGH27', name: 'US natural gas, Mar 27', sym: 'NGH27.NYM', cls: 'Commodities', dp: 3, hist: 'NG=F', last: '2027-02-22' },
  { code: 'NGJ27', name: 'US natural gas, Apr 27', sym: 'NGJ27.NYM', cls: 'Commodities', dp: 3, hist: 'NG=F', last: '2027-03-25' },
  { code: 'GCJ27', name: 'Gold, Apr 27', sym: 'GCJ27.CMX', cls: 'Commodities', dp: 1, hist: 'GC=F', last: '2027-03-29' },
  { code: 'SIH27', name: 'Silver, Mar 27', sym: 'SIH27.CMX', cls: 'Commodities', dp: 2, hist: 'SI=F', last: '2027-02-24' },
  { code: 'SIK27', name: 'Silver, May 27', sym: 'SIK27.CMX', cls: 'Commodities', dp: 2, hist: 'SI=F', last: '2027-04-28' },
  { code: 'HGH27', name: 'Copper, Mar 27', sym: 'HGH27.CMX', cls: 'Commodities', dp: 4, hist: 'HG=F', last: '2027-02-24' },
  { code: 'HGK27', name: 'Copper, May 27', sym: 'HGK27.CMX', cls: 'Commodities', dp: 4, hist: 'HG=F', last: '2027-04-28' },
  { code: 'PLJ27', name: 'Platinum, Apr 27', sym: 'PLJ27.NYM', cls: 'Commodities', dp: 1, hist: 'PL=F', last: '2027-03-29' },
  { code: 'ZCH27', name: 'Corn, Mar 27', sym: 'ZCH27.CBT', cls: 'Commodities', dp: 2, hist: 'ZC=F', last: '2027-02-24' },
  { code: 'ZSH27', name: 'Soybeans, Mar 27', sym: 'ZSH27.CBT', cls: 'Commodities', dp: 2, hist: 'ZS=F', last: '2027-02-24' },
  { code: 'ZWH27', name: 'Wheat, Mar 27', sym: 'ZWH27.CBT', cls: 'Commodities', dp: 2, hist: 'ZW=F', last: '2027-02-24' },
  { code: 'GLD', name: 'Gold ETF (GLD)', sym: 'GLD', cls: 'Commodities', dp: 2, vol: '^GVZ' },
  { code: 'USO', name: 'Oil ETF (USO)', sym: 'USO', cls: 'Commodities', dp: 2, vol: '^OVX' },
  fx('EURUSD', 'EURUSD=X'), fx('GBPUSD', 'GBPUSD=X'), fx('AUDUSD', 'AUDUSD=X'), fx('NZDUSD', 'NZDUSD=X'), fx('USDJPY', 'JPY=X', 2), fx('USDCHF', 'CHF=X'),
  fx('USDCAD', 'CAD=X'), fx('USDSEK', 'SEK=X'), fx('USDNOK', 'NOK=X'), { ...fx('USDCNH', 'CNH=X'), desk: ['FX_USDCNH.CLOSE'] }, fx('USDINR', 'INR=X', 2), fx('USDKRW', 'KRW=X', 1), fx('USDTWD', 'TWD=X', 3),
  fx('USDSGD', 'SGD=X'), fx('USDTHB', 'THB=X', 3), { ...fx('USDIDR', 'IDR=X', 0), desk: ['FX_USDIDR.CLOSE'], once: true }, fx('USDPHP', 'PHP=X', 3), fx('USDMYR', 'MYR=X'), fx('USDMXN', 'MXN=X'), fx('USDBRL', 'BRL=X'),
  fx('USDZAR', 'ZAR=X'), fx('USDPLN', 'PLN=X'), fx('USDHUF', 'HUF=X', 2), fx('EURJPY', 'EURJPY=X', 2), fx('EURGBP', 'EURGBP=X'), fx('EURCHF', 'EURCHF=X'), fx('EURSEK', 'EURSEK=X'),
  fx('EURNOK', 'EURNOK=X'), fx('AUDJPY', 'AUDJPY=X', 2), fx('GBPJPY', 'GBPJPY=X', 2), fx('AUDNZD', 'AUDNZD=X'), fx('CADJPY', 'CADJPY=X', 2), fx('CHFJPY', 'CHFJPY=X', 2),
  fx('NZDJPY', 'NZDJPY=X', 2), fx('SGDJPY', 'SGDJPY=X', 2), { ...fx('CNHJPY', 'CNHJPY=X', 3), desk: ['FX_USDJPY.CLOSE', 'FX_USDCNH.CLOSE'] }, fx('EURAUD', 'EURAUD=X'), fx('EURCAD', 'EURCAD=X'), fx('AUDCAD', 'AUDCAD=X'), fx('GBPAUD', 'GBPAUD=X'), fx('NOKSEK', 'NOKSEK=X'),
];
// ---------- two legs: curves and ratios (30 Dec 2026) ----------
// A curve is two Treasury futures at equal DV01, quoted in basis points: each future's yield = its cash yield on the day of the calibration, moved by
// the future's price since then. `dv` = price points per basis point, from 60 to 89 daily moves against the Treasury's par yields up to 29 Dec 2026.
// It is not a constant: calibrate again with every new contract, and after a move of about 50 bp.
export const CAL: Record<string, { p: number; y: number; dv: number; usd: number; hist: string }> = {
  ZTH27: { p: 101.74609375, y: 485, dv: .01929, usd: 2000, hist: 'DGS2' }, ZFH27: { p: 104.15625, y: 489, dv: .04224, usd: 1000, hist: 'DGS5' },
  TNH27: { p: 107, y: 507, dv: .08291, usd: 1000, hist: 'DGS10' }, UBH27: { p: 106.59375, y: 546, dv: .16409, usd: 1000, hist: 'DGS30' } };
const one = (code: string) => MARKETS.find((m) => m.code === code);
const curve = (code: string, a: string, b: string): Market => {
  const A = one(a)!, B = one(b)!, n = (CAL[b].dv * CAL[b].usd) / (CAL[a].dv * CAL[a].usd);
  return { code, name: `US ${code.slice(2).toLowerCase()}`, sym: `${A.sym}/${B.sym}`, cls: 'Rates', dp: 1, last: A.last! < B.last! ? A.last : B.last, legs: [A, B], curve: [CAL[a].hist, CAL[b].hist],
    note: `Steepener = long ${a}, short ${b}; a flattener is the other way round. Equal DV01: about ${n.toFixed(1)} ${a} for each ${b}. The level is in basis points, worked out from the two futures and set equal to the cash curve of 29 Dec 2026.` };
};
export const CURVES: Market[] = [curve('US2S5S', 'ZTH27', 'ZFH27'), curve('US2S10S', 'ZTH27', 'TNH27'), curve('US5S10S', 'ZFH27', 'TNH27'), curve('US2S30S', 'ZTH27', 'UBH27'), curve('US5S30S', 'ZFH27', 'UBH27'), curve('US10S30S', 'TNH27', 'UBH27')];
// A ratio is any two markets of the list, "NQH27/ESH27", equal money in each leg, quoted as price over price.
function ratio(a: string, b: string): Market | undefined {
  const A = one(a), B = one(b);
  if (!A || !B || A === B || /^(Z[TFNB]|TN|UB)[HMUZ]\d\d$/.test(a) || /^(Z[TFNB]|TN|UB)[HMUZ]\d\d$/.test(b)) return;
  const last = [A.last, B.last].filter(Boolean).sort()[0];
  return { code: `${a}/${b}`, name: `${A.name} against ${B.name}`, sym: `${A.sym}/${B.sym}`, cls: A.cls, dp: 6, ...(last ? { last } : {}), legs: [A, B],
    note: `Equal money in both legs. The level is the price of ${a} divided by the price of ${b}, each in its own currency.` };
}
export function market(code: unknown): Market | undefined {
  const s = String(code ?? '').toUpperCase(), k = s.replace(/[^A-Z0-9]/g, ''), p = s.split('/').map((x) => x.replace(/[^A-Z0-9]/g, ''));
  return one(k) ?? CURVES.find((m) => m.code === k) ?? (p.length === 2 ? ratio(p[0], p[1]) : undefined);
}
// ---------- is the market open on that day? ----------
// His words 1 Jan 2027, 17:48 SGT: "Korea market isn't open today, so how did it enter it at 11:35? And it has to enter it when the market is trading, right?"
// The feed shows quotes on holidays too. Nothing of a day on which the market is shut counts: no entry, no stop or target, no close, no current price.
// Shared calendars stand in closures.ts; these days of 2027 (MMDD, weekdays) are not in it, or not complete there. Extend both before 2028.
const SHUT27: Record<string, string> = {
  XLON: '0101 0326 0329 0503 0531 0830 1227 1228', XSES: '0101 0208 0310 0326 0517 0520 0809 1028', // as in the package holidays 0.110
  XIDX: '0101 0105 0205 0308 0309 0310 0311 0312 0315 0325 0326 0506 0517 0518 0519 0520 0601 0817 1224 1231', // IDX, Peng-00169/BEI.POP/09-2026
  BVMF: '0101 0208 0209 0326 0421 0527 0907 1012 1102 1115 1224 1231',
  CME: '0101 0326 1224', // whole days only; on other US holidays the financial, metal and energy futures trade a short session
  TWD: '0101 0204 0205 0208 0209 0210 0301 0405 0406 0430 0609 0915 0928 1011 1025 1224 1231', // the government calendar; the stock exchange also shuts 2 and 3 February
  INR: '0126 0219 0310 0322 0326 0401 0407 0414 0415 0419 0517 0520 0616 1029', // Reserve Bank of India, Mumbai, list of 23 Dec 2026
  PHP: '0101 0310 0325 0326 0409 0517 0830 1101 1102 1130 1208 1224 1230 1231', // Proclamation 1427; 10 March and 17 May (end of Ramadan, Eid al-Adha) expected, not yet proclaimed
  THB: '0101 0222 0406 0413 0414 0415 0503 0504 0520 0603 0719 0728 0812 1013 1025 1206 1210 1231', // Bank of Thailand
  MYR: '0101 0122 0201 0208 0224 0310 0311 0517 0520 0607 0816 0831 0916 1028 1227', // federal and Kuala Lumpur
};
// USD/KRW trades round the clock since 6 July 2026, Korean holidays included, shut only at weekends and on 1 January, so it goes by the world's currency days,
// like every currency that is dealt outside its home. Market -> its calendar and the time zone of its date; currencies dealt at home go by the UTC date (08:00 to 08:00 Singapore).
const HOMECAL: Record<string, [string, string]> = {
  N225: ['XJPX', 'Asia/Tokyo'], HSI: ['XHKG', 'Asia/Hong_Kong'], HSCEI: ['XHKG', 'Asia/Hong_Kong'], CSI300: ['XSHG', 'Asia/Shanghai'], KOSPI: ['XKRX', 'Asia/Seoul'], TAIEX: ['XTAI', 'Asia/Taipei'],
  NIFTY: ['XNSE', 'Asia/Kolkata'], ASX200: ['XASX', 'Australia/Sydney'], STI: ['XSES', 'Asia/Singapore'], JCI: ['XIDX', 'Asia/Jakarta'], SX5E: ['XECB', 'Europe/Berlin'], DAX: ['XETR', 'Europe/Berlin'],
  BUND: ['XETR', 'Europe/Berlin'], FTSE: ['XLON', 'Europe/London'], GILT: ['XLON', 'Europe/London'], IBOV: ['BVMF', 'America/Sao_Paulo'],
  USDTWD: ['TWD', 'UTC'], USDINR: ['INR', 'UTC'], USDIDR: ['XIDX', 'UTC'], USDPHP: ['PHP', 'UTC'], USDTHB: ['THB', 'UTC'], USDMYR: ['MYR', 'UTC'], USDBRL: ['BVMF', 'UTC'],
};
const DAYS = new Map<string, boolean>();
// True if that moment lies in a weekend or a holiday of this market. Of a pair, if one leg is shut. Past the calendars only weekends are known; `alive` then still asks for real trading.
export function shutAt(m: Market, ts: number): boolean {
  if (m.legs) return m.legs.some((l) => shutAt(l, ts));
  // Futures and US stocks count from 18:00 New York the evening before (the night before a holiday belongs to it), currencies from 17:00.
  const fx = spot(m.sym), [cal, tz, on] = HOMECAL[m.code] ? [...HOMECAL[m.code], 0] as const : [fx ? 'FX' : m.last && !/^Z[CSW]/.test(m.code) ? 'CME' : 'XNYS', 'America/New_York', fx ? 7 : 6] as const;
  const k = `${cal}|${tz}|${Math.floor(ts / (HOUR / 2))}`, had = DAYS.get(k);
  if (had != null) return had;
  const d = new Date(ts + (tz === 'UTC' ? 0 : tzOffset(ts, tz)) + on * HOUR), day = d.toISOString().slice(0, 10), wd = d.getUTCDay() % 6 === 0;
  const own = SHUT27[cal], out = wd || (own ? day.startsWith('2027') && own.includes(day.slice(5).replace('-', '')) : venueOpen(day, cal) === false);
  DAYS.set(k, out);
  return out;
}
const spot = (sym: string) => sym.split('/').every((x) => /=X$/.test(x)); // currencies are quoted without delay
// How far beyond the stop an hourly close is on average when it stops an idea, in ATR. Measured on two years of hourly bars of 22 markets and 12 pairs,
// 30 Dec 2026: 0.11 to 0.15 where trading goes round the clock, 0.2 to 0.4 where a market shuts overnight.
export function overrun(m: Market): number {
  const round = (x: Market) => !!x.last || spot(x.sym);
  if (m.once) return .5; // the afternoon price beyond the stop: 0.42 to 0.66 since 2023, 0.5 to 0.87 since 2015, stops of 1 to 3 ATR, 2,800 closes of USD/IDR
  if (m.legs) return m.curve ? .2 : m.legs.every(round) ? .17 : .33;
  return /^(ZT|HG)/.test(m.code) ? .24 : round(m) ? .13 : .3;
}
// What a stopped idea loses on average, in R: more than 1, because the stop needs an hourly close beyond the level and is booked at that close.
export const lossOf = (m: Market, stopAtr: number) => 1 + overrun(m) / stopAtr;

// ---------- what a model hands in ----------
export type Lvl = { atr?: number; level?: number };
export type Leg = { cp: 'call' | 'put'; side: 'buy' | 'sell'; level: number; iv: number }; // a listed strike and its own quoted volatility, 0.21 = 21%
export type Idea = {
  id: string; size: number; bet: string; market: string; side: 'long' | 'short'; until: string; stop?: Lvl; target?: Lvl;
  odds?: { target: number; stop: number; time: number; time_r?: number };
  option?: { quoted_at: string; legs: Leg[]; ends: { p: number; pct: number }[] };
  why: Record<string, string>; steps?: string[]; wrong: string; links?: { t: string; u: string }[];
  hedge?: { covers: string; cost: string; saves: string; review: string; plan: string }; // his words 30 Dec 2026, 15:42 SGT
  order?: { when: 'above' | 'below'; level: number; until?: string }; // enters only when the market trades there
  base?: unknown; name?: string; cls?: string; dp?: number; kind?: 'curve' | 'ratio'; note?: string;
};
export type Change = { n: number; do: 'close' | 'stop' | 'target' | 'until' | 'keep' | 'fix'; text?: Partial<Pick<Idea, 'why' | 'wrong' | 'steps' | 'links'>>; level?: number; until?: string; why: string; odds?: { target: number; stop: number; time: number; time_r?: number } };

const num = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
const isDay = (s: unknown) => typeof s === 'string' && /^20\d\d-\d\d-\d\d$/.test(s) && !Number.isNaN(Date.parse(s));
export const WHY = ['fundamental', 'catalyst', 'trigger', 'technical', 'trend', 'positioning', 'priced', 'seasonality', 'options'];
export const EVof = (rr: number, o: { target: number; stop: number; time: number; time_r?: number }, loss: number) => o.target * rr - o.stop * loss + o.time * (o.time_r ?? 0);
const oddsBad = (o: Idea['odds']) => !o || ![o.target, o.stop, o.time].every((x) => num(x) && x >= 0 && x <= 1) || Math.abs(o.target + o.stop + o.time - 1) > 0.011
  ? 'odds need target, stop and time between 0 and 1 that add up to 1' : o.time_r != null && (!num(o.time_r) || o.time_r < -1 || o.time_r > 20) ? 'time_r (result in R when time runs out) is not usable' : '';

// Every rule here is the owner's: 2 days to 3 months, cash or plain vanilla options, a stop and a target for cash, positive EV.
export function checkIdea(i: Idea, today: string): string {
  const m = market(i?.market);
  if (!m) return `market ${i?.market} is not on the sheet`;
  if (!/^[a-z0-9-]{3,40}$/.test(String(i.id ?? ''))) return 'id: 3 to 40 small letters, digits or dashes';
  if (!num(i.size) || i.size <= 0 || i.size > 2) return 'size is the risk in R: 1 as a rule, 0.5 for low conviction, 2 for very high';
  if (!String(i.bet ?? '').trim()) return 'bet is empty: name in two to four words what this is really a bet on, the same words for the same bet';
  if (!isDay(i.until)) return 'until is YYYY-MM-DD';
  const days = (Date.parse(i.until) - Date.parse(today)) / DAY;
  if (days < 2 || days > 92) return `it would run ${days} days; the limits are 2 days and 3 months`;
  if (m.last && i.until > m.last) return `${m.code} must end by ${m.last}; take a later contract or an earlier day`;
  const odd = Object.keys(i.why ?? {}).filter((k) => !WHY.includes(k));
  if (odd.length) return `why has ${odd.join(', ')}; the parts are ${WHY.join(', ')}`;
  if (!i.why || typeof i.why !== 'object' || !Object.values(i.why).some((x) => String(x ?? '').trim().length > 20)) return 'why is empty';
  if (!String(i.wrong ?? '').trim()) return 'wrong (what would prove it wrong) is empty';
  if (i.hedge) {
    const h = i.hedge, gap = (['covers', 'cost', 'saves', 'plan'] as const).filter((k) => !String(h[k] ?? '').trim());
    if (gap.length) return `a hedge says what it covers, what it costs, what loss it saves and the plan; missing: ${gap.join(', ')}`;
    if (!(Date.parse(h.review) > 0) || !/T/.test(h.review) || Date.parse(h.review) > endOf(i.until)) return 'hedge.review is the time it will be looked at again, before its last day, such as 2027-01-13T14:00:00Z';
  }
  if (i.order) {
    const o = i.order, dir = i.side === 'short' ? -1 : 1;
    if (!['above', 'below'].includes(o.when) || !num(o.level) || (!m.curve && o.level <= 0)) return 'order needs when (above or below) and level: it enters once the market trades at that level or beyond';
    if (o.until != null && (!isDay(o.until) || o.until < today || o.until > i.until)) return 'order.until is a day from today to the last day of the idea';
    if (!i.option && ((num(i.stop?.level) && dir * (o.level - i.stop!.level!) <= 0) || (num(i.target?.level) && dir * (i.target!.level! - o.level) <= 0))) return 'the order level must lie between stop and target';
  }
  if (i.option) {
    if (!m.vol) return `options are priced only on ${MARKETS.filter((x) => x.vol).map((x) => x.code).join(', ')}`;
    const L = i.option.legs, E = i.option.ends;
    if (!Array.isArray(L) || !L.length || L.length > 2) return 'an option has one leg, or two for a spread';
    for (const l of L) if (!['call', 'put'].includes(l.cp) || !['buy', 'sell'].includes(l.side) || !num(l.level) || l.level <= 0) return 'a leg needs cp, side and level (a listed strike)';
    if (!L.every((l) => num(l.iv) && l.iv > 0.02 && l.iv < 3)) return 'each leg needs iv, the quoted volatility of that strike and expiry (0.21 = 21%); without a real one there is no option idea';
    if (!(Math.abs(Date.now() - Date.parse(i.option.quoted_at)) < 4 * DAY)) return 'quoted_at is the time of those volatilities, at most 4 days ago';
    if (L[0].side !== 'buy' || (L[1] && (L[1].side !== 'sell' || L[1].cp !== L[0].cp))) return 'bought options only: buy one, or buy one and sell a further one of the same type';
    if (L[1] && (L[0].cp === 'call' ? L[1].level <= L[0].level : L[1].level >= L[0].level)) return 'the sold strike must lie further out than the bought one';
    if (!Array.isArray(E) || E.length < 3 || !E.every((e) => num(e.p) && num(e.pct) && e.p >= 0 && e.pct > 0) || Math.abs(E.reduce((s, e) => s + e.p, 0) - 1) > 0.011) return 'ends: at least three possible prices at expiry (pct of the entry price) whose p add up to 1';
    if (Math.abs(E.reduce((s, e) => s + e.p * e.pct, 0) - 100) > 25) return 'ends are far from the entry price; is pct written as 105 for +5%?';
    return '';
  }
  if (!['long', 'short'].includes(i.side)) return 'side is long or short';
  for (const [k, v] of [['stop', i.stop], ['target', i.target]] as const) if (!v || num(v.atr) === num(v.level) || (v.atr ?? 1) <= 0) return `${k} needs either atr (above 0) or level`;
  const bad = oddsBad(i.odds);
  if (bad) return bad;
  if (!i.hedge && num(i.stop!.atr) && num(i.target!.atr) && !(EVof(i.target!.atr! / i.stop!.atr!, i.odds!, lossOf(m, i.stop!.atr!)) > 0)) return `EV is not positive at these odds (a stop loses ${lossOf(m, i.stop!.atr!).toFixed(2)}R on average, because it needs ${m.once ? 'the afternoon price' : 'an hourly close'})`;
  return '';
}

// A hedge whose review time has passed and about which nothing was decided since. The first round after the event must say keep, close or change.
export const reviewDue = (r: Row & { log: { at: number; do?: string }[] }, now: number) => ['waiting', 'open'].includes(r.status) && !!r.body.hedge && Date.parse(r.body.hedge.review) <= now && !r.log.some((l) => l.do !== 'fix' && l.at >= Date.parse(r.body.hedge!.review));

// An idea that was not entered, because the price had run past its stop or target or the odds no longer paid (his words 1 Jan 2027, 10:34 SGT: "if the market is
// opening with a gap, then ... they can't really enter"): the model is told for three days, so that it decides again.
export const missed = (r: Row, changed: number, now: number) => r.status === 'void' && !r.s.ask && !r.s.by && now - changed < 3 * DAY;

// ---------- risk budget ----------
// His words, 30 Dec 2026, 15:40 SGT: 50R a year for each book; 1R a trade as a rule, 0.5R or 2R by conviction, no number of trades to reach;
// once 25R are lost, 0.5R as a rule, 1R for high conviction. 1R of a trade = its size: the loss at the first stop, or the premium.
export const BUDGET = 50, CUT = 25;
// What an open or waiting idea can still lose, in R of the budget: to its present stop, or its premium.
export function atRisk(r: Row): number {
  if (!['waiting', 'open'].includes(r.status)) return 0;
  const lv = r.s.lv;
  if (!lv) return r.body.size;
  const dir = r.body.side === 'short' ? -1 : 1;
  return r.body.size * Math.max(0, (dir * (r.s.entry! - lv.at(-1)!.stop)) / Math.abs(r.s.entry! - lv[0].stop));
}
export function book(rows: Row[]): { net: number; risk: number; left: number; max: number } {
  const net = rows.filter((r) => r.status === 'closed').reduce((x, r) => x + r.s.r! * r.body.size, 0), risk = rows.reduce((x, r) => x + atRisk(r), 0);
  return { net, risk, left: BUDGET + Math.min(0, net) - risk, max: net <= -CUT ? 1 : 2 };
}
export function sizeBad(b: ReturnType<typeof book>, size: number): string {
  if (size > b.max) return `the book has lost ${(-b.net).toFixed(1)}R, so ${b.max}R is the largest size now and ${b.max / 2}R the rule`;
  return size > b.left + 1e-9 ? `only ${Math.max(0, b.left).toFixed(1)}R of the 50R budget is free (net loss plus open risk)` : '';
}

// ---------- prices ----------
export const round = (v: number, dp: number) => Number(v.toFixed(dp));
// A level as it is stored: the market's decimals, or eight figures for a ratio, which can be 85 or 0.00006.
const fix = (v: number, m: Market) => (m.legs && !m.curve ? Number(v.toPrecision(8)) : round(v, m.dp));
// Yahoo's answer as bars. Hourly: bad ticks cut, liveness marked, and the closing snapshot (a last row stamped off the market's own hours) left out.
// deno-lint-ignore no-explicit-any
export function bars(j: any, symbol: string, daily: boolean): Bar[] {
  const res = j?.chart?.result?.[0], q = res?.indicators?.quote?.[0];
  if (!res?.timestamp || !q) return [];
  let out: Bar[] = [];
  res.timestamp.forEach((t: number, i: number) => {
    const c = q.close?.[i];
    if (Number.isFinite(c) && c > 0) out.push({ ts: t * 1000, o: q.open?.[i] || c, h: q.high?.[i] || c, l: q.low?.[i] || c, c });
  });
  if (daily) return stampDaily(dropBadTicks(out), res.meta?.exchangeTimezoneName, symbol);
  const minutes = new Map<number, number>();
  for (const b of out) { const k = Math.floor(b.ts / 60000) % 60; minutes.set(k, (minutes.get(k) ?? 0) + 1); }
  out = out.filter((b) => b.ts % 60000 === 0 && minutes.get(Math.floor(b.ts / 60000) % 60)! >= 3);
  return markLive(dropBadTicks(out));
}
// A market booked on ONE price a day. His yes, 1 Jan 2027, 21:23 SGT, to "Take USD/IDR on the Trades page on one price a day?": "Entry, stop and target all count at the
// late-afternoon price, 16:00 to 18:00 SGT. A stop crossed earlier in the day is booked only at that price." Yahoo shows the rupiah moving in about 3 hours a day and repeats old
// prices in between, but its last price of those two hours was within 0.05% of the desk's other source on 24 of 24 days (25 Nov to 30 Dec 2026).
// Each day becomes one flat bar that ends at 18:00. A day on which the price never moved since the day before is a dead feed, not a price: it is left out.
export function onceADay(m: Market, h: Bar[]): Bar[] {
  const days = new Map<number, Bar[]>(), out: Bar[] = [];
  for (const b of h) if (!shutAt(m, b.ts)) { const d = Math.floor(b.ts / DAY); days.set(d, [...(days.get(d) ?? []), b]); }
  let before = NaN;
  for (const [d, k] of days) {
    const late = k.filter((b) => b.ts >= d * DAY + 8 * HOUR && b.ts < d * DAY + 10 * HOUR).at(-1), seen = k.filter((b) => b.ts < d * DAY + 10 * HOUR);
    if (late && seen.some((b) => b.h > b.l || (b.c !== before && !Number.isNaN(before)))) out.push({ ts: d * DAY + 9 * HOUR, o: late.c, h: late.c, l: late.c, c: late.c, live: true });
    before = k.at(-1)!.c;
  }
  return out;
}
// The hourly bars of two legs as one series: only hours in which both traded. High and low inside the hour are unknown, so a spread is known by its
// hourly closes alone, and its target needs an hourly close too.
export function spreadBars(m: Market, a: Bar[], b: Bar[]): Bar[] {
  const [A, B] = m.legs!, at = new Map(b.filter(isLive).map((x) => [x.ts, x.c])), y = (k: string, px: number) => CAL[k].y - (px - CAL[k].p) / CAL[k].dv, out: Bar[] = [];
  for (const x of a) {
    const q = at.get(x.ts);
    if (q == null || !isLive(x)) continue;
    const c = m.curve ? y(B.code, q) - y(A.code, x.c) : x.c / q, o = out.at(-1)?.c ?? c;
    out.push({ ts: x.ts, o, h: Math.max(o, c), l: Math.min(o, c), c, live: true });
  }
  return out;
}
// His words 31 Dec 2026, 14:21 SGT: an S&P idea need not wait for New York when the future trades nearly round the clock. While the cash index is shut its
// level is the future less the gap between the two at the cash close, the median of the last three closes. Such an hour is an estimate (`est`). Hours that
// touch 09:30 to 16:00 New York never come from the future, nor does anything after the cash close of an option's last day, which settles there.
export const OVERNIGHT_FROM = Date.parse('2026-12-31T07:00:00Z'); // no entry at an hour that was already known when the rule began
// The gap in force at a moment outside New York hours, or null.
function gapAt(cash: Bar[], fut: Bar[]): (ts: number) => number | null {
  const NY = 'America/New_York', f = new Map(fut.filter(isLive).map((x) => [x.ts, x.c])), days = new Map<string, Bar>(), local = (t: number) => new Date(t + tzOffset(t, NY));
  for (const b of cash) if (isLive(b)) days.set(local(b.ts).toISOString().slice(0, 10), b);
  const gaps: { at: number; v: number }[] = [];
  for (const b of days.values()) {
    const at = Math.floor((b.ts + HOUR) / HOUR) * HOUR, q = f.get(at - HOUR);
    if ([13, 16].includes(local(at).getUTCHours()) && q != null && Math.abs(q / b.c - 1) < .03) gaps.push({ at, v: q - b.c });
  }
  return (ts) => {
    const a = local(ts), min = a.getUTCHours() * 60 + a.getUTCMinutes(), three = gaps.filter((g) => g.at <= ts).slice(-3), last = three.at(-1), seen = cash.findLast((b) => b.ts < ts);
    return (min >= 570 && min < 960) || !last || ts - last.at > 5 * DAY || seen!.ts > last.at ? null : median(three.map((y) => y.v).sort((p, q) => p - q));
  };
}
export function overnight(cash: Bar[], fut: Bar[], until: string): Bar[] {
  const NY = 'America/New_York', stop = zonedTime(until, 16, 0, NY), out = [...cash], gap = gapAt(cash, fut);
  for (const x of fut) {
    if (!isLive(x) || x.ts < OVERNIGHT_FROM || x.ts >= stop || new Date(x.ts + tzOffset(x.ts, NY)).getUTCHours() === 9) continue;
    const g = gap(x.ts);
    if (g == null) continue;
    const v = (p: number) => round(p - g, 2);
    out.push({ ts: x.ts, o: v(x.o), h: v(x.h), l: v(x.l), c: v(x.c), live: true, est: true });
  }
  return out.sort((p, q) => p.ts - q.ts);
}
// ---------- the live price ----------
// The last trade of Yahoo's answer with its own time, if it fell into the venue's session (not the official close printed afterwards). Futures come 10 to 20
// minutes late, and some cash indices too. Nothing is entered at a price from before the idea stood on the page, so a late feed only delays the
// moment at which the entry becomes visible, never the time and level of the entry itself.
export type Quote = { px: number; at: number; est?: boolean };
// deno-lint-ignore no-explicit-any
export function quote(j: any): Quote | null {
  const m = j?.chart?.result?.[0]?.meta, r = m?.currentTradingPeriod?.regular, px = m?.regularMarketPrice, at = m?.regularMarketTime;
  return px > 0 && at > 0 && (!r || (at >= r.start && at <= r.end)) ? { px, at: at * 1000 } : null;
}
// An index whose cash market is shut, from its future.
export function indexQuote(cash: Quote | null, fut: Quote | null, hc: Bar[], hf: Bar[], until: string): Quote | null {
  const g = fut && (!cash || fut.at > cash.at) && fut.at < zonedTime(until, 16, 0, 'America/New_York') ? gapAt(hc, hf)(fut.at) : null;
  return g == null ? cash : { px: round(fut!.px - g, 2), at: fut!.at, est: true };
}
export function spreadQuote(m: Market, a: Quote | null, b: Quote | null): Quote | null {
  if (!a || !b || Math.abs(a.at - b.at) > 15 * 60000) return null;
  const bar = (x: Quote): Bar => ({ ts: 0, o: x.px, h: x.px, l: x.px, c: x.px, live: true }), s = spreadBars(m, [bar(a)], [bar(b)])[0];
  return { px: s.c, at: Math.min(a.at, b.at) };
}
const dated = (m: Market): boolean => (m.legs ? m.legs.every(dated) : !!m.last);
// May this price be used for a decision taken at `from`? A future's last trade is a trade. Indices, funds and currencies are also requoted while they are
// shut, so they must have moved since the first price read after `from`, which is kept in `s.q`.
const moved = (s: State, m: Market, q: Quote | null | undefined, from: number) => !!q && q.at >= from && (dated(m) || (!!s.q && s.q.at >= from && q.at > s.q.at && q.px !== s.q.px));
const first = (s: State, q: Quote | null | undefined, from: number) => !!q && q.at >= from && !(s.q && s.q.at >= from);
// ---------- a market that reopens ----------
// Futures come without minutes. Nothing of the first minute after their scheduled opening counts (18:00 New York; grains 20:00 and 09:30), so the first price after it is used.
const MIN = 60000, GRAIN = /^Z[CSW]/;
const opensAt = (m: Market, at: number) => { const t = Math.floor((((at + tzOffset(at, 'America/New_York')) % DAY) + DAY) % DAY / MIN); return GRAIN.test(m.code) ? t === 1200 || t === 570 : t === 1080; };
// A leg of a spread has no minutes either: its last trade must come after the first minute of its session.
// deno-lint-ignore no-explicit-any
export function legQuote(m: Market, j: any): Quote | null {
  const q = quote(j), start = j?.chart?.result?.[0]?.meta?.currentTradingPeriod?.regular?.start;
  return q && (dated(m) ? opensAt(m, q.at) : start > 0 && q.at < start * 1000 + MIN) ? null : q;
}
// deno-lint-ignore no-explicit-any
export function minutes(j: any): Bar[] {
  const res = j?.chart?.result?.[0], q = res?.indicators?.quote?.[0], out: Bar[] = [];
  res?.timestamp?.forEach((t: number, i: number) => { const c = q?.close?.[i]; if (c > 0 && t % 60 === 0) out.push({ ts: t * 1000, o: q.open?.[i] || c, h: q.high?.[i] || c, l: q.low?.[i] || c, c }); });
  return dropBadTicks(out);
}
// Is it really trading? A shut market's feed can jump once and then stand still (USD/KRW on 1 Jan 2027: 1,331.4, then 1,326.8 for hours).
// At least three different closes among the minutes of that stretch.
const alive = (k: Bar[], from: number, to: number) => new Set(k.filter((b) => b.ts >= from && b.ts <= to).map((b) => b.c)).size >= 3;
// Asian currencies whose home market opens later than the feed begins on a Monday (08:00 Singapore): minutes after 08:00. His words 1 Jan 2027, 10:38 and 10:40 SGT:
// "for IDR, peso, Taiwan, it opens only at 9", "India actually opens at 11:30"; everything else from the first price, 08:00. Only after a closure, not every night.
const HOME: Record<string, number> = { USDTWD: 60, USDIDR: 60, USDPHP: 60, USDINR: 210 };
const shutBefore = (all: Bar[], b: Bar) => !all.some((x) => isLive(x) && x.ts + HOUR <= b.ts && x.ts + HOUR > b.ts - HOUR); // the hour that holds the minute itself says nothing
// The moment the home market opens on the day of these minutes, if the currency was shut before them; 0 = no such wait.
const homeOpen = (m: Market, k: Bar[], all: Bar[]) => (HOME[m.code] && k.length && shutBefore(all, k[0]) ? Math.floor(k[0].ts / DAY) * DAY + HOME[m.code] * MIN : 0);
// The first minute with a real trade after a pause, if the market opened after `from`: its close, null while that minute may still change, undefined = no opening.
// A flat minute at the old price is a requote. A pause is 20 minutes without a price, or no hour with trades just before the first minute of the day's feed.
function opening(m: Market, k: Bar[], all: Bar[], from: number, now: number): Quote | null | undefined {
  let wait = false;
  const home = homeOpen(m, k, all);
  for (let i = 0; i < k.length; i++) {
    const b = k[i], p = k[i - 1];
    if (p ? b.ts - p.ts > 20 * MIN : shutBefore(all, b)) wait = true;
    if (!wait || b.ts < home || !(b.h > b.l || (p && b.c !== p.c))) continue;
    if (!alive(k, b.ts, b.ts + 20 * MIN)) { if (now > b.ts + 21 * MIN) continue; return null; } // one stray quote opens no market
    if (b.ts >= from) return i < k.length - 1 || now > b.ts + 21 * MIN ? { px: b.c, at: b.ts + MIN } : null;
    wait = false;
  }
  if (wait && home && now < home + LATE) return null; // its home market has not opened yet
}
// The opening after `from` and the live price, each only if it may be used. Without minutes there is no telling whether an index, a fund or a currency has just opened: no live price then.
function usableNow(s: State, m: Market, p: Prices, all: Bar[], from: number, now: number): { o: Quote | null | undefined; q: Quote | null } {
  const q = p.q, ok = moved(s, m, q, from);
  if (m.legs || dated(m) || q?.est) return { o: undefined, q: ok && (m.legs || !opensAt(m, q!.at)) ? q! : null };
  const k = p.m ?? [], o = opening(m, k, all, from, now);
  return { o, q: ok && o !== null && k.length && q!.at - k.at(-1)!.ts < 30 * MIN && alive(k, q!.at - 20 * MIN, q!.at) && (!o || q!.at > o.at) ? q! : null };
}
// The first hour after a pause.
const opens = (all: Bar[], b: Bar) => !all.some((x) => isLive(x) && x.ts < b.ts && x.ts + HOUR >= b.ts);
const LATE = 3 * HOUR; // without a usable live price for so long, the first full hourly close after the post is taken, as before 1 Jan 2027
// An hour that ended between two moments and whose bar may still change: a later price must wait for it, or it would hide what that hour did.
const open = (all: Bar[], m: Market, from: number, to: number, now: number) => all.some((b) => isLive(b) && b.ts + HOUR > from && b.ts + HOUR <= to && !over(b, m.sym, now));
function entryAt(row: Row, m: Market, all: Bar[], p: Prices, now: number): Quote | null {
  const o = row.body.order, s = row.s, h = p.h, now1 = usableNow(s, m, p, all, row.posted, now), O = now1.o;
  if (!o) {
    if (O !== undefined) return O; // null: that minute is not over yet
    if (now1.q) return now1.q;
    const b = firstHour(h, Math.max(row.posted, p.m ? homeOpen(m, p.m, all) : 0));
    return b && (m.once || now - b.ts - HOUR > LATE) ? { px: b.c, at: b.ts + HOUR, ...(b.est ? { est: true } : {}) } : null;
  }
  const up = o.when === 'above', hit = (x: number) => (up ? x >= o.level : x <= o.level), worse = (x: number) => (up ? Math.max(o.level, x) : Math.min(o.level, x));
  // Buy below or sell above the market (a limit) fills at its level; buy above or sell below (a stop order) at its level or where the market already is.
  // Where a market reopens beyond the level, the level itself never traded: either kind then fills at the market, after the first minute.
  const limit = !row.body.option && up === (row.body.side === 'short');
  // That hour without its first minute, where the minutes are known. Where they are not, only its close is surely a later price
  // (the live price, read every two minutes, sees what happens in between).
  const late = (b: Bar): Bar => {
    const rest = O ? p.m!.filter((x) => x.ts >= O.at && x.ts < b.ts + HOUR) : [];
    return O && O.at > b.ts && O.at <= b.ts + HOUR ? { ...b, o: O.px, h: Math.max(O.px, b.c, ...rest.map((x) => x.h)), l: Math.min(O.px, b.c, ...rest.map((x) => x.l)) } : { ...b, o: b.c, h: b.c, l: b.c };
  };
  // A fill must fall before the order runs out; that it is read later does not matter. A level touched somewhere inside an hour counts as the last minute of that
  // hour, so that the close of the same hour can already stop the trade.
  const end = endOf(o.until ?? s.until ?? row.body.until), fits = (x: Quote | null | undefined) => !!x && x.at <= end && hit(x.px) && !open(all, m, row.posted + HOUR - 1, x.at, now);
  const home = p.m ? homeOpen(m, p.m, all) : 0, at1 = (x: Bar) => !!O && O.at > x.ts && O.at <= x.ts + HOUR; // the hour that holds the opening minute
  const live = fits(O) ? O! : fits(now1.q) ? now1.q! : null;
  for (const x of h) {
    if (x.ts < row.posted || x.ts + HOUR > end || (home && !at1(x) && x.ts >= p.m![0].ts - HOUR && x.ts <= home)) continue;
    const start = !m.legs && (at1(x) || opens(all, x)), b = start ? late(x) : x;
    if (!hit(m.legs ? b.c : up ? b.h : b.l)) continue;
    if (live && b.ts + HOUR >= live.at) break;
    return { px: limit && !(start && hit(b.o)) ? o.level : worse(m.legs ? b.c : b.o), at: b.ts + HOUR - MIN, ...(b.est ? { est: true } : {}) };
  }
  if (!live) return null;
  const at = all.find((b) => b.ts <= live.at && live.at < b.ts + HOUR), gap = live === O || (!m.legs && !!at && at.ts >= row.posted && opens(all, at) && hit(at.o));
  return { ...live, px: limit && !gap && s.q && !hit(s.q.px) ? o.level : live.px };
}
// Days that end at 17:00 New York, as for FX; what trades on a weekend belongs to Monday. A day with gaps, fewer than 60% of the usual number of common
// hours, is no session: its range would be too small and its close too early.
function spreadDays(h: Bar[]): Bar[] {
  const out: Bar[] = [], hours: number[] = [];
  for (const b of h) {
    const end = b.ts + HOUR;
    let d = Math.floor((end + tzOffset(end, 'America/New_York') + 7 * HOUR - 1) / DAY);
    while (new Date(d * DAY).getUTCDay() % 6 === 0) d++;
    const l = out.at(-1);
    if (l && l.ts === d * DAY) { l.h = Math.max(l.h, b.h); l.l = Math.min(l.l, b.l); l.c = b.c; hours[out.length - 1]++; continue; }
    const sd = new Date(d * DAY).toISOString().slice(0, 10);
    out.push({ ts: d * DAY, o: b.o, h: b.h, l: b.l, c: b.c, sd, ce: zonedTime(sd, 17, 0, 'America/New_York') }); hours.push(1);
  }
  const usual = median([...hours].sort((x, y) => x - y));
  return out.filter((_, i) => hours[i] >= .6 * usual);
}
// Daily sessions that were complete at `at`. FX from hourly bars on the 17:00 New York cut, others the venue's own.
export function sessions(hourly: Bar[], daily: Bar[], sym: string, at: number): Bar[] {
  const own = () => spreadDays(hourly.filter(isLive)).filter((b) => b.ce! <= at);
  if (sym.includes('/')) return own();
  if (!/=X$/.test(sym)) return completeDaily(daily, at);
  // The FX rule wants a price nearly round the clock. A currency that trades 8 to 16 hours a day (rupee, ringgit, real, peso) then loses most of its
  // days, and its ATR would come from scattered old ones: it gets days of its own usual length, on the same cut.
  const all = completeDaily(fxNySessions(hourly), at), o = own(), from = o.at(-21)?.sd;
  return from && all.filter((b) => b.sd! >= from).length < 19 ? o : all;
}
// THE ONE RULE for every hourly price used below (30 Dec 2026): the bar was a real trade, not a requote, and its own hour is over.
export const usable = (h: Bar[], sym: string, now: number) => h.filter((b) => isLive(b) && over(b, sym, now));
// Daily sessions behind the hourly prices: more than three later weekdays with trades and no session of theirs.
export const behind = (d: Bar[], h: Bar[], at: number) => new Set(h.filter((b) => isLive(b) && b.ts >= (d.at(-1)?.ce ?? d.at(-1)?.ts ?? 0) && b.ts < at).map((b) => new Date(b.ts)).filter((x) => x.getUTCDay() % 6).map((x) => x.toISOString().slice(0, 10))).size > 3;
// Can an idea on this market be entered, marked and stopped at all? '' or the reason. Asked for every idea before it is stored, and for every line of the sheet.
export function unpriceable(m: Market, hourly: Bar[], daily: Bar[], now: number): string {
  const h = usable(hourly, m.sym, now), d = sessions(hourly, daily, m.sym, now);
  if (d.length < 21) return `${m.code} has only ${d.length} full days of ${m.legs ? 'hours in which both legs have a price (their hours differ, or the feed is down)' : 'prices'}`;
  if (behind(d, h, now)) return `the daily prices of ${m.code} are behind its hourly ones`;
  const from = d.at(-20)!, a = Date.parse(barDate(from)), n = h.filter((b) => b.ts >= a).length / 20;
  if (n < 3 && !m.once) return `${m.code} has only ${n.toFixed(1)} hours with real trades a day in the feed, too few to enter and stop an idea on hourly closes`;
  return '';
}
const CLOSES = 2.1; // the average daily range as a multiple of the average daily change, where only closes are known
export const atrOf = (m: Market, d: Bar[]) => { const a = atr20(d); return a && m.once ? a * CLOSES : a; };
export function atr20(d: Bar[]): number | null {
  if (d.length < 21) return null;
  let s = 0;
  for (let i = d.length - 20; i < d.length; i++) s += Math.max(d[i].h - d[i].l, Math.abs(d[i].h - d[i - 1].c), Math.abs(d[i].l - d[i - 1].c));
  return s / 20 || null;
}
// An hour counts once it is over; quotes outside FX come up to 20 minutes late.
export const over = (b: Bar, sym: string, now: number) => now >= b.ts + HOUR + (spot(sym) ? 3 : 20) * 60000;
export const firstHour = (h: Bar[], from: number) => h.find((b) => b.ts >= from) ?? null;
// The last instant of an idea: 17:00 New York in winter on its last day (22:00 UTC).
export const endOf = (until: string) => Date.parse(until + 'T22:00:00Z');

export function levels(i: Idea, entry: number, atr: number, m: Market): { stop: number; target: number; rr: number } | string {
  const dir = i.side === 'long' ? 1 : -1;
  const stop = fix(num(i.stop!.atr) ? entry - dir * i.stop!.atr! * atr : i.stop!.level!, m), target = fix(num(i.target!.atr) ? entry + dir * i.target!.atr! * atr : i.target!.level!, m);
  if (!(dir * (entry - stop) > 0)) return 'the price was already past the stop when it would have entered';
  if (!(dir * (target - entry) > 0)) return 'the price was already past the target when it would have entered';
  return { stop, target, rr: Math.abs(target - entry) / Math.abs(entry - stop) };
}

export type Px = { px: number; at: number; est?: boolean };
export type Exit = Px & { why: 'target' | 'stop' | 'time' | 'model' };
export type Lv = { at: number; stop: number; target: number }; // levels in force for hours that start at or after `at`
// Walk the usable hours since `from`. `ask` = when the model asked to close; `was` = the last price already seen.
export function walk(h: Bar[], t: { dir: number; lv: Lv[] | null; from: number; until: string; ask: number | null; was: Px | null; once?: boolean }, sym: string, now: number): { exit: Exit | null; last: Px | null } {
  const end = endOf(t.until);
  let last = t.was;
  for (const b of h) {
    if (b.ts + HOUR <= t.from) continue;
    if (b.ts + HOUR > end) break;
    const part = b.ts < t.from; // the hour in which it was entered: its high and low may be older than the entry, so only its close counts
    last = { px: b.c, at: b.ts + HOUR, ...(b.est ? { est: true } : {}) };
    const L = t.lv?.filter((x) => x.at <= b.ts).at(-1) ?? t.lv?.[0];
    if (L && t.dir * (b.c - L.stop) <= 0) return { exit: { ...last, why: 'stop' }, last };
    if (L && t.dir * ((part || sym.includes('/') ? b.c : t.dir > 0 ? b.h : b.l) - L.target) >= 0) {
      // Opened beyond the target: an order resting there gets the price after the open. The first price can be far off, so the worse of open and close, never worse than the target.
      const far = part || sym.includes('/') ? 0 : Math.max(0, Math.min(t.dir * (b.o - L.target), t.dir * (b.c - L.target)));
      return { exit: { px: far ? L.target + t.dir * far : L.target, at: last.at, why: 'target' }, last };
    }
    if (t.ask != null && b.ts >= t.ask) return { exit: { ...last, why: 'model' }, last };
  }
  // It ends at that price only when nothing can be missing: prices reach the last two hours, or the feed already shows a later trade.
  // A contract that no longer trades has no later one: five days on, a price from its last day will do. Until then it stays open and shows as stale.
  const whole = last && (last.at >= end - (t.once ? 12 : 2) * HOUR || h.some((b) => b.ts + HOUR > end) || (now >= end + 5 * DAY && last.at >= end - DAY));
  return { exit: last && whole && now >= end + 30 * 60000 ? { ...last, why: 'time' } : null, last };
}

// ---------- one idea, one step ----------
export type State = {
  entry?: number; entry_at?: number; atr?: number; rr?: number; loss?: number; ev?: number; lv?: Lv[]; until?: string; ask?: number; last?: number; last_at?: number; r?: number;
  exit?: number; exit_at?: number; exit_why?: string; void_why?: string; K?: Strike[]; prem?: number; val?: number; vol?: number; rate?: number; div?: number; spot_exit?: number;
  q?: Quote; read_at?: number; by?: number; // first price read after a decision; when the entry price could be read; the number under which a corrected idea goes on, this row is then not shown
  last_est?: boolean; entry_est?: boolean; exit_est?: boolean; // the index level came from the future
};
export type Row = { status: 'waiting' | 'open' | 'closed' | 'void'; body: Idea; posted: number; s: State };
export type Prices = { h: Bar[]; d: Bar[]; vol?: Bar[]; rate?: number; div?: number; q?: Quote | null; m?: Bar[] }; // m = today's minutes, for what has any
// The last volatility whose hour was over at that moment, never one from an hour still to come.
const nearest = (h: Bar[] | undefined, at: number) => { const b = h?.filter((x) => x.ts + HOUR <= at).at(-1); return b && at - b.ts < 4 * DAY ? b.c / 100 : null; };
const YEAR = 365 * DAY;
// Brings one idea up to `now`. Returns the new row, or a reason why nothing could be done (left as it was, never guessed).
// An idea that waits for its entry already shows where its market stands: the last usable hour. Not a price of the idea, only for the eye.
export function seen(row: Row, m: Market, h: Bar[], now: number): Row {
  const b = row.status === 'waiting' ? usable(h, m.sym, now).filter((x) => !shutAt(m, x.ts)).at(-1) : undefined, at = b && b.ts + HOUR;
  return b && at! > (row.s.last_at ?? 0) ? { ...row, s: { ...row.s, last: b.c, last_at: at, ...(m.fut ? { last_est: !!b.est } : {}) } } : row;
}
export function advance(row: Row, m: Market, raw: Prices, now: number): Row | string {
  const on = (b: Bar) => !shutAt(m, b.ts), given: Prices = { ...raw, h: raw.h.filter(on), m: raw.m?.filter(on), q: raw.q && !shutAt(m, raw.q.at) ? raw.q : null }; // nothing below sees a price of a holiday
  const p = { ...given, h: usable(given.h, m.sym, now), vol: given.vol && usable(given.vol, m.vol!, now) }; // nothing below sees another hourly bar
  const i = row.body, s: State = { ...row.s }, until = s.until ?? i.until, dir = i.side === 'short' ? -1 : 1;
  let status = row.status;
  const gone = (why: string): Row => ({ ...row, status: 'void', s: { ...s, void_why: why } });
  if (status === 'waiting') {
    if (s.ask) return gone('withdrawn by the model before it was entered');
    // One price a day stands for 16:00 to 18:00: an idea, or a wish to close, that came after 16:00 takes the next day's.
    const b = entryAt(m.once ? { ...row, posted: row.posted + HOUR } : row, m, given.h, p, now), last = i.order?.until ?? until;
    if (!b) {
      // Only when prices past its last moment are in (or never will be, 5 days on): with the feed down it may have been reached unseen.
      const end = endOf(last);
      if (i.order && now > end + HOUR && (now > end + 5 * DAY || p.h.some((x) => x.ts + HOUR > end))) return gone(`the order level was not reached by ${last}`);
      // also after its last day: no price at all may be a feed that is down
      return first(s, p.q, row.posted) ? { ...row, s: { ...s, q: p.q! } } : i.order ? 'waiting for its level' : m.once ? 'waiting for the price of 16:00 to 18:00 SGT' : 'waiting for a live price, or for the close of the first minute after the market opens';
    }
    const at = b.at, days = sessions(given.h, p.d, m.sym, at), atr = atrOf(m, days);
    if (at > endOf(until)) return gone('the market did not trade before its last day');
    delete s.q; s.read_at = now;
    if (i.option) {
      const vol = nearest(p.vol, at);
      if (vol == null || p.rate == null || p.div == null) return 'no volatility, rate or dividend to price the option with';
      const then = nearest(p.vol, Date.parse(i.option.quoted_at));
      if (then == null) return 'no volatility index at the time of the quote';
      const K = strikes(i.option.legs, then), prem = value(K, b.px, (endOf(until) - at) / YEAR, vol, p.rate, p.div);
      if (!(prem > 0)) return gone('the structure has no premium at the entry price');
      const ev = optionEV(K, b.px, i.option.ends, prem);
      if (!i.hedge && !(ev > 0)) return gone(`at the entry price the option costs too much: EV ${ev.toFixed(2)} of the premium`);
      Object.assign(s, { entry: b.px, entry_at: at, K, prem, val: prem, vol, rate: p.rate, div: p.div, ev, r: 0, last: b.px, last_at: at, ...(m.fut ? { last_est: !!b.est, entry_est: !!b.est } : {}), ...(atr ? { atr } : {}) });
    } else {
      if (atr == null) return 'fewer than 21 daily sessions for the ATR';
      if (behind(days, p.h, at)) return 'the daily prices are behind, so the ATR would be an old one';
      const L = levels(i, b.px, atr, m);
      if (typeof L === 'string') return gone(L);
      const loss = lossOf(m, Math.abs(b.px - L.stop) / atr), ev = EVof(L.rr, i.odds!, loss);
      if (!i.hedge && !(ev > 0)) return gone(`at the entry price the odds no longer pay: EV ${ev.toFixed(2)}R`);
      Object.assign(s, { entry: b.px, entry_at: at, atr, rr: L.rr, loss, ev, lv: [{ at, stop: L.stop, target: L.target }], r: 0, last: b.px, last_at: at });
    }
    status = 'open';
  }
  if (status !== 'open') return row;
  // Asked to close: at the first live price after that (or the close of the first minute, if the market was shut), once every hour before it is known. Without one, the next hourly close, as `walk` does.
  const u = s.ask != null ? usableNow(s, m, p, given.h, s.ask, now) : null, c = u && (u.o === undefined ? u.q : u.o);
  const out = c && c.at <= endOf(until) && !open(given.h, m, s.last_at!, c.at, now) ? c : null;
  if (s.ask != null && !out && first(s, p.q, s.ask)) s.q = p.q!;
  // The hourly close stands in only when there is no better price and no opening to wait for.
  const w = walk(out ? p.h.filter((b) => b.ts + HOUR <= out.at) : p.h, { dir, lv: i.option ? null : s.lv!, from: s.last_at!, until, ask: out || u?.o === null || s.ask == null ? null : s.ask + (m.once ? HOUR : 0), once: m.once, was: { px: s.last!, at: s.last_at!, est: s.last_est } }, m.sym, now);
  if (out && !w.exit && out.at > w.last!.at) { w.exit = { ...out, why: 'model' }; w.last = out; }
  if (w.last) { s.last = w.last.px; s.last_at = w.last.at; if (m.fut) s.last_est = !!w.last.est; }
  const px = w.exit?.px ?? s.last!, at = w.exit?.at ?? s.last_at!;
  if (i.option) {
    const settled = w.exit?.why === 'time', vol = settled ? 0 : nearest(p.vol, at);
    if (vol == null) return 'no volatility to price the option with';
    s.val = value(s.K!, px, settled ? 0 : (endOf(until) - at) / YEAR, vol, s.rate!, s.div!);
    s.r = s.val / s.prem! - 1;
  } else s.r = (dir * (px - s.entry!)) / Math.abs(s.entry! - s.lv![0].stop);
  if (w.exit) { Object.assign(s, { exit: px, exit_at: at, exit_why: w.exit.why, ...(w.exit.est ? { exit_est: true } : {}) }); status = 'closed'; }
  return { ...row, status, s };
}

// A change of mind. The model may close, move the target, bring the last day in or out (3 months from entry at most), or tighten the stop.
export function change(row: Row, m: Market, c: Change, now: number): { s: State; was: string | number | null; to: string | number | null } | string {
  const i = row.body, s = row.s, dir = i.side === 'short' ? -1 : 1;
  if (!['waiting', 'open'].includes(row.status)) return `it is already ${row.status}`;
  if (!String(c.why ?? '').trim()) return 'why is empty';
  if (c.odds && oddsBad(c.odds)) return oddsBad(c.odds);
  if (c.do === 'keep') return i.hedge ? { s, was: null, to: null } : 'keep is for a hedge whose review is due; an idea you do not change needs no entry';
  if (c.do === 'close') return { s: { ...s, ask: s.ask ?? now }, was: null, to: null };
  if (c.do === 'until') {
    const today = new Date(now + 8 * HOUR).toISOString().slice(0, 10), from = new Date(s.entry_at ?? row.posted).toISOString().slice(0, 10);
    if (i.option) return 'an option keeps its expiry; close it instead';
    if (!isDay(c.until) || c.until! <= today) return 'until must be a day after today; to end it now use close';
    if ((Date.parse(c.until!) - Date.parse(from)) / DAY > 92) return 'more than 3 months from its entry';
    if (m.last && c.until! > m.last) return `${m.code} must end by ${m.last}`;
    return { s: { ...s, until: c.until }, was: s.until ?? i.until, to: c.until! };
  }
  if (!['stop', 'target'].includes(c.do)) return 'do is close, stop, target, until or keep';
  if (i.option) return 'an option has no stop or target; close it instead';
  if (row.status !== 'open') return 'it is not entered yet; close it and post it again with new levels';
  if (!num(c.level) || (!m.curve && c.level <= 0)) return 'level is a price';
  const L = s.lv!.at(-1)!, lv = fix(c.level, m);
  if (c.do === 'stop' && dir * (lv - L.stop) <= 0) return 'a stop may only be tightened';
  if (c.do === 'stop' && dir * (s.last! - lv) <= 0) return 'the price is already past that stop; use close';
  if (c.do === 'target' && dir * (lv - s.last!) <= 0) return 'the price is already past that target; use close';
  if (c.do === 'target' && lv === L.target) return 'that is the present target';
  return { s: { ...s, lv: [...s.lv!, { at: now, stop: L.stop, target: L.target, [c.do]: lv }] }, was: L[c.do as 'stop' | 'target'], to: lv };
}

// A slip on the card, put right in place (his words 1 Jan 2027, 09:34 SGT: "this is just a correction of a mistake", not for the Changes tab). Words, figures
// in the words and links only: whatever makes the trade (market, side, size, entry, stop, target, last day, odds) is a change of mind. The old text stays in the log.
export function fixText(i: Idea, c: Change): { text: Partial<Idea>; was: Partial<Idea> } | string {
  const t = c.text, keys = Object.keys(t ?? {}) as ('why' | 'wrong' | 'steps' | 'links')[];
  if (!String(c.why ?? '').trim()) return 'why is empty: say in one line what was wrong';
  if (!keys.length || keys.some((k) => !['why', 'wrong', 'steps', 'links'].includes(k))) return 'text holds the corrected why, wrong, steps or links, nothing else; the trade itself is changed with stop, target, until or close';
  if (t!.why && (typeof t!.why !== 'object' || Object.entries(t!.why).some(([k, v]) => !WHY.includes(k) || typeof v !== 'string'))) return `the parts of why are ${WHY.join(', ')}, each a text`;
  if (t!.wrong != null && !String(t!.wrong).trim()) return 'wrong is empty';
  if ((t!.steps && !Array.isArray(t!.steps)) || (t!.links && !Array.isArray(t!.links))) return 'steps and links are lists';
  if (JSON.stringify(t).length > 20000) return 'too long';
  return { text: { ...t, ...(t!.why ? { why: { ...i.why, ...t!.why } } : {}) }, was: Object.fromEntries(keys.map((k) => [k, i[k] ?? null])) as Partial<Idea> };
}

// ---------- the daily comment ----------
// A model's comment of the day, or a study of the desk. Empty parts are left out; nothing is cut in silence.
export type Comment = { question?: string; title?: string; short: string; news?: string; changed?: string; positions?: { n: number[]; say: string }[]; macro?: string; watch?: { what: string; then: string }[];
  table?: { head: string[]; rows: string[][]; note?: string }; links?: { t: string; u: string }[] };
// deno-lint-ignore no-explicit-any
export function checkComment(c: any, own: number[], desk = false): Comment | string {
  if (!c || typeof c !== 'object' || Array.isArray(c)) return 'comment is an object';
  const parts = ['question', 'title', 'short', 'news', 'changed', 'positions', 'macro', 'watch', 'table', 'links'], odd = Object.keys(c).filter((k) => !parts.includes(k)), out: Record<string, unknown> = {};
  if (odd.length) return `comment has ${odd.join(', ')}; the parts are ${parts.join(', ')}`;
  const text = (x: unknown) => typeof x === 'string' && !!x.trim();
  for (const k of ['question', 'title', 'short', 'news', 'changed', 'macro']) {
    if (c[k] != null && typeof c[k] !== 'string') return `${k} is a text`;
    if (text(c[k])) out[k] = c[k].trim();
  }
  if (!out.short) return 'short is empty: the whole comment in one or two sentences';
  for (const k of ['positions', 'watch', 'links']) if (c[k] != null && !Array.isArray(c[k])) return `${k} is a list`;
  if (c.positions?.length) {
    if (desk) return 'the desk has no positions';
    // deno-lint-ignore no-explicit-any
    const p = c.positions.map((x: any) => ({ n: [x?.n].flat(), say: x?.say }));
    // deno-lint-ignore no-explicit-any
    if (p.some((x: any) => !x.n.length || !x.n.every(num) || !text(x.say))) return 'each of positions needs n (a number, or a list of numbers for one shared line) and say';
    // deno-lint-ignore no-explicit-any
    const no = p.flatMap((x: any) => x.n).filter((n: number) => !own.includes(n));
    if (no.length) return `positions name ${no.join(', ')}, which is not one of your ideas`;
    out.positions = p;
  }
  if (c.watch?.length) { if (c.watch.some((x: { what?: string; then?: string }) => !text(x?.what) || !text(x?.then))) return 'each of watch needs what (the level or event) and then (what you would do)'; out.watch = c.watch; }
  if (c.links?.length) { if (c.links.some((x: { u?: string }) => !/^https:\/\//.test(x?.u ?? ''))) return 'each of links needs t and u, an https address'; out.links = c.links; }
  if (c.table != null) {
    const t = c.table, cell = (x: unknown) => typeof x === 'string';
    if (!Array.isArray(t?.head) || !Array.isArray(t?.rows) || !t.head.length || !t.head.every(cell) || !t.rows.every((r: unknown) => Array.isArray(r) && r.length === t.head.length && r.every(cell))) return 'table needs head and rows, all texts, each row as long as head';
    out.table = t;
  }
  if (JSON.stringify(out).length > 40000) return 'too long';
  return out as Comment;
}

// ---------- how often it happened ----------
export type Count = { n: number; apart: number; target: number; stop: number; time: number };
export type Base = { from: string; all: Count; alike: Count | null; season: Count | null; alike_is: string };
const STATES = new WeakMap<Bar[], string[]>();
// For every session: above or below its 50- and 200-day average, up or down over 20 days.
export function states(d: Bar[]): string[] {
  const had = STATES.get(d);
  if (had) return had;
  let a = 0, b = 0;
  const out = d.map((x, i) => {
    a += x.c - (i >= 50 ? d[i - 50].c : 0); b += x.c - (i >= 200 ? d[i - 200].c : 0);
    return i < 199 ? '' : `${x.c > a / 50 ? 'above' : 'below'} its 50-day average, ${x.c > b / 200 ? 'above' : 'below'} its 200-day average, ${x.c > d[i - 20].c ? 'up' : 'down'} over 20 days`;
  });
  STATES.set(d, out);
  return out;
}
const dayOf = (b: Bar) => { const [, m, d] = barDate(b).split('-').map(Number); return (m - 1) * 30.42 + d; };
// From every past close: stop and target in that day's ATR, up to `days` sessions. A day that touched both counts as a stop.
// The live rule is a stop on an hourly close. Daily history cannot show hourly closes, so the stop is looked for `overrun` further out, which on two years
// of hourly bars gives the same shares (docs/trade_ideas.md). A spread has daily closes only: its ATR is a multiple of the average daily change, and both
// levels are looked for 0.3 ATR nearer, measured the same way on 12 pairs.
// One price a day (`once`) is what the history shows, so nothing is moved there. Another currency counted from the desk's closes: its ATR is 2.1 times the average daily change (measured on ten currencies, Jun to Dec 2026: 1.9 to 2.5, CNH 2.1), and a level
// touched inside a day is looked for 0.35 ATR nearer, checked against made-up random prices with known highs and lows (ideas.test.ts).
// `apart` = how many of the cases do not overlap, which is the honest size of the sample.
export function baseRate(d: Bar[], side: 'long' | 'short', stopAtr: number, targetAtr: number, days: number, m: Market): Base | null {
  const near = m.legs ? .3 : m.once ? 0 : m.desk ? .35 : 0, far = m.once ? 0 : m.legs ? -near : overrun(m) - near, wide = m.legs ? (m.curve || overrun(m) < .2 ? 1.7 : 1.35) : m.desk ? CLOSES : 1;
  if (d.length < 300 || !(stopAtr > near) || !(targetAtr > near) || days < 1) return null;
  const dir = side === 'long' ? 1 : -1, zero = () => ({ n: 0, apart: 0, target: 0, stop: 0, time: 0 }), at = { all: -1e9, alike: -1e9, season: -1e9 };
  const all: Count = zero(), alike: Count = zero(), season: Count = zero(), st = states(d), now = st[d.length - 1], doy = dayOf(d[d.length - 1]);
  const tr = d.map((b, i) => (i ? wide * Math.max(b.h - b.l, Math.abs(b.h - d[i - 1].c), Math.abs(b.l - d[i - 1].c)) : 0));
  let sum = 0;
  for (let i = 1; i < d.length - days; i++) {
    sum += tr[i] - (i > 20 ? tr[i - 20] : 0);
    if (i < 21) continue;
    const a = sum / 20;
    if (!(a > 0)) continue;
    const S = d[i].c - dir * (stopAtr + far) * a, T = d[i].c + dir * (targetAtr - near) * a;
    let hit: 'target' | 'stop' | 'time' = 'time';
    for (let k = i + 1; k <= i + days; k++) {
      if (dir > 0 ? d[k].l <= S : d[k].h >= S) { hit = 'stop'; break; }
      if (dir > 0 ? d[k].h >= T : d[k].l <= T) { hit = 'target'; break; }
    }
    const put = (c: Count, k: keyof typeof at) => { c.n++; c[hit]++; if (i - at[k] >= days) { c.apart++; at[k] = i; } };
    put(all, 'all');
    if (now && st[i] === now) put(alike, 'alike');
    const x = Math.abs(dayOf(d[i]) - doy);
    if (Math.min(x, 365 - x) <= 10) put(season, 'season');
  }
  const share = (c: Count) => (c.n ? { n: c.n, apart: c.apart, target: c.target / c.n, stop: c.stop / c.n, time: c.time / c.n } : null);
  return all.n ? { from: barDate(d[0]), all: share(all)!, alike: share(alike), season: share(season), alike_is: now } : null;
}
export const weekdays = (a: string, b: string) => { let n = 0; for (let t = Date.parse(a) + DAY; t <= Date.parse(b); t += DAY) if (new Date(t).getUTCDay() % 6) n++; return n; };

// ---------- options ----------
// Black-Scholes, each strike at its own quoted volatility. After the quote a strike keeps its distance (dv) to the market's published volatility
// index, which the live job can read every hour: the skew is the quoted one, the level moves with the index. American exercise is left out.
export function bs(cp: 'call' | 'put', s: number, k: number, t: number, v: number, r: number, q: number): number {
  const w = cp === 'call' ? 1 : -1;
  if (!(t > 0) || !(v > 0)) return Math.max(0, w * (s - k));
  const d1 = (Math.log(s / k) + (r - q + (v * v) / 2) * t) / (v * Math.sqrt(t)), d2 = d1 - v * Math.sqrt(t);
  return w * (s * Math.exp(-q * t) * normCdf(w * d1) - k * Math.exp(-r * t) * normCdf(w * d2));
}
export type Strike = { cp: 'call' | 'put'; w: 1 | -1; k: number; dv: number };
export const strikes = (legs: Leg[], index: number): Strike[] => legs.map((l) => ({ cp: l.cp, w: l.side === 'buy' ? 1 : -1, k: l.level, dv: l.iv - index }));
export const value = (K: Strike[], s: number, t: number, v: number, r: number, q: number) => K.reduce((x, l) => x + l.w * bs(l.cp, s, l.k, t, Math.max(0.03, v + l.dv), r, q), 0);
export const optionEV = (K: Strike[], spot: number, ends: { p: number; pct: number }[], premium: number) => ends.reduce((x, e) => x + e.p * value(K, (spot * e.pct) / 100, 0, 0, 0, 0), 0) / premium - 1;
