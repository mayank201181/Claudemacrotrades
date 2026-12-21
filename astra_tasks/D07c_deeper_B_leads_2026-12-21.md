# D07c deeper pass on the three B-grade leads from D07b, Mon 21 Dec 2026

Coordinating agent: fan out widely (up to 120 agents in total); usage is ample, so try thousands of variations
where useful, but keep every variant logged. Hard stop 10 hours. Start from D07b (`research/d07b/`, branch
`astra/d07b-confirm-20261221`, PR #820) and D07 (`research/d07/`, PR #815): reuse their data, rules and code.
Public data only (environment allowlist plus the `codex-inputs` branch); every number from a dated source you
fetched; list blocked sources under "Sources wanted" and never work around a block.
Goal: separate signal from noise so a discretionary PM can size a view sensibly. This is not a systematic strategy.

For EVERY lead:
- PRIOR RESEARCH: extend D07b's `prior_research.csv` with anything new (papers, public repos, broker notes that
  are public). Say what published work already answers.
- MORE HISTORY and TRANSFER: extend the sample as far back as public data allows, and test the same rule on peer
  markets (out-of-market transfer) without retuning it.
- SELECTION-AWARE NULL: D07 already saw the recent years. Re-run the D07 scan's selection step on 1,000 shuffled or
  block-bootstrapped datasets and report where the chosen lead ranks (as in C09 Part A), so we know whether picking
  the best scan item alone explains the result.
- VARIATION SWEEP: sweep entry timing, thresholds, horizons and filters widely; report the share of neighbouring
  variants that keep the sign (a plateau beats a spike), and BH at 10% across everything tried.
- PATH AND PAYOFF: max adverse excursion distribution, time to recover, and the payoff of a simple defined-risk
  version (e.g. a 1-month call or put spread priced with public implied vol where available, otherwise realised vol
  with a stated markup).
- TODAY: the exact state as of the latest close available at run time (Mon 21 Dec where published), whether the
  setup is live, and what level or event would switch it off.
- GRADE A-D as in D07b, with one line on what would raise or lower it.

## Leads
1. **Gold long from the last close before 22 Dec to end-January after a 63-session rise in US 10y real yields.**
   Separate the real-yield filter from the plain December-entry effect (D07b: matched December p = .085). Transfer:
   silver, gold in EUR/JPY/AUD terms, gold miners index. Pre-sample: 1975-1999 with an inflation-swap or survey
   proxy for real yields; say what proxy and why.
2. **KOSPI long after the 10th consecutive session of foreign net selling with the prior close below the 50- and
   200-day means.** Extend with KRX investor flow history; transfer to TAIEX (TWSE foreign flows), Nifty (NSDL FPI
   flows), SET and JCI where public. Size the drawdown risk (D07b worst 37%) and test a second-signal filter (e.g.
   foreign selling slowing, USDKRW off its high) chosen before looking at outcomes.
3. **EURGBP short after UK GDP upgrades (release +30 minutes to 17:00 NY).** Separate the GDP effect from the
   simultaneous current-account release and the quarter-end flow; add other UK data (retail sales, CPI, labour)
   revisions as controls; transfer to other G10 final-GDP releases (EURUSD on German/euro area, USDJPY on Japan
   revisions, AUDUSD, USDCAD). Intraday quotes: Dukascopy or OANDA history if allowlisted, else D07's proxy.
   Finish this one first if possible; the UK final Q3 print is Tue 22 Dec 07:00 UTC, so push its section before
   06:00 UTC that day.

## Output
One draft PR on branch `astra/d07c-deeper-20261221`, files only under `research/d07c/`:
- `verdicts.md`: a table first (lead, old grade, new grade, selection-aware rank, plateau share, holdout, today's
  state, one-line PM read with sizing guidance), then one section per lead with tables and charts.
- `codex_research.json`: list of {topic, headline, n, caveat, assets, as_of, grade}.
- Charts under `research/d07c/charts/`; code under `research/d07c/code/`; large CSVs zipped.
- Do NOT mark ready, merge, push to main or any data branch, run SQL, or ask for any login or key.
