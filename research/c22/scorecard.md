# C22 · Survey scorecard

**No reference clears both tests.** This appendix accounts for every frozen rule, including those that failed. [Return to verdict](verdict.md).

All fractions are correct calls over calls, retaining exact prints in the denominator. Big shows right and wrong counts for errors of at least one past survey SD. MAE is the poll error followed by the adjusted error over every eligible release, in percentage points. Δ is poll MAE less adjusted MAE. Positive values favour the rule. Exclusion reruns training and scoring. Bold marks the designated reference. The second table gives the split results and reasons for withholding each signal.

A needs positive Δ in both halves and q ≤ 0.10. B clears one. C is descriptive, including sparse evidence. D has more wrong calls than hits. See [full scores](tables/scores.csv), [direction and matched controls](tables/directions.csv), [annual results](tables/by_year.csv), [probability calibration](tables/calibration.csv) and [joint placebo family](tables/placebo.csv).

## Headline CPI m/m

With the past-error scale available, 54 prints were above, 71 below and 77 on the survey. Leaving the survey unchanged gives MAE 0.0851 across 202 dates. Each row below uses its own matched dates.

| Rule | Grade · q | Eligible | Above | Below | Right / calls | Wrong · exact | Big R · W | MAE poll → rule |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Cleveland** | C · 0.321 | 152 | 17/43 | 21/54 | 38/97 | 25 · 34 | 9 · 12 | 0.0849 → 0.0886 |
| Seasonally adjusted gasoline | C · 0.497 | 152 | 13/46 | 19/38 | 32/84 | 21 · 31 | 16 · 5 | 0.0842 → 0.0890 |
| Prior food | C · 1.000 | 201 | 21/53 | 19/63 | 40/116 | 32 · 44 | 14 · 10 | 0.0856 → 0.0913 |
| Repeat prior surprise | C · 1.000 | 201 | 21/54 | 28/70 | 49/124 | 31 · 44 | 16 · 9 | 0.0856 → 0.1159 |
| Cleveland on day 26 | C · 0.832 | 152 | 15/38 | 16/50 | 31/88 | 22 · 35 | 8 · 14 | 0.0849 → 0.0897 |
| Raw gasoline | B · 0.084 | 190 | 20/51 | 25/53 | 45/104 | 20 · 39 | 16 · 3 | 0.0842 → 0.0866 |
| Food, later vintage | C · 1.000 | 201 | 23/53 | 22/65 | 45/118 | 30 · 43 | 16 · 8 | 0.0856 → 0.0901 |

| Rule | 2010–18 | Δ early | 2019–26 | Δ late | Ex 2020–21 | Δ ex | Reason to withhold |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Cleveland** | 18/36 | +0.0015 | 20/61 | −0.0070 | 33/78 | −0.0023 | No MAE gain in 2019–26. Fails pooled placebo. |
| Seasonally adjusted gasoline | 12/35 | −0.0050 | 20/49 | −0.0046 | 25/71 | −0.0064 | No MAE gain in either half. Fails pooled placebo. |
| Prior food | 14/57 | −0.0093 | 26/59 | −0.0015 | 29/92 | −0.0060 | No MAE gain in either half. Fails pooled placebo. |
| Repeat prior surprise | 25/66 | −0.0315 | 24/58 | −0.0290 | 39/105 | −0.0301 | No MAE gain in either half. Fails pooled placebo. |
| Cleveland on day 26 | 12/30 | −0.0003 | 19/58 | −0.0076 | 27/73 | −0.0035 | Final poll proxy. No MAE gain in either half. Fails pooled placebo. |
| Raw gasoline | 25/50 | +0.0016 | 20/54 | −0.0064 | 36/87 | −0.0028 | Fuel audit only. No MAE gain in 2019–26. |
| Food, later vintage | 19/58 | −0.0072 | 26/60 | −0.0015 | 33/91 | −0.0049 | Later data only. No MAE gain in either half. Fails pooled placebo. |

## Core CPI m/m

With the past-error scale available, 55 prints were above, 72 below and 75 on the survey. Leaving the survey unchanged gives MAE 0.0807 across 202 dates. Each row below uses its own matched dates.

