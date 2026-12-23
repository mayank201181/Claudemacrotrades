# Closes snapshot: the desk's one set of closes

Owner's yes, 14 Dec 2026 (thread "Streamline Takeaways data collection", step 1 of the input duplication audit,
STATUS Open items 69). Before this, about 18 jobs fetched the same daily closes from different sources and cut-off
times (repo scripts, Pipeline Neon, the Gemini Marker, the Gemini digests' tape steps, the Gemini USD pulses, the
Takeaways' own web searches), which is where most level errors in the five editions came from.

## What it is

`scripts/closes/closes.py` imports the market pack (`scripts/marketpack/marketpack.py`) and runs its section A (60
markets: FX at 17:00 New York from Yahoo hourly bars, futures on the named contract, completed sessions only), the
pack's independent 5-day self-check, and section K (US Treasury curve and real yields, policy rates in force,
releases OUT/DUE). It writes `closes_latest.txt`: a header, HOW TO USE, the CLOSES table (label | close | session |
close time | prior | prior session | 1d | basis | source | check | notes), NOT IN THIS FILE, NORMAL DAY (since 24 Dec 2026: the average absolute
1-day move of each market over its last 20 sessions, read by the Gemini daytime sweeps), self-check lines, section
K verbatim, and the same rows as one JSON line. About 35 KB, about 60 s.

A row is not citable when its check is MISMATCH (a self-check failure, or a STALE note: section A flagged the last session as older than expected), or its notes say PROXY (bars from a fallback symbol, e.g. SSE
Composite for CSI300) or WEEKEND SESSION DATE. Continuous futures with no identified contract say so.

Because it is the market pack's own code, `closes_latest` and `market_pack_latest` can never disagree on a close.

## Who runs it

The feeder thread ("Run morning data feeders", Haiku), through `feeder.py closes`, daily at 06:04 SGT (after the
17:00 New York FX close at 06:00 SGT in winter, before the 06:10 SGT Gemini Marker). It uploads Drive
`closes_latest` (folder `1LLeuELL8CLpWmtcywt2DiCpJVopNgyqm`, new file daily; readers take the newest). Project copy:
`/mnt/project-files/closes/closes.py` (keep identical to the repo).

## Readers (side by side to 21 Dec 2026, then their own fetch stops)

Gemini Book & Tape Marker, Gemini Carbon and Neon, Gemini YouTube and Podcast digests (tape step), Gemini morning
and NY USD pulses, Pipeline Neon. During the week each compares its own fetch and logs `CLOSES DIFF`; the file's
number is the one printed. Fable and Opus already take section A from the market pack.

Test: `python3 -I scripts/closes/test_closes.py` (offline). Live: `python3 -I scripts/closes/closes.py --out /tmp/c`.
