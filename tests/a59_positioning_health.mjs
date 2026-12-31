// Offline DOM and RPC fixtures. node --test tests/a59_positioning_health.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';

const source = readFileSync('site/positioning.js', 'utf8');
const flush = () => new Promise(setImmediate);
const item = (d, f = 'D') => ({ id: 'x', asset: 'UNIT', kind: 'flow', d, f, stale: false });
const now = '2026-12-12T00:30Z';
async function page(snapshots, history, time = now) {
  const window = {};
  runInNewContext(source, { window, Date: class extends Date { static now() { return Date.parse(time); } } });
  const refresh = {}, row = { dataset: { id: 'pos-x' } }, cell = {};
  const el = { querySelectorAll: s => s === 'tr.click[data-series]' ? [row] : [],
    querySelector: s => s === '#pd-x' ? cell : refresh };
  window.MacroDeskPositioning.render(el, { active: () => true, store: () => null, esc: String,
    rpc: async name => name === 'dash_positioning' ? { asof: time, ...snapshots.shift() } : history() });
  await flush();
  return { el, cell, toggle: async () => { row.onclick(); await flush(); },
    refresh: async () => { refresh.onclick(); await flush(); } };
}
test('empty, expired and partially populated snapshots cannot give the all-clear', async () => {
  for (const data of [{ rows: [] }, { asof: '2026-12-11T02:00Z', rows: [item('2026-12-11')] },
                      { rows: [item('2026-12-11')] }]) {
    const { el } = await page([data]);
    assert.equal(el.innerHTML.includes('every series on time'), false);
    assert.match(el.innerHTML, /role="alert"/);
  }
  const p = await page([{ rows: [item('2026-12-11')] }, { rows: [] }]);
  await p.refresh();
  assert.match(p.el.innerHTML, /previous snapshot/);
  assert.match(p.el.innerHTML, /2026-12-11/);
});
test('daily lag honors closures and does not apply to publication frequencies', async () => {
  const { el } = await page([{ rows: [item('2026-12-04')] }]);
  assert.match(el.innerHTML, /stale by 5 days/);
  const holiday = await page([{ rows: [item('2026-12-24'), { ...item('2026-12-15', 'W'), id: 'w' }] }],
    null, '2026-12-26T00:30Z');
  assert.equal(holiday.el.innerHTML.includes('stale by'), false);
});
test('a monthly row names the month it covers, not the first day it is stored under', async () => {
  const { el } = await page([{ rows: [item('2026-10-01', 'M'), { ...item('2026-10-02', 'W'), id: 'w' }] }]);
  assert.match(el.innerHTML, /Oct 2026/);
  assert.equal(el.innerHTML.includes('2026-10-01'), false);
  assert.match(el.innerHTML, /2026-10-02/);
});
const first = '2026-12-04', last = '2026-12-11';
const series = (d) => ({ pts: [['2026-11-27', 0], [first, 1], ...(d === last ? [[last, 0]] : [])] });
test('Refresh replaces open charts and quarantines out-of-sync detail', async () => {
  const dates = [first, last, first];
  const p = await page([first, last, last].map(d => ({ rows: [item(d)] })), () => series(dates.shift()));
  await p.toggle();
  const before = p.cell.innerHTML;
  await p.refresh();
  assert.equal(dates.length, 1);
  assert.match(p.cell.innerHTML, /<svg/);
  assert.notEqual(p.cell.innerHTML, before);
  await p.refresh();
  assert.doesNotMatch(p.cell.innerHTML, /<svg/);
  assert.match(p.cell.innerHTML, /Chart unavailable/);
});
test('late history completion cannot poison the new snapshot cache', async () => {
  let finish, count = 0;
  const p = await page([first, last].map(d => ({ rows: [item(d)] })),
    () => ++count === 1 ? new Promise(resolve => { finish = resolve; }) : series(last));
  await p.toggle();
  await p.refresh();
  const current = p.cell.innerHTML;
  finish(series(first));
  await flush();
  await p.toggle();
  await p.toggle();
  assert.equal(p.cell.innerHTML, current);
});
