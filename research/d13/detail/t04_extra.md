# 4 · WTI and Treasury gaps

**The start date explains the December convergence.** From the 8 Dec trigger close through 24 Dec 2026 (12 joint sessions), WTI fell from $82.29 to $80.93 and the nominal 10y rose from 501 to 504 bp. Holding the September base and standardization fixed widened the signed gap by 0.18. The 60-session start rolled from 10 Sep ($102.48, 495 bp) to 28 Sep ($92.60, 524 bp), adding 1.49 units. New means and scales added 0.01. [Daily reconciliation](../data/t04_december.csv).

From 28 Sep through 24 Dec (60 joint closes), WTI moved −$11.67, nominal 10y −20 bp and breakeven −17 bp, respectively −0.86, −0.65 and −1.26 in their own historical units. The signed WTI gaps are now −0.20 versus nominal and +0.40 versus BE. Neither meets the 1.5 screen.

The 12-session check was chosen to match elapsed time. A rolling gap at least halving while the fixed gap widened occurred once, 8 Dec 2026, among 59 eligible nominal episodes, against 29/1,276 wide and 287/6,473 all same-year dates. On the wide-date rate, the chance of at least one in 59 independent draws is 74%. The base dates overlap. This observation illustrates a measurement hazard. [Twelve-session counts, with turn legs separate](../data/t04_optical.csv).

## Reaction and closure

A session is a joint S&P 500 and US Treasury date. D0 is the prior close to the crossing close, mechanically selected. +1 and +2 run from that crossing close to the stated later close. Each cell gives mean WTI dollars / rate bp, followed by all comparable dates in parentheses. These immediate windows all stayed within calendar years.

| Gap | D0 | +1 | +2 |
|---|---|---|---|
| Nominal, 63 episodes | −0.15 / +1.49 (+0.00 / −0.01, n 7,021) | +0.09 / −1.00 (+0.00 / −0.01, n 6,992) | −0.06 / −0.21 (+0.01 / −0.01, n 6,944) |
| Breakeven, 34 episodes | +0.56 / +0.53 (+0.01 / 0.00, n 5,495) | −0.04 / +0.94 (+0.01 / 0.00, n 5,489) | +0.08 / +1.47 (+0.01 / +0.01, n 5,464) |

[Directions, sizes and pre-state cells](../data/t04_short.csv). A price gap is an endogenous episode. All longer windows are background, **not caused by the event**.

**Closure** means the first daily crossing through zero with the trigger's anchor, mean and scale frozen. Attribute it to the larger signed contribution at that first crossing. The 20- and 60-session clocks run from the trigger close. “Wide” includes every qualifying day with absolute gap ≥1.5. “All” uses every date with a measurable nonzero gap. Smaller initial distances improve all-date closure mechanically. Neither benchmark is an independent sample.

| Same-year path | Full closures | Lead contributor, oil / rates | Wide dates, full | All dates, full |
|---|---:|---:|---:|---:|
| Nominal through +20 | 3/55 | 1 / 2 | 43/1,195 | 1,903/6,122 |
| Nominal through +60 | 9/41 | 3 / 6 | 123/795 | 2,304/4,623 |
| BE through +20 | 1/31 | 0 / 1 | 4/590 | 1,809/5,014 |
| BE through +60 | 2/23 | 0 / 2 | 18/437 | 2,231/4,035 |

The nominal +20 closures were 27 Jun 2008, 18 Mar 2020 and 1 Mar 2022 by trigger date. Among all 123 wide-date nominal closures by +60, oil led 82 and rates 41. Of 2,304 all-date closures, oil led 1,130 and rates 1,174. Repeated days inside a gap can change the attribution.

**Turn windows, THIN.** Each crossing splits at the 31 Dec close or the last joint close before it if shut. The first leg ends there. The next starts there and runs through the original +20 or +60 session endpoint, counting only gaps still open. Rates below are episode / wide / all-date closures. No combined year-turn result is used.

