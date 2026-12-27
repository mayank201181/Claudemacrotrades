# C55 Asia flows scanner: today's flows whose next days have gone heavily one way (test, then build, Sun 27 Dec 2026)

One draft pull request with two parts: a walk-forward TEST on past dates, and the rows for the Asia flows tab, hidden until the owner has seen the test. Our own job then refreshes it four times a day.
Read first: `AGENTS.md`, `docs/asiaflows_history.md`, `asiaflows/history.py` (all of it), `docs/movers_scanner.md`, `site/moves-scan.js`, `site/asiaflows.js`, `site/asiaflows-history.js`, `tests/test_asiaflows_history*.py`, `.github/workflows/asiaflows.yml`.

## What the owner wants
27 Dec 2026, 21:32 SGT: "you have done some kind of attention scanner for the move section based on the subsequent returns if they are more than 70% probability in one direction. Do you want to do same in the Asia flows section also, because there also you have the data on the subsequent moves. So whenever it is 70% above ... or something that can bring it to attention, and then that can be used along with joining and connecting the dots".
The same day he had the track record text removed from Movers. So NO track record on the page: it goes in the PR and the docs. "Background, not a signal" stays.

## Use what exists
`history.Study` already gives, for each flow and window, the sum, its size against usual, the release date (`gate`) and the 2 and 5 session moves of the stock index or yield and of the currency FROM THE FIRST CLOSE AFTER RELEASE. Reuse it unchanged. Never start a return at the flow day's close. The tapes load in about 12 seconds and hold no private data, so the whole test runs in your sandbox. If a source is blocked there, say which and use the rest.

## The rule (fixed before any result)
A look = flow x window (1, 5, 20, 60 sessions; 1, 4, 13 weeks) x market (index or yield, currency) x next 2 or 5 sessions, on the flow's release date t.
1. EVENT: today's sum is at least 1x usual. Compare with earlier sums on the SAME SIDE at or above a floor: 3x, 2x or 1x, the highest that today reaches and that has 30 separate cases, else 1x. The row prints the floor.
2. SEPARATE CASES, oldest first: the next case may share no flow session with the last one taken, and may enter only at or after its exit. Count a case only if its outcome was available by t.
3. ONE WAY: at least 70% the same way (a flat stays in n and counts as neither), n at least 30.
4. BEATS NORMAL: by at least 10 points and with a one-sided binomial chance of 5% or less. Normal = share of ALL windows of that length that went that way, one per release date, complete by t, at least 120 of them.
5. BOTH HALVES at least 60% and above normal.
6. SIZE: mean above zero in the flagged direction, median at least a quarter of the usual absolute move of that length.
THIN LIST: n 10 to 29, items 3 (share), 4 (points only) and 6. State how many such rows chance alone would give that day.

## Part 1: the test
- Every flow, every release date, only what was known then. Then the outcome. Score the first day of an episode: one row per look until its window and follow-through are over.
- Report main and thin separately: rows, independent weeks, share right, normal share for the same rows, the share from always taking that market's usual direction, median and mean in usual moves, worst; by market type, flow, window, next 2 or 5, floor, buying or selling, and period (to 2012, 2013-19, 2020-23, 2024 on). Intervals resample whole weeks across all flows.
- Two controls: outcomes shifted by random whole blocks at least 200 times, keeping links between flows; and the matched ordinary days already in `Study.pair` (same index move, no unusual flow), to separate the flow from the price move that came with it.
- A small grid, all reported and none picked by its result: share 65/70/75%, cases 20/30/50, floor 1/2/3x.
- AFTER your own numbers are final, compare with a rough first pass by Claude on the same data: 272 main rows in 211 weeks, 54.8% right against 54.4% normal (edge +0.4 points, -5.5 to +6.4), currencies 54.0 against 52.7, equity indices 55.8 against 55.9; 668 thin rows, 53.1 against 55.1. It used floors as above and no controls. Explain any gap of more than 3 points. If yours agrees, say plainly there is no edge. That is a good result. Do not search until something passes.

## Part 2: file, page, text
- `flows_scan.json` beside `flows_rank.json` on `asiaflows-data`, under 40 KB: version, built_at, main, thin, looks, chance and `record`. Each row: flow id, as_of, known, window, sum, size, side, floor, market, next, direction, n, hits, normal, halves, median, average gain and loss, worst with date. Moves, counts, dates and ratios only, never a price level. It must match the edition's as_of and sum per flow, or the page drops that row. Build it in the existing history step from the same Study objects, inside its time limit; a failure leaves everything else published and no old row shown as today's.
- `flows_scan.txt`, for the two writers that join up the news: one plain sentence per row, for example "Foreigners sold USD 3.1bn of KOSPI over 5 days (2.3x usual, to 24 Dec). After 34 similar spells USD/KRW rose over the next 5 sessions in 25 (74%, normally 52%)." First line: "Background only", with the tested share against normal taken from `record`. No rows: one line saying so. Example numbers only.
- Page: `site/asiaflows-scan.js`, loaded lazily, above the first country, hidden behind one constant `ON = false`, shown with `?flowscan=1`. No main row: one line that opens the thin list, as in `moves-scan.js`. A row: the flow in words, "Over the next 5 days USD/KRW rose in 25 of 34 separate cases, 74%. Normally 52%.", then median, average gain against loss, worst with date, older and recent half. Say it in market terms: USD/KRW up or down, never "FX positive". Tap opens the existing history sheet on that flow and window.
- Rows on one flow and side that say the same thing (windows, 2 and 5 days) group under the strongest, "Also: ..." beneath. Bring the matching table cell to attention with a small mark that opens the same row. At most 8 groups, then "Show more".
- 390 px first, no sideways scroll, light and dark, plain English.

## Checks
Unit tests with hand-made series for each rule item, no look-ahead (changing anything after t changes no row at t), separate cases against a slow loop, holidays and weekly flows, late publication, missing slots, currency sign, stale rows, size limit, failure isolation. Browser tests at 390 and 1280, light and dark: none, one, many, thin only, stale, missing file, tap and back. All existing tests pass.

## Way of working
Allowance is short: up to 6 agents, hard stop 2 hours, finish earlier if done. Test first on two flows end to end, then all. One draft PR against main, branch `astra/c55-asia-flows-scanner-20261227`. Do NOT mark ready, merge, push to main or a data branch, run workflows, change permissions, or ask for a login or key. Touch only `asiaflows/`, its page files, tests, docs and the one workflow. Stage files by name; no downloaded prices. In the PR list every item here as done, partial (why) or not done (why), with the verdict in plain words at the top.
