# 8. What reversed in January?

**The strongest regularity was relative performance.** Over the first ten January S&P sessions, low-momentum shares outperformed in 11/11 episodes vs 51/76 eligible years. The S&P rose in 7/11 vs 48/76. A stricter definition of rebound leaves the index up only 2/6 times vs 48/76 (THIN). All 11 historical drawdowns had at least some recovery, so the loose definition cannot isolate the extra information in a bounce.

**Story unknown.** The observed cross-section is consistent with demand for laggards. It cannot identify managers chasing December performance or investors delaying disposals until January. Calendar-year winners can suffer from deferred gain-taking. A relative gain for losers does not require net purchases of losers. From 31 Dec 1997 to 15 Jan 1998, both reconstructed baskets fell, the bottom quintile by 1.47% and the top by 2.85%.

## Decision and clocks

- [Design](t08_design.md) and [formation ledger](../cases/t08_calendar.csv). December 1950 to December 2025 gives 76 completed year-ends and January 1951 to January 2026 outcomes. Each December close is measured against the highest close from November’s last session to that day. Take the deepest percentage loss, earliest tie, and require a fall of at least 5% and a final close strictly above that trough. One observation per year. No intraday marks.
- The final December close determines the signal and the idealized entry. These are gross index, factor and basket observations. The exact closing sort is an attribution exercise. A portfolio manager could not learn the final ranks and then execute at those exact marks. Prior-session VIX sets the regime. The VIX outcome uses the official daily close and is a change in volatility points.
- December runs from November’s final close through the last December close. January starts at that December mark. J5 and J10 end at the fifth and tenth S&P sessions. J5_J10 starts at session five and ends at session ten. Jan14 ends at the last close on or before 14 January, eight to ten S&P sessions. For the two early years with CRSP Saturday observations, use all native factor returns in each interval. The Saturday 30 Dec 1950 factor observation belongs to December. The S&P series uses the published weekday bars.
- [Events](../cases/t08_events.csv) and [all years](../cases/t08_paths.csv) show exact start and end dates, separate December and January legs, and both sides of each spread. A blank price on any required session makes that measurement unknown. No carry, zero imputation, or skipping across a blank. A valid later stand-alone leg can still be measured.

## Episodes

Each row starts at the prior November close for the December return. The S&P drawdown uses the dated peak and trough in the formation ledger. Recovery is the share of point loss regained by the decision close. Both January columns run from that decision close through the dated tenth S&P session.

| Decision close | Peak to trough | Recovered | December S&P | January exit | January S&P | January low − high momentum |
|---|---:|---:|---:|---|---:|---:|
| 1957-12-31 | −5.61% | 26% | −4.15% | 1958-01-15 | +2.50% | +5.74 pp |
| 1973-12-31 | −5.69% | 93% | +1.66% | 1974-01-15 | −3.40% | +3.52 pp |
| 1974-12-31 | −7.09% | 72% | −2.02% | 1975-01-15 | +5.22% | +9.55 pp |
| 1980-12-31 | −9.37% | 64% | −3.39% | 1981-01-15 | −1.13% | +5.04 pp |
| 1982-12-31 | −5.24% | 72% | +1.52% | 1983-01-14 | +4.27% | +4.98 pp |
| 1997-12-31 | −5.19% | 74% | +1.57% | 1998-01-15 | −2.03% | +1.10 pp |
| 2000-12-29 | −8.37% | 48% | +0.41% | 2001-01-16 | +0.48% | +19.01 pp |
| 2002-12-31 | −6.51% | 7% | −6.03% | 2003-01-15 | +4.36% | +6.16 pp |
| 2008-12-31 | −8.93% | 109% | +0.78% | 2009-01-15 | −6.59% | +1.92 pp |
| 2018-12-31 | −15.74% | 35% | −9.18% | 2019-01-15 | +4.13% | +5.35 pp |
| 2022-12-30 | −7.28% | 19% | −5.90% | 2023-01-17 | +3.95% | +8.55 pp |

