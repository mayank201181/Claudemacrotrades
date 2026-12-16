// node --test research/c06/g7_tabs.cjs
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const {JSDOM} = require('../../tests/node_modules/jsdom');

function setup(iso='2026-12-16T20:31Z') {
  const {window:w} = new JSDOM('<main></main>', {runScripts:'outside-only'});
  w.Date.now = () => Date.parse(iso);
  w.eval(fs.readFileSync('site/cftc.js','utf8'));
  w.eval(fs.readFileSync('site/positioning.js','utf8'));
  return w;
}

test('15:30 New York and holiday moves, stale clock starts with the first missed release', () => {
  const status = setup().MacroDeskCftc.freshness;
  assert.equal(status('2026-12-08').state, 'late');
  assert.equal(status('2026-12-08', new Date('2026-12-20T12:00Z')).state, 'stale');
  assert.equal(status('2026-12-08', new Date('2026-12-23T21:00Z')).days, 7);
  assert.equal(status('2027-03-15', new Date('2027-03-17T19:30Z')).exp, '2027-03-15');
  assert.equal(status('2027-06-14', new Date('2027-06-18T21:00Z')).state, 'ok');
  assert.equal(status('2027-06-14', new Date('2027-06-21T19:30Z')).state, 'late');
  assert.equal(status('2027-11-08', new Date('2027-11-12T21:00Z')).state, 'ok');
  assert.equal(status('2027-12-27', new Date('2027-12-31T21:00Z')).state, 'ok');
  assert.equal(status('2026-12-99').state, 'unverified');
});

const flush = () => new Promise(resolve => setImmediate(resolve));
const dependencies = {esc: String, active: () => true, store: () => null};
const sample = (date, net) => {
  const g = Object.fromEntries(['lev','am','dealer','nc','cm'].map(k => [k,{net,p3y:95,fz:3}]));
  const r = {key:'UNIT', name:'Synthetic', code:'T', asset:'FX', report:'tff', d:date, oi:500, g};
  return {meta:{generated:date+'T21:00Z',report_date:date,source:'synthetic'},rows:[r]};
};
const series = (date,net) => ({UNIT:{d:['2026-12-01',date],oi:[400,500],
  ...Object.fromEntries(['lev','am','dealer','nc','cm'].map(k => [k,[1,net]]))}});
async function table(fetch) {
  const w = setup(), el = w.document.querySelector('main');
  w.fetch = async url => ({ok:true,json:async()=>fetch(url.includes('hist.json'))});
  const render = () => w.MacroDeskCftc.render(el, dependencies);
  render(); await flush();
  return {el, w, render, click: async sel => {el.querySelector(sel).click(); await flush();}};
}
test('missing current category, sparse spans and lagging markets cannot make the summary', async () => {
  const latest = sample('2026-12-14',4);
  const r = latest.rows[0];
  r.g.nc.net = null; // tolerate older files with a prior percentile
  r.spans = {'3y':{reports:156,weeks:260}};
  const older = sample('2026-12-08',5).rows[0];
  older.key = 'LAG';
  latest.rows.push(older);
  const {el} = await table(() => latest);
  assert.deepEqual([...el.querySelectorAll('.stat .v')].slice(1).map(x=>x.textContent),['0','0','0']);
  assert.match(el.textContent,/156 reports in 260 weeks/);
  assert.match(el.textContent,/Incomplete groups/);
  assert.match(el.querySelector('tr[data-id=UNIT]').textContent,/2026-12-14/);
});
test('Refresh requests a new chart and a late response cannot poison the replacement', async () => {
  let finish, count = 0;
  const {el,click} = await table(history => !history ? sample('2026-12-14',4)
    : ++count === 1 ? new Promise(done=>{ finish=done; }) : series('2026-12-14',4));
  await click('tr.click');
  await click('#cfRefresh');
  assert.ok(el.querySelector('svg[role=img]'));
  finish(series('2026-12-08',1)); await flush();
  await click('#cfO button');
  assert.ok(el.querySelector('svg[role=img]'));
  assert.equal(count,2);
});
test('same-date revision or different chart date fails closed', async () => {
  for (const date of ['2026-12-08','2026-12-14']) {
    const {el,click} = await table(history => history ? series(date,1) : sample('2026-12-14',4));
    await click('tr.click');
    assert.match(el.textContent,/Table and history differ/);
    assert.equal(el.querySelector('svg[role=img]'),null);
  }
});
test('automatic cache expiry reloads the expanded chart', async () => {
  let count = 0;
  const {el,click,render,w} = await table(history => history ? series('2026-12-14',++count) : sample('2026-12-14',count+1));
  await click('tr.click');
  const future = w.Date.now() + 31*60000;
  w.Date.now = () => future;
  render(); await flush();
  assert.equal(count,2);
  assert.ok(el.querySelector('svg[role=img]'));
});
