# Claudemacrotrades — Macro Desk

Private dashboard for the daily Macro Takeaways digests (Fable 5.2 and Opus 5.5): themes by date,
the trade books (entered trades with live marks; tested-but-not-entered ideas with shadow outcomes),
the YouTube, Podcast, Grok and Substack digests by date and source, and three scoring tabs:
Questions (the odds engine's calls, graded with lead time and against an always-NO baseline), Voices (each
speaker's directional calls graded 2 weeks and 2 months later, plus crowding by series) and Review (rules
proposed and in force, weekly lessons).

- `site/` — static dashboard (Vercel project `macro-desk`), Supabase email login, reads only the `dash_*` RPCs.
- `supabase/functions/_shared/parse.ts` — deterministic parsers for the digest HTML and the `trade_book_current` ledger,
  plus the allow-list HTML sanitizer and the personal-admin scrub applied to everything shown.
- `supabase/functions/_shared/feeds.ts` — parser for the YouTube / Podcast / Grok digests and the market sections of
  the Email Digest (the Substack tab; personal sections are dropped and the raw email is never stored).
- `supabase/functions/_shared/questions.ts` — parser for the odds engine as printed (yellow tags, footer question
  list, NEW SCENARIO and CROWD EXTREME blocks, SCORECARD) and for the `brief_state_current` doc.
- `supabase/functions/dash-ingest` — stores raw payloads in `dash.raw` and parses them into the `dash` tables.
- `supabase/functions/dash-mark` — hourly (pg_cron `dash-mark-hourly`): Yahoo bars, live R per open trade,
  forward outcomes of every tested idea in ATR(20) units.
- `supabase/functions/_shared/trend.ts` + `supabase/functions/dash-trend` — the Trend Monitor (monitor-v2, parameters
  TM1), daily at 00:30 UTC Tue–Sat (pg_cron `dash-trend-daily`, 08:30 SGT): fetches 8 years of daily closes for the
  38-asset universe (Yahoo one symbol at a time, 1 s apart, 3 retries; FRED, ECB and MOF yields, MOF's intermittent
  404s retried and its history file replaced by the stored closes when it still fails), computes trend states
  (MA / momentum / Donchian ensembles), state age, realised vol and its 3-year percentile, stretch from the 200-session
  average, 52-week breaks, the day's events and the FX one-touch barrier board, and stores the run by its Singapore
  date in `dash.trend_run` / `trend_state` / `trend_event` / `trend_barrier` (a rerun replaces the day's rows) and the
  closes in `dash.trend_px` (`supabase/migrations/010_trend.sql`). Parameters (hit rates per class and state, touch
  vol multipliers) live in `dash.config.trend_params`, alternative Yahoo symbols in `dash.config.trend_symbols`
  (CSI300 on the 510300.SS ETF; USDCNH built from CNH=X hourly bars, `@1h`, since Yahoo serves one daily bar for it —
  `011_trend_symbols.sql`, `012_trend_cnh_hourly.sql`). POST `{token, dry: true}` returns the text report without
  writing; `run_utc` replays a past run time; `only: [...]` tests a few assets (always dry), optionally with a
  `symbols` override. Deployed without JWT verification, like the other cron-called functions; the Trend tab reads it
  through `public.dash_trend(p_run_date)`. FX closes: since 10 Nov 2026 the main run takes each FX
  close at 17:00 New York, built from Yahoo's hourly bars (Yahoo's daily FX close is about the 01:00 London price at
  the start of its date, so it was about a day old at the morning run), except USDCNH (its own hourly-built series)
  and USDINR and USDIDR (hourly quotes too thin; Yahoo daily bars). A pair whose New York close cannot be built falls
  back to the daily bars for that run with a note. The TM1.1 shadow that tested this beside TM1 from 7 Oct to 10 Nov
  is unscheduled; its runs stay in `dash.trend_shadow` and POST `{token, shadow: 'TM1.1'}` still replays it
  (`013_trend_shadow.sql`; D6 in `_shared/trend.ts`).
- `supabase/migrations/006_scores.sql` — question scoring views, the stance-call tables, and the rules/lessons store
  behind the weekly review: proposals go in force at the next Sunday 20:00 SGT window unless the owner opposes them,
  and the pipelines read them through `dash.rules_in_force()`.
- `supabase/migrations/007_scores_v2.sql` — Voices scoring as the site shows it (`dash.refresh_scores()`, daily
  pg_cron `dash-scores-daily`): one voice per person (curated aliases, near-matches listed for review), market calls
  apart from conviction-1 forecasts, a view followed per market group (2y/10y yields, S&P/Nasdaq/VIX) and direction,
  graded at 2 weeks when first seen, on a change of direction, or 15+ days after the last 2-week grade (60 days for
  2 months), each on its own clock and only for the horizons it was stated for; a "logged live" scope rebuilt
  without backfilled entries; crowding per scope with ONE-SIDED (5+ voices, 80%+ on one side) and EXTREME (also
  top-decile participation); and the rules and weekly-review inputs that read the same figures.
