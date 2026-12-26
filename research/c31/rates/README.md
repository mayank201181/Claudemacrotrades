# Ten-year government yields

**Coverage is uneven.** France has one measure throughout the Japan MoF sample. Hong Kong ends in 2023. Taiwan after 2025 has occasional issue trades. The Philippines starts in August 2022. The panel leaves holes open. An unobserved yield response cannot establish that the market absorbed a flow.

## What the checks showed

- **Treat the first French session cautiously.** In [alignment.csv](alignment.csv) TEC10 daily changes correlate more with the prior GFRN10 move (0.554) than with the same date (0.418). Against the separate OAT cash series the corresponding figures are 0.486 and 0.453. The clock conventions and measures differ. These checks cannot establish an exact observation hour. Keep the original TEC10 dates under the [frozen rules](../frozen.md). Avoid reading the first session as a synchronous late Paris close.
- Korea has exact agreement on all 392 shared ECOS observations. In Hong Kong 48 of 49 monthly checks match exactly. Neither result proves an intraday timestamp. Taiwan matches all 12 shared TPEx monthly checkpoints in 2024, while the vendor and the daily TPEx curve have a median absolute difference of 1.5 bp.
- Vietnam’s two vendor archives agree on 1,606 of 1,607 common dates. The later VIRA series differs in level from the vendor by a median absolute 13.1 bp over 95 dates even though their daily changes correlate 0.812. Do not calculate a yield move across that switch.
- [Coverage](coverage.csv) includes 44 actual Taiwan observations across four issues in 2026. No issue reaches 21 observations. PDEx has a 35-day interval from 27 June to 1 August 2025. India has a 32-day interval between vendor and RBI. The [study](../prices.py) breaks changes at every source switch or gap over seven days, with a 0.25 bp floor for the past-only daily scale. A calendar-bounded raw change can still exist when the scale is unavailable.

## Rebuild

Run from the checkout root with the C31 dependencies, including `holidays==0.111`, `openpyxl` and `requests`.

```sh
python -m research.c31.rates --work /workspace/scratch/c31 --verify
python -m research.c31.rates --work /workspace/scratch/c31 --offline --verify
python -m pytest -q research/c31/rates
```

The default call without `--verify` restores the seven outcomes only. The verification call also restores comparison data and checks the two published ledgers byte for byte. Use `--publish` for the initial post-freeze build. The importable call is `research.c31.rates.build(work, offline=False, publish=False, verify=False)`.

- [sources.csv](sources.csv) fixes URL, revision, retrieval timestamp, bytes and SHA-256 for every public input. These are archived copies. Publisher attribution below identifies the underlying source when traceable. No mirror collector runs here. Redirects or hash failures abort. A matching cached capture can substitute if an archive later disappears.
- Files in `WORK/rates/cache` and the local-date daily tables in `WORK/panel` stay outside the checkout. The separate French cash series stays in `WORK/rates`. With the shared C31 writer each CSV is read back, checked and hashed. The French workbook parser adapts C32 `xls_close` at `ac78c7f307e1a3b92c0ea07f194fbfb9f9f507fd`. The C31 market archive reader follows C28.
- [coverage.csv](coverage.csv) lists each uninterrupted source definition, first and last observations, counts, lag and gap diagnostics, winter and summer UTC equivalents and the digest of the whole ticker file. Read across source boundaries for additional gaps. [alignment.csv](alignment.csv) compares paired dates only. The signed change of the first source is compared with changes one paired observation earlier, on the same date and one paired observation later in the second. Exclude changes over more than 7 calendar days for daily series, 10 for weekly, 14 for sparse trades and 40 for monthly. Hide correlations below 30 pairs. `within_10bp` is a descriptive count. Differences between benchmark issues, par yields, transaction averages and fitted curves are possible even with identical dates. Two copies of one series check transcription only.

## Dates and fields

Daily percentage yields become basis points once. A rise means higher yield. Negative French observations survive. `clock` is a conservative ordering convention of 17:00 local time in Asia and 18:00 in Paris. These clocks are estimates for the local measurement day. They do not establish the publication minute. For matching, use `available` by the decision date. This is the dated public vintage for RBI and the named bulletin date for VIRA. Both must follow the reported trade and fall by 25 December 2026. Elsewhere availability is assumed at local day end for a public market mark. The historical captures cannot prove exact first publication or rule out revisions.

