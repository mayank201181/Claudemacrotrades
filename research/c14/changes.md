# Reading changes before an event

[The full grid](README.md) keeps each C13 extreme in its original score band.
It adds a separate `change` cohort. Select readings and measure their 2-, 5- and
10-session paths **before** looking up upcoming events. This preserves a
comparison group of similar changes with no known event on monitored calendars.
Every cohort gets the same individual, pair and three-or-more comparisons.

For catalyst 6 a reading must have changed **and** a meeting, speech or relevant
release must be approaching under [rules 1 and 2](calendar.md). An event must be
known at observation, still ahead of entry and within ten weekdays of observation.
A single positive calendar suffices. A calendar negative requires both kinds
assessed. If the reading classification or overall event status is unknown, the
observation stays in its unfiltered cell and leaves both arms of this comparison.
Calendar coverage can be sparse even when the reading is easy to identify.

## Coverage before the calendar check

The final column is the separate cohort. It includes 101,101 retained sub-60
changes outside CFTC and the 12,129 CFTC observations described below. All
readings in the table have a two-session return. The separate cohort retains
113,136 five-session and 113,058 ten-session returns. An extreme with an
unknown change stays in the study. A sub-60 reading with an unknown change
cannot enter the separate cohort.

| Source | C13 extremes | Changed | No change | Unknown | Separate cohort |
| --- | ---: | ---: | ---: | ---: | ---: |
| Analogs | 55,864 | 42,515 | 13,346 | 3 | 27,115 |
| CFTC | 4,580 | 2,156 | 2,424 | 0 | 12,129 |
| Countries | 73,341 | 17,439 | 55,902 | 0 | 15,782 |
| Hybrid | 460,640 | 439,414 | 21,226 | 0 | 35,108 |
| Moves | 9,203 | 8,521 | 675 | 7 | 4,867 |
| Scanner | 8,288 | 4,138 | 4,122 | 28 | 225 |
| Technicals | 23,307 | 10,014 | 12,574 | 719 | 515 |
| Trend | 6,558 | 3,996 | 2,549 | 13 | 17,489 |
| **Total** | **641,781** | **528,193** | **112,818** | **770** | **113,230** |

Hybrid contributes most of these observations. Its native transition and
surge or drop labels make the change flag common. For many of those cells,
catalyst 6 simply tells us whether a scheduled event is coming.

## Public CFTC reports

