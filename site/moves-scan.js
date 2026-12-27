// Optional, derived-only supplement to the current Movers edition. No private chart requests here.
const count = n => Number.isSafeInteger(n) && n >= 0;
const rate = x => Number.isFinite(x) && x >= 0 && x <= 1;
const number = new Intl.NumberFormat('en-US', {maximumFractionDigits:1});
const percent = x => number.format(100 * x) + '%';
const label = (n, unit) => number.format(n) + ' ' + unit + (n === 1 ? '' : 's');
const size = v => v === null ? '—' : (v > 0 ? '+' : '') + v.toFixed(v && Math.abs(v) < .01 ? 3 : 2) + 'σ';

// Group within each list. Both the initial move and the direction afterwards must agree.
// Put dollar pairs the same way round before comparing them. Keep the actual quotes on screen.
const proxies = new Map([['EWY','KOSPI'], ['SPY','SPX'], ['IVV','SPX'], ['VOO','SPX'],
  ['QQQ','NDX'], ['DIA','DJI'], ['IWM','RTY']]);
const KINDS = {FX:'Currencies', Rates:'Rates', Commodities:'Commodities', Equities:'Equities', Credit:'Credit', Vol:'Volatility indices'};
const kind = row => ({Bonds:'Rates', 'FX crosses':'FX'})[row.group] || row.group;
export function groups(cards) {
  const byKey = new Map();
  const edge = c => c.hits / c.n - c.normal;
  const strongest = (a,b) => a.p - b.p || b.n - a.n || edge(b) - edge(a) ||
    a.id.localeCompare(b.id, 'en') || a.h - b.h || a.k - b.k;
  for (const c of [...cards].sort(strongest)) {
    const dollar = /^(USD[A-Z]{3}|[A-Z]{3}USD|DXY)$/.test(c.id);
    const sign = dollar && c.id.endsWith('USD') ? -1 : 1;
    const market = dollar ? 'USD' : proxies.get(c.id) || c.id;
    const key = [market, sign * Math.sign(c.sigma), sign * c.direction, c.k].join('/');
    if (!byKey.has(key)) byKey.set(key, []);
    byKey.get(key).push(c);
  }
  return [...byKey.values()];
}

function validate(data, edition, rows, iso) {
  const {asof, built_at, horizons} = edition;
  const record = r => count(r?.n) && count(r.hits) && r.hits <= r.n && count(r.weeks) && r.weeks <= r.n &&
    (r.n ? r.weeks > 0 && rate(r.normal) && iso(r.since) && r.since < asof : r.normal === null && r.since === null);
  const seen = new Set();
  function validCard(c, thin) {
    const row = rows.get(c.id), i = horizons.indexOf(c.h);
    const key = [c.id, c.h, c.k].join('/');
    if (seen.has(key)) return false;
    seen.add(key);
    // Match the published readings. The unrounded floor and fallback come from the builder.
    return typeof c.id === 'string' && row?.last === asof && !row.behind && i >= 0 && [2,5].includes(c.k) &&
      Number.isFinite(c.move) && c.move === row.move[i] && Number.isFinite(c.sigma) && c.sigma === row.sigma[i] &&
      (!c.move || Math.sign(c.move) === Math.sign(c.sigma)) &&
      [1,-1].includes(c.direction) && [2,3].includes(c.floor) && Math.abs(c.sigma) >= c.floor &&
      typeof c.fallback === 'boolean' && (!c.fallback || c.floor === 2) &&
      count(c.age) && c.age > 0 && count(c.n) && c.n >= 10 && (c.n < 30) === thin &&
      count(c.older) && c.older <= Math.floor(c.n / 2) && count(c.recent) && c.recent <= Math.ceil(c.n / 2) &&
      c.older + c.recent === c.hits && count(c.later) && count(c.laterN) && c.later <= c.laterN && c.laterN <= c.n && rate(c.normal) && rate(c.p) &&
      Number.isFinite(c.median) && Number.isFinite(c.worst) && iso(c.worstDate) && c.worstDate < asof &&
      [c.gain, c.loss].every(v => v === null || Number.isFinite(v));
  }
  if (data?.version !== 1 || data.asof !== asof || data.built_at !== built_at ||
      !count(data.checked) || data.checked > rows.size * horizons.length || data.looks !== 2 * data.checked ||
      !Number.isFinite(data.chance) || data.chance < 0 ||
      !['main','thin'].every(key => record(data.record?.[key]) && record(data.record?.tradable2010?.[key]) &&
        record(data.record.nextClose?.[key]?.tradable2010) && data.record.nextClose[key].kinds &&
        Object.values(data.record.nextClose[key].kinds).every(r => record(r) && r.n > 0) &&
        Array.isArray(data[key]) && data[key].every(c => validCard(c, key === 'thin'))) ||
      seen.size > data.looks) throw Error('No matching Movers scan');
}

