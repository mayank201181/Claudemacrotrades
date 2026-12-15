# Seasonality tab

Owner's ask 15 Dec 2026, from screenshots of a Bloomberg seasonality dashboard. One tab, six views.

**Data path.** `seasonality/build.py` runs as the last step of the History workflow (the only identity the private
History store accepts), reads every series read-only, and uploads derived statistics as the artifact `seasonality`.
`.github/workflows/seasonality.yml` (on History completion, plus every 30 minutes as a backstop, since GITHUB_TOKEN
dispatches never fire `workflow_run`) copies the newest main-branch artifact to the public branch `seasonality-data`.
Only moves, hit counts and dates are published, never a price level. A History failure skips it; a Seasonality
failure never fails History (`continue-on-error`).

**Method.** A seasonal window enters at the close on or before the same calendar day in each prior year and exits H
sessions later in that market's own calendar (H = 3/5/10/20). Lookback nY = the n prior years, all required. Moves in
% for prices, bp for yields and spreads (level stored in percent is detected from the data), points for vols, pips
for forwards. Months and ISO weeks: previous period's last close to this period's last close, completed periods only.

**Honesty columns** (not on the Bloomberg screens): *Luck* = chance a fair coin gives at least this hit rate in
either direction (3/3 = 25%, 5/5 = 6%); the banner gives the count of signals expected by luck alone at the filter.
*1Y walk-fwd* = every close in the last 252 sessions where the exact rule (lookback, H, min hit, min median) fired on
the years before that date, traded H sessions in its direction, non-overlapping, before costs: won/completed. On
random walks it comes out near 50% (tests/test_seasonality.py).

**Views.** Briefing (entry at the latest close), Upcoming (best entry over the next 5 or 10 weekdays), Multi-table
(month and ISO-week heatmaps by market), Alignment (month and week agree, FX currency themes, breadth), Analogs (shape
match of the last 1M/2M/3M against paths ending over a year ago, with what followed), Deep dive (one instrument:
average year path 5/10/20Y vs this year, the window by lookback, every year's move, monthly table).

**Files on seasonality-data.** `meta.json`, `upcoming.json` (per series [entry day][horizon][year]), `bt.json`
(flat won/completed/pending triples, order lookback, horizon, hit, median), `analogs.json`,
`calendar_<market>.json`, `deep/<id>.json`, `seasonality_summary.txt`, `source.txt` (artifact id).
