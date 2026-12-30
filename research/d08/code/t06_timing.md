# Middle East odds and Brent · timing and coverage

[Scan](../stands_out.md) · [Dated observations](t06_daily.csv) · [Contract IDs and titles](t06_contracts.csv) · [Alternative samples](t06_leadlag.csv) · [Pre-event states](t06_states.md) · [Receipts](t06_sources.csv)

## Lead and lag

Screened 1 Jan 2024–23 Sep 2026. Each row uses one observation per date D. Take the change in the YES price in percentage points between the 16:00 London snapshots on adjacent oil sessions D−1 and D. The columns give Pearson correlation with the one-barrel Brent return **D−2 → D−1**, **D−1 → D** or **D → D+1**, all close to close. The final column starts after the second odds snapshot under the usual settlement clock. The prior return can overlap the first few hours of the odds window. Daily marks cannot establish which market moved first.

| YES | Sample | First–last D | IDs | Dates | Prior | Same | Next |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ceasefire | Main | 30 Jan 24–23 Sep 26 | 89 | 364 | −0.037 | −0.237 | +0.016 |
| Strike | Main | 07 Aug 24–26 Jun 26 | 237 | 355 | −0.057 | +0.292 | +0.002 |
| Ceasefire | Iran | 17 Jun 25–23 Sep 26 | 54 | 96 | −0.054 | −0.563 | −0.076 |
| Strike | Iran | 07 Aug 24–12 Jun 26 | 161 | 336 | −0.023 | +0.268 | −0.008 |
| Ceasefire | Other | 30 Jan 24–23 Sep 26 | 35 | 304 | −0.046 | −0.122 | +0.071 |
| Strike | Other | 01 Oct 24–26 Jun 26 | 76 | 198 | −0.116 | +0.311 | +0.031 |
| Ceasefire | New | 30 Jan 24–23 Sep 26 | 51 | 331 | −0.025 | −0.212 | +0.047 |
| Ceasefire | Continuity | 10 Apr 26–23 Sep 26 | 38 | 66 | −0.151 | −0.549 | −0.194 |

There are 503 distinct days, including 216 in both groups. Iran includes titles mentioning Iran, Tehran or Fordow. Other uses the remaining contracts. New excludes continuations and extensions. Subsets are aggregated again, so many dates overlap. Continuity has the strongest next-close association, concentrated in one conflict period starting April 2026. A broad ceasefire label can still proxy a different shock. On 8 Apr 2026, Brent fell 13.29% from the preceding close while the only eligible ceasefire contract, Israel–Hezbollah, gained 28.10 pp. Several US–Iran questions had already resolved by the cutoff.

## When the oil move disagreed

Require a move of at least 5 pp in either direction from D−1 to D. D0 and Next are median Brent returns over the same and following oil session, in %. The catch-up denominator counts days with the **opposite** D0 sign to that implied by the odds. Higher strike or lower ceasefire odds imply higher oil for this comparison. The numerator counts those that moved as implied on the next session. The last column gives the median next return signed in that direction within the denominator.

| Move ≥5 pp | Dates | D0 % | Next % | Next up | Catch-up | Signed next % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ceasefire ↓ | 77 | +0.54 | +0.25 | 44 | 16/29 | +0.62 |
| Ceasefire ↑ | 67 | −0.42 | +0.53 | 40 | 14/28 | −0.02 |
| Strike ↓ | 35 | −0.81 | +0.15 | 19 | 7/13 | +0.03 |
| Strike ↑ | 19 | +1.23 | +0.46 | 12 | 3/6 | −0.17 |

Brent caught up in 30/57 ceasefire cases and 10/19 strike cases. Respective signed medians were +0.08% and +0.03% over D → D+1. One day belonged to both groups, leaving 75 distinct dates. The [daily file](t06_daily.csv) identifies these rows with both `large` and `opposite` true. It gives each entry and exit, contributing IDs, contract counts and the Brent response.

## When ceasefire odds rose and oil fell

