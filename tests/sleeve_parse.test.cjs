// parseSleeve_ in scripts/apps_script/Sleeve.gs (made-up cards). Run: node --test tests/sleeve_parse.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { parseSleeve_ } = require('../scripts/apps_script/Sleeve.gs');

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
