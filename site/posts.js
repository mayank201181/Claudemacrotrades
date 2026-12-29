// The posts behind Grok's links, with their charts (owner's ask, 27 Dec 2026). X's own embed page draws the post in a
// frame, so no picture is copied, stored or served by us, and X's code never runs inside the dashboard. A post that is
// there for its chart, or came in a viral mail, opens by itself as he scrolls to it; any other has a small button. When
// Grok's mail carries the picture's own address (pbs.twimg.com/media/...), only the picture is shown.
// A writer of a News page can also name a market (owner's ask, 28 Dec 2026, 10:47 SGT): its link "Price chart" becomes two
// years of closes, drawn here from the public Analogs data (moves from the last close, no price level).
(() => {
  const POST = /^https:\/\/(?:www\.|mobile\.)?(?:x|twitter)\.com\/\w+\/status\/(\d{5,25})(?:[/?#]|$)/i;
  const PIC = /^https:\/\/pbs\.twimg\.com\/media\/[\w-]+(?:\.(?:jpe?g|png|webp))?(?:\?[\w=&]*)?$/i;
  const MARKET = /^https:\/\/macro-desk-lake\.vercel\.app\/\?view=analogs&chart=([A-Z0-9_]{1,32})$/;
  const DATA = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/analogs-data/';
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

  // Closes of the last two years as [day, move from the last close], in % or, for a yield, in bp. The file is the one the
  // Analogs tab reads; a file of another form gives no chart rather than a wrong one.
  function closes(file, id) {
    const b = file.data, unit = b.units[0], h = b.history, bytes = (t) => Uint8Array.from(atob(t), (c) => c.charCodeAt(0));
    if (b.legs.length !== 1 || b.legs[0] !== id || h.codec !== (unit === 'bp' ? 'bp' : 'log') || h.step !== (unit === 'bp' ? 1e-6 : 1e-8)) throw new Error();
    const raw = new DataView(bytes(h.data).buffer), gaps = bytes(b.dates.gaps), n = b.dates.count, days = [Date.parse(b.dates.start)];
    if (raw.byteLength !== n * 4 || raw.getInt32(n * 4 - 4, true) !== 0) throw new Error();
    for (let k = 0, j = 0; k < n - 1; k++) {
      const g = (gaps[k >> 1] >> (k % 2 ? 0 : 4)) & 15;
      days.push(days[k] + (g === 15 ? b.dates.breaks[j++] : g) * 864e5);
    }
    const all = days.map((d, i) => { const v = raw.getInt32(i * 4, true) * h.step; return [d, unit === 'bp' ? v : 100 * Math.exp(v)]; });
    const mean = (i, w) => (i < w - 1 ? null : all.slice(i - w + 1, i + 1).reduce((t, x) => t + x[1], 0) / w);
    const from = Math.max(0, all.findIndex((x) => x[0] >= days[n - 1] - 731 * 864e5)), base = unit === 'bp' ? 0 : 100;
    return { unit, rows: all.slice(from).map(([d, v], k) => [d, v, mean(from + k, 50), mean(from + k, 200)].map((x, c) => (c && x !== null ? x - base : x))) };
  }
  function draw({ unit, rows }, id) {
    const W = 550, H = 240, L = 8, R = 52, T = 12, B = 22, vals = rows.flatMap((r) => r.slice(1).filter((v) => v !== null));
    const lo = Math.min(...vals), hi = Math.max(...vals), a = rows[0][0], z = rows.at(-1)[0];
    const x = (d) => (L + (W - L - R) * (d - a) / (z - a)).toFixed(1), y = (v) => (T + (H - T - B) * (hi - v) / (hi - lo)).toFixed(1);
    const line = (c, k) => `<path class="${c}" d="${rows.filter((r) => r[k] !== null).map((r, i) => (i ? 'L' : 'M') + x(r[0]) + ' ' + y(r[k])).join('')}"/>`;
    const day = (d, o = {}) => new Date(d).toLocaleDateString('en-GB', { month: 'short', year: 'numeric', timeZone: 'UTC', ...o });
    const say = (v) => (v > 0 ? '+' : '') + (step < 1 ? v.toFixed(1) : v.toFixed(0)) + (unit === 'bp' ? 'bp' : '%');
    const step = [0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000].find((s) => (hi - lo) / s <= 5) || 5000, ticks = [];
    for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) ticks.push(v);
    const mid = rows[rows.length >> 1][0];
    return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${id}, two years to ${day(z, { day: 'numeric' })}">${
      ticks.map((v) => `<line class="px-grid${v ? '' : ' px-zero'}" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${W - R + 6}" y="${+y(v) + 4}">${v ? say(v) : '0'}</text>`).join('')
    }${line('px-slow', 3)}${line('px-mid', 2)}${line('px-line', 1)}<text x="${L}" y="${H - 5}">${day(a)}</text><text x="${x(mid)}" y="${H - 5}" text-anchor="middle">${day(mid)}</text><text x="${W - R}" y="${H - 5}" text-anchor="end">${day(z)}</text></svg>
      <p class="muted small"><b>${id}</b>, distance from the close of ${day(z, { day: 'numeric' })} in ${unit === 'bp' ? 'bp' : '%'}. <span class="px-key px-line"></span> close <span class="px-key px-mid"></span> 50-day <span class="px-key px-slow"></span> 200-day average</p>`;
  }
  // How old the last close is, by the rule of the Analogs tab; without its index the chart says that the age is unknown.
  let index;
  const read = async (part) => {
    const r = await fetch(`${DATA}${part}.json`, { cache: 'no-cache', credentials: 'omit', referrerPolicy: 'no-referrer' });
    if (!r.ok) throw new Error();
    return r.json();
  };
  async function stale(id, last) {
    try {
      const list = await (index ||= read('index')), meta = list.universe.find((x) => x.symbol === id);
      return window.MacroDeskAnalogs.age(list, { ...meta, last: new Date(last).toISOString().slice(0, 10) }, Date.now());
    } catch { index = null; return 'age of the last close not checked'; }
  }
  async function stamp(box) {
    const old = await stale(box.dataset.market, +box.dataset.last), line = box.lastElementChild;
    const tag = line.querySelector('.px-old') || line.appendChild(Object.assign(document.createElement('b'), { className: 'px-old' }));
    tag.textContent = old && ' ' + old;
  }
  // A page left open past the next close: the age is worked out again every minute and when he comes back to it.
  const restamp = () => { if (!document.hidden) document.querySelectorAll('.px-market[data-last]').forEach(stamp); };
  setInterval(restamp, 60000);
  document.addEventListener('visibilitychange', restamp);

  async function market(box) {
    const id = box.dataset.market;
    box.textContent = 'Loading the chart…';
    try {
      const c = closes(await read('assets/' + id), id);
      box.innerHTML = draw(c, id);
      box.dataset.last = c.rows.at(-1)[0];
      await stamp(box);
    } catch { box.textContent = 'This price chart could not be loaded.'; box.classList.add('muted', 'small'); }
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
  // The News pages (owner's ask, 27 Dec 2026, 16:56 SGT): one post for each item, under its text and never inside a sentence.
  // The mail's own line "Chart: @name on X" says that the post has a chart; its link is taken before any other of the item.
  function items(root) {
    root.querySelectorAll('.tt-item').forEach((it) => {
      if (it.dataset.px) return;
      const text = it.querySelector('.tt-text'), all = [...(text?.querySelectorAll('a[href]') || [])], links = all.filter((a) => POST.test(a.href));
      const a = links.find((x) => /^\s*chart\b/i.test(x.textContent)) || links[0], m = all.find((x) => MARKET.test(x.href));
      if (!a && !m) return;
      it.dataset.px = '1';
      if (m) {
        const box = document.createElement('div');
        box.className = 'px-box px-market'; box.dataset.market = m.href.match(MARKET)[1];
        text.after(box);
        if (near) near.observe(box); else open(box);
      }
      // The words "Price chart" of our own link say nothing about the post.
      // "Chart:" can stand right after a source's name with no space between ("NasdaqChart:"), so the link's own words count too.
      if (a) attach(text, a, a.href.match(POST)[1], '', /^\s*chart\b/i.test(a.textContent) || charted(text.textContent.replace(m?.textContent || '\0', '')));
    });
  }
  window.MacroDeskPosts = { wire, items };
})();
