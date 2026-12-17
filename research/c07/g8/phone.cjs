// Run after spot.py --render. Local public replay only, with the real styles.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require('playwright');

(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({viewport:{width:390, height:844}});
    const errors = [];
    page.on('pageerror', err => errors.push(err.message));
    for (const [file, name, tab] of [['altdata','alt','MacroDeskAlt'], ['asiaflows','asiaflows','MacroDeskAsiaFlows']]) {
      await page.setContent('<main></main>');
      await page.addStyleTag({path:'site/style.css'});
      await page.addScriptTag({path:'site/'+file+'.js'});
      const data = JSON.parse(fs.readFileSync(process.argv[2]+'/'+name+'.json'));
      if (name === 'alt') {
        // Exercise a separate archival revision fixture without seeding the publisher.
        const replay = JSON.parse(fs.readFileSync(process.argv[2]+'/replay.json'));
        data.comparisons.releases.rows[1] = replay.pair;
        Object.assign(data.comparisons.releases.archive,replay.archive);
      }
      await page.evaluate(({tab,data}) => {
        window.fetch = async () => ({ok:true, json:async()=>data});
        window[tab].render(document.querySelector('main'), {esc: s => {
          const span = document.createElement('span');
          span.textContent = String(s); return span.innerHTML;
        }, active: () => true});
      }, {tab,data});
      assert.equal(await page.locator('tr.click').count(), data.series.length);
      if (name === 'alt') {
        await page.locator('summary').filter({hasText:'PortWatch · Red Sea'}).click();
        await page.locator('summary').filter({hasText:'US release order'}).click();
        for (const s of await page.locator('details.card details.small > summary').all()) await s.click();
        const text = await page.locator('main').innerText();
        for (const title of ['distinct prior days', 'coverage break unresolved', 'transits', 'World', 'WEI shares',
                             'BLS private payroll index','baseline','US postings','latest versions','r as observed']) assert.ok(text.includes(title), title);
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth),390);
        await page.selectOption('#altCountry', 'US');
        assert.equal(await page.locator('summary').filter({hasText:'PortWatch'}).count(),0);
      } else {
        await page.locator('[data-id=tw_foreign]').click();
        const pse = data.series.find(p=>p.id==='ph_foreign')?.cash_share;
        if (pse) await page.locator('[data-id=ph_foreign]').click();
        const text = await page.locator('main').innerText();
        if (pse) assert.ok(text.includes('turnover · PHP') && text.includes('blocks and odd lots'));
        for (const title of ['KRX + NXT', 'TWSE', 'FMTQIK', 'turnover · TWD', 'turnover · KRW']) assert.ok(text.includes(title), title);
      }
      assert.doesNotMatch(await page.locator('main').innerText(), /NaN|undefined|Infinity/);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth),390);
      assert.deepEqual(errors,[]);
      console.log(name, '390px PASS',data.series.length);
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
