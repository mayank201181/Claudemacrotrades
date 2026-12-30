// The Admin tab (site/admin.js): the owner's list of who can open the dashboard, until when, and Revoke; and that no share link gets it.
// Run: node tests/admin.test.cjs   (no browser and no package needed; every name, code and id is made up)
'use strict';
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const site = (f) => fs.readFileSync(path.join(__dirname, '..', 'site', f), 'utf8');
process.env.TZ = 'Asia/Singapore';
const win = {}; new Function('window', 'document', site('admin.js'))(win, { createElement: () => ({}) });
const { view, render } = win.MacroDeskAdmin;
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const now = Date.parse('2026-12-28T12:50:00Z');
const row = (id, name, state, o = {}) => ({ id, name, state, tries: 0, code: state === 'pending' ? 'ABCD2345' : null, requested: '2026-12-06T02:00:00Z', since: null, last: '2026-12-06T02:00:00Z', visits: 0, ends: null, over: false, ...o });
const W = ' · whole dashboard', on = (since, o) => ({ since, visits: 1, last: since, ...o });
const LIST = [
  row('t1', 'Praveen · Technicals scan', 'pending'), row('t2', '888 · Technicals scan', 'pending', { tries: 2 }),
  row('w1', 'Claude test' + W, 'revoked', on('2026-12-12T12:13:00Z', { requested: '2026-12-28T12:13:00Z' })),
  row('w2', 'Aditya' + W, 'approved', on('2026-12-28T12:10:00Z', { requested: '2026-12-28T12:08:00Z', ends: '2027-01-12T12:10:00Z' })),
  row('w3', 'Reader' + W, 'approved', on('2026-12-14T14:20:00Z')),
  row('w4', 'Mayank' + W, 'approved', on('2026-12-02T08:25:00Z', { ends: '2026-12-17T08:25:00Z', over: true })),
  row('w5', 'Piyush' + W, 'pending', { requested: '2026-12-28T12:49:00Z', last: '2026-12-28T12:49:00Z', code: 'WXYZ6789' }),
  row('w6', 'Eve' + W, 'locked'), row('w7', 'Old one' + W, 'pending', { requested: '2026-12-10T00:00:00Z', code: 'QQQQ2222' }),
  row('r1', 'Aditya' + W + ' (before 28 Dec reset)', 'revoked', on('2026-12-20T06:47:00Z')),
  row('t3', 'Lee <b>', 'approved', on('2026-12-01T02:35:00Z')), row('t4', 'Piyush · Themes', 'approved', on('2026-12-16T00:25:00Z')),
];
const VISITS = [{ name: 'Moo · Themes', first: '2026-12-22T01:58:00Z', last: '2026-12-22T05:56:00Z', visits: 2 }, { name: 'Ann', first: '2026-12-01T01:00:00Z', last: '2026-12-01T01:00:00Z', visits: 1 }];
const text = (h) => h.replace(/<button[^>]*>(\w+)<\/button>/g, ' [$1]').replace(/<summary>/g, '\n# ').replace(/<p\b/g, '\n<p').replace(/<\/(h2|summary|p|li)>/g, '\n').replace(/<\/b>/g, ' ').replace(/<[^>]+>/g, '').replace(/[ \t]+/g, ' ').replace(/\s*\n\s*/g, '\n').trim();

