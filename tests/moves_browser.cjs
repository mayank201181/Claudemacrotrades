// Offline Playwright check of Movers. node tests/moves_browser.cjs [moves.json|-] [SCREENSHOT_DIR]
'use strict';
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {readFileSync, mkdirSync} = require('node:fs');
const path = require('node:path');
const site = path.join(__dirname, '..', 'site');
const {gzipSync} = require('node:zlib');
const out = process.argv[3];
const cn = {id:'USDCNH', name:'USD/CNH', group:'FX', last:'2026-12-21', unit:'%',
  move:[.31,.614,-1.22,2.21,3.14], sigma:[2.1,2.3,-3.3,1.7,3]};
const sample = {version:1, asof:cn.last, built_at:'2026-12-21T23:25:00+00:00', horizons:[1,2,5,10,20],
  rows:[cn, ...Array.from({length:34}, (_,k) => ({
    id:'DEMO' + k, name:'Market ' + k, last:k === 1 ? '2026-12-18' : cn.last, behind:k === 1 ? 1 : 0,
    ...(k % 2 ? {group:'Commodities',unit:'%',contract:'CLZ27'} : {group:'Bonds',unit:'bp'}),
    move:[-1.5,3.2,8.1,-25.31,-113.5],sigma:[-.1 * (34 - k),k*.12,-1.9,k*.3,-.01*k]}))]};
const doc = process.argv[2] && process.argv[2] !== '-' ? JSON.parse(readFileSync(process.argv[2])) : sample;

