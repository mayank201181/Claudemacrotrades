# C60 Vol percentile maps (coverage first, then build, Tue 29 Dec 2026)

One draft pull request: a short coverage report, a data file of map points, a page called "Maps", and tests. It stays off the live site until it has been checked.
Read first: `AGENTS.md`, `docs/c17_fx_options.md`, `vol/engine.py`, `dtcc.py`, `attention.py`, `views.py`, `quality.py`, `print_mix.py`, `publish.py`, `daily.py`, `.github/workflows/vol.yml`, `site/vol.js`,
the `GROUPS` part of `site/app.js`, `site/search.js`, and the published branch `vol-data`. Reuse the Vol job's definitions; do not write a second engine.

## What the owner wants (29 Dec 2026, tidied)
Maps of FX option value: one labelled dot per currency pair, a percentile on each axis, so that cheap and rich pairs stand out at once. Make every map our data allows. If they really work, they become a tab called Maps.

## Step 1. Coverage, before any page
Known start: our FX implied vols are medians of public DTCC prints, first date 27 Dec 2024, about two years, 77 series-tenors with an implied vol in the 28 Dec edition, many of them sparse. There is no broker surface.
Write `research/c60/coverage.csv` and a one-page `coverage.md`: for each pair and tenor (1W 2W 1M 2M 3M 6M 1Y 2Y): first and last vol date, days with a vol in the last 1Y and 2Y, prints behind the latest vol, age of the latest vol, share priced on forwards or spot.
Then, for each map and tenor below, how many pairs can be plotted, how many are thin, how many have nothing. 2Y has no bucket in `vol/dtcc.py` today: say whether the prints support one.
If the published branch does not hold what you need and `pddata.dtcc.com` is refused, say so and work with what is published. Never fill a gap with an estimate.

## Step 2. The maps
Common to all: x and y are percentiles 0 to 100 of today's value against that pair's own earlier history; lines at 50 cut four coloured quadrants, each named in words (for example "Low IV / high ratio"). Lookback 1Y by default, 2Y as the other choice; no longer choice, because no longer history exists.
Score = 100 - x percentile - y percentile. Both below 50 = "Buy watch"; both above 50 = "Sell watch"; otherwise "Mixed". Rank by absolute score, Mixed last.

| Map | Tenors | x: percentile of | y: percentile of |
|---|---|---|---|
| Gamma | 1W 2W 1M 2M 3M | ATM implied vol | ATM straddle premium / high-low range of spot over the last same-length window (the engine's `ratio`) |
| Vega | 6M 1Y 2Y | ATM implied vol | calendar ratio, IV of the tenor / 3M IV, both named on the axis |
| FVA (forward vol) | 1M1M, 2M1M, 3M3M, 6M6M where both ends exist | forward vol = sqrt((T2 v2^2 - T1 v1^2) / (T2 - T1)) | forward vol / ATM vol of the forward period's length (1M1M: / 1M; 3M3M: / 3M) |
| Correlation | 3M 6M 1Y | implied correlation of the two USD legs, from their vols and the cross vol | implied minus realised correlation |
| Implied vs realised | 3M 6M 1Y | ATM implied vol | implied minus realised vol from our daily closes |

- Gamma panel for the chosen pair also shows: the same ratio and percentile if the next session is flat (high, low and close equal to the last spot, vol unchanged), and which session holds the high, which the low, and when each drops out of the window.
- FVA: both vols from the same date; a negative forward variance is an exclusion, shown with its reason. State the time convention.
- Correlation: orient both legs as dollars per foreign currency, so a positive number means the two currencies move together against the dollar. All three vols same date and tenor. Outside -1 to 1 = excluded with reason. "Buy" and "Sell" refer to correlation, not to the pair; say so on the page. Realised correlation uses the same closes for both legs.
- "Implied vs realised" is NOT a vol-swap map: we hold no Tokyo 15:00 or London 16:00 fixings. Never call it a vol swap or a fixing. The page says "daily closes, not fixings; ATM vol, not a swap strike".

## Honesty of the numbers
- Every percentile states how many days it rests on and from which date ("p12, 143 days since 6 Jan 2026"). Show how old the latest vol is.
- Hide nothing for being thin: a thin or old pair is a hollow dot and marked in the table. Choose the mark's definition from what the coverage shows, write it down in one place, and list it in the PR text for the owner to accept or change. A pair without enough to compute goes into a folded "Not plotted" list with its reason.
- Compare like with like in time: today's value against EARLIER dates only, no look-ahead. Both axes of one dot use the same as-of date.
- Known fault (STATUS.md, whole-desk audit): FX vol percentiles compare a mark against history priced partly at spot instead of the forward, and most marks have forwards behind half or fewer of their prints. Measure what this does to the maps for high-carry pairs. Tag those dots. If a like-for-like history (forward against forward) is possible with the data in the job, use it; otherwise say what it would take.
- A single odd print can throw a pair into a corner. Check the ten most extreme dots on each map: prints behind each, neighbouring tenors, and whether the direct cross vol agrees with its legs. Put that table in the PR.

## Data and page
- The points are computed inside the Vol job, where the private inputs are, and published as derived values on `vol-data` (percentiles, vols, ratios and dates in the same way as today's Vol files; no raw prints, no spot levels). A failure here must never stop the existing Vol files.
- If `vol.yml` needs a change, make it the smallest one, and do not touch its permissions. You cannot run it: say which checks remain for the first real run.
- `site/maps.js`, a sub-tab "Maps" right after Vol in the Analytics row. Controls: map, tenor or structure, lookback, currency filter (several at once), quadrant. Dot labels must not overlap at 1280 px; at 390 px label the top-ranked dots and the chosen one, others on tap. Thumb-sized controls, no sideways page scroll, light and dark.
- Tap a dot or a row: both light up and the panel fills in. Below the chart the ranked table: pair, watch, score, value and percentile for x and y, the inputs, days of history, as-of date.
- Plain words, short. No trade advice beyond the watch words.

## Checks to ship
- Unit tests with hand-made series and known answers for each formula, percentile, score, ranking, exclusions, the flat-session line and no look-ahead.
- Recompute at least 20 real dots by a second independent path and list the differences.
- Browser tests at 390 and 1280 px, light and dark: every map, filters, tap on dot and row, thin dots, missing and damaged file. Existing tests pass.
- A preview from real published data: one PNG for each map at 1280 px and two at 390 px, committed under `research/c60/preview/`, with the date in the picture. If the real points cannot be computed outside the job, say so first in the PR text, and do not present made-up points as real.

## Way of working
Codex also has other work this week, so keep it lean: up to 4 agents, hard stop 3 hours, finish earlier if done. Branch `astra/c60-vol-maps-20261229`, one draft PR against main. Push the coverage report first, then the maps in the table's order, each one runnable.
Do NOT mark ready, merge, push to main or a data branch, run workflows, run SQL, or ask for a login or key. Do not touch News, Movers, Watch, `nextdays/`, `asiaflows/`, `flowcal/`. In `site/app.js` and `site/index.html` add only the lines the new tab needs: others are editing them.
Stage files by name; never commit downloaded prices or prints.
PR text, in this order: (1) a verdict for each map: works, works for some pairs (which), or not usable, with the pair counts; (2) what is thin or excluded and why; (3) every item of this brief as done, partial (why) or not done (why).
