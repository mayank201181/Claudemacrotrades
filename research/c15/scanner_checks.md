# Scanner reversals and entry timing

**Every Scanner reversal here returns inside the ordinary daily range at
all three horizons when entry moves to the next close.** The five regime
labels have thin comparison groups. The two pooled Treasury labels describe
one sample that changes materially at the 2005 boundary.

These are post-scan checks. All seven labels are **worth a look** at the
recorded close under the [original criteria](design.md). Both chronological
halves retain the sign at every horizon. The table combines labels with
identical observations. Returns use the quote's sign in horizon σ. The last
column gives the common 2/5/10 shuffle percentile at each entry, 500 draws.

| Series · inclusive tests | n / dates | 5d / by date | 5d halves | Next close 2d / 5d / 10d | Original → next pct |
| --- | ---: | --- | --- | --- | ---: |
| 12930 · i6, i6+7 | 25 / 25 | −0.720 / −0.720 | −0.332 / −0.990 | −0.031 / −0.259 / −0.256 | 100 → 61.6 |
| 12930 · i2+6 | 22 / 22 | −0.662 / −0.662 | −0.597 / −1.002 | −0.012 / −0.229 / −0.241 | 100 → 0 |
| 12930 · i2+7 | 24 / 24 | −0.662 / −0.662 | −0.658 / −0.803 | +0.036 / −0.184 / −0.054 | 100 → 0 |
| 12911 · i3+ | 43 / 34 | +0.690 / +0.588 | +0.637 / +1.019 | +0.076 / +0.638 / +0.377 | 100 → 71.4 |
| 13018 · i1, i1+6 | 23 / 21 | −0.795 / −0.795 | −0.795 / −0.686 | −0.519 / −0.406 / −0.556 | 100 → 99.8 |

## Two states, different exposures

- **12930 · cut 64.** S&P 500 within 10% of its trailing high, STRETCH
  extreme high, score 75 to below 90. All 25 changes into an event also
  have a run-up. Requiring policy data leaves 22. Pairing data with a
  run-up instead adds just two copper entries. The comparison groups have
  five to eight observations. In the change sample, 12 observations are
  cash VIX with a delayed five-session median of −0.805σ. The other 13
  move from −0.605σ to +0.199σ. Cash VIX is an index, so the index return
  does not establish a futures payoff. The adjacent 60–75 band has 45
  changes on 42 dates with a +0.206σ median at the recorded close.
- **12911 · cut 46.** VIX above 25, Z20 extreme low, score 75 to below 90,
  three or more catalysts. The 19 equity index observations move from
  +1.129σ to +0.898σ at five sessions. The other 24 go from +0.340σ to
  −0.228σ. Against daily starts in the same VIX state, only the ten-session
  reversal remains at the original entry. The comparator has 15 readings
  on 14 dates. In the 60–75 band the five-session median is −0.506σ over
  25 observations on 24 dates.

Excluding price evidence on unmatched oil and gas contracts leaves at most
23 of 25 i6+7, 22 of 24 i2+7 and 41 of 43 i3+ positives. These are upper
bounds before publication timing, freshness and desk ranking.

## Why the pooled FOMC result changes

**13018 · cut 1.** STRETCH surge, 60 to below 75, yields or slopes in bp.
A [surge](../../attention/score.py) already qualifies as a change, so adding
the change tag to the meeting test repeats the same 23 observations. There
are 12 outright yields and 11 slopes. Nineteen quotes fell in five sessions,
three rose and one was flat. The 50 non-meeting observations have a +0.080σ
median.

| Sample | n / dates | 2d / 5d / 10d medians, σ | Reads vs C14 quartiles | Reads vs C15 quartiles |
| --- | ---: | --- | --- | --- |
| Full C14 | 26 / 23 | −0.632 / −0.558 / −0.527 | None | 2d reversal only |
| From 2005 | 23 / 21 | −0.736 / −0.795 / −0.680 | All reverse | All reverse |

Removing three observations alone restores the reversal even against the
old lower quartiles of −0.633 / −0.641 / −0.657σ. On 7 March 2002, US 10y
rose +1.264σ and 5y +1.112σ over five sessions. On 5 November 2004, 2y
rose +0.787σ. The C13 event IDs are 853221, 855134 and 854094 respectively.

- **Attribution.** There are 19 distinct FOMC decisions. For 15 entries the
  decision date was on or before the fifth close, with a median of −0.533σ.
  The other eight had a median of −1.030σ before their decisions. The
  full result cannot be attributed to the announcement.
- **Availability.** The [Scanner](../../scripts/scanner/scanner.py) uses
  FRED DGS2 for US 2y and 2s10s. The quote date alone cannot establish
  publication by the historical desk cutoff. Excluding those seven leaves
  16 readings on 15 dates, median −0.711σ at the recorded close and −0.462σ
  after delay. Across all 23, the delayed five-day percentile is 90.6,
  despite the 99.8 common percentile.

## Audit

Run `python -m research.c15.scanner_checks "$ROOT"` after the Scanner grid,
daily tapes and draws. [The script](scanner_checks.py) verifies archived
calendar items, risk and endpoints. Each delayed start remains in the same
market-year and uses fresh risk and holding periods with unchanged shuffle
draws. Calendar comparisons use dates and cannot order intraday events.

In `results/scanner_checks/`, `cases.csv` gives 93 distinct C13 events with
repeated rows across overlapping tests. `neighbors.csv` covers adjacent bands
and states. In `timing.csv`, `residual` keeps original exits and risk with one
fewer session and has no full-horizon shuffle. `full_C14` restores the
pre-2005 entries.
