# Macro Desk — status

Desk handover · 29 Dec 2026 · SGT unless marked. Oct–Dec 2026, Jan onward 2027. “Open items N” anywhere (code, notes, tasks, old pull requests) means `docs/status/N.md`. [Index](docs/status/README.md).
Put detail in `docs/status/N.md` above the word-for-word line. Give a new item the next free number, its own file and one index row.
Keep one line here per live piece, open item or standing decision. Change or remove it when it ends. Keep the dated story in [history](docs/history.md).
If a pull request conflicts here, take this page from main and move your text into `docs/status/N.md`.
Add decisions at the top of [decisions](docs/status/decisions.md), one line each. Only standing rules belong here.
Update [what runs](docs/status/what_runs.md) when a job changes and this table if affected.

## What is live

| Piece | When | Current state |
|---|---|---|
| [News](docs/status/157.md) | Package closes when both source checks are in, about 07:50 to 08:00 | Top tab Brief, a trial since 1 Jan (his words): one Opus 5.6 page shown as News, Shows, Ahead and Signals, each numbered from 1, then Unique (unusual reasons behind views, global and local, daily from 3 Jan, he judges whether it is too much) and last Comments of Fable 5.2 Max and Neon (twice a day, [160](docs/status/160.md)); Neon's page under Sources, Neon news (Grok and Codex pages ended 30 Dec). At most 30 items and no target (his words 1 Jan): 7 always there, last, without headings (highs and lows, days ahead with our lean, positioning, seasonality, trend, YouTube shows, podcasts, as many as are worth it), 2 on AI, up to 21 more; the rest in a closed list. From 2 Jan every source link is opened before mailing. Price charts and research cards under items. Light yellow on at most a quarter of each item. Sources carry the study link and what happened after the earlier cases. No counts of earlier 52-week stays (his words 1 Jan). One sentence where a market is stretched to its top or bottom 2% (his yes 1 Jan). Moves of 3 sigma or more over 1 to 5 days stand in the first table (his words 1 Jan, from Sat 2 Jan). On the Opus page highs and lows, positioning, seasonality and trend are tables whose markets open a card, below them "Levels to watch" for the next session (his ask 2 Jan), a blue box marks odds of 60% or more, and up to four items come from Neon (his words 1 Jan); in the daily tools from Sat 2 Jan. Opus page written in its own thread from 31 Dec, no Duet. Code publishes from Drive. |
| Writers | 30–31 Dec, pages about 30 to 40 minutes after the package | From 31 Dec two: Opus 5.6 high in its own thread and Neon, from one shared package. The Opus mail carries the full page with charts. |
| Readers | Overnight | From the night to 1 Jan Codex alone, twice; Grok's reading is paused (his words 31 Dec 08:43), but from 1 Jan it makes market notes for Fable's trade ideas ([151](docs/status/151.md)), Neon in the Gemini app is the backup. Neon in the Gemini app checks Codex's notes ([136](docs/status/136.md)); what it cannot finish goes to the writers marked unchecked (31 Dec 08:51). Codex and Grok have buttons beside the Opus 5.6 and Neon digests on YouTube and Podcast ([161](docs/status/161.md)); lists on Substack too. |
| [Codex](docs/status/151.md) | Nightly 00:25 to about 07:35 | Reads all sources twice, checks no notes, on the cloud machine, Mac closed; worked every night since 31 Dec. |
| [Gemini order files](docs/status/136.md) | 22:03, 01:20, 05:17, 06:54, 07:50, 22:40 | Nine daily Neon tasks do what an order file in Drive says (notes check, web searches, Neon's trade ideas, from 3 Jan unique views), steered from the cloud, Mac closed. Local and subject searches 23:00. |
| Gemini inputs | 02:00–07:00 | GRES 02:00/03:00, makers 03:00/04:00, market searches 03:00/04:00/07:00, analogs and scenarios 04:00, AI 05:00, preview 06:05. |
| Gemini updates | 06:10, 06:12, 06:40 | Marker checks closes independently. Maker checker follows. Pipeline still supplies correlation inputs. 23:00 sweep. Checks at 15:00 weekdays and 17:00 daily. |
| Morning sources | 04:03–06:44 | Slack via Drive 04:03, transcripts 04:20 (expanded 30 Dec), freezes 04:33/06:44, Opus YouTube 05:12 (from Codex's notes since 2 Jan, old job as fallback 05:55) and Podcast 06:00, inbox 06:02. |
| Searches | 05:40–06:13 | Weekday papers 05:40, media attention 05:45, Exa 05:51, Bloomberg 05:56, angles 06:11, Asia 06:13. |
| Files | 06:04–06:46 | Closes 06:04, extremes 06:10, odds 06:20, Factor 06:24, MSD brief 06:30, study leads 06:31, pack 06:38, bundle 06:46. |
| [Grok](docs/grok_x_sweeps.md) | 05:40 onward | Bank calls plus five updates, console 06:50, Missed 09:45, weekday Asia 10:15/13:15/16:45. Crowding Sun 17:00 only. |
| [Themes](docs/status/150.md) | 06:30–12:00 | X backfill 06:30, daily mail by 10:10, lasting debates 10:37, reasons at noon for next update. Grok release check Mon/Thu 11:17. |
| Dashboard | On demand | Vercel `site/` on main, private Supabase reads, data branches and private Blob. News warning from 10:30. Historical data requires sign-in. |
| Apps Script | Every 1/5/10/15 min | Access codes / Grok / staged spec edits / mail and Drive. FeedCheck about 06:55. Hourly sleeve loader idle. |
| `dash-ingest` | On post | v36 at `6e0afa3`. Full editions protected. Gemini book frozen. |
| [Trades tab](docs/status/160.md) | :12/:42, rounds by 11:00 SGT and 11:00 New York | `dash-ideas`. Fable 5.2 max and Neon, first round Thu 31 Dec. The old books stay frozen. Both models also write Comments in the Brief, since 2 Jan 18:40 SGT twice every weekday (his words): by 11:00 SGT and about 10:00 New York. |
| `dash-mark` | Hourly :07 | v21 at `9be71c3`. Tested ideas and bars only. |
| `dash-trend` | Tue–Sat 08:30 | TM1 v11 at `998017b` ([58](docs/status/58.md)). Separate from TL1. |
| Relays | On call | `dash-history` v5 at `998017b`. `dash-gdelt` v4. |
| Database | Hourly :25, daily 06:40 | `dash.refresh_pos_cache()` and `dash.refresh_scores()` respectively. Scorer 09:57. Stance has no writer since 22 Dec. Event library loaded by hand. |
| [Actions](.github/workflows/) | 06:07 marker | Hybrid, Drivers, Technicals, TL1, History append, Attention, both Analogs jobs, foreign flows and C09. Vol follows Hybrid. |
| History and Movers | After History | Early append waits for 17:50 New York. Seasonality publishes after History with :11/:41 backup. Late settlements retry every 10 min for up to 5 h. |
| Watch | 01:42, 07:42, 09:42, 13:42, 17:42, 21:42 | Upcoming also follows Attention. Money due 07:03/19:03. Grok calendar every 3 h, 06:47 and after Countries. Forward table first Sun 12:17. |
| Other data | Daily unless noted | Countries six slots from 01:17, Alt 01:30/06:15/22:30, Asia flows 06:20/09:50/18:20/22:20, foreign flows 06:37/20:37. |
| Market jobs | Repeated slots | Hybrid 05:10/06:20/12:40, Drivers Tue–Sat 06:40 and Mon–Fri 18:40, 4H :12/:42, Milton Berg Tue–Sat 06:30/07:30. |
| [Maps](docs/status/159.md) | With the Vol job | Analytics > Maps, Gamma 1M only. Opens on 5-day median vols; box "Vols" shows the latest day. Vega, forward vol and correlation stay off: too few and too jumpy public trades. |
| CFTC | Thu/Sat 04:45, 07:30 | Futures and options since 2 Jan, futures only beside it, on every tab ([56](docs/status/56.md)). Daily holiday catch-up 05:15. Separate monitor Tue/Thu/Sat 12:13. |
| Health | :23/:53 and after jobs | Backup clock, automatic retries and silent repairs 09:37/17:37. Trend flagged 29 Dec for USDINR only. |
| Watchdogs | 07:43/12:43/23:43 | Schedule checks with 18:47 backstop. Research Radar 19:43 and screen 20:07. |
| Research | 08:13 daily, Sun 17:41 | Codex scan and three-day check, Sunday week ahead. Deep dives Mon/Thu 16:37. Look-back Tue–Sat 10:23 from 31 Dec on Opus, Codex, Grok and Neon. |
| Regular reviews | Sun, Mon, monthly | Sun study 16:43, fundamentals 18:41, apply rules 20:10. Mon STATUS 08:45. Event-moves sync listed for the 2nd at 11:17. |

### Paused or off on purpose

- 13 Nov · Claude email digest stays off. ChatGPT video and podcast copies stopped after 23 Nov.
- 20 Dec · Dollar drivers and correlations side emails stopped. Accuracy check writes history without routine mail.
- 22 Dec · New trades paused across all books (R112 in force 23 Dec 00:01). Restart requires owner approval.
- 23 Dec · Both old Takeaways, their watchdog and backstop, and both intraday top lists off. Comparison off 24 Dec, old mail alert off 26 Dec.
- 24–25 Dec · Fable stopped completely. Original Neon and Pipeline Neon pages paused 25 Dec. New writer trials are separate.
- 27 Dec · All trade upkeep off, including marks, fills, closes, reviews, sleeve, year-end jobs, Gemini red team and structural run. Keep `trade_upkeep_stopped` in `dash.config`.
- 27 Dec · Opus alone ended permanently. Four Gemini jobs paused for capacity were due back 28 Dec. Restart unconfirmed.
- 28–30 Dec · Hybrid left News 28 Dec. Carbon stops reading and writing from 30 Dec: all eight tasks paused 29 Dec 10:20, hidden on News and Sources 10:37. Antigravity stops reading and writing, hidden 29 Dec 14:16; it checks finished pages and keeps its 50 web searches.

## Open

### Waiting for the owner

- [1](docs/status/1.md), [1a](docs/status/1a.md) · 10–13 Nov · Trim connectors on active digests and other tasks, tidy key-holder labels and decide on stray test copies.
- [10](docs/status/10.md) · 10 Nov · Remove the temporary merge task, retired probe and four obsolete Drive copies when convenient.
- [1b](docs/status/1b.md), [39](docs/status/39.md) · 15 Nov–9 Dec · Decide when to drop Podwise after a clean week, how to route misses and whether to clear old Drive copies.
- [22](docs/status/22.md) · 22 Nov · Confirm redaction in the owner-controlled Gemini email prompt.
- [0c](docs/status/0c.md) · 10 Dec · Delete the orphan a52-candles function in the dashboard.
- [55](docs/status/55.md) · 12 Dec · Keep or retire TM1 and choose 5/35 or 5/20 for TL1. If TM1 stays, port the missing-close fix.
- [110](docs/status/110.md) · 18 Dec · Confirm the cleaner consensus wins tied net counts. The current code prefers it.
- [118](docs/status/118.md) · 19 Dec · Connect the Gemini scheduler for seasonal stories, then verify batch one.
- [119](docs/status/119.md) · 19 Dec · Approve removal of the misfiled watchdog alert from the podcast feed.
- [154](docs/status/154.md) · 27 Dec · Confirm X call caps for both routines.
- [134](docs/status/134.md) · 29 Dec · Review the eleven remaining Opus reading jobs. Keep them running pending approval.
- [157](docs/status/157.md) · 29 Dec · Choose the permanent News writer after the shared-package comparison.

### Checks, builds and dates
- [31](docs/status/31.md) · 27 Nov · Add the second source field to the Exa prompt on replacement — no result recorded.
- [28](docs/status/28.md) · 27 Nov · Check four missing A9 timestamps before backfill and refresh A3 betas every few months.
- [32](docs/status/32.md) · 30 Nov · Find national replacements and alternate readers. Check PH/FR money on runner, NZ feed and Singapore MAS access.
- [46](docs/status/46.md) · 5 Dec · Check the analog and scenario Docs — no result recorded.
- [44](docs/status/44.md) · From 5 Dec · Review week-one missing rows and checker notes — no result recorded.
- [60](docs/status/60.md) · 13 Dec · Assess noise in early second reviews — no result recorded.
- [77](docs/status/77.md) · 14 Dec · Check the Review timeout on the read-only share route.
- [11](docs/status/11.md) · 14 Dec paste · Confirm the queued 4 Nov TM1 replay landed — no result recorded.
- [80](docs/status/80.md) · 15 Dec · Confirm section L in the market pack — no result recorded.
- [81](docs/status/81.md) · 15 Dec · Reconcile C05 high and medium findings against later fixes.
- [56](docs/status/56.md) · 16 Dec · Older CFTC monitor still needs the twice-weekly change.
- [78](docs/status/78.md) · 16 Dec · Check remaining data-host access for the daily scans.
- [91](docs/status/91.md) · 16 Dec · Asia flows lacks permitted SET, IDX and Bursa data.
- [94](docs/status/94.md) · 17 Dec · Close publisher gaps in policy rates and Indian yields. Refresh RBI history annually.
- [95](docs/status/95.md) · 17 Dec · Verify Japan wages, SA/NZ revisions, NSDL zeros and EIA/Indeed tags.
- [98](docs/status/98.md) · 17 Dec · Add Milton Berg to Health and retest thrusts once breadth history builds.
- [101](docs/status/101.md) · 17 Dec · Check blocked sources, policy and CFTC timestamps, PortWatch break and partial comparisons.
- [104](docs/status/104.md) · 18 Dec · Verify untimed central bank events in Data Desk — no result recorded.
- [66](docs/status/66.md) · 18 Dec · Decide the T+1 freshness convention and check unresolved closes and forward inversions.
- [113](docs/status/113.md) · 19 Dec · Confirm NSE 2027 switch, KRX futures and C1/C5 live fields. Job checks — no result recorded.
- [119](docs/status/119.md) · 19 Dec 23:43 · Verify watchdog final line and no repeat chain — no result recorded.
- [23](docs/status/23.md), [62](docs/status/62.md), [133](docs/status/133.md) · 20–23 Dec · Check History FRED rows, pack credit and funding, and section B after throttling — no result recorded.
- [120](docs/status/120.md) · 20 Dec · Correct RATE_MATH in the private checker. Keep its flags excluded.
- [103](docs/status/103.md) · Mon 4 Jan · Look at the first deep dive written with an IN SHORT section, on the Deep dives tab.
- [132](docs/status/132.md), [133](docs/status/133.md) · 22 Dec · Rebuild FX volatility history on forwards before relying on percentiles or Hybrid gaps.
- [85](docs/status/85.md) · 22 Dec · Need post-Feb 2020 NYSE breadth history for the 80-80 setup. Check gilt coverage on 4 Jan.
- [137](docs/status/137.md) · 23 Dec · On the next edit use the fresher AAA 10Y close in Attention.
- [62](docs/status/62.md) · 25–28 Dec · Resolve the listed publisher blocks and stale series, including PortWatch. Investigate the month-end calendar test.
- [148](docs/status/148.md) · 26 Dec · Pass the plain sentence into the News input file.
- [126](docs/status/126.md) · 27 Dec · Verify Studies on the signed-in site — no result recorded.
- [135](docs/status/135.md) · 27 Dec · Fill short histories and chart gaps and adjust cocoa rolls.
- [78](docs/status/78.md) · 27 Dec · Verify first Sunday brief by 18:30 — no result recorded.
- [71](docs/status/71.md) · 27 Dec · Confirm first revised Gemini digest reads and independent Marker comparison — no result recorded.
- [154](docs/status/154.md) · 27 Dec · Reassess Grok prompts on the 4.8 release.
- [140](docs/status/140.md) · Fri 1 and Sat 2 Jan · Antigravity's check of the 25 full items on Opus and Neon, in the cloud. Both done, Sat by 08:43; 93.5% of its week left 2 Jan 08:44 SGT, a morning costs 5 to 6.5 points, refresh Sun 3 Jan 05:46; its 50 web searches run on Gemini's schedule these two days, on both from Sun 3 Jan (his tap 31 Dec 08:44).
- [32](docs/status/32.md) · 28 Dec · Refresh installed Access.gs to point code emails to Admin.
- [133](docs/status/133.md) · 28 Dec · Align Asian equity and FX closes. Fill database event and consensus gaps separately from Watch.
- [155](docs/status/155.md) · 28 Dec · Investigate four incomplete archived editions and three outstanding ingest tests.
- [157](docs/status/157.md) · 28 Dec · Repair the failed-refresh warning test in place_browser.cjs.
- [28](docs/status/28.md) · Late Dec · Rerun A11 for previously unpublished holidays — no result recorded.
- [107](docs/status/107.md) · 29 Dec 06:29 · Check Vol in the next desk list. All five input rows expired in this edition.
- [154](docs/status/154.md) · About 6 Jan · Backfill of X writers ends (74 of 96 accounts read on 2 Jan), then its 06:30 routine goes off.
- [140](docs/status/140.md) · 29 Dec 10:15 · Check delivery of the writing-only proposal for 31 Dec — no result recorded.
- [62](docs/status/62.md) · 30 Dec · Weekly yield, gold and silver studies on Technicals skip holiday weeks and stay at 18 Dec until after 8 Jan; the fix changes the frozen bar builder. Bank Indonesia, Banca d'Italia, Korean exports and IMF port calls still open.
- [62](docs/status/62.md) · Fri 8 Jan · AAII: has its spreadsheet caught up? The last two weeks were entered by hand.
- Voices and Questions stay visible, marked paused since 22 Dec (his card 31 Dec, [62](docs/status/62.md)).
- [136](docs/status/136.md) · Sun 3 Jan · Compare Gemini's web searches with Antigravity's; first daily double reading for unique views by Neon, after the 07:50 chat.
- [170](docs/status/170.md) · Sun 3 Jan · Library of past shows back to January 2026 is complete (20,484); Antigravity reads it until 05:46, Neon to Wed 6 Jan.
- [153](docs/status/153.md) · 30 Dec · First full Opus email with post charts checked; waiting for his verdict on the News pages.
- [157](docs/status/157.md) · 30 Dec · 31 Dec: two readers, two writers, 25 items a page, only those checked, aim 5 minutes.
- [134](docs/status/134.md), [140](docs/status/140.md) · 30 Dec after 22:00 · Reconcile the proposed high/max test and scoring with Hybrid’s retirement before any build.
- [151](docs/status/151.md), [157](docs/status/157.md) · 2 Jan · Codex reads alone; second night done 07:25, 10 points of its week, 13% used, next reset Fri 8 Jan 09:07, enough for the nights. First run of Neon as checker of Codex's notes.
- [156](docs/status/156.md) · 2 Jan 00:05 · Live: late captions asked again, Gemini listens 17:00 and 20:00 SGT to videos without captions. PRs 1425 and 1428 merged without Codex (its review limit was used up). Open: the 20:00 run failed on 31 Dec and 1 Jan; look again Sat 2 Jan, 23:52.
- [158](docs/status/158.md) · 31 Dec · Opus YouTube and Podcast digests run on (he likes them). Supadata credits: 18,978 of 30,000 used 31 Dec, about 1,700 a night, Auto Recharge on since 31 Dec (US$10 per 5,000 at 90%), cycle restarts 14 Jan. OPEN: check on 8 Jan that the searches go on after the first pack. Searches stop below 2,000. Backup for failed YouTube feeds, at most 2,000 credits a day.
- [163](docs/status/163.md) · 1 Jan · Nights run in the cloud, laptop closed (first one 31 Dec); disk 100 GB since 1 Jan; shared files packed 2 Jan, limit 50,000. Keep branch `claude/project-thread-ld8k01`, the cloud machine loads its program from it.
- [165](docs/status/165.md) · 31 Dec · Seasonality > Attention signals: any 10 sessions of the year, or next 50, 100, 250, at his 90% filter, or 5 of 5 in the last 5 years. Open: reasons for its "Why" column.
- [167](docs/status/167.md) · 1 Jan · Every link of both News pages is tapped daily at 08:57 SGT from Sat 2 Jan, after they are up; faults are repaired, he hears only of what cannot be.
- [168](docs/status/168.md) · 1 Jan · Closes behind the Brief are fetched and checked Tue to Sat 06:08 SGT, Interactive Brokers where the official source is late; first run done 2 Jan.
- [169](docs/status/169.md) · 2 Jan · Alt data that speakers on shows name: five free series on the Alt data tab, and a daily search for the second speaker on the same number. Open: first read of the 15 January US tax payments, Fri 22 Jan.
- [78](docs/status/78.md) · 30 Dec–6 Jan · Update C45/C58 on Spain and Chicago, claims 31 Dec, Germany/ISM/JOLTS 5 Jan and ADP 6 Jan. Update C21 and C22 as releases and consensus arrive.
- [149](docs/status/149.md) · After 30 Dec · Add Fed minutes, BSP dates when published and missing seasonal coverage. Refill manual dates by May.
- [78](docs/status/78.md) · 1 Jan · Score D10b through 31 Dec. Put available updates in the 3 Jan brief.
- [62](docs/status/62.md) · 2 Jan · Confirm FX, Hybrid and Vol end on 31 Dec without false stale flags.
- [146](docs/status/146.md) · 2 Jan · Deliver first Saturday look-back after catch-up from 28 Dec.
- [150](docs/status/150.md) · 3 Jan · Start weekly changes and report first-week usage.
- [62](docs/status/62.md) · 4 Jan · Recheck Australian releases, and the source of its current account, when the statistics office reopens.
- [Jobs](docs/status/what_runs.md) · 4 Jan 10:00 · Extend the event-moves calendar beyond January.
- [134](docs/status/134.md) · 4 Jan 12:00 · Check remaining use of the expiring page upload key.
- [62](docs/status/62.md) · Around 20 Jan · Save the Taiwan export orders seed after each release.
- [134](docs/status/134.md) · 31 Jan 12:00 · Check and renew the source-list upload key if still used. Extend Singapore’s calendar.
- [97](docs/status/97.md), [135](docs/status/135.md) · Before 2 Feb · Refresh the ISM input and shared lunar holidays, library pins and lag.js.
- [32](docs/status/32.md) · Before 25 Mar · Top up Countries release and meeting files.
- [148](docs/status/148.md) · Before end-2027 · Export new stay histories while hourly data remain available.

## Standing decisions and rules
### Purpose
- 22 Dec · Give the owner information. He takes the view, sets size and owns risk. Independent studies stay separate until useful (17 Dec).
- 6 Dec · Use the previous completed session. Show and investigate “stale by N trading days”. FX closes at 17:00 New York. Never overwrite a close with a quote.
- 23 Dec · Use settlements for Movers futures or label the substitute. Date delayed prints. Use the agreed late swap close in History and Technicals.
- 27 Dec · Movers σ = move divided by (1.2533 × prior mean absolute move of the same length). Look back 1 month for 1–2 sessions, 3 for 5 or 10, 6 for 20. 31 Dec: 4-hour view, 3 and 4 days, averages and a signed-in Close column live ([135](docs/status/135.md)).
- 13 Dec · Repair silently, flag lag on the tab and spare the owner checks. Tabs other than the morning page may be up to 12 h late. No repair count cap (24 Dec).
- 1 Jan · Top row: Brief (was News, his words 1 Jan), Grok, Trades, Themes (his words 1 Jan, 10:36 SGT), Search, Sources (Analytics as a group with its own row, Movers and Watch first in it; then Deep dives, Studies, Asia flows, YouTube, Podcast and the rest, Health last, whose own ⚠ does not light Sources; 1 Jan, 19:35 SGT) ([161](docs/status/161.md)). Watch opens on Upcoming (2 or 5 business days), then Attention and Money due. No Potential trades view.
- 26 Dec · For rare stays, three consecutive closes over half an average range outside the extreme end the case. One stay counts once. Owner judges regime and season.
- 12 Oct · Pre-register research, never peek, log deviations and keep outcome values out of chat and the repository.
- 17–26 Dec · Condition releases on prior moves, judge surprises against consensus and measure reactions through day two at most. Flag actionable findings until acknowledged.
- 19 Dec · Exclude USDTRY from all analysis tabs. No GARCH volatility forecast on the desk (25 Dec).
### News and Themes
- 23 Dec · Read every source to the end before selection. Reconcile counts to source indexes. Name anything unread and why. No screening or dropping inputs for time.
- 24–25 Dec · Check the actual writer model or say “Model not checked”. Date facts by occurrence. Only fresh forecast changes can rank high. No fixed ranks, quotas or topic penalties.
- 25 Dec · After a holiday use the market’s last trading day from 07:00, at least 24 hours. Mark repeats. US calendar for general news.
- 27 Dec · One scrolling page, age groups then Misc. Within each, importance and interest first, latest second. Combine one story, retain the tail, omit lean and reading labels.
- 27–28 Dec · Link each item and its Sources box or flag no public link. Include strikes for large expiries, post charts and helpful context. Check Watch without forcing links.
- 27 Dec · Keep quiet Themes lower, never delete them. No headline, no invalidation levels. Show both sides and only the speaker’s own reason or change of mind. Flag and exclude old views from counts.
- 28 Dec · No separate X search, heading or empty update per person. Score pages before proposing changes to the owner (26 Dec).
### Trades
- 22–27 Dec · Do not restart or repair intentional pauses. R112 bars new trades and new trade tests. Leave existing records at last prices. Never send broker orders.
- 25–27 Dec · 56 non-trade rules withdrawn, 47 trade rules retained on 25 Dec. R113 replaced R23 on 27 Dec. Check the database before reusing any number.
- 16 Nov–17 Dec · In-force rules outrank the [spec](docs/status/trade_book_spec.md). If resumed, raw positive EV at stated p, planned risk is 1R, one direction across book and sleeve except declared event hedges.
- 23 Oct–23 Dec · Price stop outranks thesis, target on touch, stop on hourly close, simultaneous touches at the stop. Gemini exits use its printed price. See [rules](docs/status/rules_in_force.md) for history.
### Models and usage
- 11 Nov · State expected cost before a long thread on the largest model at max effort.
- 17–26 Dec · Read the meter before scanning in Codex. Owner lifted the 30-point stop on 17 Dec. Gemini checks supplied research files. Keep study PRs as records where specified.
- 22–29 Dec · Claude default Opus 5.6, no Fable. Keep bulk reading off Opus. Existing digest jobs stay until approved. Check every subject reader before changing model labels.
- 31 Dec · Standing until he changes it: requested one-off paid jobs up to US$20 each and US$100 a calendar month. Check and log [138](docs/status/138.md), estimate, stop at limit, remove compute and report cost.
- 25 Dec · Scheduled costs and weekly Claude usage are separate. Paid daily page work allowed. Check the meter before starting and report first paid use. Reset 30 Dec 22:00.
### Email
- 27 Dec · Always include Trash. For deleted drafts use `list_drafts` with `in:trash`. Read full content including HTML and check unverified levels against originals.
- 13 Nov · Test with sends and writes removed from a separate stored prompt. A manual note cannot prevent side effects. Never fire paused digest copies as tests.
- 24 Dec · Mail only the owner. Leave other mail in drafts. Confirm receipt once and compare the delivered file.
### Code and pull requests
- 12 Oct · Finish the day’s work, choose and record sensible defaults. Bundle unavoidable owner steps in one visit, recommend yes or no and report visits.
- 24 Dec · Any new limit needs dated owner words or approval. Report skipped or narrowed work and why first. Never weaken a check.
- 10 Nov · [Branch](CLAUDE.md) from current main. Keep deployed work on main that session. Merge documentation that session unless directed otherwise. List undeployed live changes as open.
- 13 Dec · Request `@codex review` for live code. Resolve or answer P0/P1 before merge. After 20 minutes without a reply, merge and record silence. Docs exempt. Claude independently reviews Astra.
- 24 Dec · Follow [verification](docs/verify.md). Check outputs, dates and final gates. Check delivery separately from the schedule. Keep running and repo copies byte-identical. Match each prompt edit once and compare the stored bytes.
- 10 Nov · [Re-pin](docs/status/2.md) affected stubs after merge and check the dry response. Confirm Trend rows within the 2 s CPU budget. Never rerun 049 over 051 (28 Dec).
- 28 Dec · Keep merged branches for pinned imports. Check Apps Script minutes before adding timers. Model names in commits and PRs only in attribution (8 Oct).
### Privacy
- 8 Oct · Keep the repo public for imports. No trade, position, theme or digest data, personal details or credentials in files, tests or logs. Keep personal admin off the dashboard.
- 10 Nov · Treat downloads as untrusted. Leave permissions unchanged. Regenerate private content from source, read back and diff before renaming. Batch reads. Confirm destructive writes.
- 24 Dec · Ask before changing access, deleting or overwriting data, dropping a feed or edition, or exceeding approved spend. Keep secrets off external runners.
- 28 Dec · Whole-dashboard access lasts 15 days from code entry. Astra read-only and single-tab links have no expiry. Preserve gates. Admin, codes, revocation, private history and writes stay restricted.

## Where to look

[README](README.md) · [Archive](docs/status/) · [History](docs/history.md) · [Verify](docs/verify.md) · [Permissions](docs/allowed.md) · [Guardrails](docs/status/guardrails.md) · [Working conventions](docs/status/working_conventions.md)
