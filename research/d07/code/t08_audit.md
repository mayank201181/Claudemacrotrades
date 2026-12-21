# 08 · Does synchronized tightening lift Asia FX?

[Scan](../stands_out.md) · [Hike dates](t08_hikes.csv) · [All qualifying dates](t08_windows.csv) · [Trend splits](t08_trends.csv) · [C12 states and neighbours](t08_states.md) · [Dated receipts](t08_sources.csv)

The 17 December 2026 trigger had four distinct banks. All 19 earlier first triggers had three under the 14-date rule. Some later windows in those waves reached four or more. The basket usually moved against the broad dollar. Both returns use the same subsequent dates, so the relationship gives no advance direction.

## December decisions

Rates in percent. Snapshot time is the archive commit in UTC. The last row is the next scheduled decision. [Calendar IDs, observed vintages and sources](t08_decisions.csv).

| Date | Bank | Prior | Pre-release calendar | Actual | Hike, bp | Snapshot UTC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-12-04 | RBI | 5.5 | 5.75 | 6 | 50 | 03 Dec 16:18 |
| 2026-12-16 | BI | 6 | 6 | 6.25 | 25 | 16 Dec 01:57 |
| 2026-12-17 | BSP | 5.5 | 5.75 | 5.75 | 25 | 16 Dec 23:47 |
| 2026-12-17 | CBC | 2 | 2.125 | 2.125 | 12.5 | 16 Dec 23:47 |
| 2026-12-23 | BoT | 1 | 1 | — | — | 18 Dec 18:39 |

RBI and BI each delivered 25 bp more than the archived FXStreet forecasts. BSP and CBC matched. For Taiwan use CNA’s precise 2.125% rate. The FXStreet actual rounds to 2.1%. The pre-release BSP field was populated on FXStreet and blank on Capital Futures. These calendar forecasts do not measure market-implied pricing. BoT is scheduled for 23 December at 15:00 Singapore, with the 18 December FXStreet snapshot at 1% unchanged.

## What had already moved

DXY’s 16 December venue mark was 106.62, up 2.96% from 16 Nov over 21 observations and above both its 50- and 200-session means (103.22 and 100.63). On 18 December those means were 103.38 and 100.70. At the prior-day cutoff for US controls, DXY leveraged funds were net -3,780 contracts as of 08 Dec (three-year percentile rank 44.9). The 14 December report released on 16 December falls after this cutoff. The 2026-12-16 report released on 18 December showed +1,386 (rank 67.2). Neither later release enters the pre-event state. The seven currencies have no matching direct series in the TFF set. [Live state](t08_live.csv) · [CFTC inputs](market_sources.csv).

USD pairs below are local units per dollar. The last column measures appreciation of each currency versus USD, or the index return, from 16 to 18 December. The 17 December live observation has no +20 or +60 result and contributes to neither denominator.

| Asset | 16 Dec | 18 Dec | Change (%) |
| --- | ---: | ---: | ---: |
| Asia | 75.73 | 75.75 | +0.02 |
| IDR | 18,412.0516 | 18,355.0000 | +0.31 |
| PHP | 64.0359 | 64.0960 | −0.09 |
| TWD | 33.1050 | 33.1030 | +0.01 |
| KRW | 1,354.7400 | 1,342.9800 | +0.88 |
| MYR | 4.1775 | 4.1820 | −0.11 |
| THB | 33.9800 | 34.1900 | −0.61 |
| INR | 92.0900 | 92.2950 | −0.22 |
| DXY | 106.62 | 106.29 | −0.31 |

Marks differ by hour. On 16 December IDR and PHP are ECB crosses, INR ends at 15:00 NY and the other four end at 17:00 NY. On 18 December all seven are 17:00 NY indications. The basket’s +0.02% becomes −0.04% keeping the two ECB crosses on Friday. DXY uses its earlier venue daily proxy throughout. [Mark clocks](README.md) · [Primary coverage](market_coverage.csv) · [Additional coverage](reference_coverage.csv).

## Announcement dates and windows

Start on 5 July 2005, the first BI-rate observation. The scan ends on 18 December 2026. 197 hikes survive the date and policy checks. Each decision has a source name in [the hike ledger](t08_hikes.csv), keyed to [the receipts](t08_sources.csv). A short BIS series can omit a late unscheduled change. No hike is inferred from a stale last mark.

| Bank | Hikes | Latest BIS observation | Last hike included |
| --- | ---: | ---: | ---: |
| BI | 38 | 2026-12-15 | 2026-12-16 |
| BSP | 29 | 2026-12-11 | 2026-12-17 |
| CBC | 24 | — | 2026-12-17 |
| BoK | 28 | 2026-12-07 | 2026-11-26 |
| BNM | 14 | 2026-12-14 | 2023-05-03 |
| BoT | 28 | 2026-12-09 | 2023-09-27 |
| RBI | 36 | 2026-10-19 | 2026-12-04 |

