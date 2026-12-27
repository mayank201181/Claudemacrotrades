// Read only the public supplement. The existing sheet owns all chart access.
import {names, node, subjects} from './asiaflows-history.js';

const css = node('link');
css.rel = 'stylesheet';
css.href = new URL('./asiaflows-scan.css', import.meta.url).href;
document.head.append(css);

const count = n => Number.isSafeInteger(n) && n >= 0;
const rate = n => Number.isFinite(n) && n >= 0 && n <= 1;
const percent = n => Math.round(100 * n) + '%';
const length = (n, unit) => n + ' ' + unit + (n === 1 ? '' : 's');
const kind = row => row.market.startsWith('USD/') ? 'FX' : ['JP10Y', 'IN10', 'US10Y'].includes(row.market) ? 'Yield' : 'Index';
const market = row => row.market === 'VNINDEX' ? 'VN-Index' : names[row.market] || row.market;
const action = row => row.direction === 1 ? 'rose' : 'fell';
const key = row => [row.id, row.window, row.market, row.next].join('/');
const edge = row => row.hits / row.n - row.normal;

function valid(r, p, thin, built, {fresh, iso}) {
  if (!p || p.error || !Object.hasOwn(subjects, p.id) || !fresh(p, built).ok) return false;
  const [, , ref, ccy] = subjects[p.id];
  const weekly = p.freq === 'weekly';
  const sums = weekly ? [p.last, p.sum_mid, p.sum_long] : [p.last, p.sum_short, p.sum_mid, p.sum_long];
  const i = (weekly ? [1, 4, 13] : [1, 5, 20, 60]).indexOf(r.window);
  const day = new Date(Date.parse(built) + 8 * 3600000).toISOString().slice(0, 10);
  if (r.as_of !== p.as_of || !iso(r.as_of) || !iso(r.known) || r.known < r.as_of || r.known > day ||
      i < 0 || !Number.isFinite(r.sum) || !r.sum || r.sum !== sums[i] ||
      (weekly && i === 0 && p.sum_short !== p.last) || p.ccy !== ccy ||
      ![ref, 'USD/' + ccy].includes(r.market) || r.side !== (r.sum > 0 ? 'buy' : 'sell')) return false;
  if (!Array.isArray(r.halves) || r.halves.length !== 2 || !r.halves.every(count)) return false;
  const [older, recent] = r.halves;
  const half = Math.floor(r.n / 2);
  return [2, 5].includes(r.next) && [1, -1].includes(r.direction) &&
    [1, 2, 3].includes(r.floor) && Number.isFinite(r.size) && r.size >= r.floor &&
    count(r.n) && r.n >= 10 && (r.n < 30) === thin && count(r.hits) && 10*r.hits >= 7*r.n &&
    older <= half && recent <= r.n - half && older + recent === r.hits && rate(r.normal) && rate(r.p) &&
    edge(r) >= .1 - .000001 && (thin ? r.floor === 1 : r.p <= .05 &&
      older / half >= .6 && recent / (r.n - half) >= .6 && Math.min(older / half, recent / (r.n - half)) > r.normal) &&
    Number.isFinite(r.median) && r.median >= 0 && Number.isFinite(r.worst) &&
    iso(r.worst_date) && r.worst_date < r.known && Number.isFinite(r.gain) && r.gain >= 0 &&
    (r.loss === null || (Number.isFinite(r.loss) && r.loss <= 0));
}

function groups(rows) {
  const grouped = new Map();
  rows.sort((a,b) => a.p - b.p || b.n - a.n || edge(b) - edge(a) || key(a).localeCompare(key(b), 'en'));
  for (const row of rows) {
    const id = [row.id, row.side, row.market, row.direction].join('/');
    if (!grouped.has(id)) grouped.set(id, []);
    grouped.get(id).push(row);
  }
  return [...grouped.values()];
}

