// The Trades sub-tabs must read a trade block the same way whether its rows are <br>-separated inside one <p>
// (Fable) or one <p> per row (Opus, 22 Dec 2026). Run: node tests/trade_desk_rows.cjs. Every trade below is made up.
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const { chromium } = require('playwright');

const B = (s) => `<b>${s}</b>`;
const inOneP = [
  `<p>${B('TESTED')}<br>${B('long AAABBB [lead ZZ-1]')} · long AB=X · r/r 1.0 · p 55% vs 50% · EV +0.10R · priced partly → ${B('X07')} · rules: R1`
    + `<br>${B('short CCC')} · short CC=X · r/r 1.0 · p 45% vs 50% · EV -0.10R · priced partly → ${B('not carded (c): made-up reason')} · rules: R2<br>Why p sits there: made-up why.</p>`,
  `<table><tr><td>X05</td><td>short DDD</td></tr><tr><td colspan="7">X05 short DDD · held 3 · made-up note</td></tr></table>`,
  `<p>${B('BOOK CHECK')} · BRAKE: off<br>COMMON SHOCK: made up</p>`,
  `<p>${B('CHANGES')}: none<br>${B('CONFLICT')}: made up</p>`,
  `<p>${B('ARMED')} (not cards)<br>ARMED ${B('short FFF')} · trigger a close below 1.234 · expires 31 Dec<br>ARMED ${B('long GGG')} · trigger a close above 2 · expires 31 Dec<br>Fired and dropped: long HHH</p>`,
  `<p>${B('WASHOUT WATCH')}<br>AAABBB up ext +1.7 · boundary made-up date · crowding price only<br>CCC down ext -2.2 · boundary made-up date · crowding price only</p>`,
].join('\n');
const oneEach = [
  `<p>${B('TESTED')} (carded first)</p>`,
  `<p>${B('lead ZZ-1: long AAABBB')} · AB=X (long) · r/r 1.0 · p 55% vs 50% · EV +0.10R (EV_cal +0.00R, thin) · priced partly → ${B('X07')} · rules: R1.</p>`,
  `<p>${B('short CCC')} · CC=X (short) · r/r 1.0 · p 45% vs 50% · EV -0.10R (EV_cal -0.20R) · priced partly → ${B('not carded (c): made-up reason')} · rules: R2. <span>Why p: made-up why.</span></p>`,
  `<p>${B('ARMED short FFF')} · trigger ${B('a close below 1.234')} · expires 31 Dec</p>`,
  `<p>${B('ARMED long GGG')} · trigger a close above 2 · expires 31 Dec</p>`,
  `<p>${B('Fired and dropped:')} long HHH</p>`,
  `<p>${B('OPEN AND PENDING')} (made up)</p>`,
  `<table><tr><td>X05</td><td>short DDD</td></tr><tr><td colspan="7">held 3 · made-up note</td></tr></table>`,
  `<p>${B('BOOK CHECK')} · BRAKE: off</p>`, `<p>${B('COMMON SHOCK:')} made up</p>`,
  `<p>${B('CHANGES:')} none</p>`, `<p>${B('CONFLICT:')} made up</p>`,
  `<p>${B('WASHOUT WATCH')} (boundaries made-up date): ${B('AAABBB up +1.7 · CCC down -2.2')}. Crowding: price only.</p>`,
].join('\n');

(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    await page.setContent('<div></div>');
    await page.addScriptTag({ content: fs.readFileSync(path.join(__dirname, '..', 'site', 'trade-desk.js'), 'utf8') });
    const read = (h) => page.evaluate((x) => {
      const p = window.MacroDeskTradeDesk.parse(x);
      return {
        tested: p.tested.map(({ idea, lead, proxy, p: pp, p0, ev, carded, code, why, rules }) => ({ idea, lead, proxy, pp, p0, ev, carded, code, why, rules })),
        armed: p.armed.map(({ idea, trigger, status }) => ({ idea, trigger, status })), tail: p.armedTail.map((l) => l.text),
        washout: p.washout.map(({ market, dir, ext, boundary }) => ({ market, dir, ext, boundary })),
        notes: Object.keys(p.notes), book: p.book.length, changes: p.changes.map((c) => c.head),
      };
    }, h);
    const a = await read(inOneP), b = await read(oneEach);
    assert.equal(a.tested.length, 2, 'the Why line is not a row of its own');
    assert.equal(a.tested[1].why, 'made-up why.');
    assert.equal(a.armed.length, 2);
    assert.equal(a.washout.length, 2);
    assert.deepEqual(b, a, 'both layouts read alike');
    console.log('trade desk rows: all checks passed');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
