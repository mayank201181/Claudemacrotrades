// Exercise the actual compressed index wire using only generated metadata.
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {gzipSync, gunzipSync} from 'node:zlib';
import {createReader} from '../site/api/history/read.mjs';
import {createStore, InvalidHistory, validateIndex} from '../site/lib/history-store.mjs';

const pack = value => gzipSync(JSON.stringify(value));
const day = d => new Date(Date.UTC(2000,0,d)).toISOString().slice(0,10);
const reference = {name:'FRED', url:'https://fred.stlouisfed.org/graph/fredgraph.csv?id=FIXTURE'};

function fixture() {
  const result = {status:'pass', n:3, failures:0, worst:0, date:'', reason:'', unit:'count', confirmed:0, rolls:0};
  const skip = {...result, status:'skip', n:0, reason:'no_overlap'};
  const fail = {...result, status:'fail', failures:1, worst:7, date:day(4), reason:'other_spread', unit:'bp'};
  const accuracy = {scope:'recent', from:day(3), through:day(5), gaps:0, reference:{...reference},
    checks:{jumps:{...result, confirmed:1, rolls:1}, fx_triangle_close:fail, publisher_sample:skip},
    prior:{secondary:{...fail, date:day(2), reason:'close_mismatch'}}};
  const row = {id:'AAABBB', name:'Generated', aliases:'fixture', asset_class:'FX', sub_class:'Cross',
    region:'Global', unit:'price', bar_type:'close', source:'Generated', symbol:'Fixture', second:'',
    convention:'', calendar:'FX', roll_note:'', licence:'Fixture', prefix:'', splice:'', checked:'',
    first:day(1), last:day(5), expected:day(5), rows:5, status:'ok', sha256:'a'.repeat(64), bytes:100,
    source_url:'', source_note:'', second_source_url:'', second_source_note:'', prefix_url:'', prefix_note:'',
    primary_first:day(1), prefix_last:'', next:[], cadence:'daily', stale:0, raw_lag:0, normal_lag:0,
    allowances:[], accuracy};
  const counts = {jumps:{covered:1,pass:1,sessions:3}, publisher_sample:{covered:0,skip:1,sessions:0},
    fx_triangle_close:{covered:1,fail:1,sessions:3}};
  const fx = [{pair:row.id, date:fail.date, bp:fail.worst, reason:fail.reason}];
  return {version:1, run:'1-1', asof:row.last, generated:row.last+'T23:00:00Z', total_bytes:row.bytes,
    stale_count:0, failed_count:0, series:[row],
    accuracy_report:{window:'append',counts,recent:structuredClone(counts),fx,recent_fx:structuredClone(fx)}};
}
function rejects(change) {
  const doc = fixture(), row = doc.series[0];
  change(doc,row,row.accuracy,doc.accuracy_report);
  assert.throws(() => validateIndex(pack(doc)), InvalidHistory, String(change));
}

test('Original, timed, append and full private indices survive the gzip round trip', () => {
  const doc = fixture(), row = doc.series[0];
  const check = () => assert.deepEqual(validateIndex(pack(doc)),doc);
  check(); // A failed accuracy check is neither a stale series nor a failed download.
  row.accuracy.scope = 'full';
  row.accuracy.from = row.first;
  row.accuracy.prior = {};
  delete row.accuracy.reference;
  doc.accuracy_report.window = 'full';
  check();
  delete doc.accuracy_report;
  delete row.accuracy;
  check();
  for (const field of ['cadence','raw_lag','normal_lag','allowances']) delete row[field];
  check();
});

test('A report needs timed results on every row and preserves the existing clock checks', () => {
  rejects(d => delete d.accuracy_report);
  rejects((d,r) => delete r.accuracy);
  rejects((d,r) => {
    d.series.push({...r,id:'BBBCCC',accuracy:undefined});
    d.total_bytes += r.bytes;
  });
  rejects((d,r) => {
    for (const k of ['cadence','raw_lag','normal_lag','allowances']) delete r[k];
  });
  rejects((d,r) => r.raw_lag++);
  rejects(d => d.failed_count++);
  rejects(d => d.stale_count++);
});

