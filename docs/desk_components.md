# Claudemacrotrades — Macro Desk components

Use this page to follow a record from the original message or job to its screen.
The [README](../README.md) covers the morning routine. [STATUS](../STATUS.md) records
the deployed copies, the jobs that are paused and the open decisions. [The work log](history.md)
puts dated events newest first, including work that never reached main as a separate pull request.
For the checks on the old instructions, see the [README map](readme_map.md).

## What the reader sees

- **News** holds daily pages by Singapore date. **Themes** tracks ongoing debates.
- **Trade ideas** holds the ideas of Fable and Neon, see `docs/trade_ideas.md`.
  The old daily Macro Takeaways editions (Fable 5.2 and Opus 5.6) explain the older labels in the code.
  Their tasks were switched off on 23 Dec 2026. R112 paused new trades. The original books still matter
  for existing positions, recorded decisions and scores. Check the [rule text](../supabase/rules/R112_new_trades_paused.sql)
  and STATUS items 134 and 141 before interpreting a missing edition.
- **Analytics → Trades** shows entered trades, marks and outcomes for ideas tested but never entered.
  **Sources** holds YouTube, Podcast and Substack by date and source. **Grok** has its own top-level
  button with Latest and Morning report.
- **Sources → Questions** tracks odds calls with lead time and an always-NO baseline. **Voices** grades
  speakers over two weeks and two months and shows crowding by series. **Review** covers proposed
  and active rules and weekly lessons.
- The [navigation](../site/index.html) and [router](../site/app.js) separate screen labels from internal
  names. The daily page still uses `themes`, the long-running debates use `debates`, and Watch uses `attention`.

## Access and storage

The Vercel project `macro-desk` serves the static [site](../site/) and [server routes](../site/api/).
The main login uses Supabase email and password. It calls approved `dash_*` functions, reads published
data branches and uses authenticated routes for private files. Share links have their own checks.
For example, [the Historical data view](historical_data.md) requires desk membership even on a device
approved for a whole-dashboard share.

The code is public. Keep trade, theme, digest and position content, personal details and credentials
out of the checkout. Private records live in Supabase and in the original private mail and documents.
Some market series live in private Blob storage. Public branches carry selected outputs only.
The [migrations](../supabase/migrations/) define the desk's `dash` schema in `macro-state-db`.
It is separate from the other routines' tables, though the desk reads across schemas.
For example, [Voices](../supabase/migrations/020_audit_a14.sql) reads stance entries.

## From mail and Drive to the dashboard

1. [Code.gs](../scripts/apps_script/Code.gs) runs in the owner's Google account. Its ten-minute
   trigger posts changed copies of `trade_book_current` and new matching messages to
   [dash-ingest](../supabase/functions/dash-ingest/index.ts). It reads a Google Doc or UTF-8 text.
   Gmail searches come from the `feeds` entry in `dash.config`. A search for an existing format
   can be a configuration change. A new family or tab can also need parser, database and site work.
   The Google copy is pasted by hand. Set the private `TOKEN` and run `setup` once
   after each paste to reinstall the trigger. [Grok.gs](../scripts/apps_script/Grok.gs) has a separate five-minute trigger and shares
   the message markers.
2. [parse.ts](../supabase/functions/_shared/parse.ts) parses the digest HTML and book ledger.
   It defines the HTML allow-list and personal-admin scrub for parsed content.
   [feeds.ts](../supabase/functions/_shared/feeds.ts) handles YouTube, Podcast, Grok and other feeds.
   For the Email Digest it keeps the newsletter sections for Substack and drops personal sections.
   [questions.ts](../supabase/functions/_shared/questions.ts) reads yellow tags, the footer question
   list, NEW SCENARIO and CROWD EXTREME blocks, SCORECARD and the `brief_state_current` document.
