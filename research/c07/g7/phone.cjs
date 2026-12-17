// node research/c07/g7/phone.cjs /path/to/spot-output [screenshot-folder]
const {chromium} = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const [dir, images] = process.argv.slice(2);
const data = JSON.parse(fs.readFileSync(path.join(dir,'cftc.json')));

async function test(browser,colorScheme) {
  const page = await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true,colorScheme});
  const errors = [];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',r=>r.abort());
  await page.setContent('<meta name="viewport" content="width=device-width, initial-scale=1"><main style="padding:12px"></main>');
  await page.addStyleTag({path:'site/style.css'});
  for (const module of ['cftc','positioning']) await page.addScriptTag({path:'site/'+module+'.js'});
  await page.evaluate(doc=>{
    Date.now = ()=>Date.parse(doc.meta.generated);
    window.fetch = async ()=>({ok:true,json:async()=>doc});
    const prefs = new Map();
    window.MacroDeskCftc.render(document.querySelector('main'),
      {active:()=>true,store:(k,v)=>v?prefs.set(k,v):prefs.get(k),esc:String});
  },data);
  const verify = async (sel,name) => {
    const item = page.locator(sel).first();
    await item.evaluate(n=>n.scrollIntoView({block:'start'}));
    const bad = await page.evaluate(sel=>document.documentElement.scrollWidth > 390 ||
      [...document.querySelectorAll(sel)].some(n=>{
        const box = n.getBoundingClientRect();
        return !box.width || box.x<0 || box.right>390 || n.scrollWidth>n.clientWidth+1 ||
          /undefined|NaN|Invalid Date/.test(n.innerText);
      }),sel);
    assert.equal(bad,false,name);
    if (images) await page.screenshot({path:path.join(images,colorScheme+'-'+name+'.png')});
  };
  for (const id of ['cf-legs','cf-ranks','cf-pair']) {
    await page.click('#'+id+' summary');
    await verify('#'+id+' article',id);
    await page.click('#'+id+' summary');
  }
  await page.evaluate(()=>{
    Date.now = ()=>Date.parse('2026-12-15T23:00Z');
    const d='2026-12-08', label='USDJPY';
    const common={id:'fixture',label:'CFTC synthetic',rates:false,px_lbl:label};
    const row={...common,market:'FX_USDJPY',asset:'JPY',kind:'spec',d,v:2,f:'W'};
    const h={...common,pts:[[d,2]],px:[[d,100],['2026-12-14',101],['2026-12-15',98]]};
    window.MacroDeskPositioning.render(document.querySelector('main'),{esc:String,store:()=>null,active:()=>true,
      rpc:async name=>name==='dash_positioning'?{asof:new Date(Date.now()).toISOString(),rows:[row]}:h});
  });
  await page.click('tr[data-series]');
  await page.locator('.cf-timing').getByText(/First → latest/).waitFor();
  await verify('.cf-timing','bridge');
  assert.deepEqual(errors,[]);
  await page.close();
  console.log(colorScheme, '4 panels, 390px');
}

(async()=>{
  const browser = await chromium.launch(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{});
  try { for (const theme of ['light','dark']) await test(browser,theme); }
  finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
