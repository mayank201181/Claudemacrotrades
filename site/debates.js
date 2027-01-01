/* Macro Desk — Themes tab (27 Dec 2026, owner's ask): the lasting market debates, built up from what speakers say on
   YouTube, podcasts, X and in print. The daily page that was called Themes is now News.
   A theme opens in two readings of the same views: reason by reason (tap one to see who gives it), then speaker by speaker,
   the latest views first and after them the views held the longest. No headline, no lean, no "wrong if" level: his words.
   Data: rpc dash_debates (migration 062, the owner's sign-in and the whole-dashboard link, never a one-tab link and never in this public repo):
     { d, built_at, since?, before?: { 'theme|reason': people then }, themes: [{ k, name, q, track?: [{ t, v, d, u }],
       sides: [{ t, why: [[code, reason]] } x2], voices: [{ n, a, d, s: 'a'|'b', r: [codes], t, u, since, was, c: day of the change, y: why }] }] }
   y is the reason in the person's own case (his ask, 27 Dec 2026, 20:43); 'none' = the source was read and gives none, 'unread' = it could
   not be read in full, empty = nobody has looked. The "Why" line stands only where the person gave the reason (his words, 27 Dec 2026, 21:07: "don't
   make up any reason or don't put any generic reason"); for everyone else there is no line at all.
   track is a line of figures followed daily, each with its own date and source (his yes, 1 Jan 2027, 18:12, for the Taiwan theme only).
   app.js calls MacroDeskDebates.render(el, deps). */