## When and where the spread appeared

The base includes every eligible year-end on the same series and clock, including events. Positive means strictly above zero. THIN means fewer than ten cases. [Full comparisons](../cases/t08_tests.csv) include counts, rates, means, medians, both denominators and episode years.

| Year-end close → tenth January S&P close | Positive vs all | Mean vs all | Median vs all | Two-sided p |
|---|---:|---:|---:|---:|
| S&P 500 price | 7/11 vs 48/76 | +1.07% vs +0.52% | +2.50% vs +1.13% | 100% |
| Low − high momentum | 11/11 vs 51/76 | +6.45 vs +1.49 pp | +5.35 vs +0.95 pp | 1.27% |
| Calendar losers − winners · THIN | 5/6 vs 14/30 | +6.25 vs +0.51 pp | +6.61 vs −0.90 pp | 7.25% |
| French SMB | 9/11 vs 54/76 | +2.95 vs +1.12 pp | +2.87 vs +1.22 pp | 49.40% |
| Russell 2000 − 1000 · THIN | 3/6 vs 16/34 | +0.64 vs −0.02 pp | +0.31 vs −0.54 pp | 100% |
| S&P 600 − 500 · THIN | 3/6 vs 15/37 | −0.16 vs +0.04 pp | −0.52 vs −0.55 pp | 66.96% |
| S&P equal weight − cap · THIN | 2/2 vs 12/19 | +1.42 vs +0.34 pp | +1.42 vs +0.27 pp | 50.88% |
| RSP − SPY · THIN | 3/3 vs 15/23 | +1.15 vs +0.25 pp | +1.11 vs +0.27 pp | 52.57% |
| VIX change · THIN | 1/6 vs 12/36 | −0.56 vs −0.06 pts | −1.94 vs −0.99 pts | 63.99% |

- **Most of the momentum reversal arrived in week one.** Year-end to session five averaged +5.95 vs +1.84 pp, 11/11 positive vs 59/76 (p 11.01%). Session five to ten added +0.50 vs −0.35 pp, 6/11 vs 28/76 (p 31.03%). In the 2008 episode the first interval gained 12.10 pp and the second gave back 10.18 pp.
- **Literal fortnight.** Year-end to the last close through 14 January, low minus high momentum won 11/11 vs 52/76 (p 1.37%), calendar-year losers won 6/6 vs 15/30 (THIN, p 1.69%), and the S&P rose 6/11 vs 45/76 (p 75.07%). The 31 Dec 2008 calendar-year sort was ahead by just 0.10 pp on 14 Jan 2009 and behind by 1.72 pp on 15 January. Its apparent perfect record depends on the exit date.
- **Chance.** Conditional on the observed count of positive years in each asset and horizon, permute the event labels without replacement. Sum exact hypergeometric masses no greater than the observed mass for a two-sided p. The 5 definitions × 9 outcomes × 4 windows give 180 cells. The lowest raw p is 1.27%, or 100% after Bonferroni. This assumes exchangeable annual observations and does not capture all time variation. Regime rows are descriptive, with unadjusted p for context.

## Does the rebound definition matter?

All rows use the year-end close through the tenth January S&P close. Bases remain 76 years. The November-only variants measure loss and recovery from the fixed final November close.

| At least 5% down, followed by | S&P positive vs all | Low − high momentum positive vs all |
|---|---:|---:|
| Running high, any recovery | 7/11 vs 48/76 | 11/11 vs 51/76 |
| Running high, ≥50% of point loss regained · THIN | 2/6 vs 48/76 | 6/6 vs 51/76 |
| November only, any recovery · THIN | 5/7 vs 48/76 | 7/7 vs 51/76 |
| November only, ≥50% regained · THIN | 1/3 vs 48/76 | 3/3 vs 51/76 |
| Running high, finished at or above November close · THIN | 2/5 vs 48/76 | 5/5 vs 51/76 |