| Rule | Grade · q | Eligible | Above | Below | Right / calls | Wrong · exact | Big R · W | MAE poll → rule |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Cleveland** | C · 0.711 | 152 | 15/35 | 28/67 | 43/102 | 27 · 32 | 31 · 20 | 0.0888 → 0.0917 |
| Price pressures | D · 1.000 | 202 | 19/61 | 13/43 | 32/104 | 33 · 39 | 24 · 26 | 0.0807 → 0.0838 |
| Prior unrounded core | C · 0.947 | 201 | 21/60 | 26/66 | 47/126 | 33 · 46 | 39 · 27 | 0.0806 → 0.0826 |
| Repeat prior surprise | C · 0.711 | 201 | 23/55 | 30/72 | 53/127 | 27 · 47 | 41 · 20 | 0.0806 → 0.1040 |
| Cleveland on day 26 | C · 0.711 | 152 | 15/35 | 28/67 | 43/102 | 27 · 32 | 31 · 20 | 0.0888 → 0.0917 |
| Pressures, later vintage | C · 0.572 | 202 | 20/62 | 15/42 | 35/104 | 33 · 36 | 25 · 24 | 0.0807 → 0.0828 |
| Prior core, later vintage | C · 1.000 | 201 | 17/57 | 24/57 | 41/114 | 32 · 41 | 30 · 26 | 0.0806 → 0.0844 |

| Rule | 2010–18 | Δ early | 2019–26 | Δ late | Ex 2020–21 | Δ ex | Reason to withhold |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Cleveland** | 21/45 | −0.0004 | 22/57 | −0.0045 | 42/88 | −0.0003 | No MAE gain in either half. Fails pooled placebo. |
| Price pressures | 14/63 | −0.0061 | 18/41 | +0.0004 | 25/97 | −0.0042 | More wrong signs than hits. No MAE gain in 2010–18. Fails pooled placebo. |
| Prior unrounded core | 23/69 | −0.0035 | 24/57 | −0.0003 | 42/114 | −0.0026 | No MAE gain in either half. Fails pooled placebo. |
| Repeat prior surprise | 23/63 | −0.0204 | 30/64 | −0.0269 | 44/109 | −0.0199 | No MAE gain in either half. Fails pooled placebo. |
| Cleveland on day 26 | 21/45 | −0.0004 | 22/57 | −0.0045 | 42/87 | −0.0001 | Final poll proxy. No MAE gain in either half. Fails pooled placebo. |
| Pressures, later vintage | 15/57 | −0.0048 | 20/47 | +0.0009 | 29/99 | −0.0033 | Later data only. No MAE gain in 2010–18. Fails pooled placebo. |
| Prior core, later vintage | 18/60 | −0.0053 | 23/54 | −0.0021 | 35/104 | −0.0049 | Later data only. No MAE gain in either half. Fails pooled placebo. |

## Headline CPI y/y

With the past-error scale available, 64 prints were above, 65 below and 73 on the survey. Leaving the survey unchanged gives MAE 0.0891 across 202 dates. Each row below uses its own matched dates.

| Rule | Grade · q | Eligible | Above | Below | Right / calls | Wrong · exact | Big R · W | MAE poll → rule |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Cleveland** | C · 0.711 | 152 | 18/44 | 20/55 | 38/99 | 28 · 33 | 16 · 15 | 0.0908 → 0.0946 |
| Seasonally adjusted gasoline | C · 0.711 | 153 | 19/49 | 16/40 | 35/89 | 23 · 31 | 16 · 11 | 0.0902 → 0.0944 |
| Prior food | C · 1.000 | 200 | 24/47 | 18/57 | 42/104 | 29 · 33 | 16 · 14 | 0.0880 → 0.0904 |
| Repeat prior surprise | C · 1.000 | 200 | 21/54 | 25/57 | 46/111 | 28 · 37 | 18 · 13 | 0.0880 → 0.1120 |
| Cleveland on day 26 | C · 1.000 | 152 | 17/44 | 17/52 | 34/96 | 28 · 34 | 14 · 16 | 0.0908 → 0.0956 |
| Raw gasoline | C · 0.497 | 190 | 23/46 | 16/47 | 39/93 | 20 · 34 | 16 · 8 | 0.0900 → 0.0933 |
| Food, later vintage | C · 0.821 | 200 | 25/50 | 20/57 | 45/107 | 26 · 36 | 18 · 13 | 0.0880 → 0.0894 |

