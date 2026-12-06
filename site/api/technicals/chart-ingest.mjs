// GitHub Actions obtains its short-lived OIDC token specifically for this endpoint.
import {createRemoteJWKSet, jwtVerify} from 'jose';
import {activateRelease, ArchiveInputError, checkRelease, pruneArchive, stageShard} from '../../lib/chart-store.mjs';

const issuer = 'https://token.actions.githubusercontent.com';
const keys = createRemoteJWKSet(new URL(issuer + '/.well-known/jwks'));
const owner = 'mayank201181', ownerId = '266407286';
const repository = 'Claudemacrotrades', repositoryId = '1405340550';
const repo = owner + '/' + repository;
const ref = 'refs/heads/main';
// This repository uses GitHub's immutable OIDC subject format.
const subject = `repo:${owner}@${ownerId}/${repository}@${repositoryId}:ref:${ref}`;

export function matchesWorkflow(payload, workflow = 'technicals') {
  return payload.repository_id === repositoryId && payload.repository_owner_id === ownerId
    && payload.repository === repo && payload.ref === ref && payload.sub === subject
    && payload.workflow_ref === repo + '/.github/workflows/' + workflow + '.yml@' + ref
    && ['push','schedule','workflow_dispatch'].includes(payload.event_name);
}

export async function verifyWorkflow(token, workflow = 'technicals', audience = 'macro-desk:a52-charts:write') {
  const {payload} = await jwtVerify(token, keys, {
    issuer, audience, algorithms:['RS256'], requiredClaims:['exp','nbf','iat']
  });
  return matchesWorkflow(payload, workflow);
}

function reply(status) {
  return new Response(null,{status,headers:{'Cache-Control':'private, no-store'}});
}

export async function boundedBody(req, limit) {
  const length = req.headers.get('content-length');
  if (length && (!/^\d+$/.test(length) || Number(length) > limit)) throw new RangeError();
  const reader = req.body?.getReader();
  if (!reader) return Buffer.alloc(0);
  let total = 0;
  const parts = [];
  for (;;) {
    const {value,done} = await reader.read();
    if (done) break;
    total += value.byteLength;
    if (total > limit) { await reader.cancel(); throw new RangeError(); }
    parts.push(value);
  }
  return Buffer.concat(parts,total);
}

export async function handler(req) {
  if (req.method !== 'POST') return reply(405);
  const bearer = req.headers.get('authorization')?.match(/^Bearer (\S+)$/)?.[1];
  if (!bearer) return reply(401);
  try {
    if (!await verifyWorkflow(bearer)) return reply(403);
  } catch { return reply(401); }
  const query = new URL(req.url).searchParams;
  const build = query.get('build'), snapshot = query.get('snapshot');
  try {
    checkRelease(build,snapshot);
    switch (query.get('op')) {
      case 'stage':
      case 'stage-study': {
        const bytes = await boundedBody(req,1_500_000);
        await stageShard(build,snapshot,query.get('asset'),bytes,query.get('sha256'),query.get('op') === 'stage-study');
        return reply(204);
      }
      case 'activate': {
        const bytes = await boundedBody(req,524_288);
        let manifest;
        try { manifest = JSON.parse(bytes.toString('utf8')); }
        catch { throw new ArchiveInputError('Invalid manifest'); }
        await activateRelease(build,snapshot,manifest?.assets,manifest?.parts);
        // Activation already succeeded. A transient cleanup error is retried by the next run.
        try { await pruneArchive(); }
        catch { console.warn('Private chart archive cleanup deferred'); }
        return reply(204);
      }
      default: return reply(400);
    }
  } catch (err) {
    if (err instanceof RangeError) return reply(413);
    if (err instanceof ArchiveInputError) return reply(400);
    return reply(503);
  }
}

export default {fetch:handler};
