/* Macro Desk — Themes tab, "2026 check" (his ask, 2 Jan 2027, 10:53: "in a separate tab ... evaluation"): the big moves of 2026 and, for each, a few
   unique views that were around before it, for and against. It is about his radar, not a hit rate (his words, 10:59 and 11:00): so no pooled
   score, no ranking by who was right, and nothing left out because it was wrong. What followed stands beside each view as a plain fact.
   Data: `radar` inside rpc dash_debates_recent, never in this public repo:
     { d: prices to, read: what has been read so far, moves: [{ id, t, from, to, what: levels, why, src: [{ t, u }], crowd?: what most people said then, gap?: what is missing,
       views: [{ n, a, d, o?: day the show came out, u, t: the view, y: why, q?: exact words, s: 'with' | 'against' | 'both',
         f?: { mk: market, from: day of the first close after it, lvl, ch: [1, 2, 3 months; null = not over yet], bad: furthest against the view, badd: its day } }] }] }
   debates.js calls MacroDeskRadar.view(radar, tools) with its own day(), said(), plural(), aside() and the set of opened lines. */
(() => {
  const SIDE = { with: ['Pointed to it', 'db-in-a'], against: ['Pointed the other way', 'db-in-b'], both: ['Saw both ways', ''] };
  const SPAN = ['1 month', '2 months', '3 months'];
  const list = (x) => (Array.isArray(x) ? x : []);
  function view(r, { esc, day, said, plural, aside, open }) {
    const safe = (u) => (/^https?:\/\//.test(u || '') ? u : '');
    const after = (f) => (!f ? '<div class="db-because">No single market to follow for this one.</div>'
      : `<div class="db-after"><b>${esc(f.mk)}</b> ${esc(f.lvl)} on ${day(f.from)}. After ${SPAN.map((s, i) => `${s}: ${f.ch?.[i] == null ? 'not over yet' : `<b>${esc(f.ch[i])}</b>`}`).join(' · ')}.${f.bad ? ` Furthest against the view on the way: ${esc(f.bad)}${f.badd ? ` on ${day(f.badd)}` : ''}.` : ''}</div>`);
    const one = (v, i, m) => { const key = `radar|q|${m.id}|${i}`, [word, cls] = SIDE[v.s] || SIDE.both; return `<li class="db-rare"><div class="db-tags"><span class="${cls}">${word}</span></div>
      <div class="db-point">${esc(v.t)}</div><div><b>${esc(v.n)}</b>${v.a ? ` <span class="db-meta">${esc(v.a)}</span>` : ''} <span class="db-meta">${said(v, esc)}</span>${aside(v.n) ? ` <span class="db-meta db-person">(note as of today: ${esc(aside(v.n))})</span>` : ''}</div>
      ${v.y ? `<div class="db-because"><b>Why:</b> ${esc(v.y)}</div>` : ''}${v.q ? `<details class="db-quote" data-key="${esc(key)}" ${open.has(key) ? 'open' : ''}><summary>In their words</summary>${esc(v.q)}</details>` : ''}${after(v.f)}</li>`; };
    const move = (m) => { const key = `radar|${m.id}`, vs = list(m.views), n = (s) => vs.filter((v) => v.s === s).length;
      return `<section class="card db-part" data-move="${esc(m.id)}"><details class="db-why" data-key="${esc(key)}" ${open.has(key) ? 'open' : ''}><summary><b>${esc(m.t)}</b> <small>${day(m.from)} to ${day(m.to)}</small><div>${esc(m.what)}</div><small>${vs.length ? `${plural(vs.length, 'view', 'views')} from before it, ${n('with')} pointing to it` : 'Views from before it still to come'}</small></summary>
        <p class="small"><b>What drove it:</b> ${esc(m.why)}${list(m.src).filter((s) => safe(s.u)).map((s) => ` <a href="${esc(s.u)}" target="_blank" rel="noopener">${esc(s.t)}</a>`).join(',')}</p>
        ${m.crowd ? `<p class="small"><b>What most people said then:</b> ${esc(m.crowd)}</p>` : ''}${m.gap ? `<p class="small muted">${esc(m.gap)}</p>` : ''}
        ${vs.length ? `<ul class="db-voices">${vs.map((v, i) => one(v, i, m)).join('')}</ul>` : ''}</details></section>`; };
    const moves = [...list(r?.moves)].sort((a, b) => String(b.from).localeCompare(String(a.from)));
    return `<div class="db-pick"></div><p class="small muted">The big moves of 2026 and, for each, a few unique views said before it, for and against. They were picked before looking at what followed, so the ones that went wrong are here too. Hindsight cannot be ruled out fully: the moves themselves are known. Changes are the market's own, up or down.${r?.d ? ` Prices to ${day(r.d)}.` : ''}${r?.read ? ` ${esc(r.read)}` : ''}</p>
      ${moves.length ? moves.map(move).join('') : '<p class="muted">Nothing here yet.</p>'}`;
  }
  window.MacroDeskRadar = { view };
})();
