## G5-10 and G5-13

Run from the checkout with the test dependencies and `C07_CACHE` pointing to a directory containing the published `vol/` tree.

```sh
python -m pytest -q tests/test_c07_vol.py
node --test tests/c07_vol.test.cjs
python -m research.c07.g5.vol_spot
```

The public check reconciles the FX catalog and release dates, stale marks and unsupported routes. It also checks DTE, forward share, expiry, sample size and MAD units using the completed-hour single-expiry aggregates in `hybrid/dtcc_seed.csv`. This last check uses aggregate inputs only. It cannot verify individual prints or recover their strike mix. Add `--probe` to test public report availability with HEAD requests.

The daily publisher reuses its existing parser and encrypted cache. No new spot routes. Each newly parsed day adds signed unadjusted forward delta to each private qualifying trade and records missing completed spots for candidate options. Four-field legacy days still produce mark summaries. The weekly comparison requires current and prior inputs with delta and coverage evidence. Missing reports, partial receipts and spot gaps cannot establish zero eligible trades. The last mark, possibly stale, has its own date and sample.

All tenors compare the last checked UTC report available at the desk cutoff against exactly seven calendar days earlier. The weekly measure uses only single-day marks with three or more comparable observations on each date. It groups prints by exact calendar DTE, NDO status, spot or matched-forward treatment, side and five-point absolute delta band from 35 to 65. Bands include the lower edge, with 65 in the last band. The change is the median of within-group differences of medians in annual vol points, each weighted by the smaller count. Comparable n is the sum of those weights. Raw marks and historical slopes keep their existing definitions. No skew is inferred.

Term, Snapshot and Outcomes show daily eligibility and most recent mark characteristics. Expand the DTE line for dates and the prior-week mix. Counts in the briefing compare the number of pair-tenors with three or more same-report prints against all verified pair-tenors. The weekly match count is a separate, narrower subset.