| Rule | 2010–18 | Δ early | 2019–26 | Δ late | Ex 2020–21 | Δ ex | Reason to withhold |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Cleveland** | 13/35 | −0.0023 | 25/64 | −0.0048 | 34/81 | −0.0020 | No MAE gain in either half. Fails pooled placebo. |
| Seasonally adjusted gasoline | 10/35 | −0.0100 | 25/54 | −0.0005 | 28/76 | −0.0054 | No MAE gain in either half. Fails pooled placebo. |
| Prior food | 14/45 | −0.0046 | 28/59 | +0.0001 | 33/84 | −0.0019 | No MAE gain in 2010–18. Fails pooled placebo. |
| Repeat prior surprise | 16/47 | −0.0241 | 30/64 | −0.0239 | 37/95 | −0.0240 | No MAE gain in either half. Fails pooled placebo. |
| Cleveland on day 26 | 10/33 | −0.0030 | 24/63 | −0.0058 | 31/77 | −0.0025 | Final poll proxy. No MAE gain in either half. Fails pooled placebo. |
| Raw gasoline | 15/39 | −0.0041 | 24/54 | −0.0025 | 31/78 | −0.0038 | Fuel audit only. No MAE gain in either half. Fails pooled placebo. |
| Food, later vintage | 16/46 | −0.0030 | 29/61 | +0.0005 | 32/82 | −0.0012 | Later data only. No MAE gain in 2010–18. Fails pooled placebo. |

## Core CPI y/y

With the past-error scale available, 48 prints were above, 53 below and 61 on the survey. Leaving the survey unchanged gives MAE 0.0914 across 162 dates. Each row below uses its own matched dates.

| Rule | Grade · q | Eligible | Above | Below | Right / calls | Wrong · exact | Big R · W | MAE poll → rule |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Cleveland** | C · 0.519 | 152 | 13/41 | 23/51 | 36/92 | 30 · 26 | 27 · 18 | 0.0961 → 0.0990 |
| Price pressures | C · 0.821 | 156 | 20/58 | 13/37 | 33/95 | 27 · 35 | 24 · 20 | 0.0936 → 0.0954 |
| Prior unrounded core | C · 0.405 | 154 | 22/50 | 22/52 | 44/102 | 26 · 32 | 33 · 21 | 0.0916 → 0.0928 |
| Repeat prior surprise | C · 0.781 | 160 | 22/47 | 19/53 | 41/100 | 26 · 33 | 28 · 19 | 0.0900 → 0.1219 |
| Cleveland on day 26 | C · 0.641 | 152 | 12/39 | 23/51 | 35/90 | 30 · 25 | 26 · 18 | 0.0961 → 0.0992 |
| Pressures, later vintage | C · 0.641 | 156 | 20/58 | 14/37 | 34/95 | 28 · 33 | 23 · 21 | 0.0936 → 0.0951 |
| Prior core, later vintage | C · 1.000 | 154 | 18/49 | 15/43 | 33/92 | 28 · 31 | 19 · 22 | 0.0916 → 0.0958 |

| Rule | 2010–18 | Δ early | 2019–26 | Δ late | Ex 2020–21 | Δ ex | Reason to withhold |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Cleveland** | 17/36 | +0.0002 | 19/56 | −0.0049 | 34/79 | −0.0007 | No MAE gain in 2019–26. Fails pooled placebo. |
| Price pressures | 14/54 | −0.0083 | 19/41 | +0.0026 | 27/87 | −0.0031 | No MAE gain in 2010–18. Fails pooled placebo. |
| Prior unrounded core | 17/45 | −0.0031 | 27/57 | 0 | 38/90 | −0.0024 | No MAE gain in either half. Fails pooled placebo. |
| Repeat prior surprise | 14/39 | −0.0250 | 27/61 | −0.0370 | 31/82 | −0.0319 | No MAE gain in either half. Fails pooled placebo. |
| Cleveland on day 26 | 16/35 | −0.0003 | 19/55 | −0.0048 | 33/78 | −0.0009 | Final poll proxy. No MAE gain in either half. Fails pooled placebo. |
| Pressures, later vintage | 13/48 | −0.0072 | 21/47 | +0.0023 | 28/89 | −0.0030 | Later data only. No MAE gain in 2010–18. Fails pooled placebo. |
| Prior core, later vintage | 10/38 | −0.0056 | 23/54 | −0.0033 | 28/81 | −0.0058 | Later data only. No MAE gain in either half. Fails pooled placebo. |

