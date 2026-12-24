# Gemini research desk (trial 17-24 Dec 2026, kept)

Owner's ask, 17 Dec 2026 (thread "Give Gemini daily macro research work"): use the large Gemini Ultra allowance for
daily macro research the desk does not cover yet, with as little Claude usage as possible, and judge after about a
week whether it is worth keeping.

## Tasks (Gemini app scheduled tasks, gemini.google.com/scheduled, his Google account)

| Gemini task | Code | Starts (SGT) | Output |
|---|---|---|---|
| GRES top-down macro research | TOPDOWN | 02:00 daily | new Doc `gres_topdown_<yyyymmdd>` |
| GRES bottom-up component research | BOTTOMUP | 03:00 daily | new Doc `gres_bottomup_<yyyymmdd>` |

Drive folder "Gemini research desk" `1Szoy9ZOd4RurY0Wwp-ZGfps8ACeUFwgw`. One new Doc per run, so the folder is the
archive for the review. Plans: `scripts/gemini_research/built/*.txt`, assembled by
`python3 -I scripts/gemini_research/build.py` from `prompt_*.txt` + `common.txt`; the plan in the page was checked
identical to the built file before Create (created from the Claude desktop built-in browser, no Mac visit).

## Topic rotation (by SGT weekday)

| Day | Top-down (TD) | Bottom-up (BU) |
|---|---|---|
| Mon | TD1 dollar liquidity and funding plumbing | BU1 US inflation components |
| Tue | TD2 China macro engine | BU2 US labour and consumer components |
| Wed | TD3 Japan structure (BoJ, JGB holders, MoF, outflows) | BU3 Asia export engine (Korea, Taiwan, memory prices) |
| Thu | TD4 fiscal and sovereign supply | BU4 corporate read-through (bellwether calls, guidance) |
| Fri | TD5 trade, policy and geopolitics | BU5 housing and credit components |
| Sat | TD6 commodity balances | BU6 Europe and UK components |
| Sun | TD7 global cycle and regime map | BU7 EM Asia and Australia domestic |

Each Doc: HEADLINE, PRIOR RESEARCH (his 28 Nov rule), 3-8 FINDINGS (evidence with URL and as-of, vs consensus/priced,
why it matters, what would change it, confidence, NEW/ADDS DETAIL/KNOWN), WHAT THE DESK MAY BE MISSING, QUESTIONS TO
TEST (for the Codex daily batch, which does the testing; Gemini does no backtests).

## Boundaries (no duplication)
- Not covered here: GFEED (flows, country data, crowd, CB watch, week ahead), GAID (analogs, scenarios, red team,
  intraday), GFEED AI, the "Scan FX and macro research" paper/code scout, Claude sweeps (Asia, papers, angle, Exa).
- Codex daily batch (Dnn) does the quantitative scans and tests; GRES QUESTIONS TO TEST are candidate Dnn topics.

## Readers
- Input bundle section 1 READ LIST lists the newest two Docs as optional reading. No rule wires them into an
  edition.

## Review, Thu 24 Dec 2026: kept, with fixes (owner's card yes, 10:52 SGT)
All 14 scheduled Docs landed between 02:04 and 03:33 SGT. 5 of 15 were read in full; 7 sources opened and compared, all
matched (one small overstatement), 3 would not open. Several component findings appear in none of the desk's own editions
or feeds of 17 to 24 Dec; the big headlines overlapped.
Changes to both prompts, first used Fri 25 Dec:
- Information only: no trade expression, lean or invalidation level (STATUS item 134).
- Official source first; a number from a news report or aggregator is marked SECONDARY.
- Before writing, each run reads the newest `inbox_sweep_latest`, `brief_state_current` and its own last Doc on the topic,
  and leaves out what they already say. NEW now needs a reason; ADDS DETAIL is the middle label.
- Every deadline it names is checked for a change on the day.
- 3 to 8 findings instead of 5 to 8.
