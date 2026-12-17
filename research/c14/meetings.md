# Central bank meetings · Does a large prior move reverse?

**No consistent reversal.** Five sessions after the decision, the currency
reversed in **187/397** large moves (47.1%), against **1,276/2,614** smaller
moves (48.8%) and **1,463/3,011** overall (48.6%). The corresponding median
moves in the prior direction were +0.056σ, +0.024σ and +0.032σ. The two- and
ten-session comparisons also sit close to the unconditional meeting rate.
These are overlapping observations across currencies exposed to a common USD leg.

[Every meeting](https://github.com/mayank201181/Claudemacrotrades/blob/astra/c14-catalyst-data/research/c14/results/meetings.csv)
· [Coverage by bank](https://github.com/mayank201181/Claudemacrotrades/blob/astra/c14-catalyst-data/research/c14/results/meetings_coverage.csv)
· [Download the splits](https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/astra/c14-catalyst-data/research/c14/results/meetings_splits.csv.gz)
· [Conditional Attention study](study.md)

Each entry below is reversals / eligible meetings. Reversal means a strictly
opposite sign to the five-session move into the decision. A flat endpoint
stays in the denominator. The first post-release mark counts as session one.

| Prior move, either direction | 2 sessions | 5 sessions | 10 sessions |
| --- | ---: | ---: | ---: |
| All | 1,467/3,011 | 1,463/3,011 | 1,470/3,005 |
| ≥1.5σ | 196/397 | 187/397 | 194/397 |
| <1.5σ | 1,271/2,614 | 1,276/2,614 | 1,276/2,608 |
| Lower tercile | 475/974 | 485/974 | 485/971 |
| Middle tercile | 496/1,010 | 486/1,010 | 478/1,007 |
| Upper tercile | 496/1,027 | 492/1,027 | 507/1,027 |
| ≥1.5 daily σ | 760/1,560 | 748/1,560 | 771/1,560 |
| <1.5 daily σ | 707/1,451 | 715/1,451 | 699/1,445 |

The 5d large-move counts in chronological halves were 96/198 and 91/199,
against 614/1,307 and 662/1,307 for smaller moves and 709/1,504 and
754/1,507 for all dates. Each sample splits at its own middle observation,
keeping tied dates in the second half.

## Decisions, surprises and sensitivity checks

These 5d splits describe realized outcomes. The announcement and its
surprise are unavailable when measuring a run-up. A survey miss means
any difference from the recorded forecast. Most forecasts are archival,
and very few misses have timestamped pre-release evidence.

| Sample | ≥1.5σ | <1.5σ | All sizes |
| --- | ---: | ---: | ---: |
| Hike | 21/51 | 158/362 | 179/413 |
| Hold | 138/285 | 925/1,873 | 1,063/2,158 |
| Cut | 22/51 | 149/279 | 171/330 |
| Survey miss | 11/30 | 84/180 | 95/210 |
| Survey match | 119/254 | 868/1,741 | 987/1,995 |
| Pre-release survey miss | 0/1 thin | 6/12 thin | 6/13 thin |
| Pre-release survey match | 14/22 | 75/135 | 89/157 |
| C12 pricing miss ≥12.5 bp | 5/14 thin | 56/113 | 61/127 |
| C12 pricing gap <12.5 bp | 67/151 | 543/1,086 | 610/1,237 |
| Decision date confirmed by the prior close | 58/127 | 515/1,030 | 573/1,157 |
| NY 17 FX only | 119/253 | 818/1,687 | 937/1,940 |
| Starting after the first post-release mark | 187/397 | 1,276/2,613 | 1,463/3,010 |

Cuts illustrate the horizon problem. At 2d, 28/51 large moves reversed
against 135/279 smaller moves and 163/330 overall. The gap changes sign by
5d. The apparent tendency toward continuation on 5d survey misses has only
one large move with a verified pre-release forecast. Treat any n below 20
as **thin**, including individual halves.

## Sterling

| All BoE decisions | ≥1.5σ | <1.5σ | All sizes |
| --- | ---: | ---: | ---: |
| 2 sessions | 17/29 | 89/192 | 106/221 |
| 5 sessions | 13/29 | 83/192 | 96/221 |
| 10 sessions | 14/29 | 89/192 | 103/221 |

The short-lived difference at 2d comes mainly from *falls* into the meeting.
After large declines GBP bounced on 13/21, against 41/101 smaller declines
and 54/122 overall. After large rises GBP fell on 4/8 (thin), against 48/91
smaller rises and 52/99 overall.

[The earlier study](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/study.md)
measured *falls* at day +1, equivalent to 2d here. Rechecking its 2000–26
sample gives 429/857 after a rise versus 486/959 otherwise, including five
flat weeks, or 915/1,816 overall. The UK 9/10 versus 6/11 (15/21 overall)
uses the original D03 FX history and selects hikes with ≥70% priced across
all pricing proxies. Both sides are thin. From 2005 the same screen gives
8/8 versus 6/10 (14/18 overall, all thin). Restricting to ≥1.5σ leaves
**1/1 versus 1/2** (2/3 overall, all thin). Size cannot resolve this example.

## Methods and files

- **Coverage.** The public [event library](../../supabase/migrations/016_event_library.sql) specifies
  19 policy event types for these banks. No complete 2005–26 historical export
  was present. The reconstruction covers 3,017 dated events through 16 December
  2026. Four flat pre-moves have no sign. Two more events lack 2d/5d endpoints,
  eight lack 10d. The 19-bank sample spans ten G10 currencies plus China,
  India, Indonesia, Korea, Malaysia, the Philippines, Singapore, Taiwan and
  Thailand. Each row names its source. The census never feeds the historical
  Attention calendar. `dated_schedule` requires an exact decision day already
  in the [advance calendar](calendar.md) by the pre-close, excluding speeches.
- **Prices.** Report USD per home unit, with DXY for the Fed and offshore CNH
  for the one-year LPR. Use 17:00 New York bars for 12 FX series. For nine
  series use hourly Yahoo closes in December after overlap checks. DXY is
  a daily proxy. INR, IDR, KRW, MYR and PHP use ECB crosses around 14:15
  Frankfurt. TWD uses the H.10 noon NY fixing, published later. These are
  dated price comparisons and cannot establish real-time availability of
  each fix. `NY17` excludes DXY and the official fixes.
- **Timing.** Start at the last mark strictly before the release. For
  supplements without a clock assume the designated same-day FX cut follows
  the announcement. Skip 55 coincident NZD rolls and the ambiguous same-day
  IDR fixing on 22 September 2017, when the C03 timestamp is an upper bound.
  Count observed sessions, allowing at most seven days to a neighbouring
  mark and 14 between prices. `inclusive` runs to the h-th post-release
  close. `after` starts at the first post-release close and counts h further
  closes. `plus` starts before the decision and ends with `after` for
  comparison to C12's +h results.
- **Size.** `pre_sd` divides the five-session simple return by the sample
  standard deviation of 20 daily returns through the pre-close times √5.
  Use absolute size for the threshold. `daily_big` omits √5. `T1`–`T3`
  compare size with the preceding 756 sessions in that market (minimum 120).
  `meeting_T1`–`meeting_T3` use all meeting sizes per bank retrospectively.
- **Results.** In the splits select `group=all`, `clock=inclusive`,
  `prior=both`, `stratum=all` for the first table. Each cell has the same
  group's unfiltered size baseline in `base_*`. Returns are in percent or
  divided by pre-close 60-day volatility times √h (√(h+1) for `plus`).
  `up` and `down` count rises and falls in the home FX quote. `aligned_sd` is the median
  after orienting to the prior sign. `mfe_sd` and `mae_sd` are median best
  and worst excursions in that direction, including zero. `survey_bp`
  measures actual less forecast. `market_bp` measures actual less C12
  estimated pricing. The 12.5 bp cutoff is a half-step sensitivity.
- **Rebuild.** Use the [README instructions](README.md), plus
  `python -m pip install pyarrow==22.0.0` for Parquet. The
  [source pins](meetings_pins.csv) record URLs, retrieval times and SHA-256
  hashes. The [script](meetings.py) checks the pre-date, day +1, day +5
  and three returns against all 1,424 C12 decisions in scope. The historical
  9/10 and 6/11 use C12 rows with `event=GB_BOE`, `d03_passes=1` and complete
  `d03_fx_5d_pct` and `d03_fx_1_pct`.

## Sources and gaps

[The reconstruction](meetings_sources.py) takes seven banks from C12 and
additional countries from [C03](https://github.com/mayank201181/Claudemacrotrades/tree/9d8052a742960f610468e3fbab950ae261984177/research/c03).
It retains their scheduled classifications, including C12's exclusion of
14 March 2011 as an emergency and inclusion of 4 August 2011 despite both
BoJ meetings ending early. Supplements include WorldCentralBanks, Korean
minutes, Foresight Saga Nordic announcements, RBI statements, cbtone,
Investing calendars and the [Weiland and Yeo meeting archive](https://github.com/henryrweiland/Central-Bank-Meeting-Dates/tree/944e8194ca42e0a3026c7fafffef737976799d22)
for Thailand and early India (*Who's the Leader? Evaluating International
Monetary Policy Spillovers*, Stanford Undergraduate Economic Review 13(1)).
Where needed, BIS effective rate changes on the listed day or following day
classify an independently dated decision. Lags and instrument changes can
affect those labels. There are 111 events without a comparable action,
including Singapore's exchange-rate framework and some BoJ decisions.

## Sources wanted

An official historical library export, dated calendar revisions, contemporaneous
surveys, exact announcement clocks and comparable local closes would help.
Gaps remain before 2012 for Indonesia and March 2014 for Taiwan. Early RBI
quarterly coverage is incomplete. The monthly LPR series begins in August
2019. Some late MAS and BNM dates rely on secondary calendars. Direct official
archives for Indonesia, Taiwan, India, Thailand, Singapore, Norway and Sweden
were blocked. Central Bank News, GOV.UK, Hugging Face and Kaggle were also
unavailable. Some GitHub searches failed and the broader monetary statement
database required access by request. Missing events have no imputed dates.
