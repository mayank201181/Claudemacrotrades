# Asia flows tab

Built 16 Dec 2026 on the owner's ask, after the ChatGPT-built SEIBro flows dashboard stopped refreshing.

**Why the SEIBro dashboard stopped:** since about Nov 2026 SEIBro (seibro.or.kr, Korea Securities Depository) serves a
"SERVICE NOTICE: Access Restrictions for Overseas IP Addresses" page to every non-Korean IP. Any server outside Korea
(Cloudflare, GitHub, our cloud) gets it. Do not route around the block with Korean proxies.

| Flow | Source | Frequency | Units at source | Reaches from overseas |
|---|---|---|---|---|
| Foreigners / retail / institutions in KOSPI, foreigners in KOSDAQ | KRX + Nextrade (NXT, since 4 Mar 2025) via Naver (`stock.naver.com/api/domestic/market/trend/daily?tradeType={KRX,NXT}&marketType=`, 200 days a page, history to ~2005); foreigners = codes 9000+9001, individuals 8000, institutions 1000-7000 (other corporations 7100 excluded) | daily, after 15:30 KST | KRW | yes, keyless; whole history each run (since 2019) |
| Foreigners on the TWSE (incl. foreign dealers) | TWSE `rwd/en/fund/BFI82U?type=day` | daily | TWD | yes; firewall blocks weekend dates and fast request rates (one request per 4 s) |
| Hong Kong: mainland buying via Stock Connect southbound (Shanghai + Shenzhen) | Eastmoney `datacenter-web.eastmoney.com/api/data/v1/get?reportName=RPT_MUTUAL_DEAL_HISTORY` (MUTUAL_TYPE 002, 004), equal to HKEX's own daily statistics (HKEX keeps only ~6 months of `data_tab_daily_YYYYMMDDe.js`) | daily, same evening | HKD mn | yes, keyless; whole history each run (since 2019) |
| Vietnam: foreigners on HOSE (VNINDEX) | VNDirect `api-finfo.vndirect.com.vn/v4/foreigns?q=code:VNINDEX` (equals CafeF's daily foreign report) | daily | VND | yes, keyless; whole history each run (since 2019) |
| Philippines: foreigners on the PSE (net foreign buying) | PSE weekly report page 1, "Daily Foreign Transactions" (`documents.pse.com.ph/wp-content/uploads/sites/15/{yyyy}/{mm}/page01_PSEWeeklyReport{yyyy}_wk{ww}.pdf`, month of that week's Friday; read with pypdf) | daily rows, posted each Friday ~16:00-18:30 SGT | PHP thousand | yes; history from 2023 W01 (80 PDFs a run) |
| FPI into Indian equity and debt (General, VRR, FAR) | NSDL `Reports/Latest.aspx`, `Reports/Archive.aspx` (one postback = one month) | daily, shown by trading day (NSDL's report date is the next session) | USD mn as NSDL converts | yes, needs a browser-like User-Agent; archive month summaries ("Total for ...") are skipped |
| Korea: residents buying US stocks and US-listed ETFs (`ksd`), positive = buying abroad = outflow from KRW | Korea Securities Depository (SEIBro) settlements, the 50 most-traded US names, reprinted by Gorapick (`grpick.com/whales/korean-retail`, one page a run, two when a day is missing); monthly check from the Bank of Korea balance of payments (ECOS table 301Y013, item BOPF21142000: households and non-financial firms buying foreign equity) | daily by settlement date, one weekday after the US trade; BoK monthly, about 6 weeks later | USD mn | yes, both keyless |
| Japan: non-residents in Japanese stocks and long bonds; residents in foreign stocks and long bonds | MOF `itn_transactions_in_securities/week.csv` | weekly, Thursday | 100m JPY | yes |
| FX for USD conversion | Yahoo, completed 17:00 New York closes (hourly bar 16:00-17:00 NY; before the ~730-day hourly history, the next day's open) for KRW=X, TWD=X, JPY=X, INR=X, HKD=X, VND=X, PHP=X; the unfinished session is never used | daily | local per USD | yes |

**Korean buying of US stocks (added 26 Dec 2026 on the owner's ask).** `asiaflows/ksd_us_seed.csv` holds 2026 to 25 Dec:
`total` = KSD's net for all US stocks (1 Jan to 16 Nov, from the owner's own dashboard before SEIBro closed to it),
`top50` = the 50 most-traded names, `closed` = the weekday after a US market holiday (nothing traded, so nothing
settles), `month` = 26 Nov, which the page omits, set so that November adds to KSD's published 5,550.21m. The job adds
new days as `top50`. The page's month list leaves out settlement dates that are US holidays; the newest day is
printed apart, so such a day is read while it is the latest. Missed, it is a gap and the sums over it are withheld.
While a day is incomplete (also the day after a US holiday, when nothing settles) the page shows no days at all. The
job then asks once more for the month of the oldest missing day (`?date=`, a US trade date), and reports the line as
behind only if that day stays missing after noon.
How good the 50 names are, against the totals on 190 days from 5 Jan to 16 Nov 2026: correlation 0.98 a day, 0.95 over
5 days, 0.94 over 20 and 0.93 over 60; same sign 93%, 89%, 86% and 94%; average miss $0.07bn, $0.2bn, $0.6bn and $1.1bn, worst
20-day miss $2.3bn. So direction and timing, less so size. The line is all accounts settling through KSD, mostly
individuals; it leaves out bonds and other countries, and dollars already held need no new KRW sale.
Due by 12:00 SGT the day after settlement, any day of the week: our estimate, KSD states no time for this page.
The Bank of Korea sentence ranks the newest month against every month since January 2007 and failing to refresh it
does not touch the flow line.

Not covered: Korean buying of foreign bonds and of stocks outside the US (SEIBro). The KSD API
`apis.data.go.kr/1160100/GetDrForeSecuSettInfoService_V2/getForeSecuSettInfo_V2` answers from overseas but needs a
data.go.kr service key; its fields are not yet checked. China northbound: HKEX stopped publishing daily net buying in
Aug 2024. Thailand: SET's investor-type data is a paid API product. Indonesia (IDX) and Malaysia (Bursa) answer GitHub's
runners and our cloud with a Cloudflare challenge (403), checked 16 Dec with `asiaflows/probe.py` (manual dispatch of
the workflow on a feature branch).

**Gaps in a series:** each series is put on its publisher's session calendar (`align`); a missing session makes every
rolling sum, percentile and YTD that spans it n/a, and the panel says how many are missing.
For TWSE a no-record response on an expected trading day remains overdue until a later print establishes
the gap inside the reported range. Missing dealers, mismatched dates and unknown response codes are errors.
During historical backfill, the first session or Saturday of each comparison year must be present before
showing YTD. NSDL files a session's confirmed trades in its report of the next session ("on and up to the previous
trading day(s)", note on Latest.aspx). The carry keeps its report dates; `context.trade_day` moves each report to the
NSE session before it for the panel, the splits and the freshness clock. A press figure "for 21 December" is therefore
our row of 18 December, and YTD differs from NSDL's calendar-year total by the report at each end of the year.

**Code:** `asiaflows/sources.py` (fetchers and parsers), `asiaflows/build.py` (carry, backfill, USD conversion,
statistics), job `.github/workflows/asiaflows.yml` (four runs a day), branch `asiaflows-data` (`asiaflows.json` for
the site, `asiaflows_state.json` = raw rows carried between runs, `asiaflows_summary.txt` one line per flow),
`site/asiaflows.js`, desk health `asiaflows_tab`. Tests `tests/test_asiaflows.py`.

The public carry stores flow data and derived panels only. The legacy `fx` map stays empty. If an FX feed fails,
reuse the previous dated panel only when the underlying rows and closures through its endpoint are unchanged.
Later flows remain unconverted until a successful FX refresh. NSDL already supplies USD amounts.

The builder requires the previous state before refreshing. It retries a failed download after 2 and 4 seconds.
If the carry remains unreadable or lacks the TWSE, Philippines or NSDL history, it exits before writing output.
An explicit `--previous` file is read locally once. Korean investor buckets with a reported zero count as observations.
Absent or null buckets still invalidate the affected total.

**History:** Korea, Hong Kong and Vietnam from 2 Jan 2019, fetched whole every run; Taiwan and India from 2 Jan 2024, Taiwan filled over the first runs (70 days a run); MOF weekly since
2005, including weeks straddling New Year. MOF amounts enter YTD by the Saturday ending each reporting week. Percentiles rank the latest observation and the rolling sums (5 days / 1 week, 20 days / 4 weeks, 60 days / 13 weeks) against every same-length window
in that history.

**Chart sums:** `hist.sums` carries the rolling sums a reader can tick under a chart: 5 and 10 sessions, 3 months (60, the
table's long window), 6 months (120), 1 year (250) and YTD from 1 January; weekly series have 2, 13, 26 and 52 weeks and
YTD. The 20-session (4-week) line stays in `hist.mid`. A missing session breaks a line. Ticked lines share one scale.

**Freshness:** each series is compared with the latest print its publisher should have made by now: Korea after
19:30 SGT (Nextrade's after-market ends 19:00 SGT), Taiwan after 16:30 SGT, Hong Kong southbound after 17:30 SGT (HK
and Shanghai both open), Vietnam after 17:00 SGT, the Philippines through the last session up to the latest Friday after 19:00 SGT (weekly
posting), each on an exchange session (python-holidays calendars plus days the
source shows closed); today's row is never taken before that time. NSDL after
21:00 SGT on an XNSE session, MOF at 09:00 SGT on the fourth business day of the week after (normally Thursday; a New Year or Golden Week with fewer than four has no release and joins the next). A series behind that
shows "BEHIND by n sessions" (no grace period); the file is stale when the job has not run for 12 hours.

**Refresh:** every panel carries `next_print_at`, its publisher's next cutoff. Desk health (every 30 minutes) re-runs the
job once one has passed since the last build, and every two hours while a source is late, at most 10 runs a Singapore
day. The four schedules in `asiaflows.yml` are the back-up: GitHub starts them hours late or skips them. Until the new
run lands, the tab keeps the last dated numbers (turnover ratios and dated comparisons included) and marks them "new
print due"; before 22 Dec 2026 it replaced them with "unavailable".

**Reading** Positive means net buying. A positive foreign purchase is an inflow and a positive Japanese resident
purchase abroad is an outflow. Korean investors in KOSPI have no FX comparison. USD/local FX changes use the last
completed NY observation at or before each endpoint of the middle flow window, up to five calendar days earlier.
Rows give the actual dates and omit directional agreement for missing or flat flows or flat FX. These comparisons
describe historical transactions. No predictive relationship has been established.

## Dated comparisons beside cash flows

The tab, desk pack and bundle 2g use the same optional `series[].context` rows. Each row shows the latest
eligible observation and its change from one calendar week earlier, moving the comparison back to the
preceding eligible session for a holiday. Both dates appear. A missing print on either date suppresses
both numbers. Genuine zeros remain visible. A rate spread requires both fixings on each effective date.

| Row | Definition | Publication cutoff |
|---|---|---|
| Taiwan | [TAIFEX](https://www.taifex.com.tw/enl/eng3/futContractsDate) standard TAIEX futures (TX), foreign and Mainland investors. Long open contracts less short, checked against reported net open interest. Excludes trades, options and smaller contracts. Expiry can change the position. | 15:00 Taipei, XTAI plus known weather closures. See [TAIFEX circular 1100201981 §2(6)](https://activity.taifex.com.tw/file/taifex/event/cht/newrule2021q4/file/%E5%8F%B0%E6%9C%9F%E4%BA%A4%E5%AD%97%E7%AC%AC1100201981%E5%87%BD-%E4%BA%A4%E6%98%93%E9%9D%A2%E6%B3%95%E8%A6%8F.pdf). TWSE cash keeps its own cutoff. |
| India | [NSDL](https://www.fpi.nsdl.co.in/web/Reports/Latest.aspx) net USD mn by trading day, the NSE session before the [custodian report](https://www.fpi.nsdl.co.in/web/Reports/FIINote.htm). Stock Exchange and Primary market & others sum to equity within rounding. The latter includes off-exchange activity. General Limit, Fully Accessible Route (FAR) and Voluntary Retention Route (VRR) remain separate. | 21:00 SGT on the next XNSE session. A split requires a fresh report, all components and the matching parent total. |
| Hong Kong | [HKMA closing Aggregate Balance](https://apidocs.hkma.gov.hk/documentation/market-data-and-statistics/daily-monetary-statistics/daily-figures-interbank-liquidity/) in HKD mn divided by 1,000 for HKD bn. Uses the actual close, excludes projections. | [19:00 HKT](https://www.hkma.gov.hk/eng/data-publications-and-research/data-and-statistics/daily-monetary-statistics/), XHKG alone. Southbound also requires Shanghai to be open. |
| Hong Kong funding | HKAB 1M HIBOR from HKMA less [NY Fed](https://www.newyorkfed.org/markets/reference-rates/additional-information-about-reference-rates) overnight SOFR and, separately, its trailing 30-day compounded average. Annual percentage-point difference × 100 gives bp. Neither series uses forward Term SOFR. | Joint XHKG and XSIF dates. Overnight SOFR prints at 08:00 New York the next US repo business day. The 30-day average prints at 08:00 on its effective date. Includes DST and the [Good Friday 2026 exception](https://www.newyorkfed.org/markets/opolicy/operating_policy_260312a). |

**NSDL debt correction.** The previous prefix match treated the mutual-fund route “Debt schemes” as a
bond category. It added the whole funds subtotal to direct debt. In a check against the [monthly
report](https://www.fpi.nsdl.co.in/Reports/Monthly.aspx) through 18 Dec 2026, all 14 reported equity
totals matched the earlier carry and all 14 direct debt totals differed. The parser now checks exact
category names, gross and net amounts, the conversion where supplied, and modern tables against their
grand total. No field was renamed. Rows without the `nsdl_v2` parser marker remain in the carry pending
recheck. They contribute no debt observations or ranks, and rolling sums and YTD spanning them are
unavailable. The normal monthly and Latest refresh runs first, followed by up to four older months per
run, newest first. If a refreshed archive omits an earlier report, that date stays excluded and
`nsdl_recheck` records the attempt so other months get a turn. Only aggregate flows and these
verification markers persist between runs.

Each context entry has `expected`, `compared_to`, `available_at` and `expires_at` from its own publication
calendar. The timestamps are cutoff estimates in SGT with UTC offset. Only `current` entries carry
`metrics` with `value` and `change`. Other statuses are `behind`, `comparison_unavailable`, `blocked`
and `unavailable`. The pack withholds numbers once the next release is due or the file is 12 hours
old; the tab keeps them under a STALE line with their date. A failed international source leaves the other publishers and cash calculations independent.
The carry excludes individual NSDL legs, futures history and benchmark fixings.

**UNFINISHED — Korea.** [KRX market statistics](https://data.krx.co.kr/contents/MDC/EASY/main/MDCEASY012.jsp)
give market-wide open interest and [investor data](https://data.krx.co.kr/contents/MDC/DATA/datasale/index.cmd?prodType=FF&viewNm=dataProdList)
give trading. No anonymous KRX, [FSC](https://www.data.go.kr/en/data/15094802/openapi.do) or KOFIA feed
for foreign KOSPI 200 net **open** contracts was verified. The [KRX API](https://openapi.krx.co.kr/contents/OPP/INFO/OPPINFO003.jsp)
requires approval. Accumulating daily purchases would miss the starting positions and expiries.

Public publisher extracts were replayed on 19 Dec 2026. Direct connections from the research shell
were blocked by its gateway, which does not establish a publisher IP refusal. Reachability of the new
endpoints from the scheduled runner remains unverified. A refusal suppresses the affected observations.
For a read-only check, `python -m research.c17.check_asia_context` prints dates and coverage only.
It uses the current NSDL month, so a prior-month weekly anchor can be unavailable early in a month.
The production job uses both months. Run the offline checks from the repo root.

```sh
python -m pytest -q tests/test_asiaflows*.py scripts/bundle/test_c17_idea8.py
node research/c17/asia_context.cjs
```
