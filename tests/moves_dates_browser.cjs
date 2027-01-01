// Offline Selected date checks, also run by tests/moves_browser.cjs.
// node tests/moves_dates_browser.cjs [SCREENSHOT_DIR]
'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const {mkdirSync} = require('node:fs');
const site = path.join(__dirname, '..', 'site');
const thu = '2026-12-24', wed = '2026-12-23', tue = '2026-12-22';
const horizons = [1, 2, 5, 10, 20];
const file = day => 'moves_dates/' + day + '.json';

// All moves are synthetic. Include a holiday, a stale close, an FX cross, a missing
// sigma and enough markets to check the top-50 cutoff separately from coverage.
function fixture() {
  const stamp = {version:1, asof:thu, built_at:'2026-12-24T23:00:00Z'};
  const row = (id, name, group, sigma, last = thu) => ({
    id, name, group, last, unit:group === 'Bonds' ? 'bp' : '%', sigma,
    move:sigma.map((v,i) => +(v * [.5,.8,1,1.4,2.1][i] * (group === 'Bonds' ? 6 : 1)).toFixed(2))
  });
  const rows = [
    row('EURUSD','EUR/USD','FX',[-2.2,-1.8,-2.7,.2,1.4]),
    row('USDJPY','USD/JPY','FX',[3.2,1.1,-1.5,.3,2.3]),
    row('USDCNH','USD/CNH','FX',[-1.7,-.8,-.3,-.5,-1.1]),
    row('AUDUSD','AUD/USD','FX',[-3.4,.2,-1.5,-2.6,.4],wed),
    row('EURJPY','EUR/JPY','FX crosses',[4.9,2.7,1.6,.9,.3]),
    {...row('DE10','Germany 10Y','Bonds',[2.9,2.3,1.2,-.2,-.4],wed), behind:1},
    row('US10','US 10Y','Bonds',[2.1,.4,.1,-1.3,.2]),
    ...Array.from({length:50}, (_,i) => row('EQ' + i,'Index ' + i,'Equities',[.6,i % 3 - .7,.9-i/20,-1.3,.7]))
  ];
  rows.at(-1).sigma[0] = null;
  const current = ({id, move, sigma}) => ({id, move, sigma, first:'2001-01-03',
    p:sigma.map(z => {
      const n = Math.round(Math.min(98, 13 + Math.abs(z) * 25));
      return [n-3,n-2,n-1,n,n+1,n+2];
    })});
  const thursday = rows.filter(r => r.last === thu).map(current);
  thursday.find(r => r.id === 'USDCNH').from = tue;
  const wednesday = rows.filter(r => r.id !== 'USDCNH').map(r => {
    if (r.last === wed) return current(r);
    if (r.id === 'USDJPY') return {...current(r), move:[-1.81,-.97,1.03,-1.25,.63], sigma:[-3.9,-1.4,2.8,-2.6,1.3],
      p:horizons.map((_,i) => [57,67,77,87,92,96].map(x => x+i))};
    if (r.id === 'EURUSD') return {...current(r), move:[1.24,.84,-1.75,.41,1.32], sigma:[2.6,1.4,-3.1,.8,1.7]};
    if (r.id === 'US10') {
      const past = structuredClone(current(r));
      past.move[4] = past.sigma[4] = null;
      past.p[4].fill(null);
      return {...past,private:true,late:true};
    }
    return current(r);
  });
  const none = {n:0,hits:0,normal:null,weeks:0,since:null};
  const recent = {tradable2010:none,kinds:{}};
  return {
    'moves.json':{...stamp, horizons, count:rows.length, rows},
    'moves_rank.json':{version:1, rows:Object.fromEntries(rows.map(r => [r.id, {...current(r),last:r.last}]))},
    'moves_scan.json':{...stamp, checked:120, looks:240, chance:.4, main:[], thin:[],
      record:{main:none,thin:none,tradable2010:{main:none,thin:none},nextClose:{main:recent,thin:recent}}},
    'moves_dates.json':{...stamp, dates:[{date:thu,count:thursday.length},{date:wed,count:wednesday.length}]},
    [file(thu)]:{...stamp, date:thu, rows:thursday},
    [file(wed)]:{...stamp, date:wed, rows:wednesday}
  };
}

