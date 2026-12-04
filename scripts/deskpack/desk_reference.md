DESK REFERENCE — Astra study base rates (generated from astra_results/VERIFICATION_*.md; verified results only)
Use: cite a line when a theme or card falls inside its scope. A study that found nothing is a reason NOT to lean on that signal. Never moves p beyond what a rule in force allows.

## A5 event vol premium (follow-up in the A2 chat)
- Result: 0/22 testable cells q < 0.05 (all q = 1.0). Sample thin: 152 matched event-pairs; GBPUSD and AUDUSD mostly n <= 4.
- METHOD CAVEAT: the summary compares the MEDIAN of X_realised with the median of X_implied. X_realised is a squared-move ratio minus 1, right-skewed, so its median sits well below its mean (all events: mean 0.75, median -0.43). That biases "share realised > implied" toward "implied rich". On means (matched sample): ALL implied 1.25 vs realised 0.75; FOMC 2.23 vs 0.82 (n 31); NFP 1.69 vs 0.60 (18); RBA 0.69 vs -0.40 (25); ECB 0.69 vs 0.69 (24); CPI 0.36 vs 0.52 (32); BoJ 2.03 vs 2.47 (22). Lean: FOMC event vol in 1W EURUSD/USDJPY has priced more than delivered over 2y; CPI and BoJ about fair to cheap. Not significant; read as a prior, not a rule.

## A4 Asia FX vs broad USD, CNY, SOX
- Result: 0/40 h=10 cells q <= 0.10 (min pooled q 0.913; IS min 0.401; OOS min 0.907). KRW/TWD residual vs dollar+CNY+SOX does NOT revert: KRW 52.8%/51.0% hit vs nulls 50.6%/48.6%; TWD 51.5%/52.3% vs 52.3%/47.2%.
- Implication for R37: a KRW/TWD gap vs the drivers is not a fade signal; SOX explains little once the dollar and CNY are in.

## A8 foreign equity flows vs KRW / TWD (26 Nov evening)
- No lead: OOS 2020-26 ten-session slope per sd of 5d flow KOSPI 2.8bp (t 0.33), TWSE 7.3bp (t 1.53); frozen-2019 model with flow has negative incremental OOS R2 (KOSPI -2.0%, TWSE -0.2%). 0/8 OOS signal cells at 5% FDR.
- Reverse lead: past 5d FX move predicts next 5d foreign flow (TWSE t -4.4 OOS, -6.1 full; KOSPI t -2.4 full). Weaker TWD precedes foreign selling.
- Only near-signal: KOSPI big selling -> KRW residual STRENGTHENS after (hit 11/36 vs 52% base, q 0.093), i.e. against the naive read.
- Implication for R16 (review 15 Dec): flows confirm, they do not lead; never a standalone KRW/TWD entry reason.

## A7 JGB/UST auction tails (26 Nov evening)
- US: 6 random auctions re-read from TreasuryDirect by us, high yield and bid-to-cover 6/6 identical. JGB 10Y curve vs the A3 panel: 4132/4132 dates identical. Astra checks all PASS (calendar counts JP 102/102, US 119/119 year-tenor cells; 380/380 field rereads).
- Result: 0/39 five-session cells at q <= 0.10 (min q 0.47). Weak 10Y auction: JGB UST-adjusted +0.14bp excess (n 51); UST +0.9 to +2.4bp excess, not significant. No continuation after weak auctions; the only near-signal (US 30Y weak by high yield vs prior par) saw yields FALL after (9/36 rose, q 0.47).
- Implication: a weak auction is a same-day event, not a multi-day signal; no rule.

## A9 central bank decision minutes 2010-2026 (26 Nov night)
- BoJ: 199 rows, all with a minute (88 exact, 111 inferred, 175 cross-read vs Japanese originals). Our library had 111 BoJ rows date_only.
- Use: backfill ts_utc/ts_quality in the event library (needs the owner SQL paste, can ride with the A1 calendar load before 8 Jan).

## A10 crude curve and EIA inventory surprises (verified 27 Nov 2026, 08:00 SGT)
- Curve: 0/36 prespecified 20-session tests reach BH q <= 0.10. M1-M2 percentile and backwardation do not predict M1, the spread or held-M2 returns. The percentile series stops in Apr 2024, because no free daily M2-M4 history exists after that.
- Inventory: 14/288 cells reach q <= 0.10, all in IS (2010-19). Large crude builds: -$0.46 on release day in IS, +$0.59 in OOS. The sign flips. Crude release-day R2 falls from about 5% IS to 0-0.2% OOS. The only cell consistent across samples is crude draws vs the trailing 4 weeks: +$0.69 IS and +$0.70 OOS on release day, with a 70% hit rate in both (OOS q 0.30). That is a same-day move, not a next-day signal. Next-5-session effects: none.
- Verdict: no rule. Do not trade the weekly inventory headline beyond the release day, and do not use the curve percentile as a timing signal.

