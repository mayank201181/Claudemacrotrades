// Timeliness rule (owner, 6 Dec 2026): every daily series should be as of the previous weekday's close. Anything older
// is labelled on screen with how many weekdays it is behind, whatever the source's own "stale" flag says.
(() => {
  const closeNames = {
    'ny17-dukascopy': ['17:00 NY', 'Dukascopy hourly bid bars on the Technicals New York session'],
    'ny17-yahoo': ['17:00 NY · Yahoo', 'Yahoo hourly fallback on the Technicals New York session'],
    'ny17-technicals': ['17:00 NY', 'Verified Technicals New York session bar'],
    'ny17-cross': ['17:00 NY · cross', 'Cross calculated from legs on the same New York session'],
    'h10-noon': ['H.10 noon', 'Federal Reserve noon fixing used because no admissible 17:00 New York close was available'],
    'bridge-yahoo': ['bridge-yahoo', 'Yahoo Finance indicative opening spot quote at New York noon, pending H.10'],
    'bridge-dukascopy': ['bridge-dukascopy', 'Dukascopy bid/ask opening midpoint at New York noon, pending H.10'],
  };
  function datedSource(day, asset) {
    if (!asset) return null;
    if (asset.fx_history === 'ny17-v1') {
      const coverage = asset.fx_coverage;
      if (!coverage || day < coverage.first_date || day > coverage.last_date) return null;
      if (day === coverage.last_date) return coverage.latest_source;
      const wd = new Date(day + 'T00:00:00Z').getUTCDay();
      if (wd > 0 && wd < 6 && coverage.h10_ranges?.some(([first,last]) => first <= day && day <= last))
        return 'h10-noon';
      return null;
    }
    // Old releases use provisional noon labels, and remain readable during a rollout.
    if (asset.bridge_sources?.['bridge-yahoo']?.includes(day)) return 'bridge-yahoo';
    if (asset.bridge_sources?.['bridge-dukascopy']?.includes(day) || asset.bridge_dates?.includes(day))
      return 'bridge-dukascopy';
    return null;
  }
  window.MacroDeskFxCloseLabel = (day, ...assets) => {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(day || '')) return '';
    const used = assets.map(a => datedSource(day, a)).filter(s => Object.hasOwn(closeNames, s));
    const source = ['h10-noon', 'bridge-yahoo', 'bridge-dukascopy', 'ny17-yahoo', 'ny17-cross'].find(s => used.includes(s)) || used[0];
    if (!source) return '';
    const [label, title] = closeNames[source];
    return ' · <span class="md-fixing-note" data-source="' + source + '" title="' + title + '">' + label + '</span>';
  };
  window.MacroDeskBridgeLabel = window.MacroDeskFxCloseLabel;
  window.MacroDeskFxCoverage = asset => {
    const c = asset?.fx_coverage;
    if (asset?.fx_history !== 'ny17-v1' || !c?.rows || !Number.isFinite(c.ny17_pct)) return '';
    return c.ny17_pct.toLocaleString('en-GB', {maximumFractionDigits:2}) + '% at 17:00 NY · ' +
      c.h10_rows.toLocaleString('en-GB') + ' H.10 noon fills / ' + c.rows.toLocaleString('en-GB') + ' observations';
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
