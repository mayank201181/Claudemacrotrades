# Desk health (13 Dec 2026)

Owner's ask: the Macro Desk app is to be his one daily place, so every tab must be verifiably current.

## What runs

- **GitHub job `Desk health`** (`.github/workflows/desk-health.yml`, `scripts/desk_health.py`): at :23 and :53 every
  hour, and right after the 06:07 SGT desk-jobs start. Checks Technicals, Hybrid, Vol, Drivers, Countries, CFTC,
  Trend, History, foreign equity flows, Alt data and Asia flows. The previous FX close is due from 07:15 SGT.
  CFTC has a six-hour grace after the scheduled release. From 16 Dec 2026, Monday positions are released on
  Wednesday and Wednesday positions on Friday, subject to holiday exceptions. Eligible late jobs are retried on main with
  `GITHUB_TOKEN` (no Claude run, no safety-check prompt): never while a run is queued, running or under 45 min old,
  at most 3 per workflow per Singapore day. Vol is re-run whenever it is older than Hybrid (a dispatched Hybrid run
  starts no `workflow_run`). A tab that is current but still has 10 or more lines one session behind
  (`source_lag` / `no_new_fx_observation`: the 06:07 run beat the sources to the New York close) is re-run once per
  Singapore day from 08:00 SGT, inside the same cap; Vol's waits for a Hybrid run started in the same round. Publishes `health-data/health.json`: dates, counts and series ids only, no levels.
- **Report-only checks** cover the Seasonality artifact and the Moves file beside it (the Movers tab, since 23 Dec
  2026) after 20:00 New York on desk FX sessions, the weekly Analogs edition after Sunday's 02:37 UTC run plus its
  75-minute window, and 4H Technicals using the app's three-hour limit (30 hours on Saturday and before 23:00 Sunday
  UTC). 4H is re-run once 75 minutes old. Seasonality's publisher, which carries Moves too, is dispatched when History
  has finished a newer session than the public edition (22 Dec 2026). Analogs never requests a dispatch.
- **Next 2 days** (the first view of Watch, 26 Dec 2026) is behind after 14 hours without an edition and is then re-run. A source it
  could not read is a warning.
- **Money due** (the third view of Watch, 28 Dec 2026) follows the same 14-hour rule and is then re-run. A source that
  was not read, or whose earlier rows are carried, is a warning.
- **No extra tab**. `site/health.js` puts “⚠” on a button for a late or missing publication, a failed job or an
  unknown check. Flows is on Drivers, Moves on Attention. The 4H feed is on both Technicals and Trend. A missing or
  invalid receipt, a timestamp more than five minutes ahead, or over two hours without an update (four missed
  half-hourly checks) means freshness is unknown. The tooltip distinguishes this from a late publication. A re-run is
  shown only when the repair log confirms a dispatch on that check.
- **Morning check 07:55 SGT** (Claude task, see STATUS): reads `health.json` and the database-fed tabs (Themes,
  Trades, Grok, Positioning, marks) and emails the owner only when something is wrong or newly broken.
  Trades and marks are frozen on purpose since 27 Dec 2026 (row `trade_upkeep_stopped` in `dash.config`, STATUS Open
  items 134): their old dates are not a fault while that row exists.

## How the 06:07 SGT start works (since 14 Dec 2026)

The Claude task commits only `trigger/last.txt` (message "desk jobs trigger ...") on its own `claude/...` working
branch and pushes it. `desk-jobs-marker.yml` dispatches `desk-jobs-trigger.yml` on main, then deletes the marker
branch (and closes any PR from it) when its only change against main is `trigger/last.txt`. The earlier push to branch
`desk-jobs-trigger` was blocked by the safety check on 13 and 14 Dec; that branch still works as a manual fallback.
GitHub schedules cannot replace this: in this repo they fire hours late, and in the 06:xx SGT hour mostly never.

## History

The 06:07 SGT marker dispatches `history.yml` on main with `mode=append`. While the marker branch still carries
an older dispatch list, `history-marker.yml` reads the file at the triggering commit and sends the missing dispatch.
The bridge never executes code from that branch. A push to main changing `history/**` or `history.yml`, or a manual
dispatch without a mode, requests a full backfill. Writes use the History workflow's OIDC identity.

