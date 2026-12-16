// Pass CHECKOUT. Use the same public C06_CACHE as periods.py.
const { resolve } = require('node:path');
const { readFileSync } = require('node:fs');
const { JSDOM } = require('node:module').createRequire(resolve('tests/package.json'))('jsdom');
const root = resolve(process.env.C06_CACHE, 'seasonality');
const dom = new JSDOM('<main></main>', { runScripts:'outside-only' });
const w = dom.window;
const el = w.document.querySelector('main');
const read = name => JSON.parse(readFileSync(resolve(root, name)));
const {series} = read('meta.json');
w.fetch = async url => ({ok:true,json:async () => read(new URL(url).pathname.split('/seasonality-data/')[1])});
w.eval(readFileSync(resolve(process.argv[2],'site/seasonality.js'),'utf8'));
const settled = () => new Promise(resolve => setImmediate(resolve));
async function run() {
  w.MacroDeskSeasonality.render(el,{esc:String,active:()=>true});
  await settled();
  el.querySelector('[data-k=group] [data-v=All]').click();
  await settled();
  const output = {};
  for (const view of ['briefing','upcoming']) {
    if (view !== 'briefing') {
      el.querySelector('[data-view=upcoming]').click();
      await settled();
    }
    const button = el.querySelector('[data-k=med] button.active');
    const ids = new Set([...el.querySelectorAll('[data-sid]')].map(x=>x.dataset.sid));
    const units = {};
    for (const row of series) {
      if (ids.has(row.id)) units[row.unit] = (units[row.unit] || 0) + 1;
    }
    output[view] = {label:button.textContent, filtered:units};
  }
  console.log(JSON.stringify(output, null, 2));
}
run().finally(() => w.close());