## Regime controls

[Every split](../cases/t08_splits.csv) uses the same horizon, asset and regime for the comparator. Each entry below is positive cases / observed cases vs positive years / all eligible years from the final December close through session ten in January. All rows except the positive-week row are THIN or have no events. Unknowns are retained.

| State at year-end | S&P vs all | Low − high momentum vs all |
|---|---:|---:|
| Above 50 and 200 sessions | 1/3 vs 35/52 | 3/3 vs 34/52 |
| Above 50 only | 0/1 vs 3/8 | 1/1 vs 5/8 |
| Above 200 only | n=0 vs 3/4 | n=0 vs 3/4 |
| Below or at both | 6/7 vs 7/12 | 7/7 vs 9/12 |
| Prior 5 sessions positive | 6/10 vs 32/55 | 10/10 vs 39/55 |
| Prior 5 nonpositive | 1/1 vs 16/21 | 1/1 vs 12/21 |
| Prior 21 sessions positive | 1/3 vs 35/54 | 3/3 vs 36/54 |
| Prior 21 nonpositive | 6/8 vs 13/22 | 8/8 vs 15/22 |
| Prior VIX above its 252-session median | 3/5 vs 9/16 | 5/5 vs 10/16 |
| Prior VIX at or below | 1/1 vs 15/20 | 1/1 vs 11/20 |
| VIX unknown | 3/5 vs 24/40 | 5/5 vs 30/40 |
| Fed raising | 2/3 vs 16/28 | 3/3 vs 20/28 |
| Fed other | 5/8 vs 29/44 | 8/8 vs 28/44 |
| Fed unknown | n=0 vs 3/4 | n=0 vs 3/4 |
| Before 2010 | 5/9 vs 36/60 | 9/9 vs 42/60 |
| Since 2010 | 2/2 vs 12/16 | 2/2 vs 9/16 |

Trend compares the signal close with its 50- and 200-session simple means, in that order. A means above, B otherwise. Prior moves end on the decision close. Fed raising means the previous calendar day’s US policy rate exceeds its value three months earlier, using BIS when both observations are available from 19 Dec 1985, H.15 effective funds otherwise. The effective rate is a proxy. Era splits use the December year.

## Which losers and which weights?

