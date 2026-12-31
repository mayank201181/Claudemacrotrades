// Grok tab (owner's ask, 25 Dec 2026): every mail Grok sends, newest first, with its posts and links. Grok.gs
// brings each one in within about 5 minutes (dash.feeds family 'groklive', rpc dash_grok_live, migration 060). The long
// morning report and the crowding check are one line here, with a button that opens them.
(() => {
  const NAME = { finds: 'Finds', data_apac: 'Data · Asia', data_emea: 'Data · Europe', data_amer: 'Data · Americas', bank_calls: 'Bank calls',
    asia_colour: 'Asia colour', missed: 'Missed by the page', policy_posts: 'Policy posts' };
  const REPORT = { grokbot: 'Morning report', chatgpt: 'Morning report, ChatGPT copy', crowding: 'Crowding check' };
  const PAGE = 25, LOOK = 8; // a repeat check asks for the newest few only
  let rows = [], more = false, home = null;

  // The count Grok prints at the end of a subject ("· 5 items", "· 3 new, 4 updates").
  const count = (s) => String(s || '').match(/·\s*(\d+ (?:item|post|new|gap|update|change)[^·]*)$/i)?.[1] || '';
  // "VIRAL FINTWIT · FX · Sat 26 Dec 14:28 SGT · 3 posts": the market is in the subject.
  const label = (r) => r.source === 'viral' ? ['Viral posts', String(r.subject || '').split(/\s*·\s*/)[1]].filter(Boolean).join(' · ') : NAME[r.source];
  // A sweep that found no page to compare still writes "0 gaps" in its subject: say what happened, not a clean result.
  const tail = (r) => r.source === 'missed' && (r.sections || []).some((s) => /no comparison was run/i.test(s.html || '')) ? 'no comparison run' : count(r.subject);
  const bare = (s) => String(s || '').replace(/^DESK INPUT\s*[—–-]+\s*/i, '');

  function card(r, d) {
    const time = d.sgtTime(r.sent_at).slice(11, 16);
    const head = (name, note) => `<b>${time}</b> · <b>${d.esc(name)}</b>${note ? ` <span class="muted small">${d.esc(note)}</span>` : ''}`;
    if (r.family === 'grok') {
      return `<div class="card gk-report">${head(REPORT[r.source] || 'Report', '')} <button type="button" class="linkbtn" data-report="${d.esc(r.d)}" data-src="${d.esc(r.source)}">Open</button></div>`;
    }
    const html = (r.sections || []).map((s) => s.html).join('');
    return `<div class="card"><details open><summary>${head(label(r) || bare(r.subject), label(r) ? tail(r) : '')}</summary><div class="rich">${html}</div></details></div>`;
  }

  // Only what is new is added, so a refresh never moves the page or reopens a mail he closed.
  function paint(el, d) {
    if (home !== el || !el.querySelector('#gkList')) {
      home = el;
      el.innerHTML = '<div id="gkList"></div><button type="button" class="ghost" id="gkMore" hidden>Show earlier</button>';
      el.querySelector('#gkList').onclick = (e) => { const b = e.target.closest('[data-report]'); if (b) d.report(b.dataset.report, b.dataset.src); };
    }
    const list = el.querySelector('#gkList');
    const have = new Map([...list.children].map((x) => [x.dataset.id, x]));
    const today = d.sgtTime(Date.now()).slice(0, 10);
    let day = '', at = null;
    const place = (id, make, all) => {
      let x = have.get(id);
      if (!x) { x = document.createElement('div'); x.dataset.id = id; x.innerHTML = make(); window.MacroDeskPosts?.wire(x, all); }
      const next = at ? at.nextSibling : list.firstChild;
      if (x !== next) list.insertBefore(x, next);
      at = x; have.delete(id);
    };
    for (const r of rows) {
      const on = d.sgtTime(r.sent_at).slice(0, 10);
      if (on !== day) { day = on; place('day ' + on + (on === today ? ' today' : ''), () => `<h2 class="sec">${on === today ? 'Today, ' : ''}${d.esc(d.dayLabel(on))}</h2>`); }
      place(`${r.gmail_id} ${r.parsed_at}`, () => card(r, d), r.source === 'viral');
    }
    have.forEach((x) => x.remove());
    if (!rows.length) list.innerHTML = '<div class="card empty">No Grok emails yet.</div>';
    const b = el.querySelector('#gkMore');
    b.hidden = !more;
    b.onclick = async () => {
      b.disabled = true;
      try { await read(d, rows[rows.length - 1].sent_at); if (d.active()) paint(el, d); } catch { b.textContent = 'Could not load. Try again'; }
      b.disabled = false;
    };
  }

  async function read(d, before = null) {
    const ask = async (limit) => {
      const x = await d.rpc('dash_grok_live', { p_before: before, p_limit: limit });
      if (!Array.isArray(x)) throw new Error('no list');
      return x;
    };
    let got = await ask(before || !rows.length ? PAGE : LOOK);
    // More new mails than that since the last look: start the list again rather than leave a gap.
    const joined = before || rows.some((r) => got.some((x) => x.gmail_id === r.gmail_id));
    if (!joined && rows.length) got = await ask(PAGE);
    const ids = new Set(got.map((r) => r.gmail_id));
    if (!joined) { rows = got; more = got.length === PAGE; } else {
      rows = [...rows.filter((r) => !ids.has(r.gmail_id)), ...got].sort((a, b) => Date.parse(b.sent_at) - Date.parse(a.sent_at));
      if (before) more = got.length === PAGE;
    }
  }

  async function render(el, d) {
    if (rows.length) paint(el, d); else { home = null; el.innerHTML = '<div class="muted">Loading…</div>'; }
    try {
      await read(d);
      if (!d.active()) return;
      paint(el, d);
      d.note.textContent = rows.length ? `Last email ${d.ago(rows[0].sent_at)} · checked ${d.sgtTime(Date.now()).slice(11)}` : '';
    } catch {
      if (!d.active()) return;
      d.note.textContent = `Could not check for new emails at ${d.sgtTime(Date.now()).slice(11)}.`;
      if (!rows.length) {
        el.innerHTML = '<div class="card empty" role="alert">Could not load Grok\'s emails. <button type="button">Retry</button></div>';
        el.querySelector('button').onclick = () => render(el, d);
      }
    }
  }
  window.MacroDeskGrok = { render };
})();
