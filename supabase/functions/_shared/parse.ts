// Deterministic parsers for the Macro Takeaways pipeline.
// Inputs are exactly what the routines produce: the digest email HTML and the
// trade_book_current Drive doc text. Nothing here interprets or re-judges a trade;
// it only lifts what was written at the time.

export type Model = 'fable' | 'opus';

const ENTITIES: Record<string, string> = {
  amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ', '#39': "'",
};

function safeCodePoint(n: number, fallback: string): string {
  return Number.isInteger(n) && n >= 0 && n <= 0x10ffff ? String.fromCodePoint(n) : fallback;
}

export function decodeEntities(s: string): string {
  return s
    .replace(/&#(\d+);/g, (m, n) => safeCodePoint(Number(n), m))
    .replace(/&#x([0-9a-f]+);/gi, (m, n) => safeCodePoint(parseInt(n, 16), m))
    .replace(/&([a-z0-9#]+);/gi, (m, n) => ENTITIES[n] ?? m);
}

export function stripTags(html: string): string {
  return decodeEntities(
    html.replace(/<br\s*\/?>/gi, '\n').replace(/<\/(p|li|div|tr|h[1-6])>/gi, '\n').replace(/<[^>]+>/g, ''),
  ).replace(/[ \t]+\n/g, '\n').replace(/\n{2,}/g, '\n').trim();
}

export function modelFromText(s: string): Model | null {
  if (/\[Fable[^\]]*\]/i.test(s)) return 'fable';
  if (/\[Opus[^\]]*\]/i.test(s)) return 'opus';
  return null;
}

// ---------- HTML sanitising ----------

const KEEP_STYLE = /^(color|background|background-color|font-weight|font-style)$/i;

function unwrapGoogle(href: string): string {
  const h = decodeEntities(href);
  const m = h.match(/^https?:\/\/www\.google\.com\/url\?q=([^&]+)/);
  if (!m) return h;
  try { return decodeURIComponent(m[1]); } catch { return m[1]; }
}

const ALLOWED_TAGS = new Set(['a', 'b', 'strong', 'i', 'em', 'span', 'p', 'br', 'ul', 'ol', 'li', 'table', 'tr', 'td', 'th', 'h3', 'h4', 'pre', 'code', 'sup', 'sub', 'u']);

// Allow-list sanitiser: every tag is rebuilt from scratch (only href on <a>, colspan on <td>/<th>
// and a few style properties survive); comments, unknown tags and all other attributes are dropped.
export function sanitize(html: string): string {
  const out = html
    .replace(/<(\/?)div\b/gi, '<$1p')
    .replace(/<!--[\s\S]*?-->/g, '')
    .replace(/<(script|style|head|title|iframe|object|embed|svg|math|template|noscript)\b[\s\S]*?<\/\1\s*>/gi, '')
    .replace(/<\/?([a-z][a-z0-9]*)\b([^>]*)>/gi, (m: string, tag: string, attrs: string) => {
      const t = tag.toLowerCase();
      if (!ALLOWED_TAGS.has(t)) return '';
      if (m.startsWith('</')) return t === 'br' ? '' : `</${t}>`;
      const keep: string[] = [];
      const re = /([a-z][a-z0-9-]*)\s*=\s*("([^"]*)"|'([^']*)')/gi;
      let a: RegExpExecArray | null;
      while ((a = re.exec(attrs))) {
        const name = a[1].toLowerCase();
        const val = a[3] ?? a[4] ?? '';
        if ((t === 'td' || t === 'th') && name === 'colspan' && /^[1-9]\d?$/.test(val)) {
          keep.push(`colspan="${val}"`);
        } else if (t === 'a' && name === 'href') {
          const u = unwrapGoogle(val);
          if (/^https?:\/\/[^\s"'<>]+$/i.test(u)) keep.push(`href="${u.replace(/"/g, '%22')}" target="_blank" rel="noopener noreferrer"`);
        } else if (name === 'style') {
          const decls = val.split(';').map((d) => d.trim()).filter((d) => {
            const k = d.split(':')[0]?.trim();
            return k && KEEP_STYLE.test(k) && /^[\w\s#%(),.:+-]+$/.test(d) && !/url\(|expression|javascript/i.test(d);
          });
          if (decls.length) keep.push(`style="${decls.join(';')}"`);
        }
      }
      return `<${t}${keep.length ? ' ' + keep.join(' ') : ''}>`;
    })
    // any '<' that is not the start of a rebuilt tag becomes text
    .replace(/<(?!\/?(?:a|b|strong|i|em|span|p|br|ul|ol|li|table|tr|td|th|h3|h4|pre|code|sup|sub|u)\b[^<>]*>)/gi, '&lt;');
  return out.trim();
}

// Personal terms that sometimes leak outside ADMIN FLAGS (ledger, footer). Matching sentences are removed.
// Only generic words live here (the repo is public); names, places and institutions are loaded at
// runtime from dash.config.private_terms via setPrivateTerms, and ingest refuses to run without them.
const GENERIC_SCRUB = String.raw`\bthe girls\b|(?<![a-z])e-vote|trusted[- ]device|\bcpf\b|\bkyc\b|parent portal|school (?:deposit|trip)|\b(?:two|my|your|both) daughters?\b|school-age children|for the household:|household-relevant|household item`;
const GENERIC_DROP = String.raw`the girls|daughter|school|personal relevance|bank, card|card alert|wallet charge|statement ready|insurer|\bkyc\b|\bcpf\b|subscription renews|renewal|\bcoc\b|e-vote|trusted[- ]device|password|upstash|vercel|deadline|due (today|tomorrow)|card ending|bank and card|card notices?|monthly statement|consolidated statement|brokerage statement|family medical|\breceipt\b|\binvoice\b`;
export const privacy = { loaded: false, scrub: new RegExp(GENERIC_SCRUB, 'i'), drop: new RegExp(GENERIC_DROP, 'i') };
export function setPrivateTerms(t: { scrub?: string; drop?: string } | null | undefined) {
  if (!t?.scrub || !t?.drop) throw new Error('dash.config.private_terms is missing');
  privacy.scrub = new RegExp(`${GENERIC_SCRUB}|${t.scrub}`, 'i');
  privacy.drop = new RegExp(`${GENERIC_DROP}|${t.drop}`, 'i');
  privacy.loaded = true;
}
const personal = (s: string) => privacy.scrub.test(s);

export function scrubPersonal(html: string): string {
  if (!personal(stripTags(html))) return html;
  const out = html.replace(/<(p|li)\b[^>]*>[\s\S]*?<\/\1>/gi, (block) => {
    if (!personal(stripTags(block))) return block;
    const open = block.match(/^<[^>]+>/)![0];
    const close = block.match(/<\/[a-z]+>$/i)![0];
    const inner = block.slice(open.length, block.length - close.length);
    // Clause by clause (" · " lists), dropping only the offending sentences of each clause.
    const kept = inner.split(/\s+·\s+/).map((c) => {
      if (!personal(stripTags(c))) return c;
      return c.split(/(?<=[.;!?])\s+(?=[A-Z<])/).filter((x) => !personal(stripTags(x))).join(' ');
    }).filter((c) => /[A-Za-z0-9]/.test(stripTags(c)));
    return kept.length ? open + kept.join(' · ') + close : '';
  });
  if (!personal(stripTags(out))) return out;
  // Safety net for text outside p/li blocks (table cells, loose text): blank each matching text node.
  return out.replace(/(^|>)([^<]+)(?=<|$)/g, (m, lead: string, t: string) => (personal(decodeEntities(t)) ? lead : m));
}

// Personal admin items never reach the dashboard.
function dropAdmin(html: string): string {
  return html
    .replace(/<p[^>]*>\s*(<[^>]+>\s*)*Admin(?:\s+flags)?\s*(?:<[^>]+>\s*)*[:—–-][\s\S]*?<\/p>/gi, '')
    .replace(/<li[^>]*>\s*(<[^>]+>\s*)*Admin(?:\s+flags)?\s*(?:<[^>]+>\s*)*[:—–-][\s\S]*?<\/li>/gi, '');
}

// ---------- digest email ----------

export interface Theme { n: number; title: string; breadth: string | null; html: string; lean_html: string | null; }
export interface Section { key: string; title: string; html: string; }
export interface Digest {
  model: Model; d: string; subject: string; gmail_id: string; sent_at: string;
  built: string | null; header: string; sixty: string[]; themes: Theme[]; sections: Section[];
  trade_block: string | null;
}

const MONTHS: Record<string, number> = { jan: 1, feb: 2, mar: 3, apr: 4, may: 5, jun: 6, jul: 7, aug: 8, sep: 9, oct: 10, nov: 11, dec: 12 };

export function digestDate(subject: string): string | null {
  // The edition precedes references in the subject. A later ISO date cannot displace a written edition date.
  const m = subject.match(/(?<!\d)(?:(\d{4}-\d{2}-\d{2})|(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{4}))(?!\d)/i);
  if (!m) return null;
  // An impossible edition date is unusable. Never promote a later reference or the message timestamp.
  const d = m[1] || [m[4], String(MONTHS[m[3].toLowerCase().slice(0, 3)]).padStart(2, '0'), m[2].padStart(2, '0')].join('-');
  return Number.isFinite(Date.parse(d)) && new Date(d).toISOString().slice(0, 10) === d ? d : null;
}

function sectionKey(title: string): string {
  const t = title.toUpperCase();
  if (t.includes('TRADE BOOK')) return 'trade_book';
  if (t.includes('60 SECONDS')) return 'sixty';
  if (/^(THEME\s*\d|\d+\s*[·.:—–-]\s)/.test(t)) return 'theme';
  if (/^THEMES?\b/.test(t)) return 'themes';
  if (t.startsWith('TAPE')) return 'tape';
  if (t.startsWith('RADAR')) return 'radar';
  if (t.startsWith('LEDGER')) return 'ledger';
  if (t.startsWith('ADMIN')) return 'admin';
  if (t.startsWith('CROSS-THEME') || t.startsWith('SYNTHESIS')) return 'synthesis';
  if (t.startsWith('STANCE SHIFTS')) return 'stances';
  if (t.startsWith('FOOTER')) return 'footer';
  if (t.startsWith('REFERENCE HEADER') || t.startsWith('MACRO TAKEAWAYS')) return 'header';
  return 'other';
}

function splitBy(html: string, tag: 'h2' | 'h3'): { title: string; body: string }[] {
  const re = new RegExp(`<${tag}[^>]*>([\\s\\S]*?)</${tag}>`, 'gi');
  const parts: { title: string; body: string }[] = [];
  let m: RegExpExecArray | null;
  let lastIdx = -1;
  let lastTitle = '';
  const pre = { title: '', body: '' };
  while ((m = re.exec(html))) {
    if (lastIdx < 0) pre.body = html.slice(0, m.index);
    else parts.push({ title: lastTitle, body: html.slice(lastIdx, m.index) });
    lastTitle = stripTags(m[1]);
    lastIdx = m.index + m[0].length;
  }
  if (lastIdx < 0) return [{ title: '', body: html }];
  parts.push({ title: lastTitle, body: html.slice(lastIdx) });
  return [pre, ...parts];
}

function makeTheme(n: number, rawTitle: string, body: string): Theme {
  const title0 = rawTitle.replace(/^(THEME\s*)?\d+\s*[·.—:-]*\s*/i, '').trim();
  // "Title — 5 of 5 feeds, mostly echo"
  const bm = title0.match(/^(.*?)\s*(?:[—–\-·]\s+|([(\[]))((?:\d+|all|five|four|three|two|one)\s+of\s+\d+\b.*?\bfeeds?\b.*?)\s*$/i);
  let breadth = bm ? (bm[2] ? bm[3].replace(/[)\]]\s*$/, '') : bm[3]).trim() : null;
  if (!breadth) {
    const fp = body.match(/^\s*<p\b[^>]*>([\s\S]*?)<\/p>/i);
    const t = fp ? stripTags(fp[1]) : '';
    const m = t.match(/^(?:Breadth\s*:\s*)?((?:\d+|all|five|four|three|two|one)\s+of\s+\d+\b.*?\bfeeds?\b[\s\S]*)$/i);
    if (m) { breadth = m[1].trim(); body = body.slice(fp!.index! + fp![0].length); }
  }
  const clean = dropAdmin(sanitize(body.replace(/<(\/?)div\b/gi, '<$1p')));
  return { n, title: bm ? bm[1].trim() : title0, breadth, html: clean, lean_html: extractLean(clean) };
}

// The theme's own "My read & lean" block: from its label to the next labelled block.
export function extractLean(html: string): string | null {
  const lab = html.match(/<(?:b|strong|span)\b[^>]*>\s*(?:<[^>]+>\s*)*(?:My read\b|Lean\s*:)/i);
  const at = lab ? lab.index! : html.search(/My read\b/i);
  if (at < 0) return null;
  const starts = [...html.slice(0, at).matchAll(/<(p|h3|h4|li)\b/gi)];
  let start = starts.length ? starts[starts.length - 1].index! : at;
  if (lab && stripTags(html.slice(start, at)).length > 0) start = at;
  const rest = html.slice(start + 4);
  const endRel = rest.search(/<(h3|h4)\b|<p[^>]*>\s*(?:<[^>]+>\s*)*(Sources|EXTREME CHECK|PARTNER NOTE|TAPE\s*@|NEW SCENARIO|\[\d+\]?\s*·?\s*NEW SCENARIO|CROWD EXTREME)/i);
  const block = endRel < 0 ? html.slice(start) : html.slice(start, start + 4 + endRel);
  return block;
}

const FOOTER_START = /(?:<hr[^>]*>|<(?:p|div)\b[^>]*>)\s*(?:<[^>]+>\s*)*(?:Footer\b[.:]?\s*(?:<[^>]+>\s*)*(?:[—–-]\s*)?)?(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\s+\d{1,2}\s+[A-Z][a-z]{2}[a-z]*\s+\d{4}\s*·\s*built\b/i;

export function parseDigest(msg: { id: string; subject: string; date: string; htmlBody?: string; html?: string }): Digest | null {
  const html = msg.htmlBody ?? msg.html ?? '';
  const model = modelFromText(msg.subject);
  const d = digestDate(msg.subject);
  if (!model || !d || !/^MACRO TAKEAWAYS/i.test(msg.subject)) return null;
  // R97 (17 Dec 2026): an oversize edition goes out as "part 1 of 2" (with the complete edition attached, which the
  // feeder ingests) and "part 2 of 2" (a tail only). Part 2 is sent a second later, so it used to replace the complete
  // edition and leave Themes with a stub (18 Dec). Only part 1 is the digest.
  const part = msg.subject.match(/\bpart\s+(\d+)\s+of\s+\d+/i);
  if (part && Number(part[1]) > 1) return null;
  const body = html.replace(/^[\s\S]*?<body[^>]*>/i, '').replace(/<\/body>[\s\S]*$/i, '')
    .replace(/(?<!<\/h2>\s*)<p\b[^>]*>(?=\s*(?:<[^>]+>\s*)*TAPE\s*@)/gi, '<h2>TAPE</h2>$&');
  const h2s = splitBy(body, 'h2').flatMap((p, i) => {
    if (i === 0 || /^(FOOTER|ADMIN|REFERENCE HEADER|MACRO TAKEAWAYS)/i.test(p.title)) return [p];
    const m = p.body.match(FOOTER_START);
    return m ? [{ title: p.title, body: p.body.slice(0, m.index) }, { title: 'FOOTER', body: p.body.slice(m.index) }] : [p];
  });
  const headerHtml = h2s[0]?.body ?? '';
  const hdrText = stripTags(headerHtml);
  const built = (hdrText.match(/built\s+(\d{1,2}:\d{2})\s*SGT/i) || [])[1] ?? null;

  const sections: Section[] = [];
  const themes: Theme[] = [];
  const sixty: string[] = [];
  let tradeBlock: string | null = null;
  let headerOut = dropAdmin(sanitize(headerHtml));

  for (const part of h2s.slice(1)) {
    const key = sectionKey(part.title);
    if (key === 'admin') continue;
    if (key === 'header') { headerOut += dropAdmin(sanitize(part.body)); continue; }
    if (key === 'trade_book') { tradeBlock = sanitize(part.body); continue; }
    if (key === 'theme') { themes.push(makeTheme(themes.length + 1, part.title, part.body)); continue; }
    if (key === 'themes') {
      const sub = splitBy(part.body, 'h3');
      const themed = sub.slice(1).filter((s) => /^\s*(THEME\s*)?\d+\s*[·.—:-]/i.test(s.title));
      if (themed.length) {
        for (const s of themed) themes.push(makeTheme(themes.length + 1, s.title, s.body));
      } else if (stripTags(part.body).length > 40) {
        sections.push({ key: 'themes_intro', title: part.title, html: dropAdmin(sanitize(part.body)) });
      }
      continue;
    }
    if (key === 'sixty') {
      const lis = part.body.match(/<li[^>]*>[\s\S]*?<\/li>/gi);
      const pre = part.body.split(/<(?:ul|ol)\b/i)[0];
      if (lis && lis.length && stripTags(pre)) sections.push({ key: 'sixty_intro', title: part.title, html: dropAdmin(sanitize(pre)) });
      if (lis && lis.length) for (const li of lis) sixty.push(sanitize(li.replace(/^<li[^>]*>|<\/li>$/gi, '')));
      else for (const p of part.body.match(/<p[^>]*>[\s\S]*?<\/p>/gi) ?? []) sixty.push(sanitize(p.replace(/^<p[^>]*>|<\/p>$/gi, '')));
      continue;
    }
    sections.push({ key, title: part.title, html: dropAdmin(sanitize(part.body)) });
  }
  // Older layout: trade book printed as plain paragraphs before the first h2.
  if (!tradeBlock && /TRADE BOOK/i.test(hdrText)) tradeBlock = sanitize(headerHtml);
  return {
    model, d, subject: msg.subject, gmail_id: msg.id, sent_at: msg.date, built,
    header: scrubPersonal(headerOut), sixty: sixty.map(scrubPersonal),
    themes: themes.map((t) => ({ ...t, html: scrubPersonal(t.html), lean_html: t.lean_html && scrubPersonal(t.lean_html) })),
    sections: sections.map((s) => ({ ...s, html: scrubPersonal(s.html) })),
    trade_block: tradeBlock && scrubPersonal(tradeBlock),
  };
}

// ---------- tested (not entered) ideas ----------

export interface Tested {
  model: Model; d: string; seq: number; idea: string; proxy: string | null; direction: number | null;
  verdict: string; fail_code: string | null; covered_by: string | null;
  rr: number | null; p: number | null; p0: number | null; ev: number | null; reason: string | null; source: 'ledger' | 'email';
}

const num = (s: string | undefined | null): number | null => {
  if (s == null) return null;
  const m = s.replace(/[−–]/g, '-').replace(/,/g, '').match(/[+-]?(?:\d+(?:\.\d*)?|\.\d+)/); // TS-07: leading-dot decimals
  const v = m ? parseFloat(m[0]) : NaN;
  return Number.isFinite(v) ? v : null;
};

const YIELD_PROXY = /^\^(TNX|TYX|FVX|IRX)$/i;

// Yahoo's three-letter proxies below quote local currency per USD. Invert
// only when the trade object is the local currency or the inverse pair.
// The ledger's explicit "proxy long/short" override bypasses this inference.
const LOCAL_FX: Record<string, RegExp> = {
  JPY: /^(?:jpy|(?:japanese )?yen)\b/,
  KRW: /^(?:krw|(?:(?:south )?korean )?won)\b/,
  INR: /^(?:inr|(?:indian )?rupees?)\b/,
  TWD: /^(?:twd|(?:new )?taiwan(?:ese)? dollars?)\b/,
  IDR: /^(?:idr|(?:indonesian )?rupiah)\b/,
  SGD: /^(?:sgd|singapore dollars?)\b/,
  CAD: /^(?:cad|canadian dollars?|loonie)\b/,
  CHF: /^(?:chf|swiss francs?|swissie)\b/,
  CNH: /^(?:cnh|(?:offshore |chinese )?(?:yuan|renminbi|rmb))\b/,
};

function isLocalCurrency(object: string, proxy?: string | null): boolean {
  const code = proxy?.trim().toUpperCase().match(/^([A-Z]{3})=X$/)?.[1];
  if (!code || !LOCAL_FX[code]) return false;
  const asset = object.replace(/^the\s+/, '').replace(/\s+/g, ' ');
  const inverse = asset.startsWith(code.toLowerCase() + 'usd') && /^[a-z]{6}\b/.test(asset);
  const local = asset.match(LOCAL_FX[code]);
  if (!local && !inverse) return false;
  let tail = asset.slice(inverse ? 6 : local![0].length).trimStart();
  // A literal proxy and an unrelated cross have their own side. Allow
  // both "JPY/USD" and two-sided notation such as "JPY / short USD".
  if (!inverse && tail.startsWith('=')) return false;
  if (tail.startsWith('/')) {
    const usd = tail.match(/^\/\s*(?:(?:long|short|buy|sell)\s+)?usd\b/);
    if (!usd) return false;
    tail = tail.slice(usd[0].length).trimStart();
  }
  // A put on the currency benefits from a rising USD/CCY quote. Avoid
  // treating a currency qualifier on a rates trade as the trade itself.
  return !/^(?:\d+[- ]?(?:y(?:ear|r)?s?|m(?:onth)?s?|w(?:eek)?s?|d(?:ay)?s?)\s+)?(?:puts?|rates?|yields?|bonds?|swaps?|ois)\b/.test(tail);
}

export function ideaDirection(idea: string, proxy?: string | null): number | null {
  const s = idea.toLowerCase();
  const m = s.match(/\b(long|short|buy|sell|receive|pay|steepener|flattener|widener|tightener)\b/);
  if (!m) return null;
  let dir = ['long', 'buy', 'receive', 'steepener', 'widener'].includes(m[1]) ? 1 : -1;
  // A bond position priced on a single yield index moves opposite to the yield.
  // A14 TS-10: only a yield named as the thing traded ("long 10y yield", "short the yield") keeps the sign;
  // "buy 10Y Treasuries as the yield falls" is a bond position. Curve words anywhere keep it, as before.
  // A16 TS10: 'u.s.' is the same object word as 'us' (its dots ended the word list, so the yield was missed).
  const object = s.slice((m.index ?? 0) + m[0].length).trimStart().replace(/\bu\.s\.(?=\s)/g, 'us');
  if (['long', 'short', 'buy', 'sell'].includes(m[1]) && isLocalCurrency(object, proxy)) dir = -dir;
  const explicitYield = /^(?:the\s+)?(?:(?:us|ust|treasury|bond|\d+[- ]?(?:year|yr|y)s?)\s+)*yields?\b/.test(object);
  if (proxy && YIELD_PROXY.test(proxy.trim()) && !/steepener|flattener|widener|tightener/.test(s) && !explicitYield) dir = -dir;
  return dir;
}

function verdictParts(v: string): { verdict: string; fail_code: string | null; covered_by: string | null; reason: string | null } {
  const s = v.trim();
  let m = s.match(/^covered by\s+(P\d+)\s*:?\s*(.*)$/i);
  if (m) return { verdict: 'covered', fail_code: null, covered_by: m[1].toUpperCase(), reason: m[2] || null };
  m = s.match(/^not carded\s*\(([a-z])\)\s*:?\s*(.*)$/i);
  if (m) return { verdict: 'not carded', fail_code: m[1].toLowerCase(), covered_by: null, reason: m[2] || null };
  m = s.match(/^(?:carded(?:\s+as)?\s+)?(P\d+)\b\s*:?\s*(.*)$/i);
  if (m) return { verdict: 'carded', fail_code: null, covered_by: m[1].toUpperCase(), reason: m[2] || null };
  return { verdict: s.split(/[:(]/)[0].trim().toLowerCase(), fail_code: null, covered_by: null, reason: s };
}

// Ledger form: "- 2026-10-05 · T · idea → not carded (c) · proxy X · rr 1.91 · p 40% · p0 34% · ev +0.16R · reason"
export function parseLedgerT(line: string, model: Model, seq: number): Tested | null {
  const m = line.match(/^-?\s*(\d{4}-\d{2}-\d{2})\s*·\s*T\s*·\s*(.*)$/);
  if (!m) return null;
  // The verdict arrow is the one followed by a verdict; an arrow inside the idea ("rate 2%→3%") is text
  // (14 Dec 2026, scorer item 11: such a row was split there and stored with a fragment as its verdict). A line with
  // no arrow at all is a note in the ledger ("stale-REF note: ..."), not a tested idea, and is not stored.
  const va = m[2].search(/→\s*(?:covered by|not carded|carded|P\d+\b)/i);
  const ai = va >= 0 ? va : m[2].indexOf('→');
  if (ai < 0) return null;
  const idea = m[2].slice(0, ai);
  const rest = ai < 0 ? '' : m[2].slice(ai + 1).trim();
  const f = rest.split(/\s+·\s+/);
  const kv: Record<string, string> = {};
  const free: string[] = [];
  for (const tok of f.slice(1)) {
    const k = tok.match(/^(proxy|rr|p|p0|ev)\s+(.*)$/i);
    if (k) kv[k[1].toLowerCase()] = k[2].trim(); else free.push(tok);
  }
  const vp = verdictParts(f[0] ?? '');
  const reason = [vp.reason, ...free].filter(Boolean).join(' · ') || null;
  // The ledger can state the side on the proxy itself ("proxy long INR=X" for a short-rupee idea): that side is
  // the direction on the symbol, and the word is not part of it (27 Nov 2026: such rows were never priced).
  // "several" names no single symbol.
  const pm = (kv.proxy ?? '').match(/^(long|short)\s+(\S.*)$/i);
  const proxy0 = pm ? pm[2].trim() : kv.proxy;
  const proxy = proxy0 && !/^(none|-|several)$/i.test(proxy0) ? proxy0 : null;
  const direction = pm && proxy ? (pm[1].toLowerCase() === 'long' ? 1 : -1) : ideaDirection(idea, proxy);
  return {
    model, d: m[1], seq, idea: idea.trim(), proxy, direction,
    verdict: vp.verdict, fail_code: vp.fail_code, covered_by: vp.covered_by,
    rr: num(kv.rr), p: num(kv.p), p0: num(kv.p0), ev: num(kv.ev), reason, source: 'ledger',
  };
}

// Email form: "Long gold/silver ratio (...) · GCZ26.CMX/SIZ26.CMX · r/r 1.91 · p 40% vs 34% · EV +0.16R → not carded (c): reason"
export function parseEmailTested(tradeBlockHtml: string, model: Model, d: string): Tested[] {
  const text = stripTags(tradeBlockHtml);
  const out: Tested[] = [];
  let seq = 0;
  for (const raw of text.split('\n')) {
    const line = raw.trim().replace(/\s*(?:·\s*)?\+\s*\d+\s+more tested\b.*$/i, '');
    if (!line.includes('→') || /^(P\d+|CLOSED|CHANGES|REVIEWS?)\b/i.test(line)) continue;
    const vm = line.match(/^(.*?)\s*→\s*((?:covered by|not carded|carded|P\d+\b)[\s\S]*)$/i)
      ?? (/\br\/r\b/i.test(line) ? line.match(/^(.*?)\s*→\s*([\s\S]*)$/) : null);
    if (!vm) continue;
    const left = vm[1].replace(/\s*·\s*$/, ''), right = vm[2];
    const f = left.split(/\s+·\s+/);
    const idea = f[0].trim();
    if (!idea || /^(TESTED|NEW)\b/i.test(idea)) continue;
    let proxy: string | null = null, rr: number | null = null, p: number | null = null, p0: number | null = null, ev: number | null = null;
    for (const tok of f.slice(1)) {
      let k: RegExpMatchArray | null;
      if ((k = tok.match(/^r\/r\s+(.*)$/i))) rr = num(k[1]);
      else if ((k = tok.match(/^p\s+([\d.]+)%\s*vs\s*([\d.]+)%/i))) { p = num(k[1]); p0 = num(k[2]); }
      else if ((k = tok.match(/^EV\s+(.*)$/i))) ev = num(k[1]);
      else if (!proxy && /^[\^A-Z0-9=.\-\/]+$/.test(tok.trim()) && /[A-Z]/.test(tok)) proxy = tok.trim();
    }
    const vp = verdictParts(right ?? '');
    out.push({
      model, d, seq: seq++, idea, proxy, direction: ideaDirection(idea, proxy), verdict: vp.verdict,
      fail_code: vp.fail_code, covered_by: vp.covered_by, rr, p, p0, ev, reason: vp.reason, source: 'email',
    });
  }
  return out;
}

// ---------- trade book doc ----------

export interface Trade {
  model: Model; pid: string; title: string; status: string; meta: Record<string, string>;
  asset_class: string | null; direction: number | null; tclass: string | null; proxy: string | null;
  opened: string | null; filled: string | null; closed: string | null;
  ref: number | null; entry: number | null; stop: number | null; target: number | null;
  rr: number | null; p: number | null; p0: number | null; ev: number | null;
  result_r: number | null; exit_reason: string | null; review: string | null;
  thesis: string | null; invalidation: string | null; structure: string | null;
}
export interface Mark { model: Model; pid: string; d: string; mark: number | null; chg: string | null; r: number | null; note: string | null; }
export interface LogLine { model: Model; d: string; seq: number; ref: string; text: string; }
export interface TradeBook { model: Model; updated: string | null; scorecard: string | null; rules: string | null; trades: Trade[]; marks: Mark[]; log: LogLine[]; tested: Tested[]; }

export function unescapeDoc(s: string): string {
  return s.replace(/\\([\\`*_{}\[\]()#+\-.!&<>|~=])/g, '$1').replace(/\r/g, '');
}

const META_KEYS = new Set(['opened', 'filled', 'closed', 'class', 'boundary', 'proxy', 'expires', 'ref', 'entry', 'stop', 'target', 'horizon', 'review', 'rr', 'p', 'p0', 'ev', 'pgate', 'factor', 'linked', 'conviction', 'crowd', 'priced', 'result', 'exit',
  // R01 convexity cards, appended after exit
  'struct', 'strike', 'cut', 'pay', 'vol', 'carry', 'p0fill',
  // R17: the card's planned risk, |REF - stop| when it was written; one R for the life of the card
  'risk',
  // R21: direction x trend-monitor ensemble at open (two decimals, or "-" when the proxy has no monitor asset); stored once
  // dash-ingest is re-pinned past this commit
  'trend',
  // R22: the market pack's credit state and Fed-cycle stage when the card was written
  'credit', 'cycle']);

function dateOnly(s: string | undefined): string | null {
  const m = (s ?? '').match(/\d{4}-\d{2}-\d{2}/);
  return m ? m[0] : null;
}

export function parseTradeBook(docText: string): TradeBook {
  const text = unescapeDoc(docText);
  const model = modelFromText(text.slice(0, 300)) ?? 'opus';
  const lines = text.split('\n').map((l) => l.trim()).filter(Boolean);
  const updated = (text.match(/Last updated:\s*([^·\n]+)/) || [])[1]?.trim() ?? null;
  const scorecard = (lines.find((l) => l.startsWith('SCORECARD:')) ?? '').replace(/^SCORECARD:\s*/, '') || null;
  const rules = (lines.find((l) => l.startsWith('RULES')) ?? '') || null;
  const trades: Trade[] = [];
  const marks: Mark[] = [];
  const log: LogLine[] = [];
  const tested: Tested[] = [];
  let section: 'pre' | 'trades' | 'log' = 'pre';
  let cur: Trade | null = null;
  let logSeq = 0, tSeq = 0;
  for (const l of lines) {
    if (/^SECTION TRADES/.test(l)) { section = 'trades'; continue; }
    if (/^SECTION LOG/.test(l)) { section = 'log'; cur = null; continue; }
    if (section === 'trades') {
      const h = l.match(/^##\s*(P\d+)\s*[—–-]\s*(.*)$/);
      if (h) {
        cur = {
          model, pid: h[1], title: h[2].trim(), status: '', meta: {}, asset_class: null, direction: null, tclass: null,
          proxy: null, opened: null, filled: null, closed: null, ref: null, entry: null, stop: null, target: null,
          rr: null, p: null, p0: null, ev: null, result_r: null, exit_reason: null, review: null,
          thesis: null, invalidation: null, structure: null,
        };
        trades.push(cur);
        continue;
      }
      if (!cur) continue;
      if (l.startsWith('META:')) {
        const toks = l.slice(5).split(/\s+·\s+/).map((t) => t.trim());
        cur.status = toks[0];
        const free: string[] = [];
        // The card's size (R31 item 3 "META size", R45: 1 at full edge, 0.5 at a thin edge or under the book brake),
        // as a number under meta.size; null when the card prints none. Every stored R stays per unit: nothing reads
        // this yet (9 Dec 2026 review; the token used to be dropped).
        (cur.meta as Record<string, unknown>).size = null;
        for (const t of toks.slice(1)) {
          const sp = t.indexOf(' ');
          const k = sp > 0 ? t.slice(0, sp) : t;
          if (k === 'size') {
            const v = sp > 0 ? t.slice(sp + 1).trim().match(/^(\d+(?:\.\d+)?)\s*R?(?![\w.%])/i) : null;
            const n = v ? Number(v[1]) : NaN;
            if (Number.isFinite(n) && n > 0) (cur.meta as Record<string, unknown>).size = n;
            continue;
          }
          if (META_KEYS.has(k) && sp > 0) cur.meta[k] = t.slice(sp + 1).trim();
          else free.push(t);
        }
        for (const t of free) {
          if (t === 'long' || t === 'short') cur.direction = t === 'long' ? 1 : -1;
          else if (!cur.asset_class) cur.asset_class = t;
        }
        const g = cur.meta;
        cur.tclass = g.class ?? null; cur.proxy = g.proxy ?? null;
        cur.opened = g.opened ?? null; cur.filled = g.filled && g.filled !== '-' ? g.filled : null; cur.closed = g.closed && g.closed !== '-' ? g.closed : null;
        cur.ref = num(g.ref); cur.entry = num(g.entry); cur.stop = num(g.stop); cur.target = num(g.target);
        cur.rr = num(g.rr); cur.p = num(g.p); cur.p0 = num(g.p0); cur.ev = num(g.ev);
        cur.result_r = g.result && g.result !== '-' ? num(g.result) : null;
        cur.exit_reason = g.exit && g.exit !== '-' ? g.exit : null;
        cur.review = g.review && g.review !== '-' ? g.review : null;
        continue;
      }
      if (l.startsWith('THESIS:')) { cur.thesis = l.slice(7).trim(); continue; }
      if (l.startsWith('INVALIDATION:')) { cur.invalidation = l.slice(13).trim(); continue; }
      if (l.startsWith('STRUCTURE:')) { cur.structure = l.slice(10).trim(); continue; }
      // R18: the terms of the card's option twin, kept whole under meta.twin; dash-mark prices and scores it.
      // Ingest merges meta, so the line survives the block's compression on the day the card closes.
      if (/^TWIN:/i.test(l)) { const tw = l.slice(5).trim(); if (tw && !/^(none\b|n\/a\b|-)/i.test(tw)) cur.meta.twin = tw; continue; }
      const mk = l.match(/^-\s*(\d{4}-\d{2}-\d{2})\s*·\s*mark\s+([^·]+?)\s*·\s*(.*)$/);
      if (mk) {
        const rest = mk[3].split(/\s+·\s+/);
        const rTok = rest.find((t) => /[+\-−]?\d+(\.\d+)?R$/.test(t));
        const chg = rest[0] && !/R$/.test(rest[0]) ? rest[0] : null;
        const note = rest.filter((t) => t !== rTok && t !== chg && !/^(held|left)\s+\d+$/.test(t)).join(' · ') || null;
        marks.push({ model, pid: cur.pid, d: mk[1], mark: num(mk[2]), chg, r: rTok ? num(rTok) : null, note });
      }
      continue;
    }
    if (section === 'log') {
      const t = parseLedgerT(l, model, tSeq);
      if (t) { tested.push(t); tSeq++; continue; }
      const m = l.match(/^-\s*(\d{4}-\d{2}-\d{2})\s*·\s*(P\d+)\s*·\s*(.*)$/);
      if (m) log.push({ model, d: m[1], seq: logSeq++, ref: m[2], text: m[3] });
    }
  }
  // Fill-time fallbacks so a trade always shows its planned levels.
  for (const t of trades) {
    if (!t.opened) { const l = log.find((x) => x.ref === t.pid && /opened/.test(x.text)); if (l) t.opened = l.d; }
    t.opened = t.opened ? (dateOnly(t.opened) ?? t.opened) : null;
  }
  // Number tested lines within each date.
  const perDay: Record<string, number> = {};
  for (const t of tested) { perDay[t.d] = perDay[t.d] ?? 0; t.seq = perDay[t.d]++; }
  return { model, updated, scorecard, rules, trades, marks, log, tested };
}

// EDGE-014: whether a trade book's 'Last updated' is strictly older than the stored one (unknown dates never are).
export function isOlderBook(incoming: string | null, stored: string | null | undefined): boolean {
  const key = (s: string | null | undefined) => (s ?? '').match(/(\d{4}-\d{2}-\d{2})(?:\s+(\d{1,2}):(\d{2}))?/);
  const a = key(incoming), b = key(stored);
  // A16 EDGE-04: an undated snapshot never replaces a dated book (it is kept raw only); with no dated book stored
  // it may establish one.
  if (!a) return b != null;
  if (!b) return false;
  const norm = (m: RegExpMatchArray) => `${m[1]} ${(m[2] ?? '00').padStart(2, '0')}:${m[3] ?? '00'}`;
  return norm(a) < norm(b);
}
