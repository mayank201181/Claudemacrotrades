// Private daily tapes only. Nothing in the public Trend summary is a price.
(() => {
  'use strict';
  const finite = Number.isFinite;
  const day = d => /^\d{4}-\d\d-\d\d$/.test(d) && finite(Date.parse(d)) && new Date(d).toISOString().slice(0,10) === d;
  const earlier = 'Technicals only · longer history in Historical data';
  const mondayToFriday = d => {
    const date = new Date(d);
    date.setUTCDate(date.getUTCDate() + (12 - date.getUTCDay()) % 7);
    return date.toISOString().slice(0,10);
  };
  function start(end, period) {
    if (period === 'ALL') return '';
    const [y,m,d] = end.split('-').map(Number);
    const months = parseInt(period,10) * (period.endsWith('Y') ? 12 : 1);
    const date = new Date(Date.UTC(y,m-months,0));
    date.setUTCDate(Math.min(d,date.getUTCDate()));
    return date.toISOString().slice(0,10);
  }

  // Aggregate only observed values. A close-only day makes the whole week's
  // range unknown. Friday labels follow the Technicals W-FRI convention.
  function weekly(rows, through, fx = false) {
    const weeks = [];
    let count = 0;
    for (const [date,o,h,l,c] of rows) {
      const stamp = mondayToFriday(date);
      if (stamp > through) break;
      const last = weeks.at(-1);
      if (last?.[0] !== stamp) {
        if (fx && count && count !== 5) weeks.pop();
        weeks.push([stamp,o,h,l,c]);
        count = 1;
      } else {
        count++;
        if (finite(o) && finite(last[1])) {
          last[2] = Math.max(last[2],h);
          last[3] = Math.min(last[3],l);
        } else last[1] = last[2] = last[3] = null;
        last[4] = c;
      }
    }
    if (fx && count !== 5) weeks.pop();
    return weeks;
  }

  // The History registry retired these exact benchmark IDs into official
  // government nodes. History quotes them in %, Technicals in basis points.
  function metadata(reader, id) {
    const node = /^(US|JP|AU)(\d+Y)$/.exec(id);
    return reader.series.get(id) || (node && reader.series.get('CRV_' + node[1] + '_GOV_' + node[2]));
  }
  // Report the actual private ranges on Daily / Max. The History index
  // includes withheld dates and any prefix under a different convention.
  function coverage(id, bars, meta) {
    const native = bars.length ? 'Technicals · ' + bars.length + ' bars · ' + bars[0][0] + ' – ' + bars.at(-1)[0]
      : 'No Technicals bars';
    const history = meta?.rows ? 'Historical data · ' + meta.rows + ' indexed · ' + meta.first + ' – ' + meta.last
      : 'No Historical data listed';
    return [id + ' · ' + native, history].join('\n');
  }
  function compatible(asset, data, meta) {
    const id = asset.id;
    if (meta.source === 'Yahoo Finance' && asset.underlying && meta.symbol !== asset.underlying) return false;
    if (asset.group?.startsWith('FX') && id !== 'DXY')
      return meta.asset_class === 'FX' && meta.unit === 'price' &&
        /^(Dukascopy bid|Yahoo hourly), NY 17:00$/.test(meta.source);
    if (data.unit === 'bp') {
      if (meta.asset_class !== 'Rates' || !['bp','%'].includes(meta.unit)) return false;
      if (data.printSessions) return meta.source === 'DTCC SDR 5Y median';
      if (meta.sub_class === 'Spread') return meta.source === 'Same-date yield difference';
      if (id === 'HUF5YIRS') return meta.source === 'MNB BIRS fixing';
      if (/^EU\d+Y$/.test(id)) return meta.source === 'ECB AAA spot curve';
      // A benchmark issue and an official constant-maturity curve are distinct.
      const source = data.yieldSources?.[0]?.[1] || '';
      return (meta.source === 'US Treasury' && source.startsWith('US Treasury par curve')) ||
        (meta.source === 'Japan MoF' && source.startsWith('Japan MOF 15:00 JST')) ||
        (meta.source === 'Bundesbank' && source.startsWith('Bundesbank current benchmark')) ||
        (meta.source === 'RBA' && source.startsWith('RBA F2 interpolated'));
    }
    if (meta.unit === '%') return meta.sub_class === 'Volatility index' && meta.source === 'Yahoo Finance';
    if (meta.unit !== 'price') return false;
    return meta.source === 'Yahoo Finance' || (id === 'CSI300' && meta.source === 'China Securities Index');
  }

  async function historyBars(reader, meta) {
    const raw = await reader.read(meta);
    const held = new Set(meta.quarantine?.filter(x => x.action === 'quarantine').map(x => x.date));
    const withheld = raw.withheld || [];
    const dates = withheld.length ? raw.d.concat(withheld).sort() : raw.d;
    if (raw.id !== meta.id || !Array.isArray(raw.d) || !withheld.every(d => held.has(d)) ||
        dates.length !== meta.rows || dates[0] !== meta.first || dates.at(-1) !== meta.last ||
        !['o','h','l','c'].every(k => Array.isArray(raw[k]) && raw[k].length === raw.d.length) ||
        new Set(dates).size !== dates.length) throw Error('History revision mismatch');
    // Never extend a New York close with noon/reference fixings. Earlier
    // exchange closes can be used only for the identical cash series.
    const usePrefix = (meta.prefix === 'Stooq' && meta.sub_class === 'Index') ||
      (meta.prefix === 'Hang Seng Indexes' && meta.id === 'HSTECH') ||
      (meta.prefix === 'Cboe' && meta.sub_class === 'Volatility index') ||
      (meta.prefix === 'Fed H.15 via FRED' && meta.source === 'US Treasury');
    if ((meta.prefix || meta.prefix_last) && (!day(meta.primary_first) ||
        (meta.prefix_last && (!day(meta.prefix_last) || meta.prefix_last >= meta.primary_first))))
      throw Error('Unknown primary boundary');
    const scale = meta.asset_class === 'Rates' && meta.unit === '%' ? 100 : 1;
    const rows = [];
    raw.d.forEach((d,i) => {
      if (!day(d) || (i && d <= raw.d[i-1])) throw Error('Invalid History dates');
      if (held.has(d) || (!usePrefix && d < meta.primary_first)) return;
      const c = raw.c[i], o = raw.o[i], h = raw.h[i], l = raw.l[i];
      if (!finite(c)) throw Error('Missing History close');
      if (o === null && h === null && l === null) rows.push([d,null,null,null,c*scale]);
      else if ([o,h,l].every(finite) && h >= Math.max(o,c) && l <= Math.min(o,c))
        rows.push([d,o*scale,h*scale,l*scale,c*scale]);
      else throw Error('Invalid History range');
    });
    return rows;
  }

  // Check the same session at the exact join. Use the preceding twenty
  // true ranges. Without a measurable range only identical closes can pass.
  function agrees(rows, i, close) {
    if (i < 1) return false;
    const gap = Math.abs(rows[i][4]-close);
    if (!gap) return true;
    if (i < 21) return false;
    let total = 0;
    for (let j=i-20; j<i; j++) {
      const [,,high,low] = rows[j], prior = rows[j-1][4];
      if (!finite(high) || !finite(low)) return false;
      total += Math.max(high,prior) - Math.min(low,prior);
    }
    return gap <= total / 40;
  }

  function validate(asset, data, frame, build) {
    const end = frame === 'D' ? asset.daily : asset.weekly;
    if (data.asset !== asset.id || data.frame !== frame || data.build !== build ||
        !Array.isArray(data.bars) || (end && data.bars.length && data.bars.at(-1)[0] !== end) ||
        data.bars.some(([d,,,,c],i) => !day(d) || !finite(c) || (i && d <= data.bars[i-1][0])))
      throw Error('Inconsistent Technicals release');
    return data;
  }
  async function full(asset, frame, build, load, initial) {
    const data = initial?.horizon === 'ALL' ? initial : await load(asset.id,frame,'ALL');
    if (data.bars?.length && data.horizon !== 'ALL') throw Error('Incomplete Technicals history');
    return validate(asset,data,frame,build);
  }
  async function extend(asset, data, from, getReader, daily) {
    if (!data.bars.length || (from && from >= data.bars[0][0])) return data;
    try {
      const reader = await getReader();
      if (!reader) return data;
      const meta = metadata(reader,asset.id);
      if (!from && data.frame === 'D') data = {...data, coverage:coverage(asset.id,data.bars,meta)};
      if (!meta?.rows || !meta.sha256 || meta.first >= data.bars[0][0]) return data;
      const native = data.frame === 'D' ? data : await daily();
      if (!native.bars.length || !compatible(asset,native,meta)) return {...data,note:earlier};
      const [cut,,,,close] = native.bars[0];
      if (meta.first >= cut) return data;
      const rows = await historyBars(reader,meta);
      const i = rows.findIndex(r => r[0] === cut);
      if (!agrees(rows,i,close)) return {...data,note:earlier};
      const boundary = data.bars[0][0];
      let prefix = rows.slice(0,i);
      if (data.printSessions) prefix = prefix.map(([d,,,,c]) => [d,null,null,null,c]);
      if (data.frame === 'W') {
        // Never rebuild a missing native week, mix sources inside one
        // candle or use a week left-censored by the start of History.
        const first = new Date(rows[0][0]).getUTCDay() === 1 ? '' : mondayToFriday(rows[0][0]);
        const last = mondayToFriday(cut);
        prefix = weekly(prefix,boundary,asset.group?.startsWith('FX') && asset.id !== 'DXY')
          .filter(r => r[0] > first && r[0] < last && r[0] < boundary);
      }
      if (!prefix.length) return {...data,note:earlier};
      const origin = prefix[0][0] < meta.primary_first ? meta.prefix + ' / ' + meta.source : meta.source;
      const note = 'Historical data · ' + origin + ' before ' + boundary + ' · Technicals from ' + boundary;
      return {...data, bars:prefix.concat(data.bars), splices:[boundary], note,
        ...(data.printSessions ? {printSessions:prefix.concat(data.printSessions)} : {})};
    } catch (err) {
      if (err.name === 'AbortError') throw err;
      return {...data,note:'Technicals only · Historical data could not be verified'};
    }
  }

  async function extended(asset,q,load,historyReader,initial) {
    const data = await full(asset,q.frame,q.build,load,initial);
    if (!data.bars.length) return data;
    const from = start((data.printSessions || data.bars).at(-1)[0],q.horizon);
    const result = await extend(asset,data,from,() => historyReader(q.signal),
      () => full(asset,'D',q.build,load));
    return {...result, horizon:q.horizon, nativeHorizon:'ALL', visibleFrom:from,
      ...(result.printSessions ? {printSessions:result.printSessions.filter(r => r[0] >= from)} : {})};
  }

  async function computed(asset,q,load,historyReader) {
    let index;
    const reader = () => index ||= historyReader(q.signal);
    const empty = reason => ({asset:asset.id, build:q.build, frame:q.frame, horizon:q.horizon,
      bars:[], unavailable:reason});
    async function leg(a) {
      // JP2Y is a History-only tenor. Never substitute the JP10Y calendar
      // proxy for this leg. All other legs use the same build as the sheet.
      if (!a.daily && a.id === 'JP2Y') {
        const source = await reader();
        if (!source) throw Object.assign(Error('Sign in for History'),{status:401});
        const meta = metadata(source,a.id);
        if (!meta?.rows || !meta.sha256 || meta.source !== 'Japan MoF' ||
            meta.asset_class !== 'Rates' || !['%','bp'].includes(meta.unit)) return null;
        return {bars:await historyBars(source,meta), unit:'bp', coverage:coverage(a.id,[],meta),
          status:meta.stale || (meta.status && meta.status !== 'ok') ? 'stale' : 'fresh',
          note:'Historical data · Japan MoF'};
      }
      const data = await full(a,'D',q.build,load);
      if (!data.bars.length || (asset.spread ? data.unit !== 'bp' : data.unit === 'bp')) return null;
      return extend(a,data,start(data.bars.at(-1)[0],q.horizon),reader);
    }
    const feeds = await Promise.all(asset.legs.map(a => leg(a).catch(err => {
      if (err.status === 404) return null;
      throw err;
    })));
    const missing = asset.legs.filter((a,i) => !feeds[i]?.bars.length);
    if (missing.length) return empty('Missing leg: ' + missing.map(a => a.id).join(', '));
    const right = new Map(feeds[1].bars.map(r => [r[0],r[4]]));
    const aligned = [];
    for (const [date,,,,a] of feeds[0].bars) {
      const b = right.get(date);
      if (!finite(b) || (!asset.spread && !b)) continue;
      const c = asset.spread ? a-b : a/b;
      if (finite(c)) aligned.push([date,null,null,null,c]);
    }
    if (!aligned.length) return empty('No shared close dates for ' + asset.legs.map(a => a.id).join(' and '));
    // Intersect daily observations before taking weekly closes. Two local
    // weekly bars can end on different days despite identical Friday labels.
    const end = aligned.at(-1)[0];
    const bars = q.frame === 'D' ? aligned : weekly(aligned,end);
    const from = start(bars.at(-1)?.[0] || end,q.horizon);
    const notes = ['Close-only ' + (asset.spread ? 'spread' : 'ratio') + ' · ' + asset.name + ' on shared dates'];
    const markers = new Set();
    feeds.forEach((feed,i) => {
      // Intersection can discard an entire prefix from one of the legs.
      const cut = feed.splices?.[0];
      if (cut && (aligned[0][0] >= cut || from >= cut)) return;
      if (feed.note) notes.push(asset.legs[i].id + ' · ' + feed.note);
      const marker = cut && bars.find(r => r[0] >= cut)?.[0];
      if (marker) markers.add(marker);
    });
    const stale = feeds.some(f => f.status !== 'fresh') ||
      asset.legs.some(a => a.retained || a.sessions_behind > 0 || (a.status && a.status !== 'fresh'));
    return {asset:asset.id, build:q.build, frame:q.frame, horizon:q.horizon, visibleFrom:from, bars,
      available:{D:['ALL'],W:mondayToFriday(aligned[0][0]) <= end ? ['ALL'] : []},
      note:notes.join(' · '), splices:[...markers],
      coverage:!from && q.frame === 'D' ? feeds.map(f => f.coverage).filter(Boolean).join('\n') : '',
      unit:asset.spread ? 'bp' : 'ratio', status:stale ? 'stale' : 'fresh'};
  }

  window.MacroDeskChartTapes = {computed, extended};
})();
