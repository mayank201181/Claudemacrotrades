/* Loaded only for a selected FX-forward series. Keep the stored pips intact.
   One series has exactly one provenance, including when spot is unavailable. */
(() => {
  'use strict';
  const days = {'1W':7,'2W':14,'1M':30,'3M':91,'6M':182,'1Y':365};
  function enrich({meta,data}) {
    const id = /^FWD_([A-Z]{6})_(1W|2W|1M|3M|6M|1Y)_([TBO])$/.exec(meta.id);
    if (!id || data.id !== meta.id || meta.unit !== 'pips' || meta.bar_type !== 'close' ||
        meta.asset_class !== 'FX' || meta.sub_class !== 'TRADED') {
      throw Error('Invalid forward series identity');
    }
    const scale = id[1].endsWith('JPY') ? 100 : 10000;
    const term = days[id[2]], length = data.d.length;
    if (!Array.isArray(data.spot) || data.spot.length !== length || data.c.length !== length ||
        ['o','h','l'].some(k => data[k].length !== length || data[k].some(v => v !== null))) {
      throw Error('Invalid forward data shape');
    }
    const forward = [], differential = [];
    for (let i = 0; i < length; ++i) {
      const spot = data.spot[i], points = data.c[i];
      if (!Number.isFinite(points)) throw Error('Invalid forward points');
      if (spot == null) {
        forward.push(null);
        differential.push(null);
        continue;
      }
      const outright = spot + points / scale;
      if (!Number.isFinite(spot) || spot <= 0 || !Number.isFinite(outright) || outright <= 0) {
        throw Error('Invalid forward spot or outright');
      }
      forward.push(outright);
      // Algebraically (F/S − 1) × 365 / days × 100, avoiding loss near par.
      differential.push(points / scale / spot * 365 / term * 100);
    }
    const origin = {
      T:'Traded · DTCC prints', B:'Traded · BoE published forwards · discontinued',
      O:'Traded · CFETS published forwards'
    }[id[3]];
    const method = origin +
      ' · Outright = spot + pips / ' + scale + '. Implied ' + id[1].slice(3) + ' minus ' + id[1].slice(0,3) +
      ' yield differential = (outright / spot − 1) × 365 / ' + term + ' in % p.a. Fixed tenor day count.';
    Object.assign(data,{forward,differential,method,origin});
    return data;
  }
  window.MacroDeskForwards = {enrich};
})();
