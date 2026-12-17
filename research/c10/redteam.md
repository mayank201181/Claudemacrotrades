# Red team | A useful ranking needs a visible line

**The near-line advantage survives changing clocks, but its size depends on when traders recognize an operation.** In 2022–26, the five-session gap falls from 12.99 percentage points with immediate recognition in A to 5.72 across all B dates with a published two-year reference. With no public reference, 18/240 windows hit (7.5%, 3 episodes), slightly above the 6.7% near-line rate in B. A missing line offers no reassurance.

**The 365-day filter is the main failure.** Requiring quarterly disclosure to enter A leaves 567 eligible five-session windows and removes every hit. This holds at all three horizons, so quarterly-only A cannot establish a hazard rate. Adding [two earlier confirmations](redteam_announcements.txt) restores 6 positive windows, all from Oct 2022. The one- and five-session lags below assume perfect recognition after a delay.

## Five-session tests, 2022–26

Hits over eligible closes are descriptive. Inference uses **episode blocks**. The episodes column gives near-hit episodes over represented blocks. The final column deletes one block at a time, preserving subsequent reference history. Dashes mean no hit episode. Controls belong to the nearest first day, positive windows to their next operation’s episode.

| Sample and timing | Near | Far | Gap, pp | Episodes | Delete-one gap, pp |
|---|---:|---:|---:|---:|---:|
| A · Actual dates known at close | 16/111 | 9/632 | +12.99 | 4/6 | +9.28 to +16.89 |
| A · Omit closes on buying days | 16/110 | 2/620 | +14.22 | 4/6 | +10.64 to +18.16 |
| A · First-day targets only | 15/111 | 0/632 | +13.51 | 3/6 | +10.10 to +18.29 |
| A · First day after 20 quiet sessions | 11/84 | 0/529 | +13.10 | 3/5 | +9.68 to +18.03 |
| A · Latest trigger instead of highest | 18/261 | 7/482 | +5.44 | 5/6 | +3.41 to +7.17 |
| A · Recognized one session later | 19/114 | 4/626 | +16.03 | 4/6 | +11.94 to +20.47 |
| A · Recognized five sessions later | 18/115 | 1/613 | +15.49 | 3/6 | +11.88 to +20.51 |
| A · Quarterly disclosure only | 0/39 | 0/528 | — | 0/5 | — |
| A · Disclosure plus two official confirmations | 6/72 | 0/532 | +8.33 | 1/6 | +0.00 to +11.54 |
| B · All dates with an actual line | 22/187 | 13/893 | +10.31 | 5/6 | +7.99 to +17.50 |
| B · All dates with a quarterly disclosed line | 14/209 | 8/819 | +5.72 | 3/5 | +3.46 to +7.04 |
| B · Disclosed line, first-day targets | 11/209 | 4/819 | +4.77 | 3/5 | +2.93 to +6.26 |

- **Overlap.** The 15 near first-day hits represent 3 starts. Removing purchase closes gives 18 total hits in 730 windows. That explains how the desk’s numerator can arise while leaving different denominators. The 20-session quiet filter is retrospective. [Episode contributions](redteam_attribution.csv)
- **Hindsight.** An intentionally invalid line looking ahead five sessions gives 12.99 pp. Restricting reference updates to first days gives 12.99 pp. The pre-2001 immediate gap is 6.01 pp on 947 origins, with 0 meeting the public filter. [Takagi, introductory note 1](https://doi.org/10.6000/1929-7092.2014.03.07) dates the backfill to July 2001. [Publication windows](redteam_disclosures.csv)
- **Date labels.** On 707 common dates, the immediate gap is 12.79 pp at 17 NY, 12.56 pp at noon and 15.58 pp using Yahoo labels. The same-label Yahoo return correlates 0.04 with Dukascopy’s NY close versus 0.94 one weekday forward. The latter uses hindsight. The same-label range contains 1,226/1,235 noon marks versus 72.6% one weekday forward, so keep the original range date. [Clock checks](redteam_alignment.csv) and [last quote](redteam_close_check.csv)

Run `python redteam.py` from this folder to reproduce [all horizon checks](redteam_scores.csv) offline. [Rebased daily marks](redteam_clock_inputs.csv) preserve relative distances. Clock tests keep the primary session grid. The desk replication uses each feed’s own calendar.
