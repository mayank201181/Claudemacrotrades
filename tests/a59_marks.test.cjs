// Local renderer contracts, no source observations or card fixtures.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const src = fs.readFileSync(require.resolve('../site/app.js'), 'utf8');

function screen(at) {
  const nodes = {};
  const node = k => nodes[k] ||= {dataset:{}};
  const document = {
    hidden:false, body:node('body'), documentElement:node('root'), querySelector:node, querySelectorAll:()=>[],
    createElement:()=>({getContext:()=>({})}), addEventListener() {},
  };
  const window = {DASH_CONFIG:{}, MD_UPKEEP_STOPPED: '', supabase:{createClient:()=>({auth:{onAuthStateChange(){}}})}};
  const now = Date.parse(at);
  const ctx = {
    window, document, URLSearchParams, location:{search:''}, matchMedia:()=>({}),
    MutationObserver:class {observe(){}}, setInterval() {}, localStorage:{getItem:()=>null,setItem(){}},
    Date:class extends Date { static now() {return now;} },
  };
  vm.runInNewContext(src.replace(/\n  boot\(\);\s*\n\}\)\(\);\s*$/, '\n  window.api={renderAnalytics,staleTxt,gateLine,sizeOf};\n})();'), ctx);
  return {...window.api,
    row: (age, type='tactical')=>({tclass:type, asset_class:'G10 FX', status:'open',
      live:{as_of:new Date(now-age*3600000).toISOString(),r:1}}),
    tiles(trades) {
      window.api.renderAnalytics({trades});
      return node('#analytics').innerHTML.replace(/<[^>]+>/g,' ').replace(/\s+/g,' ');
    },
  };
}

test('A57-025: the last winter hour is still open and a weekend never revives an excluded FX mark',()=>{
  const winter = screen('2026-12-11T21:30Z');
  assert.match(winter.staleTxt(winter.row(3)), /stale by 3 h/);
  assert.doesNotMatch(winter.tiles([winter.row(3)]), /marked \+1\.00R/);
  const shut = screen('2026-12-12T22:00Z');
  assert.match(shut.staleTxt(shut.row(27)), /stale by 3 h/);
  assert.equal(shut.staleTxt(shut.row(25)), '');
  const summer = screen('2026-06-12T21:30Z');
  assert.equal(summer.staleTxt(summer.row(2.25)), '');
  for (const [reopen, elapsed] of [['2026-03-08T22:00Z',49],['2026-11-01T23:00Z',51]]) {
    const dst = screen(reopen);
    assert.equal(dst.staleTxt(dst.row(elapsed)), 'stale by 2 h');
    assert.equal(dst.staleTxt(dst.row(elapsed-0.5)), '');
  }
});

test('A57-027: durable and convexity exclude late marks, preserving frozen marks',()=>{
  const app = screen('2026-12-10T12:00Z');
  const old = app.row(7,'convexity'), other = app.row(7,'macro');
  const text = app.tiles([app.row(0), old, other]);
  assert.equal((text.match(/1 stale excluded/g)||[]).length,2);
  assert.match(text,/model —/);
  assert.match(text,/1 open, marked —/);
  old.live.touched_at = old.live.as_of;
  assert.match(app.tiles([old]),/model \+1\.00R/);
  assert.match(app.tiles([other,app.row(1,'macro')]),/2 open, marked \+1\.00R/);
  assert.match(app.tiles([app.row(1,'macro'),{tclass:'macro',status:'open'}]),/2 open, marked —/);
});

test('A57-071: the Gemini metadata alias contributes sized R while unit R stays visible',()=>{
  const app = screen('2026-12-10T12:00Z');
  const row = app.row(0);
  row.meta={size_r:1/2};
  assert.match(app.tiles([row]), /marked \+1\.00R now · sized \+0\.50R/);
  assert.equal(app.sizeOf({meta:{size:'0.25',size_r:1/2}}),0.25);
  for(const size_r of [1,'',true,' ',null,-1,'bad']) assert.equal(app.sizeOf({meta:{size_r}}),null);
});

test('A57-056: an adjusted expected value cannot imply an unadjusted hurdle',()=>{
  const app = screen('2026-12-10T12:00Z');
  const line = app.gateLine({p:45,rr:2,p0:33,ev:-0.15});
  assert.doesNotMatch(line,/clears only|p ≥/);
  assert.match(line,/-0\.15R/);
  assert.doesNotMatch(app.gateLine({p:45,rr:2}),/p ≥/);
});
