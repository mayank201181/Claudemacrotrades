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
   RECENT (his ask, 1 Jan 2027, 22:41): the comments of the last month by day and theme, rpc dash_debates_recent (migration 076), loaded when opened:
     { d, first, start, rows: [{ k, n, a, d: said, g: counted on, s, r, t, y, u, x: source, m: what is new, f?: [new codes], was }], old: [{ k, n, a, d, t, u, x }] }
   rows are sorted by side; old is the shorter record from before `start`, which has no sides.
   UNIQUE VIEWS (named Rare views until 2 Jan 2027, his words; the code keeps `rare`; his ask, 1 Jan 2027, 22:47: an argument "which only one or two people are giving as of now" is where "the variant perception comes
   from"), from the same answer:
     few: [{ id, k: theme or '', x: subject when no theme fits, t: argument, r: reasons on the page that say the same ('spx:b7'), q?: exact words, c: how to check it, p: is it priced, o: 'known' | 'none' | 'open'
       (one web search outside our sources: known there, not found, not searched yet), ot: what it found, ou: its link, w: [{ n, a, d, u, was?: what this person
       thought before, when he says he changed his mind }] }],
     l?: 1 = left out of the Brief's Unique tab; g on each name = the day it counts on.
     m?: { n: people giving the reason, of: people on the subject, t: the same in words, d: counted on } on a `few` entry, where somebody counted it over all shows.
     up: [{ k, c: reason, was: people on the day `on`, w }]   reasons that few people gave on that day and more give now.
   GLOBAL MACRO AND LOCAL (his ask, 1 Jan 2027, 23:01: "we need all the above on both global macro and also local macro or micro things"): a theme
   carries g: 'global' | 'local', and one switch holds for all three views. Countries without a theme come with the themes:
     local: [{ c: country, q: what it covers, t: [themes about it], v: [{ n, a, d, t, u, e?: 1 = the person said something newer since }] }]
   EACH COUNTRY ITS OWN TAB (his ask, 2 Jan 2027, 08:34: "separate tabs for each of those countries"): a row of countries under Local, one choice for all
   three views (ui.only = '@' and the country). Under Themes it is a page of its own: unique views, its themes, then every other view. Taiwan, China and
   Japan show their global theme too.
   app.js calls MacroDeskDebates.render(el, deps). */
(() => {
  const FEW = 6; // speakers shown on each side before "Show all"
  // No theme is ever deleted (owner's words, 27 Dec 2026, 09:48): the ones people talk about now stand first and a quiet one
  // moves down. A view older than OLD days stays on the page, marked, and is not counted as current.
  const OLD = 30, LIVELY = 14;
  const MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
  let data = null, dataAt = 0, gen = 0, listTop = 0;
  // ui: the theme on screen; Themes or Recent, and its period, day and theme
  const ui = { k: '', sub: '', g: 'global', win: 1, date: '', only: '', span: 0, from: '', to: '' }; // only: a theme, or '@' and a country; span, from, to: the days chosen in Unique views, 0 = all
  let canRecent = false, recent = null, recentAt = 0, recentErr = false;
  const open = new Set(); // reasons and long lists the reader opened

  const day = (d) => (/^\d{4}-\d\d-\d\d/.test(d || '') ? `${Number(d.slice(8, 10))} ${MON[d.slice(5, 7) - 1]}` : 'no date');
  const month = (d) => `${MON[d.slice(5, 7) - 1]} ${d.slice(0, 4)}`;
  const people = (vs) => { const n = now(vs).length, o = vs.length - n; return `${n || !o ? `${n} ${n === 1 ? 'person' : 'people'}` : ''}${n && o ? ', ' : ''}${o ? `${o} old` : ''}`; };
  const newest = (a, b) => String(b.d).localeCompare(String(a.d)) || a.n.localeCompare(b.n);
  const safe = (u) => (/^https?:\/\//.test(u || '') ? u : '');
  const age = (d) => Math.round((Date.parse(data.d) - Date.parse(d)) / 864e5);
  const old = (v) => !(age(v.d) <= OLD), now = (vs) => vs.filter((v) => !old(v));
  const group = (t) => (t.g === 'local' ? 'local' : 'global'), countries = () => data.local || [];
  const split = () => countries().length > 0 || data.themes.some((t) => group(t) === 'local');
  // The country chosen under Local, if any.
  const country = () => (ui.g === 'local' && ui.only[0] === '@' ? countries().find((c) => c.c === ui.only.slice(1)) : undefined);
  const home = (k) => countries().find((c) => c.t?.includes(k));
  const themesIn = () => { const c = country(); return data.themes.filter((t) => (c ? c.t?.includes(t.k) : !split() || group(t) === ui.g)); };
  const wanted = (k) => !ui.only || ui.only === k || !!country(); // themesIn has already kept to the country
  const talked = (t) => t.voices.filter((v) => age(v.d) <= LIVELY).length;
  const side = (t, i) => t.voices.filter((v) => v.s === 'ab'[i]);
  // A mind changed in the last two weeks first, then by date; old views last.
  const turned = (v) => !!v.was && age((!v.c || v.c === v.d) && v.o ? v.o : v.c || v.d) <= LIVELY;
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
    const date = said(v, esc);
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
    return `<button type="button" class="linkbtn db-back">‹ ${country() ? esc(country().c) : 'All themes'}</button>
      <h2>${esc(t.name)}</h2><p class="muted">${esc(t.q)}</p>${tracked(t, esc)}${canRecent ? '<p><button type="button" class="linkbtn db-to-recent">Recent comments on this theme ›</button></p>' : ''}
      <h3>Main reasons <small>tap one to see who gives it</small></h3>
      ${two((i) => `<section class="db-side-${'ab'[i]}"><h4>${esc(t.sides[i].t)} <small>${people(side(t, i))}</small></h4>${why[i].map((r) => reason(t, r, i, most, esc)).join('')}</section>`)}
      <h3>Latest views <small>a changed mind first, then the newest</small></h3>
      ${two((i) => speakers(t, i, 'new', latest(side(t, i)), esc))}
      <h3>Held the longest <small>the same view for two months or more, with their latest words</small></h3>
      ${two((i) => speakers(t, i, 'old', longest(side(t, i)), esc))}
      <p class="small muted">One person counts once in a theme and can give several reasons. Our own record starts in September 2026; earlier start dates come from a list of past calls read back over three years, so a view may be older than shown. A view older than ${OLD} days is marked old and left out of the counts.</p>`;
  }
  // All countries: closed, with the newest view in sight.
  const line = (v, esc) => `<li><div><b>${esc(v.n)}</b> <span class="db-meta">${v.a ? `${esc(v.a)} · ` : ''}${said(v, esc)}</span>${old(v) ? ' <span class="db-old">old view</span>' : v.e ? ' <span class="db-old">earlier view</span>' : ''}</div><div>${esc(v.t)}</div></li>`;
  const countryList = (esc) => {
    const rows = countries().filter((c) => c.v.length).sort((x, y) => y.v[0].d.localeCompare(x.v[0].d));
    return ui.g !== 'local' || !rows.length ? '' : `<section class="card db-part" data-countries><h3>Country by country</h3>
      <p class="small muted">The newest views people gave, newest country first. Tap a line for all of them, or a country above for its own page.</p>
      ${rows.map((c) => `<details class="db-why" data-key="${esc(`country|${c.c}`)}" ${open.has(`country|${c.c}`) ? 'open' : ''}><summary><b>${esc(c.c)}</b> <small>${plural(c.v.length, 'view', 'views')}, ${esc(c.q)}</small><span class="db-newest">${esc(c.v[0].n)}, ${day(c.v[0].d)}: ${esc(c.v[0].t)}</span></summary>
        <ul class="db-voices">${c.v.map((v) => line(v, esc)).join('')}</ul></details>`).join('')}</section>`;
  };
  const held = (c) => c.v.length + data.themes.filter((t) => c.t?.includes(t.k)).reduce((n, t) => n + t.voices.length, 0);
  const lands = (esc) => (ui.g !== 'local' || !countries().length ? '' : `<div class="db-lands" role="group" aria-label="Country">${[['', 'All'], ...countries().map((c) => [`@${c.c}`, c.c, held(c)])].map(([k, w, n]) => `<button type="button" data-land="${esc(k)}" class="${ui.only === k ? 'active' : ''}" aria-pressed="${ui.only === k}">${esc(w)}${k ? ` <small>${n}</small>` : ''}</button>`).join('')}</div>`);
  function countryPage(c, esc, deps) {
    const themes = themesIn(), n = held(c), who = new Set([...c.v, ...themes.flatMap((t) => t.voices)].map((v) => v.n.toLowerCase())).size;
    return `<h2>${esc(c.c)}</h2><p class="muted">${esc(c.q)}</p>
      <p class="small muted">${plural(n, 'view', 'views')} from ${plural(who, 'person or bank', 'people and banks')} so far${n < 6 ? '. That is little: few of the shows and writers we follow speak about it' : ''}. Updated ${day(data.d)}.</p>
      ${!deps.recent ? '' : recent ? rareView(esc, c) : `<section class="card db-part"><h3>Unique views</h3><p class="muted">${recentErr ? 'Unavailable. Tap the country again to retry.' : 'Loading…'}</p></section>`}
      ${themes.length ? `<h3>For and against <small>tap to open</small></h3>${cardsOf(themes, esc)}` : ''}
      ${c.v.length ? `<section class="card db-part" data-views><h3>${themes.length ? 'Other views' : 'All views'} <small>${c.v.length}</small></h3><p class="small muted">Newest first.${themes.length ? '' : ' No for and against until there is enough on both sides.'}</p><ul class="db-voices">${c.v.map((v) => line(v, esc)).join('')}</ul></section>` : ''}`;
  }
  function cardsOf(themes, esc) {
    const most = Math.max(1, ...data.themes.flatMap((t) => [0, 1].map((i) => now(side(t, i)).length)));
    return `<div class="db-list">${themes.sort((a, b) => talked(b) - talked(a)).map((t) => `<button type="button" class="card db-theme" data-theme-key="${esc(t.k)}"><b>${esc(t.name)}</b><span class="muted">${esc(t.q)}</span>
        ${[0, 1].map((i) => { const top = reasons(t, i).find((r) => !r.none); return `<span><b>${now(side(t, i)).length}</b> ${esc(t.sides[i].t)}${bar(now(side(t, i)).length, most, i)}${top ? `<small>${esc(top.text)}</small>` : ''}</span>`; }).join('')}</button>`).join('')}</div>`;
  }
  const list = (esc) => `<p class="small muted">Lasting market themes, for and against, from what people say on YouTube, podcasts, X and in print. The ones most people spoke about in the last two weeks stand first; a quiet one moves down and is never removed. The longer a bar, the more people, on one scale for all themes. Tap a theme. Updated ${esc(day(data.d))}.</p>
      ${cardsOf(themesIn(), esc)}${countryList(esc)}`;

  // Recent ------------------------------------------------------------------------------------------------------------------
  const WINS = [[1, '1 day'], [2, '2 days'], [3, '3 days'], [7, '1 week'], [14, '2 weeks'], [31, '1 month']];
  const NEW = { c: 'Changed mind', r: 'New reason', p: 'Adds a reason', n: 'New voice' }, RANK = 'crpn';
  const back = (d, n) => new Date(Date.parse(d) - n * 864e5).toISOString().slice(0, 10);
  const plural = (n, a, b) => `${n} ${n === 1 ? a : b}`;
  const switcher = () => `<div class="seg db-sub" role="group" aria-label="Themes view"><button type="button" data-sub="" class="${ui.sub ? '' : 'active'}">Themes</button><button type="button" data-sub="recent" class="${ui.sub === 'recent' ? 'active' : ''}">Recent</button><button type="button" data-sub="rare" class="${ui.sub === 'rare' ? 'active' : ''}">Unique views</button></div>`;
  const groups = () => (split() ? `<div class="seg db-sub" role="group" aria-label="Global macro or local">${[['global', 'Global macro'], ['local', 'Local']].map(([g, w]) => `<button type="button" data-group="${g}" class="${ui.g === g ? 'active' : ''}" aria-pressed="${ui.g === g}">${w}</button>`).join('')}</div>` : '');
  const text = (t, v, c) => t.sides['ab'.indexOf(v.s)]?.why.find((w) => w[0] === c)?.[1];
  // d = the day it was said; o = the day the show came out, when that was later (his words, 2 Jan 2027, 09:16: dates on every view).
  const said = (v, esc) => { const w = `${day(v.d)}${v.o ? `, show out ${day(v.o)}` : ''}`; return safe(v.u) ? `<a href="${esc(v.u)}" target="_blank" rel="noopener">${w}</a>` : w; };
  function comment(t, v, esc) {
    const sd = t.sides['ab'.indexOf(v.s)], points = v.r.map((c) => [text(t, v, c), v.f?.includes(c)]).filter((x) => x[0]);
    return `<li><div><b>${esc(v.n)}</b> <span class="db-meta">${v.a ? `${esc(v.a)} · ` : ''}${esc(v.x)} · ${said(v, esc)}</span></div>
      <div class="db-tags">${NEW[v.m] ? `<span class="db-tag${v.m === 'c' ? ' db-turn' : ''}">${NEW[v.m]}</span> ` : ''}${sd ? `<span class="db-in-${v.s === 'a' ? 'a' : 'b'}">${esc(sd.t)}</span>` : ''}</div>
      <div>${esc(v.t)}</div>${own(v) ? `<div class="db-because"><b>Why:</b> ${esc(own(v))}</div>` : ''}${v.was ? `<div class="db-was">Was: ${esc(v.was)}</div>` : ''}${points.length ? `<div class="db-because"><b>Points to:</b> ${points.map(([x, n]) => `${esc(x)}${n ? ' <b>(new here)</b>' : ''}`).join('; ')}</div>` : ''}</li>`;
  }
  const note = (v, esc) => `<li><div><b>${esc(v.n)}</b> <span class="db-meta">${v.a ? `${esc(v.a)} · ` : ''}${esc(v.x)} · ${said(v, esc)}</span></div><div>${esc(v.t)}</div></li>`;
  const span = () => (ui.date ? [ui.date, ui.date] : [back(recent.d, ui.win - 1), recent.d]);
  function part(t, esc) {
    const [from, to] = span(), inside = (d) => d >= from && d <= to, rank = (v) => (RANK.indexOf(v.m) + 1 || 9);
    const all = recent.rows.filter((v) => v.k === t.k && inside(v.g)), again = all.filter((v) => v.m === 'a');
    const fresh = all.filter((v) => v.m !== 'a' && t.sides['ab'.indexOf(v.s)]).sort((a, b) => rank(a) - rank(b) || newest(a, b));
    const old = recent.old.filter((v) => v.k === t.k && inside(v.d)).sort(newest);
    if (!all.length && !old.length) return null;
    const n = (m) => fresh.filter((v) => v.m === m).length, key = `${t.k}|recent`, few = ui.only || open.has(key) ? fresh.length : FEW;
    const more = [[n('c'), 'changed mind', 'changed minds'], [n('r'), 'new reason', 'new reasons'], [n('p'), 'adds a reason', 'add a reason'], [n('n'), 'new voice', 'new voices'], [again.length, 'same view again', 'same view again']].filter((x) => x[0]).map((x) => plural(...x));
    const closed = (kind, title, rows, one) => (rows.length ? `<details class="db-why" data-key="${esc(`${t.k}|${kind}`)}" ${open.has(`${t.k}|${kind}`) ? 'open' : ''}><summary>${title} <small>${rows.length}</small></summary><ul class="db-voices">${rows.map((v) => one(v)).join('')}</ul></details>` : '');
    return { n: fresh.length, all: all.length, old: old.length, html: `<section class="card db-part" data-part="${esc(t.k)}"><h3>${esc(t.name)}</h3>
      ${all.length ? `<p class="db-count">${[0, 1].map((i) => `<span class="db-in-${'ab'[i]}"><b>${all.filter((v) => v.s === 'ab'[i]).length}</b> ${esc(t.sides[i].t)}</span>`).join(' · ')}${more.length ? `<br><small>${more.join(' · ')}</small>` : ''}</p>` : ''}
      ${fresh.length ? `<ul class="db-voices">${fresh.slice(0, few).map((v) => comment(t, v, esc)).join('')}</ul>` : ''}
      ${!ui.only && fresh.length > FEW ? `<button type="button" class="linkbtn" data-more="${esc(key)}">${open.has(key) ? 'Show fewer' : `Show all ${fresh.length}`}</button>` : ''}
      ${closed('again', 'Same view again', again.sort(newest), (v) => comment(t, v, esc))}${closed('notes', 'Earlier notes, not sorted by side', old, (v) => note(v, esc))}</section>` };
  }
  function recentView(esc) {
    const [from, to] = span(), parts = themesIn().filter((t) => wanted(t.k)).map((t) => part(t, esc)).filter(Boolean).sort((a, b) => b.n - a.n || b.old - a.old);
    const abroad = ui.g === 'local' ? countries().filter((c) => !ui.only || ui.only === `@${c.c}`).map((c) => [c, c.v.filter((v) => v.d >= from && v.d <= to)]).filter((x) => x[1].length) : [];
    const sum = (k) => parts.reduce((x, p) => x + p[k], 0), days = Math.floor((Date.now() - Date.parse(`${recent.d}T00:00:00+08:00`)) / 864e5);
    return `<div class="db-pick"><div class="seg" role="group" aria-label="Period">${WINS.map(([n, w]) => `<button type="button" data-win="${n}" class="${!ui.date && ui.win === n ? 'active' : ''}" aria-pressed="${!ui.date && ui.win === n}">${w}</button>`).join('')}</div>
      <label>One day <input type="date" class="db-date" min="${esc(recent.first)}" max="${esc(recent.d)}" value="${esc(ui.date)}"></label>
      ${pickTheme(esc)}</div>
      ${days > 2 ? `<p class="db-stale">Not updated for ${days} days, since ${day(recent.d)}.</p>` : ''}
      <p class="small muted">${from === to ? `Collected on ${day(to)}` : `Collected ${day(from)} to ${day(to)}`}: ${plural(sum('all'), 'comment', 'comments')}, ${sum('n')} with something new${sum('old') ? `, and ${plural(sum('old'), 'earlier note', 'earlier notes')}` : ''}. Updated ${day(recent.d)}, about 11:00 each morning; the day runs from one update to the next, and the date beside a name is the day it was said.</p>
      ${from < recent.start ? `<p class="small muted">The record is thinner before ${day(recent.start)}: what was new was not marked day by day, notes to 22 Dec are not sorted by side, and 23 to 26 Dec hold only each person's latest view.</p>` : ''}
      ${parts.map((p) => p.html).join('')}${abroad.map(([c, vs]) => `<section class="card db-part" data-country="${esc(c.c)}"><h3>${esc(c.c)}</h3><p class="db-count"><small>${c.t?.length ? 'Other views' : 'No theme yet'}, by the day it was said</small></p><ul class="db-voices">${vs.map((v) => line(v, esc)).join('')}</ul></section>`).join('')}${parts.length || abroad.length ? '' : '<p class="muted">No comment collected here in this period. Try a longer one.</p>'}`;
  }

  // Unique views ----------------------------------------------------------------------------------------------------------------
  // UNIQUE IS A SHARE (his idea, 2 Jan 2027, 19:19, agreed 19:30: "if for a global macro there are 100 different voices ... even if 5 people are raising a particular
  // point, that might qualify as unique"), and it is the reason that is unique, not the view. Of the people who spoke on the subject in the last 30 days: one or two people, or up to
  // about 5% = unique ('u'); up to about 15% = spreading ('s'); more = widely held ('w', from five people, so 3 of 17 is not called that). Our numbers, a guide: every argument stays on the page.
  const level = (n, of) => (n <= 2 || (of && n / of <= 0.05) ? 'u' : !of || n < 5 || n / of <= 0.15 ? 's' : 'w');
  // THE DAYS (his ask, 2 Jan 2027, 19:41: "the reader can actually select the dates ... he can also select 2, 3, 4, 5 days"): quick buttons, one day, or a first and a last day. A name counts on
  // its day `g` (few_days.py in the project files: the day it was added, or said when that was more than a week earlier), the same day the Brief's Unique tab uses. Which box an argument stands
  // in is always judged over the last 30 days, never within the chosen days.
  const SPANS = [[1, '1 day'], [3, '3 days'], [5, '5 days'], [7, '7 days'], [0, 'All']];
  const counts = (v) => v.g || v.o || v.d;
  const lastDay = () => (recent.few || []).flatMap((x) => x.w.map(counts)).reduce((m, d) => (d > m ? d : m), recent.d);
  const chosenDays = () => { const a = ui.from, b = ui.to || ui.from; return a ? (a <= b ? [a, b] : [b, a]) : ui.span ? [back(lastDay(), ui.span - 1), lastDay()] : null; };
  const pickDays = (esc) => `<div class="seg db-spans" role="group" aria-label="Days">${SPANS.map(([n, w]) => `<button type="button" data-span="${n}" class="${!ui.from && ui.span === n ? 'active' : ''}" aria-pressed="${!ui.from && ui.span === n}">${w}</button>`).join('')}</div>
      <div class="db-range"><label>Day <input type="date" class="db-from" max="${esc(lastDay())}" value="${esc(ui.from)}"></label> <label>to (optional) <input type="date" class="db-to" max="${esc(lastDay())}" value="${esc(ui.to)}" ${ui.from ? '' : 'disabled'}></label></div>`;
  const MOST = 20; // cards shown before "Show all"
  const pickTheme = (esc) => (ui.g === 'local' && countries().length ? '' : `<label>Theme <select class="db-only"><option value="">All themes</option>${themesIn().map((t) => `<option value="${esc(t.k)}" ${ui.only === t.k ? 'selected' : ''}>${esc(t.name)}</option>`).join('')}</select></label>`);
  // A short note on the person, beside the name (his words, 2 Jan 2027, 11:00: bring out that somebody is always a contrarian). Only shown: it never filters, sorts or lowers a view.
  const aside = (n) => { const x = recent?.who, k = String(n).toLowerCase(); return x && Object.hasOwn(x, k) ? x[k] : ''; };
  const who = (w, esc) => w.map((v) => `<b>${esc(v.n)}</b>${v.a ? ` <span class="db-meta">${esc(v.a)}</span>` : ''} <span class="db-meta">${said(v, esc)}</span>${aside(v.n) ? ` <span class="db-meta db-person">(${esc(aside(v.n))})</span>` : ''}`).join('; ');
  // With a country `here`: only the chosen arguments, for the country's own page.
  function rareView(esc, here) {
    const few = recent.few || [], name = (k) => data.themes.find((t) => t.k === k)?.name, land = (x) => countries().find((c) => x && x.startsWith(c.c))?.c;
    const mine = (k, x) => (k ? themesIn().some((t) => t.k === k) && wanted(k) : country() ? land(x) === country().c : !ui.only && (!split() || (land(x) ? 'local' : 'global') === ui.g));
    const last = (x) => x.w.reduce((m, v) => (v.d > m ? v.d : m), ''), byDate = (a, b) => last(b).localeCompare(last(a));
    const cur = (x) => x.w.filter((v) => !old(v)).length, days2 = here ? null : chosenDays(), inside = (d) => !days2 || (d >= days2[0] && d <= days2[1]);
    const every = few.filter((x) => mine(x.k, x.x)).sort(byDate), held = every.filter((x) => x.w.some((v) => inside(counts(v))));
    // With days chosen the list matches the Brief's Unique tab; what that tab leaves out (x.l) stands in a box of its own, so nothing is hidden.
    const items = held.filter((x) => !(days2 && x.l)), apart = held.filter((x) => days2 && x.l);
    // A reason on a theme's page belongs to a period when somebody in it gave the reason then, by the day the comment was collected.
    const got = new Map((recent.rows || []).map((v) => [`${v.k}|${v.n}|${v.d}`, v.g])), lately = (k, w) => !days2 || w.some((v) => inside(got.get(`${k}|${v.n}|${v.d}`) || v.o || v.d));
    const size = Object.fromEntries(data.themes.map((t) => [t.k, new Set(now(t.voices).map((v) => v.n)).size]));
    // A count made over all shows (x.m) goes before the names on this page; without either share, the number of people decides alone.
    // A count older than a week says so, and one older than OLD days no longer decides anything.
    const count = (x) => (x.m && !old(x.m) ? x.m : null);
    const stage = (x) => { const m = count(x), g = m && level(m.n, m.of); return m && (cur(x) || g !== 'u') ? g : cur(x) ? level(cur(x), size[x.k]) : 'old'; };
    const many = (x) => count(x)?.t || `${plural(cur(x), 'person', 'people')}${size[x.k] ? ` of ${size[x.k]} on this theme` : ''}`;
    const card = (x) => `<li class="db-rare" data-rare="${esc(x.id)}"><div class="db-tags"><span class="db-tag">${esc(x.k ? name(x.k) : land(x.x) || `No theme yet: ${x.x}`)}</span> ${x.o === 'none' ? '<span class="db-tag db-turn">Hardly found elsewhere</span>' : x.o === 'open' ? '<span class="db-tag">Not searched elsewhere yet</span>' : ''}${x.w.some((v) => v.was) ? ' <span class="db-tag db-turn">Changed mind</span>' : ''}</div>
      <div class="db-point">${esc(x.t)}</div><div>${who(x.w, esc)}</div>${x.w.filter((v) => v.was).map((v) => `<div class="db-was">Changed${x.w.length > 1 ? `, ${esc(v.n)}` : ''}. Was: ${esc(v.was)}</div>`).join('')}${x.q ? `<details class="db-quote" data-key="${esc(`rare|q|${x.id}`)}" ${open.has(`rare|q|${x.id}`) ? 'open' : ''}><summary>In their words</summary>${esc(x.q)}</details>` : ''}
      ${x.m ? `<div class="db-because"><b>How many say it:</b> ${esc(x.m.t)} <span class="db-meta">counted ${day(x.m.d)}${age(x.m.d) > 7 ? `, not counted again for ${age(x.m.d)} days` : ''}</span></div>` : ''}<div class="db-because"><b>To check:</b> ${esc(x.c)}</div><div class="db-because"><b>Priced?</b> ${esc(x.p)}</div>
      ${x.ot ? `<div class="db-because"><b>Elsewhere:</b> ${esc(x.ot)}${safe(x.ou) ? ` <a href="${esc(x.ou)}" target="_blank" rel="noopener">Source</a>` : ''}</div>` : ''}</li>`;
    const live = items.filter((x) => stage(x) === 'u'), rare = live.filter((x) => x.o !== 'known').sort((a, b) => (a.o === 'open') - (b.o === 'open') || byDate(a, b)), known = live.filter((x) => x.o === 'known'), quiet = items.filter((x) => stage(x) === 'old');
    const reasonsNow = data.themes.filter((t) => mine(t.k)).flatMap((t) => t.sides.flatMap((s, i) => s.why.map(([c, text]) => ({ t, i, c, text, w: now(side(t, i).filter((v) => v.r.includes(c))).sort(newest) })))).filter((r) => lately(r.t.k, r.w));
    const crowd = reasonsNow.filter((r) => level(r.w.length, size[r.t.k]) === 'w').sort((a, b) => b.w.length - a.w.length), chosen = new Set(few.flatMap((x) => x.r || [])), lone = reasonsNow.filter((r) => r.w.length && level(r.w.length, size[r.t.k]) === 'u' && !chosen.has(`${r.t.k}:${r.c}`));
    const up = (recent.up || []).filter((u) => mine(u.k) && level(u.w.length, size[u.k]) === 's' && lately(u.k, u.w)).sort((a, b) => b.on.localeCompare(a.on) || b.w.length - a.w.length).map((u) => ({ ...u, text: data.themes.find((t) => t.k === u.k)?.sides.flatMap((s) => s.why).find((r) => r[0] === u.c)?.[1] })).filter((u) => u.text);
    const fold = (key, head, small, body) => `<details class="db-why" data-key="${esc(`rare|${key}`)}" ${open.has(`rare|${key}`) ? 'open' : ''}><summary>${head} <small>${small}</small></summary>${body}</details>`;
    const cards = (xs) => `<ul class="db-voices">${xs.map(card).join('')}</ul>`, names = (w) => `<ul class="db-voices">${w.map((v) => `<li>${who([v], esc)}</li>`).join('')}</ul>`;
    const box = (id, title, n, intro, body) => `<section class="card db-part" data-box="${id}"><h3>${title} <small>${n}</small></h3><p class="small muted">${intro}</p>${body}</section>`;
    const grown = (g) => items.filter((x) => stage(x) === g), folds = (xs) => xs.map((x) => fold(x.id, esc(x.t), `${esc(x.k ? name(x.k) : x.x)}: ${esc(many(x))}`, cards([x]))).join('');
    const spread = (us) => { const xs = grown('s'), n = xs.length + us.length; return n ? box('up', 'Spreading', n, 'More than a few people give the reason now, up to about 15% of those on the subject. Our daily counts start on 27 Dec, so in these first weeks part of the rise is our own record filling up.', folds(xs) + us.map((u) => fold(`${u.k}|${u.c}`, esc(u.text), `${esc(name(u.k))}: ${plural(u.w.length, 'person', 'people')} of ${size[u.k]}, ${u.was} on ${day(u.on)}`, names(u.w))).join('')) : ''; };
    const wide = (rs) => { const xs = grown('w'), n = xs.length + rs.length; return n ? box('crowd', 'Widely held', n, 'More than about 15% of the people on the subject give the same reason, for contrast.', folds(xs) + (rs.length ? `<ul class="db-voices">${rs.map((r) => `<li>${esc(r.text)} <span class="db-meta">${esc(r.t.name)}, <span class="db-in-${'ab'[r.i]}">${esc(r.t.sides[r.i].t)}</span>: ${r.w.length} of ${size[r.t.k]} people</span></li>`).join('')}</ul>` : '')) : ''; };
    const days = Math.floor((Date.now() - Date.parse(`${recent.d}T00:00:00+08:00`)) / 864e5);
    const first = box('few', here ? 'Unique views' : 'Few are saying', rare.length, 'One or two people, or up to about 5% of those on the subject, and hardly found elsewhere or not searched yet. Newest first.', rare.length ? `${cards(open.has('rare|few') ? rare : rare.slice(0, MOST))}${rare.length > MOST ? `<button type="button" class="linkbtn" data-more="rare|few">${open.has('rare|few') ? 'Show fewer' : `Show all ${rare.length}`}</button>` : ''}` : `<p class="muted">${here ? `None found yet for ${esc(here.c)}.` : days2 ? 'None in these days. Try more days, or All.' : 'None here now.'}</p>`);
    const told = known.length ? box('known', 'Few say it here, known elsewhere', known.length, 'Few people here, but banks or the press already write about it, so it is less likely to be an edge.', fold('known', 'Show them', known.length, cards(known))) : '';
    const past = quiet.length ? box('quiet', 'From earlier shows', quiet.length, `Said more than ${OLD} days ago, and kept. Newest first${here ? '' : ' within a theme'}.`, here ? fold('quiet|here', 'Show them', quiet.length, cards(quiet)) : [...data.themes.map((t) => [t.k, t.name]), ['', ui.g === 'local' ? 'Countries without a theme' : 'No theme yet']].map(([k, n]) => [k, n, quiet.filter((x) => x.k === k)]).filter((x) => x[2].length).map(([k, n, xs]) => fold(`quiet|${k}`, esc(n), xs.length, cards(xs))).join('')) : '';
    const late = days > 2 ? `<p class="db-stale">${here ? 'Unique views not' : 'Not'} updated for ${days} days, since ${day(recent.d)}.</p>` : '';
    if (here) return late + first + told + spread([]) + wide([]) + past;
    return `<div class="db-pick">${pickDays(esc)}${pickTheme(esc)}</div>${late}
      ${days2 ? `<p class="small db-days"><b>${days2[0] === days2[1] ? day(days2[0]) : `${day(days2[0])} to ${day(days2[1])}`}:</b> ${held.length} of ${every.length} chosen reasons. A reason counts on the day it came in, or on the day it was said when that was more than a week earlier.</p>` : ''}
      <p class="small muted">Reasons that few of the people we follow give, chosen by reading: one or two people, or up to about 5% of those who spoke on the subject in the last 30 days. It is the reason that is unique; the view itself can be a common one. Few saying it here does not prove that the market does not know it, so we also look each one up once on the web. Updated ${day(recent.d)}.</p>
      ${first}${told}${apart.length ? box('apart', 'Not in the Brief', apart.length, 'Ordinary points, or written about widely by banks and the press.', fold('apart', 'Show them', apart.length, cards(apart))) : ''}
      ${spread(up)}
      ${wide(crowd)}
      ${lone.length ? box('lone', 'Every other reason that few people give', lone.length, 'Straight from the themes, not chosen: many are ordinary points that few happened to mention.', data.themes.map((t) => [t, lone.filter((r) => r.t === t)]).filter((x) => x[1].length).map(([t, rs]) => fold(`lone|${t.k}`, esc(t.name), rs.length, `<ul class="db-voices">${rs.map((r) => `<li><span class="db-in-${'ab'[r.i]}">${esc(t.sides[r.i].t)}</span>: ${esc(r.text)}<div>${who(r.w, esc)}</div></li>`).join('')}</ul>`)).join('')) : ''}
      ${past}`;
  }

  // Draws only when it has something new, so a refresh never moves the page under the reader.
  async function loadRecent(el, deps) {
    const was = recent;
    if (!recent || Date.now() - recentAt > 10 * 60000) {
      recentErr = false; if (!recent) draw(el, deps);
      try {
        const got = await deps.rpc('dash_debates_recent', {});
        if (!Array.isArray(got?.rows) || !Array.isArray(got.old)) throw new Error('nothing stored yet');
        recentAt = Date.now(); if (!recent || got.built_at !== recent.built_at) recent = got;
      } catch (e) { recentErr = true; }
    }
    if (deps.active() && (ui.sub || country()) && !ui.k && (recent !== was || recentErr || (ui.sub && !el.querySelector('.db-pick')))) draw(el, deps);
  }
  function draw(el, deps) {
    const t = data.themes.find((x) => x.k === ui.k), again = () => draw(el, deps);
    if (t && split() && !country()?.t?.includes(t.k)) ui.g = group(t);
    const days = Math.floor((Date.now() - Date.parse(`${data.d}T00:00:00+08:00`)) / 864e5);
    el.innerHTML = `<div class="debates-tab">${days > 2 ? `<p class="db-stale">Not updated for ${days} days, since ${day(data.d)}.</p>` : ''}${ui.k && t ? theme(t, deps.esc) : `${deps.recent ? switcher() : ''}${groups()}${lands(deps.esc)}${deps.recent && ui.sub ? (recent ? (ui.sub === 'rare' ? rareView : recentView)(deps.esc) : `<p class="muted" ${recentErr ? 'role="alert"' : ''}>${recentErr ? 'Comments unavailable. Tap the button again to retry.' : 'Loading comments…'}</p>`) : country() ? countryPage(country(), deps.esc, deps) : list(deps.esc)}`}</div>`;
    const openRecent = () => loadRecent(el, deps);
    el.querySelectorAll('[data-sub]').forEach((b) => b.addEventListener('click', () => { ui.sub = b.dataset.sub; if (!ui.sub || recent) again(); if (ui.sub) openRecent(); }));
    el.querySelectorAll('[data-group]').forEach((b) => b.addEventListener('click', () => { ui.g = b.dataset.group; ui.only = ''; again(); if (ui.g === 'local' && deps.recent && !recent) loadRecent(el, deps); }));
    el.querySelectorAll('[data-land]').forEach((b) => b.addEventListener('click', () => { ui.only = b.dataset.land; again(); if (deps.recent && (ui.sub || ui.only)) openRecent(); }));
    el.querySelectorAll('[data-win]').forEach((b) => b.addEventListener('click', () => { ui.win = Number(b.dataset.win); ui.date = ''; again(); }));
    el.querySelector('.db-date')?.addEventListener('change', (e) => { ui.date = e.target.value >= recent.first && e.target.value <= recent.d ? e.target.value : ''; again(); });
    el.querySelectorAll('[data-span]').forEach((b) => b.addEventListener('click', () => { ui.span = Number(b.dataset.span); ui.from = ui.to = ''; again(); }));
    el.querySelector('.db-from')?.addEventListener('change', (e) => { ui.from = e.target.value; if (!ui.from) ui.to = ''; again(); });
    el.querySelector('.db-to')?.addEventListener('change', (e) => { ui.to = e.target.value; again(); });
    el.querySelector('.db-only')?.addEventListener('change', (e) => { ui.only = e.target.value; again(); });
    el.querySelector('.db-to-recent')?.addEventListener('click', () => { ui.only = country() ? ui.only : ui.g === 'local' && home(ui.k) ? `@${home(ui.k).c}` : ui.k; ui.k = ''; ui.sub = 'recent'; ui.date = ''; ui.win = Math.max(ui.win, 7); openRecent(); window.scrollTo(0, 0); });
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
    const my = ++gen; canRecent = !!deps.recent;
    if (!data) el.innerHTML = '<div class="muted">Loading themes…</div>';
    try { await load(deps.rpc); } catch (e) {
      if (!data) { if (my === gen && deps.active()) el.innerHTML = `<div class="muted" role="alert">Themes unavailable. Select the tab again to retry.</div>`; return; }
    }
    if (my === gen && deps.active()) { draw(el, deps); if (canRecent && (ui.sub || country()) && !ui.k) loadRecent(el, deps); }
  }

  // For the search box: one line per speaker and theme. Every speaker stands under a reason, "Other reasons" or "No reason found", so the line is there.
  const entries = async (rpc) => [...(await load(rpc)).themes.flatMap((t) => t.voices.map((v) => ({ k: t.k, d: v.d, theme: t.name, side: t.sides['ab'.indexOf(v.s)].t, n: v.n, a: v.a, t: v.t,
    why: [...(own(v) ? [own(v)] : []), ...v.r.map((c) => t.sides.flatMap((s) => s.why).find((w) => w[0] === c)?.[1]).filter(Boolean)] }))),
    ...countries().flatMap((c) => c.v.map((v) => ({ k: `@${c.c}`, d: v.d, theme: c.c, side: 'country view', n: v.n, a: v.a, t: v.t, why: [] })))];
  const aim = (k) => { ui.sub = ''; if (k[0] !== '@') { ui.k = k; ui.only = ''; return; } ui.k = ''; ui.g = 'local'; ui.only = k; };
  window.MacroDeskDebates = { render, entries, aim };
})();