| Gap and original endpoint | Trigger to year-end | Year-end to original endpoint |
|---|---|---|
| Nominal +20 | 0/2 · 0/72 · 40/380 | 0/2 · 0/76 · 36/341 |
| Nominal +60 | 1/8 · 21/258 · 291/1,180 | 0/7 · 10/224 · 192/850 |
| BE +20 | 0/1 · 0/17 · 28/361 | 0/1 · 0/18 · 48/352 |
| BE +60 | 0/7 · 0/93 · 226/1,121 | 0/7 · 10/94 · 212/914 |

[Exact endpoints and outcomes](../data/t04_paths.csv) · [Formation and run-up legs](../data/t04_formation.csv) · [All closure rates, including half closure, thin dates and chance](../data/t04_odds.csv). For n ≤ 10, the chance column is the binomial probability of that many or more hits above the chosen base, or that few or fewer below it. It is illustrative only given overlapping base dates and small cells. Incomplete paths, including the open December 2026 episode, never count as failures.

## What the layers changed

Supply proxy = opposite WTI and S&P signs from t−5 to t, where t is the trigger close. Demand proxy = same sign. These labels cannot identify the source of the shock. At +60 within calendar years, nominal gaps closed in 4/14 supply and 5/27 demand episodes against 123/795 wide and 2,304/4,623 all dates. From 2016, that ordering reversed to 1/6 THIN and 2/10 THIN versus 33/363 wide and 1,084/2,081 all dates.

For each of 2y, breakeven, CAD, NOK and XLE, take the 60-session standardized change and identify which of WTI and nominal 10y is closer. For BE episodes substitute nominal for BE among the links. On 24 Dec, BE and NOK were closer to oil in the nominal comparison. The other three were closer to the yield. The 5-session signs opposed one another. The seven regime flags at that close were:

- S&P 7,430.93, DXY 106.06 and 10y 504 bp above their through-close 50-session means of 7,407.68, 103.68 and 499.44 bp.
- 2s10s at 19 bp, below 50 bp and 7 bp flatter since 23 Sep (63 joint sessions).
- VIX 14.82 below its preceding 252-close median of 17.46 and MOVE 82.73 above its respective 75.11.

Each row below adds one requirement to the row above. Counts are nominal closures from the trigger to +60, same year, on dates with every layer observable. The fixed reference columns contain wide and all dates, respectively, without the conditioning. “After 2015” is a descriptive subset.

| Current match | All episodes with data | Wide · all dates | After 2015 | Wide · all after 2015 |
|---|---:|---|---:|---|
| No match required | 4/22 | 123/795 · 2,304/4,623 | 3/11 | 33/363 · 1,084/2,081 |
| Opposite weekly signs | 2/8 THIN | 123/795 · 2,304/4,623 | 1/4 THIN | 33/363 · 1,084/2,081 |
| Three or more links nearer yield | 1/2 THIN | 123/795 · 2,304/4,623 | 0/1 THIN | 33/363 · 1,084/2,081 |
| At least four regime flags agree | 0/1 THIN | 123/795 · 2,304/4,623 | 0/1 THIN | 33/363 · 1,084/2,081 |
| Same negative gap sign | No cases | 123/795 · 2,304/4,623 | No cases | 33/363 · 1,084/2,081 |

The apparent 1/2 improvement depends entirely on 27 Jun 2008. Only 7 Jul 2021 survives the regime filter. No episode in the same-year +60 sample matches all seven flags. [One flag at a time, both horizons and both gaps](../data/t04_odds.csv).

**Who moved first?** From 60 joint closes before a nominal trigger through the trigger, NOK was first or tied first to move half its own historical 60-session SD in 10/34 complete same-year panels, versus 842/4,262 all dates. WTI did so in 9/34 versus 946/4,262. From trigger through +20, CAD led in 9/39 versus 938/5,010. Direction is unrestricted. Each clock uses that leg's opening scale. A tie earns each market a count. Different fixing times preclude within-day priority. [All seven, formation and +20/+60](../data/t04_leaders.csv) · [Actual first days](../data/t04_leaders_by_date.csv).