Exchange calendars XTAI, XNSE, XHKG, XSTC and XPAR screen vendor bars for common closures. Taiwan and Vietnam use national holidays before their exchange calendar starts. These are proxies for OTC holidays. Published daily curves and positive TPEx trades use their own calendars. No weekend observations enter the panel. Ranges require positive width, contain both open and close, and have neither wick above 50 bp. Otherwise all three intraday fields stay blank. Unchanged vendor closes without usable ranges receive `stale=1`. An unchanged published fixing alone does not establish a stale quote. No public range is attached to a different benchmark. No yields are interpolated, forward-filled or spliced with estimated offsets.

## Local measures and limits

| Outcome | Definition and retained dates | Cross-check or limit |
|---|---|---|
| FR10 | Generic GFRN10 daily PX_LAST from 3 Jan 2000, then Banque de France TEC10 `FM.D.FR.EUR.FR2.BB.FRMOYTEC10.HSTA` from 3 Nov 2004 through 23 Dec 2026. | The [collector](https://github.com/micka2000/vigie-dette-france/blob/384470432af5fe3c652fb78e6415d87a26214b50/scripts/update_data.py) retains joint OAT and Bund dates, so some French days can be absent. GFRN10 and a separate OAT cash OHLC archive check overlap. |
| KR10 | BoK ECOS 817Y002 daily 010210000 from 18 Dec 2000 through 24 Dec 2026. | [Archive one](https://github.com/fullsack73/wgbi-external-debt-illusion/blob/d91eb3e8318d4cf74fb6c6ff087852ae1d53a34e/scripts/collect_data.py) and [archive two](https://github.com/carasong00-spec/morning-brief/blob/1f68c15846e03dae734e8ea661845c399169b250/scripts/collect_kr.py) must match every overlapping date and value before extension. Naver KR10YT=RR is a separate check. |
| TW10 | Vendor benchmark from 4 Jan 2000 through 31 Dec 2025. The 2026 tail through 22 Dec uses TPEx BDdys01a EBTS daily mean yields by individual government issue. | For 2026 match the newest large CBC 10Y by actual first issue date, original size at least TWD 10bn, remaining tenor 9 to 10.01 years. Keep positive face only. Exclude OTC, pre-issue and older bonds. Each issue has its own source so the 21-observation scale cannot cross switches. The [issue archive](https://github.com/Roy5168/govbond-monitor/blob/e81522d5dda5b884f7b1c25b5ffc3537558f8ab4/README.md) records the A15109 postponement to 27 Oct. TPEx daily 2024, monthly and EBTS overlaps check the earlier generic. |
| HK10 | HKD benchmark vendor bars from 2 Jan 2014 through 29 Dec 2023. | Monthly bars check last-session marks. No clean daily continuation. Auction-only results and snapshots with ambiguous trade dates are excluded. |
| PH10 | [PDEx PHP BVAL](https://github.com/minjoukang-jpg/benchmarkrates/blob/9eacf980f8bc503b060694d3fb4f205bad18d817/sources.py) government curve 10Y from 15 Aug 2022 through 23 Dec 2026. | Weekly means versus a separate weekly study. Weekly data never fill earlier sessions. |
| IN10 | [Vendor benchmark](https://github.com/aswinv90/indian-market-historical-data/blob/c9df03b57263497ff7125e2aa8f61a7a27e457fb/scripts/build_macro.py) from 3 Jan 2000 through 25 Sep 2026. [RBI market panel](https://github.com/indiamacrofinance/indiamacrofinance/blob/71bbc658dbbe3ac9c9461b76d4c02ab65642e5c6/pipelines/sources/rbi/home_rates.py) 6.94% GS 2036 from 27 Oct through 23 Dec. | The revision log restores the first valid vintage on 2 Nov and drops the impossible pre-trade vintage for 30 Nov. FBIL par 10Y checks both blocks without bridging the gap. |
| VN10 | Vietnam 10Y benchmark from 11 Jul 2007 through 28 Sep 2018, then a newer vendor capture from 1 Oct 2018 through 30 Sep 2026. VIRA secondary-market 10Y from 1 Oct through 24 Dec 2026. | Compare both vendor snapshots, then vendor and VIRA during their overlap. The VIRA archive links each quote to a subsequent bulletin. Sparse releases can miss sessions. |

The later sparse series and source changes reduce usable event windows. Availability, source boundaries and calendar-gap limits in the parent study take precedence over raw date spans here.