- **Rates and dates.** Match positive BIS WS_CBPOL changes to a separately dated announcement or meeting ending on the same or previous day. Sources include RBI release transcripts, WorldCentralBanks minutes metadata, the BoK minutes archive, Weiland and Yeo’s BoT dates, CBTone BNM statements and the XAUUSD calendar. Exclude month-only backfills. RBI’s 4 May 2022 calendar has a stale previous value. Its release and BIS identify a 40 bp hike.
- **BI and BoT.** The em-macro ledger separates BI’s 30 August and 6 September 2005 moves. BIS combines them. Discard the unmatched 1 December 2014 BI and 7 May 2020 BoT reversals in BIS. The 2014 calendar and BI archive show a November hike then a December hold. BoT’s calendar records the May cut on 20 May, and no meeting on 7 May.
- **CBC.** Merge discount rates and announcement dates by effective date. Correct the 2004 day transposition per the dated announcement ledger before differencing. The series runs through the 14 December 2026 archive. CNA confirms the 17 December hike after ten holds.
- **Recent dates.** FinancialJuice confirms BoK on 27 August and 26 November. Capital Futures covers BSP on 27 August and 22 October and BI on 18 November. FXStreet confirms RBI on 7 October. The December additions are above.

**Primary rule.** On each hike date t, count the banks that raised rates from t−13 through t, inclusive. Keep the first date with at least three and restart after t. Group same-day decisions before the reset. Forward returns can overlap even though no decision is reused. The pre-event mark already reflects any hikes on earlier dates in the cluster.

**Return clock.** From the last common mark before the third bank hikes through the 20th and 60th common marks strictly after that date. Ties count together. Three or more banks in 14 calendar dates, then reset. USD value of local currency, daily equal weights for Asia. DXY uses venue daily marks. Figures in percent. The basket rebalances to one seventh per leg at each common mark, indexed to 100 on 1999-01-04. All legs and DXY must print on that date. No fills or carry. Historical H.10 noon NY references cover KRW, TWD, INR, THB and MYR. IDR and PHP use the ECB cross. All primary entries equal the last individual observation before completion. Individual C12 states use native calendars. On 24 November 2022 there was no common mark. 25 November counts as +1. Measuring from the prior mark captures the final decision’s response. The alternate entry below uses the first common mark dated on or after the decision. Some same-day fixes can precede a late announcement.

## First completions

DXY trend compares the previous venue close with its trailing 50-session mean. Returns are percent over the printed dates. All outcomes by currency are in [the event ledger](t08_events.csv).

| Completion | Banks | DXY > 50 | Entry | +20 end | Asia / DXY | +60 end | Asia / DXY |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2005-09-15 | BI BoT CBC | No | 2005-09-14 | 2005-10-14 | −0.95 / +1.92 | 2005-12-13 | −0.16 / +3.09 |
| 2005-10-20 | BoK BoT BSP | Yes | 2005-10-19 | 2005-11-18 | +0.27 / +2.16 | 2006-01-19 | +4.54 / −0.67 |
| 2005-12-08 | BNM BI BoK | Yes | 2005-12-07 | 2006-01-09 | +3.84 / −2.87 | 2006-03-08 | +4.40 / −1.38 |
| 2006-06-08 | BoT BoK RBI | No | 2006-06-07 | 2006-07-07 | +0.77 / −0.01 | 2006-09-01 | +0.69 / −0.06 |
| 2008-06-11 | BI BSP RBI | Yes | 2008-06-10 | 2008-07-10 | +0.24 / −1.64 | 2008-09-05 | −4.51 / +7.10 |
| 2008-07-03 | RBI CBC BI | No | 2008-07-02 | 2008-08-01 | +0.89 / +1.93 | 2008-09-29 | −5.40 / +7.55 |
| 2008-07-29 | BoT BSP RBI | No | 2008-07-28 | 2008-08-26 | −3.61 / +6.33 | 2008-10-23 | −11.92 / +17.49 |
| 2008-09-04 | BoT BSP BI | Yes | 2008-09-03 | 2008-10-02 | −2.20 / +3.01 | 2008-12-02 | −11.34 / +11.03 |
| 2010-07-09 | RBI BNM BoK | No | 2010-07-08 | 2010-08-06 | +2.19 / −4.07 | 2010-10-04 | +4.96 / −6.41 |
| 2011-01-25 | BoT BoK RBI | No | 2011-01-24 | 2011-02-23 | +0.67 / −0.82 | 2011-04-20 | +2.78 / −4.71 |
| 2011-03-17 | BoT BoK RBI | No | 2011-03-16 | 2011-04-14 | +1.61 / −2.61 | 2011-06-14 | +1.75 / −3.06 |
| 2011-05-05 | RBI BNM BSP | No | 2011-05-04 | 2011-06-03 | −0.54 / +1.03 | 2011-08-01 | +1.14 / +1.68 |
| 2022-07-14 | BNM BoK BSP | Yes | 2022-07-13 | 2022-08-11 | +0.93 / −2.66 | 2022-10-07 | −4.39 / +4.48 |
| 2022-08-18 | RBI BoT BSP | Yes | 2022-08-17 | 2022-09-16 | −2.77 / +2.99 | 2022-11-15 | −2.08 / −0.16 |
| 2022-09-22 | BI BSP CBC | Yes | 2022-09-21 | 2022-10-21 | −2.92 / +1.24 | 2022-12-20 | +2.57 / −6.03 |
| 2022-11-24 | BI BSP BoK | No | 2022-11-23 | 2022-12-22 | +2.47 / −1.56 | 2023-02-22 | +2.65 / −1.40 |
| 2022-12-15 | RBI BSP CBC | No | 2022-12-14 | 2023-01-17 | +2.39 / −1.33 | 2023-03-15 | −0.43 / +0.85 |
| 2023-01-25 | BoK BI BoT | No | 2023-01-24 | 2023-02-23 | −2.53 / +2.63 | 2023-04-24 | −2.73 / −0.56 |
| 2023-03-29 | BSP CBC BoT | No | 2023-03-28 | 2023-04-28 | −0.58 / −0.74 | 2023-06-28 | −1.90 / +0.47 |

