// scripts/apps_script/Code.gs, the email step, with Google and the dashboard stubbed. Run: node --test tests/code_feeder.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const code = fs.readFileSync(path.join(__dirname, '..', 'scripts', 'apps_script', 'Code.gs'), 'utf8');
test('looks back 3 days, then 3 hours before the last clean run, and never moves on past a failure', () => {
  const props = { backfilled_a: '1', backfilled_b: '1' }, queries = [], posts = []; let status = 200, config = true;
  const mail = { getId: () => 'm1', getSubject: () => 'Digest A', getDate: () => new Date(), getBody: () => '<p>x</p>', getAttachments: () => [] };
  const ctx = { console: { log() {} }, DriveApp: { getFolderById: () => ({ getFilesByName: () => ({ hasNext: () => false }) }) },
    PropertiesService: { getScriptProperties: () => ({ getProperty: (k) => props[k] ?? null, setProperty: (k, v) => { props[k] = v; },
      getProperties: () => ({ ...props }), deleteProperty: (k) => { delete props[k]; } }) },
    GmailApp: { search: (q) => { queries.push(q); return q.startsWith('A') ? [{ getMessages: () => [mail] }] : []; } },
    UrlFetchApp: { fetch: (url, o) => { const b = JSON.parse(o.payload); let c = 200, t = '{}';
      if (b.kind === 'config') t = config ? JSON.stringify({ backfill_since: '2026/09/23', feeds: ['A', 'B', ...(props.newfeed ? ['C'] : [])].map((k) => ({ key: k.toLowerCase(), match: 'Digest ' + k, query: k })) }) : 'oops';
      if (b.kind === 'gmail_thread') { posts.push(b.data.messages[0].id); c = status; }
      return { getResponseCode: () => c, getContentText: () => t }; } } };
  vm.runInNewContext(code + ';globalThis.run = syncMacroDesk;', ctx);
  const run = () => { queries.length = 0; ctx.run(); return [...queries]; };
  config = false; run(); assert.equal(props.mail_ok, undefined); config = true;
  status = 500; assert.deepEqual(run(), ['A newer_than:3d', 'B newer_than:3d']); assert.equal(props.mail_ok, undefined);
  status = 200; assert.deepEqual(run(), ['A newer_than:3d', 'B newer_than:3d']); assert.deepEqual(posts, ['m1', 'm1']);
  const kept = props.mail_ok; props.newfeed = '1';
  const q = run(); assert.equal(q[0], 'A after:' + Math.floor((Number(kept) - 3 * 3600000) / 1000));
  assert.equal(q[2], 'C after:2026/09/23'); // a new feed still gets its whole history
  assert.deepEqual(posts, ['m1', 'm1']);
});
