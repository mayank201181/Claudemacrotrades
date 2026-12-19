const assert = require('node:assert/strict');
const { test } = require('node:test');
const { readFileSync } = require('node:fs');
const { JSDOM } = require('jsdom');

async function daily(market, time) {
  const { window } = new JSDOM('<main></main>', { runScripts: 'outside-only' });
  try {
    window.Date.now = () => Date.parse(time);
    window.eval(readFileSync('site/positioning.js', 'utf8'));
    const el = window.document.querySelector('main');
    const row = { id:'fixture', asset:market, market, kind:'flow', f:'D', d:'2026-11-10', stale:false, v:1 };
    window.MacroDeskPositioning.render(el, { active:() => true, esc:String, store:() => null,
      rpc:async () => ({ asof: time, rows:[row] }) });
    await new Promise(resolve => setImmediate(resolve));
    assert.ok(el.querySelector('tr[data-series]'));
    return el.textContent;
  } finally {
    window.close();
  }
}

// 261111 is in closures.XSIF alone of the two US calendars.
for (const market of ['RT_UST2', 'RT_UST5', 'RT_UST10', 'RT_UST30', 'EQ_SPX']) {
  test('B14 daily freshness on the SIFMA holiday and the next close, ' + market, async () => {
    const equity = market === 'EQ_SPX';
    for (const t of ['2026-11-12T00:30Z', '2026-11-12T21:59Z', '2026-11-12T22:00Z']) {
      const n = (equity ? 1 : 0) + (Date.parse(t) >= Date.parse('2026-11-12T' + (equity ? '21' : '22') + ':00Z'));
      const text = await daily(market, t);
      if (n) assert.ok(text.includes('stale by ' + n + ' day'), text);
      else assert.doesNotMatch(text, /stale by|calendar unavailable/);
    }
  });
}
