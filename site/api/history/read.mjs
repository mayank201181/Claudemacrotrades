// Desk membership is checked for *every* read. Never pass share/device data or
// preview credentials into the A52 authorizer for this tab.
import '../../config.js';
import {gunzipSync,gzipSync} from 'node:zlib';
import {createAuthorizer,reply} from '../../lib/chart-read.mjs';
import {createStore,isId,isSha,validateSeries} from '../../lib/history-store.mjs';

const headers = {
  'Content-Type':'application/json; charset=utf-8',
  'Cache-Control':'private, no-store, max-age=0',
  'CDN-Cache-Control':'no-store',
  'Vercel-CDN-Cache-Control':'no-store',
  'X-Content-Type-Options':'nosniff',
  'Vary':'Authorization, Accept-Encoding',
};

// Mask on the session route only. The workflow resume endpoint needs the
// exact immutable bytes and digest to reconcile a quarantined observation.
function visible(bytes,meta) {
  const held = new Set(meta.quarantine?.filter(e => e.action === 'quarantine').map(e => e.date));
  if (!held.size) return bytes;
  const data = validateSeries(bytes,meta.id);
  const withheld = data.d.filter(d => held.has(d));
  if (!withheld.length) return bytes;
  const keep = data.d.map(d => !held.has(d));
  const result = {id:meta.id,withheld,rolls:data.rolls.filter(d => !held.has(d))};
  for (const key of ['d','o','h','l','c','spot']) {
    if (data[key]) result[key] = data[key].filter((_,i) => keep[i]);
  }
  return gzipSync(JSON.stringify(result));
}

export function createReader(authorize,store) {
  return async request => {
    if (request.method !== 'GET') return reply(405,{});
    const token = request.headers.get('authorization')?.match(/^Bearer (\S+)$/i)?.[1];
    if (!token) return reply(401,{});
    try {
      const status = await authorize(token);
      if (status !== 200) return reply(status,{});
      const args = new URL(request.url).searchParams;
      const id = args.get('id'), digest = args.get('sha');
      if ((args.size && (!isId(id) || args.size !== (digest === null ? 1 : 2)))
        || (digest !== null && !isSha(digest))) return reply(400,{});
      let bytes;
      if (!id) bytes = await store.index();
      else {
        // Check active policy even for a digest-pinned request. A previous
        // hash must never recover an observation that is now quarantined.
        // Overlap the private reads, keeping a single browser round trip.
        const [row,pinned] = await Promise.all([store.current(id),digest && store.series(id,digest)]);
        if (!row?.sha256) return reply(404,{});
        if (digest && digest !== row.sha256 && row.quarantine?.length) return reply(409,{});
        const raw = digest ? pinned : await store.series(id,row.sha256);
        if (raw) bytes = visible(raw,row);
      }
      if (!bytes) return reply(404,{});
      const gzip = (request.headers.get('accept-encoding') || '').split(',').some(value => {
        const [name, q = ''] = value.toLowerCase().trim().split(';');
        return name.trim() === 'gzip' && !/^\s*q=0(?:\.0*)?\s*$/.test(q);
      });
      return gzip
        ? new Response(bytes,{headers:{...headers,'Content-Encoding':'gzip'}})
        : new Response(gunzipSync(bytes,{maxOutputLength:12_000_000}),{headers});
    } catch { return reply(503,{}); }
  };
}

export default {fetch:createReader(createAuthorizer(globalThis.DASH_CONFIG,fetch,{},false),createStore())};
