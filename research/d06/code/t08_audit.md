# 08 · Singapore core CPI, survey coverage and MAS

[Scan](../stands_out.md) · [Dated releases](t08_coverage.csv) · [Pre-event states](t08_states.md) · [Source register](t08_sources.csv) · [Reuters archive receipt](t02_sources.csv) · [Independent intraday check](t08_clock.csv)

**The first move offers little evidence for chasing it.** Simultaneous headline news and broad dollar moves both matter. Of the 18 core misses with a separate headline forecast, 16 missed both. The historical forecasts have mixed provenance. The named survey evidence alone has no directional surprise.

## What is observable

Each release covers the previous month. The sample runs from the first available Singapore core YoY entry on 23 Aug 2022 through 23 Nov 2026 (52 releases). The reference range is Jul 2022 to Oct 2026. The XAUUSD-Calendar-Agent archive supplies 47 actuals through Jun 2026 and 39 numerical forecasts. It omits the underlying provider and survey method. All 48 scheduled entries through Jul 2026 show 13:00 SGT. The archive code gives GMT+8 as the default. The same time is assumed on the Aug and Sep reports, and independently scheduled at 05:00 UTC in Oct and Nov. The seven differences versus the later AsiaDecoded SingStat core series are marked in the ledger. The study keeps the release reports.

A **named survey** appears once. Taiwan’s Central News Agency on 24 Sep 2026 says the 23 Sep print matched Bloomberg at 2.2% YoY. A 23 Sep Business Recorder headline calls it above forecast without identifying the comparison. This scan uses the named survey. Two other inferred matches come from FastBull citing Reuters on 23 Jan and Reuters on 23 Jul 2026. Each match assumes equality to the published precision. Sina on 23 Apr 2025 and FastBull on 24 Nov 2025 and 24 Aug 2026 give explicit estimates. A separate Trading Economics (TE) archive supplies the 23 Oct 2026 consensus.

**Pre-release evidence.** The snapshots immediately preceding each Jan–Jun 2026 print have just one numerical core forecast, 1.7% on 24 May for 25 May. The next snapshot before the June release leaves the field empty despite the final calendar showing 1.6%. On 23 Oct, the 04:43 UTC snapshot gives a 2.3% consensus and a separate 2.4% forecast before the 05:00 UTC release of 2.0%. Only these two events have numerical estimates independently visible beforehand. Neither establishes the panel composition or median. The source register gives commit times for these checks.

Direction only comes from Reuters metadata on 23 Apr 2024 and 23 Mar 2026 and a Reuters headline mirror on 23 Nov 2026. The last item is used only for “below forecast” and is excluded from the numerical panel. No comparator was recovered on 25 Aug 2025, 23 Feb or 23 Apr 2026. The surprise is the reported core YoY less the core estimate in percentage points. The prior value, headline and separate TE forecast never fill a missing estimate.

On 18 Dec at 18:13 UTC the TE archive scheduled November core CPI for 23 Dec at 05:00 UTC (13:00 SGT), with a 1.6% YoY forecast, 1.5% prior and no consensus. The AsiaDecoded calendar also gives 23 Dec at 13:00 SGT as expected.

## Returns and samples

USDSGD % from the last 17:00 New York close before the event to the 17:00 close on its Singapore date (D0) and to the fifth session after D0 (+5, six closes in total). Intraday changes in spot bp start at the last minute close before 13:00 SGT and end at 13:01 or 13:15. The second leg runs from 13:01 to 13:15 SGT. Entries show **median · number higher / observations**. Higher means a weaker SGD. Samples overlap. Numeric coverage ends on 23 Oct 2026.

| Survey or prior snapshot | n | 15 min bp | D0 % | +5 % |
| --- | ---: | ---: | ---: | ---: |
| 2026-05-25 · Calendar forecast | 1 | +0.94 · 1/1 | −0.23 · 0/1 | −0.07 · 0/1 |
| 2026-09-23 · CNA Bloomberg survey match | 1 | −0.47 · 0/1 | +0.40 · 1/1 | +0.21 · 1/1 |
| 2026-10-23 · TE pre-release consensus | 1 | −0.08 · 0/1 | +0.06 · 1/1 | +0.07 · 1/1 |

