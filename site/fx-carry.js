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
    if (!b || !q || q.reason || (q.valid_until != null && !(q.valid_until > Date.now())) ||
        q.pair !== b.pair || q.as_of !== b.last_date ||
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
  // R17 matches _shared/marks.ts oneR. A gapped fill changes carry on
  // the filled notional but must not resize the original unit of risk.
  function forTrade(t, q) {
    if (!t || !q || q.reason || !validDay(q.as_of) || !validDay(q.comparison_date) ||
        Date.parse(q.as_of) - Date.parse(q.comparison_date) !== 7 * DAY ||
        !Array.isArray(q.rate_dates) || q.rate_dates.length !== 2 ||
        q.rate_dates.some(d => !validDay(d) || d > q.as_of) ||
        (q.valid_until != null && !(q.valid_until > Date.now())) ||
        !finite(q.drift_bp) || !finite(q.prior_drift_bp) ||
        t.asset_class !== 'fx' || t.tclass === 'convexity' || ![1, -1].includes(t.direction) ||
        !positive(t.entry) || !positive(t.stop) || (t.entry - t.stop) * t.direction <= 0) return null;
    const proxy = String(t.proxy || '').trim().toUpperCase();
    const pair = /^[A-Z]{3}=X$/.test(proxy) ? 'USD' + proxy.slice(0, 3) : proxy.replace(/=X$/, '');
    if (!/^[A-Z]{6}$/.test(pair) || pair !== q.pair) return null;
    const plan = String(t.meta?.risk ?? '').replace(/[−–]/g, '-').replace(/,/g, '').match(/[+-]?(?:\d+(?:\.\d*)?|\.\d+)/);
    const risk = plan && positive(+plan[0]) ? +plan[0] : Math.abs(t.entry - t.stop);
    const scale = -t.direction * 7 / 365 / 10000 * t.entry / risk;
    const value = scale * q.drift_bp, delta = scale * (q.drift_bp - q.prior_drift_bp);
    if (!finite(value) || !finite(delta)) return null;
    return {pair, as_of: q.as_of, rate_dates: q.rate_dates, comparison_date: q.comparison_date,
      source_utc: q.source_utc, valid_until: q.valid_until,
      carry_r_week: value || 0, carry_r_week_change_1w: delta || 0};
  }

  // The same published policy rows and, only around a change, the same public
  // charts as Countries. No cross-origin credentials or request containing a card.
  const ROOT = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/countries-data/';
  const area = {USD:'United States', JPY:'Japan', EUR:'Euro area', GBP:'United Kingdom',
    CAD:'Canada', CHF:'Switzerland', AUD:'Australia', NZD:'New Zealand', KRW:'South Korea',
    TWD:'Taiwan', INR:'India', IDR:'Indonesia', MXN:'Mexico', ZAR:'South Africa', BRL:'Brazil'};
  const DAY = 86400000;
  const isoDay = t => new Date(t).toISOString().slice(0, 10);
  const validDay = s => typeof s === 'string' && /^\d{4}-\d\d-\d\d$/.test(s) &&
    finite(Date.parse(s)) && isoDay(Date.parse(s)) === s;
  const one = rows => rows.length === 1 ? rows[0] : null;
  const clean = r => r?.st === 'ok' && !r.pending && !r.policy_check && !r.lag && !r.e;
  const percent = s => /^% p\.a\.(,|$)/.test(s || '');
  const clock = doc => {
    const ms = Date.parse(doc?.fetch_utc);
    if (!finite(ms) || !validDay(doc.fetch_utc?.slice?.(0,10)) || !/(Z|[+-]\d\d:\d\d)$/.test(doc.fetch_utc) ||
        isoDay(ms + 8 * 3600000) !== doc.as_of || !Array.isArray(doc.rows)) return 'policy feed invalid';
    if (ms > Date.now()) return 'future policy feed';
    if (Date.now() - ms > 36 * 3600000) return 'stale policy feed';
    return null;
  };

  async function read(name) {
    const abort = new AbortController(), timer = setTimeout(() => abort.abort(), 8000);
    try {
      const res = await fetch(ROOT + name, {credentials:'omit', cache:'no-cache', signal:abort.signal});
      if (!res.ok) throw Error('missing policy feed');
      return await res.json();
    } finally { clearTimeout(timer); }
  }

  async function leg(ccy, day, prior, docs, chart) {
    const c = area[ccy];
    const fail = why => ({reason:ccy + ' ' + why});
    if (!c) return fail('no short rate');
    const row = i => one(docs.rows.filter(r => r?.c === c && r.i === i));
    const r = row('policy_rate'), chg = row('last_rate_change');
    if (!r) return fail('policy missing');
    if (r.pending || r.policy_check) return fail('decision pending');
    if (!clean(r) || !finite(r.v) || !percent(r.u) || !validDay(r.d) || r.d > docs.as_of)
      return fail('policy unverified');
    const event = /^on (change|MPC decision)$/i.test(r.f);
    if (!event && !/^daily observations/.test(r.f)) return fail('frequency unknown');
    const age = (Date.parse(day) - Date.parse(r.d)) / DAY;
    // A change-only row remains effective between decisions in a fresh snapshot.
    if (age > (event ? 120 : 7)) return fail('stale ' + r.d);
    const out = (now, before, stamp) => ({now, before, stamp});
    if (event && r.d <= prior) return out(r.v, r.v, r.d);
    if (event && r.d <= day && validDay(r.prev?.date) && r.prev.date <= prior && finite(r.prev.change))
      return out(r.v, r.v - r.prev.change, r.d);
    // Only use the shortcut when the source confirms no change across the
    // entire comparison interval. Never attribute a later decision to an earlier cut.
    if (!event && clean(chg) && validDay(chg.d) && chg.v === chg.d && chg.d <= prior && chg.d <= r.d)
      return out(r.v, r.v, r.d > day ? day : r.d);

    // Missing or recent change marker. Require matching chart endpoints, units,
    // strictly increasing dates and exact effective daily observations.
    const h = await chart(c);
    const p = h?.p, end = p?.at?.(-1);
    if (!Array.isArray(p) || !percent(h.u) || end?.[0] !== r.d || end[1] !== r.v ||
        !p.every((v, i) => Array.isArray(v) && validDay(v[0]) && finite(v[1]) && (!i || p[i-1][0] < v[0])))
      return fail('history unverified');
    // A publisher splice may have just the effective observation and a
    // current confirmation. Require both and a flat intervening chart.
    const flat = !event && validDay(r.sj) && r.sj <= prior && r.d >= day &&
      p.some(v => v[0] === r.sj) && p.every(v => v[0] < r.sj || v[1] === r.v);
    if (flat) return out(r.v, r.v, r.sj);
    const at = d => p.findLast(v => event ? v[0] <= d : v[0] === d);
    const current = at(r.d > day ? day : r.d), before = at(prior);
    if (!current || !before) return fail('no 1w pair');
    return out(current[1], before[1], current[0]);
  }

  // Same global FX sessions as scripts/freshness.py. The reusable Trades
  // field can be read without the board or its additional local lag checks.
  const nyHour = new Intl.DateTimeFormat('en-US', {timeZone:'America/New_York', hour:'2-digit', hourCycle:'h23'});
  const session = ms => ![0,6].includes(new Date(ms).getUTCDay()) && !['01-01','12-25'].includes(isoDay(ms).slice(5));
  function cut(ms) {
    const hour = 3600000, anchor = ms + 22 * hour;
    return anchor + (17 - Number(nyHour.format(anchor))) * hour;
  }
  function nextCut(ms) {
    do ms += DAY; while (!session(ms));
    return cut(ms);
  }

  // The public calendar expresses timed decisions in Singapore. A decision
  // crossing while this view is open invalidates a pre-release snapshot.
  function expiry(docs, ccys, next) {
    const built = Date.parse(docs.fetch_utc);
    let expires = Math.min(built + 36 * 3600000, next);
    for (const e of Array.isArray(docs.cal) ? docs.cal : []) {
      if (e?.k !== 'cb' || !ccys.some(code => area[code] === e.c) || !validDay(e.d)) continue;
      const exact = /^([01]\d|2[0-3]):[0-5]\d$/.test(e.t);
      const release = Date.parse(e.d + 'T' + (exact ? e.t : '00:00') + ':00+08:00');
      if (built < release) expires = Math.min(expires, release);
    }
    return expires;
  }

  async function open() {
    const docs = await read('countries.json').catch(() => null);
    const charts = new Map(), legs = new Map();
    const chart = c => {
      const slug = c.toLowerCase().replace(/[^a-z]+/g, '_');
      if (!charts.has(c)) charts.set(c, read('hist/' + slug + '.json').then(s => s.policy_rate).catch(() => null));
      return charts.get(c);
    };
    // A latest-run overlay from current public data, never an archived vintage.
    return async function quote(pair, day) {
      if (!docs) return {reason:'policy unavailable'};
      const problem = clock(docs);
      if (problem) return {reason:problem};
      if (typeof pair !== 'string' || !/^[A-Z]{6}$/.test(pair) || !validDay(day) || day > docs.as_of)
        return {reason:'invalid quote or spot date'};
      const ms = Date.parse(day);
      if (!session(ms) || Date.now() < cut(ms)) return {reason:'spot not final'};
      const next = nextCut(ms);
      if (Date.now() >= next) return {reason:'stale spot date'};
      const prior = isoDay(ms - 7 * DAY);
      const ccys = [pair.slice(0, 3), pair.slice(3)];
      if (ccys[0] === ccys[1]) return {reason:'invalid pair'};
      const until = expiry(docs, ccys, next);
      if (Date.now() >= until) return {reason:'refresh after policy decision'};
      const [base, terms] = await Promise.all(ccys.map(ccy => {
        const key = ccy + day;
        if (!legs.has(key)) legs.set(key, leg(ccy, day, prior, docs, chart));
        return legs.get(key);
      }));
      if (base.reason || terms.reason) return {reason:[base.reason, terms.reason].filter(Boolean).join(' · ')};
      if (Date.now() >= until) return {reason:'refresh policy'};
      return {pair, as_of:day, comparison_date:prior, source_utc:docs.fetch_utc, valid_until:until,
        rate_dates:[base.stamp, terms.stamp], drift_bp:100 * (terms.now - base.now),
        prior_drift_bp:100 * (terms.before - base.before)};
    };
  }

  window.MacroDeskFXCarry = {touch, compare, forTrade, open};
})();
