# Potential trades

Since 26 December 2026 the dashboard no longer shows this list; [Next 2 days](next2days.md) took its place in Watch (owner's
yes). The two files below are still published every morning, because the Takeaways read them.

It is a list of questions for the morning review.
A catalyst names the observation that prompted a closer look. It makes no claim
about what the market will do.

The daily [Attention workflow](../.github/workflows/attention.yml) builds both
lists at one Singapore cutoff before 06:40. It checks the desk's 50 seats and
additional big changes from the valid published tab lists and the public CFTC
chart. An optional `extra_changes` field in each new tab edition preserves
fresh changes among the remaining C11 winners below its 50-row cutoff.
Hybrid checks the rest of the published one-year correlation list with
the usual asset and related-pair filters. CFTC separately checks every
eligible participant. Older tab files supply only their published shortlists.
A change can appear even if its own score is low. A row needs at least
one catalyst. Rank by **distinct kinds**, then nearest announcement, then score.
Multiple releases add dates but count as one kind.

- `attention-data/potential_trades.json` carries all qualifying rows. The counts
  `desk_checked` and `additional_changes` refer to the inputs before filtering.
  A desk item retains its original `desk_rank`. Other changes have a null rank.
- `attention-data/potential_trades.txt` carries the first whole rows that fit in
  3,000 characters, up to 20. It names the nearest event of each kind and, when
  available, the first matching five-session history. Section B2 in the
  [desk pack](input_map.md) and the bundle withhold the list after 20 hours.

## What each chip means

| Kind | Published evidence |
| --- | --- |
| Meeting | A relevant decision or a listed chair or governor speech over ten Attention weekdays, including today's remaining releases. Check the date and time again before using any same-day item. |
| Data | Inflation, jobs, wages or other selected policy inputs for the same bank. [Calendar mappings](../attention/calendar_markets.py) cover both currencies and both Hybrid legs. FOMC also applies to US and global risk assets. |
| Seasonality | The five- or ten-session forecast changes sign or strength against the prior one or two completed ISO weeks, or points against the reading. Each window needs five usable observations in the last ten years. A direction needs at least 70% agreement. Two weeks use the sum of paired moves. The year rolls across December and January, with missing ISO week 53 left blank. |
| Momentum | Latest close crosses its five-session average against the indicated side. An explicit same-day TL1 momentum turn can fill in when the MA comparison is unavailable. |
| Leader | The focus remains on its original side of the five-session average, on both legs for a Hybrid row. A same-direction extreme scoring at least 60 made the opposite MA cross within the last five sessions. Require return correlation ≥0.5 on the latest 60 common dates. Name the most correlated qualifying peer from the same tab, the relevant equity index, a Hybrid leg or a current Drivers laggard's largest contributor. |
| Change | A flip, surge, drop or ≥2σ weekly reading change ahead of a relevant event. CFTC uses an actual change of net sign since the last report or week, or a 1–3 week change ≥2σ against prior changes over the same span. Every participant group with 156 consecutive weekly chart points is eligible. |
| Run-up | The last five sessions moved at least 1.5σ in the indicated direction before an event. Divide the move by the sample volatility of the last 20 daily changes through the close, times √5. For Hybrid the move and event must concern the same leg. |

The calendar uses the public Countries and Events editions plus verified 2027
library dates. A gap in the calendar can hide an upcoming announcement. The
Seasonality reader checks the digests' file hashes and takes the forecast for
the latest completed New York close. Trend publishes MA crosses, large moves
and qualifying correlations in `ta_summary.json`. No price paths enter these
fields. A delayed Trend edition can leave the comparisons unavailable.
An omitted `turns` input means an older Trend edition supplies at most
explicit TL1 changes. Run-ups, MA comparisons and leaders are unavailable.
A Drivers flag alone cannot establish a turn.

## Reading the comparison

Five-day outcomes use the C13 primary market and quote. Countries uses local
FX against USD, with DXY for the US and the broad agriculture proxy for FAO.
Currency positions use the currency against USD, including a separate
reciprocal calculation for USD-first pairs. For Hybrid, each signed leg can
supply a catalyst and the displayed history measures the joint outcome.
Direction-free readings can still have calendar and seasonality chips.

Some CFTC histories use price proxies. SPX, NDX, DJIA and RTY use SPY, QQQ,
DIA and IWM respectively. VIX uses the VIXY short-term futures ETF. Nikkei
contracts use futures settlements. Three-month SOFR uses Fed funds futures.
A live index or SOFR turn can differ from the proxy's turn, so those price
chips carry no historical comparison. Calendar and reading-change histories
still use the C13 proxy. The same restriction applies to WTI and natural gas
from Analogs, Scanner, Moves and CFTC. Their C13 histories link futures at
expiry. Trend uses the front contract, where a roll can look like a turn.

The [history reader](../attention/catalyst_history.py) matches the row type,
direction, score band or change sample, outcome role and unit. Each comparison
pools similar observations **with that kind** of catalyst. Other kinds can
coincide. The site shows the same readings without the kind and the matched
unconditional baseline. A sample below 20 is **thin**. Flat outcomes count
toward n only. Missing coverage leaves history unavailable.

Live peers come from the current valid strips. The historical reconstruction
can also use recent prior extremes. A TL1-only or extra cross-tab leader flag
has no matching MA or peer history. The historical sample has its own date
and can lag the daily scan. Counts overlap across kinds, signals and markets.

## Replay

Use a separate output folder and local public editions in directories named
after their branches without the `-data` suffix. Include the C11 mirror plus
`events`, `drivers` and `seasonality`, and the full CFTC, Countries and Trend
editions. Optional scanner and moves inputs use the same local layout.
Missing inputs are recorded in the output.

```sh
python -m attention.desk --root "$PUBLIC" --now "$CUTOFF_ISO" --out "$OUT"
python -m pytest -q --import-mode=importlib tests/test_c11_*.py tests/test_c13_*.py tests/test_c14_*.py
```
