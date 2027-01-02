// A link inside a News page carries the market it speaks of, and the tab opens at that row. Made-up text and rows only.
// Run: cd tests && npm ci && node desk_links.test.cjs
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const { JSDOM } = require('jsdom');
const dom = new JSDOM('<main><div id="scoresBody"></div></main>', { url: 'https://macro-desk-lake.vercel.app/', runScripts: 'outside-only' });
const w = dom.window, d = w.document;
w.eval(fs.readFileSync(path.join(__dirname, '..', 'site', 'desk-links.js'), 'utf8'));
const L = w.MacroDeskLinks, T = L._test, eq = (a, b, m) => assert.deepEqual([...a], b, m);

// Names in a text.
eq(T.codesOf('Silver fell while the yen rose'), ['SILVER', 'USDJPY']);
eq(T.codesOf('One-month euro volatility against the yen'), ['EURJPY']);
eq(T.codesOf('The Australian dollar and the Taiwan dollar'), ['AUDUSD', 'USDTWD']);
eq(T.codesOf('CNH/JPY and USD/CNH'), ['CNHJPY', 'USDCNH']);
eq(T.codesOf("Singapore's five-year swap rate"), ['SG5YS', 'SG5Y']);
eq(T.codesOf('Japan 10-year yield, US 2s10s'), ['JP10Y', 'US2Y10Y']);
eq(T.codesOf('a one-year high at 64.7 euros, 3 billion won'), []);
eq(T.codesOf('The dollar gained'), ['DXY']);
// Names of rows.
for (const [id, c] of Object.entries({ XAGUSD: 'SILVER', SILVER_FUT: 'SILVER', GLD: 'GOLD', CPER: 'COPPER', EUR: 'EURUSD', JPY: 'USDJPY', UST10: 'US10Y', CRV_JP_GOV_10Y: 'JP10Y', SGD5YSORA: 'SG5YS', USDCNY: 'USDCNH', HenryHub: 'NATGAS', NKY: 'N225', USD5YSPREAD: '', NOTHING: '' })) assert.equal(T.codeOf(id), c, id);
for (const [n, c] of Object.entries({ Silver: 'SILVER', 'Silver VXSLV': '', 'Gold GVZ': 'GVZ', 'Singapore 5Y SORA swap': 'SG5YS', 'Brent crude, December 2027': '', 'US dollar index (DXY)': 'DXY', 'Japan 2s10s curve': 'JP2Y10Y', 'Euro 10Y Euribor swap': 'EU10YS', 'France-Germany 10Y spread': '' })) assert.equal(T.moverOf(n), c, n);

// Links of a page.
const HOME = 'https://macro-desk-lake.vercel.app/?';
const page = d.createElement('div'); d.body.append(page);
const item = (h, body, box = '') => `<article class="gt-item"><p class="tt-text"><b>${h}</b> ${body}</p><p class="gt-meta">x <button data-gt-go="attention">Attention</button></p><details class="tt-src"><summary>Sources</summary>${box}</details></article>`;
const a = (q, t) => `<a href="${HOME}${q}">${t}</a>`;
page.innerHTML = item('Gold and silver fall.', `Gold lost 1%. Silver has spent 40 sessions in its bottom tenth, while gold enters a season in which it rose in 12 of the past 15 years (${a('tab=attention', 'attention list')}, ${a('tab=seasonality', 'seasonality')}).`, a('tab=attention', 'Attention list'))
  + item('Foreigners sell Korea.', `Foreign funds sold Korean shares (${a('tab=asiaflows', 'flows')}). ${a('tab=attention', 'Upcoming releases')}`)
  + item('Banks trade.', `Nothing here (${a('tab=attention', 'list')}). ${a('tab=research&amp;study=C28', 'study')} ${a('view=analogs&amp;chart=US10Y', 'Price chart: US10Y')}`)
  + item('Euro slips.', `<a href="https://example.com/?tab=attention">elsewhere</a>`);
