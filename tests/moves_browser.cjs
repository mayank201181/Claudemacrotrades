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
  rows:[cn, ...Array.from({length:54}, (_,k) => ({
    id:'DEMO' + k, name:'Market ' + k, last:k === 1 ? '2026-12-18' : cn.last, behind:k === 1 ? 1 : 0,
    ...(k % 2 ? {group:'Commodities',unit:'%',contract:'CLZ27'} : {group:'Bonds',unit:'bp'}),
    move:[-1.5,3.2,8.1,-25.31,-113.5],sigma:[-.1 * (54 - k),k*.12,-1.9,k*.3,-.01*k]}))]};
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
  const shown = i => page.$$eval('.mv-table tbody tr', (rows, i) => rows.map(r => Math.abs(parseFloat(r.cells[i + 2].querySelector('strong').textContent) || 0)), i);
  for (let i = 0; i < 5; i++) {
    await page.click(`.mv-table thead th:nth-child(${i + 3}) button`);
    const v = await shown(i);
    assert.equal(v.length, 50);
    assert.deepEqual(v, [...v].sort((a, b) => b - a), `sorted by column ${i}`);
  }
  await page.click('.mv-table thead th:nth-child(3) button');
  assert(!(await page.textContent('.att-tab .small')).includes('undefined'));
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, 'no sideways scroll at ' + width);
  const clipped = await page.$$eval('.mv-table td, .mv-table th', c => c.filter(x => x.scrollWidth > x.clientWidth + 1).map(x => x.textContent));
  assert.deepEqual(clipped, [], 'clipped at ' + width);
  assert(!(await page.textContent('.toolbar')).includes('STALE'));
  if (out) { mkdirSync(out, {recursive: true}); await page.screenshot({path: path.join(out, `moves_${width}.png`)}); }
  await page.click('.mv-filters button:text-matches("^Commodities")');
  assert.match(await page.textContent('.mv-table'), /[A-Z]{2,4}[FGHJKMNQUVXZ]\d\d/, 'a future names its contract');
  await page.click('.mv-filters button:text-matches("^Down ")');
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
  assert.equal((await shown(0)).length, 50, 'table kept when a reload fails');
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
  c[c.length-3] = c.at(-1) / 1.00614; // the close where today's 2-day move began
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
  const band = sheet.locator('[data-band="9"] button:not(.mv-today)');
  const dates = sheet.locator('.mv-dates tbody:not(.mv-now) button');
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
  assert.equal(await sheet.locator('.mv-bands [data-band="8"] button:not(.mv-today)').count(),0);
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
  if (width === 1280) assert.deepEqual(await sheet.locator('.mv-dates tbody:not(.mv-now) tr').first().locator('td').allTextContents(),
    ['+1.26','+3.3','+0.10','-0.61','—']);
  if (width === 1280) assert.deepEqual(await sheet.locator('.mv-dates tbody:not(.mv-now) tr').last().locator('td').allTextContents(),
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
  // The current move opens its own chart from the label, also in a band with no list of dates.
  const today = sheet.locator('.mv-today');
  const openToday = async (button, start) => {
    const opened = await expandedBand.count();
    await button.click();
    await chart.locator('[data-state=ready]').waitFor();
    assert.equal(await chart.locator('.tc-quote time').getAttribute('datetime'), cn.last);
    assert.deepEqual(await page.evaluate(() => window.marks.map(m => [m.time,m.text])),
      [...(start ? [[f.available.at(-1-start),'Start']] : []),[cn.last,'End']]);
    assert.match(await chart.innerText(), start ? /Start 17 Dec 2026 · End 21 Dec 2026/ : /\nEnd 21 Dec 2026/);
    await page.goBack();
    await chart.waitFor({state:'detached'});
    assert.equal(await expandedBand.count(), opened, 'the label never opens or closes the dates');
  };
  const expandedBand = sheet.locator('.mv-bands [aria-expanded=true]');
  assert.equal(await sheet.locator('.mv-current').getAttribute('data-band'),'8');
  await openToday(today, 2);
  await choose('Horizon','1d');
  await openToday(today, 0); // the closes do not give the published move, so no start is claimed
  await choose('Horizon','2d');
  await band.click();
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
  assert.equal(await today.count(),0);
  assert.equal(await sheet.locator('.mv-current small').textContent(),'Today');
  assert.equal(await page.evaluate(() => MacroDeskChartData.historySeries('USDCNH')),null);
  assert.equal(privateReads.length,8);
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
  assert.match(await page.textContent('.mv-notes'), /month \(1d and 2d\), three months \(3d, 4d, 5d and 10d\) or six months \(20d\).*rougher/);
  assert.match(await sheet.locator('.mv-summary').innerText(), /\+0.61% \(\+2.3σ\) is bigger than 97% of 2-day moves/);
  assert.deepEqual(await sheet.locator('h3').allTextContents(), ['By σ: against the usual move just before each date','By size of the move']);
  assert.equal(await sheet.locator('.mv-sigma + .mv-usual').textContent(),
    'Usual 2-day move now 0.08%. In this lookback it ranged from 0.05% to 0.31% (highest Sep 2019).');
  assert.deepEqual(await sheet.locator('.mv-current small:not(.warn)').allTextContents(),['Today','Today']);
  assert.deepEqual(await sheet.locator('.mv-current').evaluateAll(nodes => nodes.map(n => n.dataset.band)),['8','9']);
  const size = sheet.locator('.mv-size');
  assert.equal(await size.locator('[data-band]').count(),12);
  assert.equal(await size.locator('[data-band]').first().getAttribute('data-band'),'11');
  assert.equal(await size.locator('[data-band="3"] th').textContent(),'-0.4% to -0.6%');
  assert.equal(await size.locator('[data-band="9"] button:not(.mv-today)').textContent(),'0.6% to 0.8%');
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
  await sheet.locator('.mv-sigma [data-band="9"] button:not(.mv-today)').click();
  assert.deepEqual(await dates.allTextContents(),['23 Mar 2026']);
  await size.locator('[data-band="9"] button:not(.mv-today)').click();
  assert.equal(await dates.count(),60);
  assert.match(await size.locator('.mv-now').innerText(), /21 Dec 2026\s+Today\s+\+0.61\s+\+2.3\s+—\s+—\s+—/);
  assert.equal(await sheet.locator('.mv-now').count(),1);
  await size.locator('[data-band="9"]').scrollIntoViewIfNeeded();
  await photo('today');
  await openToday(size.locator('.mv-now button'), 2);
  assert.equal(await dates.first().textContent(),'24 Mar 2026');
  assert.deepEqual(await size.locator('.mv-dates tbody:not(.mv-now) tr').first().locator('td').allTextContents(),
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
  await size.locator('[data-band="9"] button:not(.mv-today)').click();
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
    await size.locator('[data-band="9"] button:not(.mv-today)').click();
    assert.deepEqual((await size.locator('.mv-dates tbody:not(.mv-now) tr').first().locator('td').allTextContents()).slice(0,2),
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


// Exercise the pure grouping function separately from the UI. Reverse the input to catch order-dependent ties.
async function scanGroups() {
  const source = readFileSync(path.join(site,'moves-scan.js')).toString('base64');
  const {groups} = await import('data:text/javascript;base64,' + source);
  const c = (id, extra) => ({id, h:1, k:5, sigma:2, direction:-1, n:30, hits:24, normal:.5, p:.01, ...extra});
  const check = (cards, ids) => {
    const order = list => groups(list).map(group => group.map(x => x.id + x.h));
    assert.deepEqual(order(cards), ids);
    assert.deepEqual(order([...cards].reverse()), ids);
  };
  // One dollar move across quote conventions. Split changes of horizon ahead, initial sign or forecast direction.
  check([c('USDJPY'), c('DXY'), c('EURUSD',{sigma:-2,direction:1}), c('USDJPY',{h:2,k:2}),
    c('USDJPY',{h:5,direction:1}), c('USDJPY',{h:10,sigma:-2}), c('EURJPY'), c('GBPJPY')],
    [['DXY1','EURUSD1','USDJPY1'], ['EURJPY1'], ['GBPJPY1'], ['USDJPY2'], ['USDJPY5'], ['USDJPY10']]);
  // Within the same proxy family, use p, count, edge, then stable id / h. No proxy for an unrelated index.
  check([c('SPY',{n:40,hits:31}), c('SPX',{h:2}), c('SPX'), c('VOO',{normal:.48}), c('IVV',{p:.009}),
    c('EWY'), c('KOSPI'), c('KOSDAQ'), c('NDX'), c('QQQ')],
    [['IVV1','SPY1','VOO1','SPX1','SPX2'], ['EWY1','KOSPI1'], ['KOSDAQ1'], ['NDX1','QQQ1']]);
}

// The scanner is fetched only for the opt-in view. Deliberately serve the supplement
// late, replace it under an open page and exercise the same detail module as the table.
async function scanCheck(browser, width, dark) {
  const page = await browser.newPage({viewport:{width,height:844},colorScheme:dark ? 'dark' : 'light'});
  page.setDefaultTimeout(8000);
  const f = twoTables(false), errors = [], requests = [];
  const fx = (id, name, sign, group = 'FX') => ({...cn,id,name,group,
    move:cn.move.map(v => v * sign),sigma:cn.sigma.map(v => v * sign)});
  const extra = [fx('USDJPY','USD/JPY',1), fx('EURUSD','EUR/USD',-1), fx('DXY','Dollar index',1),
    fx('KOSPI','KOSPI',1,'Equities'), fx('EWY','Korea fund (EWY)',1,'Equities'), {...cn,id:'VIX',name:'VIX',group:'Vol',unit:'pts'}];
  const edition = {...sample, rows:[...sample.rows,...extra]};
  const entry = (row, h = 1, rest = {}) => {
    const i = sample.horizons.indexOf(h);
    return {id:row.id, h, k:5, direction:-1, floor:Math.abs(row.sigma[i]) > 3 ? 3 : 2, fallback:false, n:31, hits:24, normal:.52,
      older:11, recent:13, median:.73, gain:1.24, loss:-.56, worst:-2.34, worstDate:'2020-08-12', age:3, later:16, laterN:31,
      move:row.move[i], sigma:row.sigma[i], p:.01, ...rest};
  };
  const first = entry(cn, 2, {p:.001});
  const record = (hits, n) => ({n,hits,normal:.51,weeks:Math.ceil(n / 2),since:'2002-01-01'});
  const recent = {main:{...record(13,25),normal:.49,since:'2011-03-02'},thin:{...record(15,20),since:'2010-01-04'}};
  const one = {version:1, asof:edition.asof, built_at:edition.built_at, looks:360, checked:180, chance:1.3,
    main:[first], thin:[], record:{main:record(740,1250),thin:record(105,200),tradable2010:recent,
      nextClose:{main:{tradable2010:{...record(12,25),normal:.49},kinds:{FX:{...record(59,127),normal:.479,since:'2010-02-03'},Vol:record(40,50)}},
        thin:{tradable2010:{...record(11,20)},kinds:{}}}}};
  const thin = entry(cn, 5, {direction:1,floor:2,fallback:true,n:19,hits:15,later:9,laterN:19,older:8,recent:7,p:.08,age:1,loss:null});
  const others = [...sample.rows.slice(1,11),extra[5]].filter(r => !r.behind).map(r => entry(r,1,{k:2,p:.03}));
  const many = {...one, main:[...others, entry(cn), entry(extra[0]), entry(extra[1],1,{direction:1}),
    entry(extra[2]), entry(extra[3]), entry(extra[4],1,{p:.002}), first], thin:[thin]};
  let file = {...one,main:[]}, hold, offline = false;
  page.on('pageerror', err => errors.push(err.message));
  await page.route('**/*', async route => {
    const req = route.request(), url = new URL(req.url()), name = url.pathname;
    requests.push(name);
    if (url.origin === 'https://desk.invalid') {
      if (name === '/') return route.fulfill({contentType:'text/html',body:
        '<meta charset="utf-8"><meta name="viewport" content="width=device-width"><link rel="stylesheet" href="style.css">' +
        '<script src="moves.js"></script><main></main>'});
      if (['/moves.js','/style.css','/moves-scan.js','/moves-history.js'].includes(name))
        return route.fulfill({path:path.join(site,name)});
    }
    if (url.origin === 'https://raw.githubusercontent.com') {
      assert(!req.headers().authorization && !req.headers().referer);
      if (offline) return route.abort();
      if (name.endsWith('/moves_scan.json')) {
        const payload = file;
        if (hold) await hold;
        return payload ? route.fulfill({json:payload}) : route.fulfill({status:404});
      }
      if (name.endsWith('/moves.json')) return route.fulfill({json:edition});
      if (name.endsWith('/moves_rank.json')) return route.fulfill({json:f.ranks});
      if (name.endsWith('/moves_history/usdcnh.json')) return route.fulfill({json:f.detail});
    }
    return route.abort();
  });
  const visit = async (query, now = Date.parse('2026-12-22T01:00:00Z')) => {
    await page.goto('https://desk.invalid/' + query);
    await page.evaluate(now => {
      window.clock = now;
      Date.now = () => window.clock;
      return MacroDeskMoves.tab(document.querySelector('main'), {active:() => true});
    }, now);
    await page.locator('.mv-table').waitFor();
  };
  const refresh = async data => {
    file = data;
    const response = page.waitForResponse(r => r.url().includes('/moves_scan.json'));
    await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
    await response;
  };
  const fits = async () => {
    const overflow = await page.$$eval('.mv-scan, .mv-scan *, .mv-scan-empty, .mv-scan-note', els => els
      .filter(e => e.clientWidth && e.scrollWidth > e.clientWidth + 1)
      .map(e => [e.className,e.textContent.slice(0,30)]));
    assert.deepEqual(overflow, [], 'clipped scan at ' + width);
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'scan wider than screen');
  };
  const photo = name => out && page.screenshot({path:path.join(out, 'mv_scan_' + name + '_' + width + (dark ? '_dark' : '') + '.png')});
  let release;
  hold = new Promise(resolve => { release = resolve; });
  const started = page.waitForRequest(req => req.url().includes('/moves_scan.json'));
  await visit('');
  await started;
  assert.equal(await page.locator('.mv-table tbody tr').count(),50,'waiting for the scan cannot hold up the table');
  release();
  hold = null;
  const panel = page.locator('.mv-scan'), empty = page.locator('.mv-scan-empty');
  const cards = panel.locator(':scope > .mv-scan-list .mv-scan-card');
  const card = cards.first().locator('> .mv-scan-open');
  const sheet = page.locator('.mv-sheet');
  assert.equal(await empty.textContent(),'Nothing passed today · 180 moves checked');
  await fits();
  await refresh(one);
  await card.waitFor();
  assert(await panel.evaluate(e => !!(e.compareDocumentPosition(document.querySelector('.mv-filters')) & Node.DOCUMENT_POSITION_FOLLOWING)));
  assert.equal(await cards.count(),1);
  assert.match(await card.innerText(), /USD\/CNH rose 0.61% in 2 days, \+2.3σ/);
  assert.match(await card.innerText(), /next 5 days it went down in 24 of 31 separate cases, 77.4%. Normally 52%/);
  assert.match(await card.innerText(), /\+0.73σ[\s\S]*\+1.24σ[\s\S]*-0.56σ[\s\S]*-2.34σ on 12 Aug 2020/);
  assert.match(await card.innerText(), /Older half 11 of 15 · Recent half 13 of 16[\s\S]*next close 16 of 31[\s\S]*Day 3 of this episode/);
  assert.doesNotMatch(await panel.innerText(), /excluding volatility indices|flagged close itself/, 'the owner had the record paragraph removed');
  assert.match(await panel.locator('.mv-scan-kind').innerText(), /^Currencies\s+USD\/CNH rose/);
  assert.doesNotMatch(await panel.innerText(), /Past main cards|% right/);
  assert.match(await panel.innerText(), /Background, not a signal/);
  assert.match(await panel.innerText(), /No thin rows.*Chance alone.*1.3 rows/);
  await fits();
  await photo('one');
  // The same nonempty scanner must survive an optional quote-time label on its own market.
  const unmarked = await panel.innerText();
  edition.rows[0] = {...cn,oldQuote:{USDCNH:'14:00'}};
  await visit('');
  await card.waitFor();
  assert.equal(await page.locator('tr[data-name="USD/CNH"] .mv-quote').textContent(),'price from 14:00 New York');
  assert.equal(await panel.innerText(),unmarked);
  await page.locator('.mv-filters .mv-look button:text-is("1Y")').click();
  await card.click();
  await sheet.locator('.mv-size').waitFor();
  assert.equal(await sheet.locator('h2').textContent(), 'USD/CNH, 2-day moves');
  for (const [group,choice] of [['Next move','Same way'],['Horizon','2d'],['Lookback','Max']])
    assert.equal(await sheet.locator('[aria-label="' + group + '"] .active').textContent(),choice);
  assert.match(await sheet.locator('.mv-scan-note').innerText(),/a reversal.*separate rises.*2σ.*overlap/);
  await fits();
  await page.goBack();
  await sheet.waitFor({state:'detached'});
  assert(await card.evaluate(el => el === document.activeElement));
  assert.equal(await page.locator('.mv-filters .mv-look .active').textContent(),'1Y','a card cannot reset the table');
  await refresh(many);
  const more = panel.getByRole('button',{name:'Show more'});
  await more.waitFor();
  assert.equal(await cards.count(),8);
  assert.equal(await cards.locator('button:visible').count(),8);
  assert.match(await card.innerText(), /USD\/CNH rose.*2 days/);
  const also = cards.first().locator('summary');
  assert.match(await also.innerText(),/Also.*EUR\/USD.*USD\/CNH \(1d\).*USD\/JPY/);
  const kinds = panel.locator(':scope > .mv-scan-list .mv-scan-kind');
  assert.deepEqual((await kinds.locator('h3').allTextContents()).slice(0,2),['Currencies','Equities']);
  assert.match(await cards.filter({hasText:'Korea fund'}).innerText(), /Korea fund \(EWY\).*\nAlso.*KOSPI/s);
  await fits();
  await photo('many');
  await also.click();
  assert.equal(await cards.first().locator('button:visible').count(),5);
  const linked = cards.first().locator('.mv-scan-also button').filter({hasText:'USD/CNH'});
  await linked.click();
  await sheet.locator('.mv-scan-note').waitFor();
  assert.equal(await sheet.locator('h2').textContent(),'USD/CNH, 1-day moves');
  await page.goBack();
  await sheet.waitFor({state:'detached'});
  assert(await linked.evaluate(el => el === document.activeElement));
  await more.click();
  assert.equal(await cards.count(),12);
  assert.match(await panel.innerText(),/Market 0 fell 1.5bp in 1 day/);
  assert.match(await kinds.filter({hasText:'VIX'}).innerText(),
    /Volatility indices[\s\S]*not directly tradable[\s\S]*VIX rose 0.3 pts in 1 day/);
  const folded = panel.locator('.mv-scan-thin'), short = folded.locator('.mv-scan-open');
  assert(!await short.isVisible());
  assert.match(await panel.innerText(),/Thin list.*10–29 cases[\s\S]*Chance alone.*1.3 rows/);
  await folded.locator('summary').click();
  assert.doesNotMatch(await folded.innerText(), /excluding volatility indices|flagged close itself|Past thin cards/);
  assert.match(await short.innerText(),/fell 1.22% in 5 days, -3.3σ[\s\S]*up in 15 of 19[\s\S]*—[\s\S]*Fewer than 30 cases at 3σ.*2σ or more/);
  assert.doesNotMatch(await short.innerText(),/episode/);
  await fits();
  await short.click();
  await sheet.locator('.mv-scan-note').waitFor();
  assert.equal(await sheet.locator('h2').textContent(),'USD/CNH, 5-day moves');
  await page.goBack();
  await sheet.waitFor({state:'detached'});
  assert(await short.evaluate(el => el === document.activeElement));
  const none = {n:0,hits:0,normal:null,weeks:0,since:null};
  await refresh({...one, main:[], thin:[thin], chance:.02, record:{...one.record, main:none,
    tradable2010:{...recent,main:none}, nextClose:{...one.record.nextClose,main:{tradable2010:none,kinds:{}}}}});
  await panel.getByText('no main cards').waitFor();
  assert.equal(await cards.count(),0);
  // One folded line, so the table comes up sooner. Everything else opens on a tap.
  assert.match(await panel.innerText(), /^After similar moves · no main cards, thin list 1 row with 10–29 cases\s+Background, not a signal$/);
  assert(await panel.evaluate(e => e.offsetHeight) < 60);
  assert(!await short.isVisible());
  await fits();
  await photo('quiet');
  await folded.locator('summary').first().click();
  assert.match(await folded.innerText(), /180 moves checked\.[\s\S]*15 of 19[\s\S]*fewer than 0.1 rows/);
  assert.doesNotMatch(await folded.innerText(), /excluding volatility indices|flagged close itself/);
  // Busy editions share column names without losing a single card or changing the group order.
  const cardFields = Object.keys(first).reverse();
  const compact = rows => rows.map(c => cardFields.map(k => c[k]));
  await refresh({...many, cardFields, main:compact(many.main), thin:compact(many.thin)});
  await panel.locator('.mv-scan-more').waitFor();
  assert.equal(await cards.count(),8);
  assert.match(await card.innerText(), /USD\/CNH rose 0.61% in 2 days/);
  await folded.locator('summary').first().click();
  assert.match(await short.innerText(), /15 of 19/);
  // A bad late row or old supplement must not masquerade as an empty but current scan.
  for (const fail of [null, {...one,asof:'2026-12-18'}, {...one,built_at:'2026-12-21T21:00:00Z'},
      {...one,cardFields,main:[['short']]},
      {...one,version:2}, {...one,main:[{...first,sigma:2.7}]}, {...one,main:[{...first,move:.6}]},
      {...one,main:[entry(sample.rows[2])]}, {...one,record:{}},
      {...one,record:{...one.record,nextClose:undefined}}]) {
    await refresh(fail);
    await panel.waitFor({state:'detached'});
    assert.equal(await empty.count(),0);
    assert(await page.locator('.mv-table').isVisible());
    await refresh(one);
    await card.waitFor();
  }
  const intercept = async name => {
    let capture;
    const pending = new Promise(resolve => { capture = resolve; });
    const mask = '**/' + name + '*';
    await page.route(mask, capture, {times:1});
    const request = page.waitForRequest(mask);
    await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
    await request;
    return pending;
  };
  // An out-of-order response from the old build must lose to a same-date late settlement.
  const delayed = await intercept('moves_scan.json');
  edition.built_at = '2026-12-22T00:15:00+00:00';
  await page.evaluate(() => { window.clock += 301000; });
  await refresh({...one,built_at:edition.built_at,main:[entry(cn)]});
  await panel.getByText(/rose 0.31% in 1 day/).waitFor();
  await delayed.fulfill({json:many});
  await (await delayed.request().response()).finished();
  await page.evaluate(() => new Promise(requestAnimationFrame));
  assert.equal(await cards.count(),1);
  assert.match(await card.innerText(), /rose 0.31% in 1 day/);
  offline = true;
  await page.evaluate(() => {
    window.clock += 301000;
    document.dispatchEvent(new Event('visibilitychange'));
  });
  await panel.waitFor({state:'detached'});
  assert.equal(await page.locator('.mv-table tbody tr').count(),50);
  offline = false;
  // A response requested before the next close was due may turn stale on the wire.
  await visit('', Date.parse('2026-12-23T00:50:00Z'));
  await card.waitFor();
  await page.evaluate(() => { window.clock = Date.parse('2026-12-23T00:59:59Z'); });
  const onWire = await intercept('moves.json');
  await page.evaluate(() => { window.clock += 2000; });
  await onWire.fulfill({json:edition});
  await panel.waitFor({state:'detached'});
  await page.getByText(/STALE by 1d/).waitFor();
  assert.equal(await page.locator('.mv-table tbody tr').count(),50);
  if (width === 390 && !dark) {
    // Also read the actual Python builder's output for a generated series, including an empty first-day record.
    const [ed, scan] = JSON.parse(execFileSync(process.env.PYTHON || 'python3', ['-B','-c',
      'import json; from tests.test_moves_publication import scanner_edition, history; ' +
      'ed, lines, cap = scanner_edition(); print(json.dumps([ed,json.loads(history.scan_bytes(ed,lines,cap))]))'],
    {cwd:path.join(site,'..')}));
    Object.assign(edition, ed);
    file = scan;
    await visit('', Date.parse(ed.built_at) + 7200000);
    await card.waitFor();
    assert.equal(await cards.count(),2,'one group for each of the next 2 and 5 days');
    assert.equal(await panel.locator('.mv-scan-open').count(),10);
    assert.match(await panel.innerText(),/Market Q rose.*bp.*[\s\S]*down in 30 of 30/);
    await folded.locator('summary').first().click();
    assert.match(await folded.innerText(),/29 of 29.*[\s\S]*Fewer than 30 cases at 3σ/);
  }
  assert(!requests.includes('/api/history/read'));
  assert.deepEqual(errors,[]);
  await page.close();
}

(async () => {
  await scanGroups();
  const browser = await chromium.launch();
  for (const [w, dark] of [[1280, false], [390, false], [320, true]]) await run(browser, w, dark);
  for (const width of [390, 1280]) for (const dark of [false, true]) await historyCheck(browser, width, dark);
  for (const width of [390, 1280]) for (const dark of [false, true]) await scanCheck(browser, width, dark);
  await require('./moves_dates_browser.cjs')(browser, out);
  await browser.close();
  console.log('ok');
})().catch(e => { console.error(e); process.exit(1); });
