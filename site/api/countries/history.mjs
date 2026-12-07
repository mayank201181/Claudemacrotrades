import '../../config.js';
import {createHash} from 'node:crypto';
import {gunzipSync} from 'node:zlib';
import {get, head, put, BlobNotFoundError} from '@vercel/blob';
import {boundedBody, verifyWorkflow} from '../technicals/chart-ingest.mjs';
import {createAuthorizer, readRequest, reply} from '../../lib/chart-read.mjs';

const authorize = createAuthorizer(globalThis.DASH_CONFIG, fetch, process.env, false);
const scope = {access: 'private'};
const privateHeaders = {'Cache-Control':'private, no-store', 'X-Content-Type-Options':'nosniff'};
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');

function location(country, sha) {
  if (typeof country !== 'string' || !/^[a-z]+(?:_[a-z]+)*$/.test(country) || country.length > 40 ||
      typeof sha !== 'string' || !/^[a-f0-9]{64}$/.test(sha)) return null;
  return 'countries/history/' + country + '/' + sha + '.gz';
}

async function read(path, sha) {
  const value = await get(path, scope);
  if (!value || value.statusCode !== 200 || !value.stream) return null;
  const bytes = Buffer.from(await new Response(value.stream).arrayBuffer());
  if (sha256(bytes) !== sha) throw new Error('Country archive checksum mismatch');
  return bytes;
}

export async function handler(req) {
  const bearer = req.headers.get('authorization')?.match(/^Bearer (\S+)$/i)?.[1];
  try {
    if (req.method === 'PUT' || req.method === 'GET') {
      if (!bearer) return reply(401, {});
      let trusted;
      try { trusted = await verifyWorkflow(bearer, 'countries', 'macro-desk:countries-history:write'); }
      catch { return reply(401, {}); }
      if (!trusted) return reply(403, {});
      const args = new URL(req.url).searchParams, sha = args.get('sha');
      const path = location(args.get('country'), sha);
      if (!path) return reply(400, {});
      if (req.method === 'GET') {
        const bytes = await read(path, sha);
        return bytes ? new Response(bytes,{headers:{...privateHeaders, 'Content-Type':'application/gzip'}}) : reply(404,{});
      }
      const bytes = await boundedBody(req, 3_500_000);
      if (sha256(bytes) !== sha) return reply(400, {});
      // An identical digest is immutable. Avoid storing another copy on a retry.
      try { await head(path); } catch (error) {
        if (!(error instanceof BlobNotFoundError)) throw error;
        await put(path, bytes, {...scope, addRandomSuffix:false, contentType:'application/gzip'});
      }
      return new Response(null, {status:204, headers:privateHeaders});
    }
    if (req.method !== 'POST') return reply(405, {});
    const raw = await readRequest(req);
    if (raw === null) return reply(413,{});
    let input;
    try { input = JSON.parse(raw); } catch { return reply(400,{}); }
    const status = await authorize(bearer, input?.share);
    if (status !== 200) return reply(status, {error:'Sign in to Macro Desk or use an approved whole-desk link to view market history.'});
    const path = location(input.country, input.sha);
    if (!path || typeof input.indicator !== 'string' || !/^[a-z][a-z0-9_]{0,100}$/.test(input.indicator)) return reply(400,{});
    const bytes = await read(path,input.sha);
    if (!bytes) return reply(404,{error:'Country history is unavailable for this snapshot.'});
    const hist = JSON.parse(gunzipSync(bytes,{maxOutputLength:16_000_000}).toString('utf8'));
    return Object.hasOwn(hist,input.indicator) ? reply(200,hist[input.indicator]) : reply(404,{});
  } catch (error) { return reply(error instanceof RangeError ? 413 : 503, {error:'Country history is temporarily unavailable.'}); }
}
export default {fetch:handler};