3. Ingest writes parsed rows in `dash`. It keeps replay material in `dash.raw` for eligible inputs.
   The raw copy of a digest omits the plain-text body and admin flags. Substack and daytime Grok
   (`groklive`) skip raw mail storage. A digest message or book uses a transaction and a shared
   advisory lock. For an older dated book, missing historical marks or logs can be added without
   replacing the current book. See [book retention](trade_book_retention.md).
4. Separately, [Spec.gs](../scripts/apps_script/Spec.gs) checks a staged `trade_book_spec_edits`
   file every ten minutes. It checks each match occurs once, archives the previous Drive Doc
   and applies the edits to the original document.

## Marks, scores and rules

- [dash-mark](../supabase/functions/dash-mark/index.ts) uses Yahoo bars. The [hourly schedule](../supabase/migrations/002_cron.sql)
  is `dash-mark-hourly`, seven minutes past the hour. It marks open trades in R and measures
  directional follow-through for tested ideas in ATR(20) units. The tested-idea query requires
  a direction and a proxy and looks back 120 calendar days. An outage can leave the old mark
  in place. Check its timestamp and the stale list.
- [Migration 006](../supabase/migrations/006_scores.sql) defines the question scores, stance calls,
  rules and weekly lessons. Its `dash-scores-daily` job calls `dash.refresh_scores()` at 22:40 UTC
  (06:40 Singapore). [Migration 007](../supabase/migrations/007_scores_v2.sql) defines Voices v2.
  [Migration 020](../supabase/migrations/020_audit_a14.sql) updates the calculations, including
  the Singapore date of a backfill and use of only prior changes for volatility.
- Voices merges curated aliases and flags near-matches for review. It keeps conviction-1 forecasts
  apart from market calls. It follows a view per market group and direction, grouping 2Y and 10Y
  yields, for instance, or the S&P, Nasdaq and inverted VIX. Two-week and two-month grading uses
  separate clocks for eligible horizons. An episode starts on the first call, a reversal or a repeat
  at least 15 or 60 days later respectively. Grades use 10 and 42 sessions.
  The logged-live scope excludes backfills. Each scope has its own crowd measure.
  ONE-SIDED needs at least five voices and at least 80% aligned. EXTREME also needs top-decile
  participation. Rules and [weekly review](weekly_review.md) use the same measures.
- [Rule files](../supabase/rules/) record proposals from R06 onward. `dash.propose_rule` sets the
  earliest normal decision window to the first Sunday at 20:00 Singapore at least 24 hours away.
  A later date can be requested. The decision step applies eligible unopposed proposals.
  The scheduled task is listed at 20:10, after the window opens. The reader is
  `dash.rules_in_force(p_pipeline)`, which combines common and pipeline-specific rules.
  Check current status before treating a proposal as active.

## The two Trend readings

[Trend](../site/trend.js) shows the newer TL1 labels from the [scheduled label job](../scripts/trendlabels/trendlabels.py)
and the independent stored TM1 monitor. The dated run selector governs TM1. A difference between
the two can reflect their different rules and clocks.

**TM1 inputs.** [dash-trend](../supabase/functions/dash-trend/index.ts) implements monitor-v2
with [TM1 parameters and 38 assets](../supabase/functions/_shared/trend.ts).
The pg_cron job `dash-trend-daily` runs at 00:30 UTC Tuesday to Saturday (08:30 Singapore).
It requests eight years of history, subject to provider limits. Yahoo symbols run one at a time,
one second apart, with up to three retries within budget. FRED, ECB and Japan's Ministry of Finance
supply yields. The Ministry's intermittent 404s are retried. Stored closes can cover a failed
history file, with a note, but the current file is required.

**FX clocks.** Since 10 Nov 2026 the main run normally takes the 17:00 New York close from Yahoo
hourly bars. The latest session needs a finished bar starting at 16:00 local. The old daily FX
reading was near 01:00 London at the start of its date, about a day old by the next morning.
A failed New York reconstruction can fall back to daily bars with a note. USDINR and USDIDR use
daily bars because hourly coverage is thin. USDCNH uses its own hourly construction from `CNH=X@1h`
because Yahoo's daily history could be just one bar. The CSI300 substitute is the 510300.SS ETF.
See [symbol choices](../supabase/migrations/011_trend_symbols.sql) and
[the hourly change](../supabase/migrations/012_trend_cnh_hourly.sql).

