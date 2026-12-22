// Offline checks. Optional --layout <directory> renders the same generated observations in Chromium.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('jsdom');
const code = fs.readFileSync('site/asiaflows.js', 'utf8');
const day = 86400000;
const seed = String(20261219);
const fri = Date.parse(seed.slice(0,4) + '-' + seed.slice(4,6) + '-' + seed.slice(6)) - day;
const iso = t => new Date(t).toISOString();
const date = t => iso(t).slice(0, 10);
const mon = fri + 3 * day;
const due = mon + 7 * 3600000;
const built = due - 60000;

function item(id, stamp, utcHour, values) {
  return { id, status:'current', as_of:date(stamp), expected:date(stamp), compared_to:date(stamp - 7 * day),
    available_at:iso(fri + utcHour * 3600000), expires_at:iso(mon + utcHour * 3600000),
    metrics:Object.fromEntries(Object.entries(values).map(([k,value]) => [k,{value,change:value-1}])) };
}

function panel(country, id, name, last, context) {
  return { country, id, name, last, context, freq:'daily', as_of:date(fri), expected:date(fri), overdue:0,
    fx_sign:1, ccy:({Taiwan:'TWD',India:'INR','Hong Kong':'HKD'})[country], pct_last:46, n_short:5, sum_short:345,
    pct_short:51, sum_mid:-234, pct_mid:21, sum_long:-172, pct_long:34, read:'Generated cash-flow comparison.' };
}

function payload() {
  return {built_at:iso(built),series:[
    panel('Taiwan','tw_foreign','Foreigners on the TWSE',-35,[item('tx',fri,7,{contracts:-123456})]),
    panel('Hong Kong','hk_southbound','Mainland investment in HK stocks (southbound)',10,[
      item('hk_balance',fri,11,{hkd_bn:82.125}),item('hibor_sofr',fri-day,13,{bp:-50.5}),
      item('hibor_sofrai',fri,13,{bp:0})]),
    panel('India','in_fpi_equity','FPI into Indian equity',-611,[item('in_equity',fri,13,{secondary:-1234,primary:623})]),
    panel('India','in_fpi_debt','FPI into Indian debt',-18,[item('in_debt',fri,13,{far:77,general:-95,vrr:0})]),
  ]};
}

async function clockTest() {
  const dom = new JSDOM('<main></main>', {runScripts:'outside-only',pretendToBeVisual:true});
  const w = dom.window, root = w.document.querySelector('main');
  let now = built, next;
  const data = payload();
  w.Date.now = () => now;
  w.setTimeout = (fn, delay) => { next = {fn, delay}; };
  w.fetch = async () => ({ok:true,json:async()=>data});
  w.eval(code);
  const text = key => root.querySelector('[data-context="' + key + '"]').textContent;
  const redraw = () => w.dispatchEvent(new w.Event('pageshow'));
  try {
    w.MacroDeskAsiaFlows.render(root,{esc:String,active:()=>true});
    await new Promise(resolve=>setImmediate(resolve));
    assert.equal(root.querySelectorAll('[data-context]').length,6);
    assert.match(text('tx'),/-123,456/);
    assert.match(text('tx'),/-123,457/);
    assert.match(text('in_debt'),/VRR0\.00/);
    assert.match(text('in_equity'),/Primary & others/);
    assert.ok(text('hibor_sofr').includes(date(fri-day)) && text('hibor_sofrai').includes(date(fri)));
    assert.equal(next.delay,60000);
    now = due;
    next.fn();
    // Past the cutoff the dated numbers stay under a STALE line that names the print due.
    assert.ok(text('tx').includes('STALE · '+date(fri)+' · newer print due') && text('tx').includes('123,456'));
    assert.match(text('hk_balance'),/82\.125/);
    now = mon + 11 * 3600000;
    w.document.dispatchEvent(new w.Event('visibilitychange'));
    assert.ok(text('hk_balance').includes('STALE') && text('hk_balance').includes('82.125'));
    assert.match(text('hibor_sofr'),/-50\.50/);
    now = mon + 13 * 3600000;
    redraw();
    assert.equal(root.querySelectorAll('[data-context] .asf-notice').length,6);
    now = built - 1;
    redraw();
    assert.ok(!root.querySelector('.asf-context dd'));
    now = built;
    data.series[0].context[0].compared_to = '<img src=x>';
    data.series[1].context[1].metrics.bp.change = null;
    data.series[2].last = 7;
    delete data.series[3].context[0].metrics.vrr;
    redraw();
    assert.ok(!root.querySelector('.asf-context img'));
    for (const id of ['tx','hibor_sofr','in_equity','in_debt']) {
      assert.ok(!root.querySelector('[data-context="' + id + '"] dd'));
    }
    data.series.forEach(p => delete p.context);
    redraw();
    assert.ok(!root.querySelector('.asf-context') && root.querySelectorAll('.tablewrap').length === 3);
    console.log('Asia context expiry, resume, same-day matching and legacy document PASS');
  } finally { w.close(); }
}

async function layout(folder) {
  const browser = await require('playwright').chromium.launch({headless:true});
  try {
    for (const width of [320,390,1100]) {
      const page = await browser.newPage({viewport:{width,height:1000},colorScheme:width === 390 ? 'dark' : 'light'});
      await page.setContent('<main><div id="scoresBody"></div></main>');
      await page.addStyleTag({path:'site/style.css'});
      await page.evaluate(({data,built}) => {
        Date.now = () => built;
        data.errors = ['fx_KRW', 'fx_TWD', 'fx_HKD', 'fx_INR', 'fx_PHP', 'fx_JPY', 'fx_VND'];
        window.fetch = async () => ({ok:true,json:async()=>data});
      }, {data:payload(),built});
      await page.addScriptTag({content:code});
      await page.evaluate(() => {
        window.MacroDeskAsiaFlows.render(document.querySelector('#scoresBody'), {esc:String, active:()=>true});
      });
      await page.waitForSelector('[data-context] dd');
      assert.deepEqual(await page.evaluate(() => ({
        count:document.querySelectorAll('[data-context]').length,
        pageOverflow:document.documentElement.scrollWidth > innerWidth,
        overflows:[...document.querySelectorAll('.asf-context, .asf-context *')]
          .filter(el => el.scrollWidth > el.clientWidth+1 && el.clientWidth > 0).map(el => el.tagName),
      })), {count:6,pageOverflow:false,overflows:[]});
      await page.screenshot({path:path.join(folder,'context-' + width + '.png'),fullPage:true});
      await page.close();
    }
    console.log('Asia context at 320, 390 and 1100 px PASS');
  } finally { await browser.close(); }
}

(async () => {
  await clockTest();
  if (process.argv[2] === '--layout') await layout(process.argv[3]);
})().catch(e => {console.error(e);process.exitCode=1;});
