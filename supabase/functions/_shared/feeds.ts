// Parsers for the companion digests shown on the YouTube / Podcast / Grok / Substack tabs.
// Each email is kept as its own sections (sanitised HTML), so format changes in the
// digests never break the page. The Substack tab is the newsletter part of the Email
// Digest only: personal, admin, trash and spam sections are dropped here, before storage.
import { sanitize, stripTags, decodeEntities, digestDate, scrubPersonal, privacy } from './parse.ts';
import { cleanText } from './gemini.ts';

export type Family = 'youtube' | 'podcast' | 'grok' | 'substack' | 'takeaways' | 'intraday' | 'deepdive';
export interface FeedSection { title: string; html: string; }
export interface Feed {
  family: Family; source: string; d: string; gmail_id: string; subject: string; sent_at: string;
  intro: string; sections: FeedSection[]; stances: string | null;
}

export function feedFamily(subject: string): Family | null {
  // Alert and status emails that name a digest are never the digest (19 Dec 2026: a 12:45 SGT "WATCHDOG — 1 missed:
  // Daily Podcast Digest [Opus] — 2026-12-19" filled the Opus Podcast slot). Every digest subject starts with its own
  // name or a sender tag, so a leading alert word, or a "Re:"/"Fwd:", is enough to drop it.
  if (NOT_A_DIGEST.test(subject)) return null;
  // The Gemini Takeaways editions are kept whole like a feed; the Fable and Opus ones are parsed as digests (parse.ts).
  if (/^MACRO TAKEAWAYS/i.test(subject)) return /^MACRO TAKEAWAYS \[(Gemini|Pipeline)/i.test(subject) ? 'takeaways' : null;
  // Neon run wholly on Google Antigravity (owner's ask, 24 Dec 2026): a fourth Gemini edition beside the three, never the book.
  // The hybrids (25 Dec 2026): Antigravity or Gemini reads everything, then Neon or Opus writes the page from the notes.
  if (/^ANTIGRAVITY THEMES \[(?:Neon|Neon writes|Opus writes)\]/i.test(subject)) return 'takeaways';
  if (/^GEMINI THEMES \[Opus writes\]/i.test(subject)) return 'takeaways';
  // The intraday top lists (16 Dec 2026, his ask): Pre-London 13:00 and Pre-New York 19:00 SGT, Themes > Pre-London / Pre-NY.
  // Own family 'intraday' (migration 045) so the share RPCs, which serve only grok and takeaways, never return them.
  if (/^MACRO TOP LIST \[PRE-(LONDON|NEW YORK)/i.test(subject)) return 'intraday';
  // The Mon/Thu deep dives (17 Dec 2026, his ask): own tab "Deep dives". Own family (migration 046), so no share RPC serves it.
  if (/^DEEP DIVE\b/i.test(subject)) return 'deepdive';
  if (/YouTube Digest/i.test(subject)) return 'youtube';
  if (/Podcast Digest/i.test(subject)) return 'podcast';
  if (/GROK FULL CONSOLIDATED|GROK CROWDING CHECK/i.test(subject)) return 'grok';
  if (/Email Digest/i.test(subject) && !/source alert/i.test(subject)) return 'substack';
  return null;
}

const NOT_A_DIGEST = /^\s*(?:(?:re|fwd?)\s*:|(?:watchdog|alert|status|health|sample|missed|missing|failed|failure|test)\b)/i;

export function feedSource(subject: string): string {
  if (/^MACRO TAKEAWAYS/i.test(subject)) {
    if (/\[Pipeline/i.test(subject)) return 'pipeline_neon';
    if (/\[Neon\]/i.test(subject)) return 'neon';
    if (/\[Carbon\]/i.test(subject)) return 'carbon';
  }
  if (/^ANTIGRAVITY THEMES \[Neon\]/i.test(subject)) return 'antigravity_neon';
  if (/^ANTIGRAVITY THEMES \[Neon writes\]/i.test(subject)) return 'antigravity_neon_writer';
  if (/^ANTIGRAVITY THEMES \[Opus writes\]/i.test(subject)) return 'antigravity_opus_writer';
  if (/^GEMINI THEMES \[Opus writes\]/i.test(subject)) return 'gemini_opus_writer';
  if (/^MACRO TOP LIST \[PRE-LONDON/i.test(subject)) return 'prelondon';
  if (/^MACRO TOP LIST \[PRE-NEW YORK/i.test(subject)) return 'preny';
  if (/GROK CROWDING CHECK/i.test(subject)) return 'crowding'; // Grok Bot weekly routine (docs/grok_crowding_routine.md)
  if (/Grok Bot/i.test(subject)) return 'grokbot'; // console built by Grok Bot instead of ChatGPT (docs/grok_console_routine.md)
  if (/\[Fable[^\]]*\]/i.test(subject)) return 'fable';
  if (/\[Opus[^\]]*\]/i.test(subject)) return 'opus';
  if (/\[(Gemini|Argon)[^\]]*\]/i.test(subject)) return 'gemini'; // stored as 'claude' until 10 Nov 2026 (migration 019 relabels those rows)
  if (/ChatGPT/i.test(subject)) return 'chatgpt';
  return 'claude'; // untagged Claude copies from before the 24 Sep A/B split
}

export function sgtDay(iso: string): string | null {
  const t = Date.parse(iso || '');
  return Number.isFinite(t) ? new Date(t + 8 * 3600e3).toISOString().slice(0, 10) : null;
}

export function feedDate(subject: string): string | null {
  return digestDate(subject);
}

// Newsletter sections of the Email Digest; everything else (action items, family, trash, spam, noise) is personal.
const SUBSTACK_KEEP = /market|research|science|\bai\b|leadership|philosophy|macro/i;
// Personal lines that the digests sometimes fold into the newsletter sections: privacy.drop (see parse.ts).

// Drop every block (paragraph or list item) whose text is personal.
function dropPersonal(html: string): string {
  const blocks = html.replace(/<div\b/gi, '<p').replace(/<\/div>/gi, '</p>').split(/(?<=<\/(?:p|li)>)/i);
  return blocks.filter((b) => !privacy.drop.test(stripTags(b))).join('');
}

function splitSections(body: string): { intro: string; parts: FeedSection[] } {
  // 1) h2-delimited (YouTube, Podcast, Email Digest)
  const h2 = [...body.matchAll(/<h2[^>]*>([\s\S]*?)<\/h2>/gi)];
  if (h2.length) {
    const parts: FeedSection[] = [];
    h2.forEach((m, i) => {
      const end = i + 1 < h2.length ? h2[i + 1].index! : body.length;
      parts.push({ title: stripTags(m[1]), html: body.slice(m.index! + m[0].length, end) });
    });
    return { intro: body.slice(0, h2[0].index!), parts };
  }
  // 2) <section> blocks whose first large-font div is the title (Grok consolidated)
  const secs = [...body.matchAll(/<section\b[^>]*>([\s\S]*?)<\/section>/gi)];
  if (secs.length) {
    const parts = secs.map((s) => {
      const t = s[1].match(/<(div|p|h3|h4)[^>]*font-size:\s*(?:1[6-9]|2\d)px[^>]*>([\s\S]*?)<\/\1>/i);
      const title = t ? stripTags(t[2]) : stripTags(s[1]).slice(0, 60);
      return { title, html: t ? s[1].replace(t[0], '') : s[1] };
    });
    return { intro: body.slice(0, secs[0].index!), parts };
  }
  // 3) numbered bold headings in divs ("1. TRADE BOOK", "2. THE LAST 24H ...": the Gemini Takeaways editions)
  const heads = [...body.matchAll(/<(div|p|td)\b([^>]*)>((?:(?!<\/?(?:div|p|td)\b)[\s\S]){1,400}?)<\/\1>/gi)]
    .filter((m) => /font-weight:\s*(?:700|800|900|bold)/i.test(m[2]) && /^\d{1,2}\.\s+[A-Z]/.test(stripTags(m[3])));
  if (heads.length >= 3) {
    const parts: FeedSection[] = heads.map((m, i) => ({
      title: cleanText(m[3]).trim(),
      html: body.slice(m.index! + m[0].length, i + 1 < heads.length ? heads[i + 1].index! : body.length),
    }));
    return { intro: body.slice(0, heads[0].index!), parts };
  }
  return { intro: '', parts: [{ title: '', html: body }] };
}

export function parseFeed(msg: { id: string; subject: string; date: string; htmlBody?: string; html?: string }): Feed | null {
  const subject = decodeEntities(msg.subject || '');
  const family = feedFamily(subject);
  // A deep dive subject names the event, not the edition ("BoE Thu 17 Dec: ..."), so its day is the send day in SGT.
  const d = family === 'deepdive' ? sgtDay(msg.date) : feedDate(subject);
  if (!family || !d) return null;
  let body = (msg.htmlBody ?? msg.html ?? '').replace(/^[\s\S]*?<body[^>]*>/i, '').replace(/<\/body>[\s\S]*$/i, '');
  // Machine-readable STANCES block (YouTube/Podcast) is kept apart: it feeds the speaker scoreboard.
  let stances: string | null = null;
  body = body.replace(/<pre[^>]*>([\s\S]*?)<\/pre>/gi, (m, inner: string) => {
    if (/STANCES\s+\d{4}-\d{2}-\d{2}/.test(inner)) { stances = stripTags(inner); return ''; }
    return m;
  });
  const { intro, parts } = splitSections(body);
  const f = privacyFilter(family, parts.map((p) => ({ title: p.title, html: sanitize(p.html) })),
    sanitize(intro.replace(/<h1[^>]*>[\s\S]*?<\/h1>/gi, '')));
  let { sections, intro: introHtml } = f;
  // Some layouts put the whole take before the first heading: show it as its own section.
  if (stripTags(introHtml).length > 1500) { sections = [{ title: 'Overview', html: introHtml }, ...sections]; introHtml = ''; }
  return {
    family, source: feedSource(subject), d, gmail_id: msg.id, subject, sent_at: msg.date,
    intro: introHtml, sections, stances,
  };
}

// The privacy pass on already-sanitised sections. It only ever removes content, so running it
// again over stored rows (dash-ingest {kind:'refilter'}) after the terms change is safe.
export function privacyFilter(family: Family, sections: FeedSection[], intro: string): { sections: FeedSection[]; intro: string } {
  const clean = (h: string) => scrubPersonal(family === 'substack' ? dropPersonal(h) : h);
  let out = sections.map((p) => ({ title: p.title, html: clean(p.html) })).filter((p) => stripTags(p.html).length > 0 || p.title);
  // A Takeaways edition's admin block is pipeline housekeeping (feed health, file ids), not market content.
  if (family === 'takeaways') out = out.filter((s) => !/^\d{1,2}\.\s+ADMIN/i.test(s.title));
  let introHtml = clean(intro);
  if (family === 'substack') {
    out = out.filter((s) => SUBSTACK_KEEP.test(s.title) && !/personal|family|action|trash|spam|noise|important check/i.test(s.title));
    introHtml = ''; // the intro line summarises personal to-dos
  }
  return { sections: out, intro: introHtml };
}
