# Replaying Part A

Use the fixed panel in this delivery. Run from a writable working directory with a Python 3.13 virtual environment active, installing `code/requirements.txt` from this delivery. The output path is the parent of this code directory. To preserve the original evidence, use a copy of the delivery for a fresh replay.

```bash
bash /path/to/out/code/run_A.sh
```

The script checks the registration, computes states, writes the current snapshot, replays all prefixes, computes P1–P9 and writes the tables and figures. No network is needed for that replay. A state cache in the new scratch directory contains only derived variables. Only use a cache created from this panel by the supplied script. In particular, never load a pickle from an untrusted source.

## Handoff

* Import `read`, `engine`, `build` from `states.py`. Use `b = read()`, then `s = build(b)`. Each row corresponds to the same position in b. The date index repeats across markets. Address by market and date or work by unique segment. The interval between adjacent observations is one session, except that a new segment resets history. The cash yield level in b is a percentage. Multiply changes by 100 when using the unit in s.
* D, W_last and W_now supply trend, mom, vote, macd and rsi. Momentum and vote have separate sign fields. A vote of zero means tied. Empty means warming up. `turn_mom` and `turn_vote` are already thinned signed events. `W_last_mom_age` is in observed daily sessions. Ages include ties as distinct states. The as-of snapshot does not imply a fresh turn. Check the turn column.
* Use `calendar_shifts.py` or `shifts.csv` in B. All state tapes move together to date + 7 × shift_weeks modulo 7 × ring_weeks, measured from start_saturday. Match to unshifted market outcomes and skip unavailable destinations. Draw IDs are one-based. Keep repeats. The zero offset is a separate replication check. To obtain a final family adjustment, give `stats_A.bh` the nine pooled placebo_p values followed by the other three pooled p-values in order.
* P1–P9 use the rows in `SPEC` in data_A.py, each with horizons given by H. An event row's y5, y20, y60 are unsigned normalized price changes. Multiply by the relevant signed turn. For adverse excursion use mae1 on positive turns and mae-1 on negative turns. path_hl equals one only for windows with an actual intraday range throughout. The same market-date can carry two different turns. Gaps in the payoff columns indicate censored windows.
* Each arm averages first within a calendar week and then over its own active weeks. Costs are round trips in move units. Missing A33 entries are not free. See costs.csv for assumed floors and mapped values. A gap is WITH minus AGAINST. In controls.csv the increment is the primary gap less the alternative gap on common support. C3 is a signed mean with no second arm. Its columns have the weekly_ prefix. All estimates except the nine pooled tests are descriptive here.

## Fetching replacement inputs

Source calls are included for provenance. The publishers can revise history or move recent windows. Re-fetching is separate from replication and should use a fresh scratch directory and a new panel path. Use the same working directory for all five commands.

```bash
nice -n 15 python /path/to/out/code/indices.py
nice -n 15 python /path/to/out/code/rates.py
nice -n 15 python /path/to/out/code/commodities.py
nice -n 15 python /path/to/out/code/fx.py fetch investing build
nice -n 15 python /path/to/out/code/assemble.py replacement/panel
```

The FX proxy checks in coverage.csv describe overlaps available at panel assembly. The updated fx_checks.csv extends cross-rate validation through the remaining downloaded dates. Both refer to the same selected price panel. CNH stays offshore throughout and the published panel leaves gaps where no direct close was obtained. The rolling Yahoo hourly archive is only a diagnostic. The market identifier mapping follows the public repository's [cash source inventory](https://github.com/mayank201181/Claudemacrotrades/blob/main/hybrid/market_sources.py). The indicator catalogue and base implementations in technicals/ come from the reference pack. The weekly adapter and banded desk rule are implemented in states.py and provisional.py.