export function panel(data, edition, {node, move, sigma, date, iso, open}) {
  // A busy close can have enough cards to share a single set of column names.
  if (data?.cardFields) {
    const fields = data.cardFields;
    function expand(row) {
      if (!Array.isArray(row) || row.length !== fields.length) throw Error('Incomplete Movers card');
      return Object.fromEntries(fields.map((name, i) => [name, row[i]]));
    }
    data = {...data, main:data.main.map(expand), thin:data.thin.map(expand)};
  }
  const rows = new Map(edition.rows.map(r => [r.id, r]));
  validate(data, edition, rows, iso);
  const checked = label(data.checked, 'move') + ' checked';
  if (!data.main.length && !data.thin.length) return node('p', 'mv-scan-empty', 'Nothing passed today · ' + checked);

  const box = node('section', 'mv-scan');
  box.setAttribute('aria-label', 'Movers scanner');
  const heading = node('div', 'mv-scan-heading');
  heading.append(node('h2', '', 'After similar moves'), node('span', 'muted small', 'Background, not a signal · ' + checked));
  box.append(heading);

  // The flagged close itself flatters the record: a print that is off "reverses" the next day.
  function record(key) {
    const later = data.record.nextClose[key].tradable2010, first = data.record.tradable2010[key];
    const line = node('div', 'mv-scan-record');
    if (!later.n) {
      line.append('No past ' + key + ' cards outside volatility have a result since 2010.');
      return line;
    }
    line.append('Since 2010, excluding volatility indices, past ' + key + ' cards went the flagged way ',
      node('strong', '', percent(later.hits / later.n)), ' against ' + percent(later.normal) + ' normally, counted from the next close (' +
        label(later.n, 'card') + ' in ' + label(later.weeks, 'week') + ').');
    if (first.n) line.append(node('br'), 'From the flagged close itself it was ' + percent(first.hits / first.n) +
      '. Some spreads and crosses jump at one close and snap back at the next, which nobody could trade.');
    return line;
  }

  function card(c) {
    const row = rows.get(c.id), button = node('button', 'mv-scan-open');
    button.type = 'button';
    button.setAttribute('aria-haspopup', 'dialog');
    button.onclick = () => open(button, row, c);
    const title = node('span', 'mv-scan-title');
    const amount = c.move ? move(Math.abs(c.move), row.unit).replace(/^\+/, '') :
      '<0.001' + (row.unit === 'pts' ? ' pts' : row.unit);
    title.append(node('strong', '', row.name), c.sigma > 0 ? ' rose ' : ' fell ', amount + ' in ' + label(c.h, 'day') + ', ',
      node('strong', c.sigma > 0 ? 'pos' : 'neg', sigma(c.sigma)));
    const point = node('span', 'mv-scan-point');
    point.append('Over the next ' + c.k + ' days it went ',
      node('strong', '', (c.direction > 0 ? 'up' : 'down') + ' in ' + c.hits + ' of ' + c.n),
      ' separate cases, ' + percent(c.hits / c.n) + '. Normally ' + percent(c.normal) + '.');
    const stats = node('span', 'mv-scan-sizes');
    for (const [name, value] of [['Median',c.median], ['Average gain',c.gain], ['Average loss',c.loss]]) {
      const cell = node('span');
      cell.append(node('small', 'muted', name), node('strong', '', size(value)));
      stats.append(cell);
    }
    button.append(title, point, stats, node('span', '', 'A ' + (c.direction > 0 ? 'rise' : 'fall') +
      ' counts as a gain. Worst case ' + size(c.worst) + ' on ' + date(c.worstDate) + '.'),
      node('span', '', 'Older half ' + c.older + ' of ' + Math.floor(c.n / 2) +
        ' · Recent half ' + c.recent + ' of ' + Math.ceil(c.n / 2)),
      node('span', '', 'Counted from the next close ' + c.later + ' of ' + c.laterN));
    if (c.fallback) button.append(node('span', 'small warn', 'Fewer than 30 cases at 3σ. Used moves of 2σ or more.'));
    if (c.age > 1) button.append(node('span', 'small muted', 'Day ' + c.age + ' of this episode'));
    return button;
  }

  // Each kind of market carries its own past record. A strong total can hide a weak kind.
  function section(name, tier) {
    const part = node('section', 'mv-scan-kind'), r = data.record.nextClose[tier].kinds[name], line = node('p');
    if (r) line.append('Past ' + tier + ' cards here: ', node('strong', '', percent(r.hits / r.n) + ' right'),
      ' against ' + percent(r.normal) + ' normally (' + number.format(r.hits) + ' of ' + number.format(r.n) +
        ' since ' + r.since.slice(0,4) + ').');
    else line.append('No past ' + tier + ' cards here since 2010.');
    if (name === 'Vol') line.append(' An index is not directly tradable.');
    const grid = node('div', 'mv-scan-grid');
    part.append(node('h3', '', KINDS[name] || name), line, grid);
    return {part, grid};
  }

  function list(cards, tier) {
    const box = node('div', 'mv-scan-list'), sections = new Map();
    const ordered = groups(cards);
    function add([first, ...others]) {
      const group = node('article', 'mv-scan-card');
      group.append(card(first));
      if (others.length) {
        const also = node('details', 'mv-scan-also');
        const names = others.map(c => rows.get(c.id).name + ' (' + c.h + 'd)');
        also.append(node('summary', '', 'Also · ' + names.join(', ')), ...others.map(card));
        group.append(also);
      }
      const name = kind(rows.get(first.id));
      if (!sections.has(name)) {
        sections.set(name, section(name, tier));
        box.append(sections.get(name).part);
      }
      sections.get(name).grid.append(group);
      return group;
    }
    ordered.slice(0, 8).forEach(g => add(g));
    if (ordered.length > 8) {
      const more = node('button', 'ghost mv-scan-more', 'Show more');
      more.type = 'button';
      more.onclick = () => {
        more.remove();
        const [next] = ordered.slice(8).map(g => add(g));
        next.querySelector('button').focus({preventScroll:true});
      };
      box.append(more);
    }
    return box;
  }

  box.append(record('main'));
  if (data.main.length) box.append(list(data.main, 'main'));
  else box.append(node('p', '', 'No main cards today.'));
  if (data.thin.length) {
    const thin = node('details', 'mv-scan-thin');
    thin.append(node('summary', '', 'Thin list · ' + label(data.thin.length, 'row') + ' with 10–29 cases'),
      record('thin'), list(data.thin, 'thin'));
    box.append(thin);
  }
  const chance = data.chance < .1 ? 'fewer than 0.1 rows' : 'about ' + label(Math.round(data.chance * 10) / 10, 'row');
  box.append(node('p', 'small muted', (data.thin.length ? '' : 'No thin rows. ') +
    'Chance alone would give ' + chance + ' on the thin list today.'));
  return box;
}
