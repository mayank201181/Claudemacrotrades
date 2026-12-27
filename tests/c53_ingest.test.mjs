// node --test tests/c53_ingest.test.mjs (Node 24, offline)
// Invented units, labels and dates. TODO tests run and state the desired invariant.
// Paired passing tests pin the observed behaviour until each fault is addressed.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { parseGeminiTrades } from '../supabase/functions/_shared/gemini.ts';
import { parseTradeBook } from '../supabase/functions/_shared/parse.ts';

const first = [
  'SECTION TRADES',
  '## P9901 — toy marble',
  'META: open · proxy MARBLE · long · entry 10 · stop 9 · target 13',
];
function adjacent(heading) {
  const text = [...first, heading, 'META: pending · proxy CUBE · short · entry 80 · stop 84 · target 72'];
  return parseTradeBook(text.join('\n')).trades.map(t => [t.pid, t.proxy, t.entry, t.stop, t.target]);
}

test('two adjacent cards keep their own levels in the printed order', () => {
  assert.deepEqual(adjacent('## P9902 — toy cube'), [
    ['P9901', 'MARBLE', 10, 9, 13], ['P9902', 'CUBE', 80, 84, 72],
  ]);
});

test('today an extra heading mark assigns the second set of levels to the first ID', () => {
  assert.deepEqual(adjacent('### P9902 — toy cube'), [['P9901', 'CUBE', 80, 84, 72]]);
});

test.todo('a malformed second heading must never change the first card’s levels', () => {
  assert.deepEqual(adjacent('### P9902 — toy cube')[0], ['P9901', 'MARBLE', 10, 9, 13]);
});

function forward(label) {
  const [card] = parseGeminiTrades(
    'P9910 LONG AAA/BBB ' + label + ' | Entry 100 (Spot ref 99) | Stop 98 | Target 104 | OPEN',
  );
  return [card.meta.gemini_forward, card.meta.spot_ref, card.entry, card.stop, card.target];
}

test('today the same forward shifts to spot only with the first label layout', () => {
  assert.deepEqual(forward('(3M NDF)'), [true, 99, 99, 97, 103]);
  assert.deepEqual(forward('| 3M NDF'), [true, 99, 100, 98, 104]);
});

test.todo('a forward label after a separator should still shift all three levels by the printed basis', () => {
  assert.deepEqual(forward('| 3M NDF'), [true, 99, 99, 97, 103]);
});
