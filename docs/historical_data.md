# Historical data (A64)

Open **Analytics → Historical data** just after CFTC or use the
[signed-in view](https://macro-desk-lake.vercel.app/?view=history).
Every [private read](../site/api/history/read.mjs) requires a valid Supabase session and desk
membership. Even approved whole-dashboard devices cannot access this view by share link.
History uses private Blob storage and needs no separate database tables or migrations.
[The repository work log](history.md) covers changes to the desk over time.

## Trace a reading

Search by instrument, name or alias and select a date range. The initial preset is one year.
The linked publisher and comparator beside the as-of date also appear in XLSX and CSV headers.
The source note locates a ticker, contract or tenor, or names the inputs to a derived series.
Check the source periods for the earlier segment and the primary feed. The first complete candle
can come later. A link identifies the quote or publication. The desk applies its own cut, units
and pooling rules.

- **FX.** Sessions end at 17:00 New York. [The reader](../history/sources.py) uses the Technicals hourly
  validation, including daylight saving, and avoids daily Yahoo currency bars. An older H.10
  noon or ECB reference segment is a labelled fixing. A synthetic cross uses synchronous USD
  closes and has no intraday extrema.
- **Rates and volatility.** Rates use bp where labelled. An official reference curve can differ
  from a traded benchmark. The SDR swap median is a single late-session observation. Print quantiles do not
  represent OHLC. [The print reader](../history/feed_tapes.py) uses the A45 pool and observation
  date for FX ATM estimates and allows for publication lag.
- **Prices.** Use raw closes. Unadjusted vendor front futures remain separate from cash and fund
  prices. A switch needs dated-contract evidence. Earlier expired contracts can have gaps.
- **Comparison.** The [overlap audit](../history/engine.py) records differences above 0.10% for
  FX, 2 bp for yields and 0.25% for other prices and volatility indices. The FX badge concerns
  the expected same-cut close. The receipt keeps overlap, exceptions and conventions.
  A mismatch or outage alone never authorises filling with the comparator.

## When a reading is late

The [page](../site/history.js) distinguishes a quote's age from missed publications. Acquisition
requests through the latest completed session using the desk calendar and local close. The
private index carries the next 15 cutoffs and allowances. The page deducts the publisher's
normal lag and flags the first session overdue. A separate [release clock](../history/release_clock.py)
can make an observation due between market closes. See [the local deadlines](../history/release_times.md).

- [Publication policy](../history/publication.py) defaults to T+0 and lists T+1 publishers and
  same-day exceptions. RBA F2 government curve yields and free SONIA via FRED use T+2.
- SNB Confederation yields arrive monthly on the first Swiss banking session for data through
  the prior SIX month-end. EIA spot assessments arrive weekly through Tuesday. Recheck the
  [EIA release calendar](https://www.eia.gov/petroleum/supply/weekly/schedule.php) each year.
  Explicit Thursday exceptions currently extend through 2027.
- DTCC volatility estimates, swaps, traded forwards and TPEx use their last qualifying print
  outside the daily stale count. More than 60 sessions without a print is illiquid.
  The A54 daily and annual depth tests still apply where required. Missing inputs, denied
  access and invalid reports remain failures. An RBNZ B2 denial counts as a failed update.
- Current results lead within filters. Stale, failed, illiquid, sparse and empty records
  remain visible below them. Unresolved checks and quarantine also move rows down.
  The detail, chart and download headers explain missing releases or unresolved issues.
- Roll out a compatible reader and validator before writing new clock fields. Older metadata
  remains readable until a successful publication replaces it.

## Reading, charting and exporting

The browser requests the index on first use, a versioned file for an individual series on
selection and [the pinned chart library](../site/vendor/lightweight-charts-5.3.0/) for charts.
Multi-series views can load several files. Data stays in page memory. Signing out reloads the page.
The table and exports keep daily resolution. [The chart](../site/history-chart.js) switches to
weekly bars after two years and monthly after twenty years, including long Max ranges.
[The export writer](../site/history-export.js) builds the fixed workbook locally, including the
aligned Closes sheet, without an external library download or data upload.

## Former Investing sources

After cloud access to Investing was refused, the desk replaced the original primary feeds.
The active catalogue comes from [extensions](../history/extensions.py), via `universe()`.
[The base catalogue](../history/catalog.py) also keeps the original identifiers and links for
migration. The offline inventory command is `python -m history.check_investing --include-other`.
At the 27 Dec 2026 revision it counts 102 former primary slots, split into 39 aliases, 28 direct
routes and 35 exclusions.

The scheduled job makes no Investing requests. [The route resolver](../history/replacements.py)
allows an authorised local analyst to opt into secondary comparisons with
`A64_LOCAL_INVESTING_COMPARISON=1`. It ignores the switch on CI and GitHub runners.
The old provider cannot supply a primary or fill a gap.

Deploy the compatible reader before the writer. [Storage checks](../site/lib/history-store.mjs)
allow retirement of only the explicitly mapped empty government slots when the official tenor
retains both search keys. Populated vendor histories need separate reconciliation.
No vendor observations move. Existing official tenors keep their units, coverage and identity.
Search by former ticker or vendor number. A dedicated replacement keeps its ticker and unit.

| Former slots | Primary and convention |
| --- | --- |
| 39 existing government tenors | US Treasury par, Japan MoF constant maturity, RBA F2, ChinaBond government YTM, Bank of Canada, Norges Bank, MAS and AsianBondsOnline. These generic tenors show their construction. Changes are in bp. |
| 4 German, 4 UK and French combined, 3 Italian | [Bundesbank BBSSY current issues, Refinitiv via Riksbank SWEA and Bank of Italy BMK0200 MTS](../history/europe_benchmarks.py). SWEA publishes next Swedish banking day with no precise cut. Italy releases daily observations in a monthly batch around the 15th of the following month. |
| 8 Asian benchmarks | [HKGB HKD 5Y](../history/asia_benchmarks.py), [three BNM traded MGS closes](../history/malaysia_benchmarks.py) and [four TPEx EBTS tenors](../history/em_benchmarks.py). Taiwan uses trade dates only. One workbook per date from the monthly TPEx archive serves all four tenors. Append scans 35 days. No zero-volume carry. |
| 7 cash indices | [Listed routes](../history/listed_replacements.py) use China Securities Index for CSI300, Yahoo Finance Japan for TOPIX and Yahoo Finance for FTXIN9, HSTECH, KOSPI200, PSEI and SET. A snapshot may begin at one close and grow. Verified earlier segments are separate. |
| 2 spot metals | Dukascopy XAUUSD and XAGUSD BID. Last active quote in the hour ending at 17:00 New York, close only. |

**Taiwan.** Full scans work back toward 2006 for up to 45 minutes per run. They recheck recent
reports and the last trade for every tenor and skip only the interval already covered by all four.
A timeout on older data sets a logged boundary. A denial or unknown format fails the panel and
preserves the stored tenors. Row counts can differ because trading days differ.

**SET and FTXIN9.** With a single close they show `below_depth` and remain on the usual calendar.
Hourly Yahoo snapshots cannot establish the SET closing auction or FTSE China A50 cash close.
Keep observed daily closes only. The previous source review flagged restrictions on automated
site downloads and commercial use in the [EODData terms](https://www.eoddata.com/about/terms.aspx).

**NZON.** Use the [RBNZ B2 interbank overnight closing rate](https://www.rbnz.govt.nz/en/statistics/series/exchange-and-interest-rates/wholesale-interest-rates),
column `INM.DN.NZK` in the [publisher directory](../history/publishers_reference.csv).
The page shows a denial. [BIS D.NZ](https://stats.bis.org/api/v1/data/WS_CBPOL/D.NZ?format=csv)
is the policy OCR, with a start of 17 Mar 1999 reported in the original source review.
Neither that series nor NZFBF's compounded OCR index fills the interbank series.

**Remaining 35.** No approved equivalent is available. They stay searchable below active results
with the reason and former link. They have no observation file, retry or daily failure count.
A temporary failure on an active route still counts. A fitted spot curve, individual security
or differently rolled future cannot stand in for the missing benchmark.

## Review a publication

Check **Former Investing series** in the [job summary](../history/diagnostics.py) of an authorised
History run. Public counts by source cover aliases, direct routes, exclusions, failures, checks,
mismatches and earlier-source segments. The private receipt gives detailed provenance and
partial-archive warnings.

- Use the 2 bp yield and 0.25% cash-index tolerances. Keep differences between the German
  midday reference and SWEA and between BNM indicative yields and trades.
- A Hong Kong 10Y HKGB extension must pass the ADB join, including the original stored boundary
  and the preceding session. H.15 republishes the Treasury series, so it checks transcription.
- The metals archives each get six minutes. TOPIX starts with six minutes. When a span exceeds 365 days
  and at least 20 rows arrive, [the TOPIX reader](../history/listed_replacements.py) extends its
  budget to one hour. Short histories and upstream gaps remain visible.
- Check commercial use and retention terms for CanDeal DNA, Refinitiv, ADB's third-party
  providers, HKGB, TPEx and each index venue.

## Private publication

The registry joins Hybrid, Technicals, Countries and Vol with instrument metadata.
The CSV inputs under [history](../history/) hold identifiers, tenors and publisher references.
Keep observations, personal data, returns, raw reports, credentials and archives out of this
public checkout, including feature branches. The A49 and A51 publication checks still apply.

The [ingest route](../site/api/history/ingest.mjs) verifies the [History workflow](../.github/workflows/history.yml)
identity from GitHub Actions OIDC on main. A manual dispatch defaults to a full scan.
Changes on main to History, Seasonality or that workflow start a full scan.
The 06:07 Singapore [marker](../.github/workflows/desk-jobs-trigger.yml) dispatches append.
An append starting between 17:00 and 17:50 New York waits for 17:50 to give providers time to publish.
Read the History step and [Desk Health](desk_health.md) for the completed New York session,
total, failed and stale counts.

[The writer](../history/run.py) reads sealed research inputs in temporary storage.
Public summaries omit raw diagnostics. Ordinary revisions cover the last ten stored sessions.
A missing bar in a new response and the last good file on provider failure survive.
Full scans can extend the left edge or recover missing internal dates for eligible identical
listings. Earlier observations stay frozen during normal revisions.
[Quarantine review](../history/quarantine.py) has a distinct path for verified corrections.
A change of DTCC convention has a separate retention check in the store.

Under the private Blob prefix `history/v1/`, the active metadata index names one immutable gzip
per instrument with data. Private run receipts are separate. Equal-length JSON columns preserve
precision and use null for absent open, high or low. HTTP gzip lets the browser decode them.
Each compressed file must be below 1,500,000 bytes. Publication checks inventory and receipt,
then advances the SHA-256 index last with an ETag precondition. Cleanup protects current and
prior files and leaves a two-day grace period for other versions. Include old files and receipts
when measuring billable storage against [Vercel usage](https://vercel.com/docs/vercel-blob/usage-and-pricing).
Review the routes, then the readers, then the workflow. Verify the first receipt before exposing the tab.

## Accuracy and review

Deploy the compatible reader and validator first. The private footer includes counts by check
and the ten largest absolute FX close gaps. Per-instrument results give the window, sessions,
skips, failures, worst signed breach and date. Ticker, chart and download headers surface
unresolved issues. Accuracy, publication lag and job health are separate. Public accuracy tables
contain counts under fixed check and publisher names.

[The audit](../history/accuracy.py) checks selected observations in memory, including valid files
retained during outages. The audit itself flags and never repairs a quote. The reader and audit
both withhold quarantined dates. First audits, full backfills and changes to quarantine can
trigger a full review. An append covers new observations and rechecks at least the previous
20 rows and 20 venue sessions, with older context for rolling bands. This leaves the normal
ten-session revision boundary intact. The separate last-20 report ends at each venue's scheduled
close. An outage or missing overlap earns no pass.

The private index retains earlier unresolved breaches separately. A clean tail cannot erase
them. The private receipt carries material gaps, counts and FX rankings. The footer preserves
the last full summary across appends to an unchanged catalogue. If the audit fails, the writer
can publish an index without its accuracy report. Verify the report itself.
See [review and retention](../history/accuracy_review.md).

To suspect one FX leg, require the other venue's triangle to close, two same-cut quotes to agree
within 10 bp and the remaining quote to diverge by more than both 10 bp and the cross allowance.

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

Basis and swap bands use the previous 252 common observations, require 60 and take the larger
of the floor and six scaled median absolute deviations around the median. The factor 1.4826
gives a normal-equivalent estimate. Wide bands allow for shifts in market regime, settlement
conventions and isolated bad observations. Review the source when a flag appears.

Supplemental references include Nasdaq, TWSE, China Securities Index, Nikkei Indexes, FRED,
the New York Fed, Federal Reserve H.15 and US Treasury. Professional use, automated access and
redistribution conditions need review before expanding access. Publication windows can be
short or rolling. A republication cannot independently verify the publisher's own input.

## Permissions

Keep data private. Verify automated access, professional use, retention and export rights before
operation and redistribution rights before wider sharing. This includes Yahoo and its exchanges,
Investing.com, Dukascopy, Stooq, Cboe, index providers, ICE and ICE BofA, LME/Westmetall,
DTCC and the reporting venues. Review constituent rights per FRED series and EIA third-party
exceptions. Keep provider attribution and check the terms of central banks, Treasury, Japan MoF,
ECB, Bundesbank, BoE, Riksbank, AsianBondsOnline and other domestic sources.
A publisher URL or successful download alone confers no redistribution licence.
The investpy instrument directory supplied benchmark identifiers. No investpy runtime is required.

## Local checks

The offline accuracy command is `python -m pytest --import-mode=importlib tests/test_history_accuracy*.py`.
The broader Python command from the original guide is `python -m pytest tests --import-mode=importlib`.
That broader suite includes SQLite checks in [the review-window tests](../tests/test_a59_review_windows.py).
Use the focused checks in the [README](../README.md) for a session that excludes SQL.

The [Node harnesses](../tests/) cover storage, rendering and signed fixture sessions.
Tests include generated bars and rejection checks in disposable repositories.
[Export checks](../tests/history_export.py) use `python tests/history_export.py`.
[Mobile checks](../tests/history_mobile.py) use
`python tests/history_mobile.py --registry --output /tmp/a64-mobile`.
They use generated records. The mobile check also uses public registry metadata and requires
Python Playwright with Chromium. Keep its output outside the repository.
