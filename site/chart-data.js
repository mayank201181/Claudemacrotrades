// Same-origin private chart API. Supabase refreshes an existing desk session.
(() => {
  let client, getShare;
  async function request(path, body, signal) {
    const {data} = client ? await client.auth.getSession() : {data: {}};
    const token = data.session?.access_token;
    const {shareKey, device} = getShare?.() || {};
    const headers = {'Content-Type': 'application/json'};
    if (token) headers.Authorization = 'Bearer ' + token;
    if (shareKey && device) body.share = {key: shareKey, device};
    const response = await (window.MacroDeskRead || fetch)(path, {
      method: 'POST', headers, body: JSON.stringify(body), cache: 'no-store',
      credentials: 'same-origin', referrerPolicy: 'no-referrer', signal,
    });
    if (!response.ok) {
      const detail = await response.json().catch(() => ({}));
      const error = new Error(detail.error || 'Chart data could not be loaded.');
      error.status = response.status;
      throw error;
    }
    return response.json();
  }
  // History has no share entitlement, even on an approved chart device
  // with a desk login in another tab. Pin the shard to this reader and index.
  function shared() {
    const access = getShare?.();
    return !!(access?.shared || access?.shareKey);
  }
  async function historyReader(signal) {
    if (!client || shared()) return null;
    let user;
    async function read(meta) {
      const {data:{session}} = await client.auth.getSession();
      if (!meta) user = session?.user?.id;
      if (shared() || !user || !session?.access_token || session.user?.id !== user)
        throw Object.assign(Error('Desk session changed'), {status:401});
      const query = meta ? '?' + new URLSearchParams({id:meta.id, sha:meta.sha256}) : '';
      const response = await (window.MacroDeskRead || fetch)('/api/history/read' + query, {
        headers:{Authorization:'Bearer ' + session.access_token}, cache:'no-store',
        credentials:'omit', redirect:'error', referrerPolicy:'no-referrer', signal,
      });
      if (!response.ok) throw Object.assign(Error('History unavailable'), {status:response.status});
      return response.json();
    }
    const index = await read();
    if (index.version !== 1 || !Array.isArray(index.series)) throw Error('Invalid History index');
    return {series:new Map(index.series.map(meta => [meta.id,meta])), read};
  }

  // Native bars for an event in Movers. Keep the History units and earlier
  // sources, including close-only stretches. No private tape is cached here.
  async function historySeries(id, signal) {
    const reader = await historyReader(signal);
    const meta = reader?.series.get(id);
    if (!meta?.rows || !meta.sha256) return null;
    const data = await reader.read(meta);
    if (shared() || signal?.aborted) return null;
    const held = new Set(meta.quarantine?.filter(q => q.action === 'quarantine').map(q => q.date));
    const removed = data.withheld || [], fields = ['d','o','h','l','c'];
    const dates = removed.length ? data.d.concat(removed).sort() : data.d;
    if (data.id !== meta.id || !removed.every(d => held.has(d)) ||
        dates.length !== meta.rows || dates[0] !== meta.first || dates.at(-1) !== meta.last ||
        new Set(dates).size !== dates.length || data.d.some((d,i) => i && d <= data.d[i-1]) ||
        !fields.every(k => Array.isArray(data[k]) && data[k].length === data.d.length))
      throw Error('History revision mismatch');
    // Also protect against a response that predates the withholding.
    if (held.size) {
      const keep = data.d.map(d => !held.has(d));
      for (const k of fields) data[k] = data[k].filter((_,i) => keep[i]);
      data.rolls = (data.rolls || []).filter(d => !held.has(d));
    }
    if (!data.c.every(Number.isFinite)) throw Error('Missing History close');
    return {meta, data};
  }

  // Only load the join/aggregation code for a computed series or a request
  // beyond the native windows. Cache no observations or session credentials.
  async function tapes() {
    if (!window.MacroDeskChartTapes) await import('./chart-tapes.js');
    return window.MacroDeskChartTapes;
  }
  async function chart(asset, q) {
    const load = (id, frame, horizon, study) =>
      window.MacroDeskChartData.load(id,frame,horizon,q.signal,q.build,study);
    if (asset.legs) return (await tapes()).computed(asset,q,load,historyReader);
    const data = await load(q.asset,q.frame,q.horizon,q.study);
    if (q.study || !data.bars?.length || (q.horizon !== 'ALL' && data.horizon === q.horizon)) return data;
    return (await tapes()).extended(asset,q,load,historyReader,data);
  }

  window.MacroDeskChartData = {
    chart, shared, historySeries,
    watchMoves(clear) {
      if (!client || shared()) return;
      const sub = client.auth.onAuthStateChange?.(event => {
        if (event === 'SIGNED_OUT' || event === 'SIGNED_IN' || event === 'USER_UPDATED') clear();
      });
      return () => sub?.data.subscription.unsubscribe();
    },
    async movesCloses(frame, stamp, date) {
      if (!client || shared()) return;
      const session = async () => (await client.auth.getSession()).data.session;
      const user = await session();
      if (!user?.access_token || !user.user?.id || shared()) return;
      const query = new URLSearchParams({frame,built_at:stamp,date});
      const res = await fetch('/api/moves/closes?' + query, {
        headers:{Authorization:'Bearer ' + user.access_token}, credentials:'omit', cache:'no-store',
        redirect:'error', referrerPolicy:'no-referrer', signal:AbortSignal.timeout(6000)
      });
      if (!res.ok) return;
      const data = await res.json();
      if ((await session())?.user?.id === user.user.id && !shared() &&
          data.built_at === stamp && data.date === date) return data.rows;
    },
    loadCountry(country, indicator, sha) {
      return request('/api/countries/history', {country, indicator, sha});
    },
    configure(supabaseClient, _config, share = {}) {
      client = supabaseClient;
      getShare = typeof share === 'function' ? share : () => share;
    },
    async load(asset, frame, horizon, signal, build, study) {
      const body = {asset, frame, horizon, build};
      if (study !== undefined) body.study = study;
      return request('/api/technicals/candles', body, signal);
    },
  };
})();
