# Input map: every input of the Macro Takeaways, its one writer and its readers

Set up 4 Dec 2026 on the owner's yes (thread "Consolidate inputs into both Takeaways"). The rule of this file: **every
stored input has exactly one writer**. The Takeaways runs never write an input; Gemini writes only its own Drive
folder; Claude feeders write only their own titles. A new input gets a row here before any Takeaways reads it.
Times are SGT. "Both" = the Fable and Opus Takeaways (every rule in force is scope `both`).

| Input | Single writer | Lands | Where | Read by | Through |
|---|---|---|---|---|---|
| Slack digest | Claude task `trig_01H1iRyyynLEybfv6E8JwVEZ` | 04:03 | Drive `slack_digest_latest` (+ pointer email) | both | R34, loader 3c |
| Transcripts | Claude feeder `trig_011ybXd1mZjsDPYWFyu7VtX6` (Haiku thread) | 04:20 | Drive `transcripts_index_latest` + parts | Opus YouTube and Podcast digests | their prompts |
| YouTube / Podcast digests | Opus tasks `trig_01AQVxkp…` (fallback `trig_0194QEVw…`), `trig_01MQsXTV…`; Gemini copies | 05:00-06:30 | email | both | spec 1.1-1.2 |
| Countries data | GitHub workflow `countries.yml` (Astra A29-A46) | 05:40 (backups 06:52, 08:13) | branch `countries-data` | both | R62 desk pack, section 1 |
| Papers radar (central bank, BIS, IMF and research publications) | Claude task `trig_01PAx6Ha1ZN3vWhV7SfefUbZ`, `scripts/papers_radar/pubs_feeds.py` + prompt | 05:40 Mon-Fri | Drive `papers_scan_latest` | both | R88 |
| GDELT attention | Claude feeder `trig_01LpdVu1…` | 05:45 | Drive `gdelt_attention_latest` | both | R04 |
| Exa sweep | Claude task `trig_01GdJdKD…` | 05:51 | Drive `exa_sweep_latest` | both | R40 |
| Bloomberg headlines | Claude task `trig_01Dxx6Vy…` | 05:56 | Drive `bloomberg_headlines_latest` | both | R61 (from Sun 6 Dec) |
| Inbox sweep | Claude task `trig_01MHVCje…` | 06:02 | Drive `inbox_sweep_latest` | all five Takeaways | R49, Gemini prompts, Pipeline Neon |
| Angle sweep (owner-editable macro angles on X and the web + biggest moves no Takeaways named) | Claude task `trig_01BLxeMZw7XNYkcHjuDN7dee` (`scripts/angle_sweep/`, prompt and angle list in project files `angle_sweep/`) | 06:11 | Drive `angle_sweep_latest`; inline in the input bundle 3l | all five Takeaways | R94 (both Claude books, in force 17 Dec); Gemini editions via the input bundle |
| Extremes scanner | Claude feeder `trig_015XKVVp…` | 06:10 | Drive `extremes_latest` | both | R25 |
| Factor watch (Peter Brandt Factor positions/setups vs Trend, Technicals, analogs, CFTC) | Claude task `trig_01DcmHTy…` (`scripts/factor_watch/`) | 06:24 | project files `factor_watch/runs/`, input bundle 3n, Drive `factor_watch_latest` | both | R105 (from Mon 21 Dec) |
| Study leads (desk study, scanner, seasonal, CFTC, Gemini analog candidates, manual) | Claude task `trig_01SLK6sk…` (`scripts/study_leads/`) | 06:31 | Drive `study_leads_latest` | both | R81 (from Mon 14 Dec) |
| Hybrid brief, correlation shifts | GitHub workflow `hybrid.yml` (Astra A43-A44) | 05:10 / 06:20 | branch `hybrid-data` | both | R55, R58, R59 (from Sun 6 Dec) |
| Vol tab | GitHub workflow `vol.yml` (Astra A45), after Hybrid | ~06:30 | branch `vol-data` (`brief.json`) | both | R62 desk pack, section 2 |
| Technicals | GitHub workflow `technicals.yml` (Astra A49) | 06:15, 18:45 | branch `technicals-data` | both (owner, 14 Dec 2026: read as a daily scanner of what turned) | R86 items 1(7) and 4; R62 freshness |
| TA summary (C05) | Trend labels job `trendlabels.yml` (writes `ta_summary.json`/`.txt`, `ta_context.json`) | with Trend labels | branch `trend-data` | both via desk pack section T (R62); Gemini editions via the Drive input bundle | what-changed list first; context-only tables, never a signal |
| Technicals 4H | GitHub workflow `technicals_h4.yml` (`technicals/h4.py`) | hourly at :12 | branch `technicals-h4-data` (`h4.json`, `h4_digest.txt` = 4H rows + Trend statistics) | dashboard; all five Takeaways via desk pack T2 (Fable, Opus) and input bundle 2i (Gemini three) | Yahoo 60m on the NY 17:00 grid; price-free |
| Alt data (TSA, EIA fuel demand, claims, NY Fed WEI, Indeed postings) | GitHub job `alt.yml` (`altdata/build.py`) | 06:15 SGT (+22:30, 01:30) | branch `alt-data` (`alt.json`, `alt_summary.txt`) | both via desk pack section A (R62); Gemini editions via the input bundle 2g | comparisons only (YoY, holiday-adjusted, percentiles); descriptive, no tested edge; `docs/altdata.md` |
| Seasonality | History's derived Seasonality artifact | after History | `seasonality-data/meta.json` and `upcoming.json` | desk pack S and input bundle 2g | Previous FX session's calendar date, next 5 local observations. Descriptive only. |
| Moves (about 350 markets over 1, 2, 5, 10 and 20 sessions, each against its own usual day) | GitHub workflow `history.yml` (`seasonality/moves.py`), published by `seasonality.yml`; `moves_late.yml` adds Japan's official yields (posted 08:30) and Eurex's settlements when they come later | after History, about 07:30 | `seasonality-data/moves.json` | Movers; the daily themes page reads `extreme` (new highs and lows of three months or longer, `seasonality/moves_extremes.py`). It lands after both Takeaways have started, so no digest reads the day's own edition | Moves and dates only, never a level |
| Astra study base rates | `scripts/deskpack/build_reference.py` from `astra_results/VERIFICATION_*.md` (re-run when a new Astra result is verified) | static | `scripts/deskpack/desk_reference.md` on `main` | both | R62 desk pack, section R |
| Prediction markets | Claude feeder `trig_019jXUYg…` | 06:20 | Drive `predmkt_latest` | both | R12 |
| MSD brief | Claude task `trig_01RrYqBa…` | 06:30 | email | both | spec 1.11 |
| Desk attention top 50 (digest prints 20) | GitHub workflow `attention.yml` after the morning marker | before 06:40 | `attention-data/desk_attention.json` and `desk_attention.txt` | all five Takeaways | desk pack B and bundle 2g, one dated edition |
| [Potential trades](potential_trades.md) (attention extremes and large reading changes with a named catalyst) | GitHub workflow `attention.yml` with the desk list | before 06:40 | `attention-data/potential_trades.json` and `potential_trades.txt` | all five Takeaways (no longer shown on the dashboard since 26 Dec 2026) | desk pack B2 and bundle 2g |
| [Next 2 days](next2days.md) (coming releases that move markets, and the state of those markets) | GitHub workflow `nextdays.yml`, started by `attention.yml`, then every few hours | about 06:40 | `nextdays-data/nextdays.json` | Watch → Next 2 days | dashboard only; no Takeaways reads it |
| Market pack | Claude feeder `trig_01TLpx3Z…` | 06:38 | Drive `market_pack_latest` | both | spec 2.1, R53 last look; section R rates board + YIELD MARKS for R99 (from 19 Dec 2026) |
| Morning input bundle (read list of every input + dashboard tabs + small Claude scans; same facts for all five) | Claude feeder (feeder thread, `feeder.py bundle`) | 06:46 | Drive `input_bundle_latest` | all five Takeaways | Fable and Opus rule, Gemini prompts, Pipeline Neon; `docs/bundle.md` |
| Closes snapshot (market pack A + self-check + K: the desk's one set of closes) | Claude feeder (feeder thread, `feeder.py closes`) | 06:04 | Drive `closes_latest` | Gemini Marker, Carbon, Neon, Gemini digests and USD pulses, Pipeline Neon (from 15 Dec, side by side to 21 Dec) | their prompts; `docs/closes.md` |
| Grok consolidated, finds; crowding check (Sundays 17:00 only from 27 Dec 2026) | Grok Bot (outside Claude) | 04:42-06:50 | email | both | spec 1.1 feed 5, 1.6, R47 |
| Email digests | Gemini, ChatGPT (Claude copy off) | 05:32-07:34 | email | both | spec 1.1 feed 4 |
| Grok X sweeps: bank forecast changes, Asia colour, what the page missed | Grok Bot, Chief of Staff (outside Claude) | 05:40-06:30 and through the day; missed 09:35-10:25 | email, subject starts DESK INPUT | themes page (Opus high, hybrid), Pipeline Neon; Carbon and Neon through the page's list | the page's daily steps; `docs/grok_x_sweeps.md` |
| DESK INPUT emails | Gemini, ChatGPT, Grok, each its own kind | 06:15-08:10 | email (+ Gemini handoff docs) | both | spec 1.3, loader carry-over step |
| Peer Takeaways | Gemini Carbon 08:00 start, by 09:30 (Neon and Pipeline Neon paused 25 Dec 2026); ChatGPT Work | 06:45-07:30 | email | both, second reads | spec 1.3 |
| Gemini books (brief state, tactical, structural) | Gemini task "Mark macro book and tape" only | 06:10 | Gemini Drive folder | Gemini editions; the Claude books see them only as peer emails | - |
| Gemini country briefs | Gemini chats (4 Dec 2026), one Doc per country | ad hoc | Google Docs "Country brief <country> Dec 2026" | both, at most two a run | R62 point 7 |
| Gemini maker feeds: FLOWS, DATA, CROWD, CBWATCH, WEEK | Gemini tasks (thread "Build Gemini daily maker feeds"), one Doc each, overwritten in place | 03:00-04:00 start, land by ~05:30 | Drive folder `102hrT7IaDxVZMwDaEbzHK37qP49TydWa`, `gfeed_*_current` | both | R62 point 10, gated by the checker |
| Gemini AI insights + theme log | Gemini task "GFEED AI insights and theme log" (thread "Add daily AI insights section"), one Doc overwritten in place, theme log carried forward | 05:00 start, lands by ~05:45 | Drive folder `102hrT7IaDxVZMwDaEbzHK37qP49TydWa`, `ai_insights_latest` (`1UVGtFF3v44hpL2l1xLAl09IcWRqpxf2hyCtwUN6y0PI`) | both | R63 (not gated by the checker; numbers checked under 2.7/R32) |
| Gemini research desk (kept 24 Dec 2026): top-down and bottom-up topic of the day | Gemini tasks "GRES ..." (thread "Give Gemini daily macro research work"), a new dated Doc per run | 02:00 and 03:00 | Drive folder `1Szoy9ZOd4RurY0Wwp-ZGfps8ACeUFwgw`, `gres_topdown_<yyyymmdd>`, `gres_bottomup_<yyyymmdd>` (`docs/gemini_research.md`) | listed in the input bundle read list, optional | information only; no rule |
| Equity event analogs: every past case of a fixed list of equity setups (3-session surge or drop, half of a 10% fall recovered, 200-day reclaim, 52-week high after a gap, three red autumn months), eight indices, next to ordinary days and split by the Fed's last move | GitHub job `event_analogs.yml` (`analogs/event_rules.py`), started by desk-jobs-trigger | about 06:10 | branch `event-analogs-data`, input bundle 3o | all five (bundle) | none: context, never moves p |
| Gemini trade aids: ANALOGS, SCENARIOS, REDTEAM, INTRADAY | Gemini tasks "GAID ..." (thread "Build historical analog engine and trade aids"), one Doc each overwritten in place; INTRADAY is three information sweeps a day, one Doc per slot (from 22 Dec 2026) | 04:00-05:00 start (INTRADAY 15:00 weekdays, 17:00, 23:00 the day before) | Drive folder `1mJfyA8RCWI_kw-2Dy7Pj9Z9OiZLLn_RF`, `gaid_*_current` (ids in `docs/gemini_aids.md`) | both | R64 (narrative aids: never move p or the gate; numbers checked under R32) |
| Gemini feed checker | Claude task `trig_01GqDCSFNjqGMhNtgfnAjRym` | 06:12 | same folder, new file daily `gfeed_check_latest` | both | R62 point 10 (PASS use, FLAGGED minus flagged rows, else skip) |
| Macro sleeve | Claude task `trig_01K5vJhf…` | Sun 19:31 | Drive `macro_sleeve_current` | both | R27 |
| Fundamentals pack | Claude task `trig_019siN4t…` | Sun 18:41 | market pack section G | both | spec 2.1 |
| Supabase reads (positioning, event library, quadrants, Carver, trend, stance ledger) | edge functions and pg_cron | overnight | schema `dash`, `stance` | both | spec 1.7, 1.12 |

## The desk pack (R62)

`scripts/deskpack/deskpack.py` runs inside each Takeaways run at the evidence step (no scheduled task, no stored
file), reads the public derived files above and prints: 0 INDEX (data-branch freshness), 1 COUNTRIES (releases due
yesterday or today with the page's latest value, 10-year macro extremes, central bank and data calendar), 2 VOL (IV,
IV/RV and range extremes with at least 60 prior observations), 3 HYBRID and CORRELATIONS (freshness), 4 TECHNICALS
(freshness, never cited), T and T2, A ALT DATA, B DESK ATTENTION, B2 POTENTIAL TRADES, S SEASONALITY, R DESK REFERENCE. Because the run itself builds it, nothing is written twice and nothing
waits on a clock. Test locally with `python3 -I scripts/deskpack/deskpack.py`.

Sections B and B2 check each edition's build time independently. They withhold rows older than 20 hours or built
after the cutoff. B2 carries up to 3,000 characters from the ranked file. Use it for judgment and name the
catalyst when discussing a run-up or event. Do not reprint the list.

S uses only confirmed rows through the stated file date and checks the Upcoming file against its published hash.
It pairs the five prior years' median with agreement in the preceding five and gives the eligible denominator.
The morning bundle may precede publication. One weekday behind, it uses only the next historical calendar window
and labels the lag. It withholds older, unverified or inconsistent editions. No reader rule or schedule changes.

To refresh the reference card after a new Astra verification note lands in project files:
`python3 -I scripts/deskpack/build_reference.py /mnt/project-files/astra_results > scripts/deskpack/desk_reference.md`,
read the diff, merge.

## Overlaps kept on purpose, and dead pieces

- The Gemini "central bank docs" and "event preview" DESK INPUT tasks keep running beside CBWATCH and WEEK (they
  cover document diffs and prose previews; the feeds are structured tables); the runs treat the same story as one item.
- Four news sweeps (Exa, Bloomberg, inbox sweep, Gemini Fed & Asia wire) overlap; all kept (owner: keep every
  input); the runs dedupe by story under spec 1.2.
- Pipeline Neon's page and Gemini Neon are paused since 25 Dec 2026 (owner: Carbon stays); its 06:40 run still writes the file below, without Gemini calls.
- Pipeline Neon's 60-day Live Corr (`corr_inputs_latest.json`) and our `corr_shift` (R59): Neon's file is read by Gemini Carbon, Neon, the
  Marker and the structural book (checked 14 Dec 2026), ours by Fable and Opus. Full duplication audit: Open items 69.
- Dead or paused: drivers snapshot (2024, parked), ChatGPT YouTube and Podcast digests (stopped 23 Nov), ChatGPT
  Slack copy (being retired), paused Fable YouTube, Podcast and Email tasks, old Fable task `trig_01QdRhfb…`
  (rollback only).
- Later (owner's yes, about 14 Dec after a clean week): the Gemini Carbon, Neon and Pipeline Neon editions read the
  same pack; that needs a Drive copy written by the Haiku feeder thread, which then becomes the pack's one writer.
