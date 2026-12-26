# Replaying the Countries audit

The audit freezes code at `6ca027b` and inputs at the countries-data commit in [refs.csv](../refs.csv), fetched by [snapshot.py](../snapshot.py). The code fixes are incremental to `9a73870` (#599). The [second build receipt](rollforward.json) identifies the public build tested after that change. None of the live jobs were dispatched.

## Inputs and reproduction

Use Python with the repository’s Countries and freshness dependencies, requests, lxml, openpyxl and python-dateutil, plus Node. Run from the audit checkout. If that checkout incorporates later code, point `C06_BASE_ROOT` at a clean checkout of the baseline. The public caches must remain outside Git.

```sh
export C06_CACHE="$PWD/../data"
export C06_G4_CACHE="$PWD/../c06-g4-cache"
g=research/c06/g4
python "$g/publishers.py" --fetch
python "$g/check_feeds.py"
python "$g/daily.py" --fetch
python "$g/annex.py" --fetch
python "$g/alternatives.py" --fetch
python "$g/legs.py"
python "$g/rollforward.py" 88fc7de2904b4c3da82a89f6ec2509d5b5d3528d
python "$g/later.py"
python "$g/ledger.py"
node "$g/ui.mjs"
python "$g/summary.py"
python "$g/tic.py"
python research/c06/challenge/euro/check.py
```

The ledger obtains the compact file, snapshot and all public per-country histories by pinned SHA via the snapshot helper. Map and alternative captures use uncredentialled public GETs with an explicit list of permitted hosts. The cache stores the raw responses and checks SHA-256 before reuse. Source results record UTC and short digests where available. Fresh requests will reflect revisions. Use a fresh external cache for a later vintage. Never use a refusal as a reason to impersonate a browser.

To refresh [decisions](../policy/decisions.csv), use the [primary-document procedure](../policy/README.md). For [notices](notices.csv), pass Exa’s public search function and the pinned `countries.json` rows array to `verify(search, rows)` in [notices.mjs](notices.mjs). Write its returned records as CSV with the existing columns. It checks the first official result, publisher domain, reference period and definition. A different result or changed wording requires review. This is supplementary publication evidence only. No application fetcher uses the search service.

## How to interpret the evidence

- [TIC coverage](tic.json) compares the pinned US country aggregate with the Treasury release. Its [country codes](https://home.treasury.gov/data/treasury-international-capital-tic-system-home-page/contact-tic-using-tic/country-names-and-country-codes-reference-lists) distinguish All Countries 69995 from Grand Total 99996. Use release lines 3, 5+10 and 8+13 for domestic securities, Treasury notes and bonds, and equities respectively. The tolerance is USD 50 million per printed line. Separately run `python research/c06/g4/tic.py "$FIX"` against the Countries draft. The only receipt difference should be the count of original descriptions, 72 down to 3 India references left under the exclusion. See [34 supplemental euro-area and national checks](../challenge/euro/README.md) for the treatment of related releases.
- [Feed checks](feed_checks.csv) cover the 818 approved mapped inputs out of 2,915 active source-map rows. Of the 691 matches, 672 use independent readers and 19 replay an existing reader. This input count includes hidden curves, publisher tails and raw inputs. The [visible row totals](summary.json) apply the selected source and add alternatives. Do not add the two counts.
- [Later edition](later.json) checks the public build at 19:10 UTC. The 2,843 values and dates were unchanged from 17:47. Forty rows recovered and 26 moved to retained, including nine India rows. A backward policy update was rejected. The call, TREPS and FX fixing statuses remained OK. This checks retention without independently certifying fixing levels. The remaining decision gaps were unchanged.
- [IMF statistical tables](../challenge/imf/README.md) agree with 214 distinct mapped observations at print precision. The [target-year challenge](../challenge/weo_red/README.md) checks successful, partial and failed January updates to the same WEO edition.
- [Structural fiscal tables](../challenge/imf/structural.csv) compare the dated April releases with a later October appendix. The edition changed for all 62 active cells. These remain outside the same-date corroborations and retain their original access flags. The draft uses a conventional month-end where the publication day is unknown.
- [US press tables](../challenge/us/README.md) cover 32 of the 45 displayed US series where the mapped FRED feed was unavailable. Of these, 25 agree at comparable precision and inventories matched on the second build. October permits remain a vintage question. These checks supplement the original ledger without changing its access classifications.
- [Daily](daily.csv) compares rates by observation date. Fed H.15 uses observations with status A, excluding ND holiday placeholders. Treasury real and nominal columns are distinct. The BoE database agreed with SONIA on 14 Dec, which cannot establish what an intraday licensed source distributed. Historical BIS and ECB deposit rates disagree through 17 Sep 2024. The recent 84 shared observations agree. The older instrument mix remains in history.
- [Alternatives](alternatives.csv) maps G.17 IP to the reference month start and SLOOS to the surveyed quarter start. The raw G.17 unit confirms the newer index base while the displayed annual growth matches. OECD checks on four ten-year monthly averages verify the intermediary convention. The [annex](annex.csv) checks UK credit availability for the past three months, matching the signed series definitions.
- A row labelled `source_blocked` lacks direct verification of its mapped value. Of these, 1,692 were outside approved hosts, 45 received HTTP 503 and five had an unavailable request or secondary attachment. These are access limits in the audit environment. The [blocked list](blocked.csv) names possible public checks without asserting equivalent units or availability. A release notice can coexist with this designation. The Japan MHLW preliminary release and the ZA/NZ current-account reports do not establish exact replacements. UK construction revisions and Canadian permit units also require like-for-like checks.
- [Secondary comparisons](secondary.csv) link 484 distinct country and indicator pairs from the 1,742 blocked rows to 534 comparable checks. The same global FAO observation accounts for 20 of those pairs. Run `python research/c06/g4/secondary.py` after the [US](../challenge/us/README.md), [IMF](../challenge/imf/README.md), [April book](../challenge/imf/april.csv), [ECB and OECD](../challenge/euro/README.md), [World Bank indicators](../challenge/wdi/README.md), [trade rankings](../challenge/wits/README.md), [FAO](../challenge/fao/README.md) and [national releases](../challenge/releases/README.md) replays. This excludes matching earlier years, incompatible units or periods and the later update to US inventories. The remaining 1,258 rows have no same-date corroboration from those eight tests.
- [Calculations](legs.csv) supplement the [ledger](ledger.csv) using public monthly and daily legs. Three Bund averages, five prior two-year yield legs and 147 internal stock, flow or GDP inputs were unverified in the initial ledger. The [supplement](../challenge/public_legs/README.md) recovered 38 calculations, with 50 further internal checks and 67 unresolved. No private market histories were requested. History checks use reference months and a seven-day earlier-date tolerance for daily comparisons, tied midranks for percentiles and published rounding. Public chart agreement is a check on presentation and arithmetic. It cannot independently certify the publisher.
- The `inspect` screen flags numeric rows with no three-month change, no percentile window and no recognized comparison term in the unit. Of 405 rows missing both default comparisons, 210 have one public point, 145 have no public chart, 18 offer another percentile window and 32 have an earlier public print. Excluding India and transformed series leaves 27 eligible public changes. The eight auction calendars use issuer-local dates. Daily dashboard lag counters use sessions before the Singapore date, which can lead a still-open market.
- The 18 next-meeting timestamps were reconciled to the checked-in calendar. Untimed decisions remain unconfirmed throughout the publisher’s local day. The review distinguishes the release date, effective date and last observation. An unchanged Taiwan discount rate and an older Australian target before a hold are not evidence of a wrong level. The pinned US NPL auxiliary source differed at the same date within the documented splice tolerance. No tail was appended.

## Regression suite

Run in the fix checkout with the two external cache variables above. All 63 targeted tests passed, including public history and official source replays. In a fresh clone the optional real-data cases need those caches. [Edge probes](../challenge/g4/edge_after.json) independently checked all 206 India source-map entries, eight protected series under success, repeat and outage, accepted and rejected UK rate changes, January Treasury overlap and auction time zones.

```sh
python -m pytest -q research/c06/test_country_audit.py tests/test_a57_countries.py tests/test_a59_country*.py tests/test_freshness.py tests/test_freshness_provider.py tests/test_country_market_history.py
```
