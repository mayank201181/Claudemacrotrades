# D14b | Confirmation tests · 28 December 2026

**These three ideas came from a scan of twelve topics with many splits in each.** **None survives the 10% false discovery test.** The [rules and analytical code](protocol.md) were committed before new calculations.

### 1 · D — Two-year sales after Christmas

- Only **1/5** earlier holiday auctions closed higher in yield versus 131/271 other sales. That reverses the modern 11/13 versus 121/287.
- The modern result beats 21/65 matched controls. The rising-month split reproduces at 9/9 versus 69/148. The search-adjusted p rises to **94.5%**.
- TU declined into all nine documented deadlines, then fell further in only one by 15:00. No reliable estimate exists for the move left at 11:00 Singapore.

### 2 · B — FX near one-year lows at the December close

- The basket fell in **13/17** years versus 25/51 matched months. Raw p of 4.42% becomes **100%** after the search.
- The B rests on 1988 alone. Removing 33 blank fixing dates gives **3/6** earlier declines versus **45/74** elsewhere.
- Without 1997, 12/16 still fell. Mean FX loss was 0.103%, just 0.014% relative to inverse DXY and 0.036% after estimated carry.

### 3 · C — Fed minutes after a hike

- D14’s 26/27 included the initial move. Only 14/27 continued, or 15/28 on all exact endpoints. The separate next leg hit 11/26.
- Only 11/28 gained after costs. Hikes beat other hours on the same day but lost 6/15 vs 8/15 at the same clock. Search-adjusted p is 100%.
- For 30 December at 14:00 New York, median absolute TU moves after hikes were 1/32 then 0.5/32 in the two half-hours.

## Joint chance test

| Frozen rule | Raw p, by null | Search p, by null | Final p | BH q | Grade |
|---|---:|---:|---:|---:|:---:|
| 2y auctions, same state / December dates | 0.22% / 0.64% | 94.51% / 57.81% | 94.51% | 100% | D |
| FX, other month-ends / year-ends | 4.42% / 4.31% | 100% / 100% | 100% | 100% | B |
| Hike minutes, all releases | 15.19% | 100% | 100% | 100% | C |

The [joint calculation](tables/joint.csv) takes the larger within-topic search p where two nulls apply, then applies Benjamini–Hochberg to the three finalists at 10%. A search p of 100% means that every shuffle produced at least one result in the tested family as extreme as the frozen one. It says nothing about the probability that a hypothesis is true. The original choice of three topics out of twelve adds selection risk beyond these corrections.

[Evidence register](completeness.md) · [Rules fixed before measurement](protocol.md) · [Data and reproduction](README.md) · [Machine-readable verdicts](codex_research.json)

## 1 · Two-year note sales after Christmas · D

The 11/13 modern result survives matching. It reverses in the earlier auction history, and the modern futures evidence concentrates the price decline **before bidding closes**. Someone already holding duration faced a different historical exposure from someone assessing risk at the deadline.

![Two-year sale-day yield changes and comparison groups](charts/1.png)

### 1. Prior research

- [Lou, Yan & Zhang (2013)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1659239) find secondary Treasury prices fall in the days before predictable auctions and recover soon afterward.
- [Sigaux (2018)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3290443) links part of Italian pre-sale price pressure to supply information arriving before bidding.
- [Bellia (2018)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3718948) finds an intraday yield peak near the auction in Italy and German ten-years, followed by a recovery.
- [Forest & Mackey (2023 revision)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1476111) find that 1990s auction surprises affected Treasury returns differently across maturities.
- [Fleming, Liu & Nguyen (2026)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6447502) find US yields rise into bidding and reverse after it over 33 years. Net order flow transmits dealer constraints.

These studies support separating the concession from the afternoon reversal. None establishes an additional Christmas effect in two-year notes.

### 2. Fresh evidence and timing

| Two-year par yield higher at the sale-day close | 26–31 Dec | All sales | Other sales | Holiday median |
|---|---:|---:|---:|---:|
| D14, Jan 2003–Nov 2026 | **11/13** | 121/287 | 110/274 | +4 bp |
| Same, up in prior 21 sessions | 9/9 | 69/148 | 60/139 | +4 bp |
| **Earlier, 1980–2002** | **1/5** | 132/276 | 131/271 | **−7 bp** |
| Earlier, up in prior 21 sessions | 1/3 | 73/129 | 72/126 | −7 bp |
| Combined, descriptive only | 12/18 | 253/563 | 241/545 | +1.5 bp |

- The five earlier changes were **+8, −8, −13, 0, −7 bp** in 1988, 1990, 1998, 2000 and 2001. The 28.3 percentage point shortfall versus other sales drives the grade. Five dates cannot establish a dependable reverse effect either.
- [US auction ledger](tables/1_us_sales.csv) and [D14 replay](tables/1_d14_replay.csv) use offered maturity. Excluding reopenings of longer originals leaves the holiday counts unchanged, with bases of 117/277 modern and 127/270 earlier. The 1980–2002 archive has 12 sales each year. DGS2 begins 1 June 1976. The earlier yield history alone cannot identify auction dates. The pinned FRED copy matched Fed H.15 on all 12,632 common observations. Treasury's 2y series matched H.15 on all 9,249 common observations. [Archive pins](tables/1_sources.csv) · [Market receipts](tables/1_receipts.csv)
- A flat observation is a miss. Each sale uses the preceding published mark, including over holidays. The pre-sale month ends at that prior mark.

| Calendar check, 26–31 Dec | 1980 onward | 2003 onward |
|---|---:|---:|
| 2y higher, days without any coupon sale | 42/140 | 16/59 |
| First such day in each week | 22/66 | 8/33 |
| First session after Christmas, only if no coupon sale | 13/30 | 3/10 |
| First available no-coupon session in the interval | 19/46 | 7/23 |
| 5y higher on a 5y sale day | 7/12 | 7/12 |
| 2y higher on a 5y sale day | 4/12 | 4/12 |
| 3y or 10y sales in the interval | None | None |

The [daily calendar](tables/1_december.csv) includes linked days for transparency. Every five-year case shares a week with a two-year sale, including one in which the two-year was on 24 December. These provide no independent second vote. No-coupon days weaken a simple holiday explanation. The count alone cannot separate dealer inventory from reduced market depth.

**Other issuers.** Across the completed December seasons through 2025 no eligible date fell on 26–31 December. A blank comparison cannot corroborate the US sale pattern.

| Issuer and first screened year | Two-year | Three-year | Latest December day seen | 26–31 Dec |
|---|---:|---:|---|---:|
| Canada, 1998 | 288 | 91 | 23 Dec 2020 | 0/379 |
| Germany, 1999 | 281 | 1 | 15 Dec 1999 | 0/282 |
| UK, 1998 | 18 | 57 | 20 Dec 2022 | 0/75 |