Desk health reads two step names from the last successful main run. The first carries the attempted session,
series count, stale count and failure count. The second counts distinct series that failed or were overdue
after the publisher's normal lag. It includes the top three sources by affected series. A failed series that
is also overdue counts once. Infrequent trading and a lack of eligible prints carry no penalty. A failed tape
still counts. The History tooltip gives the counts. The button itself never shows counts.

An older run or an invalid second marker leaves the stale and failed counts separate. A missing or invalid
first marker means the check failed and does not authorize a retry. A failed or overdue run is red even when
the last successful count was zero. Automatic retries always use append mode and the usual cap. A delay or
failure at an individual source only raises a warning. All histories and detailed receipts stay private.

## Status words

- `ok` current: carries the due session; only known, labelled publisher lags (ECB AAA curve, BoE/RBA/MOF yields,
  DTCC print depth, retained DE yields).
- `warn` current, with gaps: the tab is current but some lines lag beyond those (listed). For Countries this lists
  headline lines whose last fetch failed (the page shows them "kept") and lines a release behind their usual lag
  (`source_map.csv` `release_lag_days_median_8` + one period + 14 days).
- `fail` means a publication is behind or its check failed. A failed job can also set the overall status to
  `fail` when its last published data still passes. The button checks both the tab and the job. Only a
  nonempty `repair` field requests a retry, subject to the limits above.

## Found on 13 Dec 2026

- CFETS (`www.chinamoney.org.cn`) needs TLS legacy renegotiation: CNY fix and five 3m forward-point lines were
  "kept" from 27 Nov. Fixed in `countries/fetch_all.py` (`LegacyTLSAdapter`).
- The push to `desk-jobs-trigger` runs the workflow file on that branch, which was older than main: Trend labels were
  never dispatched by it. The trigger branch must carry main's `desk-jobs-trigger.yml`.
- Publisher blocks from cloud addresses (HTTP 403: RBNZ, BSP, BPS, NDC, KRX and others) keep about 100 headline
  Countries lines "kept" on any given run; the list varies run to run and is in `health-data/health.json` (the morning check emails new ones).
- `countries.json` rows now carry `e`, the short reason of a failed fetch.

## Countries: BIS outage (24 Dec 2026)

The BIS data API answered HTTP 503 from 23 Dec 2026 on, so every BIS line (policy rates, effective exchange rates,
credit, house prices, central bank assets, FX turnover) kept its old value. When the API gives no answer or a 5xx,
`countries/bis_bulk.py` reads the same datasets from BIS's own bulk files (`data.bis.org/static/bulk/`). A bulk policy
rate can be a day older than the value already shown: that value is kept, with "Upstream observation date went backwards".

## Foreign equity flows

The 06:07 SGT marker includes `flows.yml`. Scheduled collections at 12:37 UTC and 22:37 UTC daily follow
the Asian and European NAV windows. The later one also catches the completed New York FX cut.
These are polling times. Each origin's actual as-of date, calendar and publication lag determine freshness.

When both `flows/build.py` and `flows/audit.py` are present, Desk health sets `CHECK_FLOWS=true` and reads
`flows-data/flows.json`. The 12:37 UTC collection is due by 13:45 UTC and the 22:07 UTC marker run by
23:15 UTC. A missed collection or invalid receipt requests the usual bounded retry. On an on-time run, late
sources are warnings unless every covered origin is behind. A stale covered origin requests at most one extra
refresh per Singapore day from 08:00 SGT within the same cap. This catches a Technicals vault that finished after
the first collection. A failed check marks the Drivers button, retaining any existing Drivers alert.

The existing Technicals restore step opens its encrypted FX history under `NY17_TECHNICALS_ROOT` outside the
checkout. The collector only reads it. Missing coverage, USDJPY, EURUSD, GBPUSD or DX-Y.NYB history blocks publication and leaves
the last release in place. No fund inputs go into that cache.

