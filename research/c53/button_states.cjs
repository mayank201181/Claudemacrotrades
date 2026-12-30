// Edge states outside the regular tab walk, always in a fresh, intercepted context.
const {open,browse,save,failures}=require('./button_lab.cjs');
const {inspect}=require('./button_routes.cjs');
const cases=['spaces','spaces-keyed','access-write-stale','visitor-double',
  ...['visitor','visitors','access-list'].flatMap(which=>failures.map(mode=>which+'-'+mode)),
  'access-write-accepted','share-expired','share-empty','share-denied','share-remembered','share-bare','history-bare','session-refresh'];
async function scenario(browser,width,step){
  const owner=step.startsWith('access-')||step.startsWith('visitors-');
  const visit=step.startsWith('visitor-'), delay=step.endsWith('-hold');
  const share=step.startsWith('share-'),bare=step.endsWith('-bare');
  const view=visit||step==='spaces'?'countries':step==='spaces-keyed'?'trades':bare?step.split('-')[0]==='history'?'history':'analogs':
    share?step==='share-denied'?'themes':'all':'';
  const start=owner?'countries':step==='share-remembered'?'debates':'';
  const fault=(f,a,calls,state)=>{
    if((owner||visit)&&f==='countries-data/countries.json')return {as_of:'2026-12-24',fetch_utc:'2026-12-24T00:01:00Z',rows:[],cal:[],ok:0,total:0};
    if(f==='dash_country_visitors'&&step.startsWith('visitors-'))return step.slice(9);
    if(f==='dash_country_visit'&&visit)return step==='visitor-double'?'hold':step.slice(8);
    if(f==='dash_trade_access_list'&&step.startsWith('access-list-'))return step.split('-')[2];
    if(f==='dash_trade_access_set'&&step==='access-write-stale')return 'empty';
    if(f==='dash_share_all'&&a.p_fn==='dash_index'&&step!=='share-remembered')return step.split('-')[1];
    if(f==='dash_share_index'&&step==='share-denied')return 'denied';
    if(f==='token'&&step==='session-refresh')return 'wrong';
  };
  const signed=owner||bare||step==='session-refresh';
  const app=await open(browser,width,{start,signed,fault,clock:delay,bundle:!!process.env.BUNDLE,expired:step==='session-refresh',view:view?'?view='+view+(signed||view==='countries'?'':'&k=demo'):''});
  const {p,calls,errors}=app,visible=s=>p.locator(s).first().waitFor({state:'visible'});
  async function entry(input,value,form){
    await visible(input);await p.fill(input,value);
    await p.locator(form+' button').press('Enter');
    await app.settle(180);
  }
  try{
    let repeat;
    if(step==='visitor-double'){
      await visible('#visitorName');await p.fill('#visitorName','Demo only');
      repeat=await p.evaluate(()=>{
        const button=document.querySelector('#nameForm button');
        button.click();
        if(button.disabled)return 'disabled after first';
        if(!button.getClientRects().length)return 'hidden after first';
        button.click();
        return 'twice';
      });
    }else if(visit)await entry('#visitorName','Demo only','#nameForm');
    if(step.startsWith('spaces'))await entry('#visitorName','   ','#nameForm');
    if(share&&!bare){
      await entry('#visitorName','Demo only','#nameForm');
      if(view==='all')await entry('#visitorCode','ABCDEFGH','#codeForm');
    }
    if(step.startsWith('access-write')){
      const sel='[data-to=revoked]';
      await visible(sel);await p.locator(sel).first().press('Enter');
    }
    if(step==='session-refresh')await visible('#login');
    if(step==='share-remembered')await p.waitForFunction(()=>document.querySelector('[data-tab=debates]').hidden);
    if(bare)await visible('[data-tab="'+view+'"].active');
    await app.settle(350);
    if(delay){await p.waitForTimeout(350);await p.clock.fastForward(31000);await app.settle(110)}
    if(owner){
      await p.waitForTimeout(350);
      await p.locator('#visitorsBox').scrollIntoViewIfNeeded().catch(()=>{});
    }
    const info=await p.evaluate(()=>{
      const seen=s=>!!document.querySelector(s)?.getClientRects().length;
      return {screens:['#app','#login','#nameGate','#codeGate'].filter(seen),active:document.querySelector('[data-tab].active')?.dataset.tab,
        text:document.body.innerText.replace(/\s+/g,' ').slice(0,320),main:document.querySelector('main').innerText.slice(0,120),
        owner:document.querySelector('#visitorsBox').innerText.slice(-240),ownerAction:document.querySelector('[data-acc="0"]')?.innerText,
        name:document.querySelector('#nameMsg')?.innerText, alert:document.querySelector('#visitorsBox [role=alert]')?.innerText};
    });
    const controls=await p.evaluate(inspect,{scope:owner?'#visitorsBox':'body'});
    if(width===390)await app.capture(step+'-'+width);
    return {step,width,controls,calls:calls.map(x=>x.fn),errors,repeat,...info};
  }finally{await app.close()}
}
(async()=>{
  const browser=await browse(),data=[];
  try{
    for(const step of cases)for(const width of [390,1280]){
      if(!new RegExp(process.env.ONLY||'.').test(step+'-'+width))continue;
      let row;try{row=await scenario(browser,width,step)}catch(e){row={step,width,failure:e.message.slice(0,200)}}
      data.push(row);save((process.env.RUN||'states')+'.json',data);
      console.log(step,width,row.failure||row.name||row.alert||row.ownerAction||row.main?.slice(0,75)||row.text?.slice(0,75),row.errors);
    }
  }finally{await browser.close()}
})()
