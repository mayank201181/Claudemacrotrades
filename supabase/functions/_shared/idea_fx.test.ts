// Synthetic directions only. No ledger, account or quote data.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { ideaDirection, parseEmailTested, parseLedgerT } from './parse.ts';

const currencies = { JPY: 'Japanese yen', KRW: 'won', INR: 'Indian rupee', TWD: 'Taiwan dollar',
  IDR: 'rupiah', SGD: 'Singapore dollar', CAD: 'Canadian dollar', CHF: 'Swiss franc', CNH: 'offshore yuan' };
for (const [ccy, label] of Object.entries(currencies)) {
  test('B17 ' + ccy + ' local side versus the quoted USD pair', () => {
    const proxy = ccy + '=X';
    for (const [verb, side] of Object.entries({ long: 1, buy: 1, short: -1, sell: -1 })) {
      for (const local of [ccy, ccy + ' vs USD', ccy + '/USD', ccy + 'USD', 'the ' + label]) {
        assert.equal(ideaDirection(verb + ' ' + local, proxy), -side, local);
      }
      assert.equal(ideaDirection(verb.toUpperCase() + ' ' + ccy.toLowerCase(), ' '+proxy.toLowerCase()+' '), -side);
      for (const direct of ['USD' + ccy, 'USD/' + ccy, 'USD vs ' + ccy, proxy]) {
        assert.equal(ideaDirection(verb + ' ' + direct, proxy), side, direct);
      }
    }
  });
}

test('B17 ledger and mail invert a currency idea once. An explicit proxy side takes priority', () => {
  const date = '2026-12-19';
  function ledger(idea: string, proxy: string) {
    return parseLedgerT(date + ' · T · ' + idea + ' → not carded (c) · proxy ' + proxy, 'fable', 1);
  }
  assert.equal(ledger('Short rupee', 'INR=X')?.direction, 1);
  assert.equal(ledger('Short INR', 'short INR=X')?.direction, -1);
  assert.equal(ledger('Long JPY', 'long JPY=X')?.direction, 1);
  const [mail] = parseEmailTested('<p>Buy yen · JPY=X → not carded (c)</p>', 'opus', date);
  assert.equal(mail.direction, -1);
  assert.equal(mail.proxy, 'JPY=X');
});

test('B17 only the object of a currency trade changes sign', () => {
  assert.equal(ideaDirection('Long EUR', 'EURUSD=X'), 1);
  assert.equal(ideaDirection('Buy JPY', 'JPYUSD=X'), 1);
  assert.equal(ideaDirection('Buy SGD', 'JPY=X'), 1);
  assert.equal(ideaDirection('Sell JPY', null), -1);
  assert.equal(ideaDirection('Long USDJPY as yen falls', 'JPY=X'), 1);
  assert.equal(ideaDirection('Short USD vs yen', 'JPY=X'), -1);
  assert.equal(ideaDirection('Long JPY=X', 'JPY=X'), 1);
  assert.equal(ideaDirection('Pay JPY', 'JPY=X'), -1);
  assert.equal(ideaDirection('Long JPY / short USD', 'JPY=X'), -1);
  assert.equal(ideaDirection('Buy JPY puts', 'JPY=X'), 1);
  assert.equal(ideaDirection('Sell JPY 1m put', 'JPY=X'), -1);
  assert.equal(ideaDirection('Long JPY 10y yields', 'JPY=X'), 1);
  assert.equal(ideaDirection('Long JPY rates', 'JPY=X'), 1);
  assert.equal(ideaDirection('Long JPY/EUR', 'JPY=X'), 1);
  assert.equal(ideaDirection('Long JPY', 'JPY=X-KRW=X'), 1);
  assert.equal(ideaDirection('JPY vs USD', 'JPY=X'), null);
  assert.equal(ideaDirection('Long 10y bonds', '^TNX'), -1);
  assert.equal(ideaDirection('Long 10y yield', '^TNX'), 1);
});
