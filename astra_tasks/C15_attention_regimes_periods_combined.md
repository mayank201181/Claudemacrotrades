# C15 Attention extremes by period, by regime, and as a combined score (18 Dec 2026)

Coordinating agent: fan out subagents freely (up to 120 in total). Hard stop 8 hours.
SCAN FIRST: describe, compare, tabulate. The PM accepts a null result and is not data mining: report what holds and
what does not, plainly. Public data only (environment allowlist, public `*-data` branches, `codex-inputs`). If a
source is blocked, list it under "Sources wanted"; never work around a block. This repo is PUBLIC: no positions.

## Why
C13 (`research/c13/`) found 98% of 1,422 attention row type x band x horizon cells show no directional follow-through.
C14 (`research/c14/`) conditioned on seven catalysts, pairs and 3+: one consistent split in 4,192, date-clustered;
CB-meeting run-ups did not reverse. Both pooled 2005-2026 and only split the sample into two chronological halves.
The PM asks three new cuts, because reaction functions depend on regime.

## Reuse
Start from the pinned C13 event/outcome stream and C14 tags (branches `astra/c13-forward-research`,
`astra/c14-catalyst-data`; code in `attention/forward.py`, `research/c13/`, `research/c14/`). Same entries,
horizons (2, 5, 10 sessions), sd units, MFE/MAE in signal direction, declustering, "known on the observation day"
rule. Metrics per cell: n, distinct dates, up/down (hit rate in the signal direction), mean, median, MFE/MAE, and
the read (continuation / reversal / nothing / thin) defined as in C13.

## Cut 1: sub-periods
Re-run C13 (unconditional) and C14 (each catalyst alone, pairs, 3+) in calendar blocks: 10-year, 5-year and 2-year
(non-overlapping, aligned to Jan 1; also rolling 2-year with 1-year step). Show the table "which blocks show a
consistent direction" and whether any row type is consistent in most blocks or only in one. A block with n < 20 or
fewer than 10 distinct dates is thin.

## Cut 2: regimes (all known on the observation day, thresholds from trailing data only)
- VIX: below 15 / 15-25 / above 25, and above vs below its trailing 1y median.
- FX vol: a G10 FX implied-vol index if public (else 1m realised vol of a G10 basket): top / middle / bottom tercile
  of trailing 3y.
- MOVE (or 1m realised vol of UST 10y if MOVE is unavailable): same terciles.
- Inflation: US CPI YoY (as known then, vintage-aware where ALFRED allows) below 2%, 2-4%, above 4%; also the
  country's own CPI for Countries and local-asset rows.
- Also: USD trend (DXY above/below 200d), equity drawdown (SPX more than 10% off 1y high or not), curve 2s10s
  inverted or not, Fed hiking/holding/cutting cycle.
Run the unconditional and the catalyst-conditional grids inside each regime, and regime x the top catalysts.

## Cut 3: combined score across tabs
Today each tab (CFTC, Trend/momentum incl. TM1, Technicals D and 4H, Analogs, Countries, Hybrid) scores rows alone
(`attention/score.py`). Build a per-instrument combined score from the same-day tab scores mapped to one instrument
(use the C13 mapping): (a) equal weights, (b) count of tabs at 75+ ("agreement count"), (c) max, (d) weights chosen on
the FIRST half only and applied unchanged to the second half, (e) a small set of PM-style weights (positioning +
momentum heavy; technicals + analogs heavy). Signed version where the tabs carry direction (net long/short, trend
up/down, extreme high/low): agreement in direction vs disagreement. Run Cuts 1 and 2 on the combined score too.

## Guarding against luck (descriptive, no gate machinery)
For every headline cell also report: distinct dates and equal-weight-by-date median; a date-shuffle null (shuffle
event dates within instrument and year, 500 draws) giving the share of cells this good by chance; and how many cells
were scanned. A result is "worth a look" only if it beats 95% of shuffles, has 20+ distinct dates, and holds in both
halves of its own block/regime. Otherwise label "chance level".

## Deliverables
Branch `astra/c15-regimes`; research only under `research/c15/` (draft PR; big grids on `astra/c15-regimes-data`):
1. `study.md`, answer first, two pages: any period, regime or combined score where extremes become directional, with
   n, dates, shuffle percentile and both-halves check; the honest overall read; caveats.
2. Tables: `periods.md`, `regimes.md`, `combined.md`, and the CSV grids (data branch).
3. If (and only if) something is "worth a look": a compact `attention/regime_table.json` + a draft live PR adding a
   regime note to rows in `attention/desk.py` and the Attention tab ("in this regime: 5d med ... n ... dates ...").
   Otherwise no live change.
4. Tests for any code; C11/C13/C14 fast tests still pass. Never merge.
