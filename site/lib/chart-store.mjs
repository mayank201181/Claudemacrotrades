// Private immutable objects are shared across releases. Publishing a manifest makes
// a complete A51 build readable in one write; readers always request that build ID.
import { BlobNotFoundError, del, get, head, list, put } from '@vercel/blob';
import { createHash } from 'node:crypto';
import { gunzipSync } from 'node:zlib';
import chartAssets from './chart-assets.json' with {type:'json'};

const prefix = 'technicals/v1/';
const releases = prefix + 'releases/';
const objects = prefix + 'objects/';
const staging = prefix + 'staging/';
const privateBlob = {access: 'private'};
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const buildPattern = /^[a-f0-9]{20}$/;
const assetPattern = /^[A-Z0-9_]{1,32}$/;
const hashPattern = /^[a-f0-9]{64}$/;
const releaseAssets = new Set(chartAssets);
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

const record = x => x !== null && typeof x === 'object' && !Array.isArray(x);
const unique = values => [...new Set(values)].sort();
const studyId = /^[a-z][a-z0-9]{0,31}$/;
function rootReceipt(asset, rootHash, hashes) {
  return hashes.length ? asset + '.' + sha(hashes.join(',')).slice(0,32) + '.' + rootHash : asset + '.' + rootHash;
}
function studyHashes(shard) {
  if (shard.studyParts === undefined) return []; // Prior A52 release.
  const groups = ['D','W'].map(f => shard.studyParts?.[f]);
  requireInput(groups.every(g => record(g) && Object.keys(g).length > 0 &&
    Object.entries(g).every(([study,h]) => studyId.test(study) && typeof h === 'string' && hashPattern.test(h))));
  requireInput(Object.keys(groups[0]).sort().join(',') === Object.keys(groups[1]).sort().join(','));
  return unique(groups.flatMap(g => Object.values(g)));
}

export function validatePrintSessions(shard) {
  if (shard.printSessions === undefined) return; // Earlier releases and standard chart instruments.
  requireInput(record(shard.printSessions));
  for (const frame of ['D','W']) {
    const native = shard.bars[frame], sessions = shard.printSessions[frame];
    requireInput(Array.isArray(sessions));
    let pos = 0, previous = '';
    for (const row of sessions) {
      requireInput(Array.isArray(row) && row.length === 6);
      const [date,first,p90,p10,median,n] = row;
      requireInput(typeof date === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(date) && date > previous
        && Number.isSafeInteger(n) && n >= 0);
      previous = date;
      if (median === null) {
        requireInput(first === null && p90 === null && p10 === null && (frame === 'W' || n < 3));
      } else {
        requireInput([first,p90,p10,median].every(Number.isFinite) && n >= 3 && p90 >= p10);
        const bar = native[pos++];
        requireInput(Array.isArray(bar) && bar[0] === date && Number.isFinite(bar[4])
          && Math.abs(bar[4] - median) <= 1e-9 && bar.slice(1,4).every(v => v === null));
      }
    }
    requireInput(pos === native.length);
  }
}

export async function stageShard(build, snapshot, asset, compressed, expectedHash = null, isStudy = false) {
  checkRelease(build, snapshot);
  requireInput(releaseAssets.has(asset));
  const bytes = Buffer.from(compressed);
  requireInput(bytes.length >= 16 && bytes.length <= 1_500_000);
  let shard;
  try { shard = decode(bytes); } catch { throw new ArchiveInputError('Unusable chart archive'); }
  requireInput(shard.asset === asset);
  if (isStudy) {
    requireInput(['D','W'].includes(shard.frame) && record(shard.studies) && Object.keys(shard.studies).length > 0);
    for (const [id, tape] of Object.entries(shard.studies)) {
      requireInput(studyId.test(id) && Array.isArray(tape?.reading) && record(tape.lines) && record(tape.events));
      const n = tape.reading.length;
      requireInput(Object.values(tape.lines).every(v => Array.isArray(v) && v.length === n));
      requireInput(Object.values(tape.events).every(v => Array.isArray(v) &&
        v.every((i,j) => Number.isInteger(i) && i >= 0 && i < n && (!j || i > v[j-1]))));
    }
  } else {
    requireInput(['D','W'].every(f => Array.isArray(shard.bars?.[f]) && Array.isArray(shard.available?.[f]) && shard.starts?.[f]));
    validatePrintSessions(shard);
  }
  const hash = sha(bytes);
  requireInput(expectedHash === null || expectedHash === hash);
  const receipt = isStudy ? asset + '.study.' + hash : rootReceipt(asset,hash,studyHashes(shard));
  await immutable(objectPath(hash), bytes, 'application/octet-stream');
  await immutable(stagingPath(build,snapshot) + receipt, Buffer.from(snapshot), 'text/plain');
  return hash;
}

