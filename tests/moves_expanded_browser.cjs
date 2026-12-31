// Offline regression for the optional supplements and the separate four-hour branch.
// node tests/moves_expanded_browser.cjs
'use strict';
const assert = require('node:assert/strict');
const {gzipSync} = require('node:zlib');
const path = require('node:path');
const site = path.join(__dirname, '..', 'site');
const day = '2026-12-22';
const stamp = {version:1, asof:day, built_at:'2026-12-22T23:25:00Z'};
const repeat = (n, v) => Array(n).fill(v);
const pack = obj => gzipSync(JSON.stringify(obj)).toString('base64');
const vector = [1,2,5,10,20];

function fixture() {
  const rows = [['EURUSD','EUR/USD',1.56,1.7], ['USDJPY','USD/JPY',-.4,-3.6],
    ['GBPUSD','GBP/USD',.0001,.01], ['EURJPY','EUR/JPY',1,3]].map(([id,name,v,s]) => ({
    id, name, group:id === 'EURJPY' ? 'FX crosses' : 'FX', unit:'%', last:day, end:'2026-12-22T22:00:00Z',
    move:repeat(5,v), sigma:repeat(5,s), m34:[v,v], s34:[s,-s], avg:repeat(7,.58)
  }));
  const long = repeat(7, [.4,.5,.3,.2,.1,.6]);
  const extra = Object.fromEntries(rows.map(r => [r.id, {...r, first:'2010-01-01', long, p34:[repeat(6,98),repeat(6,97)]}]));
  const selected = { ...stamp, date:day, rows:rows.map(({id,move,sigma}) =>
    ({id,move,sigma,first:extra[id].first,p:repeat(5,repeat(6,91))})), extra:pack(extra)};
  const end = '2026-12-22T14:00:00Z';
  const h4 = {version:1,built_at:stamp.built_at, bar_end:end, dates:[day], horizons:[1,2,3,4,5,10],
    rows:rows.map(({id,name,group,unit,move},i) => ({id,name,group,unit,move:repeat(6,move[0]),
      sigma:repeat(6,5.8-i), end:i ? '2026-12-22T10:00:00Z' : end, first:'2024-12-01', behind:i ? 1 : 0,
      p:repeat(6,[88,89,99]),check:[!i], avg:repeat(6,.4),long:repeat(6,[.2,.3,.4])})),
    excluded:[{name:'<img src=x>', group:'Rates', why:'No hourly prints'}]};
  return {
    'moves.json':{...stamp,rows,horizons:vector},
    'moves_avg.json':{...stamp,rows:extra},
    'moves_dates.json':{...stamp,dates:[{date:day,count:rows.length}]},
    ['moves_dates/' + day + '.json']:selected,
    'moves_h4.json':h4, ['moves_h4_dates/' + day + '.json']:{...h4,date:day}
  };
}