- `scripts/gdelt/attention.py` — the media-attention signal: daily coverage counts for the book's topics from GDELT's free
  files (GKG English edition sampled hourly, Singapore days; DOC 2.0 API since 2024; English Wikipedia pageviews), scored
  against the previous 90 days (z90, x90, trend) with SPIKE / ELEVATED / QUIET flags. Topics, caches and outputs live in the
  project files folder `gdelt/` (not in this repo); `refresh` runs daily before the digests. Stdlib only, no credentials.
- `supabase/functions/_shared/forecast.ts` — Carver forecasts (EWMAC trend at four speeds, FX carry from BIS policy rates,
  -20..+20) appended by `dash-trend` to the Trend Monitor's report after `END_TREND_MONITOR`; see `docs/carver_and_fxopt.md`.
- `scripts/fxopt/` — FX option pricer for the digests (stdlib Python: vanillas, digitals, touches, barriers, delta
  conventions, vanna-volga smile), with `test_fxopt.py` cross-checking it against QuantLib-Python. The copy on Drive
  is `fxopt_loader.py`, which fetches the pricer at a pinned commit (`test_loader.py`, `docs/carver_and_fxopt.md`).
- `scripts/marketpack/`, `scripts/predmkt/`, `scripts/fundpack/` — the daily market pack (price action, futures open
  interest, positioning build-up, DTCC FX options, headlines, the weekly fundamentals block), the prediction-market
  odds pull and the weekly fundamentals pack. Each is a copy of the file the scheduled task runs from the project
  files folder of the same name; keep the two byte-identical. See `docs/fundpack.md`.