// Same prices and rankings in both passes. Only the optional timing fields differ.
function onshore(marked) {
  const files = fixture(), ranks = files['moves_rank.json'].rows;
  const latest = files['moves.json'], end = files[file(thu)], past = files[file(wed)];
  const find = (doc, id) => doc.rows.find(r => r.id === id);
  for (const [key,id] of [['EURUSD','USDCNY'],['USDJPY','USDINR'],['EURJPY','EURINR'],['AUDUSD','USDMYR']]) {
    ranks[id] = ranks[key];
    delete ranks[key];
    find(latest,key).name = id.slice(0,3) + '/' + id.slice(3);
    for (const doc of [latest,end,past]) {
      const r = find(doc,key);
      if (r) r.id = id;
    }
  }
  if (marked) {
    for (const doc of [latest,end]) {
      find(doc,'USDCNY').oldQuote = {USDCNY:'14:00'};
      for (const id of ['USDINR','EURINR']) find(doc,id).oldStart = {USDINR:'12:00'};
      // Corrupt and too-recent times must not create a label or lose a row.
      Object.assign(find(doc,'USDCNH'), {oldQuote:{USDCNH:'29:00'},oldStart:{USDCNH:'16:00'}});
    }
    for (const doc of [latest,past]) find(doc,'USDMYR').oldQuote = {USDMYR:'22:00'};
    for (const id of ['USDINR','EURINR']) find(past,id).oldQuote = {USDINR:'12:00'};
    // USD/CNY has no timing evidence on Wednesday.
  }
  return files;
}

