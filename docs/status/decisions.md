# Decisions

- 2 Jan: positions always count options where the exchange or regulator publishes them; futures and options is the main number and the one signals use, futures only stands beside it, with a mark where the sides differ (his words 13:39 and 13:40 SGT; Open items 56).
- 30 Dec: a fresh Trade ideas tab after Themes: Fable 5.2 max (its only job) and Neon, 2 days to 3 months, cash and plain vanilla options, probability judged and never from the stop and target distances, two rounds a day, no compulsion; 50R a year for each book, 1R a trade as a rule, halved after 25R lost, counted as 2027 from 31 Dec (his words 15:21, 15:22, 15:25, 15:40 SGT; Open items 160). The pause of the old books stands.
- 29 Dec: `STATUS.md` becomes one short page, everything else stays word for word in `docs/status/`, one file per item (his card yes, 07:49 SGT; PR #1286).

<!-- word for word from STATUS.md at 0a89510; new text goes ABOVE this line -->
## Decisions on record (one line each; detail in `docs/history.md` and the pull request named there)

- 27 Dec: Watch gets a third view, Money due, a calendar of dated currency flows (his words 10:33 SGT; PR #1158; Open items 152).
- 26 Dec: Watch opens on "Next 2 days" with a 5-day switch, Attention second, Potential trades off the page; only releases with a record of moving markets stand open (his card yes and words; PR #1090; Open items 149).
- 25 Dec: no GARCH volatility forecast on the desk; it does not beat simple methods or implied (Open items 143).
- 25 Dec: every Grok email goes to a main tab "Grok" after Movers as it arrives, checked every 5 minutes, visible to him only (Open items 142).
- 25 Dec: Movers becomes a main tab after Themes and leaves Attention; tabs run Themes, Movers, Sources, Analytics, Attention, Research, Countries, Asia flows, Health (Open items 126, 135).
- 24 Dec: a new limit on the work needs the owner's words or yes and the date beside it; anything skipped or narrowed is said first (his card yes; Open items 140).
- 24 Dec: Grok's crowding check runs on Sundays only (his card yes); three new X sweeps added (Open items 139).
- 24 Dec: all three Gemini editions get the rules of the Opus prompt and run side by side to 29 Dec, then he keeps one (Open items 136).
- 23 Dec: a Gemini trade is recorded at the exit price Gemini prints, not at our mark of some days later (his card yes; PR #882, `dash-ingest` v28; Open items 136).
- 22 Dec: Gemini the same: its three morning editions list the day's themes by age of the news, no new trade ideas, open trades run to their exits, the daytime emails only report what is new (PRs #880 and #881, `macro-pipeline-digest` #16; Open items 136).
- 22 Dec: trade idea generation set aside in every book; the desk gives information and he takes the view (R112; asked again 29 Dec; Open items 134).
- 22 Dec: Themes first, Attention second, Trades hidden under Analytics, Countries out of Attention (PRs #879 and #884; Open items 134).
- 22 Dec: two sets of wrong inputs found by the whole-desk audit fixed the same evening on his card yes (PRs #871, #873; Open items 133); no rule, prompt or trade changed.
- 22 Dec: Fable 5.2 only on the daily Fable Macro Takeaways; everything else, the Sonnet jobs included, on Opus 5.6 (Open items 128; replaces the 21 Nov line).
- 22 Dec: 60s numbering fix widened: the marker is read from the text with tags removed (Fable now writes `<b>1.</b>`), short unmarked lines print as bold group headings (PR #845).
- 21 Dec: Themes 60s list prints the edition's own numbers when its bullets carry them (Fable writes "1.", group headings and "·" lines since 20 Dec); auto-numbering only for unmarked lists (`sixtyList` in `site/app.js`, PR #819, Codex clear, live).
- 22 Dec: Reversals and evolving correlations print as tables; yield pairs are read in bond-price terms (R110, owner's ask).
- 20 Dec: USD drivers and evolving-correlations side emails stopped, compact tables in both Takeaways bodies; Gemini editions read a verified error ledger (R103, owner's card yes).
- 19 Dec: USDTRY removed from every analysis tab (owner's ask, "not of much use"; it was topping Attention > Potential trades as a Hybrid pair): `collect.DROPPED` in `hybrid/collect.py` feeds Hybrid, Vol, Technicals, Analogs and Attention; History keeps the archive because it refuses to drop a published series (Codex P1); empty the set to bring it back. EURTRY/GBPTRY followed the same day on his yes (Vol's FX list now subtracts `collect.DROPPED`; History keeps them). PRs #794, #797.
- 17 Dec: email over budget: theme detail goes to the attachment first, every other section stays whole in the body (R97, owner's ask); the condensed whole-edition copy is never sent again.
- 17 Dec: one direction across the daily book and the three-month sleeve (R96, owner's yes): a tactical may oppose a durable card only as a declared event hedge for a few days, then it goes or the durable closes; the opposing card vetoed.
- 17 Dec: USDCNH back above the fix (first close above in 171 sessions, 16 Dec) and the 100DMA (15 Dec) studied (owner's ask): fix crosses show no edge (n=5, tend to reverse by 60-120d); 100DMA breaks after long spells lean USD-up (CNH n=7, panel n=28) but the big moves needed a dollar regime shift; the CNY basket is at a record and has not turned (the trigger to watch). Lean: no spot chase into LNY (seasonal, carry, pinned fix), own cheap 3-6M topside options. Note and chart in project files `cnh_study/`; not wired into any digest.
- 15 Dec: CSI 300 up × USDCNH up spot-struck dual digital evaluated (owner's ask): cheap only because the forward prices about 3% a year of CNY strength. Risk-neutral at long-run correlation of about 9% (3M) and 7% (6M); realised correlation is +0.3 short-run but -0.2 to -0.3 long-run. Lean: not a core trade; bid only at 11x or better (3M), ideally after the Trump-Xi meeting. Note in project files `hybrid_dd/csi300_up_usdcnh_up_dual_digital_15dec2026.md`.
- 11 Dec: 2027 sell-side outlook consensus mapped from the owner's 18 free outlooks (15 houses; Fidelity, State Street, Invesco and Amundi give headlines only). House forecast table on Drive `sell_side_2027_consensus` (desk folder `1LLeu…`, reference for both Takeaways, never a gate); report in a private artifact. Wiring it into the Takeaways loaders is not done: it needs a rule if wanted.
- 7 Dec: Research Radar screen set up (owner's ask): daily task recommends a pick only on an ACT; all 41 past emails screened (`docs/research_radar/screen.md`): one ACT (R09 evidence), LOOK econfutures, Kaebi equity-vol curve (own check: +3-12% next-week FX RV, OOS R2 <= 0.6%), central-bank-fx-vol, faros KRW, Japan MP DB; the rest SKIP.
- 7 Dec: Goel (2026) Kalshi implied dispersion read: not a gate (N 45, slope nil 2024-26, no asset-move test); print odds, thin-tail haircut and CPI-only expression as R67, proposed for Sun 13 Dec.
- 2 Dec: Gemini Neon printed a dark-theme email (body `#e2e8f0`, links `#38bdf8`), near-invisible on the light Themes page. `site/app.js` `lightFix` now darkens inline text too light for white (light greys take the page ink, light hues go to 32% lightness); `#999` quiet lines and light text on dark inline backgrounds stay as sent (PR #208, live).
- 1 Dec: every countries-data push (up to six a day since 28 Nov) failed a Vercel preview ("Root Directory 'site' does not exist") and emailed the owner; production on main was never affected. The countries workflow now adds `site/vercel.json` with `git.deploymentEnabled: false` to the data commit, so Vercel skips that branch; project settings and root directory unchanged.
- 1 Dec: trailing stops backtested on 48 closed linear Fable/Opus cards on hourly data at the owner's ask: breakeven at +1R loses R (cuts winners that went on to target); lock +0.5R at +1.5R is a wash; no rule proposed. Re-run after about 30 more closes (project files `trailing_stops/`).
- 4 Dec: a card that fails NO-CHASE rests as a limit at its REF until the next run instead of being missed at once (R60, from Mon 7 Dec; Open items 41).
- 1 Dec: the owner drops the p shrink and the cost deduction from the entry gate; gate is raw EV at the stated p from Wed 2 Dec (R52, spec v25; Open items 37).
- 21 Nov: book review, Ekholm "Earn Twice the S&P" (80% SPY / 20% TQQQ, annual rebalance, 40% after a -40% TQQQ year): rebuilt on real NDX data the 1999-2024 edge is about +6 pts a year (book: +9) with an 84% drawdown (book: 54%), and it trails the S&P in 1965-82; the edge is levered Nasdaq beta plus three crash rebuys, no factor premium. Nothing transfers as a rule; no change (note in project files, `notes/earn_twice_sp/`).
- 22 Nov: Neon review of the Takeaways: R32 (primary check before any downgrade) and R33 (email under Gmail's clip) in force early; no veto lock (Open items 22).
- 21 Nov: the owner keeps Fable only on the daily Fable Macro Takeaways; every other task moves to Opus 5.5 high (Open items 21).

- 20 Nov: the owner turned the Opus Macro Takeaways back on ("now that I have credits can run that too alongside fable one"); it
  runs at 07:03 SGT on Opus 5.5 with the Fable prompt ported to the `opus` pipeline, first run Sat 21 Nov (Open items 19).

- 20 Nov: the owner said yes to showing the three-month sleeve in the daily Takeaways as DURABLE THEMES (R27, replaces R24, both pipelines, flag only on a stop close or a fired signpost) and to feeding Gemini's Carbon and Neon 3-month themes into the Sunday sleeve run with an explicit accept or reject each; no second theme generator (Open items 15).

- 19 Nov: the owner asked for a standing process that catches stretched moves and seasonal windows across his markets as conditional
  candidates; built as a feeder plus rule R25 (Open items 18), no gate change.

- 16 Nov: the Macro sleeve weekly task runs on Fable 5.2 (owner's choice 21:40 SGT, set by him on the task's page 21:54 SGT).
- 16 Nov: the owner said "go for all eight" to the three-month MACRO sleeve: a separate weekly paper book off the
  fundamentals pack's regime scorecard, the daily run confirming or weakening only (R24 proposed), no fundamentals
  backtest (Open items 15).
- 16 Nov: the owner keeps his own spec edits v20 and v21 (p shrink, size tiers, EM factor cap, signpost lock,
  playbooks, decision ledger); rules in force still win where they overlap (Open items 17).
- 16 Nov: open-source comparison ends in one build (calibration block in the weekly review) and one proposal (R23);
  nothing else found that beats the workflow (Open items 14).
- 16 Nov: the owner said yes to the credit and Fed-cycle lines as print-only evidence; R22 in force that day, section H
  added to the market pack (FRED answers only a request with an Accept header from the cloud address).
- 16 Nov: book comparison (Willer and Saunders) ends in one proposed rule, R21 trend tag and cut, and no removals;
  six further book ideas parked as tag-and-cut candidates (Open items 13). The owner said to apply it at once; R21 in force 16 Nov, first cards on 17 Nov.
- 16 Nov: the split-run shadow test passed on loss (nothing the reader was given went missing) and failed on
  timing; no split is built unless the owner says yes on the card of 16 Nov.
- 13 Nov: the Sonnet 5.5 side by side ended with no switch, by the pass rule approved on 10 Nov: the YouTube and
  Podcast digests stay on Opus 5.5 and the Claude Email digest stays off, so the "Models by stage" line of 10 Nov
  below now reads Opus 5.5 for the digests. The owner was told and has not replied; his word would change it.
- 10 Nov: project audit, fourteen items approved: FX trend closes at 17:00 New York (INR, IDR and CNH excepted) and
  the TM1.1 shadow retired; R13 reverted and the question hunt stopped; the frozen Opus cards closed out at the first
  hourly bar after the book ended; new threads default to Opus 5.5 at high effort; old position names in the
  public repo's history are left as they are.
- 12 Nov: the owner asked whether the Takeaways should not take in the YouTube digest that had landed at 09:30 SGT;
  a top-up edition was run, and a digest that lands late gets one the same morning from now on.
- 11 Nov: after the short edition the owner asked for a full edition of the same day (decision card, 08:17 SGT);
  the re-run came out as a top-up (Open items 1).
- 10 Nov: Takeaways task runs on the Fable 5.2 model and label; all eleven workflow-review decisions approved.
  Models by stage: Takeaways and weekly review on Fable 5.2; YouTube, Podcast and Email digests on Sonnet 5.5 after
  three mornings side by side; feeders on Haiku 5.5; studies and builds on Opus 5.5. The fundamentals pack stays on
  Opus. One R is the card's planned risk (R17); the linear card stays the book of record during the twin trial.
- 6 Nov: weekly fundamentals pack is a slow anchor in the market pack, never a trigger.
- 5 Nov: every input stays in the Takeaways ("incorporate everything"); if a run is late, speed it up, never cut inputs.
- 4 Nov: the Takeaways email must land by 08:15 SGT.
- 2 Nov: KRW cards weigh equity flows (R16).
- 1 Nov: market pack, desk inputs from Grok, ChatGPT and Gemini, R03 reverted, flow check kept, Opus Email Digest
  stays paused.
- 31 Oct: Fable kept, Opus Macro Takeaways disabled.
- 30 Oct: one direction per underlying (R14). 22 Oct: opposite-side leans review the open card first (R08).
- 29 Oct: Podwise kept as is. 28 Oct: prediction-market odds (R12) and the question hunt trial (R13).
- 26 Oct: FOMC presser exit rule (R11). 25 Oct: Carver forecasts and the FX option pricer (R10); trade book
  retention (spec v16). 24 Oct: crowd asymmetry (R09).
- 23 Oct: exit basis, target on touch and stop on hourly close (spec v15); the Fable run reads every copy of the
  YouTube, Podcast and Email digests.
- 18 Oct: flow check in the Fable run. 17 Oct: cash FX cards are forwards (R07). 15 Oct: PBOC fix read (R06).
- 12 Oct: event library into the digests (R05); GDELT attention (R04); drivers closed incomplete; build phase closed.
- 11 Oct: first-hour exits (spec v13). 9 Oct: thin edge, gate EV > 0 (spec v12). 8 Oct: gate on EV only; BOOK CHECK
  and the HEDGE class (spec v11).
- Standing: thesis first, 2-week to 2-month horizon; price stop beats thesis invalidation; research is
  pre-registered, never peeks at outcomes, logs deviations; outcome values are never printed in this repo or in chat.