## How much the rule matters

All rows use the last pre-completion mark to +20 / +60 common marks strictly after the event. Cells give median percent returns. The same n covers both horizons. Crossings retain every rise from below three on the previous calendar day, even if a prior hike is reused. All completions count every qualifying hike date. The wider rule permits t−14. Disjoint paths take the first primary event then require the next entry at or after the previous +60 exit.

| Rule | n | Asia | Opposite DXY, count | DXY > 50 n | Asia if > 50 | DXY if > 50 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 14 dates · Reset | 19 | +0.27 / −0.16 | 16 / 16 | 7 | +0.24 / −2.08 | +1.24 / −0.16 |
| 14 dates · Crossings | 24 | +0.26 / −0.29 | 21 / 18 | 10 | −2.25 / −2.16 | +1.81 / −0.41 |
| 14 dates · All completions | 31 | +0.27 / +0.69 | 25 / 25 | 14 | −0.78 / +0.40 | +1.51 / −1.29 |
| 15 dates · Reset | 22 | +0.26 / +0.47 | 17 / 18 | 10 | −0.06 / +0.61 | −1.80 / −0.41 |
| 15 dates · Crossings | 29 | +0.27 / +0.21 | 24 / 24 | 13 | −0.35 / −0.70 | −1.64 / −0.67 |
| 15 dates · All completions | 40 | +0.54 / +0.99 | 32 / 34 | 18 | −0.44 / +2.24 | +0.30 / −1.34 |
| 14 dates · Disjoint paths | 9 | +0.67 / +0.69 | 8 / 8 | 2 | +0.58 / −4.45 | −2.15 / +5.79 |

## Other dollar trends and entry marks

Primary 14-date sample. Each pair is the median +20 / +60 percent return using the prior mark. The next column shifts entry to the first common mark on or after completion, keeping both exit dates unchanged. The last column keeps the original prior mark and only weights equally at entry. [All currency splits, counts and directions](t08_trends.csv).

| DXY before completion | n | DXY | Asia | Asia from first mark | Asia equal at entry |
| --- | ---: | ---: | ---: | ---: | ---: |
| Above 50 | 7 | +1.24 / −0.16 | +0.24 / −2.08 | +0.08 / −1.82 | +0.24 / −2.11 |
| At or below 50 | 12 | −0.38 / +0.20 | +0.72 / +0.27 | +0.90 / +0.64 | +0.72 / +0.28 |
| Above 200 | 9 | +1.24 / −0.67 | +0.27 / +2.57 | +0.27 / +1.74 | +0.27 / +2.61 |
| At or below 200 | 10 | −0.38 / +0.66 | +0.45 / −1.16 | +0.40 / −0.81 | +0.46 / −1.18 |
| Above both | 6 | +1.70 / −0.41 | −0.96 / +0.24 | −0.99 / +0.72 | −0.98 / +0.25 |
| Up over 21 | 8 | +1.58 / +3.79 | −0.36 / −2.27 | −0.36 / −1.97 | −0.36 / −2.27 |
| Down over 21 | 11 | −0.74 / −0.16 | +0.77 / +0.69 | +1.08 / +1.15 | +0.77 / +0.70 |

## Ordinary daily comparison

For scale, take every common date D from 5 July 2005 with a complete forward path, including cluster dates. Measure each index from its previous common mark to the specified session strictly after D. A zero return does not count as opposite. These overlapping windows heavily reuse observations. [Underlying counts](t08_baseline.csv).

| Horizon | First D | Last D | Last exit | Opposite directions | Share |
| --- | ---: | ---: | ---: | ---: | ---: |
| +20 | 2005-07-05 | 2026-11-19 | 2026-12-18 | 3,859/5,280 | 73.1% |
| +60 | 2005-07-05 | 2026-09-22 | 2026-12-18 | 3,916/5,240 | 74.7% |