Require a ≥5 pp ceasefire rise **and** a lower prompt Brent close over D−1 → D. The 39 observations run from 26 Sep 2024 to 22 Sep 2026. Other down days have a matched ceasefire change below +5 pp. All next returns are D close → next observed oil close, in %. Rows overlap.

| Brent fell | Dates | D0 % | Next up | Next median | Mean | Min | Max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 39 | −2.09 | 26 | +0.98 | +0.74 | −5.26 | +5.64 |
| Consecutive cuts | 28 | −1.50 | 23 | +1.23 | +1.35 | −1.76 | +5.64 |
| Friday to Monday | 11 | −3.40 | 3 | −1.00 | −0.82 | −5.26 | +4.55 |
| Loss ≤2% | 19 | −0.72 | 15 | +1.47 | +1.30 | −1.00 | +4.34 |
| Loss >2% | 20 | −4.37 | 11 | +0.13 | +0.20 | −5.26 | +5.64 |
| Other down days | 122 | −1.15 | 64 | +0.38 | +0.17 | −13.29 | +7.91 |
| Other · consecutive | 100 | −1.15 | 52 | +0.38 | +0.13 | −13.29 | +7.91 |
| Other · longer gap | 22 | −1.10 | 12 | +0.32 | +0.35 | −6.07 | +4.40 |

The gap is **before entry**. Brent fell further on the initial Friday–Monday leg, and six of the eleven Mondays came in 2026. Only two of the eleven started at or below the 50-session mean. Larger initial losses also had weaker rebounds. This descriptive split cannot isolate a calendar effect. Using the last-hour YES VWAP at both endpoints leaves 18/21 next closes higher after consecutive dates (median +1.22%) and 3/10 after longer breaks (−1.05%). No matched move in the main sample crossed a break longer than a weekend.

| Pre | D | Exit | YES pp | D0 % | Next % |
| --- | ---: | ---: | ---: | ---: | ---: |
| 25 Oct 24 | 28 Oct 24 | 29 Oct 24 | +5.50 | −6.09 | −0.42 |
| 22 Nov 24 | 25 Nov 24 | 26 Nov 24 | +20.50 | −2.87 | −0.27 |
| 03 Jan 25 | 06 Jan 25 | 07 Jan 25 | +10.50 | −0.27 | +0.98 |
| 23 May 25 | 26 May 25 | 27 May 25 | +5.00 | −0.06 | −1.00 |
| 26 Sep 25 | 29 Sep 25 | 30 Sep 25 | +11.70 | −3.08 | −1.40 |
| 20 Mar 26 | 23 Mar 26 | 24 Mar 26 | +7.25 | −10.92 | +4.55 |
| 22 May 26 | 25 May 26 | 26 May 26 | +17.00 | −7.15 | +3.58 |
| 24 Jul 26 | 27 Jul 26 | 28 Jul 26 | +27.00 | −8.70 | −4.83 |
| 31 Jul 26 | 03 Aug 26 | 04 Aug 26 | +17.25 | −4.62 | −5.26 |
| 21 Aug 26 | 24 Aug 26 | 25 Aug 26 | +6.55 | −2.35 | −3.89 |
| 18 Sep 26 | 21 Sep 26 | 22 Sep 26 | +5.25 | −3.40 | −1.09 |

## Clocks, filters and sensitivity

