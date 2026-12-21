# Tuesday 22 December 2026 · UK GDP and RBA minutes

[Scan](../stands_out.md) · [Receipts](t12_sources.csv) · [Market inputs](market_sources.csv) · [Pre-event states and nearest dates](t12_states.md) · [Event ledger](t12_events.csv)

## Before the releases

**08:30 SGT · RBA.** The [official calendar](https://www.rba.gov.au/schedules-events/calendar/) gives 11:30 AEDT. The three 18 Dec calendars linked below show no other release at that instant. The [7 Dec Myfxbook snapshot](https://raw.githubusercontent.com/QuarkFX/forex-economic-calendar/fd71ad90f115852a467e18629ebdec7a538dc8cb/output/myfxbook_21days.json) had a 4.85% consensus for 8 Dec. The [Board held unanimously](https://www.rba.gov.au/media-releases/2026/mr-26-33.html). In the [press conference](https://www.rba.gov.au/speeches/2026/mc-gov-2026-12-08.html) Bullock said “The Board only considered holding today.” A restrictive stance was already explicit. Fresh information would be a conditional tightening threshold or a change in the weight on labour weakness. I would skip a standalone AUD position on recycled inflation warnings.

**15:00 SGT · UK.** The [12 Nov first estimate](https://raw.githubusercontent.com/dylanlu0604-dot/finnews24hr/d9adcc51f51cb7131ea441502c25dddfc82d26cf/docs/economic_calendar.json) was +0.7% q/q, confirmed in paragraph 19 of the [17 Dec MPC minutes](https://www.bankofengland.co.uk/monetary-policy-summary-and-minutes/2026/december-2026). Three 18 Dec calendar mirrors agree on +0.7% consensus — [Myfxbook](https://raw.githubusercontent.com/QuarkFX/forex-economic-calendar/f14746af8a38c41ebbce3f5943eafb7439996970/output/myfxbook_21days.json) at 15:32 UTC, [Trading Economics](https://raw.githubusercontent.com/hayhahen-ui/Trade.2026/6ac9f63f0ce44b7086794787c8362faa211bb111/data/economic_calendar_data.json) at 18:13 and [FXStreet](https://raw.githubusercontent.com/catchymangos/-trmnl-fxstreet-calendar/f24eac07a2a36d4cf60f991f82c2719c1fc2dbee/docs/calendar.json) at 18:39. They may share inputs. The +0.5% previous field in the first two is Q2. The Trading Economics consensus at the same time is a £20.1bn current account deficit, £10.9bn public borrowing excluding banks and +0.4% business investment q/q. A weak broader package would undermine a long-GBP read.

The MPC held at 4% by 5–4 on 16 Dec, with four preferring +25bp. The BoE’s **17 Dec** instantaneous six-month OIS forward was 4.445% (uknew.zip, OIS short-end forwards). That is 44.5bp above Bank Rate. An upgrade alone gives little reason to add UK front-end shorts.

| Asset | Latest | Prior 5 | 14 Dec | If unchanged 21 Dec | TFF net / rank % |
| --- | ---: | ---: | ---: | ---: | ---: |
| EURGBP | 0.83542 | +0.07% | 0.83647 | down | -6,715 / 18.2 |
| GBPUSD | 1.27707 | −1.16% | 1.28479 | down | +5,188 / 5.4 |
| UK2Y | 4.4828 | −18.11 bp | 4.5488 | down | — |
| AUDUSD | 0.64637 | −0.95% | 0.64562 | up | +20,437 / 67.2 |

[Setup](t12_setup.csv) uses 11→18 Dec NY 17:00 for FX, 10→17 Dec BoE marks for the gilt, and 14 Dec as the comparison for the **21 Dec** close. The table shows spot rates and percent changes for FX, yield levels in % and changes in bp for gilts. If Monday closes at the last observations, EURGBP and AUDUSD both switch weekly buckets. Friday controls use UK 2y through 17 Dec and AU 2y through 16 Dec. Monday’s closes will determine Tuesday’s actual setup.

**Position risk.** In [CFTC futures-only data](market_sources.csv) the direct EURGBP cross (299741) went from +1,262 contracts on 8 Dec (95.2nd percentile) to +1,254 on 14 Dec and −6,715 on 16 Dec (18.2nd), published 18 Dec. Between the last two reports open interest fell 11,934 to 41,782. Leveraged spreads fell 9,174 while outright shorts rose 7,581. The shift can reflect position expiry or reclassification. A disappointing GDP package risks a squeeze up in EURGBP. The GBPUSD and AUDUSD ranks use separate contracts. The three-year rank counts one observation in the week of 14–16 Dec.

## What was left after the release

**EURGBP falls / n · median %** on UK final GDP days, 28 Mar 2008–30 Sep 2026. The first column starts at the end of the last minute before release. The next two start 30 minutes after release, ending at 17:00 NY on D0 or on the fifth later FX close. Prior direction is the five-session move to the preceding NY close.

| q/q revision or prior five closes | First 30m | 30m → NY | 30m → +5 |
| --- | ---: | ---: | ---: |
| All upgrades | 17/23 · −0.027% | 18/23 · −0.121% | 13/23 · −0.066% |
| ↳ EURGBP rose into release | 7/11 · −0.025% | 9/11 · −0.127% | 8/11 · −0.168% |
| ↳ EURGBP fell into release | 10/12 · −0.033% | 9/12 · −0.100% | 5/12 · +0.515% |
| +0.1pp | 12/17 · −0.040% | 12/17 · −0.078% | 8/17 · +0.172% |
| ↳ EURGBP rose into release | 5/8 · −0.021% | 6/8 · −0.095% | 5/8 · −0.063% |
| ↳ EURGBP fell into release | 7/9 · −0.040% | 6/9 · −0.056% | 3/9 · +0.543% |
| ↳ 07:00 London schedule | 3/3 · −0.012% | 2/3 · −0.056% | 3/3 · −0.241% |
| ↳ Also above calendar estimate | 11/14 · −0.040% | 10/14 · −0.084% | 7/14 · +0.056% |
| Larger upgrade | 5/6 · −0.026% | 6/6 · −0.475% | 5/6 · −0.737% |
| Unchanged | 16/36 · +0.014% | 18/36 · +0.007% | 18/36 · −0.025% |
| Downgrade | 7/16 · +0.002% | 10/16 · −0.028% | 8/16 · +0.029% |

At a +0.8% print the ordinary +0.1pp row is closest. On those 17 days the short’s average gain was +0.20% across 12 wins versus an average loss of −0.19% across five losses from 30 minutes after release to the same NY close, before costs. Worst loss −0.41%. Only **three of 17** ordinary upgrades came on today’s 07:00 London schedule, all in British summer time. All six larger upgrades came in Sep 2020–Sep 2022. With only dated prior releases and agreement on both OECD checks, 18/22 upgrades still saw EURGBP fall on that clock (median −0.124%). A 15:30 SGT entry with a same-day NY exit is the candidate if the quarter is revised up and the other releases support GBP. Pass if those conditions fail.

## UK closes and revision size

**Prior close → release-day close / fifth subsequent close (n)**. For FX use 17:00 NY, with EURGBP calculated as EURUSD divided by GBPUSD on common marks. For the gilt use the BoE fitted nominal 2y zero yield, positive for rising yields. The prior five-session direction is specific to each asset. Medians in % for FX and bp for yields.

| Asset and revision | All | Prior 5 up | Prior 5 down |
| --- | ---: | ---: | ---: |
| EURGBP · upgraded | −0.17 / −0.13 (23) | −0.35 / −0.13 (11) | −0.15 / +0.02 (12) |
| EURGBP · unchanged | −0.03 / −0.02 (36) | −0.03 / +0.07 (19) | −0.03 / −0.05 (17) |
| EURGBP · downgraded | 0.00 / −0.10 (16) | +0.10 / −0.10 (10) | −0.12 / +0.09 (6) |
| GBPUSD · upgraded | +0.06 / +0.16 (23) | −0.12 / +0.25 (5) | +0.10 / +0.07 (18) |
| GBPUSD · unchanged | −0.10 / −0.04 (36) | −0.06 / −0.20 (11) | −0.13 / −0.04 (25) |
| GBPUSD · downgraded | −0.22 / −0.31 (16) | −0.18 / −0.36 (6) | −0.22 / −0.08 (10) |
| UK2Y · upgraded | +0.53 / −0.89 (23) | +1.01 / +2.79 (13) | −0.09 / −2.05 (10) |
| UK2Y · unchanged | +0.09 / −0.80 (36) | +0.12 / −2.81 (18) | −0.08 / +1.39 (18) |
| UK2Y · downgraded | +1.08 / −0.17 (16) | +3.68 / +2.61 (6) | +0.57 / −2.14 (10) |

After a down week, cable rose by D0 on 14/18 upgrades and 3/10 downgrades. By +5 that was 9/18 and 5/10. The [full distributions](t12_reactions.csv) include unchanged prints, quartiles and exact ±0.1pp revisions.

**OLS slope per +0.1pp with intercept**, same prior-close → D0 / +5 clocks (n). Flat revisions anchor the all-finals fit. The estimates describe association over a whole session and include other news. The 2y sign changes with revision size. [Every fit and prior-week split](t12_slopes.csv).

| Slope per +0.1pp | EURGBP % | GBPUSD % | 2y bp |
| --- | ---: | ---: | ---: |
| All finals | −0.069 / −0.099 (75) | +0.054 / +0.121 (75) | −0.221 / +0.379 (75) |
| Daily pair and both OECD checks agree | −0.068 / −0.100 (71) | +0.053 / +0.114 (71) | −0.218 / +0.303 (71) |
| Any revision | −0.058 / −0.098 (39) | +0.050 / +0.114 (39) | −0.327 / +0.210 (39) |
| Only ±0.1pp | −0.103 / +0.135 (30) | +0.175 / −0.019 (30) | +0.268 / −0.065 (30) |
| Actual minus calendar estimate | −0.067 / −0.095 (75) | +0.054 / +0.107 (75) | −0.209 / +0.322 (75) |

**[Vintage pairing](t12_uk.csv).** For each quarter from 2007 Q4 to 2026 Q2, take the final q/q actual less the preceding actual for that same quarter. The final is the late third-month release, with shifted dates 12 Jul 2010 and 5 Oct 2011. Before explicit quarter labels, use the release cadence. Exclude unlabelled rolling data once quarter labels begin. The XAU archive’s original provider and forecast timestamp are unverified. The estimate differs from the previous print on 4/75 finals. The estimates serve only as a sensitivity. A current-account row is at the same clock on 74/75 days, including all 23 upgrades.

The [OECD monthly GDP vintages](https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES_REVISIONS@DF_STES_REVISIONS,4.0/GBR.Q.B1GQ_Q...?startPeriod=2007-Q3&endPeriod=2026-Q3&format=csvfile) permit a separate check using the ratio of consecutive real GDP levels **within each edition**. Compare the third monthly edition after quarter-end to the prior print and the fourth to the final. Matching to a tenth gives 74/75 prior and 73/75 final checks. The exceptions are 2012 Q2 prior and 2014 Q3 and 2016 Q1 finals, all near rounding boundaries. Retain the calendar actuals and show the restricted fit above. For 2008 Q1 the prior comes from the May OECD vintage, without an exact release day. The last pair uses separate [13 Aug](https://raw.githubusercontent.com/dylanlu0604-dot/finnews24hr/e028122ebbc44e34c7c1e2efe1970e38f5324ba3/docs/economic_calendar.json) and [30 Sep](https://raw.githubusercontent.com/dylanlu0604-dot/finnews24hr/27076a8ca093c5a0018a932486ab7c51c99c1742/docs/economic_calendar.json) Capital Futures snapshots. The [September MPC minutes](https://www.bankofengland.co.uk/monetary-policy-summary-and-minutes/2026/september-2026) confirm +0.4% ahead of the +0.5% final.

## RBA minutes and AUDUSD

**Median % from prior 17:00 NY → release-day 17:00 NY / fifth later NY close (n)**. The prior move uses five AUDUSD sessions through the same entry. Coverage is 19 Feb 2008–17 Nov 2026. The 146 cash-rate holds are closest to this meeting.

| Minutes sample | All | Prior 5 up | Prior 5 down |
| --- | ---: | ---: | ---: |
| All minutes | +0.10 / −0.15 (200) | +0.04 / −0.04 (114) | +0.13 / −0.24 (86) |
| Hawkish incl hikes | +0.14 / −0.16 (59) | +0.17 / −0.04 (36) | +0.05 / −0.39 (23) |
| Dovish incl cuts | −0.07 / −0.02 (65) | −0.16 / −0.02 (37) | +0.05 / −0.02 (28) |
| Hikes | −0.02 / −0.68 (27) | +0.15 / −0.56 (14) | −0.29 / −0.92 (13) |
| Cuts | −0.16 / +0.05 (27) | −0.30 / −0.26 (12) | +0.17 / +0.15 (15) |
| Holds | +0.13 / −0.11 (146) | +0.12 / 0.00 (88) | +0.19 / −0.29 (58) |
| ↳ Hawkish | +0.20 / +0.02 (32) | +0.17 / +0.12 (22) | +0.28 / −0.21 (10) |
| ↳ Neutral | +0.08 / −0.19 (76) | −0.02 / −0.14 (41) | +0.16 / −0.41 (35) |
| ↳ Dovish | +0.02 / −0.05 (38) | +0.03 / +0.10 (25) | −0.14 / −0.23 (13) |
| Hawkish holds excluding conditional | +0.19 / −0.01 (29) | +0.14 / +0.06 (21) | +0.28 / −0.21 (8) |
| Dovish holds excluding conditional | −0.16 / +0.56 (12) | −0.18 / +2.67 (5) | −0.14 / −0.23 (7) |
| Holds with hike debate | +0.16 / −0.01 (14) | +0.16 / −0.01 (12) | −0.07 / −0.39 (2) |
| Holds with cut debate | +0.26 / +0.86 (9) | +0.12 / +3.26 (4) | +0.26 / −0.23 (5) |

**AUDUSD rises / n · median % from the last pre-release minute close to 30 minutes later**, holds with aligned clocks and both marks, 15 Jul 2008–25 Aug 2026.

| Minutes after holds | All | Prior 5 up | Prior 5 down |
| --- | ---: | ---: | ---: |
| Hawkish | 14/28 · −0.003% | 8/18 · −0.014% | 6/10 · +0.035% |
| Neutral | 34/71 · −0.017% | 17/38 · −0.027% | 17/33 · +0.015% |
| Dovish | 16/35 · −0.010% | 12/24 · +0.013% | 4/11 · −0.011% |

**[Text classification](t12_tilts.csv).** The 200 official minutes are linked in [receipts](t12_sources.csv) by meeting date. Each receipt checks the HTML and also the combined text of the policy discussion and decision. Hikes and cuts are already public and enter only the broader stance totals. For holds, a one-sided case for a hike or cut in that meeting takes priority (14/9). Next comes an explicit direction or change in timing on the expected path (15/3). Last comes conditional scope or a one-sided risk scenario (3/26). The [annotation file](t12_tilts.csv) contains the matching policy phrase for all 70 directional holds. The other 76 are neutral, including balanced scenarios, unchanged guidance without an active direction and bond measures alone. The tags require judgment, especially conditional language, and describe stance. The incremental surprise is unobserved. Restricting to explicit debate leaves just two hawkish holds after an AUD decline.

**[Publication dates](t12_rba.csv).** Take the RBA annual lists and their two-week release rule. Use the official 31 Mar 2020 publication date for the extraordinary 18 Mar meeting. Page metadata agree on 181/200 days. On the other 19 the dated XAU minutes row confirms the two-week date. Omit an extra calendar-only entry on 6 Nov 2015. All 200 events have daily returns. The Board’s institutional transition in March 2025 is described in the [RBA archive](https://www.rba.gov.au/monetary-policy/rba-board-minutes/2026/).

**[Minute audit](t12_intraday.csv).** Use OANDA UTC minute-bar starts. The two closes are stamped one minute before and 29 minutes after scheduled time. UK archive times translate to 09:30 London through 2019 and 07:00 thereafter. For the RBA require the 11:30 Sydney convention to match the archived time or 2026 official calendar. Eleven days lack a matching dated clock and three conflict (18 Apr 2017, 19 Oct 2021, 31 Mar 2026). Of 186 eligible days, six lack an exact bar, leaving 180 including 134 holds. No infill. Each of the 336 instrument-days checked matches the daily D0 mark on its last minute bar before 17:00 NY. Both UK legs on 12 Jul 2010 ended at 16:03 NY, the other 334 bars started in the last five minutes. Indicative prices exclude spread and slippage.

The [event ledger](t12_events.csv) repeats the same 75 UK and 200 RBA dates across overlapping samples. Use [UK vintages](t12_uk.csv) and [RBA minutes](t12_rba.csv) for unique release counts.
