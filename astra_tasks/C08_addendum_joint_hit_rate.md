C08 ADDENDUM (17 Dec 2026, the PM's ask): REPEAT THE CORRELATION ANALYSES ON THE JOINT HIT RATE BASIS

Applies to the running C08 study (astra_tasks/C08_turning_point_and_regime_correlations.md). Same guardrails, same seed, same frozen events; add the definitions below to definitions_v2.md with this reason and hash it before computing any joint-basis outcome. Nothing already computed changes.

WHY. Daily-return correlation (rho) is only one way to measure co-movement. The desk's Hybrid tab measures it the way the PM trades hybrids and dual digitals: the JOINT HIT RATE, i.e. how often both legs move a set amount in a set direction over a tenor. He wants every C08 correlation result (turning points, regimes, calendar windows, tails, positioning, big-move days) also on that basis, because joint behaviour around turns can differ from rho.

METHOD (reuse the repo's code, do not reinvent): hybrid/evolving.py and hybrid/attention.py on main (and docs for the Hybrid tab). For a pair (A, B), directions (up/down each), tenor T in {21, 63} sessions and thresholds = the Hybrid tab's own move sizes (A's and B's standard move for that tenor as the tab sets them):
- joint hit rate J = share of rolling T-session windows in which A moved >= its threshold in its direction AND B moved >= its threshold in its direction;
- independence product I = P(A hit) x P(B hit) over the same windows; excess joint (the CORREL component) X = J - I;
- a change in J between two samples splits exactly into LEGS = change in I (both legs trending on their own) and CORREL = change in X. Report all three: J, its change, and legs vs correl.
Overlapping windows: use the effective-n and the block-bootstrap the tab's code uses; print n windows and effective n per cell.

WHAT TO ADD
1. Part 1 tail correlation (C08 section 3): alongside the exceedance rho, the joint hit rate of (alt series turning / large move) with (market large move) inside event windows vs outside, split into legs and correl.
2. Part 2 FX by regime (C08 section 4): for every pair and regime already in fx_regime_corr.csv, J, X and the legs/correl split of the change vs the unconditional, for 4 direction combinations at T = 21 (and 63 where the regime spans allow). Forbes-Rigobon has no direct analogue here; instead compare each conditional J and X with the same statistic on random samples matched on both legs' realised vol (1,000 draws) and report the percentile.
3. The "equities stabilise while USD positioning is stretched" case: joint hit rate of (equity index up) with (USD down) after the stabilisation date vs matched placebos.
4. Part 3 confirmation: does a correl-component rise between a lead series and the market (not a legs-driven one) before a turn add to the desk's turn signal?
5. Turning points of the joint measure itself: around each policy/equity/FX turn, plot J and X from -6 to +6 months for the pairs the PM's book uses most (G10 and Asia FX vs US 2y, SPX, local index, oil, gold); say where correl rises into the turn and where it is only legs.

DELIVER: joint_regime.csv, joint_tail.csv, joint_turns.csv (same columns as their rho twins plus J_full, J_cond, dJ, legs_pp, correl_pp, n_windows, neff, placebo_pctl), charts under charts/joint/, and a section "Joint hit rate vs rho: where they disagree" in study.md (plain words: which conclusions change when you switch basis). leads_for_pm.md may include joint-basis leads, labelled as such. Same draft PR on astra/c08-turning-points. Scan-first: descriptive, BH 10% flag only.
