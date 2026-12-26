// Synthetic C4 desktop and phone DOM checks. No provider or account access.
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const {JSDOM} = require('jsdom');

const seed = String(20261219);
const end = Date.UTC(+seed.slice(0,4), +seed.slice(4,6)-1, +seed.slice(6)-1, 22);
const stamp = minutes => new Date(end + minutes*60000).toISOString();
const position = stamp(-2*1440).slice(0,10);
const day = stamp(0).slice(0,10);
const entry = (frame, expiry, extra) => ({frame, bar_end_utc:stamp(0), stale_after:stamp(expiry),
  momentum:true, cta:[], ...extra});
const flag = extra => ({asset:'USDJPY', contract:'JPY', group:'lev', obs_date:position, release_utc:stamp(-90),
  net_side:1, z:1.8, pctl:89, tail:1, quote_side:-1,
  confirmations:[entry('D',120,{momentum:false,cta:['ma5_35','donchian20']}),entry('H4',60)], ...extra});

async function setup(t, flags, extra={}) {
  const {window:w} = new JSDOM('<nav id="mainTabs"><button data-tab="trend"></button></nav><main></main>',
    {runScripts:'outside-only',url:'https://desk.invalid/'});
  const row = {tab:'trend',label:'USDJPY',signal:'FLIP',score:75,obs_date:day,stale:false,x:{instrument:'USDJPY'},
    link:'?view=trend',reason:'Sample alert',squeezes:flags};
  const report = {rows:[row],count:1,as_of:seed.slice(0,4)+'-12-19',built_at:stamp(30),
    squeeze_sources:{cftc:true,trend:true,'technicals-h4':true}, ...extra};
  let now = Date.parse(stamp(45)), timer, jumped = false;
  const box = w.document.querySelector('main');
  w.document.querySelector('button').onclick = () => { jumped = true; };
  w.Date.now = () => now;
  w.setTimeout = (fn, delay) => { timer = {fn, delay}; return 1; };
  w.scrollTo = () => {};
  w.fetch = async () => ({ok:true,json:()=>report});
  w.eval(readFileSync(path.join(__dirname,'../site/attention.js'),'utf8'));
  await w.MacroDeskAttentionTab.render(box,{active:()=>true});
  box.querySelector('[data-view=desk_attention]').click();
  await new Promise(resolve=>setImmediate(resolve));
  t.after(()=>w.close());
  return {box, jumped:()=>jumped, advance(minutes) {
    now = Date.parse(stamp(minutes));
    timer.fn();
  }};
}

test('the two clocks expire separately without retiring the source row or its jump',async t=>{
  const {box,advance,jumped} = await setup(t,[flag()]);
  assert.match(box.textContent,/Crowded squeeze/);
  assert.match(box.textContent,/JPY upper tail → USDJPY ↓/);
  assert.ok(box.textContent.includes(position));
  assert.match(box.textContent,/3y p89\.0 · z \+1\.80/);
  assert.match(box.textContent,/4H .*22:00 UTC · TL1 momentum turned ↑/);
  assert.match(box.textContent,/CTA proxy flipped ↓ → ↑ · MA5\/35, Donchian 20/);
  assert.doesNotMatch(box.textContent,/\b(buy|sell)\b/i);
  advance(60);
  assert.doesNotMatch(box.textContent,/TL1 momentum turned/);
  assert.match(box.textContent,/crowd check expired/);
  assert.ok(box.querySelector('.att-squeeze'));
  advance(120);
  assert.equal(box.querySelector('.att-squeeze'),null);
  assert.ok(box.textContent.includes('Sample alert'));
  box.querySelector('tr[tabindex]').click();
  assert.ok(jumped());
});

test('a flat net or conflicting balance is identified only as a relative tail',async t=>{
  const {box} = await setup(t,[flag({net_side:0})]);
  assert.match(box.textContent,/Relative tail/);
  assert.match(box.textContent,/net flat/);
  assert.doesNotMatch(box.textContent,/Crowded squeeze/);
});

test('wrong sign, future bar and malformed inputs leave the desk intact',async t=>{
  for (const item of [flag({quote_side:1}), flag({pctl:89.9,z:1.799999}), flag({asset:'<script>'}),
      flag({confirmations:[entry('D',100,{bar_end_utc:stamp(40)})]}), flag({confirmations:[null]}),
      flag({confirmations:[entry('D',100,{stale_after:stamp(100).slice(0,-1)})]}),
      flag({release_utc:stamp(-90).replace('Z','+01:00')}),
      flag({confirmations:[entry('H4',100,{cta:['<img>']})]})]) {
    const {box} = await setup(t,[item]);
    assert.equal(box.querySelector('.att-squeeze,img,script'),null);
    assert.ok(box.textContent.includes('Sample alert'));
  }
  const {box} = await setup(t,[flag()],{squeeze_sources:{cftc:false,trend:true,'technicals-h4':false}});
  assert.equal(box.querySelector('.att-squeeze'),null);
  assert.match(box.textContent,/Stale or unavailable at publication · CFTC, Technicals 4H/);
});
