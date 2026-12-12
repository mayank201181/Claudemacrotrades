// parseSleeve_ in scripts/apps_script/Sleeve.gs (made-up cards). Run: node --test tests/sleeve_parse.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { parseSleeve_, parseSleeveReport_, slvSend_ } = require('../scripts/apps_script/Sleeve.gs');

const FILE = [
  'OPEN AND PENDING',
  'M10 Made-up one · AAA10Y long (yield up) · pending',
  'META: pending · opened 2026-12-06 · proxy JGB10Y · ref 2.000 · entry Mon 7 Dec close · stop 1.900 · target 2.200',
  'RATIONALE: MACRO THEME: made-up central bank keeps hiking · catalyst made-up meeting 18 Dec',
  'THESIS: made-up thesis one',
  'SIGNPOSTS: made-up kill one',
  '',
  'M11 Made-up two · UST2Y long (yield up) · pending limit',
  'META: pending limit · opened 2026-12-06 · proxy UST2Y · ref 4.000 · entry 3.950 (limit) · stop 3.800 · target 4.300',
  'THESIS: made-up thesis two',
  'SIGNPOSTS: made-up kill two',
  '',
  'M12 Made-up three · HSI short · pending limit',
  'META: pending limit · opened 2026-12-06 · proxy HSI · ref 20000 · entry 20100 (limit) · stop 21000 · target 18000',
  'THESIS: made-up thesis three',
  '',
  'TESTED',
].join('\n');

test('"pending limit" cards are their own cards and never overwrite the card above (6 Dec 2026)', () => {
  const c = parseSleeve_(FILE);
  assert.deepEqual(c.map((x) => x.pid), ['M10', 'M11', 'M12']);
  assert.deepEqual(c.map((x) => x.status), ['pending', 'pending', 'pending']);
  assert.equal(c[0].meta.asset, 'JGB10Y');
  assert.equal(c[0].entry, null); // "Mon 7 Dec close" is a fill rule, not a level
  assert.equal(c[1].entry, 3.95);
  assert.equal(c[2].proxy, '^HSI');
  assert.equal(c[2].invalidation, null);
  assert.equal(c[1].thesis, 'made-up thesis two');
});

test('the R66 RATIONALE line leads the thesis', () => {
  const [c] = parseSleeve_(FILE);
  assert.equal(c.thesis, 'MACRO THEME: made-up central bank keeps hiking · catalyst made-up meeting 18 Dec — made-up thesis one');
  assert.equal(c.invalidation, 'made-up kill one');
});

// ---- 9 Dec 2026 review fixes (made-up cards) ----
const FILE2 = [
  'OPEN AND PENDING',
  'M20 Made-up four · SPX long · open',
  'META: open · opened 2026-12-06 · filled 2026-12-07 · proxy SPX · ref 5000 · entry 5000 · stop 4800 · target 5400',
  'THESIS: made-up thesis four',
  'SIGNPOSTS: made-up kill four',
  '',
  'M21 Made-up five · NKY short · resting',
  'META: resting · opened 2026-12-06 · proxy NKY · ref 40000 · entry 40500 (limit) · stop 42000 · target 37000',
  'THESIS: made-up thesis five',
  'SIGNPOSTS: made-up kill five',
  '',
  'M22 Made-up six · long gold, short dollar hedge · open',
  'META: open · opened 2026-12-06 · filled 2026-12-07 · proxy GOLD · ref 250 · entry 250 · stop 240 · target 270',
  '',
  'M23 Made-up seven · UST10Y long (yield up) · open',
  'META: open · opened 2026-12-06 · filled 2026-12-07 · proxy UST10Y · ref 4.000 · entry 4.000 · stop 3.800 · target 4.400',
  '',
  'M24 Made-up eight · UST30Y short (yield down) · open',
  'META: open · opened 2026-12-06 · filled 2026-12-07 · proxy UST30Y · ref 4.500 · entry 4.500 · stop 4.700 · target 4.100',
  '',
  'M25 Made-up nine · UST5Y long (yield down) · open',
  'META: open · opened 2026-12-06 · filled 2026-12-07 · proxy UST5Y · ref 3.900 · entry 3.900 · stop 4.100 · target 3.500',
  '',
  'TESTED',
].join('\n');

test('D1: a header with an unknown status word starts its own card (pending, raw status kept) and never overwrites the card above', () => {
  const { cards, problems } = parseSleeveReport_(FILE2);
  assert.deepEqual(cards.map((x) => x.pid), ['M20', 'M21', 'M22', 'M23', 'M24', 'M25']);
  const [a, b] = cards;
  assert.equal(a.thesis, 'made-up thesis four'); assert.equal(a.invalidation, 'made-up kill four'); assert.equal(a.proxy, '^GSPC');
  assert.equal(a.meta.status_raw, null);
  assert.equal(b.status, 'pending'); assert.equal(b.meta.status_raw, 'resting'); assert.equal(b.title, 'Made-up five · NKY short');
  assert.equal(b.thesis, 'made-up thesis five'); assert.equal(b.proxy, '^N225'); assert.equal(b.direction, -1);
  assert.ok(problems.some((p) => /^M21: status "resting"/.test(p)));
});

