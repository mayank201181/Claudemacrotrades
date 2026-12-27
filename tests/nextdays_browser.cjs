// Offline Playwright check of Watch > Next 2 days. node tests/nextdays_browser.cjs [nextdays.json|-] [SCREENSHOT_DIR]
'use strict';
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {readFileSync, mkdirSync} = require('node:fs');
const {gzipSync, gunzipSync} = require('node:zlib');
const path = require('node:path');
const site = path.join(__dirname, '..', 'site');
const sample = {
  version: 1, built_at: '2026-12-26T15:00:00Z', shut: [], sources: {}, markets: {},
  events: [
    {id:'US_CPI', name:'US CPI', country:'US', utc:'2026-12-28T13:30:00Z', tier:'clear', cons:'0.3%', crit:3,
      markets:[{m:'AUDUSD',est:1.5}, {m:'US2Y',est:1.2}]},
    {id:'US_MINUTES', name:'Fed minutes', country:'US', utc:'2026-12-28T19:00:00Z', tier:'none', markets:[]},
    {id:'OPEC', name:'OPEC meeting', country:'Global', utc:'2026-12-28T22:59:00Z', tier:'none', markets:[]},
    {id:'JP_BOJ', name:'Bank of Japan decision', country:'Japan', utc:'2026-12-29T03:00:00Z', tier:'clear', crit:4,
      markets:[{m:'USDJPY',est:1.4}]},
    {id:'US_FOMC', name:'Fed decision', country:'US', utc:'2026-12-30T19:00:00Z', tier:'clear', crit:1,
      cons:'2.5%', prev:'2.25%', markets:[]}
  ],
  smaller:[{utc:'2026-12-28T17:00:00Z',country:'US',name:'Untested release'},
    {utc:'2026-12-29T02:30:00Z',country:'Japan',name:'Another minor release'}]
};
const doc = process.argv[2] && process.argv[2] !== '-' ? JSON.parse(readFileSync(process.argv[2])) : sample;
const out = process.argv[3];

// The New York close (17:00) of the nth business day from now, walked hour by hour.
function nyClose(now, n) {
  const zone = o => new Intl.DateTimeFormat('en-US', {timeZone: 'America/New_York', ...o});
  const hour = zone({hour: 'numeric', hourCycle: 'h23'}), day = zone({weekday: 'short'}), date = zone({month: 'numeric', day: 'numeric'});
  for (let t = Math.floor(now / 36e5) * 36e5 + 36e5; ; t += 36e5)
    if (+hour.format(t) === 17 && !['Sat', 'Sun'].includes(day.format(t)) && !['1/1', '12/25'].includes(date.format(t)) && !--n) return t;
}

