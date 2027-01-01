// The posts behind Grok's links, with their charts (owner's ask, 27 Dec 2026). X's own embed page draws the post in a
// frame, so no picture is copied, stored or served by us, and X's code never runs inside the dashboard. A post that is
// there for its chart, or came in a viral mail, opens by itself as he scrolls to it; any other has a small button. When
// Grok's mail carries the picture's own address (pbs.twimg.com/media/...), only the picture is shown.
// A writer of a News page can also name a market (owner's ask, 28 Dec 2026, 10:47 SGT): its link "Price chart" becomes
// a chart of the price, drawn here from the closes that the link itself carries.
(() => {
  const POST = /^https:\/\/(?:www\.|mobile\.)?(?:x|twitter)\.com\/\w+\/status\/(\d{5,25})(?:[/?#]|$)/i;
  const PIC = /^https:\/\/pbs\.twimg\.com\/media\/[\w-]+(?:\.(?:jpe?g|png|webp))?(?:\?[\w=&]*)?$/i;
  const MARKET = /^https:\/\/macro-desk-lake\.vercel\.app\/\?view=analogs&chart=([A-Z0-9_]{1,32})(?:#(.+))?$/;
  // "Research card: ..." under an item: a link to the tab where the research stands, which carries the card's own words.
  const CARD = /^https:\/\/macro-desk-lake\.vercel\.app\/\?(?:tab|view)=[a-z0-9]+(?:&[^#]*)?#card=(.+)$/;
  const X = 'https://platform.twitter.com';
  const WAIT = 15000;

  // X's frame tells the page how tall the post is.
  const frames = new Map();
  window.addEventListener('message', (e) => {
    if (e.origin !== X) return;
    const f = frames.get(e.source), m = e.data?.['twttr.embed'];
    if (!f || m?.method !== 'twttr.private.resize') return;
    const h = Number(m.params?.[0]?.height);
    if (h > 40 && h < 6000) { f.style.height = Math.ceil(h) + 'px'; f.dataset.ready = '1'; }
  });

  function open(box) {
    if (box.firstChild) return;
    if (box.dataset.market) { market(box); return; }
    if (box.dataset.pic) {
      const a = document.createElement('a'), i = document.createElement('img');
      a.href = box.dataset.pic; a.target = '_blank'; a.rel = 'noopener noreferrer';
      i.src = box.dataset.pic; i.alt = 'Chart from the post'; i.referrerPolicy = 'no-referrer';
      i.onerror = () => fail(box);
      a.append(i); box.append(a);
      return;
    }
    const f = document.createElement('iframe');
    const dark = document.documentElement.dataset.theme !== 'light';
    f.title = 'Post on X'; f.referrerPolicy = 'no-referrer';
    f.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-popups allow-popups-to-escape-sandbox');
    f.src = `${X}/embed/Tweet.html?id=${box.dataset.post}&conversation=none&dnt=true&theme=${dark ? 'dark' : 'light'}`;
    box.append(f);
    frames.set(f.contentWindow, f);
    if (seen) seen.observe(f);
  }
  function fail(box) { box.textContent = 'X did not show this post here. The link above opens it.'; box.classList.add('muted', 'small'); }

  // The price itself (owner's words, 1 Jan 2027, 09:40 SGT: "generally people always chart the very thing"): daily closes, one
  // year with the 50- and 200-day averages, or six months with the pair that turned. The page's own link carries the closes,
  // put in and checked against the market's latest session when the page was made, so no level stands on a public branch.
  // A page of an earlier day without them keeps the link and has no chart.
  const ABC = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_', DAY = 864e5;
  function closes(text) {
    const p = new URLSearchParams(text), code = p.get('c') || '', f = (p.get('f') || '').match(/^(\d{4})(\d\d)(\d\d)$/), dec = Number(p.get('d'));
    const gaps = new Map((p.get('g') || '').split('_').filter(Boolean).map((x) => x.split('.').map(Number)));
    const pair = (p.get('m') || '').split('.').map(Number), months = Number(p.get('w'));
    if (!f || !(dec >= 0 && dec <= 6) || pair.length !== 2 || !pair.every((w) => w > 1 && w <= 200) || !(months > 0)) throw new Error();
    const all = [];
    let day = Date.UTC(f[1], f[2] - 1, f[3]), v = 0, n = 0, shift = 0;
    for (const ch of code) {
      const k = ABC.indexOf(ch);
      if (k < 0 || shift > 30) throw new Error();
      n += (k & 31) * 2 ** shift; shift += 5;
      if (k & 32) continue;
      v += n % 2 ? -(n + 1) / 2 : n / 2;
      if (all.length) day += (gaps.get(all.length) ?? (new Date(day).getUTCDay() === 5 ? 3 : 1)) * DAY;
      all.push([day, v / 10 ** dec]); n = shift = 0;
    }
    if (shift || all.length < 20 || all.length > 700) throw new Error();
    const mean = (i, w) => (i < w - 1 ? null : all.slice(i - w + 1, i + 1).reduce((s, x) => s + x[1], 0) / w);
    const from = new Date(day); from.setUTCMonth(from.getUTCMonth() - months);
    const at = Math.max(0, all.findIndex((x) => x[0] >= from.getTime()));
    const level = Number(p.get('l')), when = Date.parse(p.get('t') || '');
    return { name: p.get('n') || '', unit: p.get('u') || '', note: p.get('nt') || '', dec, pair, months, rows: all.slice(at).map(([d, c], k) => [d, c, mean(at + k, pair[0]), mean(at + k, pair[1])]),
      level: level || null, levelName: p.get('ln') || '', when: Number.isFinite(when) ? when : null, whenName: p.get('tn') || '' };
  }
  const safe = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  function draw(c, id) {
    const { rows, unit, pair, level, when } = c, W = 550, H = 290, L = 8, R = 74, T = 20, B = 28;
    const vals = rows.flatMap((r) => r.slice(1).filter((v) => v !== null)).concat(level ? [level] : []), top = Math.max(...vals), low = Math.min(...vals), pad = (top - low || 1) * 0.05;
    const hi = top + pad, lo = low - pad, a = rows[0][0], last = rows.at(-1), z = last[0];
    const x = (d) => (L + (W - L - R) * (d - a) / (z - a)).toFixed(1), y = (v) => (T + (H - T - B) * (hi - v) / (hi - lo)).toFixed(1);
    const line = (k, i) => `<path class="${k}" d="${rows.filter((r) => r[i] !== null).map((r, j) => (j ? 'L' : 'M') + x(r[0]) + ' ' + y(r[i])).join('')}"/>`;
    const day = (d, o) => new Date(d).toLocaleDateString('en-GB', { timeZone: 'UTC', ...o }), full = (d) => day(d, { day: 'numeric', month: 'short', year: 'numeric' });
    const fx = /^[A-Z]{3}\/[A-Z]{3}$/.test(c.name), places = unit === '%' ? 2 : unit === 'bp' ? 0 : Math.min(c.dec, Math.abs(last[1]) >= 1000 ? 0 : Math.abs(last[1]) >= 20 ? 2 : fx ? 4 : 3);
    const num = (v, p = places) => v.toLocaleString('en-US', { minimumFractionDigits: p, maximumFractionDigits: p }), say = (v, p) => num(v, p) + (unit === '%' ? '%' : unit === 'bp' ? ' bp' : '');
    const raw = (hi - lo) / 5, ten = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map((s) => s * ten).find((s) => s >= raw), ticks = [];
    const tp = Math.max(0, Math.min(4, -Math.floor(Math.log10(step) + 1e-9) + (Math.abs(step / ten - 2.5) < 1e-9 ? 1 : 0)));
    for (let k = Math.ceil(lo / step); k * step <= hi; k++) ticks.push(k * step);
    const near = (v) => Math.abs(y(v) - y(last[1])) < 15;
    const months = [], every = c.months > 6 ? 2 : 1;
    for (let d = new Date(a), k = 0; ; k++) {
      const m = Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1 + k * every, 1);
      if (m > z) break;
      if (x(m) > 24 && x(m) < W - R - 14) months.push(m);
    }
    const mark = when && when >= a && when <= z, left = mark && x(when) > (W - R) / 2;
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${safe(c.name || id)}, daily closes to ${full(z)}, last ${say(last[1])}">${
      ticks.map((v) => `<line class="px-grid" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/>${near(v) ? '' : `<text x="${W - R + 8}" y="${+y(v) + 5}">${num(v, tp)}</text>`}`).join('')
    }${months.map((m) => `<text x="${x(m)}" y="${H - 7}" text-anchor="middle">${day(m, { month: 'short' })}${new Date(m).getUTCMonth() ? '' : ' ' + day(m, { year: '2-digit' })}</text>`).join('')
    }${mark ? `<line class="px-mark" x1="${x(when)}" x2="${x(when)}" y1="${T}" y2="${H - B}"/><text class="px-word" x="${+x(when) + (left ? -5 : 5)}" y="${T - 6}" text-anchor="${left ? 'end' : 'start'}">${safe([day(when, { day: 'numeric', month: 'short' }), c.whenName].filter(Boolean).join(': '))}</text>` : ''
    }${line('px-slow', 3)}${line('px-mid', 2)}${line('px-line', 1)}${
      level ? `<line class="px-mark" x1="${L}" x2="${W - R}" y1="${y(level)}" y2="${y(level)}"/><text class="px-word" x="${L + 2}" y="${+y(level) - 5}">${say(level)}${c.levelName ? ' ' + safe(c.levelName) : ''}</text>` : ''
    }<circle class="px-dot" cx="${x(z)}" cy="${y(last[1])}" r="3.5"/><text class="px-last" x="${W - R + 8}" y="${+y(last[1]) + 5}">${num(last[1])}</text></svg>
      <p class="muted small"><b>${safe(c.name || id)}: ${say(last[1], Math.max(places, unit ? 0 : Math.min(c.dec, 2)))}</b>, ${fx ? '17:00 New York,' : 'close of'} ${full(z)}. Daily closes, ${c.months === 12 ? 'one year' : 'six months'}.${c.note ? ' ' + safe(c.note) + '.' : ''} <span class="px-key px-line"></span> close${
      pair.map((w, i) => (last[i + 2] === null ? '' : ` <span class="px-key ${i ? 'px-slow' : 'px-mid'}"></span> ${w}-day average ${say(last[i + 2])}`)).join('')}</p>`;
  }
  function market(box) {
    try { box.innerHTML = draw(closes(box.dataset.closes), box.dataset.market); }
    catch { box.textContent = 'This price chart could not be drawn.'; box.classList.add('muted', 'small'); }
  }

  // The research behind an item (owner's ask, 1 Jan 2027, 09:59 SGT: "you can attach those particular cards to that particular
  // item"): closed, with its title and finding in sight. card=JSON {t: title, f: finding, l: [[label, words]], s: [[name, address]]}.
  function card(a) {
    const c = JSON.parse(decodeURIComponent(a.href.match(CARD)[1])), d = document.createElement('details');
    if (!c.t || !Array.isArray(c.l)) throw new Error();
    const links = (c.s || []).filter((s) => /^https?:\/\//i.test(s[1])).map((s) => `<a href="${safe(s[1])}" target="_blank" rel="noopener noreferrer">${safe(s[0])}</a>`);
    d.className = 'px-card'; d.open = !!a.closest('.nt-card');
    d.innerHTML = `<summary><b>${safe(c.t)}</b>${c.f ? `<span class="muted"> ${safe(c.f)}</span>` : ''}</summary>${c.l.map(([k, w]) => `<p>${k ? `<b>${safe(k)}</b> ` : ''}${safe(w)}</p>`).join('')}${links.length ? `<p class="muted">Sources: ${links.join(', ')}</p>` : ''}`;
    return d;
  }

  // A browser holds back a frame that is off the screen, so the wait for X counts only while the frame can be seen.
  const seen = 'IntersectionObserver' in window ? new IntersectionObserver((list) => list.forEach(({ target: f, isIntersecting }) => {
    clearTimeout(f.wait);
    if (f.dataset.ready || !f.isConnected) seen.unobserve(f);
    else if (isIntersecting) f.wait = setTimeout(() => { if (!f.dataset.ready && f.isConnected) fail(f.parentNode); }, WAIT);
  })) : null;

  const near = 'IntersectionObserver' in window ? new IntersectionObserver((list) => list.forEach((x) => {
    if (x.isIntersecting) { near.unobserve(x.target); open(x.target); }
  }), { rootMargin: '300px 0px' }) : null;

  // The words that belong to a link: its own line in a long block, else its paragraph or list item.
  function words(a) {
    const block = a.closest('li, p, td, div');
    const all = block?.textContent || '';
    if (all.length < 900) return all;
    let s = a.textContent;
    for (let n = a.previousSibling; n; n = n.previousSibling) {
      const t = n.textContent || '', cut = Math.max(t.lastIndexOf('\n'), n.nodeName === 'BR' ? 0 : -1);
      if (cut >= 0) { s = t.slice(cut) + s; break; }
      s = t + s;
    }
    return s;
  }
  const charted = (t) => /\b(?:chart|graph|table)s?\b/i.test(t.replace(/\b(?:no|not a|without)(?: \w+){0,2} (?:chart|graph|table)s?\b/gi, ''));

  // all: open every post, for Grok's viral mails, which hold about three posts each and do not always name the chart.
  function wire(root, all = false) {
    const done = new Set();
    root.querySelectorAll('.rich a[href]').forEach((a) => {
      if (a.dataset.px) return;
      const pic = PIC.test(a.href) ? a.href : '', id = a.href.match(POST)?.[1];
      if (!pic && !id) return;
      a.dataset.px = '1';
      if (done.has(pic || id)) return;
      done.add(pic || id);
      attach(a, a, id, pic, all || charted(words(a)));
    });
  }
  // Puts the post, or the small button that opens it, after the element `at`.
  function attach(at, a, id, pic, show) {
    const box = document.createElement('div');
    box.className = 'px-box';
    if (pic) box.dataset.pic = pic; else box.dataset.post = id;
    if (pic || show) { at.after(box); if (near) near.observe(box); else open(box); return; }
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'linkbtn px-btn'; b.textContent = 'Show post'; b.setAttribute('aria-expanded', 'false');
    box.hidden = true;
    b.onclick = () => {
      box.hidden = !box.hidden;
      b.textContent = box.hidden ? 'Show post' : 'Hide post'; b.setAttribute('aria-expanded', String(!box.hidden));
      if (!box.hidden) open(box);
    };
    a.after(b); at.after(box);
  }
  // The News pages (owner's ask, 27 Dec 2026, 16:56 SGT): the posts with charts, under the text of the item and never inside a sentence.
  // The mail's own line "Chart: @name on X" says that the post has a chart; its link is taken before any other of the item.
  function items(root) {
    root.querySelectorAll('.tt-item').forEach((it) => {
      if (it.dataset.px) return;
      const text = it.querySelector('.tt-text'), all = [...(text?.querySelectorAll('a[href]') || [])], links = all.filter((a) => POST.test(a.href));
      const named = links.filter((x) => /^\s*chart\b/i.test(x.textContent)), a = named[0] || links[0], markets = all.filter((x) => MARKET.test(x.href)), m = markets[0];
      const cards = all.filter((x) => CARD.test(x.href));
      if (!a && !m && !cards.length) return;
      it.dataset.px = '1';
      // Each link gives way to its card; one that can't be read stays a link to the tab.
      for (const x of cards.reverse()) try { text.after(card(x)); if (x.previousSibling?.nodeName === 'BR') x.previousSibling.remove(); x.remove(); } catch { /* the link stays */ }
      // Merged items and "Highs and lows" name several markets (owner's ask for fewer, fuller items, 1 Jan 2027, 11:31 SGT): one chart each, in their order.
      for (const x of markets.filter((x) => x.href.match(MARKET)[2]).reverse()) {
        const box = document.createElement('div');
        box.className = 'px-box px-market'; [, box.dataset.market, box.dataset.closes] = x.href.match(MARKET);
        text.after(box);
        if (near) near.observe(box); else open(box);
      }
      // A second post with a chart of its own stands below the first.
      const posts = new Set([a?.href.match(POST)[1]]);
      for (const x of named.slice(1).filter((x) => !posts.has(x.href.match(POST)[1]) && posts.add(x.href.match(POST)[1])).reverse()) attach(text, x, x.href.match(POST)[1], '', true);
      // The words "Price chart" of our own link say nothing about the post.
      // "Chart:" can stand right after a source's name with no space between ("NasdaqChart:"), so the link's own words count too.
      if (a) attach(text, a, a.href.match(POST)[1], '', /^\s*chart\b/i.test(a.textContent) || charted(text.textContent.replace(m?.textContent || '\0', '')));
    });
  }
  window.MacroDeskPosts = { wire, items };
})();
