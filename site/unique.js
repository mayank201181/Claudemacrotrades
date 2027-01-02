/* Macro Desk — Unique in the Brief (owner's ask, 2 Jan 2027, 19:30 SGT): the newest unique views, "on a daily basis, global and local". It is the REASON behind a view that is
   unique ("it's not about views, it's about the reason being given behind the view"); the exception is a very big investor, whose view counts alone.
   All views of the newest day stand open, each of the six days before is one closed line, older ones are under Themes (his words, 2 Jan 2027, 19:41: "for that day's unique voices,
   you can put all, and the preceding days ... can be hidden, which a person can open"). He will say whether it is too much to read.
   Data: `unique` in the answer of rpc dash_debates_recent (migration 076, the owner's sign-in only; never in this public repo), written by the thread that collects the views:
     { date, asof, global: [item], local: [item] }, the last seven days.
     item: reason, who, said, link (always there); first_shown (the day it came onto this tab; the days of the page), topic, place (local), detail, leads_to, role, show, words (exact quote), watch, checked, was (the view before a change of mind),
     note (on the person), count (ready text), stage ('unique' | 'spreading'), others [{ who, date, link }], elsewhere and elsewhere_link (who says it outside our shows), said_note (beside the date), big (a very big investor).
   Each list counts from 1. Way back: take 'unique' out of PARTS in brief.js, its button and this file out of index.html. */
