// Pass CHECKOUT. Test isolated scanner controls with the same offline C06_CACHE as periods.py.
const { resolve } = require('node:path');
const { readFileSync } = require('node:fs');
const { chromium } = require('playwright');
const site = resolve(process.argv[2], 'site');
const read = name => readFileSync(resolve(process.env.C06_CACHE, 'seasonality', name));
const {series} = JSON.parse(read('meta.json'));
const viewport = {width:390, height:844};

async function run() {
  const browser = await chromium.launch({headless:true});
  try {
    const page = await browser.newPage({viewport});
    await page.route('**/*', route => {
      const name = new URL(route.request().url()).pathname.split('/seasonality-data/')[1];
      if (!['meta.json','upcoming.json','bt.json'].includes(name)) return route.abort();
      return route.fulfill({contentType:'application/json', body:read(name), headers:{'Access-Control-Allow-Origin':'*'}});
    });
    await page.setContent('<main></main>');
    await page.addStyleTag({path:resolve(site, 'style.css')});
    await page.addScriptTag({path:resolve(site, 'seasonality.js')});
    await page.evaluate(() => window.MacroDeskSeasonality.render(document.querySelector('main'),
      {esc:String,active:()=>true}));
    await page.locator('[data-k=group] [data-v=All]').click();
    const output = {width:viewport.width};
    for (const view of ['briefing','upcoming']) {
      if (view !== 'briefing') await page.locator('[data-view=upcoming]').click();
      await page.locator('[data-sid]').first().waitFor();
      const button = page.locator('[data-k=med] button.active');
      const ids = new Set(await page.locator('[data-sid]').evaluateAll(nodes=>nodes.map(x=>x.dataset.sid)));
      const units = {};
      for (const row of series) if (ids.has(row.id)) units[row.unit] = (units[row.unit] || 0) + 1;
      output[view] = {label:await button.textContent(), filtered:units,
        cut_buttons_outside_phone:await page.locator('[data-k=med] button').evaluateAll(nodes => nodes.filter(el => {
          const rect = el.getBoundingClientRect();
          return rect.left < 0 || rect.right > window.innerWidth;
        }).length)};
    }
    console.log(JSON.stringify(output, null, 2));
  } finally {
    await browser.close();
  }
}
run();
