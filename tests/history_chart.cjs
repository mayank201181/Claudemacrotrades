'use strict';
const assert = require('node:assert/strict');
global.window = {};
require('../site/history-chart.js');
const {horizon, interval, aggregate, change} = window.MacroDeskHistoryChart;
const from = '1976-01-01', to = '2024-02-29';
const tenors = horizon(from,to);
assert.deepEqual(Object.keys(tenors),['1M','3M','6M','1Y','2Y','5Y','10Y','20Y','Max']);
assert.deepEqual(Object.keys(horizon('2024-01-31',to)),['Max']);
assert.equal(horizon('2010-01-01','2024-03-31')['1M'],to);
assert.equal(tenors['1Y'],'2023-02-28');
assert.equal(interval(tenors['2Y'],to),'Daily');
assert.equal(interval(tenors['20Y'],to),'Weekly');
assert.equal(interval(tenors.Max,to),'Monthly');
assert.equal(change({asset_class:'Rates',unit:'%'},0,.5),'+50.00 bp');
assert.equal(change({asset_class:'Rates',unit:'bp'},100,50),'-50.00 bp');
assert.equal(change({asset_class:'FX',unit:'price'},2,3),'+50.00%');
assert.equal(change({asset_class:'Commodities',unit:'price'},-1,3),'Change n/a');

// Generated fixture. The splice sits midweek, then prices cross a weekend.
const data = {d:[],o:[],h:[],l:[],c:[],rolls:[]};
for (let i=0; i<8; i++) {
  const day = new Date(Date.UTC(2024,0,1+i));
  if (!(day.getUTCDay() % 6)) continue;
  data.d.push(day.toISOString().slice(0,10));
  data.o.push(i<2 ? null : i); data.h.push(i<2 ? null : i+1);
  data.l.push(i<2 ? null : i-1); data.c.push(i+.5);
}
data.rolls.push(data.d[3]);
const weekly = aggregate(data,from,to,'Weekly',data.d[2]);
assert.equal(weekly.length,3);
assert.equal(weekly[0].open,null);
assert.equal(weekly[0].close,data.c[1]);
assert.equal(weekly[1].splice,data.d[2]);
assert.equal(weekly[1].open,data.o[2]);
assert.equal(weekly[1].high,Math.max(...data.h.slice(2,5)));
assert.equal(weekly[1].low,Math.min(...data.l.slice(2,5)));
assert.equal(weekly[1].close,data.c[4]);
assert.deepEqual(weekly[1].rolls,data.rolls);
assert.equal(weekly[2].first,data.d[5]);
assert.equal(aggregate(data,data.d[2],data.d[4],'Daily').length,3);
assert.equal(aggregate(data,data.d[2],to,'Monthly').length,1);
console.log('History chart tenors, changes, mixed bars, splice and roll checks passed.');
