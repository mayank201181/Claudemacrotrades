// Timeliness rule (owner, 6 Dec 2026): every daily series should be as of the previous weekday's close. Anything older
// is labelled on screen with how many weekdays it is behind, whatever the source's own "stale" flag says.
(() => {
  window.MacroDeskBridgeLabel = (date, ...assets) => {
    if (!date) return '';
    const onDate = days => Array.isArray(days) && days.includes(date);
    const yahoo = assets.some(a => onDate(a?.bridge_sources?.['bridge-yahoo']));
    const duka = assets.some(a => onDate(a?.bridge_sources?.['bridge-dukascopy']) || onDate(a?.bridge_dates));
    if (!yahoo && !duka) return '';
    const source = yahoo ? 'bridge-yahoo' : 'bridge-dukascopy';
    const description = yahoo ? 'Yahoo Finance indicative opening spot quote' : 'Dukascopy bid/ask opening midpoint';
    return ' · <span class="md-fixing-note" data-source="' + source + '" title="One or more FX legs use a ' + description +
      ' at New York noon, pending the Federal Reserve H.10 release">' + source + '</span>';
  };
  window.MacroDeskLag = date => {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date || '')) return null;
    const day = 86400000, last = Date.parse(date + 'T00:00:00Z');
    const now = new Date(), today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
    let n = 0;
    for (let t = last + day; t < today; t += day) { const w = new Date(t).getUTCDay(); if (w && w < 6) n++; }
    return n;
  };
  window.MacroDeskLagLabel = date => {
    const n = window.MacroDeskLag(date);
    return n ? `<b class="ti-lag" title="Last observation ${date}; expected the previous weekday's close">stale by ${n} trading day${n === 1 ? '' : 's'}</b>` : '';
  };
})();
