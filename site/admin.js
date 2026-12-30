// Admin (his ask, 28 Dec 2026, 20:49 SGT): who can open the dashboard, until when, and Revoke. It took over the two lists that stood
// under Countries. His sign-in only: app.js shows the tab on no share link, and the database answers these three calls for his
// account alone (dash.allowed; dash_share_all, which serves the whole-dashboard link, does not name them).
(() => {
  'use strict';
  const DAY = 86400000, FRESH = 7 * DAY, MAIN = 'whole dashboard';
  // The access functions tag the name with its link; a bare name is the Old trades link. The tag "(before 28 Dec reset)" marks approvals
  // he had replaced that day: no device can use them, so they get no button.
  const split = (name) => {
    const m = String(name ?? '').match(/^(.*) · (whole dashboard|Themes|Technicals scan)( \(before 28 Dec reset\))?$/);
    return m ? { who: m[1], link: m[2], old: !!m[3] } : { who: String(name ?? ''), link: 'Old trades', old: false };
  };
  const visitOf = (name) => { const m = String(name ?? '').match(/^(.*) · (Themes|Grok|Hybrid|Vol|CFTC|Technicals scan|Technicals)$/); return m ? [m[1], m[2]] : [String(name ?? ''), 'Countries']; };
  const at = (t) => Date.parse(t) || 0;
  const day = (t) => at(t) ? new Date(t).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' }) : '—';
  const when = (t) => at(t) ? `${day(t)}, ${new Date(t).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })}` : '—';
  const many = (n, one, more) => `${n} ${n === 1 ? one : more}`;

  // Two groups, the whole-dashboard link and the one-tab links. In each: waiting for a code, open now, and the rest. A request
  // with no code after seven days joins the rest, still with its code.
  function groups(list, now) {
    const out = { main: { waiting: [], open: [], shut: [] }, one: { waiting: [], open: [], shut: [] } };
    for (const v of list) {
      const x = { ...v, ...split(v.name) };
      const kind = x.old ? 'shut' : x.state === 'pending' ? (now - at(x.requested) < FRESH ? 'waiting' : 'shut') : x.state === 'approved' && !x.over ? 'open' : 'shut';
      out[x.link === MAIN ? 'main' : 'one'][kind].push(x);
    }
    for (const g of Object.values(out)) {
      g.waiting.sort((a, b) => at(b.requested) - at(a.requested));
      g.shut.sort((a, b) => a.old - b.old || at(b.last) - at(a.last));
    }
    out.main.open.sort((a, b) => !a.ends - !b.ends || at(b.since) - at(a.since));
    out.one.open.sort((a, b) => at(b.last) - at(a.last));
    return out;
  }

  function view(list, visits, { esc, now = Date.now(), open = new Set() }) {
    const g = groups(list, now), code = (x) => `<b class="mono">${esc(x.code)}</b>`;
    const left = (x) => { const n = Math.ceil((at(x.ends) - now) / DAY); return n > 1 ? `${n} days left` : 'the last day'; };
    const status = (x) => x.old ? 'Old approval, replaced on 28 Dec'
      : x.state === 'pending' ? `${now - at(x.requested) < FRESH ? 'Waiting for the code' : 'Never entered the code'} ${code(x)}${x.tries ? ` · ${many(x.tries, 'wrong try', 'wrong tries')}` : ''}`
      : x.state === 'locked' ? 'Locked after five wrong codes' : x.state === 'revoked' ? 'Revoked'
      : x.over ? `Ended ${day(x.ends)}` : x.ends ? `Ends <b>${when(x.ends)}</b> · ${left(x)}` : x.link === MAIN ? 'No end date' : '';
    const facts = (x) => [x.state === 'approved' && x.since ? `Access since ${when(x.since)}` : `Asked ${when(x.requested)}`,
      x.visits ? `last opened ${when(x.last)}` : '', x.visits ? many(x.visits, 'visit', 'visits') : ''].filter(Boolean).join(' · ');
    const button = (x, to, label) => `<button type="button" class="${to}" data-acc="${esc(x.id)}" data-to="${to}" data-who="${esc(x.who)}" aria-label="${label} ${esc(x.who)}, ${esc(x.link)}">${label}</button>`;
    const acts = (x) => x.old ? '' : (x.over || x.state === 'revoked' || x.state === 'locked' ? button(x, 'approved', 'Allow') : '') + (x.state === 'approved' ? button(x, 'revoked', 'Revoke') : '');
    const row = (x) => `<li><div><b>${esc(x.who)}</b>${x.link === MAIN ? '' : ` <span class="muted">${esc(x.link)}</span>`}${status(x) ? `<p>${status(x)}</p>` : ''}<p class="muted small">${facts(x)}</p></div>${acts(x) ? `<div class="adm-act">${acts(x)}</div>` : ''}</li>`;
    const rows = (xs) => xs.length ? `<ul>${xs.map(row).join('')}</ul>` : '';
    const fold = (key, title, count, body, show) => `<details data-k="${key}"${show || open.has(key) ? ' open' : ''}><summary>${title} <span class="muted small">(${count})</span></summary>${body}</details>`;
    const live = (x) => rows([...x.waiting, ...x.open]) || '<p class="muted">Nobody has access now.</p>';
    const shut = (key, x) => x.shut.length ? fold(key, 'No access now', x.shut.length, rows(x.shut)) : '';
    const count = (x) => `${x.open.length} open now${x.waiting.length ? `, ${x.waiting.length} waiting for a code` : ''}`;
    return `<section class="card"><h2>Whole dashboard <span class="muted small">(${count(g.main)})</span></h2>${live(g.main)}${shut('main-shut', g.main)}
        <p class="muted small">A code opens the dashboard on one device for 15 days from the moment it is typed in. Then the person has to ask you for a new one. Revoke ends access at once. Allow gives 15 more days without a code.</p></section>
      <section class="card">${fold('one', 'Links to a single page', count(g.one), `${live(g.one)}${shut('one-shut', g.one)}
        <p class="muted small">Trades, Themes and Technicals scan. These need a code once and have no end date.</p>`, g.one.waiting.length > 0)}</section>
      <section class="card">${Array.isArray(visits) ? fold('visits', 'Who opened the share links', many(visits.length, 'entry', 'entries'), `${visits.length ? `<ul>${visits.map((v) => { const [who, link] = visitOf(v.name);
          return `<li><div><b>${esc(who)}</b> <span class="muted">${esc(link)}</span><p class="muted small">Last opened ${when(v.last)} · first ${when(v.first)} · ${many(v.visits, 'visit', 'visits')}</p></div></li>`; }).join('')}</ul>` : '<p class="muted">Nobody yet.</p>'}
        <p class="muted small">Names are typed by visitors, not checked.</p>`) : '<p role="alert">Could not load who opened the share links.</p>'}</section>`;
  }

  let run = 0, saving = false;
  // d: { rpc, esc, active }. change: { id, to, who }, from a button.
  async function render(el, d, change) {
    if (saving && !change) return;
    const my = ++run, current = () => my === run && d.active();
    let box = el.querySelector(':scope > .adm');
    if (!box) { el.innerHTML = '<div class="adm"><p class="adm-note" role="status">Loading who has access…</p><div class="adm-lists"></div></div>'; box = el.firstElementChild; }
    const note = box.querySelector('.adm-note'), lists = box.querySelector('.adm-lists');
    const say = (text, bad) => { note.setAttribute('role', bad ? 'alert' : 'status'); note.classList.toggle('warn', !!bad); note.textContent = text; note.hidden = !text; };
    let list, visits;
    try {
      if (change) {
        saving = true;
        say('Saving…');
        lists.querySelectorAll('button[data-acc]').forEach((b) => { b.disabled = true; });
        await d.rpc('dash_trade_access_set', { p_id: change.id, p_state: change.to });
      }
      const got = await Promise.allSettled([d.rpc('dash_trade_access_list'), d.rpc('dash_country_visitors')]);
      if (!Array.isArray(got[0].value)) throw new Error();
      list = got[0].value; visits = got[1].value;
      if (change && !list.some((v) => String(v.id) === change.id && v.state === change.to)) throw new Error();
    } catch {
      if (!current()) return;
      say(change ? 'Could not confirm the change. Check the list again before trying once more. ' : 'Could not load who has access. ', true);
      const again = document.createElement('button');
      again.type = 'button'; again.textContent = 'Check again'; again.onclick = () => render(el, d);
      note.append(again);
      lists.replaceChildren();
      return;
    } finally { if (change) saving = false; }
    if (!current()) return;
    const open = new Set([...lists.querySelectorAll('details[open]')].map((x) => x.dataset.k));
    // Someone just revoked stays in view, so a wrong tap is easy to take back.
    if (change?.to === 'revoked') open.add(split(list.find((v) => String(v.id) === change.id).name).link === MAIN ? 'main-shut' : 'one-shut');
    lists.innerHTML = view(list, visits, { esc: d.esc, open });
    say(!change ? '' : change.to === 'revoked' ? `${change.who} no longer has access. Allow gives it back.` : `${change.who} has access again.`);
    lists.querySelectorAll('button[data-acc]').forEach((b) => { b.onclick = () => { if (!saving && d.active()) render(el, d, { id: b.dataset.acc, to: b.dataset.to, who: b.dataset.who }); }; });
  }
  window.MacroDeskAdmin = { render, view, groups };
})();
