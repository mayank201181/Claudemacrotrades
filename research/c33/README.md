# C33 · News shock library

[Results](verdict.md) · [Card data](shock_cards.json) · [Coverage and checks](completeness.md) · [Protocol](frozen.md) · [Earlier research](prior_research.csv)

The edition ends at 22:00 UTC on 24 December 2026. [today.json](today.json) reports the last public record per kind under that cutoff. The archive does not monitor news. [codex_research.json](codex_research.json) describes the first-hour USDJPY hit test after weak payrolls.

## Offline lookup

From this directory on Python 3.12, using only [match_shock.py](match_shock.py), [events.csv](events.csv) and [shock_cards.json](shock_cards.json).

```sh
python -I -S match_shock.py "US delays new China tariffs"
python -I -S match_shock.py --kind 4
printf '%s\n' 'Nvidia cuts its guidance' | python -I -S match_shock.py
```

The command writes one JSON object with `card` and `closest_five`. From Python, call `match_shock.match_shock(query)`. A number, slug or exact kind name returns the latest five. Text first identifies a kind and then ranks cases within that kind using overlap of less common words, issuer, institution and FX direction. Recent dates break ties. No return fields participate. A text match helps find an analogy. It does not admit a new observation, establish an unexpected action or infer a poll. For instance an RRR query routes to China credit, while the unpolled RRR steps themselves belong only to the response calendar. Ambiguous or unsupported lines can return an error. Use the numbered kind to disambiguate.

| # | Slug | # | Slug | # | Slug |
|---|---|---|---|---|---|
| 1 | `oil_disruption` | 5 | `hawkish` | 9 | `china_restrictions` |
| 2 | `oil_relief` | 6 | `dovish` | 10 | `china_truce` |
| 3 | `hot_cpi` | 7 | `fiscal` | 11 | `china_credit` |
| 4 | `weak_jobs` | 8 | `chips` | 12 | `asia_fx` |

- `cases` is the ledger count. `public_dates` removes retrospective dates. `minute_clock` counts cases that could support H1 before checking price availability. Closest cases and `latest_three` preserve precision and source, including any later confirmations.
- `surest_markets` means the three selected through 2018. Use `from_2019` for their subsequent record. `hit_grade` and `median_grade` are separate pooled tests. `watched_market` identifies the lowest early lift on the rest of the fixed watchlist. `early_failed_to_beat_matches` says whether that was an actual miss.
- `direction` can vary with the announcing bank or polarity. A signed ticker median can thus differ from the aligned median. A positive aligned move follows [the fixed direction table](rules.py). `what_cancels_it` states eligibility or economic boundaries. `weaker_states_for_leader_at_close` is a descriptive screen on the early leader. Read the tested comparisons in [tests.csv](tests.csv).
- `later_check` applies the same late or fade rule after 2018. Null means insufficient observations. `sentence_tests` identifies the statistics behind each card’s one-sentence observation.

## Audit a number

1. Filter [events.csv](events.csv) on kind and UTC date. The event key used elsewhere is the zero-padded kind, a hyphen and the date, for example `04-2020-04-03`. The [source guide](news/README.md) explains the survey vintages, clock bounds and manual records.
2. Filter [moves.csv](moves.csv) by that key and market. Each row carries both clocks, control dates, state flags, expected sign, observations and cost allowances. Missing means no usable result. `h1` is clock to clock, `close` is preceding to first close, `next`, `d5` and `d20` are cumulative through the named additional local session. `late` starts **at** the first close.
3. A window’s `_z` and `_matched_z` follow the ticker or yield. Multiply by `expected` for the hypothesized direction. The paired set requires both numbers. Compare the mean of strictly positive aligned indicators to the mean of `_base_hit`. That field is the share of usable control observations moving as expected on that date. Its denominator can differ by window. `control_closes` lists daily candidates before path checks. `hour_source_row` is one-based in [intraday coverage](sources/intraday_coverage.csv) and zero for no interval.
4. In [tests.csv](tests.csv), a key such as `04/USDJPY/h1/hit` gives one comparison with its through-2018 and 2019-onward fields. `event` and `control` are the two medians or two hit rates. `edge` subtracts the latter. For state tests subtract `reference − reference_control` as well. `side` orients a two-sided interaction to the early sign for grading. In the explanations, differences between hit rates are percentage points. An excess of 0.10 is ten points.
5. `quoted_z` follows the market, `gross_z` follows the hypothesis. `cost_z` is the median round trip. `net_z` and `net_2cost_z` are medians after deducting each date’s cost once or twice. A state’s reference arm has its own cost and net fields. Fade rows show the size and cost of the initial move. The probability itself has no monetary payoff. NEWS contains frequencies only.
6. Compare `n` with [support.csv](support.csv) before inferring an absence of reaction. `big_rate` uses observed closes, including unmatched ones. `timing.csv` restricts hours and first closes to common matched dates. `asof_close_z` is a separate last-active diagnostic. `after_operation_z` labels subsequent moves for records confirmed later, including oil and trade. Neither enters the tests.