test('Price vectors and extra aliases cannot enter the index or any nested accuracy object', () => {
  for (const target of [(d,r,a,p)=>d,(d,r)=>r,(d,r,a)=>a,(d,r,a)=>a.reference,
    (d,r,a)=>a.checks,(d,r,a)=>a.checks.jumps,(d,r,a)=>a.prior.secondary,
    (d,r,a,p)=>p,(d,r,a,p)=>p.recent.jumps,(d,r,a,p)=>p.fx[0]]) {
    for (const key of ['prices','aliases']) {
      rejects((...args) => target(...args)[key] = Array.from({length:3},(_,i)=>i));
    }
  }
});

test('Only named publisher locators are accepted, with no arbitrary host or extra URL arguments', () => {
  const doc = fixture();
  const from = day(3), to = day(5);
  const start = from.replaceAll('-',''), end = to.replaceAll('-','');
  const treasury = 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/' +
    'daily-treasury-rate-archives/par-real-yield-curve-rates-';
  for (const [name,url] of [
    ['Nasdaq','https://api.nasdaq.com/api/quote/FIXTURE/historical?assetclass=etf&limit=20000&fromdate='+from+'&todate='+to],
    ['TWSE','https://www.twse.com.tw/rwd/en/afterTrading/FMTQIK?date='+end+'&response=json'],
    ['China Securities Index','https://www.csindex.com.cn/csindex-home/perf/index-perf?indexCode=000001&startDate='+start+'&endDate='+end],
    ['Nikkei Indexes','https://indexes.nikkei.co.jp/nkave/historical/nikkei_stock_average_daily_en.csv'],
    ['Federal Reserve H.15','https://www.federalreserve.gov/releases/h15/'],
    ['Treasury real 10Y',treasury+'2024.csv'],
    ['Treasury 10Y par less real',treasury+'2003-2023.csv'],
    ['New York Fed','https://markets.newyorkfed.org/api/rates/secured/sofr/search.json?startDate='+from+'&endDate='+to],
  ]) {
    doc.series[0].accuracy.reference = {name,url};
    assert.doesNotThrow(() => validateIndex(pack(doc)),name);
    rejects((d,r,a) => a.reference = {name,url:url+'#extra'});
  }
  for (const url of [
    reference.url.replace('https:','http:'), reference.url.replace('.org/','.org.invalid/'),
    reference.url.replace('//','//user@'), reference.url+'#extra', reference.url+'&token=fixture',
    reference.url.replace('FIXTURE','%26redirect%3Dfixture'), 'https://fred.stlouisfed.org/',
    'https://example.invalid/', null, [reference.url],
  ]) rejects((d,r,a) => a.reference.url = url);
  rejects((d,r,a) => a.reference.name = 'Nasdaq');
  rejects((d,r,a) => a.reference = null);
});

test('Result shapes, codes, reasons, units, dates and sample counts fail closed', () => {
  rejects((d,r,a) => a.scope = 'daily');
  rejects((d,r,a) => a.from = day(6));
  rejects((d,r,a) => a.gaps = -1);
  rejects((d,r,a) => a.checks = []);
  rejects((d,r,a) => a.checks.unrecognised = a.checks.jumps);
  rejects((d,r,a) => a.prior.secondary = a.checks.jumps);
  rejects((d,r,a) => a.checks.jumps.confirmed = 3);
  rejects((d,r,a) => a.checks.publisher_sample.n = 1);
  rejects((d,r,a) => a.checks.jumps.worst = 1);
  for (const edit of [{unit:'price'}, {reason:'provider message'}, {reason:['other_spread']},
    {worst:[1]}, {worst:null}, {worst:1e13}, {status:'pass'}, {date:''}, {date:'2001-02-29'},
    {n:3.5}, {failures:0}, {failures:4}, {rolls:1}, {confirmed:1}, {confirmed:undefined}]) {
    rejects((d,r,a) => Object.assign(a.checks.fx_triangle_close,edit));
  }
});

test('Both windows require bounded counts and at most ten known cross-pair diagnostics', () => {
  rejects((d,r,a,p) => p.window = 'other');
  for (const name of ['counts','recent']) {
    for (const edit of [{pass:2}, {covered:0}, {sessions:0}, {fail:-1}, {skip:1}, {skip:0.5}]) {
      rejects((d,r,a,p) => Object.assign(p[name].jumps,edit));
    }
    rejects((d,r,a,p) => p[name].unknown = p[name].jumps);
  }
  for (const name of ['fx','recent_fx']) {
    for (const edit of [{pair:'BBBCCC'}, {bp:'7'}, {bp:null}, {date:'bad'}, {reason:'close_mismatch'}]) {
      rejects((d,r,a,p) => Object.assign(p[name][0],edit));
    }
    rejects((d,r,a,p) => p[name] = Array(11).fill(p[name][0]));
  }
  rejects((d,r,a,p) => r.id = p.fx[0].pair = p.recent_fx[0].pair = 'AAAUSD');
});

