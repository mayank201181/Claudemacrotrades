/* Trades sub-tabs fed by the edition's trade block (owner's ask 19 Dec 2026): the full card on tap, study leads
   tested, ARMED, Washout watch and Book check. The digest email keeps only the short lines; the detail lives here.
   Pure functions on the stored trade block (dash.digests.trade_block) and the CONDITIONAL SETUPS section.
   Nothing here is fetched from outside the dashboard's own RPCs, and every fragment is rebuilt through clean(). */
(() => {
  'use strict';
  const ALLOWED = new Set(['B', 'STRONG', 'I', 'EM', 'BR', 'SPAN']);
  const COLOR = /^\s*color\s*:\s*(#[0-9a-f]{3,6}|[a-z]+)\s*;?\s*(font-weight\s*:\s*bold\s*;?)?\s*$/i;
  // Grey (#777-#999) was the email's "quiet" style; on the dashboard every line is readable, so grey is dropped.
  const GREY = /^#(7{3}|7{6}|9{3}|9{6}|555|555555|888|888888)$/i;

  function parseHtml(html) {
    const doc = new DOMParser().parseFromString(`<div id="root">${html || ''}</div>`, 'text/html');
    return doc.getElementById('root');
  }
  // Rebuild a fragment keeping only bold, italics, line breaks and coloured spans. Text is always text.
  function clean(node, doc) {
    const out = doc.createElement('span');
    const walk = (src, dst) => {
      for (const c of src.childNodes) {
        if (c.nodeType === 3) { dst.appendChild(doc.createTextNode(c.nodeValue)); continue; }
        if (c.nodeType !== 1) continue;
        if (!ALLOWED.has(c.tagName)) { walk(c, dst); continue; }
        const el = doc.createElement(c.tagName === 'STRONG' ? 'b' : c.tagName === 'EM' ? 'i' : c.tagName.toLowerCase());
        const st = (c.getAttribute('style') || '').trim();
        const m = st.match(COLOR);
        if (m && !GREY.test(m[1])) { el.style.color = m[1]; if (m[2]) el.style.fontWeight = 'bold'; }
        dst.appendChild(el);
        walk(c, el);
      }
    };
    walk(node, out);
    return out.innerHTML;
  }
  // Text with a space where a <br> was, so "TESTED<br>long" reads "TESTED long".
  const text = (n) => {
    if (!n) return '';
    let s = '';
    const walk = (x) => { for (const c of x.childNodes) { if (c.nodeType === 3) s += c.nodeValue; else if (c.nodeType === 1) { if (c.tagName === 'BR') s += ' '; else walk(c); } } };
    walk(n);
    return s.replace(/\s+/g, ' ').trim();
  };
  function fragment(html) { const root = parseHtml(html); return clean(root, root.ownerDocument); }

  // Split a block's HTML at <br>, giving clean HTML and plain text per line.
  function lines(el) {
    const doc = el.ownerDocument, out = [];
    let cur = doc.createElement('span');
    const flush = () => { const t = text(cur); if (t) out.push({ html: clean(cur, doc), text: t }); cur = doc.createElement('span'); };
    for (const c of [...el.childNodes]) {
      if (c.nodeType === 1 && c.tagName === 'BR') { flush(); continue; }
      // A coloured span can hold several <br>-separated lines (the card's grey mechanics block).
      if (c.nodeType === 1 && c.querySelector?.('br')) {
        for (const g of [...c.childNodes]) {
          if (g.nodeType === 1 && g.tagName === 'BR') { flush(); continue; }
          const wrap = c.cloneNode(false); wrap.appendChild(g.cloneNode(true)); cur.appendChild(wrap);
        }
        continue;
      }
      cur.appendChild(c.cloneNode(true));
    }
    flush();
    return out;
  }
  // Split one line at " · " outside parentheses; each piece re-parsed so open tags close cleanly.
  function pieces(html) {
    const out = []; let depth = 0, inTag = false, start = 0;
    for (let i = 0; i < html.length; i++) {
      const ch = html[i];
      if (ch === '<') inTag = true; else if (ch === '>') inTag = false;
      else if (!inTag && ch === '(') depth++; else if (!inTag && ch === ')') depth = Math.max(0, depth - 1);
      else if (!inTag && !depth && html.startsWith(' · ', i)) { out.push(html.slice(start, i)); start = i + 3; i += 2; }
    }
    out.push(html.slice(start));
    return out.map(fragment).filter((h) => h.replace(/<[^>]*>/g, '').trim());
  }

  // A run can write one row per <p> or <li> instead of <br>-separated rows inside the labelled <p> (Opus, 22 Dec 2026).
  // Those rows are folded back under their label, so both books read the same way.
  function regroup(root) {
    const doc = root.ownerDocument;
    const LABEL = /^(STUDY LEADS|BOOK CHECK|WASHOUT WATCH|CHANGES|REVIEWS|CONFLICT|CLOSED|COMMON SHOCK|OPEN AND PENDING|TESTED|ARMED\s*(?:\(|:|$)|[A-Z]\d{1,3} (?:NEW|RE-?STRIKE|ROLL|REPLACE))/i;
    let into = null, kind = '';
    for (const el of [...root.children]) {
      const t = text(el), rows = /^(P|UL|OL|DIV)$/.test(el.tagName);
      const armedRowP = rows && /^ARMED\s+(?!\()\S/.test(t) && !t.includes(' → ') && lines(el).length === 1;
      if (rows && into && !armedRowP && !LABEL.test(t)
        && ((kind === 'TESTED' && t.includes(' → ')) || (kind === 'ARMED' && /^(fired|dropped|done)\b/i.test(t)))) {
        for (const x of el.matches('ul,ol') ? [...el.children] : [el]) { into.append(doc.createElement('br'), ...x.childNodes); }
        el.remove(); continue;
      }
      if (armedRowP) {
        if (kind !== 'ARMED') { into = doc.createElement('p'); into.textContent = 'ARMED'; kind = 'ARMED'; el.before(into); }
        into.append(doc.createElement('br'), ...el.childNodes); el.remove(); continue;
      }
      kind = rows ? (t.match(/^(TESTED|ARMED)\b/) || [])[1] || '' : '';
      into = kind ? el : null;
    }
  }

  // The trade block, one entry per labelled block.
  function parse(tradeBlock) {
    const root = parseHtml(tradeBlock);
    regroup(root);
    const out = { cards: {}, notes: {}, leads: null, tested: [], book: [], changes: [], closed: [], armed: [], armedTail: [], washout: [], washoutNote: '' };
    for (const el of [...root.children]) {
      const t = text(el);
      if (el.tagName === 'TABLE') {
        for (const td of el.querySelectorAll('td[colspan]')) {
          const m = text(td).match(/^([A-Z]\d{1,3})\b/);
          // A note row without its own number belongs to the trade in the row above it.
          const above = m ? null : text(td.parentElement.previousElementSibling?.children[0] || td).match(/^([A-Z]\d{1,3})\b/);
          const pid = (m || above || [])[1];
          if (pid) out.notes[pid] = pieces(clean(td, td.ownerDocument));
        }
        continue;
      }
      let m;
      if ((m = t.match(/^([A-Z]\d{1,3}) (NEW|RE-?STRIKE|ROLL(?:ED)?|REPLACES?)\b/i))) out.cards[m[1]] = lines(el);
      else if (/^STUDY LEADS\b/.test(t)) out.leads = { html: clean(el, el.ownerDocument), text: t };
      else if (/^TESTED\b/.test(t)) out.tested = testedRows(lines(el).slice(1));
      else if (/^BOOK CHECK\b/.test(t)) out.book = lines(el).map((l) => pieces(l.html.replace(/^\s*<b>BOOK CHECK<\/b>\s*·\s*/, '')));
      else if (/^(COMMON SHOCK|VOL-BETA|REGIME|BRAKE)\b/.test(t)) out.book.push(...lines(el).map((l) => pieces(l.html)));
      else if (/^(CHANGES|REVIEWS|CONFLICT)\b/.test(t)) out.changes.push(...lines(el).map((l) => ({ head: (l.text.match(/^(CHANGES|REVIEWS|CONFLICT)\b/) || [])[1] || '', html: l.html })));
      else if (/^CLOSED today\b/i.test(t)) out.closed = lines(el).slice(1);
      else if (/^ARMED\b/.test(t)) {
        const ls = lines(el).slice(1);
        out.armed = ls.filter((l) => /^ARMED\b/.test(l.text)).map(armedRow);
        out.armedTail = ls.filter((l) => !/^ARMED\b/.test(l.text));
      } else if (/^WASHOUT WATCH\b/.test(t)) {
        const ls = lines(el);
        out.washout = ls.slice(1).flatMap(washRows);
        if (ls.length === 1) { out.washout = washInline(t); out.washoutNote = t.replace(/^WASHOUT WATCH\s*:?\s*/, '');
          if (out.washout.length) out.washoutNote = (out.washoutNote.match(/\bCrowding\b.*$/i) || [''])[0]; }
      }
    }
    return out;
  }

  // "idea [lead X] · proxy · r/r 1.0 · p 50% vs 50% · EV +0.00R · priced partly → not carded (c): EV_cal -0.10: reason"
  const CODES = { a: 'no priceable proxy', b: 'stop or target without meaning', c: 'expectancy not positive', d: 'no catalyst',
    e: 'already priced', f: 'clashes with an open card', k: 'kill fired or event passed' };
  // The "Why p sits there" line belongs to the idea above it, not to a row of its own.
  function testedRows(ls) {
    const out = [];
    for (const l of ls) {
      const why = l.text.match(/^Why p\b[^:]*:\s*(.*)$/);
      if (why && out.length) out[out.length - 1].why = why[1]; else out.push(testedRow(l));
    }
    return out;
  }
  function testedRow(l) {
    // "... · rules: R52, R65. Why p: reason" on the same line: the reason and the rule list come off the outcome.
    const [full, why = ''] = l.text.split(/\s*\bWhy p\b[^:]*:\s*/);
    const [line, rules = ''] = full.split(/\s*·\s*rules:\s*/);
    const [left, right = ''] = line.split(' → ');
    const segs = left.replace(/^·\s*/, '').split(' · ');
    const named = segs[0].match(/^leads? ([A-Z]{2}-[^:]+?):\s+(.*)$/); // "lead AS-1: idea" as well as "idea [lead AS-1]"
    const lead = (left.match(/\[lead ([^\]]+)\]/) || [])[1] || (named ? named[1] : '');
    const idea = (named ? named[2] : segs[0]).replace(/\s*\[lead [^\]]+\]/, '').trim();
    const side = (segs[1] || '').match(/^(\S+) \((long|short)\)$/); // "AB=X (long)" reads as "long AB=X"
    const get = (re) => { const s = segs.find((x) => re.test(x)); return s ? s.replace(re, '').trim() : ''; };
    const pm = left.match(/\bp ([\d.]+%|-) vs ([\d.]+%|-)/);
    const carded = /^[A-Z]\d{1,3}$/.test(right.trim()) ? right.trim() : '';
    const cm = right.match(/not carded \(([a-z])\)\s*:?\s*(.*)$/i);
    let reason = cm ? cm[2] : right;
    const evcal = (reason.match(/^EV_cal ([+-]?[\d.]+)\s*:?\s*/) || []);
    if (evcal[0]) reason = reason.slice(evcal[0].length);
    const ev = get(/^EV /), evIn = ev.match(/\(EV_cal ([+-]?[\d.]+)R?/);
    return { idea, lead, proxy: side ? `${side[2]} ${side[1]}` : segs[1] || '', rr: get(/^r\/r /), p: pm ? pm[1] : '', p0: pm ? pm[2] : '',
      ev: evIn ? ev.replace(/\s*\(EV_cal[^)]*\)/, '') : ev, evcal: evcal[1] || (evIn ? evIn[1] : ''), rules: rules.replace(/\.$/, ''), why, priced: get(/^priced /), carded, code: cm ? cm[1].toLowerCase() : '',
      codeText: cm ? CODES[cm[1].toLowerCase()] || '' : '', reason: reason.trim(), more: /^\+ \d+ more/.test(l.text), raw: l };
  }
  function armedRow(l) {
    const t = l.text.replace(/^ARMED\s+/, '');
    const segs = t.split(' · ');
    const trig = segs.find((s) => /^trigger\b/.test(s)) || (segs[1] && !/^(expires|stop|target|carried|held)\b/i.test(segs[1]) ? segs[1] : '');
    const fired = /\bfired\b/.test(t) && !/not fired/.test(t);
    return { idea: segs[0], trigger: trig.replace(/^trigger\s*/, ''), status: /not carded/.test(t) ? 'fired, not carded' : fired ? 'fired' : 'waiting',
      rest: segs.filter((s) => s !== segs[0] && s !== trig).join(' · '), html: l.html.replace(/^\s*ARMED\s*/, '') };
  }
  // One-line form: "WASHOUT WATCH (boundaries X): AAABBB up +1.7 · CCC down -2.2. Crowding: ..."
  function washInline(t) {
    const boundary = (t.match(/^WASHOUT WATCH\s*\(boundar(?:y|ies) ([^)]*)\)/) || [])[1] || '';
    return [...t.matchAll(/(?:^|[:·]\s+)([A-Z^][A-Z0-9^=.\-]+) (up|down)\b(?: ext)?(?: ([+-]?\d+(?:\.\d+)?))?/g)]
      .map((m) => ({ market: m[1].replace(/=X$|\.CME$|\.NYB$/, ''), dir: m[2], ext: m[3] || '', boundary, crowd: '', verdict: '' }));
  }
  function washRows(l) {
    // Two markets can share a line ("... · crowding price only · DX-Y.NYB up ext +2.0 · ...").
    const parts = l.text.split(/ · (?=[A-Z0-9^][A-Z0-9^=.\-]{2,}\s+(?:up|down) ext )/);
    return parts.map((p) => {
      const m = p.match(/^(\S+)\s+(up|down) ext ([+-]?[\d.]+)/);
      const [body, verdict = ''] = p.split(' — ');
      const segs = body.split(' · ');
      return { market: m ? m[1].replace(/=X$|\.CME$|\.NYB$/, '') : segs[0], dir: m ? m[2] : '', ext: m ? m[3] : '',
        boundary: (segs.find((s) => /^boundary /.test(s)) || '').replace(/^boundary /, ''),
        crowd: (segs.find((s) => /^crowding /.test(s)) || '').replace(/^crowding /, ''), verdict };
    });
  }

  // CONDITIONAL SETUPS: seasonal window and CFTC lines for the Seasonality and CFTC tabs.
  function scannerLines(sections, kind) {
    const s = (sections || []).find((x) => /CONDITIONAL SETUPS/i.test(x?.title || ''));
    if (!s) return [];
    const root = parseHtml(s.html);
    // One line per paragraph or list item; a paragraph of <br>-separated lines (some Opus editions) splits into its lines.
    const nodes = [];
    for (const n of root.querySelectorAll('p, li')) {
      if (n.querySelector('p, li')) continue;
      if (!n.querySelector('br')) { nodes.push(n); continue; }
      for (const part of n.innerHTML.split(/<br\s*\/?>/i)) { const x = parseHtml(part); if (text(x)) nodes.push(x); }
    }
    return nodes.map((p) => ({ text: text(p), html: clean(p, p.ownerDocument) }))
      .filter((p) => kind === 'cftc' ? /^CFTC\b/.test(p.text) : (/seasonal|CLEARS PLACEBO/i.test(p.text) || /\b(UP|DOWN) \d+% vs \d+%/.test(p.text)) && !/^CFTC\b|^Scanner:/.test(p.text))
      .map((p) => {
        let h = p.html.replace(/\s*·\s*catalyst:\s*&lt;orchestrator&gt;\.?/g, '').replace(/catalyst:\s*&lt;orchestrator&gt;\s*/g, '');
        if (kind === 'cftc') h = h.replace(/^(<span>)?(CFTC, [^:<]+:)/, '$1<b>$2</b>').replace(/CROWDED (SHORT|LONG)/g, '<b style="color:#b45309">CROWDED $1</b>')
          .replace(/\b(THIN|NO EDGE)\b/g, '<b>$1</b>');
        return { ...p, html: h };
      });
  }

  // ---------- views ----------
  const LETTER = (c) => `<span class="pill missed" title="${c.codeText}">(${c.code})</span>`;
  function viewLeads(p, esc) {
    if (!p.tested.length && !p.leads) return '<div class="card empty">No study leads in this edition.</div>';
    const rows = p.tested.filter((r) => !r.more).map((r) => `<tr>
        <td><b>${esc(r.idea)}</b>${r.lead ? `<div class="muted small mono">lead ${esc(r.lead)}</div>` : ''}<div class="muted small">${esc(r.proxy)}</div></td>
        <td class="num">${esc(r.p || '—')}<div class="muted small">vs ${esc(r.p0 || '—')}</div></td>
        <td class="num">${esc(r.ev || '—')}${r.evcal ? `<div class="muted small">cal ${esc(r.evcal)}</div>` : ''}</td>
        <td>${r.carded ? `<span class="pill open">carded ${esc(r.carded)}</span>` : r.code ? `${LETTER(r)} ${esc(r.codeText)}` : '—'}
          ${!r.carded && r.reason ? `<div>${esc(r.reason)}</div>` : ''}
          ${r.why ? `<div class="muted small">Why p: ${esc(r.why)}</div>` : ''}${r.rules ? `<div class="muted small">rules ${esc(r.rules)}</div>` : ''}</td></tr>`).join('');
    const more = p.tested.find((r) => r.more);
    return `${p.leads ? `<div class="card" style="margin-bottom:10px">${p.leads.html}</div>` : ''}
      <div class="tablewrap"><table class="grid"><thead><tr><th>Idea tested</th><th>p vs no-edge</th><th>EV</th><th>Outcome and why</th></tr></thead>
      <tbody>${rows}</tbody></table></div>
      ${more ? `<p class="note">${more.raw.html}</p>` : ''}
      <p class="note">Every lead from the desk study, scanners, analogs and sweeps is tested each morning (R81). p is the book's judged
      probability that the target is touched before the stop; "vs" is the no-edge probability for the same levels. EV is at the stated p;
      "cal" is EV after the calibration haircut. Letters: (a) ${CODES.a} · (b) ${CODES.b} · (c) ${CODES.c} · (d) ${CODES.d} · (e) ${CODES.e} · (f) ${CODES.f}.
      The history of every tested idea is under "Not entered (tested)".</p>`;
  }
  function viewArmed(p, esc) {
    if (!p.armed.length) return '<div class="card empty">Nothing armed in this edition.</div>';
    const rows = p.armed.map((a) => `<tr><td><b>${esc(a.idea)}</b></td><td>${esc(a.trigger || '—')}</td>
      <td><span class="pill ${a.status === 'waiting' ? 'open' : 'closed'}">${esc(a.status)}</span></td><td class="small">${esc(a.rest)}</td></tr>`).join('');
    return `<div class="tablewrap"><table class="grid"><thead><tr><th>Setup</th><th>Becomes a card when</th><th>State</th><th>Terms and expiry</th></tr></thead>
      <tbody>${rows}</tbody></table></div>
      ${p.armedTail.map((l) => `<p class="note">${l.html}</p>`).join('')}
      <p class="note">Armed setups are not in the book. Each becomes a card only when its trigger prints (on a daily close unless it says
      otherwise), then passes the same EV gate as any card.</p>`;
  }
  function viewWashout(p, esc) {
    if (!p.washout.length && !p.washoutNote) return '<div class="card empty">No washout watch in this edition.</div>';
    const rows = p.washout.map((w) => `<tr><td><b>${esc(w.market)}</b></td>
      <td class="num ${w.dir === 'up' ? 'pos' : w.dir === 'down' ? 'neg' : ''}">${esc(w.dir)} ${esc(w.ext)}</td>
      <td>${esc(w.crowd || '—')}</td><td>${esc(w.boundary || '—')}</td><td>${esc(w.verdict || '—')}</td></tr>`).join('');
    return `${rows ? `<div class="tablewrap"><table class="grid"><thead><tr><th>Market</th><th>Stretch (ATR)</th><th>Crowding</th><th>Boundary</th><th>Desk read</th></tr></thead>
      <tbody>${rows}</tbody></table></div>` : ''}
      ${p.washoutNote ? `<p class="note">${esc(p.washoutNote)}</p>` : ''}
      <p class="note">Markets stretched in ATRs from their 20-day mean where the crowd could wash out before a dated boundary
      (holiday close, policy date). Watched, not traded, unless the desk read names a card.</p>`;
  }
  function viewBook(p, esc) {
    if (!p.book.length && !p.changes.length && !p.closed.length) return '<div class="card empty">No book check in this edition.</div>';
    const ul = (arr) => `<ul class="small" style="margin:4px 0 0;padding-left:18px">${arr.map((h) => `<li>${h}</li>`).join('')}</ul>`;
    const hint = { CHANGES: 'Fills, closes, voids and rolls since the last edition.', REVIEWS: 'Scheduled reviews of open cards and their verdicts.',
      CONFLICT: 'A lean today points against an open card on the same underlying; this says which one wins.' };
    return `${p.book.length ? `<div class="card" style="margin-bottom:10px"><h4>Book risk</h4>${p.book.map(ul).join('')}
        <p class="note">Brake: size halves once the book is 5R off its peak. Lopsided: too many cards need the same move. Common shock:
        what the whole book (with the sleeve) makes or loses on one standard move.</p></div>` : ''}
      ${p.changes.map((c) => {
        let ps = pieces(c.html);
        if (c.head) ps = ps.map((h, i) => (i ? h : h.replace(new RegExp(`^(<b>)?${c.head}(</b>)?\\s*:?\\s*`), ''))).filter((h) => h.replace(/<[^>]*>/g, '').trim());
        const title = { CHANGES: 'Changes', REVIEWS: 'Reviews', CONFLICT: 'Conflicts' }[c.head];
        return `<div class="card" style="margin-bottom:10px">${title ? `<h4>${title}</h4>` : ''}${c.head && hint[c.head] ? `<div class="muted small">${esc(hint[c.head])}</div>` : ''}${ul(ps)}</div>`;
      }).join('')}
      ${p.closed.length ? `<div class="card"><h4>Closed in this edition</h4>${ul(p.closed.map((l) => l.html))}</div>` : ''}`;
  }
  // The card in full, for the detail row under a trade.
  function cardFull(p, pid) {
    const ls = p?.cards?.[pid];
    if (!ls?.length) return '';
    return `<ul class="small cardfull" style="margin:0;padding-left:16px">${ls.map((l) => `<li>${l.html}</li>`).join('')}</ul>`;
  }
  function cardNote(p, pid) {
    const ps = p?.notes?.[pid];
    return ps?.length ? `<ul class="small" style="margin:0;padding-left:16px">${ps.map((h) => `<li>${h}</li>`).join('')}</ul>` : '';
  }

  window.MacroDeskTradeDesk = { parse, scannerLines, viewLeads, viewArmed, viewWashout, viewBook, cardFull, cardNote, pieces, fragment };
})();