(() => {
  const MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
  const WEEK = 'Sun Mon Tue Wed Thu Fri Sat'.split(' '), named = (d) => `${WEEK[new Date(d).getUTCDay()]} ${day(d)}`;
  const day = (d) => (/^\d{4}-\d\d-\d\d/.test(d || '') ? `${Number(d.slice(8, 10))} ${MON[d.slice(5, 7) - 1]}` : '');
  const safe = (u) => (/^https:\/\//.test(u || '') ? u : '');
  const sgt = () => new Date(Date.now() + 288e5).toISOString();
  const KEEP = 10 * 60000; // the answer carries the whole month of Themes, so it is read again after ten minutes at the earliest
  let deps = null, part = 'global', data = null, at = 0, failed = false, on = false, gen = 0;
  const opened = new Set(), box = () => document.querySelector('#view-unique'), list = (p) => (Array.isArray(data?.[p]) ? data[p] : []);
  const since = (x) => (day(x.first_shown) ? x.first_shown.slice(0, 10) : x.said.slice(0, 10)), newest = (p) => list(p).filter((x) => since(x) >= data.date);
  const key = (x) => `${x.who}|${x.said}|${x.reason}`;

  function item(x, i) {
    const { esc } = deps, k = key(x), line = (h, t) => (t ? `<p><b>${h}:</b> ${esc(t)}</p>` : ''), tag = (t, c = '') => (t ? `<span class="db-tag ${c}">${esc(t)}</span>` : '');
    const others = (Array.isArray(x.others) ? x.others : []).filter((o) => o?.who).map((o) => { const t = `${esc(o.who)}${day(o.date) ? `, ${day(o.date)}` : ''}`; return safe(o.link) ? `<a href="${esc(o.link)}" target="_blank" rel="noopener">${t}</a>` : t; }).join('; ');
    const more = `${x.words ? `<p>“${esc(x.words)}”</p>` : ''}${line('To check', x.watch)}${line('Checked', x.checked)}${line('Thought before', x.was)}${line(x.who, x.note)}${x.elsewhere ? `<p><b>Elsewhere:</b> ${esc(x.elsewhere)}${safe(x.elsewhere_link) ? ` <a href="${esc(x.elsewhere_link)}" target="_blank" rel="noopener">Source</a>` : ''}</p>` : ''}${others ? `<p><b>Also said by:</b> ${others}</p>` : ''}`;
    const from = [day(x.said), x.show].filter(Boolean).map(esc).join(', ') || 'Source';
    return `<article class="uq-item"><div class="uq-top"><span class="tt-n">${i + 1}</span>${tag(x.place)}${tag(x.topic)}${x.stage === 'spreading' ? tag('Spreading', 'db-turn') : ''}${x.was ? tag('Changed mind', 'db-turn') : ''}${x.big === true ? tag('Very big investor') : ''}</div>
      <h3>${esc(x.reason)}</h3>${x.detail ? `<p>${esc(x.detail)}</p>` : ''}${line('Leads to', x.leads_to)}
      <p class="uq-who"><b>${esc(x.who)}</b>${x.role ? `, ${esc(x.role)}` : ''}. ${safe(x.link) ? `<a href="${esc(x.link)}" target="_blank" rel="noopener">${from}</a>` : from}${x.said_note ? ` (${esc(x.said_note)})` : ''}${x.count ? `. ${esc(x.count)}` : ''}</p>
      ${more ? `<details data-key="${esc(k)}" ${opened.has(k) ? 'open' : ''}><summary>More</summary>${more}</details>` : ''}</article>`;
  }
  // The days before, one closed line each.
  function before() {
    const past = list(part).filter((x) => since(x) < data.date), days = [...new Set(past.map(since))].sort().reverse();
    return days.map((d) => { const of = past.filter((x) => since(x) === d), k = `${part}|${d}`; return `<details class="cm-past" data-key="${k}" ${opened.has(k) ? 'open' : ''}><summary><b>${named(d)}</b> <small class="muted">${of.length}</small></summary>${of.map(item).join('')}</details>`; }).join('');
  }
  function draw() {
    const el = box(); if (!el || !on) return;
    const now = sgt(), today = now.slice(0, 10), xs = data ? newest(part) : [], n = { global: 'Global', local: 'Local' };
    const old = data?.date && data.date < today && (now.slice(11, 13) >= '09' || Date.parse(today) - Date.parse(data.date) > 864e5);
    const html = `<div class="seg uq-seg" role="group" aria-label="Global or local">${Object.keys(n).map((p) => `<button type="button" data-uq="${p}" aria-pressed="${p === part}" class="${p === part ? 'active' : ''}">${n[p]}${data?.date ? ` <small>${newest(p).length}</small>` : ''}</button>`).join('')}</div>
      ${!data ? `<p class="muted"${failed ? ' role="alert"' : ''}>${failed ? 'Unique views unavailable. Select the tab again to retry.' : 'Loading unique views…'}</p>` : `${old ? `<p class="warn small">Not updated since ${day(data.date)}.</p>` : ''}
      ${data.date ? `<h4 class="uq-day">${named(data.date)}</h4>` : ''}${list(part).some((x) => /\d/.test(x.count || '')) ? '<p class="muted small">Count: how many of the people who spoke on the topic give this reason, in the shows and posts we read over the 30 days before.</p>' : ''}
      ${xs.map(item).join('') || `<p class="muted">No new ${n[part].toLowerCase()} views${data.date ? ' this day' : ' yet'}.</p>`}${before()}`}
      <p><button type="button" class="linkbtn uq-all">Older ones, under Themes ›</button></p><p class="brief-next"><button type="button" class="pill" data-go-part="comments">Next: Comments ›</button></p>`;
    if (el.dataset.html === html) return; // a refresh with nothing new leaves the page alone
    el.innerHTML = html; el.dataset.html = html;
    el.querySelectorAll('[data-uq]').forEach((b) => (b.onclick = () => { part = b.dataset.uq; draw(); window.scrollTo({ top: 0, behavior: 'instant' }); }));
    el.querySelectorAll('details[data-key]').forEach((x) => x.addEventListener('toggle', () => opened[x.open ? 'add' : 'delete'](x.dataset.key)));
    el.querySelector('.uq-all').onclick = () => deps.openThemes();
  }
  async function read() {
    if (data && Date.now() - at < KEEP) return;
    const my = ++gen;
    try { const got = await deps.load(); if (my !== gen) return; data = got || { date: '', global: [], local: [] }; at = Date.now(); failed = false; } catch { if (my === gen) failed = true; }
    if (my === gen) draw();
  }
  function show(want) {
    const el = box(), first = want && !on; if (!el || !deps) return;
    on = want; el.hidden = !want;
    if (want) { draw(); if (first) read(); }
  }
  function start(d) {
    deps = d;
    document.addEventListener('visibilitychange', () => { if (on && !document.hidden) read(); });
  }
  const entries = async () => { await read(); if (!data) throw new Error('unavailable'); return ['global', 'local'].flatMap((p) => list(p).map((x) => ({ k: `${p}|${key(x)}`, d: x.said, who: x.who, name: x.reason, text: [x.place, x.topic, x.detail, x.leads_to, x.role, x.words, x.watch, x.checked, x.was].filter(Boolean).join(' ') }))); };
  const aim = (k) => { part = k.startsWith('local|') ? 'local' : 'global'; const id = k.slice(k.indexOf('|') + 1), x = list(part).find((y) => key(y) === id); opened.add(id); if (x) opened.add(`${part}|${since(x)}`); draw(); };
  window.MacroDeskUnique = { start, show, entries, aim, usable: () => !!deps?.usable };
})();
