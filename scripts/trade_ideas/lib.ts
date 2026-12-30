// Prices for the Trade ideas round, from the same rules as the live job. Node 22, no packages.
import { atr20, bars, type Market, sessions } from '../../supabase/functions/_shared/ideas.ts';
import { type Bar, completeDaily } from '../../supabase/functions/_shared/marks.ts';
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
export type Loaded = { m: Market; last: Bar | null; atr: number | null; session: string; hist: Bar[]; vol: number | null };
export async function load(m: Market, past = true): Promise<Loaded> {
  const now = Date.now(), fx = /=X$/.test(m.sym);
  const [h, d, H, v] = await Promise.all([fetchYahooChart(m.sym, '60m', '3mo'), fx ? null : fetchYahooChart(m.sym, '1d', '6mo'), past ? history(m.hist ?? m.sym) : [], m.vol ? fetchYahooChart(m.vol, '60m', '5d') : null]);
  const hourly = bars(h.json, m.sym, false), s = sessions(hourly, d ? bars(d.json, m.sym, true) : [], m.sym, now);
  return { m, last: hourly.at(-1) ?? null, atr: atr20(s), session: s.at(-1)?.sd ?? '', hist: completeDaily(H as Bar[], now), vol: v ? bars(v.json, m.vol!, false).at(-1)?.c ?? null : null };
}
export async function many(list: Market[], past = true): Promise<Loaded[]> {
  const out: Loaded[] = [];
  for (let i = 0; i < list.length; i += 8) out.push(...await Promise.all(list.slice(i, i + 8).map((m) => load(m, past))));
  return out;
}
export const args = (a: string[]) => Object.fromEntries(a.filter((x) => x.startsWith('--')).map((x) => { const [k, ...v] = x.slice(2).split('='); return [k, v.join('=') || 'yes']; }));