## Core PCE m/m

With the past-error scale available, 28 prints were above, 56 below and 118 on the survey. Leaving the survey unchanged gives MAE 0.0446 across 202 dates. Each row below uses its own matched dates.

| Rule | Grade · q | Eligible | Above | Below | Right / calls | Wrong · exact | Big R · W | MAE poll → rule |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Cleveland** | D · 1.000 | 153 | 6/40 | 10/57 | 16/97 | 22 · 59 | 16 · 22 | 0.0431 → 0.0493 |
| CPI and PPI news | C · 1.000 | 201 | 11/56 | 19/68 | 30/124 | 22 · 72 | 30 · 22 | 0.0448 → 0.0489 |
| CPI news | C · 1.000 | 201 | 7/45 | 19/71 | 26/116 | 26 · 64 | 26 · 26 | 0.0448 → 0.0509 |
| Repeat prior surprise | D · 1.000 | 200 | 2/28 | 14/56 | 16/84 | 19 · 49 | 16 · 19 | 0.0445 → 0.0725 |
| Cleveland on day 26 | C · 1.000 | 152 | 7/45 | 16/58 | 23/103 | 19 · 61 | 23 · 19 | 0.0434 → 0.0527 |

| Rule | 2010–18 | Δ early | 2019–26 | Δ late | Ex 2020–21 | Δ ex | Reason to withhold |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Cleveland** | 9/35 | −0.0023 | 7/62 | −0.0087 | 14/82 | −0.0064 | More wrong signs than hits. No MAE gain in either half. Fails pooled placebo. |
| CPI and PPI news | 16/64 | −0.0034 | 14/60 | −0.0049 | 26/115 | −0.0042 | No MAE gain in either half. Fails pooled placebo. |
| CPI news | 15/62 | −0.0060 | 11/54 | −0.0064 | 24/108 | −0.0060 | No MAE gain in either half. Fails pooled placebo. |
| Repeat prior surprise | 10/44 | −0.0231 | 6/40 | −0.0337 | 13/70 | −0.0263 | More wrong signs than hits. No MAE gain in either half. Fails pooled placebo. |
| Cleveland on day 26 | 11/39 | −0.0050 | 12/64 | −0.0119 | 18/91 | −0.0099 | Final poll proxy. No MAE gain in either half. Fails pooled placebo. |

## Core PCE y/y

With the past-error scale available, 29 prints were above, 31 below and 66 on the survey. Leaving the survey unchanged gives MAE 0.0595 across 126 dates. Each row below uses its own matched dates.

| Rule | Grade · q | Eligible | Above | Below | Right / calls | Wrong · exact | Big R · W | MAE poll → rule |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Cleveland** | C · 0.801 | 126 | 11/33 | 10/43 | 21/76 | 14 · 41 | 17 · 7 | 0.0595 → 0.0647 |
| CPI and PPI news | C · 0.893 | 119 | 10/37 | 11/39 | 21/76 | 17 · 38 | 13 · 13 | 0.0605 → 0.0665 |
| CPI news | D · 1.000 | 119 | 11/33 | 7/43 | 18/76 | 19 · 39 | 13 · 13 | 0.0605 → 0.0678 |
| Repeat prior surprise | D · 1.000 | 121 | 7/28 | 3/29 | 10/57 | 20 · 27 | 6 · 16 | 0.0612 → 0.1041 |
| Cleveland on day 26 | C · 0.376 | 126 | 9/32 | 15/44 | 24/76 | 15 · 37 | 20 · 10 | 0.0595 → 0.0688 |

