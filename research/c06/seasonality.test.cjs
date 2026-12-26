// Run at repository root with node --test research/c06/seasonality.test.cjs.
const test = require('node:test');
const assert = require('node:assert/strict');
const { createHash, webcrypto } = require('node:crypto');
const { readFileSync } = require('node:fs');
const { resolve } = require('node:path');
const { JSDOM } = require('node:module').createRequire(resolve('tests/package.json'))('jsdom');
const seed = String(20261216);
const at = new Date(Date.UTC(+seed.slice(0, 4), +seed.slice(4, 6) - 1, +seed.slice(6)));
const stamp = offset => new Date(+at + offset * 86400000).toISOString().slice(0, 10);

function fixture(t) {
  const dom = new JSDOM('<main></main>', { runScripts: 'outside-only' });
  const w = dom.window, el = w.document.querySelector('main');
  t.after(() => w.close());
  w.TextDecoder = TextDecoder;
  Object.defineProperty(w.crypto, 'subtle', {value: webcrypto.subtle});
  const id = 'ABCDEF';
  const series = {id, name:id, unit:'%', group:'FX', scale:100, status:'mismatch', last:stamp(-1), first:stamp(-1500), years:4};
  const meta = {asof: stamp(0), generated:at.toISOString(), entries:[stamp(0)], horizons:[5], lookbacks:[3],
    hits:[100], meds:[0.2], series:[series], bt_sessions:252, groups:[{name:'FX', count:1}]};
  const years = Array.from({length:4}, (_, i) => at.getUTCFullYear() - i - 1);
  const rows = n => Object.fromEntries(years.map(y => [y, Array(n).fill(20)]));
  const files = {
    'meta.json':meta, 'upcoming.json':{[id]:[[[20,20,20]]]}, 'bt.json':{[id]:[2,3,0]},
    'calendar_fx.json':{[id]:{m:rows(12), w:{}}},
    'deep/abcdef.json':{id, asof:meta.asof, years, paths:rows(52), windows:[[0,0,0,0]], months:rows(12)}
  };
  const calls = [];
  w.fetch = async url => {
    const name = new URL(url).pathname.split('/seasonality-data/')[1];
    calls.push(name);
    return new Response(JSON.stringify(files[name]), {status:files[name] ? 200 : 503});
  };
  w.eval(readFileSync('site/seasonality.js', 'utf8'));
  const render = async () => {
    w.MacroDeskSeasonality.render(el, {esc:String, active:() => true});
    // Briefing is a subtab. A failed refresh can show an edition warning before the subtabs.
    await until(() => el.querySelector('[data-view=briefing]') || el.textContent.includes('edition changed'));
    el.querySelector('[data-view=briefing]:not(.active)')?.click();
  };
  const until = async fn => {
    for (let j=0; j<100; j++) {
      if (fn()) return;
      await new Promise(resolve => setTimeout(resolve, 5));
    }
    assert.fail('UI did not settle: ' + el.textContent.slice(-250));
  };
  return {el, calls, render, files, meta, until, ...w.MacroDeskSeasonality._test};
}

test('returning re-reads data, mixed editions fail closed and refresh recovers', async t => {
  const {el, calls, render, files, meta, until} = fixture(t);
  await render();
  await until(() => el.textContent.includes('2/3'));
  assert.match(el.textContent, /source mismatch/);
  assert.match(el.textContent, /1d behind/);
  meta.sha256 = Object.fromEntries(['upcoming.json', 'bt.json'].map(k =>
    [k, createHash('sha256').update(JSON.stringify(files[k])).digest('hex')]));
  const good = files['upcoming.json'];
  files['upcoming.json'] = {};
  await render();
  await until(() => el.textContent.includes('edition changed'));
  assert.equal(el.querySelector('table'), null);
  files['upcoming.json'] = good;
  el.querySelector('[data-ss-refresh]').click();
  await until(() => el.textContent.includes('2/3'));
  assert.equal(calls.filter(n => n==='meta.json').length, 3);
});

test('a month-only scan survives absent weeks and short paths say how many years', async t => {
  const {el, render, until, luck} = fixture(t);
  await render();
  await until(() => el.textContent.includes('2/3'));
  el.querySelector('[data-view=align]').click();
  el.querySelector('[data-k=period] [data-v=m]').click();
  await until(() => el.textContent.includes('1 aligned of 1'));
  assert.match(el.textContent, /source mismatch/);
  el.querySelector('[data-sid]').click();
  await until(() => el.textContent.includes('4Y average'));
  assert.doesNotMatch(el.textContent, /20Y average/);
  assert.equal(luck(0,20), 1);
  assert.equal(luck(5,5), 2/32);
});

test('a failed subview does not leave a perpetual pending state', async t => {
  const {el, render, files, until} = fixture(t);
  delete files['bt.json'];
  await render();
  await until(() => el.textContent.includes('Walk-forward unavailable'));
  el.querySelector('[data-view=analogs]').click();
  await until(() => el.textContent.includes('Analogs unavailable'));
});

test('global FX holiday is not an overdue session at 20:00 NY', t => {
  const {dueClose} = fixture(t);
  const jan1 = new Date(Date.UTC(at.getUTCFullYear(), 0, 1));
  const before = dueClose(new Date(+jan1 + 3600000)).toISOString();
  const after = dueClose(new Date(+jan1 + 25*3600000)).toISOString();
  assert.equal(before, after);
  assert.ok(dueClose(new Date(+at + 25*3600000)) > dueClose(new Date(+at + 25*3600000 - 1)));
});

test('both scanners show the actual cut for points and pips', async t => {
  const {el, render, files, meta, until} = fixture(t);
  const grid = meta.meds[0];
  for (const unit of ['pts', 'pips']) {
    const series = {...meta.series[0], id:unit, unit};
    meta.series.push(series);
    files['upcoming.json'][unit] = [[[grid * series.scale, grid * series.scale, grid * series.scale]]];
    files['bt.json'][unit] = files['bt.json'][meta.series[0].id];
  }
  await render();
  for (const view of ['briefing', 'upcoming']) {
    if (view === 'upcoming') el.querySelector('[data-view=upcoming]').click();
    await until(() => el.querySelector('[data-sid=pips]'));
    assert.ok(el.querySelector('[data-sid=pts]'));
    const label = el.querySelector('[data-k=med] button').textContent;
    assert.ok(label.includes(grid + ' pts/pips'));
    assert.ok(label.includes(grid + '%'));
    assert.ok(label.includes(grid * 10 + ' bp'));
  }
});
