// A64 private store. Each immutable gzip is addressed by instrument + SHA-256.
// The only mutable key is the metadata index, published *last* with an ETag guard.
import {validAccuracy,validReport} from './history-accuracy.mjs';
import {createHash} from 'node:crypto';
import {gunzipSync} from 'node:zlib';
import {get, put, list, del} from '@vercel/blob';

const root = 'history/v1/';
const indexPath = root + 'index.gz';
const objects = root + 'series/';
const receiptPath = run => root + 'receipts/' + run + '.gz';
const seriesPath = (id, hash) => objects + id + '/' + hash + '.gz';
const options = {access:'private', addRandomSuffix:false, contentType:'application/gzip'};
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
export const LIMIT = 1_499_999;
export const isId = id => typeof id === 'string' && /^[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,95}$/.test(id);
export const isSha = hash => typeof hash === 'string' && /^[a-f0-9]{64}$/.test(hash);
export const isRun = run => typeof run === 'string' && /^\d{1,24}-\d{1,10}$/.test(run);
const forward = id => /^FWD_[A-Z]{6}_(?:1W|2W|1M|3M|6M|1Y)_[BOT]$/.test(id);
const nat = n => Number.isSafeInteger(n) && n >= 0;
const day = d => typeof d === 'string' && /^\d{4}-\d\d-\d\d$/.test(d)
  && Number.isFinite(Date.parse(d)) && new Date(d).toISOString().slice(0,10) === d;
const instant = t => typeof t === 'string'
  && /^\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d{1,6})?)?(?:Z|\+00:00)$/.test(t)
  && Number.isFinite(Date.parse(t));
const record = x => x !== null && typeof x === 'object' && !Array.isArray(x);
const exact = (obj, keys) => record(obj) && Object.keys(obj).length === keys.length
  && keys.every(k => Object.hasOwn(obj,k));

export class InvalidHistory extends Error {}
export class HistoryConflict extends Error {}
function check(ok) { if (!ok) throw new InvalidHistory(); }
function unpack(bytes) {
  check(bytes.length > 0 && bytes.length <= LIMIT);
  try { return JSON.parse(gunzipSync(bytes, {maxOutputLength: 12_000_000})); }
  catch { throw new InvalidHistory(); }
}

export function validateSeries(bytes, id) {
  const data = unpack(bytes);
  const points = forward(id);
  check(!id.startsWith("FWD_") || points);
  const keys = ['id','d','o','h','l','c','rolls'];
  if (points) keys.push('spot');
  check(isId(id) && exact(data, keys) && id === data.id);
  const {d,o,h,l,c,rolls} = data;
  check([d,o,h,l,c,rolls].every(Array.isArray) && d.length > 0
    && [o,h,l,c].every(a => a.length === d.length));
  for (let i=0; i<d.length; ++i) {
    check(day(d[i]) && (!i || d[i-1] < d[i]) && Number.isFinite(c[i]));
    const range = [o[i],h[i],l[i]];
    check(range.every(v => v === null) || (range.every(Number.isFinite)
      && l[i] <= Math.min(o[i],c[i]) && h[i] >= Math.max(o[i],c[i])));
  }
  if (points) check(Array.isArray(data.spot) && data.spot.length === d.length
    && data.spot.every(x => x === null || (Number.isFinite(x) && x > 0)));
  const dates = new Set(d);
  check(rolls.every((r,i) => dates.has(r) && (!i || rolls[i-1] < r)));
  return data;
}