**Outputs.** Moving-average, momentum and Donchian ensembles give states and ages. The monitor
also computes realised volatility and its three-year percentile, distance from the 200-session
average, 52-week breaks, events and the FX one-touch board. [Migration 010](../supabase/migrations/010_trend.sql)
defines `dash.trend_run`, `trend_state`, `trend_event`, `trend_barrier` and `trend_px` for closes.
A successful stored rerun replaces that Singapore day's run rows together.
The two entries in `dash.config` are `trend_params` (hit rates by class and state, touch volatility
multipliers) and `trend_symbols` (alternatives). The site reads `public.dash_trend(p_run_date)`.

**Replay.** The function checks its own private POST token. The old setup reported gateway JWT
verification disabled for cron calls. That setting is external. A dry request (`dry: true`)
returns the text report and summary without writing the run. `run_utc` replays a time and can
see subsequent revisions to official files. A non-empty `only` list in the main run forces dry
mode and permits `symbols` overrides. An empty list offers no such protection.
The TM1.1 comparison ran from 7 Oct to 10 Nov 2026 and was then taken off the schedule.
[Migration 013](../supabase/migrations/013_trend_shadow.sql) records the original schedule
and `dash.trend_shadow`. The `shadow` value `TM1.1` selects that replay (D6 in the monitor).
The shadow handler uses its own explicit dry flag. It keeps the runs separate from TM1.

**Forecasts.** [forecast.ts](../supabase/functions/_shared/forecast.ts) computes four-speed
Carver EWMAC trend and FX carry from BIS policy rates on a −20 to +20 scale. The main report
appends these after `END_TREND_MONITOR`. The shadow omits them.
See [forecasts and option pricing](carver_and_fxopt.md).

## Companion inputs and research

The [scheduled feeders](feeders.md) often execute copies in same-named private project folders.
Keep corresponding scripts byte-identical, and verify the deployed copy separately. A commit alone cannot establish parity.

- [Market pack](../scripts/marketpack/) covers price action, futures open interest, positioning
  build-up, DTCC FX options, headlines and the [weekly fundamentals block](fundpack.md).
  [Fundpack](../scripts/fundpack/) supplies the weekly inputs. [Prediction markets](../scripts/predmkt/)
  collect odds daily.
- [Media attention](../scripts/gdelt/attention.py) uses the Python standard library without credentials.
  The private `gdelt/` project folder holds the topics, caches and results. Each morning the
  task uses `refresh` for the coverage counts by topic.
  English GKG files are sampled hourly on Singapore days. GDELT DOC 2.0 and English Wikipedia
  pageviews use UTC days, with a default history start in 2024. The baseline uses up to 90 valid
  weekdays or 26 weekend observations. Outputs include z90, the ratio (x90, stored as `ratio90`),
  trend and flags such as SPIKE, ELEVATED and QUIET. This is separate from Watch's market scanner.
- [FX option pricing](../scripts/fxopt/) covers vanillas, digitals, touches, barriers, delta conventions
  and a vanna-volga smile in standard-library Python. [Pricing tests](../scripts/fxopt/test_fxopt.py)
  compare with QuantLib-Python. The digest task’s Drive copy titled `fxopt.py` is the
  [loader](../scripts/fxopt/fxopt_loader.py). It fetches a pinned revision and verifies its hash.
  The [loader test](../scripts/fxopt/test_loader.py) checks the pin against the local pricer.
- The [press-conference study](../scripts/fomc_presser/) underlies R11.
  The [event converter](../scripts/event_library/to_sql.py) turns private outputs into compact rows
  and a SQL file for the loaders defined in [migration 016](../supabase/migrations/016_event_library.sql).
