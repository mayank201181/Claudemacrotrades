# US equities, sterling and the euro

**The latest ES overnight window did not qualify.** The last qualifying window ended on [24 Nov 2026](divergence_paths.html#futures-2026-11-24).

[All dated overlays](divergence_paths.html) · [Phone preview](divergence_paths.png) · [Chart index](divergence_chart_map.csv)

Through 14 Dec 2026, 23:53 UTC. The screen requires equities at or below −1.50σ and both currencies at or above −0.25σ against USD. Each move uses the sample SD of the preceding 63 complete windows on its own clock. The numbers below are % (σ).

| Latest New York window | Equities | GBPUSD | EURUSD |
|---|---:|---:|---:|
| ES overnight · 14 Dec | −0.10 (−0.15) | −0.29 (−0.99) | −0.28 (−0.90) |
| ES US hours · 14 Dec | −1.44 (−1.48) | −0.29 (−1.42) | −0.12 (−0.61) |
| SPX daily · 14 Dec | −1.15 (−0.88) | −0.53 (−1.44) | −0.38 (−1.06) |
| CFD overnight · 14 Dec | −0.14 (−0.20) | −0.29 (−1.01) | −0.28 (−0.92) |

Yahoo’s ES front series moved +0.81% across a likely contract switch. The table uses ESZ26.CME for the entire night. The same-clock CFD moved −0.14%.

The closest miss with both currencies resilient in the past fortnight was [4 Dec 2026](divergence_paths.html#futures-2026-12-04). Equities moved −0.70% (−1.03σ), GBPUSD +0.11% and EURUSD +0.16%. It is excluded from the episode counts.

On the worst cash session of the past fortnight, [10 Dec 2026](divergence_paths.html#daily-2026-12-10), SPX moved −2.91%, GBPUSD −1.07% and EURUSD −1.19%. The largest SPX fall with both currencies flat or stronger came on [4 Dec 2026](divergence_paths.html#daily-2026-12-04) (−1.47%, +0.10%, +0.08% respectively).

## What followed

**Equities / GBPUSD / EURUSD** in %, measured from the end of each window. The latest qualifying ES overnight dates are shown first.

| End date | Window | Next session | Next 5 |
|---|---|---|---|
| [2026-11-24](divergence_paths.html#futures-2026-11-24) | −1.56 / +0.55 / +0.57 | −1.29 / −0.28 / −0.23 | +2.82 / −0.97 / −1.39 |
| [2026-11-20](divergence_paths.html#futures-2026-11-20) | −0.74 / +0.21 / +0.24 | +0.84 / −0.38 / −0.56 | +3.47 / −0.62 / −0.89 |
| [2025-11-14](divergence_paths.html#futures-2025-11-14) | −1.05 / +0.01 / +0.01 | +0.83 / +0.04 / −0.40 | −1.51 / −0.63 / −1.01 |
| [2025-11-07](divergence_paths.html#futures-2025-11-07) | −0.59 / +0.02 / +0.21 | +1.44 / +0.34 / +0.00 | −0.46 / +0.28 / +0.61 |
| [2025-05-23](divergence_paths.html#futures-2025-05-23) | −1.61 / +0.75 / +0.48 | +1.90 / +0.28 / +0.37 | +2.15 / −0.19 / +0.11 |

Medians cover complete triples. The last number in each group gives the count. Windows overlap.

| Sample · first complete window | Episodes | Next 5 · n | Next 20 · n |
|---|---:|---|---|
| ES overnight · 2024-10-24 | 14 | −0.96 / −0.19 / +0.11 · 13 | +2.68 / +1.36 / +1.50 · 6 |
| ES US hours · 2024-10-23 | 11 | +0.23 / +0.35 / +0.68 · 10 | +1.57 / +1.44 / +1.01 · 9 |
| SPX daily · 2003-08-08 | 152 | +0.34 / −0.25 / −0.09 · 152 | +1.29 / −0.26 / −0.42 · 151 |
| CFD overnight · 2013-08-28 | 49 | −0.04 / −0.29 / −0.04 · 48 | +1.06 / −0.09 / +0.37 · 46 |

All times New York. Overnight uses 18:00 to 09:00. US hours cover 09:00 to 16:00. Both require every aligned hour on all three legs. Daily uses SPX cash close and 17:00 spot FX on common dates. Yahoo supplies ES. Dukascopy’s USA500 CFD is separate. No samples are pooled.

[Full episodes and near misses](divergence_episodes.csv) include the next 1, 5, 10, 20 and 60 common observations. A dash indicates incomplete history, a gap over seven days or a suspected ES roll. The quarterly roll check flags discrepancies above 0.45 percentage point against the CFD. Unadjusted vendor fronts and same-clock CFD comparisons are separate columns. [Source and roll checks](../code/divergence.py).

**Longer ES comparisons.** 0 of 25 qualifying overnight or US-hours windows have a usable 60-observation futures move. The chart stops at the last verifiable observation. The cash index and CFD have different trading clocks and do not fill a missing ES continuation.