- **Broad momentum and size.** The [French daily momentum file](https://raw.githubusercontent.com/SimonKurono/robust-portfolio-optimization/e04c398f341a37a000deae610533c14bf3cd4eaa/data/F-F_Momentum_Factor_daily.csv) forms portfolios daily using past returns from days −250 to −21. It averages the two size groups’ value-weighted high and low portfolios using NYSE 70th and 30th percentile cutoffs. We reverse its sign. The 21-day skip excludes much of the December move. The [size series](https://raw.githubusercontent.com/SimonKurono/robust-portfolio-optimization/e04c398f341a37a000deae610533c14bf3cd4eaa/data/F-F_Research_Data_Factors_daily.csv) is French SMB. Both are arithmetic sums of daily factor percentage points, gross. These are archived April 2026 database files, with no claim that subsequent revisions were known at formation.
- **Calendar-year returns.** Use the [historical S&P member list](https://github.com/fja05680/sp500/tree/6dbde3d1160add8a45ce407d226929854229f8c9) effective on the signal date from 1996. Rank by the adjusted-close return from the preceding December’s final session through the current December’s final session. Require positive quotes at every formation session. Set each tail to the integer part of one fifth of the rankable names, breaking ties by symbol. Equal initial dollars per security, hold fixed shares through January with no replacements. Session five to ten retains the weights drifted to day five. Any missing selected price would invalidate that leg. December performance of these same names is retrospective attribution only.
- **Selection risk is large.** A retrospective membership history helps avoid using today’s index. The vendor still loses delistings and renamed securities. Historical identities cannot be certified from tickers alone. Known mismatches are excluded explicitly. [Baskets](../cases/t08_baskets.csv) give coverage, symbols, annual returns, inaccessible names and identity exclusions. [Quote receipts](../cases/t08_stock_sources.csv) give exact requested periods, retrieval time, corporate labels, endpoint dates and file hashes where available. Coverage in the six event years was 166/500 (1997), 207/500 (2000), 226/500 (2002), 287/500 (2008), 415/505 (2018) and 465/503 (2022). This is a biased cross-check.
- **Index comparisons.** SPX is a price return, including pre-1957 predecessor history. Russell 2000 minus 1000, S&P 600 minus 500, and S&P equal minus cap are simple price return differences in pp. RSP minus SPY uses adjusted closes. Yahoo histories can include backfills. Start dates below are first available observations, not verified investable launches. The 2018 equal-weight index is missing 24 and 31 December. The ETF pair measures that episode separately. A 24 Dec 2014 Russell 1000 gap blocks the December leg alone.

## The open December and dated inputs

By 30 Dec 2026, the S&P was down 0.18% from the 30 November close. It fell 6.92% from 7,405.98 on 3 December to 6,893.46 on 15 December, then rose 6.35% to 7,331.44 on 30 December. That regained 85.46% of the point loss. **The 31 December close is missing by design.** No 2026 monitor enters a test. On the [scheduled XNYS clock](../cases/t08_prospective.csv), 30→31 Dec is the pending formation leg, then 31 Dec→8 Jan 2027 is J5, 31 Dec→15 Jan J10 and 31 Dec→14 Jan the literal fortnight.

[Non-stock receipts](../cases/t08_sources.csv), [daily 22–30 Dec audit](../cases/t08_audit.csv), [stock audit](../cases/t08_stock_sources.csv) and [shared rates](../cases/common_close_audit.csv) contain dates and gaps. US bars use New York dates. All eight current market series and 503 current constituent histories have the six expected closes including 24 December. The 25th was a holiday and 26–27 December were the weekend. Historical-only symbol requests end after their last relevant January. Their December 2026 cells are out of scope.

| Series used | First observed | Last observed |
|---|---|---|
| S&P 500 | 1927-12-30 | 2026-12-30 |
| VIX | 1990-01-02 | 2026-12-30 |
| Russell 2000 / 1000 | 1987-09-10 / 1992-12-10 | 2026-12-30 |
| S&P 600 / S&P 500 Equal Weight | 1989-01-03 / 2006-12-08 | 2026-12-30 |
| RSP / SPY | 2003-05-01 / 1993-01-29 | 2026-12-30 |
| French SMB / momentum | 1926-07-01 / 1926-11-03 | 2026-04-30 |
| Historical roster changes | 1996-01-02 | 2026-12-21 |
| BIS policy / H.15 effective | 1954-07-01 | 2026-12-21 / 2026-12-29 |

## Sources wanted

- A dated all-security return file with delistings, identifier history and corporate actions, including pre-1996 membership. Of 1,306 requested symbols, 469 returned HTTP 404, 188 HTTP 400, 12 a different instrument type and two an empty feed. The remaining 635 still have individual date and identity limits. No alternate route around source restrictions was used.
- Earlier, gap-free equal-weight and VIX histories. French data beyond April 2026 for a current December mark. The archive covers all completed January windows.
- Direct contemporaneous trading, positioning or tax-lot data linking these specific episodes to either proposed motive. The performance data alone do not establish causality.

## Reproduce

From `research/d17` with the shared dependencies, run `python code/t08_study.py`, then `python code/t08_chart.py` and `python code/t08_verify.py --raw`. The first run requests the symbol-level data and stores quote receipts locally. The offline ledger checks alone use `python code/t08_verify.py`. Public vendor revisions can change a future download. Compare the recorded SHA-256 values before attributing a difference to code.
