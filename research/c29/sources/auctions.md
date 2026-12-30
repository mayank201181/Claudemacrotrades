# Government supply, settlement and issuer repurchases

**The amount available at issue can differ substantially from the advance plan.** Three Canadian bill offerings on 29 December 2026 rose from CAD 17.25bn in the 15 December archive to CAD 23bn in the 22 December archive. The auction and settlement dates were unchanged. The register records the earlier calendar and later amount separately.

## Inventory

[Main register](auctions.csv) covers 81,081 stages from 2000 through 27 February 2027. Each row is an economic date, usually a single security. A placement and its funding can share the same amount. Counting them twice overstates supply. [The manifest](auctions_sources.csv) pins public sources by URL and SHA-256 digest.

| Currency | Auction dates by issue in window | Settlement dates by issue | Other forward stages | Total |
|---|---:|---:|---:|---:|
| USD | 77 | 76 | 9 issuer buybacks and 9 settlements | 171 |
| JPY | 30 | 17 | 0 | 47 |
| CHF | 29 | 27 | 0 | 56 |
| CAD | 3 | 3 | 0 | 6 |
| NZD | 4 | 4 | 1 internal maturity | 9 |
| GBP | 0 | 3 | 0 | 3 |
| **Total** | **143** | **130** | **19** | **292** |

Exactly 100 of the 292 forward stages have an amount. The remaining 192 have a public calendar date only. All 292 have advance date evidence. Some settlements fall outside the window. The first and last available releases differ across countries. A zero above only describes this register.

- [Revisions and disputes](auctions_revisions.csv) preserves 270 additional historical rows. Nineteen US plans lack a matching active slot. Japan's 10 January 2023 T-bill #1131 calendar row was replaced. Australia has 249 settlement conflicts. One Korean auction in the secondary file is dated Saturday 21 March 2026. These rows have zero sign and no assumed substitute day.
- [Japanese government loans](auctions_loans.csv) adds 631 special-account borrowing records, including 30 forward dates, all without a directional sign. These loans have no marketable JGB settlement.
- [Cash-flow register](official.md) covers coupons, principal and FX hypotheses. The common study links them to the corresponding bond-market hypotheses. Central bank outright asset purchases, sales and index duration events are collected separately.

## Public timing and measurement

`known_date` bounds when the date was public. `exact` is a dated release, `by` an upper bound and `unknown` a missing release. Of 81,081 stages, 38,674 have a verified date before the event, 71 have the same public and economic day, and 42,336 lack a verified calendar release. These are inventory counts before market coverage, overlapping dates and any reaction tests. An unknown auction release can still have an observable funding date by auction day.

`amount` is face in currency units. Blanks mean unavailable. Keep offer, programme maximum, forecast, awarded principal, internal transfers and zero take-up distinct. `amount_known` for an award may be the auction date or a conservative later bound at settlement. An eventual amount cannot select an earlier observation. `scale_basis` is `none` when no valid sizing input is established. Neither accrued interest nor issue-price adjustments are modeled. `proxy_share` is original foreign participation where evidenced. On Canadian auction rows the proxy's public bound comes later, at issue. The stock and payment caveats in [official.md](official.md) apply.

The directional hypothesis is −1 for supply pressure on bond prices and +1 for issuer repurchases. Zero covers no allocation, internal transfers, identifiable RBA counterparty legs, retentions and other disputed direction. `market` uses stated original tenor when available. For the AOFM, EFV, NZDM and most supplemental issues, use residual maturity rounded to the nearest year or a short bill tenor within 14 days. Fractional-year instruments and residual nonstandard bills retain finer labels. Official amount and instrument terms are preserved separately from market matching.

## US Treasury

