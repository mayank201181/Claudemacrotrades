# Gemini trade aids (judgment aids, not backtests)

Owner's ask, 4 Dec 2026 (thread "Build historical analog engine and trade aids"): use spare Gemini Ultra capacity for
aids that sharpen judgment on trades already being weighed. Historical analogs were his favourite. Both Takeaways read
the four Docs through R64 (`supabase/rules/R64_trade_aids.sql`, proposed 4 Dec, applies Sun 6 Dec 20:00 SGT). The AI
section is a separate feed (R63, `scripts/ai_insights/`).

## Tasks (Gemini app scheduled tasks, gemini.google.com/scheduled, his Google account)

Created from the Claude desktop built-in browser (no Mac visit). Plans: `scripts/gemini_aids/built/<name>.txt`,
assembled by `python3 -I scripts/gemini_aids/build.py` from `prompt_*.txt` + `common.txt`; the page text was checked
byte-identical (sha256) before each Create. Times are whole hours (Gemini's picker), SGT, approximate.

| Gemini task | Code | Starts | Doc (overwritten in place) | Doc id |
|---|---|---|---|---|
| GAID historical analog engine | ANALOGS | 04:00 | `gaid_analogs_current` | `1gAirgGwTEOjGesMMTkBmUkMIClVGJNbpzlHORM_24EA` |
| GAID event scenario trees | SCENARIOS | 04:00 | `gaid_scenarios_current` | `1zmhYyYXDkTacE_5v14bUQayo6K97v028tyGdEmO3VRU` |
| GAID red team on live cards | REDTEAM | 05:00 | `gaid_redteam_current` | `1RdRR1aFJX3Wj_ocqM55p8Mz9bmR219pkbZoydGaZxzw` |
| GAID intraday refresh Asia close | INTRADAY (-ASIA) | 15:00 | `gaid_intraday_current` | `1jESKJB-xu103DVIG5JhEKkgUhQHn-enm2toRCTpTDyQ` |
| GAID intraday refresh London open | INTRADAY (-LONDON) | 17:00 | same Doc | same |
| GAID intraday refresh NY open | INTRADAY (-NY) | 23:00 | same Doc | same |

Drive folder "Gemini trade aids" `1mJfyA8RCWI_kw-2Dy7Pj9Z9OiZLLn_RF`. An unused placeholder `gaid_ai_current`
(`1XjBXtt43COQNSXvSnlkemO4cIDuiON4WR2TKnUKsZXI`) sits there because the AI feed went to the other thread; threads
cannot trash files, so it stays, written by nobody.

The intraday tasks also email him one short note, subject `INTRADAY REFRESH [Gemini] <slot> <date>`: only the morning
calls that look stale or wrong, plus new setups.

## What each does
- ANALOGS: today's setup (equities first: SPX, NDX, KOSPI, TAIEX, Nikkei; then FX and rates), 2-3 analogs on six
  lenses (price path, macro outcome, cross-asset, policy plus cross-asset, theme/bubble, Asia transmission), each with
  where it does NOT match, match quality 1-5, what happened next at 1/3/6 months, n (tiny when n < 5); a check of
  analog claims in circulation (the Warren Pies type, cherry-picking test); cross-asset contradictions with a candidate
  expression; synthesis with anchoring risk and signposts.
- SCENARIOS: for each tier-1 event in the next 3 days, what is priced vs consensus vs whisper, 3-5 branches summing to
  100% with moves per asset, vol context (reads the public Vol tab `vol-data/brief.json`), best expression per view
  (spot, vanilla, RR, spread, RKO, digital, RV), and the branch the market is least prepared for.
- REDTEAM: for every OPEN/PENDING card in the Fable and Opus `trade_book_current` and the macro sleeve: best case
  against, what changed, crowd and pain, kill list, verdict STRONGER/UNCHANGED/WEAKER/BROKEN, better expression.
- INTRADAY: moves since 07:00 vs normal, what happened, each morning call STILL RIGHT/STALE/LOOKS WRONG, new setups.

## File schema
Line 1 `GAID <CODE> | run_key <CODE>-<yyyymmdd>[-ASIA|-LONDON|-NY] | written <ISO+08:00> | items <n> | unverified <u>`;
line 2 `SOURCES TRIED: ...`; sections `## <NAME>`; last line `END GAID <CODE> <yyyymmdd>`.

## Fixing
Edit the plan in the built-in browser (open the task, edit, Save; set text through the editor's `__quill`, type one
real key), and change `prompt_*.txt` here and rebuild in the same PR. No checker on these: R64 makes every number that
reaches the email pass the R32 primary check.