| File | Unit or purpose |
|---|---|
| [markets](markets.csv) · [clocks](sources/market_clocks.csv) · [segments](sources/market_segments.csv) | Measurement, release availability, local holidays, usual January / July order, basis, normal floor, cost and history. Use the UTC timestamps on the actual move for early closes. |
| [Yahoo daily check](sources/fx_clock.csv) · [NY coverage](sources/fx_scope.csv) · [staleness](sources/fx_asof.csv) | Independent daily label comparison, strict terminal counts and last-active diagnostic. [Range notes](sources/partial_ranges.csv) distinguish partial OHLC. |
| [Roll dates](roll_days.csv) · [checks](sources/roll_checks.csv) · [other yields](sources/yield_ranges.csv) | Prior paired settlement or omitted bridge. Vendor yield ranges have uncertain measurement times and stay outside timed outcomes. |
| [Intraday proxies](proxy_hours.csv) · [hour and close](timing.csv) | Separate futures TU, TY and ES in price direction. The same-date hour and close comparison covers kinds 3–6 in the requested markets. |
| [Rankings](rankings.csv) · [replication](retention.csv) | Rank 0 denotes the watched name. The 36 selected rows carry hit lift by period. |
| [Late decomposition](late.csv) · [thin observations](thin.csv) | Initial plus late equals cumulative on identical dates. The thin cells list date=event/control in chronological order with matching z and cost vectors. State arms 1 and 0 are flagged and reference. Shift tails in thin rows describe that arm, with no independent discovery claim. |
| [Policy actions](policy.csv) · [second rounds](second_round.csv) | Next eligible UTC date within the twentieth subsequent US close, control probability and matched origins. Policy proxies are defined in [calendar_tests.py](calendar_tests.py). |
| [CFTC](sources/cot_coverage.csv) · [release dates](sources/cot_releases.csv) | Last earlier release, including estimates for missing clock history. `cot_tail` is −1, 0 or 1. The interaction pools both tails. Missing is unknown. |
| [Shifts](shifts.csv) · [robustness](robustness.csv) · [class deletions](asset_drops.csv) | One pair of weekly offsets per draw shared across markets and kinds. Date deletions keep the hypotheses fixed. Class deletions rebuild daily breadth, while `q_without_*` in tests recalculates the cut for the remaining individual comparisons. |
| [Independent comparison](independent/comparison.csv) | Study, blind result, original difference, recheck after clock and range reconciliation, residual. The scripts in [independent](independent/) are separate from the main calculation. |

## Reproduce

The lookup and review files work without a market cache. The analysis used Linux, Python 3.12, [these package versions](requirements.txt), Git, system zoneinfo and Poppler’s `pdftotext`. The loaders import the main checkout as well as the five Git objects below. The original main tree was `299674bb35402d4b235e59711e9da4f6cedd0d82`. Use the C33 branch for the new files. From the repository root, leave the output of `git rev-parse --show-toplevel` on the Python import path.

```sh
export PYTHONPATH="$(git rev-parse --show-toplevel)${PYTHONPATH:+:$PYTHONPATH}"
export C33_WORK="$(mktemp -d /tmp/c33-market.XXXXXXXX)"
export MPLCONFIGDIR="$C33_WORK/mpl"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd research/c33
python news/assemble.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -p no:cacheprovider -q -W error
```

The checks above run against the public exports. A fresh input build needs the immutable objects below. If absent from a shallow checkout, fetch them into the object store with `git fetch --no-tags origin <sha>`.

| Input | Commit | Reuse |
|---|---|---|
| C18 | `5ebdd803ee0c5f39d6aea6764f5180e471320acc` | Pinned broker, Brent and early intraday archives |
| C21 | `7c2d526b037382f7bd6031206dfe3449eb6b4f6c` | US cash and futures source manifest |
| C23 | `b4c4555ac7683de6496729f564091696234231bc` | Public source cache, expiry clocks, CFTC calendar and maps |
| C24 | `9565b1ed99593c02856414964d0bfcf63778697b` | Cash, FX, commodity and CFTC loaders, cost grid and floors |
| C28 | `094c4b9e114c2d076da24462e370964c656d7b98` | Supplemental cash-yield ranges |

Run the following in a disposable checkout with the external cache. A network refresh is a new vintage unless all receipts still match. Public websites rotate history, revise files and change HTML. Keep the original `sources/`, `markets.csv` and news ledgers for the integrity check. Build price inputs outside Git. A populated cache accepts `--offline` on `acquire.py daily`, `acquire.py cot` and `more_inputs.py`. Skip prefetch for a populated cache.

```sh
python acquire.py prefetch
python acquire.py daily
python acquire.py cot
python intraday_inputs.py
python more_inputs.py
python -c "from asia_rates import URL, retrieve; retrieve('policy.zip', URL)"
python check_inputs.py
python asia_rates.py
python inventory.py
```

With the original inputs, recompute the study and render the review files in this order.

```sh
python -u study.py --workers 4
python cards.py
python diagnostics.py
python page_text.py
python charts.py
python independent/compare.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -p no:cacheprovider -q -W error
```

`page_text.py` supplies the single editorial observation and its test IDs after the frozen rankings run. The source audit and methods for restoring public news files are in the [news guide](news/README.md). Price paths, distribution archives and downloaded articles stay outside Git. No credentials are needed.