[Public source files and digests](tables/1_sources.csv) · [individual auctions](tables/1_coupon.csv) · [annual audit](tables/1_foreign_years.csv). Canada uses the Bank of Canada term field where present. Germany includes Schatz and fixed-rate residual maturities. UK uses conventional gilt auctions, combining two DMO-derived panels. Residual terms round to the nearest year. UK qualifying dates start in 2004. Counts here exclude partial 2026 and span the archives only.

**Coverage before 1980.** FRED DGS2 starts 1 June 1976. The auction export begins in late 1979 and its first two-year sale is 23 January 1980. Contemporaneous Fed records place the December two-year offerings on [20 Dec 1976](https://www.federalreserve.gov/monetarypolicy/files/FOMC19761221material.pdf), [21 Dec 1977, scheduled](https://www.federalreserve.gov/monetarypolicy/files/FOMC19771220material.pdf) and [19 Dec 1978](https://www.federalreserve.gov/monetarypolicy/files/FOMC19781219material.pdf), all outside the rule. The [1979 Fed archive](https://www.federalreserve.gov/monetarypolicy/fomchistorical1979.htm) and subsequent meeting materials did not establish the December 1979 date. No complete 1976–79 calendar was verified. Those years supply neither inferred no-sale days nor a selectively reconstructed base.

**Where the decline occurred.** In the next two tables a positive move means a lower futures or proxy price. One unit is 1/256 of a price point, or 0.390625 price bp of par. This is a uniform ruler across changes in the minimum tick. It does not measure yield bp.

| TU across the 13 modern cases | Price lower | Median units |
|---|---:|---:|
| Previous daily close → daily open, approximate | 10/13 | +6 |
| Prior NY reference → 08:30 | 11/13 | +6 |
| Prior reference → 11:00 | 12/13 | +10 |
| Prior reference → bid deadline | 13/13 | +14 |
| Prior reference → 15:00 | 11/13 | +9 |
| 08:30 → 11:00 | 8/13 | +2 |
| 11:00 → deadline | 9/13 | +3 |
| Deadline → 15:00 | 4/13 | −3 |
| Deadline → next 15:00 | 3/12 | −9 |
| 08:30 → 15:00 | 6/13 | 0 |

- [TU paths](tables/1_paths.csv) use completed five-minute bars, 15:00 New York on the prior session or 13:00 on a shortened 24 December. These reference prices approximate settlement. Four pre-2008 deadlines assume 13:00. On **verified clocks alone**, 9/9 declined into the deadline and just 1/9 declined from there to 15:00. The next 15:00 print is missing for the 2005 event. Each median uses its own observations.
- A daily open has no exact 18:00 stamp. A session label can conceal a holiday or a delayed first trade. For example, the 2010 daily feed implies a **46-unit price rise** at the open, while the five-minute tape shows an **8-unit fall** by 08:30. The daytime archive misses the overnight sequence. Even the latest case, 26 December 2023, lies beyond the hourly feed’s 730-day limit. [Hourly alignment tests](tables/1_clocks.csv) yielded no validated 22:00 New York TU pairs. The broker series has seven 18:00 opening quotes. Only four pair with a prior reference, with two price declines and a median decline of 0.15 price bp of par.

**By sale.** The first three TU columns show cumulative price declines from the prior New York reference. The next two restart at the deadline. Moves are rounded to the nearest 1/256 point. A negative sign means a price recovery. An asterisk marks an assumed cutoff.

| Sale | Bid NY | To 08:30 | To 11:00 | To bid | Bid to 15:00 | Bid to next 15:00 |
|---|---:|---:|---:|---:|---:|---:|
| 2004-12-29 | 13:00∗ | +10 | +6 | +14 | +10 | −10 |
| 2005-12-29 | 13:00∗ | −2 | +10 | +18 | −12 | — |
| 2006-12-27 | 13:00∗ | −2 | +18 | +26 | +6 | +20 |
| 2007-12-26 | 13:00∗ | +16 | −10 | +12 | +14 | −22 |
| 2009-12-28 | 13:00 | +6 | +10 | +18 | +14 | +12 |
| 2010-12-27 | 13:00 | +8 | +26 | +24 | −24 | −8 |
| 2015-12-28 | 13:00 | +6 | +4 | +6 | −4 | +16 |
| 2016-12-27 | 13:00 | +4 | +6 | +6 | −2 | −16 |
| 2017-12-26 | 13:00 | +4 | +2 | +2 | −4 | −16 |
| 2020-12-28 | 11:30 | +2 | +4 | +4 | −3 | −4 |
| 2021-12-27 | 13:00 | +12 | +10 | +11 | −2 | −6 |
| 2022-12-27 | 13:00 | +16 | +31 | +55 | −8 | −11 |
| 2023-12-26 | 13:00 | +16 | +24 | +27 | −16 | −42 |

**28 Dec 2020 was the only modern holiday sale with both the 11:30 cutoff and same-day five-year supply.** Cash finished flat. TU had already fallen four units by 11:00, was unchanged to 11:30 and recovered three by 15:00. That one observation cannot establish a separate early-deadline pattern.

**What was left at 11:00 Singapore.** There is no reliable TU estimate. Only three [OANDA two-year CFD](tables/1_asia.csv) quotes were within five minutes before 22:00 New York on the previous calendar day. None was exactly on time. The following numbers are **price bp of par** on that separate feed. Positive numbers denote a price decline.

| Sale | Quote age | To bid | To 15:00 | To 15:00 net | To next 15:00 |
|---|---:|---:|---:|---:|---:|
| 29 Dec 2004 | 5 min | +3.4 | +7.3 | +6.52 | −0.2 |
| 28 Dec 2009 | 3 min | +8.2 | +13.7 | +12.92 | +13.4 |
| 27 Dec 2010 | 4 min | +7.8 | −1.5 | −2.28 | +4.8 |

The proxy tracked the sign of TU in 11/11 paired 08:30–15:00 moves including a flat, with a median absolute difference of 0.19 units. That daytime check cannot establish tradable Asian prices. The three sparse observations end in 2010, all before today's 11:30 deadline convention in this sample.

### 3. Chance

| Shuffle, 10,000 each | Expected hits of 13 | Raw p | Search-adjusted p | Non-degenerate comparisons |
|---|---:|---:|---:|---:|
| Same-state sales | 5.69 | 0.220% | **94.51%** | 20,266 |
| December sessions within each event year | 6.36 | 0.640% | 57.81% | 1,578 |

The first shuffle preserves the counts after rising and non-rising months and uses shared weekly ranks across tenors. The second moves the label within December of each relevant year. Both compare the fixed result with the largest standardized hit excess per draw, counting ties and adding one to numerator and denominator. The [family](tables/1_family.csv) covers 2y, 5y and 7y, both signs, start dates 24–30 December, state splits and horizons through +2. The sale family also includes auction statistics. Sparse cells can generate extreme standardized scores. Many comparisons overlap, so the number of independent tests is smaller. [Draw counts](tables/1_chance.csv)

The 0.22% raw sale tail rises to **94.51%** after the search. [Independent exact calculations](code/verify.py) give raw tails of 0.252% and 0.717% respectively, consistent with simulation noise. The 5% hurdle fails before the three-study adjustment. The observed pre-deadline declines still matter for marking exposure, but the calendar alone cannot establish their recurrence.

### 4. Matched controls

- [Five distinct controls per sale](tables/1_matches.csv) produced **21/65** higher closes, median −1 bp, versus 11/13 and +4 bp. After a rising prior month the comparison was **13/45** versus 9/9. Assignment minimizes total standardized distance on the 21-session change, log of one plus days since the last Fed move, and 20-session standard deviation of daily yield changes. The prior rise versus no-rise state must agree. Three controls had a flat month. No control week repeats.
- D14 counts scheduled policy decisions. [Including intermeeting changes](tables/1_fed_moves.csv) corrects 26/287 lags. For the 2020 and 2021 holiday cases, days since the previous move fall from 425 and 789 to 288 and 652. [Reassigning the matches](tables/1_matches_all_moves.csv) changes one of the 65 dates and three pairings. The results stay at **21/65** overall and **13/45** after a rise, median −1 bp overall.
- The match was imperfect. Median prior change was +10 vs +7 bp and volatility 4.65 vs 4.27 bp, but the Fed move was **16 vs 43 days** earlier. [Nearest with reuse](tables/1_nearest.csv) gives 22 hits in 65 slots from 43 distinct dates. That imbalance leaves policy timing as a plausible contributor.
- [Month-end supply](tables/1_comparisons.csv) within seven calendar days of month-end gave **12/29** rises in non-December weeks with exactly two coupon sales, **78/202** with at least two, and **10/24** for multiple sales on the same day. Of the 13 modern holiday dates, **11/12** rose on single-sale days. The sole same-day 2y/5y, 28 Dec 2020, closed flat. Supply concentration alone looks insufficient. This comparison has little power to identify a Christmas liquidity effect.

### 5. Fragility

| Prespecified variation, modern sample | Hits | Median |
|---|---:|---:|
| Start 24, 25 or 26 Dec through 31 Dec | 11/14 · 11/13 · 11/13 | +3 · +4 · +4 bp |
| Start 27, 28, 29 or 30 Dec | 9/10 · 4/5 · 2/2 · no cases | +4 · +2 · +2.5 · — bp |
| Since 2009 · since 2015 | 7/9 · 5/7 | +2 · +1 bp |
| Rising · falling prior 21 sessions | 9/9 · 2/4 | +4 · +0.5 bp |
| Latest nonzero Fed move this year a hike · latest decision a hike | 7/8 · 6/6 | +1.5 · +1.5 bp |
| Cash prior close to sale close · next close | 11/13 · 8/13 | +4 · +3 bp |
| TU prior reference to deadline · 15:00 · next 15:00 | 13/13 · 11/13 · 7/12 | +14 · +9 · +4.5 units |

[All variations](tables/1_fragility.csv). The median shrinks to +1 bp since 2015. Only 4/13 cash yields rose from the sale close to the next close. The failed earlier test still applies to the frozen rule.

### 6. Every path and the roll

- [One row per case](tables/1_paths.csv) gives signed minimum and maximum net moves. The cash series has only closing marks. Its bounds use 0.25 yield bp round trip and scale by the prior 20 absolute daily changes. Those bounds understate possible intraday extremes.
- Five-minute TU highs and lows cover the **13 modern daytime paths**. Net of 2/256 point round trip, the median adverse extreme is **−1.56 price bp of par** and the favorable extreme **+8.59**, or **−0.17 and +0.54** times the preceding 20-session average daytime high-low range. Separate daily ranges cover wider hours. The [Asian proxy ledger](tables/1_asia.csv) uses the same assumed cost, with quote gaps shown. Three earlier dates have only fragmentary intraday coverage and two predate the tape. A blank preserves an unknown.
- [Contract IDs](tables/1_paths.csv) put prior, event and next date in the same March delivery on 15/18 dates, including all 13 modern ones. Implied roll contribution is **zero** on that independent mapping. The continuous five-minute feed lacks its own delivery IDs. Roll attribution for 1988, 1990 and 1998 remains unknown. None of the 18 primary or next-close windows crosses 31 December. The [full ledger](tables/1_us_sales.csv) separates wider crossing windows and prior-month formation legs.

**Net extremes by sale.** The first pair shows the lower and upper observations using just the prior and sale closes. The second scales those same observations by the prior mean absolute 20-session yield change. The TU pairs use observed intraday highs and lows from the prior reference to 15:00. Sparse early bars cannot establish full daytime extrema. Each cell lists worst / best.

| Sale | Cash yield bp | Cash × mean change | TU price bp of par | TU × average daily range |
|---|---:|---:|---:|---:|
| 1988-12-28 | −0.25 / +7.75 | −0.04 / +1.22 | — | — |
| 1990-12-26 | −8.25 / −0.25 | −1.76 / −0.05 | — | — |
| 1998-12-29 | −13.25 / −0.25 | −2.12 / −0.04 | — | — |
| 2000-12-27 | −0.25 / −0.25 | −0.05 / −0.05 | — | — |
| 2001-12-27 | −7.25 / −0.25 | −1.03 / −0.04 | — | — |
| 2004-12-29 | −0.25 / +3.75 | −0.09 / +1.36 | −0.78 / +8.59 | −0.07 / +0.81 |
| 2005-12-29 | −0.25 / +0.75 | −0.09 / +0.28 | −1.56 / +6.25 | −0.17 / +0.68 |
| 2006-12-27 | −0.25 / +5.75 | −0.07 / +1.60 | −2.34 / +14.06 | −0.18 / +1.07 |
| 2007-12-26 | −0.25 / +6.75 | −0.03 / +0.77 | −6.25 / +9.38 | −0.25 / +0.38 |
| 2009-12-28 | −0.25 / +8.75 | −0.06 / +2.11 | −2.34 / +12.50 | −0.18 / +0.97 |
| 2010-12-27 | −0.25 / +3.75 | −0.06 / +0.96 | −1.56 / +10.16 | −0.14 / +0.90 |
| 2015-12-28 | −0.25 / +1.75 | −0.10 / +0.70 | −1.56 / +2.34 | −0.19 / +0.29 |
| 2016-12-27 | −0.25 / +5.75 | −0.11 / +2.50 | −0.78 / +2.34 | −0.11 / +0.33 |
| 2017-12-26 | −0.25 / +0.75 | −0.14 / +0.42 | −1.56 / +1.56 | −0.25 / +0.25 |
| 2020-12-28 | −0.25 / −0.25 | −0.28 / −0.28 | −1.17 / +1.17 | −0.48 / +0.48 |
| 2021-12-27 | −0.25 / +4.75 | −0.07 / +1.38 | −0.78 / +4.69 | −0.07 / +0.45 |
| 2022-12-27 | −0.25 / +0.75 | −0.04 / +0.13 | −0.78 / +22.27 | −0.04 / +1.10 |
| 2023-12-26 | −5.25 / −0.25 | −0.72 / −0.03 | −0.78 / +10.16 | −0.04 / +0.54 |

### 7. Today · 28 December 2026

- The [Treasury 2y par mark](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value_month=202612) was **4.85% on 24 Dec**, +22 bp in 21 sessions. Treasury [updated the record](tables/1_cash_quote.csv) at **14:47:51 New York** that day, 03:47:51 Singapore on 25 Dec. The indicative bids have no separate intraday timestamp in the feed.
- [ZTH27](tables/1_quote.csv) was **101.77734 at 09:53:30 Singapore on 28 Dec**, versus 101.74219 previous close. The delayed [Yahoo snapshot](tables/1_receipts.csv) was retrieved at 10:03:38 Singapore. The 11:00 Singapore observation still lies ahead.
- The [TreasuryDirect calendar archived by D14](https://github.com/mayank201181/Claudemacrotrades/blob/22ca15b480eb0335e13619b2680cf48082cf42a1/research/d14/tables/09_schedule.csv) gives **$69bn at 11:30 New York**, 00:30 Singapore on 29 Dec. The $70bn five-year follows at 13:00 New York. The sale was still ahead at the data cutoff. There was no result to report.

## 2 · FX lows at the December close · B

**The B depends on a single earlier year.** The closing rule beat matched months, but the raw p of 4.42% rose to 100% after the search adjustment. Without the 1997 Asian crisis, the basket averaged just −0.014% relative to inverse DXY over five sessions.

![FX basket performance against inverse DXY and hit rates across control samples](charts/2.png)

### 1. Prior research

- [Tse (2017)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2908230) finds negative January returns across G10 currency futures in 1973–2015, more often in December tax-year countries. Calendar-based selection failed.
- [Karbalaee (2012)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2311127) finds no general January return advantage in four major USD pairs in 2002–12. The sample is short.
- [Raza, Marshall & Visaltanachoti (2013)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2258253) find one- to four-week momentum across 63 currencies, providing a non-calendar explanation for persistence.
- [Zhang (2021, revised 2022)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3759017) attributes currency momentum largely to dollar and carry factors and finds little persistence in individual residuals.
- [BIS Quarterly Review (December 2018), note 5](https://www.bis.org/publ/qtrpdf/r_qt1812a.htm) documents a funding-basis spike as swaps first spanned year-end. This affects carry and gives no five-session spot sign.

None of the five tests the exact five-session rule. A tax-year association alone cannot identify tax-loss selling.

### 2. Fresh evidence and replication

**One basket, one vote.** Include a currency if its USD value closed in the bottom tenth of its 252-close range, fell over the calendar month and DXY closed above its trailing 50-close mean. A hit requires a strictly negative equal-weight simple return over the next five local fixes. The first spot leg to the last December mark is 0% by construction. January contains the whole return.

| Timing | December lower | Other months lower | December mean | Median |
|---|---:|---:|---:|---:|
| [D14 lag](tables/2_lag_years.csv) | 11/15 | 90/179 | −0.27% | −0.21% |
| [Final DXY close](tables/2_years.csv) | **13/17** | **94/180** | **−0.38%** | **−0.42%** |

- [D14’s previous US date](tables/2_lag_months.csv) reproduces the scan’s 4/15 and 88/179 rises. One flat non-December basket is a miss in either direction. The final close adds December 2007 and 2015, both declines. DXY moved from −0.24% to +0.41% and from −0.02% to +0.27% relative to its mean on those two dates.
- **Timing limits the inference.** DXY closes after the local fix on the same date in 15 years and on a later date in 1999 and 2001. A holder could not know the final dollar signal at those earlier fixes. The lagged comparison avoids that look-ahead. [Marks and signals](tables/2_panel.csv) reuse D14’s ECB references, preceding Fed H.10 noon history and TWD noon extension. The scan covers January 1990 to November 2026.

**Earlier evidence.** The strict original list yields one hit, INR and MYR in December 1988 (−0.79%), versus 9/14 other qualifying months. That is above half and the comparison rate, with only one trial. **Adding legacy currencies puts the pre-1990 share below its own base, 3/5 versus 39/59, a 6.1 percentage point shortfall.** Before 1999 the enlarged sample is 8/11 versus 62/97. Six of those eleven years overlap the scan period.

**The earlier sign is sensitive to the calendar.** D14’s modern federal-holiday filter leaves [33 pre-1986 dates](tables/2_h10_blanks.csv) with no H.10 bilateral fixing and no H.15 one-, three-, five- or ten-year yield. These include 14 election dates and the 14 July 1977 New York blackout, a possible outage. One blank invalidates a full 252-close range. Only [1986–89](tables/2_h10_coverage.csv) have eligible original currencies, and only 1988 has DXY above trend.

A [separately committed calendar check](code/fx_calendar.py) removes just those 33 universally blank rows, preserving every single-currency gap. This restores coverage in all 18 Decembers from 1972–89. **Only 3/6 qualifying baskets fall against 45/74 other months**, 10.8 percentage points below the control rate. All 22 constituents in those six years have a final December mark and five January fixes. The mean stays negative (−0.95%), heavily influenced by GBP in 1973 (−4.00%). With legacy currencies, the restored count is 5/7 versus 48/79. The frozen grade stays B, but both early comparisons change sign with coverage. [Comparison counts](tables/2_h10_check.csv) · [Earlier constituents and returns](tables/2_h10_members.csv)

| Independent and overlapping samples | December hits | Other month hits | December mean |
|---|---:|---:|---:|
| Original universe before 1990 | 1/1 | 9/14 | −0.79% |
| With legacy before 1990 | 3/5 | 39/59 | −0.70% |
| With legacy before 1999 | 8/11 | 62/97 | −1.04% |
| Legacy alone before 1999 | 5/7 | — | −1.03% |
| Asia ex Japan | 9/13 | 77/139 | −1.04% |
| G10 | 11/15 | 75/144 | −0.45% |
| BIS broad nominal dollar | 9/10 | 81/162 | −0.98% |
| BIS narrow nominal dollar | 14/16 | 98/186 | −0.74% |
| Mirror, **higher** near highs | 4/15 | 94/171 | −0.44% |

- [Legacy years](tables/2_legacy_years.csv) add ATS, BEF, DEM, ESP, FRF, ITL and NLG from [BIS bilateral series](https://data.bis.org/topics/XRU). Fixed euro conversion factors cancel in range positions and returns. The [BIS effective indices](https://data.bis.org/topics/EER) use separate broad and narrow histories. They are robustness checks on many of the same years. Asia includes the ten D14 Asian currencies outside G10. Adding Japan still gives 9/13.
- **Calendar and mirror checks.** June already gives 12/17 falls (mean −0.34%), September 6/15 (+0.03%). June weakens a January-only story. At the top tenth after an up month with DXY below trend, only 4/15 rose against 94/171. The opposite condition provides little evidence for symmetric momentum. [All comparisons](tables/2_fresh.csv) · [control constituents](tables/2_control_members.csv)
- **Carry.** [Prior BIS policy rates](https://data.bis.org/topics/CBPOL) cover 69/82 legs. With ACT/365 financing, 6/9 complete baskets fall both with and without carry, yet mean returns are positive (+0.09% versus +0.05%). Restrict each basket to covered legs and 13/17 fall either way (−0.41% versus −0.46%). Assuming a missing spread of −5, 0 or +5 percentage points gives 13/17 in every case, means −0.36%, −0.34% and −0.32%. This proxy misses forward basis, NDF premia and the year-end funding turn. [Rates and returns](tables/2_members.csv)

**Carry at original weights.** A separate [historical funding estimate](tables/2_funding_legs.csv) retains all 82 legs. The 13 gaps use eight prior-month IMF IFS money-market rates, three previously published SORA values, Taiwan’s rediscount rate carried forward in 2024 and an approximate **8%** Taiwanese three-month rate read from [RBA graph 3](https://www.rba.gov.au/publications/bulletin/1998/feb/pdf/bu-0298-1.pdf#page=4) for late 1997. These rates have different tenors. The Mexican November 1995 rate of 57.43% illustrates why ±5 percentage points is a limited stress in crises. [Source dates and hashes](tables/2_funding_sources.csv)

| Full-weight estimate | Spot lower | Funded lower | Spot mean | Funded mean | Mean in decline direction after 5 bp |
|---|---:|---:|---:|---:|---:|
| All years | 13/17 | 13/17 | −0.377% | −0.308% | +0.258% |
| Without 1997 and its chart estimate | 12/16 | 12/16 | −0.103% | **−0.036%** | **−0.014%** |

[Yearly funding legs](tables/2_funding_years.csv) hold each local and USD rate constant and accrue ACT/365. When the last fix precedes 31 December, spot stays at that fix for the first leg while financing can accrue. The estimated carry nearly erases the average decline outside the crisis year. The sign frequency alone overstates the cushion available to a holder after costs.

### 3. Chance after selecting the pattern

| DXY timing | Reallocation | Selected | All eligible | Raw p | Search p | Cells |
|---|---|---:|---:|---:|---:|---:|
| Final close | December within all months | 13/17 | 107/197 | 4.42% | 100.00% | 2,444 |
| Final close | Dollar within Decembers | 13/17 | 18/30 | 4.31% | 100.00% | 1,534 |
| D14 lag | December within all months | 11/15 | 101/194 | 7.00% | 100.00% | 2,444 |
| D14 lag | Dollar within Decembers | 11/15 | 18/30 | 13.58% | 100.00% | 1,534 |

The first test reassigns the December label among qualifying months. The second reassigns the dollar condition among eligible low, down Decembers. Each preserves the case count and gives a whole month one random rank. The exact one-sided hypergeometric tails for the closing rule are 4.57% and 4.15%. **Every one of 10,000 draws produced some result at least as extreme** across the asset, group, state, direction, horizon and cutoff choices in the [search family](tables/2_search_family.csv). Cells overlap, often heavily. Both [adjusted tails](tables/2_chance.csv) are 100%, so this fails the 5% rule and the joint 10% FDR. Frequency still beats the matches. A holder has weak grounds to treat the calendar as a separate source of return.

### 4. Matched months and the dollar

**13/17 (76.5%) versus 25/51 (49.0%).** Three [nearest controls](tables/2_matches.csv) per year use 43 distinct months. Event / control averages are 4.21% / 4.05% range position, +1.31% / +1.25% DXY gap and −1.91% / −2.17% monthly FX move. The control return averages +0.01%. The lagged version gives 11/15 versus [22/45](tables/2_lag_matches.csv).

| December | Equal-weight basket | FX % | DXY % | FX vs inverse DXY % | Matches % |
|---|---|---:|---:|---:|---:|
| 1992 | GBP NOK SEK | −1.21 | +0.90 | −0.32 | +0.98 |
| 1993 | MYR NOK | +1.66 | −0.78 | +0.86 | −0.96 |
| 1994 | CAD | −0.21 | +0.99 | +0.78 | +0.42 |
| 1995 | INR JPY MXN | −0.67 | +0.35 | −0.32 | +0.99 |
| 1996 | CHF JPY KRW ZAR | −0.48 | +0.95 | +0.46 | −0.18 |
| 1997 | AUD BRL CAD JPY MYR NZD SEK SGD THB TWD ZAR | −4.77 | +0.99 | −3.82 | +1.20 |
| 1999 | CHF EUR | +2.28 | −1.05 | +1.21 | −0.27 |
| 2001 | CAD INR JPY SGD | −0.42 | +0.07 | −0.35 | +0.10 |
| 2005 | AUD CHF GBP | +2.42 | −2.11 | +0.26 | +0.16 |
| 2007 | IDR | −0.61 | −0.77 | −1.38 | +0.69 |
| 2009 | HKD | −0.02 | −0.50 | −0.52 | −0.90 |
| 2011 | BRL EUR INR MXN NOK SEK THB | +0.25 | +1.10 | +1.35 | −1.49 |
| 2014 | AUD CAD CHF EUR GBP JPY MXN MYR NOK SEK SGD ZAR | −1.87 | +2.33 | +0.41 | +0.63 |
| 2015 | BRL CAD CNY MXN NOK ZAR | −1.80 | −0.09 | −1.89 | −0.06 |
| 2016 | CNY GBP MXN MYR SGD | −0.19 | −0.45 | −0.63 | −1.15 |
| 2021 | HKD JPY KRW PHP | −0.66 | +0.07 | −0.59 | +0.16 |
| 2024 | AUD BRL CAD CNY EUR INR KRW MXN NOK NZD SEK SGD TWD | −0.11 | +0.55 | +0.44 | −0.21 |

DXY rose in 10/17 years, including nine of the 13 basket declines. Four baskets fell even as the dollar index weakened. Relative to inverse DXY, 9/17 underperformed, mean −0.24%. **Remove 1997 and that mean shrinks to −0.014%.** The comparison compounds FX and DXY returns at unit exposure. [Endpoint dates](tables/2_years.csv) differ in 10/17 cases because each market uses its own five sessions. This limits attribution. FX, DXY and matches are gross, with the December leg zero for each year-end observation.

### 5. Fragility

Each cell gives declines / completed years. Sessions 10 and 20 are background. The cutoffs and averages describe sensitivity and cannot replace the rule.

| Bottom | DXY mean | +1 | +3 | +5 | +10 | +20 |
|---|---:|---:|---:|---:|---:|---:|
| 5% | 20 | 8/13 | 6/13 | 9/13 | 9/13 | 10/13 |
| 5% | 50 | 11/15 | 8/15 | 12/15 | 10/15 | 12/15 |
| 5% | 100 | 11/15 | 7/15 | 11/15 | 9/15 | 11/15 |
| 5% | 200 | 12/16 | 9/16 | 11/16 | 10/16 | 12/16 |
| 10% | 20 | 10/14 | 7/14 | 9/14 | 8/14 | 10/14 |
| 10% | 50 | 13/17 | 10/17 | **13/17** | 10/17 | 12/17 |
| 10% | 100 | 13/16 | 8/16 | 11/16 | 8/16 | 11/16 |
| 10% | 200 | 13/16 | 8/16 | 10/16 | 8/16 | 11/16 |
| 20% | 20 | 9/14 | 8/14 | 7/14 | 8/14 | 9/14 |
| 20% | 50 | 12/17 | 11/17 | 11/17 | 10/17 | 11/17 |
| 20% | 100 | 12/16 | 9/16 | 9/16 | 8/16 | 10/16 |
| 20% | 200 | 12/16 | 9/16 | 8/16 | 8/16 | 10/16 |
| 33% | 20 | 10/14 | 8/14 | 9/14 | 8/14 | 9/14 |
| 33% | 50 | 12/18 | 10/18 | 12/18 | 10/18 | 12/18 |
| 33% | 100 | 12/16 | 8/16 | 10/16 | 8/16 | 10/16 |
| 33% | 200 | 12/16 | 8/16 | 9/16 | 8/16 | 10/16 |

[Drop each year](tables/2_fragility.csv) and 12–13 of 16 still fall. The largest absolute move was December 1997 to January 1998 (−4.77%). Removing it leaves **12/16, mean −0.10%, median −0.31%**. Removing the largest gain, December 2005 (+2.42%), leaves 13/16, mean −0.55%. The direction persists but most average magnitude depends on one crisis. [Grid constituents](tables/2_grid_members.csv) · [Lagged grid](tables/2_lag_fragility.csv)

### 6. Adverse and favourable paths

For measurement, negate the basket return and charge **5 bp round trip** at each hypothetical exit including entry. These are extrema at reference marks, so intraday risks can be larger. Net positive endings fall to 12/17. The largest observed adverse move was −3.40% in 1999. The best move was +4.72% in 1997.

| December | Worst net % | Best net % | Session 5 net % | Scale % | Worst × | Best × |
|---|---:|---:|---:|---:|---:|---:|
| 1992 | −0.05 | +1.16 | +1.16 | 1.31‡ | −0.04 | +0.88 |
| 1993 | −1.71 | −0.05 | −1.71 | 0.33† | −5.10 | −0.15 |
| 1994 | −0.23 | +0.16 | +0.16 | 0.35‡ | −0.65 | +0.47 |
| 1995 | −0.42 | +0.62 | +0.62 | 0.33† | −1.28 | +1.89 |
| 1996 | −0.05 | +0.50 | +0.43 | 0.33† | −0.15 | +1.52 |
| 1997 | −0.05 | +4.72 | +4.72 | 0.63† | −0.08 | +7.48 |
| 1999 | −3.40 | −0.05 | −2.33 | 0.96‡ | −3.55 | −0.05 |
| 2001 | −0.09 | +0.37 | +0.37 | 0.25† | −0.39 | +1.49 |
| 2005 | −2.47 | −0.05 | −2.47 | 0.86‡ | −2.86 | −0.06 |
| 2007 | −0.18 | +0.56 | +0.56 | 0.89 | −0.21 | +0.63 |
| 2009 | −0.05 | −0.02 | −0.03 | 0.03 | −1.74 | −0.78 |
| 2011 | −0.82 | −0.04 | −0.30 | 1.05 | −0.78 | −0.04 |
| 2014 | −0.05 | +1.85 | +1.82 | 0.89 | −0.06 | +2.07 |
| 2015 | −0.05 | +1.91 | +1.75 | 1.04 | −0.05 | +1.84 |
| 2016 | −0.05 | +0.43 | +0.14 | 0.65 | −0.08 | +0.66 |
| 2021 | −0.05 | +0.61 | +0.61 | 0.42 | −0.12 | +1.47 |
| 2024 | −0.81 | +0.08 | +0.06 | 0.81 | −0.99 | +0.10 |

† Five baskets use the mean absolute daily close change over 20 observations because at least one high–low history is missing. ‡ Four more have complete high–low coverage after adding [Dukascopy daily bids](tables/2_duka_days.csv) to the eight covered by the original source. The [extended scale](tables/2_path_scales.csv) averages members’ prior 20 valid daily high–low percentages. Members can hit their extremes at different times. The calculation cannot recover a synchronized basket range.

[Original paths and earlier cases](tables/2_paths.csv) · [Restored calendar paths](tables/2_h10_paths.csv) · [Scale by currency](tables/2_range_legs.csv) · [Lagged paths](tables/2_lag_paths.csv) · [Annual formation splits](tables/2_range_turns.csv)

### 7. Provisional 24 December 2026 marks

**14 of 22 qualify.** All 22 are down since November. Positive distance means room to rise to the range boundary, negative means the further fall required. The December return must remain negative even if the range test still passes. The final column takes the nearer binding limit, assuming DXY stays above trend and the range endpoints stay fixed. For IDR, MXN, PHP and THB, the monthly return reaches zero first. THB has just +0.046% of room. Thresholds roll with the 252 observations.

| FX | In | USD per unit | Range % | December % | 10% threshold | To range boundary % | To first binding test % |
|---|---|---:|---:|---:|---:|---:|---:|
| CAD | Yes | 0.696198 | 8.23 | −0.60 | 0.697031 | +0.12 | +0.120 |
| CHF | Yes | 1.15634 | 5.50 | −2.85 | 1.16336 | +0.61 | +0.607 |
| EUR | Yes | 1.06950 | 1.31 | −1.83 | 1.08076 | +1.05 | +1.053 |
| GBP | Yes | 1.27750 | 1.39 | −2.09 | 1.28660 | +0.71 | +0.712 |
| IDR | Yes | 0.000054263 | 0.98 | −0.19 | 0.000054769 | +0.93 | +0.188 |
| MXN | Yes | 0.0501595 | 2.93 | −1.19 | 0.0508161 | +1.31 | +1.207 |
| MYR | Yes | 0.240440 | 8.97 | −0.82 | 0.240631 | +0.08 | +0.080 |
| NZD | Yes | 0.538655 | 6.74 | −0.76 | 0.541072 | +0.45 | +0.449 |
| PHP | Yes | 0.0155995 | 2.34 | −0.55 | 0.0157387 | +0.89 | +0.554 |
| SEK | Yes | 0.0951682 | 5.29 | −1.88 | 0.0960687 | +0.95 | +0.946 |
| SGD | Yes | 0.769757 | 8.49 | −0.58 | 0.770134 | +0.05 | +0.049 |
| THB | Yes | 0.0294896 | 8.28 | −0.05 | 0.0295414 | +0.18 | +0.046 |
| TWD | Yes | 0.0303232 | 8.17 | −0.18 | 0.0303565 | +0.11 | +0.110 |
| ZAR | Yes | 0.0563366 | 4.65 | −1.69 | 0.0567552 | +0.74 | +0.743 |
| AUD | No | 0.651657 | 13.53 | −1.43 | 0.648638 | −0.46 | −0.463 |
| BRL | No | 0.177017 | 27.61 | −1.59 | 0.170453 | −3.71 | −3.708 |
| CNY | No | 0.149721 | 90.65 | −0.40 | 0.143729 | −4.00 | −4.002 |
| HKD | No | 0.127587 | 17.39 | −0.07 | 0.127512 | −0.06 | −0.059 |
| INR | No | 0.0107649 | 54.53 | −0.63 | 0.0104081 | −3.32 | −3.315 |
| JPY | No | 0.00617459 | 16.36 | −1.43 | 0.00614589 | −0.46 | −0.465 |
| KRW | No | 0.000749201 | 89.35 | −0.29 | 0.000653832 | −12.73 | −12.729 |
| NOK | No | 0.100291 | 14.71 | −1.37 | 0.0998059 | −0.48 | −0.483 |

[DXY](tables/2_today.csv) at the 24 December vendor close was 106.0600 against 103.6862. The 31 December test switches off **at or below 103.9784** if the 28–30 December closes stay at 106.06. The [exact boundary](tables/2_switch.csv) is **(4,776.760025 + DXY₂₈ + DXY₂₉ + DXY₃₀) / 49**. At equality, the last close equals the mean of the previous 49. Each additional point in one intervening close raises the boundary by 1/49 point. If all four remaining closes are identical the crossing is 103.8426. Under [D14’s lag](tables/2_lag_today.csv) the operative close is 30 December, with an illustrative 103.8900 threshold if 28–29 December remain flat.

[Data receipts and timestamps](tables/2_sources.csv) · [Frozen procedures](code/fx_rules.md) · [Dated month baskets](tables/2_months.csv) · [Offline verification](code/fx_verify.py)

## 3 · Fed minutes after a hike · C

**Twelve of the scan’s 26 apparent successes added nothing after 14:30.** Eight gave back part of the initial move and four were flat. On the same 27 dates only **14** continued. Requiring exact timestamps at 14:00, 14:30 and 15:00 adds one hit, taking the primary result to **15/28**. A holder at 14:30 saw a median increment of zero after cost. The first half-hour’s direction gave holders little protection against a reversal.

![Agreement of the two half-hours and all 28 two-year futures paths after cost](charts/3.png)

### 1. Prior research

- [Boukus & Rosenberg (2006)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=922312) find that the Treasury yield response to minutes depends on their themes, policy uncertainty and the outlook.
- [Rosa (2013)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2378398) finds higher high-frequency volatility and volume around the minutes, smaller than the response to FOMC statements.
- [Acosta et al. (2025)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5944756) separate minutes, statements and press conferences in the US monetary policy event database. Press conferences dominate recent news.
- [Shah, Paturi & Chava (2023), table 7A](https://arxiv.org/pdf/2305.07972) link the tone of minutes to daily three-month, one-year and ten-year Treasury yields.
- [Lim (2026)](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6808358) uses one-minute TU and other assets on 20 May 2026 to distinguish the minutes from two same-day geopolitical shocks. A single event cannot establish persistence.

None of these establishes another half-hour of price movement in the initial direction.

### 2. Fresh evidence and timing

One vote per release. The sign comes from the TU **price** change over 14:00–14:30 New York. Flat first moves have no sign. A flat second move misses. The last column compares the original sign to a **separate** 15:00–next-session 15:00 move, regardless of the 14:30–15:00 result.

| Minutes sample | TU 14:30–15:00 | TY 14:30–15:00 | TU next session | TY next session |
|---|---:|---:|---:|---:|
| Hike, D14 complete grid | 14/27 | 12/31 | 10/25 | 10/29 |
| **Hike, exact endpoints** | **15/28** | **12/31** | **11/26** | **10/29** |
| Hike, official clock only | 12/22 | 7/23 | 8/21 | 8/22 |
| Hold | 45/107 | 46/113 | 52/104 | 58/109 |
| Cut | 5/16 | 3/14 | 8/14 | 5/12 |
| All actions | 65/151 | 61/158 | 71/144 | 73/150 |

- [D14](https://github.com/mayank201181/Claudemacrotrades/blob/22ca15b480eb0335e13619b2680cf48082cf42a1/research/d14/tables/08_retention.csv) already tabulated the disjoint extension. Its **26/27** compared the first move with the cumulative hour. This is a reconstruction on largely the same dates. The extra 21 July 2005 case has the required endpoints and a zero-volume 14:45 bar. Excluding all nominal 2005 clocks leaves 12/22.
- [Release ledger](tables/3_minutes.csv) covers 176 published dates from January 2005 through November 2026. Of 34 hikes, four TU first moves were flat. Two lack a required print, 4 January 2005 and 7 October 2026. Three clock conflicts and the early 10 April 2013 release stay out of intraday comparisons. The next leg lacks a 15:00 mark after 22 November 2005 and 23 November 2022.
- The [7 October timestamp audit](tables/3_october_clock.csv) found that the exchange archive ends on 10 April 2026. Yahoo returned hourly bars and rejected 5-, 15- and 30-minute requests beyond its 60-day limit, including for the December TU contract. The US two-year CFD minute starts jump from 14:24 to 14:30. The last completed quote was at 14:25, outside the required five-minute interval. The 14:30 bar closes a minute too late.
- [Separate US two-year dealer quotes](tables/3_dealer.csv) support the direction at **14/22**. All 20 common signed observations agree with the futures classification, including 12 hits. The two extra dealer hits occur on flat-first futures dates. This checks the quotes without adding independent meetings. TY at 12/31 and the subsequent TU leg at 11/26 give a holder little reason to extrapolate across maturities or overnight.

| Other releases, same two disjoint half-hours | All signed cases | After hikes | What the market data measure |
|---|---:|---:|---|
| Beige Book at 14:00 NY | TU 34/110, TY 48/129 | — | Actual US futures. TU had 23 flat second moves. |
| Quarterly refunding | No documented 14:00 match | — | Of 88 statements, 54 at 08:30, 33 at 09:00, one unknown. |
| ECB accounts, 2015–26 | 39/94 | 2/12 | German ten-year dealer CFD |
| Same ECB clock | 23/44 | 7/11 | US two-year dealer CFD |
| BoE minutes, 2007–14 | 45/93 | 2/3 | UK ten-year dealer CFD |
| Same BoE clock | 8/20 | 0/1 | US two-year dealer CFD |

The [other releases](tables/3_controls.csv) test persistence after a different announcement. Beige Book days are news days. The [Treasury audit](tables/3_treasury_audit.csv) covers 176 official notices for 2005–26, including all 16 early statements explicitly scheduled at 09:00 in the 2005–08 borrowing announcements. The [2009–26 register](tables/3_refunding_clocks.csv) agrees. The February 2013 statement clock and 87 financing-estimate publication times remain unknown. [Treasury’s latest schedule](https://home.treasury.gov/policy-issues/financing-the-government/quarterly-refunding/most-recent-quarterly-refunding-documents) gives 15:00 for estimates and 08:30 for the statement. The 14:00 comparison therefore has no verified observations.

The [European ledger](tables/3_foreign.csv) uses the timestamp of the ECB accounts or the BoE vote publication and the preceding main refinancing or Bank Rate decision. ECB accounts begin in February 2015 in the calendar. The pre-2015 BoE history available here starts in 2007. No archived US exchange pair covers the required European clocks. The broker quotes use the last completed minute in each five-minute interval. The UK hike count is too small for inference, and the German response runs against continuation. These are imperfect comparisons for a two-year holder.

### 3. Chance

| Frozen TU rule | Eligible minutes | Observed | Raw p | Within-topic p | Three-test BH q |
|---|---:|---:|---:|---:|---:|
| Second half-hour after a hike | 65/151 | 15/28 | 15.19% | 100% | 100% |

[20,000 shuffles](tables/3_chance.csv) reassign outcomes across eligible release dates, preserving group sizes. The one-sided exact hypergeometric benchmark is 15.04%. The 10.5 percentage point advantage over all minutes is only 1.24 null standard deviations. In **every** shuffle at least one eligible comparison reached that magnitude. The [family](tables/3_family.csv) uses common random rankings across TU, TY, SPX and DXY, both signs, holding periods, overlapping and disjoint outcomes, action, clock, calendar, tone, prior-state and size splits. It includes 86 endpoint labels and 20,567 within-endpoint distinct group masks in total, many dependent. Exchangeability across policy cycles remains an assumption. This fails both the 5% search threshold and [10% joint test](tables/joint.csv).

### 4. Matched controls

| Same eligible releases on each side | Hikes | Controls | Difference |
|---|---:|---:|---:|
| Other hours on the release date | 13/25 (52.0%) | 33.3% | +18.7 pp |
| Same clock on quiet weekdays | 6/15 (40.0%) | 8/15 (53.3%) | **−13.3 pp** |

- Average the 11:00, 12:00 and 13:00 anchor comparisons within each release, then give each date one vote. Three of 28 have no usable intraday control. The apparent edge survives this comparison.
- [Date pairs](tables/3_matched.csv) and [summary](tables/3_matched_summary.csv) use the nearest same weekday within eight weeks, earlier on ties, without reuse. Exclude known USD releases from 13:00 through 15:59, FOMC meeting and minutes dates, and refunding dates. The release calendar starts in 2007. Eleven early dates lack coverage and two matched first moves are flat. Other news can remain. The clock-matched result fails, so the afternoon rhythm alone could account for the residual continuation.

### 5. Fragility

All columns count continuation from the indicated first-window endpoint through 15:00. Cutoffs require strictly more than the stated multiple of the median absolute first move of that width over earlier minutes, with at least eight prior measurements. Zero requires only a nonflat move.

| TU first window | Period | Any sign | >0.25× | >0.5× | >1× |
|---|---|---:|---:|---:|---:|
| 15 min | Full | 21/31 | 13/22 | 10/17 | 6/11 |
| 15 min | Since 2012 | 11/19 | 10/18 | 8/14 | 5/10 |
| **30 min** | **Full** | **15/28** | 11/21 | 9/17 | 4/12 |
| 30 min | Since 2012 | 8/17 | 8/17 | 7/14 | 3/10 |
| 45 min | Full | 17/29 | 10/20 | 8/17 | 5/13 |
| 45 min | Since 2012 | 9/18 | 8/17 | 6/14 | 3/10 |

[Full grid including TY](tables/3_fragility.csv). The 15-minute split looks stronger but changes the exposure to the remaining 45 minutes. The frozen rule drops below half since 2012. Larger initial moves weaken the case further, with only 4/12 continuing above one usual move. A large move is a poor basis for projecting another leg.

### 6. Path and roll

The [28 dated paths](tables/3_hike_paths.csv) show worst, best and terminal signed moves. Deduct **1/128 point** round trip in TU and **1/64** in TY from each possible exit, including entry. Price bp equal 10,000 times the change divided by entry. ADR is the prior 20-session mean high–low range in points.

| Net TU medians | Cases | Worst price bp / ADR | Best price bp / ADR | End price bp / ADR |
|---|---:|---:|---:|---:|
| 14:30–15:00 | 28 | −2.04 / −0.158 | +0.76 / +0.054 | 0.00 / 0.000 |
| Next session, observed daytime extrema | 26 | −3.43 / −0.374 | +5.57 / +0.502 | −1.31 / −0.100 |
| Next session, dealer quotes including overnight where observed | 23 | −6.09 / −0.465 | +6.10 / +0.551 | −1.49 / −0.169 |

- Only **11 gains, four break-evens and 13 losses** after costs. Mean −0.14 price bp. The best observed net endpoint was +9.07 bp on 30 August 2005. On 6 April 2022 the adverse excursion reached −7.03 bp. The initial gross advantage is small relative to a holder’s path risk.
- Futures extrema use completed five-minute highs and lows after entry. One interior bar is missing on 21 July 2005. The archive misses overnight extrema. The separate dealer path uses the futures sign with its own daytime scale and can miss sparse periods. Two TY hold dates and sparse dealer ranges carry an explicit proxy flag. Local European CFD comparisons deduct 0.02 price points.
- Same-session roll contribution is taken as zero. An [independent contract panel](tables/3_sources.csv) identifies no switch on 22 of 26 TU next-session pairs. It lacks labels on two. On 30 August 2005 its −4.50/32 roll leaves +7.00/32 in the new contract versus +2.50/32 raw. On 31 May 2006 the +1.50/32 roll leaves +0.25/32 versus +1.75/32 raw. Those independent daily marks differ from the 15:00 tape (+2.25/32 and +0.50/32). Direct contract IDs are unavailable on that tape. Excluding all potential roll dates leaves **9/18** next-session hits. No scored US window crossed 31 December.

### 7. Scheduled release

[Wednesday 30 December, 14:00 New York](https://www.federalreserve.gov/newsevents/2026-december.htm) is Thursday 31 December at 03:00 Singapore. The [9 December decision](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm) raised the target by 25 bp. Historical medians below include unchanged moves. No future price enters the study.

| Absolute TU price move | 14:00–14:30 NY | 14:30–15:00 NY |
|---|---:|---:|
| After hikes | **1.00/32** (2.97 price bp, n=32) | **0.50/32** (1.53 bp, n=32) |
| All minutes | 0.75/32 (2.13 bp, n=166) | 0.25/32 (0.77 bp, n=167) |
| Last 20 releases, 16 measured | 0.50/32 | 0.50/32 |

[Sizes and quartiles](tables/3_usual.csv) · [All comparisons](tables/3_comparisons.csv) · [Sources](tables/3_sources.csv) · [Code and clock rules](code/minreadme.md). The scheduled release is unusually close to year-end. All seven earlier December hikes in the [D14 calendar](https://github.com/mayank201181/Claudemacrotrades/blob/22ca15b480eb0335e13619b2680cf48082cf42a1/research/d14/tables/08_calendar.csv) had January minutes. The one late-December publication followed a cut.
