// Run with node --test tests/a57_sleeve_sign.test.cjs.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {parseSleeveReport_} = require('../scripts/apps_script/Sleeve.gs');

test('explicit proxy side takes priority over words in the title', () => {
  const text = [
    'OPEN AND PENDING',
    'M21 Short squeeze · SPX long · open',
    'META: open · proxy SPX · entry 100 · stop 95 · target 110',
    'M22 Long-term pressure · HSI short · open',
    'META: open · proxy HSI · entry 100 · stop 105 · target 90',
  ].join('\n');
  const {cards, problems} = parseSleeveReport_(text);
  assert.deepEqual(problems, []);
  assert.deepEqual(cards.map(t => t.direction), [1, -1]);
});

test('Supplementary A48 rule #6 — the weekly instruction uses positive risk distance and a short control', () => {
  const prompt = fs.readFileSync(path.join(__dirname, '..', 'scripts', 'macro_sleeve', 'task_prompt.txt'), 'utf8');
  const step = prompt.split('\n').find(line => line.startsWith('STEP 2,'));
  assert.ok(step.includes('R = direction x (close - entry) / abs(entry - stop)'));
  assert.ok(step.includes('short at 100 with stop 110 and close 95 is +0.50R'));
});
