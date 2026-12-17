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
