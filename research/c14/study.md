# Does a catalyst change what follows an extreme?

**One reversal in 4,192 comparisons. No consistent continuation.** A Hybrid surge
with an upward rate signal, a forthcoming policy data release and a turn below
the five-day average was followed by lower yields or spreads at 2, 5 and 10
sessions. The 27 readings came from only 16 dates. Giving each date one vote
put the five-day median back inside the usual range. **Watch only.**

[Download the offline reader](https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/astra/c14-catalyst-data/research/c14/results/explorer.html)
· [All 29 comparisons](comparisons.md) · [Full tables](https://github.com/mayank201181/Claudemacrotrades/tree/astra/c14-catalyst-data/research/c14/results)
· [Methods and reproduction](README.md)

## What changed

The main comparison counts a catalyst whenever present, even alongside others.
It requires at least 20 observations both with and without it at each horizon.
The 4,192 splits cover 408 of [C13’s 1,422 directional cells](../c13/study.md).
All 408 originally read “nothing”. After conditioning, 4,108 splits stayed
inside the daily interquartile range throughout, 83 varied by horizon and one
fell outside the range against the signal at all three horizons.

That reversal was one of 2,500 pair comparisons. None of the 1,462 single-catalyst
or 230 three-or-more comparisons gave a consistent direction.
Neither did any of the 326 comparisons scoring 95 or higher.

Five-day medians below are in horizon σ, signed so positive means continuation.
Each directional cell gets one vote. The daily comparison covers all eligible
starts in the same markets and years. The columns use different sets of readings
and the rows overlap.

| Condition | Cells | With | Without | Daily |
| --- | ---: | ---: | ---: | ---: |
| Meeting or speech | 296 | 0.000 | 0.000 | +0.025 |
| Policy data | 197 | 0.000 | 0.000 | +0.029 |
| Seasonal shift | 328 | 0.000 | +0.008 | +0.024 |
| Five-day turn | 164 | 0.000 | +0.014 | +0.045 |
| Peer turned first | 196 | 0.000 | +0.025 | +0.045 |
| Change into event | 150 | 0.000 | +0.006 | +0.025 |
| Run-up | 131 | −0.030 | 0.000 | +0.044 |
| Policy data and turn | 100 | +0.009 | 0.000 | +0.056 |
| Three or more | 230 | −0.005 | +0.004 | +0.025 |

**Cell 11303** is the first rate leg of a Hybrid joint surge scoring 90–95.
The figures below are medians in the rate's own direction, with n in parentheses.
Of 578 five-day readings, 287 lacked sufficient evidence for the pair. The
without group has both indicators assessed and at least one absent.

| Sessions | Data + turn | Without pair | Daily | All readings |
| --- | ---: | ---: | ---: | ---: |
| 2 | −1.21 (27) | 0.00 (265) | +0.15 (5,970) | +0.01 (579) |
| 5 | −0.80 (27) | +0.25 (264) | +0.18 (5,718) | 0.00 (578) |
| 10 | −0.89 (27) | +0.04 (261) | +0.23 (5,703) | −0.12 (575) |

At five days, 5 rose and 22 fell. The earlier 12 had a median of −0.16σ and
the later 15 had −1.28σ, both thin. Their ten-day medians had opposite signs.
Of 27 readings, 26 were US rates and 17 came from 2022. Equal weighting by date gives −0.50σ at
five days, just inside the daily range of −0.52 to +0.84σ. Every surge here
also counted as a change into an event, so none had exactly those two catalysts.

## What if no other catalyst fired?

All seven indicators were known for 186,041 of 641,781 extremes. This leaves
556 comparisons covering 197 directional cells. Only the peer turn alone
produced a consistent reversal. In cell 11252, the first rate leg of a
Hybrid surge pointing down and scoring 60–75 rose +0.74 / +0.69 / +0.85σ
(n 21). At five days 16 rose and five fell. The median was −0.13σ without
the peer turn (339) and −0.13σ on ordinary starts (17,601).

All 21 were US yields. Only 12 dates contributed and 17 readings came from 2008. Both halves
pointed up but were thin (10 and 11). Giving each date one vote put the
two- and ten-day medians inside the usual range. Allowing other catalysts
gave +0.14σ at five days (229), also ordinary.

**Additional reading changes.** None of 1,423 inclusive or 126 exact comparisons
showed a consistent direction. In the [yen example](changes.md), all six
long-to-short flips before a known BoJ meeting saw the yen fall over five
sessions (median −0.47σ), versus two falls in nine without one (+0.14σ)
and a daily median of −0.06σ (2,577). Both groups are thin. The six share
four dates and split evenly between rises and falls at two and ten days.

## Did large moves reverse after central bank meetings?

**No consistent increase.** Across [3,017 reconstructed meetings](meetings.md)
in 19 markets from 2005 to 2026, five-day reversal rates were **47.1%**
after large moves, **48.8%** after smaller moves and **48.6%** overall.
The table counts reversals relative to the prior five sessions. Size uses
20-day daily volatility times √5. The first post-announcement close is day one.

| Prior move | 2 sessions | 5 sessions | 10 sessions |
| --- | ---: | ---: | ---: |
| ≥1.5σ | 196/397 | 187/397 | 194/397 |
| Smaller | 1,271/2,614 | 1,276/2,614 | 1,276/2,608 |
| All | 1,467/3,011 | 1,463/3,011 | 1,470/3,005 |

The advance-schedule subset gave 58/127 versus 515/1,030 and 573/1,157
overall at five days. For the BoE the two-day
difference of 17/29 versus 89/192 (106/221 overall) faded to 13/29 versus
83/192 (96/221) at five days. Neither terciles nor hikes, holds and cuts
give a stable reversal pattern. Only one large move had a timestamped
pre-release survey miss. The earlier UK pricing example remains thin.

## Coverage and limits

The grid retains **641,781** outcomes scoring at least 60 and **113,230** extra
changes at two days. Hybrid accounts for 460,640 of the extremes. Legs, dates and
horizons repeat. Counts below 20 are thin. Only scheduled events evidenced
by the observation day count. One issuer can supply a hit, while a negative
requires coverage of all relevant issuers. This can change the market and
year mix. The [price replay](prices.md) matched every C13 date. The reconstructed
daily controls differed in 685 of 29,406 comparisons, including revisions
to hourly histories. Restoring C13's quartiles changed neither headline result.

## Sources wanted

The [calendar gaps](calendar.md#sources-wanted) include early inflation,
speeches and schedule revisions. Earlier US periods often cover payrolls
alone. [Meeting coverage](meetings.md#sources-wanted) is incomplete in parts
of Asia. Archived Drivers, Seasonality, market tapes and
[reading editions](changes.md#sources-wanted) would improve the replay.
