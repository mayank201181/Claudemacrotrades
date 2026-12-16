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
| FPI into Indian equity and debt (General, VRR, FAR) | NSDL `Reports/Latest.aspx`, `Reports/Archive.aspx` (one postback = one month) | daily (reporting date = trade date + 1) | USD mn as NSDL converts | yes, needs a browser-like User-Agent; archive month summaries ("Total for ...") are skipped |
| Japan: non-residents in Japanese stocks and long bonds; residents in foreign stocks and long bonds | MOF `itn_transactions_in_securities/week.csv` | weekly, Thursday | 100m JPY | yes |
| FX for USD conversion | Yahoo, completed 17:00 New York closes (hourly bar 16:00-17:00 NY; before the ~730-day hourly history, the next day's open) for KRW=X, TWD=X, JPY=X, INR=X, HKD=X, VND=X, PHP=X; the unfinished session is never used | daily | local per USD | yes |

Not covered: Korea residents' overseas stock and bond buying (SEIBro). The KSD API
`apis.data.go.kr/1160100/GetDrForeSecuSettInfoService_V2/getForeSecuSettInfo_V2` answers from overseas but needs a
data.go.kr service key; its fields are not yet checked. China northbound: HKEX stopped publishing daily net buying in
Aug 2024. Thailand: SET's investor-type data is a paid API product. Indonesia (IDX) and Malaysia (Bursa) answer GitHub's
runners and our cloud with a Cloudflare challenge (403), checked 16 Dec with `asiaflows/probe.py` (manual dispatch of
the workflow on a feature branch).

**Gaps in a series:** each series is put on its publisher's session calendar (`align`); a missing session makes every
rolling sum, percentile and YTD that spans it n/a, and the panel says how many are missing.

**Code:** `asiaflows/sources.py` (fetchers and parsers), `asiaflows/build.py` (carry, backfill, USD conversion,
statistics), job `.github/workflows/asiaflows.yml` (four runs a day), branch `asiaflows-data` (`asiaflows.json` for
the site, `asiaflows_state.json` = raw rows carried between runs, `asiaflows_summary.txt` one line per flow),
`site/asiaflows.js`, desk health `asiaflows_tab`. Tests `tests/test_asiaflows.py`.

**History:** Korea, Hong Kong and Vietnam from 2 Jan 2019, fetched whole every run; Taiwan and India from 2 Jan 2024, Taiwan filled over the first runs (70 days a run); MOF weekly since
2005. Percentiles rank the rolling sum (20 days / 4 weeks, 60 days / 13 weeks) against every same-length window
in that history.

**Freshness:** each series is compared with the latest print its publisher should have made by now: Korea after
19:30 SGT (Nextrade's after-market ends 19:00 SGT), Taiwan after 16:30 SGT, Hong Kong southbound after 17:30 SGT (HK
and Shanghai both open), Vietnam after 17:00 SGT, the Philippines through the last session up to the latest Friday after 19:00 SGT (weekly
posting), each on an exchange session (python-holidays calendars plus days the
source shows closed); today's row is never taken before that time. NSDL after
21:00 SGT on an XNSE session, MOF on Thursday 09:00 SGT for the week ending the Saturday before. A series behind that
shows "BEHIND by n sessions" (no grace period); the file is stale when the job has not run for 12 hours.

**Reading:** positive = net buying. fx_sign +1 = inflow for the local currency, -1 = outflow (Japanese residents buying
abroad), 0 = domestic investors (not an FX flow). Each row also shows the currency's move over the same window and
whether it agreed with the flow. Descriptive only: no flow here has been tested as a trading signal.
