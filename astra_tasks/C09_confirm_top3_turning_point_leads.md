C09 (17 Dec 2026, the PM's pick): CONFIRMATORY TEST OF THE TOP 3 C08 TURNING-POINT LEADS

The PM's follow-up (17 Dec, 14:17 SGT): usage is ample, so do not stop at a few tests. Sweep thousands of variations
and keep exploring for the whole budget. Breadth is welcome; it must not turn into data mining, so every variant is
counted, corrected and checked on a sealed holdout (Part B).

Context. C08 (research/c08/ on branch astra/c08-turning-points, draft PR #640) was a descriptive scan: 0 cells cleared BH 10%,
and leads_for_pm.md ranked 15 leads. The PM picked the top three for a confirmatory test. C08 already used every
observation of these series from their first release to 16 Dec 2026, so there is NO untouched recent holdout. This
study must therefore (a) correct for the fact that these three were selected as the best of a large scan, and (b) test
on samples C08 did not touch. Read research/c08/definitions.md, leads.py, turning.py, stabilisation.py, vintages.py
and leads_for_pm.md first, and reuse that code where it matches the definitions below. Read docs/codex_research.md
(gates) and AGENTS.md (guardrails). Prior research: extend research/c08/prior_research.csv only if a new method is used.

THE THREE LEADS (as C08 defined them; keep C08's event calendars, turn dating and publication clocks unchanged)
- L1: US manufacturing PMI upturn (dated release) before a US industrial production trough (IP_USA, trough).
- L2: US 2s10s steepening before S&P 500 stabilisation after a 10% decline (curve2, SPX 10% calendar, stabilisation).
- L3: US industrial production weakening before a dollar-index peak (IP_USA, DXY, peak).

STEP 0. FREEZE (before computing any outcome)
Write research/c09/definitions.md and research/c09/manifest.json: for each lead the exact lead-turn rule, window
(30-270 days as C08), event calendar hash, comparator, primary outcome and the samples below; then commit and print
the commit hash and UTC time in analysis_start.json. Nothing may be widened afterwards. If a definition must change,
write definitions_v2.md with the reason, re-hash, and report both.

PRIMARY OUTCOME PER LEAD (one each, declared now)
Hit rate = share of eligible events with at least one lead turn in the window, versus the month-and-phase matched
control rate (C08 method), counted ON INDEPENDENT EPISODES: one release per event, at most one event per release, and
cluster events that share a release or fall within 270 days of each other into one episode (score the episode once).
Print n events, n episodes and n distinct releases.

TESTS
1. Selection-aware null (the main test). Re-run the C08 lead screen and its ranking rule over the SAME candidate grid
   (every series x economy x family x instrument x label that leads.py ranked) on 1,000 null datasets in which each lead
   series is circularly shifted by a random offset of at least 24 months (event calendars fixed). For each null take
   the top-3 statistics produced by the same ranking. Report where the observed top-3 sit in that null distribution
   (p for each and for the three jointly). This answers "would a scan this size throw up three leads this good by chance?"
2. Romano-Wolf step-down over the three primaries (block bootstrap by episode, 2,000 draws), plus the per-lead
   matched-placebo p. Print the total trial count from C08 that the selection came from.
3. Untouched samples (fixed now, run once, after Tests 1-2 are written to disk):
   - L2 early history: 1953 to May 1976, using the 1-year (or 3-year, decide in definitions.md before looking) constant
     maturity yield in place of the 2-year, from the Fed H.15 archive; SPX 10% calendar over the same years by C08's rule.
   - L1 and L3 real-time: score only on first-print data (ALFRED release-week vintages for IP, unrevised ISM prints),
     the strict variant, and report how many events survive. If C08 strict already used exactly this, say so and
     instead report the pre-1990 versus post-1990 split as the stability check.
   - Cross-country replication (pooled, one pre-declared test per lead, no per-country fishing): L1 = manufacturing
     PMI or OECD business-confidence upturn before an IP trough in DE, JP, UK, KR, CN, TW; L2 = local 2s10s (or nearest
     government curve) steepening before local index stabilisation after a 10% decline in DE, JP, UK, CA, AU; L3 = own IP
     weakening before a peak of that currency's trade-weighted or USD-cross index in JP, DE/EUR, UK, CA, AU. Report the
     pooled hit rate versus pooled matched control and the per-country table for context only.
4. Trading relevance (descriptive): after each fresh lead turn (first fire per episode), the forward 1, 3 and 6 month
   change in the market leg (L1: US 2y yield and 2s10s; L2: SPX total-return proxy and its 3m realised vol; L3: DXY),
   versus matched control dates. Report median, hit share, and the false-alarm cost (forward move after fires that
   were not followed by the event). Also the median lead time and its spread, since a 4-6 month median lead sets the
   horizon of any position.
5. Red team agent: try to kill each lead (overlapping episodes, one recession doing the work, publication-date errors,
   the 2020 and 2008 cycles alone). Replicator agent: rebuild the primary statistic for each lead from the definitions
   with its own code; report agreement.

PART B. WIDE SWEEP (after Part A's tests 1-2 are on disk; run for the rest of the budget)
B0. Seal a holdout BEFORE any Part B outcome: (i) assign every non-US economy with usable data to DISCOVERY or HOLDOUT
    by the first byte of sha256("C09|" + ISO3) (even = discovery, odd = holdout) and write the list to manifest_b.json;
    (ii) hold out the pre-1976 US history for curve-based variants and the pre-1970 history for IP and PMI variants.
    No agent reads holdout outcomes until the discovery shortlist is hashed. Holdout is run once.
B1. Robustness surface around each lead (thousands of variants, all counted): lead transform (level, 3/6/12m change,
    diffusion, z-score, first difference of the smoothed series), turn rule (C08 rule, Bry-Boschan with min phase
    4/6/9 months, threshold crossings of 50 or the series mean), window (30-180, 30-270, 60-365, 90-450 days), event
    depth (10/15/20% drawdowns; 1.5/2/2.5 sigma FX moves), substitute series (ISM new orders, regional Fed surveys,
    OECD CLI, 3m10y, 5s30s, real yields, Baa spread, other dollar indices), and target market (NDX, Russell 2000,
    equal-weight, US 2y, US 10y, broad dollar, AUD, JPY, gold, copper). Report the share of variants beating their
    matched control and the distribution, not the best variant. A lead is robust only if most neighbours agree.
B2. New leads: any series x target x turn family across all economies is fair game, including the alt series and the
    joint-hit-rate measures from the C08 addendum. Same matched-placebo method; every cell goes into one count.
B3. Corrections over EVERYTHING run in Part B: Benjamini-Hochberg 10% and Romano-Wolf over all cells, the
    selection-aware null of Test 1 extended to the full Part B grid, total cell count printed in the first line.
B4. Shortlist at most 20 discovery-set survivors, hash it, then run each once on the sealed holdout. Only holdout
    survivors are reported as leads; everything else is labelled descriptive.
B4b. Scale: there is no cap on cell count. Millions (or more) of combinations, permutations and conditioning states
    (e.g. lead x confirming series x regime x window) are welcome; vectorise and use the agents. The corrections, the
    selection-aware null and the sealed holdout scale with it, so the bar to survive rises with the count, which is
    intended. Print cells run and survivors at each stage.
B5. Keep going: when a batch finishes, start the next most promising family until the budget ends, logging each batch
    in sweep_log.csv (time, family, cells, cumulative cells, survivors). Never widen a family after seeing its results.

LABELS: PASS (selection-aware p < 0.05 AND Romano-Wolf p < 0.10 AND the untouched-sample hit rate beats its control),
WATCH (two of the three), NO EDGE (otherwise). A PASS is evidence for a desk input, not a rule; never propose a rule.

BUDGET AND GUARDRAILS: Persistent, up to 120 agents, 12 hours wall clock; replicator and red-team agents also cover Part B. Public data only (allowlisted domains; if a
source is off-list say so and use the nearest allowed mirror, with its hash). No positions, levels or trade
recommendations in any file. Draft PR only, branch astra/c09-confirm-leads, files under research/c09/ (study.md with a
first paragraph a PM can read in one minute: label per lead and why, then the tables; results.csv; null_top3.csv;
untouched.csv; crosscountry.csv; forward.csv; redteam.md; replication.md; sweep.csv.gz with every Part B cell; sweep_log.csv; holdout.csv; leads_for_pm.md with at most 10 leads). Never mark ready, merge, or touch main,
workflows, SQL or site code.
