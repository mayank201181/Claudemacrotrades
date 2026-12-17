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