| Rule | 2010–18 | Δ early | 2019–26 | Δ late | Ex 2020–21 | Δ ex | Reason to withhold |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Cleveland** | 7/18 | −0.0018 | 14/58 | −0.0063 | 15/62 | −0.0058 | No MAE gain in either half. Fails pooled placebo. |
| CPI and PPI news | 1/13 | −0.0075 | 20/63 | −0.0056 | 19/67 | −0.0074 | No MAE gain in either half. Fails pooled placebo. |
| CPI news | 1/16 | −0.0110 | 17/60 | −0.0063 | 14/62 | −0.0079 | More wrong signs than hits. No MAE gain in either half. Fails pooled placebo. |
| Repeat prior surprise | 0/9 | −0.0379 | 10/48 | −0.0446 | 6/40 | −0.0385 | More wrong signs than hits. No MAE gain in either half. Fails pooled placebo. |
| Cleveland on day 26 | 7/19 | −0.0009 | 17/57 | −0.0122 | 16/62 | −0.0099 | Final poll proxy. No MAE gain in either half. Fails pooled placebo. |

## Advance real GDP q/q SAAR

With the past-error scale available, 28 prints were above, 38 below and 2 on the survey. Leaving the survey unchanged gives MAE 0.5809 across 68 dates. Each row below uses its own matched dates.

| Rule | Grade · q | Eligible | Above | Below | Right / calls | Wrong · exact | Big R · W | MAE poll → rule |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Atlanta GDPNow** | B · 0.504 | 44 | 8/13 | 9/13 | 17/26 | 8 · 1 | 8 · 1 | 0.6591 → 0.5912 |
| NY Fed | D · 1.000 | 7 | 0/2 | 0/3 | 0/5 | 5 · 0 | 0 · 1 | 0.6286 → 0.8247 |
| Repeat prior surprise | D · 1.000 | 68 | 8/18 | 8/22 | 16/40 | 23 · 1 | 8 · 7 | 0.5809 → 0.8456 |
| Atlanta on day 26 | C · 1.000 | 43 | 7/12 | 2/6 | 9/18 | 9 · 0 | 1 · 3 | 0.6721 → 0.8122 |

| Rule | 2010–18 | Δ early | 2019–26 | Δ late | Ex 2020–21 | Δ ex | Reason to withhold |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Atlanta GDPNow** | 4/7 | +0.0209 | 13/19 | +0.0855 | 20/25 | +0.0860 | Fails pooled placebo. |
| NY Fed | — | — | 0/5 | −0.1961 | 0/5 | −0.1961 | More wrong signs than hits. Too few calls for promotion. No MAE gain in 2019–26. Fails pooled placebo. |
| Repeat prior surprise | 5/17 | −0.2056 | 11/23 | −0.3312 | 13/34 | −0.2661 | More wrong signs than hits. No MAE gain in either half. Fails pooled placebo. |
| Atlanta on day 26 | 4/8 | −0.0128 | 5/10 | −0.1838 | 11/20 | −0.0007 | Final poll proxy. Too few calls for promotion. No MAE gain in either half. Fails pooled placebo. |

## Controls on identical dates

Always above, always below and exact are counts on the rule’s active dates. The repeat and paired-rule fractions use just those dates when both issued a call. MAEs in the last column use all dates when the candidate called. Repeat falls back to the survey when silent. Constant directions have no invented magnitude.

