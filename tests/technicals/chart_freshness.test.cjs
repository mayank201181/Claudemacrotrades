// Run after npm ci --prefix tests with node --test tests/technicals/chart_freshness.test.cjs.
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {JSDOM} = require('jsdom');

function page(t, ...scripts) {
  const dom = new JSDOM('<main></main>', {runScripts:'outside-only', pretendToBeVisual:true});
  t.after(() => dom.window.close());
  const w = dom.window;
  w.matchMedia = () => ({addEventListener(){},removeEventListener(){}});
  for (const script of scripts) w.eval(fs.readFileSync(path.join(__dirname,'../../site',script),'utf8'));
  return {w, host:w.document.querySelector('main')};
}
const settle = () => new Promise(resolve => setImmediate(resolve));

for (const lastIsCandle of [false,true]) test('last-value label follows the final mixed bar, candle=' + lastIsCandle, async t => {
  const {w,host} = page(t,'technical-chart-studies.js','technical-charts.js');
  const layers = [];
  // Capture the series settings and the last observation each series would label.
  w.LightweightCharts = {
    ColorType:{Solid:'solid'}, CrosshairMode:{Normal:0},
    createChart: () => ({
      addSeries(_, options) {
        const layer = {options, applyOptions(opts){Object.assign(options,opts);}, setData(points){this.points = points;}};
        layers.push(layer);
        return layer;
      },
      applyOptions(){}, subscribeCrosshairMove(){}, unsubscribeCrosshairMove(){}, remove(){},
      timeScale: () => ({fitContent(){}, subscribeVisibleLogicalRangeChange(){},
        unsubscribeVisibleLogicalRangeChange(){}, getVisibleLogicalRange(){return {from:0,to:1};}})
    })
  };
  const candle = [405,409,399,407.13], close = [null,null,null,395.94];
  const bars = [['2001-01-02',...(lastIsCandle ? close : candle)],['2001-01-03',...(lastIsCandle ? candle : close)]];
  const release = w.MacroDeskCharts.mount(host,{id:'US2Y',group:'Rates'},{
    load: async () => ({asset:'US2Y',frame:'D',horizon:'6M',unit:'bp',status:'fresh',available:{D:['6M'],W:[]},bars})
  });
  await settle();
  assert.equal(host.querySelector('.tc-chart').dataset.state,'ready');
  assert.equal(layers.length,2);
  const labelled = layers.filter(s => s.options.lastValueVisible);
  assert.equal(labelled.length,1);
  const price = labelled[0].points.at(-1);
  assert.equal(price.close ?? price.value,bars.at(-1)[4]);
  release();
});

for (const card of [false,true]) test('never combine readings and dates from different releases, card=' + card, async t => {
  const {w,host} = page(t,'technicals.js');
  const study = {id:'rsi',name:'RSI',help:'RSI',unit:'RSI',flags:{}};
  const asset = {id:'EURUSD',daily:'2001-01-03',status:'fresh',weeklyStatus:'fresh',weekly:'2000-12-29',group:'FX G10'};
  const vote = {net:0,bull:0,bear:0,fresh:0,available:1};
  const index = {schema:1,build_id:'a'.repeat(20),assets:[asset],studies:[study],as_of:asset.daily,
    confluence:{D:{EURUSD:vote},W:{EURUSD:vote}}};
  const cell = [22.125,'bear',[],[],'RSI',1], rows = {[card?'rsi':'EURUSD']:{D:cell,W:cell}};
  const shard = {schema:1,build_id:'b'.repeat(20),[card?'asset':'study']:card?'EURUSD':'rsi',rows};
  let reads=0;
  w.fetch = async url => ({ok:true,json:async () => {
    if (url.endsWith('indicators.json')) { reads++; return index; }
    return shard;
  }});
  await w.MacroDeskTechnicals.render(host,{esc:String,active:()=>true});
  if (card) {
    const picker=host.querySelector('[data-picker]');
    picker.value='EURUSD';
    picker.dispatchEvent(new w.Event('change',{bubbles:true}));
  } else host.querySelector('[data-study="rsi"]').click();
  await settle();
  assert.equal(reads,2);
  assert.equal(host.querySelector('.ti-number'),null);
  const retry = host.querySelector('[data-retry]');
  assert.ok(retry);
  shard.build_id = index.build_id;
  retry.click();
  await settle();
  assert.equal(host.querySelector('.ti-number').textContent,'22.125');
  assert.equal(host.querySelector('[data-retry]'),null);
});