async function run(browser, width, dark) {
  const page = await browser.newPage({viewport: {width, height: 900}, colorScheme: dark ? 'dark' : 'light', deviceScaleFactor: 2});
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/*', r => r.request().url() === 'https://desk.invalid/' ? r.fulfill({contentType: 'text/html',
    body: '<meta name="viewport" content="width=device-width"><main></main>'}) : r.abort());
  const start = async (data, clock) => {
    await page.goto('https://desk.invalid/');
    await page.addStyleTag({path: path.join(site, 'style.css')});
    await page.addScriptTag({path: path.join(site, 'moves.js')});
    await page.evaluate(([d, now]) => {
      window.clock = now;
      Date.now = () => window.clock;
      window.fetch = async () => ({ok: true, json: async () => d});
      MacroDeskMoves.tab(document.querySelector('main'), {active: () => true});
    }, [data, Date.parse(clock)]);
  };
  await start({...doc, built_at: '2026-12-21T23:25:00+00:00'}, '2026-12-22T01:00:00Z');
  await page.waitForSelector('.mv-table tbody tr');
  const shown = i => page.$$eval('.mv-table tbody tr', (rows, i) => rows.map(r => Math.abs(parseFloat(r.cells[i + 1].querySelector('strong').textContent) || 0)), i);
  for (let i = 0; i < 5; i++) {
    await page.click(`.mv-table thead th:nth-child(${i + 2}) button`);
    const v = await shown(i);
    assert.equal(v.length, 30);
    assert.deepEqual(v, [...v].sort((a, b) => b - a), `sorted by column ${i}`);
  }
  await page.click('.mv-table thead th:nth-child(2) button');
  assert(!(await page.textContent('.att-tab .small')).includes('undefined'));
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, 'no sideways scroll at ' + width);
  const clipped = await page.$$eval('.mv-table td, .mv-table th', c => c.filter(x => x.scrollWidth > x.clientWidth + 1).map(x => x.textContent));
  assert.deepEqual(clipped, [], 'clipped at ' + width);
  assert(!(await page.textContent('.toolbar')).includes('STALE'));
  if (out) { mkdirSync(out, {recursive: true}); await page.screenshot({path: path.join(out, `moves_${width}.png`)}); }
  await page.click('.mv-filters button:text-matches("^Commodities")');
  assert.match(await page.textContent('.mv-table'), /[A-Z]{2,4}[FGHJKMNQUVXZ]\d\d/, 'a future names its contract');
  await page.click('.mv-filters button:text-is("Down")');
  assert((await page.$$eval('.mv-table td.mv-on strong', c => c.map(x => x.textContent))).every(t => t.startsWith('-') || parseFloat(t) === 0));
  // Two days later the same file must call itself stale.
  await start({...doc, built_at: '2026-12-21T23:25:00+00:00'}, '2026-12-24T01:05:00Z');
  await page.waitForSelector('.mv-table tbody tr');
  assert((await page.textContent('.toolbar')).includes('STALE by 2d'));
  // Left open past the next edition's deadline: stale even when the reload fails, then the new edition replaces it.
  await start({...doc, built_at: '2026-12-21T23:25:00+00:00'}, '2026-12-22T01:00:00Z');
  await page.waitForSelector('.mv-table tbody tr');
  const wake = (clock, data) => page.evaluate(([now, d]) => {
    window.clock = now;
    window.fetch = async () => { if (!d) throw new Error('offline'); return {ok: true, json: async () => d}; };
    document.dispatchEvent(new Event('visibilitychange'));
  }, [Date.parse(clock), data]);
  await wake('2026-12-23T01:05:00Z', null);
  await page.waitForFunction(() => document.querySelector('.toolbar').textContent.includes('STALE by 1d'));
  assert.equal((await shown(0)).length, 30, 'table kept when a reload fails');
  await wake('2026-12-23T01:10:00Z', {...doc, asof: '2026-12-22', built_at: '2026-12-22T23:25:00+00:00'});
  await page.waitForFunction(() => document.querySelector('.toolbar').textContent.includes('Tue 22 Dec'));
  assert(!(await page.textContent('.toolbar')).includes('STALE'));
  assert.deepEqual(errors, []);
  await page.close();
}

// Generated distribution and private bars. The real chart, login reader, lazy
// module, public loaders and browser history all run offline.
function fixture() {
  const days = Array.from({length:3650}, (_,i) => new Date(Date.UTC(2017,0,3+i)))
    .filter(d => d.getUTCDay() % 6).map(d => d.toISOString().slice(0,10)).filter(d => d <= cn.last);
  const id = cn.id, first = days[0], end = '2026-03-24', old = '2024-08-05', held = '2026-02-23';
  const meta = {id, name:cn.name, asset_class:'FX', unit:'price', first, last:cn.last, rows:days.length,
    sha256:'a'.repeat(64), quarantine:[{action:'quarantine',date:held}]};
  const c = days.map((_,i) => 50 + 2*Math.sin(i/20) + .2*Math.sin(i/3));
  const field = x => days.map((d,i) => d < '2025' ? null : c[i] + x);
  const data = {id,d:days,c,o:field(-.01),h:field(.04),l:field(-.04),rolls:[]};
  const available = days.filter(d => d !== held);
  const event = (d,h,flag) => [d,available[available.indexOf(d)-h],9,1.26,3.28,.1,-.61,1.23,flag];
  const line = n => n ? [n,n > 1 ? n-1 : n,.031,n,1,-.221,n,1,n > 1 ? .051 : null,n-1,0] : [];
  const years = [1,2,5,10,20,0];
  const h = sample.horizons.map(horizon => ({
    tables:years.map(y => {
      const counts = [0,0,0,21,46,58,53,32,21,y === 1 ? 1 : 2,0,0];
      return {b:counts.map(line),a:line(counts.reduce((a,b) => a+b) + 7),q:[]};
    }),
    events:[event(old,horizon,1),event(end,horizon,0)]
  }));
  const detail = {version:1, ...cn, asof:cn.last, first, source:['Earlier source through 2020-01-31.'],
    left:{doubt:1,quarantine:1,roll:0,price:0}, chart:id, band:[8,8,2,7,8],h};
  const rank = {first, last:cn.last, move:cn.move, slug:'usdcnh',
    p:[90,97,99,89,100].map(n => [22,34,41,n,n,n])};
  const ranks = {version:1,rows:{USDCNH:rank,
    DEMO0:{...rank, move:sample.rows[1].move, last:'2026-12-18'},
    DEMO1:{...rank, last:'2026-12-18',move:[1.5,3.2,8.1,-25.31,-113.5],slug:'demo1'}}};
  return {meta, data, available, old, end, detail, ranks};
}

function twoTables(packed) {
  const f = fixture();
  const dates = f.available.filter(d => d <= f.end).slice(-125);
  const line = n => !n ? [] : [n,n,.1,n,n,.345,n,-.61,n,0,-.423,n,1.23,n,n,.786,n];
  const group = counts => Array.from({length:12}, (_,k) => line(counts[k]));
  f.detail.version = 2;
  f.detail.h = sample.horizons.map((h, k) => ({
    step:.2, sizeBand:[7,9,0,11,11][k], usual:.081,
    tables:[1,2,5,10,20,0].map(y => {
      const n = dates.filter(d => !y || d >= (2026-y) + '-12-21').length;
      return {b:group({7:n-1,9:1}), s:group({9:n}), u:0, a:line(n), q:[], span:[.05,.31,'2019-09']};
    }),
    // The most recent date is only in the size tail.
    events:dates.map(d => {
      const big = d === '2026-03-23';
      return [d,f.available[f.available.indexOf(d)-h],big ? 9 : 7,.67,big ? 3.28 : 1.56,.1,-.61,1.23,0,9];
    })
  }));
  if (packed) {
    // Exercise the real cross-language wire format, including negative values and date deltas.
    f.detail = JSON.parse(execFileSync(process.env.PYTHON || 'python3', ['-B','-c',
      'import json,sys; from seasonality.moves_history import encode; sys.stdout.buffer.write(encode(json.load(sys.stdin)))'],
    {input:JSON.stringify(f.detail),cwd:path.join(site,'..')}));
    assert(f.detail.gzip);
  }
  return f;
}

async function historyCheck(browser, width, dark) {
  const page = await browser.newPage({viewport:{width,height:844},colorScheme:dark ? 'dark' : 'light'});
  page.setDefaultTimeout(15000);
  const f = fixture(), errors = [], calls = [], privateReads = [];
  let edition = sample;
  // Exercise both event encodings, plain and gzipped.
  if (width === 1280) {
    f.detail.scale = 1000;
    f.detail.packed = [f.old, f.end].map((end, j) => [
      (Date.parse(end) - (j ? Date.parse(f.old) : 0)) / 86400e3, 100, -610, j ? null : 1230, 1 - j,
      ...f.detail.h.flatMap((h, i) => [12*i + 9, (Date.parse(end)-Date.parse(h.events[j][1])) / 86400e3,
        j ? 1260 : null, j ? 328 : null])
    ]);
    for (const h of f.detail.h) delete h.events;
  }
  const photo = name => out && page.screenshot({path:path.join(out, 'mv_' + name + '_' + width + (dark ? '_dark' : '') + '.png')});
  const fits = async selector => {
    const clipped = await page.$$eval(selector, nodes => nodes
      .filter(el => el.scrollWidth > el.clientWidth + 1)
      .map(el => [el.className,el.textContent.slice(0,40)]));
    assert.deepEqual(clipped, [], 'clipped at ' + width);
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'sideways scroll at ' + width);
  };
  // Exercise app.js itself in both desk and approved share mode. The only server is the local fixture.
  const html = readFileSync(path.join(site,'index.html'),'utf8').replace(/<script[^>]*><\/script>/g,'').replace(/<link[^>]*>/g,'')
    .replace('</head>','<link rel="stylesheet" href="style.css"><script src="moves.js"></script><script src="chart-data.js"></script>'+
      '<script>const invoke = MacroDeskMoves.tab; MacroDeskMoves.tab = (...args) => (window.tabReady = invoke(...args));</script>'+
      '<script src="app.js"></script></head>');
  await page.addInitScript(dark => {
    Date.now = () => Date.parse('2026-12-22T01:00:00Z');
    localStorage.setItem('tab','movers');
    localStorage.setItem('theme2',dark ? 'dark' : 'light');
    window.DASH_CONFIG = {};
    const session = {user:{id:'test'},access_token:'fixture'};
    window.supabase={createClient: () => ({
      auth:{getSession:async () => ({data:{session}}),onAuthStateChange() {}},
      rpc:async name => ({data:name === 'dash_all_access' ? 'approved' : ['dash_index','dash_share_all'].includes(name) ? {digests:[],book:{}} : []})
    })};
  }, dark);
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/*', r => {
    const req = r.request(), url = new URL(req.url()), file = url.pathname;
    calls.push(file);
    if (url.origin === 'https://desk.invalid') {
      if (file === '/') return r.fulfill({contentType:'text/html', body:html});
      if (file === '/api/history/read') {
        privateReads.push([url.search, req.headers().authorization]);
        return r.fulfill({json:url.search ? f.data : {version:1, series:[f.meta]}});
      }
      if (['/app.js','/style.css','/moves.js','/moves-history.js','/chart-data.js','/history-chart.js'].includes(file))
        return r.fulfill({path:path.join(site,file)});
      if (file.endsWith('/lightweight-charts.standalone.production.js')) {
        // Observe exactly which bars get arrows, still drawing with the bundled vendor code.
        const source = readFileSync(path.join(site,file),'utf8');
        return r.fulfill({contentType:'application/javascript', body:source + '\n;((api) => {' +
          'window.LightweightCharts={...api, createSeriesMarkers(series,marks){' +
          'window.marks=marks; return api.createSeriesMarkers(series,marks);}};})(window.LightweightCharts);'});
      }
    }
    if (url.origin === 'https://raw.githubusercontent.com') {
      assert(!req.headers().authorization && !req.headers().referer);
      const json = file.endsWith('/moves.json') ? edition : file.endsWith('/moves_rank.json') ? f.ranks :
        file.endsWith('/moves_history/usdcnh.json') ? f.detail : null;
      if (json) return r.fulfill({json:dark && json === f.detail && json.version === 1 ?
        {version:1, gzip:gzipSync(JSON.stringify(json)).toString('base64')} : json});
    }
    return r.fulfill({status:404});
  });
  const visit = async shared => {
    await page.goto('https://desk.invalid/' + (shared ? '?view=all&k=fixture' : ''));
    await page.waitForFunction(() => !!window.tabReady);
    await page.evaluate(() => window.tabReady);
    assert.equal(await page.evaluate(() => MacroDeskChartData.shared()),shared);
  };
  await visit(false);
  assert(!calls.some(f => /history/.test(f)), 'no detail load before selecting a move');
  const row = page.locator('tr[data-name="USD/CNH"]'), cell = row.locator('.mv-cell').nth(1);
  const sheet = page.locator('.mv-sheet'), chart = page.locator('.history-chart');
  const buttons = sheet.locator('button');
  const band = sheet.locator('[data-band="9"] button');
  const dates = sheet.locator('.mv-dates button');
  const choose = (group, label) => sheet.getByRole('group',{name:group}).getByRole('button',{name:label,exact:true}).click();
  const view = async () => {
    await cell.press('Enter');
    await band.waitFor();
  };
  assert.equal(await page.textContent('.mv-filters [aria-label="Lookback"] .active'),'10Y');
  assert.deepEqual(await row.locator('.mv-rank').allTextContents(),['90th','97th','99th','89th','100th']);
  assert.match(await row.innerText(), /\* Since 3 Jan 2017/);
  assert.match(await cell.getAttribute('aria-label'), /USD\/CNH.*2-day.*2\.3σ.*97th percentile/);
  assert.equal(await row.locator('.mv-rare').count(),4);
  assert.equal(await row.locator('.mv-rarest').count(),2);
  assert(await page.evaluate(() => {
    const warning = document.createElement('i');
    warning.className = 'warn';
    document.body.append(warning);
    const color = getComputedStyle(warning).color;
    const badge = getComputedStyle(document.querySelector('tr[data-name="USD/CNH"] .mv-rare'));
    const top = getComputedStyle(document.querySelector('tr[data-name="USD/CNH"] .mv-rarest'));
    return badge.borderColor === color && badge.borderStyle === 'solid' && top.backgroundColor === color &&
      top.backgroundColor !== badge.backgroundColor && top.color !== color;
  }), '90th outline and 99th fill both use the warning colour');
  for (const name of ['Market 0','Market 1']) {
    assert.equal(await page.locator('tr[data-name="' + name + '"] .mv-rank').first().textContent(),'—','wrong last or move');
  }
  await fits('.mv-table th,.mv-table td,.mv-cell,.mv-cell small');
  await photo('table');
  await view();
  assert.equal(await sheet.locator('h2').textContent(),'USD/CNH, 2-day moves');
  assert.match(await sheet.textContent(), /bigger than 97%.*3 Jan 2017.*Close 21 Dec 2026/);
  assert.match(await sheet.textContent(), /No usual day7.*All days.*1 disputed.*1 withheld/);
  assert.equal(await sheet.locator('.mv-current').getAttribute('data-band'),'8');
  assert.equal(await sheet.locator('.mv-bands [data-band]').count(),12);
  assert.equal(await sheet.locator('.mv-size').count(),0);
  assert.equal(await sheet.getByText('Median (σ)').count(),0);
  assert.equal(await sheet.locator('.mv-bands [data-band]').first().getAttribute('data-band'),'11');
  assert.equal(await sheet.locator('.mv-bands [data-band="8"] button').count(),0);
  if (width === 390) assert.equal((await sheet.boundingBox()).height,844);
  else assert((await sheet.boundingBox()).width < width);
  await fits('.mv-sheet,.mv-sheet td,.mv-sheet th,.mv-sheet button');
  await photo('sheet');
  await choose('Horizon','20d');
  assert.equal(await sheet.locator('.mv-current').getAttribute('data-band'),'8','use unrounded band even for printed 3.0');
  await choose('Horizon','2d');
  const one = sheet.locator('[data-band="9"] td').nth(3);
  assert.equal(await one.textContent(),'+0.03');
  await choose('Next move','Same way');
  assert.equal(await one.textContent(),'50.0%');
  await choose('Next move','Cases');
  assert.equal(await one.textContent(),'2');
  await choose('Next move','Median (%)');
  await choose('Lookback','1Y');
  await band.click();
  assert.equal(await dates.count(),1);
  assert.match(await sheet.textContent(), /bigger than 22%/);
  await choose('Lookback','10Y');
  await band.click();
  assert.deepEqual(await dates.allTextContents(),['24 Mar 2026','5 Aug 2024']);
  if (width === 1280) assert.deepEqual(await sheet.locator('.mv-dates tbody tr').first().locator('td').allTextContents(),
    ['+1.26','+3.3','+0.10','-0.61','—']);
  if (width === 1280) assert.deepEqual(await sheet.locator('.mv-dates tbody tr').last().locator('td').allTextContents(),
    ['—','—','+0.10','-0.61','+1.23'], 'withheld moves and sigma must never display as zero');
  assert.match(await sheet.locator('.mv-dates').innerText(),/Check print/);
  assert.deepEqual(privateReads,[]);
  await fits('.mv-sheet,.mv-sheet td,.mv-sheet th,.mv-sheet button');
  await photo('dates');
  const openChart = async (which, end, shape) => {
    await dates.nth(which).click();
    await chart.locator('[data-state=ready]').waitFor();
    assert.equal(await chart.locator('[data-frame]').textContent(),'Daily · price');
    assert.equal(await chart.locator('[data-shape]').textContent(),shape);
    const j = f.available.indexOf(end);
    const day = d => new Date(d).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
    assert.equal(await chart.locator('.tc-window').textContent(),day(f.available[j-60]) + ' – ' + day(f.available[j+60]));
    assert.equal(await chart.locator('.tc-quote time').getAttribute('datetime'), end, 'selected day in quote until a chart gesture');
    assert.deepEqual(await page.evaluate(() => window.marks.map(m => [m.time,m.text])),[[f.available[j-2],'Start'],[end,'End']]);
    await fits('.history-chart,.history-chart .tc-horizons');
  };
  await openChart(0,f.end,'OHLC');
  assert.deepEqual(privateReads,[['','Bearer fixture'],['?id=USDCNH&sha=' + f.meta.sha256,'Bearer fixture']]);
  await photo('chart');
  await chart.locator('[data-tenor="1M"]').click();
  assert.equal(await chart.locator('[data-tenor="1M"]').getAttribute('aria-pressed'),'true');
  await chart.locator('[data-tenor="Event"]').click();
  await page.goBack();
  await chart.waitFor({state:'detached'});
  assert.equal(await dates.count(),2,'first Back leaves the event list open');
  await openChart(1, f.old, 'Close only');
  await page.goBack();
  await chart.waitFor({state:'detached'});
  await page.goBack();
  await sheet.waitFor({state:'detached'});
  assert(await cell.evaluate(b => b === document.activeElement),'Back restores the trigger');
  // A share view can have a valid desk session in another tab.
  await page.click('.mv-look button:text-is("5Y")');
  await visit(true);
  assert.equal(await page.textContent('.mv-filters [aria-label="Lookback"] .active'),'5Y','retained for this visit');
  await view();
  await band.click();
  assert.match(await sheet.textContent(), /The chart needs the desk login/);
  assert.equal(await dates.count(),0);
  assert.equal(await page.evaluate(() => MacroDeskChartData.historySeries('USDCNH')),null);
  assert.equal(privateReads.length,4);
  await page.keyboard.press('Escape');
  await sheet.waitFor({state:'detached'});
  f.detail.chart = null;
  await visit(false);
  await view();
  await band.click();
  assert.match(await sheet.textContent(),/No daily chart for this market/);
  assert.equal(await dates.count(),0);
  await buttons.first().click();
  await sheet.waitFor({state:'detached'});
  if (width === 390 && !dark) {
    // Some movers extend beyond their History chart in one or both directions.
    f.detail.chart = cn.id;
    f.detail.chartFirst = '2025-01-01';
    f.detail.chartLast = f.end;
    await visit(false);
    await view();
    await band.click();
    assert.deepEqual(await dates.allTextContents(), ['24 Mar 2026']);
    assert.match(await sheet.innerText(), /Daily charts only from 1 Jan 2025 through 24 Mar 2026/);
    // The start can be missing even if its week and the exact end bar exist.
    const start = f.available[f.available.indexOf(f.end)-5];
    f.meta.quarantine.push({action:'quarantine',date:start});
    await choose('Horizon','5d');
    await band.click();
    await dates.first().click();
    await chart.locator('[data-state=ready]').waitFor();
    assert.match(await chart.locator('[data-start]').textContent(),/17 Mar 2026 \(no bar\)/);
    await chart.locator('[data-tenor="5Y"]').click();
    assert.deepEqual(await page.evaluate(() => window.marks.map(m => m.text)),['End']);
    await page.goBack();
    await chart.waitFor({state:'detached'});
    // A withdrawal after publication must not open the nearest day.
    f.meta.quarantine.push({action:'quarantine',date:f.end});
    await visit(false);
    await view();
    await band.click();
    await dates.first().click();
    await sheet.getByText('No daily chart for this date').waitFor();
    assert.equal(await chart.count(),0);
    // Same last day and absolute size, different signed move. Other horizons
    // still match. Check the comparison again on every horizon change.
    f.detail.move = f.ranks.rows.USDCNH.move = [...cn.move];
    f.detail.move[1] *= -1;
    await visit(false);
    await view();
    assert.equal(await cell.locator('.mv-rank').textContent(),'—');
    assert.equal(await sheet.locator('.mv-current').count(),0);
    assert.match(await sheet.locator('.mv-summary').innerText(), /No percentile/);
    await choose('Horizon','1d');
    assert.equal(await sheet.locator('.mv-current').count(),1);
    await choose('Horizon','2d');
    assert.equal(await sheet.locator('.mv-current').count(),0);
    // Late arrival without a matching ranking. Dates from the older sheet are
    // still available with an explicit cutoff and no current marker.
    f.ranks = null;
    f.detail.asof = '2026-12-18';
    await visit(false);
    await view();
    assert.deepEqual(await row.locator('.mv-rank').allTextContents(),Array(5).fill('—'));
    assert.match(await sheet.innerText(),/18 Dec 2026 edition/);
    assert.equal(await sheet.locator('.mv-current').count(),0);
    await choose('Horizon','1d');
    assert.equal(await sheet.locator('.mv-current').count(),0);
    edition = {...sample, asof:'2026-12-22', built_at:'2026-12-22T23:25:00+00:00'};
    await page.evaluate(() => {
      Date.now = () => Date.parse('2026-12-23T01:00:00Z');
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await sheet.getByText(/new edition is available/).waitFor();
    edition = sample;
    f.detail.unavailable = true;
    f.detail.first = f.detail.asof = cn.last;
    f.ranks = {version:1, rows:{USDCNH:{last:cn.last,move:cn.move,first:cn.last,p:Array(5).fill(Array(6).fill(null))}}};
    await visit(false);
    assert.doesNotMatch(await row.innerText(), /Since/);
    await cell.press('Enter');
    await sheet.getByText(/History unavailable/).waitFor();
    assert.equal(await sheet.locator('.mv-bands').count(),0,'a failed source is not a table of zeros');
    await page.goBack();
    await sheet.waitFor({state:'detached'});
  }
  Object.assign(f, twoTables(width === 1280));
  edition = {...sample, base:[21,21,63,63,126]};
  await visit(false);
  await cell.press('Enter');
  await sheet.locator('.mv-size').waitFor();
  await choose('Lookback','10Y');
  assert.match(await page.textContent('.mv-notes'), /month \(1d and 2d\), three months \(5d and 10d\) or six months \(20d\).*rougher/);
  assert.match(await sheet.locator('.mv-summary').innerText(), /\+0.61% \(\+2.3σ\) is bigger than 97% of 2-day moves/);
  assert.deepEqual(await sheet.locator('h3').allTextContents(), ['By σ: against the usual move just before each date','By size of the move']);
  assert.equal(await sheet.locator('.mv-sigma + .mv-usual').textContent(),
    'Usual 2-day move now 0.08%. In this lookback it ranged from 0.05% to 0.31% (highest Sep 2019).');
  assert.deepEqual(await sheet.locator('.mv-current small').allTextContents(),['Today','Today']);
  assert.deepEqual(await sheet.locator('.mv-current').evaluateAll(nodes => nodes.map(n => n.dataset.band)),['8','9']);
  const size = sheet.locator('.mv-size');
  assert.equal(await size.locator('[data-band]').count(),12);
  assert.equal(await size.locator('[data-band]').first().getAttribute('data-band'),'11');
  assert.equal(await size.locator('[data-band="3"] th').textContent(),'-0.4% to -0.6%');
  assert.equal(await size.locator('[data-band="9"] button').textContent(),'0.6% to 0.8%');
  await fits('.mv-sheet,.mv-sheet td,.mv-sheet th,.mv-sheet button,.mv-controls .seg');
  await photo('size');
  await choose('Next move','Median (σ)');
  for (const group of ['.mv-sigma','.mv-size']) {
    for (const sel of ['[data-band="9"]','tfoot']) {
      const cells = sheet.locator(group + ' ' + sel + ' td');
      assert.deepEqual((await cells.allTextContents()).slice(3),['+0.34','-0.42','+0.79']);
      assert.match(await cells.nth(3).getAttribute('title'), /σ from \d+ cases/);
    }
  }
  await sheet.locator('.mv-sigma [data-band="9"] button').click();
  assert.deepEqual(await dates.allTextContents(),['23 Mar 2026']);
  await size.locator('[data-band="9"] button').click();
  assert.equal(await dates.count(),60);
  assert.equal(await dates.first().textContent(),'24 Mar 2026');
  assert.deepEqual(await size.locator('.mv-dates tbody tr').first().locator('td').allTextContents(),
    ['+0.67','+1.6','+0.10','-0.61','+1.23']);
  const more = sheet.getByRole('button',{name:'Show more'});
  await more.click();
  assert.equal(await dates.count(),120);
  await more.click();
  assert.equal(await dates.count(),125);
  assert(!await more.isVisible());
  const datesShown = (await dates.allTextContents()).map(d => Date.parse(d));
  assert(datesShown.every((d,i) => !i || d < datesShown[i-1]));
  await fits('.mv-sheet,.mv-sheet td,.mv-sheet th,.mv-sheet button');
  await openChart(0,f.end,'OHLC');
  await page.goBack();
  await chart.waitFor({state:'detached'});
  assert.equal(await dates.count(),125);
  await choose('Lookback','1Y');
  assert.equal(await dates.count(),0);
  await size.locator('[data-band="9"] button').click();
  assert.equal(await dates.count(),60);
  await choose('Horizon','1d');
  assert.equal(await dates.count(),0);
  assert.equal(await size.locator('.mv-current').getAttribute('data-band'),'7');
  await page.goBack();
  await sheet.waitFor({state:'detached'});
  assert(await cell.evaluate(b => b === document.activeElement));
  if (width === 390) {
    // Even with no usable sigma, a small raw move has a band and a date list.
    Object.assign(f, twoTables(false));
    const small = {...cn,unit:'bp',move:[.31,.012,-1.22,2.21,3.14],sigma:[2.1,null,-3.3,1.7,3]};
    edition = {...edition,rows:[small,...sample.rows.slice(1)]};
    Object.assign(f.detail, small);
    f.ranks.rows.USDCNH.move = small.move;
    f.detail.band[1] = null;
    const h = f.detail.h[1];
    Object.assign(h,{step:.0025, sizeBand:10, usual:null});
    for (const t of h.tables) Object.assign(t,{b:Array(12).fill([]),u:t.a[0],span:[]});
    for (const e of h.events) e.splice(2,3,-1,.009,null);
    await visit(false);
    await cell.press('Enter');
    await size.waitFor();
    assert.equal(await sheet.locator('.mv-current').count(),1);
    assert.equal(await size.locator('.mv-current').getAttribute('data-band'),'10');
    assert.match(await sheet.locator('.mv-summary').innerText(), /\+0\.012bp is bigger/);
    assert.match(await sheet.locator('.mv-usual').textContent(), /No usual 2-day move/);
    assert.match(await size.locator('.mv-current th').textContent(), /0\.01bp to 0\.0125bp/);
    await size.locator('[data-band="9"] button').click();
    assert.deepEqual((await size.locator('.mv-dates tbody tr').first().locator('td').allTextContents()).slice(0,2),
      ['+0.009','—']);
    await fits('.mv-sheet,.mv-sheet td,.mv-sheet th,.mv-sheet button,.mv-controls .seg');
    await page.goBack();
    await sheet.waitFor({state:'detached'});
  }
  // A future detail must fail closed even when its market and date match.
  f.detail.version = 3;
  await visit(false);
  await cell.press('Enter');
  await sheet.getByText(/No matching history/).waitFor();
  assert.equal(await sheet.locator('.mv-bands').count(),0);
  assert.deepEqual(errors,[]);
  await page.close();
}

(async () => {
  const browser = await chromium.launch();
  for (const [w, dark] of [[1280, false], [390, false], [320, true]]) await run(browser, w, dark);
  for (const width of [390, 1280]) for (const dark of [false, true]) await historyCheck(browser, width, dark);
  await browser.close();
  console.log('ok');
})().catch(e => { console.error(e); process.exit(1); });