## Astra round11_2dec2026 (short verdicts)
- A38: usable; no OOS edge; 410 contracts only (DTCC 2y)
- A39: usable with care: Yahoo FX OHLC not touch-grade
- A40: usable; regime lift worse than random on first pick; EB shrinkage best Brier
- A42: usable: best partners per anchor (USD/CNH up: CNY, KRW, INR, TWD, NZD down), 30 unusual-now pairs, comove.json ready for an app tab; landed 09:18 SGT after his Allow

## Astra round13_3dec2026 (short verdicts)
- A47 reversal patterns: ACCEPTED as a null. Our own script (Yahoo ^NDX, frozen definitions) reproduces NDX bearish SR k0 1R trade: IS n 785 / mean -0.183R / hit 0.409 vs Astra 784 / -0.189 / 0.411 (OOS not compared: our pull ended a year early). 0 positive-expectancy survivors of 3,901 tests; 58 endpoints "survive" with NEGATIVE R in both periods (reversal fails = continuation), mostly pooled FX sweep-reclaim and index bearish sweeps. CAVEAT: Yahoo daily FX close sits near the London open on 92-96% of days, and the NY 17:00 rebuild changes 87.5% of FX signal dates, so the FX cells are not usable; index cells are. Live Yahoo-vs-Stooq check FAIL (10 FX dates out of tolerance) for the same reason. No pattern earns a dashboard slot as a reversal signal.
- A34 common shock: ACCEPTED (0 FAIL checks, seed reproduced). OOS 5-position books: 3+ stops same day 5.4%, within 3 sessions 26.6%; 99th pct 3-month DD 19.2R per book. Correlation/factor caps barely help; only total heat helps (standing 4R: 2.5% / 14.3%, DD99 16.8R; 3R: 0.7% / 4.8%). Its "12.5 bp NAV per R" is an illustrative budget, not a finding.
- A33 costs: ACCEPTED (134 PASS, 0 FAIL). Cheap (<0.03R at 1 ATR): G10 spot/fwd, CNH, UST, WTI/Brent, ES. Expensive (>0.10R): STIR futures (Euribor tick alone 0.25R, TONA), CNY NDF, MYR onshore, 1M ATM options vs a 1-ATR stop, HYG/INDA in SGT hours. Info only (R52).

## A12 macro regime playbook 1990-2026: ACCEPTED; result NO RULE
- Finding: 0/464 three-month regime-asset cells survive OOS after BH (lowest q 0.23). Several large means come from one or two episodes; KOSPI after curve re-steepening has 2 episodes. Growth/inflation quadrants change in 35% of months between first-release and latest-vintage data.
- Use: stress-testing January themes, not a signal.

## A13 FX one-touch / digital calibration: ACCEPTED
- Continuous touch probabilities, recomputed with my own closed form (ACT/365, drift = quote rate minus base rate) on 41,214 sample rows: median error 2e-11, 95th percentile 1e-9. The engine is correct.
- Finding: G10 shows no robust mispricing (0 BH rejections). The one robust result is onshore USDCNY. The model overstates 1M one-sigma upside touches (38% vs 21% in the holdout), mostly a carry artefact: with zero carry it is 26%. Use the actual onshore forward. KRW/SGD/TWD lean towards more USD-up touches than modelled, but none is significant. DTCC smile data is too thin to test the risk reversals.
- No rule.

## A17 JPY carry unwinds: PASS
- Read: no advance signal survives OOS BH (min q 0.19). Financed AUDJPY short held 63 sessions wins 39% of disjoint
  OOS sleeves, median -0.79% (carry bleed). A scaled 10-session unwind hits about 29% of 3-month sleeves. BoJ-week lift
  1.18x, q 0.51. Use: tail-risk allowance for macro sleeve <card>, not a timing rule. No rule.

## A18 APAC equity vol: PASS (vol index levels not independently re-sourced)
- Recomputed the spike result OOS: KOSPI 200 IV 21-session change after a spike -5.60 (n 33) vs +0.36; Hang Seng
  -5.40 (n 47) vs +0.03. Matches. Independent episodes 22 each, -3.4 and -2.3 points.
- Read: after a spike, local implied vol mean-reverts (KR, HK pass both halves). ASX: IV > RV 71% of days but the
  variance premium is negative (-12.9, stress -110.7): short variance there loses on the tails. A vol-point fall is
  not a short-option P&L. No rule; a candidate for the APAC options book if an executable package test passes.

## A15 event reaction DB: PASS
- Read: US CPI/NFP/FOMC 2y moves roughly doubled after the split (CPI 2.2 to 6.1 bp mean abs). Descriptive. No rule.

## A19 MOF intervention: PASS
- Interventions vs the live MOF CSV (foreign_exchange_intervention_operations.csv): 389/389 rows, 372 dates, daily
  sums identical; includes the 2026 operations (30 Apr, 4 May, 6 May, 30-31 Jul, 3 Aug 2026), read from MOF, not memory.
- OOS yen-buying medians recomputed (prior fixing to event day +1/+5/+21/+63): -0.76 / -1.43 / -0.22 / -3.68%. Match.
- Read: no warning signal survives OOS (9 episodes). From the first intervention-day fixing, +5 median -0.11% and
  +21 +0.58%; a 2% upper barrier struck at that fixing touched on 2/9 paths in 21 fixings vs 5/9 before and 40% in
  matched controls. Use: intervention is a jump stress for USDJPY barriers, not a probability haircut. No rule.

