# C06 · Whole-dashboard audit

**149 findings across 22 navigation tabs and four related views, 39 high and 0 critical.** The ten fix drafts address 143 findings through corrections or visible safeguards. [#599](https://github.com/mayank201181/Claudemacrotrades/pull/599) independently addressed 2 more. 4 remain outside a fix. The largest risks were cross-card contamination, mixed observation dates and threshold arithmetic. The separate [#601](https://github.com/mayank201181/Claudemacrotrades/pull/601) adds the only small upgrade. The other 37 are proposals.

**Review basis.** 16 December 2026, UTC. Code at [`6ca027b`](https://github.com/mayank201181/Claudemacrotrades/tree/6ca027bde8cb4d2ed9a12dcd4545f297efb6fb85). Countries also tested after [#599](https://github.com/mayank201181/Claudemacrotrades/pull/599) at `9a73870`. Alt data compatibility checked after [#611](https://github.com/mayank201181/Claudemacrotrades/pull/611) at `5acdcf8`. Verified brief SHA-256 `5d2eb24959c30ac902f27f79539d80f107818f1eb03522c2bb121836fe89b5b2`. Seed `20261216`. Public data only. Private History and the authenticated tabs were assessed from code, checked-in examples and controlled fixtures. A reproduced failure establishes the code path. It cannot establish how often private records took it.

[Findings and specifications](findings.csv) · [Prior art](prior_art.md) · [Data revisions](refs.csv) · [File hashes](snapshot.csv) · [Consistency](consistency.csv) · [390 px review](ui/README.md) · [C05 ledger](g1/carryover.csv) · [Test record](validation.md) · [Evidence by ID](evidence.csv) · [Tested revisions](changes.csv)

## Coverage and disposition

An issue counts once in its owning group. C/H/M/L refer to issue severity. Upgrade H/M/L refers to value. Follow a group number for its one-page review, the draft for code, or the challenge link for counterexamples and decisions.

| Group | Scope | C | H | M | L | Upgrade H | M | L | Draft | Challenge |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| [G1](#group-1) | Technicals and Trend | 0 | 4 | 9 | 1 | 2 | 1 | 0 | [#602](https://github.com/mayank201181/Claudemacrotrades/pull/602) | [Checks](challenge/g1g6/README.md) |
| [G2](#group-2) | Seasonality | 0 | 2 | 10 | 0 | 3 | 1 | 0 | [#600](https://github.com/mayank201181/Claudemacrotrades/pull/600) | [Checks](challenge/g2g5/README.md) |
| [G3](#group-3) | Analogs | 0 | 1 | 4 | 2 | 2 | 1 | 0 | [#607](https://github.com/mayank201181/Claudemacrotrades/pull/607) | [Checks](challenge/g3g7/README.md) |
| [G4](#group-4) | Countries | 0 | 7 | 23 | 0 | 3 | 1 | 0 | [#609](https://github.com/mayank201181/Claudemacrotrades/pull/609) | [Checks](challenge/g4/README.md) |
| [G5](#group-5) | Hybrid and Vol | 0 | 4 | 9 | 1 | 2 | 2 | 0 | [#605](https://github.com/mayank201181/Claudemacrotrades/pull/605) | [Checks](challenge/g2g5/README.md) |
| [G6](#group-6) | Drivers, Laggards, Flows | 0 | 4 | 10 | 2 | 4 | 0 | 0 | [#603](https://github.com/mayank201181/Claudemacrotrades/pull/603) | [Checks](challenge/g1g6/README.md) |
| [G7](#group-7) | CFTC and Positioning | 0 | 5 | 9 | 2 | 3 | 1 | 0 | [#608](https://github.com/mayank201181/Claudemacrotrades/pull/608) | [Checks](challenge/g3g7/README.md) |
| [G8](#group-8) | Alt data and Asia flows | 0 | 2 | 10 | 2 | 3 | 1 | 0 | [#610](https://github.com/mayank201181/Claudemacrotrades/pull/610) | [Checks](challenge/g8/README.md) |
| [G9](#group-9) | History, YTD, Health | 0 | 6 | 8 | 0 | 2 | 1 | 0 | [#606](https://github.com/mayank201181/Claudemacrotrades/pull/606) | [Checks](challenge/g9g10/README.md) |
| [G10](#group-10) | Feeds and reviews | 0 | 4 | 8 | 0 | 4 | 1 | 0 | [#604](https://github.com/mayank201181/Claudemacrotrades/pull/604) | [Checks](challenge/g9g10/README.md) |
| **All** | **Unique IDs** | 0 | 39 | 100 | 10 | 28 | 10 | 0 | [#601](https://github.com/mayank201181/Claudemacrotrades/pull/601) digest | |

**Per tab.** A shared issue appears on every affected tab below. Use the group table to count unique IDs. Laggards and Flows sit within Drivers, YTD within Trades, and Health across the navigation bar. The [tab counts](counts.csv) include all four.

| Tab | C | H | M | L | Upgrade H | M | L |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Technicals | 0 | 4 | 3 | 1 | 2 | 1 | 0 |
| Trend | 0 | 3 | 7 | 0 | 0 | 0 | 0 |
| Seasonality | 0 | 2 | 10 | 0 | 3 | 1 | 0 |
| Analogs | 0 | 1 | 4 | 2 | 2 | 1 | 0 |
| Countries | 0 | 7 | 23 | 0 | 3 | 1 | 0 |
| Hybrid | 0 | 1 | 5 | 0 | 1 | 1 | 0 |
| Vol | 0 | 3 | 4 | 1 | 1 | 1 | 0 |
| Laggards | 0 | 2 | 2 | 1 | 1 | 0 | 0 |
| Drivers | 0 | 2 | 6 | 0 | 2 | 0 | 0 |
| Flows | 0 | 0 | 2 | 1 | 1 | 0 | 0 |
| CFTC | 0 | 2 | 5 | 1 | 2 | 1 | 0 |
| Positioning | 0 | 3 | 4 | 1 | 1 | 0 | 0 |
| Asia flows | 0 | 2 | 5 | 1 | 1 | 0 | 0 |
| Alt data | 0 | 0 | 5 | 1 | 2 | 1 | 0 |
| YTD | 0 | 2 | 3 | 0 | 1 | 0 | 0 |
| Health | 0 | 3 | 3 | 0 | 0 | 1 | 0 |
| History | 0 | 1 | 2 | 0 | 1 | 0 | 0 |
| Trades | 0 | 3 | 3 | 0 | 1 | 0 | 0 |
| Questions | 0 | 1 | 1 | 0 | 1 | 0 | 0 |
| Voices | 0 | 1 | 0 | 0 | 1 | 0 | 0 |
| Review | 0 | 1 | 0 | 0 | 0 | 1 | 0 |
| Themes | 0 | 0 | 3 | 0 | 1 | 0 | 0 |
| YouTube | 0 | 0 | 1 | 0 | 1 | 0 | 0 |
| Podcast | 0 | 0 | 1 | 0 | 1 | 0 | 0 |
| Grok | 0 | 0 | 2 | 0 | 1 | 0 | 0 |
| Substack | 0 | 0 | 1 | 0 | 1 | 0 | 0 |

### Ten findings to review first

1. **G8-01** Asia flows published 32,634 vendor FX observations across seven currencies. The draft prevents further raw carry. Git history is unchanged.
2. **G10-01** Seven incomplete synthetic cards took the next instrument’s levels. The revised parser kept every readable successor and borrowed none.
3. **G10-02** Four of five terminal-state fixtures became false fills. Explicit MISSED and VOID now leave the fill empty.
4. **G5-14** At fixed strikes, 105 of 396 Treasury counts disagreed with tick arithmetic, including 31 joint counts. All reconciled after the change.
5. **G4-34** The IMF selector forced October back to April. The October tables differ on 52 of 62 retained rows. India remains report only.
6. **G4-02** Indonesia and New Zealand showed policy observations 25 bp below announced decisions. The draft flags affected comparisons pending effective fixings.
7. **G4-03** Six US yield rows missed the latest available Treasury session. Eleven spreads carried an older US leg without saying so.
8. **G2-01** Changing only the units altered selection in 536 of 2,560 seasonal replay settings. All 7,040 tested published moves themselves agreed.
9. **G9-02** A timed 1 January exit before the 08:00 Singapore cutoff could disappear from both years. The corrected replay counts it once.
10. **G1-01** The four-hour grid admitted closed-weekend FX hours and shifted 16 bar labels across clock changes. All 20 sampled fields now agree.

### Ten upgrades ranked by value and effort

1. **G2-11 · S** Put at most six dated seasonal comparisons in the pack, with five prior years and a separate earlier block. Built in #601.
2. **G4-22 · M** Pair each decision with its effective fixing, effective date, prior change and any remaining source lag.
3. **G6-16 · M** Re-estimate Tokyo driver contributions against the preceding US close and show the difference from same-date fits.
4. **G5-10 · M** Compare ATM curves on matched maturities with expiry dispersion, sample dates and forward coverage.
5. **G7-17 · M** Decompose CFTC net changes into long, short and open-interest effects on matched dates.
6. **G1-13 · M** Show how the breadth reading changes when each study family or repeated futures proxy is removed.
7. **G5-11 · M** Show signed correlation shifts, paired samples and multiple-testing adjustments for the scan.
8. **G6-18 · M** Recompute each laggard residual without its largest peer and display current peer coverage.
9. **G3-08 · M** Group repeated analog episodes and flag overlapping continuation periods across methods.
10. **G4-23 · M** Separate first releases, prior values and revisions, with publication times and definitions.

Each upgrade’s proposed fix in [findings.csv](findings.csv) gives its standalone specification. The register starts with critical and high findings, followed by upgrades in value and effort order, then medium and low findings. The order within the same value and effort reflects usefulness across daily decisions. S means a local change. M needs a broader change in calculation, inputs or display. L requires new history or sustained observation.

### How to read the evidence

- **Verified errors** have a public discrepancy, a reproducible code failure or a controlled case that contradicts a stated rule. A missing publisher response alone never qualifies. A blank PR on a proposal means no implementation.
- **Conventions** count as presentation or context findings only where the screen implies a different quantity. Examples include a fixed number of bars, a report-count window, an equal-volatility portfolio, an annual capture cutoff and last-print pricing. The group pages explain which definitions stayed in force. G1-11, G3-06/07, G6-13/14, G7-15/16 and G4-26 are explicit cases.
- **Coverage** reports the frozen public observations, updates found on recheck and the access boundary separately. See the [Countries ledger](g4/ledger.csv), [blocked publishers and alternatives](g4/blocked.csv), [policy receipts](policy/decisions.csv) and [Alt and Asia definitions](g8/coverage.csv). A code draft changes neither the data already published nor the original historical record.

### Cross-tab checks · 1,101 paired observations

The [register](consistency.csv) records 706 matches, 14 policy values matching decisions, 227 common cutoffs and 64 different cutoffs. Another 39 differ in instrument, calendar or calculation, 4 had newer decisions, 27 were withheld, 4 had no counterpart and 16 need private observations. Only the first two counts are like-for-like numerical or field matches. The counts describe the pinned editions.

- All 125 eligible Technicals and Trend daily confluence joins agreed. All 185 CFTC long-minus-short checks and 28 Trend mappings agreed. Positioning’s private history is unverified. A report-count rank and a calendar-window rank need separate labels.
- [US equity flows](g4/tic.json) in the country subtotal exclude international and regional organisations. The Flows study uses Treasury’s broader Grand Total. A published country subtotal cannot serve as an identical substitute.
- [Drivers and Trend](challenge/g1g6/fx_window.json) used different session starts in six of thirty tested FX comparisons. Five differences exceeded rounding. The start-date evidence is public. The missing private closes prevent full revaluation.
- The two Countries views agreed on all 18 policy inputs. Drivers has two-year yield differentials and no policy-rate counterpart. Four official decisions were newer. The later [roll-forward](g4/rollforward.csv) closes the Canada and India gaps under [#599](https://github.com/mayank201181/Claudemacrotrades/pull/599). The other two still require a matching effective series. A meeting date alone cannot replace a fixing.
- [Second snapshot](follow/README.md). Five public branches changed. All 1,101 checks were repeated. Eleven peer scores matched the earlier scan embedded in Trend and differed from a subsequent build on the same observation day. A 0.04 bp difference on the ECB two-year yield disappears at the precision used by Drivers.

### Open work

- **G4-20 · medium · M** Japan wages remained on the previous month after MHLW’s preliminary Monthly Labour Survey was released. Compare the preliminary and final earnings series by reference month, establishment scope and revision history before appending. Keep the release warning until the e-Stat workbook can be checked directly.
- **G4-21 · medium · M** The latest South African and New Zealand current-account releases advanced beyond the retained quarterly balances. The first requires revised workbook history and the second needs the unadjusted quarter and its FX conversion. Revalidate SARB release annex discovery and the Stats NZ quarterly CSV and FX series against the native files. Require unit and seasonal-adjustment overlap for rand SAAR and USD NSA values.
- **G8-13 · medium · M** NSDL initializes subtotals to zero. A malformed equity subtotal followed by a valid total survives as a zero observation. A missing report also bypasses calendar alignment. Review the equity and debt layouts on accessible dated NSDL releases, distinguishing optional categories, true zeros and missing reports. Only then introduce subtotal presence and coverage checks by reporting date. India-specific code left unchanged. This is separate from the Countries policy, call and reference exclusions.
- **G8-14 · low · S** STATUS item 92 and docs/altdata.md promise a market tag on every line. Two EIA and ten Indeed rows have empty tags. STATUS overstates export coverage by one. Correct the coverage wording and agree neutral market tags for the 12 rows before changing digest content. Retain all existing definitions and avoid adding a fictitious economy.
- **Partial safeguards.** Drafts flag stale policy inputs, quarantine demonstrably mixed Positioning history and stop future raw Asia FX publication. They cannot reconstruct an unavailable fixing, guarantee one observation per week in the private producer or remove past vendor data from Git history.
- **Source limits.** The October Fiscal Monitor selector is corrected outside India. The direct PDF request remains unverified after an access failure. Revisions, blocked releases, raw DTCC prints, private History, live ingestion and upstream stored records remain outside verified coverage. No production change, workflow execution, data repair, migration or deployment is included.

---

<a id="group-1"></a>

## G1 · Technicals and Trend

**The daily and weekly vote arithmetic holds. The new four-hour history, display clocks and refresh logic need correction.** Scope is the C05 handover plus the changes through #502, #526 (including closed #509), #543, #550 and #555. The [38-row ledger](g1/carryover.csv) verifies each C05 ID against main at `6ca027b`. **33 were fixed.** TA04 recurred in the new overview and is corrected here. F13 remains a bounded quiet carry that cannot recreate an observed quote. R03 preserves the upper-middle ER and R05 preserves the protected TM1 clock exceptions. Both now have explanatory text. TA07 remains unresolved because public files cannot identify the vintage of every sovereign candle. F02 retries, then publishes with late flags by design.

- **Bar construction.** A [five-market replay](g1/h4_main.json) reproduced all five published confluences at the 16 Dec 15:19 UTC cutoff. The old grid included 146 closed-weekend FX hours for EURUSD and 48 for USDJPY. It also shifted 16 historical bar labels across clock changes, including four in N225. Both FX short-trend ages and one spread differed from independent calculations. [After correction](g1/h4_fix.json) all 20 tested trend fields agreed. The final published bar ends alone would have missed this error.
- **Clocks.** SET was marked current on four-hour bars even after the next local close was due. The provider still ended on 15 Dec. The [real-file check](g1/spot.json) removes it and dates all 98 remaining current digest rows. On the same unmodified inputs [the two views](g1/ui_main.json) put the wrong date on 122 weekly rows and left 97 four-hour rows undated. Trend omitted five alias joins. Refresh retained expired cells. [Fixed replay](g1/ui_fix.json) cleared these defects and reconciled all three change windows. [A move to flat](challenge/g1g6/screens.json) now reads Flat and an unchanged trend stays blank. Neutral flags no longer read as reversals. The selected universe excludes USDTRY and USDHKD, so its coverage differs from the full file.
- **Joined comparisons.** A [later scan](follow/README.md) revised 11 of 21 peer scores at unchanged observation dates. All 21 match the earlier edition that Trend actually consumed. The draft dates that input separately, names the USD sign reversal and labels CFTC windows in weekly reports. The 156-report USD Nikkei sample covered 271 weeks.
- **CFTC clock.** On each of [two public editions](follow/cot_clock.json) all 28 detail flags were still clear after the next report became due. The draft adds the expected report date on the minute, on return and on a new visit. The earlier observations remain dated.
- **Legibility.** At 390 px five new Trend columns measured 17 px each. A single row reached 1,873 px despite no body overflow. The [revised layout](g1/mobile_fix.json) takes at most 242 px per row at 390 px. It also fits 320, 360 and 1,366 px. Legacy TM1 passed before the change.
- **Checks that held.** [Reconstruction](g1/public.json) matched 2,272 tally checks and 3,266 clocks across 23 studies and 142 markets. Of those markets 125 were fresh, 16 late and one unavailable. All 125 comparable summary joins matched. The [official-source check](g1/sources.json) reproduced 37 Treasury statistics across four tenors. Japan MOF still had 15 Dec when queried, supporting the late flag. Flat and zero-base cases were reproduced synthetically. Public provider-text exposure was a synthetic failure path. No live leak was established.

**Ranked additions beyond C05.** (1) Compare fixed-bar momentum with a calendar year and show the actual dates (high, M). The existing 1,512-bar convention remains explicit. SPX had only 1,451 bars. (2) Show whether one study family or a repeated futures proxy drives the breadth reading (high, M). (3) Publish derived sovereign revision lineage and candle coverage by window (medium, M).

**Reproduction.** From either checkout run this audit directory’s `public.py --live`, `sources.py`, `h4_replay.py`, `legacy_checks.py`, `mobile.py` and `verify.py` with Python, plus `ui.cjs` and `legacy_ui.cjs` with Node. Use Chromium and Playwright locally for layout, jsdom under tests and the shared snapshot cache. Run `carryover.py` against the pinned git history. On the fixes run `python -m research.c06.g1.spot`. [Before](g1/tests_main.json) and [after](g1/tests_fix.json) cover focused suites. The former uses unchanged production code in the audit checkout. Vendor windows roll and may be revised. The five-source sample cannot prove the remaining intraday tapes. TM1 used local fixtures only.

---

<a id="group-2"></a>

## G2 · Seasonality

**The tested Treasury moves reconcile. Replay selection and incomplete final periods need correction.** Across eight Treasury tenors, 11 entry dates, four horizons and 20 prior years, [all 7,040 published moves](g2/checks.json) agree with independent date selection and integer arithmetic. Exactly 536 of 2,560 one-year walk-forward settings change when the same observations are represented in basis points instead of percent. Selection used unrounded floats at inclusive thresholds. The [corrected replay](g2/replay_fixed.json) has zero differences from the independent result. Realized outcomes still use unrounded moves.

- **Coverage and dates.** The 15 Dec edition built 353 of 896 loaded histories. Of 95 rows ending earlier, 82 have no positive overdue-session count. A gap alone does not establish a missed publication. Twenty-seven rows have a source mismatch. The fix exposes both dimensions and checks file hashes. Interrupted builds now omit incomplete series. All six views were exercised using the published artifacts.
- **Final periods.** [Across 353 series](challenge/g2g5/periods_fixed.json), four Australian curves and four archived forwards included a partial last week. Requiring the final market session changes 8 of 16 Australian and 3 of 12 archived forward medians. The print-driven Taiwanese series is intentionally retained. The scanner now names all four units, including points and pips.
- **Sample integrity.** Month-only alignment threw on HSTECH when the ignored week was W53. The chart called four prior paths 5Y, 10Y and 20Y. TW30Y showed five matches against four available. The [before](g2/view_base.json) and [after](g2/view_fixed.json) runs show the errors and the corrected counts. A flat median has no directional tail.
- **What the count means.** Nine of 339 eligible names passed the 5/5 sign and minimum-size screen, eight of them Rates. Only 246 had five nonzero moves and adequate median absolute size. The sign-only expectation of 21.19 therefore describes a different filter. [Synchronized sign flips](g2/stress.json) give a conditional mean of 15.375, ranging from 3 to 53. This diagnostic assumes annual sign symmetry, preserves common moves within each year and selects once per instrument. With 32 permutations it does not establish significance.
- **Red team.** [Calendar checks](g2/calendar.json) matched 2,006 completed monthly and 8,738 weekly moves. No selected path overlapped another within its set. Of 120 Treasury matches, 33 fall in the public sample used here. Distance, amplitude and 99 subsequent moves all reconcile. The other 87 precede that sample. No inference about the unavailable private History input or full-sample nearest ranking.
- **Upgrades, in order.** [Digest S](https://github.com/mayank201181/Claudemacrotrades/pull/601) adds at most six rows to the desk pack and bundle 2g after a checksummed edition is published. Four of 227 confirmed eligible names qualified at the cut. One weekday late, only the labelled historical Upcoming window is used. Next, compare selected breadth with synchronized resampling, show non-overlapping blocks and sensitivity to a single year, then compare calendar dates with holiday and business-day offsets. Only the digest is implemented.

**Reproduce.** Run `research/c06/g2/check.py`, `calendar_audit.py` and `stress.py` with Python. Pass each checkout path to `replay.py` and `edges.py`. Run `node research/c06/g2/view.cjs CHECKOUT CACHE/seasonality` with the cache prepared by the checks. Use the research tree for scripts, the pinned tree for the baseline and [#600](https://github.com/mayank201181/Claudemacrotrades/pull/600) for the fix. The annual Treasury requests are hashed, and any later observations are cut off at the pinned as-of.

---

<a id="group-3"></a>

## G3 · Analogs

**The matching and portfolio maths hold. The important error was a macro state date hiding the age of its daily inputs.** The 15 Dec 12:44 UTC [weekly edition](g3/published.json) had 240 usable books out of 283. All 243 linked files matched their hashes and cutoff. The scheduled refresh is Sunday 10:37 SGT. At [16 Dec 18:06 UTC](g3/fresh.json), all 240 were behind their daily clocks, up from 26 at publication. That is normal for a weekly reference. The daily and Multi views showed the lag.

- **Fixes.** The 15 Dec state used 14 Dec DXY, WTI and US slope inputs. All three now show the observed date and a live lag. New builds also carry the daily H.15 observation dates. Older files with no verified input date say so. Build-time JP10Y age is separate. A [synthetic gap](g3/edge_main.json) let an unusable SPX match crowd out the next eligible one. [The correction](g3/edge_fix.json) preserved all 72 published cases. The trio now says equal-vol, the scaled chart uses reference volatility, Basket Shape identifies a mean correlation, and five filing tables distinguish issuers and show changes from their own starting periods.
- **Independent reconstruction.** [Daily books](g3/books.json) passed 13,732 volatility checks, 52,319 selected-reference checks and 52,832 forward marks including truncated histories. The two restricted credit books allowed only SPX display checks. [All 901 overlay lines](g3/ui_fix.json) had the right start, match and continuation labels at 390 and [320 px](g3/phone.json). The [C04 archive](g3/editions.json) matched all 87 lines and the weekly replay matched the 31-session horizon and four post-checkpoint medians. The [nine Shiller overlays](g3/providers.json) use the prior complete month by design. [US short days](g3/clocks.json) retain the regular admission time.
- **Multi.** [Independent common-calendar searches](g3/joint.json) matched all 360 selected distances across 72 searches and 288 sizing cases. The checks covered four distances, turns, gaps, bond signs and durations, signed correlations, custom sizing, target covariance, leg scaling, drawdown, contributions and partial tails. Korea remained unavailable without USDKRW. One preset’s [equal standalone volatility](g3/diagnostics.json) produces unequal shares of variance.
- **Limits.** Treasury and Japan MOF reproduced 2,952 changes. Dukascopy and Cboe were `source_blocked`. Yahoo supplied 49 independent 17:00 NY return comparisons per FX pair and [324 VIX point checks](g3/vix.json). Quotes can differ from BID. The edition records UK10Y HTTP 403, with no equivalent par series verified here. [Filing checks](g3/panels.json) used checked-in extracts. Full macro vintages and restricted credit rankings remain unverified. All comparisons are descriptive.

**Ranked additions.** (1) Flag repeated dates and overlapping episodes across searches (high, M). Basket’s 75 appearances represent 48 distinct endpoints. (2) Compare covariance risk after rescaling individual legs (high, M). All five default matches retain different risk. (3) Show macro block contributions and rank sensitivity to each omission (medium, M).

**Reproduce.** From the checkout under review run this directory’s `published.py --live` first, then `books.py`, `clocks.py`, `fresh.py`, `providers.py`, `vix.py`, `editions.py`, `panels.py`, `edge.py`, `joint.py` and `diagnostics.py` with Python. C04 requires commit `08c2989` on the unmerged research branch. Run `node ui.cjs` by script path from the repo root with Playwright and Chromium. Use `TEST_WIDTH=320` for the narrower replay. Run `verify.py --published` and on the fix branch `python -m research.c06.g3.spot`. [Before](g3/tests_main.json) · [Public edition](g3/tests_public_main.json) · [After](g3/tests_fix.json).

---

<a id="group-4"></a>

## G4 · Countries

**The one-session US rates delay was real. The larger risk was policy and spread comparisons built from older observations.** At 15:30 UTC on 16 Dec 2026 four of 18 policy rates lagged the official decision. The 17:47 UTC [recheck](g4/rollforward.csv) after #599 closed Canada’s 25 bp and India’s 50 bp gaps. Indonesia and New Zealand still showed 25 bp less than announced, both flagged pending. India is report only. The parallel release also added the call, TREPS and RBI reference rows. Independent FBIL fixing history remains unavailable. The [19:10 UTC build](g4/later.json) kept all 2,843 dates and values. India’s policy line was retained after a backward source update.

- **Dates and instruments.** Six US rows ended on 14 Dec against 15 Dec at Treasury. Five nominal and real yield series agreed on 238 dates each. Eleven local spreads marked fresh carried the older UST. Ten monthly-average spreads were treated as daily. The patch checks curve identity and overlap, including across New Year, dates both legs and preserves monthly cadence. Australia’s RBA zero-coupon and Korea’s ADB daily slopes use different curves from the displayed OECD monthly means. The two-year yield spread cannot isolate a policy path.
- **Stale presentation.** Of 146 retained rows, 118 last succeeded at least two weeks earlier. Two Indonesian overview cells and four trade breakdowns lacked a visible retention label. Ten unavailable rows said “kept”. The fix adds dated warnings and corrects the NZ/Swiss GDP and Australian CPI labels. INEGI’s falling monthly PPI had masked its rising annual figure. The parser now reads each clause separately.
- **Coverage.** [All 2,766 displayed rows](g4/ledger.csv) across 20 economies plus DE, FR, IT and ES were classified. The 66 hidden duplicates are recorded separately. Of 637 source matches, 353 are publisher checks and 284 intermediary checks. Nine feeds were newer. [Seven additional notices](g4/notices.csv) distinguish published periods from interchangeable figures. **1,742 mapped rows remain source_blocked**, including 1,692 outside approved direct hosts. [Separate publications](g4/secondary.csv) corroborate 484 of those rows at the pinned dates, including [21 World Bank indicators](challenge/wdi/README.md), [107 trade rows](challenge/wits/README.md) and [one global FAO observation repeated in 20 views](challenge/fao/README.md). See [alternatives](g4/blocked.csv). All 2,165 public chart endpoints, 1,562 three-month changes and 7,636 percentile checks reconciled. The [supplemental pass](challenge/public_legs/README.md) added 38 recomputations, including 15 using the dashboard’s broad-money series and a separate GDP input. Of 343 desk calculations, 224 now recompute, two match published slopes, 50 pass internal identities only and 67 lack inputs. All 88 altered-target controls failed as expected.
- **Trade rankings.** WITS’ latest public text still gives 2023. In 23 non-India breakdowns the numbers were converted to billions alongside a label in millions or thousands. The draft corrects the units, shows the age of 142 older breakdowns and locates each of 18 commodities among its economy’s five leading exports. Synthetic China customs gaps now leave a dash and preserve genuine zeros.
- **Revisions.** [SARB’s release](challenge/releases/README.md) agrees with the latest API ratio but differs on four earlier quarters. The three-month change differs by 0.1508 pp, above rounding. Both bases are now labelled. The separate chart guard preserves 1,882 public histories and blocks all simulated same-date value mismatches beyond display precision. September Japanese wages agree with the final reading after a −0.2 pp revision.
- **Fiscal Monitor.** The code forced October back to April. [Tables A23 and A24](challenge/imf/structural.csv) change 52 of 62 retained entries, including 49 of 59 outside India. The [full April book](challenge/imf/april.csv) confirms 61 prior values, including 51 later revisions. Australia’s financing need is unresolved in that extraction. The draft selects the October appendix, identifies month-end as an edition convention and preserves the prior link through outages. HTTP 403 is a separate obstacle.
- **IMF targets.** [Print tables](challenge/imf/README.md) confirm 214 distinct values to release precision. The [January replay](challenge/weo_red/README.md) shows the old target year in all 150 non-India forecast notes after a complete roll. The draft keeps each selected year with its value, including after partial refreshes.
- **US releases.** [Agency tables](challenge/us/README.md) confirm 25 rows with a blocked intermediary. October inventories caught up between builds. October permits differ from the preliminary release by 0.1411 pp, but the subsequent revision is unverified.
- **Euro area.** In [Q3 hours](challenge/euro/composition.csv) the changing EA series grew 2.1787 pp faster than fixed EA21. Employment and GDP use the latter. The draft identifies coverage on screen. Membership alone cannot explain the entire difference. [Supplementary checks](challenge/euro/README.md) match 34 latest observations, including 21 ECB republications of Eurostat data. Five earlier budget comparisons differ by 0.1 pp.
- **US securities.** [Treasury’s All Countries](g4/tic.json) excludes international and regional organisations. The Flows study uses Grand Total. Eleven of twelve July–October comparisons differ beyond release rounding. The draft corrects the US label and 69 non-India notes without changing selectors. Three inherited references on India are untouched.
- **Challenges.** All 20 BIS NEER observations and BoE database SONIA matched their latest feeds despite session warnings. Three ECB stress rows caught up between builds. Three UK lending rows matched the survey annex after the release left RSS. The [independent replay](challenge/g4/edge_after.json) also checks rejected tails, January overlap, local day changes and the India exclusion.

**Ranked next.** First, pair decisions with effective fixings and prior changes. Second, distinguish first releases from revisions. Third, add same-vintage fiscal and rate comparisons where a valid history is missing. Fourth, separate transport failures from verified release currency. All four are M. The small implementation already dates eligible prior changes on 27 non-India public levels. [Reproduction and limits](g4/README.md) cover the 63 targeted checks, outstanding Japanese wage vintage and unresolved South African and New Zealand quarterly files.

---

<a id="group-5"></a>

## G5 · Hybrid and Vol

**Verdict.** Vol counted exact Treasury moves as strict breaches and overstated the freshness of ranges. Hybrid's spot-based joint probabilities reconcile. Its scanner dropped standalone extremes and its forward screen overstated coverage.

### Verified errors

- **Treasury XML, 1Y through 15 Dec 2026.** US2Y five-session hits fall from 75 to 66 out of 246 and US10Y from 76 to 71. Replaying seven tenors removes six count errors and 17 incorrect move or RMS ranks across both curves. Terminal breaches exclude equality. Touches include it.
- **Freshness.** Of 10,145 ranked rows, 116 Brent and 40 FXI rows claimed 15 Dec with ranges only to 14 Dec. Brent also reached the brief. Date each measure by its last usable expiry and retry incomplete same-date caches. Yahoo had both complete bars at recheck. Original availability is unknown.
- **DTCC.** Three synthetic prints per supported cross exposed eight inverse keys outside Vol's catalog. All 100 routable pairs now reach the displayed key. Fixtures check both orientations, signed delta, premiums, notionals, prior points and tenor. No archived mark was relabelled. Actual lost print count unknown.
- **Scanner and labels.** KOSPI down / STI 63-session clears Extreme alone at percentile 99.231 and z 2.137. Score 52.5 stays below the 76.9 cutoff. The 1Y selector counted zero Extremes for 36 matches. Vol now separates fixed thresholds from straddle breakevens and labels hourly spot, near-ATM buckets and common-date slopes. No skew is inferred.
- **Hybrid rate thresholds.** At published strikes, 105 of 396 Treasury cells disagreed with integer ticks, including 31 joint counts. [Replay](challenge/g2g5/thresholds_fixed.json) removes all 105 errors and corrects two of 35 exact 50 bp boundary cases in the regime control. Recalibrated strikes can differ.
- **Consumer checks.** Dates now appear without a swipe on all 85 Hybrid rows. Vol identifies 15 zero-sample ranks. Both readers now date [all 24 and 60 selected rows](challenge/g2g5/readers_fixed.json) and state range units. The IV mark predates the RV cutoff in two of eight standalone ratios and seven of twenty bundle ratios. Each now has a separate freshness label. The bundle describes the nominal unrelated flags separately from the full test universe.

### Independent challenges

- All 24 spot cells and realised gaps match Gaussian tail calculations. No observed forward cell qualified. US10Y/US2Y matured counts and correlations match across three tenors. All 50 top Fisher flags match published inputs. Fresh histories agree on 9/9 tested flags and 5/9 rounded correlation pairs. Four involving NIFTY or SX5E differ by up to 0.032704. Exact vintages are unavailable.
- Of 952 Vol cells, 111 IV/RV readings and 105 cost/range ratios reconcile. All 700 same-date slopes match. Fifteen older common-date IV slopes pass dates only. SPX/NDX ranges and RMS agree across seven tenors, USDBRL RMS across three. All 63 shared FX coverage records match. Vol uses later verified closes on seven Asian indices. Copper and metals differ by source or instrument.
- RBA and BoE match flagged dates. **source_blocked** covers DTCC, Cboe, Westmetall and Dukascopy. Public medians and synthetic trades cannot recover raw reports. Yahoo confirms the latest VIX only. LME and LBMA references cannot reproduce vendor ranges.

### Ranked additions

1. **Vol, high / M.** Compare weekly curves on matched maturities with expiry span, forward share, dispersion and pool dates, following CME and Cboe.
2. **Hybrid, high / M.** Show paired counts, venue lag sensitivity and family-adjusted significance alongside signed 20 versus prior-250 shifts. The 607 nominal unrelated flags need context.
3. **Medium / M each.** Flag a spread containing its partner. Distinguish six unsupported IV routes from insufficient prints.

Run `check.py`, `market.py`, `fresh.py` and `replay.py CHECKOUT` under `research/c06/g5/`. Compare base and fix with `before.json` and `after.json`. Live histories may revise. The original renderer expected an obsolete details element. Its replacement tests sortable rows and expansion. Both pinned renderers, 293 targeted Python checks and the synthetic/public UI checks pass.

---

<a id="group-6"></a>

## G6 · Drivers, laggards and foreign equity flows

**The paired calculations held up. Dates, input eligibility and stale flags need correction.** The public Drivers build at 09:57 UTC on 16 Dec used DXY through 15 Dec. Its dollar heading inherited 16 Dec from Tokyo. Eleven of 137 pair rows ended before the driver’s own move, and all nine Nikkei comparisons stopped on 14 Dec despite a 16 Dec Tokyo observation. The fix checks the prior completed session as well as the latest and verifies the hourly symbol and interval. If no matching hourly bar exists the gap stays visible.

- **Laggards.** An offline replay aged the real scan by 31 hours. All five flags still showed ARMED or TRIGGERED on the original page. The fix withholds all five, including on an idle tab after resume. VIX alone and with Tokyo waits for the NY cutoff. A failed scan now preserves the restored file and a pooled median must contain a surviving current-day print. The original scan reported zero failures with ZAR ZARONIA 1Y absent, NZD BKBM 1Y undated and two other partial rows.
- **Dollar.** A synthetic stopped spot quote still valued a new position. The native-period conversion now requires the due close. The published three-year rank admitted a buffer of older weeks. The draft caps it at 157 ISO weeks after deduplication to match pack I. The 8 Dec CFTC report was current at the pinned build. After the next release the earlier extreme remained in both saved headline editions. The [clock replay](follow/cot_clock.json) confirmed that the draft suppresses this component and flags both old group dates without changing the other components. Treasury, ECB and MOF reproduced both published joint spreads and all four short changes. At 17:36 UTC the ECB had 15 Dec versus 14 Dec on screen. The original row was already marked behind. The watchdog ledger also flagged UST10 at 14 Dec.
- **Flows.** All 1,476 comparable five-day sums and 1,402 complete four-week means reconciled. The 80-class Japan and Europe panel reported through 15 Dec for the week ending 11 Dec. The wider historical study stays separate. Holiday FX now requires the scheduled close. Rolled source windows preserve previously published comparisons without filling internal gaps.

**Challenge checks.** Centred OLS and separate weighted sums matched 15 models and 46 contributions on seeded data. All 123 synthetic laggard horizon calculations and 1,458 turn cases matched. All five published flag directions agreed. Of 30 comparable FX moves, 25 agreed after log and quote conversion. The five differences involve USDINR and USDIDR. Public fit dates and control factors [establish different starting dates](challenge/g1g6/fx_window.json) for all six INR and IDR comparisons, even the numerical near-match. Observed-close counts reach further back than the weekday grid permits. Price-level attribution remains unavailable.

**Highest-value additions.** In order, compare Tokyo with the US session already known at its close, freeze the prior 60-session attribution, stress thin-peer dependence, then compare flows on an unchanged class set. Each is M. See G6-16 through G6-19.

**Reproduce.** From the repo root run `python research/c06/snapshot.py`, then the G6 scripts `recompute.py`, `models.py`, `archive.py` and `publishers.py` in `research/c06/g6/`. Run `adversarial.py` from each code tree and `node research/c06/g6/screen.cjs` from the fix tree with the audit scripts available. The baseline audit checkout had identical G6 code to 6ca027b. Chromium replay used 390 px in both themes. The two dated archives reproduced all four DXY moves at the earlier checkpoint and 291 Friday comparisons each. Both share the same upstream vendor.

**Limits.** Direct Yahoo chart, Cboe TNX, DTCC and two issuer checks were `source_blocked`. See `publishers.txt` for alternatives. The public receipt separately records the MUFG policy refusal. No private FX history, fund book or DTCC cache was accessed. The fixed branch has not run in production.

---

<a id="group-7"></a>

## G7 · CFTC and Positioning

**The public contract math reconciled. The largest risks are old observations presented as current, overstated extremes and sparse windows carrying calendar labels.** At 17:57 UTC on 16 Dec the CFTC’s three futures-only feeds matched the dashboard’s 8 Dec report. The [20:32 UTC check](g7/actual.json) verified the 14 Dec positions for 36 markets. The USD Nikkei contract was missing in both relevant files. The pinned dashboard build preceded this release.

- **Public COT.** All 3,441 checks matched the CFTC across 37 markets and 185 trader groups, including long minus short, OI, net/OI, both deltas, ranks, sample z and flow z. The rebuilt table preserved all original row fields and histories. The USD Nikkei contract had a 280-day gap. Its 156 reports occupied 271 calendar weeks. The fix labels actual spans, breaks chart lines across gaps and excludes sparse windows from summaries.
- **Transition.** [Two simulated releases](g7/transition.json) reuse earlier official observations on the Monday and Wednesday dates. Each passed 3,441 comparisons. Wednesday replaced Monday in all 37 weekly histories while the last-report change remained distinct from the weekly change for all 185 groups. The first real release passed another 3,441 checks. For Monday the previous available report and the weekly comparison both fell on 8 Dec for the 36 reporting contracts. Friday’s release falls outside this run.
- **Live stagger.** [API probes](g7/availability.csv) saw TFF first, Disaggregated next and Legacy last. Rebuilding the two partial states left 364 and 504 old comparisons respectively under a new date on the original code. The draft withheld all of them. [All 432 populated fields](g7/files_fix.json) from separate publisher downloads agreed with the complete API for the 36 current contracts. The [timing record](g7/release.md) does not show that a public site build used either partial state.
- **Producer.** At 20:45 UTC the [local live build](g7/producer.json) passed 3,441 checks with 36 reporting contracts. At the same minute the [public data branch](g7/published_before.json) still carried the earlier 8 Dec edition. Both themes showed every row’s own date at 390 px.
- **Missing observations.** Withholding the newest Legacy row in two synthetic markets left 28 stale comparisons on screen-ready records. The fix withheld all 28. A missing OI print no longer becomes zero. A second missed release no longer resets the grace period. The [flow and open-interest controls](challenge/g3g7/windows.jsonl) also caught a gap that left the level rank intact. Only the affected windows lose headline eligibility. Both calendar implementations matched 219 checks around 110 published releases through 2027. The calendar is tentative. The page does not independently confirm a separate 23 Dec position report.
- **Positioning.** The cached query can describe a top-decile observation as the largest in three years. It also keeps one vintage per date, which permits two observations per week if both arrive. Four report lags spanned 14 days versus 27 on weekly data in the transition fixture. The UI uses decile language, withholds provably mixed comparisons and checks each COT date. [Leaving the page open across release](challenge/g3g7/release.jsonl) had kept both tabs current until another visit. The draft checks expiry while visible and on return, then withholds stale statements if the refresh fails. Private ingestion and complete weekly sampling remain unverified. No private query ran or changed.

**Challenge checks.** All 28 Trend mappings agreed on report date, category, contract z and quote sign. UST30Y uses Ultra, while Positioning names the classic bond. FX in Positioning uses Legacy non-commercial %OI over calendar years. CFTC uses 156 reports and midranks. The original Drivers rank included the download buffer of older weeks. The G6 draft caps its sample at 157 like pack I. Both use the share at or below current for the seven-currency USD basket. Both include the latest point. These are distinct measures.

**Priority additions.** Split long, short and OI changes, compare participant ranks on common dates, then separate pre-publication and post-release price moves. Each is M. The yen Nikkei contract deserves separate coverage. See G7-17 through G7-20.

**Reproduce.** After `snapshot.py`, run the Python files in `research/c06/g7/` from the repo root. `calendar_check.py` reads the dated `sources.txt`. Run it and `adversarial.py` against both code trees. From the fix tree run `transition.py`, `public_replay.py` and `node research/c06/g7/screen.cjs` with the audit scripts available. The offline replay used Chromium at 390 px in both themes.

---

<a id="group-8"></a>

## G8 · Alt data and Asia flows

**Verdict.** The latest flows reconcile to the public inputs. Japan’s historical coverage and the Alt percentile populations need correction. The Asia carry also published 32,634 vendor FX observations. The draft retains only dated, derived FX results. Existing public history is unchanged.

### Verified problems

- **Japan.** MOF published 1,144 consecutive Saturday periods through 5 Dec. The importer skipped 17 with an explicit second year, including 3 Jan 2026. Restoring them changes all four YTD and prior-YTD pairs and eight current ranks. Latest purchases and signs match.
- **Comparisons.** Each EIA series included 3 four-week and 12 thirteen-week comparisons touching the excluded pandemic period. Gasoline’s 13-week percentile moves from 49.7 to 50.6. Removing six overlapping dates per trailing Indeed index changes five of ten ranks. All 42 daily overlays included a 2022 curve despite the legend. Zero activity, missing sessions and year-end collisions have regression tests.
- **Flow display.** Seven daily comparisons through 16 Dec used FX through 15 Dec. All 154 sampled NY closes match. The dual-axis chart placed 770 of 3,071 rolling points across its only zero guide, including the latest foreign KOSPI reading. The draft aligns the guides, dates FX, labels the Philippine backlog in weeks and checks the first eligible YTD session.

### Independent checks and limits

- The pinned 57 Alt panels, 14 alerts and 14 flow panels pass their stated build-time freshness rules. EIA historical workbooks and 10 Indeed indexes reconcile to publisher files. The separate EIA release table was **source_blocked** on its scheduled update day. Taiwan’s two foreign legs reconcile. Hong Kong’s two channels and Vietnam’s net signs reconcile internally.
- **Timing.** An earlier publication need not forecast the next release. Across 109 matched weeks, TSA versus jet fuel four weeks later ranges from −0.115 to +0.070 by sampling phase. US postings versus claims has similar associations in either direction. These are latest-vintage comparisons. Net purchases measure transactions. Settlement timing and hedge shares are unobserved.
- **Open.** A synthetic malformed NSDL subtotal becomes zero. No live incidence established. India-specific code is unchanged. Twelve Alt rows lack the documented market tags. See `g8/coverage.csv` for every definition and lead limitation and `g8/methods.md` for source blocks and alternatives.

### Ranked additions

1. **High / M.** Compare matched alternative passages and vessel classes alongside tonnage, with revision flags.
2. **High / M.** Normalize purchases by turnover on identical venue coverage and distinguish pre/post-Nextrade samples.
3. **High / L.** Compare first-seen release vintages with independent later targets. **Medium / M.** Flag reused dates in holiday windows while preserving the stated calendar.

Run `g8/alt.py`, `flows.py`, `scope.py`, `timing.py CHECKOUT` and `replay.py CHECKOUT`. Before and after outputs separate publisher checks from failure fixtures. The original 57 targeted Python tests passed. The [later release](g8/compatibility.json) adds ten rows under #611. The reconciled draft passed 70 Python tests, the economy-filter check and both 57- and 67-series renders. It preserves China’s holiday anchor and the study table. New monthly changes retain US$ millions. Blank Hong Kong arrival days no longer contribute zeros. Ordinary missing Treasury weekdays withhold affected weeks. Partial control-point coverage and exceptional closures remain unverified.

---

<a id="group-9"></a>

## G9 · History, YTD and Health

**The navigation missed a real job failure. The year-end replay also lost an exit.** Six high and eight medium findings were reproduced. Only public receipts and metadata were checked live. The annual and export cases used generated data, so they establish behavior without estimating incidence in a private book or history.

- **Health.** At 17:38 UTC on 16 Dec 2026 the public receipt still reported the failed Technicals job. Every tab had passed or warned, leaving Technicals unflagged. Flows had recovered between checks. The fix checks both job and publication, distinguishes missing evidence from a late edition and confirms dispatch before claiming a retry. Six empty or equity-only fixtures now fail without requesting repairs. A partial COT report with a declared missing market warns without dispatch. The mobile warning stays visible when delayed styles or receipts arrive. Seasonality, Analogs and 4H were absent from the watchdog. All three pinned editions passed their respective clocks and failed an eight-day delay simulation, with no dispatch. A receipt over two hours old or more than five minutes ahead means unknown.
- **YTD.** A 07:59 SGT exit on 1 Jan fell out of both annual results. It now counts once in the 31 Dec view. Early fills follow the same rule. The replay enforces the writer’s seven-day freeze window, hides future details and selects the latest eligible dated fallback even when marks arrive out of order. The expanded option twin and summary now both compare inception R. All 30 signed linear writer/reader combinations reconciled before and after. The 08:00 capture cut, date-only convention and stored ITD figures are unchanged.
- **History.** Monthly print gaps could enter 252-session volatility as daily moves. The catalogue contains 449 print-driven series among 933. The conservative filter keeps adjacent days and Friday-to-Monday pairs, skipping other gaps including holidays. A spread lost the shared BoE pause and showed three overdue sessions against zero on its legs. The fix carries the common clock. Curve exports preserve failed tenors, correct prior-source dates and identify the last extracted observation. Independent pip, outright, carry, missing-value and date checks passed on 245 rows per version. All 740 NY close comparisons passed. The full [933-series synthetic replay](g9/mobile_combined.json) passed both phone themes and desktop wheel and drag.

**Challenges and next work.** The History count of 49 affected series belongs in the tooltip by design. Full-history percentile is also intentional. Ranked proposals are an annual reconciliation by sleeve and basis (high, M), a second rank through the selected date with revision caveat (high, M, ALFRED), and comparable-window changes in coverage within the existing tooltip (medium, M, Grafana).

**Reproduce.** From the fixes checkout run `python /path/to/audit/research/c06/g9/public_check.py` with Node, jsdom under tests and openpyxl. It compares `6ca027b` with the checkout using [pinned evidence](g9/evidence.txt). The first focused suites passed 603 Python and 114 Node cases. Later checks exercised COT coverage and the Analogs access gate with generated and public files. Three pre-existing History test failures needed isolated shell extraction, current public fixtures and an exact Seasonality upload exception. Workflow files and private access are unchanged.

---

<a id="group-10"></a>

## G10 · Themes, Trades, YouTube, Podcast, Grok, Substack, Questions, Voices and Review

**The largest risk is a plausible mark on the wrong instrument.** The offline run reproduced 4 high and 8 medium findings across all nine views. The counts below describe test cases only. No authenticated data, production freshness or incidence was checked.

- **Trades, G10-01–03.** In the fixtures, 7 incomplete Gemini cards borrowed another instrument’s levels, 4 of 5 unfilled orders opened, and 13 options or combinations acquired a single-leg proxy. All three error counts fell to zero. The 3 readable successors survived. All 5 status controls held, including references to other IDs. A checked-in forward retained its basis adjustment across entry, stop and target.
- **Questions, Voices and Review, G10-04.** After eleven minutes the visible page still had its first read. All three now refresh. Displaced responses cannot replace the active result. The Voices shrinkage and Singapore rule cutoff passed independently.
- **Trades, G10-05–07.** Fable daily win/loss/flat/missed counts changed from 2/3/0/3 to 1/1/3/1. The weekly review (`docs/weekly_review.md:44–45,93`) puts Fable linear closes strictly inside ±0.10R in flat. Applying that band to Opus and the selected period is a display convention. Gemini, durable and convexity retain sign with zero flat. Booked R is unchanged. The view distinguishes hourly stops from sleeve daily exits. It now dates weekly marks and excludes 4 invalid weekly and 4 invalid hourly observations. Valid frozen touches still count. No weekly expiry was imposed.
- **Themes and feeds, G10-08–11.** Automatic selection advances to Pre-NY. A clicked earlier edition or date stays selected. Only the owner render adds unnumbered Themes, including a heading that also mentions the odds board. The view handles delayed selectors and explains empty editions without exposing filtered material. Both mixed-date subjects now use the leading edition date. Missing or impossible dates leave the edition unparsed.
- **Questions, G10-12.** Three equivalent HTML forms now preserve all evidence and deadlines, up from one complete evidence set and zero deadlines. The written-month year rollover and all-resolutions always-NO control passed.

**Next, in order of value for effort** (all M). Show expected versus accepted editions by source. Benchmark early questions on matched outcomes. Break open R down by valuation basis and coverage. Compare Voices with trend on identical calls. Track each effective Review rule against its own revert condition. The five proposals in `research/c06/g10/findings.csv` draw on Koyfin, Metaculus and Grafana.

**Reproduce offline.** With Node 24 and test dependencies, run `node research/c06/g10/probe.cjs <checkout>` against `6ca027b` and `786dedd`. Compare `before.json` and `after.json`. The app boots against local fixtures, including 10 checked-in subjects, 3 parsed cards and 3 marks. Run `node --test research/c06/feeds.test.cjs` in the fix checkout for boundary and privacy controls. No SQL ran. Production ingest remains pinned. Existing stored levels and proxies can survive ingestion, so these parser changes imply no backfill.
