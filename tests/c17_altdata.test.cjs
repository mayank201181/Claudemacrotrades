const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('jsdom');

test('nominal trade uses % YoY, preserves amount changes, level ranks and WEI pp', async t => {
  const w = new JSDOM('<main></main>', {runScripts: 'outside-only'}).window;
  t.after(() => w.close());
  w.eval(readFileSync('site/altdata.js', 'utf8'));
  const ids = ['kr_exp10', 'kr_imp10', 'kr_exp20', 'kr_imp20', 'tw_orders', 'wei', 'indeed_us'];
  const as_of = '2024-02-29';
  const series = ids.map((id, i) => ({
    id, name: id, kind: 'level', unit: 'US$ million', as_of, max_lag: 1, country: 'KOR',
    latest: {date: as_of, yoy: [.125, -.125, 0, null, .2, .4, .5][i], pct: 92, chg: 9,
      yoy_date: '2023-02-28', value: 90, yoy_diff: 10, vs_base: i === 6 ? .3 : null}
  }));
  series.push({id: 'jet', name: 'Jet', kind: 'weekly', country: 'US', as_of, max_lag: 1,
    latest: {date: as_of, week_comp: '2023-03-02', wk_yoy: -.1}});
  w.fetch = async () => ({ok: true, json: async () => ({built_at: as_of, series})});
  const el = w.document.querySelector('main');
  w.MacroDeskAlt.render(el, {esc: String, active: () => true});
  await new Promise(resolve => setImmediate(resolve));
  const row = id => el.querySelector('tr[data-id="' + id + '"]');
  assert.deepEqual(ids.map(id => row(id).cells[2].textContent),
    ['+12.5%', '-12.5%', '0.0%', '—', '+20.0%', '+10.00 pp', '+50.0%']);
  for (const id of ids.slice(0, 5)) {
    assert.match(row(id).cells[1].textContent, /STALE by/);
    assert.equal(row(id).cells[3].textContent, '92');
    assert.equal(row(id).cells[4].textContent, '+9.00 US$ million');
  }
  row('tw_orders').click();
  assert.match(el.querySelector('.detail').textContent, /YoY \+20.0%.*2023-02-28/);
  row('jet').click();
  assert.match(el.textContent, /-10.0% YoY vs week ending 2023-03-02/);
});
