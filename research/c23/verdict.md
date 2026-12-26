- **Show duration on 17 of the 81 flagged cards at 24 December.** For each, at least four in five earlier stays on the same side ended sooner. [Histories start as early as 1975](data_sources.csv).
- **Ten sessions after reaching day 45, 52.4% had bounced from lows and 47.3% from highs.** The same markets normally reversed 50.2% and 46.2% of the time. Neither advantage cleared the test.
- **Silver futures, day 41.** On [London fixings from 1975 then Yahoo](silver.md), 87 of 106 earlier low stays ended sooner. Of the 19 that survived, nine rose, nine fell and one was flat over ten sessions.
- **The currency hint depends on the sample.** With one vote per dollar month, [New York closes since 2003](fx_clock.csv.gz) give 61.9% and 62.0%. Including earlier fixings from 1975 gives 51.50% and 47.95%.
- **None of the 18 precommitted comparisons passed the 10% false-discovery cut.** The lowest adjusted probability was 0.501. The strongest unadjusted result ran against the proposed five-day trigger.

# Time at the extreme | Close of 24 December 2026

[Ten cards and silver](cards.md) · [All card histories](card_index.md) · [Shorter and surviving groups](card_groups.md) · [Both margins and every horizon](horizons.md) · [Evidence scan](evidence_scan.md) · [Reproduction](README.md)

**[Data correction after the freeze](data_correction.md).** The first run used the final rules and full histories with adjusted futures moves. The splice removed real overnight moves. For the repeat run, gold, silver and copper use raw front changes including carry, with volatility recomputed on the same basis. Brent retains the adjustment and [31 large gaps](brent_switches.csv) are flagged. No stay or rarity count changed. [All 18 results before and after](primary_before_after.md) show one grade change and no discovery in either run.

**Counting rule.** The first close in the outer tenth of the trailing 252 closes starts day one. Three consecutive closes more than half a simple 14-session ATR beyond the moving boundary confirm the last inside close as the end. A smaller breach resets the three-close count. Age includes breaks. At each age k count the first inside close at or beyond k, once per stay. Only earlier confirmed stays enter the rarity denominator.

**Source key for every panel count below.** [170 series](sources.md) from January 1975 where available, through 24 December 2026. Yahoo, Dukascopy, LBMA, EIA, Fed, ECB, Treasury and other official series have different [starts and observation times](source_segments.csv). † includes estimates for missing ranges. For duration use the year a stay began, for forward comparisons its eligible entry year. Since 2000 retains prior warm-up. Daily observations start before the first possible case.

## A · Older stays persisted longer

| [Panel](class_rarity.csv) † | Starts / finished | Median / 90th, sessions | Reached 21 / 41 / 45 | Longest observed and start |
|---|---:|---:|---:|---|
| Low · from 1975 | 8,987 / 8,929 | 12 / 54 | 3,168 / 1,485 / 1,275 | 778 USD/KRW, 18 Aug 1986 |
| Low · from 2000 | 6,576 / 6,521 | 11 / 48 | 2,124 / 917 / 762 | 434 US 2s10s, 8 Jun 2004 |
| High · from 1975 | 11,374 / 11,341 | 14 / 61 | 4,562 / 2,317 / 2,002 | 566 USD/BRL, 28 Oct 1996 |
| High · from 2000 | 8,936 / 8,903 | 14 / 59 | 3,488 / 1,768 / 1,528 | 278 EUR/HUF, 29 Mar 2000 |