L.dress(page);
const href = [...page.querySelectorAll('a')].map((x) => x.getAttribute('href').replace(HOME, ''));
eq(href, ['tab=attention&at=SILVER.GOLD', 'tab=seasonality&at=GOLD.SILVER', 'tab=attention&at=SILVER.GOLD', 'tab=asiaflows&at=kr_foreign_kospi', 'tab=attention&at=UPCOMING',
  'tab=attention&at=US10Y', 'tab=research&study=C28', 'view=analogs&chart=US10Y', 'https://example.com/?tab=attention']);
eq([...page.querySelectorAll('[data-gt-go]')].map((b) => b.dataset.at), ['SILVER.GOLD', 'UPCOMING', 'US10Y', 'EURUSD']);
L.dress(page); eq([...page.querySelectorAll('a')].map((x) => x.getAttribute('href').replace(HOME, '')), href, 'a second pass changes nothing');
// "Watch tab" under the entry on the days ahead opens the calendar; under any other entry the attention list.
const ahead = d.createElement('div'); d.body.append(ahead);
ahead.innerHTML = item('Days ahead: euro inflation and US payrolls.', 'USD/JPY waits.', a('tab=attention', 'Watch tab')) + item('3. Days ahead: euro inflation.', 'USD/JPY waits.', a('tab=attention', 'Watch tab')) + item('Euro slips.', 'Days ahead matter.', a('tab=attention', 'Watch tab'));
L.dress(ahead); eq([...ahead.querySelectorAll('a')].map((x) => x.getAttribute('href').replace(HOME, '')), ['tab=attention&at=UPCOMING', 'tab=attention&at=UPCOMING', 'tab=attention&at=EURUSD']);
// A ticker in an address is read as its market; the rows of Asia flows keep their names.
eq(T.parse('UST10Y'), ['US10Y']); eq(T.parse('XAUUSD.GOLD.EUR'), ['GOLD', 'EURUSD']); eq(T.parse('kr_foreign_kospi.UPCOMING'), ['kr_foreign_kospi', 'UPCOMING']);
// Sentences never travel in the address.
eq(T.parse('SILVER.GOLD.SILVER'), ['SILVER', 'GOLD']); eq(T.parse('<b>'), []); eq(T.parse('a b'), []);

// The row: a market alone before a pair that holds it, the first market before the second.
const body = d.querySelector('#scoresBody');
body.innerHTML = '<table><tbody><tr data-id="hybrid/GOLD__XAGUSD"></tr><tr class="att-say"><td>Say</td></tr><tr data-id="technicals/XAGUSD"></tr><tr data-id="cftc/EUR"></tr></tbody></table>';
assert.equal(T.match('attention', ['SILVER']).dataset.id, 'technicals/XAGUSD');
assert.equal(T.match('attention', ['GOLD', 'EURUSD']).dataset.id, 'hybrid/GOLD__XAGUSD');
assert.equal(T.match('attention', ['USDJPY']), null);

(async () => {
  let tab = 'attention'; const seen = [], stored = [];
  w.MacroDeskAttention = { reveal: (e) => seen.push(e), main() {} };
  L.start({ goTab: (t) => { tab = t; }, tab: () => tab, store: (...x) => stored.push(x), redraw() {} });
  await L.landOn('attention', ['SILVER']);
  assert.equal(seen[0].className, 'att-say dl-mark', 'he lands on the sentence above the row'); assert.equal(d.querySelector('.dl-note'), null);
  // Its market is gone: another one of the entry is marked, and the page says so.
  await L.landOn('attention', ['USDJPY', 'EURUSD']);
  assert.equal(seen.at(-1).dataset.id, 'cftc/EUR');
  assert.match(d.querySelector('.dl-note').textContent, /^USD\/JPY is not on the attention list right now.*EUR\/USD, from the same entry, is marked here/);
  // None is there: a note and no row.
  const n = seen.length; await L.landOn('attention', ['USDJPY']);
  assert.equal(seen.length, n); assert.equal(d.querySelector('.dl-note a').getAttribute('href'), '/?tab=technicals&at=USDJPY');
  // A filter he left on is opened once before the page gives up.
  tab = 'cftc'; body.innerHTML = '<table><tr class="click" data-id="EUR"></tr></table>'; await L.landOn('cftc', ['SILVER']);
  assert.deepEqual(stored, [['cftcAsset', 'All']]); assert.match(d.querySelector('.dl-note').textContent, /^Silver has no row/);
  console.log('ok'); process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
