const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const {JSDOM} = require('jsdom');

test('COT labels the weekly and immediately previous release separately', async () => {
  const {window:w} = new JSDOM('<main></main>', {runScripts:'outside-only'});
  try {
    const meta = {report_date:'2026-12-21', generated:'2026-12-23T20:31:00Z', source:'synthetic'};
    const row = {d:meta.report_date, key:'UNIT', name:'Synthetic', report:'tff', grp:'G10',
      flow_leg:'Mon vs Mon', wk_ago:'2026-12-14', prev:'2026-12-16',
      g:{lev:{net:7,chg:1,chg_last:50,flow_n:155,fz:1.5}}};
    w.Date.now = () => Date.parse(meta.generated);
    w.fetch = async () => ({ok:true,json:async () => ({meta, rows:[row]})});
    w.eval(fs.readFileSync('site/cftc.js','utf8'));
    const el = w.document.querySelector('main');
    w.MacroDeskCftc.render(el,{active:()=>true,esc:String,store:()=>null});
    await new Promise(resolve => setImmediate(resolve));
    const target = el.querySelector('tr[data-id=UNIT]');
    assert.match(target.textContent, /Mon vs Mon/);
    assert.match(target.textContent, /n 155/);
    target.click();
    assert.match(el.textContent, /Δ wk Mon vs Mon from 2026-12-14 · Δ last Mon vs Wed 2026-12-16/);
  } finally {
    w.close();
  }
});

test('legacy semiweekly editions cannot display a matched z or rank in the summary or detail', async () => {
  const {window:w} = new JSDOM('<main></main>', {runScripts:'outside-only'});
  try {
    const meta = {report_date:'2026-12-21', generated:'2026-12-23T20:31:00Z', source:'synthetic'};
    const row = {d:meta.report_date, key:'UNIT', name:'Synthetic', report:'tff', grp:'G10',
      wk_ago:'2026-12-16', prev:'2026-12-16', g:{lev:{net:7,chg:1,chg_last:50,fz:4.5}}};
    w.Date.now = () => Date.parse(meta.generated);
    w.fetch = async () => ({ok:true,json:async () => ({meta, rows:[row]})});
    w.eval(fs.readFileSync('site/cftc.js','utf8'));
    const el = w.document.querySelector('main');
    w.MacroDeskCftc.render(el,{active:()=>true,esc:String,store:()=>null});
    await new Promise(resolve => setImmediate(resolve));
    el.querySelector('tr[data-id=UNIT]').click();
    assert.match(el.textContent, /legacy Δ · Flow z withheld/);
    assert.match(el.textContent, /awaiting matched flows/);
    assert.doesNotMatch(el.textContent, /\+4\.5/);
  } finally {
    w.close();
  }
});
