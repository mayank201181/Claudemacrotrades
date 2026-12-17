# C09 | What could break the inference

The three US lifts survive each single recession deletion and a 30-day delay. Counting additional opportunities within an episode roughly halves the SPX and DXY lifts. Most PMI hits depend on a historical publication convention. The [original scan replay](primary.csv) remains the test of selection.

## US episode checks

Lift is the hit rate less matched coverage, in percentage points. These diagnostics change one convention at a time and cannot select a replacement lead.

| Lead | All events | First in chain | Last in chain | Any hit | +1 day | +7 days | +30 days |
|---|---:|---:|---:|---:|---:|---:|---:|
| L1 | +20.9 | +20.9 | +20.9 | +20.9 | +17.6 | +17.0 | +18.6 |
| L2 | +17.9 | +25.3 | +17.8 | +11.2 | +25.3 | +24.9 | +23.9 |
| L3 | +17.8 | +29.8 | +24.4 | +14.7 | +29.6 | +29.4 | +28.6 |

Each chain connects all adjacent eligible dates within 270 days. The frozen first-date rule avoids extra chances. For the permissive any-hit check, the control gets the same number of chances in each original month and phase. The within-stratum chance of no hit is the exact without-replacement probability. Multiply across strata, then average the complement across chains. This preserves multiplicity of opportunities but cannot mimic their spacing. Last-date and unclustered counts are counterfactuals only.

| Lead | Events → episodes | Hits on first | Rescued later | Extra uses before grouping | Weakest leave-one-out lift | Matched sets with close dates | Matched sets reusing a release |
|---|---:|---:|---:|---:|---|---:|---:|
| L1 | 27 → 27 | 22 | 0 | 0 | +19.4 pp omitting 1985-09-30 | 998 | 771 |
| L2 | 42 → 20 | 16 | 0 | 8 | +23.4 pp omitting 2019-01-15 | 995 | 691 |
| L3 | 29 → 16 | 13 | 0 | 4 | +27.7 pp omitting 1988-07-15 | 969 | 447 |

Later events rescue no misses. Giving controls the same additional chances raises the SPX and DXY baselines. The last two columns count 1,000 freshly drawn matched sets per lead. A close pair is ≤270 days apart. A repeated release is the same latest qualifying publication for multiple controls. Actual anchors never reuse one. The conditional placebo allows timing patterns excluded by the case rule.

The clock stress moves all assessment dates, even neutral ones, and rebuilds eligible events and controls at the unchanged prior-day phase. The full seven-print direction, timestamp and strict-eligibility replay agrees with every original US ledger row.

* **PMI → IP trough.** 18 of 22 hits use a historical PMI prefix with an assumed publication lag. Their real-time release dates are unverified. The IP trough itself is recognised a median 170 days after its dated centre. This delay concerns the target, independently of the PMI lag.
* **2s10s → SPX stabilisation.** The trigger uses the monthly spread at month-end plus seven calendar days by convention. The recovery is recognised at its closing print.
* **IP → DXY peak.** Initial monthly G.17 changes compound to a growth measure. A single vintage could give a different path. The DXY history includes an early reconstruction. Peak recognition lags the extreme by a median 8 days.

## Single-cycle concentration

| Lead | GFC only | Pandemic only | Both only | Excluding both | Excluding all recessions | Weakest single-recession omission |
|---|---|---|---|---|---|---|
| L1 | No cases | 1/1, +53.8 pp | 1/1, +53.8 pp | 21/26, +20.5 pp | 15/18, +19.0 pp | 1981-07, 21/26, +19.4 pp |
| L2 | 1/1, +59.2 pp | 1/1, +48.9 pp | 2/2, +54.0 pp | 14/18, +22.4 pp | 9/13, +17.5 pp | 2001-03, 14/18, +22.4 pp |
| L3 | 1/1, +48.8 pp | No cases | 1/1, +48.8 pp | 12/15, +27.9 pp | 9/10, +29.3 pp | 2001-03, 12/15, +26.5 pp |

**The GFC hit for SPX predates 2008.** The six stabilisations from 6 December 2007 to 18 March 2009 form one chain. The first qualifies on a curve turn dated 7 April 2007. Only one of the four 2008 dates qualifies individually. The two 2008 DXY peaks both use the same turn. The IP calendar has no trough in the GFC exposure window and the DXY calendar no peak in the pandemic window. Those cells supply no evidence.

The [NBER chronology](https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions) is used only after the fact. A component is exposed if any member's 270-day lookback through the event intersects the contraction from the start of the peak month through the trough month. A deletion takes out the whole component and all control dates with such exposure, then rematches. Crisis-only cases retain full-history matched pools. These checks use December 2007 through June 2009 and February through April 2020. Separate counts for exposure to calendar 2008 and 2020, anchors dated in those years, individual events and the full set of omissions are in [the audit table](redteam.csv). A single-episode omission leaves the candidate pool fixed. The deletions describe dependence on a shock. They cannot establish causality.

## Why the stepdown p can be smaller than the placebo p

| Lead | Centred / matched SE (pp) | Error skew | Matched p | Of which ties | Marginal replay p | RW as frozen | RW replay | RW unit SD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| L1 | 7.18 / 8.74 | -0.24 | 0.01220 | 0.00899 | 0.00064 | 0.00250 | 0.00124 | 0.00910 |
| L2 | 9.40 / 10.88 | -0.29 | 0.01566 | 0.01181 | 0.00082 | 0.00250 | 0.00124 | 0.00910 |
| L3 | 9.12 / 12.16 | -0.35 | 0.01228 | 0.00991 | 0.00006 | 0.00250 | 0.00082 | 0.00910 |

The two tests have different reference distributions. Independent combinatorial counts reproduce the exact matched p, including substantial probability at exactly the observed hit count. With about four hits in five, a miss leaves a large negative residual. The centred block errors are narrower than the matched law and have a short upper tail. The SE floor divides both the observed score and each resampled error by the same constant. It cancels in each marginal comparison and affects the relative weighting in the joint maximum.

Replay uses 50,000 fresh common draws of 270-day blocks and the frozen stepdown algorithm. RW unit SD holds the observed statistic fixed and divides the centred bootstrap numerator by its own theoretical SD, allowing the errors to reach unit variance. This stress raises the adjusted p-values. It leaves skew and discreteness unresolved. Monte Carlo differences are material when only a few of 2,000 frozen draws reach the observed score.

### Marginal false positives under the matched null

| Lead | Block at 1% | Exact at 1% | Block at 10% | Exact at 10% |
|---|---:|---:|---:|---:|
| L1 | 2.67% | 0.32% | 9.02% | 8.96% |
| L2 | 2.82% | 0.39% | 12.04% | 4.84% |
| L3 | 3.48% | 0.24% | 12.23% | 4.46% |

For each lead, keep the actual episode dates and stratum counts fixed. Draw 20,000 synthetic hit vectors without replacement inside each stratum, centre each vector against its own mean excess hit rate, and apply the first 2,000 replay weights. Block columns show the share of marginal tests below each nominal threshold. Exact columns sum the probability of counts with exact matched p below threshold. The experiment tests marginal calibration under the specified placebo law. It cannot estimate joint familywise size or resolve serial dependence. All alternatives here are diagnostics and leave the frozen tests and grades unchanged.