- [Exits per session exposed](hazard.csv) fell from 7.8% on days 1–5 to 2.9% past 40 for lows, from 7.0% to 3.2% for highs. Long spells select persistent markets. Both full-sample records come from early emerging-market FX histories.
- From [day 45](age_exits.csv), 19% / 20% of low / high stays ended within five sessions, 32% / 32% within ten, 49% / 51% within twenty, 83% / 86% within sixty. Only 21% / 23% had **confirmed** by ten. Final inside dates are known later.
- Among completed day-45 stays, 69.5% / 71.7% broke the record known at entry before they ended. Conditional median extensions were 1.06 / 1.26σ over the elapsed time. A new low along the way is compatible with finishing higher.
- [After the final inside close](after_end.csv) of a stay lasting at least 45 sessions, the median distance back from the record after 20 and 60 sessions was 1.30 / 0.70σ at lows and 1.16 / 0.50σ at highs. Of 1,248 and 1,972 with full paths, 64.4% and 52.0% kept that record for 60 sessions. Since 2000 the shares were 64.6% and 50.3%.

## B · What happens after a stay has already reached k?

Each cell is **bounce share / signed average in σ** over the next ten sessions. Up from a low and down from a high are positive. Flats remain in the denominator. The volatility scale uses the 60 daily changes through entry times √10. [Full distributions](bounce.csv.gz) give conditional sizes, paths and controls, in percent by price class and bp for yields and curves.

| First eligible day | Lows 1975† | Lows 2000† | Highs 1975† | Highs 2000† |
|---:|---:|---:|---:|---:|
| 1 | 51.2% / −0.027 | 52.4% / +0.007 | 45.8% / −0.109 | 46.2% / −0.091 |
| 5 | 48.9% / −0.054 | 50.0% / −0.019 | 44.3% / −0.141 | 45.1% / −0.108 |
| 10 | 48.6% / −0.090 | 51.1% / −0.034 | 43.0% / −0.144 | 44.2% / −0.107 |
| 20 | 49.6% / −0.043 | 52.5% / +0.024 | 45.2% / −0.109 | 46.0% / −0.068 |
| 45 | 52.4% / +0.016 | 54.9% / +0.089 | 47.3% / −0.031 | 48.1% / +0.013 |

![Bounce shares, size and follow-through](02_paths.png)

**The proposed asymmetry is weak.** At lows the average losing move was slightly larger, with almost as many losers as winners. At highs continuations were more frequent and similar in size. Highs improved relative to the market's usual drift while the outright signed mean remained negative.

| [Day 45, ten sessions, 1975 panel](bounce.csv.gz) † | Lows | Highs |
|---|---:|---:|
| Observations / effective calendar months | 1,270 / 273 | 1,999 / 237 |
| Bounce / continuation | 52.4% / 47.1% | 47.3% / 52.5% |
| Bounce median / mean σ | +0.63 / +0.83 | +0.73 / +0.98 |
| Continuation median / mean σ | −0.64 / −0.89 | −0.77 / −0.94 |
| Worst tenth mean σ | −2.13 | −2.27 |
| Bounce first / continuation first / neither at one ten-day σ | 25.0% / 23.1% / 51.9% | 27.6% / 27.9% / 44.5% |
| Fresh record by five / ten sessions | 46.0% / 57.1% | 47.9% / 62.0% |
| Normal days, bounce / mean σ | 50.2% / +0.017 | 46.2% / −0.059 |
| Matched days, bounce / mean σ | 49.7% / −0.022 | 45.4% / −0.109 |
| Every qualifying day from 45, bounce / mean σ | 47.2% / −0.074 | 45.2% / −0.105 |

