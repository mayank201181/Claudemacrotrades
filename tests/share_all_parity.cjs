// The whole-dashboard link shows what the owner sees signed in (his ask, 28 Dec 2026). This reads the code only: a new read
// function on a tab must be on dash_share_all's list, or named here as his alone, or the visitor's tab stays empty.
// Run: node tests/share_all_parity.cjs
'use strict';
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const root = path.join(__dirname, '..'), read = (f) => fs.readFileSync(path.join(root, f), 'utf8');
const OWNER = ['dash_country_visitors', 'dash_trade_access_list', 'dash_trade_access_set']; // who opened the links, the codes, Revoke
const GATE = /^dash_(country_visit|(all|scan|th|trades)_(access|unlock)|share_\w+)$/;

const dir = 'supabase/migrations', last = fs.readdirSync(path.join(root, dir)).sort().filter((f) => /create or replace function public\.dash_share_all\(/.test(read(`${dir}/${f}`))).pop();
const body = read(`${dir}/${last}`).split('create or replace function public.dash_share_all(')[1].split('\nend $$;')[0];
const named = [...body.split("p_fn not in (")[1].split(')\n')[0].matchAll(/'(dash_\w+)'/g)].map((m) => m[1]).sort();
const served = [...body.matchAll(/when '(dash_\w+)'\s+then public\.(dash_\w+)\(/g)].map((m) => { assert.equal(m[1], m[2]); return m[1]; }).sort();
assert.deepEqual(named, served, 'the check and the calls name the same functions');
assert.match(body, /return dash\.share_clean\(out\);/, 'every answer is cleaned');

const asked = new Set(fs.readdirSync(path.join(root, 'site')).filter((f) => f.endsWith('.js')).flatMap((f) => [...read(`site/${f}`).matchAll(/(?:rpc|list|call)\(\s*'(dash_\w+)'/g)].map((m) => m[1])));
assert.ok(asked.size > 20, 'the calls are found');
const missing = [...asked].filter((f) => !served.includes(f) && !OWNER.includes(f) && !GATE.test(f));
assert.deepEqual(missing, [], `asked by a tab and refused to a visitor: ${missing.join(', ')}`);
assert.deepEqual(OWNER.filter((f) => served.includes(f)), []);

// In app.js only what stays with his sign-in, and the gate itself, may test SHARE; everything else tests ONE (a link with one tab).
const app = read('site/app.js'), allowed = [/const (SHARE|ALL|ONE|SCAN|ANALOGS|DESK_OK|SHARE_RPC|tag|log|only) /, /askedTab =/, /const state = /, /return bootShare/, /includes\(SHARE\) && !shareKey/, /SHARE === '(trades|themes|grok)'/, /SHARE !== 'trades'/,
  /b\.dataset\.tab !== \(SCAN/, /if \(SHARE\) \{ if \(!SHARE_RPC\[fn\]\)/, /'history'/, /const renderAdmin = \(\) => \(SHARE \|\|/, /#visitorsBox'\)\.innerHTML = SHARE \? ''/, /\['history', 'admin'\]\.includes/, /if \(SHARE \|\| !state\.index\) return;/, /shared:!!SHARE/, /^\s*\/\//];
const odd = app.split('\n').filter((l) => /\bSHARE\b/.test(l) && !allowed.some((r) => r.test(l)));
assert.deepEqual(odd, [], 'a new test of SHARE: use ONE unless the thing is his alone');
console.log(`share all parity: ${served.length} reads served, ${asked.size} asked, ${OWNER.length} his alone`);
