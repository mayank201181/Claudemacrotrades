# C41 · Coverage and exceptions

The [assignment](../../astra_tasks/C41_after_us_data_what_is_left_2026-12-27.md) was fetched from origin/main at `9f754c6833c9bcc7757b4d2305b2474f30efedec`. Its raw bytes hashed to `804664af00483020d16b4f53d63047851b908475da53579400a3be8fcefdd9b2` before reading. The information cutoff for market outcomes is **2026-12-24 22:00 UTC**. The calendar edition is dated 26 December.

## Primary and secondary questions

| Item | Status | Evidence and limitation |
| --- | --- | --- |
| 1. Confirm first, one test | done | [Freeze](frozen.md) and code committed together as [a4e575d](https://github.com/mayank201181/Claudemacrotrades/tree/a4e575d51508510e5ebe3a3a3f9696f2ac5ef667/research/c41) before event returns. The first [test](tests.csv) is USDJPY at +5 versus ordinary days. No other confirmation. |
| C33 discovery | done | [Original dates](audit/c33_dates.csv) and [reproduction](audit/c33_replication.csv) recover 17/34 and 4/21 subsequent declines and the recent 17/21 first-hour declines. The original follow-up was selected after inspection. |
| Previously unused dates | done | Remove the entire pinned C33 calendar across all event kinds. Of 964 qualifying releases, 252 appeared on old dates and 70 more were same-day companions. [642 leaders](releases.csv) remain. Shared return windows prevent a claim of independent future validation. |
| Strong payrolls ≥50k | done | 69 beats, 60 new leaders. Keep misses separately for replication, cards and state tests. |
| Hot core CPI | partial | All 66 hot dates were already in C33. The full side is tested separately. An unused-date confirmation of this side is impossible on this history. |
| Cold core CPI | done | 81 qualifying prints, 70 new leaders. Both CPI sides use the 0.1 pp m/m threshold. |
| Core PCE above and below | done | 36 and 66, giving 94 new leaders in total. Threshold 0.1 pp m/m. |
| Headline retail above and below | done | 65 and 73, giving 112 new leaders. Threshold 0.3 pp m/m. |
| Manufacturing ISM above and below | done | 73 and 56, giving 104 new leaders. The 2 June 2014 first announcement replaces the later corrected index. |
| Services ISM above and below | done | 81 and 66, giving 126 new leaders. Composite starts February 2008. Both ISMs use one index point. |
| Earnings above and below | done | 75 and 101, giving 76 new leaders. Threshold 0.1 pp m/m. Payrolls win simultaneous ties and all C33 dates are excluded from confirmation. |
| +1, +2, +5, +10 NY sessions | done | Respectively 628, 628, 628 and 627 paired fresh USDJPY dates. [Availability by era and market](audit/availability.csv) shows unmatched counts separately. |
| 1999–2018 and 2019–26 apart | partial | Comparable archived surveys start in January 2007. No defensible 1999–2006 poll series was found. No backfilled consensus. The early period ends before any 2019 terminal observation. The later period ends at the cutoff. |
| 2. Other markets, common clock | done | All 15 focus names appear by horizon and by side. FX uses NY17. The six non-FX focus names have a second comparison restricted to matching NY start and end dates. Closes remain actual local measurements. |
| Share of the first day kept | done | Amount-weighted retention in z, median ratio, terminal retracement, matched amounts and sign frequencies are separate. [Clock comparison](audit/clock_comparison.csv) reconciles identical dates. |
| 3. Yield and dollar agreement | done | By the first close, 432 aligned and 183 opposed with nonzero observed US10Y change. [Yen states](audit/yen_states.csv) omit unavailable or later-published yields. |
| Surprise size versus price move | done | Test ≥2z, z magnitude against the surprise in threshold units, twice-cut news, and the two nested size contrasts. No outcome fitting. |
| FOMC within ten sessions | done | C24 announcements and retirements as then scheduled, 0–10 XNYS sessions inclusive. 216 of 628 USDJPY dates near. Surprise meetings are never treated as scheduled ahead. |
| Meeting pricing before release | partial | [Prior ZQ and effective-rate dates](audit/known_at_release.csv) give 171 estimates on 642 leaders, 170 with matches. Positive-volume previous front contract only when print, trade and meeting share a calendar month and ≥4 days remain after the meeting. No full free dated strip, and the H.15 archive is not vintage locked. All 18 comparable December closes agree with ZQZ26. |
| Jobs disagree with unemployment | done | Both payroll signs. Same numerical deviation sign implies conflicting labour signals. Exclude flat/missing U3. At +5 there are 55 disagreements and 42 agreements. |
| Revisions offset or cancel | partial | First previous-month adjustment on 124/125 qualifying payrolls. Two-month sums on 122/125 after the C21 Philadelphia triangle and cross-check. 120 two-month dates paired at +5. Unknown editions excluded. |
| One-month USDJPY trend | done | Sign of the 21 preceding changes, plus alignment with day one. One of the 628 dates lacks the full trend window. |
| CFTC yen position known by then | partial | Legacy futures-only 097741 in yen direction. [Release clocks](audit/cot_releases.csv) precede the event day, with seven extra days on estimated calendars and finite age limits. Some historical releases lack verified times. 615 usable paired signs. |
| High/low realised volatility | done | Prior 21-move RMS versus lagged 252-session median, minimum 126. Counts 277/350. |
| Year-turn | done | 25 December–7 January, 24 paired new dates. |
| January | done | 46 paired new dates. Both seasonal flags rotate with the calendar in placebos. |
| 4. Pre-release level touched by +5 and +10 | done | USDJPY 475/604 and 514/603. Subsequent session ranges only. A gap alone misses. No futures switches across a path. |
| Same-volatility walk | done | Continuous driftless first passage using each observed distance and pre-event normal. Benchmark frequencies 80.2% and 85.7%. |
| Ordinary paths | done | Same clock and sign with size and scale restrictions. Paired benchmark frequencies 80.4% and 85.9%. |
| How far away first and median contact day | done | [Paths](paths.csv.gz) and [tests](tests.csv) give lower and upper ordering bounds and conditional medians. In 602 USDJPY minute paths at each tenor there are no hit disagreements with the daily ranges. Exact within-minute ordering remains unknown. |
| Other touch clocks | partial | Available in the eight FX focus names, cash SPX and NDX, and 17 gold paths at +5. US2Y has no timed pre-mark, US5Y and US10Y have no paired exact anchors. KRW uses partial ranges. The prior cash close is the last quote before the open. |
| 5. First hour at least half undone | done | At +5 USDJPY has 72 qualifying half-undone versus 202 held hours with ordinary matches. Outcomes refer to further movement against the first hour. The four-horizon comparison and separate side rows are in tests.csv. |
| Other first-hour markets | partial | No fabricated cash return before the open. NDX and the Treasury series lack paired first hours. Gold has only two matched held hours and no half-undone case. [Counts](audit/availability.csv) include short FX histories. |
| January 5–15 cards | done | [12 cards](release_cards.json) cover six scheduled releases and both sides. [C21 date checks](https://github.com/mayank201181/Claudemacrotrades/blob/7c2d526b037382f7bd6031206dfe3449eb6b4f6c/research/c21/tables/ism_dates.csv) resolve duplicate ISM dates. No core PCE appears in the window. Both PCE sides are historical in today.json. |
| Card contents | done | Each has a case count, five-session retention, touch rate with its own count, grade, one plain sentence, scheduled times in UTC and Singapore, and a separate grade for each statistic. |

## Shared rules and output

| Item | Status | Evidence and limitation |
| --- | --- | --- |
| Clock and resource limits | done | One coordinator and one blind verifier, within seven hours. All compute ran in the cloud. |
| Public inputs and previous readers | done | [Pinned Git objects](config.py), origin/codex-inputs, main C13 and the C33/C24/C23/C18/C28 reader chain. C03/C19/C21/C22 supply survey and timing checks. [Source register](README.md) links the receipts. |
| Dated evidence | done | Archived source links and pinned objects, dates, retrieval stamps and SHA-256 receipts. All return statistics derive from these inputs. Economic cutoffs, stress costs and the random walk are assumptions. |
| Information available at the time | partial | The release clock, prior scale, lagged features and publication checks are enforced. Most FF historical consensus fields lack a pre-release capture. The strict subset has just 37 qualifying dates, all later. The archive may have been edited. Estimated CFTC times and historical funding fixings also limit vintage certainty. |
| No trade advice | done | Historical measurement only. No recommendations, option premium or fill claims. |
| Earlier work scanned first | done | [18 papers and repositories](prior_research.csv) with links, samples and findings in the freeze. Agreements added after the run. [Public reading log](audit/paper_sources.csv). |
| At least 55 markets, OHLC from 2000 or first clean date | partial | 56 markets assembled. 55 have paired +5 observations. 50 have same-source dated OHLC for at least part of history. Six use separate untimed ranges excluded from the clocked tests. Per-market status below. |
| NY17 FX | done | Only terminal-hour or contemporaneously corroborated endpoints. Reject stale links. [FX coverage](audit/fx_scope.csv) and [ages](audit/fx_asof.csv). |
| Yahoo daily date check | partial | For each common date, compare the vendor’s daily close to previous, same and next independent marks using median absolute bp deviation. Limit both adjacent gaps to seven days. [18 previous, BRL and MXN same](audit/fx_clock.csv). For USDJPY the errors were 8.25, 18.86 and 41.09 bp. [CNH](audit/cnh_daily.csv) returned one daily stamp per request across six requests, outside the cutoff. Its 705 hourly-to-OANDA matches had 2.07 bp median error. |
| Futures jumps | done | [1,979 transitions](roll_days.csv), 729 paired adjustments and 1,250 broken links. [Dated contract checks](audit/roll_checks.csv) across all seven futures. No interpolation across missing pairs. |
| Which market closes first | done | [Clocks](markets.csv) include local time, zone, January and July UTC ranks with ties, normal publication lag, terminal time and freshness. [Moves](moves.csv.gz) record actual previous, first, published and end UTC stamps. |
| Normal and big day | done | 1.2533 times the previous 21 eligible absolute moves, maximum 63 days old, with ≥2z flagged. No release-day change enters its own scale. |
| Managed and stale floors | done | [Grid](markets.csv) has 5 bp for managed Asian FX including CNH, 1 for other FX, 0.5 yield bp and 2 price bp for the remainder. A floor never makes an inactive endpoint eligible. |
| Freeze and no tuning | done | Original definitions, gates, plots, code and synthetic tests in the first commit. Subsequent implementation fixes and exact impact are below. No cutoff, test, gapping rule, date regime or grade was selected on results. |
| Date clustering | done | One leader per US date. Within-date means precede across-date aggregation. 640 dates in the pooled +5 panel. Side tests may overlap one another. |
| 2,000 common circular shifts | done | [Offsets](audit/shifts.csv) by era. Same shifts across markets and tests, preserving clock and co-releases. [Separate primary check](audit/primary_null.csv) gets 818/2,000 tails. Adding one gives p = 819/2,001. |
| Whole family 10% cut | done | 2,654 rows including 28 empty cells at p = 1. Benjamini–Hochberg on all, and separately in each period. No pooled discoveries. |
| Drop best two years | done | [Robustness](robustness.csv.gz) ranks annual contributions by statistic and era. The first test removes 2012 and 2019. |
| Drop 2008 and 2020 | done | Same file, method crises, each test and era. Fixed matching retained. |
| Drop each class | done | [Rebuilt pools](asset_drops.csv) exclude FX, rates, equity, energy, metals and volatility in turn. Replaced pooled probabilities and recalculated surviving q values in tests.csv. |
| Costs beside payoffs | done | C24 grid with [BIS](https://www.bis.org/publ/work93.htm), [Fed](https://www.federalreserve.gov/econres/notes/feds-notes/what-do-quoted-spreads-tell-us-about-machine-trading-market-stress-march-2020-20200925.html) and [pysystemtrade](https://github.com/pst-group/pysystemtrade/blob/bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/csvconfig/spreadcosts.csv) context. These are conservative scenarios. Executable spreads were unavailable. Gross, fee and net in z. Double-cost columns in tests.csv. |
| A/B/C/D | done | 0 A, 624 B, 1,439 C, 591 D. No B passed the multiplicity cut. Each C/D has its own looked_good, broke_it and still_supports text. |
| Thin 3–9 | done | [2,923 dated rows](thin.csv) in 483 test, era and arm combinations with outcomes, costs and shift tails. Empty and one- or two-case estimates remain in tests.csv. |
| Five-line answer first | done | [Verdict](verdict.md) leads with the failed bar and fits within 200 lines. |
| tests.csv, today.json and codex_research.json | done | [Tests](tests.csv) include both period blocks. [Current snapshot](today.json) is dated. [Summary](codex_research.json) uses the nine required keys and the matched reversal rate as base_rate. |
| Three charts | done | [Horizon](charts/01_close.png), [markets](charts/02_markets.png), [touches](charts/03_touch.png). |
| Code with tests | done | [Replay](README.md), [synthetic tests](test_study.py), [file checks](test_outputs.py). Clean Python environment rebuilt market tapes offline and reproduced the statistical exports byte for byte. |
| CSV content | done | 181,941 market-event rows and 65,994 path/anchor rows compressed. Elsewhere dates, flags, survey gaps, normalised measures, derived pricing, diagnostics, costs and counts. No raw market price series. |
| Separate raw-data calculation | done | [Independent code](independent.py), [summary](audit/independent_summary.json) and [row comparison](audit/independent_comparison.csv). Details follow. |
| Branch, draft and scope | done | Only research/c41 on astra/c41-after-us-data-20261227, for one draft PR to main. No production change, SQL, login, data push, merge or ready transition. |

## Independent check and changes after the freeze

A second agent in a separate context used the protocol and the raw source locations, without reading the first code or its results. Its [standalone calculation](independent.py) rebuilt the release calendar, the daily and minute data, 21-change scale and ranked matches. Cases are reconciled before rounding. These are checks of the same hypotheses.

| Headline | Status | Main implementation | Raw rebuild | Final difference |
| --- | --- | ---: | ---: | ---: |
| New dates with +5 matches | done | 628 | 628 | 0 |
| Reversals | done | 330 | 330 | 0 |
| Reversal frequency | done | 52.547771% | 52.547771% | 0 pp |
| Ordinary reversal frequency | done | 50.849257% | 50.849257% | 0 pp |
| Share of first day retained | done | 84.420277% | 84.420277% | 0 pp |
| Early and late reversal counts | done | 203/375 and 127/253 | 203/375 and 127/253 | 0 |
| Mean net after 4 bp (0.089082z) | done | +0.055832z | +0.055832z | 0z |
| +5 touches | done | 475/604 | 475/604 | 0 |
| Ordinary and walk touch rates | done | 80.435982% and 80.204904% | 80.435982% and 80.204904% | 0 pp |
| C33 post-close declines | done | 17/34 and 4/21 | 17/34 and 4/21 | 0 |

| Discrepancy | Status | Resolution |
| --- | --- | --- |
| Market audit join | done | A duplicated last-age field in the coverage and clock tables prevented the initial export. Keep the coverage column. No tape or return changed. |
| Blind touch window | done | The first rebuild accepted shorter Yahoo days and gave 478/607. Requiring the source reader’s complete 24 hourly periods removed 2 Nov, 6 Nov and 3 Dec 2026. All three had recorded touches. It then gave 475/604. |
| Blind weekday adjustment | done | A scalar weekday method was left unevaluated, making the 0.15 mismatch penalty constant. A scalar rank check and the main cross-check identified it. With full weekend date blocks, the matched reversal rate changed from 48.7527% to 50.9023%, and the matched touch rate after the range fix from 80.1600% to 80.3808%. |
| Main exclusion of prior news | done | The first run blocked only the weekday release grid. It had 330/629 reversals, 50.5564% matched, 84.7517% kept, p = 0.4183, q = 0.9599. The blind weekday-only replay reproduced it. This missed, for example, the Sunday 21 Sep 2008 Fed announcement in Monday’s close. Removing 22 Sep as a donor leaves 5 Nov 2008 unmatched. |
| Actual announcement times | done | Apply the frozen first-affected-close rule to both daily and intraday controls, including weekend and after-close high-impact announcements. The two readers now agree on every selected donor and outcome. The full family, year/class checks and intervals were rerun. No test, threshold, cost or era changed. |
| Numerical precision | done | [Row comparison](audit/independent_comparison.csv) shows the largest absolute z difference below 0.000000005 after CSV rounding. The separate agent also checked ranks with a scalar loop. [A second computation of shift tails](check_shifts.py) reproduced all three p-values using the independent raw reader. |
| Other post-freeze edits | done | Added an explicit missing-history check to the funding proxy and made the CFTC unknown flag type-safe. Added explanatory text, receipts, cost columns, charts and reporting checks. No new inferential tests. |

## Daily scope, clock and cost by market

A partial row identifies missing or incomplete OHLC coverage even if the daily reversal test is usable. **Last by cutoff** is the last source session published by the snapshot. A stale intraday observation can still be recorded in coverage but cannot supply an endpoint. Jan / Jul are usual UTC economic closes. Compare these times directly for ordering, or see ranks, release lags and time zones in [markets.csv](markets.csv). Normal floors and round trips are yield bp for rates and price bp otherwise. +5 E/L counts paired new dates through 2018 and from 2019. Filtered highs/lows were never reconstructed.

| Market | Status | First | Last by cutoff | OHLC / rows | Jan / Jul UTC | Floor / cost | +5 E/L | Why |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| USDJPY | partial | 2000-01-03 | 2026-12-24 | 6984/6996 | 22:00 / 21:00 | 1 / 4 | 375/253 | 12 missing or filtered ranges |
| EURUSD | partial | 2000-01-03 | 2026-12-24 | 6986/6998 | 22:00 / 21:00 | 1 / 4 | 371/254 | 12 missing or filtered ranges |
| GBPUSD | partial | 2000-01-03 | 2026-12-24 | 6982/6994 | 22:00 / 21:00 | 1 / 4 | 368/254 | 12 missing or filtered ranges |
| USDCHF | partial | 2000-01-03 | 2026-12-24 | 6985/6997 | 22:00 / 21:00 | 1 / 4 | 371/258 | 12 missing or filtered ranges |
| AUDUSD | partial | 2000-01-03 | 2026-12-24 | 6985/6997 | 22:00 / 21:00 | 1 / 4 | 369/256 | 12 missing or filtered ranges |
| USDCAD | partial | 2000-01-03 | 2026-12-24 | 6985/6997 | 22:00 / 21:00 | 1 / 4 | 370/253 | 12 missing or filtered ranges |
| USDKRW | partial | 2024-03-12 | 2026-12-24 | 696/697 | 22:00 / 21:00 | 5 / 10 | 0/58 | 697 active or verified NY marks, partial ranges |
| USDSGD | partial | 2005-01-03 | 2026-12-24 | 5689/5701 | 22:00 / 21:00 | 5 / 5 | 370/259 | 12 missing or filtered ranges |
| NZDUSD | partial | 2000-01-03 | 2026-12-24 | 6977/6989 | 22:00 / 21:00 | 1 / 4 | 372/258 | 12 missing or filtered ranges |
| USDSEK | partial | 2005-01-03 | 2026-12-24 | 5681/5699 | 22:00 / 21:00 | 1 / 6 | 374/259 | 18 missing or filtered ranges |
| USDNOK | partial | 2005-01-03 | 2026-12-24 | 5689/5701 | 22:00 / 21:00 | 1 / 6 | 372/254 | 12 missing or filtered ranges |
| USDCNH | partial | 2011-02-07 | 2026-12-24 | 4070/4082 | 22:00 / 21:00 | 5 / 6 | 224/257 | 12 missing or filtered ranges. No Yahoo daily comparison |
| USDINR | partial | 2024-03-12 | 2026-12-24 | 487/722 | 22:00 / 21:00 | 5 / 10 | 0/11 | 490 active or verified NY marks, partial ranges. Last print 8h old, excluded |
| USDIDR | partial | 2024-03-12 | 2026-12-24 | 257/680 | 22:00 / 21:00 | 5 / 20 | 0/0 | 380 active or verified NY marks, partial ranges. One complete release window, no match. Last print 5h old, excluded |
| USDTHB | partial | 2005-01-03 | 2026-12-24 | 5640/5684 | 22:00 / 21:00 | 5 / 12 | 365/258 | 44 missing or filtered ranges |
| USDTWD | partial | 2024-03-12 | 2026-12-24 | 704/705 | 22:00 / 21:00 | 5 / 10 | 0/50 | 705 active or verified NY marks, partial ranges |
| USDMYR | partial | 2024-03-12 | 2026-12-24 | 267/691 | 22:00 / 21:00 | 5 / 15 | 0/1 | 405 active or verified NY marks, partial ranges. Last print 12h old, excluded |
| USDPHP | partial | 2024-03-12 | 2026-12-24 | 483/722 | 22:00 / 21:00 | 5 / 15 | 0/19 | 509 active or verified NY marks, partial ranges |
| USDBRL | partial | 2024-03-12 | 2026-12-24 | 692/715 | 22:00 / 21:00 | 1 / 15 | 0/56 | 715 active or verified NY marks, partial ranges |
| USDMXN | partial | 2005-01-03 | 2026-12-24 | 5688/5700 | 22:00 / 21:00 | 1 / 8 | 373/257 | 12 missing or filtered ranges |
| USDZAR | partial | 2005-01-03 | 2026-12-24 | 5688/5700 | 22:00 / 21:00 | 1 / 12 | 371/257 | 12 missing or filtered ranges |
| US2Y | partial | 2000-01-03 | 2026-12-23 | 0/6748 | 20:30 / 19:30 | 0.5 / 0.75 | 298/220 | 4666 separate ranges, unknown cut |
| US5Y | partial | 2000-01-03 | 2026-12-24 | 6735/6773 | 21:00 / 20:00 | 0.5 / 0.6 | 364/256 | 38 missing or filtered ranges |
| US10Y | partial | 2000-01-03 | 2026-12-24 | 6736/6770 | 21:00 / 20:00 | 0.5 / 0.5 | 363/254 | 34 missing or filtered ranges |
| US30Y | partial | 2000-01-03 | 2026-12-24 | 5742/5776 | 21:00 / 20:00 | 0.5 / 0.6 | 364/253 | 34 missing or filtered ranges |
| DE2Y | partial | 2000-01-03 | 2026-12-23 | 0/6855 | 11:00 / 10:00 | 0.5 / 0.8 | 256/184 | 4724 separate ranges, unknown cut |
| DE10Y | partial | 2000-01-03 | 2026-12-23 | 0/6855 | 11:00 / 10:00 | 0.5 / 0.6 | 305/217 | 4898 separate ranges, unknown cut |
| GB10Y | partial | 2000-01-04 | 2026-12-17 | 0/6814 | 16:30 / 15:30 | 0.5 / 0.8 | 371/256 | 4852 separate ranges, unknown cut. Stale by 7 days |
| JP10Y | partial | 2000-01-04 | 2026-12-23 | 0/6610 | 06:00 / 06:00 | 0.5 / 0.8 | 320/242 | 4640 separate ranges, unknown cut |
| AU10Y | partial | 2000-01-04 | 2026-12-16 | 0/6792 | 06:00 / 07:00 | 0.5 / 1 | 352/250 | 2870 separate ranges, unknown cut. Stale by 8 days |
| SPX | done | 2000-01-03 | 2026-12-24 | 6786/6786 | 21:00 / 20:00 | 2 / 2 | 373/254 | OHLC from first clean session |
| NDX | done | 2000-01-03 | 2026-12-24 | 6786/6786 | 21:00 / 20:00 | 2 / 3 | 369/255 | OHLC from first clean session |
| RUT | done | 2000-01-03 | 2026-12-24 | 6786/6786 | 21:00 / 20:00 | 2 / 5 | 370/253 | OHLC from first clean session |
| SX5E | partial | 2007-03-30 | 2026-12-24 | 4941/4945 | 16:30 / 15:30 | 2 / 4 | 360/254 | 4 missing or filtered ranges |
| DAX | done | 2000-01-03 | 2026-12-23 | 6852/6852 | 16:35 / 15:35 | 2 / 4 | 370/251 | OHLC from first clean session |
| FTSE | done | 2000-01-04 | 2026-12-24 | 6817/6817 | 16:35 / 15:35 | 2 / 5 | 364/251 | OHLC from first clean session |
| N225 | partial | 2000-01-04 | 2026-12-24 | 6606/6607 | 06:30 / 06:30 | 2 / 5 | 350/251 | 1 missing or filtered range |
| TOPIX | partial | 2004-04-01 | 2026-12-24 | 5495/5562 | 06:30 / 06:30 | 2 / 6 | 347/250 | 67 missing or filtered ranges |
| KOSPI | partial | 2000-01-04 | 2026-12-24 | 6642/6644 | 06:30 / 06:30 | 2 / 6 | 351/251 | 2 missing or filtered ranges |
| TAIEX | done | 2000-01-04 | 2026-12-24 | 6615/6615 | 05:30 / 05:30 | 2 / 8 | 346/237 | OHLC from first clean session |
| HSI | done | 2000-01-03 | 2026-12-24 | 6649/6649 | 08:10 / 08:10 | 2 / 8 | 365/249 | OHLC from first clean session |
| HSCEI | done | 2000-01-03 | 2026-12-24 | 6649/6649 | 08:10 / 08:10 | 2 / 9 | 358/254 | OHLC from first clean session |
| CSI300 | done | 2005-04-08 | 2026-12-24 | 5277/5277 | 07:00 / 07:00 | 2 / 10 | 332/227 | OHLC from first clean session |
| NIFTY | done | 2000-01-03 | 2026-12-24 | 6651/6651 | 10:00 / 10:00 | 2 / 10 | 353/250 | OHLC from first clean session |
| STI | partial | 2000-01-03 | 2026-12-24 | 6752/6753 | 09:10 / 09:10 | 2 / 10 | 363/253 | 1 missing or filtered range |
| ASX200 | partial | 2000-04-03 | 2026-12-24 | 6754/6757 | 05:12 / 06:12 | 2 / 6 | 352/245 | 3 missing or filtered ranges |
| JCI | partial | 2000-01-04 | 2026-12-23 | 6541/6546 | 09:05 / 09:05 | 2 / 15 | 347/241 | 5 missing or filtered ranges |
| IBOV | done | 2000-01-03 | 2026-12-23 | 6685/6685 | 21:00 / 21:00 | 2 / 12 | 372/256 | OHLC from first clean session |
| BRENT | partial | 2000-01-04 | 2026-12-24 | 5440/6815 | 19:30 / 18:30 | 2 / 10 | 307/181 | 1375 missing or filtered ranges |
| WTI | partial | 2000-01-04 | 2026-12-24 | 6323/6735 | 19:30 / 18:30 | 2 / 10 | 370/228 | 412 missing or filtered ranges |
| NATGAS | partial | 2000-01-04 | 2026-12-24 | 5752/6709 | 19:30 / 18:30 | 2 / 20 | 370/247 | 957 missing or filtered ranges |
| TTF | partial | 2017-10-23 | 2026-12-24 | 1775/2291 | 16:30 / 15:30 | 2 / 25 | 28/219 | 516 missing or filtered ranges |
| GOLD | partial | 2000-08-30 | 2026-12-24 | 5414/6599 | 18:30 / 17:30 | 2 / 5 | 335/240 | 1185 missing or filtered ranges |
| SILVER | partial | 2000-08-30 | 2026-12-24 | 4682/6601 | 18:25 / 17:25 | 2 / 10 | 322/226 | 1919 missing or filtered ranges |
| COPPER | partial | 2000-08-30 | 2026-12-24 | 6184/6610 | 18:00 / 17:00 | 2 / 8 | 333/228 | 426 missing or filtered ranges |
| VIX | done | 2000-01-03 | 2026-12-24 | 6789/6789 | 21:15 / 20:15 | 2 / 75 | 373/256 | OHLC from first clean session |
