/* Macro Desk — Studies tab (27 Dec 2026, owner's ask: one tab for every study done by Codex, Gemini and Opus, each with
   what was studied in simple language and its main takeaway, "no particular relationship" included). It replaces the
   Research tab of 19 Dec: the full findings and daily scan items that tab held now open under the study they belong to.
   Data: dash.config 'research_tab' (never in this public repo), read through rpc dash_research (migration 047, signed-in
   desk users only). `studies` holds the plain summaries; `runs` and `scans` come from scripts/research_tab/build.py.
   A run with no summary yet is still listed, so a new result can never be missing from here.
   app.js calls MacroDeskStudies.render(el, deps). Format of an entry: docs/studies.md. */
(() => {
  const MAKERS = [['codex', 'Codex'], ['gemini', 'Gemini'], ['opus', 'Opus']];
  const ABOUT = {
    codex: 'Number work: tests on price and data history, by ChatGPT in Codex, with the earlier ones from its Astra chats.',
    gemini: 'Web research: what Gemini read and pulled together each night. Nothing here was tested on price history.',
    opus: 'Studies by Claude itself: its own tests, and readings of a book, a paper or a deal.',
  };
  const PR = 'https://github.com/mayank201181/Claudemacrotrades/pull/';
  let data = null, dataAt = 0, gen = 0;
  const ui = { by: 'codex', q: '', tag: '', link: null };
  const open = new Set(); // entries the reader opened, kept across a redraw

  const owns = (key, run) => run.id === key || (!run.id && String(run.title || '').startsWith(key));
  const newest = (a, b) => String(b.d || '').localeCompare(String(a.d || ''));

  // Every summary with its full findings, then whatever has no summary yet.
  function entries(d) {
    const runs = d.runs || [], scans = d.scans || [], usedRuns = new Set(), usedScans = new Set();
    const out = (d.studies || []).map((s) => {
      const keys = s.runs || [s.id];
      const r = runs.filter((x) => keys.some((k) => owns(k, x))), c = scans.filter((x) => keys.includes(x.run));
      r.forEach((x) => usedRuns.add(x)); c.forEach((x) => usedScans.add(x));
      return { ...s, r, c };
    });
    const left = new Map();
    const bare = (id, date, title) => {
      if (!left.has(id)) left.set(id, { id, by: /\bClaude desk\b/.test(title) ? 'opus' : 'codex', d: date, title, tag: 'New', r: [], c: [] });
      return left.get(id);
    };
    for (const r of runs) if (!usedRuns.has(r)) bare(r.id || r.title, r.date, r.title).r.push(r);
    for (const s of scans) if (!usedScans.has(s)) bare(s.run, s.date, `${s.run} daily scan`).c.push(s);
    for (const e of [...out, ...left.values()]) {
      e.key = `${e.by}|${e.id}`;
      e.words = [e.id, e.title, e.what, e.take, e.tag, ...e.r.flatMap((r) => [r.title, ...(r.items || [])]),
        ...e.c.flatMap((s) => [s.topic, s.headline, s.caveat, ...(s.assets || [])])].join(' ').toLowerCase();
    }
    return [...out, ...left.values()].sort(newest);
  }

  // The study a link names, whoever made it (owner's ask, 1 Jan 2027: "can't it wire to the study where the study is"). A link's maker only
  // decides between two of one name. A run or a scan that has no entry of its own stands inside the study it belongs to.
  function named(list, { id, by }) {
    const k = id.trim().toLowerCase(), is = (x) => String(x || '').toLowerCase() === k;
    const own = list.filter((e) => is(e.id)), hits = own.length ? own : list.filter((e) => (e.runs || []).some(is) || e.r.some((x) => is(x.id)) || e.c.some((x) => is(x.run)));
    return hits.find((e) => e.by === by) || hits[0] || null;
  }

  const sgt = (t) => (Date.parse(t) ? `${new Date(Date.parse(t) + 8 * 36e5).toISOString().slice(0, 16).replace('T', ' ')} SGT` : 'at an unknown time');
  const safe = (u) => (/^https:\/\//.test(u || '') ? u : '');
  function card(e, esc, linked) {
    const prs = [...new Set([...(e.pr || []), ...e.r.flatMap((r) => r.pr || [])])].map((n) => `<a href="${PR}${Number(n)}" target="_blank" rel="noopener">files #${Number(n)}</a>`);
    const links = (e.links || []).filter((l) => safe(l.u)).map((l) => `<a href="${esc(l.u)}" target="_blank" rel="noopener">${esc(l.t || 'open')}</a>`);
    const full = [
      ...(e.more || []).map((t) => `<li>${esc(t)}</li>`),
      ...e.r.flatMap((r) => [e.r.length > 1 || !e.take ? `<li class="st-head"><b>${esc(r.title)}</b></li>` : '', ...(r.items || []).map((t) => `<li>${esc(t)}</li>`)]),
      ...e.c.map((s) => `<li><b>${esc(s.topic || '')}</b>: ${esc(s.headline)}${s.n == null ? '' : ` <span class="muted">n ${esc(String(s.n))}</span>`}${(s.assets || []).length ? ` <span class="muted">${s.assets.map(esc).join(', ')}</span>` : ''}${s.caveat ? ` <span class="muted">Caveat: ${esc(s.caveat)}</span>` : ''}</li>`),
    ].join('');
    return `<article class="card st-card" data-study="${esc(e.key)}"${linked ? ' data-linked' : ''}>
      <div class="st-meta"><time>${esc(e.d || 'no date')}</time> <span class="st-id">${esc(e.id)}</span>${e.tag ? ` <span class="st-tag">${esc(e.tag)}</span>` : ''}</div>
      <h3>${esc(e.title)}</h3>
      ${e.what ? `<p><b>Studied:</b> ${esc(e.what)}</p>` : ''}
      ${e.take ? `<p class="st-take"><b>Takeaway:</b> ${esc(e.take)}</p>` : '<p class="st-take">The plain summary is not written yet. The full findings are below.</p>'}
      ${full ? `<details data-key="${esc(e.key)}" ${open.has(e.key) ? 'open' : ''}><summary>Full findings</summary><ul>${full}</ul></details>` : ''}
      ${prs.length || links.length ? `<div class="small st-links">${[...links, ...prs].join(' · ')}</div>` : ''}
    </article>`;
  }

  function draw(el, deps) {
    const { esc } = deps, all = entries(data), one = ui.link && named(all, ui.link);
    if (one) { ui.by = one.by; open.add(one.key); }
    const q = ui.q.trim().toLowerCase();
    const found = all.filter((e) => !q || q.split(/\s+/).every((w) => e.words.includes(w)));
    // A search goes to the button that has the hit; a button he presses himself stays.
    const has = (by) => found.some((e) => e.by === by);
    if (ui.seek && !has(ui.by)) ui.by = MAKERS.map(([k]) => k).find(has) || ui.by;
    ui.seek = false;
    const mine = found.filter((e) => e.by === ui.by);
    const tags = [...new Set(mine.map((e) => e.tag).filter(Boolean))];
    if (ui.tag && !tags.includes(ui.tag)) ui.tag = '';
    const rows = one ? [one] : mine.filter((e) => !ui.tag || e.tag === ui.tag);
    el.innerHTML = `<div class="studies-tab">
      <div class="toolbar">
        <div class="seg" id="stBy" role="tablist" aria-label="Who did the study">${MAKERS.map(([k, n]) => `<button role="tab" data-by="${k}" aria-selected="${ui.by === k}" class="${ui.by === k ? 'active' : ''}">${n} <small>${found.filter((e) => e.by === k).length}</small></button>`).join('')}</div>
        <input id="stQ" type="search" aria-label="Search studies" placeholder="Search studies" value="${esc(ui.q)}">
      </div>
      ${tags.length > 1 && !one ? `<div class="seg" id="stTags">${['', ...tags].map((t) => `<button data-tag="${esc(t)}" class="${ui.tag === t ? 'active' : ''}">${esc(t || 'All')}</button>`).join('')}</div>` : ''}
      ${ui.link ? `<p class="note" id="stLink" role="status">${one ? `The study you came for, ${esc(one.id)}.` : `There is no study named ${esc(ui.link.id)} here yet.`} <button type="button" class="linkbtn" id="stAll">Show all studies</button></p>` : ''}
      <p class="small muted">${ABOUT[ui.by]} Newest first. Updated ${esc(sgt(data.generated_utc))}.</p>
      ${rows.length ? rows.map((e) => card(e, esc, e === one)).join('') : `<p class="muted">${q ? 'Nothing matches here.' : 'No studies here yet.'}</p>`}
    </div>`;
    const on = (sel, fn) => el.querySelectorAll(sel).forEach((b) => b.addEventListener('click', () => { ui.link = null; fn(b.dataset); draw(el, deps); }));
    on('#stAll', () => {});
    on('#stBy button', (x) => { ui.by = x.by; ui.tag = ''; });
    on('#stTags button', (x) => { ui.tag = x.tag; });
    el.querySelector('#stQ').addEventListener('input', (ev) => {
      ui.q = ev.target.value; ui.link = null; ui.seek = true; const pos = ev.target.selectionStart;
      draw(el, deps);
      const box = el.querySelector('#stQ'); box.focus(); box.setSelectionRange(pos, pos);
    });
    el.querySelectorAll('details[data-key]').forEach((x) => x.addEventListener('toggle', () => { open[x.open ? 'add' : 'delete'](x.dataset.key); }));
  }

  async function render(el, deps) {
    const my = ++gen;
    if (!data || Date.now() - dataAt > 10 * 60000) {
      if (!data) el.innerHTML = '<div class="muted">Loading studies…</div>';
      try {
        const got = await deps.rpc('dash_research', {});
        if (!got || !Array.isArray(got.runs)) throw new Error('nothing stored yet');
        data = got; dataAt = Date.now();
      } catch (e) {
        if (my === gen && deps.active()) el.innerHTML = `<div class="muted" role="alert">Studies unavailable. Select the tab again to retry.</div>`;
        return;
      }
    }
    if (my !== gen || !deps.active()) return;
    draw(el, deps);
  }

  // Search opens one study: its maker's tab, every filter off, so the line is there. A link (?tab=research&study=C28) names the study, and the
  // page opens on that study alone, under the maker who has it.
  const aim = (by, id = '') => { Object.assign(ui, { by, q: '', tag: '', link: id ? { id, by } : null }); };
  window.MacroDeskStudies = { render, aim, entries };
})();
