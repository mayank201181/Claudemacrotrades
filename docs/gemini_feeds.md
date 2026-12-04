# Gemini maker feeds and the Claude checker

Owner's yes, 4 Dec 2026 (thread "Build Gemini daily maker feeds"): Gemini Ultra does the daily scanning and data
gathering (maker), a Claude task verifies it (checker). No backtests. Both Takeaways read them through R62 point 10
(proposed 4 Dec, applies Sun 6 Dec; `docs/input_map.md`, owned by the consolidation thread). Tell that rule's owner if a
doc id, title or the check line format changes.

## Makers: five Gemini app scheduled tasks (gemini.google.com/scheduled, his Google account)

Created from the Claude desktop built-in browser ("Create a scheduled task": name, plan, Daily, hour). Prompts in
`scripts/gemini_feeds/prompt_<code>.txt` (each = feed body + the common block `common.txt` with ids filled in).
Start times are whole hours and approximate. No sub-agents, no Deep Research, sequential Google Search, 40-minute cap.

| Gemini task | Code | Starts (SGT) | Doc (overwritten in place daily) | Doc id |
|---|---|---|---|---|
| GFEED flows and positioning map | FLOWS | 03:00 | `gfeed_flows_current` | `19AEju07Whu79HxsJewATyjujWkpl82CMGKohp-u-INo` |
| GFEED country data tracker | DATA | 03:00 | `gfeed_data_current` | `1vBiTzZCX4-d20aLn-SJogAoCn0-GSP3Yb5pnm6fNY2o` |
| GFEED crowd and pain-trade log | CROWD | 04:00 | `gfeed_crowd_current` | `1uI_p2KPrgU8ihSioTgVG51V74v6cJzSfoRNPmlhYKFk` |
| GFEED central bank watch | CBWATCH | 04:00 | `gfeed_cbwatch_current` | `1IwgLL23-ftuMVT1g7rAzEnyJ-hlWjm9yc4yhdlblNs4` |
| GFEED week-ahead event sheet | WEEK | 04:00 | `gfeed_week_current` | `1MrgoZA4nTJPtmpOGY8zgPX3GBSpt8vZFCzTKfCBjU0o` |

Drive folder "Gemini maker feeds" `102hrT7IaDxVZMwDaEbzHK37qP49TydWa`; archive subfolder `gfeed_archive`
`11gzYWD1qp5Z_TUxiZDKUebMhzfD-1h97` (dated copies `gfeed_<code>_<yyyymmdd>`, made by the checker).

DATA, CROWD and CBWATCH read their own Doc before overwriting it (30-day surprise tally, what changed, 7-day tone).

### File schema (all five)
- Line 1: `GFEED <CODE> | run_key <CODE>-<yyyymmdd> | written <ISO +08:00> | rows <n> | missing <m>`
- Line 2: `SOURCES TRIED: ...`
- Sections: a line `## <SECTION NAME>`, then a header row, then data rows; fields separated by ` | `.
- Last line: `END GFEED <CODE> <yyyymmdd>`.
- Every number carries a comparison (prior, consensus, YoY, own average or percentile), an as-of date and a source
  URL; unconfirmed cells say MISSING or UNVERIFIED. Every feed ends with WHAT STANDS OUT (mechanisms, no trades).

Sections:
- FLOWS: ASIA FOREIGN EQUITY FLOWS, ASIA FOREIGN BOND FLOWS, JAPAN MOF WEEKLY PORTFOLIO FLOWS, CFTC POSITIONING,
  FX OPTION EXPIRIES, RESERVES AND INTERVENTION SIGNS, FUND FLOWS AND OTHER, WHAT STANDS OUT.
- DATA (20 economies): RELEASES SINCE LAST RUN (actual vs consensus vs prior, surprise, vs 12m average),
  NEXT 7 DAYS NOWCASTS (own nowcast vs consensus, method), OFFICIAL NOWCASTS, 30-DAY SURPRISE TALLY, WHAT STANDS OUT.
- CROWD: CONSENSUS AND PRICED, CROWDED-TRADE MENTIONS (LAST 24H), SENTIMENT AND POSITIONING GAUGES,
  PAIN TRADE BY ASSET, WHAT CHANGED SINCE YESTERDAY.
- CBWATCH (19 banks): COMMUNICATIONS LAST 26H (score -2..+2 vs what is priced, shift vs speaker's last remark),
  BANK BOARD (priced next meeting and 12 months, 7-day net tone), FX POLICY SIGNALS, WHAT STANDS OUT.
- WEEK: EVENTS NEXT 7 DAYS (consensus, range, whisper, implied move, average move over last 8), AUCTIONS DETAIL,
  HOLIDAYS AND LIQUIDITY, KEY DATES BEYOND 7 DAYS, WHAT STANDS OUT.

## Checker: Claude scheduled task

`Gemini maker feeds checker [Claude]`, `trig_01GqDCSFNjqGMhNtgfnAjRym`, 06:12 SGT daily, new project thread per run
(resolves itself, no notifications), prompt `scripts/gemini_feeds/checker_prompt.txt`. Cannot be edited, only deleted
and re-created. Reads the five Docs, structure checks, spot-checks 4 rows per feed against primary sources,
archives, and writes a NEW plain-text Drive file `gfeed_check_latest` in the feeds folder each day (newest by
createdTime is today's).

Check file: line 1 `GFEED CHECK | run_key GCHECK-<yyyymmdd> | ...`; five lines
`VERDICT | <CODE> | PASS/FLAGGED/FAIL/MISSING/STALE/TRUNCATED | doc <id> | maker_run_key ... | wrong <n> | ...`;
`## FLAGS` rows; `## CHECKED OK`; `## NOTES`; `END GFEED CHECK <yyyymmdd>`.
Reader rule: PASS use; FLAGGED use without the rows under FLAGS; any other verdict skip that feed that day.

## Overlaps (left running, his call in the consolidation plan)
Gemini "Compare central bank policy documents" (document diffs; CBWATCH covers speeches and scores) and "Compile daily
macro event preview" (prose for today; WEEK is the structured 7-day sheet). ChatGPT flows brief vs FLOWS; Grok crowding
check vs CROWD.

## Fixing
A data or source problem: edit the Gemini task's plan in the built-in browser (open the task, edit the plan, Save),
and the repo prompt file in the same PR. Gemini page CSP blocks fetches to GitHub, so paste the text by script.