// Only direct, public publisher links are permitted. Check decoded query field
// names against the public series selectors. Never accept an arbitrary signed
// download URL, redirect parameter, account detail or temporary credential.
const publishers = new Set((
  'finance.yahoo.com finance.yahoo.co.jp query1.finance.yahoo.com www.investing.com api.investing.com '
  + 'www.tpex.org.tw www.csindex.com.cn www.hkgb.gov.hk a2a.bancaditalia.it '
  + 'www.chinamoney.com.cn www.chinamoney.org.cn english.chinamoney.com.cn '
  + 'www.snb.ch www.mas.gov.sg www.bnm.gov.my www.bundesbank.de www.hkma.gov.hk '
  + 'www.sii.cl www.datos.gov.co data.norges-bank.no www.norges-bank.no '
  + 'www.dukascopy.com www.dukascopy.bank freeserv.dukascopy.com fred.stlouisfed.org www.federalreserve.gov '
  + 'stooq.com stooq.pl www.cboe.com cdn.cboe.com www.eia.gov www.westmetall.com '
  + 'www.dtcc.com pddata.dtcc.com www.mnb.hu www.mof.go.jp home.treasury.gov '
  + 'www.bankofengland.co.uk data.ecb.europa.eu data-api.ecb.europa.eu '
  + 'api.statistiken.bundesbank.de www.bundesbank.de www.rba.gov.au www.asx.com.au '
  + 'www.riksbank.se api.riksbank.se www.bankofcanada.ca data.snb.ch '
  + 'yield.chinabond.com.cn asianbondsonline.adb.org data.bnm.gov.my '
  + 'www.rbnz.govt.nz rbnz.govt.nz api.bcb.gov.br dadosabertos.bcb.gov.br '
  + 'eservices.mas.gov.sg markets.newyorkfed.org www.newyorkfed.org app.bot.or.th github.com'
).split(' '));
const selectors = new Set((
  'id s i d1 d2 n f action field year type format formato lang language reportid '
  + 'start_date fromdate dimsel locale nametype startperiod endperiod economy '
  + 'seriescodes searchtext csv.x datefrom dateto csvf usingcodes travel levels xnotes nodes '
  + 'sectionrequired hidenums extrainfo title bg path instrument offer_side interval '
  + 'time_direction limit splits stocks jsonp range'
).split(' '));
function publicSource(link) {
  if (link === '') return true;
  // Permit the exact public series pages, never arbitrary paths or query parameters.
  if (link === 'https://finance.naver.com/sise/sise_index.naver?code=KPI200' ||
      link === 'https://frames.pse.com.ph/compositeSector' ||
      link === 'https://www.hsi.com.hk/api/wsit-hsi-ddoc-ea-public-website-proxy/v1/product-data/pub/' +
               'indexes/metadata/v2?data=valueHistoryPub&language=en-hk&indexCodes=02083.00') return true;
  try {
    if (!/^https:\/\/[a-z0-9.-]+(?:[/?]|$)/i.test(link) || /[\s\\#]/.test(link)) return false;
    const u = new URL(link);
    if (!publishers.has(u.hostname) || u.protocol !== 'https:' || u.username || u.password || u.port) return false;
    const path = decodeURIComponent(u.pathname);
    if (u.hostname === 'github.com' && !path.startsWith('/mayank201181/Claudemacrotrades/')) return false;
    if (/[?&=;@#\\%\x00-\x1f]/.test(path.replace(/=[XF](?=\/|$)/i,''))) return false;
    for (const [key,value] of u.searchParams) {
      const csi = u.hostname === 'www.csindex.com.cn' &&
        u.pathname === '/csindex-home/perf/index-perf' && ['indexCode','startDate','endDate'].includes(key)
        && (key === 'indexCode' ? value === '000300' : /^\d{8}$/.test(value));
      if ((!csi && !selectors.has(key.toLowerCase())) || !/^[a-zA-Z0-9_(),.\/ ^+-]{0,160}$/.test(value)) return false;
    }
    return true;
  } catch { return false; }
}

// Only scalar metadata and the next scheduled session times can enter the index.
// Reject unexpected keys even when the caller has a valid workflow identity.
const strings = ('id name aliases asset_class sub_class region unit bar_type source symbol second '
  + 'convention calendar roll_note licence first last splice checked status sha256 expected prefix '
  + 'source_url source_note second_source_url second_source_note prefix_url prefix_note primary_first prefix_last').split(' ');
const fields = [...strings,'rows','stale','bytes','next'];
// The original index stays readable while the next job is rolling out.
// Accept a complete release schedule only. Restrict counters to integers,
// with one calendar allowance per future session and no series payloads.
const timedFields = [...fields,'cadence','raw_lag','normal_lag','allowances'];
const printFeeds = new Set(['DTCC FX ATM estimate','DTCC SDR 5Y median',
  'DTCC public CFTC Part 43','DTCC CFTC FX forward prints','Taipei Exchange (TPEx)']);
const statusCodes = ['ok','failed','mismatch','unavailable'];
const failureCodes = new Set((
  'http_400 http_401 http_403 http_404 http_408 http_409 http_410 http_425 http_429 http_451 '
  + 'http_500 http_502 http_503 http_504 http_other timeout network invalid_data blocked cooldown '
  + 'unavailable empty no_prints below_depth resume encode stage other'
).split(' '));
// Date-only custody records are optional on release-aware indices. Exactly
// one disposition per session avoids contradictory show/hide decisions.
const reasons = new Set(['level','range','bounds','jump','invalid']);
const origins = new Set(['chart','bi5','stored','derived']);
const actions = new Set(['quarantine','verified_bi5','verified_yahoo','verified_cross',
  'verified_chart','kept_verified']);
function validateQuarantine(events) {
  check(Array.isArray(events) && events.length <= 4096);
  const dates = new Set();
  for (const row of events) {
    check(exact(row,['date','reason','action','source']) && day(row.date) && !dates.has(row.date)
      && reasons.has(row.reason) && origins.has(row.source) && actions.has(row.action));
    dates.add(row.date);
  }
}
function validateRelease(item, generated) {
  const {release:r, next, cadence, source, normal_lag:normal} = item;
  const monthly = cadence === 'monthly' && source === 'SNB';
  const sameDay = item.id === 'SELIC' && source === 'BCB';
  // BoE's 4 January catch-up delivers eight UK sessions in one release.
  const boe = source === 'Bank of England' && cadence === 'daily';
  const paused = boe && r?.due === '2026-12-17' && item.expected >= '2026-12-18'
    && item.expected <= '2026-12-31';
  check(monthly || (cadence === 'daily' && (normal > 0 || sameDay)));
  check(exact(r,['due','lag','at']) && day(r.due) && r.due <= item.expected
    && nat(r.lag) && r.lag <= (monthly ? 31 : paused ? 8 : sameDay ? 1 : normal)
    && (r.lag === 0) === (r.due === item.expected)
    && Array.isArray(r.at) && next.length && r.at.length <= next.length + 1);
  let previous = Date.parse(generated), advance = 0;
  for (const event of r.at) {
    check(Array.isArray(event) && event.length === 2);
    const [stamp, sessions] = event;
    check(instant(stamp) && Date.parse(stamp) > previous && Date.parse(stamp) <= Date.parse(next.at(-1))
      && nat(sessions) && sessions > advance && sessions <= r.lag + next.length
      && (monthly || sessions === advance + (boe && stamp === '2027-01-04T12:00:00Z' ? 8 : 1)));
    previous = Date.parse(stamp);
    advance = sessions;
  }
}
function validateClock(item, generated) {
  const {cadence,raw_lag:raw,normal_lag:normal,allowances,next,status,source} = item;
  const reason = Object.hasOwn(item,'failure_code');
  if (reason) check(['blocked','failed','unavailable'].includes(status) && failureCodes.has(item.failure_code));
  const keys = reason ? [...timedFields,'failure_code'] : [...timedFields];
  if (Object.hasOwn(item,'release')) {
    keys.push('release');
    validateRelease(item,generated);
  }
  if (Object.hasOwn(item,'quarantine')) {
    validateQuarantine(item.quarantine);
    keys.push('quarantine');
  }
  check(exact(item,keys) && ['daily','weekly','monthly','print','archive'].includes(cadence));
  const limit = {print:0,archive:0,daily:2,weekly:8,monthly:source === 'Bank of Italy' ? 40 : 31}[cadence];
  const allowed = n => nat(n) && n <= limit;
  check(nat(raw) && raw <= 100000 && (item.rows || raw === 0) && allowed(normal)
    && Array.isArray(allowances) && allowances.length === next.length
    && allowances.every((n,i) => allowed(n) && (cadence === 'daily' ? n === normal :
      n <= (i ? allowances[i-1] : normal) + 1)));
  check((cadence === 'print') === printFeeds.has(source));
  check((cadence === 'weekly') === (source === 'EIA'));
  check((cadence === 'monthly') === (source === 'SNB' || source === 'Bank of Italy'));
  check(cadence !== 'archive' || (next.length === 0 && /^FWD_[A-Z]{6}_.*_B$/.test(item.id)));
  check(item.stale === (cadence === 'print' ? 0 : Math.max(0,raw-(item.release?.lag ?? normal))));
  // A permanent exclusion is metadata only. A live outage (including
  // NZON's 403) must still be counted and cannot opt out via this status.
  if (status === 'source_blocked' || source === 'No active feed') {
    check(status === 'source_blocked' && source === 'No active feed' && !reason
      && cadence === 'daily' && normal === 0 && !item.rows && !item.checked && !item.second
      && !item.prefix && !item.prefix_last && !item.primary_first && !item.second_source_url && !item.prefix_url
      && /^\d+$/.test(item.symbol) && item.aliases.split(/\s+/).includes(item.symbol)
      && (item.asset_class === 'Rates' && item.sub_class === 'Government' && item.unit === 'bp'
          || item.id === 'SOFR3' && item.sub_class === 'Future' && item.asset_class === 'Rates'
          || item.id === 'MOVE' && item.asset_class === 'Vol' && item.sub_class === 'Index')
      && /^https:\/\/(?:www|api)\.investing\.com\//.test(item.source_url)
      && item.source_note.startsWith('blocked: source refuses cloud IPs. Investing.com ' + item.symbol + '. '));
    return;
  }
  check(statusCodes.includes(status) || (status === 'blocked' && item.id === 'NZON')
    || (cadence === 'print' && (status === 'below_depth' || (status === 'no_prints' && !item.rows)))
    || (status === 'below_depth' && cadence === 'daily' && item.rows === 1 && item.first === item.last
      && source === 'Yahoo Finance' && item.asset_class === 'Equities' && item.unit === 'price'
      && ((item.id === 'SET' && item.symbol === '^SET.BK') || (item.id === 'FTXIN9' && item.symbol === 'XIN9.FGI'))));
}
export function validateIndex(bytes) {
  const doc = unpack(bytes);
  const header = ['version','asof','generated','run','stale_count','failed_count','total_bytes','series'];
  const audited = record(doc) && Object.hasOwn(doc,'accuracy_report');
  if (audited) header.push('accuracy_report');
  check(exact(doc, header)
    && doc.version === 1 && day(doc.asof) && instant(doc.generated) && isRun(doc.run)
    && [doc.stale_count,doc.failed_count,doc.total_bytes].every(nat)
    && Array.isArray(doc.series) && doc.series.length > 0);
  const ids = new Set();
  const timed = Object.hasOwn(doc.series[0] ?? {}, 'cadence');
  for (const item of doc.series) {
    check(record(item) && strings.every(k => typeof item[k] === 'string' && item[k].length <= 2048)
      && isId(item.id) && !ids.has(item.id) && [item.rows,item.stale,item.bytes].every(nat)
      && item.bytes <= LIMIT
      && ['ohlc','close'].includes(item.bar_type)
      && [item.source_url,item.second_source_url,item.prefix_url].every(publicSource)
      && [item.primary_first,item.prefix_last].every(d => !d || day(d))
      && (item.expected === '' || day(item.expected))
      && Array.isArray(item.next) && item.next.length <= 15
      && item.next.every((t,i) => instant(t) && (!i || Date.parse(item.next[i-1]) < Date.parse(t))));
    if (audited) {
      const {accuracy,...timing} = item;
      check(timed && validAccuracy(accuracy));
      validateClock(timing,doc.generated);
    } else if (timed) validateClock(item,doc.generated);
    else check(exact(item, fields) && statusCodes.includes(item.status));
    if (item.id.startsWith('FWD_')) check(forward(item.id) && item.sub_class === 'TRADED'
      && item.unit === 'pips' && item.source_url && item.bar_type === 'close');
    ids.add(item.id);
    if (item.rows) {
      check(isSha(item.sha256) && item.bytes > 0 && day(item.first) && day(item.last) && item.first <= item.last
        && (!item.splice || (day(item.splice) && item.first <= item.splice && item.splice <= item.last)));
    } else {
      check(!item.sha256 && !item.bytes && !item.first && !item.last && !item.splice && item.status !== 'ok');
    }
  }
  if (audited) check(validReport(doc.accuracy_report,ids));
  check(doc.series.reduce((sum,x) => sum + x.bytes, 0) === doc.total_bytes);
  if (timed) {
    check(doc.stale_count === doc.series.filter(x => x.stale > 0).length);
    check(doc.failed_count === doc.series.filter(x => ['blocked','failed','unavailable'].includes(x.status)).length);
  }
  return doc;
}

// Empty legacy benchmark slots only. Each entry pins the official publisher
// and the old Investing.com instrument number for that exact country and tenor.
// Never infer equivalence from a similar curve name or a shared maturity.
const retiredBenchmarks = {
  US: ['US Treasury', {2:'23701',5:'23703',10:'23705',30:'23706'}],
  JP: ['Japan MoF', {2:'23893',5:'23896',10:'23901',30:'23904'}],
  AU: ['RBA', {2:'23870',5:'23873',10:'23878'}],
  CA: ['Bank of Canada', {2:'25270',5:'25273',10:'25275'}],
  NO: ['Norges Bank', {5:'23761',10:'23764'}],
  SG: ['MAS', {2:'23885',5:'23886',10:'23887',30:'1052474'}],
  CN: ['ChinaBond', {2:'29232',5:'29234',10:'29227',30:'29230'}],
  KR: ['AsianBondsOnline', {2:'29295',5:'29298',10:'29292',30:'1052525'}],
  ID: ['AsianBondsOnline', {5:'29264',10:'29256',30:'29260'}],
  PH: ['AsianBondsOnline', {2:'29329',5:'29332',10:'29322'}],
  TH: ['AsianBondsOnline', {2:'29366',5:'29367',10:'29360'}],
  HK: ['AsianBondsOnline', {2:'23912',10:'23917'}],
};
function retiredEmptyBenchmark(prior, updated) {
  if (prior.source !== 'Investing.com' || prior.asset_class !== 'Rates' ||
      prior.sub_class !== 'Government' || prior.unit !== 'bp' || prior.rows !== 0 ||
      prior.bytes !== 0 || prior.sha256 || prior.first || prior.last || prior.primary_first || prior.prefix_last)
    return false;
  const match = /^([A-Z]{2})([1-9]\d*)Y$/.exec(prior.id);
  if (!match) return false;
  const [,country,years] = match;
  const [publisher, symbols] = retiredBenchmarks[country] || [];
  if (!symbols || symbols[years] !== prior.symbol) return false;
  const target = updated.get(`CRV_${country}_GOV_${years}Y`);
  if (target?.source !== publisher || target.asset_class !== 'Rates' ||
      target.sub_class !== 'Government curve' || target.unit !== '%') return false;
  const aliases = new Set(target.aliases.split(/\s+/));
  return aliases.has(prior.id) && aliases.has(prior.symbol);
}

export function createStore(blob = {get,put,list,del}) {
  async function read(path) {
    const value = await blob.get(path, {access:'private', useCache:path !== indexPath});
    if (!value) return null;
    if (value.statusCode !== 200 || !value.stream) throw new Error('History read failed');
    const bytes = Buffer.from(await new Response(value.stream).arrayBuffer());
    return {bytes, etag:value.blob.etag};
  }

  async function immutable(path, bytes) {
    try { await blob.put(path, bytes, {...options,allowOverwrite:false}); }
    catch (error) {
      // Exact retries are safe, including an earlier response lost in transit.
      const old = await read(path);
      if (!old?.bytes.equals(bytes)) throw error;
    }
  }

  async function inventory() {
    const files = new Map();
    let cursor;
    do {
      const page = await blob.list({prefix:objects,limit:1000,cursor});
      for (const item of page.blobs) files.set(item.pathname,item);
      cursor = page.hasMore ? page.cursor : undefined;
    } while (cursor);
    return files;
  }

  // Only the serialized History job calls publish. Protect both the prior and
  // newly active snapshot, and give staged objects two days' grace.
  async function prune(files, keep, digest) {
    const cutoff = Date.now() - 2 * 86_400_000;
    const expired = [...files.values()].filter(f => f.pathname.startsWith(objects)
      && !keep.has(f.pathname) && +new Date(f.uploadedAt) < cutoff).slice(0,1000);
    if (!expired.length) return;
    const active = await read(indexPath);
    if (!active || sha(active.bytes) !== digest) return;
    for (let i=0; i<expired.length; i+=100)
      await blob.del(expired.slice(i,i+100).map(f => f.pathname));
  }

  async function publish(bytes, previous) {
    const next = validateIndex(bytes);
    const current = await read(indexPath);
    if (current?.bytes.equals(bytes)) return;
    if ((current ? sha(current.bytes) : 'empty') !== previous) throw new HistoryConflict();
    const keep = new Set();
    if (current) {
      const old = validateIndex(current.bytes);
      const updated = new Map(next.series.map(s => [s.id,s]));
      if (!current.etag || next.asof < old.asof || Date.parse(next.generated) < Date.parse(old.generated))
        throw new HistoryConflict();
      for (const prior of old.series) {
        const item = updated.get(prior.id);
        if (!item && retiredEmptyBenchmark(prior,updated)) continue;
        // A changed rule for DTCC's trades may leave some days without a rate.
        const kept = prior.source.includes('DTCC') && item?.convention !== prior.convention ? .95 : 1;
        if (!item || item.last < prior.last || (prior.rows && prior.first < item.first) || item.rows < prior.rows * kept)
          throw new HistoryConflict();
        // A rollback or failed fetch must never silently remove a hold.
        // Resolutions keep the original date with a verified disposition.
        if (prior.quarantine?.length) {
          const retained = new Set(item.quarantine?.map(e => e.date));
          if (prior.quarantine.some(e => !retained.has(e.date))) throw new HistoryConflict();
        }
        if (prior.rows) keep.add(seriesPath(prior.id,prior.sha256));
      }
    }
    const files = await inventory();
    for (const item of next.series) {
      if (!item.rows) continue;
      const path = seriesPath(item.id,item.sha256);
      if (files.get(path)?.size !== item.bytes) throw new HistoryConflict();
      keep.add(path);
    }
    if (!await read(receiptPath(next.run))) throw new HistoryConflict();
    await blob.put(indexPath, bytes, {...options,cacheControlMaxAge:60,
      // Vercel Blob refuses an overwrite unless allowOverwrite is set; ifMatch keeps it conditional.
      ...(current ? {allowOverwrite:true,ifMatch:current.etag} : {allowOverwrite:false})});
    try { await prune(files,keep,sha(bytes)); }
    catch { console.warn('History cleanup deferred'); }
  }

  return {
    async index() {
      const current = await read(indexPath);
      if (current) validateIndex(current.bytes);
      return current?.bytes ?? null;
    },
    async current(id) {
      check(isId(id));
      const active = await read(indexPath);
      return active && validateIndex(active.bytes).series.find(row => row.id === id);
    },
    async series(id,digest) {
      check(isId(id) && isSha(digest));
      const file = await read(seriesPath(id,digest));
      if (!file) return null;
      if (sha(file.bytes) !== digest) throw new Error('History digest mismatch');
      return file.bytes;
    },
    async stage(id,digest,bytes) {
      check(isSha(digest) && sha(bytes) === digest);
      validateSeries(bytes,id);
      await immutable(seriesPath(id,digest),bytes);
    },
    async receipt(run) {
      check(isRun(run));
      return (await read(receiptPath(run)))?.bytes ?? null;
    },
    async saveReceipt(run,bytes) {
      check(isRun(run) && record(unpack(bytes)));
      await immutable(receiptPath(run),bytes);
    },
    publish,
  };
}
