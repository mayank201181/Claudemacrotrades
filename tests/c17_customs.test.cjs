const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('jsdom');

const source = readFileSync('site/altdata.js', 'utf8');
const expires = '2026-12-11T08:00+08:00';
const panel = () => ({
  id: 'kr_flash10', kind: 'flash', country: 'KOR', unit: 'USD', name: 'Korea Customs days 1–10',
  as_of: '2026-11-10', max_lag: 31, source: 'Korea Customs', why: 'Only daily is adjusted',
  latest: {
    date: '2026-11-10', previous_date: '2026-10-10', released_at: '2026-11-11T08:00+08:00',
    expires_at: expires, url: 'https://www.customs.go.kr/',
    stats: [
      {label: 'Exports/workday', unit: '% YoY', value: 0, prior: 3.5, change: -3.5},
      {label: 'Semiconductors', unit: '% YoY', value: -2, prior: 1, change: -3},
      {label: 'To China', unit: '% YoY'},
      {label: '<To US>', unit: '% YoY', value: 10, prior: 5, change: 8}
    ]
  }
});

async function render(t, series, built_at = '2026-12-11T06:15+08:00') {
  const w = new JSDOM('<main></main>', {runScripts: 'outside-only'}).window;
  t.after(() => w.close());
  w.Date.now = () => Date.parse(expires) - 1;
  w.eval(source);
  w.fetch = async () => ({ok: true, json: async () => ({series, built_at})});
  const el = w.document.querySelector('main');
  const esc = s => String(s).replaceAll('<', '&lt;').replaceAll('>', '&gt;');
  w.MacroDeskAlt.render(el, {esc, active: () => true});
  await new Promise(resolve => setImmediate(resolve));
  return {w, el};
}

test('C9 matched comparisons, missing and unavailable, then withdraw at the exact cutoff', async t => {
  const {w, el} = await render(t, [panel(), {...panel(), id:'jp_flash20', country:'JPN', name:'Japan Customs', error:'failed'}]);
  assert.match(el.textContent, /No verified pair/);
  const select = el.querySelector('select');
  select.value = 'Korea';
  select.onchange();
  assert.doesNotMatch(el.textContent, /Japan Customs/);
  const rows = [...el.querySelectorAll('section tr')].map(row => [...row.cells].map(c => c.textContent));
  assert.deepEqual(rows, [
    ['USD YoY', '2026-11-10', '2026-10-10', '1m Δ'],
    ['Exports/workday', '0.0%', '+3.5%', '-3.5pp'],
    ['Semiconductors', '-2.0%', '+1.0%', '-3.0pp'],
    ['To China', '—', '—', '—'],
    ['<To US>', '—', '—', '—']
  ]);
  assert.equal(el.querySelector('section a').href, 'https://www.customs.go.kr/');
  assert.equal(el.querySelector('section to'), null);
  w.Date.now = () => Date.parse(expires);
  w.document.dispatchEvent(new w.Event('visibilitychange'));
  assert.match(el.textContent, /STALE by 1 day/);
  assert.doesNotMatch(el.textContent, /Exports\/workday|-3\.5pp/);
});

test('C9 rejects mixed dates and future releases without breaking other rows', async t => {
  const series = [{previous_date: '2026-10-20'}, {released_at: '2026-12-11T07:00+08:00'},
    {released_at: '2027-01-01T00:00+08:00'}, {expires_at: 'bad'}]
    .map(change => ({...panel(), latest: {...panel().latest, ...change}}));
  const {el} = await render(t, series);
  assert.equal((el.textContent.match(/unverified release/g) || []).length, series.length);
  assert.doesNotMatch(el.textContent, /-3\.5pp/);
});