## A20 PBoC fix: PARTIAL (data PASS, primary model not run)
- The basket model could not be estimated: no published CFETS basket vintages and only 97/2,745 official 16:30
  closes found. The fallback (fix minus prior 16:00 reference) has 0/45 OOS BH discoveries (min q 0.63); the 5-day
  USDCNY t flips from +2.85 IS to -0.52 OOS. A strong fix (2 sd) is followed by a stronger CNY over 5 sessions only
  39% of the time. Consistent with R06 (fix gap is a policy read, not a trade). No rule.

## A21 CB speech tone: PASS on corpus spot check; result null
- 0/48 regressions pass BH; best is BoE 5-day yield, q 0.24 with the IS sign reversed. Tone gets zero weight. No rule.

## A22 projection vs market path errors: PASS on what we checked; US market path thin
- Fed realised midpoints vs FRED DFEDTARU/DFEDTARL: 221/221 exact. SEP medians for Jun and Sep 2025 match the Fed
  tables (2025 3.875 / 2026 3.625; 3.625 / 3.375); later vintages rest on Astra's re-read check.
- Read: 12m RMSE Fed dots 101 bp (20% of vintages missed by >100 bp); UK: when OIS priced easing, Bank Rate ended
  +33 bp above the forward OOS (n 17, NW t 2.5): stress receivers against fewer cuts. No gap signal survives BH.
  Latest readings (Astra, unverified): Fed Sep 2026 dots 4.125% at 12m vs market 4.675% (-55 bp); BoE +19 bp;
  ECB -26 bp. No rule.

## A6 prediction-market calibration (slim zip 22:15 SGT, after Claude asked it to stop re-collecting): PASS
- Outcomes re-read live from the Kalshi and Polymarket APIs: 16/16 match (6 Kalshi, 6 Polymarket, 4 Fed/CPI/NFP).
- Read for the R12 review (30 Nov): core macro odds are calibrated, with no favourite-longshot haircut. Core basket
  7-day slope 1.07 [0.96, 1.22]. Fed contracts: Brier 0.015-0.028. Kalshi CPI 1.11 [0.97, 1.30]. Polymarket
  elections 0.97. Exceptions: asset-level price brackets are overconfident at the extremes (slope 0.84 Polymarket,
  0.75 Kalshi), so shade those tails toward 50; NFP 0.73 (wide CI); Kalshi GDP under-confident 1.61 [1.30, 2.36]
  (23 events). Venue-wide 1-day slopes mostly reflect question mix. Keep R12 as is; add at most a note that
  price-bracket odds are overconfident at the tails.

## A25 stop on hourly close vs touch: PASS
- Read: OOS the hourly-close stop beat touch in 0/324 cells after BH; touch won in 22 (mostly Nikkei and HSI cash, tight
  stops). FX + futures only: -0.017R/trade at 0.5 ATR, -0.001R at 1 ATR, nothing significant. Random entries, so no case
  to change v15 for FX/rates/futures; for cash index cards (HSI, N225) touch is better on tight stops.

## A26 FX option expiry pinning (DTCC, Dec 2024-Nov 2026): PASS
- Recomputed OOS primary clear days: spot finished closer to the large strike 41.2% (theirs 41.4%), median distance
  widened ~2.9 pips. DTCC rows: 25/25 re-read live by Astra from the DTCC archive (reused A2 raw files).
- Read: no pinning OOS (0/8 pairs, min q 0.71); cut not identifiable in public data. Expiry line = context, zero weight.

## A27 Asia CB intervention: PASS with one gap
- Spot series are local references (RBI ref rate, SMB close, Taipei close, JISDOR), median 0.07-0.13% from FRED noon
  rates over 6,574 / 6,660 / 8,853 overlapping days: consistent, timing difference. Astra re-read 20 official values live
  (RBI, BI SDDS) and BI statement URLs; our own RBI page fetch returned no table text (page is script-rendered), so RBI
  amounts rest on Astra's check.
- Read: no touch-odds haircut survives BH for INR/KRW/TWD/IDR; heavy selling marks stress after the fact (KRW 2% upside
  touch 75% in heavy-selling periods vs 31%), no ceiling. RBI weekly reserves flag RBI selling (q<0.001) but do not
  change touch odds. Keep current touch calibration.

## A28 year-end and January effects: PASS
- Recomputed from FRED: broad dollar December change IS/OOS/LAST15 means 0.2689/-0.4652/-0.0078% and Dec 18-31 RV 3.40
  vs 4.71: identical to theirs.
- Read: no directional seasonal survives (USD December, January yields, equity January effect, Lunar New Year FX all
  fail BH). Survivors are liquidity only: 18-31 Dec daily ranges 18-26% narrower (EUR, JPY, AUD) and Tokyo broker
  turnover 66-75% of normal. Use for execution and sizing in the paper month, not for positions.

END OF DESK REFERENCE
