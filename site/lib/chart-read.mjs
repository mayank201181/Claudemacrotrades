const HORIZONS = ['1M', '3M', '6M', '1Y', '2Y', '5Y', '10Y', '20Y'];
const HEADERS = {
  'Content-Type': 'application/json; charset=utf-8',
  'Cache-Control': 'private, no-store, max-age=0',
  'CDN-Cache-Control': 'no-store',
  'Vercel-CDN-Cache-Control': 'no-store',
  'X-Content-Type-Options': 'nosniff',
  'Vary': 'Authorization, Accept-Encoding',
};

export function reply(status, body) {
  return new Response(JSON.stringify(body), {status, headers: HEADERS});
}

export async function chartReply(payload, acceptsGzip) {
  const json = JSON.stringify(payload);
  const stream = new Blob([json]).stream().pipeThrough(new CompressionStream('gzip'));
  const compressed = await new Response(stream).arrayBuffer();
  if (compressed.byteLength >= 300000)
    return reply(413, {error: 'This chart exceeds the transfer limit. Choose a shorter horizon.'});
  return acceptsGzip
    ? new Response(compressed, {headers: {...HEADERS, 'Content-Encoding': 'gzip'}})
    : new Response(json, {headers: HEADERS});
}

export async function readRequest(req) {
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

function windowSelection(shard, frame, requested) {
  // The archive lists only full calendar windows. ALL usually has no starts
  // entry, so it must select index zero for candles and their studies alike.
  if (requested === 'ALL' && shard.bars[frame].length)
    return {horizon: 'ALL', index: 0, visibleFrom: shard.bars[frame][0][0]};
  const options = shard.available[frame];
  const eligible = HORIZONS.indexOf(requested);
  const horizon = options.includes(requested) ? requested
    : HORIZONS.slice(0, eligible + 1).reverse().find(h => options.includes(h)) || options[0] || null;
  const [index, visibleFrom] = horizon ? shard.starts[frame][horizon] : [0, null];
  return {horizon, index, visibleFrom};
}

export function selectWindow(shard, envelope, frame, requested) {
  const {horizon, index, visibleFrom} = windowSelection(shard, frame, requested);
  return {
    asset: shard.asset, name: shard.name, unit: shard.unit, barType: shard.barType,
    frame, horizon, asOf: envelope.snapshot, build: envelope.build,
    status: shard.status[frame], available: shard.available, visibleFrom,
    bars: horizon ? shard.bars[frame].slice(Math.max(0, index - 199)) : [],
    ...(shard.yieldSources ? {yieldSources: shard.yieldSources[frame]} : {}),
    ...(shard.printSessions ? {printSessions: horizon
      ? shard.printSessions[frame].filter(row => row[0] >= visibleFrom) : []} : {}),
  };
}

// Studies were seeded on the entire native history during the private export.
export function selectStudyWindow(shard, envelope, frame, requested, study, tape) {
  const {horizon, index} = windowSelection(shard, frame, requested);
  const bars = shard.bars[frame];
  if (tape.reading.length !== bars.length) throw new Error('Chart study length mismatch');
  const dates = horizon ? bars.slice(index).map(bar => bar[0]) : [];
  const cut = values => horizon ? values.slice(index) : [];
  const lines = Object.fromEntries(Object.entries(tape.lines).map(([id,values]) => [id,cut(values)]));
  const events = Object.fromEntries(Object.entries(tape.events).map(([flag,positions]) =>
    [flag,horizon ? positions.filter(i => i >= index).map(i => i-index) : []]));
  return {asset:shard.asset, frame, horizon, build:envelope.build, study, dates, reading:cut(tape.reading), lines, events};
}

// The existing feed-index RPC checks desk membership before looking up the family.
// The reserved family yields no feed data. Whole-dashboard links use the same gate
// as the app. Never trust a display name or a client-side approval flag.
export function createAuthorizer(config, request = fetch, environment = {}, allowScan = true) {
  const {supabaseUrl, supabaseKey} = config;
  async function call(path, bearer, body) {
    const headers = {apikey: supabaseKey};
    if (bearer) headers.Authorization = 'Bearer ' + bearer;
    if (body) headers['Content-Type'] = 'application/json';
    return request(supabaseUrl + path, {method: body ? 'POST' : 'GET', headers,
      ...(body ? {body: JSON.stringify(body)} : {}), signal: AbortSignal.timeout(5000)});
  }
  function deniedOrUnavailable(response) {
    return response.status >= 500 || response.status === 429 ? 503 : 403;
  }
  const args = {p_family: '__chart_access__'};
  return async (token, share) => {
    const validShare = typeof share?.key === 'string' && share.key.length >= 24 && share.key.length <= 256
      && typeof share?.device === 'string' && share.device.length >= 24 && share.device.length <= 64;
    if (!token && !validShare) return 401;
    // A whole-dashboard device (dash_share_all) or a Technicals scan device (dash_scan_ok, 6 Dec 2026) may read charts.
    const checkOne = async (path, body) => {
      const response = await call(path, null, body);
      await response.body?.cancel();
      return response.ok ? 200 : deniedOrUnavailable(response);
    };
    const checkShare = async () => {
      const [all, scan] = await Promise.all([
        checkOne('/rest/v1/rpc/dash_share_all', {p_k: share.key, p_device: share.device, p_fn: 'dash_feed_index', p_args: args}),
        allowScan ? checkOne('/rest/v1/rpc/dash_scan_ok', {p_k: share.key, p_device: share.device}) : 403,
      ]);
      return all === 200 || scan === 200 ? 200 : all === 503 || scan === 503 ? 503 : 403;
    };
    const checkUser = async () => {
      const [user, desk] = await Promise.all([
        call('/auth/v1/user', token), call('/rest/v1/rpc/dash_feed_index', token, args)
      ]);
      await desk.body?.cancel();
      if (!user.ok) {
        await user.body?.cancel();
        return user.status >= 500 || user.status === 429 ? 503 : 401;
      }
      const identity = await user.json();
      if (!identity?.id || identity.aud !== 'authenticated' || !identity.email_confirmed_at) return 401;
      if (desk.ok) return 200;
      // A protected preview can exercise its chart with a short-lived, chart-only
      // test identity. Production always requires the existing desk entitlement.
      if (allowScan && environment.VERCEL_ENV === 'preview' && identity.id === environment.A52_PREVIEW_READER_SUB
          && Date.parse(environment.A52_PREVIEW_READER_UNTIL || '') > Date.now()) return 200;
      return deniedOrUnavailable(desk);
    };
    const statuses = await Promise.all([...(token ? [checkUser()] : []), ...(validShare ? [checkShare()] : [])]);
    return statuses.includes(200) ? 200 : statuses.includes(503) ? 503 : Math.max(...statuses);
  };
}

export function createHandler(authorize, loadShard) {
  return async req => {
    if (req.method !== 'POST') return reply(405, {error:'Use POST.'});
    try {
      if (!req.headers.get('Content-Type')?.toLowerCase().startsWith('application/json'))
        return reply(415, {error:'A JSON request is required.'});
      const input = await readRequest(req);
      if (input === null) return reply(413, {error:'Chart request too large.'});
      let q;
      try { q = JSON.parse(input); } catch { return reply(400, {error:'Invalid JSON.'}); }
      if (!q || typeof q !== 'object' || Array.isArray(q)) return reply(400, {error:'Invalid chart selection.'});
      const token = req.headers.get('Authorization')?.match(/^Bearer ([^\s]+)$/i)?.[1];
      const status = await authorize(token, q.share);
      if (status !== 200) return reply(status, {error:status === 503 ? 'Chart access is temporarily unavailable.' : 'Sign in to Macro Desk to view private charts.'});
      const {asset, build, frame = 'D', horizon = '6M'} = q;
      if (typeof asset !== 'string' || !/^[A-Z0-9_]{1,32}$/.test(asset) || typeof build !== 'string' ||
          !/^[a-f0-9]{20}$/.test(build) || !['D','W'].includes(frame) || ![...HORIZONS,'ALL'].includes(horizon))
        return reply(400, {error:'Invalid chart selection.'});
      const {study} = q;
      if (study !== undefined && (typeof study !== 'string' || !/^[a-z][a-z0-9]{0,31}$/.test(study)))
        return reply(400, {error:'Invalid chart study.'});
      const data = await loadShard(build, asset, study, frame);
      if (!data) return reply(409, {error:'History is unavailable for this indicator snapshot.'});
      if (data.build !== build || data.shard.asset !== asset) throw Error('Inconsistent chart archive');
      const gzip = (req.headers.get('accept-encoding') || '').split(',').some(t => {
        const [name, quality = ''] = t.trim().toLowerCase().split(';');
        return name === 'gzip' && !/^\s*q=0(?:\.0*)?\s*$/.test(quality);
      });
      if (study) {
        if (!data.shard.studyParts) return reply(409, {error:'Studies are unavailable for this indicator snapshot.'});
        if (!Object.hasOwn(data.shard.studyParts[frame],study)) return reply(400, {error:'Unknown chart study.'});
        if (!data.studyData) throw new Error('Missing private study data');
        return chartReply(selectStudyWindow(data.shard,data,frame,horizon,study,data.studyData), gzip);
      }
      return chartReply(selectWindow(data.shard, data, frame, horizon), gzip);
    } catch {
      return reply(503, {error:'The private chart service is temporarily unavailable.'});
    }
  };
}