- `scripts/fomc_presser/` — the FOMC press-conference reversal study behind rule R11.
- `scripts/event_library/to_sql.py` — turns the event library's outputs into the SQL that `016_event_library.sql` loads.
- `supabase/rules/` — the text of the digest rules as proposed through `dash.propose_rule` (R06 onward).
- `supabase/migrations/` — the `dash` schema (in `macro-state-db`; never touches the routines' own tables).
- `scripts/apps_script/Code.gs` — feeder that runs in the owner's Google account every 10 minutes and posts new
  emails and trade books to `dash-ingest`. The Gmail searches come from `dash.config.feeds`, so a new tab is a
  config change, not a script change (set `TOKEN`, run `setup` once after pasting a new version).
- `scripts/apps_script/Spec.gs` — applies a staged `trade_book_spec_edits` file to the spec Doc on Drive and archives
  the previous version.
- `STATUS.md` — current state: what runs, the rules in force, open items. `docs/history.md` — the dated narrative
  behind it, newest first, and summaries of work that never reached `main` as its own pull request.

No trade or theme data lives in this repository (it is public); it all sits in Supabase behind the login.

### Technicals asset charts

The chart uses the vendored TradingView Lightweight Charts 5.3.0 (Apache-2.0, 62,346 bytes gzipped) for candlesticks, touch zoom and drag. Apache ECharts also supported both gestures at 368,202 bytes. uPlot needs extra candle and gesture code, and Plotly Finance panned without scaling in the pinch test.
The daily Technicals job writes build-matched history to private Vercel Blob storage. A Vercel function reads the cache after checking access through the existing Supabase Auth and desk endpoints. The endpoint checks the desk session or an approved whole-dashboard share device before serving a requested window. The display-name gate alone cannot read chart history.

Open the chart beside an asset in a study ranking or in Flagging today to see that study on its daily or weekly bars. Confluence and asset cards open with price only. The Studies picker adds price overlays and event markers, or an oscillator in a lower pane that shares the price chart’s time axis. The crosshair shows the A51 reading for the selected bar.

## History (A64)

Open **History** after CFTC or use [the signed-in view](https://macro-desk-lake.vercel.app/?view=history).
It is excluded from shares, including approved whole-dashboard devices. Each read needs a valid Supabase
session and the existing desk membership check. No History tables or migrations are required.

### Where a number comes from

Search by instrument, name or alias, then select a date range. A year is selected initially. The linked
publisher and comparator beside the as-of date also appear in XLSX and CSV headers. Dataset links include
a locator for finding a ticker, contract or tenor. For a derived series the note explains which inputs to
use. Source periods describe the historical prefix and the primary feed. The first complete candle can
come later. A link identifies the underlying quote or publication. The desk applies its own cut, units
and pooling rules.

* FX sessions end at 17:00 New York. Reuse the Technicals hourly validation, including DST.
  Never use Yahoo daily currency bars. An earlier H.10 noon or ECB reference segment is explicitly
  identified as a fixing. A synthetic cross uses synchronous USD closes and has no intraday extrema.
* Rates are in bp where labelled. An official reference curve and a traded benchmark can differ.
  An SDR daily swap median is a single observation. Its print quantiles are not OHLC.
  FX ATM estimates use the A45 pool and observation date, with a publication lag.
* Prices use raw closes. Futures keep unadjusted vendor front series separate from cash and funds.
  Mark a switch only with dated-contract evidence. Earlier expired histories are incomplete.
* A second source is for comparison. A difference over 0.10% for FX, 2 bp for yield levels,
  or 0.25% for other prices and volatility indices is reported. Neither a mismatch nor an outage
  authorises substituting another feed. The receipt records overlaps, exceptions and source conventions.
* History shows both raw age and missed publications. Use the desk calendar and local close,
  deduct the normal publisher lag and flag the first session overdue. Acquisition still requests
  through the latest close. The private index carries 15 upcoming cutoffs and their allowances.
  Daily feeds default to T+0. The T+1 list and same-day exceptions are in
  `history/publication.py`. RBA F2 government yields and the free SONIA series use T+2.
* SNB Confederation observations arrive monthly, due on the first Swiss banking session through
  the prior SIX month-end. EIA spot assessments arrive weekly through Tuesday. Check the
  [EIA release calendar](https://www.eia.gov/petroleum/supply/weekly/schedule.php) for holiday
  exceptions each year. The explicit Thursday exceptions currently extend through 2027.
* DTCC volatility estimates, swaps and traded forwards show their last qualifying print.
  These stay outside the daily stale count. More than 60 sessions without a print is illiquid.
  Current results come first within each filter. Stale, failed, illiquid and empty series
  remain visible below them. Detail, chart and download headers explain any missed deadline.
  The A54 daily and annual depth checks still apply. Missing inputs, access refusals and invalid
  reports remain failures. A blocked RBNZ B2 download counts as a failed update.
* Deploy the History reader and index validator supporting release clocks before enabling this
  writer. The reader accepts the original metadata until a successful publication replaces it.

The browser fetches the index on first activation, one versioned series upon selection and the pinned
Lightweight Charts module when charting. Session memory is cleared on sign-out. Table and downloads
keep daily resolution. Charts aggregate after two years to limit mobile drawing work, using monthly
bars for Max beyond twenty years. The local export writer supports the fixed workbook layout, including
an aligned Closes sheet, without a runtime CDN or data upload.

### Private publication

The registry in `history/catalog.py` joins the existing Hybrid, Technicals, Countries and Vol sources
with instrument metadata. The only CSV inputs under `history/` are identifiers, tenors and publisher
references. No downloaded observation, personal data, return, raw report, credential or archive belongs
in this checkout, even on a feature branch. Keep the A49/A51 publication guards in force.

With the private routes and data readers deployed, the History workflow on main accepts only its own
GitHub Actions OIDC identity for ingest. A manual run defaults to full. A main push touching `history/`
or the workflow starts a full scan. The 06:07 Singapore marker dispatches append. Read the History step
and Desk Health for the latest completed NY session, total, failed count and stale count. An append
revisits the last ten stored sessions. Full scans may also extend the left edge. Immutable earlier
observations, an existing bar absent in a new response and the last good file on provider failure survive.
The job reads sealed research inputs in temporary storage. It publishes no raw diagnostics to Actions.

Private Blob under `history/v1/` holds one active gzip per instrument, a metadata-only index and
private run receipts. Equal-length JSON columns preserve precision, use null for absent O/H/L and
decode natively with HTTP gzip. Each file must be smaller than 1,500,000 bytes. The SHA-256 index
is advanced last after inventory and receipt checks with an ETag precondition. Previous and current
files are protected during cleanup, with a two-day grace period for other versions. Measure actual
billable storage including old files and receipts against [Vercel usage](https://vercel.com/docs/vercel-blob/usage-and-pricing).
Review the routes, then the readers, then the workflow. Verify the first receipt before exposing the tab.

### Reuse and permissions

Keep the data private. Verify automated access, professional use, retention and export rights before
operation, and redistribution rights before any wider sharing. This includes Yahoo and its exchanges,
Investing.com, Dukascopy, Stooq, Cboe, index providers, ICE and ICE BofA, LME/Westmetall, DTCC and the
underlying reporting venues. Review constituent rights per FRED series and EIA third-party exceptions.
Retain provider attribution and check the terms of each central bank, Treasury, Japan MoF, ECB,
Bundesbank, BoE, Riksbank, AsianBondsOnline and other domestic sources. A publisher URL or successful
download does not establish a redistribution licence. The investpy instrument directory supplied
benchmark identifiers. No investpy runtime is required.

Run `python -m pytest tests --import-mode=importlib` and the existing Node harnesses. The History
tests also cover disposable-repository rejection, generated bar fixtures and signed fixture sessions.
After all components are present, `python tests/history_export.py` and
`python tests/history_mobile.py --registry --output /tmp/a64-mobile` test generated records only.
