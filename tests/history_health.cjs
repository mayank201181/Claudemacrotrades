// Counts only. This test also works before the private History tab has been added.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('jsdom');
test('Health count distinguishes stale series and a failed run', t => {
  const html = '<nav id="mainTabs"><button data-tab="history">History</button></nav>';
  const {window:w} = new JSDOM(html, {runScripts:'outside-only'});
  t.after(() => w.close());
  const $ = s => w.document.querySelector(s);
  w.fetch = async () => ({ok:false});
  w.eval(readFileSync(require.resolve('../site/health.js'), 'utf8'));
  const button = $('#mainTabs [data-tab=history]');
  const mark = (status, stale) => w.MacroDeskHealth.mark({checked_utc:new Date().toISOString(), tabs: [{tab:'History', status, stale}]});
  mark('warn', 3);
  assert.equal(button.textContent, 'History');
  assert.match(button.title, /3 stale/);
  mark('fail', 2);
  assert.match(button.title, /Last count: 2 stale/);
  assert.equal(button.textContent, 'History ⚠');
  mark('ok', 0);
  assert.equal(button.textContent, 'History');
});

test('History warning counts each affected series once and lists only approved sources', async t => {
  const html = '<nav id="mainTabs"><button data-tab="history">History</button></nav>';
  const {window:w} = new JSDOM(html, {runScripts:'outside-only'});
  t.after(() => w.close());
  const button = w.document.querySelector('button');
  const requests = [];
  const current = {tab:'History', status:'warn', stale:3, failed:3, affected:5,
    top_sources:{investing:3, boe:1, dtcc_vol:1}};
  w.fetch = async url => {
    requests.push(url);
    return {ok:true, json:async () => ({checked_utc:new Date().toISOString(), tabs:[current]})};
  };
  w.eval(readFileSync(require.resolve('../site/health.js'), 'utf8'));
  await new Promise(setImmediate);
  assert.equal(requests.length, 1);
  assert.match(requests[0], /health-data\/health\.json\?/);
  assert.equal(button.textContent, 'History');
  assert.equal(button.style.color, '');
  assert.match(button.title, /5 affected/);
  assert.match(button.title, /3 stale · 3 failed/);
  assert.match(button.title, /Investing\.com \(3\), Bank of England \(1\), DTCC FX volatility \(1\)/);

  const show = values => w.MacroDeskHealth.mark({checked_utc:new Date().toISOString(), tabs:[{tab:'History', status:'warn', ...values}]});
  show({stale:0, failed:1, affected:1, top_sources:{rbnz:1, private:1, constructor:1, eia:'private'}});
  assert.equal(button.textContent, 'History');
  assert.match(button.title, /1 failed/);
  assert.match(button.title, /RBNZ \(1\)/);
  assert.doesNotMatch(button.title, /private|constructor|Investing/);
  show({stale:3, failed:2});
  assert.equal(button.textContent, 'History');
  assert.match(button.title, /3 stale · 2 failed/);
  assert.doesNotMatch(button.title, /Top sources/);
  show({status:'ok', stale:0, failed:0, affected:0, top_sources:{}});
  assert.equal(button.textContent, 'History');
  assert.doesNotMatch(button.title, /failed|Top sources/);
});
