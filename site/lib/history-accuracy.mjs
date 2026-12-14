// Metadata only. The public summary, run receipt and signed-in index have
// separate contracts. Reject arbitrary vectors, messages and source links.
const codes = new Set((
  'integrity intraday_range calendar coverage gaps secondary jumps publisher_sample ' +
  'fx_triangle_close fx_triangle_open fx_computed fx_inputs fx_inverse duplicate ' +
  'iv_band iv_triangle rate_inputs rate_identity benchmark_curve swap_spread curve_gap curve_kink ' +
  'fwd_cip fwd_sign fwd_term futures_basis etf_corr etf_gap'
).split(' '));
const reasons = new Set((
  'no_overlap unreadable_file no_observations missing_leg leg_mismatch no_inverse inverse_rounding ' +
  'duplicate_rounding iv_range iv_inconsistent g10_spread ndf_spread other_spread ' +
  'direct_gap base_leg_gap quote_leg_gap scale_or_symbol ' +
  'missing_curve fitted_zero_vs_bond missing_government insufficient_history unmatched_definition ' +
  'unknown_structure outside_coverage missing_tenor isolated_tenor swap_outlier benchmark_basis ' +
  'bucketed_maturity missing_tenor_rate low_carry unusual_basis unexplained_sign no_shorter_tenor ' +
  'tenor_inversion unverified_grade no_matching_spot roll no_matching_index tracking_gap ' +
  'weak_correlation zero_variance calendar_unavailable print_driven no_reference different_cut ' +
  'invalid_close invalid_spot extreme_range partial_candle candle_bounds nonpositive unit_step duplicate_date unordered_date ' +
  'future_date column_lengths invalid_date off_calendar close_mismatch primary_only_jump ' +
  'move_disagreement unconfirmed_move row_count coverage_dates gap_count missing_shard ' +
  'missing_sessions no_daily_moves publisher_difference publisher_unavailable sample_timeout ' +
  'invalid_observation missing_observation zero_denominator invalid_publisher_data'
).split(' '));
const units = new Set(['count','bp','%','pips','rho','vol_pt','r']);
const obj = x => x && typeof x === 'object' && !Array.isArray(x);
const exact = (x,keys) => obj(x) && Object.keys(x).length === keys.length && keys.every(k => Object.hasOwn(x,k));
const count = n => Number.isSafeInteger(n) && n >= 0 && n <= 100_000_000;
const size = n => Number.isFinite(n) && Math.abs(n) <= 1e12;
const dated = d => typeof d === 'string' && /^\d{4}-\d\d-\d\d$/.test(d)
  && Number.isFinite(Date.parse(d)) && new Date(d).toISOString().slice(0,10) === d;

// Match only the specific reference feeds the Python sampler can emit.
const treasury = /^https:\/\/home\.treasury\.gov\/resource-center\/data-chart-center\/interest-rates\/daily-treasury-rate-archives\/par-real-yield-curve-rates-(?:2003-2023|\d{4})\.csv$/;
const links = new Map([
  ['Nasdaq', /^https:\/\/api\.nasdaq\.com\/api\/quote\/[A-Z0-9]+\/historical\?assetclass=(?:etf|index)&limit=\d{1,5}&fromdate=\d{4}-\d\d-\d\d&todate=\d{4}-\d\d-\d\d$/],
  ['TWSE', /^https:\/\/www\.twse\.com\.tw\/rwd\/en\/afterTrading\/FMTQIK\?date=\d{8}&response=json$/],
  ['China Securities Index', /^https:\/\/www\.csindex\.com\.cn\/csindex-home\/perf\/index-perf\?indexCode=000001&startDate=\d{8}&endDate=\d{8}$/],
  ['Nikkei Indexes', /^https:\/\/indexes\.nikkei\.co\.jp\/nkave\/historical\/nikkei_stock_average_daily_en\.csv$/],
  ['FRED', /^https:\/\/fred\.stlouisfed\.org\/graph\/fredgraph\.csv\?id=[A-Z0-9]+$/],
  ['New York Fed', /^https:\/\/markets\.newyorkfed\.org\/api\/rates\/secured\/sofr\/search\.json\?startDate=\d{4}-\d\d-\d\d&endDate=\d{4}-\d\d-\d\d$/],
  ['Federal Reserve H.15', /^https:\/\/www\.federalreserve\.gov\/releases\/h15\/$/],
  ['Treasury real 10Y', treasury], ['Treasury 10Y par less real', treasury],
]);
const keys = ['status','n','failures','date','worst','reason','unit','confirmed','rolls'];
function results(map, prior) {
  return obj(map) && Object.entries(map).every(([key,r]) => codes.has(key) && exact(r,keys)
    && ['pass','fail','skip'].includes(r.status) && (!prior || r.status === 'fail')
    && [r.n,r.failures,r.confirmed,r.rolls].every(count) && r.n <= 100_000
    && r.failures <= r.n && r.confirmed + r.rolls <= r.n
    && (key === 'jumps' || !(r.confirmed || r.rolls))
    && units.has(r.unit) && size(r.worst) && (r.reason === '' || reasons.has(r.reason))
    && (r.status === 'skip') === !r.n && (r.status === 'fail') === !!r.failures
    && (r.failures ? !!r.reason && dated(r.date) : r.date === '' && !r.worst));
}