## Pre-event states and nearest five

At t−1, the last joint close before a trigger, use the C12 5/21-session run-up, 50/200 trailing means, US 2y 5/21-observation changes and 20-day realized volatility versus the preceding 252 values. Rates use bp differences and WTI uses percentage moves and log volatility. A nonpositive oil print makes the relevant log window unavailable. The 10y uses TFF futures-only 043602, leveraged funds net long less short, weekly change and trailing three-year midrank, only after publication. WTI and cash breakevens have no direct TFF leveraged-fund series. The last report covered 21 Dec, public 23 Dec. The nominal 10y contract net was −2,607,232, below the first percentile of its trailing three-year history.

[All pre-state splits](../data/t04_odds.csv) give hits and n next to both bases. [The nearest ledger](../data/t04_nearest.csv) uses C12 block-balanced standardized distance from 24 Dec and separately from the last trigger's prior close. It requires three blocks and completed 60-session paths. Missing history costs one squared unit for each observable target field. The sign of the gap does not enter that distance.

| 24 Dec match rank | WTI state, nominal episode → +2 | WTI USD / 10y bp | 10y state, nominal episode → +2 | WTI USD / 10y bp |
|---|---|---:|---|---:|
| 1 | 29 Jun → 3 Jul 2023 | −0.07 / +1 | 15 → 17 Jun 2026 | −3.96 / +2 |
| 2 | 13 → 17 Dec 2012 | +1.31 / +4 | 4 → 8 Jun 2004 | −1.21 / 0 |
| 3 | 6 → 8 Jun 2017 | −2.55 / +5 | 5 → 7 Nov 2018 | −1.43 / +2 |
| 4 | 5 → 7 Nov 2013 | +0.83 / −6 | 29 Jun → 3 Jul 2023 | −0.07 / +1 |
| 5 | 18 → 22 May 2012 | +0.18 / +8 | 26 → 30 Jan 2024 | −0.19 / −9 |

## Construction and sources

- Starting in 1990, compare each 60-session dollar change in WTI with each 60-session bp change in the yield or BE. Standardize against the preceding 756 sessions of that market's own trailing changes, minimum 63 intact observations, using the prior mean and sample SD. CAD, NOK and XLE use log changes. Subtract the rate z from the oil z. This is a difference of standardized moves, without rescaling that difference again.
- Take the first observed crossing from below 1.5 in absolute value, require a return to 0.75 or less before rearming, and leave more than 60 joint sessions between triggers. [Dated inventory](../data/t04_episodes.csv) includes two non-trigger 24 Dec snapshots. Any missing WTI close invalidates that whole return or reaction path. Early missing prices reduce eligible dates. Missing MOVE windows are unknown.
- [Source ends and checks for 22–25 Dec](../data/t04_sources.csv) · [Fetch timestamps, URLs and hashes](../data/t04_receipts.csv) · [Missing joint dates](../data/t04_holes.csv). Yahoo CL=F close rounded to cents, EIA RCLC1 before and where absent, unadjusted front rolls. US Treasury nominal par and TIPS yields imply the 10y breakeven from 2003. Fed H.15 supplies pre-1990 scaling. CAD and NOK are USD per unit at Fed H.10 noon New York through 18 Dec, supplemented by ECB same-day reference crosses through 24 Dec. Yahoo supplies the equity index, XLE, DXY, VIX and MOVE by trading date. No Yahoo daily FX label is used. US Christmas was closed.
- Run `python research/d13/code/t04.py` with the pinned C12 commit available to the common loader. [Code](../code/t04.py) · [Source parser](../code/t04_sources.py).
- **Sources wanted.** FRED graph returned HTTP 503 for DCOILWTICO, T10YIE and DEXCAUS. The inputs above use separately published government data and listed-market closes. No historical intraday lead ranking or verified economic identification is claimed.
