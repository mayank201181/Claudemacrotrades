# G1 Technicals

The four-hour comparison lives under each market name. Expand Raw votes to inspect the five family omissions. For sovereign inputs, open an asset card and expand Sovereign inputs. Existing A51 study states, votes and ranks are unchanged.

- **G1-12.** The end is the completed New York grid bar used by the fixed vote. Its last input hour determines the local session. The anniversary rolls backward over scheduled closures within the calendar-day limit shown for that venue. FX uses the New York roll and DXY uses the same cut on ICE trading days. Futures follow the existing CMES calendar. A missing hour spanning the required close leaves the direction blank. Coverage counts observed versus scheduled closes through the end of the grid bar. Short histories may support a calendar year before they support the 1,512-bar change.
- **G1-13.** Each omission subtracts the family's bullish and bearish study states from the same bar before recomputing net votes and strength. Ties are neutral. The range omits any case with zero directional votes. An exact bar-end cohort drives the tiles, largest first and later date first on a tie. Expand the caption for the other dates and counts before matching. Each underlying counts once and conflicting duplicates are excluded. The metals proxies coincide only on the hourly feed.
- **G1-14.** Each available chart horizon and full history have source labels, a content hash and candle counts. Both editions use the current window start. The first change compares historical dates through the prior endpoint. Subsequent bars cannot contribute. The state test first reproduces the earlier states and then replaces only revised dates inside the window. It distinguishes changes in availability. A different kernel, lost endpoint or missing baseline prevents attribution. The existing sealed history cache retains one earlier input set outside Git. A cold cache establishes a baseline. Retained cards keep the original clock and require matching history for coverage.

The last hourly candle can begin at the continuous cash close. ASX uses the [closing auction and post-close period](https://www.asx.com.au/markets/market-resources/trading-hours-calendar/cash-market-trading-hours), ending at 16:21:30 Sydney after the [23 June 2025 switch](https://www.asx.com.au/blog/listed-at-asx/changes-to-equity-market-structure), previously 16:11. Shortened days end two hours earlier ([2025](https://asxonline.com/content/asxonline/public/notices/2025/november/1402.25.11.html), [2026](https://asxonline.com/content/asxonline/public/notices/2026/october/1245.26.10.html)). VIX uses [16:15:15 ET dissemination](https://datashop.cboe.com/new-product-launch-high-level-option-sentiment-10222021) or the [13:15 ET holiday close](https://www.cboe.com/about/hours/us-options). These checks use Yahoo hourly observations. Its separate daily series can differ.

Unordered or repeated inputs and missing terminal hours block the new diagnostics. A live FX quote cannot substitute for the final hour at the latest due NY grid end. A regressed weekly endpoint withholds weekly attribution independently of the daily comparison.

## Reproduce from the repository root

Use the existing Technicals and Hybrid Python requirements, pytest and the tests directory's jsdom. Fixtures use 20261217. Chromium runs entirely offline with Node Playwright and its browser installed.

```sh
python -m pytest -q --import-mode=importlib tests/technicals research/c06/g1 research/c07/g1 scripts/bundle/test_bundle.py research/c06/test_seasonality_digest.py
python -I scripts/deskpack/test_deskpack_fresh.py
C07_PHONE=1 node --test research/c07/g1/views.test.cjs research/c06/g1/views.test.cjs tests/technicals/chart_freshness.test.cjs
```

For optional public checks point `C07_CACHE` at two unpacked public snapshots, with `technicals/` from `technicals-data` at `89910c0b1e7daf50e9199e3f300559b0db668a0c` and `technicals-h4/` from `technicals-h4-data` at `c1f12dc5949753cd745a7da353028ad95045ca3f`.

```sh
node tests/technicals_render.cjs "$C07_CACHE/technicals" site
python -m research.c07.g1.spot
python -m research.c07.g1.sessions
```

The spot check verifies standard closes using rolling Yahoo hourly data, reconstructs each omission from the public study shards and replays two adjacent cutoffs from one US Treasury archive. Those cutoffs test genuine appends. Deliberate revisions are covered separately by fixtures. Yahoo history can roll or change. The optional sessions check prints time-of-day frequencies and any masks. No vendor series is committed.
