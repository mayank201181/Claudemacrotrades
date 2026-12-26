// Which tab and which copy a digest email belongs to, from its subject alone (made-up subjects).
// Run: npx -y tsx --test supabase/functions/_shared/feeds.test.ts
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { feedFamily, feedSource, feedDate, parseFeed } from './feeds.ts';

test('each copy of a digest gets its own source', () => {
  assert.equal(feedSource('YouTube Digest [Fable 5.2] — 2026-11-11: Macro (40 items)'), 'fable');
  assert.equal(feedSource('Podcast Digest [Opus 5.5] — 2026-11-11: 12 new episodes'), 'opus');
  assert.equal(feedSource('YouTube Digest [Gemini] — 2026-11-11: Macro (50 items)'), 'gemini');
  assert.equal(feedSource('Podcast Digest [Argon] — 2026-10-13: 9 episodes'), 'gemini');
  assert.equal(feedSource('[Gemini] Email Digest — 11 Nov 2026'), 'gemini');
  assert.equal(feedSource('ChatGPT Work — Podcast Digest — 2026-11-11: 10 new episodes'), 'chatgpt');
  assert.equal(feedSource('ChatGPT Work — GROK FULL CONSOLIDATED — 11 Nov 2026 | 9 complete digests'), 'chatgpt');
  assert.equal(feedSource('Grok Bot — GROK FULL CONSOLIDATED — 11 Nov 2026 | inline copy'), 'grokbot');
  assert.equal(feedSource('GROK CROWDING CHECK — 11 Nov 2026'), 'crowding');
  assert.equal(feedSource('YouTube Digest — 2026-09-20: Macro'), 'claude');
});

test('family and date come from the subject; the Fable/Opus takeaways and alert stubs are not feeds', () => {
  assert.equal(feedFamily('YouTube Digest [Gemini] — 2026-11-11: Macro'), 'youtube');
  assert.equal(feedFamily('ChatGPT Work — Podcast Digest — 2026-11-11: 10 new episodes'), 'podcast');
  assert.equal(feedFamily('GROK CROWDING CHECK — 11 Nov 2026'), 'grok');
  assert.equal(feedFamily('ChatGPT Work — Email Digest — 11 Nov 2026: 140 emails'), 'substack');
  assert.equal(feedFamily('Email Digest — source alert'), null);
  assert.equal(feedFamily('WATCHDOG — 1 missed: Daily Podcast Digest [Opus] — 2026-12-19'), null);
  assert.equal(feedFamily('SAMPLE new layout (not ingested): YouTube Digest [Opus 5.5] — 2026-12-19'), null);
  assert.equal(feedFamily('Re: Podcast Digest [Opus 5.5] — 2026-12-19: 6 new episodes'), null);
  assert.equal(feedFamily('Podcast Digest [Opus 5.5] — 2026-12-19: 6 new episodes'), 'podcast');
  assert.equal(feedFamily('MACRO TAKEAWAYS [Gemini] — Wed 11 Nov 2026'), 'takeaways'); // since 28 Nov 2026
  assert.equal(feedFamily('MACRO TAKEAWAYS [Fable 5.2] — Wed 11 Nov 2026'), null);
  assert.equal(feedDate('GROK CROWDING CHECK — 11 Nov 2026'), '2026-11-11');
  assert.equal(feedDate('YouTube Digest [Gemini] — 2026-11-11: Macro'), '2026-11-11');
});

test('intraday top lists are their own intraday feed family with their own sources', () => {
  const ldn = 'MACRO TOP LIST [PRE-LONDON 13:00 SGT] Wed 16 Dec 2026';
  const ny = 'MACRO TOP LIST [PRE-NEW YORK 19:00 SGT] Wed 16 Dec 2026';
  assert.equal(feedFamily(ldn), 'intraday');
  assert.equal(feedFamily(ny), 'intraday');
  assert.equal(feedSource(ldn), 'prelondon');
  assert.equal(feedSource(ny), 'preny');
  assert.equal(feedDate(ldn), '2026-12-16');
  assert.equal(feedFamily('MACRO TOP LIST [11:00 SGT] Wed 16 Dec'), null);
});

