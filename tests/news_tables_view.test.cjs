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
<tr><td colspan="2">Card text with <u>key words</u>.<br><br>Second paragraph.<br><a href="https://desk.test/?view=analogs&chart=ALPHA#n=A">Price chart: ALPHA</a><br>closes of Thursday · Sources: <a href="https://news.test/a">News A</a> <b>What happened afterwards, when beta fell</b> Ten cases. <b>Next 2 sessions:</b> 7 rose. <b>More:</b> <a href="https://desk.test/?tab=research&study=Z1">Open study Z1</a></td></tr>
<tr><td><em><b>GAMMA ▼</b><br>low</em></td><td>No card here.</td></tr></tbody></table>`;
let m = draw(`<p><b>1. Highs and lows.</b> Lead.<br>Thursday · Sources: <a href="https://news.test/b">News B</a></p>\n${TABLE}\n<p><b>2. Next item.</b> Text.</p>`);
assert.equal(m.querySelectorAll('article').length, 2, 'the table belongs to item 1 and makes no item');
const item = m.querySelector('article'), row = item.querySelector('.nt-row'), name = row.querySelector('.nt-m'), card = item.querySelector('.nt-more .nt-card');
assert.ok(name.classList.contains('pos') && item.querySelectorAll('.nt-m')[1].classList.contains('neg'), 'up is green, down is red');
assert.equal(item.querySelectorAll('.nt-row').length, 1, 'a market without a card does not open');
assert.ok(!card.querySelector('details, .tt-btn'), 'everything in a card stands open');
assert.equal(card.querySelector('.nt-src').textContent, 'closes of Thursday · Sources: News A ');
assert.deepEqual([...card.querySelectorAll('.nt-after p')].map((p) => p.textContent.trim()), ['What happened afterwards, when beta fell Ten cases.', 'Next 2 sessions: 7 rose.', 'More: Open study Z1']);
assert.ok(card.querySelector('.nt-after').compareDocumentPosition(card.querySelector('.nt-src')) & 4, 'what happened stands above the sources');
const boxes = item.querySelectorAll('.nt-box'); assert.ok(boxes.length === 1 && boxes[0].querySelector('.nt-m.neg') && boxes[0].textContent.includes('low') && !item.querySelector('em'), 'a first cell that is one em gets the blue box');
assert.match(card.querySelector('.tt-text').textContent, /Second paragraph\..*Price chart: ALPHA/s);
assert.equal(item.querySelectorAll(':scope > .gt-body .tt-src a').length, 1, 'the item keeps its own sources');
const click = (el) => el.dispatchEvent(new w.MouseEvent('click', { bubbles: true }));
click(row.cells[1]); assert.ok(row.classList.contains('on')); assert.equal(name.getAttribute('aria-expanded'), 'true');
click(card); assert.ok(row.classList.contains('on'), 'a tap inside the card leaves it open');
name.dispatchEvent(new w.KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); assert.ok(!row.classList.contains('on'));
// The tiny arrow outside a blue box comes from the card's first words; no box or another opening: no arrow.
const ROW = (cell, card) => `<tr><td>${cell}</td><td>x</td></tr><tr><td colspan="2">${card}</td></tr>`;
m = draw(`<p><b>1. Boxes.</b> Lead.</p><table><tbody><tr><th>Market</th><th>Reason</th></tr>${ROW('<em><b>A ▼</b><br>low</em>', '<b>Odds: higher, the opposite.</b> Was lower.')}${ROW('<em><b>B ▲</b></em>', '<b>Odds: lower.</b> x')}${ROW('<em><b>C ▲</b></em>', 'No odds, higher.')}${ROW('<b>D ▲</b>', '<b>Odds: lower.</b> x')}</tbody></table>`);
assert.deepEqual([...m.querySelectorAll('.nt-row')].map((r) => { const a = r.querySelector('.nt-next'); return a && `${a.textContent}${a.className}${!!a.closest('.nt-box')}`; }), ['▲nt-next posfalse', '▼nt-next negfalse', null, null]);
assert.ok(m.querySelector('.nt-m').classList.contains('neg'), 'the arrow inside the box stays what has happened');
// The small box for the last 5 years: its own words in the card, inside the big box where there is one, and it may point the other way.
m = draw(`<p><b>1. Five.</b> Lead.</p><table><tbody><tr><th>Market</th><th>Reason</th></tr>${ROW('<em><b>A ▼</b><br>low</em>', '<b>Odds: lower.</b> x<br><b>Last 5 years: higher.</b> y')}${ROW('<b>B ▲</b><br>high', 'No odds.<br><b>Last 5 years: lower.</b> y')}${ROW('<b>C ▲</b>', 'Last 5 years: higher, not in bold.')}</tbody></table>`);
assert.deepEqual([...m.querySelectorAll('.nt-row')].map((r) => { const a = r.querySelector('.nt-five'); return a && `${a.textContent}|${a.className}|${!!a.closest('.nt-box')}|${r.querySelector('.nt-next')?.textContent}`; }), ['5y\u00a0▲|nt-five pos|true|▼', '5y\u00a0▼|nt-five neg|false|undefined', null]);
// The long history stands bottom left, labelled by its length; 20 years is the big box itself and gets none.
m = draw(`<p><b>1. Long.</b> Lead.</p><table><tbody><tr><th>Market</th><th>Reason</th></tr>${ROW('<em><b>A ▼</b><br>low</em>', '<b>Odds: lower.</b> x<br><b>Last 5 years: higher.</b> y<br><b>Last 34 years: lower.</b> z')}${ROW('<b>B ▲</b>', '<b>Last 20 years: lower.</b> y')}</tbody></table>`);
assert.deepEqual([...m.querySelectorAll('.nt-row')].map((r) => [...r.querySelectorAll('.nt-long, .nt-five')].map((a) => `${a.textContent}|${a.className}`)), [['34y\u00a0▼|nt-long neg', '5y\u00a0▲|nt-five pos'], []]);
// Another table stays above the items of its group, as before.
m = draw('<p><b>1. One.</b> Text.</p><table><tbody><tr><td>a</td><td>b</td></tr></tbody></table>');
assert.ok(!m.querySelector('.nt') && m.querySelector('.tt-group > div table'));
console.log('news tables: ok');