async function run(browser, width, dark) {
  const page = await browser.newPage({viewport: {width, height: 900}, colorScheme: dark ? 'dark' : 'light', deviceScaleFactor: 2});
  const errors = [], built = Date.parse(doc.built_at);
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/*', r => r.request().url() === 'https://desk.invalid/' ? r.fulfill({contentType: 'text/html',
    body: '<meta name="viewport" content="width=device-width"><main></main>'}) : r.abort());
  const start = async clock => {
    await page.goto('https://desk.invalid/');
    await page.addStyleTag({path: path.join(site, 'style.css')});
    await page.addStyleTag({content: 'main{padding:16px}'});
    for (const f of ['nextdays.js', 'attention.js']) await page.addScriptTag({path: path.join(site, f)});
    await page.evaluate(([d, now]) => {
      window.clock = now;
      Date.now = () => window.clock;
      window.edition = d;
      window.fetch = async () => ({ok: true, json: async () => window.edition});
      MacroDeskAttentionTab.render(document.querySelector('main'), {active: () => true});
    }, [doc, clock]);
    await page.waitForSelector('.nd-lead');
  };
  const fits = async name => {
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, `${name}: no sideways scroll at ${width}`);
    if (out) { mkdirSync(out, {recursive: true}); await page.screenshot({fullPage: true, path: path.join(out, `${name}_${width}.png`)}); }
  };
  await start(built + 6e4);
  assert.deepEqual(await page.$$eval('.att-views button', b => b.map(x => x.textContent)), ['Next 2 days', 'Attention']);
  await fits('two');
  await page.click('button:text-is("5 days")');
  const until = nyClose(built + 6e4, 5), due = doc.events.filter(e => Date.parse(e.utc) < until && e.tier !== 'none').map(e => e.id + '/' + e.utc);
  const ids = () => page.$$eval('.nd-event', x => x.map(e => e.dataset.id));
  assert.deepEqual(await ids(), due, 'by time, and only releases with a record');
  await page.click('button:text-is("By critical level")');
  const crit = Object.fromEntries(doc.events.map(e => [e.id + '/' + e.utc, e.crit])), order = (await ids()).map(i => crit[i]);
  assert.deepEqual(order, [...order].sort((a, b) => b - a));
  await page.click('button:text-is("By time")');
  await fits('five');
  for (const s of await page.$$('details summary')) await s.click();
  await fits('open');
  await page.click('.nd-chips button:text-is("All Asia")');
  assert(!(await page.textContent('.nd-lead')).includes('US '));
  assert.equal(await page.$$eval('details[open]', d => d.length), 2, 'a filter keeps the folds open');
  assert.doesNotMatch(await page.textContent('main'), /undefined|NaN|null|Invalid/);
  for (const [clock, days, text] of [
    ['2026-12-26T15:00:00Z', 2, 'Mon 28 Dec and Tue 29 Dec, until the New York close (Wed 30 Dec 06:00 SGT)'],   // a weekend
    ['2026-12-28T01:00:00Z', 2, 'Mon 28 Dec and Tue 29 Dec, until the New York close (Wed 30 Dec 06:00 SGT)'],   // a working day counts
    ['2026-12-28T21:30:00Z', 2, 'Mon 28 Dec and Tue 29 Dec, until'],     // Tuesday morning in Singapore, New York still on Monday
    ['2026-12-28T22:30:00Z', 2, 'Tue 29 Dec and Wed 30 Dec, until'],
    ['2026-12-31T02:00:00Z', 2, 'Thu 31 Dec and Mon 4 Jan, until the New York close (Tue 5 Jan 06:00 SGT)'],     // New Year and a weekend
    ['2026-12-26T15:00:00Z', 5, 'Mon 28 Dec to Mon 4 Jan, until'],
    ['2027-07-02T02:00:00Z', 2, 'Fri 2 Jul and Mon 5 Jul, until the New York close (Tue 6 Jul 05:00 SGT)'],      // summer time
  ]) {
    await page.evaluate(x => { window.clock = x; }, Date.parse(clock));
    await page.click('button:text-is("2 days")');
    if (days === 5) await page.click('button:text-is("5 days")');
    const got = await page.textContent('main');
    assert(got.includes(`${days} business days: ${text}`), `${clock}: ${got.match(/. business days.{0,120}/)}`);
  }
  await start(built + 22 * 3600e3);
  assert.match(await page.textContent('.toolbar'), /STALE \(22h old\)/);
  // Left open: the age is written again on every look, with the same edition and beside the button for a newer one.
  await start(built + 6e4);
  const look = change => page.evaluate(async x => {
    window.clock = x.clock;
    if (x.built) window.edition = {...window.edition, built_at: x.built};
    document.dispatchEvent(new Event('visibilitychange'));
    await new Promise(r => setTimeout(r, 50));
    return document.querySelector('.toolbar').textContent;
  }, change);
  assert.doesNotMatch(await look({clock: built + 36e5}), /STALE/);
  assert.match(await look({clock: built + 20.5 * 36e5}), /STALE \(20h old\)(?!.*Show the edition)/);
  const newer = new Date(built + 21 * 36e5).toISOString();
  assert.match(await look({clock: built + 21 * 36e5 + 6e4, built: newer}), /STALE \(21h old\).*Show the edition of/);
  assert.match(await look({clock: built + 23 * 36e5}), /STALE \(23h old\).*Show the edition of/);
  await page.click('.toolbar button:has-text("Show the edition of")');
  await page.waitForFunction(() => !/STALE|Show the edition/.test(document.querySelector('.toolbar').textContent));
  assert.deepEqual(errors, []);
  await page.close();
}

// Generated figures and bars. Exercise the actual app, chart reader and chart on
// a first visit to Watch, before any other tab could have configured the reader.
function releases(kind) {
  const meeting = kind === 'OPEC', missing = kind === 'US_MINUTES' || meeting, policy = kind === 'US_FOMC';
  const markets = [
    {id:'AUDUSD', name:'AUD/USD', unit:'%', chart:'AUDUSD', first:'2016-07-01', source:'Daily fixture.'},
    {id:'US2Y', name:'US 2Y yield', unit:'bp', chart:null, first:'2021-05-28', source:'Yield fixture.'},
    {id:'EURUSD', name:'EUR/USD', unit:'%', chart:'EURUSD', first:null, source:'Missing fixture.'},
  ];
  const rows = ['2026-12-09', '2026-05-11', '2025-09-10', '2023-01-11', '2016-07-01'].map((end, i) => {
    const surprise = [-.1, 0, .2, .1, null][i];
    const actual = policy ? 2.25 : [.1,.2,.4,.3,.3][i], cons = policy ? 2.5 : i < 4 ? .2 : null;
    const start = ['2026-12-08', '2026-05-08', '2025-09-09', '2023-01-10', '2016-06-30'][i];
    const data = [i ? 1.2 : 33.5, -.3, -.42, .18, [1, .5, -.6, -.2, .4][i], i ? -1.5 : null,
      1, .5, .7, 1.2, [1, 3, 2.8, .2, .3][i], i ? 2.1 : null, 32, 15, 9, 8, 18, i ? 60 : null,
      +(i === 1), i === 1 || kind === 'US_MINUTES' ? 'US payrolls' : null, start, end];
    const yieldMove = [...data];
    yieldMove[4] = -12.3;
    for (const h of [2,3,8,9,14,15]) {
      if (i >= 3) data[h] = null;
      yieldMove[h] = null;
    }
    const utc = end + (meeting ? 'T22:59:00Z' : policy || missing ? 'T19:00:00Z' : i === 0 || i === 3 ? 'T13:30:00Z' : 'T12:30:00Z');
    return [utc, missing ? null : actual, missing ? null : cons, missing ? null : policy ? 2 : .1,
      missing ? null : policy ? -.25 : surprise, '%', [data, yieldMove, null],
      meeting ? 'Day only. Announcement time unavailable.' : null];
  });
  // Column-major bytes with nulls, both units, an out-of-range move and a
  // shared overlap name. No prices enter the release files.
  const n = rows.length * markets.length, bytes = Buffer.alloc(34 * n,255), extra = [];
  rows.forEach((row,r) => {
    const overlaps = [], day = Date.parse(row[0].slice(0,10));
    row[6].forEach((v,m) => {
      if (!v) return;
      const i = r * markets.length + m;
      const put = (col,x) => { bytes[col*n+i] = x; };
      for (let j=0; j<12; j++) {
        if (v[j] === null) continue;
        const scale = j === 10 || (j < 6 && markets[m].unit === '%') ? 1000 : 100;
        const x = Math.round(v[j] * scale) + 32767;
        if (x < 0 || x >= 65535) extra.push([i,j,v[j]]);
        else { put(j*2,x & 255); put(j*2+1,x >> 8); }
      }
      v.slice(12,19).forEach((x,j) => { if (x !== null) put(24+j,x); });
      if (v[19]) {
        if (!overlaps.includes(v[19])) overlaps.push(v[19]);
        put(31,overlaps.indexOf(v[19]));
      }
      put(32,127 + (Date.parse(v[20])-day)/86400e3);
      put(33,127 + (Date.parse(v[21])-day)/86400e3);
    });
    row[6] = overlaps;
  });
  return {v:1, kind, name:sample.events.find(e => e.id === kind).name, measure:kind === 'US_CPI' ? 'Core CPI m/m' : '',
    pending:kind === 'US_CPI' ? {[rows[0][0]]:[0,2]} : null, warning:kind === 'US_CPI' ? 'Prior additions unavailable.' : null,
    policy, sources:['Calendar fixture.'], gaps:['One month missing.'], markets, data:gzipSync(JSON.stringify([rows, extra])).toString('base64'),
    tape:gzipSync(bytes).toString('base64'), compact:false};
}

// Check the shipped files against the Python summaries. This exercises both
// packings, including market-major columns in the two largest releases.
async function checkPublished(page, files, close) {
  const sheet = page.locator('.nd-sheet');
  const unpack = text => JSON.parse(gunzipSync(Buffer.from(text,'base64')));
  const near = (label, want, tolerance) => {
    if (want === null) assert.equal(label,'—');
    else assert(Math.abs(parseFloat(label.replace('−','-')) - want) <= tolerance, label + ' vs ' + want);
  };
  await page.locator('.nd-fold summary').first().click();
  for (const [kind, file] of Object.entries(files)) {
    const [rows] = unpack(file.data), summaries = unpack(file.summary);
    await page.getByRole('button',{name:file.name,exact:true}).click();
    await sheet.locator('.nd-summary').waitFor();
    assert.deepEqual(await sheet.locator('option').evaluateAll(opts => opts.map(o => o.value)), file.markets.map(m => m.id));
    assert.equal(await sheet.locator('.nd-release').count(), rows.length);
    assert.match(await sheet.locator('.nd-method').innerText(), /continuous daily price path/);
    if (kind === 'US_CLAIMS') {
      assert.equal(rows.length,260);
      assert.match(await sheet.locator('.nd-summary').innerText(), /CNY proxy/);
    }
    if (kind === 'US_CHAIR') assert.match(await sheet.locator('.nd-by').innerText(), /No consensus on record/);
    if (kind === 'SG_MAS') assert.match(await sheet.innerText(), /Band settings unchanged/);
    // Include a yield and an hourly FX cross on the compact layout.
    for (const i of file.compact ? [0,1,file.markets.findIndex(m => m.unit === 'bp')] : [0]) {
      if (i) await sheet.locator('select').selectOption(file.markets[i].id);
      const [n, size, bigger, , ...groups] = summaries[i][0];
      const daily = await sheet.locator('.nd-windows tbody tr').nth(4).locator('td').allTextContents();
      assert.equal(daily[3],bigger + ' of ' + n,kind);
      near(daily[2],size,.0051);
      const reactions = await sheet.locator('.nd-reactions tbody tr').evaluateAll(rs =>
        rs.map(r => [...r.cells].slice(1).map(c => c.textContent)));
      for (const [g, values] of groups.entries()) {
        if (!reactions.length) { assert.equal(values[0] + values[3],0); continue; }
        const step = file.markets[i].unit === 'bp' ? .0501 : .0051;
        const shown = (v, j) => j % 3 === 1 && v !== null && file.markets[i].unit === '%' ? 100 * Math.expm1(v / 100) : v;
        values.forEach((value,j) => near(reactions[g][j],shown(value,j),[0,step,.0551][j%3]));
      }
    }
    await close();
  }
}

async function historyCheck(browser, width, dark) {
  const page = await browser.newPage({viewport:{width,height:844},colorScheme:dark ? 'dark' : 'light',
    hasTouch:width < 600,isMobile:width < 600,timezoneId:'America/New_York'});
  page.setDefaultTimeout(10000);
  const errors = [], calls = [], privateReads = [];
  let edition = sample, files = Object.fromEntries(['US_CPI','US_MINUTES','US_FOMC','OPEC'].map(k => [k,releases(k)]));
  const days = Array.from({length:130}, (_,i) => new Date(Date.UTC(2026,8,1+i)).toISOString().slice(0,10));
  const id = 'AUDUSD', c = days.map((_,i) => 10 + Math.sin(i/10));
  const data = {id,d:days,o:c,h:c,l:c,c,rolls:[]};
  const meta = {id,name:'AUD/USD',asset_class:'FX',unit:'price',first:days[0],last:days.at(-1),rows:days.length,sha256:'a'.repeat(64)};
  const html = readFileSync(path.join(site,'index.html'),'utf8').replace(/<script[^>]*><\/script>/g,'').replace(/<link[^>]*>/g,'')
    .replace('</head>', '<link rel="stylesheet" href="style.css"><script src="nextdays.js"></script>' +
      '<script src="attention.js"></script><script src="chart-data.js"></script><script src="app.js"></script></head>');
  await page.addInitScript(([dark, built]) => {
    Date.now = () => Date.parse(built) + 60000;
    localStorage.setItem('tab','attention');
    localStorage.setItem('theme2',dark ? 'dark' : 'light');
    window.DASH_CONFIG = {};
    const session = {user:{id:'test'},access_token:'fixture'};
    window.supabase = {createClient: () => ({
      auth:{getSession:async () => ({data:{session}}),onAuthStateChange() {}},
      rpc:async name => ({data:name === 'dash_all_access' ? 'approved' :
        ['dash_index','dash_share_all'].includes(name) ? {digests:[],book:{}} : []})
    })};
  }, [dark, sample.built_at]);
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/*', r => {
    const req = r.request(), url = new URL(req.url()), file = url.pathname;
    calls.push(file);
    if (url.origin === 'https://desk.invalid') {
      if (file === '/') return r.fulfill({contentType:'text/html', body:html});
      if (file === '/api/history/read') {
        privateReads.push([url.searchParams.get('id'),req.headers().authorization]);
        return r.fulfill({json:url.search ? data : {version:1,series:[meta]}});
      }
      if (['/app.js','/style.css','/nextdays.js','/attention.js','/chart-data.js','/nextdays-history.js','/history-chart.js'].includes(file) ||
          file.endsWith('/lightweight-charts.standalone.production.js')) return r.fulfill({path:path.join(site,file)});
    }
    if (url.origin === 'https://raw.githubusercontent.com') {
      assert(!req.headers().authorization && !req.headers().referer && !req.headers().cookie && !url.searchParams.has('k'));
      if (file.endsWith('/nextdays-data/nextdays.json')) return r.fulfill({json:edition});
      const match = file.match(/\/nextdays-data\/events_history\/([A-Z0-9_]+)\.json$/);
      if (match && Object.hasOwn(files,match[1])) return r.fulfill({json:files[match[1]]});
    }
    return r.fulfill({status:404});
  });
  const visit = async shared => {
    await page.goto('https://desk.invalid/' + (shared ? '?view=all&k=fixture' : ''));
    await page.waitForSelector('.nd-lead');
  };
  const fits = async name => {
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'sideways scroll at ' + width);
    const clips = await page.$$eval('.nd-sheet,.nd-sheet table,.nd-sheet td,.nd-sheet th,.nd-sheet button,.nd-sheet select,.history-chart',
      nodes => nodes.filter(n => n.scrollWidth > n.clientWidth+1).map(n => [n.className,n.textContent.slice(0,50)]));
    assert.deepEqual(clips, [], name + ' clipped at ' + width);
    if (out) await page.screenshot({path:path.join(out,'nd_' + name + '_' + width + (dark ? '_dark' : '') + '.png')});
  };
  const cpi = page.locator('.nd-event[data-id^="US_CPI/"]'), sheet = page.locator('.nd-sheet'), chart = page.locator('.history-chart');
  const dates = sheet.locator('.nd-release'), dateLinks = dates.locator('th button');
  const close = async () => {
    await sheet.locator('.tc-heading button').click();
    await page.waitForFunction(() => !history.state?.deskRelease);
  };
  await visit(false);
  assert(!calls.some(f => /history/.test(f)), 'no history reads until a tap');
  await page.click('button:text-is("5 days")');
  await page.click('button:text-is("By critical level")');
  await page.click('.nd-chips button:text-is("US")');
  await cpi.locator('h3 button').click();
  await sheet.locator('.nd-summary').waitFor();
  assert.equal(await sheet.locator('select').inputValue(), 'AUDUSD');
  assert.match(await sheet.innerText(), /5 releases since Jul 2016.*AUD\/USD moved 0.50%.*1.00x.*2 of 5/);
  assert.match(await sheet.innerText(), /Above consensus \(2\).*few cases/);
  assert.match(await sheet.innerText(), /Day 1 only/);
  assert.equal(await sheet.locator('.warn:text-is("Prior additions unavailable.")').count(),1);
  assert.match(await sheet.innerText(), /Check print.*Same day as US payrolls/);
  assert.match(await sheet.innerText(), /One month missing/);
  assert.doesNotMatch(await sheet.innerText(), /undefined|NaN|null|Invalid|\b(signal|edge)\b/i);
  if (width === 390) assert.equal((await sheet.boundingBox()).height,844);
  else assert((await sheet.boundingBox()).width < width);
  await fits('sheet');
  assert.equal(await dates.count(), 5);
  assert.match(await sheet.locator('.nd-coming').innerText(), /Calendar consensus 0.3%/);
  assert.equal(await dateLinks.first().innerText(), '9 Dec 2026');
  assert.match(await dates.first().innerText(), /21:30/);
  await dates.first().locator('.nd-size').click();
  assert.match(await sheet.locator('.nd-extra').innerText(), /Previous 0\.1%[\s\S]*\+39\.79%[\s\S]*24 trading hours[\s\S]*18%/);
  await fits('windows');
  const sort = async key => sheet.locator('.nd-dates > thead').getByText(key, {exact:true}).click();
  await sort('Size');
  assert.equal(await dateLinks.first().innerText(),'11 May 2026');
  await sort('Surprise');
  assert.equal(await dateLinks.first().innerText(),'10 Sept 2025');
  await sort('Surprise');
  assert.equal(await dateLinks.first().innerText(),'9 Dec 2026');
  assert.equal(await dateLinks.last().innerText(),'1 Jul 2016', 'missing surprises sort last both ways');
  await sort('Date');
  await sort('Date');
  assert.equal(await dateLinks.first().innerText(),'1 Jul 2016');
  await sort('Date');
  assert.match(await sheet.locator('.nd-dates tbody tr').first().innerText(), /Coming/);
  assert.deepEqual(await sheet.locator('[aria-label="Releases"] small').allTextContents(), ['Day 1 median 1.00x','Day 1 median 0.65x']);
  await sheet.getByText('No other big release', {exact:false}).first().click();
  assert.equal(await dates.count(),4);
  assert.match(await sheet.innerText(), /4 releases since Jul 2016/);
  await sheet.locator('button:text-matches("^All releases")').click();
  for (const [label,count] of [['2Y',3],['5Y',4],['10Y',4],['All',5]]) {
    await sheet.locator('button:text-is("' + label + '")').click();
    assert.equal(await dates.count(),count);
  }
  assert.equal(privateReads.length,0);
  await dateLinks.first().click();
  await chart.locator('[data-state=ready]').waitFor();
  assert.deepEqual(privateReads, [[null,'Bearer fixture'],[id,'Bearer fixture']]);
  assert.equal(await chart.locator('.tc-quote time').getAttribute('datetime'),'2026-12-09');
  assert.equal(await chart.locator('[data-end]').getAttribute('data-start'),'2026-12-08');
  await fits('chart');
  await page.goBack();
  await chart.waitFor({state:'detached'});
  assert(await sheet.isVisible());
  await dateLinks.nth(1).click();
  await sheet.getByText('No daily chart for this date').waitFor();
  assert.equal(await chart.count(), 0, 'never open a nearby bar');
  await page.goBack();
  await sheet.waitFor({state:'detached'});
  assert.deepEqual(await page.locator('.nd-bar-top .active,.nd-chips .active').allTextContents(), ['5 days','By critical level','US']);
  await cpi.locator('.nd-market').nth(1).locator('ul').click();
  assert.equal(await sheet.locator('select').inputValue(), 'US2Y');
  assert.match(await sheet.innerText(), /No daily chart for this market/);
  assert.match(await sheet.innerText(), /−12.3bp/);
  assert.doesNotMatch(await sheet.innerText(), /Day 1 only|Waiting for closes/);
  await sheet.locator('select').selectOption('EURUSD');
  assert.match(await sheet.innerText(), /No day 1 sizes/);
  assert.match(await sheet.innerText(), /Waiting for closes/);
  await close();
  await page.locator('.nd-fold summary').first().click();
  await page.locator('.nd-fold button:text-is("Fed minutes")').click();
  await sheet.locator('.nd-summary').waitFor();
  assert.match(await sheet.innerText(), /No consensus on record/);
  assert.equal(await page.locator('.nd-fold li:has-text("Untested release") button').count(),0);
  await fits('no_consensus');
  await sheet.locator('[aria-label="Releases"] button').last().click();
  assert.match(await sheet.locator('.nd-summary').innerText(), /Every day 1 window/);
  assert.equal(await dates.count(),0);
  assert.doesNotMatch(await sheet.innerText(),/Select a date/);
  await close();
  await page.click('.nd-event[data-id^="US_FOMC/"] .nd-past');
  assert.match(await sheet.locator('.nd-coming').innerText(), /2.5% \(\+25bp expected\)/);
  assert.match(await dates.first().innerText(), /\+25bp[\s\S]*\+50bp[\s\S]*−25bp/);
  assert.equal(await dateLinks.first().innerText(), '10 Dec 2026');
  assert.match(await dates.first().innerText(), /03:00/);
  await dateLinks.first().click();
  await chart.locator('[data-state=ready]').waitFor();
  assert.equal(await chart.locator('.tc-quote time').getAttribute('datetime'),'2026-12-09', 'timestamp in Singapore, chart on the market session');
  await page.goBack();
  await chart.waitFor({state:'detached'});
  await close();
  await page.click('.nd-chips button:text-is("All countries")');
  await page.click('.nd-fold button:text-is("OPEC meeting")');
  assert.equal(await dateLinks.first().innerText(),'9 Dec 2026');
  assert.match(await dates.first().innerText(), /Meeting date/);
  assert.match(await sheet.locator('.nd-coming').innerText(), /28 Dec, meeting date only/);
  assert.doesNotMatch(await dates.first().innerText(), /\d\d:\d\d/);
  assert.match(await sheet.innerText(), /Day only\. Announcement time unavailable\./);
  await close();
  await page.click('.nd-event[data-id^="JP_BOJ/"] .nd-past');
  await sheet.getByText(/Past releases unavailable/).waitFor();
  await close();
  const reads = privateReads.length;
  await visit(true);
  await cpi.locator('.nd-past').click();
  await sheet.getByText(/The chart needs the desk login/).waitFor();
  assert.equal(await dateLinks.count(),0);
  assert.equal(privateReads.length,reads);
  await fits('share');
  await page.keyboard.press('Escape');
  await sheet.waitFor({state:'detached'});
  const dir = path.join(site,'..','nextdays'), types = JSON.parse(readFileSync(path.join(dir,'study.json'))).types;
  const kinds = ['US_CPI','US_NFP','US_FOMC','JP_BOJ','KR_CPI','US_CHAIR','US_CLAIMS','SG_MAS','OPEC'];
  files = Object.fromEntries(kinds.map(k => [k,JSON.parse(readFileSync(path.join(dir,'history',k+'.json')))]));
  edition = {...sample, events:kinds.map(id => ({...types[id],id,utc:sample.events[0].utc}))};
  await visit(false);
  await checkPublished(page, files, close);
  assert.deepEqual(errors,[]);
  await page.close();
}
(async () => {
  const browser = await chromium.launch();
  await Promise.all([[1280, false], [390, false], [320, true]].map(([w, dark]) => run(browser, w, dark)));
  await Promise.all([390,1280].flatMap(w => [false,true].map(dark => historyCheck(browser,w,dark))));
  await browser.close();
  console.log('ok');
})().catch(e => { console.error(e); process.exit(1); });
