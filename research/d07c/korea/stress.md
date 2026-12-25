# How much of the rebound was already in the drawdown?

**The six held trades beat the average of their five earlier matches on both entry clocks. The current drawdown has poor comparables.** On 16 December, the close before sale ten, the KOSPI was 22.48% below its 200-session average with 58.75% annualized 20-session realized volatility. None of the held signals combined that depth and volatility. Among 20 completed signals since 2005, only 28 October 2008 exceeded both.

![Lagged volatility and depth at each Korean signal, alongside next-close returns against state-matched controls.](../charts/korea_stress.png)

| Signal | Prior gap to 200d | Prior RV20 | Next-close net | Prior matches, mean | Outside matched ranges |
|---|---:|---:|---:|---:|---|
| Jan 2016 | −6.41% | 13.68% | +9.85% | +5.77% | None |
| Aug 2019 | −8.05% | 15.07% | +9.48% | +1.52% | None |
| Mar 2020 | −19.81% | 32.23% | +46.86% | +6.14% | Five-day move and both gaps |
| Oct 2023 | −3.52% | 14.21% | +4.79% | −0.31% | None |
| Nov 2024 | −6.84% | 18.19% | +5.14% | −0.43% | Five-day move |
| Apr 2025 | −2.09% | 36.77% | +25.50% | +3.31% | RV20 |
| **Dec 2026** | **−22.48%** | **58.75%** | **Open** | **+1.37%** | **All four variables** |

- **Historical association.** From the next close the six returns averaged +16.93% against +2.67% for their matched groups. At signal close the corresponding means were +15.76% and +2.80%. The two biggest rebounds, March 2020 and April 2025, both lacked good matches on at least one dimension.
- **Current limitation.** The five controls span 13.51–17.99% below the 200-day mean and 20.55–46.68% realized volatility. They all had a milder weekly fall and a larger gap below the 50-day mean. The stress is unusually persistent relative to the last week. Treat the control average as a poor guide to the magnitude of this rebound.
- **Design.** This [post hoc diagnostic](stress_design.md) uses only completed historic controls known by each signal date. Match the ranks of prior five-session return, 50- and 200-session trend gaps and 20-session realized volatility among weak-trend days short of sale ten. Exclude windows overlapping earlier tenth-sale exposures. Choose five non-overlapping windows within each group. Controls can recur across groups. Historical revisions and publication delays remain potential sources of error. These are descriptive comparisons of existing held trades and have no weight in the D07b grade.

[Pool and lagged state](stress_pool.csv.gz) · [Five dates per case](stress_matches.csv) · [Balance checks and returns](stress.csv) · [Pricing and source conventions](README.md)