test('The index route keeps the report behind membership and rejects malformed Blob bytes', async () => {
  const doc = fixture();
  let reads = 0;
  const store = createStore({async get(path,options) {
    ++reads;
    assert.equal(options.access,'private');
    assert.match(path,/\/index\.gz$/);
    return {statusCode:200,blob:{etag:'fixture'},stream:new Response(pack(doc)).body};
  }});
  const reader = createReader(async token => token === 'fixture' ? 200 : 403,store);
  const get = token => reader(new Request('https://desk.invalid/api/history/read',{
    headers:{'Accept-Encoding':'gzip',...(token ? {Authorization:'Bearer '+token} : {})},
  }));
  assert.equal((await get()).status,401);
  assert.equal((await get('outsider')).status,403);
  assert.equal(reads,0);
  const ok = await get('fixture');
  assert.equal(ok.status,200);
  assert.match(ok.headers.get('Cache-Control'),/private, no-store/);
  assert.deepEqual(JSON.parse(gunzipSync(await ok.arrayBuffer())),doc);
  doc.accuracy_report.fx[0].pair = 'BBBCCC';
  const bad = await get('fixture');
  assert.equal(bad.status,503);
  assert.deepEqual(await bad.json(),{});
});


test('Only append reports can retain one dated full summary', () => {
  const doc=fixture(), p=doc.accuracy_report;
  p.baseline={asof:day(3), counts:p.counts, fx:p.fx};
  assert.ok(validateIndex(pack(doc)));
  p.window='full';
  assert.throws(()=>validateIndex(pack(doc)),InvalidHistory);
  p.window='append';
  p.baseline.payload=[];
  assert.throws(()=>validateIndex(pack(doc)),InvalidHistory);
});

test('FX diagnostics require two listed USD legs and bounded open and close aggregates',()=>{
  const doc=fixture(), summary=doc.accuracy_report;
  for (const id of ['USDAAA','AAAUSD','USDBBB','BBBUSD']) {
    doc.series.push({...doc.series[0],id});
    doc.total_bytes+=doc.series[0].bytes;
  }
  const open={n:18,carry:2,median:1,p90:2,max:7,before:2,flagged:1,confirmed:1,extension:1.2345,cause:'review_gap'};
  const close={n:0,carry:1,median:null,p90:null,max:null,before:0,flagged:0,confirmed:0,extension:0,cause:'no_overlap'};
  const row={pair:'AAABBB',left:'AAAUSD',right:'USDBBB',base:5,basis:'bid',open,close};
  const accept=(rows)=>{summary.fx_review=rows;assert.deepEqual(validateIndex(pack(doc)),doc);};
  const deny=(rows)=>{summary.fx_review=rows;assert.throws(()=>validateIndex(pack(doc)),InvalidHistory);};
  accept([]);
  accept([row]);
  accept([{...row,left:'USDAAA',right:'BBBUSD',open:{...open,before:1,flagged:0,cause:'recurrent_spread'}}]);
  const unresolved={...open,flagged:2,confirmed:0,extension:0};
  accept([{...row,basis:'mixed',base:30,open:{...unresolved,cause:'onshore'}}]);
  accept([{...row,basis:'hourly',base:12,open:{...unresolved,cause:'alternate_disagrees'}}]);
  accept([{...row,open:{...open,extension:5},close:{...open,extension:3}}]);
  for (const rows of [null,{},[null],[row,row],[[row]],['payload']]) deny(rows);
  for (const change of [{left:'USDBBB'},{right:'AAAUSD'},{pair:'AAACCC'},{pair:'AAAUSD'},
    {left:'XXXUSD'},{basis:'unknown'},{base:99},{open:null},{prices:[1,2,3]},
    {close:{...close,median:1}},{base:30},{basis:'mixed'},{basis:'hourly'},
    {close:{...open,extension:3.0001}},{open:{...unresolved,cause:'mixed_cut'}}]) deny([{...row,...change}]);
  for (const change of [{median:3},{median:null},{median:[1]},{median:-1},{median:1.00001},{max:1},
    {carry:3},{n:19},{n:0},{n:1.5},{carry:-1},{before:20},{confirmed:2},{flagged:0},
    {extension:0},{extension:5.0001},{extension:-1},{extension:1.00001},{cause:'within_band'},
    {cause:'unapproved'}, {cause:'no_overlap'}, {date:day(1)}, {values:[1,2,3]}]) {
    deny([{...row,open:{...open,...change}}]);
  }
  summary.fx_review=[row];
  doc.series=doc.series.filter(m=>m.id!=='AAAUSD');
  doc.total_bytes-=doc.series[0].bytes;
  assert.throws(()=>validateIndex(pack(doc)),InvalidHistory);
});