| Core versus estimate | n | 15 min bp | D0 % | +5 % |
| --- | ---: | ---: | ---: | ---: |
| Calendar only · Below | 17 | +3.10 · 17/17 | −0.01 · 8/17 | +0.08 · 10/17 |
| Calendar only · In line | 7 | −0.22 · 3/7 | −0.02 · 3/7 | −0.06 · 2/7 |
| Calendar only · Above | 15 | −1.44 · 3/15 | −0.07 · 6/15 | −0.14 · 7/15 |
| All numeric · Below | 20 | +2.68 · 19/20 | +0.04 · 11/20 | +0.08 · 12/20 |
| All numeric · In line | 10 | −0.35 · 4/10 | +0.03 · 5/10 | −0.15 · 3/10 |
| All numeric · Above | 16 | −2.37 · 3/16 | −0.11 · 6/16 | −0.17 · 7/16 |
| Including direction only · Below | 22 | +2.68 · 20/22 | +0.04 · 12/22 | +0.08 · 14/22 |
| Including direction only · In line | 10 | −0.35 · 4/10 | +0.03 · 5/10 | −0.15 · 3/10 |
| Including direction only · Above | 17 | −1.44 · 4/17 | −0.16 · 6/17 | −0.14 · 8/17 |
| Avoid MAS through +5 · Below | 18 | +2.37 · 17/18 | +0.06 · 11/18 | +0.08 · 11/18 |
| Avoid MAS through +5 · In line | 8 | −0.35 · 3/8 | +0.03 · 4/8 | −0.06 · 3/8 |
| Avoid MAS through +5 · Above | 14 | −3.50 · 1/14 | −0.16 · 5/14 | −0.07 · 7/14 |

### Separate the first minute from subsequent moves

Intraday changes in spot bp start at the last minute close before 13:00 SGT and end at 13:01 or 13:15. The second leg runs from 13:01 to 13:15 SGT. The final two columns also start immediately before 13:00 SGT and run through the NY 17:00 closes on D0 and five sessions later. The difference from prior-close returns includes the move into the release. A change in hit rate across anchors cannot establish a reversal.

| Core | n | First minute bp | Next 14 min bp | First 15 min bp | 13:00 to D0 % | 13:00 to +5 % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Below | 20 | +2.06 · 19/20 | −0.07 · 9/20 | +2.68 · 19/20 | +0.06 · 15/20 | +0.12 · 14/20 |
| In line | 10 | −0.20 · 5/10 | −0.74 · 4/10 | −0.35 · 4/10 | +0.06 · 6/10 | −0.08 · 4/10 |
| Above | 16 | −2.28 · 2/16 | +0.19 · 8/16 | −2.37 · 3/16 | −0.09 · 6/16 | −0.01 · 8/16 |

The OANDA mirror timestamps one-minute bars at the start in Unix seconds. The 12:59 bar is the last pre-release mark. All 52 releases have exact 13:00, 13:01, 13:15 and 14:00 SGT boundaries with positive activity. Median activity in the 12:59 and 13:00 bars was 31 and 60 respectively. The vendor volume field is an activity check only. All 52 release-day daily closes match the last minute close at or before NY 17:00 (max lag 3 minutes). One bp equals 0.01% of spot. These marks omit the spread and latency.

The Yahoo SGD=X return over 13:00–14:00 SGT differs from OANDA by a median absolute 0.31 bp and max 0.92 bp over 24 releases from 23 Dec 2024 through 23 Nov 2026. The 13:00–13:15 check covers only 23 Oct and 23 Nov 2026 (max gap 0.23 bp). Both feeds show small declines on both dates despite the soft readings. The optional `python code/t08.py --check-yahoo` checks against Yahoo while its rolling history is available. Normal replay uses the saved derived Yahoo changes.

## Policy calendar

USDSGD % from the last 17:00 New York close before the event to the 17:00 close on its Singapore date (D0) and to the fifth session after D0 (+5, six closes in total). The 15-minute window runs from just before 13:00 SGT to 13:15. The labels refer to the **CPI release month** relative to the calendar month of an actual MAS statement. Before and after mean exactly one month apart. Other means neither same nor adjacent. This is a retrospective grouping. Six of the 13 same-month numerical comparisons include a statement between release and +5. April and October decisions often precede the release.

