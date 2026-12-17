TASK C10 (CODEX): WHEN DOES JAPAN'S MINISTRY OF FINANCE BUY YEN? A WALK-FORWARD MODEL OF INTERVENTION ODDS BY LEVEL, SPEED, VOLATILITY, BoJ TIMING, US DATA DAYS AND VERBAL WARNINGS, 1991-2026, WITH TODAY'S PROBABILITY

Runs in Codex cloud, environment for mayank201181/Claudemacrotrades, Persistent mode on. A discretionary macro PM wants the odds that the MoF buys yen in the next 1, 5 and 10 sessions, and the level where those odds peak, before the Bank of Japan decision of Fri 18 Dec 2026. Deliver within about 2 hours of wall-clock time; the first deliverable (section 7, today's numbers) matters more than polish. Public data only. Write and run Python for everything; never type a price, an intervention date, an amount or a result from memory; keep every script. Seed 20261217.

BUDGET: use subagents where they help (data builders, a verbal-index builder, model runners, one independent replicator who rebuilds the event list and the level variable from the raw CSV, one red team), at most 40 at once. Stop and write up after 3 hours or when done. Commit intermediate results to the branch so an early stop loses little. Never widen the variable list to use spare time.

0. A FIRST PASS ALREADY EXISTS (replicate it, then go further)
A desk note of 17 Dec 2026 ran a quick version on 2022-2026 only: universe = days within 365 days after a yen-buying day; outcome = yen-buying in the next 5 sessions; "near the line" = close at or above 99% of the highest prior-close-before-intervention level in the last 2 years; "fast" = 1-week move >= 2% or >= 1.5 sd of 20-day daily changes. Reported: all regime days 2.4% (18/751), near 10.1% (11/109), near+fast 5.3% (1/19), near+slow 11.1% (10/90), fast-not-near 0% (0/40); also 4 of the 6 episode first days 2022-2026 fell within 2 sessions of a BoJ decision. Replicate these numbers exactly from your own code first (report any difference and why), then extend.

1. PRIOR RESEARCH FIRST (desk rule)
Scan published work before computing: Ito (2003, 2007) on Japanese intervention 1991-2004; Fatum and Hutchison (2006) on intervention effectiveness; Frenkel, Pierdzioch and Stadtmann on reaction functions; Chen, Watanabe and Yabu (2012) on secret intervention; BIS and IMF notes on the 2022 and 2024 episodes; any 2026 work on the April and July 2026 episodes. Deliver prior_research.csv (title, authors, year, URL, sample, method, headline result, what it says about level vs speed triggers) and a PRIOR RESEARCH section at the top of study.md. A working URL each; mark anything you could not open.

2. DATA (coverage in coverage.csv; cite every URL)
- MoF daily intervention CSV, 1991 to the latest quarter: https://www.mof.go.jp/english/policy/international_policy/reference/feio/foreign_exchange_intervention_operations.csv (cp932 encoding; amounts in 100 million yen; keep yen-buying and yen-selling apart; the main target is yen-buying, report yen-selling 1991-2011 as a secondary table). If the sandbox cannot reach mof.go.jp, try a GitHub mirror or the Wayback Machine copy and say which you used.
- USDJPY daily: FRED DEXJPUS (noon New York) and Yahoo JPY=X daily; hourly where free (Dukascopy or another free source on the allowlist) for intraday level at the time of intervention where reports give a time. State which series each variable uses.
- Implied vol where free (CBOE or other public USDJPY vol history); if none, use realised vol only and say so.
- BoJ Monetary Policy Meeting decision dates 1998-2026 from boj.or.jp (scrape the schedule pages; do not type dates).
- US CPI and payrolls release dates 1991-2026 (BLS release calendars or FRED release dates).
- Verbal warnings: a daily intensity index from GDELT (2015 onward; GDELT 1.0 events or the DOC API) counting articles that name the MoF FX officials (Katayama, Mimura, Kanda, Suzuki, Kato, Asakawa, Aso, and others: build the list from the MoF's own pages of ministers and vice-ministers for international affairs) together with yen and escalation words ("excessive", "decisive", "all options", "will not rule out", "bold action", "rate check"). Score three tiers (watching / excessive / decisive or all options) and report the index's own hit rate as a lead.

3. EVENT DEFINITION
- Episode first day = a yen-buying day with no yen-buying in the prior 20 sessions. Report all episodes 1991-2026 with: prior close, 1w and 4w moves in % and in 20-day sd units, 20-day realised vol, distance to the previous episode's trigger level, BoJ decision within plus or minus 2 sessions (Y/N), US CPI or payrolls on the day or the prior session (Y/N), verbal-index tier in the prior 5 sessions, and the move to the low within 5 and 10 sessions and the close after 10 sessions.

4. MODEL (freeze definitions.md and hash into manifest.json BEFORE any outcome is computed)
- Outcome: yen-buying in the next 1, 5 and 10 sessions (three models).
- Universe A: regime days, as in section 0, over 1991-2026. Universe B: all days 1991-2026.
- Variables, exactly these: distance of the close to the highest prior trigger level in the last 2 years (in % and in 20-day sd units); 1-week and 4-week moves in vol units; 20-day realised vol; BoJ decision within the next or past 2 sessions; US CPI or payrolls inside the window; verbal-index tier (2015 onward only; report the model with and without it); days since the last yen-buying day.
- Method: logistic regression with walk-forward fits (train on everything before each year, predict that year), test years 2011-2026; plus a simple bucket table (level x speed x BoJ window) with n and hits per cell. Report Brier score and log loss against (i) the base rate and (ii) a level-only model. Cluster the inference by episode (n is the number of episodes, not days) and say so in every table.
- Verdict per variable: USEFUL / COIN FLIP / DEAD, by its out-of-sample contribution over the level-only model.

5. CHECKS
- Placebo: shuffle episode dates within each calendar year 1,000 times; report where the BoJ-window share and the level effect fall in the placebo distribution.
- Replicator: one agent rebuilds the event list and the level variable from the raw CSV without reading the main code; reconcile.
- Red team: try to break the level effect (for example, a moving level line that only looks good with hindsight; secret interventions not in the data before 2001; Yahoo date shifts). Report what survives.

6. WHAT THE MOVE AFTER LOOKS LIKE
For each episode: the low within 1, 5, 10 sessions and the close after 5, 10, 20 sessions, in % from the prior close and in yen; split by whether the BoJ moved hawkish around it (hike or guidance) where that can be read from the BoJ statement dates; say how much of the first-day move was kept after 10 sessions.

7. TODAY (first deliverable; write it as soon as the model runs)
Using the last completed daily bar before you start (state it): the model's probability of yen-buying in the next 1, 5 and 10 sessions now; the same probability if USDJPY closed at 162.5, 163.0, 163.5, 164.0, 164.5 and 165.0 with the same 4-week path otherwise and the BoJ window on; and the level where the 5-session probability first exceeds 25% and 50%. Write today.json and a one-screen today.md.

8. OUTPUT
Branch astra/c10-mof-intervention; draft PR to main titled "C10 MoF intervention odds". Files under research/c10/: study.md (two pages, answer first), prior_research.csv, coverage.csv, episodes.csv, buckets.csv, model_oos.csv, placebo.csv, today.json, today.md, definitions.md, manifest.json and all scripts. No other repo writes. Do not merge.
