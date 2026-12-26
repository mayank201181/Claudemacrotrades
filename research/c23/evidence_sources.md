# C23 | What was observable at entry

**Our dollar basket and DXY almost always give the same settled side.** Since 1999 they pointed in opposite directions on just 35 of 5,241 common dates when both had settled. The distinction does matter near a crossing. Include “just crossed” and 919 of 6,980 dates have different tags. A filter on today's state can therefore select different cases even without a reversal of direction.

## Regimes through 24 December 2026

| End-of-day reading | Value | Reference | State | Latest source |
|---|---:|---:|---|---|
| VIX | 14.82 | 21.3536 | Below | Yahoo ^VIX |
| Our dollar basket | 86.3866 | 84.85777 | Above | [Supplied series](../c23_inputs/dollar_basket.csv) |
| DXY | 106.06 | 103.6862 | Above | Yahoo DX-Y.NYB |
| US 10Y less 2Y | 19 bp | 0 to 50 bp | Flat | US Treasury par yields |
| Change over 63 sessions | −7 bp | 26 bp on 23 September | Flatter | Same spread |

The first three references are inclusive averages of 50 actual observations each. “Above” or “below” requires five closes, each strictly on that side of its **own day's** average. Any other complete five-day sequence is “just crossed”, including a tie. Before observation 54 there is no reading. Curve level uses the specified inclusive band. A zero change in the slope field is “flat”. The slope is descriptive only.

| Same-date check | Settled both | Same direction | All tags, including crossings | Identical tag |
|---|---:|---:|---:|---:|
| VXO versus VIX, 1990–2021 | 4,826 | 4,821 (99.90%) | 7,937 | 6,932 (87.34%) |
| Our dollar basket versus DXY, 1975–2026 | 9,862 | 9,738 (98.74%) | 12,920 | 11,139 (86.22%) |
| Our dollar basket versus DXY, 1999–2026 | 5,241 | 5,206 (99.33%) | 6,980 | 6,061 (86.83%) |
| Our dollar basket versus DXY, 2000–2026 | 5,022 | 4,987 (99.30%) | 6,729 | 5,826 (86.58%) |

[Overlap counts](regime_overlap.csv) use common observation dates after warm-up. [All 1,781 dollar differences](dollar_differences.csv) include 124 opposite settled sides. Case-level comparisons use the latest available observation of each series at the entry cutoff, so their source dates can differ.

### Inputs and cutoffs

