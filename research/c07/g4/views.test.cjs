const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {JSDOM} = require('jsdom');

async function view(t, fields) {
  const dom = new JSDOM('<main></main>', {runScripts: 'outside-only', url: 'https://test.invalid/'});
  t.after(() => dom.window.close());
  const w = dom.window, el = w.document.querySelector('main');
  const row = {c: 'United Kingdom', i: 'bank_lending_survey', b: 'money_banking', d: '2025-06-30',
    v: 7, u: '%', st: 'ok', f: 'quarterly', ...fields};
  w.localStorage.setItem('md.cty.sel', row.c);
  w.fetch = async () => ({ok: true, json: async () => ({as_of: row.d, rows: [row]})});
  w.eval(fs.readFileSync('site/countries.js', 'utf8'));
  const esc = str => String(str).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('"', '&quot;');
  await w.MacroDeskCountries.render(el, {esc, active: () => true});
  return el.querySelector('.cty-context');
}

test('BoE evidence, transport and publication clocks stay separate', async t => {
  const panel = await view(t, {st: 'retained', survey: {quarter: '2025-Q2', published: '2025-07-08',
    due: '2025-10-02', transport: '2025-11-20T05:12:00+00:00', concept_warning: true,
    link: 'https://test.invalid/archive.xlsx'}});
  assert.match(panel.textContent, /2025-Q2.*2025-07-08.*2025-10-02.*2025-11-20 05:12 UTC/);
  assert.match(panel.textContent, /overdue.*concept changed/);
  assert.equal(panel.querySelector('a').href, 'https://test.invalid/archive.xlsx');
});

test('Fiscal definitions and sparse samples remain visible', async t => {
  const fiscal = await view(t, {b: 'fiscal_detail', i: 'imf_budget_balance_this_year', v: -5,
    fiscal_pair: {year: 2025, following: -4, pp: 1, basis: 'WEO reference year'}});
  assert.match(fiscal.textContent, /2025 → 2026.*-5.00 → -4.00% GDP.*\+1.00 pp/);
  assert.match(fiscal.ownerDocument.body.textContent, /IMF comparisons unavailable · WEO debt/);
  const debt = await view(t, {i: 'government_debt_average_maturity', u: 'years',
    profile: {issue: '2025-04-30', previous: '2024-10-31', prior: 8, current: 7, peer: null, table: 'A23', n: 2}});
  assert.match(debt.textContent, /-1.00 years.*median —, n=2/);
  const rate = await view(t, {rate_context: {basis: 'monthly mean', date: '2025-05-31', bp: -35}});
  assert.match(rate.textContent, /monthly mean.*-35.00 bp vs 2025-05-31/);
});

test('daily interbank labels and small fiscal changes retain their definitions', async t => {
  const rate = await view(t, {i:'interbank_3m', c:'Malaysia', f:'daily', rate_context:{basis:'daily transaction'}});
  assert.match(rate.textContent,/daily transaction/);
  assert.doesNotMatch(rate.ownerDocument.body.textContent,/Interbank 3m \(monthly avg\)/);
  const pair = await view(t, {i:'imf_government_debt_this_year', v:101.202,
    fiscal_pair:{year:2025, following:101.2, pp:-.002, basis:'WEO reference year'}});
  assert.match(pair.textContent,/101.202 → 101.20% GDP · -0.002 pp/);
});

test('Decision and previous release are separate from the dated fixing', async t => {
  const decision = {instrument: '<b>Target midpoint</b>', date: '2025-06-04', link: 'https://test.invalid/fed',
    local: '14:00 EDT', kind: 'release', sgt: '2025-06-05 02:00', basis: 'daily', observed: '2025-06-03',
    prior_link: 'javascript:alert(1)', previous: '2025-05-07', prior: 4.125, rate: 3.875, bp: -25, fixing: 4.125};
  const panel = await view(t, {i: 'policy_rate', b: 'policy', decision});
  assert.match(panel.textContent, /3.875% · -25 bp.*previous 4.125%.*14:00 EDT.*05 02:00 SGT/);
  assert.match(panel.textContent, /effective date unverified.*daily observation 4.125% on 2025-06-03/);
  assert.equal(panel.querySelectorAll('a').length, 1);
  assert.equal(panel.querySelector('b'), null);
});

test('A reported schedule, actual news time and unknown official time remain distinct', async t => {
  const decision = {instrument:'Test',date:'2025-03-06',rate:3,prior:3,previous:'2025-01-09',bp:0,
    basis:'daily',observed:'2025-03-06',fixing:3,reference_kind:'usual release ≈',reference_local:'09:30 Seoul',
    reference_sgt:'2025-03-06 08:30',reference_url:'https://test.invalid/schedule',
    news_local:'09:31:04 KST',news_sgt:'2025-03-06 08:31:04',news_link:'https://test.invalid/wire'};
  const panel = await view(t, {i:'policy_rate',b:'policy',decision});
  assert.match(panel.textContent,/Official time unverified.*usual release ≈ 09:30 Seoul.*08:30 SGT.*news report.*08:31:04 SGT/);
  assert.equal(panel.querySelector('a[href$="/schedule"]').textContent,'usual release ≈ 09:30 Seoul / 2025-03-06 08:30 SGT');
  assert.match(panel.querySelector('a[href$="/wire"]').textContent,/^news report/);
});

test('Dated notices make the reported prior, revised prior and public forecast distinct', async t => {
  const notice = {issuer: 'Public office', measure: 'cash earnings', unit: '% y/y', period: '2025-08-31',
    released: '2025-10-08', kind: 'posted', local: '09:00 JST', sgt: '2025-10-08 08:00', value: 2.1,
    status: 'preliminary', previous: '2025-07-31', prior: 3, prior_date: '2025-09-08', prior_status: 'preliminary',
    revision_date: '2025-09-24', revision_status: 'final', revised: 2.8};
  const plain = await view(t, {i: 'wages', b: 'labour', notice});
  assert.match(plain.textContent, /2025-08-31 preliminary 2.1.*09:00 JST.*prior 3 .*final 2.8 on 2025-09-24/);
  assert.doesNotMatch(plain.textContent, /forecast|cutoff|consensus/);
  const withPoll = await view(t, {i: 'wages', b: 'labour', notice: {...notice, forecast_source: 'Poll',
    forecast: 0, cutoff: '2025-10-07T22:00', forecast_link: 'https://test.invalid/poll'}});
  assert.match(withPoll.textContent, /Poll 0 % y\/y · cutoff 2025-10-07 22:00 local/);
  assert.match(withPoll.textContent, /actual less forecast \+2.10 pp/);
  assert.equal(withPoll.querySelector('a').href, 'https://test.invalid/poll');
  const comparison = {forecast_source:'Calendar', value:-1, forecast:1, unit:'% m/m SA',
    cutoff:'2025-10-07', forecast_link:'https://test.invalid/other'};
  const distinct = await view(t, {i:'wages', b:'labour', notice:{...notice, value:123, unit:'CAD mn SA', comparison}});
  assert.match(distinct.textContent, /123 CAD mn SA.*Same release · -1 % m\/m SA vs Calendar 1 % m\/m SA/);
  assert.match(distinct.textContent, /2025-10-07 \(date only\) · actual less forecast -2.00 pp/);
  assert.doesNotMatch(distinct.textContent, /Calendar 1 CAD|122.00/);
});
