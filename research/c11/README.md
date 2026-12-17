# Attention comparisons

Use the score to decide which observation to inspect. Neither its sign nor its rank forecasts returns. The [research notes](prior_art.md) explain the choice of controls.

## Shared calculation

`attention.score.score` uses a dated series in the caller's native frequency. Supply missing periods as empty values to keep the lag aligned. A daily caller normally uses 5 and 21 sessions. Weekly callers use one and four reports. Monthly callers have no weekly comparison. The calculation discards subsequent dates and the target date, keeps the latest supplied revision on duplicate dates and excludes non-finite values. This protects a historical comparison within one vintage. It cannot recreate missing vintages.

- **Rank** counts prior values below the observation and half the ties, as a percentage. The signed z uses the prior median and 1.4826 times median absolute deviation. The plain z uses the sample standard deviation. Either can be unavailable. Zero dispersion and floating-point noise do not imply infinite significance.
- **Changes** divide the signed change by the sample standard deviation of prior changes at that horizon. At least ten complete historical changes are required. The evidence calculation also measures a move relative to the average prior change, so persistent drift does not count twice.
- **Magnitude** takes the greater absolute value of the robust z (plain z if needed) and the standardized changes, divided by six. **Significance** takes the greatest absolute plain z of the level or centered change, divided by four. **Rarity** is the distance in percentage points from the median divided by 50. **Depth** is the valid prior count divided by 120. Each term saturates at one. Missing evidence adds no points. The score is 35, 30, 20 and 15 times these terms, respectively, summed and rounded to one decimal.
- **Flags** use at most the 2nd or at least the 98th percentile, a move of at least two own standard deviations, or an explicit event such as a label flip. Tabs can identify confluence, a new event or a stricter transition. The original scanner and move gates remain in force. Their lower-threshold directional flags use HIGH or LOW.
- **Freshness** uses the source's observation date and clock. The fallback age is weekdays after the reading through the cutoff. A release calendar can permit an older observation. Dated source warnings, missed sessions and explicitly expired alerts take priority over the file timestamp.

`report` keeps the strongest flag per item, placing current observations first. It reports the full distinct flagged count and up to ten rows. Each row has `tab`, `id`, `label`, `signal`, `score`, `pctl`, `z`, `chg_1w_sd`, `chg_1m_sd`, `obs_date`, `age`, `stale`, `reason`, `link` and `x`. The extras contain the instrument key, history depth, ordinary z, components and source context. Trend has no independent public share route. Its link is null.

Hybrid keeps its block-interval estimates, monthly comparisons, effective sample size and exact weighting. The adapter reproduces the default 1Y shortlist. Pair keys retain both legs. The source reason preserves the horizon and change in joint or excess frequency. Unavailable level z and horizon deltas stay null.

## Checks and optional outputs

Run these from the repository root. Keep all scratch files and public branch checkouts outside this repository. The two legacy jobs still produce their original files without the optional argument.

```sh
python -m pytest -q tests/test_c11_score.py tests/test_c11_feeds.py tests/test_hybrid_attention.py
python -m research.c11.check_score
python -m research.c11.check_hybrid "$PUBLIC/hybrid"
python -I scripts/scanner/scanner.py --out "$WORK/scanner" --attention-out "$WORK/scanner/attention.json"
python -I scripts/closes/closes.py --out "$WORK/closes"
mkdir -p "$WORK/moves"
python -I scripts/angle_sweep/moves.py rank --closes "$WORK/closes/closes_latest.txt" --out "$WORK/moves/moves.json" --attention-out "$WORK/moves/attention.json" >/dev/null
```

Only derived `attention.json` rows are inputs to the desk ranking. Keep all downloaded history, caches, legacy outputs and provider responses in the temporary directory. The original extremes verdicts carry no weight. The moves adapter excludes uncitable or stale closes and padding below the native threshold.

An FX scanner flag needs a confirmed 17:00 New York hourly close. A multi-symbol index needs an unmixed primary-symbol history. The optional output therefore omits those flags on unverified cache-only runs and omits pair alerts containing an unverified leg. Default CLI reports and caches retain their prior behavior.