(() => {
  const FEW = 6; // speakers shown on each side before "Show all"
  // No theme is ever deleted (owner's words, 27 Dec 2026, 09:48): the ones people talk about now stand first and a quiet one
  // moves down. A view older than OLD days stays on the page, marked, and is not counted as current.
  const OLD = 30, LIVELY = 14;
  const MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
  let data = null, dataAt = 0, gen = 0, listTop = 0;
  const ui = { k: '' }, open = new Set(); // the theme on screen; reasons and long lists the reader opened

  const day = (d) => (/^\d{4}-\d\d-\d\d/.test(d || '') ? `${Number(d.slice(8, 10))} ${MON[d.slice(5, 7) - 1]}` : 'no date');
  const month = (d) => `${MON[d.slice(5, 7) - 1]} ${d.slice(0, 4)}`;
  const people = (vs) => { const n = now(vs).length, o = vs.length - n; return `${n || !o ? `${n} ${n === 1 ? 'person' : 'people'}` : ''}${n && o ? ', ' : ''}${o ? `${o} old` : ''}`; };
  const newest = (a, b) => String(b.d).localeCompare(String(a.d)) || a.n.localeCompare(b.n);
  const safe = (u) => (/^https?:\/\//.test(u || '') ? u : '');
  const age = (d) => Math.round((Date.parse(data.d) - Date.parse(d)) / 864e5);
  const old = (v) => !(age(v.d) <= OLD), now = (vs) => vs.filter((v) => !old(v));
  const talked = (t) => t.voices.filter((v) => age(v.d) <= LIVELY).length;
  const side = (t, i) => t.voices.filter((v) => v.s === 'ab'[i]);
  // A mind changed in the last two weeks first, then by date; old views last.
  const turned = (v) => !!v.was && age(v.c || v.d) <= LIVELY;
  const latest = (vs) => [...vs].sort((a, b) => old(a) - old(b) || turned(b) - turned(a) || newest(a, b));
  const longest = (vs) => vs.filter((v) => v.since).sort((a, b) => a.since.localeCompare(b.since) || newest(a, b));
  function reasons(t, i) {
    const vs = side(t, i);
    const rows = t.sides[i].why.map(([code, text]) => ({ code, text, who: vs.filter((v) => v.r.includes(code)).sort(newest) }))
      .filter((r) => r.who.length).sort((a, b) => now(b.who).length - now(a.who).length || b.who.length - a.who.length);
    const rest = (code, text, who) => (who.length ? [{ code: `${'ab'[i]}${code}`, text, who: who.sort(newest), none: true }] : []), free = vs.filter((v) => !v.r.length);
    return [...rows, ...rest('+', 'Other reasons', free.filter(own)), ...rest('-', 'No reason found', free.filter((v) => !own(v)))];
  }
  const own = (v) => (v.y && v.y !== 'none' && v.y !== 'unread' ? v.y : '');

  function voice(t, v, esc) {
    const date = safe(v.u) ? `<a href="${esc(v.u)}" target="_blank" rel="noopener">${day(v.d)}</a>` : day(v.d);
    const held = v.since ? ` · same view since ${month(v.since)}` : '';
    return `<li><div><b>${esc(v.n)}</b> <span class="db-meta">${v.a ? `${esc(v.a)} · ` : ''}${date}${held}</span>${old(v) ? ' <span class="db-old">old view</span>' : ''}</div>
      <div>${esc(v.t)}</div>${own(v) ? `<div class="db-because"><b>Why:</b> ${esc(own(v))}</div>` : ''}${v.was ? `<div class="db-was">Changed. Was: ${esc(v.was)}</div>` : ''}</li>`;
  }
  // A bar as long as the number of people (his ask, 27 Dec 2026, 10:33): teal for the first side, orange for the second.
  // `most` is the longest bar of the page: one scale for all themes on the list, one for both sides inside a theme.
  const bar = (n, most, i) => `<i class="db-bar db-${'ab'[i]}" style="width:${most ? Math.round((1000 * n) / most) / 10 : 0}%" aria-hidden="true"></i>`;
  function reason(t, r, i, most, esc) {
    const key = `${t.k}|${r.code}`, then = data.before?.[key], more = then == null || r.none ? 0 : now(r.who).length - then;
    return `<details class="db-why${r.none ? ' db-none' : ''}" data-key="${esc(key)}" ${open.has(key) ? 'open' : ''}>
      <summary><span>${esc(r.text)}</span> <small>${people(r.who)}${more ? `, ${more > 0 ? '+' : '−'}${Math.abs(more)} since ${day(data.since)}` : ''}</small>${r.none ? '' : bar(now(r.who).length, most, i)}</summary>
      <ul class="db-voices">${r.who.map((v) => voice(t, v, esc)).join('')}</ul></details>`;
  }
  function speakers(t, i, kind, vs, esc) {
    const key = `${t.k}|${kind}${i}`, all = open.has(key);
    return `<section class="db-side-${'ab'[i]}"><h4>${esc(t.sides[i].t)} <small>${people(vs)}</small></h4>
      ${vs.length ? `<ul class="db-voices">${(all ? vs : vs.slice(0, FEW)).map((v) => voice(t, v, esc)).join('')}</ul>` : '<p class="muted small">Nobody on this side yet.</p>'}
      ${vs.length > FEW ? `<button type="button" class="linkbtn" data-more="${esc(key)}">${all ? 'Show fewer' : `Show all ${vs.length}`}</button>` : ''}</section>`;
  }
  // Figures followed daily. Each keeps the date it was read: one the daily run could not refresh says so after two days.
  function tracked(t, esc) {
    if (!t.track?.length) return '';
    const late = (d) => Math.floor((Date.now() - Date.parse(`${d}T00:00:00+08:00`)) / 864e5);
    return `<p class="db-track"><b>Tracked daily:</b> ${t.track.map((x) => `<span>${esc(x.t)}: <b>${esc(x.v)}</b> (${safe(x.u) ? `<a href="${esc(x.u)}" target="_blank" rel="noopener">${day(x.d)}</a>` : day(x.d)}${late(x.d) > 2 ? `, <span class="db-stale">stale by ${late(x.d)} days</span>` : ''})</span>`).join(' · ')}</p>`;
  }
  const two = (f) => `<div class="db-two">${f(0)}${f(1)}</div>`;

  function theme(t, esc) {
    const why = [reasons(t, 0), reasons(t, 1)], most = Math.max(1, ...why.flat().filter((r) => !r.none).map((r) => now(r.who).length));
    return `<button type="button" class="linkbtn db-back">‹ All themes</button>
      <h2>${esc(t.name)}</h2><p class="muted">${esc(t.q)}</p>${tracked(t, esc)}
      <h3>Main reasons <small>tap one to see who gives it</small></h3>
      ${two((i) => `<section class="db-side-${'ab'[i]}"><h4>${esc(t.sides[i].t)} <small>${people(side(t, i))}</small></h4>${why[i].map((r) => reason(t, r, i, most, esc)).join('')}</section>`)}
      <h3>Latest views <small>a changed mind first, then the newest</small></h3>
      ${two((i) => speakers(t, i, 'new', latest(side(t, i)), esc))}
      <h3>Held the longest <small>the same view for two months or more, with their latest words</small></h3>
      ${two((i) => speakers(t, i, 'old', longest(side(t, i)), esc))}
      <p class="small muted">One person counts once in a theme and can give several reasons. Our own record starts in September 2026; earlier start dates come from a list of past calls read back over three years, so a view may be older than shown. A view older than ${OLD} days is marked old and left out of the counts.</p>`;
  }
  function list(esc) {
    const most = Math.max(1, ...data.themes.flatMap((t) => [0, 1].map((i) => now(side(t, i)).length)));
    return `<p class="small muted">Lasting market themes, for and against, from what people say on YouTube, podcasts, X and in print. The ones most people spoke about in the last two weeks stand first; a quiet one moves down and is never removed. The longer a bar, the more people, on one scale for all themes. Tap a theme. Updated ${esc(day(data.d))}.</p>
      <div class="db-list">${[...data.themes].sort((a, b) => talked(b) - talked(a)).map((t) => `<button type="button" class="card db-theme" data-theme-key="${esc(t.k)}"><b>${esc(t.name)}</b><span class="muted">${esc(t.q)}</span>
        ${[0, 1].map((i) => { const top = reasons(t, i).find((r) => !r.none); return `<span><b>${now(side(t, i)).length}</b> ${esc(t.sides[i].t)}${bar(now(side(t, i)).length, most, i)}${top ? `<small>${esc(top.text)}</small>` : ''}</span>`; }).join('')}</button>`).join('')}</div>`;
  }

  function draw(el, deps) {
    const t = data.themes.find((x) => x.k === ui.k), again = () => draw(el, deps);
    const days = Math.floor((Date.now() - Date.parse(`${data.d}T00:00:00+08:00`)) / 864e5);
    el.innerHTML = `<div class="debates-tab">${days > 2 ? `<p class="db-stale">Not updated for ${days} days, since ${day(data.d)}.</p>` : ''}${t ? theme(t, deps.esc) : list(deps.esc)}</div>`;
    el.querySelectorAll('[data-theme-key]').forEach((b) => b.addEventListener('click', () => { listTop = window.scrollY; ui.k = b.dataset.themeKey; again(); window.scrollTo(0, 0); }));
    el.querySelector('.db-back')?.addEventListener('click', () => { ui.k = ''; again(); window.scrollTo(0, listTop); });
    el.querySelectorAll('details[data-key]').forEach((x) => x.addEventListener('toggle', () => { open[x.open ? 'add' : 'delete'](x.dataset.key); }));
    el.querySelectorAll('[data-more]').forEach((b) => b.addEventListener('click', () => {
      const k = b.dataset.more, y = window.scrollY; open[open.has(k) ? 'delete' : 'add'](k); again(); window.scrollTo(0, y);
    }));
  }

  async function load(rpc) {
    if (data && Date.now() - dataAt < 10 * 60000) return data;
    const got = await rpc('dash_debates', {});
    if (!got || !Array.isArray(got.themes)) throw new Error('nothing stored yet');
    dataAt = Date.now();
    return (data = got);
  }
  async function render(el, deps) {
    const my = ++gen;
    if (!data) el.innerHTML = '<div class="muted">Loading themes…</div>';
    try { await load(deps.rpc); } catch (e) {
      if (!data) { if (my === gen && deps.active()) el.innerHTML = `<div class="muted" role="alert">Themes unavailable. Select the tab again to retry.</div>`; return; }
    }
    if (my === gen && deps.active()) draw(el, deps);
  }

  // For the search box: one line per speaker and theme. Every speaker stands under a reason, "Other reasons" or "No reason found", so the line is there.
  const entries = async (rpc) => (await load(rpc)).themes.flatMap((t) => t.voices.map((v) => ({ k: t.k, d: v.d, theme: t.name, side: t.sides['ab'.indexOf(v.s)].t, n: v.n, a: v.a, t: v.t,
    why: [...(own(v) ? [own(v)] : []), ...v.r.map((c) => t.sides.flatMap((s) => s.why).find((w) => w[0] === c)?.[1]).filter(Boolean)] })));
  const aim = (k) => { ui.k = k; };
  window.MacroDeskDebates = { render, entries, aim };
})();
