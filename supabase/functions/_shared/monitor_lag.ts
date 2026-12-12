// TM1's D3 tolerance is a scoring rule consumed by R10, R21 and the sleeve.
// Report missed venue sessions independently, including normal publication delays.
import { venueOpen } from './closures.ts';
import type { AssetDef } from './trend.ts';

const venues: Record<string, string> = {
  NKY: 'XJPX', SX5E: 'XETR', HSI: 'XHKG', HSCEI: 'XHKG', KOSPI: 'XKRX', TWSE: 'XTAI',
  AS51: 'XASX', NIFTY: 'XNSE', CSI300: 'XSHG', EUR10Y_AAA: 'XECB', JGB10Y: 'JPY',
  USDINR: 'INR', USDKRW: 'KRW', USDTWD: 'TWD', USDIDR: 'IDR',
};

export function sessionNotes(
  assets: AssetDef[], states: { asset_id: string; last_date: string | null }[], day: string,
): Record<string, string> {
  const notes: Record<string, string> = {};
  const final = Date.parse(day) - 86400000; // prior close on the Singapore morning run
  for (const a of assets) {
    const id = a.asset_id;
    const last = states.find(r => r.asset_id === id)?.last_date;
    if (!last) continue; // TM1 already flags the unavailable series
    const market = venues[id] ?? (a.asset_class === 'fx' ? 'FX' : a.asset_class === 'rates' ? 'XSIF' : 'XNYS');
    const key = '_lag_' + id;
    let n = 0, due = '';
    for (let t = final; t > Date.parse(last); t -= 86400000) {
      const d = new Date(t).toISOString().slice(0, 10);
      const open = venueOpen(d, market);
      if (open == null) {
        notes[key] = 'calendar coverage unavailable';
        break;
      }
      if (open) { n++; due ||= d; }
    }
    if (n && !notes[key]) {
      const publication = a.source === 'mof' ? ' · MOF normally posts a day later'
        : a.source === 'fred' ? ' · FRED can post later' : '';
      notes[key] = `stale by ${n} day${n === 1 ? '' : 's'} (${market} sessions, expected ${due}, last ${last})${publication}`;
    }
  }
  return notes;
}