// These describe unresolved inversions only. The raw check still reports
// tenor_inversion and none of these diagnoses can retire a finding.
const forwardInversions = new Set(['fwd_opposite','fwd_printed','fwd_divergent','fwd_async','fwd_bucket']);

// A raw failure can only be retired by a recognised disposition. In
// particular, an old failure reason alone cannot be labelled as a fix.
const verdictReasons = new Map([
  ['EXPLAINED',new Set((
    'foreign_holiday official_holiday official_move related_move checked_range verified_basis ' +
    'sparse_tenor fixing_calendar prior_confirmed fx_roll fx_carry ' +
    'suspended_tenor saturday_session seven_day_fix month_end_accrual'
  ).split(' '))],
  ['FIXED',new Set(['verified_repair','mask_recount','gap_recount'])],
  ['UNRESOLVED',new Set([...reasons,...forwardInversions,...(
    'quarantined evidence_missing alternate_outlier primary_outlier fx_primary fx_secondary ' +
    'fx_stale_primary fx_stale_secondary fx_direct fx_base fx_quote fx_stale_leg fx_persistent ' +
    'fx_roll_only fx_mixed fx_unproven'
  ).split(' ')])],
]);

const retirement = new Map([
  ['calendar', ['foreign_holiday','official_holiday','fixing_calendar','saturday_session',
                'seven_day_fix','month_end_accrual']],
  ['coverage', ['mask_recount','gap_recount']],
  ['integrity', ['prior_confirmed','verified_repair']],
  ['jumps', ['official_move','related_move']],
  ['curve_gap', ['suspended_tenor','sparse_tenor']],
  ['gaps', ['suspended_tenor']],
  ['secondary', ['fx_roll','fx_carry']],
  ['fx_triangle_open', ['fx_roll']],
  ['fx_triangle_close', ['fx_roll']],
  ['intraday_range', ['checked_range']],
  ['benchmark_curve', ['verified_basis']],
]);

function validVerdicts(audit) {
  const review = audit.verdicts;
  if (!exact(review,['since','groups']) || !(review.since === '' || dated(review.since)) ||
      !Array.isArray(review.groups)) return false;
  const unique = new Set(), seen = new Map();
  for (const g of review.groups) {
    if (!exact(g,['check','verdict','reason','dates']) || !codes.has(g.check) ||
        !verdictReasons.get(g.verdict)?.has(g.reason) || !Array.isArray(g.dates) ||
        !g.dates.length || g.dates.length > 100_000) return false;
    if (g.verdict !== 'UNRESOLVED' && !retirement.get(g.check)?.includes(g.reason)) return false;
    if (forwardInversions.has(g.reason) && g.check !== 'fwd_term') return false;
    const name = [g.check,g.verdict,g.reason].join('/');
    if (unique.has(name)) return false;
    unique.add(name);
    if (!seen.has(g.check)) seen.set(g.check,new Set());
    const days = seen.get(g.check);
    if (days.size + g.dates.length > 100_000) return false;
    let last = '';
    for (const day of g.dates) {
      if (!dated(day) || day <= last || days.has(day)) return false;
      last = day;
      days.add(day);
    }
  }
  return [audit.checks,audit.prior].every(checks =>
    Object.entries(checks).every(([code,r])=>r.status !== 'fail' || seen.get(code)?.has(r.date)));
}