- **Timing matters.** Day-45 bounce shares after two sessions were 49.8% / 49.9% and after five 47.9% / 47.4%. Weighting all days repeatedly counts persistent spells. At ten sessions this changes the sign of the low-side average.
- **Controls.** Each stay has equal weight. The matched comparison uses off-zone days in its own market in the same move and distance-to-100-day-average thirds. It covers 1,263 lows and 1,995 highs. Day 45 less day 1 after removing each market's own normal share was +2.33 and +2.45 percentage points. Calendar-month 95% intervals were −1.14 to +5.80 and −0.97 to +5.86 points.
- **Classes.** On [partial pooling](stress.csv), the ten-session low-side gap ranged from −10.6 points on curves to +14.1 on volatility. FX pairs gave +1.1, dollar pairs +3.1. The high-side equivalents were −1.8, −0.6, +2.6 and +1.1. A single volatility high reached 45. Its class estimate has almost no independent weight.
- **Robustness.** Omit the two most favourable years (2022 and 2016 at lows, 2010 and 2024 at highs) and the ten-session effects fall to +1.17 and +0.44 points. Omit one class at a time and they span +1.49 to +3.83 and +1.47 to +3.20. Without currency crosses they are +4.07 and +2.12. Without futures, +2.76 and +2.19. Restricting to real ATR through entry leaves only 325 lows and 1,123 highs, with +8.94 and +3.28. This changes the market mix.
- **[One ATR](one_atr/primary.csv)** gives 51.8% / 47.4% at day 45 and averages −0.005 / −0.025σ. The adjusted day-45 gaps are +1.30 / +2.52 points. [Other exit rules](sensitivity.csv.gz) give +1.81 / +0.63 at zero margin, −0.28 / −0.43 on the old 25% exit and +0.18 / −0.25 on uninterrupted runs. The margin matters to age and counts. None of these alternatives constitutes another primary test.

### The currency hint

[Currency ledger](fx_dates.csv.gz) · [Monthly votes](currency_months.csv.gz) · [Clock comparison](fx_clock.csv.gz). Count a dollar month by the average of its pair outcomes. Quote direction is preserved. The next ten sessions start on day 45 or the first subsequent inside close.

| Sources † | Low months | Bounce / normal / match | High months | Bounce / normal / match |
|---|---:|---:|---:|---:|
| Fed noon and ECB fixings, Dukascopy and Yahoo NY from 1975 | 196 | 51.50 / 50.07 / 48.16% | 191 | 47.95 / 48.59 / 46.39% |
| Same histories from 2000 | 123 | 52.95 / 49.67 / 48.06% | 118 | 51.69 / 48.95 / 46.73% |
| 17:00 NY, Dukascopy and Yahoo from 2003 | 77 | 61.90 / 49.90 / 49.01% | 61 | 62.02 / 49.30 / 48.33% |
| Same NY series through 2015 | 45 | 60.00 / 49.19 / 47.34% | 27 | 75.93 / 49.03 / 47.16% |
| Same NY series from 2016 | 32 | 64.58 / 49.23 / 49.46% | 33 | 52.53 / 48.49 / 47.41% |

The NY-only dollar results averaged +0.39% / +0.51% toward the turn versus +0.11% / −0.15% in full. On the [one-ATR NY check](one_atr/fx_clock.csv.gz) bounce shares ease to 60.1% / 57.2%. Include crosses individually while giving dollar months one vote and the main NY figures fall to 55.5% / 58.8%, versus 51.2% / 51.1% on all histories. All individual FX pairs without the monthly adjustment give 51.5% / 50.9% in full. The NY sample also changes the dates and constituents. The high-side decline since 2016 weakens the case for a stable 60% tendency.

![Dollar-pair evidence by clock](03_dollar_pairs.png)

## C · Does the five-day average identify a better turn?

**No.** In the [paired 21+ sample](primary.csv) from 1975† the previous-bar trigger led at lows at all three horizons. Over ten sessions a new low followed 49.2% of average crosses versus 45.6% of breaks of the previous high. At highs the failure rates were 61.6% and 60.3%. On 542 of 1,012 low pairs and 1,297 of 2,304 high pairs both triggers fired on the same day. Knowing that both will eventually fire requires hindsight.

The [common-stay scan](tests.csv) also requires a simultaneous trigger and a day with neither. Among 906 low stays with all observations, ten-session bounces followed the average, previous high, both, neither and no waiting in 50.0%, 52.3%, 54.9%, 46.8% and 45.1%. The 2,169 high stays gave 40.3%, 40.5%, 42.4%, 39.6% and 38.2%. An unpaired comparison would change both dates and populations.

## D and E · What adds information at the same price age?

