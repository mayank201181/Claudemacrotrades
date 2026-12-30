## 3 · Equity leadership after a strong-dollar December | C

### 1. Prior research

No study below validates the December DXY threshold. The closest published test uses equity-index momentum portfolios.

- [Asness, Moskowitz & Pedersen (2013)](https://www.aqr.com/Insights/Research/Journal-Article/Value-and-Momentum-Everywhere) find momentum across markets, including country indices. Their published equity portfolios allow a January comparison.
- [Moskowitz, Ooi & Pedersen (2012)](https://www.aqr.com/Insights/Research/Journal-Article/Time-Series-Momentum) test the direction of each index’s own trend. Their equity factor checks a different form of momentum.
- [Keloharju, Linnainmaa & Nyberg (NBER 20815)](https://www.nber.org/papers/w20815) find seasonality in international index returns tied to common factors.
- [Poterba & Weisbenner (1998)](https://www.nber.org/papers/w6616) link US tax-loss incentives to the turn of the year. Tax regimes differ across markets.
- [Hofmann & Park (2020)](https://www.bis.org/publ/qtrpdf/r_qt2012b.htm) document emerging-market growth risk after dollar strength. That leaves the cross-country ranking question open.

### 2. Fresh evidence

“Above” means the last December DXY close exceeded the mean of its last 50 closes, including that one. A reversal means a negative **winners less losers** return. For January *y*, the last local December close of *y−2* to the last December close of *y−1* sets ranks. That second close to the twentieth subsequent local close measures performance. An equal-weight basket holds the integer part of one third of eligible names on each side. If any selected name lacks a complete window, the year drops out. AQR uses the full calendar month.

| Evidence | Complete Januaries | Above average | At or below | All | Median spread, above / all, pp |
|---|---|---:|---:|---:|---:|
| D13 local indices | 1998–2026 | **9/10** | 4/15 | **13/25** | −1.30 / −0.44 |
| Local before 1995, ≥6 names | 1989–93 | 2/3 | 0/1 | 2/4 | −1.26 / +0.12 |
| Local before 1995, ≥3 names | 1986–93 | 2/3 | 2/4 | 4/7 | −1.26 / −1.26 |
| USD ranks and returns | 1998–2026 | 7/10 | 3/14 | 10/24 | −2.37 / +0.36 |
| **Country ETFs** | 1998–2026 | **6/13** | 7/16 | **13/29** | **+1.02 / +0.57** |
| Fed broad dollar, local returns | 1998–2026 | 8/9 | 5/16 | 13/25 | −1.09 / −0.44 |
| AQR equity-index thirds | 1986–2025 | 10/20 | 7/20 | 17/40 | −0.31 / +0.74 |
| AQR rank-weighted momentum | 1986–2025 | 12/20 | 8/20 | 20/40 | −0.46 / −0.11 |
| AQR equity-index own trend¹ | 1986–2026 | 9/20 | 6/21 | 15/41 | +0.71 / +3.36 |

**The ETF result barely clears the direction test.** Only one complete low-dollar year before 1995 had six or more names. The [precommitted fallback](../protocol.md) therefore uses country ETFs. Their reversal rate rose from 44.83% overall to 46.15% following a strong dollar. That 1.33 percentage point difference counts as agreement by the specified rule. The median ETF spread still favoured winners by 1.02 points. The 95% exact interval on 6/13 spans 19.2%–74.9%.

- **Before 1995.** A separate [available-close check](early_counts.csv) keeps the six-name floor and uses every dated close on the same roster. [Nikkei’s daily lists](early_sources.csv) restore Saturday sessions and December endpoints. Other markets may still miss dates. For 1988–94, winners lagged in **3/4** high-dollar years against **4/7** overall. The median spreads were −2.20 and −0.45 points. This supports the sign, with only four high-dollar observations. [Disputed days](early_disputed.csv) include 29 Jan 1990 in Singapore. If it traded, its unknown close would have needed to fall below about 1,253.08 to turn that year into a hit. The next observed print was 1,518.10. [Legs and blank dates](early_members.csv) · [Annual extremes and ranges](early_events.csv)
- **Conversion and ETFs.** USD ranks and returns use official FX references dated on or before each local date, up to five calendar days old. That clock can lag the market. The ETF panel uses USD adjusted closes for 36 single-country iShares funds, subject to survivorship. Seventeen began in March 1996, making January 1998 the earliest possible full-year comparison.
- **Dollar and momentum.** The [Fed’s broad dollar](https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip) uses the legacy series before 2006, with no mixed average. [AQR’s index thirds](https://www.aqr.com/Insights/Datasets/Value-and-Momentum-Everywhere-Portfolios-Monthly) cover up to 18 developed markets, skip the most recent month in the sort and measure full January. The [rank factor](https://www.aqr.com/Insights/Datasets/Value-and-Momentum-Everywhere-Factors-Monthly) and ¹[own-trend factor](https://www.aqr.com/Insights/Datasets/Time-Series-Momentum-Factors-Monthly) have different weights and exposures. For own trend the hit is a negative factor return. The monthly files contain no intramonth paths or separate roll effects. Local cash indices and ETFs require no contract switch.
- The same years and countries recur across checks. [One row per year and panel](events.csv) · [Dated formation and forward legs](members.csv) · [Inputs and hashes](sources.csv).
- The date ranges show the first and last complete observations with a dollar reading. D13 considered 1995–2026. Seven baskets were incomplete, six of them in high-dollar years. [Replication counts and intervals](replications.csv)

### 3. Chance

| Test | Result |
|---|---:|
| At least nine reversals in ten, 20,000 shuffles + identity | 59 / 20,001 = **0.295%** |
| Exact check, drawing ten from 25 with 13 reversals | 0.271% |
| Either tail across 1,424 variable comparisons | 19,246 / 20,001 = **96.225%** |
| Conservative bound across 1,880 D13 table rows, two directions | 100% |
| Three-topic Benjamini–Hochberg q | **100%** |

The one-sided test moves the DXY labels among 25 eligible Januaries, retaining ten high years. The replay uses the same random year orderings across D13’s five asset classes, January, July and pooled months, horizons, regime cutoffs, asset filters and pre-event splits. It counts either direction whenever the smallest tail is as rare as the original. Within a given year the names move together. The original scan did not publish every individual monthly mask. The replay therefore approximates the research choices, and no adjustment here covers the selection among ten topics. [Searched cells](search.csv) · [Frozen method](methods.md) · [Joint 10% test](../decisions.csv).

**Both statistical hurdles fail.** Only 58 random orderings matched the fixed result, yet 19,245 produced a comparison at least as extreme somewhere in the search. That misses 5% before applying the 10% false-discovery rule. The broad-dollar substitution still gives 8/9, but shares the same index history. A holder of last year’s laggards has little basis to treat 9/10 as a forecast. Neither adjusted number estimates the probability that the idea is false.

### 4. Matched Januaries

[Minimum-distance pairing](matched.csv) assigned each high-dollar January a distinct control from the 15 remaining years. It used the prior calendar year’s MSCI World USD return, the gap between annual winner and loser returns, and December’s final VIX level, all standardized before measuring distance.

| Metric | High DXY | Matched controls | All controls |
|---|---:|---:|---:|
| Reversals by local close 20 | **9/10** | **2/10** | 4/15 |
| Mean prior world return | +8.67% | +15.78% | +8.57% |
| Mean formation spread | 35.56 pp | 30.25 pp | 28.00 pp |
| Mean VIX | 18.86 | 17.12 | 19.33 |

Eight pairs reversed only on the high-dollar side and one only on the control side. The one-sided paired sign test is 1.95% before allowing for selection. [Balance](balance.csv) improved on rank dispersion but worsened on prior world performance and VIX. World returns still differed by 7.11 points, or 0.39 standard deviations. This passes the frequency comparison and leaves the dollar’s independent contribution unresolved.

**The size of the dollar effect depends on the control weights.** Giving the 15 other years [nonnegative weights](control_balance.csv) that exactly match the three strong-dollar group averages raises their reversal frequency from 20% in the original pairs to **44.7%**, against 90% after a strong dollar. These weights use only information known before January and spread exposure as evenly as the constraints allow. The effective control count falls to 7.3.

Only 2011, 2022 and 2025 among the ten cases have a combination of prior world return, dispersion and VIX that a weighted average of the other 15 years can reproduce individually. Even the three group means can be matched using only reversal years or only non-reversal years if one chooses weights with hindsight. Those extremes illustrate the [limits of matching](supplements.md). The frequency advantage survives mean balancing. Seven years cannot be matched exactly, even by combining control years. That leaves room for other explanations.

### 5. Fragility

Each entry counts years in which winners lagged. The columns use the number of DXY closes in the trailing mean including that December close. The last column drops the dollar test. Only the bold cell enters the fixed-rule test. [All 80 combinations with mean and median spreads](fragility.csv)

| Names per side | Local exit | 20 | 50 | 100 | 200 | All |
|---|---|---:|---:|---:|---:|---:|
| Third | 5 | 5/9 | 6/10 | 5/9 | 5/9 | 11/26 |
| Third | 10 | 4/9 | 6/10 | 5/9 | 6/9 | 11/26 |
| Third | 15 | 5/9 | 8/10 | 6/9 | 6/9 | 13/25 |
| Third | 20 | 6/9 | **9/10** | 7/9 | 7/9 | 13/25 |
| Third | Last January close | 3/7 | 6/8 | 4/7 | 3/6 | 10/22 |
| 3 | 5 | 7/11 | 8/12 | 7/11 | 7/11 | 12/28 |
| 3 | 10 | 6/11 | 8/12 | 7/11 | 7/11 | 12/28 |
| 3 | 15 | 6/11 | 8/12 | 6/11 | 6/11 | 15/27 |
| 3 | 20 | 7/11 | 9/12 | 8/11 | 8/11 | 17/27 |
| 3 | Last January close | 7/10 | 9/11 | 8/10 | 7/9 | 15/25 |
| 5 | 5 | 5/10 | 6/11 | 5/10 | 5/10 | 11/27 |
| 5 | 10 | 6/10 | 6/11 | 5/10 | 6/10 | 11/27 |
| 5 | 15 | 6/10 | 8/11 | 6/10 | 6/10 | 14/26 |
| 5 | 20 | 7/10 | 9/11 | 8/10 | 8/10 | 15/26 |
| 5 | Last January close | 4/8 | 6/9 | 4/8 | 3/7 | 8/23 |
| 7 | 5 | 5/9 | 7/10 | 6/9 | 6/9 | 12/26 |
| 7 | 10 | 6/9 | 7/10 | 7/9 | 7/9 | 15/26 |
| 7 | 15 | 5/9 | 8/10 | 6/9 | 6/9 | 12/25 |
| 7 | 20 | 6/9 | 9/10 | 8/9 | 8/9 | 14/25 |
| 7 | Last January close | 2/7 | 5/8 | 4/7 | 3/6 | 8/22 |

Removing each high-dollar January leaves 8/9 or 9/9 reversals. Removing any other year leaves 9/10. The corresponding unconditional rates are 12/24 or 13/24. [All 25 omissions](leave_one_out.csv)

Timing matters. The frozen third produced 6/10 by local close 10 and 9/10 by close 20. **Every one of the ten high-dollar baskets had a February exit somewhere.** Using each market’s last January close instead gives 6/8 against 10/22 overall under D13’s freshness rule. The calendar checks below are separate from this grid.

**Five of the six missing high-dollar years also reversed.** A separate [calendar audit](calendar_audit.csv) gives **14/16 against 19/32** by close 20, with a median high-dollar spread of −1.66 points. Winners lagged in 1995, 1996, 2000, 2012 and 2015. They led by 0.53 points in 1997. The only omitted low-dollar January, 2001, also reversed. Excluding 2000 entirely gives 13/15 against 18/31. These historical repairs leave the original matched sample, shuffles and grade unchanged.

- On D13’s original 25 years, the [calendar reconstruction](calendar_counts.csv) gives **8/10 against 13/25** at January-end. Including all seven omitted years gives **12/16 against 18/32**. The gap between strong-dollar years and all years is smaller at January-end. [Nikkei and TWSE](calendar_sources.csv) supply actual sessions including omitted Taiwan Saturdays. The Shanghai calendar and public price records explain long holiday gaps. Two archived series supply the missing Euro Stoxx marks and dated OHLCV covers 2 Jan 2012 in France and Brazil.
- Six dates lack exchange confirmation. The alternate paths treat 2 Jan 1995 in Paris, 2 Jan 1997 in Singapore, 3 Jan 2000 in Zurich and 3, 7 and 10 Jan 2000 in Jakarta as closed. Counting each as open or closed in [all within-year combinations](calendar_scenarios.csv) leaves every sign intact. In 2000 the spread ranges from −8.26 to −6.93 points. These scenarios test the sign at exit. They cannot establish intraperiod extremes on a missing date. [Alternate legs](calendar_members.csv) · [Source qualifications and commands](supplements.md)

### 6. The path

For a holder exposed to laggards catching up, the adverse move is the most the winners led and the favourable move is the most they trailed. Both start at zero and use equal local session numbers. The final column uses the original winners-minus-losers sign. All moves are in percentage points. Multiples divide by the combined range of the two legs over the 20 sessions through entry.

| January | Last market out | Worst adverse, pp | Best favourable, pp | 20-day scale, pp | Adverse magnitude × | Favourable × | Final spread, pp |
|---|---|---:|---:|---:|---:|---:|---:|
| 1998 | 4 Feb | −3.87 | +6.38 | ≥3.875 | ≤1.00 | ≤1.65 | −5.31 |
| 2002 | 1 Feb | **−7.17** | 0.00 | 3.67 | 1.95 | 0.00 | **+5.26** |
| 2006 | 9 Feb | 0.00 | +3.15 | 2.03 | 0.00 | 1.55 | −0.44 |
| 2008 | 1 Feb | −5.16 | +3.09 | 3.38 | 1.53 | 0.91 | −1.09 |
| 2010 | 1 Feb | −0.46 | +2.32 | ≥2.406 | ≤0.19 | ≤0.97 | −0.53 |
| 2011 | 1 Feb | 0.00 | +3.72 | 2.03 | 0.00 | 1.83 | −3.28 |
| 2016 | 1 Feb | 0.00 | +4.92 | 2.83 | 0.00 | 1.74 | −4.80 |
| 2017 | 6 Feb | −0.33 | +1.19 | 1.86 | 0.18 | 0.64 | −0.98 |
| 2022 | 8 Feb | −1.88 | +4.23 | 2.20 | 0.86 | 1.92 | −1.51 |
| 2025 | 7 Feb | −0.40 | +2.89 | 2.09 | 0.19 | 1.39 | −1.81 |

- **The 2008 hit went 5.16 points the wrong way by session seven.** In 2002, the only miss, leaders went 7.17 points ahead by session 18 and finished 5.26 points ahead. The holder’s exposure can be much larger than the eventual relative return.
- A spread across venues has no single observed daily high or low. The scale sums the two baskets’ mean high–low ranges, each weighted at the December close. Missing bars can only raise that scale above its known contribution, so the two bounded rows show **ceilings** on absolute multiples. ASX 200 in 1997 is close-only. Euro Stoxx 50 and SMI have repeated closes on 24 and 31 Dec 2009. One secondary record gives 2,964.96 for Euro Stoxx on 31 Dec versus D13’s 2,966.24. The frozen comparison retains the latter. Two [public archives](range_sources.csv) agree on the missing 20 Dec 2010 Shanghai bar used for the 2011 scale.
- [Session paths](paths.csv) · [Extremes and session numbers](excursions.csv) · [Constituents in native units](leg_excursions.csv) · [Range checks and separate close-to-close scale](range_support.csv) · [Missing bars](range_gaps.csv). The early panel includes the smaller baskets. [Reconstructed cases](calendar_audit.csv) and [pre-1995 rechecks](early_events.csv) have their own extremes and ranges. The broad-dollar test reuses D13’s paths. USD range checks hold the daily FX reference constant within each session.

![Local return paths and country-index replications](equity.png)

### 7. Provisional 2026 ranks and the dollar threshold

From the last local December 2025 close to the date shown. The six leaders and six laggards may change. [All twenty with start dates](current.csv)

| Rank | Leader | 2026 | Dec close | Rank | Laggard | 2026 | Dec close |
|---:|---|---:|---:|---:|---|---:|---:|
| 1 | TAIEX | +31.34% | 24 | 15 | ASX 200 | +3.59% | 24 |
| 2 | KOSPI | +24.495% | 24 | 16 | CAC 40 | +2.86% | 24 |
| 3 | Nikkei 225 | +19.68% | 25 | 17 | Nifty | −3.25% | 24 |
| 4 | SMI | +13.74% | 23 | 18 | Shanghai | −10.36% | 25 |
| 5 | TSX | +11.82% | 24 | 19 | Hang Seng | −11.44% | 24 |
| 6 | FTSE 100 | +10.14% | 24 | 20 | Jakarta | −39.99% | 23 |

Bovespa at +3.64% and ASX 200 at +3.59% are only about five basis points apart at the cutoff. Re-rank after the final local December closes. The next 20 local sessions start from those final closes.

**DXY closed 24 Dec 2026 at 106.06**, 2.3738 points or 2.289% above the 50-close average of 103.6862. Because the last close enters that mean, the rule is off on 31 Dec if and only if

`DXY₃₁ ≤ (4,776.760025 + DXY₂₈ + DXY₂₉ + DXY₃₀) / 49`

assuming all three intervening sessions print. The constant is the sum of the latest 46 closes. Three unchanged closes imply a threshold near **103.97837**. At two decimals 103.97 switches off and 103.98 stays on. Changing any one intervening mark by one point moves the boundary by 1/49 point. [Unrounded calculation](stats.json) · [Dollar history](dollar.csv) · [Methods](methods.md) · [Reproduction](supplements.md)
