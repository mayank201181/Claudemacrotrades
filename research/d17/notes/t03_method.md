# 3 · What margin leverage adds beyond the S&P

**D as a sell signal.** The ratio crossed 10% below its 12-month high while debt was still outgrowing equities. A 63-session short from the following month-end lost 2.80% on average after 5 bp (10 completed observations, 9 non-overlapping, THIN). Price-matched months also tended to rally. The strongest remaining evidence is a larger interim loss, and one shock explains most of that excess over 21 sessions.

## Levels and the two peaks

FINRA is in USD millions. Seasonally adjusted M2 is a monthly average in USD billions. Divide debit balances by 1,000 before computing the ratio. The level is a stock against a monthly average. It cannot distinguish discretionary deleveraging, price effects and changes in account coverage.

| Observation month | Ratio using December 2026 M2 history | Ratio in the selected H.6 vintage | Next month-end entry proxy | Net S&P, entry → +63 sessions |
|---|---:|---:|---|---:|
| March 2000 peak | 6.369% | 6.357% | 28 Apr 2000 | −2.29% to 28 Jul 2000 |
| July 2007 peak | 5.687% | 5.728% | 31 Aug 2007 | +0.44% to 30 Nov 2007 |
| June 2026 peak | 6.509% | 6.487% | 31 Jul 2026 | +3.03% to 29 Oct 2026 |
| November 2026 latest | 5.760% | 5.760% | 31 Dec 2026, pending | Unknown |

The 2000 and 2007 dates are **two hindsight selections**. Their +252-session outcomes explain the appeal of the chart. From 28 Apr 2000 to 29 Dec 2000 the index lost 9.10% gross, then 5.36% to 30 Apr 2001. From 31 Aug 2007 to 31 Dec 2007 it lost 0.38%, then 12.99% to 2 Sep 2008. The peaks were unknowable on the day. The tests use first threshold crossings, independently of these labels.

