// npm ci --prefix tests && node --test tests/c11_attention.test.cjs
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {createHash, webcrypto} = require('node:crypto');
const path = require('node:path');
const {JSDOM} = require('jsdom');

const seed = String(20261217);
const zero = Date.UTC(+seed.slice(0,4),+seed.slice(4,6)-1,+seed.slice(6),8);
const hour = 3600000;
const stamp = (ms=0) => new Date(zero+ms).toISOString();
const date = (days=0) => stamp(days*24*hour).slice(0,10);
const row = (tab,id='TEST',x={},fields={}) => ({
  tab,id,x,label:id,obs_date:date(-1),age:0,signal:'FLIP',score:73.4,pctl:1.2,
  stale:false,reason:'Changed sign vs the prior session',...fields,
});
const report = (rows,extra={}) => ({built_at:stamp(),as_of:date(),count:rows.length,rows,...extra});
const source = (rows,extra={}) => ({built:stamp(),read:()=>report(rows),lag:()=>0,match:()=>true,...extra});
const settle = () => new Promise(resolve=>setImmediate(resolve));

function setup(t,files={}) {
  const dom = new JSDOM('<main></main>',{
    url:'https://desk.test/',runScripts:'outside-only',pretendToBeVisual:true,
  });
  const w = dom.window, el = w.document.querySelector('main');
  const hits = [], errors = [], store = new Map();
  let now = zero, active = true;
  Object.defineProperties(w,{innerWidth:{value:390},crypto:{value:webcrypto}});
  w.TextDecoder = TextDecoder;
  w.Date.now = ()=>now;
  w.scrollBy = w.scrollTo = ()=>{};
  w.addEventListener('error',e=>errors.push(e.message));
  w.fetch = async (url, options) => {
    const u = new URL(url);
    const file = u.pathname.split('-data/').pop();
    const key = (u.pathname.includes('technicals-h4-data')?'h4/':'')+file;
    hits.push(key);
    if (['attention.json','desk_attention.json','nextdays.json'].includes(file)) {
      if (u.origin!=='https://raw.githubusercontent.com' || u.searchParams.has('k') ||
          options.credentials!=='omit' || options.referrerPolicy!=='no-referrer' ||
          options.redirect!=='error' || options.headers) errors.push('unsafe request');
    }
    return {ok:key in files,json:()=>files[key],arrayBuffer:()=>new TextEncoder().encode(JSON.stringify(files[key]))};
  };
  const script = id=>w.eval(readFileSync(path.join(__dirname,'../site/'+id+'.js'),'utf8'));
  for (const id of ['lag','attention-strip','nextdays','attention']) script(id);
  const watch = ()=>w.MacroDeskAttentionTab.render(el,{active:()=>active});
  const settled = async view=>{ query(`[data-view=${view}]`).click(); await settle(); };
  // The tab opens on Next 2 days; the older tests are about its second view.
  const desk = async()=>{ await watch(); await settled('desk_attention'); };
  const render = async id=>{
    script(id);
    await w['MacroDesk'+id[0].toUpperCase()+id.slice(1)].render(el,{
      active:()=>active, esc:x=>String(x??'').replace(/[&<>"]/g,''),
      rpc:async()=>({}), store:(k,v)=>v===undefined ? store.get(k) : store.set(k,v),
    });
    await settle();
  };
  const advance = ms => {
    now += ms;
    w.document.dispatchEvent(new w.Event('visibilitychange'));
  };
  const create = tab=>w.MacroDeskAttention.create(tab,()=>active);
  const query = s=>el.querySelector(s), all = s=>[...el.querySelectorAll(s)];
  t.after(()=>{w.close(); assert.deepEqual(errors,[]);});
  return {w,el,hits,store,render,advance,create,query,all,desk,watch,settled,leave:()=>{active=false;}};
}

const release = (id,at,tier,markets=[],x={}) => ({id,name:id,country:'US',utc:stamp(at*hour),tier,est:1.2,crit:0,markets,...x});
const season = {up:9,n:10,median:1.21,unit:'%',start:'2026-12-30',end:'2027-01-06',strong:true};
const edition = (events,x={}) => ({version:1,built_at:stamp(),until:stamp(288*hour),sources:{closes:'ok'},shut:[],smaller:[],events,
  markets:{EURUSD:{name:'EURUSD',unit:'%',day:.33,last:date(-1),facts:['Nothing unusual'],score:0}},...x});
const eur = {m:'EURUSD',est:1.24,r24:1.5,n24:24,ab24:19,r4:1.4,rL:1.1,nL:178,usual:.409};

test('Watch opens on Next 2 days and lists only releases with a record',async t=>{
  const files={'nextdays.json':edition([release('Jobs',20,'clear',[{...eur,season}],{cons:'50K',also:[stamp(48*hour)]}),
    release('Quiet',22,'none'),release('Rates',70,'some',[eur],{country:'South Korea',estimated:true}),release('Old',-7,'clear')],
  {smaller:[{utc:stamp(5*hour),country:'India',name:'<img src=no>'},{utc:stamp(6*hour),allday:date(),country:'Malaysia',name:'Output'}]})};
  const {w,watch,query,all,el,hits}=setup(t,files);
  await watch();
  assert.deepEqual(hits,['nextdays.json']);
  assert.deepEqual(all('.att-views button').map(b=>[b.textContent,b.getAttribute('aria-pressed')]),[['Next 2 days','true'],['Attention','false']]);
  assert.deepEqual(all('.nd-event h3').map(h=>h.textContent),['Jobs']);
  assert.match(query('.nd-lead').textContent,/^1 release has a clear record of moving markets: Jobs\.$/);
  const card=query('.nd-event').textContent;
  assert.match(card,/consensus 50K.*Another calendar has it on.*1\.2x an ordinary day.*About 0\.41% now, against 0\.33% ordinary/);
  assert.match(card,/larger than usual in 19 of 24; 2010 to 2024 1\.1x over 178/);
  assert.match(card,/counted from this event: over the 5 sessions 30 Dec to 6 Jan it rose in 9 of the past 10 years, median \+1\.21%/);
  const rest=query('.nd-fold');
  assert.equal(rest.open,false);
  assert.match(rest.textContent,/^3 other releases.*Tested, no clear reaction.*Quiet.*Smaller, not tested.*<img src=no>.*time not given: Malaysia, Output/);
  assert.equal(query('img'),null);
  let went=0;
  const hits_=await w.MacroDeskAttentionTab.events(()=>{ went++; });
  assert.deepEqual([...hits_.map(h=>h.text.replace(/^.*? · /,''))].slice(0,3),['US, Jobs, consensus 50K · Clear mover: EURUSD 1.2x','US, Quiet · No clear reaction','South Korea, Rates · Some reaction: EURUSD 1.2x']);
  hits_[1].go();
  assert.equal(went,1);
  await watch();
  assert.equal(query('.nd-fold').open,true,'a searched quiet release opens the fold');
  const press=name=>all('.nd-chips button,.seg button').find(b=>b.textContent===name).click();
  press('5 days');
  assert.deepEqual(all('.nd-event h3').map(h=>h.textContent),['Jobs','Rates']);
  assert.match(el.textContent,/date estimated from past releases/);
  press('All Asia');
  assert.deepEqual(all('.nd-event h3').map(h=>h.textContent),['Rates']);
});

test('Next 2 days sorts by time, usual reaction and critical level, and names the next mover',async t=>{
  const files={'nextdays.json':edition([release('A',10,'some',[eur]),release('B',20,'some',[{...eur,est:1.6}],{crit:1}),
    release('C',30,'some',[eur],{crit:5}),release('D',200,'clear',[eur])])};
  const {watch,all,el}=setup(t,files), order=()=>all('.nd-event h3').map(h=>h.textContent).join('');
  await watch();
  const press=name=>all('.seg button').find(b=>b.textContent===name).click();
  assert.equal(order(),'ABC');
  press('By usual reaction');
  assert.equal(order(),'BAC');
  press('By critical level');
  assert.equal(order(),'CBA');
  assert.match(el.textContent,/The next clear mover: D, /);
});

test('Next 2 days calls itself stale, names lost sources, refuses a bad file and never redraws an open page',async t=>{
  const files={'nextdays.json':edition([release('Jobs',30,'clear',[eur])],{sources:{closes:'ok',seasonality:'missing'}})};
  const {watch,query,el,advance,settled}=setup(t,files);
  await watch();
  assert.match(query('.toolbar').textContent,/seasonality missing/);
  const shown=query('.nd-event');
  files['nextdays.json']=edition([release('Newer',40,'clear',[eur])],{built_at:stamp(21*hour)});
  advance(21*hour);
  await settle(); await settle();
  assert.equal(query('.nd-event'),shown);
  assert.match(query('.toolbar').textContent,/STALE \(21h old\).*Show the edition of/);
  query('.toolbar .ghost').click();
  await settle(); await settle();
  assert.equal(query('.nd-event h3').textContent,'Newer');
  for (const bad of [undefined,edition([],{built_at:stamp(90*hour)}),edition([release('X',1,'huge')]),edition([],{version:2})]) {
    files['nextdays.json']=bad;
    advance(hour);
    await settled('next_days'); await settle();
    assert.match(el.textContent,/Next 2 days unavailable right now/);
  }
  await settled('desk_attention');
});

test('each row shows the side of its market, and a signal is coloured only where its studies have one',async t=>{
  const at=(pct,name)=>({date:date(-1),pct,...name&&{name}});
  const tech=(id,signal,x,...places)=>row('technicals',id,{frame:'W',study:'rsi',...x},{signal,places});
  const rows=[
    tech('EURJPY','CONFLUENCE',{n_low:10,n_high:0,direction:-1},at(3.9)),
    tech('CADCHF','CONFLUENCE',{n_low:1,n_high:9,direction:-1},at(98)),
    tech('MIXED','CONFLUENCE',{n_low:3,n_high:2,direction:1},at(50)),
    tech('OLDER','CONFLUENCE',{direction:-1},at(20)),
    tech('USDCNY','EXTREME HIGH',{n_low:0,n_high:10,direction:1},at(18.4)),
    tech('AUDUSD','EXTREME HIGH',{study:'adx',n_low:5,n_high:0,direction:0},at(80)),
    tech('EURHUF','RARE EVENT',{direction:1},{...at(20.4),date:'2026-12-09',late:true}),
    row('hybrid','PAIR',{direction:1},{signal:'FLIP',places:[at(6.5,'<img src=no>'),at(44.8,'USDINR')]}),
    row('cftc','PLAT',{direction:1},{signal:'EXTREME HIGH'}),
    ...[at(101),at(-1),at('5'),at(null),{pct:5},{pct:5,date:'soon'},null].map((bad,i)=>
      row('trend','BAD'+i,{},{signal:'FLIP',places:[bad]})),
    row('trend','WRONG',{},{signal:'FLIP',places:'none'}),
  ];
  const files={'desk_attention.json':report(rows)};
  const {desk,query,all} = setup(t,files);
  const cell=(i,n)=>all('.att-table tbody tr:not(.af-detail)')[i].children[n];
  const side=el=>['att-low','att-high'].find(c=>el.classList.contains(c)) || '';
  await desk();
  assert.deepEqual(rows.slice(0,9).map((r,i)=>[cell(i,2).textContent,side(cell(i,2).firstChild)]),[
    ['▼ CONFLUENCE LOW','att-low'],['▲ CONFLUENCE HIGH','att-high'],['CONFLUENCE',''],['▼ CONFLUENCE LOW','att-low'],
    ['▲ EXTREME HIGH','att-high'],['EXTREME HIGH',''],['RARE EVENT',''],['FLIP',''],['EXTREME HIGH','']]);
  assert.deepEqual(rows.map((r,i)=>cell(i,3).textContent.replace(r.id,'')),
    ['▼ LOW 4%','▲ HIGH 98%','50%','▼ LOW 20%','▼ LOW 18%','▲ HIGH 80%','20% 9 Dec','<img src=no>▼ LOW 7%USDINR45%',
      ...Array(9).fill('')]);
  assert.equal(all('.att-table .att-places').length,8);
  assert.equal(query('img'),null);
  const track=query('.att-track');
  assert.match(track.title,new RegExp('Close of '+date(-1)+': 4% of the way from the 52-week low'));
  assert.equal(side(track),'att-low');
  assert.ok(all('p').some(p=>/^Bar under each item.*▼ LOW is the bottom fifth, ▲ HIGH the top fifth.*older close/.test(p.textContent)));
});

test('an edition from before the marks draws as it did',async t=>{
  const {desk,query,all} = setup(t,{'desk_attention.json':report([
    row('technicals','EURJPY',{frame:'W',study:'rsi'},{signal:'CONFLUENCE'}),row('trend')])});
  await desk();
  assert.deepEqual(all('.att-table .pill').map(p=>[p.textContent,p.className]),[['CONFLUENCE','pill'],['FLIP','pill']]);
  assert.equal(query('.att-places'),null);
  assert.ok(!all('p').some(p=>/^Bar under each item/.test(p.textContent)));
});

test('a late Next 2 days response cannot repaint the Attention view',async t=>{
  let release_;
  const files={'desk_attention.json':report([row('trend')]),'nextdays.json':new Promise(resolve=>{release_=resolve;})};
  const {watch,settled,query} = setup(t,files);
  const opening=watch();
  await settled('desk_attention');
  release_(edition([release('Jobs',20,'clear',[eur])]));
  await opening; await settle();
  assert.ok(query('.att-table'));
  assert.equal(query('.nd-lead'),null);
});

test('the two panes preserve nodes, isolate preferences and resolve the deep link only on entry', t=>{
  const {w,el,query,all} = setup(t);
  const api = () => w.MacroDeskAttention;
  const reload = () => w.eval(readFileSync(path.join(__dirname,'../site/attention-strip.js'),'utf8'));
  function render(tab) {
    const input = w.document.createElement('input');
    input.value = 'in progress';
    el.replaceChildren(input);
    return api().subtabs(el,{tab,mainLabel:'Studies',mount:(pane,showMain)=>{
      const button = w.document.createElement('button');
      button.onclick = () => {
        showMain();
        assert.equal(input.closest('[hidden]'),null);
        api().reveal(input);
      };
      pane.replaceChildren(button);
    }});
  }
  const pressed = () => query('.at-tabs [aria-pressed=true]').dataset.sub;
  const panes = render('technicals');
  assert.deepEqual(all('.hy-seg button').map(b=>b.textContent),['Studies','Attention']);
  assert.equal(pressed(),'main');
  assert.ok(!panes.main.hidden && panes.attention.hidden && !panes.attention.children.length);
  const input = query('input');
  query('[data-sub=attention]').click();
  assert.ok(panes.main.hidden && !panes.attention.hidden);
  query('[data-sub=main]').click();
  assert.equal(query('input'),input);
  assert.equal(input.value,'in progress');
  query('[data-sub=attention]').click();
  reload();
  render('countries');
  assert.equal(pressed(),'main');
  render('technicals');
  assert.equal(pressed(),'attention');
  query('.at-attention button').click();
  assert.equal(w.document.activeElement,query('input'));
  reload();
  render('technicals');
  assert.equal(pressed(),'main');
  w.history.replaceState({},'', '?view=technicals&sub=attention');
  reload();
  render('countries');
  assert.equal(pressed(),'main');
  render('technicals');
  assert.equal(pressed(),'attention');
  query('.at-attention button').click();
  render('technicals');
  assert.equal(pressed(),'main');
  assert.equal(all('.at-tabs').length,1);
});

test('blocked storage still allows toggles and a jump before the main view redraws',async t=>{
  const {w,el,query} = setup(t);
  Object.defineProperty(w,'localStorage',{get:()=>{ throw Error('blocked'); }});
  const mount = w.MacroDeskAttention.create('example',()=>true,'Overview');
  let jumped;
  function draw() {
    el.innerHTML = '<div data-attention></div><button id="target">Item</button>';
    mount(query('[data-attention]'),[source([row('example')])],r=>{
      assert.equal(query('.at-main').hidden,false);
      jumped=r.id;
      draw();
      w.MacroDeskAttention.reveal(query('#target'));
    });
  }
  draw();
  query('[data-sub=attention]').click();
  draw();
  await settle();
  assert.ok(query('.at-main').hidden);
  query('.at-row').click();
  assert.equal(jumped,'TEST');
  assert.equal(w.document.activeElement,query('#target'));
  assert.ok(query('.at-attention').hidden);
});

test('strip starts at twenty, all values are text, stale rows follow current and expand survives filtering',async t=>{
  const {el,create,query,all,advance} = setup(t);
  const rows = Array.from({length:30},(_,i)=>row('trend','A'+i,{},{
    score:i===0?100:99-i,stale:i===0,age:i===0?1:0,
  }));
  rows[1].label = '<img onerror="failure">';
  rows[1].link = 'javascript:failure()';
  rows[1].reason = '<a href="//example.invalid">Compared</a>';
  rows[2].x.stale_after = stamp(hour);
  let jumped;
  const mount = create('trend'), show=()=>mount(el,[source(rows)],r=>{jumped=r.id;});
  show();
  await settle();
  assert.equal(all('.at-row:not([hidden])').length,20);
  assert.equal(query('.at-more').getAttribute('aria-expanded'),'false');
  assert.equal(query('.at-row .at-label').textContent,rows[1].label);
  assert.equal(query('img,a'),null);
  assert.equal(query('.at-row').type,'button');
  assert.match(query('.at-row').getAttribute('aria-label'),/Score 98.0 of 100/);
  query('.at-row').click();
  assert.equal(jumped,'A1');
  query('.at-more').click();
  assert.equal(all('.at-row:not([hidden])').length,30);
  assert.equal(query('.at-more').getAttribute('aria-expanded'),'true');
  assert.match(query('.at-stale').textContent,/A0.*stale.*1 session old/);
  show();
  advance(hour);
  assert.equal(all('.at-row:not([hidden])').length,30);
  assert.equal(all('.at-stale').length,2);
  query('.at-more').click();
  assert.equal(all('.at-row:not([hidden])').length,20);
});

test('no reads before activation, late requests cannot paint another edition or run a jump',async t=>{
  const {el,create,query,hits,leave,w} = setup(t);
  assert.deepEqual(hits,[]);
  const mount = create('trend');
  const good = source([row('trend')]);
  let resolve;
  const deferred = new Promise(ok=>{resolve=ok;});
  const older = source([],{built:stamp(-hour),read:()=>deferred});
  mount(el,[older],assert.fail);
  let jumps = 0;
  mount(el,[good],()=>jumps++);
  await settle();
  resolve(report([row('trend','OLD')],{built_at:older.built}));
  await settle();
  assert.equal(query('.at-row .at-label').textContent,'TEST');
  leave();
  query('.at-row').click();
  assert.equal(jumps,0);
  create('cftc')(el,[{built:stamp()}],assert.fail);
  w.MacroDeskAttention.create('cftc',()=>true)(w.document.createElement('div'),[{built:stamp()}],assert.fail);
  assert.deepEqual(hits,[]);
});

test('empty, malformed, mismatched and future publications are optional',async t=>{
  const {el,create,query} = setup(t), valid=row('trend');
  const render = async doc=>{
    create('trend')(el,[source([],{build:'release',read:()=>doc})],assert.fail);
    await settle();
  };
  const good = report([valid],{build_id:'release'});
  for (const broken of [null,{}, {...good,built_at:stamp(-1)}, {...good,build_id:'old'},
      {...good,as_of:date(1)}, {...good,count:0}, {...good,rows:'wrong'},new Error('failed')]) {
    await render(broken);
    assert.equal(query('.at-strip').hidden,true);
  }
  for (const error of [{score:NaN},{score:101},{pctl:-1},{tab:'analogs'},{x:null},{obs_date:date(1)},
    {obs_date:date().slice(0,8)+'32'},{stale:null},{age:-1},{signal:''}]) {
    await render({...good,rows:[{...valid,...error}]});
    assert.equal(query('.at-strip').hidden,true);
  }
  await render({...good,rows:[],count:0});
  assert.match(query('.at-info').textContent,/0 flagged/);
  assert.equal(query('.at-row'),null);
});

test('CFTC matches the release, reveals the correct group and ages at the next report',async t=>{
  const d = date(-3), market={key:'TEST',d,report:'tff',asset:'FX',g:{am:{net:1}},spark:[]};
  const files = {
    'cftc.json':{meta:{report_date:d,generated:stamp(),expected_report:d},rows:[market]},
    'attention.json':report([row('cftc',market.key,{group:'am'},{obs_date:d,age:3})],{report_date:d}),
  };
  const {render,query,store,advance,hits} = setup(t,files);
  store.set('cftcAsset','Rates');
  await render('cftc');
  assert.equal(query('.at-stale'),null);
  query('.at-row').click();
  await settle();
  assert.equal(store.get('cftcSlot'),'inst');
  assert.equal(store.get('cftcAsset'),'FX');
  assert.equal(query('tr.at-target').dataset.id,market.key);
  assert.ok(query('tr.detail'));
  assert.equal(hits.filter(x=>x==='attention.json').length,1);
  advance(2*24*hour);
  await settle();
  assert.match(query('.at-stale').textContent,/5d old/);
});

test('CFTC jump changes both filters even when the browser ignores writes',async t=>{
  const d = date(-3), market={key:'TEST',d,report:'tff',asset:'FX',g:{am:{net:1}},spark:[]};
  const {render,query,store} = setup(t,{
    'cftc.json':{meta:{report_date:d,generated:stamp(),expected_report:d},rows:[market]},
    'attention.json':report([row('cftc',market.key,{group:'am'},{obs_date:d,age:3})],{report_date:d}),
  });
  store.set('cftcAsset','Rates');
  store.set=()=>null; // app.js catches failed localStorage writes
  await render('cftc');
  query('.at-row').click();
  await settle();
  assert.equal(query('#cfA button.active').dataset.v,'FX');
  assert.equal(query('#cfS button.active').dataset.v,'inst');
  assert.equal(query('tr.at-target').dataset.id,market.key);
});

test('Trend clears filters that hide the matched label and keeps live data off archived TM1 runs',async t=>{
  const asset='EURUSD', labels={generated_utc:stamp(),run_date:date(),rows:[{
    asset,cls:'fx',primary:'Up',short:'Trend up',momentum:'Momentum up',read:'Trend intact',
    last_date:date(-1),short_days:2,history:[],stale:false,sessions_behind:0,
  }]};
  const files = {'labels.json':labels,'attention.json':report([row('trend',asset)],{class_counts:{fx:1}})};
  const {render,query,store,hits,advance} = setup(t,files);
  await render('trend');
  assert.match(query('.at-info').textContent,/FX 1/);
  query('#tlBox [data-c=rates]').click();
  assert.equal(query('.tl-name'),null);
  query('.at-row').click();
  assert.equal(query('.at-target .tl-name').dataset.full,asset);
  advance(24*hour);
  await settle();
  assert.match(query('.at-stale').textContent,/1 trading day/);
  store.set('trenddate',date(-1));
  hits.length=0;
  await render('trend');
  assert.deepEqual(hits,[]);
  assert.equal(query('.at-strip'),null);
});

test('Countries matches print date, opens collapsed blocks and uses the published comparison window',async t=>{
  const d = date(-30), id='Japan|unemployment';
  const files = {
    'countries.json':{as_of:date(),fetch_utc:stamp(),ok:1,total:1,rows:[{
      c:'Japan',i:'unemployment',b:'labour',st:'ok',d,f:'monthly',u:'%',v:1,pcts:{5:1},
    }]},
    'attention.json':report([row('countries',id,{years:5},{obs_date:d,age:22})]),
  };
  const {render,query,advance} = setup(t,files);
  await render('countries');
  assert.equal(query('.at-stale'),null);
  query('.at-row').click();
  assert.equal(query('details[open] .at-target').dataset.k,id);
  assert.equal(query('#ctyWin .active').dataset.w,'5');
  advance(31*hour);
  assert.match(query('.at-stale').textContent,/31d old/);
});

test('an unavailable Countries sidecar leaves the original table usable',async t=>{
  const {render,query,hits} = setup(t,{'countries.json':{as_of:date(),fetch_utc:stamp(),rows:[
    {c:'United States',i:'cpi_yoy',b:'inflation',d:date(-20),st:'ok',f:'monthly',chg:1},
  ]}});
  await render('countries');
  assert.ok(hits.includes('attention.json'));
  assert.ok(query('.cty-row'));
  assert.ok(query('.at-strip').hidden);
  query('[data-sub=attention]').click();
  assert.match(query('.at-attention').textContent,/unavailable for this edition/);
  query('[data-sub=main]').click();
  assert.equal(query('.cty-row').closest('[hidden]'),null);
});

for (const valid of [true,false]) test('Analogs validates its optional digest and preserves the chart · '+(valid?'matched':'mixed'),async t=>{
  const summary={n:0,sessions:0,cases:[],tells:[],as_of:date()};
  const market={group:'Equities',clock:'ny',expected:date(-1),last:date(-1)};
  const target={...market,symbol:'NDX',name:'Example',rev:'b'.repeat(64)};
  const doc=report([row('analogs',target.symbol,{win:'120',method:'vol',forward:'60'})]);
  const digest=createHash('sha256').update(JSON.stringify(doc)).digest('hex');
  const index={schema:1,build_id:'synthetic',cutoff:stamp(),as_of:date(),attention:valid?digest:'c'.repeat(64),
    summary:{...summary,archive:{...summary,as_of:date(-7)}},sections:{},
    clocks:{ny:[[(zero+hour)/1000,date()]]},universe:[{...market,symbol:'SPX',name:'Main'},target]};
  const {render,query,hits,advance} = setup(t,{'index.json':index,'attention.json':doc});
  await render('analogs');
  for (let i=0; i<20 && query('.at-strip')?.hidden; i++) await new Promise(resolve=>setTimeout(resolve,5));
  assert.ok(query('.ag-stage'));
  assert.deepEqual(hits,['index.json','attention.json']);
  assert.equal(query('.at-strip').hidden,!valid);
  if (!valid) return;
  assert.equal(query('.at-stale'),null);
  advance(hour);
  assert.match(query('.at-stale').textContent,/stale by 1 day/);
  query('[data-set=edition][data-value=archive]').click();
  assert.equal(query('[data-attention]').hidden,true);
  assert.equal(query('.at-tabs').closest('[hidden]'),query('[data-attention]'));
  assert.equal(query('.ag-stage').closest('[hidden]'),null);
  query('[data-set=edition][data-value=weekly]').click();
  assert.equal(query('[data-attention]').hidden,false);
  query('[data-sub=attention]').click();
  query('.at-row').click();
  assert.equal(query('.ag-stage').closest('[hidden]'),null);
  assert.equal(query('.ag-picker > select').value,target.symbol);
});

test('Technicals combines two independently stamped feeds and jumps to the right frame and study',async t=>{
  const ids=['SPX','NDX','RTY'];
  const assets=ids.map(id=>({id,name:'Test '+id,group:'Indices',status:'fresh',weeklyStatus:'fresh',
    daily:date(-1),weekly:date(-6),weeklySession:date(-6)}));
  const study={id:'rsi',name:'RSI (14)',unit:'Test',help:'Test',family:'rsi',flags:{}};
  const confluence={bull_studies:[],bear_studies:[],fresh_studies:[],bull:0,bear:0,fresh:0,net:0,available:1,
    bull_raw:0,bear_raw:0,fresh_s1:0,fresh_s2:0,fresh_s3:0,fresh_s5:0,strength:0};
  const votes=Object.fromEntries(ids.map(id=>[id,confluence]));
  const idx={schema:1,build_id:'daily',as_of:date(),snapshot_utc:stamp(-hour),studies:[study],assets,
    confluence:{D:votes,W:votes}};
  const cell=[42,'neutral',[],[],'Test reading',1];
  const file={schema:1,build_id:idx.build_id,asset:'SPX',rows:{rsi:{D:cell,W:cell}}};
  const daily=id=>row('technicals',id,{frame:'D',study:'rsi'},{label:id+' daily',score:80});
  const h4=id=>row('technicals',id,{frame:'H4',bar_end_utc:stamp(),study:'rsi'},{
    label:id+' 4H',obs_date:date(),score:80,reason:'08:00 UTC · Momentum changed sign',
  });
  const four={generated_utc:stamp(),assets:Object.fromEntries(ids.map(id=>[id,{
    id,confluence,current:true,last_bar_end_utc:stamp(),
  }]))};
  const files={
    'indicators.json':idx,'indicator-assets/SPX.json':file,'h4/h4.json':four,
    'indicator-assets/NDX.json':{...file,asset:'NDX'},
    'attention.json':report([daily('SPX'),daily('RTY')],{built_at:idx.snapshot_utc,build_id:idx.build_id}),
    'h4/attention.json':report([h4('NDX'),h4('RTY')]),
  };
  const {render,query,all,hits,advance} = setup(t,files);
  await render('technicals');
  assert.equal(query('.at-tabs [aria-pressed=true]').textContent,'Studies');
  assert.ok(query('.at-attention').hidden);
  assert.equal(query('.ti-nav').closest('[hidden]'),null);
  const scan = ()=>{
    query('[data-sub=attention]').click();
    assert.ok(query('.at-main').hidden);
    assert.equal(query('.at-row').closest('[hidden]'),null);
  };
  scan();
  const labels=()=>all('.at-row .at-label').map(b=>b.textContent);
  assert.deepEqual(labels(),['NDX 4H','RTY 4H','SPX daily']);
  assert.match(query('.at-row .at-date').textContent,/08:00 UTC/);
  assert.doesNotMatch(query('.at-row .at-why').textContent,/UTC/);
  assert.match(query('.at-info').textContent,/D\/W 2 · 4H 2/);
  all('.at-row')[2].click();
  await settle();
  assert.equal(query('[data-picker]').value,'SPX');
  assert.equal(query('.at-target').dataset.cardStudy,'rsi');
  assert.equal(query('.at-target').closest('[hidden]'),null);
  scan();
  query('.at-row').click();
  await settle();
  assert.equal(query('[data-ovtf=H4]').getAttribute('aria-pressed'),'true');
  assert.equal(query('.at-target').dataset.row,'NDX');
  assert.equal(query('.at-target').closest('[hidden]'),null);
  scan();
  advance(4*hour);
  assert.deepEqual(labels(),['RTY daily','SPX daily','NDX 4H']);
  assert.match(query('.at-stale').textContent,/stale · 4h old/);
  query('.at-stale').click();
  await settle();
  assert.equal(query('[data-picker]').value,'NDX');
  assert.match(query('.ti-warning').textContent,/4-hour overview unavailable/);
  assert.equal(hits.filter(x=>x.endsWith('attention.json')).length,2);
});

// C16 synthetic edition. The clock is the morning after the last complete NY session.
function volFixture(t) {
  const ref=String(20261218), midnight=Date.UTC(+ref.slice(0,4),+ref.slice(4,6)-1,+ref.slice(6));
  const when=n=>new Date(midnight+n*24*hour).toISOString();
  const as_of=when(-1).slice(0,10), common={as_of,build_id:'abcd'}, files={};
  const universe=Array.from({length:50},(_,i)=>({
    symbol:'SAMPLE'+i, name:'Sample '+i, unit:i===0?'bp':'%', asset_class:'fx',
    groups:i%3===0?['usd','asia']:i%3===1?['cross','eur']:['usd','g10']
  }));
  const make=(i,lookback='full')=>{
    const {symbol,unit}=universe[i], gamma=i%2===0, tenor=i%4===0?5:21;
    const kind=gamma?'Gamma':'Vega', metric=gamma?'ratio':'iv', stale=i===49;
    const obs_date=stale?when(-2).slice(0,10):as_of;
    const x={instrument:symbol, unit, kind, metric, tenor, lookback, n:210, first:when(-320).slice(0,10),
      value:gamma?.25:12, iv_date:obs_date, iv_status:stale?'carried':'current', stale_after:when(1),
      ...(gamma?{range:24,straddle:6,range_start:when(-8).slice(0,10)}:{})};
    return row('vol',symbol+':'+tenor+':'+metric,x,{label:symbol+' '+(tenor===5?'1W':'1M')+' '+kind,
      obs_date, score:100-i, age:stale?1:0, stale, signal:'EXTREME LOW', link:'?view=vol&sub=attention',
      reason:(gamma?'0.25× last range · ~0.5 fair':'IV p1.2 vs 210 · -2.3 sd in 1w')+(stale?' · carried IV':'')});
  };
  const rows=universe.map((_,i)=>make(i));
  const lookbacks=Object.fromEntries(['10Y','5Y','2Y','1Y'].map((k,i)=>[k,{as_of,count:1,rows:[make(i,k)]}]));
  const doc=report(rows,{v:1,...common,built_at:when(0),count:70,lookbacks});
  files['vol.json']={...common,universe,brief:{}};
  files['attention.json']=doc;
  files['snap/21.json']={...common,rows:[],histories:['full'],fields:['iv']};
  files['assets/SAMPLE0.json']={...common, symbol:'SAMPLE0',unit:'bp',date:as_of,
    tenors:{5:{current:{end:as_of,iv_date:as_of,ratio:.25},percentiles:{ratio:{'10Y':{p:1.2,n:210}}}}}};
  files['desk_attention.json']=report([rows[0]],{as_of:when(0).slice(0,10),built_at:when(0)});
  const ctx=setup(t,files);
  ctx.advance(midnight-zero);
  const change=async(k,v)=>{
    const field=ctx.query('.at-attention select[data-field='+k+']');
    field.value=v;
    field.dispatchEvent(new ctx.w.Event('change',{bubbles:true}));
    await settle();
  };
  return {...ctx,files,doc,change};
}

test('Vol lazily filters within independently ranked top 50s, ages IV and reveals completed Gamma',async t=>{
  const {render,query,all,hits,change,advance,store}=volFixture(t);
  const visible=()=>all('.at-row:not([hidden])');
  store.set('vol.filters.v1',JSON.stringify({mark:'provisional'}));
  await render('vol');
  assert.deepEqual(hits,['vol.json','snap/21.json']);
  query('[data-sub=attention]').click();
  await settle();
  assert.equal(visible().length,20);
  assert.match(query('.at-info').textContent,/70 flagged/);
  assert.equal(query('.at-attention .af-switch'),null);
  assert.match(query('.at-row').textContent,/6.0 bp ATM ÷ 24.0 bp delivered/);
  query('.at-more').click();
  assert.equal(visible().length,50);
  assert.match(visible().at(-1).textContent,/carried IV.*stale by 1 trading day/);
  await change('kind','Gamma');
  assert.equal(visible().length,25);
  await change('tenor','5');
  assert.equal(visible().length,13);
  assert.ok(query('.at-attention .vd-chips').hidden);
  await change('scope','cross');
  assert.equal(visible().length,0);
  await change('scope','fx');
  assert.equal(visible().length,13);
  assert.ok(!query('.at-attention .vd-chips').hidden);
  const chip=async k=>{query('.at-attention [data-chip='+k+']').click();await settle();};
  await chip('usd');await chip('asia');
  assert.equal(visible().length,5);
  await change('kind','Vega');
  assert.match(query('.at-info').textContent,/No matching alerts/);
  await chip('all');await change('tenor','all');await change('kind','all');
  await change('look','1Y');
  assert.equal(visible().length,1);
  assert.match(visible()[0].textContent,/SAMPLE3 1M Vega/);
  await change('look','10Y');
  visible()[0].click();
  await settle();
  assert.ok(query('.at-attention').hidden);
  assert.equal(query('.at-main [data-field=mark]').value,'completed');
  assert.equal(query('.at-main [data-field=look]').value,'10Y');
  assert.equal(query('.at-main [data-field=tenor]').value,'5');
  assert.equal(query('.at-target').dataset.metric,'ratio');
  assert.match(query('.at-target').textContent,/0.25×/);
  query('[data-sub=attention]').click();
  await settle();
  advance(24*hour);
  assert.ok(query('.at-row.at-stale'));
  assert.equal(hits.filter(f=>f==='attention.json').length,1);
});

test('Vol rejects wrong editions and unsourced readings without breaking the main view',async t=>{
  const {files,doc,render,query,w}=volFixture(t);
  w.history.replaceState({},'', '?view=vol&sub=attention');
  for(const bad of [undefined,{...doc,build_id:'other'},{...doc,as_of:date(-4)},
    {...doc,rows:doc.rows.map(r=>({...r,x:{...r.x,metric:'ratio_now'}}))}]){
    files['attention.json']=bad;
    await render('vol');
    assert.match(query('.at-attention').textContent,/unavailable/i);
    assert.equal(query('.at-row'),null);
    assert.ok(query('.at-main .vd-nav'));
  }
  query('[data-sub=main]').click();
  assert.equal(query('.at-main .vd-nav').closest('[hidden]'),null);
});

test('desk opens only the available Vol tab in Attention and ignores untrusted sub-links',async t=>{
  const {w,desk,render,query,files}=volFixture(t);
  w.document.body.insertAdjacentHTML('afterbegin','<nav id="mainTabs"><button data-tab="vol" hidden>Vol</button></nav>');
  const button=w.document.querySelector('#mainTabs button');
  let opened=0;
  button.onclick=()=>{opened++;};
  const doc=files['desk_attention.json'];
  doc.rows.push({...doc.rows[0],link:'?view=vol&sub=attention&k=bad'});
  doc.count++;
  await desk();
  assert.match(query('.att-table tbody').textContent,/Vol/);
  query('.att-table tbody tr').click();
  assert.equal(opened,0);
  button.hidden=false;
  query('.att-table tbody tr:nth-child(3)').click();
  assert.equal(opened,0);
  query('.att-table tbody tr').dispatchEvent(new w.KeyboardEvent('keydown',{key:'Enter',bubbles:true}));
  assert.equal(opened,1);
  await render('vol');
  assert.equal(query('.at-tabs [aria-pressed=true]').dataset.sub,'attention');
  assert.equal(query('.at-row').closest('[hidden]'),null);
});
