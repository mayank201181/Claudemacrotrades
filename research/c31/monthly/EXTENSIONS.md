# Daily history before the public state

The tab uses its own state throughout. The research panel adds these earlier observations **only before the
state begins**. All are public transcriptions of exchange or depository figures. Their coverage, categories
and rounding are checkable. None provides historical first-release timestamps. A state or exchange record
takes priority wherever both exist.

| Market and line | Earlier trading dates | Reports | Unit passed to the existing converter |
|---|---|---:|---|
| KOSPI foreign | 3 Jan 2005 – 28 Dec 2018 | 3,463 | KRW 100 mn |
| KOSDAQ foreign | 3 Jan 2005 – 28 Dec 2018 | 3,463 | KRW 100 mn |
| KOSPI individuals | 23 Mar 2009 – 28 Dec 2018 | 2,419 | KRW 100 mn |
| KOSPI institutions | 23 Mar 2009 – 28 Dec 2018 | 2,419 | KRW 100 mn |
| TWSE foreign | 3 May 2004 – 29 Dec 2023 | 4,851 | TWD |
| India FPI equity | 31 Dec 2009 – 28 Dec 2023 | 3,373 | USD mn |
| India FPI debt | 1 Apr 2021 – 28 Dec 2023 | 666 | USD mn |

A positive observation is net buying. Use the session date as the Korean and Taiwan publication day.
For India use the printed report day and label trades with the previous NSE session, as in the tab.
The first Indian equity report is dated 4 Jan 2010 and the first debt report 5 Apr 2021.
Each is one observation even when the custodian batch covers multiple sessions.

## Audit trail

- [Source receipts](extension_receipts.csv) give URLs with exact revisions, UTC retrieval times and hashes.
  [Monthly receipts](receipts.csv) identify the public state, the NSDL-layout file and all comparison months.
  The loaders read the required flow fields, ignoring any co-packaged prices.
- [Overlap checks](extension_overlap.csv) show dates, counts, maximum absolute differences, allowed rounding
  and any exceptions. [Monthly checks](extension_checks.csv) compare all earlier Taiwan and India observations
  with the published monthly totals in local currency. The earlier India comparison uses **report** month.
- [Calendar exceptions](extension_calendar.csv) compare trade labels with the same exchange calendars as the
  state, using `holidays` 0.110. The 80 equity and 11 debt sessions without distinct Indian reports remain gaps.
  For Taiwan the date column of TWSE FMTQIK adjudicates every disagreement with XTAI, including make-up
  Saturdays and exceptional closures. On all 54 affected months the full official date list equals the
  mirror's date list. Of the 87 disputed days, 63 were closed and 24 were open. No return or price level enters
  the check. The KRX dates match XKRX throughout the prefix.

### Korea

The [KRX archive reader](https://github.com/yongsoo-choi0214/stock-dashboard/blob/a2c29e9d7eed957bf306522eb2fd70be3fe2a5ed/src/etl/krx.py)
relays trading value by investor. Require both boards and a zero sum across personal, institutional, foreign and
other corporate investors on every date. Convert signed KRW to KRW 100 mn. Both boards' foreign flows agree to
the won with a [second KRX mirror](https://github.com/jungrlee/krw-fx-monitor/blob/062b41ce90fd8f55dcdd0cb25a618484d591b5b9/data/cache_krx_foreign_daily.csv)
throughout the added interval. The mirrors can share upstream data.

The archive shows zero other-corporate flow on both boards before 23 Mar 2009. Domestic attribution may differ
before that date, so the two domestic extensions start there. Foreign histories can still use the earlier
independently corroborated data. On 1,515 overlapping sessions from 2 Jan 2019 through 28 Feb 2025, allow up to
KRW 1 mn for each rounded Naver investor code, two foreign codes, one personal and eight institutional.
All comparisons pass. From 4 Mar 2025 the state combines KRX with NXT, ending the like-for-like comparison.

### Taiwan

Three sources follow the same published foreign investor definition across the January 2018 reporting change.

| Period | Source | Maximum daily rounding in TWD |
|---|---|---:|
| May 2004 – Dec 2012 | [TW-old, FinMind relay of TWSE](https://github.com/raylia529/market-indicators-dashboard/blob/63f6b4c22d712d1af98315a0429ba73b6bccfee9/README.md), million TWD to three decimals | 500 |
| Jan 2013 – Dec 2017 | [TW-ex](https://github.com/TrieKai/ptt-indicator/blob/b95660b0f605da3e6a7699ab9425b48ce1956269/data/foreign_inst.csv), single published category | 0 |
| Jan 2018 – Dec 2023 | [TW-all](https://github.com/wayne1204/tw-stock-flow/blob/4fe94cd6772549a3c2ba57e799194cde35656c2a/pipeline/fetch_data.py#L432-L485), sum of investors and foreign dealers to 0.01 of TWD 100 mn | 500,000 |

All 236 sums agree with TWSE BFI82U within the sum of daily rounding bounds. The day lists match across
the three sources over their overlaps. After the split TW-old and TW-ex exclude foreign dealers, so neither
is used for 2018–23. TW-ex exactly equals the state's foreign total less dealers over all 722 common days.
The rounded TW-all archive matches the combined state within TWD 500,000 on 709 of 710 overlapping dates.
On 20 Nov 2026 it differs by TWD 97,543,572. The [direct TWSE report](https://www.twse.com.tw/rwd/en/fund/BFI82U?type=day&dayDate=20261120&response=json)
confirms the state exactly, as does the November monthly sum. The state prevails throughout the overlap.
Seven further direct daily checks cover the source transitions, 30–31 Dec 2020 when the unused dealer-excluded
series disagreed with the published sums, and the last extension session. All agree within the listed rounding.
The month checks cannot rule out offsetting daily errors.

### India

- **Equity.** Use both stock exchange and primary/other net USD amounts in NSDL-layout for 2010–16.
  Reconcile purchases less sales in INR for each route separately. The source's debt and hybrid columns
  are excluded. The [later NSDL mirror](https://github.com/thandav27/nse-fpi-flows/blob/72e28aa442299065619806dbea36d77ab714c274/README.md)
  supplies total equity from 2017. All 2,176 common USD amounts match the older transcription.
- **Debt.** The [NSDL/CDSL archive](https://github.com/vrushank15/FII_Dashboard/blob/5d1adf8604680352d82f16519583008a1dcbae75/README.md)
  covers direct debt from 5 Apr 2021. Use subtotals for general debt and VRR. FAR is separately nonzero only
  from 2 Sep 2024. Exclude mutual funds, AIFs and hybrid instruments. Check gross identities, each report's
  USD conversion and the archive's equity against the separate equity series. Both the equity and direct debt
  USD amounts agree exactly with all 718 state reports.
- **Rounding.** Before 2017 allow 0.5 crore per report and per published month for the old equity transcription.
  From 2017 allow 0.005 crore per daily route subtotal and 0.5 crore per monthly route subtotal. There are two
  applicable debt routes in the prefix. All 168 equity and 33 debt checks pass.

## Rebuild

With the [monthly prerequisites](README.md#rebuild) and PyArrow (tested with 27.0.0), run
`python -m research.c31.monthly.extensions --verify` from the repository root. Add `--offline` for a cached replay.
The script also builds and verifies the monthly files. It writes `extensions.csv` and the four audit tables to the
external monthly work directory. Only the audit tables accompany this study.
