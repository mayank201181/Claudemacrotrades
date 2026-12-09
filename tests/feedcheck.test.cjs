// Tests for scripts/apps_script/FeedCheck.gs with Drive, mail, session and triggers stubbed. Run: node tests/feedcheck.test.cjs
// Every .gs file of the project is loaded into one scope, as Apps Script does, so a name declared twice fails here.
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const dir = path.join(__dirname, '..', 'scripts', 'apps_script');
const files = fs.readdirSync(dir).filter(function (f) { return /\.gs$/.test(f); }).sort();
const src = files.map(function (f) { return fs.readFileSync(path.join(dir, f), 'utf8'); }).join('\n');
const fcSrc = fs.readFileSync(path.join(dir, 'FeedCheck.gs'), 'utf8');
const ME = 'owner@example.com';
const sgt = function (s) { return new Date(s + '+08:00'); };
const TITLES = ['market_pack_latest', 'predmkt_latest', 'gdelt_attention_latest', 'extremes_latest', 'transcripts_index_latest',
  'inbox_sweep_latest', 'bloomberg_headlines_latest', 'exa_sweep_latest', 'slack_digest_latest'];

// drive: [{ name, at, trashed }]; a name in `broken` makes Drive throw for that title.
function world(drive, now, broken, only) {
  const sent = [], triggers = [], asked = [];
  const NowDate = class extends Date { constructor() { if (arguments.length === 0) super(now.getTime()); else super(...arguments); } static now() { return now.getTime(); } };
  const builder = function (fn) {
    const t = { fn: fn, spec: [] }, b = {};
    ['timeBased', 'atHour', 'nearMinute', 'everyDays', 'inTimezone', 'after'].forEach(function (k) { b[k] = function (v) { t.spec.push(k + (v === undefined ? '' : ':' + v)); return b; }; });
    b.create = function () { triggers.push(t); return t; };
    return b;
  };
  const fmt = function (d, tz, f) {
    assert.strictEqual(tz, 'Asia/Singapore');
    const p = {};
    new Intl.DateTimeFormat('en-GB', { timeZone: tz, weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
      .formatToParts(d).forEach(function (x) { p[x.type] = x.value; });
    const two = function (o) { return new Intl.DateTimeFormat('en-GB', Object.assign({ timeZone: tz }, o)).format(d); };
    return f.replace('yyyy', p.year).replace('EEE', p.weekday).replace('MMM', p.month).replace('MM', two({ month: '2-digit' }))
      .replace('dd', two({ day: '2-digit' })).replace('d', p.day).replace('HH', p.hour).replace('mm', p.minute);
  };
  const ctx = {
    Date: NowDate, console: { log: function () {} },
    Utilities: { formatDate: fmt },
    DriveApp: { getFilesByName: function (name) {
      asked.push(name);
      if ((broken || []).indexOf(name) >= 0) throw new Error('Drive service error');
      const hits = drive.filter(function (f) { return f.name === name; });
      let i = 0;
      return { hasNext: function () { return i < hits.length; }, next: function () {
        const f = hits[i++];
        return { getName: function () { return f.name; }, isTrashed: function () { return !!f.trashed; }, getLastUpdated: function () { return f.at; } };
      } };
    } },
    MailApp: { sendEmail: function (to, subject, body) { sent.push({ to: to, subject: subject, body: body }); } },
    Session: { getEffectiveUser: function () { return { getEmail: function () { return ME; } }; } },
    ScriptApp: {
      getProjectTriggers: function () { return triggers.map(function (t) { return { getHandlerFunction: function () { return t.fn; }, _t: t }; }); },
      deleteTrigger: function (h) { triggers.splice(triggers.indexOf(h._t), 1); },
      newTrigger: builder,
    },
  };
  vm.createContext(ctx);
  vm.runInContext(only || src, ctx, { filename: 'project.gs' }); // throws on a name declared in two files
  return { ctx: ctx, sent: sent, triggers: triggers, asked: asked, run: function (code) { return vm.runInContext(code || 'FC_checkFeeds()', ctx); } };
}
const fresh = function (at) { return TITLES.map(function (n) { return { name: n, at: sgt(at || '2026-12-09T06:20:00') }; }); };
const NOW = sgt('2026-12-09T06:55:00');
let w, d;

// 0. Naming: every top-level name of FeedCheck.gs starts FC_, except setupFeedCheck; the nine titles are the config.
const names = (fcSrc.match(/^(?:const|let|var|function)\s+[A-Za-z_$][\w$]*/gm) || []).map(function (x) { return x.split(/\s+/)[1]; });
assert.ok(names.length >= 4, names.join());
names.forEach(function (x) { assert.ok(/^FC_/.test(x) || x === 'setupFeedCheck', x); });
w = world(fresh(), NOW);
assert.deepStrictEqual(Array.from(w.run('FC_TITLES')), TITLES);

// 1. All nine updated today: no mail. Each title is looked up once, by exact name.
assert.strictEqual(w.run(), 'ok');
assert.strictEqual(w.sent.length, 0);
assert.deepStrictEqual(w.asked, TITLES);
// Just after midnight Singapore time counts as today; so does an older same-titled copy beside a fresh one, and a
// trashed copy is never the one that counts.
d = fresh('2026-12-09T00:01:00').concat([{ name: 'predmkt_latest', at: sgt('2026-11-01T06:00:00') }, { name: 'extremes_latest', at: sgt('2026-12-09T06:50:00'), trashed: true }]);
w = world(d, NOW); assert.strictEqual(w.run(), 'ok'); assert.strictEqual(w.sent.length, 0);

// 2. One stale (yesterday 23:55 SGT): one mail naming it, with its time and age; the fresh eight are not listed.
d = fresh(); d[1] = { name: 'predmkt_latest', at: sgt('2026-12-08T23:55:00') };
w = world(d, NOW);
assert.strictEqual(w.run(), 'stale');
assert.strictEqual(w.sent.length, 1);
assert.strictEqual(w.sent[0].to, ME);
assert.strictEqual(w.sent[0].subject, 'FEEDS STALE: 1 of 9');
assert.ok(w.sent[0].body.indexOf('predmkt_latest: last updated Tue 8 Dec 2026 23:55 SGT, 7.0 hours old') >= 0, w.sent[0].body);
TITLES.filter(function (n) { return n !== 'predmkt_latest'; }).forEach(function (n) { assert.ok(w.sent[0].body.indexOf(n) < 0, n); });
// The newest copy decides: fresh in the bin and stale outside it is stale; the newest live copy's time is the one shown.
d = fresh().filter(function (f) { return f.name !== 'exa_sweep_latest'; }).concat([
  { name: 'exa_sweep_latest', at: sgt('2026-12-09T06:30:00'), trashed: true },
  { name: 'exa_sweep_latest', at: sgt('2026-12-06T06:55:00') }, { name: 'exa_sweep_latest', at: sgt('2026-12-07T06:55:00') }]);
w = world(d, NOW);
assert.strictEqual(w.run(), 'stale');
assert.ok(w.sent[0].body.indexOf('exa_sweep_latest: last updated Mon 7 Dec 2026 06:55 SGT, 48.0 hours old') >= 0, w.sent[0].body);

// 3. A missing file is listed; a title Drive fails on is listed too and does not stop the others. Still one mail.
d = fresh().filter(function (f) { return f.name !== 'slack_digest_latest'; }); d[0] = { name: 'market_pack_latest', at: sgt('2026-12-08T06:21:00') };
w = world(d, NOW, ['extremes_latest']);
assert.strictEqual(w.run(), 'stale');
assert.strictEqual(w.sent.length, 1);
assert.strictEqual(w.sent[0].subject, 'FEEDS STALE: 3 of 9');
assert.ok(w.sent[0].body.indexOf('slack_digest_latest: MISSING') >= 0, w.sent[0].body);
assert.ok(w.sent[0].body.indexOf('extremes_latest: could not be read (Drive service error)') >= 0, w.sent[0].body);
assert.ok(w.sent[0].body.indexOf('market_pack_latest: last updated Tue 8 Dec 2026 06:21 SGT, 24.6 hours old') >= 0, w.sent[0].body);
w = world([], NOW);
assert.strictEqual(w.run(), 'stale');
assert.strictEqual(w.sent[0].subject, 'FEEDS STALE: 9 of 9');

// 4. Before 06:50 Singapore time: no Drive read, no mail, one retry booked for 06:51; the retry then checks and removes itself.
w = world([], sgt('2026-12-09T06:40:00'));
w.triggers.push({ fn: 'FC_checkFeeds', spec: ['daily'] }, { fn: 'checkTakeaways', spec: [] });
assert.strictEqual(w.run(), 'early');
assert.strictEqual(w.sent.length, 0); assert.strictEqual(w.asked.length, 0);
assert.deepStrictEqual(w.triggers.map(function (t) { return t.fn + '|' + t.spec.join(','); }), ['FC_checkFeeds|daily', 'checkTakeaways|', 'FC_checkFeedsRetry|timeBased,after:660000']);
w.ctx.Date = class extends Date { constructor() { if (arguments.length === 0) super(sgt('2026-12-09T06:51:00').getTime()); else super(...arguments); } };
assert.strictEqual(w.run('FC_checkFeedsRetry()'), 'stale');
assert.deepStrictEqual(w.triggers.map(function (t) { return t.fn; }), ['FC_checkFeeds', 'checkTakeaways']);
w = world(fresh(), sgt('2026-12-09T06:49:00')); assert.strictEqual(w.run(), 'early');
w = world(fresh(), sgt('2026-12-09T06:50:00')); assert.strictEqual(w.run(), 'ok');
w = world([], sgt('2026-12-09T02:00:00')); assert.strictEqual(w.run(), 'early'); assert.strictEqual(w.triggers.length, 0);

// 5. Setup is idempotent: one daily trigger near 06:55 Singapore time, other files' triggers untouched, no mail.
w = world(fresh(), sgt('2026-12-09T14:00:00'));
w.triggers.push({ fn: 'syncMacroDesk', spec: [] }, { fn: 'checkTakeaways', spec: [] }, { fn: 'FC_checkFeeds', spec: ['old'] }, { fn: 'FC_checkFeedsRetry', spec: [] });
w.run('setupFeedCheck(); setupFeedCheck();');
assert.deepStrictEqual(w.triggers.map(function (t) { return t.fn; }).sort(), ['FC_checkFeeds', 'checkTakeaways', 'syncMacroDesk']);
assert.deepStrictEqual(w.triggers.filter(function (t) { return t.fn === 'FC_checkFeeds'; })[0].spec,
  ['timeBased', 'atHour:6', 'nearMinute:55', 'everyDays:1', 'inTimezone:Asia/Singapore']);
assert.strictEqual(w.sent.length, 0);

// 6. Self-contained: it calls only these services, and no name from another .gs file.
const used = Array.from(new Set(fcSrc.replace(/\/\/.*$/gm, '').match(/\b[A-Z][A-Za-z]+(?:App|Service)\b|\bSession\b|\bUtilities\b/g) || [])).sort();
assert.deepStrictEqual(used, ['DriveApp', 'MailApp', 'ScriptApp', 'Session', 'Utilities']);
w = world(fresh(), NOW, null, fcSrc); // FeedCheck.gs by itself runs too
assert.strictEqual(w.run(), 'ok');
console.log('feedcheck.test: all checks passed (' + files.join(', ') + ' loaded together)');
