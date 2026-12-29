# D15b coverage

Selected from twelve topics with many splits. [Frozen rules and inference](rules/inference.md) · [Replay](code/README.md)

| Item | Test | Status | Evidence or limitation |
|---|---|---|---|
| 1 | 1. Prior evidence | done | Four linked abstracts on nontrading time, VIX or option returns. None claims a year-end VX result. |
| 1 | 2. D15 replay | done | 36 exact dates and changes plus original 4,190/8,859 denominator reproduced. FRED mirror 36 pairs and Cboe mirror 35. |
| 1 | 2. January and February settlements | done | 22 fixed-delivery pairs each from 2004 through 2025. Zero roll. Four unavailable 2004–05 non-case contract files restrict ordinary samples. |
| 1 | 2. Opening premium versus other dates | done | Paired within year, same rank, remaining tenor within three days. 35–56 comparators for each event. |
| 1 | 2. VIXY and VXX | done | Adjusted returns for 15 and eight years. VXX Series B. Daily product roll is embedded and cannot be isolated. |
| 1 | 2. One-month S&P proxy | done | Long variance estimate from realised and remaining implied variance, flat term structure. No direct straddle quotes claimed. |
| 1 | 2. VXO before 1990 | done | Four annual windows in 1986–89. Older OEX methodology kept separate. |
| 1 | 2. VXN, RVX and MOVE | done | 25, 17 and 36 pairs respectively. Cboe RVX via a dated archive. MOVE reuses D15. |
| 1 | 2. VSTOXX and VDAX | partial | Exact local endpoints in five and four years. No substitution for local closures. Secondary archives with shorter histories. |
| 1 | 2. Nikkei VI | partial | Official rolling file starts in 2023. One complete pair on the same dates. |
| 1 | 2. Calendar arithmetic | done | Rebuilt the open-session and weekday composition of both 30-day windows. Split December and January counts. Model omits half-day weights and option interpolation. |
| 1 | 2. S&P return and realised volatility | done | Price return and annualised uncentred log-return RV on all 36 windows. |
| 1 | 3. Raw chance | done | 200,000 single-window draws by year for each series, checked against exact non-identical Bernoulli tails. |
| 1 | 3. Topic search | done | 200,000 new draws across 115 specifications plus conservative attainable probability bound over 4,909 other D15 rows. |
| 1 | 3. Joint FDR | not done | At the first commit, the primary q is bounded by 7.33% and 22.00%. Awaiting both payroll tests. |
| 1 | 4. Matched controls | done | Range position and preceding fall, plus maturity for VX. Five controls per matched case. 2024 unmatched for all three. |
| 1 | 5. Fragility | done | All specified starts, eras, exclusions, VIX under 16 and policy flags. Events cover recorded Fed meetings or minutes and note or bond auctions. |
| 1 | 6. Future paths and cost | done | All 44 post-launch paths include daily extremes and 0.10 point round trip. The unusual 31 Dec 2008 low is retained and flagged. |
| 1 | 7. VIX at the close and most recent mark | done | 15.43 at 16:15:01 New York on 28 December. Window remains open. |
| 1 | 7. Futures close and latest | partial | Archived 28 Dec 16:00 New York five-minute bar labels. Official CFE files end 24 Dec. No newer firm quote verified. |
| 1 | 7. Historical 28 December premia | done | 16 exact trading dates since launch. Six closed dates blank. |
