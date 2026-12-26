# Claudemacrotrades — Macro Desk

Private dashboard for the daily Macro Takeaways digests (Fable 5.2 and Opus 5.6): themes by date,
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

### Attention Scanner

[The shared score](research/c11/README.md) ranks each observation against its own prior history.
Technicals, CFTC, Countries, Analogs and Vol have a separate Attention pane. The choice persists
per tab. A matching `?view=vol&sub=attention` opens it after the normal access checks. The tabs
read optional `attention.json` files on their respective data branches. Technicals combines daily
and weekly with `technicals-h4-data`. Trend retains its own strip and Hybrid its 1Y shortlist.
Expired rows remain visible with their age.

Vol ranks completed IV readings (Vega) and 1W/1M ATM straddle cost divided by the same trailing
range (Gamma). The scanner takes unrounded samples from the existing snapshot engine. Missing
sessions retain their place in the 5- and 21-session changes. Each history has an independent
top 50. The full-history rows enter the desk competition. Vol has no directional spot mapping,
so the forward-return coverage check and catalyst prompts exclude it. See the
[public replay script](research/c16/spot.py) for a check using named Cboe indices via Yahoo Finance.

The 06:07 Singapore marker also dispatches `attention.yml` on main. It collects the public extremes
and moves comparisons in temporary storage while the morning jobs run. It waits for the Hybrid,
Technicals and Trend dispatches and for Vol after Hybrid succeeds, until 06:35 at the latest.
A direct dispatch with a blank start time refreshes immediately from available tab editions.

