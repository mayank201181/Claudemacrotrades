# Reading the secondary results

From `pack/`, run `../out/code/lead.py` after `state_B.py`. Run `../out/code/check_lead.py` to verify the resulting tables. Both use the fixed input and the locally created state cache.

## Lead times

Each row in `lag_events.csv.gz` is a thinned daily momentum turn against the trend on the specified `frame`, with positive U and complete observation through signal session + `h` in one segment and era. The same event can enter multiple rows. The sign of a yield move follows the quoted yield. The columns give dates and normalized changes, with no price levels.

In `lag.csv` use `cohort=both_opposed` and `frame=W_last` for the population at risk of a **new** completed-week momentum alignment. These rows include events without enough donors for the paired P10 test. `mom_already` covers trend-opposed turns with matching weekly momentum at inception. `all_against` pools all trend-opposed turns, including ties or initially unavailable momentum. The `target` is the field being tracked.

- `clock=sign` records first sign alignment on the chosen frame, including zero sessions if aligned at inception. `strict` requires a qualifying fresh weekly turn under the registered filters. Strict fields apply only to both-opposed starts.
- `running_same_dates` tracks W_now sign on the original W_last cohort. Some readings already align at session zero. Choosing `frame=W_now` instead reselects the initial events against the running trend.
- `events`, `follows` and `never_n` are counts. Rates give each active event week one vote. `never_rate` ends at the stated cutoff. Conditional lag quartiles and moves use only confirmations through that horizon, once again giving active weeks equal weight. `sessions` counts observed rows and `days` counts calendar days.
- `confirm_U` and `final_U` are signed changes from the next close to the confirming close and to t+h on the same confirmed subsample. A confirmation by entry has zero gross move from entry. Net columns charge the full stress cost, even to a zero-duration change. These are hindsight descriptions conditional on confirmation. `covered_median` is the weighted median of individual confirmation-to-final move ratios on positive final changes. It can exceed one or be negative. `fx_` fields repeat move calculations on the subset with both ex-pair dollar-adjusted changes available.

## Forecasts

`feature_events.csv.gz` contains the common complete-case sample with predicted probabilities, weekly event weights, features and follow labels. `coefficients.csv` reports the training mean and standard deviation used to standardize each term, followed by its coefficient. The intercept is separate. In `features.csv`, `best_single` repeats the univariate fit with the lowest training Brier. A positive `brier_gain` favors the fitted model over the frozen training incidence. The bottom and top fifth each carry one fifth of the period's total week weight. Ties split fractionally, so counts can be noninteger and both tails may include observations from one week. For the constant forecaster both tails reproduce the whole period. HAC intervals condition on the fit and ranking and omit uncertainty from their estimation. The labels measure weekly momentum alignment by session 20 without requiring it to persist.
