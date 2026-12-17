# G9 · YTD, History and Health

**G9-13.** In Trades, choose YTD and open **Inception to YTD**. The bridge uses the same cards before and after rebasing, before table filters, with one R per card. Linear, durable and premium each have their own identity. Inception less the opening R equals annual realised plus marked R plus the displayed residual. Carried results round to four decimals per card. A provisional book mark can explain a movement, but only a complete sleeve with verified carry can show a reconciled total. Missing, stale, duplicate, contradictory or unpriced cards withhold that total. Dates are the observed dates, including the existing 08:00 Singapore year boundary.

The bridge checks explicit Singapore timestamps against the clock and each other. Hourly bars are stamped at their start. A fill inside the bar can count. Date-only entries keep their stated date. Both years use the writer's final FX session at 17:00 New York, including a zero basis for a fill at or after that close. Where the fields exist, the bridge checks capture time, valuation method, signed movement and planned risk against the recorded freeze. Older records may lack those fields. A historical 31 December book close is labelled separately and remains provisional.

**G9-14.** In a Historical data table, choose an end and expand the percentile comparison. The target is the last observed close in the extract. Both samples begin with the first visible close and exclude quarantined dates. The full rank uses all current observations, the truncated rank only those through the target. Both count ties in full. A holiday can put the target before the requested end. Later revisions can enter both samples. CSV, individual and aligned XLSX sheets carry both coverage spans, target dates and counts. Curve snapshots require the actual common date for each tenor.

Neither sample includes a date beyond today in Singapore or beyond the completed session supplied by any contributing instrument. A target beyond either cutoff has no percentile. Both labelled samples follow the existing timestamp in each series’ **As of** cell. The date header stays in row 13 plus any existing quarantine rows.

**G9-15.** Hover over the Historical data tab, focus it with the keyboard or tap the active tab again. Each source shows newly late / recovered / still missing. A late or failed series counts once. Sparse prints age separately and a publication pause keeps its effective due date. The publisher compares series membership and deadlines inside the existing History process, only after index acceptance. It exports dates, counts and fixed labels. It never exports member sets.

The existing Seasonality artifact carries this optional record. The watchdog joins on the exact successful run and attempt, receipt times, as-of, population, distinct affected count and top sources. For each source, counts are prior affected, current affected and intersection. A null intersection means the publisher's window changed. The health file retains three prior matched pairs. Repeated polling adds nothing. Different universes, different sessions, stale or lagging publications and legacy receipts give unknown changes. The last confirmed date can remain visible during a Jobs outage. This diagnostics path leaves dispatch, schedules, existing statuses and private index format unchanged.

Both scans must correspond to the same completed 17:00 New York session. The publisher, watchdog and tooltip apply the desk's FX calendar, including daylight saving time.

## Reproduce

Run from repository root with Python 3.12, the History and Seasonality dependencies, `holidays==0.111`, Node 24, `jsdom` installed under `tests/`, and Playwright with Chromium. The spreadsheet roundtrip uses `openpyxl` and `soffice`. Generated fixtures use seed 20261217. No sign-in or private data is needed.

```sh
python -m pytest -q --import-mode=importlib research/c07/g9
node --test research/c07/g9/*.test.cjs
node research/c07/g9/phone.cjs
python research/c07/g9/read_exports.py
```

Set `CHROMIUM` for a system browser and `C07_SCREENSHOTS` to an external directory for captures. The Node suite skips two public replays unless `C07_TREASURY_DIR` is set. To include them and replay public Jobs receipts, use an external scratch directory.

```sh
export C07_TREASURY_DIR="$(mktemp -d)"
python research/c07/g9/spot.py --treasury-dir "$C07_TREASURY_DIR"
node --test research/c07/g9/*.test.cjs
```

The public replay downloads [Treasury daily yields](https://home.treasury.gov/resource-center/data-chart-center/interest-rates) for the prior and seed years, stopping before the seed date. It tests four CMT tenors in both directions using a one-basis-point unit, then three rank endpoints per tenor. These are arithmetic checks. It also replays [two](https://github.com/mayank201181/Claudemacrotrades/actions/runs/49916989419) [successive](https://github.com/mayank201181/Claudemacrotrades/actions/runs/49917482716) public History receipts against pinned publications and recomputes registry deadlines. These older receipts lack member intersections, so the correct live comparison is unknown. The fixture in `test_health.py` verifies exact changes through the production refresh, artifact and watchdog path.
