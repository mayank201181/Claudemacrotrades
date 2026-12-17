// Deterministic inert payloads. No production credentials, instruments, positions or bodies.
const seed = 20261216;
const hour = 3600000;
function sample(now) {
  const iso = (delta = 0) => new Date(now + delta * hour).toISOString();
  const day = i => iso(24*i + 8).slice(0, 10);
  const n = seed % 100;
  const models = ['fable','opus','gemini'];
  const book = {updated:day(0),ingested_at:iso()};
  const fixture = {
    index: {digests: models.slice(0,2).map(model => ({model,d:day(0)})),
      book: Object.fromEntries(models.map(m=>[m,book]))},
    trades: {book, trades:[{pid:'X1',model:models[0],title:'Test row',status:'open',
      tclass:'tactical', opened:day(-4), filled:day(-1),entry:n, direction:1,
      marks:[{d:day(-1),r:0}], log:[], meta:{}, live:{price:n+1,r:1,as_of:iso(-1)}}],
      tested:[{d:day(-1),idea:'Sample',verdict:'not carded'}]},
    digest: {d:day(0), built:iso().slice(11,16),sixty:['Sample'],
      themes:[{n:1,title:'Sample',html:'Fixture'}]},
    feed_index: [{d:day(0)}],
    sources:{youtube:['opus','gemini'],podcast:['opus','gemini'],grok:['grokbot','crowding'],
      substack:['opus'],intraday:['prelondon','preny'],takeaways:['carbon','neon']},
    feed: {d:day(0), subject:'Fixture',
      sections:['Overview','Themes','Open questions'].map(title=>({title,html:'Sample'}))},
    questions: {questions: models.slice(0,2).map(model=>({qid:'X',question:'Sample?',model,
      status:'open',resolves:day(5),last_implied:'50%',last_move:day(-1),net_total:1}))},
    voices: {coverage:{last_bar:day(-1)},leaders:[{voice:'X',name:'Example',
      calls:4,n10:4,hit10:1,clusters10:3,trend_n10:2,trend_hit10:1,n42:0}]},
    review: {rules:[{rid:'X',title:'Test',status:'proposed',apply_after:iso(24)}],
      lessons:[{wk:day(-7),title:'Test',body:'Sample'}]},
    positioning: {asof:iso(),rows:[{id:'TEST',asset:'Example',label:'Synthetic series',
      grp:'FX',kind:'flow',f:'D',v:n,pct:0.5,mv:1,z:0,d:day(-1)}]},
    trend: {run:null,events:[],barriers:[],states:[]},
    country_visitors: [], trade_access_list: [],
  };
  const dates=Array.from({length:50},(_,i)=>day(i-50));
  const index={version:1,asof:day(-1),series:[{id:'TEST',asset_class:'FX',name:'Example',
    aliases:'Test',symbol:'TEST',region:'Global',first:dates[0],last:dates.at(-1),
    rows:dates.length,unit:'price',bar_type:'ohlc',source:'Sample',status:'ok',
    sha256:'0'.repeat(64),stale:0,next:[1,2,3].map(i=>iso(i*24))}]};
  const series={id:'TEST',d:dates,rolls:[]};
  for(const [key,offset] of Object.entries({o:0,h:1,l:-1,c:0}))
    series[key]=dates.map((_,i)=>n+i+offset);
  return {fixture,index,series};
}

// This runs before the real app. No remote script, session, key or private request is needed.
function install({fixture:f,missing}) {
  window.DASH_CONFIG = {};
  const auth={onAuthStateChange(){},getSession: async () =>
    ({data:{session:{access_token:true,user:{id:'sample'}}}})};
  let seen=false;
  window.supabase={createClient:()=>({auth,rpc:async (name,args={})=>{
    const k=name.replace(/^dash_/,'');
    if(missing && k!=='index') return {error:new Error('Unavailable')};
    if(k==='positioning'){
      if(seen) return {data:{asof:'invalid',rows:[{...f.positioning.rows[0],id:'UNVERIFIED'}]}};
      seen=true;
    }
    if(k==='feed') return {data:f.sources[args.p_family].map(source=>({...f.feed,source}))};
    if(k==='trades') return {data:{...f.trades,trades:f.trades.trades.map(t=>({...t,model:args.p_model}))}};
    if(k==='voices') return {data:{...f.voices,scope:args.p_scope}};
    if(!Object.hasOwn(f,k)) throw new Error('Unexpected mock method '+k);
    return {data:f[k]};
  }})};
}
module.exports={sample,install,seed};
