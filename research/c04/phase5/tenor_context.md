# How sensitive are the historical comparisons to lookback?

**The sign of the 20-session median changes with the comparison.** At 120 sessions the median was [+7.44%](../phase1/wide/paths_O_T.html#SPX/120/vol/0) for the volatility-adjusted SPX path, [−4.58%](../phase1/wide/paths_O_T.html#SPX/120/shape/0) for SPX shape and [−0.31%](../phase1/wide/paths_A_F.html#BASKET/120/vol/0) for the SPX leg of the volatility-adjusted basket.

Across 110–130 sessions, the +20 median was positive at **21/21** lengths for SPX volatility and **0/21** for shape. Those 21 lengths used only 4 distinct sets of five historical endpoints for volatility and 5 for shape. A long run of one colour can come from the same few dates.

[Browse all lookbacks](tenor_context.html) · [Every median and dated chart link](tenor_context.csv.gz) · [Selection rules](../phase1/method.md)

Cutoff 14 Dec 2026 at 23:53 UTC. For each method and lookback, all four percentage medians use the same five histories. Counts describe how the lookup changes as its length changes. They carry no probability interpretation.

![Signs of SPX medians across the full range and near 120 sessions](tenor_context.png)

## The 120-session comparison

Open any method for the five dated paths. The last column identifies the historical match producing the +20 median. Exact ties show the first ranked date.

| Selection | Method | +5 | +10 | +20 | +60 | +20 median date |
|---|---|---:|---:|---:|---:|---|
| SPX | [Volatility](../phase1/wide/paths_O_T.html#SPX/120/vol/0) | +2.33% | +4.88% | +7.44% | +7.68% | 2025-04-10 |
| SPX | [Shape](../phase1/wide/paths_O_T.html#SPX/120/shape/0) | +0.28% | −0.89% | −4.58% | +2.73% | 1990-09-17 |
| SPX | [DTW](../phase1/wide/paths_O_T.html#SPX/120/dtw/0) | −0.64% | +4.88% | +7.44% | +5.41% | 2025-04-10 |
| Basket SPX | [Volatility](../phase1/wide/paths_A_F.html#BASKET/120/vol/0) | +0.35% | +2.83% | −0.31% | −1.51% | 2012-05-25 |
| Basket SPX | [Shape](../phase1/wide/paths_A_F.html#BASKET/120/shape/0) | +3.09% | +2.68% | +6.89% | +5.41% | 2012-06-05 |
| Basket SPX | [DTW](../phase1/wide/paths_A_F.html#BASKET/120/dtw/0) | +0.99% | +2.83% | −0.31% | −1.51% | 2012-05-25 |

- **SPX** uses 2026-06-24 through 2026-12-14. Volatility and DTW share 3 of five endpoints. The same 2025-04-10 path supplies both +20 medians.
- **Basket SPX** uses 2026-06-22 through 2026-12-14. Volatility and DTW share 4 of five endpoints. The same 2012-05-25 path supplies both +20 medians.

The basket selects dates jointly using SPX, DXY, the US 10-year yield, Brent, gold and VIX. Only dates common to all six enter either the search or the subsequent SPX move. The basket also has less history. Comparing it with standalone SPX changes the clock and available history as well as the inputs.

## Every lookback from 110 to 130 sessions

Each horizon column counts positive medians out of 21 lengths. Parentheses count exact zeros. The range links open the first lookback at each extreme. Sets ignore rank order.

| Selection | Method | +5 | +10 | +20 | +60 | +20 range | Sets |
|---|---|---:|---:|---:|---:|---|---:|
| SPX | [Volatility](../phase1/wide/paths_O_T.html#SPX/120/vol/0) | 21 | 21 | 21 | 21 | [+4.23%](../phase1/wide/paths_O_T.html#SPX/112/vol/0) to [+7.44%](../phase1/wide/paths_O_T.html#SPX/114/vol/0) | 4 |
| SPX | [Shape](../phase1/wide/paths_O_T.html#SPX/120/shape/0) | 21 | 11 | 0 | 21 | [−4.58%](../phase1/wide/paths_O_T.html#SPX/110/shape/0) to [−1.79%](../phase1/wide/paths_O_T.html#SPX/116/shape/0) | 5 |
| SPX | [DTW](../phase1/wide/paths_O_T.html#SPX/120/dtw/0) | 3 | 21 | 20 | 21 | [−0.56%](../phase1/wide/paths_O_T.html#SPX/130/dtw/0) to [+7.44%](../phase1/wide/paths_O_T.html#SPX/119/dtw/0) | 11 |
| Basket SPX | [Volatility](../phase1/wide/paths_A_F.html#BASKET/120/vol/0) | 21 | 21 | 6 | 0 | [−0.31%](../phase1/wide/paths_A_F.html#BASKET/110/vol/0) to [+1.79%](../phase1/wide/paths_A_F.html#BASKET/127/vol/0) | 4 |
| Basket SPX | [Shape](../phase1/wide/paths_A_F.html#BASKET/120/shape/0) | 21 | 21 | 21 | 21 | [+4.31%](../phase1/wide/paths_A_F.html#BASKET/110/shape/0) to [+6.89%](../phase1/wide/paths_A_F.html#BASKET/111/shape/0) | 9 |
| Basket SPX | [DTW](../phase1/wide/paths_A_F.html#BASKET/120/dtw/0) | 21 | 21 | 6 | 4 | [−0.31%](../phase1/wide/paths_A_F.html#BASKET/114/dtw/0) to [+3.80%](../phase1/wide/paths_A_F.html#BASKET/110/dtw/0) | 5 |
| Nasdaq 100 | [Volatility](../phase1/wide/paths_G_N.html#NDX/120/vol/0) | 17 | 21 | 14 | 21 | [−3.44%](../phase1/wide/paths_G_N.html#NDX/111/vol/0) to [+5.72%](../phase1/wide/paths_G_N.html#NDX/110/vol/0) | 6 |
| Nasdaq 100 | [Shape](../phase1/wide/paths_G_N.html#NDX/120/shape/0) | 9 | 13 | 1 | 21 | [−4.75%](../phase1/wide/paths_G_N.html#NDX/123/shape/0) to [+1.40%](../phase1/wide/paths_G_N.html#NDX/122/shape/0) | 10 |
| Nasdaq 100 | [DTW](../phase1/wide/paths_G_N.html#NDX/120/dtw/0) | 18 | 18 | 10 | 21 | [−4.18%](../phase1/wide/paths_G_N.html#NDX/120/dtw/0) to [+8.81%](../phase1/wide/paths_G_N.html#NDX/121/dtw/0) | 9 |
| PHLX Semiconductor | [Volatility](../phase1/wide/paths_O_T.html#SOX/120/vol/0) | 0 | 4 | 0 | 21 | [−4.08%](../phase1/wide/paths_O_T.html#SOX/111/vol/0) to [−1.46%](../phase1/wide/paths_O_T.html#SOX/110/vol/0) | 9 |
| PHLX Semiconductor | [Shape](../phase1/wide/paths_O_T.html#SOX/120/shape/0) | 0 | 15 | 1 | 21 | [−4.08%](../phase1/wide/paths_O_T.html#SOX/110/shape/0) to [+0.44%](../phase1/wide/paths_O_T.html#SOX/121/shape/0) | 14 |
| PHLX Semiconductor | [DTW](../phase1/wide/paths_O_T.html#SOX/120/dtw/0) | 0 | 0 | 0 | 21 | [−4.86%](../phase1/wide/paths_O_T.html#SOX/120/dtw/0) to [−1.43%](../phase1/wide/paths_O_T.html#SOX/115/dtw/0) | 13 |
| Hang Seng | [Volatility](../phase1/wide/paths_G_N.html#HSI/120/vol/0) | 0 | 0 | 6 | 11 | [−4.93%](../phase1/wide/paths_G_N.html#HSI/110/vol/0) to [+1.48%](../phase1/wide/paths_G_N.html#HSI/120/vol/0) | 8 |
| Hang Seng | [Shape](../phase1/wide/paths_G_N.html#HSI/120/shape/0) | 4 | 0 | 6 | 16 | [−4.93%](../phase1/wide/paths_G_N.html#HSI/126/shape/0) to [+4.07%](../phase1/wide/paths_G_N.html#HSI/110/shape/0) | 16 |
| Hang Seng | [DTW](../phase1/wide/paths_G_N.html#HSI/120/dtw/0) | 0 | 0 | 10 | 20 | [−8.73%](../phase1/wide/paths_G_N.html#HSI/110/dtw/0) to [+1.48%](../phase1/wide/paths_G_N.html#HSI/117/dtw/0) | 12 |
| Nikkei 225 | [Volatility](../phase1/wide/paths_G_N.html#NKY/120/vol/0) | 12 | 19 | 21 | 21 | [+0.63%](../phase1/wide/paths_G_N.html#NKY/115/vol/0) to [+7.54%](../phase1/wide/paths_G_N.html#NKY/125/vol/0) | 7 |
| Nikkei 225 | [Shape](../phase1/wide/paths_G_N.html#NKY/120/shape/0) | 10 | 6 | 21 | 6 | [+2.32%](../phase1/wide/paths_G_N.html#NKY/114/shape/0) to [+7.04%](../phase1/wide/paths_G_N.html#NKY/125/shape/0) | 12 |
| Nikkei 225 | [DTW](../phase1/wide/paths_G_N.html#NKY/120/dtw/0) | 1 | 15 | 21 | 21 | [+4.10%](../phase1/wide/paths_G_N.html#NKY/114/dtw/0) to [+5.67%](../phase1/wide/paths_G_N.html#NKY/119/dtw/0) | 12 |

## From one week to three trading years

The first two links on each row show the shortest and longest lookbacks in the band. Each horizon counts positive medians among the complete groups in N. Parentheses count exact zeros. Subtract both counts from N for negatives. The last column counts distinct historical dates across all five ranks. Dates close together can still describe one episode.

### SPX

| Sessions | Method | N | +5 | +10 | +20 | +60 | +20 range | Dates |
|---|---|---:|---:|---:|---:|---:|---|---:|
| [5](../phase1/wide/paths_O_T.html#SPX/5/vol/0)–[19](../phase1/wide/paths_O_T.html#SPX/19/vol/0) | Volatility | 15 | 9 | 6 (1) | 4 (1) | 8 | [−2.20%](../phase1/wide/paths_O_T.html#SPX/5/vol/0) to [+1.20%](../phase1/wide/paths_O_T.html#SPX/6/vol/0) | 35 |
| [5](../phase1/wide/paths_O_T.html#SPX/5/shape/0)–[19](../phase1/wide/paths_O_T.html#SPX/19/shape/0) | Shape | 15 | 11 | 11 | 5 | 11 | [−2.57%](../phase1/wide/paths_O_T.html#SPX/16/shape/0) to [+2.88%](../phase1/wide/paths_O_T.html#SPX/15/shape/0) | 39 |
| [5](../phase1/wide/paths_O_T.html#SPX/5/dtw/0)–[19](../phase1/wide/paths_O_T.html#SPX/19/dtw/0) | DTW | 15 | 12 | 9 | 9 | 14 | [−1.79%](../phase1/wide/paths_O_T.html#SPX/12/dtw/0) to [+5.76%](../phase1/wide/paths_O_T.html#SPX/19/dtw/0) | 36 |
| [20](../phase1/wide/paths_O_T.html#SPX/20/vol/0)–[59](../phase1/wide/paths_O_T.html#SPX/59/vol/0) | Volatility | 40 | 30 | 25 | 33 | 27 | [−4.04%](../phase1/wide/paths_O_T.html#SPX/56/vol/0) to [+6.07%](../phase1/wide/paths_O_T.html#SPX/22/vol/0) | 41 |
| [20](../phase1/wide/paths_O_T.html#SPX/20/shape/0)–[59](../phase1/wide/paths_O_T.html#SPX/59/shape/0) | Shape | 40 | 31 | 27 | 29 | 40 | [−2.97%](../phase1/wide/paths_O_T.html#SPX/47/shape/0) to [+5.29%](../phase1/wide/paths_O_T.html#SPX/21/shape/0) | 29 |
| [20](../phase1/wide/paths_O_T.html#SPX/20/dtw/0)–[59](../phase1/wide/paths_O_T.html#SPX/59/dtw/0) | DTW | 40 | 26 | 33 | 21 | 32 | [−3.10%](../phase1/wide/paths_O_T.html#SPX/54/dtw/0) to [+6.61%](../phase1/wide/paths_O_T.html#SPX/24/dtw/0) | 49 |
| [60](../phase1/wide/paths_O_T.html#SPX/60/vol/0)–[119](../phase1/wide/paths_O_T.html#SPX/119/vol/0) | Volatility | 60 | 60 | 60 | 57 | 60 | [−1.03%](../phase1/wide/paths_O_T.html#SPX/60/vol/0) to [+9.08%](../phase1/wide/paths_O_T.html#SPX/96/vol/0) | 16 |
| [60](../phase1/wide/paths_O_T.html#SPX/60/shape/0)–[119](../phase1/wide/paths_O_T.html#SPX/119/shape/0) | Shape | 60 | 54 | 46 | 14 | 60 | [−4.58%](../phase1/wide/paths_O_T.html#SPX/104/shape/0) to [+4.72%](../phase1/wide/paths_O_T.html#SPX/60/shape/0) | 22 |
| [60](../phase1/wide/paths_O_T.html#SPX/60/dtw/0)–[119](../phase1/wide/paths_O_T.html#SPX/119/dtw/0) | DTW | 60 | 50 | 44 | 40 | 60 | [−3.10%](../phase1/wide/paths_O_T.html#SPX/65/dtw/0) to [+7.44%](../phase1/wide/paths_O_T.html#SPX/119/dtw/0) | 26 |
| [120](../phase1/wide/paths_O_T.html#SPX/120/vol/0)–[249](../phase1/wide/paths_O_T.html#SPX/249/vol/0) | Volatility | 130 | 57 (16) | 130 | 130 | 130 | [+0.74%](../phase1/wide/paths_O_T.html#SPX/173/vol/0) to [+9.08%](../phase1/wide/paths_O_T.html#SPX/182/vol/0) | 21 |
| [120](../phase1/wide/paths_O_T.html#SPX/120/shape/0)–[249](../phase1/wide/paths_O_T.html#SPX/249/shape/0) | Shape | 130 | 130 | 121 | 82 (1) | 130 | [−4.58%](../phase1/wide/paths_O_T.html#SPX/120/shape/0) to [+4.18%](../phase1/wide/paths_O_T.html#SPX/208/shape/0) | 42 |
| [120](../phase1/wide/paths_O_T.html#SPX/120/dtw/0)–[249](../phase1/wide/paths_O_T.html#SPX/249/dtw/0) | DTW | 130 | 1 (42) | 130 | 129 | 120 | [−0.56%](../phase1/wide/paths_O_T.html#SPX/130/dtw/0) to [+9.08%](../phase1/wide/paths_O_T.html#SPX/177/dtw/0) | 28 |
| [250](../phase1/wide/paths_O_T.html#SPX/250/vol/0)–[504](../phase1/wide/paths_O_T.html#SPX/504/vol/0) | Volatility | 255 | 27 | 197 | 215 | 220 | [−0.86%](../phase1/wide/paths_O_T.html#SPX/394/vol/0) to [+6.75%](../phase1/wide/paths_O_T.html#SPX/250/vol/0) | 28 |
| [250](../phase1/wide/paths_O_T.html#SPX/250/shape/0)–[504](../phase1/wide/paths_O_T.html#SPX/504/shape/0) | Shape | 255 | 250 | 182 | 213 | 255 | [−1.88%](../phase1/wide/paths_O_T.html#SPX/446/shape/0) to [+3.33%](../phase1/wide/paths_O_T.html#SPX/267/shape/0) | 54 |
| [250](../phase1/wide/paths_O_T.html#SPX/250/dtw/0)–[504](../phase1/wide/paths_O_T.html#SPX/504/dtw/0) | DTW | 255 | 83 | 249 | 255 | 233 | [+2.36%](../phase1/wide/paths_O_T.html#SPX/459/dtw/0) to [+6.75%](../phase1/wide/paths_O_T.html#SPX/250/dtw/0) | 25 |
| [505](../phase1/wide/paths_O_T.html#SPX/505/vol/0)–[756](../phase1/wide/paths_O_T.html#SPX/756/vol/0) | Volatility | 252 | 110 | 243 | 110 | 252 | [−0.86%](../phase1/wide/paths_O_T.html#SPX/585/vol/0) to [+4.86%](../phase1/wide/paths_O_T.html#SPX/505/vol/0) | 16 |
| [505](../phase1/wide/paths_O_T.html#SPX/505/shape/0)–[756](../phase1/wide/paths_O_T.html#SPX/756/shape/0) | Shape | 252 | 204 | 179 | 141 | 252 | [−1.88%](../phase1/wide/paths_O_T.html#SPX/571/shape/0) to [+3.33%](../phase1/wide/paths_O_T.html#SPX/602/shape/0) | 39 |
| [505](../phase1/wide/paths_O_T.html#SPX/505/dtw/0)–[756](../phase1/wide/paths_O_T.html#SPX/756/dtw/0) | DTW | 252 | 111 | 252 | 145 | 252 | [−0.86%](../phase1/wide/paths_O_T.html#SPX/605/dtw/0) to [+2.36%](../phase1/wide/paths_O_T.html#SPX/505/dtw/0) | 13 |

### Basket SPX

| Sessions | Method | N | +5 | +10 | +20 | +60 | +20 range | Dates |
|---|---|---:|---:|---:|---:|---:|---|---:|
| [5](../phase1/wide/paths_A_F.html#BASKET/5/vol/0)–[19](../phase1/wide/paths_A_F.html#BASKET/19/vol/0) | Volatility | 15 | 9 | 10 | 7 | 13 | [−2.75%](../phase1/wide/paths_A_F.html#BASKET/6/vol/0) to [+6.31%](../phase1/wide/paths_A_F.html#BASKET/11/vol/0) | 27 |
| [5](../phase1/wide/paths_A_F.html#BASKET/5/shape/0)–[19](../phase1/wide/paths_A_F.html#BASKET/19/shape/0) | Shape | 15 | 7 | 11 | 12 | 13 | [−4.07%](../phase1/wide/paths_A_F.html#BASKET/8/shape/0) to [+6.31%](../phase1/wide/paths_A_F.html#BASKET/18/shape/0) | 38 |
| [5](../phase1/wide/paths_A_F.html#BASKET/5/dtw/0)–[19](../phase1/wide/paths_A_F.html#BASKET/19/dtw/0) | DTW | 15 | 15 | 15 | 9 | 13 | [−2.21%](../phase1/wide/paths_A_F.html#BASKET/18/dtw/0) to [+6.74%](../phase1/wide/paths_A_F.html#BASKET/5/dtw/0) | 23 |
| [20](../phase1/wide/paths_A_F.html#BASKET/20/vol/0)–[59](../phase1/wide/paths_A_F.html#BASKET/59/vol/0) | Volatility | 40 | 32 | 31 | 38 | 40 | [−2.21%](../phase1/wide/paths_A_F.html#BASKET/20/vol/0) to [+6.97%](../phase1/wide/paths_A_F.html#BASKET/33/vol/0) | 21 |
| [20](../phase1/wide/paths_A_F.html#BASKET/20/shape/0)–[59](../phase1/wide/paths_A_F.html#BASKET/59/shape/0) | Shape | 40 | 38 | 38 | 34 | 24 | [−0.54%](../phase1/wide/paths_A_F.html#BASKET/23/shape/0) to [+6.31%](../phase1/wide/paths_A_F.html#BASKET/21/shape/0) | 33 |
| [20](../phase1/wide/paths_A_F.html#BASKET/20/dtw/0)–[59](../phase1/wide/paths_A_F.html#BASKET/59/dtw/0) | DTW | 40 | 35 | 36 | 37 | 40 | [−1.66%](../phase1/wide/paths_A_F.html#BASKET/20/dtw/0) to [+4.57%](../phase1/wide/paths_A_F.html#BASKET/39/dtw/0) | 21 |
| [60](../phase1/wide/paths_A_F.html#BASKET/60/vol/0)–[119](../phase1/wide/paths_A_F.html#BASKET/119/vol/0) | Volatility | 60 | 60 | 60 | 52 | 46 | [−0.31%](../phase1/wide/paths_A_F.html#BASKET/110/vol/0) to [+4.57%](../phase1/wide/paths_A_F.html#BASKET/60/vol/0) | 13 |
| [60](../phase1/wide/paths_A_F.html#BASKET/60/shape/0)–[119](../phase1/wide/paths_A_F.html#BASKET/119/shape/0) | Shape | 60 | 60 | 60 | 60 | 59 | [+1.43%](../phase1/wide/paths_A_F.html#BASKET/67/shape/0) to [+6.89%](../phase1/wide/paths_A_F.html#BASKET/75/shape/0) | 27 |
| [60](../phase1/wide/paths_A_F.html#BASKET/60/dtw/0)–[119](../phase1/wide/paths_A_F.html#BASKET/119/dtw/0) | DTW | 60 | 54 | 58 | 52 | 54 | [−0.31%](../phase1/wide/paths_A_F.html#BASKET/114/dtw/0) to [+4.57%](../phase1/wide/paths_A_F.html#BASKET/60/dtw/0) | 14 |
| [120](../phase1/wide/paths_A_F.html#BASKET/120/vol/0)–[249](../phase1/wide/paths_A_F.html#BASKET/249/vol/0) | Volatility | 130 | 124 | 120 | 50 | 0 | [−5.23%](../phase1/wide/paths_A_F.html#BASKET/162/vol/0) to [+3.04%](../phase1/wide/paths_A_F.html#BASKET/223/vol/0) | 25 |
| [120](../phase1/wide/paths_A_F.html#BASKET/120/shape/0)–[249](../phase1/wide/paths_A_F.html#BASKET/249/shape/0) | Shape | 130 | 58 | 48 | 117 | 130 | [−6.60%](../phase1/wide/paths_A_F.html#BASKET/142/shape/0) to [+6.89%](../phase1/wide/paths_A_F.html#BASKET/120/shape/0) | 57 |
| [120](../phase1/wide/paths_A_F.html#BASKET/120/dtw/0)–[249](../phase1/wide/paths_A_F.html#BASKET/249/dtw/0) | DTW | 130 | 130 | 111 | 41 | 4 | [−5.23%](../phase1/wide/paths_A_F.html#BASKET/159/dtw/0) to [+3.04%](../phase1/wide/paths_A_F.html#BASKET/224/dtw/0) | 23 |
| [250](../phase1/wide/paths_A_F.html#BASKET/250/vol/0)–[504](../phase1/wide/paths_A_F.html#BASKET/504/vol/0) | Volatility | 255 | 255 | 255 | 247 | 77 | [−1.59%](../phase1/wide/paths_A_F.html#BASKET/436/vol/0) to [+2.84%](../phase1/wide/paths_A_F.html#BASKET/476/vol/0) | 19 |
| [250](../phase1/wide/paths_A_F.html#BASKET/250/shape/0)–[504](../phase1/wide/paths_A_F.html#BASKET/504/shape/0) | Shape | 255 | 74 | 136 | 90 | 205 | [−2.53%](../phase1/wide/paths_A_F.html#BASKET/493/shape/0) to [+3.04%](../phase1/wide/paths_A_F.html#BASKET/254/shape/0) | 105 |
| [250](../phase1/wide/paths_A_F.html#BASKET/250/dtw/0)–[504](../phase1/wide/paths_A_F.html#BASKET/504/dtw/0) | DTW | 255 | 255 | 255 | 250 | 79 | [−1.59%](../phase1/wide/paths_A_F.html#BASKET/436/dtw/0) to [+2.84%](../phase1/wide/paths_A_F.html#BASKET/476/dtw/0) | 18 |
| [505](../phase1/wide/paths_A_F.html#BASKET/505/vol/0)–[756](../phase1/wide/paths_A_F.html#BASKET/756/vol/0) | Volatility | 252 | 246 | 252 | 138 | 185 | [−2.00%](../phase1/wide/paths_A_F.html#BASKET/656/vol/0) to [+2.84%](../phase1/wide/paths_A_F.html#BASKET/511/vol/0) | 22 |
| [505](../phase1/wide/paths_A_F.html#BASKET/505/shape/0)–[756](../phase1/wide/paths_A_F.html#BASKET/756/shape/0) | Shape | 252 | 0 | 0 | 0 | 45 | [−2.77%](../phase1/wide/paths_A_F.html#BASKET/703/shape/0) to [−1.78%](../phase1/wide/paths_A_F.html#BASKET/616/shape/0) | 22 |
| [505](../phase1/wide/paths_A_F.html#BASKET/505/dtw/0)–[756](../phase1/wide/paths_A_F.html#BASKET/756/dtw/0) | DTW | 252 | 249 | 252 | 139 | 152 | [−1.52%](../phase1/wide/paths_A_F.html#BASKET/635/dtw/0) to [+2.84%](../phase1/wide/paths_A_F.html#BASKET/509/dtw/0) | 20 |

## Reading the files

Volatility keeps the size of each swing relative to daily volatility. Shape uses correlation, which ranks matches identically to Euclidean distance on standardised paths. Dynamic time warping (DTW) allows a limited timing shift. No two method counts are combined.

The [browser](tenor_context.html) shows each band and all four horizons for every market. Keep the original folder layout when downloading the HTML files. The dated overlays are in [A–F](../phase1/wide/paths_A_F.html), [G–N](../phase1/wide/paths_G_N.html) and [O–T](../phase1/wide/paths_O_T.html). Each link selects a symbol, lookback, method and leg.

The [CSV](tenor_context.csv.gz) has 13,536 groups with five matches each. It includes rank-ordered match dates, the number of dates shared with the previous length, each median and its match date, and a direct overlay link relative to this folder. Signs use unrounded historical moves. The builder checks every date and move against the chart books and reconciles signs, ranges and distinct dates to the [all-length summary](../phase1/wide/sensitivity.csv).
