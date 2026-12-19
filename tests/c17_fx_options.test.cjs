const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {JSDOM}=require('jsdom');

const date='2027-03-15', ready='2027-03-16T00:01:00Z';
const event={name:'FOMC',date:'2027-03-17',cutoff_utc:'2027-03-17T18:00:00+00:00',timing:'standard_time'};
const stamps={report_date:date,due_date:date};
const row={state:'ok',symbol:'EURUSD',date,basis:'spot',ndo:false,p:0,prior_n:23,change:-.18};
const wing={...row,metric:'rr',tenor:21,n:4,n_call:4,n_put:5,n_atm:null,start:'2027-03-09',value:-1.25};
const eventRow={...row,events:['FOMC'],week_n:4,month_n:3,week_min:7,week_max:8,month_min:28,month_max:30,value:.75};
const options={...stamps,events:[event],week_days:5,history_days:260,calendar:'verified',smile:[wing,
  {...wing,metric:'bf',n_atm:4,value:0,p:50}],moves:[eventRow]};

async function mount({x=options,now=ready,width=390}={}){
  const w=new JSDOM('<main></main>',{runScripts:'outside-only'}).window;
  const main=w.document.querySelector('main');
  Object.defineProperty(w,'innerWidth',{value:width});
  w.Date.now=()=>Date.parse(now);
  w.setTimeout=(fn,ms)=>{w.pending={fn,ms};return 1;};
  w.clearTimeout=()=>{w.pending=null;};
  const d={as_of:date,build_id:'test',fx_options:x,brief:{dtcc_compare:stamps},
    universe:[{symbol:'EURUSD',asset_class:'fx',stale:false,groups:['g10','usd']}]};
  w.fetch=async url=>{
    assert.ok(new URL(url).pathname.endsWith('/vol-data/vol.json'));
    return new Response(JSON.stringify(d));
  };
  w.eval(fs.readFileSync('site/lag.js','utf8'));
  w.eval(fs.readFileSync('site/vol.js','utf8'));
  await w.MacroDeskVol.render(main,{esc:s=>s.replaceAll('<','&lt;'),active:()=>true,store:()=>JSON.stringify({view:'options'})});
  assert.equal(main.querySelector('.vd-error'),null);
  return main;
}

test('matched counts, signs, dates, true zero, basis, rank and 1σ on phone and desktop',async()=>{
  for(const width of [320,390,1280]){
    const main=await mount({width});
    const text=main.textContent;
    for(const word of ['UTC report '+date,'Excess 1σ','FOMC 2027-03-17','0.75%','n 4/3 W/M',
      '7–8d','28–30d','F = spot','RR25','BF25','-1.25','p0.0','Prior n 23','4 C / 5 P / 4 ATM','2027-03-09'])assert.ok(text.includes(word),word);
    assert.match(main.querySelector('[data-table=smile] tbody tr:last-child').textContent,/0\.00/);
    assert.doesNotMatch(text,/stale by/);
    main.ownerDocument.defaultView.close();
  }
});

test('closed decisions and aged reports cannot read as live',async()=>{
  const later=await mount({now:event.cutoff_utc});
  assert.match(later.textContent,/stale by 1 trading day/);
  assert.match(later.textContent,/Event window closed/);
  assert.doesNotMatch(later.textContent,/0\.75%/);
  for(const input of [{now:'2027-03-15T23:59:59Z'},{x:null},{x:{...options,due_date:'2027-03-17'}}]){
    const main=await mount(input);
    assert.doesNotMatch(main.textContent,/0\.75%|-1\.25/);
    assert.match(main.textContent,/No verified/);
  }
});

test('reject mismatched expiry, stale comparison, implausible support and missing labels',async()=>{
  for(const change of [{week_min:2},{state:'negative'},{week_n:1},{prior_n:0},{events:[]},{p:101}]){
    const x={...options,moves:[{...eventRow,...change}],smile:[{...wing,n:2}]};
    const main=await mount({x});
    assert.doesNotMatch(main.textContent,/0\.75%|-1\.25/);
    assert.match(main.textContent,/Too few prints/);
  }
});

test('remove the move on the release clock including after background suspension',async()=>{
  for(const resume of [true,false]){
    const main=await mount();
    const w=main.ownerDocument.defaultView;
    assert.match(main.textContent,/0\.75%/);
    assert.ok(w.pending.ms>=Date.parse(event.cutoff_utc)-Date.parse(ready));
    w.Date.now=()=>Date.parse(event.cutoff_utc);
    if(resume)w.document.dispatchEvent(new w.Event('visibilitychange'));
    else w.pending.fn();
    await Promise.resolve();
    assert.doesNotMatch(main.textContent,/0\.75%/);
    assert.match(main.textContent,/Event window closed/);
    assert.equal(w.pending,null);
    w.close();
  }
});