Use the [pinned dashboard history](../c13/editions.json) and
[C13's report and release code](../c13/cftc.py) for all 38 contracts. The CFTC
Public Reporting futures-only sources are
[financial traders](https://publicreporting.cftc.gov/resource/gpe5-46if.csv),
[disaggregated](https://publicreporting.cftc.gov/resource/72hh-3qpy.csv) and
[legacy](https://publicreporting.cftc.gov/resource/6dca-aqww.csv). The 2006
start supplies history. Respect C13's first public history dates in 2010, holiday
delays, excluded corrections and late or stale report rules. Use the New York
release day at 15:30 for the calendar check, including Scanner CFTC rows.
Keep the C13 settlement convention. For instance, NY-roll FX can use that
close. Earlier settlements, early equity closes and fixings wait for a later
observation.

- Evaluate each participant group on each available report. Require the latest
  observation in each of 156 consecutive weeks. A Wednesday can replace a Monday
  only after Wednesday's report becomes public.
- A strict change of sign versus either the previous print or the nearest
  prior-week print takes precedence. Touching zero or crossing a percentile
  boundary alone does not qualify.
- Otherwise take the largest absolute move over one, two or three weeks,
  divided by the sample standard deviation of changes over that same span
  within the preceding 155 weekly observations. Use the nearest-week report
  for the one-week numerator and the weekly chart for the other two. Require
  at least 2σ before rounding. Ignore zero variance. In a tie take the shorter
  span. Score as in C11, which uses one- and four-week inputs even when the
  alert comes from two or three weeks.
- For a C13 extreme mark the change on the original winning group and preserve
  the original signal direction. For the extra sample use the new sign at
  a flip or the sign of the qualifying move. A positive yen move is positive
  in JPYUSD, even if the displayed instrument is USDJPY.

[The extra replay](changes.py) applies ten-session spacing per contract and
participant, starting from the first eligible change. Keep the lock even if the
calendar is empty or the outcome later proves unusable. Skip any retained C13
extreme for that exact contract, group and observation. Replace the original
sub-60 CFTC rows with this independent replay. It can recover a quieter group,
a reading without a native C11 label, or a high score outside the original
retained sample.

The result is 12,129 extra CFTC readings from 7,419 distinct contract and
report-date pairs. Of those readings, 7,345 scored below 60 and 4,784 scored
at least 60. The mutually exclusive triggers were 3,854 net flips, 4,403
one-week, 1,550 two-week and 2,322 three-week moves. The first release was
7 May 2010 and the last with a measurable two-session path was 11 December
2026. Among the extra readings 1,391 also appear in C13's sub-60 archive.
Their scores, entry dates, 60-session risk and available returns at each
horizon agree at export precision.

**Yen example.** The extra sample contains 27 long-to-short flips in the
leveraged and legacy non-commercial yen series. Checking the BoJ alone,
six readings on four release dates preceded a known BoJ event, nine had
none in the monitored window and 12 lacked sufficient schedule evidence.
All six qualifying readings scored below 60. This is thin. The full grid
also counts US events for this dollar pair.

The two readings dated 23 October 2012 both flipped long to short. The
Friday 26 October publication preceded the Tuesday 30 October BoJ decision
on [the advance schedule](calendar_boj.md) announced 21 December 2011,
as well as US payrolls on 2 November. Events 1000388 and 1000389 illustrate
two qualifying readings of one market path. Overlap makes raw counts a
poor measure of independent evidence.

For this illustration, select `id=JPY` on the C13 map and `metric` in
`lev` and `nc` in the additional sample. Require `net_flip` and direction −1.
Use `events_for({"instrument": "JPY"}, calendar, release_date, after=entry_date)`
to isolate the BoJ. Take the usual C13 market-year baseline for JPYUSD over the
years represented in those 27 readings. Each number below gives the median
in horizon σ with up / down counts. Positive is a stronger yen.

| Sessions | BoJ ahead, n 6 thin | No BoJ, n 9 thin | All flips, n 27 | Daily median, n 2,577 |
| --- | ---: | ---: | ---: | ---: |
| 2 | +0.14 (3/3) | +0.85 (6/3) | −0.01 (13/14) | −0.03 |
| 5 | −0.47 (0/6) | +0.14 (7/2) | −0.12 (11/16) | −0.06 |
| 10 | +0.02 (3/3) | +0.59 (6/3) | −0.10 (13/14) | −0.05 |

The five-day pattern disappears on either side of that horizon. The six positives
and nine negatives represent only four and seven distinct dates respectively.

## Other dashboard readings

Use the C13 retained alerts, keeping their original cooldown, score and
direction. Count published `FLIP`, `SURGE` and `DROP` labels. Their meanings
are native to each tab, including state transitions, one-day Moves and C11
monthly surges or drops. Also count absolute published `chg_1w_sd` of at
least 2. C11 can award a higher priority label even on a large weekly move.
Scanner's CFTC alerts use this same Scanner rule. The separate CFTC tab
is where the stricter net-position test runs across all participant groups.
[The weekly replay](changes_weekly.py) recovers this omitted field with C13's
prefix scorers. Require a match on source, instrument ID, metric, label, score,
observation date and, for H4, UTC bar end. Keep unmatched fields unknown.
Hybrid has no weekly field. A sub-60 reading enters the separate sample only
with a positive change classification.

Across 209,002 original readings eligible for this field replay, 207,529
matched exactly and 25,783 of those matches revealed a large weekly move.
Of the 1,473 unmatched readings, 1,358 were Technicals (including 1,320 H4),
48 Moves, 48 Scanner, 16 Trend and three Analogs. The three Analogs scores
differed from the archive by 0.1 point. No score tolerance was used. Every
Scanner CFTC row matched.

## Rebuild

Use the [C13 archive and prices instructions](prices.md) to prepare `$WORK`
outside git. Reuse the same pinned `analogs-data`, `countries-data` and
`cftc-data` under `$WORK/inputs` and the C13 market caches. The first command
also accepts repeated `--source` options for independent reruns of `analogs`,
`countries`, `technicals`, `trend` or `feeds` (Moves and Scanner).

```sh
python -m research.c14.changes_weekly --c13 "$C13" --work "$WORK"
python -m research.c14.changes --c13 "$C13" --work "$WORK" --out "$OUT"
```

In scratch, `changes_overlay.csv` contains one classification per original
event. A blank change means assessed and absent. The literal `unknown`
means unclassified. The final tags preserve this distinction with `changed`
equal to 0 or −1. The additional CFTC outcomes in `changes.csv` start at
event 1000001. The C13 outcome map and risk and excursion conventions apply
throughout. Only derived flags and results leave scratch.

The dated 16 December 2026 CFTC response files requested by C13 had these
SHA-256 checksums. Later revisions can change the bytes.

| File under `cache/cftc` | SHA-256 |
| --- | --- |
| `disagg-2026-12-16.csv` | `f3982688b0de3a4ac0ce74f7b8334488f4cb55746a8f2a1e3d69ab9f7812b74d` |
| `legacy-2026-12-16.csv` | `eaeb78ae684deb3e74cbf3df3a988ae7728f6dbba254391a8de44b1c427e8fe1` |
| `tff-2026-12-16.csv` | `b5263a0e65c9a924704490f36b569cc593eaffa05a6180548d0e9c968c4d05ea` |

## Sources wanted

Full time-stamped source editions, including corrections and old hourly candle
windows, would narrow the uncertainty. [Public tape revisions](prices.md) can
affect even an exact match on the rounded C11 score. Verified ICE MOVE data
and the Bundesbank ten-year yield for the US–German spread remain gaps in
the C13 source universe. Published calendars cover only part of the reading
history. An unknown comparison says nothing about what would have followed
a change with or without an event.
