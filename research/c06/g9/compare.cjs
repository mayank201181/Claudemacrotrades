// Compare the audited commit to the current checkout without executing app boot or making requests.
const {readFileSync} = require('node:fs');
const {execFileSync} = require('node:child_process');
const {join} = require('node:path');
const {createRequire} = require('node:module');
const {JSDOM} = createRequire(join(process.cwd(), 'tests/package.json'))('jsdom');
const {receipt,newer,legs,inside,resume,items} = JSON.parse(readFileSync(0, 'utf8'));
const writer = require(join(process.cwd(),'supabase/functions/_shared/yearend.ts'));
const auditBase = '6ca027bde8cb4d2ed9a12dcd4545f297efb6fb85';
const seed = 20261216;
const year = Math.floor(seed / 10000);
const day = d => new Date(Date.UTC(year+1,0,d)).toISOString().slice(0,10);
const checked = Date.parse(receipt.checked_utc);
const prev = day(0), key = 'ye' + year;

async function replay(version) {
  const read = name => version === 'base' ? execFileSync('git',['show',auditBase+':site/'+name], {encoding:'utf8'})
    : readFileSync(join(process.cwd(),'site',name), 'utf8');
  const {window:w} = new JSDOM(read('index.html'), {runScripts:'outside-only',url:'https://example.invalid/'});
  const result = {};
  try {
    let clock = checked;
    w.Date.now = () => clock;
    w.HTMLCanvasElement.prototype.getContext = () => ({});
    w.fetch = async () => ({ok:false});
    w.matchMedia = () => ({});
    w.DASH_CONFIG = {};
    w.supabase = {createClient:() => ({auth:{onAuthStateChange(){}},rpc:async () => ({data:{trades:[]}})})};
    Object.assign(w,{TextEncoder,Blob});
    for (const name of ['health','ytd','history','history-export','history-curves','history-forwards']) {
      w.eval(read(name+'.js').replace('window.MacroDeskHistory = {', 'window.MacroDeskHistory = {stats,'));
    }
    w.eval(read('app.js').replace(/\n  boot\(\);\s*\n\}\)\(\);\s*$/, '\n  window.api={state,bookAsOf,curR,twinHtml,twinStat,tradeDetail,renderTrades};\n})();'));
    const api = w.api;
    Object.assign(api.state,{tab:'trades',period:'ytd'});
    const mark = w.MacroDeskHealth.mark;
    const btn = k => w.document.querySelector('#mainTabs [data-tab='+k+']');
    const warned = k => btn(k).textContent.includes('⚠');
    mark(receipt);
    result.realJobs = {technicals:warned('technicals'), drivers:warned('drivers'), history:warned('history')};
    clock = Date.parse(newer.checked_utc);
    mark(newer);
    result.recheck = {technicals:warned('technicals'), drivers:warned('drivers'), history:warned('history')};
    clock = checked;
    const clean = {checked_utc:receipt.checked_utc, tabs:[{tab:'History', status:'ok', stale:0}]};
    mark(clean);
    mark({...clean,tabs:[]});
    result.missingHistoryFlag = warned('history');
    clock += 3 * 3600000;
    mark(clean);
    result.expiredHistoryFlag = warned('history');
    clock = checked;
    mark(clean);
    await w.MacroDeskHealth.load();
    result.httpErrorFlag = warned('history');
    mark({...clean, tabs:[{tab:'History',status:'fail',repair:'history.yml'}],
      repairs:[{workflow:'history.yml',utc:clean.checked_utc,result:'cap reached'}]});
    result.claimedRetryAtCap = /started automatically|dispatched/.test(btn('history').title);

    const annual = t => w.MacroDeskYTD.ytdView({trades:[t]},day(4));
    const stamp = time => day(1)+' '+time+' SGT';
    const sim = {pid:'SIM', model:'fable', opened:day(-5), filled:day(-4), status:'open'};
    const freeze = {d:prev,r:1.5, mark:seed%19};
    const early = {...sim, filled:stamp('07:59')};
    const closed = {...sim, closed:stamp('07:59'), status:'closed-stop',result_r:-1};
    const card = {...closed,closed:day(3),result_r:1,meta:{[key]:freeze,twin:'test',twin_state:'touch',
      twin_r:2,twin_asof:day(2)+'T00:00:00Z'}};
    const book = {trades:[closed,card]};
    const frozen = api.bookAsOf(book,prev);
    result.asOfLeaksYearEnd = api.tradeDetail(api.bookAsOf(book,day(-1)).trades[1]).includes('Year-end '+year);
    result.earlyExitCountAcrossYears = Number(frozen.trades[0].status===closed.status) + annual(closed).trades.length;
    result.yearEndUsesFreeze = api.curR(frozen.trades[1]) === freeze.r;
    result.earlyFillWithoutBasisFlag = annual(early).period.unmarked.length===1;
    result.earlyFillUsesBookMark = annual({...early,marks:[freeze]}).trades[0].carry?.r===freeze.r;
    result.eightAmNewYear = !annual({...sim,filled:stamp('08:00')}).trades[0].carry;
    const fallback = annual({...sim,marks:[freeze,{d:day(-1),r:-1}]}).trades[0];
    result.latestFallback = fallback.carry?.r===freeze.r;
    const carried = annual(card).trades[0];
    result.twinSummaryAndDetailSameBasis = api.twinHtml(carried).includes('+'+api.twinStat([carried]).card.toFixed(2)+'R</b> on the card');
    result.reconciles = Math.abs(carried.result_r + freeze.r - card.result_r)<1e-9;
    let trials=0, errors=0;
    for (const dir of [-1,1]) for (const r0 of [-2,-1,0,1,2]) for (const r1 of [-3,0,3]) {
      const entry = seed%29, oneR=2;
      const bar = {sd:prev,ts:Date.parse(prev),ce:Date.parse(prev)+22*36e5,c:entry+dir*oneR*r0};
      const ye = writer.yearEndLinear([bar],{entry,oneR,dir,fillTs:Date.parse(sim.filled)},prev,prev);
      const v = annual({...card,result_r:r1,meta:{[key]:ye}}).trades[0];
      trials++;
      if (ye.r !== r0 || v.result_r !== r1-r0 || v.itd.result_r !== r1) errors++;
    }
    result.signedWriterReaderCases = {trials,errors};
    delete w.MacroDeskYTD;
    await api.renderTrades();
    result.ytdMissingScriptShowsITD = /inception to date/.test(w.document.getElementById('periodNote').textContent);

    const curve = w.MacroDeskCurves, history = w.MacroDeskHistory;
    const inputs = legs.map((meta,i) => {
      const tenor = meta.id.split('_').at(-1);
      const d = [day(-18),meta.last], c = [i*2, i*3+1], blank = d.map(() => null);
      return {meta,tenor,market:'UK',family:'GOV',lookup:new Map(d.map((v,j)=>[v,j])),
        data:{id:meta.id,d,c,o:blank,h:blank,l:blank,rolls:[]}};
    });
    const spread = curve.derived(inputs,'2s10s');
    for (const [label, at] of [['pause',inside], ['resume',resume]]) {
      clock = Date.parse(at);
      const stale = x => history.timing(x.meta,clock).overdue;
      result[label] = {input:stale(inputs[0]), spread:stale(spread)};
    }
    const leg = inputs[0];
    leg.meta = {...leg.meta,first:day(-100), prefix:'earlier',prefix_last:day(-50), primary_first:day(-49)};
    const [item] = curve.workbookItems([leg],[{day:leg.data.d[0],label:'As of'}]);
    const extracted = curve.workbookItems([leg,{meta:inputs[1].meta}],[{day:leg.data.d[0],label:'As of'}]);
    result.retainFailedTenor = extracted.length===2 && extracted[1].data.d.length===0;
    const csv = await w.MacroDeskHistoryExport.csvFile(item).text();
    result.prefixStartMatchesIndex = csv.includes(leg.meta.first+' – '+leg.meta.prefix_last);
    result.extractEndLabelled = csv.split('\r\n').find(s => s.startsWith('"As of"')).includes(item.data.d.at(-1));
    const sparse = {d:[day(-60),day(-30),day(0)],c:[1,2,1],h:[null,null,null],l:[null,null,null]};
    const stats = history.stats(sparse,{id:'SIM',asset_class:'Rates',unit:'bp',cadence:'print'},[0,1,2]);
    result.sparseAnnualisesTwoMonthlyPrints = stats.vol != null;
    for (const item of items) if (item.data.spot) w.MacroDeskForwards.enrich(item);
    const workbook = await w.MacroDeskHistoryExport.workbook(items).arrayBuffer();
    const csvs = await Promise.all(items.map(x => w.MacroDeskHistoryExport.csvFile(x).text()));
    console.log(JSON.stringify({version,result,workbook:Buffer.from(workbook).toString('base64'),csvs}));
  } finally { w.close(); }
}
(async()=> { for (const v of ['base','checkout']) await replay(v); })().catch(e=>{console.error(e); process.exitCode=1;});
