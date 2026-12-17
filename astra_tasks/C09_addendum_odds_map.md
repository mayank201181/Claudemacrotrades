C09 ADDENDUM (17 Dec 2026, the PM's framing): THE OUTPUT IS AN ODDS MAP FOR DISCRETIONARY JUDGMENT, NOT A PASS/FAIL GATE

Applies to the running C09 study (astra_tasks/C09_confirm_top3_turning_point_leads.md). Nothing already frozen changes;
record this addendum in definitions_v2.md with its time before any further outcome.

WHY. The desk is discretionary, not systematic. The compute is there to separate signal from noise so the PM can
sharpen the probability he assigns to a view (most of all: not mistaking a bull market for a bear market, or the
reverse). The deliverable is a ranked map of CONDITIONS THAT SHIFT THE ODDS, which he and the Takeaways models use as
context when judging p. Nothing is discarded by a single gate; the noise controls become a CONFIDENCE GRADE.

KEEP: every test in Parts A and B, the corrections, the selection-aware null and the sealed holdout, because a pattern
that is noise will not move the odds when traded. Use them to grade, not to veto.

ADD: research/c09/odds_map.csv and odds_map.md, ranked by usefulness to a discretionary PM:
- condition (plain words: e.g. "US PMI turned up within the last 30-270 days while SPX is 10%+ off its high"),
  target market and direction, horizon;
- base rate (unconditional, matched month/phase), conditional hit rate, lift in percentage points, n events,
  n independent episodes;
- how often it held: hit share in 2000-17, 2018+, pre-2000, discovery vs holdout economies;
- when it failed: list the failed episodes with dates and a one-line reason (which regime, what overrode it);
- typical lead time and forward move (median, 25th-75th percentile) and false-alarm cost;
- confidence grade A-D: A = survives selection-aware null AND holdout; B = survives one of them with lift >= 10pp;
  C = consistent sign across periods and most neighbours in the robustness surface agree, but neither test passed;
  D = isolated or fragile (show it only if lift is large, flagged);
- regime split: does the condition work in bull vs bear markets, Fed hiking vs cutting, high vs low VIX?
Also odds_now.csv: which of the mapped conditions are switched on as of the last data date, with their grade, so the
desk can read "what is currently tilting the odds" in one table. No positions or trade recommendations in any file.
Up to 200 rows in odds_map.csv (grades A-C first); leads_for_pm.md becomes the top 15 of the map, in plain words.
