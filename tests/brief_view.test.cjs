// Brief (owner's ask, 1 Jan 2027, 18:07 SGT): one page in four sub-tabs, split only in the display. Made-up text only.
// Run: cd tests && npm ci && node brief_view.test.cjs
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const { JSDOM } = require('jsdom');
const site = path.join(__dirname, '..', 'site'), read = (f) => fs.readFileSync(path.join(site, f), 'utf8');
function load(part) {
  const w = new JSDOM(`<style>${read('style.css')}</style><header class="topbar"><div id="briefSeg"><button data-part="news"></button><button data-part="shows"></button><button data-part="ahead"></button><button data-part="comments"></button><button data-part="signals"></button></div></header><main><div id="feedBody"></div></main>`, { url: 'https://desk.test/', runScripts: 'outside-only', pretendToBeVisual: true }).window;
  if (part) w.sessionStorage.setItem('part', part);
  w.scrolls = []; w.scrollTo = (o) => w.scrolls.push(o.top);
  w.eval(read('gemini-themes.js')); w.eval(read('brief.js')); w.MacroDeskBrief.start({ changed: () => w.MacroDeskBrief.sync(true), asked: null }); return w;
}
const it = (n, t) => `<p><b>${n}. ${t}</b> Text.</p>`;
const PAGE = it(1, 'Trend followers sold (item 3).') + it(2, 'Alpha rose, see items 1 and 4, 2 and item 9.') + it(3, 'Highs, lows and large moves: beta.') + '<table><tr><th>M</th><th>R</th></tr><tr><td><b>B ▲</b></td><td>See item 2.</td></tr><tr><td colspan="2">Card, item 1.</td></tr></table>' +
  it(4, 'Positioning: gamma.') + it(5, 'Seasonality: delta.') + it(6, 'Trend, momentum and technicals: eps.') + it(7, 'Worth watching: eta.') + it(8, 'Worth hearing: theta.') + it(9, 'Days ahead: zeta.');
const draw = (w, html, misc = '') => { const b = w.document.querySelector('#feedBody'); b.innerHTML = w.MacroDeskGeminiThemes.html({ source: 'opus_writer', d: '2027-01-01', subject: 's', intro: '', sections: [{ title: '', html: `<p>Themes of the day</p><h3>New (9)</h3>${html}${misc}` }] }); w.MacroDeskBrief.dress(b); w.MacroDeskBrief.sync(true); return b; };
const shut = (w, el) => { for (let x = el; x; x = x.parentElement) if (w.getComputedStyle(x).display === 'none') return true; return false; };
const seen = (w) => [...w.document.querySelectorAll('article.gt-item')].filter((a) => !shut(w, a)).map((a) => Number(a.querySelector('.tt-n').textContent));
let w = load(), b = draw(w, PAGE); const press = (p) => w.document.querySelector(`#briefSeg [data-part="${p}"]`).click();
assert.deepEqual(seen(w), [1, 2], 'the news items only');
press('signals'); assert.deepEqual(seen(w), [3, 4, 5, 6]); assert.ok(shut(w, b.querySelector('.tt-group > h3')), 'no news heading above the signals');
press('shows'); assert.deepEqual(seen(w), [7, 8]); press('ahead'); assert.deepEqual(seen(w), [9]);
// Each part ends with a way to the next; together they hold the whole page.
press('news'); const next = () => [...b.querySelectorAll('.brief-next')].filter((x) => !shut(w, x));
assert.equal(next().length, 1); next()[0].querySelector('button').click(); assert.equal(w.MacroDeskBrief.part(), 'shows'); next()[0].querySelector('button').click(); assert.deepEqual(seen(w), [9]); next()[0].querySelector('button').click(); assert.equal(w.MacroDeskBrief.part(), 'comments'); press('signals'); assert.deepEqual(seen(w), [3, 4, 5, 6], 'Signals stands last'); assert.equal(next().length, 0);
// References open the item in its sub-tab, also from a card; an item never links to itself.
assert.deepEqual([...b.querySelectorAll('.item-ref')].map((a) => a.textContent), ['item 3', '1', '4', 'item 9', 'item 2', 'item 1']);
press('news'); b.querySelector('.item-ref').click(); assert.equal(w.MacroDeskBrief.part(), 'signals');
assert.match(b.textContent, /see items 1 and 4, 2 and item 9\./, 'the words stay as written');
w.MacroDeskBrief.show(b.querySelectorAll('article')[8]); assert.deepEqual(seen(w), [9], 'a search hit opens its sub-tab');
w.MacroDeskBrief.sync(false); assert.equal(seen(w).length, 9, 'elsewhere the page stands whole'); assert.equal(next().length, 0);
// A page without those parts says so.
w = load(); b = draw(w, it(1, 'Alpha rose.')); press('signals'); assert.deepEqual(seen(w), []); assert.match(next().map((x) => x.textContent).join(), /no Signals part/); next()[0].querySelector('button').click(); assert.deepEqual(seen(w), [1]);
// A page without shows leads from the news straight to the days ahead.
w = load(); b = draw(w, it(1, 'Alpha rose.') + it(2, 'Positioning: gamma.') + it(3, 'Days ahead: zeta.')); press('news'); next()[0].querySelector('button').click(); assert.deepEqual(seen(w), [3]);
// The same day stays on its sub-tab after a reload, another day starts on News.
const day = new Date(Date.now() + 288e5).toISOString().slice(0, 10);
assert.equal(load(`shows ${day}`).MacroDeskBrief.part(), 'shows'); assert.equal(load('shows 2026-12-01').MacroDeskBrief.part(), 'news');
console.log('brief view: ok');
