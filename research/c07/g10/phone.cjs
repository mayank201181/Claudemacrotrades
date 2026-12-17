// Node 24 with Playwright and Chromium installed. From the repo root run
// node research/c07/g10/phone.cjs [existing screenshot directory]
// Every response is synthetic and intercepted before a network request.
const { chromium } = require('playwright');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const seed = '20261217';
const now = Date.parse(seed.replace(/(....)(..)(..)/, '$1-$2-$3'));
const stamp = i => new Date(now + i * 86400000).toISOString();
const day = i => stamp(i).slice(0, 10);
const sources = { youtube: ['opus', 'gemini'], podcast: ['opus', 'gemini'], grok: ['grokbot', 'chatgpt', 'crowding'],
  substack: ['gemini', 'chatgpt'] };
const questions = [{ qid: 'Q', opened: day(-10), closed: day(-1), first_arrow: day(-9), resolves: day(-1), status: 'resolved',
  model: 'fable', verdict_early: 'HIT', verdict_lead2: 'MISS', verdict: 'HIT', outcome: 'NO' }];
const trades = [{ model: 'fable', pid: 'X', proxy: 'X', tclass: 'tactical', status: 'open', opened: day(-10), filled: day(-9),
  live: { as_of: stamp(0), r: 1, daily_close_d: day(-1), daily_r: 0 } }];
const calls = Array.from({ length: 4 }, (_, i) => ({ d: day(-120 + i * 8), ref_d: day(-119 + i * 8), counted10: true,
  counted42: true, dir: 1, series: 'X', tier: 'market', z10: 1, z42: -1, contrarian: true, retro: i === 1 }));
const leaders = [{ voice: 'voice', name: 'Example', calls: 4, n10: 4, n42: 4, hit10: 4, hit42: 0, trend_n10: 4,
  trend_hit10: 0, clusters10: 4, clusters42: 4, retro: 1 }];
const rules = [{ rid: 'R85', title: 'Example rule', scope: 'both', decided_at: stamp(-5), status: 'in_force',
  revert_if: JSON.parse(fs.readFileSync('supabase/rules/R85_judgment_trading.sql', 'utf8').match(/\$j\$(\{.*?\})\$j\$/s)[1]).revert_if }];
const records = { dash_index: { digests: ['fable', 'opus'].map(model => ({ model, d: day(0) })) },
  dash_digest: { model: 'fable', d: day(0), parsed_at: stamp(0), sixty: ['Example'] }, dash_questions: { questions },
  dash_trades: { trades }, dash_voice: calls, dash_voices: { leaders, coverage: { last_bar: day(-1) }, scope: 'all' },
  dash_review: { rules } };
async function exercise(browser) {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const errors = [];
  page.on('pageerror', err => errors.push(String(err)));
  await page.clock.install({ time: new Date(now) });
  await page.addInitScript(({ records, sources, d, at }) => {
    const rpc = async (fn, args) => {
      const list = sources[args?.p_family];
      const data = fn === 'dash_feed_index' ? [{ d, sources: list }] : fn === 'dash_feed' ? list.map(source =>
        ({ d, source, sent_at: at, parsed_at: at, sections: [{ title: 'Example', html: '' }] })) :
        fn === 'dash_trades' ? { trades: records.dash_trades.trades.map(t => ({ ...t, model: args.p_model })) } : records[fn];
      return { data };
    };
    window.DASH_CONFIG = {};
    window.supabase = { createClient: () => ({ rpc, auth: { getSession: async () => ({ data: { session: {} } }), onAuthStateChange() {} } }) };
  }, { records, sources, d: day(0), at: stamp(0) });
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    const name = url.pathname === '/' ? 'index.html' : url.pathname.slice(1);
    if (url.hostname !== 'offline.invalid' || !['index.html', 'app.js', 'ytd.js', 'style.css'].includes(name)) return route.abort();
    return route.fulfill({ path: 'site/' + name });
  });
  await page.goto('https://offline.invalid/');
  for (const tab of ['themes', ...Object.keys(sources), 'questions', 'trades', 'voices', 'review']) {
    await page.locator('[data-tab="' + tab + '"]').click();
    let selector = ({ themes: '#digestMeta .edition', questions: '#scoresBody .dgrid .card', trades: '.open-coverage',
      voices: '#vd-voice > .small', review: '.rule-evidence' })[tab] || '#feedMeta .edition';
    if (tab === 'voices') await page.locator('[data-voice=voice]').click();
    if (tab === 'trades' || tab === 'review') await page.locator(selector + ' > summary').click();
    if (tab === 'review') await page.locator('[data-check-rule]').click();
    await page.locator(selector).first().waitFor();
    await page.locator(selector).first().scrollIntoViewIfNeeded();
    if (tab === 'voices') {
      for (const share of [1, .5, 0]) {
        const bounds = await page.locator(selector).first().evaluate((card, fraction) => {
          const lane = card.closest('.tablewrap');
          lane.scrollLeft = fraction * (lane.scrollWidth - lane.clientWidth);
          const { left, right } = card.getBoundingClientRect();
          return [left, right];
        }, share);
        assert.ok(bounds[0] >= 0 && bounds[1] <= 390);
      }
    }
    const widths = await page.evaluate(s => [document.documentElement.scrollWidth, ...[...document.querySelectorAll(s)].map(x => x.scrollWidth)], selector);
    assert.ok(widths.every(x => x <= 390), tab + ' · ' + widths.join(', '));
    if (process.argv[2]) await page.screenshot({ path: process.argv[2] + '/' + tab + '.png' });
    console.log('PASS', tab, '· viewport and component widths', widths);
  }
  assert.deepEqual(errors, []);
}
chromium.launch().then(async browser => { try { await exercise(browser); } finally { await browser.close(); } });
