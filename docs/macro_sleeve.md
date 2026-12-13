# MACRO sleeve: a three-month paper book (16 Nov 2026)

Owner's ask (voice note, 16 Nov 2026): the Macro Takeaways trade list runs on the morning's incremental information
with a horizon of two weeks to a month; add a second category of roughly three-month macro trades on a cross-country
fundamentals base, and see how they do. He said "go for all eight" to the design below the same evening.

## What the record said first

- The book's THEMATIC class is a catalyst class, not a horizon class (spec v8: no time stop, held while the view
  holds, review at the dated catalyst or every 10 sessions). Realised holds on the Fable book: 22 closed thematic cards
  since 5 Oct, 6 days on average when stopped, 10 when the target printed, 10 when closed as view changed; 9 of the
  22 ended at the 10-session review. The horizon is set by the review cadence, the stop width and the morning-news
  origination, not by the class.
- Replay (`scripts/macro_sleeve/replay.sql`, read-only): every view the Fable trade test considered since 5 Oct, as a
  (proxy, direction) arrival after 15 quiet days, held as a three-month trade with a 3 ATR(20) stop on a daily close
  and a 6 ATR target on a touch. Over 125 arrivals the mark-to-market is a small loss, with far more stops than
  targets and nothing matured on the full horizon yet. Counts and R are in the private project file
  `notes/macro_sleeve_replay_16nov2026.md`, never here. The lesson: a three-month book cannot be the daily views held
  longer; it has to originate from the fundamentals base.
- No point-in-time fundamentals backtest: the fundamentals pack exists only since 7 Nov 2026 and most of its sources
  publish no vintages, so a real test would be a long run outside the current phase. The replay above is the cheap,
  honest version; re-run it when the October arrivals reach 63 bars (early January 2027).

## The eight decisions (all yes, 16 Nov 2026)

1. A separate MACRO sleeve, class `macro`, its own scorecard, never in the daily book's cum R.
2. Originated weekly, not daily: the scheduled task "Macro sleeve weekly (Sun 19:31 SGT)"
   (`trig_01KqhJzihoFqnGDo7tWb2qi4`, a fresh session each week, prompt in `scripts/macro_sleeve/task_prompt.txt`),
   after the fundamentals pack (Sun 18:41). The daily Takeaways may confirm, weaken or flag a signpost, never
   originate (rule R24, `supabase/rules/R24_macro_sleeve.sql`, proposed 16 Nov, applies Sun 22 Nov 20:00 SGT).
3. Base: the regime scorecard, section 1b of the fundamentals pack (`scripts/fundpack/fundpack.py`, `scorecard()`):
   per economy growth, inflation, policy, external and credit scores from -2 to +2, and `lean` = inflation + growth -
   policy (pressure on the next central-bank move). Cross-country differences in lean, growth and external are the
   candidates. Descriptive and untested, like the rest of the pack.
4. Inputs: what is already wired (fundamentals pack, market pack sections A, C, D and H, prediction-market odds,
   attention table, trend monitor, event library, the daily book for conflicts). Fiscal, balance of payments, exchange
   flow data beyond KRW and EIA/OPEC data are added only when a card shows the need; no paid flows feed.
5. Card mechanics: a universe asset as the proxy; stop 3 ATR(20) (estimated from closes as 1.25 x the 20-day mean
   absolute daily change, highs and lows not being available) or a nearer named fundamental level; target at least two
   stops away; horizon 60 to 90 sessions with an expiry date; review every four weeks or at a signpost; two falsifiable
   SIGNPOSTS on every card; gate EV > 0 with p0 printed; one direction per asset inside the sleeve; a card opposite to a
   daily card is allowed and says so.
6. Universe: the 38 assets of the trend monitor (`dash.trend_state`, `dash.trend_px`).
7. Paper from the start, at most six open, at most three new a week; decision at 20 closed cards or 31 Aug 2027
   (fold into the book as a class, keep as paper, or stop). With three-month holds that is about a year.
8. Backtest: no fundamentals backtest; the replay above instead.

## How it runs

- Sunday 19:31 SGT: the task reads the Drive files (`fund_pack_latest`, `market_pack_latest`, `predmkt_latest`,
  `gdelt_attention_latest`, last week's `macro_sleeve_current`) and four read-only queries (trend state, 130 days of
  trend closes, `dash.event_brief()`, the open daily cards), marks last week's cards on daily closes (stop and target
  on a close, closes only), reviews fired signposts, tests candidates and writes a new `macro_sleeve_current` to the
  pipeline folder `1LLeuELL8CLpWmtcywt2DiCpJVopNgyqm` (Drive cannot replace content, so one copy per week under the
  same title; readers take the latest modifiedTime). Pending cards fill at Monday's close.
- Monday to Saturday: under R24 the Takeaways reads the latest file at the evidence step and prints a MACRO SLEEVE
  block after the trade book: one line per card with today's mark and a verdict (CONFIRMED, UNCHANGED, WEAKENED,
  SIGNPOST FIRED). It never writes, closes or scores a sleeve card.
- The sleeve is not in `dash.trades`, so `dash-mark` and the dashboard do not see it. If the 20-card decision folds
  it into the book, the cards move into the trade book file as a class and the ingest, mark and site code follow.
