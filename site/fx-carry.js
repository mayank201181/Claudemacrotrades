// Client-only supplement to TM1. Never changes a stored quote, mark, forecast or P&L.
(() => {
  'use strict';
  const finite = Number.isFinite;
  const positive = x => finite(x) && x > 0;

  // Φ(-z) exp(z²/2), z >= 0. Same Hart/West coefficients as _shared/normal.ts,
  // keeping the exponential separate for the reflected first-passage term.
  function scaledTail(z) {
    if (z >= 7.07106781186547) {
      let b = z + 0.65;
      for (let i = 4; i >= 1; --i) b = z + i / b;
      return 1 / b / Math.sqrt(2 * Math.PI);
    }
    const poly = c => c.reduce((p, x) => p * z + x);
    return poly([0.0352624965998911, 0.700383064443688, 6.37396220353165, 33.912866078383,
      112.079291497871, 221.213596169931, 220.206867912376]) /
      poly([0.0883883476483184, 1.75566716318264, 16.064177579207, 86.7807322029461,
        296.564248779674, 637.333633378831, 793.826512519948, 440.413735824752]);
  }
  function cdf(x) {
    const small = Math.exp(-x * x / 2) * scaledTail(Math.abs(x));
    return x > 0 ? 1 - small : small;
  }

  // Log-distance k × rv60 × √T, diffusive vol rv60 × vol_mult, T = 21/252.
  // Shift TM1's zero LOG drift only by the forward slope (terms less base).
  // No Ito term, skew refit or discounting. The input and output are probabilities.
  function touch(b, driftBp) {
    if (!b || !finite(driftBp) || b.h !== 21 || ![1, 2].includes(b.k) ||
        !['up', 'down'].includes(b.side) || !positive(b.vol_mult) || !positive(b.rv60)) return null;
    const a = b.k / b.vol_mult;
    const z = (b.side === 'up' ? 1 : -1) * driftBp * Math.sqrt(b.h / 252) / (100 * b.rv60 * b.vol_mult);
    if (!finite(a) || !finite(z)) return null;
    // exp(2az) Φ(-z-a) is bounded even when exp(2az) would overflow.
    const reflected = z + a < 0 ? Math.exp(2 * a * z) * cdf(-z - a) :
      Math.exp(-0.5 * (z - a) ** 2) * scaledTail(z + a);
    return Math.min(1, Math.max(0, cdf(z - a) + reflected));
  }

  function compare(b, q) {
    if (!q || q.reason || q.pair !== b?.pair || q.as_of !== b.last_date ||
        !positive(b.spot) || !positive(b.barrier) || !finite(b.p_adj) || !finite(b.fair_per100)) return null;
    const p0 = touch(b, 0);
    const distance = (b.side === 'up' ? 1 : -1) * Math.log(b.barrier / b.spot);
    if (p0 == null || Math.abs(p0 - b.p_adj) > 1e-9 || Math.abs(100 * p0 - b.fair_per100) > 1e-7 ||
        Math.abs(distance - b.k * b.rv60 / 100 * Math.sqrt(b.h / 252)) > 1e-9) return null;
    const p = touch(b, q.drift_bp), prior = touch(b, q.prior_drift_bp);
    if (p == null || prior == null) return null;
    // Fixed today's barrier and vol. Isolate the one-week change in the rate input.
    return {p_zero: b.p_adj, p_carry: q.drift_bp === 0 ? b.p_adj : p, change_1w_pp: 100 * (p - prior)};
  }

  // Direction is on the *quoted proxy* in the Trades ledger. Do not invert it again.
  // 1R is the original linear entry-to-stop distance. Keep convexity premium R separate.
  function forTrade(t, q) {
    if (!t || !q || q.reason || !finite(q.drift_bp) || !finite(q.prior_drift_bp) ||
        t.asset_class !== 'fx' || t.tclass === 'convexity' || ![1, -1].includes(t.direction) ||
        !positive(t.entry) || !positive(t.stop) || (t.entry - t.stop) * t.direction <= 0) return null;
    const proxy = String(t.proxy || '').trim().toUpperCase();
    const pair = /^[A-Z]{3}=X$/.test(proxy) ? 'USD' + proxy.slice(0, 3) : proxy.replace(/=X$/, '');
    if (!/^[A-Z]{6}$/.test(pair) || pair !== q.pair) return null;
    const scale = -t.direction * 7 / 365 / 10000 * t.entry / Math.abs(t.entry - t.stop);
    const value = scale * q.drift_bp, delta = scale * (q.drift_bp - q.prior_drift_bp);
    if (!finite(value) || !finite(delta)) return null;
    return {pair, as_of: q.as_of, rate_dates: q.rate_dates, comparison_date: q.comparison_date,
      carry_r_week: value || 0, carry_r_week_change_1w: delta || 0};
  }

  window.MacroDeskFXCarry = {touch, compare, forTrade};
})();
