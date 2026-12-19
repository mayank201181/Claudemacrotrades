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
