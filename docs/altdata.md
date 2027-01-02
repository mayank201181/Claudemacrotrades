# Alt data tab

Unorthodox high-frequency reads of the economy (owner's ask, 15 Dec 2026). App tab **Alt data**; job
`.github/workflows/alt.yml` runs `altdata/build.py` at 06:15, 22:30 and 01:30 SGT and publishes `alt.json` and
`alt_summary.txt` to the `alt-data` branch. The desk pack prints the summary as section **A** (Fable, Opus) and the
input bundle carries it inside 2g (Gemini Carbon, Neon, Pipeline Neon). Desk health checks the tab (behind after
30 h without a build; a series past its own publication lag is listed as a warning).

## Comparisons (no raw level on its own)

- **Daily** (TSA): day-of-week aligned YoY (t vs t-364); 7- and 28-day sums against the same days a year earlier,
  **holiday-adjusted** (inside a Thanksgiving, Christmas/New Year, Easter, July 4, Memorial Day or Labor Day window
  a day is compared with the same day relative to last year's holiday, `altdata/holidays.py`); 91-day YoY; month to
  date against last year; percentiles of the YoY against every day since 2023; seasonal rank of the 7-day average
  against the same aligned week of 2019 and 2023 onwards; vs 2019.
- **Weekly** comparisons match the reporting weekday and ISO week in each prior ISO year, including the
  4- and 13-week average YoYs and the 4-week rank over up to ten previous years. Week 53 uses the last
  week of a 52-week year. A missing report removes that comparison. China MoT holiday windows still
  take the nearest holiday-aligned Sunday. The tab and digest give the prior week end used for YoY.
- **Korea Customs** first 10 and 20 days and **Taiwan export orders** use nominal USD growth versus the same
  period last year. The 91-day change remains in USD millions and the percentile ranks the level.
- **Level** (Indeed postings, NY Fed WEI): YoY or change, change over 91 days, percentile of the level, distance
  from a base (Indeed 1 Feb 2020 = 100).
- Comparisons touching Mar 2020 to Mar 2022 are left out of every percentile.

## Adding a series

1. Write a fetcher in `altdata/sources/` returning a pandas Series indexed by `datetime.date`.
2. Add one entry to `altdata/registry.py` (kind, unit, better = up/down, max_lag in days from the publisher's own
   schedule, source, url, one-line macro read and caveat). The tab, the summary line and desk health pick it up.

## Live series

- 15 Dec 2026: TSA checkpoint throughput; EIA jet fuel and gasoline product supplied; initial jobless claims; NY Fed
  WEI; Indeed postings for the US, UK, Canada, Australia, Germany, France.
- 16 Dec 2026 (owner's ask: alt data for different economies, used by the Takeaways and cards):
  - **Ship-tracked trade volumes** (IMF PortWatch `Daily_Trade_Data_REG`, AIS-based estimates in tonnes, public
    ArcGIS service, about weekly with a 4-7 day lag): exports for China, Japan, Korea, Taiwan, Singapore, Hong Kong,
    India, Indonesia, Malaysia, Thailand, Vietnam, Philippines, Australia, New Zealand, Germany, Netherlands, UK,
    France, Italy, Norway, US, Canada, Brazil, Mexico, South Africa, Chile and the world; imports for China, US,
    India, Germany, Japan, Korea. Kind `daily` with the Lunar New Year / Golden Week comparator for the Chinese-
    calendar economies (`holidays.ASIA`) and no holiday window elsewhere (`holidays.PLAIN`).
  - **Chokepoint transits** (PortWatch `Daily_Chokepoints_Data`): Hormuz, Bab el-Mandeb, Suez, Panama, Malacca,
    Taiwan Strait, Cape of Good Hope.
  - **Hong Kong Mainland visitor arrivals** (Immigration Department open data, daily, LNY-adjusted).
  - **US withheld income and payroll taxes** (Daily Treasury Statement, FiscalData API; Federal Tax Deposits table to
    13 Feb 2023 spliced with the redesigned statement from 14 Feb 2023; weeks ending Friday).
  - Indeed postings for Ireland, Italy, Spain, Netherlands.
- 2 Jan 2027 (owner's ask: track the alt data that speakers on shows watch). A number enters when a speaker names it as
  evidence and a free source with history exists:
  - **Income tax not withheld from pay** (Daily Treasury Statement): four-month sum against a year earlier, and the yearly
    pace over two years. The pair matters: the IRS moved Los Angeles wildfire payments of 2025 to
    [15 October 2025](https://www.irs.gov/newsroom/irs-california-wildfire-victims-qualify-for-tax-relief-various-deadlines-postponed-to-oct-15),
    so the one-year line for late 2026 falls on a high base. Readings are held from the 10th to the 23rd around an instalment.
  - **Indeed new postings, US** beside the total; **producer price of bankruptcy and other commercial lawyers** (% YoY);
    **Treasuries in custody at the New York Fed for foreign central banks**.
  - Named but not added, no free history: token prices and GPU rental (Silicon Data, Bloomberg), Bloomberg's bankruptcy
    count, Epiq Chapter 11 filings.
- Each registry entry carries `touches` (the markets it bears on). The summary starts with **ALERTS**: daily series
  with the 28-day YoY at the 95th/5th percentile of its own history and the 91-day on the same side (80th/20th), or a
  28-day YoY sign change in the last 14 days that leaves it at least 2% from zero; weekly series at the 90th/10th on
  the 4-week YoY; level series only where `alert=True` (WEI). The Takeaways use them under rule R93.
- Caveats seen on the first build: India's export and import tonnage stepped up about 60% from Apr 2026 (cause not
  verified: rerouting after the Hormuz closure or a model change); Hormuz transits are a few a day against about 100
  before the 2026 war, so its YoY is pinned near -100%.

## Provisional customs trade

The two windows cover days 1–10 and 1–20. They overlap. Each panel compares its growth rate with the
previous month's release at the same cutoff. Changes use percentage points. A missing pair stays blank.
New fields in `alt.json` carry only paired comparisons, period dates, publication clocks and source links.
The four existing Korean trade levels and the A69 study keep their original definitions.

- **Korea** uses the [KCS press board](https://www.customs.go.kr/kcs/na/ntt/selectNttList.do?mi=2891&bbsId=1362)
  and each release's own working days, including half-days. Divide the two USD export amounts by their
  respective workday counts before computing YoY. The base in today's release can revise the earlier flash.
  Check the result against the stated daily growth. In the same post's HWPX annex take the **export** YoY
  columns for semiconductors, China and the US. These are nominal cumulative changes. The product and
  destinations overlap. The [KCS print for 1–20 November](https://www.customs.go.kr/common/nttFileDownload.do?fileKey=fa00a25831d63c24e0802fc340a638b6)
  illustrates the units and column order. A missing attachment leaves independently verified daily growth available.
- **Japan** uses the [MOF provisional archive](https://www.customs.go.jp/toukei/shinbun/happyou.htm).
  Check [上旬](https://www.customs.go.jp/toukei/shinbun/trade-st/2026/2026111.xml) and
  [上中旬](https://www.customs.go.jp/toukei/shinbun/trade-st/2026/2026112.xml) against their own observation
  windows and release dates. Verify both growth rates against the current and revised prior-year values
  and reconcile both balances within one [million yen](https://www.customs.go.jp/toukei/shinbun/junbun_kako.pdf).
  The net balance and its change use JPY billions.

KCS readings expire on the first weekday after next month's matching cutoff at 09:00 KST. This can
flag early over a local holiday. Japan follows the [release calendar](https://www.customs.go.jp/toukei/calendar/calend.htm)
at 08:50 JST. A missing calendar expires a print conservatively ten days after the next cutoff.
The tab, desk pack A, bundle 2g and Desk Health check the release clock separately from the age of the build.
Expiry withholds values and raises a warning. The next regular job checks for the new bulletin.

On a host with access to the two public Customs sites, run `python -m research.c17.customs_check`.
It checks both windows and the original Korean feeds, prints dates and coverage only, and exits nonzero
on a missing or expired comparison or unavailable Japanese calendar. Offline checks use synthetic HTML, HWPX
and XML in `tests/test_c17_customs.py`, the embedded pack in `scripts/bundle/test_c17_idea9.py`
and the expiry tests in `tests/c17_customs.test.cjs`.

## When a publisher does not answer

The line keeps its last published value with its own date and says "kept: publisher did not answer this run"; it goes
STALE by its own lag like any other. The id is still listed under "failed". Flash releases are never kept. Taiwan
export orders also hold a saved copy of the official file (`altdata/sources/moea_orders_seed.csv`), because MOEA
refuses GitHub's addresses. After each release (about the 20th; the file updates a day or two later) save the file again
from a machine that MOEA answers: `curl -o altdata/sources/moea_orders_seed.csv https://service.moea.gov.tw/EE520/opendata/b.csv`.

## Candidates (free unless marked; each to be checked before it is added)

| Series | Why | Source and access |
|---|---|---|
| Chicago Fed CARTS (advance retail sales) | weekly nowcast of retail sales ex autos | Chicago Fed site, free |
| Box office (US daily) | discretionary leisure spending | Box Office Mojo pages |
| OpenTable seated diners | restaurant demand | public page; not confirmed it still updates |
| Redbook same-store sales | weekly US retail | **paid** (Redbook Research); headline only in press |
| STR hotel occupancy | travel demand | **paid** (CostarSTR); headline only in weekly releases |
| MBA mortgage applications | housing demand | **paid** detail; headline in press |

## A69 · reading the evidence

Use the economy selector to filter current alerts and series. The collapsible table is a fixed historical study as of 16 December 2026.
Only aggregates are stored here. It does not refresh with the live panels. Dates refer to the activity period. Click a cell for the input and n.
An absent winner stays hidden until its source is available in the registry.

Each cell maximises absolute Pearson correlation over matched inputs and shifts from −3 to +3 months, while keeping the sign.
Positive k means the alternative period ends k months before the official period. It says nothing about the actual release calendar.
Monthly means or rolling three-month means are compared year over year. Signed indexes and unemployment use changes in points.
Comparisons affected by March 2020 to March 2022 in either period are excluded. The minimum is 12 paired periods.
US air, fuel, wage, vacancy and price detail appears separately. The largest values are selection-biased.

The independent check uses day 21 or the named trade cutoff. An expanding regression predicts the corresponding official YoY
before release, against last print and AR(1), with a holdout from 2024. Revised histories and estimated publication dates
prevent a genuine vintage replay. No market rule met the 5% gate. Thresholds and R93 are unchanged.
