// npm ci --prefix tests && node --test tests/attention_words.test.cjs
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const {JSDOM} = require('jsdom');
const site = name => readFileSync(path.join(__dirname,'../site/'+name+'.js'),'utf8');

function page() {
  const w = new JSDOM('<main></main>',{url:'https://desk.invalid/',runScripts:'outside-only'}).window;
  for (const name of ['attention-strip','attention-words','attention']) w.eval(site(name));
  return w;
}
const row = (tab,label,signal,pctl,reason,x={},more={}) =>
  ({tab,id:label.split(' ')[0],label,signal,score:99,pctl,chg_1w_sd:null,chg_1m_sd:null,obs_date:'2026-12-24',reason,x:{n:156,...x},...more});
const count = (low,high,tails=low+high) => row('technicals','EURJPY · Weekly Extreme count','CONFLUENCE',99.78,
  `count p99.78 vs 232 prior bars · ${tails}/19 studies in the outer 2%`,{frame:'W',study:'donchian55',n_low:low,n_high:high,direction:-1});

// [row, what the sentence must say]. Values are invented, the shapes are those the jobs publish.
const cases = {
  'a price far below its high':[row('technicals','SILVER_FUT · Daily Gap to prior 52w high / ATR','EXTREME LOW',0,'p0',{frame:'D',study:'highlow52',n:1071}),
    /^Silver \(futures\) is further below its earlier 52-week high than on any of the past 1,071 days/],
  'a count of low indicators beside percentile 100':[count(10,0),
    /^10 of EURJPY’s 19 weekly indicators are at an extreme low at the same time\. The score ranks how many are extreme, not the price\.$/],
  'a count mostly on one side':[count(6,1,8),/^8 of .* at an extreme, mostly on the low side \(6 low, 1 high\)/],
  'a count on both sides':[count(4,3),/not on one side \(4 low, 3 high\)/],
  'a rank just short of the record':[row('technicals','AUDCAD · Daily EMA 20/50','EXTREME LOW',.08,'',{frame:'D',study:'ema2050'}),/lower against its 50-day exponential average than on 99% of/],
  'strength without a side':[row('technicals','GBPSGD · Daily ADX (14)','EXTREME HIGH',100,'',{frame:'D',study:'adx'}),/strength, not direction/],
  'a rare event':[row('technicals','SX5E · Daily Supertrend gap / ATR','RARE EVENT',91,'Supertrend flipped up (20 in 1260 prior bars)',
    {frame:'D',study:'supertrend',event:'Supertrend flipped up'}),/“Supertrend flipped up”\. It came up on only 20 of the past 1,260 days/],
  'a first event':[row('technicals','WTI · 4H DeMark','NEW',53,'22:00 UTC · Downside setup 9 (0 in 504 prior same-hour bars)',
    {frame:'H4',study:'td',event:'Downside setup 9'}),/had not come up on any of the past 504 readings at this hour/],
  'analogs that disagree':[row('analogs','HYG · Path disagreement','EXTREME HIGH',98.7,'',{metric:'dispersion'}),
    /most like HYG’s recent chart went very different ways .* no clear guide\. “High” means disagreement, not a high price/],
  'analogs that agree':[row('analogs','CAC · Path disagreement','EXTREME LOW',0,'',{metric:'dispersion'}),/unusually alike.*does not show which way/],
  'past paths that all rose':[row('analogs','CAC · Past paths agree','5 OF 5 ROSE',100,'5 of 5 rose, normally 60% of the time',{metric:'agreement',up:5,usual:60.5}),
    /^All five past periods most like CAC’s recent chart were followed by a rise .* any 60 sessions in this market end in a rise about 60% of the time\.$/],
  'past paths that all fell':[row('analogs','US2Y10Y · Past paths agree','5 OF 5 FELL',98,'',{metric:'agreement',up:0,usual:54}),/followed by a fall .* end in a fall about 54%/],
  'analogs that moved apart':[row('analogs','DAX · Path disagreement','SURGE',96,'',{metric:'dispersion'},{chg_1w_sd:2.8,chg_1m_sd:1}),/disagree much more .* than they did a week ago/],
  'no good match':[row('analogs','KRE · Match distance','EXTREME HIGH',99.4,'',{metric:'distance'}),/worse fit than in 99% of the past 156 weeks/],
  'the same matches':[row('analogs','DXY · Episode turnover','EXTREME LOW',1.9,'0 of 5 new episodes vs 2026-12-17',{metric:'turnover'}),/^None of the 5/],
  'a sign change in positioning':[row('cftc','ZAR · Legacy non-commercial','FLIP',5.8,'3y net p5.8 (net short)',{group:'nc',flip:'long to short'}),/^Large speculators went from net long to net short in ZAR futures/],
  'a lower decile left':[row('cftc','SPX · Dealers','FLIP',75,'3y net p75.5 (net short)',{group:'dealer',flip:'bottom decile to middle'}),/from the bottom tenth to the middle .* Dealers are net short/],
  'the smallest long':[row('cftc','BOND · Asset managers','EXTREME LOW',0,'3y net p0 (net long)',{group:'am'}),/less net long in US long bond futures and options than in any/],
  'the smallest short':[row('cftc','PLAT · Legacy commercial','EXTREME HIGH',99.4,'3y net p99.4 (net short)',{group:'cm'}),/less net short in platinum futures and options than in 99%/],
  'a trend spread':[row('trend','UST30Y yield · MA20−MA100','EXTREME HIGH',100,'',{metric:'primary',n:624}),/^UST30Y yield’s 20-day average is higher against its 100-day average than on any of the past 624 days/],
  'a trend change':[row('trend','SPX · 5/35 strength','FLIP',44,'5/35 down → up. +0.60 ATR',{metric:'short'}),/short-term trend .* turned from down to up/],
  'a falling but high vol':[row('vol','GLD 1M Vega','DROP',91.4,'',{metric:'iv',first:'2009-09-18'},{chg_1w_sd:-.9,chg_1m_sd:-2.2}),
    /fallen unusually fast over the past month and is still higher than on 91% of days since 2009/],
  'a weaker pair':[row('hybrid','A down / B up · 3M (1Y)','FLIP',2,'Sign flip: excess +5.2 → -10.1 pp · joint 1.1% vs 11.2% independent',
    {a:'A',b:'B',adir:-1,bdir:1,tenor:63,original_signal:'correl_fall'}),/less often: 1\.1% of the time, against 11\.2% by chance/],
  'a pair more common':[row('hybrid','A up / B up · 1M (1Y)','SURGE',99,'Joint 9.8% → 65.2% · legs +58.9 pp',
    {a:'A',b:'B',adir:1,bdir:1,tenor:21,original_signal:'joint_surge'}),/unusually common: 65\.2% .* against 9\.8%/],
  'scanner positioning':[row('scanner','HenryHub (managed money) · CFTC net','LOW',3.9,'',{study:'CFTC'}),/^Managed money’s net position in Henry Hub gas futures and options is shorter than in 96%/],
  'a one-day move':[row('moves','SPX','SURGE',99,'1d move +3.1 sd vs 500 prior moves'),/large move up in one day: 3\.1 standard deviations/],
  'a type added later':[row('newtab','ABC · Something','NEW',97,''),/^ABC, Something: this reading ranks at 97 on a scale/],
  'a known type with a changed reason':[row('cftc','ZAR · Dealers','FLIP',5,'reworded',{group:'dealer',flip:null}),/this reading ranks at 5/],
};
for (const [name,[r,want]] of Object.entries(cases)) test('the sentence for '+name,() => {
  const said = page().MacroDeskAttentionWords(r);
  assert.match(said,want);
  assert.doesNotMatch(said,/undefined|null|NaN|\bbuy\b|\bsell\b/i);
});

test('the sentence tops its row, opens the same tab and follows Show all',async () => {
  const w = page(), el = w.document.querySelector('main'), built = '2026-12-25T06:00:00Z';
  const rows = Array.from({length:21},(_,i) => ({...cases['a price far below its high'][0],id:'M'+i,link:'?view=technicals'}));
  w.Date.now = () => Date.parse(built);
  w.fetch = async () => ({ok:true,json:() => ({built_at:built,as_of:'2026-12-25',rows})});
  await w.MacroDeskAttentionTab.render(el,{active:() => true});
  el.querySelector('[data-view=desk_attention]').click();
  await new Promise(resolve => setImmediate(resolve));
  const says = [...el.querySelectorAll('.att-say')];
  assert.equal(says.length,21);
  assert.ok(says.every(s => s.nextElementSibling.dataset.id && s.hidden === s.nextElementSibling.hidden && s.title));
  assert.equal(says.filter(s => !s.hidden).length,20);
  el.querySelector('button.ghost').click();
  assert.equal(el.querySelectorAll('.att-say:not([hidden])').length,21);
  w.close();
});