async function check(browser, width, dark, out) {
  const page = await browser.newPage({viewport:{width,height:844}, colorScheme:dark ? 'dark' : 'light'});
  page.setDefaultTimeout(8000);
  const errors = [], requests = [];
  let files = fixture();
  page.on('pageerror', err => errors.push(err.message));
  await page.route('**/*', route => {
    const req = route.request(), url = new URL(req.url());
    if (url.origin === 'https://desk.invalid') {
      if (url.pathname === '/') return route.fulfill({contentType:'text/html', body:
        '<meta charset="utf-8"><meta name="viewport" content="width=device-width"><link rel="stylesheet" href="style.css">' +
        '<script src="moves.js"></script><main></main>'});
      if (['/style.css','/moves.js','/moves-scan.js','/moves-history.js'].includes(url.pathname))
        return route.fulfill({path:path.join(site,url.pathname)});
    }
    assert.equal(url.origin,'https://raw.githubusercontent.com');
    assert(!req.headers().authorization && !req.headers().referer);
    const name = url.pathname.split('/seasonality-data/')[1];
    requests.push(name);
    return files[name] ? route.fulfill({json:files[name]}) : route.fulfill({status:404});
  });
  const visit = async () => {
    await page.goto('https://desk.invalid/');
    await page.evaluate(() => {
      window.clock = Date.parse('2026-12-25T02:00:00Z');
      Date.now = () => window.clock;
      return MacroDeskMoves.tab(document.querySelector('main'), {active:() => true});
    });
    await page.locator('.mv-scan-empty').waitFor();
  };
  const wake = () => page.evaluate(() => {
    window.clock += 301000;
    document.dispatchEvent(new Event('visibilitychange'));
  });
  const photo = async name => {
    if (!out || width !== 390) return;
    mkdirSync(out, {recursive:true});
    await page.evaluate(() => scrollTo(0,0));
    await page.screenshot({path:path.join(out, 'mv_' + name + '_390' + (dark ? '_dark' : '') + '.png')});
  };
  const fits = async () => {
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    const clipped = await page.$$eval('.mv-date *, .mv-coverage, .mv-coverage *, .mv-table td, .mv-table th, .mv-quote, .mv-cell, .mv-sheet', els => els
      .filter(e => e.clientWidth && e.scrollWidth > e.clientWidth + 1).map(e => e.textContent.slice(0,40)));
    assert.deepEqual(clipped, [], 'clipped at ' + width);
    assert(await page.locator('.mv-date button, .mv-date select, .mv-coverage summary').evaluateAll(nodes =>
      nodes.every(el => !el.offsetHeight || el.offsetHeight >= 44)), 'thumb-sized date controls');
  };
  const latest = page.getByRole('button',{name:'Last market update',exact:true});
  const selected = page.getByRole('button',{name:'Selected date',exact:true});
  const dates = page.getByRole('combobox',{name:'Market date'});
  const heading = page.locator('.toolbar'), coverage = page.locator('.mv-coverage');
  const table = page.locator('.mv-table'), sheet = page.locator('.mv-sheet');
  const row = name => table.locator('tr[data-name="' + name + '"]');
  const yen = row('USD/JPY');
  const names = () => table.locator('tbody tr').evaluateAll(nodes => nodes.map(r => r.dataset.name));
  const groups = () => page.locator('.mv-filters [aria-label="Asset class"] button').allTextContents();
  const filter = name => page.locator(name.startsWith('All ') ? '[aria-label="Asset class"]' : '.mv-filters').getByRole('button',{name,exact:true}).click();
  const moved = async text => assert((await page.locator('.mv-count').textContent()).startsWith(text));
  const choose = async (day, total) => {
    await dates.selectOption(day);
    await coverage.getByText(new RegExp(total + ' of 57 markets')).waitFor();
    assert.equal(await dates.inputValue(),day);
  };

  // A newer holiday with one close stays in the list, but the picker opens on the full day.
  const fri = '2026-12-25', eur = files['moves.json'].rows[0];
  files = fixture();
  files['moves.json'].rows.find(r => r.id === 'EURUSD').last = fri;
  files['moves_dates.json'].dates.unshift({date:fri,count:1});
  files[file(fri)] = {...files[file(thu)], date:fri, rows:[{id:eur.id,move:eur.move,sigma:eur.sigma,first:'2001-01-03',p:horizons.map(() => Array(6).fill(50))}]};
  await visit();
  await selected.click();
  await coverage.getByText(/55 of 57 markets/).waitFor();
  assert.equal(await dates.inputValue(),thu);
  await choose(fri,1);
  files = fixture();
  requests.length = 0;

  await visit();
  assert.equal(await latest.getAttribute('aria-pressed'),'true');
  assert(!await dates.isVisible());
  assert(!requests.some(r => r.startsWith('moves_dates')), 'no date downloads on entry');
  assert.match(await row('AUD/USD').innerText(), /market closed since/);
  assert.match(await row('Germany 10Y').innerText(), /stale by 1 session/);
  const today = await yen.innerText();
  assert.match(today, /\+3\.2σ\s+\(\+1\.60%\)\s+avg —\s+93rd/);
  await fits();
  await photo('latest');
  await selected.click();
  await coverage.waitFor();
  assert.equal(await dates.inputValue(),thu);
  assert.deepEqual(await dates.locator('option').allTextContents(),['Thu 24 Dec, 55 markets','Wed 23 Dec, 56 markets']);
  assert.deepEqual(requests.filter(r => r.startsWith('moves_dates')),['moves_dates.json',file(thu)]);
  assert.equal(await page.locator('.mv-scan,.mv-scan-empty').count(),0);
  assert.match(await heading.innerText(), /Thu 24 Dec/);
  // A holiday can change the row number without changing any readings.
  assert.equal((await yen.innerText()).replace(/^\d+\t/, ''), today.replace(/^\d+\t/, ''));
  assert.match(await row('USD/CNH').innerText(), /from Tue 22 Dec/);
  assert.doesNotMatch(await table.innerText(), /stale|market closed since/);
  assert.deepEqual(await groups(),['All 54','FX 3','FX crosses 1','Bonds 1','Equities 50']);
  await moved('3 of 53 moved 2σ or more over 1 day');
  assert.match(await coverage.innerText(),/55 of 57 markets have a close for Thu 24 Dec\.\s*2 left out/);
  assert.equal(await coverage.getAttribute('open'),null);
  await fits();
  await photo('selected');
  await coverage.locator('summary').click();
  assert.match(await coverage.innerText(), /FX.*AUD\/USD.*Bonds.*Germany 10Y/s);
  await fits();
  await coverage.locator('summary').click();
  assert.equal((await names()).length,50);
  await page.getByRole('button',{name:/Show all 54/}).click();
  const expected = files['moves.json'].rows.filter(r => r.last === thu && r.group !== 'FX crosses');
  assert.deepEqual((await names()).sort(), expected.map(r => r.name).sort());
  await filter('FX crosses 1');
  assert.deepEqual(await names(),['EUR/JPY']);
  await filter('All 54');
  await choose(wed,56);
  assert.match(await heading.innerText(),/Wed 23 Dec/);
  assert.doesNotMatch(await table.innerText(), /stale|market closed since/);
  assert.deepEqual(await groups(),['All 55','FX 3','FX crosses 1','Bonds 2','Equities 50']);
  await moved('5 of 54 moved 2σ or more over 1 day');
  await coverage.locator('summary').click();
  assert.match(await coverage.innerText(), /1 left out.*FX.*USD\/CNH/s);
  assert.equal(await row('USD/CNH').count(),0);
  assert.match(await row('US 10Y').innerText(),/Before late settlement.*Some moves withheld/s);
  assert.equal(await row('US 10Y').locator('.mv-rank').last().textContent(),'—');
  assert.deepEqual(await yen.locator('.mv-cell strong').allTextContents(),['-3.9σ','-1.4σ','+2.8σ','-2.6σ','+1.3σ']);
  assert.deepEqual(await yen.locator('.mv-cell small:first-of-type').allTextContents(),['(-1.81%)','(-0.97%)','(+1.03%)','(-1.25%)','(+0.63%)']);
  for (const [i, label] of ['1Y','2Y','5Y','10Y','20Y','Max'].entries()) {
    await filter(label);
    const ranks = (await yen.locator('.mv-rank').allTextContents()).map(s => parseInt(s,10));
    assert.deepEqual(ranks,horizons.map((_,k) => [57,67,77,87,92,96][i]+k));
  }
  await filter('5Y');
  await yen.locator('.mv-cell').first().click();
  await sheet.locator('.mv-summary').waitFor();
  assert.match(await sheet.innerText(),/23 Dec 2026/);
  assert.match(await sheet.innerText(),/-1\.81%.*-3\.9σ.*77(%|th)/s);
  assert.match(await sheet.innerText(),/chart/i);
  assert.doesNotMatch(await sheet.innerText(),/Today|\+3\.2σ|\+1\.60%/);
  assert.equal(await sheet.locator('.mv-current,.mv-bands,.mv-today').count(),0);
  await sheet.getByRole('button',{name:'2d',exact:true}).click();
  assert.match(await sheet.innerText(),/-0\.97%.*-1\.4σ.*78(%|th)/s);
  assert(!requests.some(r => r.startsWith('moves_history/')));
  await fits();
  await page.goBack();
  await sheet.waitFor({state:'detached'});
  assert(await yen.locator('.mv-cell').first().evaluate(el => document.activeElement === el));
  const search = await page.evaluate(() => MacroDeskMoves.list());
  assert.equal(search.length,57);
  assert.match(search.find(r => r.name === 'USD/JPY').text, /1d \+1\.60% \(\+3\.2σ\)/);

  await filter('FX 3');
  await table.getByRole('button',{name:'5d',exact:true}).click();
  assert.deepEqual(await names(),['EUR/USD','USD/JPY','AUD/USD']);
  await filter('Up 1');
  assert.deepEqual(await names(),['USD/JPY']);
  await moved('1 of 1 moved 2σ or more over 5 days');
  await filter('Down 2');
  assert.deepEqual(await names(),['EUR/USD','AUD/USD']);
  await moved('1 of 2 moved 2σ or more over 5 days');
  // A new build of the same edition must replace the selected data, preserving every choice.
  for (const doc of Object.values(files)) if (doc.built_at) doc.built_at = '2026-12-25T01:00:00Z';
  files[file(wed)].rows.find(r => r.id === 'EURUSD').move[2] = -2.43;
  await wake();
  await row('EUR/USD').getByText('(-2.43%)').waitFor();
  assert.equal(await selected.getAttribute('aria-pressed'),'true');
  assert.equal(await dates.inputValue(),wed);
  assert.deepEqual(await page.locator('.mv-filters [aria-pressed=true]').allTextContents(),['5Y','sigma','FX 3','Down 2']);
  assert.match(await table.locator('[aria-sort]').innerText(),/5d/);
  assert.deepEqual(await names(),['EUR/USD','AUD/USD']);
  await choose(thu,55);
  assert.deepEqual((await names()).sort(),['EUR/USD','USD/CNH','USD/JPY']);
  await choose(wed,56);
  files['moves_dates.json'].dates.pop();
  for (const doc of Object.values(files)) if (doc.built_at) doc.built_at = '2026-12-25T01:15:00Z';
  await wake();
  await page.getByText(/Wed 23 Dec is no longer available/).waitFor();
  assert.equal(await dates.inputValue(),thu);
  assert.match(await heading.innerText(),/Thu 24 Dec/);
  await page.evaluate(() => { window.clock = Date.parse('2026-12-29T02:00:00Z'); });
  await wake();
  await heading.getByText(/STALE by 4d/).waitFor();
  assert.match(await heading.innerText(),/Thu 24 Dec/);
  await latest.click();
  assert(!await dates.isVisible());
  await page.locator('[aria-label="Counts"] button').first().click();
  assert.match(await row('AUD/USD').innerText(), /market closed since/);

  // An older response must not repaint a screen after the user went back to latest.
  files = fixture();
  await visit();
  await selected.click();
  await coverage.waitFor();
  const pending = new Promise(resolve => page.route('**/' + file(wed) + '*', resolve, {times:1}));
  await dates.selectOption(wed);
  const onWire = await pending;
  await latest.click();
  await page.locator('.mv-scan-empty').waitFor();
  await onWire.fulfill({json:files[file(wed)]});
  await (await onWire.request().response()).finished();
  await page.evaluate(() => new Promise(requestAnimationFrame));
  assert(!await dates.isVisible());
  assert.equal(await coverage.count(),0);
  assert.match(await yen.innerText(), /\+1\.60%/);
  await selected.click();
  await coverage.waitFor();
  // A new visit resets the date even after leaving the previous screen on Selected.
  for (const damage of [
    f => delete f['moves_dates.json'],
    f => { f['moves_dates.json'].built_at = '2026-12-24T21:00:00Z'; },
    f => delete f[file(thu)],
    f => { f[file(thu)].date = wed; },
    f => { f[file(thu)].rows[0].move = [7,7,7,7,7]; },
    f => { f[file(thu)].rows.pop(); },
    f => { f[file(thu)].rows[0].p[0][1] = 101; },
    f => { f[file(thu)].rows[1] = f[file(thu)].rows[0]; }
  ]) {
    files = fixture();
    damage(files);
    await visit();
    assert.equal(await latest.getAttribute('aria-pressed'),'true');
    await selected.click();
    await page.getByText(/Selected date is not available in this edition/).waitFor();
    await latest.click();
    await table.waitFor();
    assert.match(await yen.innerText(), /\+1\.60%/);
  }
  // Compare every visible reading, in sort order, and every count with the old format.
  const readings = () => page.evaluate(() => ({
    counts: [...document.querySelectorAll('.mv-count,.mv-filters button,.mv-coverage summary')].map(el => el.textContent),
    rows: [...document.querySelectorAll('.mv-table tbody tr')].map(tr =>
      [tr.dataset.name, ...[...tr.querySelectorAll('.mv-cell')].map(b => b.innerText)])
  }));
  const labels = name => row(name).locator('.mv-quote').allTextContents();
  const baseline = [];
  for (const marked of [false,true]) {
    files = onshore(marked);
    await visit();
    const snapshots = [await page.evaluate(async () => (await MacroDeskMoves.list()).map(r => [r.name,r.words,r.d]))];
    for (const day of [null,thu,wed]) {
      if (day === thu) { await selected.click(); await coverage.waitFor(); }
      if (day === wed) await choose(wed,56);
      snapshots.push(await readings());
      if (marked) {
        assert.deepEqual(await labels('USD/CNY'),day === wed ? [] : ['price from 14:00 New York']);
        assert.deepEqual(await labels('USD/INR'),[day === wed ? 'price from 12:00 New York' : '1d starts from a 12:00 price']);
        if (day !== thu) assert.deepEqual(await labels('USD/MYR'),['price from 22:00 New York the night before']);
        if (day !== wed) assert.deepEqual(await labels('USD/CNH'),[]);
        assert.doesNotMatch(await table.innerText(),/last trade/i);
        assert.match(await page.locator('.mv-notes').textContent(),/at least two hours before the 17:00 New York cut/);
        assert.match(await page.locator('.mv-notes').textContent(),/older dates without hourly data are not checked/i);
        await fits();
        if (day !== wed) await photo(day ? 'quote_selected' : 'quote_latest');
      } else assert.equal(await table.locator('.mv-quote').count(),0);
      await filter('FX crosses 1');
      snapshots.push(await readings());
      assert.deepEqual(await labels('EUR/INR'),marked ?
        [day === wed ? 'USD/INR price from 12:00 New York' : 'USD/INR 1d starts from a 12:00 price'] : []);
      await fits();
      await filter(day === wed ? 'All 55' : day === thu ? 'All 54' : 'All 56');
    }
    if (!marked) baseline.push(...snapshots);
    else assert.deepEqual(snapshots,baseline);
  }
  assert.deepEqual(errors,[]);
  await page.close();
}

async function datesCheck(browser, out) {
  for (const width of [390,1280]) for (const dark of [false,true]) await check(browser,width,dark,out);
}
module.exports = datesCheck;
if (require.main === module) (async () => {
  const browser = await require('playwright').chromium.launch();
  try { await datesCheck(browser,process.argv[2]); } finally { await browser.close(); }
  console.log('ok');
})().catch(e => { console.error(e); process.exit(1); });
