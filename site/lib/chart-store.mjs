// Private immutable objects are shared across releases. Publishing a manifest makes
// a complete A51 build readable in one write; readers always request that build ID.
import { BlobNotFoundError, del, get, head, list, put } from '@vercel/blob';
import { createHash } from 'node:crypto';
import { gunzipSync } from 'node:zlib';

const prefix = 'technicals/v1/';
const releases = prefix + 'releases/';
const objects = prefix + 'objects/';
const staging = prefix + 'staging/';
const privateBlob = {access: 'private'};
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const buildPattern = /^[a-f0-9]{20}$/;
const assetPattern = /^[A-Z0-9_]{1,32}$/;
const hashPattern = /^[a-f0-9]{64}$/;
const manifestPath = build => releases + build + '/manifest.json';
const objectPath = hash => objects + hash + '.gz';
const stagingPath = (build,snapshot) => staging + build + '/' + sha(snapshot).slice(0,16) + '/';

export class ArchiveInputError extends Error {}
function requireInput(ok) {
  if (!ok) throw new ArchiveInputError('Invalid chart archive input');
}
export function checkRelease(build, snapshot) {
  requireInput(typeof build === 'string' && buildPattern.test(build));
  requireInput(typeof snapshot === 'string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)$/.test(snapshot)
    && Number.isFinite(Date.parse(snapshot)));
}

async function bytesAt(path) {
  const record = await get(path, privateBlob);
  if (!record) return null;
  if (record.statusCode !== 200 || !record.stream) throw new Error('Chart storage read failed');
  return Buffer.from(await new Response(record.stream).arrayBuffer());
}

async function exists(path) {
  try { await head(path); return true; }
  catch (err) { if (err instanceof BlobNotFoundError) return false; throw err; }
}

async function immutable(path, bytes, contentType) {
  // Object paths are content-addressed. Other paths are checked against their
  // existing bytes so retries cannot rewrite a release or its staging receipts.
  if (await exists(path)) {
    if (!path.startsWith(objects)) {
      const previous = await bytesAt(path);
      requireInput(previous && previous.equals(bytes));
    }
    return;
  }
  try {
    await put(path, bytes, {...privateBlob, addRandomSuffix:false, allowOverwrite:false, contentType});
  } catch (err) {
    // A concurrent identical writer may win between HEAD and PUT.
    const previous = await bytesAt(path);
    if (!previous || !previous.equals(bytes)) throw err;
  }
}

async function entries(path) {
  const out = [];
  let cursor;
  do {
    const page = await list({prefix:path, cursor, limit:1000});
    out.push(...page.blobs);
    cursor = page.hasMore ? page.cursor : undefined;
  } while (cursor);
  return out;
}

function decode(bytes) {
  return JSON.parse(gunzipSync(bytes, {maxOutputLength:3_000_000}).toString('utf8'));
}

export async function stageShard(build, snapshot, asset, compressed, expectedHash = null) {
  checkRelease(build, snapshot);
  requireInput(typeof asset === 'string' && assetPattern.test(asset));
  const bytes = Buffer.from(compressed);
  requireInput(bytes.length >= 16 && bytes.length <= 1_500_000);
  let shard;
  try { shard = decode(bytes); } catch { throw new ArchiveInputError('Unusable chart archive'); }
  requireInput(shard.asset === asset && ['D','W'].every(f =>
    Array.isArray(shard.bars?.[f]) && Array.isArray(shard.available?.[f]) && shard.starts?.[f]));
  const hash = sha(bytes);
  requireInput(expectedHash === null || expectedHash === hash);
  await immutable(objectPath(hash), bytes, 'application/octet-stream');
  await immutable(stagingPath(build,snapshot) + asset + '.' + hash, Buffer.from(snapshot), 'text/plain');
  return hash;
}

