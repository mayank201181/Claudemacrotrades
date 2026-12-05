// GitHub Actions obtains its short-lived OIDC token specifically for this endpoint.
import {createRemoteJWKSet, jwtVerify} from 'jose';
import {activateRelease, ArchiveInputError, checkRelease, pruneArchive, stageShard} from '../../lib/chart-store.mjs';

const issuer = 'https://token.actions.githubusercontent.com';
const keys = createRemoteJWKSet(new URL(issuer + '/.well-known/jwks'));
const repo = 'mayank201181/Claudemacrotrades';
export const maxDuration = 110;

export async function verifyWorkflow(token) {
  const {payload} = await jwtVerify(token, keys, {
    issuer, audience:'macro-desk:a52-charts:write', algorithms:['RS256'], requiredClaims:['exp','nbf','iat']
  });
  return payload.repository_id === '1405340550' && payload.repository_owner_id === '266407286'
    && payload.repository === repo && payload.ref === 'refs/heads/main'
    && payload.sub === 'repo:' + repo + ':ref:refs/heads/main'
    && payload.workflow_ref === repo + '/.github/workflows/technicals.yml@refs/heads/main'
    && ['push','schedule','workflow_dispatch'].includes(payload.event_name);
}

async function boundedBody(req, limit) {
  const length = req.headers['content-length'];
  if (length && (!/^\d+$/.test(length) || Number(length) > limit)) throw new RangeError();
  const parts = [];
  let total = 0;
  for await (const part of req) {
    const bytes = Buffer.from(part);
    total += bytes.length;
    if (total > limit) throw new RangeError();
    parts.push(bytes);
  }
  return Buffer.concat(parts, total);
}

export default async function handler(req, res) {
  res.setHeader('Cache-Control','private, no-store');
  if (req.method !== 'POST') { res.setHeader('Allow','POST'); return res.status(405).end(); }
  const bearer = req.headers.authorization?.match(/^Bearer (\S+)$/)?.[1];
  if (!bearer) return res.status(401).end();
  try {
    if (!await verifyWorkflow(bearer)) return res.status(403).end();
  } catch { return res.status(401).end(); }
  const query = new URL(req.url,'https://localhost').searchParams;
  const build = query.get('build'), snapshot = query.get('snapshot');
  try {
    checkRelease(build,snapshot);
    switch (query.get('op')) {
      case 'stage': {
        const bytes = await boundedBody(req,1_500_000);
        await stageShard(build,snapshot,query.get('asset'),bytes);
        return res.status(204).end();
      }
      case 'activate': {
        const bytes = await boundedBody(req,16_384);
        let manifest;
        try { manifest = JSON.parse(bytes.toString('utf8')); }
        catch { throw new ArchiveInputError('Invalid manifest'); }
        await activateRelease(build,snapshot,manifest?.assets);
        // Activation already succeeded. A transient cleanup error is retried by the next run.
        try { await pruneArchive(); }
        catch { console.warn('Private chart archive cleanup deferred'); }
        return res.status(204).end();
      }
      default: return res.status(400).end();
    }
  } catch (err) {
    if (err instanceof RangeError) return res.status(413).end();
    if (err instanceof ArchiveInputError) return res.status(400).end();
    return res.status(503).end();
  }
}