async function check(browser, width) {
  const page = await browser.newPage({viewport:{width,height:900}});
  page.setDefaultTimeout(5000);
  const files = fixture(), errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/*', route => {
    const req = route.request(), url = new URL(req.url());
    if (url.origin === 'https://desk.invalid') {
      if (url.pathname === '/') return route.fulfill({contentType:'text/html',body:
        '<meta charset="utf-8"><meta name="viewport" content="width=device-width"><link rel="stylesheet" href="style.css">' +
        '<script src="moves.js"></script><main></main>'});
      if (['/moves.js','/style.css','/moves-history.js'].includes(url.pathname))
        return route.fulfill({path:path.join(site,url.pathname)});
      return route.abort();
    }
    assert.equal(url.origin, 'https://raw.githubusercontent.com');
    assert(!req.headers().authorization && !req.headers().referer);
    const [branch,name] = url.pathname.split('/').slice(3,5);
    assert.equal(branch, name.startsWith('moves_h4') ? 'technicals-h4-data' : 'seasonality-data');
    const data = files[url.pathname.split('/').slice(4).join('/')];
    return data ? route.fulfill({json:data}) : route.fulfill({status:404});
  });
  const visit = async () => {
    await page.goto('https://desk.invalid/');
    await page.evaluate(() => {
      Date.now = () => Date.parse('2026-12-23T02:00:00Z');
      return MacroDeskMoves.tab(document.querySelector('main'), {active:()=>true});
    });
  };
  const button = label => page.getByRole('button',{name:label,exact:true});
  const first = page.locator('.mv-table tbody tr').first(), rows = page.locator('.mv-table tbody tr');
  const cell = first.locator('.mv-cell').first();
  const labels = page.locator('.mv-table thead button');
  const counts = page.locator('[aria-label="Counts"] button');
  const values = async expected => {
    const names = await counts.allTextContents();
    assert.deepEqual(names.map(t => Number(t.split(' ').at(-1))), expected);
    for (let i = names.length - 1; i >= 0; i--) {
      await counts.nth(i).click();
      assert.equal(await rows.count(),expected[i],names[i]);
    }
  };
  const fits = () => page.evaluate(() => {
    if (document.documentElement.scrollWidth > innerWidth) throw Error('Page overflow');
    const wrap = document.querySelector('.mv-wrap');
    wrap.scrollLeft = wrap.scrollWidth;
    const box = document.querySelector('.mv-table tbody .mv-market').getBoundingClientRect();
    if (box.left < wrap.getBoundingClientRect().left || box.right > innerWidth) throw Error('Missing market');
    wrap.scrollLeft = 0;
  });
  await visit();
  assert.deepEqual(await labels.allTextContents(),['1d ↓','2d','3d','4d','5d','10d','20d']);
  assert.equal(await first.getAttribute('data-name'),'USD/JPY');
  assert.match(await first.innerText(),/23 Dec · 06:00 SGT/);
  assert.match(await cell.innerText(),/avg 0\.58%/);
  assert.equal(await first.locator('button.mv-cell').count(),5);
  assert.equal(await first.locator('.mv-rank').nth(2).textContent(),'98th');
  await values([3,1,1,1,1,1]);
  await button('x average').click();
  await values([3,1,1,1,2,1]);
  assert.equal(await first.getAttribute('data-name'),'EUR/USD');
  assert.match(await cell.innerText(),/\+7\.8x\s+\(\+1\.56%\)\s+avg 0\.20%/);
  await fits();
  const find = page.getByRole('searchbox',{name:'Find market'});
  await find.fill('eurjpy');
  assert.equal(await first.getAttribute('data-name'),'EUR/JPY');
  await find.press('Escape');
  assert.equal(await rows.count(),3);
  await button('Selected date').click();
  await labels.nth(2).waitFor();
  await first.locator('.mv-cell').nth(2).click();
  await page.locator('.mv-sheet .mv-summary').waitFor();
  assert.match(await page.locator('.mv-sheet').innerText(),/3-day moves.*98%/s);
  await page.keyboard.press('Escape');
  await button('5Y').click();
  await button('4-hour').click();
  await button('Max').waitFor();
  assert.deepEqual(await page.locator('.mv-filters .mv-look button').allTextContents(),['1Y','2Y','Max']);
  assert.deepEqual(await labels.allTextContents(),['1 bar ↓','2 bars','3 bars','4 bars','5 bars','10 bars']);
  assert.equal(await page.locator('button.mv-cell,.mv-scan').count(),0);
  assert.match(await page.locator('.mv-table').innerText(),/1 bar behind/);
  assert.match(await first.innerText(),/22 Dec · 22:00 SGT.*Since 1 Dec 2024.*99th.*Check print/s);
  await button('1Y').click();
  assert.match(await cell.innerText(),/7\.8x.*88th/s);
  await values([3,1,1,1,2,1]);
  await page.getByText('1 excluded').click();
  assert.match(await page.locator('.mv-excluded').innerText(),/No hourly prints.*<img src=x>/);
  assert.equal(await page.locator('img').count(),0);
  await fits();
  await button('Selected date').click();
  await page.getByText(/Last completed bar for each market/).waitFor();
  await labels.first().waitFor();
  files['moves_h4_dates/' + day + '.json'].built_at = '2026-12-22T22:59:00Z';
  await button('Last market update').click();
  await button('Selected date').click();
  await page.getByText(/Selected date is not available/).waitFor();
  await button('Daily').click();
  await page.locator('.mv-look button.active').waitFor();
  assert.equal(await page.locator('.mv-look button.active').innerText(),'5Y');
  files['moves_avg.json'].built_at = '2026-12-22T22:59:00Z';
  await visit();
  await button('x average').click();
  assert.equal(await cell.locator('strong').textContent(),'—');
  assert.equal(await first.locator('.mv-rank').nth(2).textContent(),'—');
  const selected = files['moves_dates/' + day + '.json'];
  selected.gzip = pack(selected.rows.map(r => {
    const {m34,s34,p34,long,avg,end} = files['moves_avg.json'].rows[r.id];
    return {...r,m34,s34,p34,long,avg,end};
  }));
  delete selected.rows;
  delete selected.extra;
  await button('Selected date').click();
  await labels.nth(2).waitFor();
  assert.match(await cell.innerText(),/5\.2x/);
  assert.deepEqual(errors,[]);
  await page.close();
}

(async () => {
  const browser = await require('playwright').chromium.launch();
  try { for (const width of [390,1400]) await check(browser,width); }
  finally { await browser.close(); }
  console.log('ok');
})().catch(e => { console.error(e); process.exit(1); });
