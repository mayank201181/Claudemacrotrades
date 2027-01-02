/* Macro Desk — Comments in the Brief (owner's ask, 2 Jan 2027, 18:01 and 18:08 SGT), a trial to 9 Jan 2027. Once a day Fable 5.2 Max and Neon each say what the last
   24 hours mean for the macro markets and for their own thinking; their trades come in only where they are touched. An answer to a question of his stands with the question above it.
   One sub-tab a model, newest first; days before the newest stay closed. Data: rpc dash_ideas, field comments (migrations 077, 078), written through the function dash-ideas, act comment.
   To end the trial: take 'comments' out of PARTS in brief.js and its button and this file out of index.html. */
(() => {
  const MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' '), DAY = 'Sun Mon Tue Wed Thu Fri Sat'.split(' ');
  const WHO = { fable: 'Fable 5.2 Max', neon: 'Neon', desk: 'The desk' };
  const sgt = (t) => new Date(+new Date(t) + 288e5).toISOString(), dayOf = (t) => sgt(t).slice(0, 10);
  const day = (d) => `${DAY[new Date(d).getUTCDay()]} ${Number(d.slice(8))} ${MON[d.slice(5, 7) - 1]}`;
  const safe = (u) => (/^https:\/\//.test(u || '') ? u : '');
  let deps = null, who = 'fable', list = null, failed = false, on = false, gen = 0;
  const opened = new Set(), box = () => document.querySelector('#view-comments');

  const paras = (t) => String(t).split(/\n+/).filter((p) => p.trim()).map((p) => `<p>${deps.esc(p)}</p>`).join('');
  const part = (h, html) => (html ? `<h4>${h}</h4>${html}` : '');
  function remark(c) {
    const { esc, idea } = deps, b = c.body, links = (b.links || []).filter((l) => safe(l.u));
    const ref = (n) => { const x = idea(c.model, n); return x ? `<button type="button" class="cm-link" data-idea="${esc(x.k)}">${esc(x.k)} ${esc(x.name)}</button>` : `idea ${n}`; };
    return `<article class="cm-one"><small class="muted">${day(dayOf(c.at))}, ${sgt(c.at).slice(11, 16)} SGT</small>
      ${b.question ? `<p class="cm-q"><b>You asked:</b> ${esc(b.question)}</p>` : ''}${b.title ? `<h3>${esc(b.title)}</h3>` : ''}<div class="cm-short">${paras(b.short)}</div>
      ${part('Changed since last time', b.changed && paras(b.changed))}${part(b.question ? 'In full' : 'The last 24 hours', b.news && paras(b.news))}${part('Macro markets', b.macro && paras(b.macro))}
      ${part('Watching', b.watch && `<ul>${b.watch.map((w) => `<li><b>${esc(w.what)}:</b> ${esc(w.then)}</li>`).join('')}</ul>`)}
      ${part('My trades', b.positions && b.positions.map((p) => `<div class="cm-pos">${p.n.map(ref).join(', ')}${paras(p.say)}</div>`).join(''))}
      ${b.table ? `<div class="cm-wide"><table><tr>${b.table.head.map((h) => `<th>${esc(h)}</th>`).join('')}</tr>${b.table.rows.map((r) => `<tr>${r.map((v) => `<td>${esc(v)}</td>`).join('')}</tr>`).join('')}</table></div>${b.table.note ? `<p class="small muted">${esc(b.table.note)}</p>` : ''}` : ''}
      ${part('Sources', links.length && `<ul>${links.map((l) => `<li><a href="${esc(l.u)}" target="_blank" rel="noopener">${esc(l.t || l.u)}</a></li>`).join('')}</ul>`)}</article>`;
  }
  // Weekdays without a comment since the newest one; the morning's is due by 11:00.
  function late(at) {
    let n = 0;
    for (let t = Date.parse(`${dayOf(at)}T03:00:00Z`) + 864e5; t <= Date.now(); t += 864e5) if (new Date(t).getUTCDay() % 6) n++;
    return n;
  }
  function draw() {
    const el = box(); if (!el || !on) return;
    const has = new Set((list || []).map((c) => c.model)), tabs = ['fable', 'neon', ...(has.has('desk') ? ['desk'] : [])];
    if (!tabs.includes(who)) who = 'fable';
    const mine = (list || []).filter((c) => c.model === who).sort((a, b) => new Date(b.at) - new Date(a.at)), days = [...new Set(mine.map((c) => dayOf(c.at)))], of = (d) => mine.filter((c) => dayOf(c.at) === d).map(remark).join('');
    const old = mine.length && who !== 'desk' ? late(mine[0].at) : 0;
    const html = `<div class="seg cm-who" role="group" aria-label="Whose comments">${tabs.map((m) => `<button type="button" data-who="${m}" aria-pressed="${m === who}" class="${m === who ? 'active' : ''}">${WHO[m]}</button>`).join('')}</div>
      ${!list ? `<p class="muted"${failed ? ' role="alert"' : ''}>${failed ? 'Comments unavailable. Select the tab again to retry.' : 'Loading comments…'}</p>` : !mine.length ? `<p class="muted">No comment of ${WHO[who]} yet.</p>` : `${old ? `<p class="warn small">No newer comment: this one is ${old} weekday${old > 1 ? 's' : ''} old.</p>` : ''}${of(days[0])}
      ${days.slice(1).map((d) => `<details class="cm-past" data-day="${d}"><summary><b>${day(d)}</b> ${mine.filter((c) => dayOf(c.at) === d).map((c) => `<span>${deps.esc(c.body.question || c.body.title || c.body.short)}</span>`).join('')}</summary>${of(d)}</details>`).join('')}`}
      <p class="brief-next"><button type="button" class="pill" data-go-part="signals">Next: Signals ›</button></p>`;
    if (el.dataset.html === html) return; // a refresh with nothing new leaves the page alone
    el.innerHTML = html; el.dataset.html = html;
    el.querySelectorAll('[data-who]').forEach((b) => (b.onclick = () => { who = b.dataset.who; draw(); window.scrollTo({ top: 0, behavior: 'instant' }); }));
    el.querySelectorAll('[data-idea]').forEach((b) => (b.onclick = () => deps.openIdea(b.dataset.idea)));
    el.querySelectorAll('.cm-past').forEach((x) => { const k = `${who} ${x.dataset.day}`; x.open = opened.has(k); x.addEventListener('toggle', () => opened[x.open ? 'add' : 'delete'](k)); });
  }
  async function read() {
    const my = ++gen;
    try { const got = await deps.load(); if (my !== gen) return; list = got.comments || []; failed = false; } catch { failed = true; }
    if (my === gen) draw();
  }
  // Called each time the top row is set: shown or not.
  function show(want) {
    const el = box(), fresh = want && !on; if (!el || !deps) return;
    on = want; el.hidden = !want;
    if (want) { draw(); if (fresh) read(); }
  }
  function start(d) {
    deps = d;
    document.addEventListener('visibilitychange', () => { if (on && !document.hidden) read(); });
    setInterval(() => { if (on && !document.hidden) read(); }, 150000);
  }
  const words = ({ body: b }) => [b.question, b.short, b.changed, b.news, b.macro, ...(b.watch || []).flatMap((w) => [w.what, w.then]), ...(b.positions || []).map((p) => p.say), ...(b.table?.rows || []).flat()].filter(Boolean).join(' ');
  const entries = async () => ((await deps.load()).comments || []).map((c) => ({ k: `${c.model} ${dayOf(c.at)}`, d: dayOf(c.at), who: WHO[c.model], name: c.body.question || c.body.title || `Comment of ${day(dayOf(c.at))}`, text: words(c) }));
  const aim = (k) => { who = k.split(' ')[0]; opened.add(k); };
  window.MacroDeskComments = { start, show, entries, aim };
})();
