// News tables (1 Jan 2027): a plain table after an item becomes rows that open a card. Made-up text only.
// Run: cd tests && npm ci && node news_tables_view.test.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('jsdom');
const w = new JSDOM('<main></main>', { url: 'https://desk.test/', runScripts: 'outside-only' }).window;
w.eval(fs.readFileSync(path.join(__dirname, '..', 'site', 'gemini-themes.js'), 'utf8'));
const draw = (body) => { const m = w.document.querySelector('main'); m.innerHTML = w.MacroDeskGeminiThemes.html({ source: 'x', d: '2027-01-01', subject: 's', intro: '', sections: [{ title: '', html: `<p>Themes of the day</p><h3>New (2)</h3>${body}` }] }); return m; };
const TABLE = `<table><tbody><tr><th>Market</th><th>Reason</th></tr>
<tr><td><b>ALPHA ▲</b><br>52-week high</td><td>Because of beta.</td></tr>
<tr><td colspan="2">Card text with <u>key words</u>.<br><br>Second paragraph.<br><a href="https://desk.test/?view=analogs&chart=ALPHA#n=A">Price chart: ALPHA</a><br>closes of Thursday · Sources: <a href="https://news.test/a">News A</a></td></tr>
<tr><td><b>GAMMA ▼</b></td><td>No card here.</td></tr></tbody></table>`;
let m = draw(`<p><b>1. Highs and lows.</b> Lead.<br>Thursday · Sources: <a href="https://news.test/b">News B</a></p>\n${TABLE}\n<p><b>2. Next item.</b> Text.</p>`);
assert.equal(m.querySelectorAll('article').length, 2, 'the table belongs to item 1 and makes no item');
const item = m.querySelector('article'), row = item.querySelector('.nt-row'), name = row.querySelector('.nt-m'), card = item.querySelector('.nt-more .nt-card');
assert.ok(name.classList.contains('pos') && item.querySelectorAll('.nt-m')[1].classList.contains('neg'), 'up is green, down is red');
assert.equal(item.querySelectorAll('.nt-row').length, 1, 'a market without a card does not open');
assert.ok(card.querySelector('.tt-text > u') && !/Sources:/.test(card.textContent) && card.querySelector('.tt-src a').href === 'https://news.test/a', 'the card folds its own sources');
assert.match(card.querySelector('.tt-text').textContent, /Second paragraph\..*Price chart: ALPHA/s);
assert.equal(item.querySelectorAll(':scope > .gt-body .tt-src a').length, 1, 'the item keeps its own sources');
const click = (el) => el.dispatchEvent(new w.MouseEvent('click', { bubbles: true }));
click(row.cells[1]); assert.ok(row.classList.contains('on')); assert.equal(name.getAttribute('aria-expanded'), 'true');
click(card); assert.ok(row.classList.contains('on'), 'a tap inside the card leaves it open');
name.dispatchEvent(new w.KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); assert.ok(!row.classList.contains('on'));
// Another table stays above the items of its group, as before.
m = draw('<p><b>1. One.</b> Text.</p><table><tbody><tr><td>a</td><td>b</td></tr></tbody></table>');
assert.ok(!m.querySelector('.nt') && m.querySelector('.tt-group > div table'));
console.log('news tables: ok');
