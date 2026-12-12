// The macro sleeve uses ETFs for commodities and an ETF for CSI300. Follow the
// instrument being marked, even when a related future has different hours.
import { localDate, tzOffset, HOUR } from './marks.ts';

const local: Record<string, [string, string]> = {
  '^STOXX50E': ['XETR', 'Europe/Berlin'], '^N225': ['XJPX', 'Asia/Tokyo'],
  '^HSI': ['XHKG', 'Asia/Hong_Kong'], '^HSCE': ['XHKG', 'Asia/Hong_Kong'],
  '^KS11': ['XKRX', 'Asia/Seoul'], '^TWII': ['XTAI', 'Asia/Taipei'],
  '^AXJO': ['XASX', 'Australia/Sydney'], '^NSEI': ['XNSE', 'Asia/Kolkata'],
  '510300.SS': ['XSHG', 'Asia/Shanghai'], '000300.SS': ['XSHG', 'Asia/Shanghai'],
};
export function proxyVenue(symbol: string): [string, string] {
  const ny = 'America/New_York';
  if (symbol.endsWith('=X')) {
    const ccy = symbol.slice(0, -2);
    return [['KRW','INR','TWD','IDR'].includes(ccy) ? ccy : 'FX', ny];
  }
  if (['^FVX','^TNX','^TYX'].includes(symbol)) return ['XSIF', ny];
  return local[symbol] ?? ['XNYS', ny];
}

// Session of an hourly bar's start. At 17:00 NY the new FX session begins.
export function proxyDay(symbol: string, ts: number): string {
  const [, tz] = proxyVenue(symbol);
  return symbol.endsWith('=X')
    ? new Date(ts + tzOffset(ts, tz) + 7 * HOUR).toISOString().slice(0, 10)
    : localDate(ts, tz);
}
