[D08 scan evidence](https://github.com/mayank201181/Claudemacrotrades/blob/590753c4ef3c796014085b8ae2d3c936c4069d47/research/d08/code/t18_carry.md) · [Frozen rule 1](../rules.md) · [All verdicts](../verdicts.md) · [Variant register](i2/variants.csv)

## 2. EM carry over the turn · B for the spot comparison

**Pass on the provisional basket.** Annual re-ranking earned a median +1.62 over the last seven turns. Applying 21 December’s weights retrospectively gave −0.78. No historical allocation matched today’s exactly. Amounts below are USD per 100 on each side before tie netting.

**The rank may be due today.** QuantLib’s Jakarta exchange calendar and the holidays package’s Indonesian government calendar both flag 24 December. The [joint calendar](../code/i2/clock.csv) puts the 16:00 London rank on **22 Dec**, entry on **23 Dec** and exit on 15 Jan 2027. Verify local FX hours, including Mumbai on 15 January. A different holiday calendar moves the clock. Re-rank on effective announced rates at cutoff. Skip the whole basket if any joint day or required firm leg is unverified.

| Local leg | Weight | USD pair, 21 Dec | Cut | Policy | Stamp · age | LF net / OI |
|---|---:|---:|---|---:|---|---:|
| BRL | +50% | 5.6416 | 16:45 NY | 13.75% | 15 Dec · 6d | +10.7% |
| MXN | -25% | 19.9490 | 16:59 NY | 6.25% | 17 Dec · 4d | +8.5% |
| ZAR | +50% | 17.7133 | 16:59 NY | 7.25% | 11 Dec · 10d | −4.1% |
| INR | -50% | 92.3600 | 14:49 NY | 6.00% | 04 Dec · 17d | — |
| IDR | -25% | 18,380.25 | 14:15 CET ECB | 6.25% | 16 Dec · 5d | — |

- Policy marks are stale by the days shown versus 21 December. The common US midpoint was 4.125% on 15 December, stale by 6 days. The CFTC report for 16 December, published 18 December and stale by 5 days, shows leveraged funds were long BRL and MXN and short ZAR. A BRL unwind into MXN strength hurts both sides. The futures data cover three legs and cannot establish NDF consensus.
- **Break-even.** At unchanged spot, flat ACT/365 policy rates imply +0.275 USD over 23 days, or 13.75 bp of gross for the full round trip. The fixed basket’s recent mean needs 0.48 USD of forward benefit just to offset spot. On historical re-ranked weights the holdout mean cost budget is 1.38 with zero points or 1.63 under static policy accrual. Offshore basis, residual-tenor marks and bid/offer are unknown. **Zero** complete one-month forward trades, including BRL, INR and IDR NDFs, qualify for net P&L.

| Window or basket | Wins/n · hit | Median | Mean | t | Shuffle p | Match p | Selection p |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fit 2005–18 | 13/14 · 93% | +1.59 | +1.98 | 4.75 | — | — | — |
| Holdout 2019–25 | 5/7 · 71% | +1.62 | +1.38 | 2.33 | 0.058 | 0.219 | 0.311 |
| All turns | 18/21 · 86% | +1.62 | +1.78 | 5.26 | 0.001 | 0.001 | 0.004 |
| Other months | 118/225 · 52% | +0.06 | +0.03 | 0.18 | — | — | — |
| By 8 Jan · holdout | 5/7 · 71% | +0.42 | +0.94 | 1.36 | 0.088 | 0.149 | 0.401 |
| Ex-BRL · holdout | 3/7 · 43% | −0.13 | +0.45 | 0.87 | 0.330 | 0.711 | 0.848 |
| Today fixed · holdout | 3/7 · 43% | −0.78 | −0.48 | -0.53 | 0.703 | 0.543 | 0.995 |
| Nine EM · holdout | 5/7 · 71% | +0.89 | +0.76 | 1.55 | 0.162 | 0.378 | 0.617 |
| Ex-BRL · all | 13/21 · 62% | +0.95 | +0.98 | 2.60 | 0.019 | 0.145 | 0.116 |
| Today fixed · all | 10/21 · 48% | −0.37 | +0.09 | 0.19 | 0.400 | 0.284 | 0.889 |
| Nine EM · all | 14/21 · 67% | +0.89 | +0.92 | 1.79 | 0.018 | 0.135 | 0.123 |
| 1998–2004 ex-IDR | 3/6 · 50% | −0.08 | −1.39 | -0.58 | 0.898 | 0.623 | 0.898 |

![Annual EM spot performance of the re-ranked basket and current weights](../charts/i2.png)

- **Earlier transfer.** [1998–2004](../code/i2/prior_ex_IDR.csv) keeps all seven market calendars and ranks only four currencies. No IDR policy rate is imputed. December 2001 lacks the 31 December marks. The 1998 turn lost 12.24 USD, including −9.21 from BRL. Only one earlier variant is available.
- **Concentration.** Adding KRW, PLN, HUF and CZK weakens the result. Excluding BRL on the original calendar flips the recent median, though the [D08 marks](../code/i2/scan_comparison.csv) give +0.27 ex-BRL. The new calendar changes 6 entries and 1 exit versus D08. All allocations agree. The original five’s recent median was +1.61 on D08 marks.
- **Risk.** Five-currency worst joint-session loss −3.15 on 09 Jan 2009. Worst cumulative mark −2.18 on 04 Jan 2023. Both omit intraday risk. Removing the best turn leaves +1.63 mean. Median for the 2000s, 2010s and 2020s was +0.45, +1.67, +1.75. After a positive versus nonpositive five-session move it was +0.75 versus +1.63. Above both 50/200 means, mixed and below both gave +0.75, +1.72 and +1.62.
- **What survives.** The original scan saw the holdout. The full mean beats the other-month mean by 1.75 USD. Matching on entry weekday, month and prior basket trend leaves 15–27 controls per turn. 79% of shifted matched windows share days with a turn. [Removing all shared returns](../code/i2/support.csv) still leaves a match for 21/21 individually, but only 17/21 simultaneously. Requiring disjoint signals too reduces that to 8/21. The tail fails the matched and selection tests. Reselecting among 13 variants cannot undo the wider D08 search. A needs independent replication after actual forwards and fees, including a less BRL-dependent result.
- **Evidence and gaps.** [Prior studies](../prior_research.csv) document carry crash risk, segmented NDF prices and prefunding. None establishes this calendar premium. BIS daily USD spot and effective rates approximate the London cut. IDR policy begins 5 July 2005, leaving no earlier five-leg December. Of 231 other windows, three lack a verifiable cutoff rank and three signal before the previous position clears. November 2026 uses an Indian observation 31 days old.

[Events and skipped controls](../code/i2/events.csv) · [Nine EM](../code/i2/transfer.csv) · [Cuts](../code/i2/stats.csv) · [Nulls](../code/i2/variants.csv) · [Dated sources](../code/i2/sources.csv) · [Methods](../code/i2/README.md)

**Sources wanted** — simultaneous London bids and offers at entry and for the same delivery at exit, daily marks, fees, archived announcement times and local FX business-day notices. NBER 14082 and 14473 PDFs returned HTTP 403. The public abstracts were available. The 2–3 February 1999 FOMC minutes also returned 403.