- **Overlap.** On observable [one-year zone days](overlap.csv), RSI was extreme on 21.2% of lows and 21.9% of highs, MACD on 27.1% and 17.1%. In reverse, 62.3% / 68.2% of extreme RSI days already sat in the corresponding price zone. At day 21+ adding RSI raised ten-session bounce shares net of drift by 1.4 / 2.6 points.
- **The strongest descriptive lead is depressed MACD at lows.** Ten sessions later 65.2% bounced versus 52.7% without it. Of 3,168 eligible panel lows, just 1,082 have comparable MACD. The 299 supported outcomes from 1981† on [Yahoo, EIA and Dukascopy](scan_stress.csv.gz) represent 54 effective months. The adjusted gap was +11.1 points, +4.9 early, +14.8 late, +8.3 after removing 2022 and 2016. In 31 dollar-pair cases from 2006 on Dukascopy it reversed to −18.5 points (−4.3 pooled). This was one of many scans and needs independent confirmation.
- **Seasonality.** At lows the supported ten-session result trailed in both eras. At highs support added about four points over two and five sessions, fading to zero by ten. A seasonal window can look promising in isolation. The test requires observing both windows and no opposition.
- **Other evidence.** At lows, unanimous prior paths added 4.3 points, improving momentum lost 2.6 and a narrowing range added 0.1. Almost every low had company. Only 121 of 3,143 with known peers were alone. CFTC positioning in the tail favouring a turn added 1.7 / 3.0 points. Seasonal and positioning support together gave 54.2% on 24 lows from 2003 and 50.0% on eight highs from 2004 [CFTC plus market histories](evidence_sources.md)†. Adjusted differences of −2.9 / +1.7 points offer little corroboration.
- [Every evidence family](evidence_scan.md) has its own denominator. [Sparse cases](thin.csv.gz) retain the 2–9 observation cells and their dates. Their binomial comparisons assume independent draws with the market's prior frequency held fixed. Dependence and the size of the search make even small probabilities descriptive.

## What survived the checks?

[Precommitted](frozen.md) contrasts, half ATR only. **B** compares day 45 with day 1. **C** compares the five-day average with the prior bar. **E** compares seasonally supported stays with the other observable stays. Count pairs give the two samples in that order. The [1975 panel](data_sources.csv)† first contributes in 1976 for B, 1977 / 1976 for C lows / highs and 1985 for E. Adjusted gaps in percentage points remove each side's own normal frequency. Match removes comparable-day frequencies instead. Early ends in 2015, late starts in 2016.