function reviewed(doc) {
  const verdicts = {since:day(3),groups:[
    {check:'secondary',verdict:'EXPLAINED',reason:'fx_roll',dates:[day(1),day(2)]},
    {check:'secondary',verdict:'UNRESOLVED',reason:'fx_secondary',dates:[day(3)]},
    {check:'fx_triangle_close',verdict:'UNRESOLVED',reason:'fx_roll_only',dates:[day(4)]},
    {check:'integrity',verdict:'FIXED',reason:'verified_repair',dates:[day(4)]},
  ]};
  doc.series[0].accuracy.verdicts=verdicts;
  return verdicts;
}

test('Private review permits only typed reason codes, dates and dispositions',()=>{
  const doc=fixture(), review=reviewed(doc);
  assert.deepEqual(validateIndex(pack(doc)),doc);
  review.since='';
  review.groups[2].reason='fx_mixed';
  assert.deepEqual(validateIndex(pack(doc)),doc);
  const reject=change=>rejects(d=>change(reviewed(d)));
  for (const bad of [{since:day(1)+'T00:00Z'}, {groups:null}, {groups:[]},
    {groups:[null]}, {since:null}, {payload:[]}]) reject(v=>Object.assign(v,bad));
  for (const bad of [{check:'other'},{reason:'publisher text'},{reason:'fx_primary'},{reason:'fx_roll_only'},{reason:'fx_mixed'},
    {verdict:'FIXED'}, {verdict:'ok'},{reason:'unconfirmed_move'}, {price:[]},
    {dates:null},{dates:[]},{dates:'date'},{dates:[null]},{dates:['2001-02-29']},
    {dates:[day(2),day(1)]},{dates:[day(2),day(2)]},{dates:[day(3)]}])
    reject(v=>Object.assign(v.groups[0],bad));
  reject(v=>v.groups.push({...v.groups[0],dates:[day(5)]}));
  reject(v=>v.groups.splice(2,1)); // A raw failure cannot disappear from the review.
  reject(v=>v.groups.splice(0,2));
  reject(v=>v.groups[3].reason='fx_roll');
  reject(v=>v.groups[3].reason='mask_recount');
  reject(v=>v.groups[0].reason='official_holiday');
  reject(v=>v.groups[1].reason='verified_repair');
});

test('Forward inversion reasons can only describe unresolved forward term findings',()=>{
  for (const reason of ['fwd_opposite','fwd_printed','fwd_divergent','fwd_async','fwd_bucket']) {
    const doc=fixture(), group={check:'fwd_term',verdict:'UNRESOLVED',reason,dates:[day(5)]};
    reviewed(doc).groups.push(group);
    assert.deepEqual(validateIndex(pack(doc)),doc);
    for (const bad of [{check:'secondary'},{verdict:'EXPLAINED'},{verdict:'FIXED'},{reason:'fwd_new'}])
      rejects(d=>reviewed(d).groups.push({...group,...bad}));
    rejects(d=>{d.series[0].accuracy.checks.fx_triangle_close.reason=reason;});
  }
});

test('No cross-check activity needs no invented dates',()=>{
  const doc=fixture(), a=doc.series[0].accuracy;
  a.checks={integrity:a.checks.jumps};
  a.checks.integrity={...a.checks.integrity,confirmed:0,rolls:0};
  a.prior={};
  a.verdicts={since:day(3),groups:[]};
  assert.deepEqual(validateIndex(pack(doc)),doc);
});
