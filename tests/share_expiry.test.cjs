// The whole-dashboard link after an approval ends (15 days, migration 068), on the two pieces of site/app.js that deal with it,
// taken from the source and run with stand-ins: the read that brings the code page back, and the owner's list with its buttons.
// Run: node tests/share_expiry.test.cjs   (no browser and no package needed; every name and id is made up)
'use strict';
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const app = fs.readFileSync(path.join(__dirname, '..', 'site', 'app.js'), 'utf8');
const cut = (from, to) => { const i = app.indexOf(from), j = app.indexOf(to, i); assert.ok(i > 0 && j > i, from); return app.slice(i, j); };

function reader({ answers, gate, hidden = false, opened = true }) {
  const seen = { reads: 0, gates: 0, app: { hidden: true } };
  const make = new Function('sb', 'shareKey', 'tradesDevice', 'tradesGate', 'document', '$',
    cut('  let opened = false, asking = null;', '  const rpc = async (fn, args) => {') + '; return { allRpc, open: (v) => { opened = v; }, isOpen: () => opened };');
  const api = make({ rpc: async (fn, a) => { seen.reads++; assert.equal(fn, 'dash_share_all'); assert.deepEqual(Object.keys(a), ['p_k', 'p_device', 'p_fn', 'p_args']); return answers.shift(); } },
    'k', 'd', () => { seen.gates++; return gate(); }, { hidden }, () => seen.app);
  api.open(opened);
  return { ...api, seen };
}
const no = () => ({ data: null, error: { message: 'not authorised' } }), yes = (data) => ({ data, error: null });

(async () => {
  let r = reader({ answers: [yes(1)], gate: () => assert.fail() });
  assert.equal(await r.allRpc('dash_index'), 1); assert.equal(r.seen.gates, 0);

  // two reads refused at once: one code page, both answered after the code
  let enter; r = reader({ answers: [no(), no(), yes('a'), yes('b')], gate: () => new Promise((ok) => { enter = ok; }) });
  const both = Promise.all([r.allRpc('dash_index'), r.allRpc('dash_feed_index')]);
  await new Promise(setImmediate); assert.equal(r.seen.gates, 1); assert.equal(r.seen.app.hidden, true);
  enter(true); assert.deepEqual(await both, ['a', 'b']); assert.equal(r.seen.app.hidden, false); assert.equal(r.isOpen(), true);

  // revoked, or the code page fails: refused, and later reads do not bring the page up again
  for (const gate of [async () => false, async () => { throw new Error('offline'); }]) {
    r = reader({ answers: [no(), no()], gate });
    await assert.rejects(r.allRpc('dash_index'), { message: 'not authorised' }); await assert.rejects(r.allRpc('dash_index'), { message: 'not authorised' });
    assert.equal(r.seen.gates, 1); assert.equal(r.seen.app.hidden, true);
  }
  // still refused after the code: no loop. A hidden tab, a page still starting and any other error never ask for a code.
  r = reader({ answers: [no(), no()], gate: async () => true });
  await assert.rejects(r.allRpc('dash_index'), { message: 'not authorised' }); assert.equal(r.seen.gates, 1);
  for (const o of [{ hidden: true }, { opened: false }]) { r = reader({ answers: [no()], gate: () => assert.fail(), ...o }); await assert.rejects(r.allRpc('dash_index')); }
  r = reader({ answers: [{ data: null, error: { message: 'timeout' } }], gate: () => assert.fail() }); await assert.rejects(r.allRpc('dash_index'), { message: 'timeout' });

  const list = new Function('esc', cut("    const day = (t) =>", '    const waiting = list') + cut('    const status = (v) =>', '    box.innerHTML = `<details') + '; return (v) => [status(v), act(v)];')((s) => String(s));
  const row = (v) => { const [s, a] = list({ id: 'x', tries: 0, ends: null, over: false, ...v }); return [s, [...a.matchAll(/data-to="(\w+)">(\w+)</g)].map((m) => m[2]).join(' ')]; };
  assert.deepEqual(row({ state: 'approved', ends: '2027-01-12T04:00:00Z' }), ['approved until 12 Jan', 'Revoke']);
  assert.deepEqual(row({ state: 'approved', ends: '2026-12-17T04:00:00Z', over: true }), ['ended 17 Dec, needs a new code', 'Allow Revoke']);
  assert.deepEqual(row({ state: 'approved' }), ['approved', 'Revoke']);
  assert.deepEqual(row({ state: 'revoked' }), ['revoked', 'Allow']); assert.deepEqual(row({ state: 'locked' }), ['locked', 'Allow']);
  assert.match(row({ state: 'pending', code: 'ABCDEFGH' })[0], /waiting · code <b class="mono">ABCDEFGH<\/b>/); assert.equal(row({ state: 'pending', code: 'A' })[1], '');
  console.log('share expiry: passed');
})().catch((e) => { console.error(e); process.exit(1); });
