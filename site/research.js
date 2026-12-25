/* Macro Desk — Research tab (19 Dec 2026, owner's ask: "put a tab on macro desk for this also, so we can keep on
   accumulating this knowledge"). Every verified Codex study and every daily scan item, newest first, with a search
   box and asset chips. The thread that verifies each run rebuilds the file (scripts/research_tab/build.py) and stores
   it in dash.config 'research_tab' (not in this public repo); this file reads it through rpc dash_research
   (migration 047, signed-in desk users only). The same results reach both Takeaways through
   bundle sections 3g/3h, and R100 makes each run re-judge open and pending cards against them.
   app.js calls MacroDeskResearch.render(el, deps). */
(() => {
  let data = null; let dataAt = 0; let gen = 0;
  const ui = { q: '', asset: '', view: 'all' };

  const matches = (txt) => !ui.q || txt.toLowerCase().includes(ui.q.toLowerCase());
  const hasAsset = (txt) => !ui.asset || txt.toUpperCase().includes(ui.asset);

  function assetsOf(d) {
    const n = new Map();
    for (const s of d.scans || []) for (const a of s.assets || []) n.set(a, (n.get(a) || 0) + 1);
    return [...n.entries()].sort((a, b) => b[1] - a[1]).slice(0, 24).map(([a]) => a);
  }

  function draw(el, deps) {
    const { esc } = deps; const d = data;
    const prLink = (n) => `<a href="https://github.com/mayank201181/Claudemacrotrades/pull/${Number(n)}" target="_blank" rel="noopener">#${Number(n)}</a>`;
    const runs = (d.runs || []).filter((r) => { const t = `${r.title} ${(r.items || []).join(' ')}`; return matches(t) && hasAsset(t); });
    const scans = (d.scans || []).filter((s) => {
      const t = `${s.topic || ''} ${s.headline || ''} ${s.caveat || ''} ${(s.assets || []).join(' ')}`;
      return matches(t) && (!ui.asset || (s.assets || []).includes(ui.asset) || hasAsset(t));
    });
    const chips = assetsOf(d).map((a) => `<button class="${ui.asset === a ? 'active' : ''}" data-asset="${esc(a)}">${esc(a)}</button>`).join('');
    const bar = `<div class="toolbar" style="flex-wrap:wrap;gap:6px">
      <div class="seg" id="rsView"><button data-v="all" class="${ui.view === 'all' ? 'active' : ''}">All</button><button data-v="studies" class="${ui.view === 'studies' ? 'active' : ''}">Studies and findings</button><button data-v="scans" class="${ui.view === 'scans' ? 'active' : ''}">Daily scan items</button></div>
      <input id="rsQ" type="search" placeholder="Search (e.g. BoE, seasonal, KOSPI)" value="${esc(ui.q)}" style="min-width:220px">
      <span class="muted small">${runs.length} runs · ${scans.length} scan items · built ${esc(d.generated_utc || '—')} UTC</span></div>
      <div class="seg" id="rsAssets" style="flex-wrap:wrap;margin:4px 0">${ui.asset ? '<button data-asset="">all assets</button>' : ''}${chips}</div>`;
    const note = `<div class="small muted" style="margin:6px 0">${esc(d.note || '')}</div>`;

    const runsT = ui.view === 'scans' ? '' : `<h3>Studies and verified findings (newest first)</h3>
      ${runs.length ? runs.map((r) => `<details class="card" ${r === runs[0] ? 'open' : ''} style="margin:6px 0">
        <summary><b>${esc(r.date || '')}</b> · <b>${esc(r.id || 'note')}</b> <span class="muted small">${esc(r.kind || '')}</span> · ${esc(r.title)} ${(r.pr || []).length ? `<span class="small">${r.pr.map(prLink).join(' ')}</span>` : ''}</summary>
        <ul style="margin:6px 0 0 18px">${(r.items || []).map((i) => `<li>${esc(i)}</li>`).join('')}</ul></details>`).join('') : '<div class="muted">Nothing matches.</div>'}`;

    const scansT = ui.view === 'studies' ? '' : `<h3>Daily scan items (descriptive, not tested)</h3>
      ${scans.length ? `<table class="grid"><thead><tr><th>Date</th><th>Run</th><th>Topic</th><th>Finding</th><th class="num">n</th><th>Assets</th><th>Caveat</th></tr></thead><tbody>
      ${scans.map((s) => `<tr><td>${esc(s.date)}</td><td>${esc(s.run)}</td><td>${esc(s.topic || '')}</td><td>${esc(s.headline)}</td><td class="num">${s.n == null ? '—' : esc(String(s.n))}</td><td class="small">${(s.assets || []).map(esc).join(', ')}</td><td class="small muted">${esc(s.caveat || '')}</td></tr>`).join('')}
      </tbody></table>` : '<div class="muted">Nothing matches.</div>'}`;

    el.innerHTML = `<div class="research-tab">${bar}${note}${runsT}${scansT}</div>`;
    el.querySelector('#rsQ').addEventListener('input', (e) => { ui.q = e.target.value; const pos = e.target.selectionStart; draw(el, deps); const q = el.querySelector('#rsQ'); q.focus(); q.setSelectionRange(pos, pos); });
    el.querySelectorAll('#rsView button').forEach((b) => b.addEventListener('click', () => { ui.view = b.dataset.v; draw(el, deps); }));
    el.querySelectorAll('#rsAssets button').forEach((b) => b.addEventListener('click', () => { ui.asset = b.dataset.asset; draw(el, deps); }));
  }

  async function render(el, deps) {
    const my = ++gen;
    if (!data || Date.now() - dataAt > 10 * 60000) {
      el.innerHTML = '<div class="muted">Loading research…</div>';
      try {
        const got = await deps.rpc('dash_research', {});
        if (!got || !Array.isArray(got.runs)) throw new Error('no research stored yet');
        data = got; dataAt = Date.now();
      } catch (e) {
        if (my === gen && deps.active()) el.innerHTML = `<div class="muted">Research file unavailable (${deps.esc(String(e.message || e))}).</div>`;
        return;
      }
    }
    if (my !== gen || !deps.active()) return;
    draw(el, deps);
  }
  // Search opens a line of this tab: every filter off, so the line is there.
  const clear = () => { Object.assign(ui, { q: '', asset: '', view: 'all' }); };
  window.MacroDeskResearch = { render, clear };
})();