| Target | Rule | Calls | Right | Always above | Always below | Exact | Repeat | Paired rule | MAE poll / rule / repeat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Headline m/m | Cleveland | 97 | 38 | 30 | 33 | 34 | 28/61 | 28/61 | 0.0928 / 0.0987 / 0.1237 |
| Headline m/m | Seasonally adjusted gasoline | 84 | 32 | 25 | 28 | 31 | 21/54 | 23/54 | 0.1000 / 0.1086 / 0.1333 |
| Headline m/m | Prior food | 116 | 40 | 37 | 35 | 44 | 28/68 | 25/68 | 0.0888 / 0.0987 / 0.1172 |
| Core CPI m/m | Cleveland | 102 | 43 | 34 | 36 | 32 | 34/71 | 27/71 | 0.0941 / 0.0985 / 0.1127 |
| Core CPI m/m | Price pressures | 104 | 32 | 33 | 32 | 39 | 27/66 | 21/66 | 0.0846 / 0.0906 / 0.1125 |
| Core CPI m/m | Prior unrounded core | 126 | 47 | 35 | 45 | 46 | 45/113 | 45/113 | 0.0857 / 0.0889 / 0.1246 |
| Headline y/y | Cleveland | 99 | 38 | 33 | 33 | 33 | 26/64 | 22/64 | 0.1000 / 0.1058 / 0.1343 |
| Headline y/y | Seasonally adjusted gasoline | 89 | 35 | 32 | 26 | 31 | 19/56 | 23/56 | 0.1000 / 0.1073 / 0.1371 |
| Headline y/y | Prior food | 104 | 42 | 42 | 29 | 33 | 32/59 | 26/59 | 0.0971 / 0.1018 / 0.1087 |
| Core CPI y/y | Cleveland | 92 | 36 | 30 | 36 | 26 | 29/63 | 26/63 | 0.1098 / 0.1146 / 0.1391 |
| Core CPI y/y | Price pressures | 95 | 33 | 29 | 31 | 35 | 27/62 | 22/62 | 0.0968 / 0.0997 / 0.1284 |
| Core CPI y/y | Prior unrounded core | 102 | 44 | 35 | 35 | 32 | 33/79 | 33/79 | 0.1049 / 0.1068 / 0.1422 |
| Core PCE m/m | Cleveland | 97 | 16 | 17 | 21 | 59 | 7/39 | 7/39 | 0.0443 / 0.0541 / 0.0701 |
| Core PCE m/m | CPI and PPI news | 124 | 30 | 20 | 32 | 72 | 11/57 | 13/57 | 0.0452 / 0.0518 / 0.0766 |
| Core PCE m/m | CPI news | 116 | 26 | 19 | 33 | 64 | 11/51 | 12/51 | 0.0483 / 0.0589 / 0.0759 |
| Core PCE y/y | Cleveland | 76 | 21 | 18 | 17 | 41 | 5/32 | 11/32 | 0.0566 / 0.0651 / 0.1000 |
| Core PCE y/y | CPI and PPI news | 76 | 21 | 18 | 20 | 38 | 7/39 | 13/39 | 0.0592 / 0.0687 / 0.1092 |
| Core PCE y/y | CPI news | 76 | 18 | 21 | 16 | 39 | 9/35 | 12/35 | 0.0579 / 0.0694 / 0.0961 |
| Advance GDP | Atlanta GDPNow | 26 | 17 | 11 | 14 | 1 | 9/17 | 12/17 | 0.6577 / 0.5429 / 0.9154 |
| Advance GDP | NY Fed | 5 | 0 | 3 | 2 | 0 | 2/4 | 0/4 | 0.5600 / 0.8346 / 0.6000 |

## Every lost edge

Listed when an early advantage in hits over wrong signs disappeared, a positive MAE saving disappeared or calls ceased. For both sides together Δ is on all eligible dates, by side it is on calls. Separate halves use release year. Each range is the first and last call. [Every call date by outcome](tables/break_dates.csv) and [all comparisons including smaller deteriorations](tables/breaks.csv) retain the full record.