[Collector](auctions.py) identifies 7,941 auction stages, 7,865 issue stages and 250 pairs of issuer buybacks and settlements. The Treasury investor-class files provide CUSIP, issue, maturity and awarded par. A [FiscalData mirror](https://raw.githubusercontent.com/SecondOrderEdge/duration-monitor/69eced74b30612f2cacc682e1a6cfbeedf99299c/data/processed/auctions.parquet) supplies 6,275 auction dates from 1 April 2008 through 22 October 2026. Dated Treasury auction snapshots (`auc_*`) cover late 2026. Join by CUSIP and issue date and validate maturity. Reopenings use the offered bill term. Earlier [secondary dates](https://raw.githubusercontent.com/tonyinme/treasury-rates/0750a3c55c53822a4eda57dd9e1ce3d146539d34/data/treasury_auction_history_cache.json) attach only on unique tenor and settlement matches, within six calendar days for regular bills and sixteen for coupons. Standalone early bill dates remain separate.

The 108 quarterly refunding statements supply 227 matched refunding sales through 2020 Q1. From 2020 Q2, Treasury's full quarterly schedules support the earliest matched tenor, auction and issue dates. [November 2026 refunding](https://home.treasury.gov/news/press-releases/sb0678) and the [quarterly calendar](https://home.treasury.gov/system/files/221/TentativeAuctionScheduleQ42026.xml) give anticipated supply sizes for the quarter through January. February dates carry no extrapolated amount. An estimate remains conditional until the auction result.

For [Treasury repurchases](https://home.treasury.gov/system/files/221/Tentative-Buyback-ScheduleQ42026.xml), compare the earlier cap with the reported operation. Seven later caps differ, with the [August revision](https://home.treasury.gov/news/press-releases/sb0607) preserved and the final maximum dated conservatively on the operation. A 24 July 2024 buyback accepted zero. That settlement stays in the register with sign zero.

## Japan

The combined MOF register contains 3,875 auction stages and 3,861 settlement stages, including [liquidity enhancement](https://www.mof.go.jp/english/policy/jgbs/auction/past_auction_results/e-ryudousei_historical_data.xls). This collector also records 45 indexed JGB issuer buybacks and their settlements. It reads 50 monthly calendars from January 2023, 689 written notices, late-2026 results and dated newsletter calendars. Where a bulletin names the same tenor and date earlier, use that upper bound for the auction. The issue date requires a separate source.

- [January](https://www.mof.go.jp/english/policy/jgbs/auction/calendar/2701e.htm) and [February](https://www.mof.go.jp/english/policy/jgbs/auction/calendar/2702e.htm) 2027 calendars are dated 7 October and 16 December. For pending JGB supply use the [MOF settlement rule, p 66](https://www.mof.go.jp/english/policy/jgbs/publication/debt_management_report/2025/esaimu2025-2-2.pdf) of next working day, with two-year bonds issued on the first working day of the following month. Unannounced T-bill settlement days remain blank.
- The [25 December revised plan](https://www.mof.go.jp/english/policy/jgbs/debt_management/plan/secondcalendar261225.pdf) gives the expected tenor amounts. For two-year supply, ten issues at JPY 2.8tn through January settlement leave two issues at JPY 2.6tn each within the JPY 33.2tn plan. [Indexed](https://www.mof.go.jp/english/policy/jgbs/topics/press_release/20261224-01e.htm) and [liquidity enhancement](https://www.mof.go.jp/english/policy/jgbs/topics/press_release/20261224-02e.htm) offers have separate 24 December releases. The indexed debt notice also lists approximately JPY 15bn of January repurchases and no February operation. Its January auction day is unspecified, so the amount stays at month level.
- [Loan parser](auctions_loans.py) reads domestic MOF calendars and notices, preserving yen units in combinations of 10¹², 10⁸ and 10⁴. [January](https://www.mof.go.jp/jgbs/auction/calendar/2701.htm) and [February](https://www.mof.go.jp/jgbs/auction/calendar/2702.htm) list 11 tenders and 10 loan value dates inside the window. Nine existing obligations have dated principal redemptions.

## Other markets

[Additional issuers](official_sov.py) and [supply matching](auctions_extra.py) use public, pinned copies of agency results. Raw workbooks take precedence over overlapping records. Some secondary histories are incomplete or inexact. Conservative calendar bounds and reported date conflicts stay visible.

| Source | Treatment and limits |
|---|---|
| UK DMO | `nx_19` D21A supplies 1,243 gilt auction dates by line, including reported post-auction options. `nx_17` D21E groups signed issuance by date, title and operation. Match outright tender and aggregate funding within GBP 110,000, normalized gilt name and seven calendar days. Quarterly tender or syndication matches allow 14 days. In total 1,252 D21E stages have a matched prior public date. D22D adds 3,789 bill offers and 3,789 settlements. Three 24 December tenders settle 29 December. |
| German Finance Agency | `nx_47` separates 2,169 auctions, 27 syndications and 144 issuer holding adjustments. `nx_46` supports 121 matched first-issue dates. The current register favours outstanding longer bonds. No imputed T+2 dates for other issues. Two foreign-currency issues report EUR equivalents only. |
| France, Italy, Spain | `nx_58` supplies reported auction and settlement fields. Keep Italian supplementary tranches separately, linked to the parent auction. Eighteen French and Spanish duplicate groups have unresolved amounts and one date per stage. `nx_24` adds 42 AFT syndication or exchange settlements. Month-only repurchase totals are insufficient to identify a trading day. |
| EU, ESM and EFSF | These are supranational comparators. Where Qlik includes mutually exclusive vintages, `nx_21` EU results separate competitive supply from a later noncompetitive settlement. The 20 October 2025 EU000A3K4DW8 competitive and supplemental amounts are EUR 1,798m and EUR 300m. The combined EUR 2,098m is excluded from the sum. `nx_60` adds ESM/EFSF price dates for outstanding bonds and cannot represent all historical issues. |
| Australia | AOFM `nx_32` through `nx_34` and buybacks `nx_10` and `nx_11` cover nominal, indexed and short paper. Dedicated syndication sheets override eight conflicting settlements. The other 241 non-business settlements have no assumed replacement. Forty-four syndications have corroborated offshore shares. The 21 February 2012 size differs between workbooks and has no proxy. Nineteen RBA-counterparty repurchases are neutral. |
| Canada | Bank of Canada `nx_12` through `nx_14` supply auction, issue and repurchase rows, including original foreign percentages where available. Sixteen additional first issues are visible only in `nx_57`, unscored. [Earlier offerings](https://raw.githubusercontent.com/sanderdayan1982/mesa-macro-fx/69666f3e0ff1d6b87bac0c2e378c9ab9473de9e4/history/cad/groups/AUC_TBILL_RESULTS.csv) and [revision](https://raw.githubusercontent.com/sanderdayan1982/mesa-macro-fx/19f0a6dabbd25db33ae5827bb5a1dc0cc097cddc/history/cad/groups/AUC_TBILL_RESULTS.csv) show the same three 29 December auctions and 30 December settlements. |
| Switzerland | EFV bonds and discount paper are separate from SNB bills. The public 7 December archive supports the 2027 calendars (`v_nx_38_0`, `v_nx_39_0`, `v_nx_44_0`) and the 29 December 2026 EFV auction. Reconcile day, ISIN and term. Contradictory maturities are blank. The 56 upcoming stages split into 20 EFV and 36 SNB. |
| New Zealand | NZDM `nx_41`, `nx_49` and `nx_50` supply tenders and syndications. Older tender records often lack settlement dates. `nx_42` and `nx_51` show NZD 350m bond tenders on 21 and 28 January and NZD 250m bill tenders on 19 and 26 January. Separately retain 716 internal settlement dates and 399 net maturity entries at zero sign. The 10 February maturity has NZD 144m of internal NIFF balances and NZD 905m in public market awards, tracked separately. |
| Other sources | [Duronos public results](https://raw.githubusercontent.com/Duronos/Bond-Auction-Data/1229547ec0d73613982cdf83a9103bcf3d0d3c5e/results/auctions/korea/korea_recent_auctions_12m.csv) supply 1,113 unique recent auction records across additional markets after removing issuer coverage overlaps. These tenor buckets have unknown first release. Fourteen archived CCTV bulletins date China government sales in Hong Kong. No foreign uptake is inferred. |

## Replay

Use the repository root, Python 3.12 and Poppler `pdftotext` on PATH. The recorded environment had pandas 2.2.3, QuantLib 1.44, openpyxl 3.1.5, xlrd 2.0.1, pyarrow 27.0.0 and Poppler 25.03.0. Offline ledger checks need no raw inputs or parquet engine.

```bash
python -m pytest -q research/c29/sources/official_test.py research/c29/sources/auctions_test.py
```

The two collectors share a flat external cache keyed by the respective source manifests. A full replay checks every digest and then regenerates all seven data files in memory. Set `CACHE` to the directory containing the dated files.

```bash
python research/c29/sources/official.py "$CACHE" --check
python research/c29/sources/auctions.py "$CACHE" --check
```

With `--fetch` either command also attempts to retrieve missing public inputs. Rolling workbooks and pages can change. A changed digest stops the build. Reproducing an earlier retrieval then requires the archived version, while the checked-in event tables remain usable for the study. The four FRED macro observations and their sources are documented in [official.md](official.md). No market responses enter the collectors or the event selection.
