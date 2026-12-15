// One private, append-only book. The day reservation and the rows share an ETag.
// Neither this key nor its contents can be read through the chart UI.
import {get, put} from '@vercel/blob';
import {createHash} from 'node:crypto';
import {gzipSync, gunzipSync} from 'node:zlib';

const path = 'flows/v1/prospective.gz';
const options = {access:'private', addRandomSuffix:false, contentType:'application/gzip', cacheControlMaxAge:60};
export const LIMIT = 3_500_000;
export const digest = raw => createHash('sha256').update(raw).digest('hex');
export class InvalidFlowState extends Error {}
export class FlowConflict extends Error {}
function check(ok) { if (!ok) throw new InvalidFlowState(); }
const object = x => x !== null && typeof x === 'object' && !Array.isArray(x);
const exact = (x,keys) => object(x) && Object.keys(x).length === keys.length &&
  keys.every(k => Object.hasOwn(x,k));
const dateKey = d => d.toISOString().slice(0,10);
const validDate = d => typeof d === 'string' && /^\d{4}-\d\d-\d\d$/.test(d) &&
  Number.isFinite(Date.parse(d)) && dateKey(new Date(d)) === d;
const value = n => Number.isFinite(n) && n > 0 && n <= Number.MAX_SAFE_INTEGER;

export function pack(x) {
  const data = Buffer.from(JSON.stringify(x));
  check(data.length <= 20_000_000);
  const bytes = gzipSync(data);
  check(bytes.length <= LIMIT);
  return bytes;
}
function unpack(bytes) {
  check(bytes.length > 0 && bytes.length <= LIMIT);
  try { return JSON.parse(gunzipSync(bytes,{maxOutputLength:20_000_000})); }
  catch { throw new InvalidFlowState(); }
}
function validate(state, now) {
  check(exact(state,['version','funds']) && state.version === 1 && object(state.funds));
  const today = dateKey(now);
  for (const [isin,rows] of Object.entries(state.funds)) {
    check(/^[A-Z]{2}[A-Z0-9]{9}[0-9]$/.test(isin) && Array.isArray(rows) && rows.length);
    let previous = '';
    for (const row of rows) {
      check(exact(row,['date','nav','shares','currency']) && validDate(row.date) &&
        row.date > previous && row.date <= today && ![0,6].includes(new Date(row.date).getUTCDay()) &&
        typeof row.currency === 'string' && /^[A-Z]{3}$/.test(row.currency) &&
        row.currency === rows[0].currency && value(row.nav) && value(row.shares));
      previous = row.date;
    }
  }
}

function checkAppend(old, next) {
  // Existing observations are immutable. Accept at most one fresh valuation
  // per class per reservation, including a single seed for a new class.
  for (const [id,rows] of Object.entries(old)) {
    const updated = next[id];
    if (!updated || rows.some((r,i) => !updated[i] ||
        Object.keys(r).some(k => r[k] !== updated[i][k]))) throw new FlowConflict();
    if (updated.length > rows.length + 1) throw new FlowConflict();
  }
  for (const [id,rows] of Object.entries(next)) {
    if (!Object.hasOwn(old,id) && rows.length !== 1) throw new FlowConflict();
  }
}

// The 22:07 UTC marker and 22:37 fallback compete for the same European
// publication date. Delayed starts before noon UTC still belong to that date.
function captureDay(now) {
  const hour = now.getUTCHours();
  if (hour < 12) return dateKey(new Date(now.getTime()-86400_000));
  return hour >= 22 ? dateKey(now) : null;
}

export function createFlowStore(blob = {get,put}, clock = () => new Date()) {
  async function read(now) {
    const result = await blob.get(path,{access:'private', useCache:false});
    if (result === null) return {state:{version:1,funds:{}},day:'',etag:null,revision:null};
    if (result.statusCode !== 200 || !result.stream || !result.blob?.etag) throw new Error();
    const bytes = Buffer.from(await new Response(result.stream).arrayBuffer());
    const doc = unpack(bytes);
    check(exact(doc,['state','day','pending']) && validDate(doc.day) &&
      doc.day <= dateKey(now) && typeof doc.pending === 'boolean');
    validate(doc.state,now);
    return {...doc,etag:result.blob.etag,revision:digest(bytes)};
  }

  async function commit(current, doc, now) {
    const bytes = pack(doc);
    const condition = current.etag ? {allowOverwrite:true,ifMatch:current.etag} : {allowOverwrite:false};
    await blob.put(path,bytes,{...options,...condition});
    const confirmed = await read(now);
    if (confirmed.revision !== digest(bytes)) throw new FlowConflict();
    return confirmed;
  }

  return {
    async restore(reserve) {
      const now = clock();
      const current = await read(now);
      const day = captureDay(now);
      if (!reserve || !day || current.day >= day)
        return {bytes:pack(current.state),claim:null};
      const saved = await commit(current,{state:current.state,day,pending:true},now);
      return {bytes:pack(saved.state),claim:saved.revision};
    },
    async persist(bytes, claim) {
      const now = clock();
      const next = unpack(bytes);
      validate(next,now);
      const current = await read(now);
      if (!current.pending || claim !== current.revision) throw new FlowConflict();
      checkAppend(current.state.funds,next.funds);
      await commit(current,{state:next,day:current.day,pending:false},now);
    }
  };
}
