// Feed seeded synthetic publisher output to the real site clients. No remote requests.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('../../../tests/node_modules/jsdom');
const source = JSON.parse(execFileSync(process.env.PYTHON || 'python', ['-m', 'research.c07.g6.test_digest']));
const scripts = ['lag', 'drivers', 'flows'].map(n => readFileSync(`site/${n}.js`, 'utf8'));
const now = Date.parse(source.drivers.built_at);
const nk = docs => docs.drivers.targets.find(q => q.key === 'NKY');

function start(w, {docs, at}) {
  w.Date.now = () => at;
  w.fetch = async url => ({ok:true, json: async () => url.includes('laggards') ? docs.laggards :
      url.includes('flows-data') ? docs.flows : docs.drivers});
  w.MacroDeskDrivers.render(w.document.querySelector('main'),
    {esc:s=>String(s).replaceAll('<','&lt;'), active:()=>true, store:()=>null});
}
async function replay(t, docs=source, at=now, setup) {
  const w = new JSDOM('<main></main>', {runScripts:'outside-only'}).window;
  t.after(() => w.close());
  for (const script of scripts) w.eval(script);
  setup?.(w);
  start(w, {docs, at});
  await new Promise(resolve=>setImmediate(resolve));
  w.document.querySelector('[data-k="NKY"]').click();
  await new Promise(resolve=>setImmediate(resolve));
  return w.document;
}

test('Tokyo windows, both residuals, peer counts, flips and the matched cash bridge render', async t => {
  const el = await replay(t);
  const [tokyo, frozen] = el.querySelectorAll('.dv-check');
  assert.equal(tokyo.querySelectorAll(':scope table tbody > tr').length, 9 + 4);
  assert.match(tokyo.textContent, /60 common changes.*\d{4}-\d\d-\d\d/);
  assert.ok(tokyo.textContent.includes(nk(source).tokyo.start));
  assert.match(frozen.textContent, /Rolling minus frozen.*pp/);
  assert.ok(frozen.textContent.includes(nk(source).freeze.base));
  assert.match(el.querySelector('#dvLaggards').textContent, /classification changed/);
  assert.equal(el.querySelectorAll('.dv-peer p').length, 3 * source.laggards.rates['1Y'].length);
  const flows = el.querySelector('.eqf-more');
  assert.match(flows.textContent, /Cash Δ.*entrants.*excluded/);
  assert.match(flows.textContent, /1\/3 classes/);
  assert.doesNotMatch(flows.textContent, /EU Core|JP Core|NaN|undefined/);
});

test('comparisons exclude future and unzoned releases while keeping the base report', async t => {
  for (const stamp of [new Date(now+1).toISOString(), new Date(now).toISOString().slice(0,-1)]) {
    const docs = structuredClone(source);
    docs.drivers.built_at = docs.laggards.built_at = docs.flows.generated_utc = stamp;
    const el = await replay(t, docs);
    assert.match(el.querySelector('.dv-detail').textContent, /Tokyo comparison withheld.*Comparison withheld/s);
    assert.equal(el.querySelector('.dv-peer'), null);
    assert.match(el.querySelector('#dvFlows').textContent, /Matched 4w comparison unavailable/);
  }
});

test('active and resumed tabs age in place at the NY close and issuer deadlines', async t => {
  const due = Date.parse(source.flows.origins.Japan.next_due_utc), bell = due - 15*60000;
  const timers = new Map();
  const doc = await replay(t, source, bell-1, w => {
    w.AbortSignal.timeout = () => new w.AbortController().signal;
    w.setTimeout = (fn, ms) => { timers.set(fn, ms); return fn; };
    w.clearTimeout = key => timers.delete(key);
  });
  const w = doc.defaultView, one = s => doc.querySelector(s);
  const details = [...doc.querySelectorAll('.dv-check details, .eqf-more details')];
  details.forEach(d => d.open = true);
  one('[data-weeks="6M"]').click();
  const chart = one('.eqf-plot'), rows = () => one('.eqf-more').textContent;
  const initial = rows();
  const tick = at => { w.Date.now = () => at; for (const fn of [...timers.keys()]) fn(); };
  assert.equal(one('.dv-check .ti-lag'), null);
  assert.equal(Math.min(...timers.values()), 1);
  tick(bell);
  assert.equal(doc.querySelectorAll('.dv-check .ti-lag').length, 2);
  tick(due-1);
  assert.equal(rows(), initial);
  tick(due);
  assert.notEqual(rows(), initial);
  const next = due + 4*86400000;
  w.Date.now = () => next;
  doc.dispatchEvent(new w.Event('visibilitychange'));
  const fresh = await replay(t, source, next);
  for (const sel of ['.dv-detail', '.eqf-more']) assert.equal(one(sel).textContent, fresh.querySelector(sel).textContent);
  assert.ok(details.length === 3 && details.every(d => d.isConnected && d.open));
  assert.equal(one('.eqf-plot'), chart);
  one('main').replaceChildren();
  w.dispatchEvent(new w.Event('focus'));
  assert.equal(timers.size, 0);
});

