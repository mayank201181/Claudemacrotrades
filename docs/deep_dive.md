# Deep dive (twice weekly, forward-looking)

Set up 14 Dec 2026 after the owner shared an AMFX note ("hopefully one day, Fable can also produce such kind of
analysis for me so that it can actually put me ahead of the curve").

The desk had two of the three pieces: the daily Fable Takeaways (breadth: every input, every theme, short leans) and
the Sunday desk study (`docs/desk_study.md`: analogs, one statistical test, accelerate/exhaust/turn map). What it lacked
is one argued, forward-looking setup on whatever theme drives the coming days (any country, scheduled event or building theme), built the way the best FX newsletter writers do it:

1. reaction function of whoever decides (member-by-member vote map with swing voters; or an intervention line read
   from past episodes by level and speed; or the decision a print feeds), with the primary-source quote others missed;
2. what is priced and whether pricing can still move (OIS, Kalshi/Polymarket, options, economists);
3. one small pre-registered model tested on free data that gives an edge on the outcome (years as observations,
   conditional vs unconditional, verdict USEFUL / COIN FLIP / DEAD; Astra candidate when data is not free);
4. positioning and momentum read together (`scripts/deep_dive/posmom.py`), the pain trade;
5. cross-market links in the next 5 sessions;
6. scenarios, trade management through the event sequence, candidate expression, and where it agrees or disagrees
   with the desk's own leans.

- Task: Mon and Thu 16:37 SGT, fresh session, project default model (Opus 5.6 high), short loader prompt that runs
  project files `deep_dive/deep_dive_prompt.txt` (= `scripts/deep_dive/deep_dive_prompt.txt` with the owner's address
  redacted; keep them identical otherwise). Prompt changes are file edits.
- Output: email "DEEP DIVE — <subject>: <lean> [Opus 5.6]", note in project files `deep_dives/<date>/`, Drive
  `deep_dive_<date>`, its own project thread, and one line per call appended to a new copy of Drive `desk_study_log`
  so the 06:31 SGT study-leads builder (R81) hands the calls to both books the next morning.
- R89 (Fable only): reads the newest deep dive (4 days or less) and prints agree/disagree with a reason; every edition
  gives a four-part lean on the week's biggest scheduled event; positioning claims quote the posmom board plus one
  other slice. Rule text: `supabase/rules/R89_deep_dive_biggest_event.sql`.

## posmom.py

`python3 -I scripts/deep_dive/posmom.py hist.json cftc.json [out.txt]` with the two files from branch `cftc-data`.
Per G10 currency vs USD: POS = average of leveraged funds, asset managers and non-commercial net as % of open interest
and the 4-week change in (lev + am), each scored -10..+10 from its 3-year percentile; MOM = RSI(14), distance from the
20- and 100-day means (in 20-day sd of daily changes), same scoring on Yahoo daily closes. USD POS is minus the average
of the seven currencies (the DXY contract is too small to stand for the dollar). Read lines: momentum without
positioning (room to run), crowded trend (exhaustion risk), positioned against momentum (squeeze fuel), fast vs real
money split. Standard library only, about 3 seconds. Yahoo FX bars are not 17:00 New York closes: percentiles only,
never levels.

## Deep dives tab and layout (17 Dec 2026, owner's ask)

- Tab "Deep dives" on the top row of the app (since 31 Dec 2026): every deep dive email, newest first (newest open), each under
  the headline of its IN SHORT section, with the call log closed in one line on top. The feeder stores emails whose subject starts "DEEP DIVE" as `dash.feeds` family `deepdive` (migration 046),
  dated by the SGT send day because the subject names the event, not the edition. Owner and `?view=all` only.
- Call log: from the 21 Dec run each email ends with a CALL LOG section (every call so far, status OPEN / RIGHT /
  WRONG / VOID, signed score, record line); the tab shows the newest one on top. Older editions show their own
  scored-past-calls section instead.
- Layout (prompt STEP 6a): `<h2>` per section, a yellow READ FIRST box with the four-line answer, about a third of
  the words bold (R92 band 25-40%), the lean and expression on blue, pain trade / swing voters / the disagreement in
  purple, the deciding catalyst on yellow, status words green / red / amber, mechanics and sources grey.
