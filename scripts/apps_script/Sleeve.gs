// Macro Desk: loads the three-month MACRO sleeve ("durable" trades, M01, M02, ...) into the dashboard.
// The Sunday sleeve task writes a new `macro_sleeve_current` text file to the pipeline folder each week. Every hour this
// reads the newest copy, turns each card under OPEN AND PENDING and CLOSED into a row and sends them to the dashboard,
// where they show in the Fable Trades tab as class "macro", outside the daily book's totals.
// It sends only when the newest file changed (script property SLEEVE_SEEN), and uses the TOKEN constant in Code.gs and
// only Drive and UrlFetch, which Code.gs already uses, so it asks for no new permission.
// Setup: add this file to the same Apps Script project as Code.gs, then run `setupSleeve` once.

const SLV_FOLDER = '1LLeuELL8CLpWmtcywt2DiCpJVopNgyqm';
const SLV_RPC = 'https://diiwqbxyhtgvozhncoef.supabase.co/rest/v1/rpc/dash_sleeve_upsert';
const SLV_KEY = 'sb_publishable_brk4QefQ4bHXdKY1lNBbbA_5LR2AsAr'; // the site's public key (site/config.js)

// Trend-universe asset -> the Yahoo symbol the hourly marker reads (supabase/functions/_shared/trend.ts). An asset with
// no Yahoo series (EUR10Y_AAA, JGB10Y, UST2Y) keeps no proxy and shows the sleeve's own weekly mark instead.
const SLV_YAHOO = {
  USDJPY: 'JPY=X', EURUSD: 'EURUSD=X', GBPUSD: 'GBPUSD=X', AUDUSD: 'AUDUSD=X', NZDUSD: 'NZDUSD=X', USDCAD: 'CAD=X',
  USDCHF: 'CHF=X', USDCNH: 'CNH=X', USDKRW: 'KRW=X', USDINR: 'INR=X', USDSGD: 'SGD=X', USDTWD: 'TWD=X', USDIDR: 'IDR=X',
  EURJPY: 'EURJPY=X', AUDJPY: 'AUDJPY=X', UST5Y: '^FVX', UST10Y: '^TNX', UST30Y: '^TYX',
  WTI: 'USO', BRENT: 'BNO', NATGAS: 'UNG', GOLD: 'GLD', SILVER: 'SLV', COPPER: 'CPER',
  SPX: '^GSPC', NDX: '^NDX', SX5E: '^STOXX50E', NKY: '^N225', HSI: '^HSI', HSCEI: '^HSCE', KOSPI: '^KS11',
  TWSE: '^TWII', AS51: '^AXJO', NIFTY: '^NSEI', CSI300: '000300.SS',
};

function slvNum_(s) {
  const m = String(s == null ? '' : s).replace(/[−–]/g, '-').replace(/,/g, '').match(/[-+]?\d*\.?\d+/);
  return m ? Number(m[0]) : null;
}

// A level only when the field starts with a number ("4.792 (limit)"); "Mon 7 Dec close" is a fill rule, not a level.
function slvLevel_(s) {
  return /^\s*[-+−]?\d/.test(String(s == null ? '' : s)) ? slvNum_(s) : null;
}

function slvStatus_(s) {
  const w = String(s || '').trim().toLowerCase().split(/\s+/);
  if (w[0] === 'open' || w[0] === 'pending' || w[0] === 'void') return w[0];
  if (w[0] !== 'closed') return w[0] || null;
  const why = (w[1] || '').replace(/[^a-z]/g, '');
  if (why === 'stop' || why === 'target') return 'closed-' + why;
  if (why === 'expiry' || why === 'expired' || why === 'time') return 'closed-time';
  if (why.indexOf('view') === 0) return 'closed-view';
  return 'closed-' + (why || 'view');
}

function slvAssetClass_(a) {
  if (/^[A-Z]{6}$/.test(a)) return 'FX';
  if (/\d+Y/.test(a)) return 'rates';
  if (/^(WTI|BRENT|NATGAS|GOLD|SILVER|COPPER)$/.test(a)) return 'commodities';
  return 'equities';
}

