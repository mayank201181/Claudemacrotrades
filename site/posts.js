// The posts behind Grok's links, with their charts (owner's ask, 27 Dec 2026). X's own embed page draws the post in a
// frame, so no picture is copied, stored or served by us, and X's code never runs inside the dashboard. A post that is
// there for its chart, or came in a viral mail, opens by itself as he scrolls to it; any other has a small button. When
// Grok's mail carries the picture's own address (pbs.twimg.com/media/...), only the picture is shown.
(() => {
  const POST = /^https:\/\/(?:www\.|mobile\.)?(?:x|twitter)\.com\/\w+\/status\/(\d{5,25})(?:[/?#]|$)/i;
  const PIC = /^https:\/\/pbs\.twimg\.com\/media\/[\w-]+(?:\.(?:jpe?g|png|webp))?(?:\?[\w=&]*)?$/i;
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
      const text = it.querySelector('.tt-text'), links = [...(text?.querySelectorAll('a[href]') || [])].filter((a) => POST.test(a.href));
      const a = links.find((x) => /^\s*chart\b/i.test(x.textContent)) || links[0];
      if (!a) return;
      it.dataset.px = '1';
      attach(text, a, a.href.match(POST)[1], '', charted(text.textContent));
    });
  }
  window.MacroDeskPosts = { wire, items };
})();
