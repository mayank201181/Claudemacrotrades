// Optional activation sweep. Repeat stable controls while they are visible. Do not follow links,
// resubmit access changes or leave the desk. Forward navigation follows the original walk.
const fs=require('node:fs'),path=require('node:path');
const {inspect}=require('./button_routes.cjs'),{out}=require('./button_lab.cjs');
module.exports=function exercise(width,app,presses){
  const baseline=JSON.parse(fs.readFileSync(path.join(out,'walk-'+width+'-ok.json')));
  const pathKeys=new Set(baseline.results.map(x=>x.key));
  const done=new Set();
  // One optional last pass prioritises controls never reached by either width's
  // activation sweep. Leave the initial delegated row intact for a cached retry.
  if(process.env.REMAIN){
    for(const label of ['walk','press','revisit'])for(const w of [390,1280]){
      const file=path.join(out,label+'-'+w+'-ok.json');
      if(!fs.existsSync(file))continue;
      const prev=JSON.parse(fs.readFileSync(file));
      for(const event of prev.results)if(event.key)done.add(event.key);
      for(const event of prev.presses||[])done.add(event.ref);
    }
  }
  const excluded=x=>x.tag==='a'||x.id==='signout'||x.tag==='form'||x.id==='searchBtn'||
    x.origin.startsWith('index.html:118:')||x.origin.startsWith('search.js:')||
    x.data.some(([k])=>['acc','tab','group','tcReload','hit','tabGo','gtGo','own','go','deskAsset'].includes(k));
  const priority=x=>x.tag==='summary'?1:x.tag==='th'||x.data.some(([k])=>/sort/i.test(k))?2:
    ['tr','span','div','b'].includes(x.tag)?4:['select','input'].includes(x.tag)?5:3;
  async function byKeyboard(x){
    const ref=x.branch,p=app.p;
    const key=x.tag==='select'?'ArrowDown':x.tag==='input'?(['checkbox','radio'].includes(x.type)?'Space':''): 'Enter';
    if(!key||x.keyboard!=='yes')return;
    const ready=await p.evaluate(inspect,{ref,action:'arm'});
    if(ready!==true)return;
    await p.keyboard.press(key);
    const first=await p.evaluate(()=>{
      const {el,events,changed,selected}=window.c53stroke;
      window.c53stroke.changed=false;
      const repeat=!el.isConnected?'redrawn':el.matches(':disabled')?'disabled':
        !el.getClientRects().length?'hidden':document.activeElement===el?'enabled':'focus changed';
      return {keyEvents:events,selected,repeat,changed};
    });
    if(first.repeat==='enabled')await p.keyboard.press(key);
    const second=await p.evaluate(()=>{
      const s=window.c53stroke;
      s.watch.disconnect();
      for(const type of ['click','change'])s.el.removeEventListener(type,s.action);
      delete window.c53stroke;
      return {changed2:s.changed,keyTotal:s.events};
    });
    return {focused:true,keyPressed:key,...first,...second};
  }
  return async function measure(rows,tab,step){
    if(process.env.REMAIN&&tab==='technicals'&&step==='open')return;
    for(const x of rows.sort((a,b)=>priority(a)-priority(b))){
      const ref=x.branch;
      // Isolate stable controls that another step can remove from the screen.
      // Only the observed tab's own controls are eligible. In particular,
      // data-group also identifies the top-level navigation.
      if(process.env.FOCUSED){
        const data=Object.fromEntries(x.data);
        const eligible=(tab==='vol'&&x.origin==='vol.js:63:1'&&data.tableId==='cross')||
          (tab==='technicals'&&x.origin==='technicals.js:286:1'&&data.group)||
          (['podcast','substack'].includes(tab)&&x.origin==='source-lists.js:28:1'&&data.gtJump)||
          (tab==='movers'&&x.origin.includes('moves-history.js:265'));
        if(process.env.FOCUSED==='local'){
          const target=/^(?:analogs-multi\.js:(?:148|163|167|195|333)|hybrid\.js:(?:64|65|100|211)|asiaflows\.js:86|vol\.js:32|technicals\.js:(?:635|679)|seasonality\.js:301):/.test(x.origin);
          if(!target||!['button','input','select'].includes(x.tag))continue;
        }else if(!eligible||x.tag!=='button')continue;
      }
      // A fully expanded episode list can contain hundreds of instances of the
      // same date-to-chart handler. The first pass already tested that family.
      if(process.env.REMAIN&&x.origin.split(',')[2]==='asiaflows-history.js:299')continue;
      if(x.disabled||done.has(ref)||(!process.env.FOCUSED&&(pathKeys.has(ref)||excluded(x))))continue;
      const n=app.calls.length,m=app.errors.length;
      const result=process.env.KBD&&await byKeyboard(x)||await app.p.evaluate(inspect,{ref,action:'double'});
      if(!result||Array.isArray(result)||typeof result!=='object')continue;
      done.add(ref);
      await app.settle(45);
      const effects=app.calls.slice(n).map(y=>y.fn),errors=app.errors.slice(m);
      presses.push({ref,tab,step,...result,effects,errors});
      if(await app.p.locator('dialog[open]').count()&&!step.startsWith('dialog')&&!['.mv-cell','.mv-scan-open','.nd-link','.asf-cell'].includes(step)){
        await app.p.keyboard.press('Escape');await app.settle(90);
      }
    }
  };
};