- The [22 December H.6](https://www.federalreserve.gov/releases/h6/20261222/) shows November M2 of $23,623.4bn. [November debits](https://github.com/mayank201181/Claudemacrotrades/blob/55fe61521967e75be12c27cf8aa4107548578d0a/finra/margin_statistics.csv) were $1,360.714bn. Both series end in November. On that release’s M2 history the ratio fell **11.50%** from June. The monthly path from June through November was 6.509%, 6.115%, 6.239%, 6.321%, 6.155%, 5.760%. The drawdown also clears 10% if each first-seen M2 observation is kept fixed (−11.21%).
- November debits rose 12.06% YoY versus 7.24% for the index, a positive 4.82 percentage-point gap. S&P at November close was only 4.44% off its own trailing monthly high. The ratio still exceeded its prior-only 95th percentile of 5.495%. The October 5% recrossing already has a full 21-session window. The 30 Nov → 30 Dec 2026 net return was −0.23%, with a −6.14% gross low on 15 Dec.
- [Regressions](../cases/t03_regressions.csv) with intercepts on the same economic month give **R² of 20.8% in levels** (January 1997–November 2026, n=359) and **63.7% in YoY percentage changes** (January 1998–November 2026, n=347). The archived observations give 18.2% and 63.7% (January 1999–November 2026, n=335 each). Revised YoY slope is 1.06. The level relation shifts across eras and YoY observations overlap by 11 months. These are contemporaneous associations.

## What the warning buys

First crossing from inside 10% to at least 10% below the current-inclusive trailing 12-month ratio high. Enter at the next month’s last NYSE close. Eligible starts run from 31 Mar 1999 to each table cutoff. Mean and median are long S&P price returns after 5 bp. The worst fall is the minimum gross return from entry including the starting close. Paired median, loss frequency and low columns use all eligible dates as the second number.

| Exit after entry | Last eligible start | n / matched / all | Mean / matched | Median / all | Negative / all | Median worst / all | Matched p for lower mean |
|---|---|---:|---:|---:|---:|---:|---:|
| 21 sessions | 30 Nov 2026 | 10 / 231 / 333 | −0.06% / +0.41% | +1.28% / +1.15% | 30.0% / 37.5% | −3.75% / −1.75% | .359 |
| 63 sessions | 30 Sep 2026 | 10 / 231 / 331 | +2.70% / +3.12% | +4.62% / +2.75% | 30.0% / 32.0% | −6.78% / −3.49% | .411 |
| 126 sessions | 30 Jun 2026 | 10 / 229 / 328 | +6.42% / +4.25% | +7.16% / +5.22% | 40.0% / 28.4% | −9.48% / −4.38% | .744 |
| 252 sessions | 28 Nov 2025 | 10 / 224 / 321 | +8.84% / +8.62% | +14.64% / +10.88% | 30.0% / 24.9% | −13.43% / −6.13% | .508 |

**Year turns.** At +21 the only crossing was 30 Nov 2018 → 31 Dec 2018, −9.18%, then −2.35% to 3 Jan 2019. At +63 the same first leg was followed by +10.56% to 6 Mar 2019. The other +63 crossing went from 30 Oct 2015 to 31 Dec 2015, −1.70%, then −6.89% to 2 Feb 2016. [Each leg](../cases/t03_legs.csv) includes dates and sessions for every horizon and every control. [Leg summaries](../cases/t03_turn_summary.csv) compare like-numbered parts of equally split windows. A 31 December entry has a zero-length first leg. Legs compound gross, and the entire round trip bears one cost.

### The index comparison

S&P price-only rules use the first crossing of the same drawdown threshold. “Delayed” measures price at the economic month-end with the ratio’s lag. “Current” measures it at the entry close against the previous eleven monthly entry closes. Growth gap crosses from non-negative to negative. All rows enter at the following month-end and exit 63 sessions later, net of 5 bp. Last eligible entry is 30 Sep 2026. First eligible entries are March 1999 for the ratio and extremes, February 1999 for the other rules.

| Trigger | n / matched / all | Mean / matched / all | Matched p |
|---|---:|---:|---:|
| Ratio 5% | 19 / 281 / 331 | +4.63% / +2.85% / +1.97% | .872 |
| Ratio 10% | 10 / 231 / 331 | +2.70% / +3.12% / +1.97% | .411 |
| Ratio 15% | 15 / 292 / 331 | −0.18% / +1.15% / +1.97% | .229 |
| S&P 10%, delayed | 11 / 229 / 332 | +0.10% / +0.81% / +1.98% | .358 |
| S&P 10%, current | 11 / 41 / 332 | +2.44% / −0.28% / +1.98% | .900 |
| Debt YoY less S&P YoY crosses below zero | 20 / 310 / 332 | +1.72% / +2.40% / +1.98% | .324 |
| All top-5% months | 26 / 267 / 331 | +1.80% / +2.58% / +1.97% | .335 |
| Top-5% run starts, THIN | 4 / 229 / 331 | +1.41% / +2.08% / +1.97% | .405 |

- Re-arm after exit from **each** region. Repeated crossings of 15% can occur inside a single 10% drawdown. The 15% result contains two 2008 losses above 20% over +63 sessions. Every price threshold, case, matched comparison and sensitivity is in [tests](../cases/t03_tests.csv) and [cases](../cases/t03_cases.csv).
- [Nine of the ten 10% signals](../cases/t03_incremental.csv) had a current price drawdown under 10%. Over +63 sessions these returned +1.77% vs +2.45% across 267 such dates, with mean worst falls of −8.78% vs −4.34% (THIN). None of the ten coincided with a fresh 10% price crossing. At +21 the apparent downside excess weakens sharply when one 2020 window is removed.
- The top-5% rule compares against the expanding 95th percentile of earlier observed ratios with at least 24 prior observations. The four runs are March–July 1999, October 1999–April 2000, June–July 2007 and September 2025–November 2026 (ongoing). The 29 months include three exits not yet observable at +63. These are four clusters. The 2026 readings supply no new independent high-level alarm.
- [Regime splits](../cases/t03_splits.csv) show n, comparator n, means, medians, hit rates and path measures for every main test. At the 10% rule’s +63 exit the pre-2010 sample contains just two events. Later returns were +3.00% vs +3.15% across 201 starts (8 signals, THIN).

## Clock, revisions and checks

[Download receipts and hashes](../cases/t03_sources.csv) distinguish staging from public retrieval. The [FINRA input](https://github.com/mayank201181/Claudemacrotrades/commit/55fe61521967e75be12c27cf8aa4107548578d0a) was staged at 00:16:55 UTC on 31 December. This establishes availability by the run, without proving an earlier release day. The archive supplies balances only. Actual original FINRA publication dates and vintages remain unknown. The conservative next-month-end proxy falls 26–31 calendar days after economic month-end across 334 observed main entries. A 21-calendar-day sensitivity waits for both its date and the selected H.6 release, then uses the first eligible close. It is an estimate, never a historical assertion about FINRA.

**November 2026** would enter on 22 Dec on the fast assumption, but only on 31 Dec under the primary clock. At the 30 Dec cut the next entry’s index state and P&L are unknown. [Scheduled horizons](../cases/forward_clock.csv) from the 31 Dec close reach 2 Feb 2027 at +21 and 5 Apr at +63. The requested window ends 31 Mar, 60 scheduled sessions from year-end.

1. [Board calendar](https://www.federalreserve.gov/releases/h6/releaseDates.json) and [335 release URLs and hashes](../cases/t03_inputs.csv) cover monthly observations January 1999–November 2026. Select the last weekly H.6 before the 21st in the old regime and the single release from February 2021. Historical weekly tables are used only on a later session. Monthly H.6 is [normally released at 13:00 ET](https://www.federalreserve.gov/releases/h6/). The source file records the chosen table, which need not be the earliest release.
2. The main calculation uses all twelve M2 observations printed together in that month’s H.6. The first-crossing test compares the current drawdown with the prior month’s then-known drawdown. Earlier levels for the expanding percentile stay fixed once observed. [18 February 1999](https://www.federalreserve.gov/releases/h6/19990218/) supplies 23 earlier values for calibration only. Revised [H.6 M2.M](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H6&filetype=zip) gives a separate full-history diagnostic, with no presumption that its revisions were knowable.
3. The **2020 revision** illustrates why the clock matters. The [20 February 2020 vintage](https://www.federalreserve.gov/releases/h6/20200220/) puts January 10.186% below peak. The revised figure is 9.978%, moving the crossing to February. The next month-end to +21 sessions changes from **28 Feb → 30 Mar, −11.14%** to **31 Mar → 30 Apr, +12.63%** net. For all completed 10% events the revised-history result is +2.82% vs +0.43% (12 / 240 matched) at +21. The fast archive assumption gives −2.13% vs +0.89% (10 / 231 matched, nominal p=.039). In that version 21 Feb → 23 Mar 2020 alone lost 33.02% net.
4. **After the freeze**, the initial implementation chained individual archived levels. It is retained as the locked-print check on both clocks. Once all twelve cells per vintage were verified, the report used the same-release trailing peak to reflect the chart then observable. Both methods give identical 10% case dates. The additional [leave-one-out diagnostics](../cases/t03_influence.csv) and adverse-path tests are exploratory. Excluding 28 Feb 2020 from events and controls leaves +21 mean worst losses of 4.16% vs 3.89% matched (9 / 230) and +63 losses of 6.40% vs 5.94% (9 / 230). This sensitivity did not replace the complete-sample result.
5. [NYSE Table 1.36](https://www.federalreserve.gov/pubs/supplement/statsupdata/statsupdata.htm#fnstar4) credits NYSE Technologies Market Data in the footnote recording the 17 July 2014 archive removal. [November](https://www.federalreserve.gov/pubs/bulletin/1996/1196p2.pdf) and [December 1996](https://www.federalreserve.gov/pubs/bulletin/1996/1296p2.pdf) p. A24 give dated 1993–95 year-ends and monthly January–September 1996. [The December 2008 overlap](https://www.federalreserve.gov/pubs/supplement/2008/12/table1_36.htm) differs from FINRA in all nine months, including $233.350bn vs $277.568bn for October. The [wider reconciliation](../cases/credit_overlap.csv) finds NYSE below FINRA in **all 69 months** from February 2003 to October 2008. The shortfall ranges from 1.95% to 19.61% of FINRA and averages 8.87%. The [separate early readings](../cases/t03_legacy.csv) lack twelve consecutive months, and [the 1997 index](https://www.federalreserve.gov/pubs/bulletin/1997/97index.htm) lists articles only. No splice. [Overlap sources](../cases/credit_overlap_sources.csv) · [reconciliation code](../code/credit_overlap.py).

### How to audit the figures

Run `t03_study.py`, `t03_chart.py` and `t03_verify.py` from [the code directory](../code/). The dated denominator is committed in `t03_inputs.csv`. Reconstructing that file with `t03_inputs.py` requires the pinned inputs commit, Poppler’s `pdftotext` and the original H.6 vintage. A later XML download can contain revisions.

- Join [monthly signal flags](../cases/t03_monthly.csv), [returns](../cases/t03_windows.csv) and [legs](../cases/t03_legs.csv) on mode, observation month and, for outcomes, horizon. Event file labels `expost_peak` are illustrations, never tests. Positive drawdown columns measure distance below the high. Negative path returns measure losses. Entry is the stated close even where fills are optimistic. Long net equals gross minus 5 bp, short net equals minus gross minus 5 bp. These price returns omit financing and dividends. [Daily blanks and releases](../cases/t03_audit.csv) cover 22–30 Dec. [Common marks and states](common.md) give index and volatility dating, rate source and the reference close.
- A base is every eligible month with a complete forward path, including event months. A matched base averages the means of the signal months’ index buckets, preserving event frequencies. Buckets cross the entry’s 12-month index drawdown bands of below 5%, 5–10%, 10–15% and at least 15% with the sign of the prior 21 sessions. Matched n counts unique dates across those buckets. A smaller absolute return on a positive index path need not make a short profitable.
- [Chance estimates](../cases/t03_tests.csv) are lower-tail means under 49,999 shuffles of consecutive 12-month signal blocks with a random circular offset, preserving the terminal partial block. The matched test uses returns net of each month’s own price-state mean. The same design tests interim lows. Exact circular shifts of all monthly returns and matched residuals provide two terminal checks. These are null diagnostics under approximate stationarity, with limited independent cycles. Non-overlap counts greedily take the next entry on or after the prior exit.
- There are 12 rules on three full panels (same-release H.6 at two lags and revised H.6 at next month-end) plus three drawdown thresholds on two locked-print panels. These 42 specifications × 4 horizons × 6 tests give **1,008 comparisons**, including repeated controls. All Bonferroni-adjusted p-values are 1.00. Split and deletion tables are descriptive.
- For a 2-day to 3-month holder, **avoid a signal-only short or a fresh premium spend**. The sample says little about two-day timing or implied-volatility value. Reconsider the warning if independent ratio drawdowns with benign index states show persistent, net negative returns and the interim loss premium survives removal of the largest shock and plausible changes to publication timing.

## Sources wanted

FINRA publication timestamps and vintage debits, and a continuous pre-1997 NYSE panel with comparable coverage. FINRA and NYSE hosts are outside the public allowlist. NBER’s historical money and banking page and the Fed bulletin directory returned 403. FRED margin search, FRED M2SL and ALFRED series and vintage requests returned 503. Four listed H.6 weekly archives from October 1998 through January 1999 returned 404. No release dates were invented. Current results use the Board’s dated releases and the staged FINRA file.
