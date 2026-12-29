# Trade book spec

<!-- word for word from STATUS.md at 0a89510; new text goes ABOVE this line -->
## Trade book spec (`trade_book_spec` on Drive, both books read it)

Version 25 (1 Dec, owner's ask, through `trade_book_spec_edits` and Spec.gs): GATE ON RAW EV. Test (c) (both copies)
requires EV = p x r/r - (1 - p) > 0 at the stated p before any cost; the v20 shrink and the v21 prior-based p_cal are
printed for calibration only; size tiers and the Z-axis slot swap read raw EV. Rule R52 says the same and governs.
Text below for v21 and v20 is history.
Version 21 (16 Nov, the owner's own edits, made outside the Claude threads and kept on his word, "Mine, keep v21",
20:45 SGT; not through the Saturday review). v20, about 10:47 SGT, "Willer & Saunders empirical calibration": (i) at
test (c) p is shrunk 5 points first, p_cal = max(p - 5%, 5%), and EV_cal = p_cal x r/r - (1 - p_cal) must be above 0
(at or above 0 for a hedge), thin edge 0 to +0.30R unchanged; (ii) two size tiers, 0.5R (thin edge, a 3-1 USD
scorecard split, a +2 sigma equity bubble long) and 1.0R (EV_cal at or above +0.30R with 4-0 alignment or a
confirmed washout), META key `size`, applied as a multiplier on realised and running R, plus a 2.0R cap on combined
open risk per shared EM or Asia FX factor; (iii) a positioning matrix by asset class (never fade CTAs; fade CFTC
extremes in equities and vol-shocked FX flows only; in rates and commodities an extreme is trend confirmation, crude
spec long/short under 2.0 excepted) and R09's haircut kept "strictly" for price-extended chases; (iv) fiscal-supply
theses fail test (b) as curve steepeners and go through swap spreads, and a list of "zero-IR myths" fails test (d);
(v) five playbooks (USD scorecard on 5Y spreads, central-bank clock, equity breadth and bubble gates, APAC and
commodity rules, BTC on ETF flows) and a six-variable nearest-neighbour regime tag on the BOOK CHECK as the
tie-breaker; (vi) SIGNPOSTS line on every thematic or hedge card after INVALIDATION, and VIEW CHANGED only when a
signpost fires, the linked Qnn resolves against the card or a 10-session review finds no live catalyst; and an "R07
outright forward parity" line (1W/2W forwards, roll two sessions before value date, both pipelines). v21, about
20:27 SGT, "open-source infrastructure upgrades": an append-only hash-chained decision ledger
(`gemini_decision_ledger_current.jsonl` on Drive, 9.7 KB on 16 Nov, SQLite `MacroDecisionLedger`) with losses-first
recall by regime before candidates are scored and REFUSAL codes for filtered leans; when a stated p has a liquid
market prior (OIS, Kalshi, Polymarket, one-touch) p_cal = p_prior + 0.70 x max(p - p_prior, 0), else the v20 shrink;
a logical-coherence and fee-drag check across Qnn questions, four-model odds pooled in log-odds space, an
edge-versus-consensus Brier skill score; and a Shapiro news-reaction-failure gate (crowded non-CTA position that
stalls or reverses at the 17:00 ET close on a 1.5 sigma supportive surprise). The v18 no-wait and v19 rule-reads
lines are intact, no clock wait was added, and the CALIBRATION SHRINKAGE paragraph appears twice (harmless). How the
Fable run should read v21 against the rules: Open items 17.
Version 19 (13 Nov, RULE READS BEFORE CARDS: whoever runs the trade test and writes the cards, the run itself or
the worker it hands the step to, first makes the reads that rules in force ask for before a trade card (event
library R05, attention table R04, prediction-market file R12, positioning extremes R02, Carver block R10) and runs
the FX option pricer for every option or convexity card, new and at review, on the implied vol in the market pack's
section D; speed is no reason to skip one, and no card, TESTED line or footer says "not run" for one of them).
Version 18 (12 Nov: the mark script runs as soon as its inputs are on disk and never sleeps; the 08:10 SGT wait of
versions 4 to 17 is withdrawn, and before 08:00 SGT the FX or crypto daily bar dated yesterday is used as it
stands). Version 17 (12 Nov: the OPEN AND PENDING table keeps seven short columns and prints each trade's Next text
as a full-width row under the trade, PRINT (b3); printing only). Gate: EV > 0; cards between 0 and +0.3R are "thin edge", scored apart, reviewed at 30 closes (v12).
A thesis-dead or reader close exits at the close of the first hourly bar after the decision (v13). Target on a touch
of an hourly high or low, stop on an hourly close (v15, from 26 Oct). Retention: T lines two days, LOG 14 days, cap
60,000 characters (v16). A rule in force wins over the spec on the point it covers.

