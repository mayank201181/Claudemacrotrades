# D02b: proper test of fading USDKRW spike days (16 Dec 2026, follow-up to D02 topic 1)

Coordinating agent: up to 40 subagents, hard stop 4 hours. This is a TEST, not a scan: freeze the definitions before
looking at any outcome, then score. Public data only (environment allowlist plus the `codex-inputs` branch); prefer
Yahoo `KRW=X` and `^KS11` daily and hourly; use the D02 mirrors only as a cross-check and say where they disagree.
Never work around a blocked source; list it under "Sources wanted".

## Question
After a day when the won sells off hard together with Korean equities, does USDKRW tend to come back (fade) over the
next 1-4 weeks, beyond what a random day of similar volatility would give? Also a symmetric first-touch race: from
the spike-day close, how often does USDKRW touch +1.4% before closing at or below -1.4% (hourly closes where
available, else daily), within 20 sessions?

## Steps
1. Write `research/d02b/definitions.md` and commit it FIRST (its own commit, before any scoring code reads outcomes):
   signal grid = USDKRW daily rise >= 1.0% / 1.5% / 2.0% (Seoul-hours close where available, else 17:00 NY; state which)
   AND KOSPI <= -1.5% / -2.0% the same Seoul session; entry at that close; horizons 5/10/20 sessions; plus the
   +/-1.4% first-touch race. Overlap rule: no new signal within 10 sessions of the last.
   Development sample 2003-2016, holdout 2017 to 15 Dec 2026. Name the single primary variant in advance
   (1.5% / -2.0% / 10 sessions); the rest are secondary.
2. Baseline: same statistics on all days, and on volatility-matched random days (same 20-day realised vol decile).
3. Score development, then holdout once. Report n, mean, median, hit rate, t (HAC or block bootstrap), and
   Benjamini-Hochberg q across the whole grid. Show the 2008-09 share and results with 2008-09 removed.
4. For the race: share up-first, down-first, neither, by sample half, with Wilson intervals, vs baseline.
5. Plain verdict line: FADE SUPPORTED / NO EDGE / CONTINUATION, with the race probability and its interval.

## Output
Draft PR on branch `astra/d02b-usdkrw-fade`, files only under `research/d02b/`: definitions.md (first commit),
results.md (verdict first, tables, charts), results.json, code/. Do NOT mark ready, merge, push to main or any data
branch, run SQL, or ask for any login or key.