| Test · side · ahead | n / n | Bounce / bounce | Gap | From 2000 | Early / late | Match | p | q | Grade |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| B · low · 2 | 1,272 / 8,959 | 49.8% / 51.3% | −0.75 | −0.22 | −1.51 / +0.72 | −0.49 | 0.624 | 0.803 | D |
| B · low · 5 | 1,272 / 8,957 | 47.9% / 50.6% | −1.85 | −0.45 | −3.95 / +5.16 | −1.44 | 0.250 | 0.501 | D |
| B · low · 10 | 1,270 / 8,943 | 52.4% / 51.2% | +2.33 | +3.98 | +0.40 / +10.08 | +2.81 | 0.182 | 0.501 | B |
| B · high · 2 | 2,001 / 11,343 | 49.9% / 48.5% | +1.89 | +2.56 | +0.89 / +3.82 | +2.18 | 0.144 | 0.501 | B |
| B · high · 5 | 2,001 / 11,342 | 47.4% / 47.8% | +0.34 | +1.41 | −1.45 / +3.72 | +0.82 | 0.790 | 0.837 | C |
| B · high · 10 | 1,999 / 11,336 | 47.3% / 45.8% | +2.45 | +3.10 | +1.84 / +4.07 | +2.86 | 0.078 | 0.501 | B |
| C · low · 2 | 1,017 / 1,017 | 51.0% / 51.9% | −0.88 | −0.82 | −0.56 / −1.05 | −0.92 | 0.575 | 0.796 | D |
| C · low · 5 | 1,013 / 1,013 | 53.0% / 54.1% | −1.09 | −0.93 | −0.74 / −1.06 | −1.11 | 0.438 | 0.712 | D |
| C · low · 10 | 1,012 / 1,012 | 52.6% / 55.2% | −2.67 | −2.69 | −3.93 / −1.06 | −2.64 | 0.029 | 0.501 | D |
| C · high · 2 | 2,308 / 2,308 | 44.0% / 43.3% | +0.69 | +0.33 | +1.15 / +0.18 | +0.71 | 0.475 | 0.712 | C |
| C · high · 5 | 2,304 / 2,304 | 43.6% / 42.4% | +1.17 | +1.26 | +1.72 / +0.55 | +1.24 | 0.173 | 0.501 | C |
| C · high · 10 | 2,304 / 2,304 | 42.4% / 42.7% | −0.30 | −0.23 | +0.08 / −0.74 | −0.19 | 0.696 | 0.828 | D |
| E · low · 2 | 273 / 2,033 | 49.5% / 51.2% | −2.85 | −2.17 | −3.20 / −2.78 | −2.49 | 0.399 | 0.712 | D |
| E · low · 5 | 270 / 2,031 | 53.3% / 50.6% | +1.09 | +3.81 | +1.47 / −0.54 | +0.96 | 0.736 | 0.828 | C |
| E · low · 10 | 266 / 2,026 | 48.1% / 50.7% | −4.67 | −2.24 | −4.24 / −6.57 | −4.52 | 0.162 | 0.501 | D |
| E · high · 2 | 234 / 2,971 | 52.1% / 47.3% | +3.96 | +3.52 | +3.99 / +4.75 | +4.56 | 0.243 | 0.501 | B |
| E · high · 5 | 233 / 2,971 | 51.9% / 46.4% | +4.08 | +1.00 | +3.59 / +5.92 | +4.87 | 0.230 | 0.501 | B |
| E · high · 10 | 232 / 2,968 | 48.7% / 46.7% | +0.02 | +1.42 | −2.25 / +5.37 | +0.96 | 0.995 | 0.995 | C |

The [2,000 common timing shifts](placebo.csv.gz) produce two-sided p values. Benjamini–Hochberg adjustment across 18 gives q. **No A, five B, five C and eight D.** All five Bs beat matches and held their sign in both eras. None cleared the probability cut. A reversed full-sample result is D even if practically zero. [Dates and controls](primary_dates.csv.gz) · [Period splits](periods.csv) · [Stresses](stress.csv)

### What broke each C or D?

| Comparison | What looked promising, what broke and what remains |
|---|---|
| B low 2 · D | Day 45 beat ordinary days by 0.15 points, but day 1 beat them by 0.90. The later period still favoured age by 0.72. |
| B low 5 · D | The late gap was +5.16 points. The earlier −3.95 pulled the full sample to −1.85. The recent result is worth monitoring separately. |
| B high 5 · C | Day 45 beat matches by 1.70 points. The gap was −1.45 early, +3.72 late and just +0.34 overall. |
| C low 2 · D | A 51.0% bounce rate beat matched days slightly. The bar gave 51.9% and led in both periods. |
| C low 5 · D | The average got 53.0% and +0.051σ. The bar got 54.1% and +0.076σ. Both improved on ordinary odds. |
| C low 10 · D | The average beat matched days by 0.48 points. The bar led it by 2.67 points (p = 0.0295). Even the opposite result lost significance after adjustment. |
| C high 2 · C | The average led by 0.69 points in full and was ahead in both eras. Its 44.0% fell short of the 46.3% match. |
| C high 5 · C | A 1.17-point lead held in both periods. The average still missed matched days by 1.52 points. |
| C high 10 · D | Shorter horizons favoured the average. At ten it led by 0.08 early, lost 0.74 points late and trailed 0.30 overall. |
| E low 2 · D | Supported stays averaged +0.045σ despite a 49.5% hit rate. Unsupported stays averaged +0.050σ and won more often. |
| E low 5 · C | 53.3% beat 50.6%, including an advantage after matching. The late gap of −0.54 points broke consistency. |
| E low 10 · D | The 20-session seasonal window alone added 2.8 points in the scan. The combined rule lost 4.67 points and lagged in both periods. |
| E high 10 · C | The raw lead of 1.98 points shrank to +0.02 after drift. The late +5.37 still has an early −2.25 against it. The old splice had put this just below zero, grade D. |

