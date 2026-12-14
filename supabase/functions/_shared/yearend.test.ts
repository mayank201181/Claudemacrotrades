// Run: npx -y tsx --test supabase/functions/_shared/yearend.test.ts
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { barsAtCut, yeCaptureFrom, yeDayDue, yearEndLinear, yeKey } from './yearend.ts';
import type { Bar } from './marks.ts';

const H = 3600000;
const bar = (sd: string, c: number, closeUtcHour = 22): Bar => ({ ts: Date.parse(sd + 'T00:00:00Z'), o: c, h: c, l: c, c, sd, ce: Date.parse(sd + 'T00:00:00Z') + closeUtcHour * H });

test('capture window: 1 Jan 00:00 UTC for ten days, keyed by the year that ended', () => {
  assert.equal(yeDayDue(Date.parse('2026-12-31T23:59:00Z')), null);
  assert.equal(yeDayDue(Date.parse('2027-01-01T00:07:00Z')), '2026-12-31');
  assert.equal(yeDayDue(Date.parse('2027-01-10T23:07:00Z')), '2026-12-31');
  assert.equal(yeDayDue(Date.parse('2027-01-11T00:07:00Z')), null);
  assert.equal(yeDayDue(Date.parse('2027-06-01T00:00:00Z')), null);
  assert.equal(yeKey('2026-12-31'), 'ye2026');
  assert.equal(yeCaptureFrom('2026-12-31'), Date.parse('2027-01-01T00:00:00Z'));
});

test('linear: the 31 Dec close, not a later session', () => {
  const d = [bar('2026-12-29', 100), bar('2026-12-30', 101), bar('2026-12-31', 102), bar('2027-01-04', 110)];
  const ye = yearEndLinear(d, { dir: 1, entry: 100, oneR: 2, fillTs: Date.parse('2026-12-20T00:00:00Z') }, '2026-12-31');
  assert.deepEqual(ye, { d: '2026-12-31', mark: 102, r: 1, basis: 'daily close' });
  // a short: R is signed by direction
  const s = yearEndLinear(d, { dir: -1, entry: 100, oneR: 2, fillTs: null }, '2026-12-31');
  assert.equal(s!.r, -1);
});

test('linear: a venue shut on 31 Dec uses its last session (Tokyo 30 Dec)', () => {
  const d = [bar('2026-12-29', 50000, 6), bar('2026-12-30', 50500, 6), bar('2027-01-04', 51000, 6)];
  const ye = yearEndLinear(d, { dir: 1, entry: 50000, oneR: 1000, fillTs: null }, '2026-12-31');
  assert.equal(ye!.d, '2026-12-30');
  assert.equal(ye!.r, 0.5);
});

test('linear: filled after the last close of the year starts at entry; no recent close gives no mark', () => {
  const d = [bar('2026-12-31', 102)];
  const late = yearEndLinear(d, { dir: 1, entry: 101, oneR: 1, fillTs: Date.parse('2026-12-31T22:30:00Z') }, '2026-12-31');
  assert.deepEqual(late, { d: '2026-12-31', mark: 101, r: 0, basis: 'filled after the last close of the year: entry' });
  assert.equal(yearEndLinear([bar('2026-12-15', 1)], { dir: 1, entry: 1, oneR: 1, fillTs: null }, '2026-12-31'), null);
  assert.equal(yearEndLinear([], { dir: 1, entry: 1, oneR: 1, fillTs: null }, '2026-12-31'), null);
  assert.equal(yearEndLinear(d, { dir: 1, entry: 1, oneR: 0, fillTs: null }, '2026-12-31'), null);
});

test('convexity replay keeps only bars finished by the 22:00 UTC close', () => {
  const h: Bar[] = [20, 21, 22, 23].map((k) => ({ ts: Date.parse('2026-12-31T00:00:00Z') + k * H, o: 1, h: 1, l: 1, c: k }));
  const { h: hh, d, cut } = barsAtCut(h, [bar('2026-12-31', 1), bar('2027-01-04', 2)], '2026-12-31');
  assert.equal(cut, Date.parse('2026-12-31T22:00:00Z'));
  assert.deepEqual(hh.map((b) => b.c), [20, 21]);
  assert.equal(d.length, 1);
});

test('linear: a missing 31 Dec bar for a market that traded then gives no mark yet (retry), a holiday does not', () => {
  const d = [bar('2026-12-29', 100), bar('2026-12-30', 101)];
  const t = { dir: 1, entry: 100, oneR: 2, fillTs: null };
  assert.equal(yearEndLinear(d, t, '2026-12-31', '2026-12-31'), null);
  assert.equal(yearEndLinear(d, t, '2026-12-31', '2026-12-30')!.r, 0.5);
  assert.equal(yearEndLinear(d, t, '2026-12-31', null)!.d, '2026-12-30');
});
