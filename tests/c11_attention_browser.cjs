// Offline, no dashboard session. Pass directories containing <tab>/ publications,
// <tab>/attention.json (and any rebuilt tab files), and an output outside the checkout.
// node tests/c11_attention_browser.cjs PUBLIC EDITIONS OUTPUT [tab ...]
'use strict';
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const { existsSync, mkdirSync, readFileSync } = require('node:fs');
const path = require('node:path');
const [base, editions, out, ...tabs] = process.argv.slice(2);
const site = path.join(__dirname,'..','site');
const modules = {cftc:'Cftc', trend:'Trend', technicals:'Technicals', countries:'Countries', analogs:'Analogs'};
const file = (tab, name) => {
  const own = path.join(editions,tab,name);
  return existsSync(own) ? own : path.join(base,tab,name);
};
const rows = tab => JSON.parse(readFileSync(file(tab,'attention.json'))).rows;

async function run(browser, tab, width) {
  const phone = width <= 680;
  const p = await browser.newPage({viewport:{width,height:phone?844:960},isMobile:phone,hasTouch:phone,
    colorScheme:width===320?'dark':'light',timezoneId:'Asia/Singapore'});
  p.setDefaultTimeout(8000);
  const errors = [], reads = new Set();
  p.on('pageerror',e=>errors.push(e.message));
  await p.route('**/*', route => {
    const req = route.request(), url = new URL(req.url()), h = req.headers();
    if (url.origin === 'https://desk.invalid') return route.fulfill({contentType:'text/html',
      body:'<meta name="viewport" content="width=device-width,initial-scale=1"><main id="scoresBody"></main>'});
    const m = /^\/mayank201181\/Claudemacrotrades\/([a-z0-9-]+)-data\/([\w./-]+\.json)$/.exec(url.pathname);
    if (url.origin !== 'https://raw.githubusercontent.com' || !m ||
        !(m[1]===tab || m[1]==='technicals-h4' && ['trend','technicals'].includes(tab)) || m[2].includes('..')) {
      errors.push('unexpected request');
      return route.abort();
    }
    if (m[2] === 'attention.json') {
      if (h.referer || h.authorization || h.cookie || url.searchParams.has('k')) errors.push('non-public request');
      reads.add(m[1]);
    }
    const target = file(m[1],m[2]);
    return existsSync(target) ? route.fulfill({path:target,headers:{'access-control-allow-origin':'*'}}) : route.abort();
  });
  await p.goto('https://desk.invalid/');
  for (const f of ['style.css','analogs.css']) await p.addStyleTag({path:path.join(site,f)});
  for (const f of new Set(['lag','cftc','attention-strip',tab])) await p.addScriptTag({path:path.join(site,f+'.js')});
  await p.evaluate(name => {
    const state = new Map();
    const esc = s => String(s??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
    return window['MacroDesk'+name].render(document.querySelector('main'), {
      active:()=>true, esc, rpc:async()=>({}), store:(k,v)=>v===undefined?state.get(k):state.set(k,v),
    });
  }, modules[tab]);
  const strip = p.locator('.at-strip');
  const docs = tab==='technicals' ? [tab,'technicals-h4'] : [tab];
  const inputs = docs.flatMap(rows);
  const n = Math.min(10,new Set(inputs.map(r=>r.id)).size);
  await strip.waitFor({state:'visible'});
  if (tab==='technicals') await p.waitForFunction(()=>/4H/.test(document.querySelector('.at-info').textContent));
  assert.deepEqual(reads,new Set(docs));
  assert.deepEqual(errors,[]);
  const visible = p.locator('.at-row:visible');
  assert.equal(await visible.count(),phone?Math.min(5,n):n,tab);
  const checkWidth = async () => {
    const defects = await strip.evaluate(box=>[box,...box.querySelectorAll('*')].filter(e =>
      e.clientWidth && (e.scrollWidth>e.clientWidth+1 || e.getBoundingClientRect().right>innerWidth+1))
      .map(e=>e.className));
    assert.deepEqual(defects,[],tab+' '+width+'px');
  };
  await checkWidth();
  await strip.screenshot({path:path.join(out,tab+'-'+width+'.png')});
  if (n>5) {
    await p.locator('.at-more').click();
    assert.equal(await visible.count(),phone?n:5);
    if (!phone) await p.locator('.at-more').click();
    await checkWidth();
  }
  if (!n) return p.close();
  const pick = async locator => {
    const label = await locator.locator('.at-label').textContent();
    const row = inputs.find(r=>r.label===label);
    assert.ok(row);
    await locator.click();
    return row;
  };
  const selected = await pick(visible.first());
  if (tab==='cftc') {
    await p.locator('tr.at-target').waitFor();
    assert.equal(await p.locator('tr.at-target').getAttribute('data-id'), selected.id);
    assert.ok(await p.locator('tr.detail').count());
  } else if (tab==='trend') {
    assert.equal(await p.locator('tr.at-target .tl-name').getAttribute('data-full'),selected.id);
  } else if (tab==='countries') {
    assert.equal(await p.locator('.cty-row.at-target').getAttribute('data-k'),selected.id);
  } else if (tab==='analogs') {
    await p.locator('.ag-stage .ag-svg').waitFor();
    assert.equal(await p.locator('.ag-picker > select').inputValue(),selected.id);
    for (const key of ['win','method','forward']) {
      assert.equal(await p.locator('[data-set='+key+'][aria-pressed=true]').getAttribute('data-value'),selected.x[key]);
    }
  } else {
    const check = async r => {
      if (r.x.frame==='H4') {
        await p.locator('[data-block=overview] .at-target').waitFor();
        if (await p.locator('.ti-overview').count()) {
          assert.equal(await p.locator('.at-target [data-open]').getAttribute('data-open'),r.id);
        }
      } else {
        await p.locator('[data-card-title]').waitFor();
        assert.equal(await p.locator('[data-picker]').inputValue(),r.id);
      }
    };
    await check(selected);
    const labels = await visible.locator('.at-label').allTextContents();
    const other = labels.findIndex(s=>inputs.some(r=>r.label===s && (r.x.frame==='H4')!==(selected.x.frame==='H4')));
    if (other>=0) await check(await pick(visible.nth(other)));
  }
  assert.deepEqual(errors,[]);
  console.log(tab,width+'px',n+' rows, '+await p.locator('.at-stale').count()+' stale, jump verified');
  await p.close();
}

(async () => {
  mkdirSync(out,{recursive:true});
  const browser = await chromium.launch({headless:true});
  try {
    for (const tab of tabs.length ? tabs : Object.keys(modules))
      for (const width of [390,1280,320]) await run(browser,tab,width);
  } finally { await browser.close(); }
})().catch(err=>{ console.error(err); process.exitCode=1; });