| Target | Rule | Side | Early range | R / N · W | Δ | Late range | R / N · W | Δ | Lost |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Core CPI m/m | Cleveland | Above | 2014-03-18 to 2018-06-12 | 6/10 · 1 | +0.0021 | 2020-04-10 to 2024-10-10 | 9/25 · 7 | −0.0092 | MAE |
| Core CPI m/m | Cleveland | Below | 2014-06-17 to 2018-12-12 | 15/35 · 6 | −0.0013 | 2019-03-12 to 2026-06-10 | 13/32 · 13 | −0.0059 | sign |
| Core CPI m/m | Cleveland on day 26 | Above | 2014-03-18 to 2018-06-12 | 6/10 · 1 | +0.0021 | 2020-04-10 to 2024-10-10 | 9/25 · 7 | −0.0092 | MAE |
| Core CPI m/m | Cleveland on day 26 | Below | 2014-06-17 to 2018-12-12 | 15/35 · 6 | −0.0013 | 2019-03-12 to 2026-06-10 | 13/32 · 13 | −0.0059 | sign |
| Core CPI y/y | Cleveland | Both | 2014-03-18 to 2018-11-14 | 17/36 · 7 | +0.0002 | 2019-01-11 to 2026-10-14 | 19/56 · 23 | −0.0049 | sign, MAE |
| Core CPI y/y | Cleveland | Above | 2014-05-15 to 2018-06-12 | 5/13 · 2 | −0.0004 | 2019-10-10 to 2026-07-14 | 8/28 · 11 | −0.0091 | sign |
| Core CPI y/y | Cleveland | Below | 2014-03-18 to 2018-11-14 | 12/23 · 5 | +0.0009 | 2019-01-11 to 2026-10-14 | 11/28 · 12 | −0.0073 | sign, MAE |
| Core CPI y/y | Cleveland on day 26 | Both | 2014-03-18 to 2018-11-14 | 16/35 · 7 | −0.0003 | 2019-01-11 to 2026-10-14 | 19/55 · 23 | −0.0048 | sign |
| Core CPI y/y | Cleveland on day 26 | Above | 2014-05-15 to 2018-06-12 | 4/12 · 2 | −0.0021 | 2019-10-10 to 2026-07-14 | 8/27 · 11 | −0.0090 | sign |
| Core CPI y/y | Cleveland on day 26 | Below | 2014-03-18 to 2018-11-14 | 12/23 · 5 | +0.0003 | 2019-01-11 to 2026-10-14 | 11/28 · 12 | −0.0076 | sign, MAE |
| Headline m/m | Cleveland | Both | 2014-03-18 to 2018-12-12 | 18/36 · 4 | +0.0015 | 2019-01-11 to 2026-11-10 | 20/61 · 21 | −0.0070 | sign, MAE |
| Headline m/m | Cleveland | Below | 2014-03-18 to 2018-10-11 | 13/24 · 2 | +0.0046 | 2019-01-11 to 2026-11-10 | 8/30 · 11 | −0.0109 | sign, MAE |
| Headline m/m | Cleveland on day 26 | Both | 2014-03-18 to 2018-12-12 | 12/30 · 3 | −0.0003 | 2019-03-12 to 2026-12-10 | 19/58 · 19 | −0.0076 | sign |
| Headline m/m | Cleveland on day 26 | Below | 2014-03-18 to 2018-10-11 | 10/23 · 3 | +0.0007 | 2019-03-12 to 2026-10-14 | 6/27 · 10 | −0.0126 | sign, MAE |
| Headline m/m | Food, later vintage | Below | 2010-01-15 to 2018-12-12 | 15/40 · 9 | −0.0104 | 2019-06-12 to 2026-11-10 | 7/25 · 7 | −0.0152 | sign |
| Headline m/m | Seasonally adjusted gasoline | Below | 2014-02-20 to 2018-04-11 | 8/14 · 3 | +0.0102 | 2019-01-11 to 2026-08-12 | 11/24 · 9 | −0.0007 | MAE |
| Headline m/m | Raw gasoline | Both | 2011-01-14 to 2018-12-12 | 25/50 · 8 | +0.0016 | 2019-01-11 to 2026-12-10 | 20/54 · 12 | −0.0064 | MAE |
| Headline m/m | Raw gasoline | Below | 2011-07-15 to 2018-12-12 | 16/26 · 1 | +0.0166 | 2019-01-11 to 2026-12-10 | 9/27 · 9 | −0.0108 | sign, MAE |
| Headline y/y | Cleveland on day 26 | Below | 2014-03-18 to 2018-06-12 | 6/21 · 4 | −0.0052 | 2019-03-12 to 2026-05-12 | 11/31 · 12 | −0.0068 | sign |
| Core PCE m/m | Cleveland | Both | 2014-05-01 to 2018-12-21 | 9/35 · 3 | −0.0023 | 2019-03-01 to 2026-12-23 | 7/62 · 19 | −0.0087 | sign |
| Core PCE m/m | Cleveland | Above | 2014-05-01 to 2018-07-31 | 3/13 · 1 | −0.0026 | 2019-04-29 to 2026-12-23 | 3/27 · 10 | −0.0119 | sign |
| Core PCE m/m | Cleveland | Below | 2014-08-01 to 2018-12-21 | 6/22 · 2 | −0.0047 | 2019-03-01 to 2026-06-25 | 4/35 · 9 | −0.0141 | sign |
| Core PCE m/m | Cleveland on day 26 | Both | 2014-03-28 to 2018-12-21 | 11/39 · 4 | −0.0050 | 2019-03-01 to 2026-12-23 | 12/64 · 15 | −0.0119 | sign |
| Core PCE m/m | CPI news | Both | 2010-03-01 to 2018-10-29 | 15/62 · 11 | −0.0060 | 2019-04-29 to 2026-11-25 | 11/54 · 15 | −0.0064 | sign |
| Core PCE m/m | CPI news | Below | 2010-03-01 to 2018-10-29 | 12/39 · 5 | −0.0068 | 2019-04-29 to 2026-07-30 | 7/32 · 7 | −0.0092 | sign |
| Core PCE m/m | Repeat prior surprise | Below | 2010-02-01 to 2018-12-21 | 10/31 · 4 | −0.0355 | 2019-03-01 to 2026-10-29 | 4/25 · 4 | −0.0760 | sign |
| Core PCE y/y | Cleveland | Both | 2016-02-26 to 2018-12-21 | 7/18 · 0 | −0.0018 | 2019-03-01 to 2026-12-23 | 14/58 · 14 | −0.0063 | sign |
| Core PCE y/y | Cleveland | Below | 2016-03-28 to 2018-12-21 | 4/11 · 0 | −0.0049 | 2019-03-01 to 2026-12-23 | 6/32 · 7 | −0.0144 | sign |
| Core PCE y/y | Cleveland on day 26 | Above | 2016-08-29 to 2018-09-28 | 2/5 · 0 | +0.0017 | 2019-04-29 to 2026-10-29 | 7/27 · 6 | −0.0244 | MAE |

