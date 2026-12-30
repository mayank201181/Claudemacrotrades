// scripts/apps_script/Grok.gs with Gmail and the dashboard stubbed (made-up mails). Run: node --test tests/grok_feeder.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const code = fs.readFileSync(path.join(__dirname, '..', 'scripts', 'apps_script', 'Grok.gs'), 'utf8');
test('sends each daytime mail once, retries a refused one, and never skips past it', () => {
  const props = { grok_ok: String(Date.now()) }, posts = [], queries = []; let status = 200, busy = false;
  const mail = (id, subject) => ({ getId: () => id, getSubject: () => subject, getDate: () => new Date('2026-12-25T09:00:00Z') });
  const box = [mail('a', 'GROK FINDS · Fri 25 Dec 17:58 SGT · 4 items'), mail('b', 'DESK INPUT — Grok missed — 25 Dec 2026'),
    mail('c', 'Grok Bot — GROK FULL CONSOLIDATED — 25 Dec 2026'), mail('d', 'GROK CROWDING CHECK — 25 Dec 2026'), mail('e', 'Re: GROK FINDS'),
    mail('f', 'GROK FINDS · x | inline copy'), mail('g', "STATUS: Grok's sweeps"),
    mail('h', 'VIRAL FINTWIT · 25 Dec 2026'),
    mail('i', 'SIX WRITERS [Neon] — Thu 31 Dec 2026'), mail('j', 'Re: SIX WRITERS [Neon] — Thu 31 Dec 2026')];
  const ctx = { console: { log() {} }, INLINE: ' | inline copy', ENDPOINT: 'u', bodyOf_: () => ({ html: '<p>x</p>' }),
    post_: (_, b) => { posts.push(b.data.messages[0].id); return { code: status, text: '' }; },
    LockService: { getScriptLock: () => ({ tryLock: () => !busy, releaseLock() {} }) },
    PropertiesService: { getScriptProperties: () => ({ getProperty: (k) => props[k] ?? null, setProperty: (k, v) => { props[k] = v; } }) },
    GmailApp: { search: (q) => { queries.push(q); return box.map((m) => ({ getMessages: () => [m] })); } } };
  vm.runInNewContext(code + ';globalThis.run = syncGrok;', ctx);
  status = 500; ctx.run();
  assert.deepEqual(posts, ['a', 'b', 'h', 'i']); assert.equal(props.grok_ok_trash, undefined);
  status = 200; ctx.run(); ctx.run();
  assert.deepEqual(posts, ['a', 'b', 'h', 'i', 'a', 'b', 'h', 'i']);
  assert.ok(Number(props.grok_ok_trash) > Date.now() - 60000);
  const from = queries.map((q) => Number(q.match(/^in:anywhere -in:spam from:me \{subject:grok subject:viral subject:"SIX WRITERS"\} after:(\d+)$/)[1]) * 1000);
  assert.ok(Date.now() - from[1] > 7 * 86400000); assert.ok(Math.abs(Date.now() - 3600000 - from[2]) < 60000);
  busy = true; ctx.run(); assert.equal(queries.length, 3);
});