// The cards in one sleeve file, as rows for dash_sleeve_upsert. Pure: no Apps Script calls, tested in node.
function parseSleeve_(text) {
  const lines = String(text).replace(/\r/g, '').split('\n').map(function (l) { return l.replace(/\s+$/, ''); });
  const cards = [];
  let section = '', card = null;
  const FIELDS = { RATIONALE: 'rationale', THESIS: 'thesis', PRICED: 'priced', CATALYST: 'catalyst', SIGNPOSTS: 'signposts', REVIEW: 'review', 'AGAINST DAILY': 'against_daily', WHY: 'why' };
  lines.forEach(function (l) {
    if (/^OPEN AND PENDING\b/.test(l)) { section = 'book'; card = null; return; }
    if (/^CLOSED\b/.test(l)) { section = 'book'; card = null; return; }
    if (/^[A-Z][A-Z ]{3,}$/.test(l) || /^(GEMINI THEMES|TESTED|LOG|SCORECARD|REGIME TABLE)\b/.test(l)) { section = ''; card = null; return; }
    if (section !== 'book') return;
    // "pending limit" (a pullback entry, 6 Dec 2026) is pending: before this fix the header was not seen and the next
    // cards' META and THESIS lines overwrote the card above them (M04 took M06's HSI levels and thesis).
    const h = l.match(/^(M\d{2,})\s+(.+?)\s+·\s+(open|pending(?:\s+limit)?|void|closed\b.*)$/i);
    if (h) {
      const title = h[2].trim();
      const dirs = title.match(/\b(long|short)\b/gi) || [];
      card = { pid: h[1], title: title, header_status: h[3], direction: dirs.length ? (dirs[dirs.length - 1].toLowerCase() === 'long' ? 1 : -1) : null, text: {} };
      cards.push(card);
      return;
    }
    if (!card) return;
    const f = l.match(/^(META|RATIONALE|THESIS|PRICED|CATALYST|SIGNPOSTS|REVIEW|AGAINST DAILY|WHY):\s*(.*)$/);
    if (!f) return;
    if (f[1] === 'META' && card.meta != null) return; // never let a second META line overwrite the card's own
    if (f[1] === 'META') card.meta = f[2]; else card.text[FIELDS[f[1]]] = f[2];
  });
  return cards.map(function (c) {
    const kv = {}, parts = String(c.meta || '').split(/\s+·\s+/);
    parts.slice(1).forEach(function (p) {
      const m = p.match(/^(\S+)\s+(.*)$/);
      if (m && !(m[1] in kv)) kv[m[1]] = m[2].trim();
    });
    const val = function (k) { const v = kv[k]; return v == null || v === '-' ? null : v; };
    const status = slvStatus_(parts[0] || c.header_status);
    const asset = val('proxy');
    const mark = val('mark'), res = val('R');
    const markAt = (mark || res || '').match(/at (\d{4}-\d{2}-\d{2})/);
    const exit = status && status.indexOf('closed-') === 0 ? status.slice(7) : null;
    return {
      pid: c.pid, title: c.title, status: status, direction: c.direction,
      asset_class: asset ? slvAssetClass_(asset) : null,
      proxy: asset && (status === 'open' || status === 'pending') ? (SLV_YAHOO[asset] || null) : null,
      opened: val('opened'), filled: val('filled'), closed: val('closed'),
      ref: slvNum_(val('ref')), entry: slvLevel_(val('entry')), stop: slvNum_(val('stop')), target: slvNum_(val('target')),
      rr: slvNum_(val('rr')), p: slvNum_(val('p')), p0: slvNum_(val('p0')), ev: slvNum_(val('ev')),
      result_r: exit ? slvNum_(res) : null, exit_reason: exit,
      review: c.text.review || null,
      // R66 (7 Dec 2026): the one-line RATIONALE leads the thesis so the Trades row shows it; older cards keep THESIS.
      thesis: c.text.rationale ? c.text.rationale + (c.text.thesis ? ' — ' + c.text.thesis : '') : (c.text.thesis || null), invalidation: c.text.signposts || null,
      mark_r: status === 'open' ? slvNum_(mark) : null, mark_d: status === 'open' && markAt ? markAt[1] : null,
      meta: {
        sleeve: true, asset: asset, horizon: val('horizon'), trend: val('trend'), rr_text: val('rr'), ev_text: val('ev'),
        mark: mark, result: res, catalyst: c.text.catalyst || null, priced: c.text.priced || null,
        against_daily: c.text.against_daily || null, why: c.text.why || null, rationale: c.text.rationale || null,
      },
    };
  });
}

function slvSend_(text) {
  const cards = parseSleeve_(text);
  if (!cards.length) return true;
  const r = UrlFetchApp.fetch(SLV_RPC, {
    method: 'post', contentType: 'application/json', muteHttpExceptions: true,
    headers: { apikey: SLV_KEY, Authorization: 'Bearer ' + SLV_KEY },
    payload: JSON.stringify({ p_token: TOKEN, p_cards: cards }),
  });
  if (r.getResponseCode() !== 200) console.log('sleeve upsert ' + r.getResponseCode() + ' ' + r.getContentText().slice(0, 300));
  return r.getResponseCode() === 200;
}

// First run: every weekly copy, oldest first, so a card that has since closed keeps the thesis and signposts its
// open weeks printed. After that: only the newest copy, and only when it changed.
function syncSleeve() {
  const it = DriveApp.getFolderById(SLV_FOLDER).getFilesByName('macro_sleeve_current');
  const files = [];
  while (it.hasNext()) files.push(it.next());
  if (!files.length) return;
  files.sort(function (a, b) { return a.getLastUpdated().getTime() - b.getLastUpdated().getTime(); });
  const props = PropertiesService.getScriptProperties();
  const newest = files[files.length - 1];
  const seen = newest.getId() + '|' + newest.getLastUpdated().getTime();
  const last = props.getProperty('SLEEVE_SEEN');
  if (last === seen) return;
  const todo = last ? [newest] : files;
  for (let i = 0; i < todo.length; i++) if (!slvSend_(todo[i].getBlob().getDataAsString('UTF-8'))) return;
  props.setProperty('SLEEVE_SEEN', seen);
}

// Run once by hand after a parser fix: sends the newest copy again (the upsert is idempotent).
function resendSleeve() {
  const it = DriveApp.getFolderById(SLV_FOLDER).getFilesByName('macro_sleeve_current');
  let newest = null;
  while (it.hasNext()) { const f = it.next(); if (!newest || f.getLastUpdated() > newest.getLastUpdated()) newest = f; }
  if (newest) console.log('resend ' + slvSend_(newest.getBlob().getDataAsString('UTF-8')));
}

function setupSleeve() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'syncSleeve') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('syncSleeve').timeBased().everyHours(1).create();
  syncSleeve();
}

if (typeof module !== 'undefined') module.exports = { parseSleeve_: parseSleeve_ };
