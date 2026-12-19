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
    const response = await fetch(path, {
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
      const response = await fetch('/api/history/read' + query, {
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
    chart, shared,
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
