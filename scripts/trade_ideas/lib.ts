// Prices for the Trade ideas round, from the same rules as the live job. Node 22, no packages.
import { execFile } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { atr20, atrOf, bars, type Market, onceADay, overnight, sessions, spreadBars, unpriceable } from '../../supabase/functions/_shared/ideas.ts';
import { type Bar, barDate, completeDaily } from '../../supabase/functions/_shared/marks.ts';
import { fetchYahooChart } from '../../supabase/functions/_shared/yahoo.ts';

// Full daily history: Yahoo thins `range=max` to months, a start date gives days.
async function history(sym: string): Promise<Bar[]> {
  const url = `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(sym)}?interval=1d&period1=946684800&period2=${Math.floor(Date.now() / 1000)}`;
  for (let k = 0; k < 3; k++) {
    try { const r = await fetch(url, { headers: { 'User-Agent': 'Mozilla/5.0' }, signal: AbortSignal.timeout(20000) }); if (r.ok) return bars(await r.json(), sym, true); } catch { /* again */ }
    await new Promise((s) => setTimeout(s, 1000 * (k + 1)));
  }
  return [];
}
// The desk's own daily closes, for the few markets without a long history at Yahoo. They come from the page's function, with the key file of the rounds.
export const URL_ = 'https://diiwqbxyhtgvozhncoef.supabase.co/functions/v1/dash-ideas';
const KEY = process.argv.find((x) => x.startsWith('--key='))?.slice(6) ?? '/mnt/project-files/trade_ideas/ideas_key.txt';
async function deskHistory(m: Market): Promise<Bar[]> {
  try {
    const r = await fetch(URL_, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ key: readFileSync(KEY, 'utf8').trim(), act: 'history', market: m.code }), signal: AbortSignal.timeout(30000) });
    if (!r.ok) throw new Error(`refused ${r.status}`);
    return ((await r.json()).closes as [string, number][]).map(([d, c]) => ({ ts: Date.parse(d), sd: d, o: c, h: c, l: c, c }));
  } catch (e) { console.error(`${m.code}: no desk history (${(e as Error).message})`); return []; }
}
const past = (m: Market) => (m.desk ? deskHistory(m) : history(m.hist ?? m.sym).then((h) => completeDaily(h, Date.now())));
// The cash curve since 2000 in basis points, from the daily yields of the St. Louis Fed. curl, because the site refuses Node's own client.
const yields = new Map<string, Promise<Map<string, number>>>();
const fred = (id: string) => yields.get(id) ?? yields.set(id, new Promise((ok) => execFile('curl', ['-s', '-m', '40', '--retry', '2', `https://fred.stlouisfed.org/graph/fredgraph.csv?id=${id}&cosd=2000-01-01`], { maxBuffer: 1e7 },
  (_e, t) => ok(new Map(String(t).split('\n').slice(1).map((l) => l.split(',')).filter((l) => Number(l[1])).map((l) => [l[0], 100 * Number(l[1])])))))).get(id)!;
async function spreadHistory(m: Market): Promise<Bar[]> {
  const [a, b] = m.curve ? await Promise.all(m.curve.map(fred)) : (await Promise.all(m.legs!.map(past))).map((h) => new Map(h.map((x) => [barDate(x), x.c])));
  return [...a].filter(([d]) => b.has(d)).map(([d, x]) => { const c = m.curve ? b.get(d)! - x : x / b.get(d)!; return { ts: Date.parse(d), sd: d, o: c, h: c, l: c, c }; });
}
export type Loaded = { m: Market; last: Bar | null; atr: number | null; session: string; hist: Bar[]; vol: number | null; no: string };
export async function load(m: Market, old = true): Promise<Loaded> {
  if (m.legs) {
    const [a, b, hist] = await Promise.all([...m.legs.map((l) => fetchYahooChart(l.sym, '60m', '3mo').then((x) => bars(x.json, l.sym, false))), old ? spreadHistory(m) : []]) as [Bar[], Bar[], Bar[]];
    const h = spreadBars(m, a, b), s = sessions(h, [], m.sym, Date.now());
    return { m, last: h.at(-1) ?? null, atr: atr20(s), session: s.at(-1)?.sd ?? '', hist, vol: null, no: unpriceable(m, h, [], Date.now()) };
  }
  const now = Date.now(), fx = /=X$/.test(m.sym);
  const [h, d, H, v, f] = await Promise.all([fetchYahooChart(m.sym, '60m', '3mo'), fx ? null : fetchYahooChart(m.sym, '1d', '6mo'), old ? past(m) : [], m.vol ? fetchYahooChart(m.vol, '60m', '5d') : null, m.fut ? fetchYahooChart(m.fut, '60m', '1mo') : null]);
  const raw = bars(h.json, m.sym, false), hourly = m.once ? onceADay(m, raw) : raw, daily = d ? bars(d.json, m.sym, true) : [], s = sessions(hourly, daily, m.sym, now);
  // Outside New York hours the S&P and Nasdaq level is the estimate from the future, the one an option is entered at.
  const live = f ? overnight(hourly, bars(f.json, m.fut!, false), '2099-01-01') : hourly;
  return { m, last: live.at(-1) ?? null, atr: atrOf(m, s), session: s.at(-1)?.sd ?? '', hist: H as Bar[], vol: v ? bars(v.json, m.vol!, false).at(-1)?.c ?? null : null, no: unpriceable(m, hourly, daily, now) };
}
export async function many(list: Market[], old = true): Promise<Loaded[]> {
  const out: Loaded[] = [];
  for (let i = 0; i < list.length; i += 8) out.push(...await Promise.all(list.slice(i, i + 8).map((m) => load(m, old))));
  return out;
}
export const args = (a: string[]) => Object.fromEntries(a.filter((x) => x.startsWith('--')).map((x) => { const [k, ...v] = x.slice(2).split('='); return [k, v.join('=') || 'yes']; }));