- The task stores no connectors of its own; a run uses the project's settings (the same route as the weekly review).
  Its model is the project default. It posts nothing; check Drive for the file's date.

## Changes on 20 Nov 2026 (owner's yes, thread "Show durable themes in daily Takeaways")

- **Daily view: rule R27 (DURABLE THEMES) replaces R24.** Both Macro Takeaways print, after the trade book, one entry
  per sleeve card: entry, today's level, R, distance to the stop, INTACT or BROKEN, the day's strongest evidence for
  and against, then a CONFLICTS line naming daily cards that oppose a theme (information only, nothing is closed or
  resized). A theme is BROKEN only on a daily close beyond its stop or when a signpost is met by a named, dated datum;
  there is no WEAKENED verdict, so a three-month view is not churned on one day's noise. BROKEN lines say "flag for
  Sunday review". A pending card shows an implied fill at its Monday close until the Sunday file records it.
  `supabase/rules/R27_durable_themes.sql`; applies Sun 22 Nov 20:00 SGT unless opposed.
- **Sunday run: Gemini's themes as candidates.** The task now reads the latest Gemini Carbon and Neon Macro Takeaways
  from Gmail (FULL_CONTENT; section "1b. Gemini 3-Month Structural Macro Sleeve" and any structural lean in section 3)
  and writes a GEMINI THEMES section: each Gemini theme is HELD as Mnn, ACCEPTED as Mnn (it passed this sleeve's own
  test on our stop and p) or REJECTED with its reason (no universe proxy, EV <= 0, contradicts the scorecard, already
  priced, against an open card, weekly cap). Gemini's marks are never copied. It also reads the week's BROKEN flags
  from `dash.digests` (Gmail search misses some Takeaways mails). This keeps the sleeve from becoming an echo chamber
  of its own scorecard without letting another model's book write cards directly.
- **New task id.** A task that starts a new thread per run refuses prompt edits from a thread, so it was re-created:
  `trig_01MR4enDHt1kp4AGfTKUcshd` (same name and schedule); the old `trig_01KqhJzihoFqnGDo7tWb2qi4` is switched off.
  The new one has no model set, so it runs on the project default until the owner picks Fable 5.2 high on its page.

- **2 Dec 2026 fix (his yes).** The flat p0 = 1/(1 + r/r) gave EV = 0 by construction, and no-chase rejected every
  extended trend, so nothing was carded on 22 or 29 Nov. p now starts at the own-history base rate
  (`scripts/macro_sleeve/base_rate.sql`) for the asset, direction and trend state, moved at most 10 points; an extended
  candidate becomes a PENDING LIMIT 1 ATR(20) back, valid 10 sessions. Task re-created as `trig_011rFypozS4Ppn2wXDZVnYwR`.
- **12 Dec 2026 (his yes): the price marker's fills.** `dash-mark` fills a pending sleeve limit when an hourly bar
  trades at it (migration 033). Step 2 of the prompt now reads the sleeve's rows in `dash.trades` and takes a marker
  fill as it stands (entry, fill date) instead of judging the limit on daily closes or closing it unfilled. Task
  re-created as `trig_018u1evujjN77ETrN9npBoxM`; the previous one is off.
- **12 Dec 2026 (A57 audit, his "Yes, fix them today"): short-R sign.** Step 2 marked R = direction x (close - entry) /
  (entry - stop), which flips a short's sign (the denominator is negative for a short). It now divides by
  abs(entry - stop); a short at 100, stop 110, close 95 marks +0.50R. Task re-created as
  `trig_01K5vJhfwCsYykiDwAnEWSgb`; the previous one is off.
- **13 Dec 2026 (his yes): market entries fill at the first-hour close.** A pending card with no limit now fills at
  the close of its proxy's first complete hourly bar in the first session on or after its open date (`dash-mark`,
  `sleeveMarketFill` in `_shared/sleeve.ts`); over half the stop distance used from REF = VOID, which migration 041
  keeps terminal against later weekly files. The card's META entry is written as words ("Mon 21 Dec first-hour
  close"), which is how the marker tells it from a limit. Cards without a Yahoo proxy (JGB10Y, UST2Y, EUR10Y_AAA)
  still fill on the Monday daily close in the Sunday run. Task re-created as `trig_01LsdNsJjmWpt5suuvUkhJBC`;
  `trig_01K5vJhfwCsYykiDwAnEWSgb` and a mis-escaped first copy `trig_01V8pFTYf8VzWUpNW5E9dr3y` are off.

## Files

| File | What |
|---|---|
| `scripts/macro_sleeve/task_prompt.txt` | the task's prompt, as stored (no keys) |
| `scripts/macro_sleeve/base_rate.sql` | the base-rate query the task runs each Sunday (read-only) |
| `scripts/macro_sleeve/replay.sql` | the three-month replay of tested views (read-only, counts and R only) |
| `scripts/fundpack/fundpack.py` | section 1b regime scorecard (`scorecard()`), HOW TO USE item 6 |
| `supabase/rules/R24_macro_sleeve.sql` | the first daily read-and-print rule, replaced by R27 before it went in force |
| `supabase/rules/R27_durable_themes.sql` | the daily DURABLE THEMES block (both pipelines) |
| project files `notes/macro_sleeve_proposal_16nov2026.md`, `notes/macro_sleeve_replay_16nov2026.md` | the proposal and the private replay result |
