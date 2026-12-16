// Offline. The seed supplies a winter weekday, summer is the same week 26 weeks earlier.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const seed = 20261216;
const day = 86400000;
const winter = Date.UTC(Math.floor(seed / 10000), Math.floor(seed / 100) % 100 - 1, seed % 100);
const iso = t => new Date(t).toISOString().slice(0, 10);
const script = new vm.Script(fs.readFileSync('site/lag.js', 'utf8'));

test('badge waits for NY roll, while calendar differences, Tokyo and venue holidays still work', () => {
  for (const [date, hour] of [[winter,22], [winter-26*7*day,21]]) {
    const window = {};
    let now = date + hour * 3600000 - 1;
    script.runInNewContext({window, Date:class extends Date {static now() {return now;}}});
    const yesterday = iso(date-day), lag = window.MacroDeskLagLabel;
    assert.equal(window.MacroDeskLag(yesterday, 'USDJPY'), 1);
    assert.equal(lag(yesterday, 'USDJPY'), '');
    assert.equal(lag(yesterday, 'USDKRW'), '');
    assert.equal(lag(yesterday, 'NKY', 'USDJPY'), '');
    assert.equal(lag(yesterday, 'SPX', 'DXY'), '');
    assert.equal(lag(yesterday, 'VIX'), '');
    assert.equal(lag(yesterday, 'NKY', 'VIX'), '');
    assert.match(lag(iso(date-2*day), 'USDJPY'), /stale by 1 trading day/);
    assert.match(lag(yesterday, 'SPX'), /stale by 1 trading day/);
    assert.match(lag(yesterday, 'NKY'), /stale by 1 trading day/);
    now++;
    assert.match(lag(yesterday, 'USDJPY'), /stale by 1 trading day/);
    assert.match(lag(yesterday, 'NKY', 'USDJPY'), /stale by 1 trading day/);
    assert.match(lag(yesterday, 'VIX'), /stale by 1 trading day/);
    assert.match(lag(yesterday, 'NKY', 'VIX'), /stale by 1 trading day/);
    now -= 3600001;
    assert.equal(lag(yesterday, 'SPX'), '');
    now++;
    assert.match(lag(yesterday, 'SPX'), /stale by 1 trading day/);
  }
});
