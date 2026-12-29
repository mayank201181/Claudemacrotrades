# FX options coverage · 28 Dec 2026

**Only 14 Gamma dots can be read straight from the snapshot.** The published Vol
edition [094a347](https://github.com/mayank201181/Claudemacrotrades/tree/094a3474f7e46d6c8091b6ddf0731b20dfcf54f8)
has 77 current series-tenors across assets, 64 FX. Of 824 FX cells, 342 have ever had
a mark. DTCC returned HTTP 403. The public charts and window endpoints recover
2,245 dated IVs, a sparse subset of the job's daily history. No interpolation.

| Map | Tenors in order | Plotted, all thin (1Y) | Missing (1Y) | Plotted, all thin (2Y) | Missing (2Y) |
|---|---|---|---|---|---|
| Gamma | 1W 2W 1M 2M 3M | 0 0 9 1 4 | 103 103 94 102 99 | 0 0 9 1 4 | 103 103 94 102 99 |
| Vega | 6M 1Y 2Y | 11 9 0 | 92 94 103 | 11 9 0 | 92 94 103 |
| FVA | 1M1M 2M1M 3M3M 6M6M | 15 7 11 6 | 88 96 92 97 | 16 7 11 7 | 87 96 92 96 |
| Correlation | 3M 6M 1Y | 0 0 0 | 75 75 75 | 0 0 0 | 75 75 75 |
| Implied vs realised | 3M 6M 1Y | 0 0 0 | 103 103 103 | 0 0 0 | 103 103 103 |

**Branch alone, before replaying daily closes.** Gamma needs a common IV and
completed range date with both published ranks. Vega and FVA use actual joint IV
dates, including dated NDO medians, with at least one earlier valid observation.
Negative latest variance rules out 3, 1 and 1 candidates in the last three FVA
structures. No cross has two complete triangles at one tenor. The branch has
no daily history of IV less realised vol. **2Y** is unsupported. The parser drops
options past 400 days and forwards past 415. The tape would need reprocessing to
measure two-year liquidity. Zero retained marks says nothing about actual trading.

[Inventory](coverage.csv) gives inclusive counts through the edition and separately
through Vol's own rank cutoff (mark date when current, edition otherwise). Eight
1Y edition counts are blank because the published window starts several days
earlier and does not identify every date in that strip. Shares, pool length and
calendar age refer to the last mark. Run `python research/c60/coverage.py VOL_TREE`.

**Hollow** for fewer than 20 earlier observations, any leg below five prints,
at most half forward, pooled, suspect on Vol's curve checks, older than the
edition, or unverified print mix. Retain even one prior observation and show its
count. All public replays lack full mix history. Of 342 last marks, 278 have
at most half forward. Among the 22 displayed cells touching JPY, BRL, MXN, ZAR,
HUF, TRY or INR, all eight in the outer 1Y IV deciles fail that majority test.
A forward-only comparison needs the job's private flagged print groups.

[Follow-up with reconstructed NY17 closes, per-tenor counts and checks](README.md)
