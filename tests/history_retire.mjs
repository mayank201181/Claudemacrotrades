// Exercise the private publisher with metadata only. The Blob fixture never
// stores a price or touches a network, and deliberately has no delete method.
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {gzipSync} from 'node:zlib';
import {createStore,HistoryConflict,InvalidHistory} from '../site/lib/history-store.mjs';

const sha = b => createHash('sha256').update(b).digest('hex');
const day = new Date(Date.UTC(2000,0,3)).toISOString().slice(0,10);
const blank = {
  name:'Example',aliases:'',asset_class:'Rates',sub_class:'Government',region:'Test',unit:'bp',
  bar_type:'close',source:'Investing.com',second:'',convention:'',calendar:'FX',roll_note:'',
  licence:'',first:'',last:'',splice:'',checked:'',status:'unavailable',sha256:'',expected:day,
  prefix:'',source_url:'',source_note:'',second_source_url:'',second_source_note:'',prefix_url:'',
  prefix_note:'',primary_first:'',prefix_last:'',rows:0,stale:0,bytes:0,next:[],
  cadence:'daily',raw_lag:0,normal_lag:0,allowances:[],
};
const withHistory = {first:day,last:day,rows:1,bytes:1,sha256:'b'.repeat(64),status:'ok'};
const prior = {...blank,id:'AU10Y',symbol:'23878'};
const official = {...blank,...withHistory,id:'CRV_AU_GOV_10Y',symbol:'FCMYGBAG10D',source:'RBA',
  aliases:'AUD AU10Y 23878 government',sub_class:'Government curve',unit:'%'};

function snapshot(series, run) {
  return gzipSync(JSON.stringify({version:1,asof:day,generated:day+'T21:00:00Z',run,series,
    total_bytes:series.reduce((n,m) => n+m.bytes,0),stale_count:0,
    failed_count:series.filter(m => m.status==='unavailable').length}));
}
function transition(old, next) {
  const original = snapshot(old,'1-1');
  const bytes = snapshot(next,'2-1');
  let writes = 0;
  const store = createStore({
    async get(path) {
      const index = path === 'history/v1/index.gz';
      assert.ok(index || path === 'history/v1/receipts/2-1.gz');
      return {statusCode:200,blob:{etag:'v1'},stream:new Response(index ? original : 'fixture').body};
    },
    async list({prefix}) {
      const blobs = next.filter(s=>s.rows).map(s=>({pathname:prefix+s.id+'/'+s.sha256+'.gz',size:s.bytes}));
      return {blobs,hasMore:false};
    },
    async put(path, body, opts) {
      assert.equal(path,'history/v1/index.gz');
      assert.equal(opts.ifMatch,'v1');
      assert.equal(opts.access,'private');
      assert.ok(bytes.equals(body));
      writes++;
    },
  });
  return {
    async accept() {
      await store.publish(bytes,sha(original));
      assert.equal(writes,1);
    },
    async reject(type=HistoryConflict, expected=sha(original)) {
      await assert.rejects(store.publish(bytes,expected),type);
      assert.equal(writes,0);
    },
  };
}

test('All 39 allowed slots agree with the former publisher registry, excluding every other market and tenor',async()=>{
  const publishers = {
    US:'US Treasury',JP:'Japan MoF',AU:'RBA',CA:'Bank of Canada',NO:'Norges Bank',SG:'MAS',CN:'ChinaBond',
    KR:'AsianBondsOnline',ID:'AsianBondsOnline',PH:'AsianBondsOnline',TH:'AsianBondsOnline',HK:'AsianBondsOnline',
  };
  const excluded = new Set(['AU30Y','CA30Y','NO2Y','PH30Y','TH30Y','HK5Y']);
  const csv = readFileSync(new URL('../history/benchmarks.csv',import.meta.url),'utf8');
  const [header,...lines] = csv.trim().split(/\r?\n/).map(row=>row.split(','));
  const slots = [], curves = [];
  for (const [country,,...codes] of lines) {
    for (const [j,symbol] of codes.entries()) {
      if (!symbol) continue;
      const tenor = header[j+2], id = country + tenor;
      const old = {...prior,id,symbol};
      const source = publishers[country] || (country === 'MY' ? 'Bank Negara Malaysia' : 'Other');
      const node = {...official,id:'CRV_'+country+'_GOV_'+tenor,source,aliases:id+' '+symbol+' fixture'};
      if (!publishers[country] || excluded.has(id)) {
        await transition([old,node],[node]).reject();
      } else {
        slots.push(old);
        curves.push(node);
      }
    }
  }
  assert.equal(slots.length,39);
  await transition([...slots,...curves],curves).accept();
});

test('Every identity and exact alias token is mandatory for a retirement',async()=>{
  const invalid = [
    {id:'AU010Y'},{id:'AU30Y'},{symbol:'23870'},{symbol:'023878'},{source:'Another'},
    {asset_class:'FX'},{sub_class:'Swap'},{unit:'%'},{primary_first:day},{prefix_last:day},
  ];
  for (const change of invalid) {
    const old = {...prior,...change};
    const next = {...official,aliases:old.id+' '+old.symbol};
    await transition([old,next],[next]).reject();
  }
  for (const change of [{id:'CRV_AU_GOV_2Y'},{id:'CRV_CA_GOV_10Y'},{id:'CRV_AU_SWAP_10Y'},
    {asset_class:'FX'},{unit:'bp'},{source:'Another'},{sub_class:'Government'},
    {aliases:'AU10Y'},{aliases:'23878'},{aliases:'AU10Y 238780'},{aliases:'XAU10Y 23878'},
    {aliases:'au10y 23878'},{aliases:'AU10Y,23878'}]) {
    const next = {...official,...change};
    await transition([prior,next],[next]).reject();
  }
});

test('A valid retirement cannot bypass snapshot or coverage protection for any ticker',async()=>{
  await transition([{...prior,...withHistory},official],[official]).reject();
  const unrelated = {...prior,id:'UNRELATED'};
  await transition([prior,official,unrelated],[official]).reject();
  await transition([prior,official,{...unrelated,...withHistory}],[official]).reject();
  const empty = {...official,rows:0,bytes:0,first:'',last:'',sha256:'',status:'unavailable'};
  await transition([prior,official],[empty]).reject();
  await transition([prior,empty],[empty]).accept();
  await transition([prior,official],[official]).reject(HistoryConflict,'c'.repeat(64));
  for (const change of [{bytes:1},{rows:1},{first:day},{last:day},{sha256:'a'.repeat(64)}]) {
    await transition([{...prior,...change},official],[official]).reject(InvalidHistory);
  }
});

test('A changed rule for DTCC trades may leave one day in twenty without a rate, and nothing else may shorten a series',async()=>{
  const long = {...official,first:'1999-01-04',rows:100,convention:'Whole day'};
  const swap = {...long,source:'DTCC public CFTC Part 43',cadence:'print'};
  const late = {...swap,convention:'Late trades'};
  await transition([swap],[{...late,rows:95}]).accept();
  await transition([swap],[{...late,rows:94}]).reject();
  await transition([swap],[{...swap,rows:99}]).reject();
  await transition([swap],[{...late,rows:95,first:day}]).reject();
  await transition([long],[{...long,rows:99,convention:'Other'}]).reject();
});
