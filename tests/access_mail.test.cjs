// Tests for scripts/apps_script/Access.gs (the mail that carries a share-link code to the owner), with UrlFetch,
// Gmail, properties and triggers stubbed. Run: node tests/access_mail.test.cjs
// Every .gs file of the project is loaded into one scope, as Apps Script does. Names and codes are made up.
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const dir = path.join(__dirname, '..', 'scripts', 'apps_script');
const src = fs.readdirSync(dir).filter((f) => /\.gs$/.test(f)).sort().map((f) => fs.readFileSync(path.join(dir, f), 'utf8')).join('\n');
const accSrc = fs.readFileSync(path.join(dir, 'Access.gs'), 'utf8');

function world(reply, props) {
  const sent = [], fetched = [], triggers = [], deleted = [];
  const store = Object.assign({}, props);
  const sandbox = {
    console,
    UrlFetchApp: { fetch(url, o) { fetched.push({ url, o }); return { getResponseCode: () => reply.code, getContentText: () => reply.body }; } },
    GmailApp: { sendEmail(to, subject, body) { sent.push({ to, subject, body }); }, search() { return [{ getMessages: () => [{ getTo: () => 'found@example.com' }] }]; } },
    PropertiesService: { getScriptProperties: () => ({ getProperty: (k) => (k in store ? store[k] : null), setProperty(k, v) { store[k] = v; } }) },
    ScriptApp: {
      getProjectTriggers: () => triggers.slice(),
      deleteTrigger(t) { deleted.push(t); triggers.splice(triggers.indexOf(t), 1); },
      newTrigger(fn) { const t = { fn, spec: [], getHandlerFunction: () => fn }; const b = { timeBased() { t.spec.push('timeBased'); return b; }, everyMinutes(m) { t.spec.push('everyMinutes:' + m); return b; }, create() { triggers.push(t); return t; } }; return b; },
    },
  };
  vm.createContext(sandbox);
  vm.runInContext(src, sandbox, { filename: 'apps_script.gs' });
  return { sandbox, sent, fetched, triggers, deleted, store };
}

let n = 0; const ok = (what) => { n++; console.log('ok ' + what); };

// The file no longer speaks of a 4-character code anywhere.
assert.ok(!/4-letter|4-digit|four-letter|four-digit/i.test(accSrc), 'Access.gs still mentions a 4-character code');
assert.match(accSrc, /8-character code/);
ok('Access.gs: no 4-letter or 4-digit wording left');

{
  const list = [{ name: 'Ann Example', code: 'ABCDEFG2', at: '2026-12-09T01:00:00Z' }, { name: 'Bob · whole dashboard', code: 'WXYZ2345', at: '2026-12-09T01:01:00Z' },
    { name: 'Cy · Technicals scan', code: 'HJKMNPQR', at: '2026-12-09T01:02:00Z' }];
  const w = world({ code: 200, body: JSON.stringify(list) }, { ACC_TO: 'owner@example.com' });
  w.sandbox.mailTradeCodes();
  assert.strictEqual(w.fetched.length, 1);
  assert.match(w.fetched[0].url, /\/rest\/v1\/rpc\/dash_trades_mail$/);
  assert.deepStrictEqual(Object.keys(JSON.parse(w.fetched[0].o.payload)), ['p_token']);
  assert.strictEqual(w.sent.length, 3);
  list.forEach((x, i) => {
    const m = w.sent[i];
    assert.strictEqual(m.to, 'owner@example.com');
    assert.strictEqual(m.subject, 'Share link: ' + x.name + ' is asking for access, code ' + x.code);
    assert.ok(m.body.includes('Code: ' + x.code), m.body);                       // the whole 8 characters, unbroken
    assert.match(m.body, /The code is 8 characters, letters and digits, with no 0, O, 1, I or L/);
    assert.match(m.body, /five wrong tries lock the request/);
    assert.match(m.body, /Countries tab, bottom, Code link access, Revoke/);
    assert.ok(!/4-letter|4-digit|4 letters|4 digits/.test(m.subject + m.body));
    assert.ok(m.body.startsWith(x.name + ' opened a Macro Desk share link'));
  });
  ok('mailTradeCodes: one mail per request for all three links, the full 8-character code in subject and body');
}
{
  const w = world({ code: 200, body: '[]' }, { ACC_TO: 'owner@example.com' });
  w.sandbox.mailTradeCodes(); assert.strictEqual(w.sent.length, 0);
  const e = world({ code: 401, body: '{"message":"not authorised"}' }, { ACC_TO: 'owner@example.com' });
  e.sandbox.mailTradeCodes(); assert.strictEqual(e.sent.length, 0);
  const f = world({ code: 200, body: JSON.stringify([{ name: 'Dee', code: 'ABCDEFGH' }]) }, {});
  f.sandbox.mailTradeCodes();
  assert.strictEqual(f.sent.length, 1); assert.strictEqual(f.sent[0].to, 'found@example.com'); assert.strictEqual(f.store.ACC_TO, 'found@example.com');
  ok('mailTradeCodes: nothing sent on an empty list or a refused call; the owner address is found once and kept');
}
{
  const w = world({ code: 200, body: '[]' }, {});
  w.sandbox.setupTradeCodes(); w.sandbox.setupTradeCodes();
  assert.strictEqual(w.triggers.length, 1); assert.strictEqual(w.deleted.length, 1);
  assert.deepStrictEqual(w.triggers[0].spec, ['timeBased', 'everyMinutes:1']);
  ok('setupTradeCodes: one every-minute trigger, replaced on a second run');
}
console.log(`\n${n} checks passed`);
