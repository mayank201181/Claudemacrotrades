// Offline DOM checks. The legacy receipt also exercises the existing workflow-name mapping.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {createRequire} = require('node:module');
const {JSDOM} = createRequire(require.resolve('../../tests/package.json'))('jsdom');

const seed = String(20261216);
const now = Date.UTC(+seed.slice(0,4), +seed.slice(4,6) - 1, +seed.slice(6), 12);
const checked_utc = new Date(now).toISOString();
const names = ['Drivers', 'Flows', 'History', 'Technicals', 'Technicals 4H', 'Trend', 'Seasonality', 'Analogs'];
const receipt = () => ({checked_utc, monitored:names, tabs:names.map(tab => ({tab, status:'ok'}))});

function setup(t) {
  const source = name => readFileSync(require.resolve('../../site/' + name), 'utf8');
  const {window:w} = new JSDOM(source('index.html'), {runScripts:'outside-only'});
  t.after(() => w.close());
  w.Date.now = () => now;
  w.fetch = async () => ({ok:true, json:receipt});
  w.eval(source('health.js'));
  const button = key => w.document.querySelector('#mainTabs [data-tab=' + key + ']');
  const warned = key => button(key).textContent.includes('⚠');
  return {w, ...w.MacroDeskHealth, button, warned};
}

test('Missing, expired, unreadable and future checks differ from a healthy publication', async t => {
  const {w,mark,load,button,warned} = setup(t);
  await new Promise(setImmediate);
  assert.equal(warned('history'), false);
  for (const d of [null, {}, {tabs:receipt().tabs}, {...receipt(), checked_utc:'bad'},
    ...[-3,1].map(n => ({...receipt(), checked_utc:new Date(now + n * 36e5).toISOString()}))]) {
    mark(d);
    assert.ok(warned('history'));
    assert.match(button('history').title, /unknown/);
  }
  for (const fail of [async () => ({ok:false}), async () => {throw Error();},
                       async () => ({ok:true,json:() => {throw Error();}})]) {
    mark(receipt());
    w.fetch = fail;
    await load();
    assert.ok(warned('history'));
    assert.ok(warned('analogs'));
  }
  for (const tab of ['History','Flows','Technicals 4H','Seasonality','Analogs']) {
    mark({...receipt(), tabs:receipt().tabs.filter(x => x.tab !== tab)});
    assert.ok(warned(({Flows:'drivers','Technicals 4H':'trend'})[tab] || tab.toLowerCase()));
  }
  mark(receipt());
  assert.equal(warned('history'), false);
});

test('Failure and recovery on each shared button remain independent', t => {
  const {mark,warned,button} = setup(t);
  const d = receipt();
  d.tabs[3].status = 'warn';
  d.failing_jobs = ['technicals.yml: last run failure at ' + checked_utc];
  mark(d);
  assert.ok(warned('technicals') && !warned('trend'));
  assert.match(button('technicals').title, /last run failed/);
  d.failing_jobs = [];
  d.tabs[4].status = 'fail';
  mark(d);
  assert.ok(warned('technicals') && warned('trend'));
  d.tabs[4].status = 'ok';
  d.tabs[1].status = 'fail';
  d.tabs[1].repair = 'flows.yml';
  for (const [result,utc] of [['cap reached',checked_utc], ['skipped',checked_utc], ['dispatched','earlier'],
                               ['dispatched',checked_utc]]) {
    d.repairs = [{workflow:'flows.yml', result, utc}];
    mark(d);
    assert.ok(warned('drivers') && !warned('technicals') && !warned('trend'));
    assert.equal(button('drivers').title.includes('dispatched'), result === 'dispatched' && utc === checked_utc);
  }
  d.tabs[1].status = 'ok';
  mark(d);
  assert.equal(button('drivers').textContent, 'Drivers');
});

test('late CSS or a new warning brings the active History button fully into view', t => {
  const {w,button,mark} = setup(t);
  w.eval(readFileSync(require.resolve('../../site/history.js'),'utf8'));
  const history = button('history'), strip = history.parentElement;
  history.hidden = false;
  history.classList.add('active');
  Object.defineProperties(strip, {clientWidth:{value:390},scrollWidth:{value:680}});
  strip.getBoundingClientRect = () => ({left:0,right:390});
  history.getBoundingClientRect = () => ({left:335-strip.scrollLeft,right:420-strip.scrollLeft});
  const css = w.document.querySelector('link[href="./history.css"]');
  css.onload();
  assert.ok(history.getBoundingClientRect().right <= 390);
  strip.scrollLeft = 0;
  mark(null);
  assert.ok(history.getBoundingClientRect().right <= 390);
  strip.scrollLeft = 0;
  mark(null);
  assert.equal(strip.scrollLeft, 0); // unchanged receipt does not move a manual scroll
  history.classList.remove('active');
  const analogs = button('analogs');
  analogs.hidden = false;
  analogs.classList.add('active');
  analogs.getBoundingClientRect = history.getBoundingClientRect;
  delete w.MacroDeskHistory;
  mark(receipt());
  assert.ok(analogs.getBoundingClientRect().right <= 390);
});
