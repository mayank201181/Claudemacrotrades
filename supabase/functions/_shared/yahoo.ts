// Yahoo chart download for dash-mark, kept apart so it can be tested (9 Dec 2026 review).
// Before: a non-200 returned [] with no timeout and no catch, the trade was skipped silently, its old live_marks
// row stayed and the run still said ok. Now every request has a timeout, a failure is retried once on the second
// Yahoo host, and the reason is returned so dash-mark can list the trades whose mark went stale.

export type FetchLike = (url: string, init?: { headers?: Record<string, string>; signal?: AbortSignal }) => Promise<{ ok: boolean; status: number; headers?: { get(name: string): string | null }; json(): Promise<unknown> }>;
export const YAHOO_HOSTS = ['query1.finance.yahoo.com', 'query2.finance.yahoo.com'];
// Shared by one run: after `limit` requests lost to a timeout or a network error, later symbols are not fetched
// at all (150 symbols x 2 hosts x 8 s would outlive the worker); they are reported stale instead.
export type YahooBreaker = { lost: number; limit: number; failures: Record<string, number>; pause: Record<string, number> };
export const newBreaker = (limit = 6): YahooBreaker => ({ lost: 0, limit, failures: {}, pause: {} });

export async function fetchYahooChart(
  symbol: string, interval: string, range: string,
  opts: { fetchFn?: FetchLike; timeoutMs?: number; breaker?: YahooBreaker } = {},
): Promise<{ json: unknown | null; reason: string | null }> {
  const fetchFn = opts.fetchFn ?? (fetch as unknown as FetchLike), timeoutMs = opts.timeoutMs ?? 8000, br = opts.breaker;
  if (br && br.lost >= br.limit) return { json: null, reason: 'not fetched: Yahoo kept timing out earlier in this run' };
  const reasons: string[] = [];
  for (const host of YAHOO_HOSTS) {
    if (br && (br.failures[host] >= br.limit || br.pause[host] > Date.now())) {
      reasons.push(host.split('.')[0] + ' paused after HTTP errors');
      continue;
    }
    const ac = new AbortController();
    const timer = setTimeout(() => ac.abort(), timeoutMs);
    try {
      const r = await fetchFn(`https://${host}/v8/finance/chart/${encodeURIComponent(symbol)}?interval=${interval}&range=${range}`,
        { headers: { 'User-Agent': 'Mozilla/5.0' }, signal: ac.signal });
      // Limit each host separately so a healthy secondary can carry the run.
      if (br && (r.status === 429 || r.status >= 500)) {
        br.failures[host] = (br.failures[host] ?? 0) + 1;
        const after = r.headers?.get('retry-after')?.trim();
        if (after) {
          const until = /^\d+$/.test(after) ? Date.now() + 1000 * Number(after) : Date.parse(after);
          if (Number.isFinite(until)) br.pause[host] = Math.max(until, br.pause[host] ?? 0);
        }
      }
      if (r.ok) return { json: await r.json(), reason: null };
      reasons.push(`${host.split('.')[0]} HTTP ${r.status}`);
    } catch (e) {
      if (br) br.lost++;
      reasons.push(`${host.split('.')[0]} ${ac.signal.aborted ? `timeout ${timeoutMs} ms` : String((e as Error)?.message ?? e).slice(0, 80)}`);
    } finally {
      clearTimeout(timer);
    }
  }
  return { json: null, reason: reasons.join('; ') };
}

// Why an open trade got no fresh mark this run: the download failure of one of its legs, else the plain fact.
export function staleReason(legSymbols: string[], errors: Map<string, string>, fallback = 'no hourly bars'): string {
  const hit = legSymbols.filter((s) => errors.has(s)).map((s) => `${s}: ${errors.get(s)}`);
  return hit.length ? hit.join(' | ') : fallback;
}
