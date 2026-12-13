// Only the main-branch History workflow can resume or publish a private build.
// Raw gzips on this endpoint, so the writer can hash the exact stored bytes.
import {boundedBody,verifyWorkflow} from '../technicals/chart-ingest.mjs';
import {createStore,HistoryConflict,InvalidHistory,isId,isRun,isSha,LIMIT} from '../../lib/history-store.mjs';
import {reply} from '../../lib/chart-read.mjs';

const headers = {'Content-Type':'application/gzip','Cache-Control':'private, no-store',
  'CDN-Cache-Control':'no-store','Vercel-CDN-Cache-Control':'no-store','X-Content-Type-Options':'nosniff'};

export function createIngest(verify,store) {
  return async req => {
    if (!['GET','PUT'].includes(req.method)) return reply(405,{});
    const token = req.headers.get('authorization')?.match(/^Bearer (\S+)$/i)?.[1];
    if (!token) return reply(401,{});
    try {
      if (!await verify(token,'history','macro-desk:history:write')) return reply(403,{});
    } catch { return reply(401,{}); }

    const query = new URL(req.url).searchParams;
    const id = query.get('id'), digest = query.get('sha');
    const run = query.get('receipt'), previous = query.get('previous');
    const receipt = query.size === 1 && isRun(run);
    const series = query.size === 2 && isId(id) && isSha(digest);
    try {
      if (req.method === 'GET') {
        let bytes;
        if (series) bytes = await store.series(id,digest);
        else if (receipt) bytes = await store.receipt(run);
        else if (!query.size) bytes = await store.index();
        else return reply(400,{});
        return bytes ? new Response(bytes,{headers}) : reply(404,{});
      }
      const body = await boundedBody(req,LIMIT);
      if (series) await store.stage(id,digest,body);
      else if (receipt) await store.saveReceipt(run,body);
      else if (query.size === 1 && (previous === 'empty' || isSha(previous))) await store.publish(body,previous);
      else return reply(400,{});
      return new Response(null,{status:204,headers});
    } catch (err) {
      if (err instanceof InvalidHistory) return reply(400,{});
      if (err instanceof HistoryConflict || err?.name === 'BlobPreconditionFailedError') return reply(409,{});
      if (err instanceof RangeError) return reply(413,{});
      return reply(503,{});
    }
  };
}
export default {fetch:createIngest(verifyWorkflow,createStore())};
