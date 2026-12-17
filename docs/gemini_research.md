# Gemini research desk (trial, 17-24 Dec 2026)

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

Each Doc: HEADLINE, PRIOR RESEARCH (his 28 Nov rule), 5-8 FINDINGS (evidence with URL and as-of, vs consensus/priced,
implication, candidate expression, invalidation, confidence, NEW/KNOWN), WHAT THE DESK MAY BE MISSING, QUESTIONS TO
TEST (for the Codex daily batch, which does the testing; Gemini does no backtests).

## Boundaries (no duplication)
- Not covered here: GFEED (flows, country data, crowd, CB watch, week ahead), GAID (analogs, scenarios, red team,
  intraday), GFEED AI, the "Scan FX and macro research" paper/code scout, Claude sweeps (Asia, papers, angle, Exa).
- Codex daily batch (Dnn) does the quantitative scans and tests; GRES QUESTIONS TO TEST are candidate Dnn topics.

## Readers
- Input bundle section 1 READ LIST lists the newest two Docs as optional reading (trial). No rule wires them into a
  Takeaways during the trial (owner's principle: wired in only once useful).

## Review, Thu 24 Dec 2026
Score the 14 Docs: delivered on time, findings with real URLs (sample-check), NEW share, any finding that would have
changed a card or theme. Keep (and propose a rule) or pause.
