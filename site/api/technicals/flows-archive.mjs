// A52 identity checks with a separate audience. Never accept a user session,
// an anonymous request, a client-selected path or an alternative repository.
import {boundedBody, verifyWorkflow} from './chart-ingest.mjs';
import {createFlowStore, digest, FlowConflict, InvalidFlowState, LIMIT} from '../../lib/flows-store.mjs';

const headers = {'Cache-Control':'private, no-store','CDN-Cache-Control':'no-store',
  'Vercel-CDN-Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Vary':'Authorization'};
const reply = status => new Response(null,{status,headers});

export function createFlowArchive(verify,store) {
  return async req => {
    if (!['GET','POST','PUT'].includes(req.method)) return reply(405);
    const token = req.headers.get('authorization')?.match(/^Bearer (\S+)$/i)?.[1];
    if (!token) return reply(401);
    try {
      if (!await verify(token,'flows','macro-desk:a68-flows:private')) return reply(403);
    } catch { return reply(401); }
    if (new URL(req.url).search) return reply(400);
    try {
      if (req.method === 'PUT') {
        const claim = req.headers.get('x-a68-claim') || '';
        if (!/^[a-f0-9]{64}$/.test(claim) || req.headers.get('content-type') !== 'application/gzip')
          return reply(400);
        const raw = await boundedBody(req,LIMIT);
        if (digest(raw) !== req.headers.get('x-a68-sha256')) return reply(400);
        await store.persist(raw,claim);
        return reply(204);
      }
      const {bytes,claim} = await store.restore(req.method === 'POST');
      return new Response(bytes,{headers:{...headers,'Content-Type':'application/gzip',
        'X-A68-SHA256':digest(bytes), ...(claim ? {'X-A68-Claim':claim} : {})}});
    } catch (err) {
      if (err instanceof FlowConflict || err?.name === 'BlobPreconditionFailedError') return reply(409);
      if (err instanceof InvalidFlowState) return reply(400);
      if (err instanceof RangeError) return reply(413);
      return reply(503);
    }
  };
}
export default {fetch:createFlowArchive(verifyWorkflow,createFlowStore())};
