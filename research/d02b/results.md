NO EDGE — In the 20-session ±1.4% race, USDKRW reached the upper barrier first in **1/5 holdout cases (20.0%, 95% Wilson 3.6–62.4%)** versus 50.1% on volatility-matched days. Pooled, it was 9/23 (39.1%, 22.2–59.2%).

# USDKRW after a joint sell-off in the won and KOSPI

**I would leave the 15 December spike alone.** Four of five completed holdout signals faded. Their mean spot return was −1.53% against +0.05% matched, a **−1.58 percentage point** difference (95% interval −4.28 to +1.12, HAC t −1.62, p 0.180). Development went the other way at +0.53 points. Neither direction cleared the [frozen decision rule](definitions.md).

- **The hit rate overstates the payoff.** Across 23 completed signals, USDKRW fell 61% of the time but rose 0.26% on average. After removing 2008–09, seven of ten faded and the mean was just −0.04% before costs.
- **15 December is a poor match to the five holdouts.** At the [15 Dec 2026 Seoul close](#prices-and-timing), USDKRW was 1,344.4 (+1.67%) and KOSPI 5,010.04 (−2.36%). The signal qualified in 20-session realised volatility (RV) decile **6** (8.92% annualised). All five completed holdout events were in deciles **9–10**. Assigning this spike an 80% chance of a fade would extrapolate beyond those observations.
- **Risk to a short USDKRW position.** The two barriers are approximately 1,325.58 and 1,363.22 from that close, a 1:1 distance before gaps, carry and costs. The 3 Mar 2026 signal hit the upper barrier by midnight Seoul time and USDKRW went on to gain 4.37% in 20 sessions. A squeeze of short dollars is a hypothetical risk. The study has no direct evidence on positioning, consensus or option pricing.
- I would revisit the 10-session short only with fresh, comparable-volatility events showing a repeatable negative excess large enough to cover execution and carry. The current evidence is too sparse to establish or rule out a material effect.

## The primary test

**USDKRW ≥ +1.5% and KOSPI ≤ −2.0% on the same Seoul session, entry at that FX close, exit after 10 sessions.** Development spans 2003–16. The holdout runs from 2017 through 15 Dec 2026. Development and holdout have separate control pools and no forward window crosses their boundary.

All returns are signed USDKRW percentages. A fade is a strictly negative return. **All** and **Match** are baseline means. **Δ** is the signal mean less the matched mean in percentage points. The 08–09 column is the crisis share of completed signals. Tests and q values in this table refer to Δ.

<!-- summary -->

| Sample | n | 08–09 | Mean | Med | Fade | All | Match | Δ | tΔ | pΔ | q18 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Development | 18 | 72.2% | +0.75 | −0.29 | 55.6% | +0.03 | +0.22 | +0.53 | +0.55 | 0.590 | 0.935 |
| **Holdout** | **5** | **0.0%** | **−1.53** | **−1.28** | **80.0%** | **+0.06** | **+0.05** | **−1.58** | **−1.62** | **0.180** | **0.406** |
| Pooled | 23 | 56.5% | +0.26 | −0.45 | 60.9% | +0.04 | +0.19 | +0.07 | +0.09 | 0.930 | 0.995 |
| Dev ex 2008–09 | 5 | 0.0% | +1.44 | −0.45 | 60.0% | −0.06 | +0.10 | +1.35 | +0.92 | 0.409 | 0.767 |
| Pooled ex 2008–09 | 10 | 0.0% | −0.04 | −0.87 | 70.0% | 0.00 | +0.07 | −0.12 | −0.12 | 0.909 | 0.939 |

<!-- /summary -->

![Excess USDKRW returns at 5, 10 and 20 sessions. All six 95% intervals span zero.](code/figures/matched-returns.png)

- **One to four weeks.** Holdout excess was −1.51, −1.58 and −1.01 points over 5, 10 and 20 sessions respectively. Only the five-session estimate was negative in both halves, and its development excess was just −0.28 points. All six intervals include zero.
- **Concentration.** 2008–09 accounts for 13/18 development and 13/23 pooled observations. Removing windows touching those years leaves a positive development excess (+1.35 points) and a near-flat pooled excess (−0.12). The 6 Nov 2008 signal alone preceded a 12.47% USDKRW rise over ten sessions.
- **Multiplicity.** The pre-specified primary uses nominal two-sided 5% significance and requires the same excess sign in both halves. Both conditions failed. Benjamini–Hochberg q was 0.406 in the 18-cell holdout grid and 0.541 over all 36 original tests. No matched contrast cleared 5% in either half. All six holdout cells requiring a 2% FX rise reuse the same two events.

![Ten-session returns for every completed signal. Thirteen of 23 are concentrated in the 2008–09 crisis.](code/figures/event-returns.png)

### Every retained holdout signal

FX and KOSPI are same-session moves. +5, +10 and +20 are USDKRW returns from entry, in percent. The 15 Dec signal has no completed forward window. The cooldown suppressed 23 Mar 2020 after 19 Mar.

<!-- events -->

| Seoul date | FX | KOSPI | RV decile | +5 | +10 | +20 | First close · KST |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2020-03-19 | +3.21 | −8.39 | 10 | −4.11 | −4.46 | −5.27 | Down · 20 Mar 15:30 |
| 2022-09-26 | +1.56 | −3.02 | 10 | −0.34 | −0.45 | −0.33 | Down · 05 Oct 15:30 |
| 2025-04-07 | +2.35 | −5.57 | 9 | −2.98 | −3.32 | −4.85 | Down · 10 Apr 04:00 |
| 2026-02-02 | +1.72 | −5.26 | 10 | −0.27 | −1.28 | +0.83 | Down · 03 Feb 17:00 |
| 2026-03-03 | +1.83 | −7.24 | 10 | +0.21 | +1.88 | +4.37 | Up · 04 Mar 00:00 |
| 2026-12-15 | +1.67 | −2.36 | 6 | — | — | — | Censored |

<!-- /events -->

March 2020 and April 2025 contributed −4.46% and −3.32% over ten sessions. Their combined decline exceeded the sum of all five returns. The February 2026 path also shows why a barrier hit and an exit return answer different questions. It hit the lower mark first and finished 20 sessions **above** entry.

## Which close came first?

The first observed close at or above 101.4% of entry or at or below 98.6% wins. Monitoring starts strictly after entry and ends at the twentieth Seoul close. Both sides use closes, including overnight hourly observations where available. Paths reaching neither barrier stay in the denominator. The rule does not use highs or lows, or count an incomplete window even when one barrier has already been reached.

![Up first, down first and neither over 20 sessions, by sample, beside all days and the exact matched baseline.](code/figures/barrier-race.png)

Shares are percentages with marginal **95% Wilson** intervals. **Draw** uses one seeded uniform non-trigger date per event in the same half and RV decile. **Exact match** averages over all possible such draws and is the comparison used above. Wilson intervals attach to observed counts. Treat them as descriptive because windows can overlap.

<!-- races -->

| Sample | n | Up first | Down first | Neither |
| --- | ---: | ---: | ---: | ---: |
| **Development · signal** | **18** | **44.4 [24.6–66.3]** | **55.6 [33.7–75.4]** | **0.0 [0.0–17.6]** |
| Development · all | 3,438 | 38.4 [36.8–40.0] | 40.2 [38.6–41.9] | 21.4 [20.1–22.8] |
| Development · draw | 18 | 33.3 [16.3–56.3] | 55.6 [33.7–75.4] | 11.1 [3.1–32.8] |
| Development · exact match | — | 47.3 | 42.6 | 10.1 |
| **Holdout · signal** | **5** | **20.0 [3.6–62.4]** | **80.0 [37.6–96.4]** | **0.0 [0.0–43.4]** |
| Holdout · all | 2,412 | 43.9 [41.9–45.9] | 38.5 [36.6–40.5] | 17.6 [16.1–19.1] |
| Holdout · draw | 5 | 60.0 [23.1–88.2] | 20.0 [3.6–62.4] | 20.0 [3.6–62.4] |
| Holdout · exact match | — | 50.1 | 42.9 | 7.0 |
| **Pooled · signal** | **23** | **39.1 [22.2–59.2]** | **60.9 [40.8–77.8]** | **0.0 [0.0–14.3]** |
| Pooled · all | 5,850 | 40.6 [39.4–41.9] | 39.5 [38.3–40.8] | 19.8 [18.8–20.9] |
| Pooled · draw | 23 | 39.1 [22.2–59.2] | 47.8 [29.2–67.0] | 13.0 [4.5–32.1] |
| Pooled · exact match | — | 47.9 | 42.7 | 9.5 |

<!-- /races -->

Yahoo contributed 16,526 valid hourly closes from 29 Feb 2024 01:00 UTC through 15 Dec 2026 06:00 UTC. They covered **3/5** completed holdout signals and **680/2,412** eligible holdout starts. The other paths were daily-only. Hourly monitoring brought all three covered signal hits forward without changing the winner. It changed 71 all-day classifications. On daily closes alone the holdout up-first shares were 20.0% for signals, 42.9% for all days and 50.2% matched. This is a sampled-close race. Intrahour touches can be missed.

## What changed from D02?

The [earlier scan](https://github.com/mayank201181/Claudemacrotrades/blob/2ecc88c23c3fcfdd32001666aec27aba522559f5/research/d02/stands_out.md#1-korea) described reversals, including a subset with zero prior KOSPI declines. This test uses the full pre-specified signal, a cooldown and volatility controls. The timing of a retracement and the payoff at a fixed exit can diverge.

- Across 4,674 common sessions since 2008, the D02 data generated 40 raw triggers including 15 Dec. The prices alone gave the same triggers here. On **13 Nov 2008 and 10 Nov 2011**, the KOSPI closed late and we lacked a verified post-auction FX mark. Excluding these leaves 38. Adding one pre-2008 signal gives 39 across the full sample.
- The cooldown removed 15 of those 39, leaving 24 retained entries. The cutoff censored one, leaving **23 completed**. Parts of the 2017–26 period had already appeared in the earlier exploratory work. Treat it as a historical holdout for this locked protocol, with prior exposure to the hypothesis.
- The official daytime FX series and the assembled D02 closes agree on all 5,912 dates at published precision. The three FX differences below arise from using later hourly prices on delayed auctions. Two KOSPI prints also differ. None of these five differences flips the primary price test.

| Date | Series | Study | D02 | Difference | Comparison files |
| --- | --- | ---: | ---: | ---: | --- |
| 2021-04-23 | KOSPI points | 3,181.08 | 3,186.10 | −5.02 | ETFMD, DIVE |
| 2021-05-06 | KOSPI points | 3,160.43 | 3,178.74 | −18.31 | ETFMD, DIVE |
| 2024-11-14 | KRW per USD | 1,400.6 | 1,405.1 | −4.5 | ETFMD, DIVE, WGBI |
| 2025-11-13 | KRW per USD | 1,462.7 | 1,467.7 | −5.0 | ETFMD, DIVE, WGBI |
| 2026-11-19 | KRW per USD | 1,330.2 | 1,330.0 | +0.2 | ETFMD |

Differences use displayed precision only. The scoring code kept unrounded source observations. D02 sources were fetched after scoring and used only for verification. [ETFMD FX](https://raw.githubusercontent.com/ETFMD/d-capitalism/b5b09fed262f6b356a1e6be73d07dbfb5877f1cb/data/etfbt/r/F_USDKRW.json) covers 5,910 study dates and [KOSPI](https://raw.githubusercontent.com/ETFMD/d-capitalism/b5b09fed262f6b356a1e6be73d07dbfb5877f1cb/data/crash/kospi.json) covers 5,912. White Cat matches both closes on [14 Dec](https://raw.githubusercontent.com/Raphathewhitecat/Market-Dashboard-White-Cat-/5073578c2b8b78dfa1ffdff83098e9f6b81c556d/data/latest.json) and [15 Dec](https://raw.githubusercontent.com/Raphathewhitecat/Market-Dashboard-White-Cat-/38c43296e596528c8b84c6dee751b034c380e03e/data/latest.json). DIVE overlaps on [2,773 FX dates](https://raw.githubusercontent.com/thekimk/DIVE-Research/6e065afbb7055c14e9462cb1816df462795089c4/Brand/EUNJI_JO/KAU_Prediction/data/raw/ecos_usd.csv) and [2,774 equity dates](https://raw.githubusercontent.com/thekimk/DIVE-Research/6e065afbb7055c14e9462cb1816df462795089c4/Brand/EUNJI_JO/KAU_Prediction/data/raw/krx_indices.csv). [WGBI](https://raw.githubusercontent.com/fullsack73/wgbi-external-debt-illusion/d91eb3e8318d4cf74fb6c6ff087852ae1d53a34e/data/raw/ecos_usdkrw_daily.csv) covers 5,801 FX dates. Several files share the same upstream publisher.

## Prices and timing

Cutoff **15 Dec 2026, 15:30 KST (14:30 SGT)**. Study inputs retrieved 16 Dec 2026, 10:32–10:38 SGT. The data are historical snapshots. No assumption is made that subsequent revisions were available in real time.

- **FX.** The [public archive of BOK ECOS 731Y003 / 0000003](https://raw.githubusercontent.com/ryon-z/useful/bac4378b1e624b9a1d15a1c6bd2b684cbfcc31be/data/usdkrw.json) identifies the [daytime close](https://github.com/ryon-z/useful/blob/bac4378b1e624b9a1d15a1c6bd2b684cbfcc31be/scripts/fetch-public-data.js#L233-L281). Ordinary sessions use [15:00 KST before 1 Aug 2016 and 15:30 thereafter](https://github.com/xkg4real/quantgen/blob/4054db48d4cb0dea01a431f4db3eb41e73e954b0/core/calendars/data/publication_schedules.yaml#L112-L134). A [second ECOS archive](https://raw.githubusercontent.com/djadbwls08-gif/korea-won-dashboard/c97af100b76e0981690926805e48014d55029cc3/data/raw.json) agrees on 4,172/4,172 common dates. No NY17 or noon proxy entered the panel.
- **Yahoo.** Retrieved daily and 60-minute bars for `KRW=X` and `^KS11`. The [daily FX timestamp](../../README.md) does not establish a Seoul or NY17 close. The same-label FX price differed from the official cut on 5,593/5,655 common dates, median absolute difference 3.3 won. We used [hourly FX](https://query1.finance.yahoo.com/v8/finance/chart/KRW%3DX?interval=60m&range=730d) for the race and the three post-auction marks. A bar stamped 07:00 UTC ends at 08:00 UTC.
- **Equities.** [Yahoo daily KOSPI](https://query1.finance.yahoo.com/v8/finance/chart/%5EKS11?interval=1d&period1=1009843200&period2=1797379200) provided 5,905/5,912 closes. The [ECOS 802Y001 / 0001000 archive](https://raw.githubusercontent.com/JangJiwoong0520/market-info/67b099c598cbc1734aed879e016282b2791b7f5c/docs/data/kospi.json) supplied 2 Mar 2007, 4 Oct 2011, 22 Sep and 20 Dec 2017, 3 Jan and 9 May 2022. We used the [KRX benchmark via K-Export Stars (kexportstars.com)](https://raw.githubusercontent.com/james-brand/korea-market-data/7006dd1053a37c3cc0e4957185d9daf2fe3d1bb9/data/korea-sectors-latest.json) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) on 15 Dec 2026. Yahoo withheld that daily bar and its final hourly bar ended before the cash auction. The ECOS comparison found nine KOSPI differences at 0.01 precision, all recorded in [results.json](results.json). Yahoo remained primary.
- **Sessions.** XKRX 4.13.4 with [17 July 2026 removed and 19 Nov 2026 delayed](https://github.com/ljy2855/agent-trader/blob/d275c3e2c309c283e3d0c279c8cbbe4ab04ccc15/docs/krx-calendar-maintenance.md#L75-L82). On three delayed sessions from 2024 onward, the first full hourly close after the 16:30 KOSPI auction was 17:00 KST. On 22 earlier late-auction days without such a mark, the observed daytime FX closes remain in volatility and paths, but those dates are ineligible as entries. No missing session was skipped to complete a horizon.

## Test mechanics and audit

- **Signals.** Six independent threshold pairs. The cooldown blocks sessions +1 through +10 after each retained entry, including across the sample split. The next eligible date is +11. Twenty-session paths can overlap. The first year of inputs, 2002, supplies history only. The ex-crisis panels drop windows whose 20-return lookback, entry or exit path touches 2008–09 and rebuild controls.
- **Controls.** Annualised sample standard deviation of the last 20 FX log returns through entry, ranked against up to 756 prior sessions with at least 60 valid observations. The all-day baseline includes signals. Matched draws exclude every raw trigger for that threshold pair, even suppressed ones. Each signal gets equal weight and draws uniformly within its own half and decile. The matched distributions use every possible control with its implied weight. The seeded race draws use PCG64, seed 20261216. Every signal with a complete window had a match.
- **Inference.** Bartlett Newey–West errors over the session calendar with 20 lags, zero scores on unused dates, joint event and control residuals, and Student tails with event count minus one degree of freedom for comparisons. Small-sample HAC and Wilson intervals are approximate. The primary required at least five matches per half and a holdout mean in the same direction as the excess. Secondary cells could not change the verdict. These gross close-to-close observations omit fills, NDF points, gap slippage and trading costs.
- **Sequence.** [Definitions only](https://github.com/mayank201181/Claudemacrotrades/commit/48986261e3c110bd947b9f28c26aa3b9c3a6a117) at 10:30 SGT, then public data. An independent implementation matched the development and ex-crisis results across 3,276 numerical checks. The [scoring code](https://github.com/mayank201181/Claudemacrotrades/commit/2c52a56e23ae140f9fdd138afeab36db479598c6) was committed before the single 10:51 SGT holdout pass. The [machine-readable record](results.json) includes hashes, coverage, exclusions, accepted signals, races, the control draws and derived outcomes for all 5,912 sessions. [Reproduction and checks](code/README.md).

## Sources wanted

- Earlier timestamped hourly USDKRW. The sole Dukascopy `chart/json3` request for USD/KRW hourly bids returned **HTTP 429**. We stopped there. Yahoo's returned hourly window began 29 Feb 2024. A longer archive could refine earlier race times and provide post-auction prices on delayed sessions.
- The inspected [codex-inputs snapshot](https://github.com/mayank201181/Claudemacrotrades/tree/129a27a53f0e26708a1ac8dec02e5ee4936073f6) had no applicable Korean daily or hourly series.

## Full grid and controls

Open any sample below. **FX / K** gives the minimum USDKRW rise and maximum KOSPI return in percent. **h** counts Seoul sessions. **t₀** tests a mean against zero. **tΔ**, **pΔ**, **q18** and **q36** use the excess over matched dates. q18 covers every threshold and horizon in that panel. q36 jointly covers the two original halves. Separate raw-mean q values are in the JSON. Matched **Dates** counts unique eligible controls with positive weight. Their statistical precision also reflects the much smaller number of events. Two-event cells are particularly fragile.

<!-- grid -->

<details>
<summary><b>Development</b> · 18 cells, controls and six races</summary>

**Signal returns and excess over matched controls**

| FX / K | h | n | 08–09 | Mean | Med | Fade | t₀ | Δ | tΔ | pΔ | q18 | q36 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1.0 / −1.5 | 5 | 43 | 39.5% | −0.57 | −0.92 | 58.1% | −1.44 | −0.68 | −1.81 | 0.077 | 0.693 | 0.450 |
| 1.0 / −1.5 | 10 | 43 | 39.5% | +0.08 | −0.45 | 58.1% | +0.17 | −0.05 | −0.13 | 0.899 | 0.935 | 0.925 |
| 1.0 / −1.5 | 20 | 43 | 39.5% | −0.19 | −0.91 | 65.1% | −0.25 | −0.50 | −0.89 | 0.379 | 0.935 | 0.802 |
| 1.0 / −2.0 | 5 | 38 | 44.7% | −0.79 | −1.23 | 60.5% | −1.82 | −0.90 | −2.18 | 0.036 | 0.643 | 0.450 |
| 1.0 / −2.0 | 10 | 38 | 44.7% | +0.10 | −0.50 | 57.9% | +0.17 | −0.04 | −0.08 | 0.935 | 0.935 | 0.935 |
| 1.0 / −2.0 | 20 | 38 | 44.7% | −0.25 | −1.01 | 68.4% | −0.31 | −0.57 | −0.91 | 0.371 | 0.935 | 0.802 |
| 1.5 / −1.5 | 5 | 20 | 70.0% | −0.90 | −1.37 | 75.0% | −1.30 | −1.01 | −1.55 | 0.139 | 0.716 | 0.499 |
| 1.5 / −1.5 | 10 | 20 | 70.0% | +0.45 | −0.29 | 60.0% | +0.45 | +0.23 | +0.27 | 0.793 | 0.935 | 0.923 |
| 1.5 / −1.5 | 20 | 20 | 70.0% | +0.83 | −0.84 | 60.0% | +0.58 | +0.31 | +0.26 | 0.795 | 0.935 | 0.923 |
| 1.5 / −2.0 | 5 | 18 | 72.2% | −0.15 | −1.23 | 66.7% | −0.17 | −0.28 | −0.32 | 0.750 | 0.935 | 0.923 |
| **1.5 / −2.0** | **10** | **18** | **72.2%** | **+0.75** | **−0.29** | **55.6%** | **+0.69** | **+0.53** | **+0.55** | **0.590** | **0.935** | **0.863** |
| 1.5 / −2.0 | 20 | 18 | 72.2% | +1.24 | −0.50 | 55.6% | +0.82 | +0.67 | +0.55 | 0.588 | 0.935 | 0.863 |
| 2.0 / −1.5 | 5 | 15 | 73.3% | −1.10 | −1.36 | 73.3% | −1.28 | −1.21 | −1.49 | 0.159 | 0.716 | 0.520 |
| 2.0 / −1.5 | 10 | 15 | 73.3% | +0.40 | −0.10 | 53.3% | +0.30 | +0.18 | +0.15 | 0.882 | 0.935 | 0.925 |
| 2.0 / −1.5 | 20 | 15 | 73.3% | +1.67 | +2.55 | 46.7% | +0.87 | +1.09 | +0.68 | 0.506 | 0.935 | 0.863 |
| 2.0 / −2.0 | 5 | 13 | 76.9% | −0.09 | −1.27 | 61.5% | −0.08 | −0.22 | −0.20 | 0.847 | 0.935 | 0.925 |
| 2.0 / −2.0 | 10 | 13 | 76.9% | +0.82 | +0.37 | 46.2% | +0.55 | +0.59 | +0.43 | 0.673 | 0.935 | 0.923 |
| 2.0 / −2.0 | 20 | 13 | 76.9% | +2.37 | +3.95 | 38.5% | +1.15 | +1.76 | +1.01 | 0.331 | 0.935 | 0.802 |

**All-day and matched random-day returns**

| FX / K | h | Dates | Mean | Median | Fade | t₀ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All days | 5 | 3453 | +0.01 | −0.06 | 52.4% | +0.21 |
| All days | 10 | 3448 | +0.03 | −0.14 | 53.5% | +0.25 |
| All days | 20 | 3438 | +0.05 | −0.23 | 53.7% | +0.27 |
| 1.0 / −1.5 | 5 | 2785 | +0.11 | +0.03 | 48.9% | +1.02 |
| 1.0 / −1.5 | 10 | 2780 | +0.14 | −0.03 | 50.6% | +0.74 |
| 1.0 / −1.5 | 20 | 2772 | +0.31 | +0.03 | 49.3% | +0.91 |
| 1.0 / −2.0 | 5 | 2800 | +0.10 | +0.03 | 48.9% | +0.98 |
| 1.0 / −2.0 | 10 | 2795 | +0.14 | −0.02 | 50.3% | +0.73 |
| 1.0 / −2.0 | 20 | 2787 | +0.31 | +0.04 | 49.1% | +0.88 |
| 1.5 / −1.5 | 5 | 1766 | +0.11 | +0.05 | 48.0% | +0.76 |
| 1.5 / −1.5 | 10 | 1766 | +0.21 | +0.04 | 49.2% | +0.82 |
| 1.5 / −1.5 | 20 | 1764 | +0.52 | +0.14 | 47.8% | +1.06 |
| 1.5 / −2.0 | 5 | 1772 | +0.13 | +0.05 | 47.8% | +0.86 |
| **1.5 / −2.0** | **10** | **1772** | **+0.22** | **+0.04** | **49.2%** | **+0.86** |
| 1.5 / −2.0 | 20 | 1770 | +0.57 | +0.17 | 47.4% | +1.13 |
| 2.0 / −1.5 | 5 | 1200 | +0.11 | +0.06 | 47.8% | +0.63 |
| 2.0 / −1.5 | 10 | 1200 | +0.22 | +0.03 | 49.4% | +0.69 |
| 2.0 / −1.5 | 20 | 1200 | +0.58 | +0.07 | 48.8% | +0.93 |
| 2.0 / −2.0 | 5 | 1500 | +0.13 | +0.07 | 47.5% | +0.74 |
| 2.0 / −2.0 | 10 | 1500 | +0.23 | +0.03 | 49.5% | +0.72 |
| 2.0 / −2.0 | 20 | 1500 | +0.62 | +0.10 | 48.5% | +0.98 |

**20-session races, % [95% Wilson]**

| FX / K | n | Up first | Down first | Neither |
| --- | ---: | ---: | ---: | ---: |
| All days | 3,438 | 38.4 [36.8–40.0] | 40.2 [38.6–41.9] | 21.4 [20.1–22.8] |
| 1.0 / −1.5 · signal | 43 | 46.5 [32.5–61.1] | 53.5 [38.9–67.5] | 0.0 [0.0–8.2] |
| 1.0 / −1.5 · draw | 43 | 27.9 [16.7–42.7] | 60.5 [45.6–73.6] | 11.6 [5.1–24.5] |
| 1.0 / −1.5 · exact | — | 45.6 | 41.6 | 12.8 |
| 1.0 / −2.0 · signal | 38 | 42.1 [27.9–57.8] | 57.9 [42.2–72.1] | 0.0 [0.0–9.2] |
| 1.0 / −2.0 · draw | 38 | 36.8 [23.4–52.7] | 52.6 [37.3–67.5] | 10.5 [4.2–24.1] |
| 1.0 / −2.0 · exact | — | 45.9 | 41.6 | 12.5 |
| 1.5 / −1.5 · signal | 20 | 40.0 [21.9–61.3] | 60.0 [38.7–78.1] | 0.0 [0.0–16.1] |
| 1.5 / −1.5 · draw | 20 | 45.0 [25.8–65.8] | 40.0 [21.9–61.3] | 15.0 [5.2–36.0] |
| 1.5 / −1.5 · exact | — | 46.9 | 42.8 | 10.3 |
| 1.5 / −2.0 · signal | 18 | 44.4 [24.6–66.3] | 55.6 [33.7–75.4] | 0.0 [0.0–17.6] |
| 1.5 / −2.0 · draw | 18 | 33.3 [16.3–56.3] | 55.6 [33.7–75.4] | 11.1 [3.1–32.8] |
| 1.5 / −2.0 · exact | — | 47.3 | 42.6 | 10.1 |
| 2.0 / −1.5 · signal | 15 | 46.7 [24.8–69.9] | 53.3 [30.1–75.2] | 0.0 [0.0–20.4] |
| 2.0 / −1.5 · draw | 15 | 40.0 [19.8–64.3] | 40.0 [19.8–64.3] | 20.0 [7.0–45.2] |
| 2.0 / −1.5 · exact | — | 46.7 | 44.2 | 9.2 |
| 2.0 / −2.0 · signal | 13 | 53.8 [29.1–76.8] | 46.2 [23.2–70.9] | 0.0 [0.0–22.8] |
| 2.0 / −2.0 · draw | 13 | 61.5 [35.5–82.3] | 38.5 [17.7–64.5] | 0.0 [0.0–22.8] |
| 2.0 / −2.0 · exact | — | 47.0 | 44.2 | 8.9 |

</details>

<details>
<summary><b>Holdout</b> · 18 cells, controls and six races</summary>

**Signal returns and excess over matched controls**

| FX / K | h | n | 08–09 | Mean | Med | Fade | t₀ | Δ | tΔ | pΔ | q18 | q36 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1.0 / −1.5 | 5 | 25 | 0.0% | +0.28 | −0.02 | 52.0% | +0.81 | +0.26 | +0.81 | 0.425 | 0.696 | 0.851 |
| 1.0 / −1.5 | 10 | 25 | 0.0% | +0.24 | −0.15 | 56.0% | +0.69 | +0.18 | +0.55 | 0.584 | 0.719 | 0.863 |
| 1.0 / −1.5 | 20 | 25 | 0.0% | +0.57 | +0.39 | 44.0% | +1.28 | +0.51 | +1.18 | 0.250 | 0.501 | 0.693 |
| 1.0 / −2.0 | 5 | 19 | 0.0% | +0.18 | −0.02 | 52.6% | +0.43 | +0.15 | +0.38 | 0.707 | 0.776 | 0.923 |
| 1.0 / −2.0 | 10 | 19 | 0.0% | −0.04 | −0.45 | 57.9% | −0.10 | −0.11 | −0.35 | 0.732 | 0.776 | 0.923 |
| 1.0 / −2.0 | 20 | 19 | 0.0% | +0.32 | +0.02 | 47.4% | +0.59 | +0.28 | +0.53 | 0.599 | 0.719 | 0.863 |
| 1.5 / −1.5 | 5 | 6 | 0.0% | −0.92 | −0.30 | 66.7% | −1.11 | −0.89 | −1.05 | 0.341 | 0.614 | 0.802 |
| 1.5 / −1.5 | 10 | 6 | 0.0% | −0.72 | −0.87 | 66.7% | −0.65 | −0.75 | −0.67 | 0.530 | 0.719 | 0.863 |
| 1.5 / −1.5 | 20 | 6 | 0.0% | −0.26 | +0.25 | 50.0% | −0.17 | −0.25 | −0.16 | 0.879 | 0.879 | 0.925 |
| 1.5 / −2.0 | 5 | 5 | 0.0% | −1.50 | −0.34 | 80.0% | −1.90 | −1.51 | −1.96 | 0.122 | 0.314 | 0.488 |
| **1.5 / −2.0** | **10** | **5** | **0.0%** | **−1.53** | **−1.28** | **80.0%** | **−1.53** | **−1.58** | **−1.62** | **0.180** | **0.406** | **0.541** |
| 1.5 / −2.0 | 20 | 5 | 0.0% | −1.05 | −0.33 | 60.0% | −0.63 | −1.01 | −0.61 | 0.573 | 0.719 | 0.863 |
| 2.0 / −1.5 | 5 | 2 | 0.0% | −3.55 | −3.55 | 100.0% | −8.82 | −3.46 | −6.32 | 0.100 | 0.300 | 0.450 |
| 2.0 / −1.5 | 10 | 2 | 0.0% | −3.89 | −3.89 | 100.0% | −9.60 | −3.90 | −7.15 | 0.088 | 0.300 | 0.450 |
| 2.0 / −1.5 | 20 | 2 | 0.0% | −5.06 | −5.06 | 100.0% | −33.88 | −5.09 | −10.39 | 0.061 | 0.300 | 0.450 |
| 2.0 / −2.0 | 5 | 2 | 0.0% | −3.55 | −3.55 | 100.0% | −8.82 | −3.46 | −6.32 | 0.100 | 0.300 | 0.450 |
| 2.0 / −2.0 | 10 | 2 | 0.0% | −3.89 | −3.89 | 100.0% | −9.60 | −3.90 | −7.15 | 0.088 | 0.300 | 0.450 |
| 2.0 / −2.0 | 20 | 2 | 0.0% | −5.06 | −5.06 | 100.0% | −33.88 | −5.09 | −10.39 | 0.061 | 0.300 | 0.450 |

**All-day and matched random-day returns**

| FX / K | h | Dates | Mean | Median | Fade | t₀ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All days | 5 | 2427 | +0.03 | +0.05 | 47.8% | +0.57 |
| All days | 10 | 2422 | +0.06 | +0.06 | 48.4% | +0.60 |
| All days | 20 | 2412 | +0.12 | +0.18 | 46.7% | +0.73 |
| 1.0 / −1.5 | 5 | 1802 | +0.01 | +0.05 | 47.5% | +0.16 |
| 1.0 / −1.5 | 10 | 1797 | +0.06 | +0.07 | 48.3% | +0.37 |
| 1.0 / −1.5 | 20 | 1787 | +0.06 | +0.18 | 46.6% | +0.22 |
| 1.0 / −2.0 | 5 | 1591 | +0.03 | +0.05 | 47.5% | +0.32 |
| 1.0 / −2.0 | 10 | 1586 | +0.08 | +0.07 | 48.3% | +0.49 |
| 1.0 / −2.0 | 20 | 1576 | +0.04 | +0.14 | 46.9% | +0.13 |
| 1.5 / −1.5 | 5 | 492 | −0.03 | +0.04 | 48.2% | −0.20 |
| 1.5 / −1.5 | 10 | 492 | +0.03 | +0.08 | 48.5% | +0.12 |
| 1.5 / −1.5 | 20 | 492 | −0.01 | +0.17 | 47.0% | −0.02 |
| 1.5 / −2.0 | 5 | 494 | +0.01 | +0.06 | 47.7% | +0.07 |
| **1.5 / −2.0** | **10** | **494** | **+0.05** | **+0.03** | **49.3%** | **+0.20** |
| 1.5 / −2.0 | 20 | 494 | −0.04 | +0.09 | 47.5% | −0.09 |
| 2.0 / −1.5 | 5 | 498 | −0.09 | +0.02 | 49.1% | −0.47 |
| 2.0 / −1.5 | 10 | 498 | +0.01 | +0.15 | 47.9% | +0.04 |
| 2.0 / −1.5 | 20 | 498 | +0.03 | +0.22 | 46.4% | +0.07 |
| 2.0 / −2.0 | 5 | 498 | −0.09 | +0.02 | 49.1% | −0.47 |
| 2.0 / −2.0 | 10 | 498 | +0.01 | +0.15 | 47.9% | +0.04 |
| 2.0 / −2.0 | 20 | 498 | +0.03 | +0.22 | 46.4% | +0.07 |

**20-session races, % [95% Wilson]**

| FX / K | n | Up first | Down first | Neither |
| --- | ---: | ---: | ---: | ---: |
| All days | 2,412 | 43.9 [41.9–45.9] | 38.5 [36.6–40.5] | 17.6 [16.1–19.1] |
| 1.0 / −1.5 · signal | 25 | 44.0 [26.7–62.9] | 48.0 [30.0–66.5] | 8.0 [2.2–25.0] |
| 1.0 / −1.5 · draw | 25 | 44.0 [26.7–62.9] | 40.0 [23.4–59.3] | 16.0 [6.4–34.7] |
| 1.0 / −1.5 · exact | — | 47.6 | 40.7 | 11.7 |
| 1.0 / −2.0 · signal | 19 | 42.1 [23.1–63.7] | 52.6 [31.7–72.7] | 5.3 [0.9–24.6] |
| 1.0 / −2.0 · draw | 19 | 47.4 [27.3–68.3] | 36.8 [19.1–59.0] | 15.8 [5.5–37.6] |
| 1.0 / −2.0 · exact | — | 46.9 | 40.1 | 13.0 |
| 1.5 / −1.5 · signal | 6 | 33.3 [9.7–70.0] | 66.7 [30.0–90.3] | 0.0 [0.0–39.0] |
| 1.5 / −1.5 · draw | 6 | 50.0 [18.8–81.2] | 33.3 [9.7–70.0] | 16.7 [3.0–56.4] |
| 1.5 / −1.5 · exact | — | 50.2 | 42.8 | 7.0 |
| 1.5 / −2.0 · signal | 5 | 20.0 [3.6–62.4] | 80.0 [37.6–96.4] | 0.0 [0.0–43.4] |
| 1.5 / −2.0 · draw | 5 | 60.0 [23.1–88.2] | 20.0 [3.6–62.4] | 20.0 [3.6–62.4] |
| 1.5 / −2.0 · exact | — | 50.1 | 42.9 | 7.0 |
| 2.0 / −1.5 · signal | 2 | 0.0 [0.0–65.8] | 100.0 [34.2–100.0] | 0.0 [0.0–65.8] |
| 2.0 / −1.5 · draw | 2 | 50.0 [9.5–90.5] | 50.0 [9.5–90.5] | 0.0 [0.0–65.8] |
| 2.0 / −1.5 · exact | — | 50.1 | 43.2 | 6.8 |
| 2.0 / −2.0 · signal | 2 | 0.0 [0.0–65.8] | 100.0 [34.2–100.0] | 0.0 [0.0–65.8] |
| 2.0 / −2.0 · draw | 2 | 50.0 [9.5–90.5] | 50.0 [9.5–90.5] | 0.0 [0.0–65.8] |
| 2.0 / −2.0 · exact | — | 50.1 | 43.2 | 6.8 |

</details>

<details>
<summary><b>Pooled</b> · 18 cells, controls and six races</summary>

**Signal returns and excess over matched controls**

| FX / K | h | n | 08–09 | Mean | Med | Fade | t₀ | Δ | tΔ | pΔ | q18 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1.0 / −1.5 | 5 | 68 | 25.0% | −0.26 | −0.30 | 55.9% | −0.91 | −0.33 | −1.22 | 0.227 | 0.995 |
| 1.0 / −1.5 | 10 | 68 | 25.0% | +0.14 | −0.43 | 57.4% | +0.41 | +0.03 | +0.11 | 0.909 | 0.995 |
| 1.0 / −1.5 | 20 | 68 | 25.0% | +0.09 | −0.35 | 57.4% | +0.19 | −0.13 | −0.32 | 0.747 | 0.995 |
| 1.0 / −2.0 | 5 | 57 | 29.8% | −0.47 | −0.50 | 57.9% | −1.43 | −0.55 | −1.74 | 0.087 | 0.524 |
| 1.0 / −2.0 | 10 | 57 | 29.8% | +0.05 | −0.45 | 57.9% | +0.13 | −0.06 | −0.19 | 0.851 | 0.995 |
| 1.0 / −2.0 | 20 | 57 | 29.8% | −0.06 | −0.55 | 61.4% | −0.11 | −0.29 | −0.63 | 0.534 | 0.995 |
| 1.5 / −1.5 | 5 | 26 | 53.8% | −0.90 | −1.23 | 73.1% | −1.60 | −0.98 | −1.82 | 0.081 | 0.524 |
| 1.5 / −1.5 | 10 | 26 | 53.8% | +0.18 | −0.45 | 61.5% | +0.22 | +0.01 | +0.01 | 0.994 | 0.995 |
| 1.5 / −1.5 | 20 | 26 | 53.8% | +0.58 | −0.50 | 57.7% | +0.49 | +0.18 | +0.19 | 0.854 | 0.995 |
| 1.5 / −2.0 | 5 | 23 | 56.5% | −0.44 | −1.19 | 69.6% | −0.61 | −0.54 | −0.78 | 0.442 | 0.995 |
| **1.5 / −2.0** | **10** | **23** | **56.5%** | **+0.26** | **−0.45** | **60.9%** | **+0.29** | **+0.07** | **+0.09** | **0.930** | **0.995** |
| 1.5 / −2.0 | 20 | 23 | 56.5% | +0.74 | −0.45 | 56.5% | +0.58 | +0.31 | +0.30 | 0.769 | 0.995 |
| 2.0 / −1.5 | 5 | 17 | 64.7% | −1.38 | −2.44 | 76.5% | −1.75 | −1.47 | −1.98 | 0.065 | 0.524 |
| 2.0 / −1.5 | 10 | 17 | 64.7% | −0.11 | −0.14 | 58.8% | −0.09 | −0.30 | −0.27 | 0.790 | 0.995 |
| 2.0 / −1.5 | 20 | 17 | 64.7% | +0.88 | −0.55 | 52.9% | +0.49 | +0.37 | +0.24 | 0.812 | 0.995 |
| 2.0 / −2.0 | 5 | 15 | 66.7% | −0.55 | −1.36 | 66.7% | −0.52 | −0.65 | −0.64 | 0.532 | 0.995 |
| 2.0 / −2.0 | 10 | 15 | 66.7% | +0.19 | −0.14 | 53.3% | +0.14 | −0.01 | −0.01 | 0.995 | 0.995 |
| 2.0 / −2.0 | 20 | 15 | 66.7% | +1.38 | +2.55 | 46.7% | +0.71 | +0.84 | +0.52 | 0.614 | 0.995 |

**All-day and matched random-day returns**

| FX / K | h | Dates | Mean | Median | Fade | t₀ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All days | 5 | 5880 | +0.02 | −0.02 | 50.5% | +0.47 |
| All days | 10 | 5870 | +0.04 | −0.05 | 51.4% | +0.53 |
| All days | 20 | 5850 | +0.08 | −0.04 | 50.8% | +0.61 |
| 1.0 / −1.5 | 5 | 4587 | +0.07 | +0.03 | 48.4% | +0.99 |
| 1.0 / −1.5 | 10 | 4577 | +0.11 | +0.01 | 49.7% | +0.83 |
| 1.0 / −1.5 | 20 | 4559 | +0.22 | +0.09 | 48.3% | +0.91 |
| 1.0 / −2.0 | 5 | 4391 | +0.08 | +0.03 | 48.4% | +1.02 |
| 1.0 / −2.0 | 10 | 4381 | +0.12 | +0.02 | 49.7% | +0.86 |
| 1.0 / −2.0 | 20 | 4363 | +0.22 | +0.08 | 48.4% | +0.86 |
| 1.5 / −1.5 | 5 | 2258 | +0.08 | +0.05 | 48.1% | +0.65 |
| 1.5 / −1.5 | 10 | 2258 | +0.17 | +0.05 | 49.1% | +0.81 |
| 1.5 / −1.5 | 20 | 2256 | +0.40 | +0.14 | 47.6% | +1.00 |
| 1.5 / −2.0 | 5 | 2266 | +0.10 | +0.05 | 47.8% | +0.83 |
| **1.5 / −2.0** | **10** | **2266** | **+0.19** | **+0.03** | **49.2%** | **+0.87** |
| 1.5 / −2.0 | 20 | 2264 | +0.44 | +0.16 | 47.4% | +1.04 |
| 2.0 / −1.5 | 5 | 1698 | +0.09 | +0.05 | 48.0% | +0.55 |
| 2.0 / −1.5 | 10 | 1698 | +0.20 | +0.05 | 49.3% | +0.68 |
| 2.0 / −1.5 | 20 | 1698 | +0.51 | +0.09 | 48.5% | +0.92 |
| 2.0 / −2.0 | 5 | 1998 | +0.10 | +0.06 | 47.7% | +0.64 |
| 2.0 / −2.0 | 10 | 1998 | +0.20 | +0.04 | 49.3% | +0.70 |
| 2.0 / −2.0 | 20 | 1998 | +0.54 | +0.11 | 48.2% | +0.96 |

**20-session races, % [95% Wilson]**

| FX / K | n | Up first | Down first | Neither |
| --- | ---: | ---: | ---: | ---: |
| All days | 5,850 | 40.6 [39.4–41.9] | 39.5 [38.3–40.8] | 19.8 [18.8–20.9] |
| 1.0 / −1.5 · signal | 68 | 45.6 [34.3–57.3] | 51.5 [39.8–62.9] | 2.9 [0.8–10.1] |
| 1.0 / −1.5 · draw | 68 | 33.8 [23.7–45.7] | 52.9 [41.2–64.3] | 13.2 [7.1–23.3] |
| 1.0 / −1.5 · exact | — | 46.3 | 41.3 | 12.4 |
| 1.0 / −2.0 · signal | 57 | 42.1 [30.2–55.0] | 56.1 [43.3–68.2] | 1.8 [0.3–9.3] |
| 1.0 / −2.0 · draw | 57 | 40.4 [28.6–53.3] | 47.4 [35.0–60.1] | 12.3 [6.1–23.2] |
| 1.0 / −2.0 · exact | — | 46.2 | 41.1 | 12.7 |
| 1.5 / −1.5 · signal | 26 | 38.5 [22.4–57.5] | 61.5 [42.5–77.6] | 0.0 [0.0–12.9] |
| 1.5 / −1.5 · draw | 26 | 46.2 [28.8–64.5] | 38.5 [22.4–57.5] | 15.4 [6.2–33.5] |
| 1.5 / −1.5 · exact | — | 47.7 | 42.8 | 9.5 |
| 1.5 / −2.0 · signal | 23 | 39.1 [22.2–59.2] | 60.9 [40.8–77.8] | 0.0 [0.0–14.3] |
| 1.5 / −2.0 · draw | 23 | 39.1 [22.2–59.2] | 47.8 [29.2–67.0] | 13.0 [4.5–32.1] |
| 1.5 / −2.0 · exact | — | 47.9 | 42.7 | 9.5 |
| 2.0 / −1.5 · signal | 17 | 41.2 [21.6–64.0] | 58.8 [36.0–78.4] | 0.0 [0.0–18.4] |
| 2.0 / −1.5 · draw | 17 | 41.2 [21.6–64.0] | 41.2 [21.6–64.0] | 17.6 [6.2–41.0] |
| 2.0 / −1.5 · exact | — | 47.1 | 44.0 | 8.9 |
| 2.0 / −2.0 · signal | 15 | 46.7 [24.8–69.9] | 53.3 [30.1–75.2] | 0.0 [0.0–20.4] |
| 2.0 / −2.0 · draw | 15 | 60.0 [35.7–80.2] | 40.0 [19.8–64.3] | 0.0 [0.0–20.4] |
| 2.0 / −2.0 · exact | — | 47.4 | 44.0 | 8.6 |

</details>

<details>
<summary><b>Dev ex 2008–09</b> · 18 cells, controls and six races</summary>

**Signal returns and excess over matched controls**

| FX / K | h | n | 08–09 | Mean | Med | Fade | t₀ | Δ | tΔ | pΔ | q18 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1.0 / −1.5 | 5 | 25 | 0.0% | −0.54 | −0.87 | 60.0% | −1.63 | −0.56 | −1.70 | 0.103 | 0.685 |
| 1.0 / −1.5 | 10 | 25 | 0.0% | −0.11 | −0.45 | 64.0% | −0.28 | −0.10 | −0.27 | 0.789 | 0.887 |
| 1.0 / −1.5 | 20 | 25 | 0.0% | −0.66 | −1.25 | 64.0% | −1.21 | −0.61 | −1.24 | 0.228 | 0.685 |
| 1.0 / −2.0 | 5 | 20 | 0.0% | −0.75 | −1.04 | 65.0% | −1.88 | −0.77 | −1.95 | 0.066 | 0.685 |
| 1.0 / −2.0 | 10 | 20 | 0.0% | −0.03 | −0.50 | 65.0% | −0.07 | −0.05 | −0.10 | 0.919 | 0.921 |
| 1.0 / −2.0 | 20 | 20 | 0.0% | −0.85 | −1.40 | 70.0% | −1.46 | −0.85 | −1.61 | 0.124 | 0.685 |
| 1.5 / −1.5 | 5 | 6 | 0.0% | −0.91 | −1.38 | 83.3% | −0.99 | −0.91 | −1.02 | 0.352 | 0.767 |
| 1.5 / −1.5 | 10 | 6 | 0.0% | +1.05 | −0.28 | 66.7% | +0.89 | +0.94 | +0.84 | 0.439 | 0.767 |
| 1.5 / −1.5 | 20 | 6 | 0.0% | −0.25 | −2.63 | 66.7% | −0.14 | −0.48 | −0.29 | 0.780 | 0.887 |
| 1.5 / −2.0 | 5 | 5 | 0.0% | +1.34 | −0.87 | 60.0% | +0.72 | +1.31 | +0.72 | 0.511 | 0.767 |
| **1.5 / −2.0** | **10** | **5** | **0.0%** | **+1.44** | **−0.45** | **60.0%** | **+0.95** | **+1.35** | **+0.92** | **0.409** | **0.767** |
| 1.5 / −2.0 | 20 | 5 | 0.0% | +0.04 | −2.23 | 60.0% | +0.02 | −0.17 | −0.11 | 0.921 | 0.921 |
| 2.0 / −1.5 | 5 | 4 | 0.0% | −0.75 | −1.92 | 75.0% | −0.55 | −0.74 | −0.55 | 0.622 | 0.862 |
| 2.0 / −1.5 | 10 | 4 | 0.0% | +2.18 | +2.26 | 50.0% | +1.52 | +2.13 | +1.61 | 0.206 | 0.685 |
| 2.0 / −1.5 | 20 | 4 | 0.0% | +0.94 | +0.24 | 50.0% | +0.41 | +0.86 | +0.40 | 0.716 | 0.887 |
| 2.0 / −2.0 | 5 | 3 | 0.0% | +3.06 | +3.80 | 33.3% | +1.14 | +3.03 | +1.16 | 0.367 | 0.767 |
| 2.0 / −2.0 | 10 | 3 | 0.0% | +3.21 | +5.43 | 33.3% | +1.66 | +3.21 | +1.79 | 0.215 | 0.685 |
| 2.0 / −2.0 | 20 | 3 | 0.0% | +1.81 | +4.34 | 33.3% | +0.78 | +1.82 | +0.88 | 0.473 | 0.767 |

**All-day and matched random-day returns**

| FX / K | h | Dates | Mean | Median | Fade | t₀ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All days | 5 | 2929 | −0.03 | −0.09 | 53.8% | −0.61 |
| All days | 10 | 2919 | −0.06 | −0.18 | 55.0% | −0.65 |
| All days | 20 | 2899 | −0.12 | −0.27 | 55.5% | −0.78 |
| 1.0 / −1.5 | 5 | 2341 | +0.02 | −0.04 | 51.4% | +0.23 |
| 1.0 / −1.5 | 10 | 2331 | −0.02 | −0.13 | 52.7% | −0.14 |
| 1.0 / −1.5 | 20 | 2313 | −0.05 | −0.11 | 51.7% | −0.26 |
| 1.0 / −2.0 | 5 | 2351 | +0.02 | −0.03 | 51.3% | +0.28 |
| 1.0 / −2.0 | 10 | 2341 | +0.01 | −0.10 | 52.0% | +0.09 |
| 1.0 / −2.0 | 20 | 2323 | 0.00 | −0.06 | 50.9% | +0.01 |
| 1.5 / −1.5 | 5 | 908 | 0.00 | −0.02 | 50.5% | +0.06 |
| 1.5 / −1.5 | 10 | 904 | +0.11 | +0.08 | 47.7% | +0.75 |
| 1.5 / −1.5 | 20 | 896 | +0.23 | +0.23 | 45.6% | +0.84 |
| 1.5 / −2.0 | 5 | 875 | +0.03 | +0.01 | 49.7% | +0.39 |
| **1.5 / −2.0** | **10** | **871** | **+0.10** | **+0.06** | **48.7%** | **+0.62** |
| 1.5 / −2.0 | 20 | 863 | +0.21 | +0.26 | 45.4% | +0.73 |
| 2.0 / −1.5 | 5 | 910 | −0.01 | −0.03 | 50.9% | −0.19 |
| 2.0 / −1.5 | 10 | 906 | +0.05 | +0.03 | 49.4% | +0.27 |
| 2.0 / −1.5 | 20 | 898 | +0.09 | +0.07 | 48.7% | +0.27 |
| 2.0 / −2.0 | 5 | 877 | +0.03 | +0.01 | 49.5% | +0.31 |
| 2.0 / −2.0 | 10 | 873 | 0.00 | −0.08 | 51.5% | +0.01 |
| 2.0 / −2.0 | 20 | 865 | −0.01 | +0.04 | 49.1% | −0.02 |

**20-session races, % [95% Wilson]**

| FX / K | n | Up first | Down first | Neither |
| --- | ---: | ---: | ---: | ---: |
| All days | 2,899 | 34.5 [32.8–36.3] | 40.8 [39.0–42.6] | 24.7 [23.1–26.3] |
| 1.0 / −1.5 · signal | 25 | 40.0 [23.4–59.3] | 60.0 [40.7–76.6] | 0.0 [0.0–13.3] |
| 1.0 / −1.5 · draw | 25 | 48.0 [30.0–66.5] | 48.0 [30.0–66.5] | 4.0 [0.7–19.5] |
| 1.0 / −1.5 · exact | — | 40.8 | 42.1 | 17.1 |
| 1.0 / −2.0 · signal | 20 | 30.0 [14.5–51.9] | 70.0 [48.1–85.5] | 0.0 [0.0–16.1] |
| 1.0 / −2.0 · draw | 20 | 35.0 [18.1–56.7] | 55.0 [34.2–74.2] | 10.0 [2.8–30.1] |
| 1.0 / −2.0 · exact | — | 41.4 | 41.5 | 17.1 |
| 1.5 / −1.5 · signal | 6 | 33.3 [9.7–70.0] | 66.7 [30.0–90.3] | 0.0 [0.0–39.0] |
| 1.5 / −1.5 · draw | 6 | 33.3 [9.7–70.0] | 16.7 [3.0–56.4] | 50.0 [18.8–81.2] |
| 1.5 / −1.5 · exact | — | 43.8 | 40.2 | 16.0 |
| 1.5 / −2.0 · signal | 5 | 40.0 [11.8–76.9] | 60.0 [23.1–88.2] | 0.0 [0.0–43.4] |
| 1.5 / −2.0 · draw | 5 | 0.0 [0.0–43.4] | 60.0 [23.1–88.2] | 40.0 [11.8–76.9] |
| 1.5 / −2.0 · exact | — | 44.9 | 39.4 | 15.7 |
| 2.0 / −1.5 · signal | 4 | 50.0 [15.0–85.0] | 50.0 [15.0–85.0] | 0.0 [0.0–49.0] |
| 2.0 / −1.5 · draw | 4 | 25.0 [4.6–69.9] | 50.0 [15.0–85.0] | 25.0 [4.6–69.9] |
| 2.0 / −1.5 · exact | — | 42.8 | 42.7 | 14.5 |
| 2.0 / −2.0 · signal | 3 | 66.7 [20.8–93.9] | 33.3 [6.1–79.2] | 0.0 [0.0–56.1] |
| 2.0 / −2.0 · draw | 3 | 33.3 [6.1–79.2] | 66.7 [20.8–93.9] | 0.0 [0.0–56.1] |
| 2.0 / −2.0 · exact | — | 44.2 | 42.1 | 13.7 |

</details>

<details>
<summary><b>Pooled ex 2008–09</b> · 18 cells, controls and six races</summary>

**Signal returns and excess over matched controls**

| FX / K | h | n | 08–09 | Mean | Med | Fade | t₀ | Δ | tΔ | pΔ | q18 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1.0 / −1.5 | 5 | 50 | 0.0% | −0.13 | −0.21 | 56.0% | −0.54 | −0.15 | −0.62 | 0.540 | 0.939 |
| 1.0 / −1.5 | 10 | 50 | 0.0% | +0.06 | −0.43 | 60.0% | +0.23 | +0.04 | +0.17 | 0.865 | 0.939 |
| 1.0 / −1.5 | 20 | 50 | 0.0% | −0.04 | −0.15 | 54.0% | −0.11 | −0.05 | −0.14 | 0.889 | 0.939 |
| 1.0 / −2.0 | 5 | 39 | 0.0% | −0.30 | −0.34 | 59.0% | −0.98 | −0.32 | −1.09 | 0.281 | 0.939 |
| 1.0 / −2.0 | 10 | 39 | 0.0% | −0.04 | −0.45 | 61.5% | −0.11 | −0.08 | −0.28 | 0.779 | 0.939 |
| 1.0 / −2.0 | 20 | 39 | 0.0% | −0.28 | −0.55 | 59.0% | −0.68 | −0.30 | −0.78 | 0.438 | 0.939 |
| 1.5 / −1.5 | 5 | 12 | 0.0% | −0.92 | −1.02 | 75.0% | −1.48 | −0.90 | −1.47 | 0.170 | 0.939 |
| 1.5 / −1.5 | 10 | 12 | 0.0% | +0.17 | −0.45 | 66.7% | +0.19 | +0.10 | +0.12 | 0.910 | 0.939 |
| 1.5 / −1.5 | 20 | 12 | 0.0% | −0.25 | −1.28 | 58.3% | −0.22 | −0.36 | −0.32 | 0.752 | 0.939 |
| 1.5 / −2.0 | 5 | 10 | 0.0% | −0.08 | −0.60 | 70.0% | −0.07 | −0.10 | −0.09 | 0.930 | 0.939 |
| **1.5 / −2.0** | **10** | **10** | **0.0%** | **−0.04** | **−0.87** | **70.0%** | **−0.04** | **−0.12** | **−0.12** | **0.909** | **0.939** |
| 1.5 / −2.0 | 20 | 10 | 0.0% | −0.51 | −1.28 | 60.0% | −0.42 | −0.59 | −0.51 | 0.623 | 0.939 |
| 2.0 / −1.5 | 5 | 6 | 0.0% | −1.68 | −2.82 | 83.3% | −1.59 | −1.64 | −1.58 | 0.174 | 0.939 |
| 2.0 / −1.5 | 10 | 6 | 0.0% | +0.15 | −0.82 | 66.7% | +0.10 | +0.12 | +0.08 | 0.939 | 0.939 |
| 2.0 / −1.5 | 20 | 6 | 0.0% | −1.06 | −4.35 | 66.7% | −0.54 | −1.13 | −0.60 | 0.573 | 0.939 |
| 2.0 / −2.0 | 5 | 5 | 0.0% | +0.42 | −2.96 | 60.0% | +0.19 | +0.43 | +0.20 | 0.848 | 0.939 |
| 2.0 / −2.0 | 10 | 5 | 0.0% | +0.37 | −1.53 | 60.0% | +0.19 | +0.36 | +0.19 | 0.857 | 0.939 |
| 2.0 / −2.0 | 20 | 5 | 0.0% | −0.94 | −3.86 | 60.0% | −0.46 | −0.95 | −0.48 | 0.654 | 0.939 |

**All-day and matched random-day returns**

| FX / K | h | Dates | Mean | Median | Fade | t₀ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All days | 5 | 5356 | 0.00 | −0.03 | 51.1% | −0.07 |
| All days | 10 | 5341 | 0.00 | −0.08 | 52.0% | −0.07 |
| All days | 20 | 5311 | −0.01 | −0.07 | 51.5% | −0.08 |
| 1.0 / −1.5 | 5 | 4143 | +0.01 | +0.01 | 49.5% | +0.27 |
| 1.0 / −1.5 | 10 | 4128 | +0.02 | −0.02 | 50.5% | +0.20 |
| 1.0 / −1.5 | 20 | 4100 | +0.01 | +0.04 | 49.1% | +0.03 |
| 1.0 / −2.0 | 5 | 3942 | +0.02 | +0.01 | 49.4% | +0.43 |
| 1.0 / −2.0 | 10 | 3927 | +0.04 | −0.01 | 50.2% | +0.43 |
| 1.0 / −2.0 | 20 | 3899 | +0.02 | +0.06 | 48.9% | +0.11 |
| 1.5 / −1.5 | 5 | 1400 | −0.01 | +0.02 | 49.4% | −0.16 |
| 1.5 / −1.5 | 10 | 1396 | +0.07 | +0.08 | 48.1% | +0.47 |
| 1.5 / −1.5 | 20 | 1388 | +0.11 | +0.20 | 46.3% | +0.41 |
| 1.5 / −2.0 | 5 | 1369 | +0.02 | +0.03 | 48.7% | +0.25 |
| **1.5 / −2.0** | **10** | **1365** | **+0.07** | **+0.05** | **49.0%** | **+0.50** |
| 1.5 / −2.0 | 20 | 1357 | +0.08 | +0.20 | 46.4% | +0.30 |
| 2.0 / −1.5 | 5 | 1408 | −0.04 | −0.01 | 50.3% | −0.48 |
| 2.0 / −1.5 | 10 | 1404 | +0.03 | +0.05 | 48.9% | +0.23 |
| 2.0 / −1.5 | 20 | 1396 | +0.07 | +0.12 | 47.9% | +0.26 |
| 2.0 / −2.0 | 5 | 1375 | −0.02 | +0.02 | 49.4% | −0.15 |
| 2.0 / −2.0 | 10 | 1371 | +0.01 | −0.01 | 50.0% | +0.04 |
| 2.0 / −2.0 | 20 | 1363 | +0.01 | +0.12 | 48.1% | +0.03 |

**20-session races, % [95% Wilson]**

| FX / K | n | Up first | Down first | Neither |
| --- | ---: | ---: | ---: | ---: |
| All days | 5,311 | 38.8 [37.5–40.1] | 39.8 [38.5–41.1] | 21.4 [20.4–22.6] |
| 1.0 / −1.5 · signal | 50 | 42.0 [29.4–55.8] | 54.0 [40.4–67.0] | 4.0 [1.1–13.5] |
| 1.0 / −1.5 · draw | 50 | 46.0 [33.0–59.6] | 44.0 [31.2–57.7] | 10.0 [4.3–21.4] |
| 1.0 / −1.5 · exact | — | 44.2 | 41.4 | 14.4 |
| 1.0 / −2.0 · signal | 39 | 35.9 [22.7–51.6] | 61.5 [45.9–75.1] | 2.6 [0.5–13.2] |
| 1.0 / −2.0 · draw | 39 | 41.0 [27.1–56.6] | 46.2 [31.6–61.4] | 12.8 [5.6–26.7] |
| 1.0 / −2.0 · exact | — | 44.1 | 40.8 | 15.1 |
| 1.5 / −1.5 · signal | 12 | 33.3 [13.8–60.9] | 66.7 [39.1–86.2] | 0.0 [0.0–24.2] |
| 1.5 / −1.5 · draw | 12 | 41.7 [19.3–68.0] | 25.0 [8.9–53.2] | 33.3 [13.8–60.9] |
| 1.5 / −1.5 · exact | — | 47.0 | 41.5 | 11.5 |
| 1.5 / −2.0 · signal | 10 | 30.0 [10.8–60.3] | 70.0 [39.7–89.2] | 0.0 [0.0–27.8] |
| 1.5 / −2.0 · draw | 10 | 30.0 [10.8–60.3] | 40.0 [16.8–68.7] | 30.0 [10.8–60.3] |
| 1.5 / −2.0 · exact | — | 47.5 | 41.1 | 11.4 |
| 2.0 / −1.5 · signal | 6 | 33.3 [9.7–70.0] | 66.7 [30.0–90.3] | 0.0 [0.0–39.0] |
| 2.0 / −1.5 · draw | 6 | 33.3 [9.7–70.0] | 50.0 [18.8–81.2] | 16.7 [3.0–56.4] |
| 2.0 / −1.5 · exact | — | 45.2 | 42.8 | 11.9 |
| 2.0 / −2.0 · signal | 5 | 40.0 [11.8–76.9] | 60.0 [23.1–88.2] | 0.0 [0.0–43.4] |
| 2.0 / −2.0 · draw | 5 | 40.0 [11.8–76.9] | 60.0 [23.1–88.2] | 0.0 [0.0–43.4] |
| 2.0 / −2.0 · exact | — | 46.6 | 42.5 | 10.9 |

</details>

<!-- /grid -->