test('D2: the first long/short word in the title is the direction', () => {
  const c = parseSleeve_(FILE2).find((x) => x.pid === 'M22');
  assert.equal(c.direction, 1);
});

test('D3: a yield card is titled pay/receive; the stored direction (the side of the yield proxy) is unchanged', () => {
  const { cards, problems } = parseSleeveReport_(FILE2);
  const by = (pid) => cards.find((x) => x.pid === pid);
  assert.equal(by('M23').title, 'Made-up seven · pay UST10Y (yield up)'); assert.equal(by('M23').direction, 1); assert.equal(by('M23').proxy, '^TNX');
  assert.equal(by('M23').meta.title_raw, 'Made-up seven · UST10Y long (yield up)');
  assert.equal(by('M24').title, 'Made-up eight · receive UST30Y (yield down)'); assert.equal(by('M24').direction, -1);
  // a title that contradicts itself is left exactly as printed and reported
  assert.equal(by('M25').title, 'Made-up nine · UST5Y long (yield down)'); assert.equal(by('M25').direction, 1); assert.equal(by('M25').meta.title_raw, null);
  assert.ok(problems.some((p) => /^M25: .*contradicts itself/.test(p)));
  // the earlier file: same directions as before the fix
  assert.deepEqual(parseSleeve_(FILE).map((x) => x.direction), [1, 1, -1]);
  assert.equal(parseSleeve_(FILE)[0].title, 'Made-up one · pay AAA10Y (yield up)');
});

test('D4: an open or pending card with no proxy is reported', () => {
  const { problems } = parseSleeveReport_(FILE);
  assert.ok(problems.some((p) => /^M10: no proxy \(asset JGB10Y has no Yahoo series\)/.test(p)));
  assert.ok(problems.some((p) => /^M11: no proxy/.test(p)));
  assert.ok(!problems.some((p) => /^M12/.test(p)));
  assert.deepEqual(parseSleeveReport_(FILE2).problems.filter((p) => /no proxy/.test(p)), []);
});

test('D5: no cards, a refused upsert or any problem mails the owner, at most once a day', () => {
  const mails = [], store = {};
  let code = 200, posts = 0;
  global.TOKEN = 'made-up';
  global.PropertiesService = { getScriptProperties: () => ({ getProperty: (k) => (k in store ? store[k] : null), setProperty: (k, v) => { store[k] = v; } }) };
  global.Session = { getEffectiveUser: () => ({ getEmail: () => 'owner@example.com' }) };
  global.MailApp = { sendEmail: (to, subject, body) => mails.push({ to, subject, body }) };
  global.UrlFetchApp = { fetch: () => { posts++; return { getResponseCode: () => code, getContentText: () => 'made-up reply' }; } };
  const CLEAN = FILE2.split('\n').slice(0, 6).concat(['TESTED']).join('\n'); // M20 only: no problem
  assert.equal(slvSend_(CLEAN), true); assert.equal(mails.length, 0); assert.equal(posts, 1);
  // zero cards
  assert.equal(slvSend_('nothing here'), true); assert.equal(mails.length, 1);
  assert.equal(mails[0].to, 'owner@example.com'); assert.match(mails[0].body, /no cards parsed/);
  // same day: no second mail, whatever the cause
  code = 500;
  assert.equal(slvSend_(CLEAN), false); assert.equal(mails.length, 1);
  // next day: a refused upsert mails
  delete store.SLEEVE_ALERT_DAY;
  assert.equal(slvSend_(CLEAN), false); assert.equal(mails.length, 2); assert.match(mails[1].body, /upsert refused: HTTP 500/);
  // next day: a problem list mails, and the cards are still sent
  delete store.SLEEVE_ALERT_DAY; code = 200;
  assert.equal(slvSend_(FILE2), true); assert.equal(mails.length, 3); assert.match(mails[2].body, /M21: status "resting"/);
  // a failing MailApp never stops the load
  delete store.SLEEVE_ALERT_DAY;
  global.MailApp = { sendEmail: () => { throw new Error('no permission'); } };
  assert.equal(slvSend_(FILE2), true);
});

test('A57-008: a cancelled card loads as void, never as a pending row the marker could fill', () => {
  const txt = FILE2.replace('M21 Made-up five · NKY short · resting', 'M21 Made-up five · NKY short · cancelled')
    .replace('META: resting · opened', 'META: cancelled · opened');
  assert.notEqual(txt, FILE2);
  const { cards } = parseSleeveReport_(txt);
  assert.equal(cards[1].status, 'void');
});
