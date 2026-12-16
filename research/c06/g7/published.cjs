// Render a public table supplied on stdin, with no other requests allowed.
const fs=require('node:fs'), path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require(require.resolve('playwright',{paths:[path.resolve('tests')]}));
const doc=JSON.parse(fs.readFileSync(0,'utf8'));
async function check(browser,theme){
  const page=await browser.newPage({viewport:{width:390,height:844},colorScheme:theme,isMobile:true,hasTouch:true});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.name));
  await page.route('**/*',r=>r.abort());
  await page.setContent('<meta name="viewport" content="width=device-width,initial-scale=1"><main></main>');
  await page.addStyleTag({content:fs.readFileSync('site/style.css','utf8')});
  await page.addScriptTag({content:fs.readFileSync('site/cftc.js','utf8')});
  const result=await page.evaluate(async doc=>{
    const storage={}, root=document.querySelector('main');
    window.fetch=async()=>({ok:true,json:async()=>doc});
    Date.now=()=>Date.parse(doc.meta.generated);
    const esc=x=>{const n=document.createElement('div');n.textContent=x;return n.innerHTML;};
    const deps={esc,store:(k,v)=>v===undefined?storage[k]:storage[k]=v,active:()=>true};
    window.MacroDeskCftc.render(root,deps);
    await new Promise(r=>setTimeout(r,0));
    const map=new Map(doc.rows.map(r=>[r.key,r]));
    const lagging=new Set(doc.meta.lagging);
    const n={groups:0,dated:0,older:0,missingDates:0,sparse:0,bad:0,width:0};
    for(const k of [...root.querySelectorAll('#cfS button')].map(b=>b.dataset.v)){
      root.querySelector('#cfS button[data-v="'+k+'"]').click();n.groups++;
      for(const row of root.querySelectorAll('tr[data-id]')){
        const id=row.dataset.id,d=map.get(id).d;
        const text=row.cells[0].textContent;
        if(!text.includes(d))n.missingDates++;
        else if(lagging.has(id)&&text.includes('as of '+d))n.older++;
        else if(d===doc.meta.report_date)n.dated++;
        if(text.includes('Sparse'))n.sparse++;
      }
      n.bad+=Number(/NaN|undefined|Invalid Date|Infinity/.test(root.textContent));
      n.width=Math.max(n.width,document.documentElement.scrollWidth);
    }
    return n;
  },doc);
  await page.close();
  assert.deepEqual(errors,[]);
  assert.equal(result.groups,5);
  assert.equal(result.missingDates+result.bad,0);
  assert.equal(result.dated+result.older,result.groups*doc.rows.length);
  assert.equal(result.older,result.groups*doc.meta.lagging.length);
  assert.equal(result.width,390);
  return result;
}
(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    const light=await check(browser,'light'),dark=await check(browser,'dark');
    assert.deepEqual(light,dark);
    console.log(JSON.stringify({themes:2,per_theme:light}));
  }finally{await browser.close();}
})();
