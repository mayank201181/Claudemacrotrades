# SPX streaks · first sixth gains with VIX below 15

[Scan](../stands_out.md) · [All low-VIX starts and endpoints](t03_paths.csv) · [Each year-end leg](t03_turns.csv) · [Prior states and five closest runs](t03_states.md) · [Closing marks](market_coverage.csv) · [Data receipts](market_sources.csv)

## Signal and timing

- Use the first close on which SPX has risen for six consecutive cash sessions. A flat or down session resets the count. Test VIX strictly below 15 on day six. A later fall in VIX during a longer run cannot qualify it. The last up day is a retrospective calendar check only. Neither that label nor the length of the completed run affects selection.
- **2 Jan 1990–24 Dec 2026.** An earlier SPX history warms the streak counter. Every one of the 9,314 XNYS closes has both prices. Exclude the three VIX-only dates 25 May, 7 Sep and 26 Nov 2026. All counts use this common clock. [exchange_calendars](https://github.com/gerrymanoim/exchange_calendars) 4.13.4 identifies scheduled early closes and the four remaining sessions through 31 Dec 2026. Observed outcomes stop at 24 Dec.
- SPX and VIX use their own reported closing marks on the same date. The VIX mark may follow the cash close. These are descriptive paths. SPX is the price return in %, VIX the change in index points. +1, +5 and +10 start at the signal close and end at that many later joint closes. The 24 Dec low-VIX start has no observed forward close. Benchmarks include the signals and can overlap.
- **Positioning.** CFTC TFF futures only, E-mini S&P 500 code 13874A, leveraged-funds longs less shorts. Use the last release public by the SPX close on the signal date. Allow 15:30 ET publications on full sessions, use the prior day’s information on early closes. Before the first public release on 23 Jul 2010 the position is unknown. Retain the last published report during delays. Of the 1,454 covered low-VIX starts, 21 use a report dated more than 14 days earlier and none of these is a signal. No signal with a known position had a nonnegative net. The five non-short low-VIX starts were 4–10 May 2018.
- **Pre-event state.** Each asset’s controls stop at its previous common close. Its own futures series is used for that split, 13874A for SPX and 1170E1 for VIX. The E-mini screen is a separate signal-day flag for both markets. On early closes, the US 2y control stops at the prior day. DXY always stops at the prior day. [C12 definitions](README.md).
- **Calendar.** Two sixth gains fell on 20–31 Dec. VIX closed at 17.63 on 30 Dec 1991 and 19.93 on 28 Dec 2009. Neither qualifies. The three December low-VIX sixth gains were 16 Dec 1994, 9 Dec 2016 and 14 Dec 2023. All three runs ended on those same dates. Seasonal story unknown.

## Median change · rises / n, +1 / +5 / +10 from the starting close

The short base contains every low-VIX date with a public short. The December base contains all low-VIX closes in the specified calendar interval. An empty event row means there was no qualifying run.

| Low-VIX starts | +1 | +5 | +10 |
| --- | ---: | ---: | ---: |
| SPX % · All | +0.05 · 1,620/2,962 | +0.24 · 1,732/2,962 | +0.48 · 1,831/2,962 |
| SPX % · Sixth gain | −0.06 · 17/42 | +0.23 · 25/42 | +0.56 · 29/42 |
| SPX % · All short | +0.04 · 780/1,448 | +0.25 · 856/1,448 | +0.47 · 905/1,448 |
| SPX % · Sixth gain · short | +0.001 · 11/21 | +0.61 · 17/21 | +0.80 · 19/21 |
| SPX % · 20–31 Dec · all | +0.01 · 55/104 | −0.08 · 50/104 | +0.34 · 68/104 |
| SPX % · 20–31 Dec · sixth | — (n=0) | — (n=0) | — (n=0) |
| VIX points · All | +0.01 · 1,497/2,962 | +0.17 · 1,660/2,962 | +0.27 · 1,712/2,962 |
| VIX points · Sixth gain | −0.02 · 20/42 | +0.42 · 28/42 | +0.44 · 27/42 |
| VIX points · All short | +0.02 · 740/1,448 | +0.19 · 830/1,448 | +0.36 · 858/1,448 |
| VIX points · Sixth gain · short | −0.17 · 9/21 | +0.41 · 11/21 | +0.02 · 11/21 |
| VIX points · 20–31 Dec · all | +0.13 · 63/104 | +0.79 · 80/104 | +0.46 · 67/104 |
| VIX points · 20–31 Dec · sixth | — (n=0) | — (n=0) | — (n=0) |

## Split at the final close on or before 31 Dec

Only one qualifying path crosses year-end. The +10 from 16 Dec 1994 comprised nine sessions through 30 Dec and one through 3 Jan 1995. The base uses exactly nine and one sessions, respectively, for every crossing low-VIX +10 with those leg lengths.

| Series | 16 → 30 Dec | All · first leg | 30 Dec → 3 Jan | All · second leg |
| --- | ---: | ---: | ---: | ---: |
| SPX % | +0.10 | +0.02 · 6/11 | −0.03 | −0.03 · 5/11 |
| VIX points | +0.41 | +1.34 · 11/11 | +1.05 | +0.48 · 6/11 |

The next table separates **every** crossing base by horizon and number of joint sessions on either side of the final December mark. Cells show median change · rises / n. Where the start is already that mark the first leg is empty. [Exact start, 31 Dec mark and end for each path](t03_turns.csv).

| End · sessions before / after | Base | SPX to % | SPX from % | VIX to pt | VIX from pt |
| --- | ---: | ---: | ---: | ---: | ---: |
| +1 · 0 / 1 | All low VIX | No first leg | −0.03 · 6/13 | No first leg | +0.48 · 7/13 |
| +1 · 0 / 1 | 20–31 Dec | No first leg | −0.03 · 6/13 | No first leg | +0.48 · 7/13 |
| +1 · 0 / 1 | E-mini short | No first leg | +0.51 · 4/6 | No first leg | −0.81 · 2/6 |
| +5 · 0 / 5 | All low VIX | No first leg | +0.41 · 8/13 | No first leg | +0.13 · 7/13 |
| +5 · 0 / 5 | 20–31 Dec | No first leg | +0.41 · 8/13 | No first leg | +0.13 · 7/13 |
| +5 · 0 / 5 | E-mini short | No first leg | +0.90 · 4/6 | No first leg | −0.59 · 2/6 |
| +5 · 1 / 4 | All low VIX | −0.45 · 3/13 | +0.14 · 8/13 | +0.46 · 10/13 | +0.01 · 7/13 |
| +5 · 1 / 4 | 20–31 Dec | −0.45 · 3/13 | +0.14 · 8/13 | +0.46 · 10/13 | +0.01 · 7/13 |
| +5 · 1 / 4 | E-mini short | −0.37 · 2/6 | +0.65 · 4/6 | +0.39 · 4/6 | −0.40 · 3/6 |
| +5 · 2 / 3 | All low VIX | −0.35 · 2/13 | +0.24 · 8/13 | +0.72 · 13/13 | +0.07 · 7/13 |
| +5 · 2 / 3 | 20–31 Dec | −0.35 · 2/13 | +0.24 · 8/13 | +0.72 · 13/13 | +0.07 · 7/13 |
| +5 · 2 / 3 | E-mini short | −0.31 · 1/6 | +0.91 · 4/6 | +0.66 · 6/6 | −0.18 · 2/6 |
| +5 · 3 / 2 | All low VIX | −0.66 · 3/15 | +0.13 · 10/15 | +1.13 · 14/15 | +0.04 · 8/15 |
| +5 · 3 / 2 | 20–31 Dec | −0.66 · 3/15 | +0.13 · 10/15 | +1.13 · 14/15 | +0.04 · 8/15 |
| +5 · 3 / 2 | E-mini short | −0.75 · 1/8 | +0.48 · 5/8 | +1.37 · 7/8 | −0.005 · 4/8 |
| +5 · 4 / 1 | All low VIX | −0.36 · 6/15 | −0.03 · 6/15 | +1.24 · 14/15 | +0.48 · 8/15 |
| +5 · 4 / 1 | 20–31 Dec | −0.36 · 6/15 | −0.03 · 6/15 | +1.24 · 14/15 | +0.48 · 8/15 |
| +5 · 4 / 1 | E-mini short | −0.73 · 3/8 | +0.08 · 4/8 | +1.36 · 7/8 | −0.81 · 3/8 |
| +10 · 0 / 10 | All low VIX | No first leg | +1.30 · 10/13 | No first leg | −0.86 · 4/13 |
| +10 · 0 / 10 | 20–31 Dec | No first leg | +1.30 · 10/13 | No first leg | −0.86 · 4/13 |
| +10 · 0 / 10 | E-mini short | No first leg | +1.37 · 5/6 | No first leg | −0.37 · 3/6 |
| +10 · 1 / 9 | All low VIX | −0.45 · 3/13 | +1.18 · 10/13 | +0.46 · 10/13 | −0.82 · 4/13 |
| +10 · 1 / 9 | 20–31 Dec | −0.45 · 3/13 | +1.18 · 10/13 | +0.46 · 10/13 | −0.82 · 4/13 |
| +10 · 1 / 9 | E-mini short | −0.37 · 2/6 | +1.39 · 5/6 | +0.39 · 4/6 | −1.13 · 2/6 |
| +10 · 2 / 8 | All low VIX | −0.35 · 2/13 | +0.88 · 9/13 | +0.72 · 13/13 | −0.44 · 2/13 |
| +10 · 2 / 8 | 20–31 Dec | −0.35 · 2/13 | +0.88 · 9/13 | +0.72 · 13/13 | −0.44 · 2/13 |
| +10 · 2 / 8 | E-mini short | −0.31 · 1/6 | +1.57 · 5/6 | +0.66 · 6/6 | −0.80 · 1/6 |
| +10 · 3 / 7 | All low VIX | −0.66 · 3/15 | +0.39 · 9/15 | +1.13 · 14/15 | −0.37 · 6/15 |
| +10 · 3 / 7 | 20–31 Dec | −0.66 · 3/15 | +0.39 · 9/15 | +1.13 · 14/15 | −0.37 · 6/15 |
| +10 · 3 / 7 | E-mini short | −0.75 · 1/8 | +0.68 · 5/8 | +1.37 · 7/8 | −0.52 · 4/8 |
| +10 · 4 / 6 | All low VIX | −0.36 · 6/15 | −0.24 · 7/15 | +1.24 · 14/15 | −0.68 · 4/15 |
| +10 · 4 / 6 | 20–31 Dec | −0.36 · 6/15 | −0.24 · 7/15 | +1.24 · 14/15 | −0.68 · 4/15 |
| +10 · 4 / 6 | E-mini short | −0.73 · 3/8 | +0.53 · 4/8 | +1.36 · 7/8 | −0.89 · 2/8 |
| +10 · 5 / 5 | All low VIX | −0.14 · 5/14 | +0.38 · 9/14 | +1.29 · 13/14 | −0.10 · 7/14 |
| +10 · 5 / 5 | 20–31 Dec | −0.14 · 5/14 | +0.38 · 9/14 | +1.29 · 13/14 | −0.10 · 7/14 |
| +10 · 5 / 5 | E-mini short | −0.41 · 3/7 | +0.69 · 5/7 | +1.17 · 6/7 | −0.85 · 2/7 |
| +10 · 6 / 4 | All low VIX | −0.19 · 5/13 | +0.14 · 8/13 | +1.26 · 11/13 | +0.01 · 7/13 |
| +10 · 6 / 4 | 20–31 Dec | −0.19 · 5/13 | +0.14 · 8/13 | +1.26 · 11/13 | +0.01 · 7/13 |
| +10 · 6 / 4 | E-mini short | +0.04 · 3/6 | +0.65 · 4/6 | +1.07 · 4/6 | −0.40 · 3/6 |
| +10 · 7 / 3 | All low VIX | +0.16 · 8/13 | +0.24 · 8/13 | +0.92 · 10/13 | +0.07 · 7/13 |
| +10 · 7 / 3 | 20–31 Dec | −0.33 · 3/6 | +0.23 · 4/6 | +1.25 · 6/6 | −0.21 · 3/6 |
| +10 · 7 / 3 | E-mini short | +0.10 · 4/6 | +0.91 · 4/6 | +0.52 · 4/6 | −0.18 · 2/6 |
| +10 · 8 / 2 | All low VIX | +0.21 · 7/12 | +0.11 · 8/12 | +0.91 · 9/12 | +0.14 · 7/12 |
| +10 · 8 / 2 | 20–31 Dec | +0.79 · 2/2 | −0.94 · 1/2 | +1.18 · 2/2 | +0.47 · 2/2 |
| +10 · 8 / 2 | E-mini short | +0.62 · 3/5 | +0.13 · 3/5 | +1.20 · 3/5 | +0.04 · 3/5 |
| +10 · 9 / 1 | All low VIX | +0.02 · 6/11 | −0.03 · 5/11 | +1.34 · 11/11 | +0.48 · 6/11 |
| +10 · 9 / 1 | E-mini short | +0.50 · 2/4 | +0.83 · 3/4 | +1.55 · 4/4 | −1.23 · 1/4 |

## All 42 sixth closes, 1990–2026

The outcome columns are individual changes from the sixth close through **+1 / +5 / +10** joint closes. The E-mini publication column dates the net used. A dash marks unavailable positioning.

| Sixth gain | Final gain | SPX | VIX | TFF public | Net contracts | SPX % | VIX points |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1993-02-04 | 1993-02-04 | 449.56 | 12.29 | — | — | −0.14 / −0.42 / −3.41 | +0.61 / +0.40 / +2.73 |
| 1993-05-04 | 1993-05-05 | 444.05 | 12.14 | — | — | +0.11 / +0.07 / −0.84 | +0.24 / +1.21 / +2.05 |
| 1993-10-15 | 1993-10-15 | 469.50 | 10.87 | — | — | −0.22 / −1.33 / −0.36 | +0.46 / +0.61 / +0.59 |
| 1993-11-01 | 1993-11-01 | 469.10 | 11.78 | — | — | −0.14 / −1.90 / −1.14 | −0.04 / +2.53 / +2.68 |
| 1994-05-19 | 1994-05-19 | 456.48 | 12.33 | — | — | −0.34 / +0.13 / +0.80 | +0.46 / +0.17 / −0.14 |
| 1994-12-16 | 1994-12-16 | 458.80 | 12.79 | — | — | −0.19 / +0.22 / +0.07 | +0.23 / −0.97 / +1.46 |
| 1995-04-10 | 1995-04-10 | 507.01 | 12.79 | — | — | −0.29 / −0.32 / +1.00 | −0.06 / +0.17 / −0.38 |
| 1995-06-19 | 1995-06-19 | 545.22 | 11.21 | — | — | −0.04 / −0.20 / +0.34 | −0.05 / +0.59 / +0.36 |
| 1995-07-10 | 1995-07-10 | 557.19 | 12.19 | — | — | −0.43 / +0.99 / −0.10 | +0.06 / +0.07 / +0.36 |
| 1995-07-27 | 1995-07-27 | 565.22 | 13.18 | — | — | −0.41 / −1.14 / −1.37 | 0.00 / +0.60 / −0.18 |
| 1995-09-06 | 1995-09-14 | 570.17 | 11.65 | — | — | +0.02 / +1.51 / +2.91 | +0.20 / −0.30 / +0.70 |
| 1996-02-12 | 1996-02-12 | 661.45 | 14.69 | — | — | −0.14 / −3.14 / −2.15 | +0.25 / +2.11 / +1.94 |
| 1996-11-11 | 1996-11-11 | 731.87 | 14.04 | — | — | −0.32 / +0.70 / +3.44 | +1.32 / +1.08 / +1.87 |
| 2005-07-14 | 2005-07-15 | 1,226.50 | 10.81 | — | — | +0.12 / +0.04 / +1.40 | −0.48 / +0.16 / −0.29 |
| 2005-09-29 | 2005-09-30 | 1,227.68 | 12.24 | — | — | +0.09 / −2.95 / −4.14 | −0.32 / +2.72 / +4.23 |
| 2005-11-23 | 2005-11-25 | 1,265.61 | 10.96 | — | — | +0.21 / −0.07 / −0.77 | −0.08 / +0.28 / +1.25 |
| 2006-03-17 | 2006-03-17 | 1,307.25 | 12.12 | — | — | −0.17 / −0.33 / −0.95 | −0.33 / −0.93 / −0.73 |
| 2006-10-25 | 2006-10-26 | 1,382.22 | 10.66 | — | — | +0.50 / −1.04 / +0.25 | −0.10 / +0.85 / +0.09 |
| 2006-11-17 | 2006-11-17 | 1,401.20 | 10.05 | — | — | −0.05 / −1.37 / +0.57 | −0.08 / +2.25 / +1.18 |
| 2007-04-10 | 2007-04-10 | 1,448.39 | 12.68 | — | — | −0.66 / +1.59 / +2.21 | +0.81 / −0.54 / +0.44 |
| 2007-06-04 | 2007-06-04 | 1,539.18 | 13.29 | — | — | −0.53 / −1.95 / −0.53 | +0.34 / +1.42 / +0.13 |
| 2012-08-10 | 2012-08-10 | 1,405.87 | 14.74 | 2012-08-10 | −444,124 | −0.13 / +0.87 / +0.37 | −1.04 / −1.29 / +0.44 |
| 2013-01-23 | 2013-01-25 | 1,494.81 | 12.46 | 2013-01-18 | −413,090 | 0.00 / +0.48 / +1.16 | +0.23 / +1.86 / +0.95 |
| 2013-03-08 | 2013-03-11 | 1,551.18 | 12.59 | 2013-03-08 | −304,631 | +0.32 / +0.61 / +0.37 | −1.03 / −1.29 / +0.98 |
| 2013-07-11 | 2013-07-15 | 1,675.02 | 14.01 | 2013-07-08 | −235,972 | +0.31 / +0.86 / +0.91 | −0.17 / −0.24 / −1.04 |
| 2013-09-10 | 2013-09-11 | 1,683.99 | 14.53 | 2013-09-06 | −313,466 | +0.31 / +1.23 / +0.80 | −0.71 / 0.00 / −0.45 |
| 2014-04-22 | 2014-04-22 | 1,879.55 | 13.19 | 2014-04-18 | −375,512 | −0.22 / −0.06 / −0.63 | +0.08 / +0.52 / +0.61 |
| 2014-06-20 | 2014-06-20 | 1,962.87 | 10.85 | 2014-06-20 | −457,202 | −0.01 / −0.10 / +0.75 | +0.13 / +0.41 / +0.48 |
| 2016-12-09 | 2016-12-09 | 2,259.53 | 11.75 | 2016-12-09 | −250,537 | −0.11 / −0.06 / +0.19 | +0.89 / +0.45 / −0.31 |
| 2017-02-14 | 2017-02-15 | 2,337.58 | 10.74 | 2017-02-10 | −239,875 | +0.50 / +1.08 / +2.50 | +1.23 / +1.00 / +1.80 |
| 2017-05-25 | 2017-05-26 | 2,415.07 | 9.99 | 2017-05-19 | −223,038 | +0.03 / +0.99 / +0.69 | −0.18 / −0.24 / +0.71 |
| 2017-09-01 | 2017-09-01 | 2,476.55 | 10.13 | 2017-09-01 | −72,686 | −0.76 / +0.47 / +1.10 | +2.10 / +0.60 / +0.02 |
| 2017-10-03 | 2017-10-05 | 2,534.58 | 9.51 | 2017-09-29 | −284,130 | +0.12 / +0.63 / +0.98 | +0.12 / +0.57 / +0.80 |
| 2017-10-20 | 2017-10-20 | 2,575.21 | 9.97 | 2017-10-20 | −185,452 | −0.40 / +0.23 / +0.49 | +1.10 / −0.17 / −0.83 |
| 2018-01-09 | 2018-01-09 | 2,751.29 | 10.08 | 2018-01-05 | −153,031 | −0.11 / +1.86 / +3.13 | −0.26 / +1.83 / +1.39 |
| 2019-04-04 | 2019-04-08 | 2,879.39 | 13.58 | 2019-04-03 | −142,568 | +0.46 / +0.31 / +0.89 | −0.76 / −0.56 / −1.49 |
| 2023-06-15 | 2023-06-15 | 4,425.84 | 14.50 | 2023-06-09 | −576,131 | −0.37 / −1.75 / +0.55 | −0.96 / −1.06 / −0.91 |
| 2023-11-06 | 2023-11-08 | 4,365.98 | 14.89 | 2023-11-03 | −231,153 | +0.28 / +1.04 / +4.15 | −0.08 / −0.13 / −1.48 |
| 2023-12-14 | 2023-12-14 | 4,719.55 | 12.48 | 2023-12-08 | −353,424 | −0.01 / +0.58 / +1.07 | −0.20 / +1.17 / −0.03 |
| 2024-01-25 | 2024-01-25 | 4,894.16 | 13.45 | 2024-01-19 | −298,679 | −0.07 / +0.25 / +2.12 | −0.19 / +0.43 / −0.66 |
| 2024-07-09 | 2024-07-10 | 5,576.98 | 12.51 | 2024-07-08 | −276,301 | +1.02 / +1.62 / −0.38 | +0.34 / +0.68 / +2.21 |
| 2024-11-25 | 2024-11-26 | 5,987.37 | 14.60 | 2024-11-22 | −251,531 | +0.57 / +1.04 / +0.79 | −0.50 / −1.30 / −0.42 |