export function validAccuracy(a) {
  const fields = ['scope','from','through','checks','prior','gaps'];
  if (!obj(a)) return false;
  if (Object.hasOwn(a,'verdicts')) fields.push('verdicts');
  if (Object.hasOwn(a,'reference')) {
    fields.push('reference');
    const r = a.reference;
    if (!exact(r,['name','url']) || typeof r.url !== 'string' || r.url.length > 512 ||
        !links.get(r.name)?.test(r.url)) return false;
  }
  return exact(a,fields) && ['full','recent'].includes(a.scope) && count(a.gaps)
    && ((a.from === '' && a.through === '') || dated(a.from) && dated(a.through) && a.from <= a.through)
    && results(a.checks,false) && results(a.prior,true)
    && (!Object.hasOwn(a,'verdicts') || validVerdicts(a));
}

function totals(map, limit) {
  return obj(map) && Object.entries(map).every(([k,v]) => codes.has(k) && obj(v)
    && Object.entries(v).every(([field,n]) =>
      ['pass','fail','covered','sessions','skip'].includes(field) && count(n))
    && count(v.sessions) && v.covered === (v.pass || 0) + (v.fail || 0)
    && v.covered + (v.skip || 0) <= limit && v.sessions >= v.covered);
}

function triangles(list, ids) {
  return Array.isArray(list) && list.length <= 10 && list.every(t =>
    exact(t,['pair','date','bp','reason']) && ids.has(t.pair) && /^[A-Z]{6}$/.test(t.pair)
    && !t.pair.includes('USD') && dated(t.date) && size(t.bp)
    && ['g10_spread','other_spread','ndf_spread','direct_gap','base_leg_gap','quote_leg_gap','scale_or_symbol'].includes(t.reason));
}

const gapKeys = ['n','median','p90','max','before','flagged','carry','confirmed','extension','cause'];
const bp = v => size(v) && v >= 0 && Number(v.toFixed(4)) === v;
function distribution(r, pair, cap) {
  if (!exact(r,gapKeys) || ![r.n,r.before,r.flagged,r.carry,r.confirmed].every(count)
      || r.n + r.carry > 20 || r.before > r.n || r.flagged + r.confirmed !== r.before
      || !bp(r.extension) || r.extension > cap || !!r.confirmed !== !!r.extension
      || (r.confirmed && (pair.basis !== 'bid' || pair.base === 30))) return false;
  const gaps = [r.median,r.p90,r.max];
  if (!r.n) return r.cause === 'no_overlap' && gaps.every(g => g === null);
  if (!gaps.every(bp) || r.median > r.p90 || r.p90 > r.max || (r.n === 1 && r.median !== r.max)) return false;
  if (!r.flagged) return r.cause === (r.confirmed ? 'recurrent_spread' : 'within_band');
  if (r.cause === 'onshore') return pair.base === 30;
  if (r.cause === 'mixed_cut') return pair.basis === 'mixed';
  return ['review_gap','alternate_disagrees','scale_or_symbol'].includes(r.cause);
}

// One aggregate per listed cross. Reject individual sessions, arbitrary text,
// repeated pairs, or legs that cannot produce the quoted cross.
function fxReview(list, ids) {
  const seen = new Set();
  const leg = (id,ccy) => ids.has(id) && (id === ccy+'USD' || id === 'USD'+ccy);
  return Array.isArray(list) && list.length <= ids.size && list.every(r => {
    if (!exact(r,['pair','left','right','basis','base','open','close']) || !ids.has(r.pair)
        || !/^[A-Z]{6}$/.test(r.pair) || seen.has(r.pair)) return false;
    const a = r.pair.slice(0,3), b = r.pair.slice(3);
    seen.add(r.pair);
    return a !== b && a !== 'USD' && b !== 'USD' && leg(r.left,a) && leg(r.right,b)
      && ['bid','hourly','mixed'].includes(r.basis) && [5,12,30].includes(r.base)
      && distribution(r.open,r,5) && distribution(r.close,r,3);
  });
}

export function validReport(report, ids) {
  const fields = ['window','counts','recent','fx','recent_fx'];
  if (obj(report) && Object.hasOwn(report,'fx_review')) {
    if (!fxReview(report.fx_review,ids)) return false;
    fields.push('fx_review');
  }
  if (obj(report) && Object.hasOwn(report,'baseline')) {
    const b = report.baseline;
    if (report.window !== 'append' || !exact(b,['asof','counts','fx']) || !dated(b.asof)
        || !totals(b.counts,ids.size) || !triangles(b.fx,ids)) return false;
    fields.push('baseline');
  }
  return exact(report,fields)
    && ['full','append'].includes(report.window)
    && totals(report.counts,ids.size) && totals(report.recent,ids.size)
    && triangles(report.fx,ids) && triangles(report.recent_fx,ids);
}