The workflow writes `desk_attention.json` and `desk_attention.txt` on `attention-data`.
Only current observations qualify. The strongest score per instrument wins, with other tabs named
on the same row. The best 2 eligible rows of each dashboard tab (CFTC, Trend, Technicals, Countries,
Analogs, Hybrid and Vol) take seats in the top 20. A row carries `floor=true` if needed to qualify.
The remaining seats go by score. Each tab gets at most 8 of the top 20 and 20 of the 50 kept.
The notes above the list are folded; the line that opens them gives the build time and any missing or expired source.
If all sources fail, the previous edition retains its original date. Desk pack B and bundle section 2g
read the same text and withhold it when over 20 hours old (so a failed morning publish never passes yesterday's rows on). Sync the project-folder copies of
`scripts/deskpack/deskpack.py` and `scripts/bundle/bundle.py` together after review and merge.
See the [offline replay](research/c11/desk.md) for checks and coverage rules.

A percentile ranks the reading, not the market: an extreme count or a strong ADX sits near p100 at a low as well as at a high.
So Technicals counts its extreme studies by end (`n_low`, `n_high`; ADX and Range / ATR have none) and names the end in the
label and the reason, and the page colours that signal. Each desk row also gets `places`: the last close of every market it
names, 0 to 100 between the lowest and highest close of 52 weeks, drawn as a bar with ▼ LOW in the bottom fifth and ▲ HIGH in
the top fifth. `attention/place.py` adds them to the two finished JSON files, from the Technicals edition, else the row's own
tab, else (funds and indices only) Yahoo's daily closes. A close that misses a session prints its date. They cannot move a
score, a seat or the digest text, and a market nobody has gets no bar.

Since 26 Dec 2026 a market that has sat near its 52-week low or high for unusually long says so first (`attention/stays.py`,
study C23). A stay starts at the first close in the outer tenth of the past 252 closes and ends after three closes in a row
more than half an average daily range beyond it. The sentence (`plain` on the row) appears only where at least four in five
past stays on that side ended sooner. `stay` holds what the opened card shows: past stays split at today's day count, the
market's positioning, season, analogs, momentum and company, today's regime, and the dates of the past stays. Past stays are
frozen in `attention/stays_history.json.gz` (cut 24 Dec 2026, changes only, no price levels). `attention/stays_feed.py` reads
the closes since. Currencies have two years of hourly closes there, so export a new file before the end of 2027. Not
counted: USDIDR and USDMYR (the study used a midday fixing), real and non-US yields, and NZDSEK (no daily feed in this job).

### Next 2 days

The first view of Watch since 26 Dec 2026. `nextdays/` lists the coming releases that have moved markets in the past, the up to
three markets each one moves most over the next day, and what is unusual in them now. See [docs/next2days.md](docs/next2days.md).

### Movers

A main tab since 25 Dec 2026, before that the Moves view of Attention (code comments may still say so).
`seasonality/moves.py` runs inside the History job and writes `moves.json` to `seasonality-data`: about 350 markets, each
with its move over 1, 2, 5, 10 and 20 sessions and that move divided by the market's own usual day. Its docstring holds
the formula. The file carries moves, dates and counts, never a level. `seasonality/moves_feeds.py` reads the official
files that History does not store (central banks, the ADB, the LME price table, SGX, Eurex, ASX). Germany, France, Italy and
Spain come from Eurex bond futures at the 17:15 Frankfurt settlement, priced off the bond that is cheapest to deliver, because
the Bundesbank's yields are midday fixings; Australia's 3Y and 10Y and the Australian and New Zealand bills from ASX futures.
Eurex answers one product and day a call, 30 seconds apart (about eight minutes a run), the Bank of Korea ten rows a call, ASX
one report a day and the Swiss National Bank five days, so `moves_kept.json` beside `moves.json` keeps the daily changes and a
run asks only for new days. `seasonality/moves_swaps.py` reads the swaps from DTCC's trades instead of taking History's
medians, which a few large private trades can pull 30bp or more off the market. `site/moves.js` draws it. To add a market, add
its History id to the lists at the top of `moves.py` (a swap to `SWAP_CURVE`), a reader to `OFFICIAL` in `moves_feeds.py`, or a
future to `EUREX` there.
`tests/moves_browser.cjs` checks the page at three widths.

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

### History sources after the cloud access refusal

The active catalogue is `history.extensions.universe()`. The original identifiers and links
in `history/catalog.py` also serve as the migration manifest. Run
`python -m history.check_investing --include-other` for an offline count of the 102 former
primary slots. The job makes no Investing requests. A local analyst with authorized access
may opt into secondary comparisons with `A64_LOCAL_INVESTING_COMPARISON=1`. That switch
has no effect in CI. The old provider can neither supply a primary nor fill a gap.

Deploy the compatible History reader before the writer. The store may retire only the 39
explicitly mapped, empty government slots when the official tenor retains both search keys.
A populated vendor history requires separate reconciliation. No vendor observations move.
Existing official tenors retain their own units, coverage and identity. Search by the
former ticker or vendor number. A dedicated replacement keeps its ticker and unit.

| Former slots | Primary and convention |
| --- | --- |
| 39 existing government tenors | US Treasury par, Japan MoF constant maturity, RBA F2, ChinaBond government YTM, Bank of Canada, Norges Bank, MAS and AsianBondsOnline. These are generic tenors. The table identifies their construction. Changes are in bp. |
| 4 German, 4 UK and French, 3 Italian | Bundesbank BBSSY current issues, Refinitiv international bond yields via Sveriges Riksbank SWEA, and Bank of Italy BMK0200 MTS benchmarks. SWEA publishes the next Swedish banking day and omits the precise cut. Expect Italy's daily observations in a monthly batch around the 15th of the next month. |
| 8 Asian benchmarks | HKGB HKD 5Y, three BNM traded MGS closes and four TPEx EBTS tenors. Taiwan uses only dates with trades. Read one shared workbook per date from the TPEx monthly archive, then 35 days on append. Never carry a zero-volume quote. |
| 7 cash indices | China Securities Index for CSI300, Yahoo Japan for TOPIX and Yahoo Finance for FTXIN9, HSTECH, KOSPI200, PSEI and SET. Snapshots can begin with a single close and accrue on subsequent runs. |
| 2 spot metals | Dukascopy XAUUSD and XAGUSD BID, last active quote in the hour ending at 17:00 New York. Close only. |

Full runs extend Taiwan back toward 2006 for up to 45 minutes per run. They recheck the
recent reports and the last trade of every tenor, then skip the archive intersection
already covered by all four. An old timeout ends that scan at a logged boundary.
An access denial or unrecognised format fails closed. Keep the stored tenors unchanged.
Reported row counts measure trades, so the four tenors can differ substantially.

SET and FTXIN9 show `below_depth` with one stored close and remain subject to the
normal calendar. Yahoo hourly snapshots cannot establish the SET closing auction or
the FTSE China A50 daily cash close. [EODData terms](https://www.eoddata.com/about/terms.aspx)
restrict automated site downloads and commercial use. Retain only observed daily closes.

NZON follows the [RBNZ B2 interbank overnight closing rate](https://www.rbnz.govt.nz/en/statistics/series/exchange-and-interest-rates/wholesale-interest-rates)
(INM.DN.NZK). A publisher denial remains visible. [BIS D.NZ](https://stats.bis.org/api/v1/data/WS_CBPOL/D.NZ?format=csv)
reports the policy OCR from 1999-03-17. Neither it nor NZFBF's compounded OCR index
can fill the interbank series.

The remaining 35 instruments have no approved equivalent. They stay searchable below other
results with the exclusion reason and former link. They have no shard, retry or daily failure
charge. A temporary failure on an active route still counts. A fitted spot curve, an individual security or a futures contract with a different roll
cannot stand in for a missing benchmark.

Check the **Former Investing series** table in the next authorized History job summary.
It exposes only per-source counts for aliases, direct routes, exclusions, failures, checks,
mismatches and earlier-source segments. The receipt holds detailed provenance and partial
archive warnings. Use the 2 bp yield and 0.25% cash-index tolerances. Germany's midday
reference can differ from SWEA, and BNM's indicative yields can differ from actual trades.
Retain those discrepancies. Hong Kong 10Y can extend left with HKGB only after verifying
the join against ADB, including the original stored boundary, and the preceding session.
The US H.15 comparison is a republication of the Treasury series. TOPIX and each metals
archive have a six-minute collection budget to protect the daily refresh. Short histories
and upstream gaps remain visible in coverage. Confirm commercial use and retention terms
for CanDeal DNA, Refinitiv, ADB's third-party providers, HKGB, TPEx and each index venue.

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

### History accuracy

Deploy the accuracy-aware reader and validator first. Open the private History footer for counts
by check and the ten largest absolute FX close gaps. The check record on each instrument gives
the window, sessions tested, skips, failures, worst signed breach and date. The ticker, chart and
download headers surface unresolved issues. Accuracy is separate from publication lag and job health.
Only counts with fixed check and publisher names go to the Actions summary.

The writer audits the actual selected files in memory, including valid files retained during an
outage. It never fixes, fills or excludes a quote. The first audit and every backfill cover the
whole file. Appends include all new observations and recheck at least the previous 20 rows and
20 venue sessions, with older context for rolling bands. This leaves the ten-session revision
boundary intact. The separate last-20 report ends at the scheduled close for each venue.
A publisher outage or a missing overlap earns no pass. The private index keeps earlier unresolved
breaches separately so that a clean tail cannot erase them. The private receipt contains the
complete list of material gaps and the run's counts and FX ranking. The footer preserves the last
full counts and ranking across appends to the same catalogue. To identify a possible suspect FX
leg, require the other venue's triangle to close, two same-cut quotes to agree within 10 bp and
the remaining quote to diverge by more than both 10 bp and the cross's allowance.

| Test | Trigger and interpretation |
| --- | --- |
| FX | Compare the direct open and close against the corresponding two dollar legs at the New York roll on the same session. Allow 5 bp for G10, 30 bp for onshore or NDF exposure and 12 bp otherwise, plus half a pip on each quote for rounding. A JPY pip is 0.01. No leg extrema are combined. Earlier noon or reference fixes are excluded. |
| Identities | Require both same-day inputs. Computed crosses and duplicate prices allow 1e-8 bp of arithmetic noise. Inverses allow half a pip per quote. Rate identities and equivalent tenors allow 0.01 bp after unit conversion. Aliases for related instruments alone never establish equivalence. |
| Integrity | Require ordered unique venue dates and valid candle bounds. Allow signed rates, points and eligible energy prices. A scale factor of 99 to 101 in either direction suggests a unit error. A native candle span over 10% of the absolute open in FX or 30% otherwise catches extreme wicks even if the close recovers. Skip roll sessions for this range test. |
| Jumps | Compare the move with the prior 60 one-session moves, with at least 20 for the rolling test. Flag deviations beyond eight scaled median absolute deviations or the fixed limit. The rolling threshold has a one-quote noise floor. Fixed limits are 5% FX, 15% price, 50% volatility, 50 bp yield or 100 pips forward. An observed roll is labelled separately. |
| Confirmation | Match date, cut, units and instrument. Allow 10 bp for FX venue spreads, 2 bp on yields, 2 pips on points and 0.25% elsewhere. To confirm a jump require both endpoints, agreement within twice the quote tolerance, the same direction and at least half the move. Missing evidence is unconfirmed. |
| Fresh reread | Stratify by asset class and shuffle using seed 20261213 and the business date. Aim for 20 comparable latest closes within 40 draws. Only floating-point tolerance of 1e-10 is allowed. Fresh public requests use a closed list of routes, bounded reads and no credentials. |
| Rates | Allow 15 bp for a cash benchmark versus its corresponding official tenor because fixing and remaining maturity can differ. Skip incompatible fitted zeros. Flag a missing internal node or an excursion over 50 bp outside both immediate neighbours. Test swap spreads per market, family and tenor with a 30 bp minimum band. |
| Traded forwards | Use matched single-payment or zero OIS inputs at the exact tenor for an internal parity test only. Compare annualised basis in bp with a 10 bp minimum band. No calculated forward levels enter History. Skip bucketed maturities and missing inputs. Check sign beyond 50 bp annualised carry when basis cannot explain it. Check increasing absolute points across the same provider's carry tenors. |
| Futures | Compare like units for Brent, WTI, gas, gold and silver, excluding known rolls. Use a 100 bp minimum basis band for storage and delivery differences. Skip unverified grades. |
| ETFs | Match consecutive return endpoints against the tracked index. Flag a gap over 50 bp or a 60-session correlation below 0.90. Only verified same-listing, same-currency distributions on the ex-date can explain a gap. Skip unmatched benchmarks. |
| Volatility | Require 0.01 to 150 annualised vol points, a broad scale check. Same-date and tenor triangles must imply correlation in [−1, 1] within 1e-12. Sparse prints may be asynchronous. |
| Coverage | Recount rows, endpoints and missing session runs. Reconcile the prior gap count on unchanged shards. List runs longer than the longest scheduled closure on the venue calendar. Print-driven series have no daily availability requirement. |

Basis and swap bands use the preceding 252 common observations, require 60, and take the larger
of the stated floor and six scaled median absolute deviations around the median. The scale factor
1.4826 gives a normal-equivalent dispersion estimate. Generous widths limit sensitivity to market
regimes, settlement conventions and single bad observations. A flag calls for source review.

Supplemental references include Nasdaq, TWSE, China Securities Index, Nikkei Indexes, FRED,
the New York Fed, Federal Reserve H.15 and US Treasury. Check professional use, automated access
and redistribution terms before expanding access. Some have short or rolling publication windows.
A republication checks transcription but cannot independently verify the publisher's own input.
Run the offline regression suite with `python -m pytest --import-mode=importlib tests/test_history_accuracy*.py`.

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