- **FRED.** Direct downloads returned HTTP 503. [Pinned public copies and hashes](regime_sources.csv) preserve the requested VXOCLS, VIXCLS and T10Y2Y series. A second archive agreed to 0.0001 on every shared print for each series. Use VXO in 1986–89, then VIX from 1990, warming each separately. Convert T10Y2Y to bp from June 1976.
- The primary FRED copies end on 18 December for VIX and 21 December for T10Y2Y. Extend only the last four and three sessions respectively using [Yahoo ^VIX and Treasury 10Y less 2Y](data_sources.csv). On 23 December VIX was 15.68 against 21.3864, reproducing the desk check. The 24th's shortened session also has a completed close. Historical FRED values remain in the regime inputs even where the separately sourced market tape differs. Of 9,309 shared VIX observations, 17 differed by more than 0.0001. Of 12,635 shared spreads, three differed by 1–2 bp in 1990–95.
- [Our dollar basket](../c23_inputs/README.md) was read unchanged. Its supplied SHA-256 matches. All 13,490 observations are positive, unique by date, sorted and on weekdays. The longest gap is five calendar days. Seven adjacent values repeat. The printed weight rows sum to 99.99–100.01%. No structural error was apparent.
- The basket uses H.10 noon quotes to 18 December, then hourly quotes at 16:00 New York. Historic tags approximate the FX quotes observable then. The public H.10 file itself arrives later. The prescribed weights include backfills, notably pre-2007 and July 2022 to June 2023. The currency roster and the onshore yuan proxy also change. These are retrospective reconstructions. Early DXY marks are vendor history.
- [Cboe](https://cdn.cboe.com/resources/indices/governance/Volatility_Index_Methodology_Cboe_Volatility_Index.pdf) introduced the original index in 1993 and the modern calculation on 22 September 2003. VXO in 1986–89 and VIX before that September launch are backcasts. The source labels flag them. Lags protect against later **observations**. They cannot make backcast methods or subsequent revisions available in real time.
- **Entry cut.** Both dollar series always use the prior calendar date or earlier. VIX can be used on the same date for its own observation or a verified 17:00 New York close, after regular dissemination through 16:15. [Treasury](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology) takes inputs near 15:30 and usually publishes by 18:00 Eastern. Only the spread's own observation can use its same-date reading. A source more than four calendar days old is withheld. No stale observation enters the current end-of-day panel. A card's own entry cut can precede that panel.
- Independent replay from raw dated files using scalar averages and date bisection agreed with all five tags, their sources and dates, and the curve base date on all 1,446,281 market sessions. Missing session readings numbered 147,488 for volatility, 707 for our dollar basket, 2,650 for DXY, 15,008 for curve level and 17,779 for slope. These are session counts. The case tables count their own missing readings.

## Part E

- [Evidence code](code/evidence.py) uses only earlier completed seasonal windows, with 29 February mapping to 1 March in a non-leap year. Each corresponding prior-year date may slip up to seven calendar days to reach a valid session. Both horizons need ten observations for a combined reading. Opposing qualifying windows cancel. No seasonal outcome or analog block crosses a source segment.
- Analog distances compare standardized 120-close paths. Each selected block occupies the path and its next 60 sessions. The entire block must precede the current 120-close path. Successful matches are chosen greedily in increasing distance, most recent first on exact ties. All five outcomes must share a strict sign. Momentum, moving-average spread, range width and volatility rules are in the [frozen protocol](frozen.md).
- **Peers** count other live 252-session spells of either side in the same economic group. An earlier regional block can contribute on the same date. Within a block only verified 17:00 New York observations can do so. Otherwise use a preceding session within four calendar days. These blocks approximate information times, especially for delayed official fixings, shortened sessions and the US dollar index. The daily NYB index print can differ from the later live quote. Exact historical publication instants are unavailable.
- A separate recomputation of all six seasonal flags, using dated raw tapes, matched all 7,730 first eligible age-21 observations under the main rule and 7,694 under the full-ATR check, including unknowns. At the 164 current market cuts the independent checks matched 5,353 ten-session and 5,349 twenty-session annual windows, all 820 selected analog dates and directions, the 40 available position ranks, volatility ratios and momentum measurements.

### Position timing and signs

[Legacy futures only](https://publicreporting.cftc.gov/resource/6dca-aqww.csv), noncommercial longs less shorts in contracts. The [mapping and retrieval digest](cftc_sources.csv) list 42 distinct reports for 49 markets. Of those, 33 reports supported ranks on 40 markets at the cut. Position data here start in January 2000. Earlier long-price histories lack this input. Sparse contracts and unrepresented exposures remain unknown.

- Spot, fund, index and yield mappings are futures proxies. Reverse the rank for inverse FX quotes and Treasury yields. Leave the reported USD/offshore yuan contract in its own direction. Its five reports never support a rank. NYMEX Brent Last Day is the proxy for the Yahoo Brent contract. The positioning flag supports a turn when the net rank is in its lower tail at a low or its upper tail at a high.
- Each release updates its Monday–Sunday slot. A later report in the same week leaves the earlier day's reading intact. Use the last 156 weekly slots including today, at least 125 actual observations and at least 155 weeks since the first. Percent rank is the midrank between sample minimum and maximum ranks. Ten or below and 90 or above are inclusive. A missing contract on the new report, or a release ten calendar days old, leaves the reading blank.
- **As of 24 December**, positions are dated Monday 21 December, released Wednesday 23 December. The twice-weekly schedule started on 14 December. The 23 December positions were due on 30 December. A report can enter at the regular US cash close or verified 17:00 New York cut after release. Delay to the next local date for early US closes, late file times, futures settlements, yields, earlier fixings and DXY.
- [CFTC release schedule](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm), [special notices](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm) and [2019 catch-up](https://www.cftc.gov/PressRoom/PressReleases/7864-19) anchor the exceptions. The [timing code](code/positioning.py) handles the 2018–19 and 2025 shutdowns and 2023 ION backlog. Withhold the uncertain October–early November 2013 period and the specified revised VIX, emerging-market and energy reports.
- Of 1,401 dated publication records from 2000, 47 used calendar overrides and 338 used plausible [CFTC archive timestamps](cftc_clock.csv). The remaining 1,016 used the [desk holiday schedule](../../scripts/scanner/scanner.py), particularly before 2018. HTTP modification times can reflect staging or later revisions. Discard migration timestamps and never allow staging before 15:30 New York to imply early public access. Treat the resulting dates as estimates outside verified releases. Original first-release vintages are unavailable.

## Last 252 sessions

The [calendar audit](calendar_audit.csv) shows the raw venue comparison, publication lag and adjusted 252 expected observations, then the dates spanned by the actual last 252 closes. The [exception ledger](corrections.csv) and [supplementary receipts](calendar_receipts.csv) explain dated checks. The audit changes no tape. Calendars use the [desk mapping](../../scripts/freshness.py), holidays 0.110, exchange_calendars 4.13.4 and QuantLib 1.44.

- **163 of 170** histories match the adjusted 252-date list exactly. Seven have the discrepancies described below. A further 24 inventory IDs have no eligible history. See [coverage](sources.md).
- All six futures match 252 settlement days. A narrow Yahoo request confirms 29 and 30 October and 2 November with New York dates. Electronic CMES sessions include seven abbreviated US holidays with no separate daily settlement. The desk's US holiday convention excludes them. ICE DXY has analogous date gaps. Spot metals use CMES electronic sessions as a proxy.
- Five FX tapes omit 24 dates because the final New York hour was absent (15) or flat (9), confirmed in a second hourly query. EURBRL misses three, EURKRW one, USDKRW four, USDTHB six and USDTWD ten. No prior quote or later hour was inserted. An elapsed session count on a sparse tape can understate the calendar interval.
- The Euro Stoxx 50 Zurich feed omits three Swiss holidays versus the XPAR proxy in the last 252 expected dates, five over the actual 252-close span. The changed 24 December 18:00 CET quote is retained without high or low. Independent STOXX publication was unavailable. RBA F2 supplied one extra observation on 3 August despite the AUD settlement holiday.
- TWSE daily records confirm two extra closures, Indian calendars the 15 January closure, and distinct intraday VIX prints the three extra shortened dates. Exchange calendars can miss exceptional weekend auctions. For the [ECB and BoE](../../history/release_times.md) and RBA, compare the published dates separately from the gap to 24 December. No synthetic release was added.
