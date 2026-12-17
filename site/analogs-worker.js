/* Joint path search on the intersection of the selected session calendars.
 * No network, user settings or gate state. The chart owns directions and
 * durations. Flipping a leg on BOTH sides leaves all four distances unchanged.
 */
(() => {
  'use strict';
  const DAY = 86400000, BREAK = 14 * DAY;
  const RISK = 60, SPACE = 60, FORWARD = 250;

  function common(legs) {
    if (![2, 3].includes(legs?.length) || new Set(legs.map(l => l.symbol)).size !== legs.length)
      throw Error('Select two or three different markets.');
    for (const {dates, values, unit} of legs) {
      if (!['bp', '%'].includes(unit) || dates.length !== values.length || dates.length > 200000)
        throw Error('Invalid daily history.');
      for (let i = 0; i < dates.length; i++) {
        if (!Number.isSafeInteger(dates[i]) || dates[i] % DAY ||
            (i && dates[i] <= dates[i-1]) || !Number.isFinite(values[i]))
          throw Error('Invalid observation or session date.');
      }
    }

    // Never carry a prior observation into a holiday. Recompute all changes
    // on the common clock, including the observations used for covariance.
    const size = Math.min(...legs.map(l => l.dates.length));
    const dates = new Float64Array(size);
    const levels = legs.map(() => new Float64Array(size));
    const cursors = legs.map(() => 0);
    let n = 0;
    nextDate: for (let i = 0; i < legs[0].dates.length; i++) {
      const date = legs[0].dates[i];
      cursors[0] = i;
      for (let k = 1; k < legs.length; k++) {
        const times = legs[k].dates;
        while (cursors[k] < times.length && times[cursors[k]] < date) cursors[k]++;
        if (cursors[k] === times.length) break nextDate;
        if (times[cursors[k]] !== date) continue nextDate;
      }
      dates[n] = date;
      for (let k = 0; k < legs.length; k++) levels[k][n] = legs[k].values[cursors[k]];
      n++;
    }
    return {dates: dates.subarray(0, n), series: levels.map((q, k) => {
      const bp = legs[k].unit === 'bp', changes = new Float64Array(n);
      for (let j = 1; j < n; j++) {
        const dx = q[j] - q[j-1];
        changes[j] = bp ? dx : 100 * dx / Math.abs(q[j-1]);
      }
      return {q, bp, changes};
    })};
  }

  // Two passes over each 60-return window keep small changes on quiet legs
  // stable. The caller has checked that the window lies in a single segment.
  function sample(series, j, pairs) {
    const sigma = [], means = [], scale = [], correlations = [];
    for (const {q, bp, changes} of series) {
      let sum = 0, ss = 0;
      for (let i = j-RISK+1; i <= j; i++) sum += changes[i];
      const mean = sum / RISK;
      for (let i = j-RISK+1; i <= j; i++) {
        const d = changes[i] - mean;
        ss += d*d;
      }
      const sd = Math.sqrt(ss / (RISK-1));
      if (!(sd > 1e-12) || !Number.isFinite(sd) || (!bp && q[j] === 0)) return null;
      means.push(mean);
      sigma.push(sd);
      scale.push((bp ? 1 : 100 / Math.abs(q[j])) / sd);
    }
    if (pairs) {
      for (let a = 0; a < series.length; a++) {
        for (let b = a+1; b < series.length; b++) {
          let cross = 0;
          for (let i = j-RISK+1; i <= j; i++)
            cross += (series[a].changes[i] - means[a]) * (series[b].changes[i] - means[b]);
          const r = cross / ((RISK-1) * sigma[a] * sigma[b]);
          correlations.push(Math.max(-1, Math.min(1, r)));
        }
      }
    }
    return {sigma, scale, correlations};
  }

  function turn(first, t, start) {
    // Same 21-close test as Tape.turn in analogs/paths.py. Use the scale at
    // the candidate extreme, not the scale at its later confirmation date.
    for (let j = t-10; j >= Math.max(start+RISK, t-504); j--) {
      const stats = sample([first], j, false);
      if (!stats) continue;
      let leftMin = 0, leftMax = 0, rightMin = 0, rightMax = 0;
      for (let i = 1; i <= 10; i++) {
        const left = (first.q[j-i] - first.q[j]) * stats.scale[0];
        const right = (first.q[j+i] - first.q[j]) * stats.scale[0];
        leftMin = Math.min(leftMin, left);
        leftMax = Math.max(leftMax, left);
        rightMin = Math.min(rightMin, right);
        rightMax = Math.max(rightMax, right);
      }
      if (leftMin === 0 && rightMin === 0 && Math.min(leftMax, rightMax) >= 3)
        return {width: t-j, kind: 'low'};
      if (leftMax === 0 && rightMax === 0 && Math.max(leftMin, rightMin) <= -3)
        return {width: t-j, kind: 'high'};
    }
    throw Error('No confirmed turn on the first leg within 504 common sessions. Choose a fixed lookback.');
  }

  // Reuse scratch arrays across endpoints. Time runs backwards from zero
  // during matching, as in the weekly Basket. Charts retain the original clock.
  function fill(path, series, j, stats) {
    for (let k = 0; k < series.length; k++) {
      const row = path[k], q = series[k].q, factor = stats.scale[k];
      for (let i = 1; i < row.length; i++) row[i] = (q[j-i] - q[j]) * factor;
    }
  }

  function shape(x, y) {
    const m = x[0].length;
    let total = 0;
    for (let k = 0; k < x.length; k++) {
      let sx = 0, sy = 0, xx = 0, yy = 0, xy = 0;
      for (let i = 1; i < m; i++) {
        const a = x[k][i], b = y[k][i];
        sx += a; sy += b;
        xx += a*a; yy += b*b; xy += a*b;
      }
      const vx = xx - sx*sx/m, vy = yy - sy*sy/m;
      if (vx <= 1e-14 || vy <= 1e-14) return Infinity;
      const rho = (xy - sx*sy/m) / Math.sqrt(vx*vy);
      total += Math.max(-1, Math.min(1, rho));
    }
    return 1 - total / x.length;
  }

  function rms(x, y) {
    let ss = 0;
    for (let i = 1; i < x[0].length; i++) {
      for (let k = 0; k < x.length; k++) {
        const d = x[k][i] - y[k][i];
        ss += d*d;
      }
    }
    return Math.sqrt(ss / (x.length * x[0].length));
  }

  function warp(width, x, y) {
    // One clock for all legs. A zero third row keeps the inner loop identical
    // for pairs and trios. The normalisation always counts real legs only.
    const band = Math.max(1, Math.min(5, Math.floor(width / 10)));
    const m = width+1, zero = new Float64Array(m);
    const [a, b, c = zero] = x, [p, q, r = zero] = y;
    let prev = new Float64Array(m+2), cur = new Float64Array(m+2);
    return () => {
      prev.fill(Infinity);
      prev[0] = 0;
      for (let i = 0; i < m; i++) {
        const lo = Math.max(0, i-band), hi = Math.min(width, i+band);
        cur[lo] = cur[hi+2] = Infinity;
        for (let j = lo; j <= hi; j++) {
          const da = a[i]-p[j], db = b[i]-q[j], dc = c[i]-r[j];
          const cost = da*da + db*db + dc*dc;
          cur[j+1] = Math.min(prev[j], prev[j+1], cur[j]) + cost;
        }
        const tmp = prev; prev = cur; cur = tmp;
      }
      return Math.sqrt(prev[m] / (m * x.length));
    };
  }

  function best(costs) {
    const chosen = [];
    while (chosen.length < 5) {
      let bestCost = Infinity, bestIndex = -1;
      for (let j = 0; j < costs.length; j++) {
        if (costs[j] < bestCost && chosen.every(idx => Math.abs(idx-j) >= SPACE)) {
          bestCost = costs[j];
          bestIndex = j;
        }
      }
      if (bestIndex < 0) break;
      chosen.push(bestIndex);
    }
    return chosen;
  }

  function match({legs, win, method, minimum = 60, penalty = 0.5}, progress, inspect, tape) {
    if (!['vol', 'shape', 'dtw', 'comove'].includes(method) ||
        !Number.isFinite(penalty) || penalty<0 ||
        ![60, 120, 250].includes(minimum) || !(win === 'turn' || [20, 60, 120, 250].includes(+win)))
      throw Error('Invalid comparison settings.');
    progress?.(0);
    const {dates, series} = tape || common(legs);
    const t = dates.length-1;
    if (t < 0) throw Error('No common session dates for these markets.');
    let start = t;
    while (start > 0 && dates[start]-dates[start-1] <= BREAK) start--;
    const {width, kind} = win === 'turn' ? turn(series[0], t, start) : {width: +win, kind: null};
    const look = Math.max(width, RISK), boundary = t-look;
    if (boundary < start || t < 2*look + minimum + 1)
      throw Error('Too few common closes for this window. Try a shorter lookback or continuation.');
    const reference = sample(series, t, true);
    if (!reference) throw Error('A leg has zero or undefined volatility at the last common close.');
    const x = series.map(() => new Float64Array(width+1));
    const y = series.map(() => new Float64Array(width+1));
    fill(y, series, t, reference);
    const align = method === 'dtw' ? warp(width, x, y) : null;
    const pairs = method === 'comove';
    const costs = new Float64Array(t+1).fill(Infinity);
    const tails = new Uint16Array(t+1);
    let n = 0, last = 0;

    // Check dates alone for continuation availability. The last allowed
    // close precedes BOTH the reference price path and its volatility window.
    start = 0;
    for (let end = 1; end <= boundary; end++) {
      if (end < boundary && dates[end]-dates[end-1] <= BREAK) continue;
      for (let j = start+look; j+minimum < end; j++) {
        const pct = Math.floor(99 * j / boundary);
        if (pct > last) {
          last = pct;
          progress?.(pct);
        }
        const stats = sample(series, j, pairs);
        if (!stats) continue;
        fill(x, series, j, stats);
        let distance = align ? align() : method === 'shape' ? shape(x, y) : rms(x, y);
        if (pairs) {
          let ss = 0;
          for (let k = 0; k < stats.correlations.length; k++) {
            const d = reference.correlations[k] - stats.correlations[k];
            ss += d*d;
          }
          distance += penalty * Math.sqrt(ss / stats.correlations.length);
        }
        if (!Number.isFinite(distance)) continue;
        costs[j] = distance;
        tails[j] = Math.min(FORWARD, end-1-j);
        inspect?.(dates[j], distance);
        n++;
      }
      start = end;
    }
    if (!n) throw Error('No eligible joint paths. Try a shorter lookback or allow partial histories.');

    // Only selected endpoints need native moves or a continuation.
    const lines = [t, ...best(costs)].map(j => {
      const {sigma, correlations} = sample(series, j, true);
      const labels = dates.slice(j-width, j+tails[j]+1);
      const moves = series.map(({q, bp}) => {
        const values = new Float64Array(labels.length);
        for (let i = 0; i < values.length; i++) {
          const dx = q[j-width+i] - q[j];
          values[i] = bp ? dx : 100 * dx / Math.abs(q[j]);
        }
        return values;
      });
      const riskDates = dates.slice(j-RISK,j+1);
      return {distance: j === t ? null : costs[j], dates: labels, moves, sigma, correlations, riskDates};
    });
    progress?.(100);
    return {width, kind, first: dates[0], n, lines};
  }

  // Run the exact same searches only on request. Keep the original joint
  // calendar, the selected forward horizon and each match's own cutoff.
  function episodes(query, progress) {
    const tape = common(query.legs), groups = [], widths = new Set();
    if (![20,60,120,250].includes(query.horizon)) throw Error('Invalid continuation.');
    let n=0;
    for (const win of [20,60,120,250,'turn']) {
      for (const method of ['vol','shape','dtw','comove']) {
        progress?.(5*n++);
        let result;
        try { result = match({...query,win,method}, null, null, tape); }
        catch (err) {
          if (/^(Too few common|No confirmed turn|No eligible joint paths)/.test(err.message)) continue;
          throw err;
        }
        const {width,lines} = result;
        if (win==='turn' && widths.has(width)) break; // alias of a fixed search
        if (win!=='turn') widths.add(width);
        const refs = lines.slice(1).map(({dates})=>[dates[width], dates[Math.min(dates.length-1,width+query.horizon)]]);
        groups.push({win:String(win),method,width,refs});
      }
    }
    return groups;
  }

  if (typeof module !== 'undefined' && module.exports) module.exports = {match,episodes};
  else self.onmessage = ({data}) => {
    try {
      const result = (data.episodes?episodes:match)(data, progress => self.postMessage({progress}));
      self.postMessage({result});
    } catch (err) {
      self.postMessage({error: err.message || 'Joint matching failed.'});
    }
  };
})();
