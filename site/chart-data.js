// Same-origin private chart API. Supabase refreshes an existing desk session.
(() => {
  let client, getShare;
  window.MacroDeskChartData = {
    configure(supabaseClient, _config, share = {}) {
      client = supabaseClient;
      getShare = typeof share === 'function' ? share : () => share;
    },
    async load(asset, frame, horizon, signal, build, study) {
      const {data} = client ? await client.auth.getSession() : {data: {}};
      const token = data.session?.access_token;
      const {shareKey, device} = getShare?.() || {};
      const headers = {'Content-Type': 'application/json'};
      if (token) headers.Authorization = 'Bearer ' + token;
      const body = {asset, frame, horizon, build};
      if (study !== undefined) body.study = study;
      if (shareKey && device) body.share = {key: shareKey, device};
      const response = await fetch('/api/technicals/candles', {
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
    },
  };
})();