export function canonicalManifest(build, snapshot, assets, parts) {
  requireInput(assets && typeof assets === 'object' && !Array.isArray(assets));
  const pairs = Object.entries(assets).sort(([a],[b]) => a < b ? -1 : a > b ? 1 : 0);
  requireInput(pairs.length === releaseAssets.size && pairs.every(([asset,hash]) =>
    releaseAssets.has(asset) && typeof hash === 'string' && hashPattern.test(hash)));
  const manifest = {build,snapshot,assets:Object.fromEntries(pairs)};
  if (parts !== undefined) {
    requireInput(record(parts) && Object.keys(parts).length === pairs.length);
    manifest.parts = Object.fromEntries(pairs.map(([asset]) => {
      const group = parts[asset];
      requireInput(Array.isArray(group) && group.length > 0 && group.length <= 64 &&
        group.every(h => typeof h === 'string' && hashPattern.test(h)) && new Set(group).size === group.length);
      return [asset,[...group].sort()];
    }));
  }
  return manifest;
}

// Bind the exact set of private groups referenced by each root to its staging
// receipt. Objects reused from previous releases still require this build's receipt.
export function verifyReceipts(manifest, receipts) {
  requireInput(Object.entries(manifest.assets).every(([id,digest]) => {
    const hashes = manifest.parts?.[id] || [];
    return receipts.has(rootReceipt(id,digest,hashes)) && hashes.every(h => receipts.has(id + '.study.' + h));
  }));
}

export async function activateRelease(build, snapshot, assets, parts) {
  checkRelease(build, snapshot);
  const manifest = canonicalManifest(build, snapshot, assets, parts);
  const payload = Buffer.from(JSON.stringify(manifest));
  const destination = manifestPath(build);
  const old = await bytesAt(destination);
  if (old) {
    requireInput(old.equals(payload));
    return;
  }
  const directory = stagingPath(build,snapshot);
  const receipts = new Set((await entries(directory)).map(r => r.pathname.slice(directory.length)));
  verifyReceipts(manifest,receipts);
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
      for (const group of Object.values(manifest.parts || {})) for (const hash of group) keep.add(hash);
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
const manifests = new Map(), decoded = new Map(), studyGroups = new Map();
function cache(map, key, value, limit) {
  if (map.size >= limit) map.delete(map.keys().next().value);
  map.set(key, value);
  return value;
}
async function loadObject(digest, cacheMap, limit) {
  if (cacheMap.has(digest)) return cacheMap.get(digest);
  const raw = await bytesAt(objectPath(digest));
  if (!raw || sha(raw) !== digest) throw new Error('Chart archive integrity check failed');
  return cache(cacheMap,digest,decode(raw),limit);
}
export async function loadShard(build, asset, study, frame) {
  // Readers use the requested build's own manifest, including pre-expansion releases.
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
  const shard = await loadObject(digest,decoded,10);
  if (shard.asset !== asset) throw new Error('Chart archive asset mismatch');
  const result = {build,snapshot:manifest.snapshot,shard};
  if (study) {
    const refs = shard.studyParts?.[frame];
    if (!refs || !Object.hasOwn(refs,study)) return result;
    const part = refs[study];
    if (!manifest.parts?.[asset]?.includes(part)) throw new Error('Unlisted chart study group');
    const group = await loadObject(part,studyGroups,6);
    if (group.asset !== asset || group.frame !== frame || !Object.hasOwn(group.studies,study))
      throw new Error('Chart study identity mismatch');
    result.studyData = group.studies[study];
  }
  return result;
}