export function panel(el, file, edition, helpers) {
  const {date, usd, show, expanded} = helpers;
  const slot = el.querySelector('.asf-scan-slot');
  const age = Date.now() - Date.parse(edition.built_at);
  if (file?.version !== 1 || file.built_at !== edition.built_at || !(age >= 0 && age < 12 * 3600000) ||
      !Array.isArray(file.main) || !Array.isArray(file.thin) || !count(file.looks) ||
      file.looks > edition.series.length * 16 || file.main.length + file.thin.length > file.looks ||
      !Number.isFinite(file.chance) || file.chance < 0 || file.chance > file.looks) return;
  const flows = new Map(edition.series.map(p => [p.id, p]));
  const seen = new Set();
  function rows(list, thin) {
    const result = [];
    for (let row of list) {
      if (file.rowFields) {
        if (!Array.isArray(row) || row.length !== file.rowFields.length) continue;
        row = Object.fromEntries(file.rowFields.map((f, i) => [f, row[i]]));
      }
      if (!valid(row, flows.get(row?.id), thin, file.built_at, helpers) || seen.has(key(row))) continue;
      seen.add(key(row));
      result.push(row);
    }
    return result;
  }
  const main = rows(file.main, false), thin = rows(file.thin, true);
  if (!seen.size && (file.main.length || file.thin.length)) return; // No stale "nothing today".
  const box = node('section', 'asf-scan mv-scan');
  box.setAttribute('aria-label', 'Asia flows scanner');
  const background = 'Background, not a signal';
  const clock = 'Moves start at the first close after release.';
  const windowName = row => length(row.window, flows.get(row.id).freq === 'weekly' ? 'week' : 'day');

  function card(row) {
    const p = flows.get(row.id), [who, what] = subjects[row.id];
    const button = node('button', 'asf-scan-open mv-scan-open');
    button.type = 'button';
    button.dataset.scanKey = key(row);
    button.setAttribute('aria-haspopup', 'dialog');
    button.onclick = () => show(button, p, row);
    const buy = row.side === 'buy';
    const title = node('span', 'mv-scan-title');
    title.append(who + (buy ? ' bought ' : ' sold '),
      node('strong', '', 'USD ' + usd(Math.abs(row.sum)).replace('+', '')), ' of ' + what + ' over ' + windowName(row));
    const timing = date(row.as_of) + (row.known !== row.as_of ? ' · Released ' + date(row.known) : '');
    const point = node('span', 'mv-scan-point');
    point.append('Over the next ' + row.next + ' days ' + market(row) + ' ' + action(row) + ' in ',
      node('strong', '', row.hits + ' of ' + row.n + ' separate cases, ' + percent(row.hits / row.n) + '.'),
      ' Normally ' + percent(row.normal) + '.');
    const bp = kind(row) === 'Yield';
    const size = n => n === null ? '—' : (n > 0 ? '+' : '') + n.toFixed(bp ? 1 : (n && Math.abs(n) < .01 ? 3 : 2)) + (bp ? ' bp' : '%');
    const stats = node('span', 'mv-scan-sizes');
    for (const [label, value] of [['Median', row.median], ['Average gain', row.gain], ['Average loss', row.loss]]) {
      const item = node('span');
      item.append(node('small', 'muted', label), node('strong', '', size(value)));
      stats.append(item);
    }
    button.append(title, node('span', 'small muted', 'To ' + timing),
      node('span', 'asf-scan-floor', row.size.toFixed(1) + 'x usual · Past ' +
        (buy ? 'purchases' : 'sales') + ' of at least ' + row.floor + 'x usual.'),
      point, stats, node('span', '', 'A ' + (row.direction === 1 ? 'rise' : 'fall') +
        ' counts as a gain. Worst ' + size(row.worst) + ' after ' + date(row.worst_date) + '.'),
      node('span', 'small muted', 'Older half ' + row.halves[0] + ' of ' + Math.floor(row.n / 2) +
        ' · Recent half ' + row.halves[1] + ' of ' + Math.ceil(row.n / 2)));
    return button;
  }

  function fold(cls, id, label) {
    const details = node('details', cls);
    details.append(node('summary', '', label));
    details.open = expanded.has(id);
    details.ontoggle = () => {
      if (details.isConnected) details.open ? expanded.add(id) : expanded.delete(id);
    };
    return details;
  }

  const targets = new Map();
  function list(items, tier) {
    const wrapper = node('div'), grid = node('div', 'mv-scan-grid');
    const ordered = groups(items);
    wrapper.append(grid);
    const more = node('button', 'ghost mv-scan-more', 'Show more');
    more.type = 'button';
    const rest = [];
    function reveal() {
      expanded.add(tier);
      for (const article of rest) article.hidden = false;
      more.remove();
    }
    ordered.forEach(([first, ...also], i) => {
      const article = node('article', 'asf-scan-group mv-scan-card');
      function add(container, row) {
        const button = card(row);
        container.append(button);
        targets.set(row, () => {
          if (article.hidden) reveal();
          if (tier === 'thin') thinList.open = true;
          if (container !== article) container.open = true;
          button.focus({preventScroll:true});
          button.scrollIntoView({block:'center'});
        });
      }
      add(article, first);
      if (also.length) {
        const labels = also.map(r => windowName(r) + ' → next ' + r.next + ' days');
        const other = fold('asf-scan-also mv-scan-also', key(first), 'Also: ' + labels.join(' · '));
        also.forEach(row => add(other, row));
        article.append(other);
      }
      if (i >= 8 && !expanded.has(tier)) {
        article.hidden = true;
        rest.push(article);
      }
      grid.append(article);
    });
    if (rest.length) {
      more.onclick = () => {
        reveal();
        rest[0].querySelector('button').focus();
      };
      wrapper.append(more);
    }
    return wrapper;
  }

  const chance = file.chance === 0 ? 'no rows' : file.chance < .1 ? 'fewer than 0.1 rows' :
    'about ' + length(+file.chance.toFixed(1), 'row');
  const luck = node('p', 'small muted', 'Chance alone would give ' + chance + ' on the thin list today.');
  const label = 'Thin list · ' + length(thin.length, 'row') + ' with 10–29 cases';
  const thinList = fold('asf-scan-thin mv-scan-thin', 'fold', main.length ? label : 'No main rows · Thin list (' + thin.length + ')');
  if (main.length) {
    const heading = node('div', 'mv-scan-heading');
    heading.append(node('h2', '', 'After similar flows'), node('span', 'muted small', background + ' · ' + clock));
    box.append(heading, list(main, 'main'));
    if (thin.length) {
      thinList.append(list(thin, 'thin'));
      box.append(thinList);
    }
    box.append(luck);
  } else {
    box.classList.add('mv-scan-quiet');
    thinList.firstChild.append(node('span', 'small muted', ' · ' + background));
    thinList.append(node('p', 'muted', '10–29 separate cases. ' + clock), list(thin, 'thin'), luck);
    box.append(thinList);
  }
  slot.replaceChildren(box);
  // A separate button keeps the original sum tap and its keyboard behaviour.
  for (const tr of el.querySelectorAll('tr.click[data-id]')) {
    for (const cell of tr.querySelectorAll('.asf-cell')) {
      const marks = node('div', 'asf-scan-marks');
      for (const [r, jump] of targets) {
        if (r.id !== tr.dataset.id || r.window !== +cell.dataset.window) continue;
        const label = market(r) + ' ' + action(r) + ' over ' + r.next + ' days';
        const mark = node('button', 'asf-scan-mark', kind(r) + ' ' + r.next + 'd');
        mark.type = 'button';
        mark.title = 'Show scanner row · ' + label;
        mark.setAttribute('aria-label', mark.title);
        mark.onclick = e => { e.stopPropagation(); jump(); };
        marks.append(mark);
      }
      if (marks.childElementCount) cell.after(marks);
    }
  }
}
