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
