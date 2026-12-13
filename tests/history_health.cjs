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
  const mark = (status, stale) => w.MacroDeskHealth.mark({tabs: [{tab:'History', status, stale}]});
  mark('warn', 3);
  assert.match(button.textContent, /⚠ 3 stale/);
  mark('fail', 2);
  assert.match(button.title, /Last count: 2 stale/);
  mark('ok', 0);
  assert.equal(button.textContent, 'History');
});