function canonicalManifest(build, snapshot, assets) {
  requireInput(assets && typeof assets === 'object' && !Array.isArray(assets));
  const pairs = Object.entries(assets).sort(([a],[b]) => a < b ? -1 : a > b ? 1 : 0);
  requireInput(pairs.length === 129 && pairs.every(([asset,hash]) => assetPattern.test(asset) && typeof hash === 'string' && hashPattern.test(hash)));
  return {build,snapshot,assets:Object.fromEntries(pairs)};
}

export async function activateRelease(build, snapshot, assets) {
  checkRelease(build, snapshot);
  const manifest = canonicalManifest(build, snapshot, assets);
  const payload = Buffer.from(JSON.stringify(manifest));
  const destination = manifestPath(build);
  const old = await bytesAt(destination);
  if (old) {
    requireInput(old.equals(payload));
    return;
  }
  const directory = stagingPath(build,snapshot);
  const receipts = new Set((await entries(directory)).map(r => r.pathname.slice(directory.length)));
  requireInput(Object.entries(manifest.assets).every(([id,digest]) => receipts.has(id + '.' + digest)));
  await immutable(destination, payload, 'application/json');
}

// Run only after activation from the serialized Technicals workflow. Retain the latest
// two releases and two days' grace for open tabs, in-flight reads, and retries.
export async function pruneArchive() {
  const cutoff = Date.now() - 2 * 86400_000;
  const manifests = [];
  for (const blob of await entries(releases)) {
    if (!blob.pathname.endsWith('/manifest.json')) continue;
    const bytes = await bytesAt(blob.pathname);
    if (bytes) manifests.push({blob, manifest: JSON.parse(bytes)});
  }
  manifests.sort((a,b) => Date.parse(b.manifest.snapshot) - Date.parse(a.manifest.snapshot));
  const keep = new Set();
  const expired = [];
  for (const [i, {blob,manifest}] of manifests.entries()) {
    if (i < 2 || +new Date(blob.uploadedAt) > cutoff) {
      for (const hash of Object.values(manifest.assets)) keep.add(hash);
    } else expired.push(blob.url);
  }
  for (const receipt of await entries(staging)) {
    if (+new Date(receipt.uploadedAt) > cutoff) keep.add(receipt.pathname.split('.').at(-1));
    else expired.push(receipt.url);
  }
  // Remove old manifests first. No retained manifest can then reference a
  // garbage-collected immutable object, even if an interrupted cleanup is retried.
  for (let i = 0; i < expired.length; i += 100) await del(expired.slice(i,i+100));
  const unused = (await entries(objects)).filter(blob => +new Date(blob.uploadedAt) <= cutoff &&
    !keep.has(blob.pathname.slice(objects.length,-3))).map(blob => blob.url);
  for (let i = 0; i < unused.length; i += 100) await del(unused.slice(i,i+100));
}

// Only call after the app's session has been checked for this request.
const manifests = new Map(), decoded = new Map();
function cache(map, key, value, limit) {
  if (map.size >= limit) map.delete(map.keys().next().value);
  map.set(key, value);
  return value;
}
export async function loadShard(build, asset) {
  if (!buildPattern.test(build) || !assetPattern.test(asset)) return null;
  let manifest = manifests.get(build);
  if (!manifest) {
    const raw = await bytesAt(manifestPath(build));
    if (!raw) return null;
    manifest = JSON.parse(raw);
    if (manifest.build !== build) throw new Error('Chart archive build mismatch');
    cache(manifests, build, manifest, 3);
  }
  const digest = manifest.assets[asset];
  if (!hashPattern.test(digest)) return null;
  let shard = decoded.get(digest);
  if (!shard) {
    const raw = await bytesAt(objectPath(digest));
    if (!raw || sha(raw) !== digest) throw new Error('Chart archive integrity check failed');
    shard = decode(raw);
    if (shard.asset !== asset) throw new Error('Chart archive asset mismatch');
    cache(decoded, digest, shard, 10);
  }
  return {build,snapshot:manifest.snapshot,shard};
}
