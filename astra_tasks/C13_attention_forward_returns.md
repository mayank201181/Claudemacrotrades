# C13 What happened next: forward returns behind every attention row (17 Dec 2026)

Coordinating agent: fan out subagents freely (up to 120 in total). Hard stop 8 hours.
SCAN FIRST: describe, compare, tabulate. No holdout gates or multiple-testing machinery; never call a split an edge.
The PM reads this as context for his own judgment, so every figure carries n, the baseline and the honest caveat.
Public data only (environment allowlist, the public `*-data` branches and the `codex-inputs` branch). If a source is
blocked, list it under "Sources wanted"; never work around a block. This repo is PUBLIC: no positions, no trade data.

## Why
C11 (PRs #666-#688, `attention/`, `research/c11/`) scores every row on each dashboard tab as "unusual vs its own
history" (`attention/score.py`, 35% magnitude / 30% significance / 20% rarity / 15% depth). The score is direction
neutral. The PM asks: when a reading was this extreme before, what did the market do over the next 2, 5 and 10
trading days? Continuation, reversal, or nothing? He wants that beside each row in the Attention tab and the strips.

## Scope (every row type that can appear)
Read the current editions to enumerate row types: `<tab>-data/attention.json` for cftc, trend, technicals,
technicals-h4, countries, analogs; `hybrid-data/evolving/attention/1Y.json`; `attention-data/desk_attention.json`
(includes extremes `scanner` and angle-sweep `moves`). A row type = tab x study/metric x signal (e.g. technicals D
`highlow52` EXTREME LOW; cftc leveraged funds SURGE; trend FLIP; countries trade balance EXTREME HIGH; hybrid FLIP).

## Which price to test against (fixed mapping, document it in `mapping.csv`)
- Technicals, Trend, Analogs, scanner, moves: the row's own instrument (`x.instrument`), daily close; H4 rows use 4H
  bars for entry and daily closes for the horizons.
- CFTC: the contract's underlying (FX pair vs USD signed as the CFTC currency, futures/ETF proxy for rates, equity
  indices and commodities).
- Countries: that country's FX vs USD AND its main equity index; for rates/money/credit indicators also its 10y yield
  (bp). Global lines (e.g. FAO food) use the relevant commodity or a broad index, stated in the mapping.
- Hybrid: both legs, and the pair outcome as defined in `hybrid/attention.py` (joint move of the two legs).
Use the dashboard's own history files first (branches above, `history` tab data where public), Yahoo/Stooq/FRED else.

## Event definition
Rebuild each row type's score history with the SAME code (`attention/score.py` and the tab builders) on past data,
walking forward with no look-ahead. An event = a day the row type's score was at least as extreme as the band the row
would show today: bands 90-95, 95-99, 99-100, by signal direction. Decluster: at most one event per instrument per 10
sessions. Entry = close of the observation day (the dashboard reads after the close).

## Statistics per row type x band x horizon (2, 5, 10 trading days)
- n events, median forward return (in % or bp AND in units of the instrument's 60-day daily sd x sqrt(h)), share of
  events up, 25th/75th percentile, worst case.
- Baseline: the same instrument's unconditional forward returns over the same years (share up, median).
- Direction read: "continuation" if the median moves in the signal's direction (high -> up, low -> down, surge in
  net long -> up for the long currency), "reversal" if opposite, "nothing" if within the baseline's interquartile
  noise. Show first-half vs second-half of the sample side by side (consistency, descriptive only).
- Mark n < 20 as "thin".

## Deliverables
Branch `astra/c13-forward`, draft PRs, research files only under `research/c13/`:
1. `study.md` (answer first, two pages): which row types show a consistent continuation or reversal at 2/5/10 days,
   which show nothing, with n and baseline; the 10 most and least informative row types; caveats.
2. `forward_table.csv`: one row per row type x band x horizon with all statistics above; `mapping.csv`; `events.csv`.
3. Code `attention/forward.py` + tests: given a row (tab, study/metric, signal, score band, instrument) return
   `fwd = {"h2": {...}, "h5": {...}, "h10": {...}, "n": int, "read": "continuation|reversal|nothing|thin",
   "as_of": "<table date>"}` from a compact `attention/forward_table.json` (committed, small, no market levels beyond
   aggregate statistics). Each tab builder and `attention/desk.py` attach `fwd` to rows (optional field; old readers
   must ignore it; `attention/score.py` schema validation updated).
4. Site: `site/attention-strip.js` and `site/attention.js` add columns "After similar (2d / 5d / 10d)": median in sd
   units with share up, e.g. `+0.3σ 61% up`, and the read word; grey when thin or "nothing"; tooltip shows n, baseline
   and the two half-sample results. Text only via textContent. Keep phone layouts within width (existing browser test
   `tests/c11_attention_browser.cjs` must pass).
5. Desk text (`attention/desk.py` render) may append ` · after similar 5d +0.3σ 61% up (n 44)` within the 5,000-char
   budget; keep the INPUT ONLY heading in `scripts/deskpack/deskpack.py`.
6. A monthly refresh: `.github/workflows/attention_forward.yml` (first Sunday, rebuilds the table, commits
   `attention/forward_table.json` via PR or to a data branch `attention-data/forward_table.json`; prefer the data
   branch and have readers fetch it, so no code PR is needed each month).
Run the full C11 suite (`python -m pytest --import-mode=importlib tests/test_c11_*.py`, node
`tests/c11_attention.test.cjs`) before opening PRs. Report wall time and anything not built.
