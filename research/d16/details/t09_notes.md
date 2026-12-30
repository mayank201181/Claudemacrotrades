# T09 · Sovereign issuance plans

**Korea's size and direction check out.** The reported fall in net supply depends on which 2026 benchmark is used. Japan offers an annual cross-check, with a very different run-up. Other sovereigns do not have verified like-for-like maturity shares in these sources.

## What the two Korean releases actually say

The [ministry release, 29 Dec 2026, pp 1–2](https://raw.githubusercontent.com/kwonmw11/bond-schedule-data/8e1c81d79c931d425c7ebafb2bfcd51fb01aa4fb/data/files/kdi_292260_908b1820cb0a.pdf) and [original 26 Dec 2025 release, p 1](https://raw.githubusercontent.com/kwonmw11/bond-schedule-data/8e1c81d79c931d425c7ebafb2bfcd51fb01aa4fb/data/files/kdi_275397_890f70340277.pdf) are official documents in a frozen public KDI archive. The upstream Korean sites were outside the allowlist. Search of the opening text of all 218 KDI records for annual KTB plans identified these two. The collection is recent. [Arithmetic and source IDs](t09_korea.csv).

| KRW tn except weight | Original 2026 | 2026 actual | 2027 plan | Δ vs original | Δ vs actual |
|---|---:|---:|---:|---:|---:|
| Gross | 225.7 | 216.0 | 219.8 | −5.9 | +3.8 |
| Net | 109.4 | 103.7 | 91.3 | −18.1 | −12.4 |
| Refunding | 116.2 | 112.3 | 128.6 | +12.4 | +16.3 |
| 20/30/50y midpoint | 35% | Unknown | 30% | −5pp | — |
| Implied at midpoint | 79.00 | Unknown | 65.94 | −13.06 | — |

- Net and refunding actuals are implied by the release's stated changes. Amounts are independently rounded. The new release says net fell 17.1 from its prior-plan comparator, implying 108.4. The original says 109.4. March's 1.0 net redemption is mentioned on p 1, but there is no verified bridge between the two bases.
- The guideline is 35/35/30 for 2–3y, 5–10y and 20–50y, each ±5 percentage points. Applying the long band to gross gives 54.95–76.93 vs an original 67.71–90.28. Actual tenor allocations may differ. The 2027 first-half target is 55–60%, with twice-yearly tenor guidance. A smaller target need not mean a smaller auction in every month.
- The 2027 release carries a **17:00 KST publication time**, 16:00 distribution. The earlier plan was also for public release at 17:00. Treat both as after the local market mark. No post-event observation is used for the 2027 plan. The 29 Dec 3y/10y/30y levels were 3.511/3.688/3.964%. From 14 Dec close, changes were −4.7/+6.5/+18.2bp. The last five days steepened 10s30s by 7.4bp and the last 21 by 20.8bp. The D−10 close to D−1 close alternative, nine returns, steepened 8.6bp.
- No dated survey median found. The earlier 2 Dec macro-news report, item 1fmk8wz, discussed the reduction from the government's budget proposal. It is a different comparator from last year's issuance plan.

## Japanese plans

[MOF current index](https://www.mof.go.jp/english/policy/jgbs/debt_management/plan/index.htm) · [historical archive](https://www.mof.go.jp/english/policy/jgbs/debt_management/plan/historical_jgb.htm) · [annual calculations and source filenames](t09_japan.csv). Each fiscal year's initial plan is compared with the first published plan for the prior FY, before supplementary budgets. This also avoids comparing to later restatements labelled initial. FY2010 is a lag only. FY2011–27 yield 17 observations, including the January 2013 and January 2015 delayed budgets. That accounts for calendar 2012 and 2014 having no observation and two each in 2013 and 2015.

- **Long share** = initial scheduled nominal 20y + 30y + 40y issuance divided by calendar-based market issuance including bills and liquidity operations. Use the MOF calendar total, before non-price auctions. The exact maturity mix of liquidity operations is unavailable. Korea's bands have a different denominator, so the two percentages are compared only to their own histories.
- **Net proxy** = legal total issuance less Refunding Bonds. It includes other legal categories such as FILP. It does not measure duration delivered to private holders or all cash redemptions. FY2027 non-refunding issuance rises ¥8.6243tn to ¥53.5577tn, while calendar issuance is flat at ¥168.5tn. The ¥17.4tn long amount stays flat. Against just nominal 2/5/10/20/30/40y supply, its share increases by 0.34pp.
- **THIN** · Five cuts on 22 Dec 2017, 21 Dec 2018, 21 Dec 2020, 27 Dec 2024 and 26 Dec 2025. All five prior ten-session moves were flatter vs 12/16, an 18.1% random draw. All five second days flattened vs 9/16, or 2.9% from drawing five without replacement. Regime overlap and selecting interesting cells make those probabilities descriptive. At +2 the curve was below D−1 on 3/5 vs 8/16. At January end it was below D−1 on 4/5 vs 8/16. Joint flattening on D0 and at January-end occurred on 0/5 vs 2/16. Intervening reversals are allowed. January is background only, **not caused by the event**.
- **Mechanism** · The official [2020](https://www.mof.go.jp/english/policy/jgbs/debt_management/plan/calendar201221.pdf) table shows why relative weight can mislead. The denominator rose ¥92.6tn as scheduled long supply increased ¥6.6tn. For actual cuts in long amount only, 2/7 curves were flatter by the second subsequent close vs 8/16 overall. Alternative nominal-only share cuts gave 5/8 vs 8/16. Direction alone gives no evidence that traders anticipated a particular plan.

For the 25 Dec 2026 plan, MOF 10s30s steepened 1.8bp on the announcement day. Official 28–29 Dec observations were missing. The [separate market series](t11_notes.md#second-source-for-the-last-two-sessions) shows a 130.2bp slope on both 28 and 29 Dec. There is no valid 25 Dec quote on that secondary basis, so it cannot establish the cumulative reaction.

## Scope and source trail

[119 country-year cells](t09_grid.csv) · [68 dated records](t09_roster.csv) · [wire counts](t09_wires.csv) · [early files](t09_early.csv) · [source hashes and URLs](t09_sources.csv). The first pass screened 2010–26 for dated forward-looking sovereign financing announcements. The event table was frozen before matching prices, SHA-256 f600afd1281301880750f070a56abdb54792483bc70733143932f1c316e698f6. No additions after looking at returns.

The 45 annual observations comprise 30 plan records and 15 dated reports. An additional 23 budget or component dates are kept in separate descriptive groups only. A foreign-currency issue, green debut, gross-borrowing target or change in linked issuance is insufficient to classify a cut in the overall long-end share. Blanks mean unverified, never zero.

- **Public headlines** · The early Reuters index covers 262 of 263 selected weekday files in 2010–16, searching from 25 Feb, 10 Mar, 13–19 Aug and 9 Dec through month end except August, stopping 16 Aug 2016. The 31 Dec 2015 file was missing. These are targeted intervals, leaving gaps elsewhere. Read the textual headline records only. The v7 Reuters/Bloomberg archive covers portions of 2016–26 with uneven publisher coverage. CLS public files run Jan 2019 to 12 Jun 2026, missing 27–28 Jul 2024 and 17 and 19 Aug 2025. Macro-news provides October–29 Dec 2026. Search terms cover countries, ministries, bond names, issuance, borrowing, debt sales, budgets and financing, in English and Chinese. Use exact article IDs with the [v7 archive](https://github.com/signalharbor27/historical-bbg-data/releases/tag/v7), [CLS](https://github.com/Jessica-Zhangyj/dlquant/tree/6b245fa09cb628f3bcb812f0662bfef520e65fb4/data/news) and [macro-news](https://github.com/qweeqw231/macro-news/tree/df9fe24cee8dd8984e76d12d3be26bba6c010381/data/archive). An absence from these collections cannot establish no announcement.
- **India** · [17 Union Budget speeches](t09_india.csv) checked against archived page text, including 2019 and 2024 interim budgets. Eleven provided a usable market borrowing line directly or in same-day reporting. Six are budget dates only, including July 2014 where interim coverage was absent. The 2017 number is after buybacks. The 2023 speech rounds gross to 15.4 vs 15.43 in Reuters article 3aaa7a5b. July 2024 amended net to 11.63 vs February's initial 11.75. Preserve original-to-original deltas. The 1 Feb 2026 speech puts net/gross at ₹11.7tn/17.2tn against 11.54/14.82. No verified full-year maturity weights.
- **Germany** · Eight annual reports. D08 article IDs rechecked against v7 and Sina Finance. The 17 Dec 2026 announcement was about €596bn and coincided with an ECB decision. The [contemporaneous dealer calendar](https://raw.githubusercontent.com/kouandco/kouandco.github.io/aebc2bfa0609401ef3e4a06393d7e9cf43bf5d4d/data/auctions.json) reaches only January. The 2019 green-bond headline is partial. For 2015 the archive day differs from the article ID suffix, so retained only as context.
- **UK** · Six dated whole-programme reports, three fiscal updates and one DMO long-issuance comment. Dated dealer headlines on 12 Mar 2019 (£123bn) and 14 Mar 2023 (£232bn and £233bn) concern gross issuance. Poll composition, median and matched original net and long split are unverified. The March 2026 long-amount decline cannot establish a share change.
- **Indonesia** · 16 Aug 2010 Reuters lines 31413 and 33043 report proposed 2011 gross/net of Rp209.5tn/125.5tn. Daily prices are missing then. A [24 Dec 2026 secondary summary](https://raw.githubusercontent.com/soonhokwonjb-del/indo-briefings/1a59bd7c79db3320390afa13f14432593bf46ae2/2026-12-24.md) cites a 2027 net SBN target of Rp833.69tn vs 799.5tn, a 34.19tn increase. Treat as unconfirmed and do not date an event from that later summary. Seven proposed-budget dates and one FX-only programme are separate context.
- **Italy** · No verified complete programme. The 2014 US dollar option has a one-day discrepancy between archive date and identifier. The December 2019 green debut covers only one instrument. Both are tracked as component reports. **Korea** · The 1 Sep 2020 proposed budget ceiling is likewise excluded. No verified annual maturity-share survey in any country.

## Marks and windows

[22–29 Dec audit including closures](t09_audit.csv) · [first, last and missing marks](t09_coverage.csv) · [dated windows and pre-state](t09_windows.csv) · [year-turn legs](t09_turns.csv) · [split counts and bases](t09_summary.csv) · [nearest states](t09_nearest.csv) · [tables](t09_tables.md). The [receipts](t09_sources.csv) identify exact snapshots by filename. The last eligible date is **29 Dec 2026**. No missing session is bridged.

| Market | Source and measurement | Through |
|---|---|---|
| Korea | Bank of Korea ECOS 817Y002 via rate-dashboard, kr_rates.csv. KTB benchmarks since 2 Jan 2020, 2y from 10 Mar 2021 | 29 Dec 2026 |
| Japan | [MOF reference yields](t11_sources.csv), long.csv and short.csv. All four tenors agree with ratesplot | 25 Dec 2026. Missing 28 and 29 Dec |
| Germany | Bundesbank BBSIS Svensson federal zeros, ratesplot fresh_de files. Prior archive agrees through 28 Dec | 29 Dec 2026 |
| UK | BoE nominal spot curve in uk_ak.csv, checked against GeorgeWG123 and uk_full on common dates. 30y from 4 Jan 2016 | 17 Dec 2026 |
| Italy | Banca d’Italia BMK0200 MTS gross benchmark yields via [julesvntr](https://raw.githubusercontent.com/julesvntr/sovereign-rates/126f8fec4c685068ccc37e698bf8d218a6f2e2ea/docs/data/curves/it.csv), separate Investing.com 2y archive from 2018 | 30 Nov 2026 |
| India | Investing.com government benchmarks from 2020 through 2024, then CCIL spot rates rounded to two decimals in in_spot.csv. Restart every state at the break | 18 Nov 2026. [Recent bucket yields](t09_ccil.csv) through 29 Dec are different instruments and kept apart |
| Indonesia | Investing.com government benchmarks in ID3/10/30 via World-Government-Bonds-Market-Yield from 2020. No 2y | 29 Aug 2025 |

- Local session proxies from pandas_market_calendars are JPX, XKRX, XETR, XLON, XMIL, XBOM and XIDX. Add valid weekday marks outside those grids for Japan, Korea, Germany and UK. Exchange holidays can differ from cash bond holidays. Check all marks within each window. A blank invalidates that window. Audit and prior levels are in percent and spreads in percentage points. Changes are bp.
- D0 is the first local session on or after the dated report, shifted to the next session for the two 17:00 Korean plans. Other intraday times are uncertain. A weekend rolls forward, a blank stays blank. Daily legs are D−1 to D0, D0 to +1 and +1 to +2. Through +1 and +2 start at D−1. Before10 uses ten changes from D−11 through D−1. The separate D−10 to D−1 measure contains nine.
- For windows crossing the turn, use the last local close on or before 31 Dec. For example Japan 10s30s after the 27 Dec 2024 plan went +1.3bp from 26 to 30 Dec, then −1.2bp to 6 Jan. Only endpoint direction is used across the turn. January is background only, **not caused by the event**. Show D−1 to the December close, then to the next January close, even for spring budgets with intervening months. January plans run solely from D−1 to that month's end. Persistence requires the endpoint below D−1 and does not require an uninterrupted move.
- C12 via common.py at D−1 uses 5/21-session changes, distances from 50/200-session means, annualised 20-day realised bp volatility against its preceding 252-session median and 5/21-session local 2y moves. No corresponding CFTC leveraged-funds series identified for these local cash curves. Split counts and unconditional figures use the same market, country, scope and valid window. Keep component reports out of the annual base.
- For the last measured annual plan in each country, rank earlier plans using C12 standardised block distances, domestic and separately pooled. The latter mix institutions and curve definitions. Only one earlier Korean annual plan is available, so scale its distance on the earlier pooled sample. The other anchors are historical event states, not current quotes. Italy lacks a full annual anchor and Indonesia lacks marks at its sole annual report.

## Sources wanted

Korean ministry and KDI historical KTB plans, the change from the original to the revised 2026 net basis, India Budget and RBI maturity schedules, Indonesia DJPPR financing plans, Deutsche Finanzagentur programmes, Italian MEF guidelines and UK DMO financing remits were outside the direct allowlist. Seek dated survey medians for net supply and long weights, original timestamps and complete local curves through 29 Dec. Direct BoE glcnominalddata.zip and latest-yield-curve-data.zip returned HTTP 403. The early Reuters 31 Dec 2015 file and obsolete Japanese MOF landing routes returned 404. The current MOF index and its historical archive supplied the Japanese plans.

## Reproduction

From research/d16, with the shared dependencies, Poppler pdftotext, xlrd and BeautifulSoup, run T11's roster first for MOF reference yields. The script reads D08 calendar commit 590753c4ef3c796014085b8ae2d3c936c4069d47 directly. Chinese news uses T10's pinned archives. T09 inputs replay the receipt hashes. The plan transcription and classifications are in t09_plans.py and t09_roster.py. The latter must reproduce the frozen hash before the price step.

```sh
export PYTHONPATH=.cache/deps
for step in inputs japan early news roster windows report
do
  python -B "code/t09_${step}.py" || exit 1
done
```