test('deep dives are their own family, dated by the SGT send day, not the event named in the subject', () => {
  const s = 'DEEP DIVE — BoE Thu 17 Dec: hold underpriced, long EURGBP via a call spread [Opus 5.5]';
  assert.equal(feedFamily(s), 'deepdive');
  assert.equal(feedSource(s), 'opus');
  assert.equal(feedFamily('Re: DEEP DIVE — BoE'), null);
  const f = parseFeed({ id: 'x1', subject: s, date: '2026-12-14T15:42:59Z',
    htmlBody: '<p>Answer first</p><h2>ANSWER</h2><p><b>Lean</b> hold</p><h2>CALL LOG</h2><table><tr><td>EURGBP</td><td>OPEN</td></tr></table>' });
  assert.equal(f?.family, 'deepdive');
  assert.equal(f?.d, '2026-12-14'); // 23:42 SGT on the 14th
  assert.deepEqual(f?.sections.map((x) => x.title), ['ANSWER', 'CALL LOG']);
  assert.equal(parseFeed({ id: 'x2', subject: s, date: '2026-12-16T16:30:00Z', htmlBody: '<p>x</p>' })?.d, '2026-12-17');
});

test("Grok's daytime mails are their own owner-only family, dated by the SGT send day (made-up text)", () => {
  const src: Record<string, string> = {
    'GROK FINDS · Fri 25 Dec 17:58 SGT · 4 items': 'finds',
    'GROK FINDS · DATA APAC · Fri 25 Dec 17:41 SGT · 4 items': 'data_apac',
    'GROK FINDS · DATA EMEA · Thu 24 Dec 23:42 SGT · 3 items': 'data_emea',
    'DESK INPUT — Grok Asia colour — 25 Dec 2026 16:46 SGT · 3 new': 'asia_colour',
    'DESK INPUT — Grok bank calls — 25 Dec 2026 05:40 SGT · 0 new': 'bank_calls',
    'DESK INPUT — Grok missed — 25 Dec 2026 · 6 gaps': 'missed',
    'DESK INPUT — Grok policy posts — 25 Dec 2026': 'policy_posts',
    'VIRAL FINTWIT · Commodities · Sat 26 Dec 17:19 SGT · 3 posts': 'viral',
    'GROK SOMETHING NEW · Fri 25 Dec': 'other',
  };
  for (const [s, want] of Object.entries(src)) { assert.equal(feedFamily(s), 'groklive', s); assert.equal(feedSource(s), want, s); }
  for (const s of ['Re: VIRAL FINTWIT · FX', 'DESK INPUT — Grok bank calls — 24 Dec 2026 20:42 SGT · 1 new TEST', 'Re: GROK FINDS · Fri 25 Dec', 'DESK INPUT — Gemini central banks', 'Re: [a/b] Grok tab (PR #1)', "STATUS: Grok's sweeps"]) assert.equal(feedFamily(s), null, s);
  assert.equal(feedFamily('Grok Bot — GROK FULL CONSOLIDATED — 25 Dec 2026'), 'grok');
  const f = parseFeed({ id: 'g1', subject: 'GROK FINDS · Thu 24 Dec 23:59 SGT · 1 items', date: '2026-12-24T16:01:00Z',
    htmlBody: '<div style="color:#111"><h2 style="color:#111">Head</h2><ul><li style="color:#111">Up 2% <a href="https://x.com/a/status/1">@a</a><script>x()</script></li></ul></div>' });
  assert.equal(f?.d, '2026-12-25');
  assert.equal(f?.sections.length, 1);
  assert.equal(f?.sections[0].html, '<p><h3>Head</h3><ul><li>Up 2% <a href="https://x.com/a/status/1" target="_blank" rel="noopener noreferrer">@a</a></li></ul></p>');
});

test('a plain-text Grok sweep becomes paragraphs with short links, however Gmail hands it over', () => {
  const text = 'JAPAN\n\n1. [NEW] Tax & bonds <5% up.\nPosted: 10:55 SGT, @abc, https://x.com/abc/status/12\nNote: (https://www.mof.go.jp/a_(b).html).\n\nEnd.';
  const viaGmail = text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/https:\S+?(?=\)\.\n|\n)/g, (u) => `<a href="${u}">${u}</a>`).replace(/\n/g, '<br>\r\n');
  const out = [text, viaGmail].map((htmlBody) => parseFeed({ id: 'g2', subject: 'DESK INPUT — Grok Asia colour — 25 Dec 2026', date: '2026-12-25T08:46:07Z', htmlBody })!.sections[0].html);
  const link = (u: string, t: string) => `<a href="${u}" target="_blank" rel="noopener noreferrer">${t}</a>`;
  for (const h of out) {
    assert.match(h, /^<p><b>JAPAN<\/b><\/p><p><b>1\. \[NEW\] Tax &amp; bonds &lt;5% up\.<\/b><br>Posted: 10:55 SGT, @abc, /);
    assert.ok(h.includes(link('https://x.com/abc/status/12', '@abc')), h);
    assert.ok(h.includes(link('https://www.mof.go.jp/a_(b).html', 'mof.go.jp')), h);
    assert.match(h, /<p>End\.<\/p>$/);
  }
});
