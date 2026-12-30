# Decision calendar and public expectations

[upcoming.csv](upcoming.csv) is a fixed input as of 17 Dec 2026 11:42:03 UTC. For each bank take the first decision at or after the cutoff. Also include the following BoE and ECB dates as both banks meet on the 17th. All nine setups use only marks available through the completed **16 Dec 17:00 New York** close. For the BoJ and 2027 meetings this is a provisional snapshot, before the eventual eve of the decision.

## Timing

* Matched local dates, bank by bank, to [the 29 Nov calendar in the pinned base](https://github.com/mayank201181/Claudemacrotrades/blob/1f18fdf7f128b3f3c4661e33d9869f6696a3fedd/countries/cb_meetings.csv) and [C03's 15 Dec snapshot](https://github.com/mayank201181/Claudemacrotrades/blob/9d8052a742960f610468e3fbab950ae261984177/research/c03/code/calendar_schedule.csv). The source field identifies the underlying issuer schedule recorded there. No issuer page needs to be live for replay.
* Checked UTC conversions using the local clock and IANA zone in those files. For Dec BoE and ECB the announcement clock comes from the calendar. For 2027 BoE, ECB and Fed it is the standard time applied to the scheduled date. The Fed's [12 Nov revised calendar](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261112a.htm) confirms 26–27 Jan as tentative. BoC, RBA and RBNZ carry issuer clocks.
* BoJ on 18 Dec is **date only**. Its [C03 timing record](https://github.com/mayank201181/Claudemacrotrades/blob/9d8052a742960f610468e3fbab950ae261984177/research/c03/code/forward_clocks.csv) reports no fixed statement time on 11 Dec. The two 16 Dec calendars below give 03:00 and 03:30 UTC estimates. Neither is a firm clock. The 06:30 UTC press conference is a separate event.

## What was expected before the 16 Dec close

| Local decision | Previous → consensus rate, 16 Dec 14:53:48 UTC | Economists expecting the move, poll publication UTC |
|---|---|---|
| BoE 17 Dec | 4.00 → 4.25% Bank Rate | 34/60 on 11 Dec 12:16:12 |
| ECB 17 Dec | 2.50 → 2.75% deposit | 73/73 on 9 Dec 12:17:44 |
| BoJ 18 Dec | 1.25 → 1.50% policy rate | 70/70 on 9 Dec 22:00:18 |

* [Myfxbook capture](https://github.com/QuarkFX/forex-economic-calendar/blob/7f1eae672afb16ca61179213224f6804cc9b79c3/output/myfxbook_21days.json), entries mfb_318898, mfb_318904 and mfb_318960, committed 16 Dec 14:53:49 UTC with empty actual fields. [Forex Factory capture](https://github.com/Noman123p/ff-news-desk/blob/06baaa2b1753dfdb044fbd011886fc14be5f4d90/data/weeks/2026-12-13.json), 16 Dec 02:14:49 UTC, entries 25ae91d2e094 and e150dd0d0172 give 4.25% and a 5–0–4 MPC split (hike–cut–hold). The BoJ field there is an inequality.
* [C03 poll register](https://github.com/mayank201181/Claudemacrotrades/blob/9d8052a742960f610468e3fbab950ae261984177/research/c03/code/calendar_polls.csv). Rechecked FinancialJuice wire IDs 9890313, 9886634 and 9887532 against the [three hashed archives](https://github.com/mayank201181/Claudemacrotrades/blob/9d8052a742960f610468e3fbab950ae261984177/research/c03/code/calendar_pins.csv) fj11, fj9 and fj10. Earlier BoE snapshots on 10 Dec at 14:43:41 UTC had 26/56 economists expecting a hike and at 14:43:19 UTC had 8/15 gilt dealers expecting one (IDs 9888774 and 9888772). The panels and sample sizes differ. Neither the calendar forecasts nor panel shares measure priced basis points.

**Sterling forward proxy, for reference only.** A [16 Dec 20:22:53 UTC calculation](https://github.com/jakefoulkes1/mpc-communication-index/blob/2acdb4e6ff1744b90ec7d3f02053050c0b132ffb/data/predictions/rehearsal-2026-12-16.json) for 17 Dec uses the **15 Dec** SONIA forward of 4.1886% less **14 Dec** SONIA of 3.9862%, or **+20.24 bp**. A [second public curve estimate](https://github.com/coulibay-quant/policy-path-vs-pricing/blob/4f422531f8f944d2f2dcdb206a31e020469bc8b7/outputs/2026-12-16/apercu_BOE.csv) committed 16 Dec 20:39:39 UTC gives +21.53 bp for 17 Dec and an incremental +10.23 bp for 4 Feb, also from [15 Dec marks](https://github.com/coulibay-quant/policy-path-vs-pricing/blob/4f422531f8f944d2f2dcdb206a31e020469bc8b7/outputs/2026-12-16/apercu_20261216_2121.html). Both are lagged calculations on the same underlying curve. They do not supply a 16 Dec settlement or enter the historical distance calculation.

## Windows with other announcements

* From **16 Dec 17:00 NY to 17 Dec 17:00 NY** (day 0), both GBP and EUR include BoE at 12:00 UTC, ECB at 13:15, US initial claims at 13:30 and the ECB conference at 13:45. Extending from that same starting close to **18 Dec 17:00 NY** (+1) adds Japan CPI on 17 Dec at 23:30 UTC, BoJ and UK retail sales on 18 Dec at 07:00 UTC. See the above Myfxbook capture, including mfb_318915, mfb_318931, mfb_319069 and mfb_318981.
* **17 Dec 17:00 NY to 18 Dec 17:00 NY** (BoJ day 0) therefore includes Japan CPI. The provisional BoJ snapshot is one close earlier than that window's start. In 2027, BoC and Fed on 27 Jan also share a day-0 window, as do BoE and ECB on 4 Feb.

## Sources wanted

Direct, timestamped meeting-date OIS strips for each future meeting and a confirmed BoJ release time. The [16 Dec wire archive](https://github.com/bruce851117/mh-archive-pipeline/blob/54562dc14da840ea83389014b6bba4799c90a217/data/archive/2026/12/2026-12-16.json) lists rate-probability headlines without numeric odds. No rate was inferred from their titles.
