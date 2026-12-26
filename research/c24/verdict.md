- **The SPX short payoff changes sign with the tenor used to price a day.** On 698 identical closes, the short side averaged +10.75 bp after assumed costs using scaled 30-day VIX and **−3.85 bp** using VIX1D.
- **Quiet made the threshold easier to cross.** After 134 SPX volatility lows, 22 next sessions counted as big on a 21-day scale. Only one did on a 250-day scale.
- **Payrolls and the Fed raised the odds predictably.** US 10-year yields crossed the threshold 16.9% of the time around payrolls versus 6.2% normally. Gold did so 27.6% around the Fed versus 7.8%.
- **Most forecast error remained.** In 2019–26 the entire model reduced Brier loss by 1.84%, 3.91% and 5.33% over one, three and five sessions. Own volatility supplied most of that gain.
- **No reliable side at entry.** Up moves were more frequent among eventual hits at one and three sessions. The difference vanished across all raised forecasts, including misses.

# Big days at the previous close

[Offline reader, download to open](reader.html) · [By market](by_market.md) · [By event](by_event.md) · [All pooled signals](signals.md) · [24 December](#five-session-snapshot) · [Coverage and replication](completeness.md)

Public data from 2000 or the first clean observation through **24 December 2026, 22:00 UTC**. Each market uses its own close. A hit means at least one daily absolute move ≥2 times its prior scale in the next 1, 3 or 5 sessions. Scale is 1.2533 × the mean absolute move of the **preceding** 21 valid sessions, with [floors](tables/costs.csv). It updates each day in a multi-session window. The [date-weighted normals](tables/base.csv) are **6.97%, 18.90% and 28.97%**. The first horizon has 22,341 hits in 319,634 market observations across 7,010 entry dates. Each date gets one vote. Event normals use the exposed markets’ own eligible histories.

## 7 · What the option price already covered

The one-session SPX forecast and the premium comparison ask different questions. The first counts threshold crossings. The second compares the terminal absolute move with the zero-carry ATM-forward equivalent of a volatility index. Implied variance includes skew and tails. An index cannot recover a struck straddle or the price of a hedge. [Quote conventions and checks](options.md) · [All event payoffs](tables/implied.csv)

**SPX, March 2024 to December 2026.** Latest completed intraday bucket at the cash bell. Exclude the later 16:15 mark. Means in SPX bp, with a round trip of 2 bp plus 10% of premium on either side. Cost assumptions were fixed before estimation. The US union counts 12 June 2024 once.

| Next session | Closes | Realised absolute | VIX1D equivalent | Cost | Long net | Short net |
|---|---:|---:|---:|---:|---:|---:|
| All | 699 | 68.94 | 74.50 | 9.45 | −15.02 | −3.88 |
| Payrolls, CPI or Fed | 89 | 84.80 | 86.20 | 10.62 | −12.02 | −9.22 |
| Payrolls | 33 | 98.88 | 89.12 | 10.91 | −1.15 | −20.67 |
| US CPI | 34 | 83.11 | 86.44 | 10.64 | −13.97 | −7.32 |
| Fed | 23 | 67.12 | 81.80 | 10.18 | −24.86 | +4.50 |

- **Most US event risk was already in the one-day mark.** Of the 89 US dates, 86 have [controls matched on IV rank as well](tables/matched_iv.csv). Hits were 12.79% versus 7.36% on controls. Yet the premium slightly exceeded the realised move. None of the 39 cash-bell VIX1D comparisons cleared the separate after-cost test in either direction. Fed has fewer than the 30 dates required to test a payoff level.
- [At all three cash-bell tenors](tables/spx_strip.csv), 698 dates overlap, including 88 US events. One CPI date lacks the 30-day mark. Against same-year, weekday and realised-volatility controls, those events added 20.79 bp of movement and 16.87, 4.91 and 2.32 bp of implied move from the one-, nine- and 30-day measures. Payrolls added 30.69 bp against 15.29 bp at one day. Fed added 0.73 against 12.00. The payroll gross cushion of 9.76 bp fell 1.15 bp short of the assumed cost. Its unadjusted 95% HAC interval for long net spans −35.07 to +32.76 bp. Even the sign is uncertain.
- **The tenor error can survive a significance test.** At SPX 52-week extremes, the same 108 moves averaged 37.69 bp. Scaled VIX implied 76.90, yielding +29.52 net on the short side (adjusted q < 0.001). VIX1D implied 52.44, leaving +7.51 (q = 0.168). An event spread against a monthly average can simply measure the term structure.

![Same SPX observations at three option tenors](charts/strip.png)

### Where the longer proxies missed

The primary test grades the **change** in long net from its own normal. The separate level test asks whether either side actually cleared costs. It adjusts both sides together across 2,937 eligible full-sample comparisons, with short histories assigned p = 1. Six long and 109 short results clear 10%. Four long results compare VVIX with spot VIX despite its forward basis. Of the short results, 63 come from overlapping SPX VIX and VIX9D histories. Treat the counts as dependent.

| One session | n | Realised | Implied | Cost | Long net | Short net | Long level q |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gold, Fed vs GVZ | 128 | 142.81 | 91.66 | 14.17 | +36.99 | −65.32 | 0.035 |
| Gold, Fed vs simultaneous GVZ | 20 | 144.55 | 107.86 | 15.79 | +20.90 | −52.48 | 1.000 |
| US 5y, payrolls vs MOVE¹ | 244 | 6.33 | 4.33 | 1.03 | +0.97 | −3.04 | 0.045 |
| US 10y, payrolls vs MOVE¹ | 244 | 5.91 | 4.33 | 0.93 | +0.64 | −2.51 | 0.323 |
| EURUSD, ECB vs EVZ | 98 | 73.43 | 53.32 | 9.33 | +10.78 | −29.44 | 0.633 |
| Nasdaq 100, Fed vs VXN | 199 | 106.87 | 120.75 | 15.07 | −28.95 | −1.20 | 1.000 |
| US gas, storage vs VXUNG | 64 | 226.62 | 285.45 | 48.55 | −107.38 | +10.29 | 1.000 |

¹ Yield bp. Other rows are price bp. [Instrument costs and named sources](tables/costs.csv) are conservative scenario inputs, plus 10% of premium. Full tables include double costs and both eras.

- **Gold is the clearest discrepancy.** The usual 13:30 New York settlement precedes a 14:00 Fed announcement. The next settlement captures it. Long net improved 66.49 bp from normal (A), averaging +48.33 through 2018 and +24.14 thereafter. Even double costs left +22.83 overall. But the GLD-based 30-day mark was typically 21¼ hours old. The closer clock has just 20 observations (C). An actual one-day gold quote could account for all of the gap.
- **Five-year yields are more fragile.** MOVE is a Treasury basket, typically 22 hours old. The payroll mean was positive in each era (+0.73 and +1.36 yield bp). The median was −0.38, double-cost mean −0.06. A modest shift in the specific five-year premium erases it.
- **Where proxies looked expensive**, five sessions after a Nasdaq 52-week extreme realised 169.63 bp against 243.99 from VXN. The short result was +46.96 bp after 27.40 of costs on 824 dates (+53.53 early and +35.06 late, level q < 0.001). The recent simultaneous VXN sample left +23.86 on just 90 dates and failed the cut. In US2Y after tight ranges, the five-session short result was +1.86 yield bp net against MOVE (1,148 dates), but that basket assigns the same implied bp across maturities.
- **Relative IV warned better than outright IV outside equities.** When daily implied sigma exceeded 1.25× the trailing scale, next-session hits rose from 6.24% to 13.44% in US10Y, 6.54% to 10.90% in EURUSD and 6.52% to 10.70% in WTI (A). Top-decile MOVE, EVZ and OVX alone failed the timing cut. Top-decile VIX and VXN passed it. The implied-to-realised ratio and the target share a denominator.
- **The public FX and energy prices leave wide gaps.** EURUSD vs EVZ and USDCNH vs CNH1M are the only bilateral FX matches. Neither they nor WTI vs OVX or Nasdaq vs VXN cleared the unconditional one-day level test. At the [index tenor](tables/tenor_check.csv), mean realised/implied variance ratios were 0.80 for SPX/VIX, 0.84 for Nasdaq/VXN, 0.80 for EURUSD/EVZ and 1.05 for US5Y/MOVE. Only 91 uninterrupted WTI windows survived the 21-session no-roll condition.

## Which dates deserve more weight

### 1 · Appointments known in advance

The [calendar](schedule.md) contains 2,767 documented and 1,572 rule-derived notice versions. The appointment had to be public by the third prior local session and still on the calendar at entry. The 9,697 retrospective dates are a separate check. At each close, look into the next h planned sessions and score the next h observed moves. The timing test concerns a forecast window. An announcement can move a market earlier or later than its calendar label.

| One session | Entry dates | Normal → flagged | Lift to 2018 | Lift 2019–26 | Matched lift | Lift per news date |
|---|---:|---:|---:|---:|---:|---:|
| US payrolls | 590 | 7.09 → 12.30% | +4.66 | +6.08 | +5.34 | +3.89 |
| Fed | 433 | 7.04 → 12.14% | +4.50 | +6.39 | +5.01 | +4.65 |
| US CPI | 526 | 7.10 → 9.45% | +1.34 | +3.96 | +2.41 | +1.98 |
| ECB | 254 | 7.08 → 11.16% | +3.74 | +4.77 | +4.20 | +3.51 |
| BoJ | 218 | 7.14 → 9.86% | +2.53 | +5.13 | +2.71 | +1.00 |
| BoE | 605 | 7.00 → 9.31% | +1.60 | +4.79 | +2.19 | +1.80 |
| RBA | 474 | 6.96 → 11.62% | +5.10 | +3.62 | +4.74 | +0.36 |

Lifts are percentage points (pp). All seven pass the primary A gates. The last column gives each [announcement date](tables/announcement_dates.csv) one vote across time zones. The same release can appear at different entry dates in London, Sydney and New York. **Discount the broad RBA result** once its 474 entry dates become 288 announcements. Payrolls and Fed retain most of the effect on 257 and 199 distinct dates. The CPI result strengthened in 2019–26 but fails the global placebo (q = 0.145).

- **Concentration matters.** US5Y rose from 6.36% to 19.69% on payrolls. US10Y had 43/254 hits, still 40/247 excluding seven Easter windows resolving Monday. Gold had 50/181 hits around the Fed. SPX had 20/199 against 7.62% normally (B, q = 0.564). The ECB had 42/116 hits in DE2Y and 26/116 in EURUSD. Documented ECB announcements alone added 4.62 pp across markets.
- **Domestic policy added 4.46 pp, domestic CPI 1.63 pp.** Domestic CPI misses the timing cut. On mutually exclusive [local vs US dates](tables/own_vs_us.csv) in 2019–26, local news hit 9.80% versus 11.43% on US news at the same market mix. Only two markets supported the earlier comparison. Limited local calendars and a later LPR launch prevent a general ranking. LPR added 0.85 pp in the pooled one-session test (C), with lower rates at three and five sessions.
- **US gas rose from 5.77% to 8.93% on storage days** (B). Only 81 of 1,030 dates found matching controls, largely because the release usually falls on Thursday. OPEC dates gave Brent 6.25% against 6.76% normally (D). WTI reached 12.07% against 7.03% (C), but the earlier lift was negative and losing the best two years left −0.28 pp. Coverage is patchy.

### 2 · Dated flows and holidays

- **A local gap of at least four calendar days** raised the next-session rate from 6.98% to 12.06% (2,170 dates, A). More elapsed time alone can explain a larger move. Lunar New Year added 3.38 pp, falling to −0.15 pp without equities. Neither Golden Week cleared the cut.
- Month-end was flat (−0.02 pp), quarter-end −1.56 pp and year-end −1.86 pp. US monthly and quarterly expiry, roll day and its eve, MSCI changes and 10y and 30y refundings produced **no one-session A** in the pool. The 30y auction came closest (q = 0.108).
- The [five-session results](signals.md) differ. Local monthly and quarterly equity expiry rules added 1.76 and 3.78 pp (A). Month-end added 1.84 pp, but its annual q of 0.066 became 0.982 globally. Year-end added 4.69 pp (B, q = 0.398). These windows overlap other news.

### 3 and 4 · Quiet versus already volatile

| Same eligible starts | One session, 21 scale | One session, 250 scale | Five sessions, 21 scale | Five sessions, 250 scale |
|---|---:|---:|---:|---:|
| One-year low in 21-day RV | 7.03 → **15.37%** | 6.84 → **2.69%** | 29.03 → **53.58%** | 25.28 → **11.33%** |
| Bottom tenth of 21-close range | 7.05 → 10.01% | 6.88 → 3.99% | 29.10 → 38.06% | 25.35 → 16.70% |
| Top tenth of 21-day RV | 7.01 → **4.56%** | 6.85 → **14.24%** | 28.95 → **17.53%** | 25.45 → **45.31%** |

- The low-volatility result spans 5,168 observations on 2,742 dates across 55 markets. Its 21-day lift was +8.75 pp early, +7.41 late and +6.72 versus matches. At three sessions, 37.64% hit the short threshold versus 7.24% the long one. In SPX the five-session counts were 70 and 9 on the same 134 dates. **The short threshold is predictable. The inference of larger moves against a long benchmark reverses.**
- [An inside week](tables/sensitivity.csv) reduced next-session frequency on both scales. Close-only ranges also gave −0.46 pp. A big day in the last one, three or five sessions added 1.18, 0.99 and 0.74 pp respectively. All three pass both eras and matching. All miss the within-year timing cut (q = 0.446 to 0.507), though the global null is more favourable.

![Contrasting near-term probabilities and the two scale definitions](charts/odds.png)

### 5 and 6 · Price, positioning and neighbours

- **Extremes took time.** A 52-week high or low added 0.68 pp at one session (B), 2.15 at three and 3.58 at five (both A). A two-sigma 21-session move added 0.87 pp next session (B). CFTC tails on release lowered odds by 0.58 pp (D, q = 0.662). The sign turns positive against other release days (+0.39) and on documented clocks alone (+0.54). That sensitivity and the [estimated publication times](options.md) undermine a positioning signal.
- **US 10y to FX was the cleaner link.** A fresh big move raised FX frequency from 6.82% to 8.73% (416 dates, A, q = 0.030 and global q = 0.049). US 2y added just 0.52 pp. CNH to Asian FX added 3.01 pp (A), still 2.55 excluding four pairs with earlier quotes, though global q = 0.355.
- SOX to KOSPI and TAIEX added 2.61 pp (B, q = 0.102). TAIEX rose from 7.35% to 10.38%, KOSPI from 7.21% to 8.78%. Brent to INR/NOK added 1.44 pp and copper to AUD 1.58 (both B). Only a new neighbour observation released by the target close counts. A US afternoon move cannot inform the earlier Asian close.

## How much can be forecast

The [expanding ridge logistic model](code/model.py) refits each January from 2005, with earlier published outcomes only. Below, each row adds one block to the row above. Lower Brier loss is better. The reference uses past own-market frequencies with 20 observations of shrinkage towards the pool.

| 2019–26 | 1 session | 3 sessions | 5 sessions |
|---|---:|---:|---:|
| Own normal | 0.066193 | 0.154285 | 0.205879 |
| Own volatility | 0.065419 | 0.149651 | 0.196841 |
| Scheduled news | 0.065132 | 0.148777 | 0.195622 |
| Flows | 0.065077 | 0.148673 | 0.195556 |
| Quiet flags | 0.065062 | 0.148523 | 0.195350 |
| Stretched | 0.064995 | 0.148253 | 0.194914 |
| Neighbours | 0.064977 | 0.148246 | 0.194912 |
| Relative gain, 2019–26 | 1.84% | 3.91% | 5.33% |
| Relative gain, 2005–18 | 1.16% | 2.33% | 3.07% |

- **The calendar gives the clearest incremental information overnight.** It accounts for about 24% of the one-session gain and 11% of the five-session gain in 2019–26. In the [full walk-forward stress test](tables/model_stress.csv), deleting 2023 and 2024 leaves the schedule improvement at 0.000119 overnight and −0.000073 over five sessions. Removing FX also eliminates the five-session benefit. The short/long scale ratio is already in own volatility, explaining the small addition from the quiet flags.
- **IV adds more information.** On [identical covered observations](tables/iv_increment.csv) in 2019–26, the full model improved from 0.06529 to 0.06433 overnight and from 0.19687 to 0.18935 over five sessions with monthly IV. The latter gain was 0.00752 (HAC SE 0.00135). With IV and own vol already included, schedule added 0.000316 (SE 0.000162) overnight and 0.001136 (SE 0.000850) over five. Neither establishes a pricing error.
- **The upper bins separated well.** In the late five-session forecasts, the 40–50% bin averaged 44.03% forecast and 44.92% realised. The 50–65% bin averaged 54.92% and 55.76%. The low end was overconfident, with 8.94% forecast against 13.78% realised in the 7.5–10% bin. [Calibration by block](tables/calibration.csv) · [All Brier scores](tables/brier.csv) · [By year](tables/model_years.csv)

![Predictive gains for each added block and observed frequencies by forecast bin](charts/skill.png)

### Direction

Raised means at least 1.25 times the baseline and at least one percentage point above it. Up means stronger foreign currency, higher yield or rising market level. [All direction results](tables/direction.csv) include drift, half, two-sided tests and market-level round trips.

- In 2019–26, **all raised windows** ended up 50.74%, 51.50% and 51.80% of the time, versus same-market drifts of 51.11%, 52.09% and 52.59%. All three q values exceed 0.91. No single market cleared 10% against its own drift. NDX at one session looks strong against 50% (60.16% up), but its comparable drift was 56.18%, q = 0.401.
- Restricting the sample to **eventual hits** changes the answer. The first hit was up 55.33% versus 49.84% at one session, and 55.77% versus 50.29% at three (q = 0.004 and 0.002). At five it was 53.79% versus 50.18% (q = 0.152). The first two differences also held against drift through 2018. One-session equity hits rose 55.21% of the time against a 45.77% hit-day baseline, yet q against half was 0.232. Conditioning on the future hit removes the misses the forecast must live with.

## Five-session snapshot

[All 56 forecasts](today.json) · [Scale, date, sample and drivers](tables/snapshot.csv). Order is by absolute probability from each last available close, using the 2026 model without IV. Normal uses resolved history at that cut. Ratios compare 21- with 250-session scales. Arrows show the signs of leading contributions relative to the market's training average. YE means year-end. All listed windows except AU10Y carry the holiday flag.

**The USDJPY–SPX spread largely reflects thresholds.** USDJPY's recent scale was 0.55× its long scale against SPX's 1.36×. The same year-end term adds 0.316 to log odds in both, though its standalone five-session timing test failed. USDPHP relies on just 696 resolved starts. Its rank deserves less confidence. The two expired windows are historical estimates only.

| Rank | Highest ten | Estimate | Normal | Main drivers and timing | Rank | Lowest ten | Estimate | Normal | Main drivers and timing |
|---:|---|---:|---:|---|---:|---|---:|---:|---|
| 1 | USDPHP | 64.44% | 35.78% | 0.49× ↑, YE ↑, quote 1h old | 47 | VIX | 23.38% | 30.22% | 1.31× ↓, YE ↑ |
| 2 | USDJPY | 49.44% | 30.88% | 0.55× ↑, YE ↑ | 48 | TTF | 21.99% | 23.97% | YE ↑, 1.17× ↓ |
| 3 | HSI | 47.77% | 30.69% | YE ↑, low RV rank ↑ | 49 | IBOV | 21.55% | 26.22% | YE ↑, high RV rank ↓, 23 Dec |
| 4 | USDTWD | 46.35% | 28.87% | YE ↑, 0.75× ↑ | 50 | US30Y | 21.43% | 26.16% | YE ↑, high RV rank ↓ |
| 5 | HSCEI | 45.73% | 28.29% | YE ↑, low RV rank ↑ | 51 | NDX | 20.94% | 30.60% | 1.32× ↓, YE ↑ |
| 6 | SILVER | 43.20% | 33.89% | YE ↑, 0.82× ↑ | 52 | TAIEX | 20.91% | 30.29% | 1.39× ↓, YE ↑ |
| 7 | USDINR | 42.87% | 37.36% | YE ↑, 0.95× ↑, quote 8h old | 53 | SPX | 20.09% | 29.86% | 1.36× ↓, YE ↑ |
| 8 | USDTHB | 41.59% | 30.50% | YE ↑, 0.84× ↑ | 54 | AU10Y | 20.01% | 24.38% | LPR ↓, prior hit ↑, **16–23 Dec** |
| 9 | DE2Y | 40.04% | 33.26% | YE ↑, 0.84× ↑, 23 Dec | 55 | USDBRL | 19.78% | 29.71% | YE ↑, 1.13× ↓ |
| 10 | USDSGD | 40.03% | 28.13% | YE ↑, 0.75× ↑ | 56 | GB10Y | 17.75% | 27.30% | LPR ↓, no Fed ↓, **17–24 Dec** |

Except where labelled, origins here are 24 December 2026. DE2Y's last published input was for 21 December. DAX, DE10Y and JCI also use 23 December origins. GB10Y and AU10Y are stale by seven and eight calendar days, respectively. [Close order and publication delays](market_clocks.csv) · [Last available state](tables/clocks.csv)

## What survived the checks

- [Freeze](frozen.md) before outcomes. [10,151 tests](tests.csv) consist of 7,290 odds contrasts and 2,861 relative option gaps. Use 2,000 common within-year circular shifts and a single 10% Benjamini–Hochberg cut. Separately shift across the entire sample 2,000 times. Of 863 A results, 485 also pass the global q cut. These are overlapping claims. Each horizon, market, alias and news overlap can repeat the same shock.
- **A** requires positive lift, timing significance in the right direction, positive lifts on at least ten dates in each era and a positive matched lift covering at least ten and half the dates. Match by market, year, weekday and RV third, adding IV third for price comparisons. **B** passes two gates, **C** describes, **D** reverses. The [full file](tests.csv) explains every C/D. [Thin cases](thin.csv) show dates and signed paths. Binomial probabilities ignore overlap and cannot establish a result.
- Removing each signal's two strongest years left one-session lifts of +7.83 pp for low RV, +4.33 for payrolls and +4.35 for the Fed. Removing 2008 and 2020 left +8.45, +5.48 and +4.88. Dropping each class in turn left ranges of +7.98 to +8.72, +3.91 to +5.46 and +4.07 to +6.03 pp respectively.
- **Residual limits.** [FX timing](fx_clock.csv) rules out Yahoo daily FX candles. Four Asian pairs rely on earlier active quotes by 17:00 New York. [Rolls](roll_days.csv) use 729 same-leg returns and omit 1,250 unverified bridges. Some yields and FX have closes only. Public histories can be revised and many local calendars start late. A simultaneous, instrument-specific option archive would be needed to separate the remaining basis from true mispricing.
- [Independent replication](completeness.md#independent-raw-file-replication) matched the published headline figures to rounding. [Prior evidence](prior_research.csv) · [Reproduction](README.md) · [Market sources](markets.md) · [Announcement sources](schedule_sources.csv) · [Implied-volatility sources](options_receipts.csv)