## The current cards

![Two metals and two exit margins](01_metals.png)

- **Silver.** [London → Yahoo since 1975](metals.md)† has 38 finished stays of at least 20 sessions and 19 of at least 41. Since 2000, 13 and eight. [Dukascopy spot since 2014](card_dates.md#xagusd) has three and two. At its current day 45 the two spot matches returned +2.87% and −3.39% over ten sessions.
- At [futures day 41](silver.md), the ten-session median / mean was 0.00% / +0.63%, and +0.09% / −0.56% since 2000. Restoring the 30 October 2014 fall changed the 2014 ten-session move from −3.79% to −8.85%. Ten of the 19 broke the low and five ended within ten. The median further loss before exit was 1.15%, the worst 31.85%. The 1 ATR check yielded 24 matches and a −0.10% median. Neither rule has any outside closes today.
- Of the 19 survivors, 18 had comparable off-zone days. Over ten sessions 50.0% of those 18 rose, versus 53.9% of their [matched dates](card_groups.md#silver_fut). Counting every qualifying day from age 41 gives 55.7% up over 497 observations, heavily weighting a few long stays.
- Among the 87 earlier endings, the five-session median was **+3.07% from the last inside close and −0.32% from confirmation**. The first figure contains the move required to recognise the end. It cannot be observed in advance.
- Silver closed back above its five-day average. The 20-session seasonal window qualifies, the ten-session one falls short. At the bottom of the three-year CFTC range, non-commercials still held a [net long of 11,837 contracts](position_at_cut.csv) on 21 December, released on the 23rd. The evidence for a crowded short is weak.
- **Gold.** The half-ATR futures age is nine from 14 December, two outside. One ATR gives 45 from 22 October, thirteen outside. Spot is 46 with eleven outside and no prior match among 21 completions from 2003 on Dukascopy†. A wider margin alone can move a market from ordinary to unusual.
- **[Regime context](evidence_sources.md).** At the 24 December close VIX was below its average (14.82 vs 21.35), our dollar basket above (86.39 vs 84.86), DXY also above (106.06 vs 103.69). The curve was flat at 19 bp, 7 bp flatter over 63 sessions. Among the 19 silver futures survivors, three shared volatility, ten the dollar and two the curve. Four lacked a VIX reading. None shared all three. At 1 ATR the counts were six, thirteen and three of 24, again none together. Lists below ten are thin.
- Since 1975, [our basket and DXY](regime_overlap.csv) agree on 98.74% of days settled on both series. Including crossings lowers agreement to 86.22%. The choice hardly changes a settled direction, but it changes membership around crossings. [Every differing case](dollar_case_differences.csv.gz) is identified. There is no regime test.

## Limits and decision

Use the duration line only when at least 80% of prior same-side one-year stays finished sooner. Show the number remaining, the outside count and the source beside the age. Rarity is knowable today. Confirmation of an ending comes later. A directional claim would need to clear the frozen checks in independent data.

[Coverage](sources.md) excludes 24 instruments and withholds six older series from today's cards. Fixings differ from closes. Early ATR proxies use subsequent calibration, some release times are estimated and some historical regime series are backcasts. Brent and the other adjusted energy histories can still lose genuine overnight moves on estimated switch dates. [The metals reconciliation](metals.md) explains several desk differences but cannot reproduce every total. The study retained the frozen rules. No outcome used earlier rules or a shorter initial history. The [original adjusted run](before_correction/primary.csv) preceded the data correction.

[Verification](implementation.md) · [Completeness](completeness.md) · [Input sources](input_receipts.csv) · [Prior research](prior_research.csv)
