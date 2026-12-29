# Singapore two-year yields and MAS decisions

**A rising yield carries more information about a change’s direction than about whether a change is coming.** There were 19 changes and 22 holds. The two-year sign matched 17 of the changes. It missed the easing on 14 October 2011 and the tightening on 13 April 2012. Yet MAS held on 12 of the 23 rises, close to the 22/41 hold frequency. Widening the no-change category to ±5 bp scores 22/41 across all three outcomes, exactly level with always calling a hold.

## What is known about January

- **The official calendar provides an upper bound.** The [28 December 09:55 UTC capture](https://github.com/ciaranbelcher10/economic-atlas/blob/fb2889a8c95c9e084632886e3663e2e5a2f2a740/data-calendar-sg.json) of the [MAS Advance Release Calendar](https://www.mas.gov.sg/monetary-policy/advance-release-calendar) still said **no later than 29 January 2027**, with no time. The [parser](https://github.com/ciaranbelcher10/economic-atlas/blob/fb2889a8c95c9e084632886e3663e2e5a2f2a740/fetch_calendar_sg.py) distinguishes that qualifier from a firm date. The earlier 18 December capture agrees. Direct access to MAS was blocked.
- **Published expectations lean to hold.** The Business Times on 23 December at 10:40 UTC reported economists maintaining hold calls after higher core inflation. FXStreet on 21 December reported UOB discussing possible easing if labour demand weakened. Neither headline supplies a January poll. Reports of the 15 December MAS survey put 2027 growth at 3.8% (CNA and The Straits Times), and 2026 headline inflation at 1.9% (FastBull item 4380060). Those are macro forecasts. I could not verify a vote count or a survey median for the January policy settings. The news check covers six public Dashboard snapshots from 12–28 December and FastBull captures on 15 and 23 December. [Dated headline identifiers](t09_news.csv) · [Pinned sources](t09_sources.csv).
- **Latest marks.** SGS benchmark two-year yield at 2.08% on 28 December, last equalled on 20 May 2025 and last exceeded on 19 May at 2.13%. US two-year 4.85% on 28 December. Thus SGS minus UST was −277 bp. From 27 November to 28 December, 20 sessions, those yields rose 9 and 16 bp, the gap fell 7 bp and the basket gained 0.185%. USDSGD rose 0.682% to 1.29986 at 17:00 New York. [Current levels and states](t09_current.csv).
- **The measurement dates depend on the announcement.** If MAS uses the final permitted date, the comparable 20-session changes for the main series run from 30 December close to 31 December close, then 31 December close to 28 January close, pending ordinary holiday calendars. Neither leg has started. An earlier announcement shifts both endpoints. The 28 December comparison is provisional.

## What the three signs captured

April 2011 to October 2026. From close 21 sessions before the statement to close one session before it, exactly 20 changes. Count a positive change as tightening, a negative change as easing, a zero as unchanged. This convention describes the associations. MAS sets an exchange-rate band. Interest rates do not map mechanically to the policy stance. Opposite-direction readings are included in [the sign tables](t09_direction.csv).

| Prior 20-session rise count / n · signed median | Tightened | Unchanged | Eased | All |
|---|---:|---:|---:|---:|
| SGS 2y, bp | 10/11 · +14 | 12/22 · +1 | 1/8 · −8 | 23/41 · +2 |
| UST 2y on matched dates, bp | 9/11 · +16 | 14/22 · +2.5 | 2/8 · −12.5 | 25/41 · +3 |
| SGS minus UST 2y, bp | 5/11 · 0 | 8/22 · −3.5 | 5/8 · +4.5 | 18/41 · −1 |
| SGD basket, % | 10/11 · +0.38 | 16/22 · +0.24 | 2/8 · −0.35 | 28/41 · +0.21 |

The gap was flat on one tightening and one hold. The US yield was flat on one easing. The table below changes the denominator to the dates with each sign. [Additional tables](t09_direction.csv) include two alternative baskets.

| 20-session sign | Tightened | Unchanged | Eased | n |
|---|---:|---:|---:|---:|
| SGS up | 10 | 12 | 1 | 23 |
| SGS flat | 0 | 0 | 0 | 0 |
| SGS down | 1 | 10 | 7 | 18 |
| Gap up | 5 | 8 | 5 | 18 |
| Gap flat | 1 | 1 | 0 | 2 |
| Gap down | 5 | 13 | 3 | 21 |
| SGD basket up | 10 | 16 | 2 | 28 |
| SGD basket flat | 0 | 0 | 0 | 0 |
| SGD basket down | 1 | 6 | 6 | 13 |
| **All statements** | **11** | **22** | **8** | **41** |

- On the 19 **changes**, always calling the more common tightening scored 11/19. The yield scored 17/19, the US yield 14/19, their gap 8/19 and the basket 16/19. The reverse gap sign gives 10/19, with one tie. With 11 rises and 11 tightenings among 19 changes, random assignment of those labels produces at least 17 matches in roughly 0.12% of permutations. That calculation presumes interchangeable dates and ignores the common policy cycle. Knowing that policy changed is itself hindsight.
- On **all 41 statements** the literal three-way signs scored 17/41, 9/41 and 16/41 for SGS, gap and basket versus 22/41 for holds. An illustrative neutral zone of ±5 bp for yields or ±0.25% for the basket gives 22/41, 9/41 and 22/41. The zone is a sensitivity check, with no threshold search. Restricting to the 16 scheduled changes gives 14/16, 7/16 and 13/16 versus always tightening 9/16.
- **2022 concentration.** SGS rose into all four tightenings on 25 January, 14 April, 14 July and 14 October 2022. The moves were +14, +40, +2 and +14 bp. January and July were off-cycle. Outside 2022 the yield still aligned in 13/15 changes against an always-ease count of 8/15. Among all statements outside 2022 there were six tightenings in 19 yield rises, against seven in 37 overall.

## Do Singapore and US yields disagree?

The matched dates above apply throughout. The US series uses the most recent Treasury close dated on or before each SGS date, observable before the following Singapore morning. The alternative spread using only US marks available by the Singapore close aligned on 7/19 changes against always tightening on 11/19 and the primary spread’s 8/19. Its 27 November–28 December change was −15 bp.

| SGS / US two-year signs | Tightened | Unchanged | Eased | n |
|---|---:|---:|---:|---:|
| Both up | 9 | 10 | 1 | 20 |
| Both down | 1 | 6 | 5 | 12 |
| Up / down | 1 | 2 | 0 | 3 |
| Down / up | 0 | 4 | 1 | 5 |
| Down / flat | 0 | 0 | 1 | 1 |
| **All statements** | **11** | **22** | **8** | **41** |

**THIN.** On the eight strictly opposite signs, MAS held six times versus 22/41 across all statements. Six or more holds in eight draws at that frequency has about a 20% chance under independence. Both actual changes went with SGS, one on an off-cycle date. The separate US tie added one easing. Below, the first pair is the prior 20-session change in bp. The final three columns are cumulative moves from the last close before MAS to D0, +1 and +2 in that order.

| Statement | SGS / US | Policy | SGS bp | USDSGD % | SGD basket % |
|---|---:|---|---:|---:|---:|
| 14 Oct 2013 | +14 / −10 | Held | 0 / +1 / −2 | −0.16 / −0.16 / −0.19 | +0.07 / +0.34 / +0.15 |
| 14 Apr 2021 | −6 / +2 | Held | −2 / −4 / −3 | −0.35 / −0.45 / −0.50 | +0.12 / +0.23 / +0.23 |
| 14 Jul 2022 | +2 / −32 | Tightened | +13 / +13 / +14 | −0.15 / −0.44 / −0.58 | +0.50 / +0.55 / +0.71 |
| 14 Apr 2023 | −44 / +3 | Held | +5 / +7 / +10 | +0.64 / +0.90 / +0.80 | −0.35 / −0.16 / −0.15 |
| 14 Apr 2025 | −12 / +2 | Eased | −7 / −11 / −13 | −0.22 / +0.08 / −0.60 | +0.34 / +0.32 / +0.29 |
| 30 Jul 2025 | −3 / +8 | Held | −2 / 0 / +2 | +0.70 / +0.81 / +0.09 | −0.11 / −0.16 / −0.02 |
| 14 Oct 2025 | +3 / −2 | Held | 0 / 0 / +1 | −0.02 / −0.18 / −0.36 | −0.07 / +0.01 / −0.10 |
| 29 Jan 2026 | −15 / +11 | Held | +2 / +3 / +2 | +0.15 / +0.67 / +0.76 | −0.06 / −0.07 / −0.10 |
| 24 Jan 2025, tie | −4 / 0 | Eased | −2 / −2 / −3 | −0.72 / −0.81 / −0.35 | +0.08 / +0.24 / +0.01 |

**THIN.** The provisional combination of higher SGS, a falling gap and a stronger SGD basket occurred before five tightenings and four holds versus 11 and 22 in all 41. Tightenings came on 14 April 2011, 25 January, 14 April and 14 October 2022 and 27 July 2026. Holds came on 13 October 2017, 29 January and 12 April 2024 and 14 October 2026. Five or more tightenings in nine draws at the pooled frequency has about a 6.5% chance under independence. Excluding 2022 cuts the count to 2/6 versus 7/37 all. [All 41 joint observations and reactions](t09_joint.csv).

## Reactions to statements

From the prior close to the statement-day close, then to each of the next two local closes, cumulative. Cells contain the **number higher / n and signed median**. SGS uses the local published dealer benchmark, FX the 17:00 New York USDSGD close and the ECB reference fixing for the basket. USDSGD positive means weaker SGD. Positive basket means stronger SGD. Different clocks and concurrent news preclude clean attribution to MAS.

| Series · end | Tightened | Unchanged | Eased | All |
|---|---:|---:|---:|---:|
| USDSGD % · D0 | 2/11 · −0.15 | 10/22 · −0.02 | 2/8 · −0.24 | 14/41 · −0.10 |
| USDSGD % · +1 | 3/11 · −0.23 | 10/22 · −0.002 | 3/8 · −0.22 | 16/41 · −0.15 |
| USDSGD % · +2 | 1/11 · −0.13 | 10/22 · −0.06 | 3/8 · −0.29 | 14/41 · −0.12 |
| Basket % · D0 | 9/11 · +0.19 | 11/22 · −0.01 | 6/8 · +0.33 | 26/41 · +0.08 |
| Basket % · +1 | 8/11 · +0.25 | 11/22 · −0.01 | 6/8 · +0.30 | 25/41 · +0.07 |
| Basket % · +2 | 9/11 · +0.22 | 9/22 · −0.03 | 6/8 · +0.25 | 24/41 · +0.04 |
| SGS 2y bp · D0 | 3/11 · 0 | 5/22 · −0.5 | 3/8 · 0 | 11/41 · 0 |
| SGS 2y bp · +1 | 5/11 · 0 | 6/22 · 0 | 4/8 · −0.5 | 15/41 · 0 |
| SGS 2y bp · +2 | 6/11 · +1 | 8/22 · −1.5 | 4/8 · −1 | 18/41 · 0 |

By +2 USDSGD fell in 10/11 tightenings against 27/41 overall, roughly a 7% chance of ten or more assuming independent draws. The exception was 25 January 2022. USDSGD also fell in 5/8 easings against the same base. The basket strengthened in 6/8 easings by D0 and +2, versus 26/41 and 24/41 across decisions. The policy labels measure announced changes, without controlling for the market’s expectation.

[Observations, actual session dates, separate +1 and +2 legs](t09_events.csv) · [Action, off-cycle and January bases, flat counts, absolute and signed moves](t09_tables.csv). In the files, D1 and D2 are cumulative, D1_day and D2_day are one-session increments.

## January statements and the two calendar legs

Each cell has **start to 31 December close / that close to the final pre-statement mark**. Use the final trading close when 31 December is shut. Rates are bp, basket percentages compound. The window contains 20 changes per native series. The first two January decisions were unscheduled.

| Statement | Start → December mark → prior close | SGS 2y | Matched US 2y | SG minus US | SGD basket | Policy |
|---|---|---:|---:|---:|---:|---|
| 28 Jan 2015 | 29 Dec 2014 → 31 Dec → 27 Jan | −1 / −3 | −5 / −13 | +4 / +10 | −0.14 / −0.39 | Eased |
| 25 Jan 2022 | 27 Dec 2021 → 31 Dec → 24 Jan | +3 / +11 | −3 / +26 | +6 / −15 | +0.50 / +0.17 | Tightened |
| 29 Jan 2024 | 28 Dec 2023 → 29 Dec → 26 Jan | +1 / 0 | −3 / +11 | +4 / −11 | +0.01 / +0.33 | Held |
| 24 Jan 2025 | 24 Dec 2024 → 31 Dec → 23 Jan | −16 / +12 | −4 / +4 | −12 / +8 | −0.41 / +0.25 | Eased |
| 29 Jan 2026 | 30 Dec 2025 → 31 Dec → 28 Jan | −4 / −11 | +2 / +9 | −6 / −20 | +0.02 / +0.54 | Held |

For 24 January 2025, the ECB basket starts one session earlier on 23 December 2024 because of its holiday calendar. [All January legs including the 21-session and US pre-event moves](t09_turn.csv). No D0 to +2 window crossed year-end.

## Price action before each decision

The [split file](t09_splits.csv) shows n, up, unchanged, down, signed and absolute median moves and means by the prior state, with both the action-specific and all-statement bases. C12 measures one week and month as five and 21 changes, separate from the 20-session policy question. It splits by distance from the 50- and 200-session means, 20-session volatility relative to the lagged 252-session median, and the five- and 21-session move in the US two-year. Yield features use bp. Spot and basket features use percent changes, volatility uses log returns. US rates are lagged one calendar day for the SGS benchmark and ECB series. The same-date spread and NY spot include that day’s US mark. The CFTC annual futures-only financial files for 2010–26 contain no Singapore-dollar or Singapore bond contract identified by name.

- The **28 December SGS** state was +4 bp over five sessions, +11 bp over 21, 12 bp above the 50-day mean, 34 bp above the 200-day and realised volatility at 0.49 times its reference. The last US yield available at that Singapore close had risen 4 and 22 bp across five and 21 US sessions.
- **[Five closest historical states for each asset](t09_nearest.csv)** give cumulative and daily outcomes. C12 distances compare pre-event momentum, trend, US yields and volatility in equally weighted standardized groups. Three groups must overlap. The reference is 28 December, with no future January prices. The five closest SGS states by distance were 12 October 2018, 25 January 2022, 13 April 2018, 14 April 2021 and 14 October 2016. From prior close to D0, +1 and +2 the respective SGS changes were −1/−4/−3, −3/−2/+3, 0/0/0, −2/−4/−3 and 0/0/−2 bp.
- Missing New York closes on 26 December 2016, 2 January 2017 and 26 December 2022 remain blank. The 200-day states for April 2017 and April 2023 and the volatility ratios for both statements in each of those two years are unknown. The independent ECB series has a complete set. All main 20-session and reaction windows are complete.

## Sources and controls

- **Roster fixed before the market comparison.** [The 41 dates and policy links](t09_roster.csv) come from HuwaWei’s MAS statement archive, checked for matching actions and dates against all 41 local SG_MAS history notes. C47 lists the same 34 dates from 14 October 2014 and puts them at 00:00 UTC. Seven earlier dates are used without verified timestamps. Scheduled observations cover two per year through 2023, with March 2020 replacing April, then four per year. Extra decisions were 28 January 2015, 25 January 2022 and 14 July 2022. Maximum gap was 198 calendar days from 30 March to 14 October 2020. No known missing decision. The histories may share sources and exclude intervention and guidance between statements. Higher band centre or faster slope is tighter, lower centre or slower slope is easier. The April 2012 slope increase also narrowed the band.
- **SGS.** Daily average buying yield of government securities dealers for the two-year benchmark. From 2009 to 28 December 2026 all expected Singapore weekdays excluding public holidays agree with the archive. The Terrigible archive ends 6 October 2026 and agrees exactly with all 699 overlapping observations in the Dashboard series beginning 26 December 2023. The benchmark can roll and is not a fixed security or a policy futures price. UST is the US Treasury daily par curve. For the primary 20-session spread, subtract UST on matching dates or the last open US session during US bond holidays. The previous US close was needed on 13 October 2014 and 13 October 2025. [Dates and levels for both clocks](t09_spread_dates.csv).
- **SGD basket.** Geometric mean of 12 foreign currencies per SGD at the ECB daily reference fixing, rebased to 100 at the first observation in 2009. [BIS Singapore weights](t09_weights.csv) for 2005–07 cover 85.2% of the broad index and are renormalised. The fixed period predates the sample. TWD is missing from the ECB panel. These are trade weights, distinct from MAS’s undisclosed basket, band centre and intervention. On 19 policy changes the 2020–22 weights applied retrospectively match 17 directions and the published BIS broad nominal index matches 15, versus the primary basket’s 16 and always tightening’s 11. The later weights give +0.173% over 27 November to 28 December. The BIS series ends 21 December, so its 28 December state is unknown.
- **USDSGD.** Use OANDA days beginning 17:00 NY and labelled by the following local day through 10 December 2026. Thereafter take Yahoo hourly bars for 16:00 to 17:00 NY, same NY date. No Yahoo daily date inference. The two sources provide 500 overlapping terminal observations with a 95th-percentile discrepancy below 0.2%. The ECB alternative matches the basket clock. Use native Singapore weekdays, ECB TARGET reference dates, BIS published weekdays and NY FX weekdays excluding Christmas and New Year’s Day. No price is carried through a blank session.
- **[22–28 December audit](t09_audit.csv).** Main SGS, US, basket inputs, spot and ECB series run to 28 December and are observed on 22, 23, 24 and 28 December. The 25th was Christmas and 26–27 the weekend. The raw Yahoo holiday bar is excluded. No BIS observation after the 21st enters a result.
- **Reproduction.** After the shared common and market downloads, run [t09_inputs.py](code/t09_inputs.py), [t09_roster.py](code/t09_roster.py) then [t09_mas.py](code/t09_mas.py). The last step calls [t09_figures.py](code/t09_figures.py). The input pins are [recorded here](t09_sources.csv). Historical mirror checks use the D10 revision and the starting main revision embedded in the code.

### Sources wanted

Direct MAS statements, Advance Release Calendar and Survey of Professional Forecasters were unavailable on the MAS host. A dated January poll tabulating expected slope, centre and width would establish the consensus. The public headlines do not identify its panel or vote count.