- **Independent public archive.** Almeida, Pelosi, Wirachapong and Claudel's [MFE 230GB study](https://github.com/Romain-Alm/230gb-pm-fx/blob/ccaa2211657fa37e917887ba79306e8b7816bbf4/README.md) publishes processed trade snapshots from Probalytics. Its broad macro prefilter covers 124,626 questions and 1,873,553 sparse daily rows on two venues. Both end partway through 24 Sep 2026, so 23 Sep is the final full day. The 21 Dec Brent state is current. There is no accompanying December odds observation. No order books or bid–ask quotes entered this scan.
- **Positive YES wording.** The [screen](t06_inputs.py) finds dated, binary ceasefire or strike questions naming a regional participant or target. It excludes races, negations, numerical count markets, odds-on-odds, vague deadlines and exact-day lotteries. A deadline comes from the question itself, using its first unexpired occurrence after listing when the year is absent. “Before” ends on the prior date. The 157 ceasefire and 413 strike candidates were all on Polymarket. After matching and filters 89 and 237 respectively contributed. No Kalshi question qualified in this prefiltered archive.
- **Active contracts.** Require the same contract on consecutive Brent dates. Use the last trade strictly before each cut, expressed as a YES price. Both prints must be less than six hours old, between 1% and 99% inclusive and backed by at least five trades and USD 1,000 during each snapshot day. Exclude contracts resolved by either cut. The study measures volume as the sum of absolute price × size. The named deadline must be at least two calendar dates beyond D. Changes are rounded to 0.01 pp, aggregated by median within each event key and then by median across keys for the day, again rounded to 0.01 pp. There is no price fill and no subtraction across different contracts.
- **Oil.** The [T05 curve](t05_audit.md) uses quoted M1 for pre-state and rolls one barrel at the outgoing prompt close. Return equals the new close less the same delivery's previous price, divided by the previous M1 quote. This removes the price jump at the switch. Roll dates in 2024–25 are approximate. The series switches to named NYMEX BZ contracts on 9 Sep 2026. D−1 is the last close before the new odds snapshot. CFTC data are NYMEX managed money. The [state tables](t06_states.md) use 21 Dec M1 for comparison, with no assumed odds signal.

| YES | Sample | First–last D | IDs | Dates | Prior | Same | Next |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ceasefire | Calendar | 31 Jan 24–23 Sep 26 | 81 | 143 | −0.074 | −0.345 | +0.062 |
| Strike | Calendar | 07 Aug 24–25 Jun 26 | 188 | 139 | −0.139 | +0.178 | +0.019 |
| Ceasefire | No roll | 30 Jan 24–23 Sep 26 | 88 | 310 | −0.041 | −0.243 | +0.024 |
| Strike | No roll | 07 Aug 24–26 Jun 26 | 224 | 307 | −0.085 | +0.263 | −0.015 |
| Ceasefire | Final-hour VWAP | 30 Jan 24–23 Sep 26 | 83 | 313 | +0.001 | −0.195 | −0.001 |
| Strike | Final-hour VWAP | 07 Aug 24–26 Jun 26 | 212 | 300 | −0.038 | +0.259 | +0.055 |
| Ceasefire | Prior liquidity only | 30 Jan 24–23 Sep 26 | 93 | 384 | −0.017 | −0.248 | +0.002 |
| Strike | Prior liquidity only | 07 Aug 24–26 Jun 26 | 273 | 360 | −0.030 | +0.304 | +0.027 |
| Ceasefire | Metadata aligned | 30 Jan 24–23 Sep 26 | 71 | 356 | −0.012 | −0.234 | +0.029 |
| Strike | Metadata aligned | 07 Aug 24–26 Jun 26 | 135 | 355 | −0.047 | +0.300 | −0.014 |
| Ceasefire | All matched trades | 03 Jan 24–23 Sep 26 | 141 | 503 | +0.061 | −0.248 | +0.046 |
| Strike | All matched trades | 07 Aug 24–01 Jul 26 | 374 | 395 | −0.005 | +0.273 | +0.010 |
| Strike | Include attacks | 29 Jan 24–26 Jun 26 | 242 | 361 | −0.066 | +0.289 | +0.012 |

Calendar requires all four oil dates D−2 through D+1 to be consecutive calendar dates. No roll excludes switches in any of those three returns. The VWAP uses only trades in 15:00–16:00 London on both dates, weighted by the study's USD turnover. Prior liquidity only keeps the age and deadline filters and applies price, unresolved and liquidity conditions only on D−1. Metadata aligned adds a check that the opening stamp predates the prior print and the recorded end date matches the title. All matched trades drops all activity, expiry and resolution filters. Include attacks also admits titles explicitly using “attack”. Further rows in [the ledger](t06_leadlag.csv) vary aggregation, liquidity and years. These are overlapping descriptions of a changing set of contracts.
