const HORIZONS = ['1M', '3M', '6M', '1Y', '2Y', '5Y', '10Y', '20Y'];
const HEADERS = {
  'Content-Type': 'application/json; charset=utf-8',
  'Cache-Control': 'private, no-store, max-age=0',
  'CDN-Cache-Control': 'no-store',
  'Vercel-CDN-Cache-Control': 'no-store',
  'X-Content-Type-Options': 'nosniff',
  'Vary': 'Authorization, Accept-Encoding',
};

function reply(status, body) {
  return new Response(JSON.stringify(body), {status, headers: HEADERS});
}

async function chartReply(payload, acceptsGzip) {
  const json = JSON.stringify(payload);
  const stream = new Blob([json]).stream().pipeThrough(new CompressionStream('gzip'));
  const compressed = await new Response(stream).arrayBuffer();
  if (compressed.byteLength >= 300000)
    return reply(413, {error: 'This chart exceeds the transfer limit. Choose a shorter horizon.'});
  return acceptsGzip
    ? new Response(compressed, {headers: {...HEADERS, 'Content-Encoding': 'gzip'}})
    : new Response(json, {headers: HEADERS});
}

async function readRequest(req) {
  if (Number(req.headers.get('content-length')) > 4096) return null;
  const reader = req.body?.getReader();
  if (!reader) return '';
  const bytes = new Uint8Array(4096);
  let length = 0;
  while (true) {
    const {done, value} = await reader.read();
    if (done) return new TextDecoder().decode(bytes.subarray(0, length));
    if (value.byteLength + length > bytes.length) {
      await reader.cancel();
      return null;
    }
    bytes.set(value, length);
    length += value.byteLength;
  }
}

export function selectWindow(shard, envelope, frame, requested) {
  const options = shard.available[frame];
  const eligible = HORIZONS.indexOf(requested);
  const horizon = options.includes(requested) ? requested
    : HORIZONS.slice(0, eligible + 1).reverse().find(h => options.includes(h)) || options[0] || null;
  const [index, visibleFrom] = horizon ? shard.starts[frame][horizon] : [0, null];
  return {
    asset: shard.asset, name: shard.name, unit: shard.unit, barType: shard.barType,
    frame, horizon, asOf: envelope.snapshot, build: envelope.build,
    status: shard.status[frame], available: shard.available, visibleFrom,
    bars: horizon ? shard.bars[frame].slice(Math.max(0, index - 199)) : [],
  };
}

async function openShard(body) {
  const compressed = Uint8Array.from(atob(body), c => c.charCodeAt(0));
  const decompressed = new Blob([compressed]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Response(decompressed).json();
}

export function createHandler({base, anon, service}, request = fetch) {
  // Generation is immutable. Only explicit generations can hit this cache.
  const cache = new Map();
  function rpc(name, key, bearer, payload) {
    return request(base + '/rest/v1/rpc/' + name, {method: 'POST', headers: {
      apikey: key, Authorization: 'Bearer ' + bearer, 'Content-Type': 'application/json',
    }, body: JSON.stringify(payload)});
  }

  return async (req) => {
    if (req.method !== 'POST') return reply(405, {error: 'Use POST.'});
    try {
      if (!req.headers.get('content-type')?.toLowerCase().startsWith('application/json'))
        return reply(415, {error: 'A JSON request is required.'});
      const raw = await readRequest(req);
      if (raw === null) return reply(413, {error: 'Chart request too large.'});
      let query;
      try { query = JSON.parse(raw); } catch { return reply(400, {error: 'Invalid JSON.'}); }
      if (!query || typeof query !== 'object' || Array.isArray(query)) return reply(400, {error: 'Invalid chart request.'});
      const bearer = req.headers.get('Authorization')?.match(/^Bearer ([^\s]+)$/i)?.[1];
      const key = query.share?.key, device = query.share?.device;
      const shared = typeof key === 'string' && key.length >= 24 && key.length <= 256
        && typeof device === 'string' && device.length >= 24 && device.length <= 64;
      if (!bearer && !shared) return reply(401, {error: 'Sign in to Macro Desk to view private charts.'});
      const {asset, frame = 'D', horizon = '6M', build = null} = query;
      if (typeof asset !== 'string' || !/^[A-Za-z0-9_-]{1,64}$/.test(asset)
          || !['D','W'].includes(frame) || ![...HORIZONS,'ALL'].includes(horizon)
          || (build !== null && (typeof build !== 'string' || !/^[a-f0-9]{20}$/.test(build))))
        return reply(400, {error: 'Invalid chart selection.'});

      const shareArgs = {p_link_key: shared ? key : null, p_device: shared ? device : null};
      const [identity, userAccess] = await Promise.all([
        bearer ? request(base + '/auth/v1/user', {headers: {apikey: anon, Authorization: 'Bearer ' + bearer}}) : null,
        rpc('a52_chart_access', anon, bearer || anon, shareArgs),
      ]);
      let membership = userAccess;
      if (identity && (identity.status === 401 || identity.status === 403)) {
        if (!shared) return reply(401, {error: 'Sign in again to view private charts.'});
        // A valid, separately approved device can still use its whole-dashboard share.
        membership = await rpc('a52_chart_access', anon, anon, shareArgs);
      } else if (identity) {
        if (!identity.ok) return reply(503, {error: 'Chart authentication is temporarily unavailable.'});
        if (typeof (await identity.json()).id !== 'string') return reply(401, {error: 'A valid session is required.'});
      }
      if (membership.status === 401) return reply(401, {error: 'A valid session is required.'});
      if (!membership.ok) return reply(503, {error: 'Chart authorization is temporarily unavailable.'});
      if (await membership.json() !== true) return reply(403, {error: 'This account or share link does not have chart access.'});

      const cacheKey = asset + '/' + build;
      let hit = build && cache.get(cacheKey);
      if (!hit || hit.until < Date.now()) {
        const result = await rpc('a52_chart_read', service, service, {p_asset: asset, p_build: build});
        if (!result.ok) return reply(503, {error: 'The private chart archive is temporarily unavailable.'});
        const envelope = await result.json();
        if (!envelope) return reply(build ? 409 : 404, {error: build
          ? 'Chart history is unavailable for this indicator update. Refresh the tab to retry.'
          : 'No chart history is available for this asset.'});
        const shard = await openShard(envelope.body);
        if (shard.asset !== asset || (build && build !== envelope.build))
          return reply(503, {error: 'The chart and indicator releases differ.'});
        hit = {shard, build: envelope.build, snapshot: envelope.snapshot, until: Date.now() + 300000};
        if (cache.size >= 8) cache.delete(cache.keys().next().value);
        cache.set(asset + '/' + envelope.build, hit);
      }
      const gzip = (req.headers.get('accept-encoding') || '').split(',').some(token => {
        const [name, weight = ''] = token.trim().toLowerCase().split(';');
        return name === 'gzip' && !/^\s*q=0(?:\.0*)?\s*$/.test(weight);
      });
      return await chartReply(selectWindow(hit.shard, hit, frame, horizon), gzip);
    } catch {
      return reply(503, {error: 'The private chart service is temporarily unavailable.'});
    }
  };
}