## Small samples with one outcome throughout

Survey slices with 3–10 calls, all right or all opposite. Dates use New York release days. The chance column is the exact within-year probability of that particular one-sided pattern, without replacement. The frozen shuffle tests only success, so all-opposite cases have p and q of 1. No reversal was tested. Repeated dates across screens are dependent. [All small slices](tables/thin_summary.csv) also include ties, mixed results and the seasonal comparison. [Individual observations](tables/thin_cases.csv).

| Target | Rule | Slice | Right | Chance | Shuffle p | q | Dates |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Core CPI m/m | Price pressures | january down | 0/3 | 3.47% | 1.0000 | 1.0000 | 2015-02-26, 2016-02-19, 2024-02-13 |
| Core CPI m/m | Pressures, later vintage | january down | 0/3 | 3.47% | 1.0000 | 1.0000 | 2015-02-26, 2016-02-19, 2024-02-13 |
| Core CPI y/y | Cleveland on day 26 | january down | 0/3 | 2.08% | 1.0000 | 1.0000 | 2016-02-19, 2018-02-14, 2019-02-13 |
| Core CPI y/y | Repeat prior surprise | january up | 3/3 | 6.94% | 0.0741 | 0.5101 | 2018-02-14, 2022-02-10, 2024-02-13 |
| Advance GDP | Atlanta GDPNow | large call down | 5/5 | 18.75% | 0.1874 | 0.8061 | 2016-07-29, 2017-04-28, 2021-07-29, 2021-10-28, 2025-04-30 |
| Advance GDP | Atlanta GDPNow | q1 down | 4/4 | 4.69% | 0.0473 | 0.4239 | 2017-04-28, 2023-04-27, 2025-04-30, 2026-04-30 |
| Advance GDP | NY Fed | all calls down | 0/3 | 4.17% | 1.0000 | 1.0000 | 2025-07-30, 2025-12-23, 2026-10-29 |
| Advance GDP | NY Fed | full | 0/5 | 4.17% | 1.0000 | 1.0000 | 2025-04-30, 2025-07-30, 2025-12-23, 2026-07-30, 2026-10-29 |
| Headline m/m | Prior food | january down | 0/3 | 2.08% | 1.0000 | 1.0000 | 2016-02-19, 2017-02-15, 2024-02-13 |
| Headline m/m | Food, later vintage | january down | 0/3 | 2.08% | 1.0000 | 1.0000 | 2016-02-19, 2017-02-15, 2024-02-13 |
| Headline m/m | Raw gasoline | january down | 3/3 | 2.60% | 0.0249 | 0.3137 | 2015-02-26, 2019-02-13, 2026-02-13 |
| Headline m/m | Repeat prior surprise | january up | 3/3 | 6.48% | 0.0645 | 0.4987 | 2011-02-17, 2022-02-10, 2024-02-13 |
| Headline y/y | Prior food | january down | 0/3 | 2.31% | 1.0000 | 1.0000 | 2016-02-19, 2017-02-15, 2024-02-13 |
| Headline y/y | Food, later vintage | january down | 0/3 | 2.31% | 1.0000 | 1.0000 | 2016-02-19, 2017-02-15, 2024-02-13 |
