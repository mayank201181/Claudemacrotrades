// Latest session closed by every leg, allowing the same one hour as completeDaily.
import { HOUR, localDate, sessionClose } from './marks.ts';
import { proxyVenue } from './proxy_session.ts';
import { venueOpen } from './closures.ts';

export function dueDate(symbols: string[], now: number): string | null {
  const legs = symbols.map(s => ({ symbol: s, venue: proxyVenue(s) }));
  const first = legs.map(l => localDate(now, l.venue[1])).sort()[0];
  for (let n = 0; n < 30; n++) {
    const d = new Date(Date.parse(first) - n * 86400000).toISOString().slice(0, 10);
    if (legs.every(({ symbol, venue: [market, tz] }) =>
      venueOpen(d, market) && sessionClose(d, tz, symbol) + HOUR <= now)) return d;
  }
  return null;
}
