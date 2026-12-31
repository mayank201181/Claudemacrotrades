# Seasonality tab

Owner's ask 15 Dec 2026, from screenshots of a Bloomberg seasonality dashboard.

**Data path.** `seasonality/build.py` runs as the last step of the History workflow (the only identity the private
History store accepts), reads every series read-only, and uploads derived statistics as the artifact `seasonality`.
`.github/workflows/seasonality.yml` (on History completion, plus every 30 minutes as a backstop, since GITHUB_TOKEN
dispatches never fire `workflow_run`) copies the newest main-branch artifact to the public branch `seasonality-data`.
Only moves, hit counts and dates are published, never a price level. A History failure skips it; a Seasonality
failure never fails History (`continue-on-error`).

**Method.** A seasonal window enters at the close on or before the same calendar day in each prior year and exits H
sessions later in that market's own calendar (H = 3/5/10/20). Lookback nY = the n prior years, all required. Moves in
% for strictly positive prices, bp for yields and spreads (History's declared rate unit determines the conversion),
points for vols and prices with a nonpositive observation, pips for forwards. The minimum magnitude uses the same
numeric cutoff in %, points and pips and ten times that number in bp.
Months and ISO weeks run from the previous period's last close to this period's last close. ISO weeks take the
last scheduled session on or before each Sunday, even across month boundaries and long exchange closures.
Missing scheduled closes, unsupported calendar years and weeks with no session leave the move blank. A reopened
week uses the last pre-closure session. Trade-driven series alone may use an earlier print within four days of
Sunday. The monthly and annual path tolerances are unchanged.

**Honesty columns** (not on the Bloomberg screens): *Luck* = chance a fair coin gives at least this hit rate in
either direction (3/3 = 25%, 5/5 = 6.25%). The banner gives a sign-only expectation before any size filter.
The paired month/week illustration assumes independence even when returns overlap.
*1Y walk-fwd* = every close in the last 252 sessions where the exact rule (lookback, H, min hit, min median) fired on
the years before that date, traded H sessions in its direction, non-overlapping, before costs: won/completed. On
random walks it comes out near 50% (tests/test_seasonality.py). Historical rule inputs use the same integer
grid as the scanner, including equality at the magnitude cutoff. Realized outcomes use the original move.

**Views.** Briefing (entry at the latest close), Upcoming (best entry over the next 5 or 10 weekdays), Multi-table
(month and ISO-week heatmaps by market), Alignment (month and week agree, FX currency themes, breadth), Analogs (shape
match of the last 1M/2M/3M against paths ending over a year ago, with what followed), Deep dive (one instrument:
average paths up to 5/10/20 available years vs this year, the window by lookback, every year's move, monthly table).
The scanner uses calendar years, whereas the calendar tables use completed occurrences. Week 53 is sparse.

**Commentary** (owner's ask 21 Dec 2026). The seasonal lines each Takeaways edition wrote in its CONDITIONAL SETUPS
section, read from the stored editions (`dash_digest`) by `seasonCommentary` in `site/app.js` and drawn inside this tab
(`site/seasonality.js` has no database access, so `app.js` passes the view in). Fable or Opus, any day since 23 Nov,
one day or the last 7 editions, seasonal lines only or the whole section. Lines come from `scannerLines` in
`site/trade-desk.js`. Signed-in dashboard only.

**Five-session digest.** The summary keeps the latest five annual moves with a common sign and an absolute
median of at least 0.40 units (4 bp for yields and spreads). It ranks qualifying series by absolute median
divided by the sample standard deviation of those same five moves. The top 25 retain signed medians, thresholds
and dates in the original units. Equal scores sort by ID. A zero dispersion leaves the score undefined and sorts
last. Desk pack S and bundle 2g show the highest defined score among their confirmed, current inputs alongside
the existing matched breadth and six rows ordered by earlier sample depth. The score describes consistency
within this small sample.

**Files on seasonality-data.** `meta.json`, `upcoming.json` (per series [entry day][horizon][year]), `bt.json`
(flat won/completed/pending triples, order lookback, horizon, hit, median), `analogs.json`,
`calendar_<market>.json`, `deep/<id>.json`, `seasonality_summary.txt`, `source.txt` (artifact id).
The optional `meta.sha256` map covers each derived JSON payload. The tab checks these before combining files
and refreshes on re-entry, manually or after 15 minutes open in the foreground. A calendar gap beside a row
can reflect a market closure or publication lag. A History source mismatch is flagged separately.

**Whole-year story screen** (`seasonality/screen.py`, owner's ask 19 Dec 2026). Every built series, every calendar
day, H = 3/5/10/20 sessions, last 3/5/10/20 completed years (all required, 16 variations). Passes the owner's
bars (19 Dec 2026) at 3Y = 100%, 5Y/10Y/20Y >= 80% of years moving the same way. Neighbouring passing days (gap <= 2 calendar days) in one
series and direction merge into an episode with its best day, the combinations that passed and the per-year moves.
Each episode carries `base` (share of all H-session windows in those years moving that way: drift, not season),
`p_drift` (binomial chance at that base), `p_coin` (at 50%) and `false_share` (placebo episodes, made by shifting each
year's calendar by a random 30-330 days, at or below its `p_drift`, divided by real ones at or below it). On a fair
coin 25%/37.5%/10.9%/1.2% of single 3Y/5Y/10Y/20Y tests clear the bars, so read by `p_drift` and `false_share`.
Published as `screen.json` on seasonality-data. Gemini researches the reason behind each episode in rank order; the
verified stories live on the separate branch `seasonality-stories` (the data branch is force-replaced each build).

## Attention signals

**Attention signals** is the view the tab opens on (his ask 31 Dec 2026). It scans the next ten local closes. **Following 10 sessions**
loads entries 11–20 on demand. Each exit is 3–10 sessions after its entry, using the same market calendar.
Joint calendars require every leg to be open. Approximate dates use weekdays excluding 1 January and
25 December when the calendar is missing or unsupported. Historical windows start at the close on or
before each anniversary, with 29 February falling back to 28 February. Missing years keep their slots.

By default a lookback needs all 3, 5, 10 or 20 years, at least 90% moving with its median and a median
magnitude of at least 0.3%, 4 bp, 1 vol point or 5 pips. A flat year counts against either direction.
Three lookbacks must qualify in one direction. A qualifying vote the other way rules out the window.
The best window has the most votes, then the highest 10Y and 20Y hit rates, then the largest absolute
10Y median, earliest entry and shortest hold. **Nearby** checks adjacent entries and holds within the
displayed ten-session grid for 8/10 or better in the same direction, including unselected holds: 3/8 means three
of the eight neighbouring windows also worked. A late or mismatched price source is marked under the ticker.

Open a row for individual years and research from the `signals` map in `stories.json`, keyed by
`ID|UP|YYYY-MM-DD` or `ID|DN|YYYY-MM-DD`. Tested odds appear here when available. The scanner alone
adds missing CHF, CAD, EUR, GBP and SGD crosses against CNH on common dates with USDCNH.
Commodity histories in points solely because of one non-positive print use percentage moves here,
omitting windows with a non-positive endpoint.

`seasonality/signals.py` writes `signals_1.json`, `signals_2.json` and the two shortlists in
`signals_summary.txt`. Each part compares its default count with the mean and range across 20 repeats
that shift each historical year by 30–330 days using seed 19. Each repeat counts an instrument once
if any window passes. Attention continues to screen the whole year with looser bars and rank by luck share.