(async () => {
  const html = view(LIST, VISITS, { esc, now }), t = text(html);
  const first = t.slice(0, t.indexOf('# No access now'));
  // On top: the whole-dashboard link, who waits with the code, then who is in with the end date; nothing old, revoked or from another link.
  assert.match(first, /^Whole dashboard \(2 open now, 1 waiting for a code\)\nPiyush\s+Waiting for the code WXYZ6789\s+Asked 28 Dec, 20:49\s+Aditya\s+Ends 12 Jan, 20:10 · 15 days left\s+Access since 28 Dec, 20:10 · last opened 28 Dec, 20:10 · 1 visit\s+\[Revoke\]\s+Reader\s+No end date\s+Access since 14 Dec, 22:20[^\n]*\s+\[Revoke\]\s*$/);
  const part = (a, b) => t.slice(t.indexOf(a), b ? t.indexOf(b) : undefined);
  const shut = part('# No access now (5)', '# Links to a single page');
  assert.match(shut, /Claude test\s+Revoked\s+Asked[^\n]+\s+\[Allow\]/); assert.match(shut, /Mayank\s+Ended 17 Dec\s+Access since 2 Dec, 16:25[^\n]*\s+\[Allow\] \[Revoke\]/);
  assert.match(shut, /Eve\s+Locked after five wrong codes\s+[^\n]+\s+\[Allow\]/); assert.match(shut, /Old one\s+Never entered the code QQQQ2222/);
  assert.match(shut, /Aditya\s+Old approval, replaced on 28 Dec\s+[^\n[]+\n(?!\[)/, 'an approval that no device can use has no button');
  const one = part('# Links to a single page', '# Who opened');
  assert.match(one, /\(2 open now\)/); assert.match(one, /Piyush Themes/); assert.match(one, /Lee &lt;b&gt; Old trades/); assert.match(one, /# No access now \(2\)[\s\S]*Praveen Technicals scan[\s\S]*888 Technicals scan\s+Never entered the code ABCD2345 · 2 wrong tries/);
  assert.match(part('# Who opened'), /\(2 entries\)\s+Moo Themes\s+Last opened 22 Dec, 13:56 · first 22 Dec, 09:58 · 2 visits\s+Ann Countries/);
  // Everyone is there once, and every button names its person and row.
  assert.equal((html.match(/<li>/g) || []).length, LIST.length + VISITS.length);
  assert.deepEqual([...html.matchAll(/data-acc="(\w+)" data-to="(\w+)"/g)].map((m) => m[1] + ' ' + m[2]).sort(), ['t3 revoked', 't4 revoked', 'w1 approved', 'w2 revoked', 'w3 revoked', 'w4 approved', 'w4 revoked', 'w6 approved']);
  assert.match(html, /aria-label="Revoke Aditya, whole dashboard"/);
  assert.ok(!/<details data-k="[\w-]+" open/.test(html), 'the rest is folded');
  // A new request on a one-tab link opens its part; a last day, an empty list and unread visits say so.
  assert.match(view([row('t9', 'New · Themes', 'pending', { requested: '2026-12-28T12:00:00Z' })], [], { esc, now }), /<details data-k="one" open>/);
  assert.match(text(view([row('w', 'A' + W, 'approved', on('2026-12-14T00:00:00Z', { ends: '2026-12-29T00:00:00Z' }))], [], { esc, now })), /· the last day/);
  assert.match(text(view([], undefined, { esc, now })), /Nobody has access now\.[\s\S]*Could not load who opened/);

  // render: a stand-in page that keeps only what the code touches.
  const page = () => {
    const note = { attrs: {}, textContent: '', hidden: false, kids: [], setAttribute(k, v) { this.attrs[k] = v; }, classList: { toggle() {} }, append(b) { this.kids.push(b); } };
    const lists = { html: '', buttons: [], set innerHTML(h) { this.html = h; this.buttons = [...h.matchAll(/data-acc="(\w+)" data-to="(\w+)" data-who="([^"]*)"/g)].map((m) => ({ dataset: { acc: m[1], to: m[2], who: m[3] } })); this.openKeys = [...h.matchAll(/data-k="([\w-]+)" open/g)].map((m) => m[1]); }, openKeys: [],
      querySelectorAll(s) { return s === 'details[open]' ? this.openKeys.map((k) => ({ dataset: { k } })) : this.buttons; }, replaceChildren() { this.html = ''; this.buttons = []; } };
    const box = { querySelector: (s) => (s === '.adm-note' ? note : lists) };
    return { note, lists, el: { made: 0, querySelector() { return this.made ? box : null; }, set innerHTML(h) { this.made++; }, firstElementChild: box } };
  };
  const server = (o = {}) => { const s = { calls: [], rows: structuredClone(LIST), fail: null, wait: null, ...o };
    s.rpc = async (fn, a) => { s.calls.push(fn); if (s.wait) await s.wait; if (s.fail === fn) throw new Error('down');
      if (fn === 'dash_trade_access_set') { if (!s.deaf) s.rows.find((r) => r.id === a.p_id).state = a.p_state; return null; }
      return structuredClone(fn === 'dash_trade_access_list' ? s.rows : VISITS); }; return s; };
  const settle = () => new Promise((r) => setTimeout(r, 5));
  let p = page(), s = server(); const d = (srv, active = () => true) => ({ rpc: srv.rpc, esc, active });
  await render(p.el, d(s)); assert.match(p.lists.html, /Aditya/); assert.equal(p.note.hidden, true);
  p.lists.openKeys = ['visits'];
  p.lists.buttons.find((b) => b.dataset.acc === 'w2').onclick(); await settle();
  assert.equal(s.rows.find((r) => r.id === 'w2').state, 'revoked'); assert.equal(p.note.textContent, 'Aditya no longer has access. Allow gives it back.');
  assert.deepEqual(p.lists.openKeys, ['main-shut', 'visits'], 'what was open stays open, and the person just revoked is in view');
  assert.ok(s.rows.filter((r) => r.id !== 'w2').every((r) => r.state === LIST.find((x) => x.id === r.id).state), 'nobody else');
  p.lists.buttons.find((b) => b.dataset.acc === 'w2' && b.dataset.to === 'approved').onclick(); await settle(); assert.equal(p.note.textContent, 'Aditya has access again.');
  // A change that did not take, or a failed read: said as such, with no list to act on, and one button to look again.
  for (const o of [{ deaf: true }, { fail: 'dash_trade_access_set' }]) {
    p = page(); s = server(o); await render(p.el, d(s)); p.lists.buttons.find((b) => b.dataset.acc === 'w2').onclick(); await settle();
    assert.match(p.note.textContent, /Could not confirm the change/); assert.equal(p.note.attrs.role, 'alert'); assert.equal(p.lists.html, ''); assert.equal(p.note.kids[0].textContent, 'Check again');
  }
  p = page(); await render(p.el, d(server({ fail: 'dash_trade_access_list' }))); assert.match(p.note.textContent, /Could not load who has access/);
  p = page(); await render(p.el, d(server({ fail: 'dash_country_visitors' }))); assert.match(p.lists.html, /Aditya[\s\S]*Could not load who opened/);
  // Another tab opened meanwhile: nothing is drawn over it. A refresh during a change waits for the change.
  p = page(); await render(p.el, d(server(), () => false)); assert.equal(p.lists.html, '');
  p = page(); s = server(); await render(p.el, d(s)); let go; s.wait = new Promise((r) => { go = r; });
  p.lists.buttons.find((b) => b.dataset.acc === 'w2').onclick(); const n = s.calls.length; await render(p.el, d(s)); assert.equal(s.calls.length, n); go(); await settle(); assert.match(p.note.textContent, /no longer has access/);

  // The menu: Admin is last, hidden until his own dashboard has loaded, and no share link shows it, opens it by address or remembers it.
  const html0 = site('index.html'), app = site('app.js'), nav = html0.split('id="mainTabs"')[1].split('</nav>')[0];
  assert.match(nav.trim(), /<button data-tab="admin" hidden>Admin<\/button>$/);
  assert.match(app, /if \(\['history', 'admin'\]\.includes\(b\.dataset\.tab\)\) b\.hidden = !!SHARE \|\| !state\.index;/);
  assert.match(app, /if \(\(\['history', 'admin'\]\.includes\(b\.dataset\.tab\) && SHARE\)/); assert.match(app, /if \(!\['history', 'admin'\]\.includes\(state\.tab\)\) store\('tab'/);
  assert.match(app, /const renderAdmin = \(\) => \(SHARE \|\| !state\.index \? null :/);
  const line = app.split('\n').find((l) => l.includes('const askedTab =')), next = app.split('\n')[app.split('\n').indexOf(line) + 1];
  const asked = (q, ALL, SHARE) => new Function('qs', 'ALL', 'SHARE', 'document', `${line}\n${next}\nreturn askedTab;`)(new URLSearchParams(q), ALL, SHARE, { querySelector: () => ({}) });
  assert.equal(asked('view=all&tab=admin', true, 'all'), null); assert.equal(asked('view=all&tab=vol', true, 'all'), 'vol'); assert.equal(asked('view=themes&tab=admin', false, 'themes'), null); assert.equal(asked('tab=admin', false, null), 'admin');
  console.log('admin: passed');
})().catch((e) => { console.error(e); process.exit(1); });