| Core versus estimate | n | 15 min bp | D0 % | +5 % |
| --- | ---: | ---: | ---: | ---: |
| Before · Below | 6 | +1.98 · 6/6 | +0.12 · 5/6 | +0.54 · 5/6 |
| Before · In line | 4 | +0.70 · 2/4 | −0.12 · 1/4 | −0.02 · 2/4 |
| Before · Above | 4 | −5.01 · 0/4 | −0.08 · 2/4 | +0.22 · 3/4 |
| Same · Below | 6 | +2.23 · 5/6 | −0.04 · 2/6 | −0.10 · 3/6 |
| Same · In line | 2 | −0.16 · 1/2 | −0.28 · 1/2 | −0.77 · 0/2 |
| Same · Above | 5 | +1.49 · 3/5 | +0.03 · 3/5 | −0.19 · 2/5 |
| After · Below | 7 | +4.92 · 7/7 | −0.01 · 3/7 | −0.07 · 3/7 |
| After · In line | 1 | +1.70 · 1/1 | +0.07 · 1/1 | −0.06 · 0/1 |
| After · Above | 5 | −3.29 · 0/5 | −0.16 · 1/5 | −0.14 · 2/5 |
| Other · Below | 1 | +9.34 · 1/1 | +0.18 · 1/1 | +0.53 · 1/1 |
| Other · In line | 3 | −3.61 · 0/3 | +0.10 · 2/3 | −0.06 · 1/3 |
| Other · Above | 2 | −8.54 · 0/2 | −0.36 · 0/2 | −0.92 · 0/2 |

The 18 Dec Economic Atlas calendar puts the next statement **by** 29 Jan 2027. December would be a month before a January decision. Of the six previous misses in that group, only one was a December print. DXY moved in the same direction as USDSGD in all six through +5. DXY uses its own daily closes on the same start and end dates, without filling gaps.

| Soft release | Next statement | Prior NY close | +5 end | D0 % | +5 % | DXY +5 % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2023-03-23 | 2023-04-14 | 2023-03-22 | 2023-03-30 | −0.27 | −0.19 | −0.21 |
| 2023-09-25 | 2023-10-13 | 2023-09-22 | 2023-10-02 | +0.08 | +0.58 | +1.25 |
| 2024-12-23 | 2025-01-24 | 2024-12-20 | 2024-12-31 | +0.17 | +0.76 | +0.81 |
| 2025-03-24 | 2025-04-14 | 2025-03-21 | 2025-03-31 | +0.16 | +0.50 | +0.12 |
| 2025-09-23 | 2025-10-14 | 2025-09-22 | 2025-09-30 | +0.07 | +0.60 | +0.45 |
| 2026-06-23 | 2026-07-27 | 2026-06-22 | 2026-06-30 | +0.26 | +0.04 | +0.17 |

### Statement dates separately

USDSGD % from the last 17:00 New York close before the event to the 17:00 close on its Singapore date (D0) and to the fifth session after D0 (+5, six closes in total). HuwaWei’s MAS policy tracker supplies the announced stance from 11 Apr 2006 to 14 Oct 2026, including three off-cycle actions. The 43 dates through 2024 also match WorldCentralBanks. Macrodrive confirms the four 2026 dates. The 08:00 SGT assumption assigns days only. Policy stances describe decisions, irrespective of what had been priced. The matched period starts on 23 Aug 2022. CPI and policy samples can overlap.

| Action | n | D0 % | +5 % |
| --- | ---: | ---: | ---: |
| From 2006 · tighten | 15 | −0.32 · 2/15 | −0.43 · 5/15 |
| From 2006 · unchanged | 26 | +0.06 · 13/26 | −0.03 · 11/26 |
| From 2006 · ease | 10 | −0.24 · 3/10 | −0.21 · 4/10 |
| During CPI coverage · tighten | 3 | −0.10 · 1/3 | −0.67 · 1/3 |
| During CPI coverage · unchanged | 10 | +0.21 · 6/10 | +0.30 · 6/10 |
| During CPI coverage · ease | 2 | −0.47 · 0/2 | −0.40 · 1/2 |

## Conditioning within surprise direction

USDSGD % from the last 17:00 New York close before the event to the 17:00 close on its Singapore date (D0) and to the fifth session after D0 (+5, six closes in total). Each pair below is D0 then +5. Price and yield changes are split at zero, trends at the indicated moving average and RV at the prior annual median. The domestic 2y uses SGS benchmark dealer buying yields. All 706 overlapping daily observations from the two archives agree. No separate SGD leveraged-funds contract was identified in CFTC TFF.

