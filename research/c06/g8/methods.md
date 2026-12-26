# G8 verification notes

## Reproduction

The original sample predates #611. For a separate compatibility replay run `python research/c06/g8/compatibility.py` from the audit checkout with the same `C06_CACHE`. It leaves the original files intact, exports only a [receipt](compatibility.json) to stdout and creates the cache subdirectory `compatibility/<public_revision>`. In the current fixes checkout run `node research/c06/g8_render.cjs "$C06_CACHE/compatibility/9742687756e78a780244b64f7981a57579996d8b"` and `node tests/altdata_ui.js`. All 67 panels rendered, including the ten new source rows. Both editions retained the same twelve missing market tags. The new series and lead study were not part of the original publisher audit.

Use the pinned public branch commits in `../refs.csv`. Alt was built at 15:54:12 UTC and Asia flows at 13:07:42 UTC on 16 December 2026. Tests use seed 20261216. The scripts read via `../snapshot.py` using `C06_CACHE` outside the checkout. The historical Asia state contains raw vendor quotes. Keep the cache local. None of the reports writes a quote series.

From `research/c06/g8/` on the audit checkout, with `BASE` pointing to clean commit `6ca027b` and `FIX` pointing to the G8 worktree, run the following. Fresh publisher downloads can revise or become unavailable. The access receipt records each refusal. Do not retry a denied host with another identity.

```sh
python alt.py
python flows.py
python scope.py
python timing.py "$FIX"
python replay.py "$BASE" > before.json
python replay.py "$FIX" > after.json
```

- `access.py` defines publisher requests and the optional access census. The saved `access.json` includes later independent-source checks. The collector fetchers are never called live. The audit uses a descriptive research agent.
- `alt.py` recomputes latest comparisons and rank denominators from EIA workbooks and the Indeed national total postings files. It verifies reported alert thresholds and series age, checks 42 daily 364-day references and bounds 41 comparisons using rounded 2019 overlay points. Hong Kong has no 2019 base. The pinned 14 alerts match published inputs. Rescoring the blocked daily histories remains unverified.
- `flows.py` independently converts each public local-unit observation or uses NSDL’s USD amount. It recomputes the latest rolling sums, tie-adjusted ranks, YTD and FX changes. It compares every displayed history and checks 22 completed NY sessions per currency. Older daily-open approximations and the five-day maximum FX carry are documented desk conventions. A Sunday-to-Saturday reconstruction of the MOF release confirms the missing weeks and checks acquisitions less disposals within one reporting unit of rounding.
- `replay.py` uses the same public snapshots and live permitted releases on both checkouts. It supplies the pinned publication calendar and uses the recorded Philippines and Vietnam sessions to isolate conversion from exchange calendar versions. Offline regression tests use `holidays==0.111` for those calendars, as in the Asia workflow. The synthetic cases identify possible failure paths. They do not estimate historical incidence.
- Run `python -m pytest -q tests/test_altdata.py research/c06/test_g8_alt.py` and `python -m pytest -q tests/test_asiaflows.py research/c06/test_g8_flows.py` on the G8 checkout with its dependencies. The respective totals were 10 and 17 before fixes, 19 and 34 afterward. Run `node research/c06/g8_render.cjs` and repeat with the cache root as argument for the two pinned payloads. The renderer requires jsdom and checks data and SVG geometry. Separate phone review checks layout.

The independent renderer review confirms 770 rolling observations across the guide on the baseline and none on the draft. Four very small nonzero sums round onto the guide at 0.1 SVG-unit precision. The numerical values and table signs are unchanged by this geometric correction.

## Timing and interpretation

`coverage.csv` enumerates 57 Alt and 14 flow lines. The 27 export lines comprise 26 economies and the world. Six import estimates, seven passages, two daily travel indicators, four weekly measures and eleven indexes complete Alt. Each row records the source as labelled by the desk. The publisher-check column distinguishes direct confirmation from internal arithmetic.

`timing.py` checks 1,287 holiday offsets against weekday and holiday anchors, using dateutil for Easter and public holiday calendars for US floating dates and lunar dates. The chosen regional anchor matches all 12 Singapore dates. Korea’s calendar differs in 2027 and 2028. Changing it would change a documented convention. Mapping each observation separately can reuse a prior date at window boundaries. Calendar exposure counts assume complete histories and do not establish that any specific blocked alert changed.

For the timing comparisons, pair TSA 28-day YoY with EIA four-week product supplied YoY on Fridays. Pair US Indeed YoY and withheld-tax four-week YoY on Fridays with Saturday claims four-week YoY and WEI levels respectively. Compare identical observation weeks at target offsets of −4, 0 and +4 weeks. Four phases use every fourth week, each offset by one starting week. They overlap one another. First differences are changes between adjacent four-week observations. The common sample starts after the pandemic exclusion including both prior-year windows. This design challenges a claimed lead using latest-vintage data. It cannot establish original availability, causality or forecasting skill. WEI shares underlying inputs with other rows.

## Publisher access

| source_blocked | Alternative or limit |
|---|---|
| EIA release table | The EIA historical workbooks and HTML pages match through 4 December. They list 9 December as the release and 16 December as the next. Availability of a newer bulletin at build time remains unresolved. |
| TSA and Hong Kong Immigration | BTS monthly air traffic and Hong Kong Tourism Board monthly visitor data can check direction with different coverage. Neither duplicates the daily count. |
| PortWatch ArcGIS | National customs volume releases and the World Bank Chokepoints Monitor provide slower or differently defined context. A dashboard using the same AIS data is not independent confirmation. |
| FiscalData, DOL, FRED claims and WEI publisher pages | Treasury’s Daily Treasury Statement archive, DOL weekly releases and FRED ICSA or WEI are public references. Original daily observations and the historical tax splice could not be verified at source. |
| Naver, HKEX, Eastmoney, VNDirect, PSE | KRX plus Nextrade disclosures, HKEX Connect statistics, HOSE or CafeF daily reports and PSE weekly reports are candidate controls. KRX alone misses Nextrade. No exact open substitute was verified here. |
| NSDL | CDSL daily FPI statistics or SEBI summaries may provide checks after matching report dates and categories. The parser fixture is synthetic. No Indian policy, call or reference line was touched. |

No request was made to SEIBro. No private data, replacement API key or login is required.
