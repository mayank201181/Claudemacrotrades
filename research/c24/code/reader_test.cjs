// Optional offline rendering test. Node 24 and Playwright, no external traffic.
const {chromium} = require('playwright');
const path = require('node:path');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const os = require('node:os');

async function check() {
  const browser = await chromium.launch({
    headless:true, executablePath:process.env.C24_CHROMIUM || '/usr/bin/chromium'
  });
  try {
    const doc = fs.readFileSync(path.join(__dirname,'..','reader.html'),'utf8');
    const dir = process.env.C24_WORK || os.tmpdir();
    const failures = [];
    for (const width of [1360,390]) {
      const page = await browser.newPage({viewport:{width,height:860},acceptDownloads:true,offline:true});
      page.on('pageerror', e => failures.push(e.message));
      await page.route('**/*', route => route.abort());
      await page.setContent(doc);
      assert.equal(await page.locator('#asset').inputValue(),'SPX');
      assert.equal(await page.locator('#asset option').count(),57);
      const click = selector => page.locator(selector).first().click({timeout:5000});
      const fits = async () => {
        assert.equal(await page.evaluate(()=>document.body.scrollWidth<=innerWidth),true);
        assert.ok(await page.locator('#body tr:not([hidden])').count());
        assert.doesNotMatch(await page.locator('table').innerText(),/undefined|NaN|null/);
      };
      await fits();
      await page.screenshot({path:path.join(dir,'reader-'+width+'.png')});
      await click('#body button');
      assert.equal(await page.locator('#body tr.expanded:visible').count(),1);
      await click('[data-h="5"]');
      await page.selectOption('#asset','USDJPY');
      await fits();
      await click('[data-mode="event"]');
      await page.selectOption('#asset','payrolls');
      await click('[data-h="1"]');
      await page.fill('#filter','US10Y');
      assert.equal(await page.locator('#body tr:not([hidden])').count(),1);
      await fits();
      await click('[data-mode="price"]');
      assert.equal(await page.locator('[data-h="5"]').isDisabled(),true);
      await page.fill('#filter','Fed');
      await fits();
      await click('#body button');
      const evidence = await page.locator('#body tr.expanded:visible').innerText();
      assert.match(evidence,/Double costs/);
      assert.match(evidence,/22 dates have a 9.1% hit rate/);
      assert.match(evidence,/Grade D on that change/);
      assert.doesNotMatch(evidence,/NaN|undefined|null/);
      const wait = page.waitForEvent('download',{timeout:8000});
      await click('#export');
      const download = await wait;
      const file = await download.path();
      const text = fs.readFileSync(file,'utf8');
      assert.ok(text.includes('"Fed"') && text.includes('"Long net"'));
      assert.equal(text.trim().split('\n').length,2);
      await page.selectOption('#asset','US10Y / MOVE');
      await page.selectOption('#period','early');
      await click('[data-h="3"]');
      await fits();
      await click('[data-mode="today"]');
      assert.equal(await page.locator('#body tr:not([hidden])').count(),56);
      await fits();
      assert.equal(await page.locator('#body tr').filter({hasText:'Window ended'}).count(),2);
      await page.screenshot({path:path.join(dir,'outlook-'+width+'.png')});
      await page.close();
    }
    assert.deepEqual(failures,[]);
    console.log('Both screen sizes passed all offline reader checks.');
  } finally {
    await browser.close();
  }
}
check().catch(e => { console.error(e); process.exitCode=1; });
