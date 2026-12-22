const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('jsdom');

test('Drivers and flows failures share one alert and clear independently', t => {
  const {window:w} = new JSDOM('<nav id="mainTabs"><button data-tab="drivers">Drivers</button></nav>',
    {runScripts:'outside-only'});
  t.after(() => w.close());
  w.fetch = async () => ({ok:false});
  w.eval(readFileSync(require.resolve('../site/health.js'), 'utf8'));
  const button = w.document.querySelector('button');
  const show = (drivers, flows) => w.MacroDeskHealth.mark({checked_utc:new Date().toISOString(),tabs:[
    {tab:'Flows',status:flows,error:'Missed collection'}, {tab:'Drivers',status:drivers,error:'Missing quotes'}
  ]});
  show('ok','fail');
  assert.equal(button.textContent, 'Drivers ⚠');
  assert.match(button.title, /Missed collection/);
  show('fail','fail');
  assert.match(button.title, /Missing quotes.*Missed collection/);
  show('fail','ok');
  assert.equal(button.textContent, 'Drivers ⚠');
  assert.doesNotMatch(button.title, /Missed collection/);
  show('ok','warn');
  assert.equal(button.textContent, 'Drivers');
  assert.equal(button.title, '');
});

test('A late Moves file marks the Attention button', t => {
  const {window:w} = new JSDOM('<nav id="mainTabs"><button data-tab="attention">Attention</button></nav>',
    {runScripts:'outside-only'});
  t.after(() => w.close());
  w.fetch = async () => ({ok:false});
  w.eval(readFileSync(require.resolve('../site/health.js'), 'utf8'));
  const button = w.document.querySelector('button');
  const show = row => w.MacroDeskHealth.mark({checked_utc:new Date().toISOString(),tabs:[{tab:'Moves',...row}]});
  show({status:'fail', as_of:'2026-12-21', expected:'2026-12-22'});
  assert.equal(button.textContent, 'Attention ⚠');
  assert.match(button.title, /Moves behind or unavailable. Data as of 2026-12-21, due 2026-12-22/);
  show({status:'ok', as_of:'2026-12-22'});
  assert.equal(button.textContent, 'Attention');
});
