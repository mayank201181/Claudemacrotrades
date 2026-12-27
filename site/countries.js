/* Macro Desk — Countries tab (28 Nov 2026). Twenty economies from free official sources, refreshed daily by the
   GitHub workflow "countries" (Astra A29 source map and fetch, countries/ in this repo) into countries.json on the
   branch countries-data. For the top-down view, not a trade signal. Each line: latest value, its date, the change
   over three months and where it sits in its own ten-year history (percentile, when ten years of data exist).
   app.js calls MacroDeskCountries.render(el, deps). */
(() => {
  const URL = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/countries-data/countries.json';
  const COUNTRIES = ['United States', 'Euro area', 'United Kingdom', 'Japan', 'Canada', 'Australia', 'New Zealand', 'Switzerland',
    'China', 'South Korea', 'Taiwan', 'India', 'Indonesia', 'Philippines', 'Malaysia', 'Singapore', 'Thailand', 'Brazil', 'Mexico', 'South Africa',
    'Germany', 'France', 'Italy', 'Spain'];
  const CODE = { 'United States': 'US', 'Euro area': 'EA', 'United Kingdom': 'UK', Japan: 'JP', Canada: 'CA', Australia: 'AU', 'New Zealand': 'NZ',
    Switzerland: 'CH', China: 'CN', 'South Korea': 'KR', Taiwan: 'TW', India: 'IN', Indonesia: 'ID', Philippines: 'PH', Malaysia: 'MY',
    Singapore: 'SG', Thailand: 'TH', Brazil: 'BR', Mexico: 'MX', 'South Africa': 'ZA', Germany: 'DE', France: 'FR', Italy: 'IT', Spain: 'ES' };
  // Lines that repeat another block's line (Astra A30 carries them for its own checks): not shown.
  const HIDE = new Set(['rates_curve_policy_rate', 'rates_curve_yield_2y', 'rates_curve_yield_10y', 'slope_2s10s']);
  const LAST = new Set(['port_cargo_yoy']);
  // Order inside each block: what a PM reads first comes first (29 Nov 2026 review); anything unlisted follows, noisy proxies last.
  const ORDER = ['nowcast', 'nyfed_nowcast', 'fed_wei', 'jobless_claims', 'advance_monthly_gdp', 'early_exports_10d', 'early_exports_20d', 'fast_tracker',
    'real_gdp_yoy', 'real_gdp_qoq', 'pmi', 'industrial_production', 'retail_sales', 'unemployment', 'employment', 'exports', 'business_confidence', 'consumer_confidence',
    'core_cpi_yoy', 'core_cpi_3m_ann', 'cpi_yoy', 'core_cpi_mom', 'cpi_mom', 'biweekly_cpi_yoy', 'biweekly_core_cpi_yoy', 'inflation_expectations', 'wages', 'ppi',
    'policy_rate', 'real_policy_rate', 'next_meeting', 'last_rate_change', 'cb_balance_sheet',
    'yield_2y', 'y2_less_policy', 'yield_10y', 'curve_2s10s', 'spread_10y_ust', 'spread_10y_bund', 'fx_usd', 'equity_index',
    'current_account_gdp', 'current_account', 'trade_balance', 'fx_reserves', 'portfolio_bop', 'foreign_equity_flow', 'foreign_bond_flow',
    'budget_balance_gdp', 'government_operating_revenue_yoy', 'monthly_fiscal', 'budget_forecast_gdp', 'government_debt_gdp',
    'broad_money_headline_yoy', 'broad_money_3m_ann', 'real_broad_money_yoy', 'excess_money_growth', 'broad_money_gdp', 'broad_money_gdp_chg12m',
    'monetary_base_yoy', 'monetary_base_3m_ann', 'monetary_base_gdp', 'monetary_base_gdp_chg12m', 'base_less_broad', 'cb_balance_sheet_yoy', 'cb_assets_3m_ann', 'cb_assets_gdp',
    'private_credit_yoy_monthly', 'private_credit_3m_ann', 'credit_impulse', 'private_credit_stock_gdp', 'private_credit_gdp_chg12m',
    'credit_households_yoy', 'credit_households_3m_ann', 'credit_nfc_yoy', 'credit_nfc_3m_ann',
    'm1_yoy', 'm1_3m_ann', 'real_m1_yoy', 'narrow_less_broad', 'm2_yoy', 'm2_3m_ann', 'm3_yoy', 'm3_3m_ann',
    'private_credit_yoy', 'house_price_yoy', 'house_price_real_yoy', 'private_credit_gdp', 'household_credit_gdp', 'credit_gap', 'debt_service_ratio'];
  const rank = (i) => (LAST.has(i) ? 1e4 : ORDER.includes(i) ? ORDER.indexOf(i) : 5e3);
  // The five-line read at the top of each country (29 Nov 2026 review): first line found in each list wins.
  const GLANCE = [['Growth', ['real_gdp_yoy']], ['Inflation', ['core_cpi_3m_ann', 'core_cpi_yoy', 'cpi_yoy']], ['Real policy rate', ['real_policy_rate']],
    ['2y less policy', ['y2_less_policy']], ['Jobs', ['unemployment']], ['External', ['current_account_gdp']], ['Fiscal', ['budget_balance_gdp']],
    ['Real FX (REER)', ['reer_monthly']]];
  // The eight core blocks are open; the A30 detail blocks (29 Nov 2026) start closed and remember being opened.
  const BLOCKS = [['growth_fast', 'Growth, fast'], ['growth_slow', 'Growth'], ['inflation', 'Inflation'], ['policy', 'Policy'], ['credit', 'Credit and housing'],
    ['fiscal', 'Fiscal'], ['external', 'External and flows'], ['markets', 'Markets'],
    ['labour', 'Labour', 1], ['activity_detail', 'Activity detail', 1], ['consumer', 'Consumer', 1], ['housing', 'Housing', 1],
    ['money_banking', 'Money and banking', 1], ['rates_curve', 'Rates curve', 1], ['fx_detail', 'FX detail', 1],
    ['financial_conditions', 'Financial conditions', 1], ['external_vulnerability', 'External vulnerability', 1], ['trade_detail', 'Trade detail', 1],
    ['fiscal_detail', 'Fiscal detail and IMF forecasts', 1], ['energy_commodities', 'Energy and commodities', 1], ['structure', 'Structure', 1]];
  let openBlocks = new Set();
  try { openBlocks = new Set(JSON.parse(localStorage.getItem('md.cty.open') || '[]')); } catch (_) {}
  const LABEL = {
    overnight_fix: 'Overnight rate', overnight_treps: 'Overnight secured (TREPS)', overnight_less_policy: 'Overnight less policy rate',
    fx_fix: 'Official FX fix', interbank_3m: 'Interbank 3m',
    fast_tracker: 'Weekly activity tracker', port_cargo_yoy: 'Port cargo volume, 4 wk y/y', nowcast: 'Official nowcast', nyfed_nowcast: 'NY Fed nowcast', jobless_claims: 'Initial jobless claims',
    fed_wei: 'Weekly economic index', advance_monthly_gdp: 'Advance monthly GDP', early_exports_10d: 'Exports, first 10 days',
    early_exports_20d: 'Exports, first 20 days', real_gdp_qoq: 'Real GDP q/q', real_gdp_yoy: 'Real GDP y/y', industrial_production: 'Industrial production',
    retail_sales: 'Retail sales', unemployment: 'Unemployment rate', employment: 'Employment', exports: 'Exports', pmi: 'Manufacturing PMI',
    business_confidence: 'Business confidence', consumer_confidence: 'Consumer confidence', cpi_yoy: 'CPI y/y', cpi_mom: 'CPI m/m',
    core_cpi_yoy: 'Core CPI y/y', core_cpi_mom: 'Core CPI, m/m or q/q', biweekly_cpi_yoy: 'CPI y/y, fortnightly', biweekly_core_cpi_yoy: 'Core CPI y/y, fortnightly',
    ppi: 'Producer prices', inflation_expectations: 'Inflation expectations', wages: 'Wages', policy_rate: 'Policy rate',
    last_rate_change: 'Last rate change', next_meeting: 'Next decision', cb_balance_sheet: 'Central bank balance sheet',
    budget_balance_gdp: 'Budget balance, % GDP', budget_forecast_gdp: 'Budget forecast, % GDP', government_debt_gdp: 'Government debt, % GDP',
    government_operating_revenue: 'Government operating revenue', government_operating_revenue_yoy: 'Government operating revenue y/y',
    monthly_fiscal: 'Monthly fiscal balance', current_account_gdp: 'Current account, % GDP', current_account: 'Current account',
    trade_balance: 'Trade balance', fx_reserves: 'FX reserves', portfolio_bop: 'Portfolio inflows (BoP)', foreign_equity_flow: 'Foreign equity flow',
    foreign_bond_flow: 'Foreign bond flow', private_credit_gdp: 'Private credit, % GDP', household_credit_gdp: 'Household credit, % GDP',
    private_credit_yoy: 'Private credit growth y/y', credit_gap: 'Credit-to-GDP gap', debt_service_ratio: 'Debt service ratio',
    real_policy_rate: 'Real policy rate', y2_less_policy: '2y less policy rate', curve_2s10s: '2s10s curve', spread_10y_ust: '10y spread to UST', spread_10y_bund: '10y spread to Bund',
    core_cpi_3m_ann: 'Core CPI, 3m annualised',
    reer_monthly: 'Real effective FX (REER)', neer_monthly: 'Nominal effective FX, monthly', neer_daily: 'Nominal effective FX, daily',
    exports_top5_partners_monthly: 'Top export markets, latest month', imports_top5_partners_monthly: 'Top import sources, latest month',
    exports_top5_partners: 'Top export markets, year', imports_top5_partners: 'Top import sources, year', exports_top5_products: 'Top exports, year',
    imports_top5_products: 'Top imports, year', main_commodity_export: 'Main commodity export', auction_calendar: 'Next bond auction',
    ois_meeting_1: 'OIS, next meeting', ois_meeting_2: 'OIS, 2nd meeting', ois_meeting_3: 'OIS, 3rd meeting', ois_meeting_4: 'OIS, 4th meeting',
    imf_ara_ratio: 'IMF reserve adequacy (ARA)', reserve_import_months: 'Reserves, months of imports', credit_spread: 'Credit spread',
    china_customs_by_partner_preliminary: 'Customs by partner, preliminary',
    broad_money_headline_yoy: 'Broad money y/y (CB headline)', broad_money_3m_ann: 'Broad money, 3m annualised', broad_money_gdp: 'Broad money, % GDP',
    broad_money_gdp_chg12m: 'Broad money % GDP, 12m change (pp)', real_broad_money_yoy: 'Real broad money y/y', excess_money_growth: 'Broad money less nominal GDP growth',
    monetary_base_yoy: 'Monetary base y/y', monetary_base_3m_ann: 'Monetary base, 3m annualised', monetary_base_gdp: 'Monetary base, % GDP',
    monetary_base_gdp_chg12m: 'Monetary base % GDP, 12m change (pp)', base_less_broad: 'Base less broad money growth',
    cb_balance_sheet_yoy: 'CB total assets y/y', cb_assets_3m_ann: 'CB total assets, 3m annualised', cb_assets_gdp: 'CB total assets, % GDP',
    m1_yoy: 'M1 y/y', m1_3m_ann: 'M1, 3m annualised', real_m1_yoy: 'Real M1 y/y', narrow_less_broad: 'M1 less broad money growth',
    m2_yoy: 'M2 y/y', m2_3m_ann: 'M2, 3m annualised', m3_yoy: 'M3 y/y', m3_3m_ann: 'M3, 3m annualised',
    private_credit_yoy_monthly: 'Private credit y/y, monthly', private_credit_3m_ann: 'Private credit, 3m annualised', credit_impulse: 'Credit impulse, % GDP',
    private_credit_stock_gdp: 'Private credit stock, % GDP', private_credit_gdp_chg12m: 'Private credit % GDP, 12m change (pp)',
    credit_households_yoy: 'Household credit y/y', credit_households_3m_ann: 'Household credit, 3m annualised', credit_nfc_yoy: 'Company credit y/y', credit_nfc_3m_ann: 'Company credit, 3m annualised',
    house_price_real_yoy: 'House prices y/y, real', house_price_yoy: 'House prices y/y, nominal', yield_2y: '2y yield', yield_10y: '10y yield', equity_index: 'Equity index', fx_usd: 'FX per USD',
  };
  const ord = (n) => n + ((n % 100 >= 11 && n % 100 <= 13) ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th');
  const ACR = { gdp: 'GDP', cpi: 'CPI', pmi: 'PMI', imf: 'IMF', fx: 'FX', npl: 'NPL', tic: 'TIC', ois: 'OIS', neer: 'NEER', reer: 'REER', fao: 'FAO', bop: 'BoP',
    ara: 'ARA', dram: 'DRAM', rmb: 'RMB', nfc: 'NFC', usd: 'USD', us: 'US', eu: 'EU', asean: 'ASEAN', yoy: 'y/y', m1: 'M1', m2: 'M2', m3: 'M3', '3m': '3m',
    '10y': '10y', '2y': '2y', '5y': '5y', '30y': '30y', '10d': '10d', '20d': '20d', fdi: 'FDI', niip: 'NIIP', hs6: 'HS6' };
  const lbl = (i) => LABEL[i] || i.split('_').map((w, n) => ACR[w] || (n ? w : w[0].toUpperCase() + w.slice(1))).join(' ');
  const weo = (r) => r.c !== 'India' && /^imf_.*_(this|next)_year$/.test(r.i);
  const hasTarget = (r) => Number.isInteger(r.weo_year) && r.weo_year >= 1900 && r.weo_year <= 9999;
  const weoTarget = (r) => hasTarget(r) ? 'WEO ' + r.weo_year : 'WEO target year unverified';
  // The published key and history stay intact. Keep Singapore receipts
  // out of the cross-country comparison of signed fiscal balances.
  const displayIndicator = r => r.c === 'Singapore' && r.i === 'monthly_fiscal' ? 'government_operating_revenue' : r.i;
  const rowLabel = (r) => {
    if (r.i === 'interbank_3m' && /^monthly\b/i.test(r.f)) return lbl(r.i) + ' (monthly avg)';
    if (weo(r)) return lbl(r.i.replace(/_(this|next)_year$/, '')) + ' · ' + weoTarget(r);
    if (r.i === 'main_commodity_export' && r.c !== 'India') return 'Commodity in top five exports';
    return r.i === 'core_cpi_mom' ? (/^quarter/i.test(r.f) ? 'Core CPI q/q' : 'Core CPI m/m') : lbl(displayIndicator(r));
  };
  let data = null, loading = null, gen = 0, win = '10';
  try { win = localStorage.getItem('md.cty.win') || win; } catch (_) {}
  const WINS = ['1', '2', '5', '10', '20'];
  // Percentile in the chosen window; older files carry only the 10-year one.
  const pctOf = (r) => (r.pcts && Object.keys(r.pcts).length ? r.pcts[win] : win === '10' ? r.pct : null);

  function injectStyle() {
    if (document.getElementById('countries-css')) return;
    const s = document.createElement('style');
    s.id = 'countries-css';
    s.textContent = `
      .cty-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }
      .cty-chips button { padding: 4px 9px; font-size: 12.5px; border-radius: 999px; }
      .cty-chips button.on { background: var(--accent); color: #fff; border-color: var(--accent); }
      .cty-block { margin-bottom: 14px; }
      .cty-block h3 { margin: 0 0 6px; font-size: 13px; text-transform: uppercase; letter-spacing: .5px; color: var(--muted); }
      .cty-row { display: grid; grid-template-columns: minmax(130px, 1.4fr) minmax(110px, 1fr) 92px 96px 110px; gap: 8px; align-items: center;
        padding: 6px 8px; border-top: 1px solid var(--line); cursor: pointer; }
      .cty-row:first-of-type { border-top: none; }
      .cty-row .v { font-family: var(--mono); font-size: 13px; }
      .cty-row .u { color: var(--muted); font-size: 11px; display: block; font-family: var(--sans); white-space: normal; overflow-wrap: anywhere; }
      .cty-row .d { font-size: 12px; color: var(--muted); }
      .cty-row .chg { font-family: var(--mono); font-size: 12px; white-space: nowrap; }
      .cty-row .chg small, .cty-row .chg.no-base { display: block; color: var(--muted); font-family: var(--sans); font-size: 11px; white-space: normal; }
      .cty-context { grid-column: 1 / -1; min-width: 0; overflow-wrap: anywhere; font-size: 12px;
        padding: 5px 8px; border-left: 2px solid var(--accent); background: var(--panel-2); line-height: 1.5; }
      .cty-context a { color: var(--accent); }
      .cty-row.kept .v { color: var(--muted); }
      .lagtag { display: block; font-size: 10.5px; color: var(--warn); }
      .cty-row.stale .d { color: var(--warn); }
      .pctbar { position: relative; height: 8px; border-radius: 4px; background: var(--line); }
      .pctbar i { position: absolute; top: -3px; width: 4px; height: 14px; border-radius: 2px; background: var(--accent); margin-left: -2px; }
      .pctbar.hi i { background: var(--neg); } .pctbar.lo i { background: var(--pos); }
      .cty-glance { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px 14px; margin-bottom: 12px; }
      .cty-glance .gl { display: flex; flex-direction: column; gap: 1px; }
      .cty-glance .gl b { font-size: 11px; text-transform: uppercase; letter-spacing: .4px; color: var(--muted); font-weight: 600; }
      .cty-glance .gl .v { font-size: 18px; font-weight: 600; font-family: var(--mono); }
      .cty-glance .gl .u, .cty-glance .gl .w { font-size: 11.5px; color: var(--muted); }
      .cty-glance .gl .w.neg { color: var(--neg); } .cty-glance .gl .w.pos { color: var(--pos); }
      .cty-glance .gl-new { grid-column: 1 / -1; font-size: 12.5px; border-top: 1px solid var(--line); padding-top: 8px; }
      .pcttxt { font-size: 11px; color: var(--muted); font-family: var(--mono); }
      .cty-row .v.txt { grid-column: 2 / -1; font-family: var(--sans); font-size: 12.5px; white-space: normal; }
      details.cty-block > summary { margin-top: 0; }
      details.cty-block > summary h3 { display: inline; } details.cty-block > summary .n { font-size: 11.5px; color: var(--muted); margin-left: 6px; }
      details.cty-block[open] > summary { margin-bottom: 6px; }
      .cal-day { margin-bottom: 12px; }
      .cal-day h3 { margin: 0 0 6px; font-size: 13px; text-transform: uppercase; letter-spacing: .5px; color: var(--muted); }
      .cal-ev { display: grid; grid-template-columns: 56px 34px 1fr; gap: 2px 8px; padding: 6px 8px; border-top: 1px solid var(--line); font-size: 13px; }
      .cal-ev:first-of-type { border-top: none; }
      .cal-ev .t { font-family: var(--mono); font-size: 12px; color: var(--muted); }
      .cal-ev .c { font-weight: 600; }
      .cal-ev.cb { background: var(--panel-2); border-radius: 6px; }
      .cal-ev.cb .e { font-weight: 600; }
      .cal-ev .now { grid-column: 3; font-size: 11.5px; color: var(--muted); }
      .cal-ev a { color: inherit; }
      .cal-tools { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-bottom: 10px; }
      .hist { margin-top: 8px; color: var(--ink); }
      .hist-tools { display: flex; gap: 8px; align-items: center; justify-content: space-between; flex-wrap: wrap; margin-bottom: 6px; }
      .hist-tools .seg button { padding: 3px 8px; font-size: 12px; }
      .hcsv { font-size: 12px; padding: 3px 9px; }
      .hchart { width: 100%; max-width: 720px; height: auto; display: block; }
      .hchart text { font-size: 10px; fill: var(--muted); font-family: var(--mono); }
      .htable { max-height: 240px; overflow-y: auto; margin-top: 6px; border: 1px solid var(--line); border-radius: 6px; background: var(--panel); }
      .htable table { width: 100%; border-collapse: collapse; font-family: var(--mono); font-size: 12px; }
      .htable th { position: sticky; top: 0; background: var(--panel-2); text-align: left; padding: 4px 8px; font-family: var(--sans); font-weight: 600; }
      .htable td { padding: 3px 8px; border-top: 1px solid var(--line); }
      .htable td:last-child, .htable th:last-child { text-align: right; }
      .cty-more { grid-column: 1 / -1; font-size: 12px; color: var(--muted); background: var(--panel-2); border-radius: 6px; padding: 8px 10px; cursor: auto; }
      .cty-head { display: grid; grid-template-columns: minmax(130px, 1.4fr) minmax(110px, 1fr) 92px 96px 110px; gap: 8px; padding: 0 8px 4px;
        font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .4px; }
      @media (max-width: 640px) {
        .cty-row, .cty-head { grid-template-columns: 1fr auto; gap: 2px 10px; }
        .cty-head { display: none; }
        .cty-row .chg.three::before { content: '3m '; color: var(--muted); }
        .cty-row .d { grid-column: 1; } .cty-row .chg { grid-column: 2; text-align: right; }
        .cty-row .pc { grid-column: 1 / -1; }
        .cty-row .v.txt { grid-column: 1 / -1; max-width: none; text-align: left; }
        .cty-row > div { min-width: 0; }
        .cty-row .v { max-width: 52vw; text-align: right; }
      }`;
    document.head.appendChild(s);
  }

  const fmt = (v) => {
    if (v == null || v === '') return '—';
    if (typeof v === 'string') return v;
    const a = Math.abs(v);
    const dp = a >= 1000 ? 0 : a >= 100 ? 1 : 2;
    return v.toLocaleString('en-US', { minimumFractionDigits: dp, maximumFractionDigits: dp });
  };
  // Rankings and compositions (top partners, top products) arrive as JSON text: shown as names with shares, or USD bn.
  const short = (n) => String(n).replace(/, People's Republic of|, Republic of| Special Administrative Region.*|, Rep\.$/g, '').replace(/^(\d+) /, '');
  const clip = (t) => (t.length > 38 ? t.slice(0, 36).replace(/\s+\S*$/, '') + '…' : t);
  const bn = (x, k) => (k === 'usd' ? x / 1e9 : k === 'usd_thousands' ? x / 1e6 : x / 1e3);
  function compo(v) {
    if (typeof v !== 'string' || !/^[\[{]/.test(v)) return null;
    let j; try { j = JSON.parse(v); } catch (_) { return null; }
    const one = (o) => {
      const name = clip(short(o.partner || o.product || o.name || ''));
      if (o.share_pct != null) return `${name} ${o.share_pct.toFixed(1)}%`;
      const k = ['usd', 'usd_thousands', 'usd_millions', 'usd_million'].find((x) => o[x] != null);
      return k ? `${name} ${bn(o[k], k).toFixed(1)} bn` : name;
    };
    if (Array.isArray(j)) return j.slice(0, 5).map(one).join(' · ');
    if (j.product || j.partner || j.name) return one(j);
    const amount = (x) => Number.isFinite(x) ? (x / 1e3).toFixed(1) : '—';
    return Object.entries(j).slice(0, 5).map(([k, o]) =>
      `${short(k)} exp ${amount(o?.exports_usd_million)} / imp ${amount(o?.imports_usd_million)} bn`).join(' · ');
  }
  // Source units describe the JSON. Show the scale and denominator used by compo().
  function compositionUnit(r, text) {
    if (r.c === 'India') return r.u;
    if (r.i === 'main_commodity_export') {
      const other = data.rows.find(x => x.c === r.c && x.i === 'exports_top5_products' && x.d && x.d === r.d);
      const unavailable = 'USD bn · export rank unverified';
      if (!other || other.st === 'unavailable') return unavailable;
      try {
        const list = JSON.parse(other.v), item = JSON.parse(r.v);
        if (!item.hs6 || !Array.isArray(list) || list.length !== 5 || new Set(list.map(x => x.hs6)).size !== 5 ||
            !list.every(x => x.hs6 && Number.isFinite(x.usd_thousands)) ||
            !list.some(x => x.hs6 === item.hs6 && x.usd_thousands === item.usd_thousands)) return unavailable;
        const rank = 1 + list.filter(x => x.usd_thousands > item.usd_thousands).length;
        return `USD bn · #${rank} of 5 HS6 exports`;
      } catch (_) { return unavailable; }
    }
    if (r.i === 'china_customs_by_partner_preliminary') return 'USD bn · first five listed';
    if (text.endsWith('%') && /^(ex|im)ports_top5_partners/.test(r.i)) {
      return r.i.startsWith('exports') ? 'Share of exports' : 'Share of imports';
    }
    return text.endsWith(' bn') ? 'USD bn' : r.u;
  }
  const ddate = (d) => (d ? new Date(d + 'T00:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: '2-digit', timeZone: 'UTC' }) : '—');
  // A line is old for its frequency when it is well past its next expected print.
  const staleDays = (f) => (/week/i.test(f) ? 21 : /daily|business|trading/i.test(f) ? 7 : /month/i.test(f) ? 75 : /quarter/i.test(f) ? 200 : 500);

  function sessionWarning(r) {
    if (!r.session) {
      // During rollout older snapshots have no calendar metadata.
      return /^daily/i.test(r.f) && ['markets','rates_curve','financial_conditions','fx_detail'].includes(r.b)
        ? 'freshness unverified' : '';
    }
    if (r.lag_sessions == null) return ({off_calendar: 'off calendar', future: 'future date',
      unavailable: 'unavailable'})[r.session_status] || 'freshness unverified';
    const dates = data.sessions && data.sessions[r.session];
    if (!dates || daysTo(data.as_of) < -31) return 'freshness unverified';
    const n = r.lag_sessions + dates.filter((d) => d > (r.benchmark_date || r.d) && d < todaySgt()).length;
    return n ? `stale by ${n} trading day${n === 1 ? '' : 's'}` : '';
  }
  function sarbBasis(r) {
    if (r.c !== 'South Africa' || r.ag !== 'South African Reserve Bank') return '';
    if (r.i === 'current_account_gdp' && r.src?.startsWith('https://custom.resbank.co.za/'))
      return 'SARB API · history can differ from release tables';
    if (r.i === 'current_account' && r.src?.startsWith('https://www.resbank.co.za/') && /\.xlsx$/i.test(r.src))
      return 'SARB release workbook';
    return '';
  }
  const warningText = (r) => {
    const label = { spread_10y_bund: 'Bund', spread_10y_ust: 'UST', curve_2s10s: '2y' }[r.i];
    const base = r.benchmark_date && label ? `${label} ${ddate(r.benchmark_date)}` : '';
    const good = Date.parse(r.last_good_utc);
    const since = Number.isFinite(good) ? Math.max(0, Math.floor((Date.now() - good) / 864e5)) : 0;
    const state = r.st === 'retained' ? (since ? `kept · last fetch succeeded ${since}d ago` : 'kept')
      : r.st === 'unavailable' && !r.session ? 'unavailable' : '';
    const decision = r.pending ? `decision of ${ddate(r.pending)} not in source yet` : r.policy_check ? `Historical · verify ${ddate(r.policy_check)} decision` : '';
    const scheduled = r.lag ? `newer period scheduled: ${r.lag}` : '';
    const age = r.i === 'government_operating_revenue_yoy' && r.d ? -daysTo(r.d) : 0;
    const late = age > staleDays(r.f) ? `stale · observation ${age}d old` : '';
    return [decision, state, base, sessionWarning(r), scheduled, late, sarbBasis(r)].filter(Boolean).join(' · ');
  };
  const sessionBadge = (r, esc) => {
    const warning = warningText(r);
    return warning ? `<span class="lagtag">${esc(warning)}</span>` : '';
  };
  const auctionZone = {
    'United States': 'America/New_York', Canada: 'America/Toronto', Germany: 'Europe/Berlin',
    Spain: 'Europe/Madrid', France: 'Europe/Paris', Japan: 'Asia/Tokyo',
    Taiwan: 'Asia/Taipei', 'New Zealand': 'Pacific/Auckland', 'United Kingdom': 'Europe/London',
  };
  const auctionDay = (country) => new Intl.DateTimeFormat('sv-SE', {
    timeZone: auctionZone[country] || 'UTC', year: 'numeric', month: '2-digit', day: '2-digit',
  }).format(Date.now());

  // Membership is a source attribute. Do not infer it from a growth rate or from the country name.
  function areaBasis(r) {
    if (r.c !== 'Euro area' || !['employment', 'employment_change', 'real_gdp_qoq', 'real_gdp_yoy',
      'hours_worked', 'unit_labour_costs'].includes(r.i)) return '';
    if (/\breporting geography EA\b/i.test(r.note)) return 'EA · changing membership';
    if (/\bEA21 fixed composition\b/i.test(r.note)) return 'EA21 · fixed membership';
    return '';
  }

  const evidence = (url, label, esc) => /^https:\/\/[^/\s]+\//.test(url || '')
    ? `<a href="${esc(url)}" rel="noopener" target="_blank">${esc(label)}</a>` : esc(label);
  function contextHtml(r, esc) {
    if (r.c === 'India') return '';
    const lines = [];
    const precise = x => Number.isFinite(x)
      ? x.toLocaleString('en-US', {minimumFractionDigits:2, maximumFractionDigits:4}) : '—';
    const signed = x => (x > 0 ? '+' : '') + precise(x);
    if (r.rate_context) {
      const {basis, bp, date, meeting} = r.rate_context;
      lines.push(esc(`${basis}${meeting ? ' · ' + meeting : ''} · ${Number.isFinite(bp) && date < r.d
        ? signed(bp) + ' bp vs ' + date : 'comparable prior unavailable'}`));
    }
    if (r.fiscal_pair) {
      const {year, basis, pp, following, missing} = r.fiscal_pair;
      lines.push(missing ? 'No matching current / next-year WEO pair' : esc(
        `${basis} ${year} → ${year + 1}: ${precise(r.v)} → ${precise(following)}% GDP · ${signed(pp)} pp · issued ${r.d}`));
    }
    if (r.profile) {
      const p = r.profile;
      const units = r.i === 'government_debt_average_maturity' ? 'years' : 'pp';
      const timing = p.archive && r.i === 'nonresident_government_debt_share' ? ' · 2025 heading, Q4 2024 or latest available' : '';
      const peers = precise(p.peer);
      lines.push(p.missing ? 'Matched IMF editions unavailable' :
        evidence(p.link, `IMF ${p.table} · ${p.issue.slice(0, 7)}${p.archive ? ' print' : ' edition'}`, esc) +
        esc(` · ${precise(p.current)} vs ${precise(p.prior)} on ${p.previous} (${signed(p.current - p.prior)} ${units})` +
          ` · same-table peer median ${peers}, n=${p.n} · ${r.u}${timing}`));
    }
    if (r.survey) {
      const s = r.survey;
      const late = s.due && s.due < auctionDay('United Kingdom');
      const file = s.transport ? s.transport.slice(0, 16).replace('T', ' ') + ' UTC' : 'unverified';
      lines.push(`BoE · ${evidence(s.link, s.quarter || 'quarter unverified', esc)} · verified publication ${esc(s.published || '—')}` +
        ` · expected ${esc(s.due || '—')} · last workbook received ${esc(file)}` +
        (late ? '<span class="lagtag">Next publication overdue</span>' : '') +
        (s.concept_warning ? '<span class="lagtag">Survey concept changed or unverified · new reading withheld</span>' : ''));
    }
    return lines.length ? `<div class="cty-context">${lines.join('<br>')}</div>` : '';
  }

  function rowHtml(r, esc, withCountry) {
    if (r.i === 'next_meeting' && r.v && !upcoming({ d: r.v, t: r.scheduled_time })) {
      r = { ...r, v: null, d: null, st: 'unavailable' };
    }
    if (r.i === 'auction_calendar' && r.v && r.v < auctionDay(r.c)) {
      r = { ...r, v: null, st: 'unavailable' };
    }
    const arrow = r.dir === 'up' ? '▲' : r.dir === 'down' ? '▼' : r.dir === 'flat' ? '■' : '';
    const previous = r.chg == null && r.prev && Number.isFinite(r.prev.change) && r.prev.date < r.d;
    const rate = r.i === 'policy_rate';
    const delta = previous ? r.prev.change * (rate ? 100 : 1) : r.chg;
    const suffix = r.i === 'government_operating_revenue_yoy' ? ' pp'
      : !previous ? '' : rate ? ' bp' : /%|percent/i.test(r.u) ? ' pp' : '';
    const chg = delta == null ? '' : `${arrow} ${delta > 0 ? '+' : ''}${fmt(delta)}${suffix}`;
    const p = pctOf(r);
    const alt = WINS.slice().reverse().find((w) => r.pcts?.[w] != null);
    const noBase = r.c !== 'India' && typeof r.v === 'number' && p == null && delta == null;
    const pc = p == null ? `<span class="pcttxt">no ${win}y base${noBase && alt ? ' · ' + alt + 'y available' : ''}</span>`
      : `<div class="pctbar ${p >= 90 ? 'hi' : p <= 10 ? 'lo' : ''}"><i style="left:${p}%"></i></div><span class="pcttxt">${ord(Math.round(p))} pct, ${win}y</span>`;
    const kept = !['ok', 'calendar'].includes(r.st);
    const stale = r.age != null && r.age > (r.b === 'credit' ? 300 : staleDays(r.f)); // BIS credit and property prints lag about six months
    const basis = r.c === 'United States' && r.i.startsWith('tic_net_us_')
      ? 'All Countries · excludes international and regional organisations'
      : withCountry && weo(r) ? weoTarget(r) : areaBasis(r);
    const name = (withCountry ? `${esc(CODE[r.c] || r.c)} · ${esc(r.c)}` : esc(rowLabel(r)))
      + (basis ? `<div class="muted small">${basis}</div>` : '');
    const cp = compo(r.v);
    if (cp != null) {
      const age = stale && r.c !== 'India' ? `<span class="lagtag">observation ${esc(String(r.age))}d old</span>` : '';
      return `<div class="cty-row cty-txt${kept ? ' kept' : ''}" data-k="${esc(r.c + '|' + r.i)}"><div>${name}${sessionBadge(r, esc)}${age}</div>
      <div class="v txt">${esc(cp)}<span class="u">${esc(compositionUnit(r, cp))} · ${esc(ddate(r.d))}</span></div></div>`;
    }
    return `<div class="cty-row${kept ? ' kept' : ''}${stale || r.pending || sessionWarning(r) ? ' stale' : ''}" data-k="${esc(r.c + '|' + r.i)}">
      <div>${name}${sessionBadge(r, esc)}</div>
      <div class="v">${esc(fmt(r.v))}<span class="u">${esc(r.u)}</span></div>
      <div class="d">${esc(ddate(r.d))}</div>
      <div class="chg ${noBase ? 'no-base' : r.chg != null ? 'three' : ''} ${r.dir === 'up' ? 'pos' : r.dir === 'down' ? 'neg' : ''}">${noBase ? 'No 3m change' : esc(chg)}${previous ? `<small>vs ${esc(ddate(r.prev.date))}</small>` : ''}</div>
      <div class="pc">${pc}</div>${contextHtml(r, esc)}</div>`;
  }
  // Top read: one line per area with where it sits in its own history, then what was released in the last 7 days.
  const word = (p) => (p == null ? '' : p >= 90 ? 'very high' : p >= 70 ? 'high' : p > 30 ? 'middle' : p > 10 ? 'low' : 'very low');
  function glanceHtml(rows, esc) {
    const items = GLANCE.map(([name, ids]) => {
      const r = ids.map((i) => rows.find((x) => x.i === i)).find(Boolean);
      if (!r) return '';
      const p = pctOf(r);
      const arrow = r.dir === 'up' ? '▲' : r.dir === 'down' ? '▼' : '';
      return `<div class="gl"><b>${esc(name)}</b><span class="v">${esc(fmt(r.v))}</span><span class="u">${esc(shortUnit(r))} · ${r.i === 'real_policy_rate' ? 'CPI date ' : ''}${esc(ddate(r.d))}</span>${sessionBadge(r, esc)}
        <span class="w ${p == null ? '' : p >= 90 ? 'neg' : p <= 10 ? 'pos' : ''}">${p == null ? '' : `${esc(word(p))}, ${ord(Math.round(p))} pct ${win}y`} ${arrow}</span></div>`;
    }).join('');
    const fresh = rows.filter((r) => r.st === 'ok' && r.scheduled && daysTo(r.scheduled) >= -7 && daysTo(r.scheduled) <= 0)
      .sort((a, b) => rank(a.i) - rank(b.i));
    const c = rows[0] && rows[0].c;
    const cal = (calData || []).filter((e) => e.c === c && upcoming(e));
    const cb = cal.find((e) => e.k === 'cb');
    const soon = cal.filter((e) => e.k === 'data' && daysTo(e.d) <= 14).slice(0, 6);
    const ahead = (cb ? `<div class="gl-new"><b>Next policy decision:</b> ${esc(dayName(cb.d))}${cb.t ? ` ${esc(cb.t)} SGT${cb.standard ? ' (usual time)' : ''}` : ''} (in ${daysTo(cb.d)} days)</div>` : '')
      + (soon.length ? `<div class="gl-new"><b>Due in the next 14 days:</b> ${soon.map((e) => `${esc(dayName(e.d))} ${esc(shortEv(e))}`).join(' · ')}</div>` : '');
    const fiscal = c !== 'India' && rows.some(r => r.fiscal_pair || r.profile);
    const missing = fiscal ? [
      ['imf_budget_balance_this_year', 'WEO balance'], ['imf_government_debt_this_year', 'WEO debt'],
      ['government_debt_average_maturity', 'maturity'], ['gross_financing_need_gdp', 'financing need'],
      ['nonresident_government_debt_share', 'nonresident share']
    ].filter(([id]) => !rows.some(r => r.i === id && (r.fiscal_pair || r.profile) && !(r.fiscal_pair || r.profile).missing))
      .map(([, label]) => label) : [];
    const coverage = missing.length ? `<div class="gl-new">IMF comparisons unavailable · ${missing.join(' · ')}</div>` : '';
    if (!items && !fresh.length && !ahead && !coverage) return '';
    return `<div class="card cty-glance">${items}${ahead}${coverage}
      ${fresh.length ? `<div class="gl-new"><b>Past 7 days · periods matched to scheduled releases:</b> ${fresh.map((r) => `${esc(dayName(r.scheduled))} ${esc(rowLabel(r))} ${esc(fmt(r.v))}`).join(' · ')}</div>` : ''}</div>`;
  }
  const shortUnit = (r) => {
    const u = r.u || '';
    if (/^pp/.test(u)) return 'pp'; if (/^bp/.test(u)) return 'bp';
    if (/3m annualised/.test(u)) return '% 3m ann.';
    if (/y\/y|yoy/i.test(u)) return '% y/y';
    if (/q\/q|qoq/i.test(u)) return /\bannualised|\bannualized|SAAR/i.test(u) ? '% q/q ann.' : '% q/q';
    if (/m\/m|\bmom\b/i.test(u)) return '% m/m';
    if (/GDP/i.test(u)) return '% GDP'; if (/%|labour force/i.test(u)) return '%';
    return u.slice(0, 18);
  };
  const sourceLink = (r, esc) => {
    if (!r.src) return '';
    if (sarbBasis(r) && r.i === 'current_account' && r.st === 'retained' && r.e === 'HTTP 404')
      return '<br>Latest workbook request returned 404. The balance refers to an earlier release.';
    return `<br><a href="${esc(r.src)}" target="_blank" rel="noopener">source</a>`;
  };
  const moreHtml = (r, esc) => `<div class="cty-more">${esc(r.ag)} · ${esc(r.c !== 'India' && r.sj && r.i === 'policy_rate' ? 'daily effective rate, earlier history via BIS' : r.f)}${r.st === 'retained' ? ' · last fetch failed, value kept from the last good run' : ''}
    ${r.c === 'Euro area' && r.i === 'policy_rate' ? '<br>Current instrument is the ECB deposit facility. Earlier BIS policy history also covers other instruments.' : ''}
    ${areaBasis(r).includes('changing') ? '<br>A year-on-year change can span a change in membership. Check coverage before comparing with fixed EA21 series.' : ''}
    ${r.note ? `<br>${esc(sourceNote(r))}` : ''}${sourceLink(r, esc)}
    ${typeof r.v === 'number' ? '<div class="hist"><span class="muted">Loading history…</span></div>' : ''}</div>`;
  function sourceNote(r) {
    if (weo(r) && !hasTarget(r)) return 'WEO target year unverified. Date is the WEO publication date.';
    if (r.c === 'India' || !r.i.startsWith('tic_net_us_')) return r.note;
    // Older editions described the country subtotal as the full foreign universe.
    return r.note.replace('US card shows all foreign counterparties.',
      'The US card uses All Countries (69995) excluding international and regional organisations.');
  }
  // ---------- history panel (owner's ask 29 Nov 2026): last 1-20 years as a chart, a table and a CSV ----------
  const HIST_URL = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/countries-data/hist/';
  const histCache = {};
  const slug = (c) => c.toLowerCase().replace(/[^a-z]+/g, '_').replace(/^_|_$/g, '');
  const loadHist = (c) => (histCache[c] ||= (window.MacroDeskRead || fetch)(HIST_URL + slug(c) + '.json', { cache: 'no-cache' })
    .then((x) => { if (!x.ok) throw new Error(`HTTP ${x.status}`); return x.json(); }).catch((e) => { delete histCache[c]; throw e; }));
  let histWin = '10';
  try { histWin = localStorage.getItem('md.cty.hwin') || histWin; } catch (_) {}
  function chartSvg(p) {
    const W = 360, H = 150, L = 40, R = 6, T = 8, B = 18;
    const xs = p.map((x) => Date.parse(x[0])), ys = p.map((x) => x[1]);
    const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    const sx = (x) => L + ((x - x0) / ((x1 - x0) || 1)) * (W - L - R), sy = (y) => T + (1 - (y - y0) / ((y1 - y0) || 1)) * (H - T - B);
    const step = Math.max(1, Math.floor(p.length / 800));
    const pts = p.filter((_, i) => i % step === 0 || i === p.length - 1).map((x) => `${sx(Date.parse(x[0])).toFixed(1)},${sy(x[1]).toFixed(1)}`).join(' ');
    const zero = y0 < 0 && y1 > 0 ? `<line x1="${L}" x2="${W - R}" y1="${sy(0)}" y2="${sy(0)}" stroke="var(--line)" stroke-dasharray="3 3"/>` : '';
    const yr0 = new Date(x0).getUTCFullYear(), yr1 = new Date(x1).getUTCFullYear(), every = Math.max(1, Math.ceil((yr1 - yr0 + 1) / 6));
    const ticks = []; for (let y = yr0 + 1; y <= yr1; y += every) ticks.push(y);
    return `<svg viewBox="0 0 ${W} ${H}" class="hchart" role="img">
      <line x1="${L}" x2="${W - R}" y1="${H - B}" y2="${H - B}" stroke="var(--line)"/>${zero}
      ${[y1, (y0 + y1) / 2, y0].map((v) => `<text x="${L - 4}" y="${sy(v) + 4}" text-anchor="end">${fmt(v)}</text>`).join('')}
      ${ticks.map((y) => { const x = sx(Date.UTC(y, 0, 1)); return `<line x1="${x}" x2="${x}" y1="${H - B}" y2="${H - B + 4}" stroke="var(--muted)"/><text x="${x}" y="${H - 4}" text-anchor="middle">${y}</text>`; }).join('')}
      <polyline points="${pts}" fill="none" stroke="var(--accent)" stroke-width="1.6" vector-effect="non-scaling-stroke"/></svg>`;
  }
  async function histPanel(box, r, esc) {
    let h, privateSeries;
    try {
      const country = slug(r.c);
      const receipt = data?.privateHistory?.[country];
      privateSeries = receipt?.keys.includes(r.i);
      h = privateSeries
        ? await window.MacroDeskChartData.loadCountry(country, r.i, receipt.sha)
        : (await loadHist(r.c))[r.i];
    } catch (e) { box.innerHTML = `<span class="muted">History not available yet (${esc(String(e.message || e))}).</span>`; return; }
    if (!h || !h.p || h.p.length < 2) { box.innerHTML = '<span class="muted">No history kept for this line yet.</span>'; return; }
    if (r.d && h.p[h.p.length - 1][0] !== r.d) {
      delete histCache[r.c];
      box.innerHTML = '<span class="muted">History and row dates differ. Reopen to retry.</span>';
      return;
    }
    // A separate refresh can revise the same date. Allow slim.py's two
    // compact precisions and only test public numeric endpoints.
    if (r.c !== 'India' && Number.isFinite(r.v) && !privateSeries) {
      const tail = h.p[h.p.length - 1][1];
      const tolerance = (Math.abs(tail) < 10 ? 0.00005 : 0.005) + Number.EPSILON * Math.max(1, Math.abs(tail));
      if (!Number.isFinite(tail) || Math.abs(tail - r.v) > tolerance) {
        delete histCache[r.c];
        box.innerHTML = '<span class="muted">History and row values differ. Reopen to retry.</span>';
        return;
      }
    }
    const unit = r.u || h.u || '';
    const draw = () => {
      const last = h.p[h.p.length - 1][0], cut = new Date(last + 'T00:00:00Z'); cut.setUTCFullYear(cut.getUTCFullYear() - +histWin);
      const p = h.p.filter((x) => Date.parse(x[0]) > cut.getTime());
      const first = h.p[0][0];
      box.innerHTML = `<div class="hist-tools"><div class="seg">${WINS.map((w) => `<button data-hw="${w}" class="${w === histWin ? 'active' : ''}">${w}y</button>`).join('')}</div>
        <button class="hcsv">Download CSV</button></div>
        ${p.length > 1 ? chartSvg(p) : '<div class="muted">Too few points in this window.</div>'}
        <div class="small muted">${p.length} observations · ${esc(unit)}${r.sj ? ` · publisher's own release from ${esc(ddate(r.sj))}, aggregator before` : ''}${Date.parse(first) > cut.getTime() + 45 * 864e5 ? ` · history starts ${esc(ddate(first))}` : ''}</div>
        <div class="htable"><table><thead><tr><th>Date</th><th>Value</th></tr></thead><tbody>
        ${p.slice().reverse().slice(0, 600).map((x) => `<tr><td>${esc(x[0])}</td><td>${esc(fmt(x[1]))}</td></tr>`).join('')}</tbody></table>
        ${p.length > 600 ? `<div class="small muted">Table shows the latest 600; the CSV has all ${p.length}.</div>` : ''}</div>`;
      box.querySelectorAll('[data-hw]').forEach((b) => (b.onclick = (ev) => { ev.stopPropagation(); histWin = b.dataset.hw; try { localStorage.setItem('md.cty.hwin', histWin); } catch (_) {} draw(); }));
      box.querySelector('.hcsv').onclick = (ev) => {
        ev.stopPropagation();
        const csv = `date,${r.i} (${unit.replace(/[,\r\n"]/g, ' ')})\n` + p.map((x) => `${x[0]},${x[1]}`).join('\n') + '\n';
        const a = document.createElement('a');
        a.href = window.URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
        a.download = `${slug(r.c)}_${r.i}_${histWin}y.csv`; document.body.appendChild(a); a.click(); a.remove();
      };
    };
    draw();
  }

  // ---------- calendar (Astra A30 release and central bank dates; times in SGT, a blank time means the publisher gives a date only) ----------
  let calData = null, calC = 'All', calN = 14;
  try { calC = localStorage.getItem('md.cal.c') || calC; calN = +(localStorage.getItem('md.cal.n') || calN); } catch (_) {}
  const todaySgt = () => new Date(Date.now() + 8 * 3600e3).toISOString().slice(0, 10);
  const upcoming = (e) => e.d >= todaySgt() && (!e.t || Date.parse(e.d + 'T' + e.t + ':00+08:00') > Date.now());
  const daysTo = (d) => Math.round((Date.parse(d + 'T00:00:00Z') - Date.parse(todaySgt() + 'T00:00:00Z')) / 864e5);
  const dayName = (d) => new Date(d + 'T00:00:00Z').toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' });
  const shortEv = (e) => (e.k === 'cb' ? 'policy decision' : e.i.map(i => lbl(displayIndicator({c:e.c, i}))).slice(0, 2).join(', ') + (e.i.length > 2 ? ' +' + (e.i.length - 2) : ''));
  function nowLine(d, e, esc) {
    const parts = e.i.filter((i) => !HIDE.has(i)).slice(0, 3).map((i) => {
      const r = d.rows.find((x) => x.c === e.c && x.i === i);
      if (!r || compo(r.v) != null || typeof r.v !== 'number') return '';
      const p = pctOf(r);
      const warning = warningText(r);
      return `${rowLabel(r)} ${fmt(r.v)} ${shortUnit(r)} (${ddate(r.d)})${warning ? ' · ' + warning : ''}${p == null ? '' : `, ${ord(Math.round(p))} pct`}`;
    }).filter(Boolean);
    return parts.length ? `<div class="now">Last observed · ${esc(parts.join(' · '))}</div>` : '';
  }
  function calendarHtml(d, esc) {
    const t0 = todaySgt();
    const evs = (d.cal || []).filter((e) => upcoming(e) && daysTo(e.d) <= calN && (calC === 'All' || e.c === calC || (calC === 'Central banks' && e.k === 'cb')));
    const tools = `<div class="cal-tools"><select id="calC" aria-label="Calendar country or group">${['All', 'Central banks', ...COUNTRIES].map((c) => `<option${c === calC ? ' selected' : ''}>${esc(c)}</option>`).join('')}</select>
      <div class="seg" id="calN">${[7, 14, 30, 90].map((n) => `<button data-n="${n}" class="${n === calN ? 'active' : ''}">${n}d</button>`).join('')}</div>
      <span class="small muted">${evs.length} events · times SGT · * usual release time, untimed dates local</span></div>`;
    if (!d.cal) return tools + '<div class="card empty">The calendar arrives with the next daily run.</div>';
    if (!evs.length) return tools + '<div class="card empty">Nothing scheduled in this window.</div>';
    const days = [...new Set(evs.map((e) => e.d))];
    return tools + days.map((day) => `<div class="card cal-day"><h3>${esc(dayName(day))}${day === t0 ? ' · today' : daysTo(day) === 1 ? ' · tomorrow' : ''}</h3>
      ${evs.filter((e) => e.d === day).map((e) => `<div class="cal-ev${e.k === 'cb' ? ' cb' : ''}"><span class="t">${esc(e.t || '—')}${e.standard ? '*' : ''}</span><span class="c">${esc(CODE[e.c] || e.c)}</span>
        <span class="e">${e.src ? `<a href="${esc(e.src)}" target="_blank" rel="noopener">${esc(e.ev)}</a>` : esc(e.ev)}${e.per ? ` <span class="muted">(${esc(e.per)})</span>` : ''}</span>
        ${nowLine(d, e, esc)}</div>`).join('')}</div>`).join('');
  }

  let checkedAt = 0, checkedDay = '', failed = false, refreshTimer;
  const refreshMs = 5 * 60e3;
  async function load() {
    if (data && !failed && checkedDay === todaySgt() && Date.now() - checkedAt < refreshMs) return data;
    if (!loading) loading = (window.MacroDeskRead || fetch)(URL, { cache: 'no-cache' }).then((x) => { if (!x.ok) throw new Error(`HTTP ${x.status}`); return x.json(); })
      .then((j) => {
        if (!j || !j.as_of || !Array.isArray(j.rows) || !j.rows.length) throw new Error('Missing country data');
        if (data && (j.as_of < data.as_of || (j.fetch_utc && data.fetch_utc && j.fetch_utc < data.fetch_utc)))
          throw new Error('Older snapshot');
        if (data && (data.as_of !== j.as_of || data.fetch_utc !== j.fetch_utc))
          Object.keys(histCache).forEach((key) => { delete histCache[key]; });
        checkedAt = Date.now();
        checkedDay = todaySgt();
        failed = false;
        calData = j.cal || null;
        return (data = j);
      }).catch((err) => {
        failed = true;
        if (!data) throw err;
        return data;
      }).finally(() => { loading = null; });
    return loading;
  }

  async function render(el, { esc, store, active }) {
    injectStyle();
    const my = ++gen;
    el.innerHTML = '<div class="empty">Loading…</div>';
    let d;
    try { d = await load(); } catch (e) {
      if (my === gen && active()) el.innerHTML = `<div class="empty" role="alert">Could not load Countries. Select the tab again to retry.</div>`;
      return;
    }
    if (my !== gen || !active()) return;
    const attention = window.MacroDeskAttention?.create('countries',() => my === gen && active(),'Indicators');
    let view = 'country', sel = 'United States', ind = 'cpi_yoy';
    try { view = localStorage.getItem('md.cty.view') || view; sel = localStorage.getItem('md.cty.sel') || sel; ind = localStorage.getItem('md.cty.ind') || ind; } catch (_) {}
    const indicators = [...new Set(d.rows.map(displayIndicator))];
    const draw = () => {
      const head = `<div data-attention></div><div class="toolbar"><div class="seg" id="ctyView"><button data-v="country" class="${view === 'country' ? 'active' : ''}">By country</button>
        <button data-v="indicator" class="${view === 'indicator' ? 'active' : ''}">By indicator</button>
        <button data-v="calendar" class="${view === 'calendar' ? 'active' : ''}">Calendar</button></div>
        ${view === 'indicator' ? `<select id="ctyInd" aria-label="Indicator">${BLOCKS.map(([b, n]) => `<optgroup label="${esc(n)}">${indicators.filter((i) => !HIDE.has(i) && d.rows.some((r) => displayIndicator(r) === i && r.b === b))
          .map((i) => `<option value="${esc(i)}"${i === ind ? ' selected' : ''}>${esc(lbl(i))}</option>`).join('')}</optgroup>`).join('')}</select>` : ''}
        <div class="seg" id="ctyWin" title="Percentile window">${WINS.map((w) => `<button data-w="${w}" class="${w === win ? 'active' : ''}">${w}y</button>`).join('')}</div>
        <span class="small muted">as of ${esc(d.as_of)} · ${d.ok} of ${d.total} lines fetched · ${d.rows.filter(sessionWarning).length} daily alerts
        ${failed ? '<span class="lagtag">Refresh failed · cached</span>' : ''}
        ${d.as_of < todaySgt() ? '<span class="lagtag">Older snapshot</span>' : ''}</span></div>`;
      const colHead = (first) => `<div class="cty-head"><div>${first}</div><div>Latest</div><div>Date</div><div>Change · 3m unless dated</div><div>${win}y range</div></div>`;
      let body;
      if (view === 'country') {
        const rows = d.rows.filter((r) => r.c === sel && !HIDE.has(r.i));
        body = `<div class="cty-chips">${COUNTRIES.map((c) => `<button data-c="${esc(c)}" class="${c === sel ? 'on' : ''}" title="${esc(c)}">${esc(CODE[c])}</button>`).join('')}</div>
          <h2 class="sec">${esc(sel)}</h2>` + glanceHtml(rows, esc) + BLOCKS.map(([b, n]) => {
          // Noisy proxies sit at the bottom of their block (owner's ask, 29 Nov: port cargo is not the first thing anyone sees).
          const rs = rows.filter((r) => r.b === b).sort((x, y) => rank(x.i) - rank(y.i));
          if (!rs.length) return '';
          const inner = colHead('Indicator') + rs.map((r) => rowHtml(r, esc, false)).join('');
          return BLOCKS.find((x) => x[0] === b)[2]
            ? `<details class="card cty-block" data-b="${esc(b)}"${openBlocks.has(b) ? ' open' : ''}><summary><h3>${esc(n)}</h3><span class="n">${rs.length} line${rs.length === 1 ? '' : 's'}</span></summary>${inner}</details>`
            : `<div class="card cty-block"><h3>${esc(n)}</h3>${inner}</div>`;
        }).join('');
      } else if (view === 'calendar') {
        body = calendarHtml(d, esc);
      } else {
        const rs = COUNTRIES.map((c) => d.rows.find((r) => r.c === c && displayIndicator(r) === ind)).filter(Boolean);
        const missing = COUNTRIES.filter((c) => !rs.some((r) => r.c === c));
        const title = rs.some(weo) ? lbl(ind.replace(/_(this|next)_year$/, '')) + ' · check each WEO target' : lbl(ind);
        body = `<div class="card cty-block"><h3>${esc(title)}</h3>${colHead('Economy')}${rs.map((r) => rowHtml(r, esc, true)).join('')}
          ${missing.length ? `<p class="note">No row for ${missing.map((c) => esc(CODE[c])).join(', ')}.</p>` : ''}</div>`;
      }
      el.innerHTML = head + body + `<p class="note">Percentile is the latest value's place in its own history over the chosen window (1, 2, 5, 10 or 20 years; shown only when the series covers the whole window, a quarterly series has just 4 points in 1 year, annual series only 5 and 10 years; red at 90th and above, green at 10th and below, whatever the indicator). "kept" means today's fetch failed and the last good value is shown. Daily lags count scheduled sessions before the current Singapore date. A local market may still be open. Tap a line for its source and up to 20 years of history (chart, table, CSV).</p>`;
      el.querySelectorAll('#ctyView button').forEach((b) => (b.onclick = () => { view = b.dataset.v; try { localStorage.setItem('md.cty.view', view); } catch (_) {} draw(); }));
      el.querySelectorAll('#ctyWin button').forEach((b) => (b.onclick = () => { win = b.dataset.w; try { localStorage.setItem('md.cty.win', win); } catch (_) {} draw(); }));
      el.querySelectorAll('.cty-chips button').forEach((b) => (b.onclick = () => { sel = b.dataset.c; try { localStorage.setItem('md.cty.sel', sel); } catch (_) {} draw(); }));
      const cc = el.querySelector('#calC'); if (cc) cc.onchange = () => { calC = cc.value; try { localStorage.setItem('md.cal.c', calC); } catch (_) {} draw(); };
      el.querySelectorAll('#calN button').forEach((b) => (b.onclick = () => { calN = +b.dataset.n; try { localStorage.setItem('md.cal.n', calN); } catch (_) {} draw(); }));
      const s = el.querySelector('#ctyInd'); if (s) s.onchange = () => { ind = s.value; try { localStorage.setItem('md.cty.ind', ind); } catch (_) {} draw(); };
      el.querySelectorAll('details.cty-block').forEach((x) => x.addEventListener('toggle', () => {
        if (x.open) openBlocks.add(x.dataset.b); else openBlocks.delete(x.dataset.b);
        try { localStorage.setItem('md.cty.open', JSON.stringify([...openBlocks])); } catch (_) {}
      }));
      el.querySelectorAll('.cty-row').forEach((row) => (row.tabIndex = 0, row.onclick = (event) => {
        if (event?.target?.closest?.('a')) return;
        const nx = row.nextElementSibling;
        if (nx && nx.classList.contains('cty-more')) { nx.remove(); return; }
        const [c, i] = row.dataset.k.split('|');
        const r = d.rows.find((x) => x.c === c && x.i === i);
        if (!r) return;
        row.insertAdjacentHTML('afterend', moreHtml(r, esc));
        const box = row.nextElementSibling.querySelector('.hist');
        if (box) histPanel(box, r, esc);
      }));
      const item = row => d.rows.find(r => r.c + '|' + r.i === row.id && r.d === row.obs_date && !HIDE.has(r.i));
      attention?.(el.querySelector('[data-attention]'), [{
        built:d.fetch_utc, day:d.as_of, match:item,
        lag:row => failed || Date.now() - Date.parse(d.fetch_utc) > 30*36e5 || sessionWarning(item(row)),
      }], row => {
        const r = item(row);
        view = 'country';
        sel = r.c;
        if (WINS.includes(String(row.x.years))) win = String(row.x.years);
        openBlocks.add(r.b);
        draw();
        window.MacroDeskAttention.reveal([...el.querySelectorAll('.cty-row')].find(x => x.dataset.k === row.id));
      });
    };
    if (wanted) {
      const id = wanted, r = d.rows.find((x) => x.c + '|' + x.i === id);
      wanted = '';
      if (r) {
        view = 'country'; sel = r.c; openBlocks.add(r.b); draw();
        window.MacroDeskAttention?.reveal([...el.querySelectorAll('.cty-row')].find((x) => x.dataset.k === id));
      } else { view = 'calendar'; calC = 'All'; calN = 90; draw(); }
    } else draw();
    if (window.setInterval) {
      window.clearInterval(refreshTimer);
      const timer = refreshTimer = window.setInterval(async () => {
        if (my !== gen || !active()) return window.clearInterval(timer);
        if (document.hidden) return;
        const wasFailed = failed, previous = d;
        const next = await load();
        if (my !== gen || !active()) return;
        if (wasFailed !== failed || previous.as_of !== next.as_of || previous.fetch_utc !== next.fetch_utc ||
            previous.as_of !== todaySgt()) {
          d = next;
          indicators.splice(0, indicators.length, ...new Set(d.rows.map(displayIndicator)));
          draw();
        }
      }, refreshMs);
    }
  }

  // Search: every line and every coming event, and the way to it. The value, its date and any warning are read from the row as the page prints it.
  let wanted = '';
  async function list(esc) {
    const d = await load(), old = failed || d.as_of < todaySgt() ? ` · older snapshot, ${ddate(d.as_of)}` : '', cell = (r) => {
      const t = document.createElement('template'); t.innerHTML = rowHtml(r, esc, false);
      return [...t.content.querySelectorAll('.v,.d,.chg,.lagtag')].map((x) => [...x.childNodes].map((n) => n.textContent.trim()).filter(Boolean).join(' ')).filter(Boolean)
        .concat(t.content.querySelector('.lagtag') ? [] : t.content.querySelector('.stale') ? 'old reading' : t.content.querySelector('.kept') ? 'not refreshed' : []).join(' · ');
    };
    return [...d.rows.filter((r) => !HIDE.has(r.i) && COUNTRIES.includes(r.c)).map((r) => ({ id: r.c + '|' + r.i, d: r.d, from: r.c, words: `${r.c} ${CODE[r.c]} ${rowLabel(r)}`, text: () => `${rowLabel(r)}: ${cell(r)}${old}` })),
      ...(d.cal || []).filter((e) => upcoming(e) && daysTo(e.d) <= 90).map((e) => ({ id: 'calendar', d: e.d, from: `${e.c} · coming up${e.t ? ` ${e.t} SGT` : ''}`, words: `${e.c} ${CODE[e.c] || ''} ${e.ev} calendar`, text: e.ev,
        key: `${e.t || ''}${CODE[e.c] || e.c}${e.ev}${e.per || ''}`.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '').slice(0, 160) }))];
  }
  window.MacroDeskCountries = { render, list, aim: (id) => { wanted = id; } };
})();
