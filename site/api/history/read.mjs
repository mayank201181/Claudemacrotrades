// Desk membership is checked for *every* read. Never pass share/device data or
// preview credentials into the A52 authorizer for this tab.
import '../../config.js';
import {gunzipSync} from 'node:zlib';
import {createAuthorizer,reply} from '../../lib/chart-read.mjs';
import {createStore,isId,isSha,validateIndex} from '../../lib/history-store.mjs';

const headers = {
  'Content-Type':'application/json; charset=utf-8',
  'Cache-Control':'private, no-store, max-age=0',
  'CDN-Cache-Control':'no-store',
  'Vercel-CDN-Cache-Control':'no-store',
  'X-Content-Type-Options':'nosniff',
  'Vary':'Authorization, Accept-Encoding',
};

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
        // Clients pin the digest from the index so a publication while a tab
        // is open cannot mix two builds. No second index fetch on this path.
        let hash = digest;
        if (!hash) {
          const index = await store.index();
          hash = index && validateIndex(index).series.find(row => row.id === id)?.sha256;
        }
        if (hash) bytes = await store.series(id,hash);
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
