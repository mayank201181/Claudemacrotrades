// No approved-device, preview or share fallback. Only desk sessions may read.
import '../../config.js';
import {get, put} from '@vercel/blob';
import {gunzipSync, gzipSync} from 'node:zlib';
import {boundedBody, verifyWorkflow} from '../technicals/chart-ingest.mjs';
import {createAuthorizer, reply} from '../../lib/chart-read.mjs';

const workflows = new Map([['daily','history'],['late','moves_late'],['h4','technicals_h4']]);
const audience = 'macro-desk:moves:write';
const privateBlob = {access:'private', useCache:false};
const decode = bytes => JSON.parse(gunzipSync(bytes,{maxOutputLength:2_000_000}).toString('utf8'));
const object = x => x && typeof x === 'object' && !Array.isArray(x);
const dateKey = v => /^(latest|\d{4}-\d\d-\d\d)$/.test(v);
const validStamp = v => typeof v === 'string' && Number.isFinite(Date.parse(v)) && v.length <= 40;
function valid(doc) {
  return validStamp(doc?.built_at) && object(doc.cuts?.latest) && Object.keys(doc.cuts).length <= 61 &&
    Object.entries(doc.cuts).every(([day, rows]) => dateKey(day) && object(rows) &&
      Object.entries(rows).every(([id, q]) => /^[A-Za-z0-9_-]{1,64}$/.test(id) &&
        Array.isArray(q) && q.length === 2 && Number.isFinite(q[0]) && ['','%','bp'].includes(q[1])));
}

export function handler(verify, authorize, read=get, write=put) {
  return async req => {
    const upload = req.method === 'PUT';
    if (!upload && req.method !== 'GET') return reply(405,{});
    const bearer = req.headers.get('authorization')?.match(/^Bearer (\S+)$/i)?.[1];
    if (!bearer) return reply(401,{});
    const args = new URL(req.url).searchParams, frame = args.get('frame');
    if (!workflows.has(frame) || (!upload && frame === 'late')) return reply(400,{});
    const key = 'moves/v1/' + (frame === 'h4' ? 'h4' : 'daily') + '.json.gz';
    try {
      if (upload) {
        if (!await verify(bearer, workflows.get(frame), audience)) return reply(403,{});
      } else {
        const status = await authorize(bearer);
        if (status !== 200) return reply(status,{});
      }
    } catch { return reply(401,{}); }
    try {
      const current = await read(key,privateBlob);
      const prior = current?.stream && decode(Buffer.from(await new Response(current.stream).arrayBuffer()));
      if (!upload) {
        const day = args.get('date');
        if (args.size !== 3 || !dateKey(day)) return reply(400,{});
        if (!prior || prior.built_at !== args.get('built_at') || !prior.cuts[day]) return reply(404,{});
        return reply(200,{built_at:prior.built_at, date:day, rows:prior.cuts[day]});
      }
      let doc;
      try { doc = decode(await boundedBody(req,600_000)); }
      catch (e) { return reply(e instanceof RangeError ? 413 : 400,{}); }
      if (!valid(doc)) return reply(400,{});
      if (current && (!current.blob?.etag || !prior || Date.parse(doc.built_at) <= Date.parse(prior.built_at)))
        return reply(409,{});
      if (frame === 'late') {
        if (!prior || prior.built_at !== doc.previous || !Array.isArray(doc.keep)) return reply(409,{});
        for (const [day,rows] of Object.entries(doc.cuts)) {
          for (const id of doc.keep) {
            if (Object.hasOwn(prior.cuts[day] || {},id)) rows[id] = prior.cuts[day][id];
          }
        }
      }
      const bytes = gzipSync(JSON.stringify({built_at:doc.built_at,cuts:doc.cuts}));
      await write(key,bytes,{access:'private',addRandomSuffix:false,contentType:'application/gzip',
        cacheControlMaxAge:60,...(current ? {allowOverwrite:true,ifMatch:current.blob.etag} : {allowOverwrite:false})});
      return reply(200,{ok:true});
    } catch { return reply(503,{}); }
  };
}
export default {fetch:handler(verifyWorkflow,createAuthorizer(globalThis.DASH_CONFIG,fetch,{},false))};