The publisher reads the previous aggregate from the exact branch head. A fresh, isolated Git work tree stages
the audited aggregate and a static Vercel deployment opt-out. Before a fast-forward push it compares the
commit bytes with the audited output, rejects extra files and checks report and origin dates for regression.
No fund-level records enter public artifacts or commits. Reverting the collector disables publication and its health
check. Reverting this change removes collection, dispatch and monitoring without touching the last aggregate.


### A68 prospective collection

The workflow uses the A52 identity verifier with a flows-specific audience and its own private Blob path.
Only the main flows job can reserve an observation. One reservation covers the marker and fallback runs
from 22:00 UTC through 11:59 UTC the next day. The midday pass reads the book without reserving a day.
The collector reuses the two approved SPDR workbook rows. Unapproved classes produce no requests.
The first observation establishes a baseline. A second distinct valuation can produce a change. Same-day
duplicates never add flow. A failed slot may leave a gap, in which case the next observation resets the base.

Temporary inputs are outside the checkout with mode 0600. The private route verifies monotone appends,
a conditional write and its read-back. If private restore fails before any capture, historical collection
can proceed. A missing previously published prospective record fails the comparison against the last release.
A class refusal from MUFG stops the remaining requests to that host. See the aggregate coverage status for
registration, failures and refusals. A successful run may still have incomplete issuer coverage. No new key
or login is required by the code. Access and deployment are untested until the first approved main run.

## NY 17:00 FX close comparison

The Health tab compares the last completed, published FX close and its **observation date** across
Technicals, Hybrid, Vol, History and Drivers. The minimum overlap on 18 December 2026 was 106 FX pairs.
Eleven spanned all five tabs. New shared pairs in the pinned files are included automatically.
An absent observation is distinct from a pair outside a tab's universe.

- The cutoff is 17:00 America/New_York. Weekends, 1 January and 25 December are closed. During the
  normal Singapore morning publication window the previous, just-ended edition reads **Updating**.
  Local currency holidays can explain differences in session dates. A stale or missing close never
  votes with a fresh one. Noon substitutions, intraday marks and unverified or masked rows are excluded.
- A/B/C labels identify equal values at nine significant digits **within one date**. A small difference
  is visible even when it falls within five log bp on a 0.1 bp grid. A wider difference in **any** pair
  of observations raises a flag. Five bp is an operational tolerance for differences in quote source.
  Several calculations share the same inputs, so the largest group is not proof of a correct close.
- A date split, stale close or wide difference feeds the existing warning list. The canary never
  dispatches a repair. The weekly change compares flag counts for the same membership exactly seven
  calendar days earlier. Only complete observations enter the comparison. The desk pack and bundle 2g
  carry a dated count with up to six affected symbols. Checks expire after two hours or a new NY close.

### Receipt boundary

Each main-only producer selects one close from its final inputs into an owner-only file under RUNNER_TEMP.
History uses the accepted private index and selected columns. Drivers uses its completed hourly observations.
Technicals reads the daily state used by the indicators. Hybrid and Vol use the same final series loaders as
their calculations. The private file is removed by an isolated standard-library step. That step derives a
domain-separated HMAC key from the existing 32-byte vault secret, then scopes comparisons by symbol and date.
Separate tags cover quote equality and membership in an unordered tolerance band. A key change disables
price comparisons until all runs agree on the version. There is no unkeyed low-entropy price digest.

Only the derived receipt is uploaded as a separate seven-day Actions artifact. Its tab, run and attempt
must match the successful main workflow. Each public producer is also bound to the exact bytes of the
primary publication. History uses the successful run selected by the existing count receipt. The Health
job has no access to the cache key or raw inputs. It validates artifact provenance, contents and timing,
then publishes only status codes, dates, counts, ids and group letters. Existing publication permissions,
schedules and data-branch file lists are unchanged. A missing, failed, outdated or mismatched receipt
shows incomplete coverage. Until each producer runs the new step, expect partial results.

Run `python -m research.c17.close_replay` to verify the current public overlap without private inputs.
Run `python -m pytest -q tests/test_c17_close_health.py` and `node --test tests/c17_close_health.test.cjs`
for generated marks and offline UI checks.