test('age, mismatched factor order and invalid samples fail visibly', async t => {
  const docs = structuredClone(source);
  nk(docs).freeze.parts.reverse();
  docs.flows.matched_4w.origins.Europe.matched += 1;
  const el = await replay(t, docs, now+10*86400000);
  assert.match(el.querySelector('.dv-check').textContent, /stale by/);
  assert.match(el.querySelector('.dv-detail').textContent, /Comparison withheld/);
  assert.match(el.querySelector('#dvFlows').textContent, /Matched 4w comparison unavailable/);
  assert.match(el.querySelector('#dvLaggards').textContent, /Stale scan/);
  assert.equal(el.querySelector('.dv-peer'), null);
});

test('zero complete classes, sparse peers and mixed session pairs leave the rest visible', async t => {
  const docs = structuredClone(source);
  const eu = docs.flows.matched_4w.origins.Europe;
  eu.matched = 0;
  ++eu.excluded;
  eu.reported_delta = null;
  for (const h of Object.values(docs.laggards.rates['1Y'][0].h)) {
    h.observed = {peers:2, weeks:30, n:50, z:999, changed:true};
    h.without = {reason:'under 3 peers'};
  }
  nk(docs).tokyo.rows[0].prior_last = nk(docs).tokyo.to;
  const el = await replay(t, docs);
  assert.match(el.querySelector('.eqf-more').textContent, /No complete class/);
  assert.match(el.querySelector('.dv-detail').textContent, /Tokyo comparison withheld.*Rolling vs frozen/s);
  assert.doesNotMatch(el.querySelector('.dv-peer').textContent, /999|classification changed/);
});

if (process.env.C07_PHONE) test('expanded comparisons fit at 390 px in each theme', async t => {
  const browser = await require('playwright').chromium.launch();
  t.after(() => browser.close());
  for (const theme of ['light','dark']) {
    const page = await browser.newPage({viewport:{width:390,height:844}});
    await page.setContent(`<html data-theme="${theme}"><body><main></main></body></html>`);
    for (const name of ['style','flows']) await page.addStyleTag({path:`site/${name}.css`});
    for (const content of scripts) await page.addScriptTag({content});
    await page.evaluate(`(${start})(window, ${JSON.stringify({docs:source,at:now})})`);
    await page.locator('[data-k="NKY"]').click();
    await page.locator('.eqf-more').first().waitFor();
    const results = await page.evaluate(() => {
      document.querySelectorAll('details').forEach(n => n.open = true);
      const checks = document.querySelectorAll('.dv-check, .dv-peer, .eqf-more');
      return {width:document.body.scrollWidth, n:checks.length, failed:[...checks].filter(n => {
        const r=n.getBoundingClientRect();
        return !r.width || r.left < 0 || r.right > 390 || n.scrollWidth > n.clientWidth+1;
      }).map(n => n.className)};
    });
    assert.equal(results.width,390);
    assert.ok(results.n >= 11);
    assert.deepEqual(results.failed,[]);
    await page.close();
  }
});

test('Haven fits share dated lag labels, distinguish R37 and withhold future fits', async t => {
  const docs = structuredClone(source);
  const risk = docs.drivers.dollar.risk;
  Object.assign(risk, {hedge60: -.123, hinge60: .345, hinge20: null, hinge60_pct5y: 72});
  const el = await replay(t, docs, now+10*86400000);
  const line = [...el.querySelectorAll('.dv-lines li')].find(li => li.textContent.includes('Haven test'));
  assert.match(line.textContent, /Down days only .*−0.123%.*Full-sample down slope 20d unavailable, \+0.345% .*72nd pct/s);
  assert.ok(line.textContent.includes(risk.to));
  assert.match(line.textContent, /stale by/);
  assert.doesNotMatch(line.textContent, /NaN|undefined|—%/);
  const later = await replay(t, docs, now-1);
  assert.match(later.querySelector('.dv-box').textContent, /Haven test · comparison withheld/);
  for (const key of Object.keys(risk)) if (key.startsWith('hinge')) delete risk[key];
  const legacy = await replay(t, docs);
  assert.match(legacy.querySelector('.dv-box').textContent, /Down days only/);
  assert.doesNotMatch(legacy.querySelector('.dv-box').textContent, /Full-sample/);
});
