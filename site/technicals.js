/* Indicator-first Technicals. All values and rankings refer to completed bars. */
(() => {
  'use strict';
  function h4Expire(d) {
    // A 4-hour document the hourly job has not refreshed is not current (Codex P1 on #543). The job runs hourly
    // Sun-Fri UTC, so allow 3 hours on those days and up to 30 hours across the Saturday gap.
    if (!d || !d.assets) return d;
    const now = new Date(Date.now()), age = (now - Date.parse(d.generated_utc)) / 36e5;
    const max = now.getUTCDay() === 6 || (now.getUTCDay() === 0 && now.getUTCHours() < 23) ? 30 : 3;
    if (!(age >= 0 && age <= max)) d.expired = true;
    return d;
  }

  const BASE = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/technicals-data/';
  const GROUPS = ['All', 'FX G10', 'FX Asia/EM', 'Metals', 'Indices', 'Commodities', 'Rates'];
  const FRAMES = {D: 'Daily', W: 'Weekly'};
  const SIDES = {bull: 'Bullish', bear: 'Bearish', neutral: 'Neutral'};
  const TITLES = {bull: 'Top bullish', bear: 'Top bearish', fresh: 'Most flagged, latest bars'};
  // Only offer windows the publisher measured for this release.
  const freshKey = (win) => (win === 2 ? 'fresh' : 'fresh' + win);
  const freshOf = (vote, win) => vote[freshKey(win)];
  const SORTS = {high: 'Extension p ↓', low: 'Extension p ↑', new: 'Newly flagged'};
  const continuous = study => !['Pattern','Direction','Count'].includes(study.unit);
  // The published DeMark identifiers and signs stay intact. Describe the move on screen.
  const description = (study, text) => study.id === 'td' ?
    String(text ?? '').replace(/\bbuy\b/ig,'Downside').replace(/\bsell\b/ig,'Upside') : text;
  const limits = frame => frame === 'D' ? [252,1260] : [52,260];
  const DASH = '—';
  const US_CURVE_LEGS = {US2Y10Y: '10Y minus 2Y', US5Y30Y: '30Y minus 5Y', US2Y30Y: '30Y minus 2Y'};
  const HISTORY_NOTES = {
    USDCNH: 'The source retains anomalous USD/CNH bars from 15 Dec 2025 to 7 Jan 2026. These ranges can distort annual extremes and longer weekly readings.',
    AUDCNH: 'The source retains two anomalous highs in March and August 2025. Weekly ATR-based readings and the ADX/DMI state are sensitive to those bars.'
  };
  function historyNote(asset, frame) {
    if (!asset.historyWarning || (asset.id === 'AUDCNH' && frame === 'D')) return '';
    return HISTORY_NOTES[asset.id] || '';
  }
  const signed = value => value > 0 ? '+' + value : String(value);
  const compareId = (left, right) => left < right ? -1 : left > right ? 1 : 0;
  const reading = value => {
    if (!Number.isFinite(value)) return DASH;
    return String(Number(value.toFixed(value !== 0 && Math.abs(value) < 0.001 ? 6 : 3)));
  };
  const frameDate = (asset, tf) => tf === 'D' ? asset.daily : (asset.weeklySession || asset.weekly);
  const DAY = 86400000;
  const sgtToday = () => Math.floor((Date.now() + 8 * 3600000) / DAY) * DAY;
  const iso = t => new Date(t).toISOString().slice(0, 10);
  const fxHoliday = t => ['01-01', '12-25'].includes(iso(t).slice(5));
  const ny = new Intl.DateTimeFormat('en-US', {timeZone:'America/New_York', year:'numeric',
    month:'numeric', day:'numeric', hour:'numeric', hourCycle:'h23'});
  let rollHour, rollDate, localHour;
  function nyClose(bell) {
    const hour = Math.floor(Date.now() / 3600000);
    if (rollHour !== hour) {
      const p = Object.fromEntries(ny.formatToParts(Date.now()).map(v => [v.type,v.value]));
      rollDate = Date.UTC(+p.year, p.month - 1, +p.day);
      localHour = +p.hour;
      rollHour = hour;
    }
    return rollDate - (localHour < bell ? DAY : 0);
  }
  function sessionLag(asset, frame, date = frameDate(asset, frame)) {
    if (!date || !Number.isFinite(Date.parse(date))) return null;
    const floor = frame === 'D' && Number.isInteger(asset.sessions_behind) ? asset.sessions_behind : 0;
    const fx = asset.group?.startsWith('FX') && asset.id !== 'DXY';
    let due = sgtToday() - DAY;
    const bell = asset.calendars ? (asset.calendars.includes('SPX') ? 16 : 17) : asset.id === 'MOVE' ? 18 :
      /^(SPX|NDX|RTY|EWZ|CPER|TLT|GLD|USO)$/.test(asset.id) ? 16 :
      fx || /^(DXY|XAUUSD|XAGUSD|WTI|BRENT|NATGAS|GOLD_FUT|SILVER_FUT|COPPER|VIX|VXN|OVX|DFII10|T10YIE|USD5YSPREAD|US\d+Y(?:\d+Y)?)$/.test(asset.id) ? 17 : 0;
    if (bell) due = Math.min(due, nyClose(bell));
    if (frame === 'W') {
      due -= ((new Date(due).getUTCDay() + 2) % 7) * DAY;
      while (fx && [0,1,2,3,4].some(i => fxHoliday(due - i * DAY))) due -= 7 * DAY;
    }
    if (window.MacroDeskLag?.calendar) {
      // Difference through the Friday label counts the actual last session
      // for each venue, including weeks with a Thursday close.
      const lag = d => window.MacroDeskLag(d, ...(asset.calendars || [asset.id]));
      return Math.max(0, floor, lag(date) - lag(iso(due)));
    }
    // Standalone or rolling deployment with an older shared helper.
    let n = 0;
    for (let t = Date.parse(date) + DAY; t <= due; t += DAY) {
      const w = new Date(t).getUTCDay();
      if (w && w < 6 && !(fx && fxHoliday(t))) n++;
    }
    return Math.max(floor, n);
  }

  async function fetchFile(path, build, signal) {
    const url = BASE + path + (build ? '?v=' + encodeURIComponent(build) : '');
    const response = await (window.MacroDeskRead || fetch)(url, {cache: 'no-cache', credentials: 'omit', signal});
    if (!response.ok) throw Error('HTTP ' + response.status);
    return response.json();
  }

  // A stale CDN result must never lend a current percentile to a different bar.
  function matches(snapshot, extra) {
    if (extra?.schema !== 1 || extra.build_id !== snapshot.build_id || !snapshot.snapshot_utc ||
        extra.as_of !== snapshot.snapshot_utc || !extra.rows) return false;
    const catalog = new Map(snapshot.studies.map(s => [s.id, s]));
    return snapshot.assets.every(asset => {
      const row = extra.rows[asset.id];
      if (!row || row.as_of !== extra.as_of || row.last_bar_date !== asset.daily ||
          row.sessions_behind !== asset.sessions_behind || row.status !== asset.status) return false;
      return Object.keys(FRAMES).every(frame => {
        const item = row[frame], vote = snapshot.confluence[frame][asset.id];
        if (!item) return item === null && !frameDate(asset, frame);
        const [min, max] = limits(frame);
        const rank = pair => Array.isArray(pair) && pair.length === 2 &&
          Number.isInteger(pair[1]) && pair[1] >= 0 && pair[1] <= max && (pair[0] === null ||
          (pair[1] >= min && Number.isFinite(pair[0]) && pair[0] >= 0 && pair[0] <= 100));
        return item.net === (vote.available ? vote.net : null) &&
          [item.change_1,item.change_5].every(d => d === null || (Number.isInteger(d) && Math.abs(d) <= 10)) &&
          Array.isArray(item.new) && new Set(item.new).size === item.new.length &&
          item.new.every(id => catalog.has(id)) && (asset.retained || vote.fresh1 == null ||
          new Set(item.new.map(id => catalog.get(id).family)).size === vote.fresh1) &&
          rank(item.extension20) && item.ranks && typeof item.ranks === 'object' && !Array.isArray(item.ranks) &&
          Object.entries(item.ranks).every(([id,r]) => catalog.has(id) && continuous(catalog.get(id)) && rank(r));
      });
    });
  }

  // Short chip labels so every study fits on a phone in a few wrapped rows (owner, 5 Dec 2026); full name in the title.
  const SHORT = {rsi:'RSI', macd:'MACD', bollinger:'Bollinger', donchian20:'Donchian 20', donchian55:'Donchian 55',
    sma50200:'50/200', sma535:'5/35', ichimoku:'Ichimoku', outside:'Outside bar', stochastic:'Stochastic',
    adx:'ADX/DMI', td:'DeMark 9/13', sar:'SAR', supertrend:'Supertrend', ema2050:'EMA 20/50', stretch200:'vs 200d',
    highlow52:'52w hi/lo', keltner:'Keltner', cci:'CCI', willr:'Williams %R', contraction:'Inside/NR',
    reversal:'Key reversal', momentum12:'12m mom'};

  // Pegged or tightly managed pairs: left out of every ranking, board and picker (owner, 4 Dec 2026).
  const PEGGED = new Set(['USDTRY', 'USDHKD']);

  function sortBoard(rows, side, win = 2) {
    return rows.filter(({vote}) => side === 'fresh' ? freshOf(vote, win) > 0 :
      (side === 'bull' ? vote.net > 0 : vote.net < 0)).sort((a, b) => {
      const primary = side === 'fresh' ? freshOf(b.vote, win) - freshOf(a.vote, win) :
        (side === 'bull' ? b.vote.net - a.vote.net : a.vote.net - b.vote.net);
      return primary || b.vote.fresh - a.vote.fresh ||
        Math.abs(b.vote.net) - Math.abs(a.vote.net) || compareId(a.asset.id, b.asset.id);
    }).slice(0, 20);
  }

  // Trend uses the same release, clock, warnings, icon and private chart loader.
  async function chartIndex() {
    const snapshot = await fetchFile('indicators.json');
    if (snapshot.schema !== 1 || !snapshot.build_id || !Array.isArray(snapshot.assets) || !Array.isArray(snapshot.studies)) {
      throw Error('Unsupported snapshot');
    }
    return snapshot;
  }

  function chartStatus(index, asset, frame) {
    const state = frame === 'D' ? asset.status : asset.weeklyStatus;
    if (!frameDate(asset, frame)) return 'unavailable';
    if (asset.retained || (frame === 'D' && asset.sessions_behind > 0)) return 'stale';
    // Offline snapshots without the dashboard clock retain their as-of ranking.
    if (state !== 'fresh' || !index.snapshot_utc || !window.MacroDeskLag) return state;
    const n = sessionLag(asset, frame);
    return n === null ? 'unavailable' : n ? 'stale' : 'fresh';
  }

  function chartButton(asset, safe, labelled = false) {
    return `<button type="button" class="ti-chart-button" data-chart="${safe(asset.id)}" aria-label="Open ${safe(asset.id)} chart" title="Open chart"><svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M5 3v4m0 6v5m7-13v6m0 5v5m7-19v5m0 5v6"/><path d="M3 7h4v6H3zM10 11h4v5h-4zM17 7h4v5h-4z"/></svg>${labelled ? 'Chart' : ''}</button>`;
  }

  function chartOptions(index, asset, owner, loadChart) {
    const shared = {load:loadChart || (q => window.MacroDeskChartData.chart(asset, q)),
      build:index.build_id, owner, catalog:index.studies};
    if (asset.legs) return {...shared, sessionLag:(frame, last) => sessionLag(asset,frame,last)};
    return {...shared,
      sessionLag: frame => sessionLag(asset,frame), barStatus: frame => chartStatus(index,asset,frame),
      historyNote: frame => [historyNote(asset, frame), frameDate(asset,frame) === asset.daily && asset.bar_note].filter(Boolean).join(' ')};
  }

  async function render(el, {esc, active, loadChart}) {
    const host = document.createElement('article');
    host.className = 'ti';
    host.innerHTML = '<p role="status">Loading technical studies…</p>';
    el.replaceChildren(host);
    const here = () => el.contains(host) && active();
    const attention = window.MacroDeskAttention?.create('technicals',here,'Studies');
    const safe = value => esc(String(value ?? ''));
    let index, studies, assets, currentStudy = '', assetId = '', tf = 'D', group = 'All', freshWin = 2;
    let comparisons, issue, sort = '';
    let dwFilter = 'all', dwSort = 'read', dwDir = 1;
    let ovSide = 'all', ovSort = 'abs', ovDir = -1, ovFlip = 0, ovTf = '', h4doc, h4err = '';
    const H4_URL = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/technicals-h4-data/h4.json';
    let h4Ready;
    function loadH4() {
      if (h4doc || h4doc === null || h4err) return;
      h4doc = null;
      h4Ready = (window.MacroDeskRead || fetch)(H4_URL, {cache:'no-cache', credentials:'omit'}).then(r => { if (!r.ok) throw Error('HTTP ' + r.status); return r.json(); })
        .then(d => {
          if (!d?.assets) throw Error('Missing 4-hour snapshot');
          h4doc = h4Expire(d);
          if (!h4doc.expired && here()) {
            const timer = window.setInterval(() => {
              if (!here() || h4doc !== d) window.clearInterval(timer);
              else if (h4Expire(d).expired) {
                window.clearInterval(timer);
                if (!assetId && !currentStudy && ovTf === 'H4') draw();
              }
            }, 60000);
          }
        })
        .catch(() => { h4doc = undefined; h4err = '4-hour data unavailable.'; })
        .finally(() => {
          if (!here()) return;
          if (!assetId && !currentStudy && ovTf === 'H4') draw();
          else mountAttention();
        });
    }
    let version = 0, cache = new Map(), restoreRow = '', restoreScroll = 0;
    // Direction of each newly flagged study (owner's ask 18 Dec 2026: how many new signals are bullish vs bearish).
    // Sides come from the flag definitions in each study shard; loaded once per build, only for the Newly flagged list.
    let sideMap = null, sideMapBuild = '', sideBuild = '', newWin = 1, newOrder = 'consensus';
    async function loadSides() {
      const build = index.build_id;
      if (sideBuild === build) return;
      sideBuild = build;
      if (sideMapBuild !== build) { sideMap = null; sideMapBuild = ''; }
      try {
        const shards = await Promise.all(index.studies.map(st => {
          const path = 'indicator-studies/' + encodeURIComponent(st.id) + '.json';
          if (!cache.has(path)) cache.set(path, fetchFile(path, build));
          return cache.get(path);
        }));
        if (index.build_id !== build || shards.some((sh,i) => sh.build_id !== build || sh.study !== index.studies[i].id)) { sideBuild = ''; return; }
        // Per asset, frame and study: [side, age in bars] of every flag (cell[3] ages run in study.flags order; 0 = latest bar).
        const map = new Map();
        shards.forEach((sh,i) => {
          const st = index.studies[i], keys = Object.keys(st.flags || {});
          for (const [id,row] of Object.entries(sh.rows || {})) for (const f of Object.keys(FRAMES)) {
            const ages = row?.[f]?.[3];
            if (!Array.isArray(ages) || ages.length !== keys.length) continue;
            const fl = keys.map((k,j) => [st.flags[k].side, ages[j]]).filter(([sd,age]) => sd && Number.isInteger(age) && age >= 0 && age < 5);
            if (fl.length) map.set(id + '|' + f + '|' + st.id, fl);
          }
        });
        sideMap = map; sideMapBuild = build;
        if (here() && !assetId && !currentStudy && sort) draw();
      } catch (err) { sideBuild = ''; }
    }
    // Directions are only read for the build they were computed from; a newer index shows plain names until its shards load.
    const sidesReady = () => !!sideMap && sideMapBuild === index.build_id;
    // A study counts once per window: its most recent directional flag inside the last `win` bars sets the side
    // (bull and bear on that same bar = mixed); only neutral flags in the window = neutral; nothing in the window = not new.
    function sideOf(asset, frame, study, win = newWin) {
      if (!sidesReady()) return null;
      const fl = (sideMap.get(asset + '|' + frame + '|' + study) || []).filter(([,age]) => age < win);
      if (!fl.length) return null;
      const dir = fl.filter(([sd]) => sd === 'bull' || sd === 'bear');
      if (!dir.length) return 'neutral';
      const last = Math.min(...dir.map(([,age]) => age)), at = new Set(dir.filter(([,age]) => age === last).map(([sd]) => sd));
      return at.size > 1 ? 'mixed' : [...at][0];
    }
    function newStudies(asset, frame, item) {
      if (newWin === 1 && !sidesReady()) return item.new;
      return index.studies.map(st => st.id).filter(id => sideOf(asset, frame, id));
    }
    function tally(asset, frame, ids) {
      const n = {bull:0, bear:0, neutral:0, mixed:0, total:ids.length};
      for (const id of ids) { const sd = sideOf(asset, frame, id); if (sd) n[sd]++; }
      return n;
    }
    // Owner's ask 18 Dec 2026: rank by agreement, not by the raw count. Consensus = |bull - bear| first, then the share of
    // directional new flags on the leading side, then the total. 4↑0↓ > 4↑2↓ > 1↑0↓ > 4↑3↓.
    function consensusKey(n) {
      const dir = n.bull + n.bear, net = n.bull - n.bear;
      const lead = newOrder === 'bull' ? net : newOrder === 'bear' ? -net : Math.abs(net);
      const share = !dir ? 0 : newOrder === 'bull' ? n.bull / dir : newOrder === 'bear' ? n.bear / dir : Math.max(n.bull, n.bear) / dir;
      return [lead, share, n.total];
    }
    const SIDE_MARK = {bull:'↑', bear:'↓', neutral:'○', mixed:'↕'};
    const status = (asset, frame) => chartStatus(index, asset, frame);
    let disposeChart;
    const expanded = new Set();

    const fields = (a, frame) => a.retained ? null : comparisons?.[a.id]?.[frame];
    const pickerStatus = a => {
      const s = status(a,tf);
      return s === 'fresh' ? '' : ' · ' + FRAMES[tf] + ' ' + safe(s || 'unavailable');
    };

    const chips = (kind, choices, selected) => choices.map(([id, label]) =>
      `<button type="button" data-${kind}="${safe(id)}" aria-pressed="${selected === id}"${kind === 'study' && studies.has(id) ? ` title="${safe(studies.get(id).name)}"` : ''}>${safe(label)}</button>`
    ).join('');
    const picker = () => '<label class="ti-picker"><span>Asset card</span><select data-picker>' +
      '<option value="">Choose an asset</option>' + GROUPS.slice(1).map(g =>
        `<optgroup label="${safe(g)}">${index.assets.filter(a => a.group === g).map(a =>
          `<option value="${safe(a.id)}"${a.id === assetId ? ' selected' : ''}>${safe(a.id)}${pickerStatus(a)}${a.name && a.name !== a.id ? ' · ' + safe(a.name) : ''}</option>`
        ).join('')}</optgroup>`).join('') + '</select></label>';

    function controls() {
      const studyChoices = [['', 'Confluence'], ...index.studies.map(s => [s.id, SHORT[s.id] || s.name])];
      const order = !assetId && comparisons ? `<label class="ti-picker"><span>Sort by</span><select data-sort>
        <option value="">${currentStudy ? 'Reading' : 'Leaders'}</option>${Object.entries(SORTS).map(([id,title]) =>
          `<option value="${id}"${id === sort ? ' selected' : ''}>${title}</option>`).join('')}</select></label>` : '';
      return `<header class="ti-heading"><h1>Technicals</h1>
        <div class="ti-frames" role="group" aria-label="Timeframe">${Object.entries(FRAMES).map(([id, name]) =>
          `<button type="button" data-frame="${id}" title="${assetId ? 'Asset cards show both timeframes' : name}" aria-label="${name}" aria-pressed="${Boolean(assetId) || id === tf}"${assetId ? ' disabled' : ''}>${id}</button>`).join('')}</div>
        <p class="ti-asof">Snapshot <time>${safe(index.snapshot_utc ? index.snapshot_utc.slice(0, 16).replace('T', ' ') + ' UTC' : index.as_of)}</time></p></header>
        <div data-attention></div>
        <div class="ti-nav"><div class="ti-rail" role="group" aria-label="Study">${chips('study', studyChoices, currentStudy)}</div></div>
        <div class="ti-filters">${assetId ? '' : `<div class="ti-groups" role="group" aria-label="Asset class">${chips('group', GROUPS.map(g => [g,g]), group)}</div>`}${order}${picker()}</div>
        ${issue ? `<div class="ti-comparison-issue" role="status">${safe(issue)} ${index.assets.some(a => 'sessions_behind' in a) ? '<button type="button" data-refresh-comparisons>Retry</button>' : ''}</div>` : ''}`;
    }

    // A currency week with 25 Dec or 1 Jan has four closes and is left out of the weekly studies (as in the tested history),
    // so an older week can be current under the rule. Say so, with the closes since.
    function leftOut(asset) {
      if (!asset.group?.startsWith('FX') || asset.id === 'DXY') return null;
      const from = Date.parse(asset.weekly), to = Date.parse(asset.daily);
      let since = 0, short = false;
      for (let t = from + DAY; t <= to; t += DAY) {
        const weekday = new Date(t).getUTCDay();
        if (weekday > 0 && weekday < 6 && !fxHoliday(t)) since++;
        if (weekday === 5 && [0,1,2,3,4].some(i => fxHoliday(t - i * DAY))) short = true;
      }
      return short ? since : null;
    }
    function holidayNote(rows) {
      const old = rows.filter(a => status(a,'W') === 'fresh' && leftOut(a));
      if (!old.length) return '';
      const to = old.map(a => a.weekly).sort().at(-1), since = Math.max(...old.map(leftOut));
      return `<p class="ti-note"><b class="ti-lag">Currencies: week to ${safe(to)}, ${since} closes ago.</b> A week with 25 December or 1 January has four closes and is left out, as in the tested history. “Daily vs weekly” includes it and runs to the latest close.</p>`;
    }
    function barStamp(asset, timeframe) {
      const s = status(asset, timeframe);
      const n = s === 'stale' && sessionLag(asset, timeframe);
      const old = s === 'fresh' && timeframe === 'W' ? leftOut(asset) : null;
      const label = old ? `holiday week left out, ${old} closes since` : s === 'fresh' ? '' : n ? `stale by ${n} trading day${n === 1 ? '' : 's'}` : s === 'stale' ? 'source stale' : 'unavailable';
      return `<small class="ti-stamp"><time>${safe(frameDate(asset, timeframe) || DASH)}</time>${label ? ' · <b class="ti-lag">' + safe(label) + '</b>' : ''}</small>`;
    }
    // Older releases may omit the clock. Keep their original rows, but
    // require a dated bar for the new comparisons and market totals.
    const validBuild = () => index.snapshot_utc ? /(?:Z|\+00:00)$/.test(index.snapshot_utc) &&
      Date.parse(index.snapshot_utc) <= Date.now() && (!index.as_of || index.snapshot_utc.slice(0,10) === index.as_of)
      : !index.assets.some(a => a.underlying);
    const currentH4 = h => h?.current && !h.calendar_year?.blocked && (h.last_bar_end_utc
      ? /(?:Z|\+00:00)$/.test(h.last_bar_end_utc) && Date.parse(h.last_bar_end_utc) <= Date.parse(h4doc.generated_utc)
      : !h.calendar_year && !h.confluence?.without_family);
    function mountAttention() {
      if (!attention) return;
      const four = r => h4doc.assets[r.id];
      attention(host.querySelector('[data-attention]'), [
        validBuild() && {
          name:'D/W', built:index.snapshot_utc, day:index.as_of, build:index.build_id,
          match:r => assets.has(r.id) && Object.hasOwn(FRAMES,r.x.frame) &&
            frameDate(assets.get(r.id),r.x.frame) === r.obs_date,
          lag:r => sessionLag(assets.get(r.id),r.x.frame) || status(assets.get(r.id),r.x.frame) !== 'fresh',
        },
        h4doc && {
          name:'4H', built:h4doc.generated_utc, day:String(h4doc.generated_utc).slice(0,10), h4:true,
          match:r => r.x.frame === 'H4' && assets.has(r.id) && four(r)?.last_bar_end_utc === r.x.bar_end_utc,
          lag:r => h4Expire(h4doc).expired || !currentH4(four(r)),
        },
      ], async ({id,ids,said,x}) => {
        id = ids?.find(s => assets.has(s)) || id; // a News link knows a market by several tickers
        said?.(assets.has(id) ? id : '');
        if (!assets.has(id)) return;
        const reveal = window.MacroDeskAttention.reveal;
        if (x.frame === 'H4') await h4Ready;
        if (!here()) return;
        if (x.frame === 'H4' && h4doc && !h4Expire(h4doc).expired) {
          assetId = currentStudy = sort = '';
          group = 'All'; ovTf = 'H4'; ovSide = 'all'; ovFlip = 0;
          expanded.add('overview');
          await draw();
          if (!here() || ovTf !== 'H4' || assetId || currentStudy) return;
          const overview = host.querySelector('[data-block="overview"]');
          const button = [...overview.querySelectorAll('[data-open]')].find(b => b.dataset.open === id);
          const gaps = button?.closest('details.ti-coverage');
          if (gaps) gaps.open = true;
          if (button) return reveal(button.closest('tr,li'));
        }
        await openCard(id,id);
        if (!here() || assetId !== id) return;
        const title = host.querySelector('[data-card-title]');
        if (title && x.frame === 'H4') {
          // The overview withholds expired 4H rows. Keep the destination explicit.
          const message = document.createElement('p');
          message.className = 'ti-warning';
          message.textContent = '4-hour overview unavailable for this market. Showing daily and weekly studies.';
          title.closest('.ti-intro').after(message);
          return reveal(title);
        }
        const study = [...host.querySelectorAll('[data-card-study]')].find(tr => tr.dataset.cardStudy === x.study);
        reveal(study || title || host.querySelector('.ti-error'));
      });
      loadH4();
    }
    function calendarYear(y, bars) {
      if (!y) return '';
      const direction = state => ({bull:'Up',bear:'Down',neutral:'Flat'})[state] || DASH;
      const vs = y.disagrees == null ? '' : y.disagrees ? ' · split' : ' · agree';
      const anchor = y.start ? `${y.start} → ${y.end} · ${y.days} days` :
        `${y.expected_start || y.anniversary || ''} ${y.missing || 'no valid match'}`;
      const coverage = Number.isInteger(y.scheduled) ? ` · ${y.observed}/${y.scheduled} scheduled closes observed` : '';
      const limit = y.venue ? ` · ${y.venue} · ≤${y.tolerance}d back from ${y.anniversary}` : '';
      const fixed = y.fixed_start_utc ? '1,512 bars from ' + y.fixed_start_utc.slice(0,16).replace('T',' ') +
        ' UTC' + (Number.isInteger(y.fixed_days) ? ' · '+y.fixed_days+' NY calendar days' : '') :
        '1,512 bars unavailable' + (Number.isInteger(bars) ? ' · '+bars+' of 1,513 closes required' : '');
      return `<details class="ti-sensitivity"><summary>1Y ${direction(y.direction)} · 1,512 ${direction(y.fixed)}${vs}</summary>
        ${safe(anchor + coverage + limit)}<br>${safe(fixed)}</details>`;
    }
    function assetLabel(a, timeframe, h4row) {
      if (timeframe === 'H4') {
        const end = h4row?.last_bar_end_utc;
        const stamp = end ? safe(end.slice(0,16).replace('T',' ')) + ' UTC' : 'Bar time unavailable';
        return `<button type="button" class="ti-open" data-open="${safe(a.id)}" aria-label="Open ${safe(a.id)} daily asset card">${safe(a.id)}</button>
          <small class="ti-stamp"><time>${stamp}</time></small>${currentH4(h4row) ? calendarYear(h4row.calendar_year,h4row.bars) : ''}`;
      }
      const note = historyNote(a,timeframe);
      const warning = note ? '<small class="ti-warning" title="' + safe(note) + '">History caution</small>' : '';
      const bar = a.bar_note && frameDate(a,timeframe) === a.daily ? `<small class="ti-warning">${safe(a.bar_note)}</small>` : '';
      return `<button type="button" class="ti-open" data-open="${safe(a.id)}" aria-label="Open ${safe(a.id)} asset card">${safe(a.id)}</button>${chartButton(a,safe)}${barStamp(a,timeframe)}${warning}${bar}`;
    }
    function badge(state) {
      return state && SIDES[state] ? `<span class="ti-badge ti-${safe(state)}">${SIDES[state]}</span>` : '<span class="ti-muted">Unavailable</span>';
    }
    function flagText(study, ids) {
      return ids.length ? ids.map(id => safe(description(study,study.flags[id].label))).join(' · ') : DASH;
    }
    function ages(study, cell) {
      return Object.entries(study.flags).map(([id, def], i) => [id, description(study,def.label), cell[3][i]]);
    }
    function lastFlag(study, cell) {
      const previous = ages(study,cell).filter(([, , age]) => Number.isInteger(age));
      if (!previous.length) return DASH;
      const recent = Math.min(...previous.map(([, ,age]) => age));
      return `<span>${safe(previous.filter(([, ,age]) => age === recent).map(([,label]) => label).join(' · '))}</span>
        <small>${recent === 0 ? 'This bar' : recent + (recent === 1 ? ' bar ago' : ' bars ago')}</small>`;
    }
    function coverage(excluded, study) {
      const all = index.assets.filter(a => group === 'All' || a.group === group);
      const affected = all.filter(a => status(a,tf) !== 'fresh' || !index.confluence[tf][a.id].available);
      const n = excluded?.length ?? affected.length;
      const tally = `${FRAMES[tf]} · ${all.length - n}/${all.length} eligible`;
      if (!n) return `<p class="ti-coverage">${tally}</p>`;
      const old = all.filter(a => status(a,tf) === 'stale').length;
      const missing = all.filter(a => status(a,tf) === 'unavailable').length;
      const reasons = [old && old + ' stale', missing && missing + ' unavailable',
        n > old + missing && (n-old-missing) + ' unranked'].filter(Boolean);
      const list = study ? studyRows(excluded,study,'Stale or unranked') :
        `<ul>${affected.map(a => `<li>${assetLabel(a,tf)}${status(a,tf) === 'fresh' ? '<small>No studies available</small>' : ''}</li>`).join('')}</ul>`;
      return `<details class="ti-coverage"><summary>${tally} · <span class="ti-lag">${reasons.join(' · ')}</span></summary>${list}</details>`;
    }
    function prior(rank, frame, kind) {
      const [pct,n] = rank || [], [min] = limits(frame);
      if (pct == null) return `<small class="ti-prior">${n < min ? 'Short history · ' + n + '/' + min : 'No percentile'}</small>`;
      const shown = pct > 0 && pct < .05 ? '&lt;0.1' : pct > 99.95 && pct < 100 ? '&gt;99.9' : Number(pct.toFixed(1));
      return `<small class="ti-prior" title="p${pct}" data-${kind}-rank="${pct}">${kind === 'ext' ? 'Ext ' : ''}<b>p${shown}</b> <span>n=${n}</span></small>`;
    }
    function own(asset, study, cell, frame) {
      if (!comparisons || !continuous(study) || !Number.isFinite(cell[0])) return '';
      return prior(fields(asset,frame)?.ranks[study.id], frame, 'own');
    }
    function deltas(item, frame) {
      if (item?.net == null) return '';
      const d = n => n == null ? DASH : signed(n), unit = frame === 'D' ? 'd' : 'w';
      return `<small class="ti-delta">Δ1${unit} ${d(item.change_1)} <span>Δ5${unit} ${d(item.change_5)}</span></small>`;
    }
    function guide(confluence) {
      const defs = confluence ? 'Net counts bullish minus bearish families from −5 to +5. Each family counts once per side. Δ is the change in net. Fresh counts flagged families in the last two bars unless another window is selected. An earlier directional flag drops out if the latest bar has an opposing state or flag. Neutral flags carry through the window.' : '';
      const ranks = comparisons ? 'Each p compares a reading to its own prior values, up to 1,260 daily or 260 weekly observations. We require 252 daily or 52 weekly readings. Ties count half. Ext compares the signed distance from SMA20 in ATR20. Newly flagged counts distinct studies on the latest bar, including neutral flags.' : '';
      if (!defs && !ranks) return '';
      return `<details class="ti-guide"><summary>${confluence ? 'Family counts' : ''}${confluence && comparisons ? ' · ' : ''}${comparisons ? 'p vs own history · up to 5y' : ''}</summary><p>${defs} ${ranks}</p></details>`;
    }
    function jumpLinks(items) {
      return '<nav class="ti-jumps" aria-label="Jump to section">' + items.map(([id,title]) =>
        `<button type="button" data-jump="${id}">${safe(title)}</button>`).join('') + '</nav>';
    }
    function block(id, title, body) {
      return `<section class="ti-block" data-block="${id}"><h3 tabindex="-1">${safe(title)}</h3>${body}</section>`;
    }
    function makeTable(className, title, names, rows) {
      return `<table class="${className}" aria-label="${safe(title)}"><thead><tr>${names.map(n =>
        `<th scope="col">${safe(n)}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table>`;
    }
    function newName(asset, id) {
      const side = sideOf(asset, tf, id), name = safe(studies.get(id).name);
      if (!side && sidesReady()) return name;
      if (!side) return name;
      const cls = side === 'bull' ? 'ti-up' : side === 'bear' ? 'ti-down' : 'ti-side-' + side;
      return `<span class="${cls}" title="${SIDES[side] || 'Bullish and bearish flags'}">${name} ${SIDE_MARK[side]}</span>`;
    }
    function newSplit(asset, ids) {
      if (!sidesReady() || !ids.length) return '';
      const n = tally(asset, tf, ids);
      const parts = [n.bull ? `<b class="ti-up">${n.bull}↑</b>` : '', n.bear ? `<b class="ti-down">${n.bear}↓</b>` : '',
        n.neutral ? `<span class="ti-side-neutral">${n.neutral}○</span>` : '', n.mixed ? `<span class="ti-side-mixed">${n.mixed}↕</span>` : ''].filter(Boolean);
      return parts.length ? `<small class="ti-split" title="New flags: bullish ↑, bearish ↓, neutral ○, both ↕">${parts.join(' ')}</small>` : '';
    }
    function ordered(rows, study) {
      const newly = sort === 'new', windowed = newly && !study;
      const span = newWin === 1 ? 'latest bar' : 'last ' + newWin + ' bars';
      const title = newly ? 'Newly flagged · ' + (study ? 'latest bar' : span) : 'MA20 extension · ' + (sort === 'high' ? 'highest' : 'lowest') + ' percentile';
      const controls = !windowed ? '' : `<div class="ti-groups" role="group" aria-label="New within">${[[1,'Last bar'],[2,'Last 2'],[3,'Last 3'],[5,'Last 5']].map(([n,l]) =>
          `<button type="button" data-newwin="${n}" aria-pressed="${newWin === n}">${l}</button>`).join('')}</div>
        <div class="ti-groups" role="group" aria-label="Order">${[['consensus','Consensus'],['bull','Most bullish'],['bear','Most bearish']].map(([k,l]) =>
          `<button type="button" data-neworder="${k}" aria-pressed="${newOrder === k}">${l}</button>`).join('')}</div>
        <p class="ti-note">${sidesReady() ? (newOrder === 'consensus' ? 'Consensus: net new signals |bull − bear| first, then the share on the leading side, then the total. 4↑0↓ ranks above 4↑2↓, then 1↑0↓, then 4↑3↓.'
          : `Most ${newOrder === 'bull' ? 'bullish' : 'bearish'}: ${newOrder === 'bull' ? 'bull − bear' : 'bear − bull'} first, then the ${newOrder === 'bull' ? 'bullish' : 'bearish'} share, then the total.`) +
          ' Each study counts once in the window, by its latest directional flag; neutral flags count in the total only.' : 'Loading flag directions…'}</p>`;
      if (windowed && newWin > 1 && !sidesReady()) return block('sorted', title, controls + '<p class="ti-empty" role="status">Loading flag history…</p>');
      const selected = [];
      for (const row of rows) {
        const item = fields(row.asset,tf);
        if (!item) continue;
        const ids = windowed ? newStudies(row.asset.id, tf, item) : null;
        const value = !newly ? item.extension20[0] : study ? row.cell[2].length : ids.length;
        const key = windowed && sidesReady() ? consensusKey(tally(row.asset.id, tf, ids)) : [value];
        if (value != null && (!newly || value > 0)) selected.push({...row, item, value, ids, key});
      }
      const cmp = (x,y) => { for (let i = 0; i < x.length; i++) if (x[i] !== y[i]) return x[i] - y[i]; return 0; };
      selected.sort((a,b) => (sort === 'low' ? 1 : -1) * cmp(a.key || [a.value], b.key || [b.value]) || compareId(a.asset.id,b.asset.id));
      if (!selected.length) {
        const why = !rows.length ? 'No current readings for this selection.' :
          newly ? 'No new flags in the ' + (study ? 'latest bar' : span) + '.' : 'No current readings with enough history for an extension percentile.';
        return block('sorted', title, controls + `<p class="ti-empty">${why}</p>`);
      }
      const show = expanded.has('sorted'), visible = show ? selected : selected.slice(0, 20);
      const more = selected.length > 20 ? `<button type="button" class="ti-more" data-more="sorted" aria-expanded="${show}">${show ? 'Show 20' : 'Show all ' + selected.length}</button>` : '';
      const table = study ? studyRows(visible,study,title) :
        makeTable('ti-compare',title,['Asset','MA20 ext.','New','Net','Latest flags by study'],visible.map(({asset,vote,item,ids}) => {
          const list = ids || item.new;
          return `<tr data-row="${safe(asset.id)}"><th scope="row">${assetLabel(asset,tf)}</th><td>${prior(item.extension20,tf,'ext')}</td>
            <td>${list.length}/${vote.available}${newSplit(asset.id,list)}</td><td>${signed(item.net)}${deltas(item,tf)}</td>
            <td class="ti-agree">${list.map(id => newName(asset.id,id)).join(' · ') || DASH}</td></tr>`;}).join(''));
      return block('sorted', `${title} · ${selected.length}/${rows.length}`, controls + table + more);
    }
    // Market overview (owner's ask, 15 Dec 2026, from his work Technical Scanner): every current market in one table,
    // confluence strength -100..+100 from raw study votes, bull/bear/neutral, fresh flips over 1/2/3/5 bars.
    // Table on every screen like the Trend grid (owner's ask 18 Dec 2026): Market and Strength pinned, two-line headers.
    const OV_COLS = [['name','Market'],['abs','Strength'],['raw','Raw<br>votes'],['bull','Bull'],['bear','Bear'],
      ['neutral','Neu-<br>tral'],['f1','Fresh<br>1'],['f2','Fresh<br>2'],['f3','Fresh<br>3'],['f5','Fresh<br>5'],['avail','Stu-<br>dies']];
    function familyRange(v) {
      if (!v.without_family) return '';
      const raw = v.bull_raw - v.bear_raw;
      const rows = Object.entries(v.without_family).filter(([,p]) => p?.length === 2 && p.every(Number.isFinite));
      if (!rows.length) return '';
      const range = i => {
        const xs = rows.map(([,p]) => p[i]);
        return signed(Math.min(...xs)) + ' to ' + signed(Math.max(...xs));
      };
      const changes = rows.filter(([,p]) => p[0] * raw < 0).map(([f]) => f);
      const flat = rows.filter(([,p]) => raw && !p[0]).map(([f]) => f);
      const breaks = rows.filter(([,p]) => !raw && p[0]).map(([f]) => f);
      const list = rows.map(([f,p]) => `${f} ${signed(p[0])} / ${signed(p[1])}`).join(' · ');
      const note = (changes.length ? ' · reverses without ' + changes.join(', ') : '') +
        (flat.length ? ' · flat without ' + flat.join(', ') : '') +
        (breaks.length ? ' · breaks tie without ' + breaks.join(', ') : '');
      return `<details class="ti-sensitivity"><summary>${range(0)} votes · ${range(1)} strength${safe(note)}</summary>
        Votes / strength excluding each family · ${safe(list)}</details>`;
    }

    // Compare exact bar dates. On 4H the two metals also represent the
    // COMEX contracts, but the daily/weekly spot histories are separate.
    function marketSample(live, frame) {
      const unique = new Map(), byDate = new Map();
      // Compare the complete confluence and annual check like the digest.
      // JSON object member order carries no meaning.
      const canonical = (_, v) => v && typeof v === 'object' && !Array.isArray(v) ?
        Object.fromEntries(Object.keys(v).sort().map(k => [k,v[k]])) : v;
      const metals = {GOLD_FUT:'GC=F', XAUUSD:'GC=F', SILVER_FUT:'SI=F', XAGUSD:'SI=F'};
      for (const {asset, v, h} of live) {
        const id = h ? h.underlying || metals[asset.id] || asset.id : asset.underlying || asset.id;
        const date = h ? h.last_bar_end_utc && new Date(h.last_bar_end_utc).toISOString() : frameDate(asset, frame);
        const cut = h ? h4doc.generated_utc : index.as_of || index.snapshot_utc;
        const existing = unique.get(id);
        const signature = JSON.stringify([date, v, h?.calendar_year || {}], canonical);
        if (!(Date.parse(date) <= Date.parse(cut)) || existing === null || (existing && signature !== existing.signature)) {
          unique.set(id, null);
        } else unique.set(id, {date, v, signature, count:(existing?.count || 0) + 1});
      }
      for (const entry of unique.values()) {
        if (!entry) continue;
        const {date, v, count} = entry;
        if (!byDate.has(date)) byDate.set(date, {date, rows:0, n:0, bull:0, bear:0, fresh:0, scored:0});
        const cohort = byDate.get(date);
        cohort.rows += count;
        cohort.n++;
        if (v.fresh_s1 > 0) cohort.fresh++;
        if (v.bull_raw + v.bear_raw > 0) {
          cohort.scored++;
          if (v.bull_raw > v.bear_raw) cohort.bull++;
          if (v.bull_raw < v.bear_raw) cohort.bear++;
        }
      }
      const dates = [...byDate.values()].sort((a,b) => b.n - a.n || compareId(b.date,a.date));
      const first = dates[0];
      if (!first) return {caption:'No matched bar dates', details:'', n:0};
      const when = d => frame === 'H4' ? d.date.slice(0,16).replace('T',' ') + ' UTC' : d.date;
      const caption = `Tiles · ${when(first)} · ${first.scored} scored of ${first.n} distinct market${first.n===1?'':'s'} in ${first.rows} row${first.rows===1?'':'s'}`;
      const skipped = live.length - dates.reduce((n,d) => n + d.rows, 0);
      const before = test => live.filter(r => test(r.v)).length;
      const details = `<details class="ti-guide"><summary>${safe(caption)}</summary>
        <p>Largest group with the same bar end, before signal filters. Each underlying counts once. ${skipped} rows excluded for conflicting inputs or missing dates.</p>
        <p>Before matching, across the dates below · ${live.length} current rows · ${before(v=>v.strength>0)} positive, ${before(v=>v.strength<0)} negative, ${before(v=>v.fresh_s1>0)} flagged</p>
        ${dates.map(d => `<p>${safe(when(d))} · ${d.n} markets / ${d.rows} rows · ${d.bull} positive, ${d.bear} negative, ${d.scored-d.bull-d.bear} tied, ${d.n-d.scored} unscored · ${d.fresh} flagged</p>`).join('')}</details>`;
      return {...first, caption, details, distinct:dates.reduce((n,d) => n+d.n, 0)};
    }
    // Daily against weekly (owner's ask, 31 Dec 2026): the side of the study vote on both frames, and which one just turned.
    const DW = {
      with:['Turned with weekly','The daily vote changed side in the last 3 sessions and now matches the weekly vote'],
      against:['Turned against weekly','The daily vote changed side in the last 3 sessions and now opposes the weekly vote'],
      split:['Opposed','The daily vote has opposed the weekly vote for more than 3 sessions'],
      agree:['Agree','Both votes on one side for more than 3 sessions'],
      tie:['Vote tied','As many bullish as bearish studies on one of the frames'],
    };
    const dwRead = r => { if (!r.d.side || !r.w.side) return 'tie'; const fresh = r.d.side_age !== null && r.d.side_age <= 3; return r.d.side === r.w.side ? (fresh ? 'with' : 'agree') : fresh ? 'against' : 'split'; };
    function dailyWeekly(all, frameBtns) {
      const title = 'Market overview · Daily vs weekly';
      if (!validBuild()) return block('overview',title,frameBtns + '<p class="ti-lag">Future or invalid snapshot. Comparisons withheld.</p>');
      const rows = all.filter(a => status(a,'D') === 'fresh').flatMap(asset => {
        const c = comparisons?.[asset.id], d = c?.D, w = c?.W?.now;
        if (!Number.isInteger(d?.side) || !Number.isInteger(w?.side) || w.through !== asset.daily) return [];
        const r = {asset, d, w, ds:index.confluence.D[asset.id].strength, done:w.done, turning:w.side_age === 1};
        r.read = dwRead(r);
        return [r];
      });
      if (!rows.length) return block('overview',title,frameBtns + '<p class="ti-empty" role="status">No daily against weekly comparison in this snapshot.</p>');
      const match = (r,k) => k === 'all' || (k === 'weekly' ? r.turning : r.read === k);
      const filters = [['all','All'],['with',DW.with[0]],['against',DW.against[0]],['weekly','Weekly turning this week'],['split',DW.split[0]],['agree',DW.agree[0]],['tie',DW.tie[0]]];
      const age = x => x.side_age === null ? 999 : x.side_age, order = Object.keys(DW);
      const keys = {name:r => r.asset.id, read:r => order.indexOf(r.read) * 1000 + age(r.d), d:r => r.ds, dage:r => age(r.d),
        w:r => r.w.strength, wage:r => age(r.w), done:r => r.done};
      const k = keys[dwSort] || keys.read, list = rows.filter(r => match(r,dwFilter));
      list.sort((a,b) => { const x = k(a), y = k(b); return (x < y ? -1 : x > y ? 1 : 0) * dwDir || compareId(a.asset.id,b.asset.id); });
      const show = expanded.has('overview'), visible = show ? list : list.slice(0,25);
      const cls = x => x > 0 ? 'ti-up' : x < 0 ? 'ti-down' : '';
      const ago = (x,unit) => x.side_age === null ? '60+' + unit : x.side_age + unit;
      const body = visible.map(r => `<tr data-row="${safe(r.asset.id)}"><th scope="row" class="ti-c1">${assetLabel(r.asset,'D')}<small class="ti-class">${safe(r.asset.group)}</small></th>
        <td class="ti-dwread ${cls(r.d.side)}">${DW[r.read][0]}</td>
        <td class="ti-num ${cls(r.ds)}">${signed(Math.round(r.ds))}</td><td class="ti-num">${ago(r.d,'d')}</td>
        <td class="ti-num ${cls(r.w.strength)}">${signed(Math.round(r.w.strength))}</td><td class="ti-num${r.turning ? ' ti-lag' : ''}">${ago(r.w,'w')}${r.turning ? ' turning' : ''}${r.w.missing ? '<b class="ti-lag" title="' + r.w.missing + ' session missing in the latest weeks"> ~</b>' : ''}</td>
        <td class="ti-num ${cls(r.done)}">${signed(Math.round(r.done))}</td></tr>`).join('');
      const cols = [['name','Market'],['read','Read'],['d','Daily<br>strength'],['dage','Daily side<br>since'],['w','Weekly<br>now'],['wage','Weekly side<br>since'],['done','Last full<br>week']];
      const head = `<thead><tr>${cols.map(([id,l],i) => `<th scope="col"${i ? '' : ' class="ti-c1"'}><button type="button" class="ti-sort" data-dwsort="${id}" aria-pressed="${dwSort === id}">${l}${dwSort === id ? (dwDir < 0 ? ' ↓' : ' ↑') : ''}</button></th>`).join('')}</tr></thead>`;
      const chips = `<div class="ti-groups" role="group" aria-label="Daily against weekly">${filters.map(([id,l]) => `<button type="button" data-dwfilter="${id}" aria-pressed="${dwFilter === id}"${DW[id] ? ` title="${safe(DW[id][1])}"` : ''}>${l} ${rows.filter(r => match(r,id)).length}</button>`).join('')}</div>`;
      const note = '<details class="ti-guide"><summary>How to read it</summary><p>Each frame has one vote: bullish minus bearish studies, shown as strength from −100 to +100. “Since” counts the bars since that vote changed side, 1 = the latest bar. “Weekly now” includes the running week and can still flip back before it ends. “Turning” means the weekly vote changed side in the latest week. ~ marks a missing session in the latest weeks. “Vote tied” means as many bullish as bearish studies on one frame, often the step before a turn. Tested on 53 markets since 2000 (study C62): a daily turn with the weekly vote was not reliably better than one against it. A map, not a signal.</p></details>';
      const more = list.length > 25 ? `<button type="button" class="ti-more" data-more="overview" aria-expanded="${show}">${show ? 'Show 25' : 'Show all ' + list.length}</button>` : '';
      return block('overview', `${title} · ${list.length} of ${rows.length} rows`, frameBtns + chips + note +
        `<div class="ti-ov-wrap"><table class="ti-overview" data-frame="DW" aria-label="Daily against weekly">${head}<tbody>${body || '<tr><td colspan="7">No market in this group.</td></tr>'}</tbody></table></div>` + more);
    }
    function overview() {
      const frame = ovTf || tf;
      const frameBtns = `<div class="ti-groups" role="group" aria-label="Overview timeframe">${[['D','Daily'],['W','Weekly'],['DW','Daily vs weekly'],['H4','4-hour']].map(([id,l]) => `<button type="button" data-ovtf="${id}" aria-pressed="${frame === id}">${l}</button>`).join('')}</div>`;
      const all = index.assets.filter(a => (group === 'All' || a.group === group) && (frame !== 'H4' || a.group !== 'Rates'));
      let live, gaps = '';
      if (frame === 'DW') return dailyWeekly(all, frameBtns);
      if (frame === 'H4') {
        if (h4Expire(h4doc)?.expired) h4err = '4-hour data is stale. Last built ' + String(h4doc.generated_utc || '').slice(0, 16).replace('T', ' ') + ' UTC.';
        if (!h4doc || h4err) {
          loadH4();
          return block('overview', 'Market overview · 4-hour', frameBtns + `<p class="ti-empty" role="status">${safe(h4err || 'Loading 4-hour bars…')}
            ${h4err ? '<button type="button" data-retry-h4>Retry</button>' : ''}</p>`);
        }
        live = all.map(asset => ({asset, h:h4doc.assets?.[asset.id]})).filter(r => currentH4(r.h))
          .map(r => ({asset:r.asset, v:r.h.confluence, h:r.h})).filter(r => r.v && r.v.available > 0 && Number.isFinite(r.v.strength));
        const missing = all.filter(a => !currentH4(h4doc.assets[a.id]));
        if (missing.length) gaps = `<details class="ti-coverage"><summary class="ti-lag">${missing.length} stale or unavailable on 4-hour bars</summary><ul>${missing.map(a => {
          const h = h4doc.assets[a.id];
          return `<li>${assetLabel(a,frame,h)} · ${h ? 'stale' : 'unavailable'}${h?.calendar_year?.blocked ? ' · '+safe(h.calendar_year.missing) : ''}</li>`;
        }).join('')}</ul></details>`;
      } else {
        if (!validBuild()) return block('overview','Market overview',frameBtns +
          '<p class="ti-lag">Future or invalid snapshot. Comparisons withheld.</p>');
        const cutoff = Math.min(Date.now(),Date.parse(index.as_of || index.snapshot_utc));
        live = all.filter(a => status(a,frame) === 'fresh').map(asset => ({asset, v:index.confluence[frame]?.[asset.id]}))
          .filter(r => r.v && r.v.available > 0 && Number.isFinite(r.v.strength) &&
            (!r.v.without_family || Date.parse(frameDate(r.asset,frame)) <= cutoff));
      }
      if (!live.length) return frame === 'H4' ? block('overview','Market overview · 4-hour', frameBtns + gaps +
        `<p class="ti-empty">${group === 'Rates' ? 'Rates have no 4-hour coverage.' : 'No current 4-hour bars in this selection.'}</p>`) : '';
      const neutral = v => v.available - v.bull_raw - v.bear_raw;
      const key = {name:r => r.asset.id, abs:r => Math.abs(r.v.strength) * 1000 + r.v.strength / 1000,
        raw:r => r.v.bull_raw - r.v.bear_raw, bull:r => r.v.bull_raw, bear:r => r.v.bear_raw, neutral:r => neutral(r.v),
        f1:r => r.v.fresh_s1, f2:r => r.v.fresh_s2, f3:r => r.v.fresh_s3, f5:r => r.v.fresh_s5, avail:r => r.v.available};
      const flipKey = {1:'fresh_s1',2:'fresh_s2',3:'fresh_s3',5:'fresh_s5'}[ovFlip];
      const rows = live.filter(r => (ovSide === 'all' || (ovSide === 'bull' ? r.v.strength > 0 : r.v.strength < 0)) &&
        (!flipKey || r.v[flipKey] > 0));
      const k = key[ovSort] || key.abs;
      rows.sort((a,b) => { const x = k(a), y = k(b); return (x < y ? -1 : x > y ? 1 : 0) * ovDir || compareId(a.asset.id,b.asset.id); });
      const sample = marketSample(live,frame);
      const tile = (label, n, note, cls) => `<div class="ti-tile ${cls}"><span>${safe(label)}</span><b>${n}</b><small>${safe(note)}</small></div>`;
      const tiles = sample.n ? `<div class="ti-tiles">${tile('Bullish',sample.bull,'positive confluence strength','ti-up')}${tile('Bearish',sample.bear,'negative confluence strength','ti-down')}${tile('Fresh signals',sample.fresh,'flagged on the last bar','')}${tile('Coverage',sample.n + ' / ' + sample.rows,'distinct markets / matched rows','')}</div>${sample.details}`
        : `<p class="ti-note">${sample.caption}</p>`;
      const bar = st => `<span class="ti-sbar" aria-hidden="true"><i style="${st >= 0 ? 'left:50%' : 'right:50%'};width:${Math.abs(st) / 2}%" class="${st >= 0 ? 'ti-up' : 'ti-down'}"></i></span>`;
      const fc = n => `<td class="ti-fresh${n ? ' ti-on' : ''}">${n}</td>`;
      const show = expanded.has('overview'), visible = show ? rows : rows.slice(0, 25);
      const body = visible.map(({asset,v,h}) => `<tr data-row="${safe(asset.id)}"><th scope="row" class="ti-c1">${assetLabel(asset,frame,h)}<small class="ti-class">${safe(asset.group)}</small></th>
        <td class="ti-c2 ti-net ${v.strength > 0 ? 'ti-up' : v.strength < 0 ? 'ti-down' : ''}">${v.bull_raw + v.bear_raw ? signed(Number(v.strength.toFixed(1))) + bar(v.strength) : DASH}</td>
        <td class="ti-num">${v.bull_raw + v.bear_raw ? signed(v.bull_raw - v.bear_raw) : DASH}</td>
        <td class="ti-num">${v.bull_raw}</td><td class="ti-num">${v.bear_raw}</td><td class="ti-num">${neutral(v)}</td>${fc(v.fresh_s1)}${fc(v.fresh_s2)}${fc(v.fresh_s3)}${fc(v.fresh_s5)}<td class="ti-num">${v.available}/${index.studies.length}</td>
        <td class="ti-raw">${v.bull_raw + v.bear_raw ? familyRange(v) || DASH : 'No directional votes'}</td></tr>`).join('');
      const head = `<thead><tr>${OV_COLS.map(([id,label],i) => `<th scope="col"${i < 2 ? ` class="ti-c${i+1}"` : ''}><button type="button" class="ti-sort" data-ovsort="${id}" aria-pressed="${ovSort === id}">${label}${ovSort === id ? (ovDir < 0 ? ' ↓' : ' ↑') : ''}</button></th>`).join('')}<th scope="col" class="ti-hfam">Drop one family</th></tr></thead>`;
      const filters = `<div class="ti-groups" role="group" aria-label="Side">${[['all','All signals'],['bull','Bullish'],['bear','Bearish']].map(([id,l]) => `<button type="button" data-ovside="${id}" aria-pressed="${ovSide === id}">${l}</button>`).join('')}</div>
        <div class="ti-groups" role="group" aria-label="Flagged in">${[[0,'Any candle'],[1,'Flagged last bar'],[2,'Last 2'],[3,'Last 3'],[5,'Last 5']].map(([n,l]) => `<button type="button" data-ovflip="${n}" aria-pressed="${ovFlip === n}">${l}</button>`).join('')}</div>`;
      const more = rows.length > 25 ? `<button type="button" class="ti-more" data-more="overview" aria-expanded="${show}">${show ? 'Show 25' : 'Show all ' + rows.length}</button>` : '';
      const note = '<details class="ti-guide"><summary>How strength is counted</summary><p>Strength = (bullish − bearish studies) ÷ (bullish + bearish studies) × 100. Neutral studies do not dilute it. A tie is flat. Without directional votes there is no score. Drop one family recalculates both net raw votes and strength on the same bar, omitting cases with no votes left. Fresh counts studies flagged in the last 1, 2, 3 or 5 bars, including neutral flags. Only opposition on the latest bar suppresses an earlier directional flag. Descriptive only.</p></details>';
      const h4note = frame === 'H4' ? `<p class="ti-note">4-hour bars on the New York 17:00 grid from Yahoo 60m · built ${safe(String(h4doc.generated_utc || '').slice(0,16).replace('T',' '))} UTC · ${live.length} current of ${all.length}. Rates excluded. The momentum vote uses 1,512 bars. Its calendar span varies by market and short histories omit it. The separate 1Y check compares the same completed bar with the last scheduled local close on or before its session anniversary. A missing close stays blank. XAUUSD and XAGUSD repeat the COMEX futures in GOLD_FUT and SILVER_FUT. Rows open the daily asset card.</p>${gaps}` : '';
      return tiles + block('overview', `Market overview · ${{D:'Daily',W:'Weekly',H4:'4-hour'}[frame]} · ${rows.length} of ${live.length} current rows${sample.n ? ' · '+sample.distinct+' distinct before signal filters' : ''}`, frameBtns + h4note + (frame === 'W' ? holidayNote(rows.map(r => r.asset)) : '') + filters + note +
        `<div class="ti-ov-wrap"><table class="ti-overview" data-frame="${frame}" aria-label="Market overview">${head}<tbody>${body}</tbody></table></div>` + more);
    }
    function boards() {
      const rows = index.assets.filter(a => status(a,tf) === 'fresh' && (group === 'All' || a.group === group))
        .map(asset => ({asset, vote:index.confluence[tf][asset.id]})).filter(r => r.vote.available > 0);
      const top = `${coverage()}<div class="ti-intro"><h2>Confluence</h2>${guide(true)}</div>`;
      if (sort) return top + ordered(rows);
      const windows = [1,2,3].filter(n => rows.every(r => Number.isInteger(freshOf(r.vote, n))));
      if (!windows.includes(freshWin)) freshWin = 2;
      const sections = Object.entries(TITLES).map(([side,title]) => {
        const fresh = side === 'fresh', win = fresh ? freshWin : 2;
        const leaders = sortBoard(rows, side, win);
        const body = leaders.map(({asset,vote}) => {
          const agreeing = (side === 'bull' ? vote.bull_studies : side === 'bear' ? vote.bear_studies : vote.fresh_studies);
          const ids = fresh && win !== 2 ? (win === 1 ? fields(asset,tf)?.new : null) : agreeing;
          const names = ids?.map(id => safe(studies.get(id).name)).join(' · ');
          return `<tr data-row="${safe(asset.id)}"><th scope="row">${assetLabel(asset,tf)}<small class="ti-class">${safe(asset.group)}</small></th>
            <td class="ti-net">${signed(vote.net)}</td><td>${vote.bull}</td><td>${vote.bear}</td><td>${freshOf(vote, win)}</td><td class="ti-agree">${names || (fresh && win !== 2 ? 'see the 2-bar view for study names' : DASH)}${deltas(fields(asset,tf),tf)}</td></tr>`;
        }).join('');
        const label = fresh ? `Most flagged, last ${win} bar${win > 1 ? 's' : ''}` : title;
        const picker = fresh ? `<div class="ti-groups" role="group" aria-label="Fresh window" style="margin:.3rem 0 .5rem">${windows.map(n => `<button type="button" data-fresh="${n}" aria-pressed="${n === win}">${n} bar${n > 1 ? 's' : ''}</button>`).join('')}</div>` : '';
        return block(side, label, picker + (body ? makeTable('ti-leaders',label,['Asset','Net','Bull','Bear','Fresh',fresh ? `New flags by study (${win} bar${win > 1 ? 's' : ''})` : 'Agreeing studies'],body) : '<p class="ti-empty">No qualifying assets in this selection.</p>'));
      }).join('');
      const rates = ['All','Rates'].includes(group) ? window.MacroDeskRealRates?.technicals(index) : '';
      const panel = rates ? group === 'Rates' ? rates :
        '<details class="ti-guide"><summary>US rates · 10Y real vs breakeven and 5Y swap spread</summary>' + rates + '</details>' : '';
      const ov = overview();
      return top + panel + jumpLinks([...(ov ? [['overview','Market overview']] : []), ...Object.entries(TITLES)]) + ov + sections;
    }
    function studyRows(entries, study, title) {
      if (!entries.length) return '<p class="ti-empty">No matching assets.</p>';
      return makeTable('ti-ranks',title,['Asset','Reading · ' + study.unit,'State','Latest-bar flags','Last flag'],entries.map(({asset,cell,item}) =>
        `<tr data-row="${safe(asset.id)}" class="${status(asset,tf) === 'fresh' ? '' : 'ti-stale'}"><th scope="row">${assetLabel(asset,tf)}${item && sort !== 'new' ? prior(item.extension20,tf,'ext') : ''}</th>
          <td class="ti-number" title="${safe(cell[0])}">${reading(cell[0])}${own(asset,study,cell,tf)}</td><td>${badge(cell[1])}</td><td class="ti-flag">${flagText(study,cell[2])}</td><td class="ti-last">${lastFlag(study,cell)}</td></tr>`
      ).join(''));
    }
    function ranking(entries, study, side, direction) {
      const title = side === 'high' ? 'Highest' : 'Lowest';
      const ordered = entries.slice().sort((a,b) => direction * (a.cell[0] - b.cell[0]) || compareId(a.asset.id,b.asset.id));
      const all = expanded.has(side);
      const more = ordered.length > 15 ? `<button type="button" class="ti-more" data-more="${side}" aria-expanded="${all}">${all ? 'Show 15' : 'Show all ' + ordered.length}</button>` : '';
      return block(side, title, studyRows(all ? ordered : ordered.slice(0,15), study, title) + more);
    }
    function studyView(shard) {
      const study = studies.get(currentStudy);
      const entries = index.assets.filter(a => group === 'All' || a.group === group)
        .filter(asset => shard.rows[asset.id]).map(asset => ({asset,cell:shard.rows[asset.id][tf]}));
      const fresh = entries.filter(e => status(e.asset,tf) === 'fresh');
      const ranked = e => status(e.asset,tf) === 'fresh' && Number.isFinite(e.cell[0]) && e.cell[1] != null;
      const usable = entries.filter(ranked);
      const unranked = entries.filter(e => !ranked(e));
      const help = study.id === 'td' ? 'Downside exhaustion counts are positive, upside counts negative. A 9 completes a consecutive setup. A qualified 13 completes a nonconsecutive countdown.' : study.help;
      const top = `${coverage(unranked,study)}<div class="ti-intro"><h2>${safe(study.name)}</h2><p>${safe(help)}</p>${guide(false)}</div>`;
      if (sort) return top + ordered(sort === 'new' ? fresh : usable, study);
      const directions = Object.keys(SIDES).map(side => {
        const matches = fresh.filter(({cell}) => cell[2].some(id => study.flags[id].side === side))
          .sort((a,b) => compareId(a.asset.id,b.asset.id));
        if (side === 'neutral' && !matches.length) return '';
        return `<div class="ti-flag-section" data-side="${side}"><h4>${SIDES[side]} <span>${matches.length}</span></h4>${studyRows(matches,study,SIDES[side] + ' flags')}</div>`;
      }).join('');
      const latest = tf === 'D' ? 'Latest daily flags' : 'Latest weekly flags';
      return top + jumpLinks([['high','Highest'],['low','Lowest'],['flags',latest]]) +
        ranking(usable,study,'high',-1) + ranking(usable,study,'low',1) + block('flags',latest,directions);
    }

    function inputHistory(asset, report) {
      if (!report || !validBuild() || !(Date.parse(report.stamp) <= Date.parse(index.snapshot_utc || index.as_of))) return '';
      const stamp = text => text?.includes('T') ? text.slice(0,19).replace('T',' ') + ' UTC' : text;
      const names = ids => ids.map(id => studies.get(id)?.name || id).join(', ');
      const stats = row => `${row.first} → ${row.last}${row.session && row.session !== row.last ? ' (session '+row.session+')' : ''}` +
        ` · ${row.full} full / ${row.close_only} close-only · ${row.sources.join(' + ')} · ${row.vintage}`;
      function windowRow([label,w]) {
        const check = w.effect;
        const changed = check ? (check.matched ? `${check.changed.length}/${check.matched} matched states changed${check.changed.length ? ' · '+names(check.changed) : ''}` : 'No matched states') +
          (check.availability.length ? ' · availability changed for ' + names(check.availability) : '') : 'State effect unverified';
        const revision = w.first_change ? 'First change ' + w.first_change + ' · ' + changed :
          w.prior ? 'No revisions detected through the prior endpoint' : 'No previous comparison';
        const summary = `${label === 'ALL' ? 'Full history' : label} · ${revision}`;
        return `<details ${label === 'ALL' ? 'open' : ''}><summary>${safe(summary)}</summary>
          <p>Input · ${safe(stats(w.now))}</p>${w.prior ? `<p>Prior · ${safe(stats(w.prior))}</p>` : ''}</details>`;
      }
      const frames = Object.entries(report.windows).map(([tf,windows]) =>
        `<section><strong>${safe(FRAMES[tf])}</strong> ${barStamp(asset,tf)}
        ${Object.entries(windows).map(windowRow).join('')}</section>`).join('');
      const kind = asset.retained ? 'Retained vintage' : 'Input edition';
      return `<details class="ti-guide ti-lineage"><summary>Sovereign inputs · ${kind} ${safe(stamp(report.stamp))}</summary>
        <p>Dashboard build ${safe(stamp(index.snapshot_utc || index.as_of))} · study version ${safe(report.kernel)}</p>
        ${report.previous ? `<p>Prior input ${safe(stamp(report.previous))} · study version ${safe(report.previous_kernel)}</p>` : ''}
        ${report.previous_kernel && report.previous_kernel !== report.kernel ? '<p class="ti-warning">Study version changed. State attribution withheld.</p>' : ''}
        ${frames || '<p>Matching source history unavailable. Coverage withheld.</p>'}
        ${frames ? '<p>Identifiers hash each window’s inputs. Both editions use the same window start. Weekly dates are Friday labels. The first change includes source switches, corrections, removals and backfills. The state check applies only changes inside the window at the prior endpoint. It excludes later bars.</p>' : ''}
        </details>`;
    }
    function assetCard(shard) {
      const asset = assets.get(assetId), note = historyNote(asset);
      const printMedian = (asset.name || '').includes('DTCC 5Y print median');
      const dataNote = printMedian
        ? 'Studies use the median of the trades from 15:00 to 17:00 local time, or of the last three before 17:00. The chart shows the first print and the 10th–90th percentile range of the whole day. A day with fewer than three trades, or without two late ones that agree, is a gap. Swaps on the same local index can settle locally or in USD, or have undisclosed settlement.'
        : US_CURVE_LEGS[asset.id] ? 'US Treasury par curve, ' + US_CURVE_LEGS[asset.id] + ' in bp. Both yields come from the same dated Treasury observation.'
        : ['DE2Y', 'DE10Y'].includes(asset.id) && asset.barType === 'close-only' ? 'Bundesbank benchmark yield, fixed around midday in Frankfurt, so an afternoon move shows a day later. Studies that need a high or low show a dash.'
        : asset.barType === 'close-only' ? 'The latest observation is close-only. Moving averages and crossovers use observed closes. Studies that need a high or low show a dash.' : '';
      const totals = Object.keys(FRAMES).map(frame => {
        const vote = index.confluence[frame][asset.id], item = fields(asset,frame);
        return `<div class="ti-tally ${status(asset,frame) === 'fresh' ? '' : 'ti-stale'}"><strong>${FRAMES[frame]}</strong> ${barStamp(asset,frame)}
          <p>Net <b>${vote.available ? signed(vote.net) : DASH}</b> · Bull ${vote.bull} · Bear ${vote.bear} · Fresh ${vote.fresh}</p>
          ${deltas(item,frame)}${item ? prior(item.extension20,frame,'ext') : ''}</div>`;
      }).join('');
      function detail(study, frame) {
        const cell = shard.rows[study.id][frame];
        const flags = cell[2].length ? `<div class="ti-card-flags">${flagText(study,cell[2])}</div>` : '';
        const history = ages(study,cell);
        return `<td class="${status(asset,frame) === 'fresh' ? '' : 'ti-stale'}">
          <b class="ti-number" title="${safe(cell[0])}">${reading(cell[0])}</b> ${badge(cell[1])}${own(asset,study,cell,frame)}${barStamp(asset,frame)}<div class="ti-card-text">${safe(description(study,cell[4]))}</div>${flags}
          ${history.length ? `<details class="ti-history"><summary>Flag ages</summary><dl>${history.map(([,label,age]) =>
            `<dt>${safe(label)}</dt><dd>${Number.isInteger(age) ? age + (age === 1 ? ' bar' : ' bars') : '—'}</dd>`).join('')}</dl></details>` : ''}</td>`;
      }
      const rows = index.studies.map(study => `<tr data-card-study="${safe(study.id)}"><th scope="row">${safe(study.name)}<small>${safe(study.unit)}</small></th>${detail(study,'D')}${detail(study,'W')}</tr>`).join('');
      return `<button type="button" class="ti-back" data-back>← Back to ${safe(studies.get(currentStudy)?.name || 'Confluence')}</button><div class="ti-intro">
        <h2 tabindex="-1" data-card-title>${safe(asset.id)}${asset.name && asset.name !== asset.id ? ' · ' + safe(asset.name) : ''}</h2>${chartButton(asset,safe)}<p>${safe(asset.group)}</p>${dataNote ? '<p>' + safe(dataNote) + '</p>' : ''}${note ? '<p class="ti-warning" role="note"><strong>History caution.</strong> ' + safe(note) + '</p>' : ''}</div>
        ${asset.bar_note ? `<p class="ti-warning">${safe(asset.bar_note)}</p>` : ''}
        ${asset.retained ? '<p class="ti-warning">Retained readings. Source history unavailable.</p>' : ''}
        ${window.MacroDeskRealRates?.technicals(index,asset.id) || ''}
        ${inputHistory(asset,shard.lineage)}
        <div data-asset-chart></div><div class="ti-tallies">${totals}</div>${guide(true)}
        ${makeTable('ti-card-table',asset.id + ' studies',['Study','Daily','Weekly'],rows)}`;
    }

    function body(html) {
      const content = host.querySelector('[data-content]');
      content.innerHTML = html;
      const card = ['USDCNH','USDCNY'].includes(assetId);
      if (!window.MacroDeskRMB || !(card || (!assetId && !currentStudy && ['All','FX Asia/EM'].includes(group)))) return;
      const intro = content.querySelector('.ti-intro');
      if (intro && (!card || content.querySelector('[data-card-title]'))) {
        const panel = document.createElement('div');
        intro.after(panel);
        window.MacroDeskRMB.mount(panel,{technical:true, expanded:card || group === 'FX Asia/EM'});
      }
    }
    function errorPanel(message, retry) {
      return `<div class="ti-error" role="status"><p>${safe(message)}</p><button type="button" data-retry="${retry}">Retry</button></div>`;
    }
    async function loadIndex(stillCurrent) {
      const snapshot = await chartIndex();
      if (!stillCurrent()) return;
      let rows, notice;
      // Legacy releases predate both the row clocks and the comparison file.
      if (snapshot.assets.some(a => 'sessions_behind' in a)) {
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), 5000);
        try {
          const extra = await fetchFile('ta_comparisons.json',snapshot.build_id,controller.signal);
          if (matches(snapshot,extra)) rows = extra.rows;
          else notice = 'Comparison data does not match this snapshot. Showing original studies only.';
        } catch {
          notice = 'Comparison history unavailable. Showing original studies only.';
        } finally { clearTimeout(timer); }
      } else notice = 'This snapshot predates comparison history.';
      if (!stillCurrent()) return;
      comparisons = rows;
      issue = notice;
      if (!rows) sort = '';
      index = {...snapshot, assets: snapshot.assets.filter(a => !PEGGED.has(a.id))};
      assets = new Map(index.assets.map(a => [a.id,a]));
      studies = new Map(index.studies.map(s => [s.id,s]));
      cache = new Map();
      if (!studies.has(currentStudy)) currentStudy = '';
      if (!assets.has(assetId)) assetId = '';
    }
    async function draw(refreshed = false) {
      const ticket = ++version;
      const isCurrent = () => ticket === version && here();
      const railOffset = host.querySelector('.ti-rail')?.scrollLeft || 0;
      disposeChart?.();
      disposeChart = undefined;
      host.innerHTML = controls() + '<div data-content aria-live="off"></div>';
      mountAttention();
      host.querySelector('.ti-rail').scrollLeft = railOffset;
      if (!assetId && !currentStudy) {
        body(boards());
        if (sort) loadSides();
        return;
      }
      const id = assetId || currentStudy, type = assetId ? 'asset' : 'study';
      const path = (assetId ? 'indicator-assets/' : 'indicator-studies/') + encodeURIComponent(id) + '.json';
      body('<p class="ti-empty" role="status">Loading readings…</p>');
      try {
        if (!cache.has(path)) cache.set(path, fetchFile(path,index.build_id));
        const shard = await cache.get(path);
        if (!isCurrent()) return;
        // The CDN can serve either file from a previous release. A build hash does not imply order.
        if (shard.build_id !== index.build_id) {
          if (!refreshed) {
            await loadIndex(isCurrent);
            if (isCurrent()) await draw(true);
          } else {
            cache.delete(path);
            const title = assetId || studies.get(currentStudy).name;
            body('<div class="ti-intro"><h2>' + safe(title) + '</h2></div>' +
              errorPanel('The study and its dates are from different updates. Retry in a few minutes.', 'index'));
          }
          return;
        }
        if (shard.schema !== 1 || shard[type] !== id || !shard.rows) throw Error('Incompatible shard');
        body(assetId ? assetCard(shard) : studyView(shard));
        if (assetId && window.MacroDeskCharts) {
          const asset = assets.get(assetId);
          disposeChart = window.MacroDeskCharts.mount(host.querySelector('[data-asset-chart]'), asset, chartOptions(index,asset,host,loadChart));
        }
      } catch (err) {
        cache.delete(path);
        if (isCurrent()) body(errorPanel('This snapshot could not be loaded.','page'));
      }
    }

    async function start() {
      const ticket = ++version;
      const isCurrent = () => ticket === version && here();
      try { await loadIndex(isCurrent); if (isCurrent()) await draw(); }
      catch (err) { if (isCurrent()) host.innerHTML = errorPanel('The technicals snapshot is unavailable.','index'); }
    }
    async function openCard(id, origin) {
      if (!assets.has(id)) return;
      if (!assetId) {
        restoreScroll = window.scrollY;
        restoreRow = origin || '';
      }
      assetId = id;
      await draw();
      if (assetId === id && here()) host.querySelector('[data-card-title]')?.focus();
    }
    host.addEventListener('click', async event => {
      const button = event.target.closest('button');
      if (!button) {
        if (event.target.closest('.ti-sensitivity')) return;
        const row = event.target.closest('tr[data-row]');
        if (row) await openCard(row.dataset.row,row.dataset.row);
        return;
      }
      const data = button.dataset;
      if ('chart' in data) {
        const asset = assets.get(data.chart);
        if (asset) {
          const origin = !assetId && currentStudy ? {study:currentStudy, frame:tf} : {};
          window.MacroDeskCharts?.open(asset, {...chartOptions(index,asset,host,loadChart), ...origin, trigger:button});
        }
        return;
      }
      if ('open' in data) { await openCard(data.open,data.open); return; }
      if ('back' in data) {
        assetId = '';
        await draw();
        const focus = [...host.querySelectorAll('[data-open]')].find(btn => btn.dataset.open === restoreRow) || host.querySelector('[data-picker]');
        focus?.focus({preventScroll:true});
        window.scrollTo(0,restoreScroll);
        return;
      }
      if ('jump' in data) {
        const heading = host.querySelector('[data-block="' + data.jump + '"] h3');
        heading?.focus({preventScroll:true});
        heading?.scrollIntoView?.({block:'start'});
        return;
      }
      if ('retryH4' in data) { h4doc = undefined; h4err = ''; await draw(); return; }
      if ('retry' in data || 'refreshComparisons' in data) { await start(); return; }
      if ('newwin' in data || 'neworder' in data) {
        if ('newwin' in data) newWin = Number(data.newwin) || 1;
        if ('neworder' in data) newOrder = data.neworder;
        const k = 'newwin' in data ? 'newwin' : 'neworder';
        await draw();
        [...host.querySelectorAll('[data-' + k + ']')].find(b => b.dataset[k] === data[k])?.focus({preventScroll:true});
        return;
      }
      if ('ovsort' in data || 'ovside' in data || 'ovflip' in data || 'ovtf' in data || 'dwfilter' in data || 'dwsort' in data) {
        if ('ovtf' in data) ovTf = data.ovtf;
        if ('ovsort' in data) { if (ovSort === data.ovsort) ovDir = -ovDir; else { ovSort = data.ovsort; ovDir = data.ovsort === 'name' ? 1 : -1; } }
        if ('dwfilter' in data) dwFilter = data.dwfilter;
        if ('dwsort' in data) { if (dwSort === data.dwsort) dwDir = -dwDir; else { dwSort = data.dwsort; dwDir = ['name','read','dage','wage'].includes(data.dwsort) ? 1 : -1; } }
        if ('ovside' in data) ovSide = data.ovside;
        if ('ovflip' in data) ovFlip = Number(data.ovflip) || 0;
        const k = ['ovsort','ovside','ovflip','ovtf','dwfilter','dwsort'].find(x => x in data);
        await draw();
        [...host.querySelectorAll('[data-' + k + ']')].find(b => b.dataset[k] === data[k])?.focus({preventScroll:true});
        return;
      }
      if ('more' in data) {
        if (expanded.has(data.more)) expanded.delete(data.more); else expanded.add(data.more);
      } else if ('group' in data) { group = data.group; expanded.clear(); }
      else if ('fresh' in data) { freshWin = Number(data.fresh) || 2; }
      else if ('study' in data) { currentStudy = data.study; assetId = ''; expanded.clear(); }
      else if ('frame' in data) { tf = data.frame; ovTf = ''; assetId = ''; expanded.clear(); }
      else return;
      const key = ['more','group','fresh','study','frame'].find(k => k in data);
      await draw();
      const next = [...host.querySelectorAll('[data-' + key + ']')].find(b => b.dataset[key] === data[key]);
      next?.focus({preventScroll:true});
    });
    host.addEventListener('change', async event => {
      if (event.target.matches('[data-sort]')) {
        sort = event.target.value;
        expanded.clear();
        await draw();
        if (here()) host.querySelector('[data-sort]')?.focus({preventScroll:true});
      }
      if (event.target.matches('[data-picker]')) {
        if (event.target.value) openCard(event.target.value,'');
        else if (assetId) { assetId = ''; draw(); }
      }
    });
    // DTCC eligibility rolls at UTC midnight, independently of cash and SGT.
    const clock = () => [Math.floor(Date.now()/DAY), sgtToday(), nyClose(16), nyClose(17), nyClose(18)].join('/');
    let checked = clock();
    function resume() {
      if (!here()) document.removeEventListener('visibilitychange', resume);
      else if (!document.hidden && index && (checked !== clock() || (ovTf === 'H4' && h4Expire(h4doc)?.expired))) {
        checked = clock();
        draw();
      }
    }
    document.addEventListener('visibilitychange', resume);
    await start();
    if (index?.assets.some(a => a.rate_move)) {
      // Roll an open rates overview on both clocks.
      const timer = window.setInterval(() => { if (here()) resume(); else window.clearInterval(timer); }, 60000);
    }
  }

  window.MacroDeskTechnicals = {render, chartButton, chartIndex, chartOptions};
})();
