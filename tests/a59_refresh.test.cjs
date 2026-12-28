// Synthetic dates and empty result sets only. Every RPC is local.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const src = fs.readFileSync(require.resolve('../site/app.js'), 'utf8');
const prior = '2026-12-08', yesterday = '2026-12-09', today = '2026-12-10';
function app() {
  const nodes = {}, calls = {}, sources = {}, events = {};
  const node = sel => nodes[sel] ||= {dataset:{}, innerHTML:'', textContent:'', classList:{toggle(){}}};
  const document = {
    hidden:false, body:node('body'), documentElement:node('root'), querySelector:node, querySelectorAll:()=>[],
    createElement:()=>({getContext:()=>({})}), addEventListener(key, fn) {events[key] = fn;},
  };
  const rpc = async (name, args) => {
    // The Themes buttons read the days of the Takeaways feed with every index; the counts below are about the open tab.
    if (args?.p_family !== 'takeaways') calls[name] = (calls[name] || 0) + 1;
    const val = sources[name];
    if (val instanceof Error) return {error: val};
    return {data:typeof val === 'function' ? await val(args) : val};
  };
  const window = {DASH_CONFIG:{}, MD_UPKEEP_STOPPED: '', supabase:{createClient:()=>({auth:{onAuthStateChange(){}},rpc})}};
  let now = Date.parse(today+'T01:00Z');
  const ctx = {
    window, document, URLSearchParams, location:{search:''}, matchMedia:()=>({}),
    MutationObserver:class {observe(){}}, setInterval() {}, localStorage:{getItem:()=>null,setItem(){}},
    Date:class extends Date { static now() {return now;} },
  };
  vm.runInNewContext(src.replace(/\n  boot\(\);\s*\n\}\)\(\);\s*$/,
    '\n  window.api={state,renderTrades,renderThemes,renderFeed,refreshIndex};\n})();'),ctx);
  const index = (...ds) => ({digests:ds.flatMap(d => ['fable','opus'].map(model=>({model,d})))});
  Object.assign(window.api.state, {tab:'trades',model:'fable',page:'fable',index:index(yesterday,prior)});
  sources.dash_index = index(today,yesterday,prior);
  sources.dash_trades = {trades:[], tested:[], book:{updated:yesterday}};
  sources.dash_digest = args => ({built:args.p_d});
  sources.dash_feed_index = [{d:yesterday},{d:prior}];
  sources.dash_feed = [];
  return {...window.api, sources, calls, events, node, advance(){now+=11*60000;}};
}

test('A57-024: refreshing an active book ties its heading to the trade response',async()=>{
  const a = app();
  await a.renderTrades();
  a.advance();
  a.sources.dash_index.book={fable:{updated:prior}};
  a.sources.dash_trades={trades:[],tested:[],book:{updated:today}};
  await a.refreshIndex();
  assert.equal(a.calls.dash_trades,2);
  assert.match(a.node('#freshness').textContent,/2026-12-10/);
  a.advance();
  a.sources.dash_index = new Error('offline');
  await a.events.visibilitychange();
  assert.equal(a.calls.dash_trades,3);
});

test('A57-054: refresh follows the Themes head and preserves an older selection',async()=>{
  for(const date of [null,prior]){
    const a = app();
    Object.assign(a.state,{tab:'themes',date});
    await a.renderThemes();
    a.advance();
    await a.refreshIndex();
    assert.match(a.node('#dateSel').innerHTML,/Thu 10 Dec · latest/);
    assert.equal(a.state.date,date || today);
    assert.equal(a.node('#alertBar').hidden,true);
  }
});

test('A57-054: a nonempty feed listing expires, including when returning from another tab',async()=>{
  for(const date of [null,prior]){
    const a = app();
    a.state.tab='podcast';
    await a.renderFeed('podcast');
    if(date) a.node('#feedDate').onchange({target:{value:date}});
    a.sources.dash_feed_index=[{d:today},{d:yesterday},{d:prior}];
    a.advance();
    await a.refreshIndex();
    assert.equal(a.calls.dash_feed_index,2);
    assert.ok(a.node('#feedDate').innerHTML.includes('value="' + (date || today) + '" selected'));
    a.state.tab='trades';
    a.advance();
    a.state.tab='podcast';
    await a.renderFeed('podcast');
    assert.equal(a.calls.dash_feed_index,3);
  }
});

for (const tab of ['themes','trades']) {
  test('A57-086: '+tab+' handles a rejected read, clears prior figures and can retry',async()=>{
    const a = app(), read = tab==='trades'?a.renderTrades:a.renderThemes;
    a.state.tab=tab;
    await read();
    const name = tab==='trades'?'dash_trades':'dash_digest';
    const good = a.sources[name];
    a.sources[name] = new Error('offline');
    await read();
    // The Trades page opens on Statistics, where the list is hidden: the message must be in the visible panel.
    const body = a.node(tab==='trades'?'#analytics':'#'+tab+'Body');
    assert.match(body.innerHTML,/Could not load.*Retry/s);
    assert.doesNotMatch(body.innerHTML,/Loading|offline/);
    if(tab==='trades') assert.equal(a.node('#tradesBody').textContent,'');
    else assert.equal(a.node('#analytics').innerHTML,'');
    a.sources[name]=good;
    await a.node('#retry-'+tab).onclick();
    assert.doesNotMatch(body.innerHTML,/Could not load|Loading/);
  });
}

test('A57-024: an older trade request never overwrites the winning book',async()=>{
  const a=app();
  let release;
  a.sources.dash_trades=()=>new Promise(resolve=>{release=resolve;});
  const old=a.renderTrades();
  a.sources.dash_trades={trades:[],tested:[],book:{updated:today}};
  await a.renderTrades();
  release({trades:[],tested:[],book:{updated:yesterday}});
  await old;
  assert.match(a.node('#freshness').textContent,/2026-12-10/);
});