| Prior state | Bucket | Below D0 | Below +5 | In line D0 | In line +5 | Above D0 | Above +5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5 sessions | Above | +0.07 · 6/11 | +0.15 · 7/11 | +0.12 · 5/6 | −0.06 · 2/6 | −0.11 · 4/10 | +0.20 · 7/10 |
| 5 sessions | At or below | +0.01 · 5/9 | +0.07 · 5/9 | −0.34 · 0/4 | −0.42 · 1/4 | −0.13 · 2/6 | −0.39 · 0/6 |
| 21 sessions | Above | +0.07 · 7/11 | +0.15 · 8/11 | +0.01 · 1/2 | −0.19 · 1/2 | −0.02 · 5/10 | +0.20 · 7/10 |
| 21 sessions | At or below | −0.03 · 4/9 | −0.19 · 4/9 | +0.03 · 4/8 | −0.15 · 2/8 | −0.29 · 1/6 | −0.46 · 0/6 |
| 50-session MA | Above | +0.06 · 6/9 | +0.07 · 6/9 | +0.14 · 2/3 | −0.60 · 1/3 | −0.07 · 5/11 | +0.18 · 7/11 |
| 50-session MA | At or below | −0.03 · 5/11 | +0.09 · 6/11 | −0.02 · 3/7 | −0.06 · 2/7 | −0.21 · 1/5 | −0.44 · 0/5 |
| 200-session MA | Above | +0.16 · 5/7 | +0.50 · 5/7 | +0.07 · 2/3 | −0.60 · 0/3 | −0.16 · 2/7 | +0.01 · 4/7 |
| 200-session MA | At or below | −0.03 · 6/13 | +0.07 · 7/13 | −0.02 · 3/7 | −0.06 · 3/7 | −0.04 · 4/9 | −0.21 · 3/9 |
| SGS 2y over 5 marks | Above | +0.07 · 8/11 | +0.15 · 9/11 | −0.21 · 2/5 | −0.60 · 0/5 | +0.05 · 4/6 | +0.06 · 3/6 |
| SGS 2y over 5 marks | At or below | −0.03 · 3/9 | −0.19 · 3/9 | +0.10 · 3/5 | +0.21 · 3/5 | −0.19 · 2/10 | −0.17 · 4/10 |
| SGS 2y over 21 marks | Above | +0.08 · 3/5 | +0.53 · 3/5 | +0.14 · 3/5 | −0.25 · 2/5 | −0.01 · 4/8 | +0.23 · 5/8 |
| SGS 2y over 21 marks | At or below | +0.01 · 8/15 | +0.07 · 9/15 | −0.02 · 2/5 | −0.06 · 1/5 | −0.16 · 2/8 | −0.27 · 2/8 |
| RV / prior median | Above | +0.06 · 6/11 | −0.07 · 5/11 | +0.07 · 2/3 | +0.21 · 2/3 | −0.13 · 3/8 | −0.17 · 3/8 |
| RV / prior median | At or below | +0.01 · 5/9 | +0.08 · 7/9 | −0.21 · 3/7 | −0.60 · 1/7 | −0.11 · 3/8 | −0.02 · 4/8 |
| 5-session size | z < −1 | −0.27 · 1/3 | −0.19 · 1/3 | −0.02 · 0/1 | +0.39 · 1/1 | +0.03 · 1/1 | −0.19 · 0/1 |
| 5-session size | −1 to +1 | +0.04 · 9/16 | +0.12 · 10/16 | +0.07 · 5/9 | −0.25 · 2/9 | −0.12 · 3/10 | −0.28 · 3/10 |
| 5-session size | z > +1 | +0.26 · 1/1 | +0.04 · 1/1 | — | — | −0.16 · 2/5 | +0.25 · 4/5 |
| 21-session size | z < −1 | +0.06 · 3/5 | −0.34 · 2/5 | — | — | −0.13 · 1/4 | −0.63 · 0/4 |
| 21-session size | −1 to +1 | +0.01 · 7/13 | +0.15 · 9/13 | +0.07 · 5/9 | −0.06 · 3/9 | −0.16 · 3/10 | −0.07 · 5/10 |
| 21-session size | z > +1 | +0.12 · 1/2 | −0.02 · 1/2 | −0.39 · 0/1 | −0.60 · 0/1 | +0.68 · 2/2 | +0.84 · 2/2 |
