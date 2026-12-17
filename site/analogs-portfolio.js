/* Linear, fixed-notional portfolio overlays. Weights, returns, volatility and
   risk shares use percent (10 means 10%). Raw yield changes use basis points. */
(() => {
  'use strict';
  const horizons = [20, 60, 120, 250];
  const finite = Number.isFinite;
  const positive = x => finite(x) && x > 0;
  const check = (ok, msg) => { if (!ok) throw Error(msg); };

  // Pairs follow worker order 01, 02, 12. Bond prices move against yields.
  function correlations(line, legs, signed=false) {
    const n = legs.length, raw = line.correlations;
    check((n===2 || n===3) && raw?.length===n*(n-1)/2, 'Missing pair correlations.');
    const signs = legs.map(l => (l.type==='bond' ? -1 : 1) * (signed ? l.direction : 1));
    const pairs = [];
    for (let i=0; i<n; i++) {
      for (let j=i+1; j<n; j++) {
        const r = raw[pairs.length] * signs[i] * signs[j];
        check(finite(raw[pairs.length]) && finite(r) && Math.abs(r)<=1+1e-12, 'Invalid pair correlation.');
        pairs.push(Math.max(-1, Math.min(1, r)) || 0);
      }
    }
    if (n===3) {
      const [a,b,c] = pairs;
      check(1+2*a*b*c-a*a-b*b-c*c>=-1e-12, 'Inconsistent pair correlations.');
    }
    return pairs;
  }

  function risk(reference, legs, factors, mode, target) {
    const vols = factors.map((f,i) => Math.abs(f) * reference.sigma[i] * Math.sqrt(252));
    check(vols.every(positive), 'Invalid annual leg volatility.');
    const [a,b,c] = correlations(reference, legs);
    const R = [[1,a,b], [a,1,c], [b,c,1]];
    const custom = mode==='custom';
    if (!custom) check(positive(target), 'Enter a positive annual volatility target.');
    // x is each signed notional times its annual volatility. Equal-vol starts
    // at one risk unit per leg, then rescales all units by the same factor.
    const x = legs.map((l,i) => custom ? l.weight/100 * vols[i] : l.direction);
    const scale = Math.max(...x.map(Math.abs)) || 1;
    const u = x.map(v => v/scale);
    const parts = u.map((v,i) => v * u.reduce((sum,w,j) => sum + w*R[i][j], 0));
    const variance = parts.reduce((sum,p) => sum+p,0);
    check(finite(variance) && variance>=-1e-12, 'Invalid portfolio variance.');
    // The dimensionless variance can round slightly away from zero for
    // perfectly offsetting exposures. There is no target scale in that case.
    const norm = variance<=32*Number.EPSILON ? 0 : Math.sqrt(variance)*scale;
    check(custom || norm>0, 'The legs offset within numerical precision. Choose custom weights or different legs.');
    const weights = legs.map((l,i) => custom ? l.weight : 100*l.direction*(target/norm)/vols[i]);
    const vol = custom ? norm : target;
    check(finite(vol) && weights.every(finite), 'Weights or volatility are out of range.');
    const shares = parts.map(p => norm ? 100*p/variance : null);
    return {weights, vol, shares, vols};
  }

  // Only the worker's trailing 60-return moments enter these comparisons.
  // Require positive definite correlation matrices on both clocks, even
  // if a particular set of portfolio weights would conceal a singularity.
  function covariance(line, legs, width) {
    const t = line.riskDates;
    if (t?.length!==61 ||
        !t.every((d,i)=>Number.isSafeInteger(d) && d%86400000===0 &&
          (i+width<60 || d===line.dates[i+width-60]) &&
          (!i || (d>t[i-1] && d-t[i-1]<=14*86400000)))) return null;
    let pairs;
    try { pairs = correlations(line, legs); }
    catch { return null; }
    const [a,b=0,c=0] = pairs;
    if (1-a*a-b*b-c*c+2*a*b*c<=1e-12) return null;
    return pairs;
  }

  function comparisons({lines,width}, legs, book) {
    const ref = covariance(lines[0], legs, width);
    const u = book.vols.map((vol,i)=>vol*book.weights[i]/100);
    return lines.slice(1).map(line=>{
      const rho = covariance(line, legs, width);
      if (!ref || !rho || !positive(book.vol)) return null;
      const x = u.map((v,i)=>v*line.sigma[i]/lines[0].sigma[i]);
      let historical = x.reduce((s,v)=>s+v*v,0), scaled = u.reduce((s,v)=>s+v*v,0);
      const changes = [];
      for (let i=0; i<u.length; i++) for (let j=i+1; j<u.length; j++) {
        const k = changes.length;
        historical += 2*x[i]*x[j]*rho[k];
        scaled += 2*u[i]*u[j]*rho[k];
        changes.push({i,j,variance:2*u[i]*u[j]*(rho[k]-ref[k])});
      }
      if (!positive(historical) || !positive(scaled)) return null;
      const rescaled = Math.sqrt(scaled);
      // Convert signed covariance terms to vol points. They sum to
      // rescaled vol minus reference vol by the difference of squares.
      const pairs = changes.map(({i,j,variance})=>({i,j,pp:variance/(rescaled+book.vol)}));
      if (!pairs.every(p=>finite(p.pp))) return null;
      const largest = pairs.reduce((a,b)=>Math.abs(a.pp)>=Math.abs(b.pp)?a:b);
      return {historical:Math.sqrt(historical),rescaled,reference:book.vol,largest,pairs};
    });
  }

  function overlay(line, reference, width, horizon, exposure, rescale) {
    const isRef = line===reference;
    const length = line.moves[0].length;
    check((isRef ? length===width+1 : length>width+1) &&
      line.dates?.length===length && line.moves.every(v => v.length===length && v[width]===0 && v.every(finite)),
      'Paths are not aligned at the match.');
    const multipliers = exposure.map((f,i) => f * (rescale ? reference.sigma[i]/line.sigma[i] : 1));
    const end = Math.min(length, width+horizon+1), y = new Float64Array(end);
    const contributions = {};
    let peak = 100, drawdown = isRef ? null : 0;
    for (let j=0; j<length; j++) {
      const row = multipliers.map((m,i) => line.moves[i][j] * m);
      const pnl = row.reduce((total,value) => total+value,0);
      check(finite(pnl), 'Invalid portfolio path.');
      // Keep all available contribution rows, independently of the chart zoom.
      if (horizons.includes(j-width)) contributions[j-width] = row;
      if (j>=end) continue;
      y[j] = pnl;
      if (j>width) {
        const nav = 100+pnl;
        peak = Math.max(nav, peak);
        drawdown = Math.min(drawdown, 100*(nav/peak-1));
        check(finite(drawdown), 'Portfolio drawdown is out of range.');
      }
    }
    return {y, drawdown, contributions};
  }

  function envelope(paths, width, horizon) {
    const band = {low:[], mid:[], high:[], count:[]};
    for (let h=0; h<=horizon; h++) {
      const v = paths.map(p => p.y[width+h]).filter(finite).sort((a,b) => a-b);
      const n = v.length, k = n>>1;
      band.count.push(n);
      band.low.push(n ? v[0] : null);
      band.mid.push(n ? (n%2 ? v[k] : v[k-1]/2+v[k]/2) : null);
      band.high.push(n ? v[n-1] : null);
    }
    return band;
  }

  function calculate(result, legs, {mode='eqvol', target=10, rescale=false, horizon=60}={}) {
    const {width, lines} = result;
    check((mode==='eqvol' || mode==='custom') && horizons.includes(horizon) &&
      typeof rescale==='boolean', 'Invalid portfolio settings.');
    check([2,3].includes(legs.length) && legs.every(l => l.symbol) &&
      new Set(legs.map(l => l.symbol)).size===legs.length,
      'Choose two or three different legs.');
    check(Number.isInteger(width) && width>0 && lines.length>=2 && lines.length<=6,
      'No joint matches available.');
    const factors = legs.map(l => {
      check(l.direction===1 || l.direction===-1, 'Choose Long or Short for each leg.');
      if (mode==='custom') check(finite(l.weight), 'Enter signed weights in percent of NAV.');
      if (l.type==='price' && l.unit==='%') return 1;
      check(l.type==='bond' && l.unit==='bp', 'This level can match dates only.');
      check(positive(l.duration), 'Enter a positive duration in years.');
      return -l.duration/100;
    });
    for (const line of lines) {
      check(line.sigma?.length===legs.length && line.sigma.every(positive) &&
        line.moves?.length===legs.length, 'Missing leg history or daily volatility.');
    }
    const book = risk(lines[0], legs, factors, mode, target);
    const exposure = factors.map((f,i) => f * (book.weights[i]/100));
    const paths = lines.map(l => overlay(l, lines[0], width, horizon, exposure, rescale));
    return {...book, paths, band:envelope(paths.slice(1), width, horizon), comparisons:comparisons(result,legs,book)};
  }

  const api = {calculate, correlations};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else window.AnalogsPortfolio = api;
})();
