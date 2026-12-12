const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const source = require('node:fs').readFileSync('site/lag.js','utf8');
function clock(at, zone) {
  const before = process.env.TZ;
  process.env.TZ = zone;
  try {
    const window = {};
    const Fixed = class extends Date {
      static now() { return Date.parse(at); }
      constructor(...args) { super(...(args.length ? args : [at])); }
    };
    vm.runInNewContext(source, {window, Date:Fixed});
    return window;
  } finally {
    if (before === undefined) delete process.env.TZ; else process.env.TZ = before;
  }
}
test('SGT previous close is independent of browser zone at the winter cut', () => {
  for (const zone of ['America/New_York', 'Europe/London', 'Asia/Singapore']) {
    const before = process.env.TZ;
    process.env.TZ = zone;
    try {
      const w = clock('2026-12-11T23:00:00Z',zone);
      assert.equal(w.MacroDeskLag('2026-12-10'), 1);
      assert.match(w.MacroDeskLagLabel('2026-12-10'), /stale by 1 trading day/);
    } finally {
      if (before === undefined) delete process.env.TZ; else process.env.TZ = before;
    }
  }
});
test('Christmas and New Year are excluded on the FX calendar', () => {
  const w = clock('2027-01-02T12:00:00Z','Asia/Singapore');
  assert.equal(w.MacroDeskLag('2026-12-24','EURUSD'),4);
  assert.equal(w.MacroDeskLag('2026-12-31'),0);
  assert.equal(w.MacroDeskLagLabel('2026-12-31','GBPUSD'),'');
});
test('a joint session needs both legs open', () => {
  const w = clock('2027-01-19T12:00:00Z','Asia/Singapore');
  assert.equal(w.MacroDeskLag('2027-01-15','SPX'),0);
  assert.equal(w.MacroDeskLag('2027-01-15','EURUSD'),1);
  assert.equal(w.MacroDeskLag('2027-01-15','EURUSD','SPX'),0);
});
test('invalid ISO dates do not normalize to a different close', () => {
  assert.equal(clock('2026-12-15','UTC').MacroDeskLag('2026-11-31'),null);
});
