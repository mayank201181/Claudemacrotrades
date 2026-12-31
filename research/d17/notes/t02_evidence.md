# Chart rules | the opening mark matters

**Grade C overall.** Four individual cells clear the 5% family threshold, all on the published Nikkei open. None of the two- to 63-session signals earns a mechanical allocation once the execution clock and evidence outside the discovery market are considered.

| Setup | Grade | 2–63-session interpretation |
|---|---|---|
| First pullback or rally | C | The five-session lift after a fresh 20-day high is small in equities and disappears in the transfer pool. The S&P result depends on trend. |
| Strong closes, including final-hour agreement | D | Following two bottom-decile closes short lags ordinary shorts over ten sessions across all six indices. The last-hour equity window is THIN. |
| Gaps | C | The largest lift comes from the reported cash open. Require evidence at a tradable price after the auction before taking risk. |
| NR7 then break | C for size, D for direction | Upside breaks precede smaller two-session absolute moves in every primary market. No automatic long-gamma inference. Direction barely differs from trend controls. |
| Intraday record and weak finish | D | A short on that close loses more over five sessions than a short on other new-high days. The high can occur at any point in the day under this rule. |

## Reading the comparison

The terminal date is 30 December 2026. T denotes the day containing the signal, +h its h-th subsequent session. Each result below gives the **mean net bp for signal / benchmark** and **n for signal / benchmark**. Each market has equal weight. Counts are summed market-days, which can overlap and cluster. The table shows the key next-day, same-day, one-week and two-week readings. Every requested horizon, direction and neighbour is in [market results](../cases/t02_tests.csv) and [equal-market results](../cases/t02_pools.csv).

All entries use T close unless tagged open. For TY, gold and crude outside the gap tests the entry is T+1 open, once the full-day range is known. All exits use the T+h close. A zero horizon is opening print to the same close. The gap denominator is the previous 14 sessions’ simple mean true range. Positive numbers favour the specified direction. The absolute rows show magnitude less the stated round-trip friction. They have no option premium deduction. The share of positive absolute observations only counts moves larger than friction.

| Setup and side | Exit | Equity bp | n / base n | Transfer bp | n / base n |
|---|---:|---:|---:|---:|---:|
| First two-day pullback, 20, long | T+5 | +31.4 / +16.0 | 2,304 / 51,894 | −1.1 / +0.7 | 964 / 26,829 |
| First two-day pullback, 20, short | T+5 | −12.6 / −21.8 | 1,718 / 51,894 | +6.0 / −3.3 | 920 / 26,829 |
| First two-day pullback, 252, long | T+5 | +28.4 / +17.0 | 1,038 / 33,329 | −9.6 / −0.1 | 244 / 13,109 |
| First two-day pullback, 252, short | T+5 | +3.5 / −12.8 | 291 / 13,575 | −18.6 / +8.6 | 220 / 11,289 THIN |
| Two outer-decile closes, long | T+1 | −6.7 / −0.5 | 1,727 / 53,510 | −4.7 / −3.7 | 356 / 28,219 |
| Two outer-decile closes, short | T+1 | −17.4 / −7.9 | 768 / 53,510 | 0.0 / −1.2 | 240 / 27,630 |
| Two outer-decile closes, long | T+10 | +27.4 / +34.7 | 1,717 / 53,324 | +30.3 / +10.0 | 354 / 28,001 |
| Two outer-decile closes, short | T+10 | −110.2 / −37.4 | 766 / 53,324 | −82.6 / +4.1 | 236 / 27,412 |
| Three outer-decile closes, long | T+1 | −15.6 / −0.2 | 282 / 54,684 | −28.3 / −2.7 | 47 / 17,762 THIN |
| Three outer-decile closes, short | T+1 | −11.8 / −8.1 | 103 / 50,032 THIN | +21.5 / −2.2 | 31 / 15,867 THIN |
| Three outer-decile closes, long | T+5 | +30.5 / +16.3 | 281 / 54,597 | +32.3 / +5.7 | 47 / 17,713 THIN |
| Three outer-decile closes, short | T+5 | −112.3 / −23.0 | 103 / 49,967 THIN | −16.2 / −3.1 | 30 / 15,812 THIN |
| Final hour aligns, long | T+1 | −25.4 / −29.6 | 100 / 149 THIN | −11.8 / −3.3 | 4,677 / 8,220 THIN |
| Final hour aligns, short | T+1 | −22.6 / +22.9 | 92 / 139 THIN | −8.1 / −2.0 | 3,871 / 8,220 THIN |
| Open ≥0.5 ATR, long | T+0 | +5.0 / −5.2 | 3,439 / 35,173 | −26.3 / −4.9 | 567 / 28,824 |
| Open ≥0.5 ATR, short | T+0 | +1.1 / −4.6 | 2,864 / 35,173 | −3.2 / −3.5 | 573 / 28,824 |
| Open ≥0.5 ATR, long | T+5 | +22.4 / +11.1 | 3,431 / 35,071 | −24.2 / −2.2 | 564 / 28,731 |
| Open ≥0.5 ATR, short | T+5 | −23.7 / −19.7 | 2,854 / 35,071 | +6.0 / −8.7 | 569 / 28,731 |
| Open ≥1 ATR, long | T+0 | +13.0 / −5.0 | 489 / 39,993 | −51.7 / −5.4 | 90 / 28,547 THIN |
| Open ≥1 ATR, short | T+0 | +14.1 / −4.8 | 627 / 38,587 THIN | +20.4 / −3.2 | 120 / 29,754 THIN |
| Open ≥1 ATR, long | T+5 | +56.9 / +10.9 | 488 / 39,880 | −64.5 / −5.0 | 89 / 28,458 THIN |
| Open ≥1 ATR, short | T+5 | −51.0 / −19.7 | 625 / 38,474 THIN | +36.9 / −6.7 | 118 / 29,657 THIN |
| Open ≥1.5 ATR, long | T+0 | +30.7 / −5.2 | 79 / 33,851 THIN | −72.2 / −5.6 | 26 / 16,025 THIN |
| Open ≥1.5 ATR, short | T+0 | −12.8 / −5.2 | 131 / 34,901 THIN | +39.6 / −1.9 | 43 / 20,177 THIN |
| Open ≥1.5 ATR, long | T+5 | +42.0 / +10.0 | 79 / 33,740 THIN | +83.2 / −3.3 | 26 / 15,955 THIN |
| Open ≥1.5 ATR, short | T+5 | +31.6 / −22.6 | 130 / 34,796 THIN | +25.1 / −1.5 | 43 / 20,099 THIN |
| NR7 break, both absolute | T+2 | +136.3 / +143.3 | 5,694 / 50,192 | +92.9 / +95.7 | 2,741 / 25,470 |
| NR7 break, long absolute | T+2 | +124.9 / +136.1 | 3,110 / 50,192 | +88.5 / +93.8 | 1,455 / 25,470 |
| NR7 break, long | T+2 | +4.2 / +3.4 | 3,110 / 50,192 | +4.7 / −3.8 | 1,455 / 25,470 |
| NR7 break, short absolute | T+2 | +149.9 / +152.1 | 2,584 / 50,192 | +97.9 / +97.6 | 1,286 / 25,470 |
| NR7 break, short | T+2 | −6.4 / −12.5 | 2,584 / 50,192 | −11.0 / −1.9 | 1,286 / 25,470 |
| NR7 break, both absolute | T+5 | +224.0 / +229.7 | 5,685 / 50,135 | +155.7 / +156.1 | 2,728 / 25,411 |
| NR7 break, long absolute | T+5 | +210.3 / +219.4 | 3,106 / 50,135 | +145.2 / +153.2 | 1,446 / 25,411 |
| NR7 break, long | T+5 | +9.0 / +15.1 | 3,106 / 50,135 | +12.2 / −1.4 | 1,446 / 25,411 |
| NR7 break, short absolute | T+5 | +241.1 / +242.1 | 2,579 / 50,135 | +167.1 / +159.0 | 1,282 / 25,411 |
| NR7 break, short | T+5 | −32.5 / −23.0 | 2,579 / 50,135 | −28.3 / −1.6 | 1,282 / 25,411 |
| 20-day high, weak close, short | T+5 | −31.1 / −23.3 | 1,618 / 8,830 | +2.2 / −2.6 | 568 / 3,250 |

THIN on a pooled row means at least one constituent has fewer than ten disjoint windows or ten signal-bearing calendar half-years. Empty component cells receive no weight. Market counts, positive excess breadth, raw and adjusted p-values are explicit in the pooled CSV. Transfer covers EURUSD, USDJPY, AUDUSD, US ten-year note futures, gold and WTI. Primary markets are the S&P 500, Nasdaq 100, Nikkei 225, KOSPI, Hang Seng and DAX.

## Qualification and negative controls

- **First pullback.** Each side arms independently at a strict closing record versus the previous 19 or 251 closes. It fires once, on the first subsequent strict breach of the previous two bars’ lows or highs. Another extreme refreshes the arm. Missing required bars clear the arm. The three-bar threshold is the neighbour.
- **Closes.** Each of two or three consecutive valid closes lies in the top or bottom 10% of its own high–low range. The 15% band is the neighbour. Runs overlap. Final-hour agreement is a separate test, with the last hour moving in the same nonzero direction as open to close.
- **Opening gaps.** Size equals the absolute open versus previous close divided by prior ATR. Only prior information conditions the comparison. Use ES and NQ in place of asynchronous US opening levels. Other cash gaps use published index opens. Non-US index prints can also reflect staggered constituent opens. For FX use listed 6E, reciprocal 6J and 6A front series. Reciprocal 6J preserves the USDJPY quote direction, an approximation to the underlying contract return. TY, gold and crude use ZN, GC and CL fronts. Continuous front series can include roll jumps. Size thresholds nest.
- **NR7.** The prior bar must be strictly narrower than its six predecessors. Only a close outside that prior range on the very next session qualifies. NR6 uses five predecessors. Record signed continuation and absolute moves separately. The signed direction does not determine the sign of the absolute effect.
- **Weak finish.** A strict intraday high versus the preceding 19 highs, then a close in the bottom 25% of that day’s range. The short comparator is the other new-high days. The neighbour is 20%. No inference about the timestamp of that high.
- **Base.** Within each market, setup and horizon, benchmark dates are eligible non-signals of either direction. Reweight their means and net hit rates to the signal’s joint 50/200-day trend frequencies. For the weak finish these dates must themselves make a new high. A group with no matched control cannot enter the estimate. Recompute weights inside every [split](../cases/t02_splits.csv). The n column counts matched events. The trigger, unpriced, unknown trend and unmatched columns reconcile missing cases. A return must have all intervening closes. A positive hit means net bp strictly above zero.
- **Costs.** Round trip in bp is 5 for equities and gold, 2 for FX and rates, 10 for WTI. These assumptions apply to ordinary dates too. They cancel in mean excess within a setup. The sign and absolute tables use simple percentage moves. There is no financing, roll repair, option carry or impact model.
- **Timing.** Cash and FX use the signal close, with the opening gap measured from its reported open for the requested same-day test. The latter is an idealised mark at which a gap becomes observable. Full-range ZN, GC and CL enter at the next open because settlement can precede the end of the measured range. This is the timing exception to the freeze. Every exit is the close h sessions after the signal date. A close-triggered rule ends at that same offset. The prior US VIX close and the lagged policy proxy follow the [shared clock](common.md). Gaps shift the trend and other state variables to the preceding session.
- **Year-end.** A crossing window runs entry → last trading close by 31 December, then that close → scheduled exit. [Gross underlying legs](../cases/t02_turns.csv) join to events on market, symbol, clock, signal and h. Compound those raw legs before applying a side, absolute value or whole-window cost. [Leg comparisons](../cases/t02_yearlegs.csv) re-match crossing windows among themselves and charge half the round trip on each leg. Each leg uses its own starting mark. Their signed or absolute performances need not add to the full move.

## Nikkei execution audit

The cash-open result can reflect constituent timing, overnight information and an idealised opening fill. The following extra checks were **added after seeing the cash result** and included in multiplicity. Hold the half-ATR cash gap signal fixed and delay until the cash close, or use the first positive-volume hourly CME Nikkei bar starting at 10:00 Tokyo for entry and the 14:00–15:00 bar for exit on the designated Tokyo date. The latter check spans five signal-bearing half-years at most and loses days to missing holiday marks. Separately test the CME contract’s own Globex gap, a different session. Each proxy has its own controls.

| Long ≥0.5 ATR up gap, entry → T+h | h | n / base n | Net bp / base | Raw p | Adjusted p |
|---|---:|---:|---:|---:|---:|
| Cash open → cash close | 0 | 925 / 7,019 | +27.8 / −8.1 | 2.38e-07 | 0.000696 |
| Cash open → cash close | 2 | 925 / 7,013 | +34.3 / −3.3 | 7.15e-07 | 0.00209 |
| Cash open → cash close | 5 | 924 / 7,002 | +44.9 / +1.8 | 0.000305 | 0.889 |
| Cash close → cash close | 2 | 925 / 7,013 | +1.6 / 0.0 | 0.773 | 1 |
| Cash close → cash close | 5 | 924 / 7,002 | +12.1 / +5.0 | 0.553 | 1 |
| CME 10:00 → 15:00 Tokyo, THIN | 0 | 70 / 403 | −3.2 / −6.6 | 0.438 | 1 |
| CME 10:00 → 15:00 Tokyo, THIN | 2 | 61 / 353 | −3.3 / +18.7 | 0.438 | 1 |
| CME 10:00 → 15:00 Tokyo, THIN | 5 | 50 / 288 | +20.1 / +24.5 | 0.938 | 1 |
| Globex open → daily mark | 0 | 62 / 4,008 | +4.9 / −1.2 | 0.664 | 1 |
| Globex open → daily mark | 2 | 62 / 4,004 | −54.4 / +8.5 | 0.0103 | 1 |
| Globex open → daily mark | 5 | 62 / 3,998 | −44.9 / +22.0 | 0.00717 | 1 |

### Regime breakdown

Long Nikkei ≥0.5 ATR up gap from published open to T+2 close. All buckets are descriptive. The 50-day state precedes the 200-day state. A means above, B means at or below. Prior changes run through the prior close. Unknown trend observations cannot be matched.

| Split | Bucket | Triggers | n / base n | Net bp / base | Positive after cost / base |
|---|---|---:|---:|---:|---:|
| trend | AA | 469 | 469 / 2,854 | +18.9 / +0.2 | 54.4% / 51.3% |
| trend | AB | 83 | 83 / 891 | +71.4 / −7.6 | 63.9% / 48.0% |
| trend | BA | 124 | 124 / 820 | +37.5 / −2.2 | 60.5% / 54.1% |
| trend | BB | 249 | 249 / 2,448 | +49.5 / −8.9 | 59.4% / 49.2% |
| trend | unknown | 87 | 0 / 0 | — / — | — |
| w5 | up | 524 | 479 / 3,774 | +28.8 / −6.6 | 55.7% / 50.4% |
| w5 | down | 488 | 446 / 3,239 | +40.2 / +2.3 | 59.2% / 51.6% |
| w5 | unknown | 0 | 0 / 0 | — / — | — |
| w21 | up | 597 | 551 / 3,769 | +23.4 / −3.3 | 56.4% / 50.9% |
| w21 | down | 412 | 374 / 3,244 | +50.4 / −3.0 | 58.8% / 50.8% |
| w21 | unknown | 3 | 0 / 0 | — / — | — |
| vix | high | 467 | 447 / 3,082 | +32.2 / −7.7 | 58.6% / 50.3% |
| vix | low | 539 | 475 / 3,594 | +36.2 / +2.0 | 56.0% / 51.1% |
| vix | unknown THIN | 6 | 3 / 98 | +63.3 / +21.5 | 100.0% / 63.3% |
| fed | raising | 260 | 257 / 1,735 | +21.5 / −3.8 | 56.4% / 51.1% |
| fed | other | 752 | 668 / 5,278 | +39.3 / −2.3 | 57.8% / 50.9% |
| fed | unknown | 0 | 0 / 0 | — / — | — |
| era | pre2010 | 244 | 230 / 4,515 | +45.6 / −9.6 | 59.6% / 50.0% |
| era | post2009 | 768 | 695 / 2,498 | +30.6 / +10.8 | 56.7% / 53.4% |

## Statistical checks and failure modes

- The family contains **2,918 attempts**, including 2,514 market and 404 equal-market contrasts. This includes both NR questions and both individual directions, pooled absolute direction, all horizons and neighbours, the initial short-window FX hour check and 102 supplemental Nikkei execution comparisons plus 24 cash-hour archive comparisons. Keep the 43 unestimable cells in the denominator. Empty cells include +63 on the short exact-hour index tape, no qualifying matched long ≥1.5 ATR EUR gap, and no matched WTI three-day bottom-decile short. The splits, leg diagnostics and ordinary hit rates are descriptive.
- Two-sided wild block bootstrap of the matched mean difference. Center observations on pooled trend-state means, weight the control contribution by each event-to-control count ratio, sum by calendar half-year and flip block signs. All markets share a sign for the same block, including in equal-weighted pools. Windows may still overlap across block boundaries. The method assumes approximate symmetry of block scores and weak dependence across blocks. It is unreliable for very few event-bearing blocks.
- Enumerate global-sign-equivalent draws for at most 16 nonzero blocks. Else use 65,535 draws, seed 17123102. For p ≤ .001 refine with 4,194,303 independent draws, seed 17123103, using a one-count correction. The CSV’s 95% exact binomial bounds measure Monte Carlo uncertainty only. Bonferroni uses all 2,918 attempts. Nikkei open → same close had no two-sided exceedances in that fine run for either half-ATR direction, with an adjusted p estimate of .00070 and upper simulation bound about .00257. No pool meets .05. For NR7 upside → T+2 absolute moves the adjusted p is .0995, with a simulation interval of about .083–.116.
- **THIN.** Five WTI ≥1.5 ATR gap-down shorts earned positive net bp from open to T+21, versus 50.5% among 3,255 matched ordinary dates. They started 24 Sep 2001, 23 Sep 2008, 23 Jul and 21 Aug 2014, and 9 Mar 2020. The net mean was +1,697.8 bp vs +80.3. For that mean the block p is .000058 and adjusts to .168. Only four signal-bearing half-years, six unknown trends and one incomplete path out of 12 triggers, plus potential roll gaps, make this unusable.

## Source coverage and exceptions

- [Daily coverage](../cases/t02_coverage.csv), [eligibility by rule](../cases/t02_rule_coverage.csv) and [current signals](../cases/t02_latest.csv) complement the [daily input audit](../cases/common_close_audit.csv) and [URL receipts](../cases/common_sources.csv). All daily series and the latest usable final-hour input end 30 Dec 2026. The 30 December futures observation is an hourly session proxy. Missing live quotes were never substituted for a completed close. No raw Yahoo daily FX bars are used.
- The range must be positive with the close inside it. Early index histories include close-only periods. S&P ranges start on 2 Jan 1962. GC has 5,428 valid ranges among 6,628 sessions. Stale or malformed bars and thin historical prints limit the transfer test. Nonpositive percentage inputs break the WTI path on 20 Apr 2020. A 6J close on 17 Dec 2001 is a tenth of its reported range and is marked missing. Unclassified required closes interrupt horizons and rolling states.
- [Exact hour windows](../cases/t02_last_hour.csv) and [receipts](../cases/t02_hour_sources.csv) show 59 available equity sessions from 6 Oct 2026 for Tokyo and 7 Oct elsewhere. The last full vendor hourly bar can end 30 minutes early. Use the quarter-hour open exactly 60 minutes before the scheduled close through the daily close, including auctions. The end is 16:00 New York, 15:30 Tokyo or Seoul, 16:00 Hong Kong or 17:30 Frankfurt. US shortened days on 27 Nov and 24 Dec end at 13:00, Hong Kong on 24 Dec at noon and Frankfurt on 30 Dec at 14:00. The KOSPI intraday feed can stop at 15:00, so the final endpoint uses the separately checked daily close. Auction differences remain possible.
- **Longer cash-hour checks, THIN.** The [supplemental archives](../cases/t02_earlier_hour.csv) and [receipts](../cases/t02_earlier_hour_sources.csv) cover 156 S&P sessions from 19 May to 30 Dec 2026 (five-minute prices, both early closes, 59 overlaps agree within 0.001 bp) and 204 Nikkei sessions from 5 Jan to 1 Nov 2024 (14:00–15:00 Tokyo, before the close moved). For longs after aligned up days, close to +1 / +63 net bp vs same-trend controls were S&P +4.1 vs −21.5 (45/68) and +79.6 vs −118.6 (25/38), Nikkei +1.9 vs +3.2 (60/79) and +51.0 vs +42.5 (60/79). Two calendar half-years per market. Both signs and all horizons count under b60_archive. No duplicate contribution to the common pool.
- For futures the last hour is 16:00–17:00 New York, aligned to the 18:00 prior-evening open. Usable coverage begins 12 Aug 2024. Shortened or incomplete days without these stamps stay unknown, including 24 Dec 2026 for TY, gold and WTI. The [extra Tokyo tape](../cases/t02_tokyo_source.csv) has both marks from 13 Aug 2024, with 24–25 Dec 2026 unavailable.
- For FX, use the exact 16:00 New York minute in [pinned OANDA archives](../cases/t02_fx_hour_sources.csv) starting 3 Jan 2005 through the last usable minute on 27 Nov 2026, against the shared daily NY17 endpoint. [Missing timestamps](../cases/t02_fx_hour.csv) stay unknown. December uses the Yahoo hour ending at 17:00 on the session date. The earlier shorter Yahoo-only hour-start check from 18 Mar 2024 is retained as b60recent. Both use shared daily FX opening and closing marks. Source splices can disturb small signals.
- **Sources wanted.** A longer archive of closing-hour cash-index prices, historical executable bids and offers immediately after opening auctions, and individual deliverable futures with dated rolls. There was no additional blocked topic-specific download.

## Event files

76,157 trigger rows across setups, directions, neighbours and explicitly labelled execution checks. A repeated calendar date can be a distinct rule. Each file gives the signal, entry, exit dates, costs, available states and net bp. An empty return means the horizon is inapplicable, censored or interrupted. The exact denominators and failure counts appear in the tests CSV.

[SPX](../cases/t02_events_SPX.csv) · [NDX](../cases/t02_events_NDX.csv) · [NKY](../cases/t02_events_NKY.csv) · [KOSPI](../cases/t02_events_KOSPI.csv) · [HSI](../cases/t02_events_HSI.csv) · [DAX](../cases/t02_events_DAX.csv) · [EURUSD](../cases/t02_events_EURUSD.csv) · [USDJPY](../cases/t02_events_USDJPY.csv) · [AUDUSD](../cases/t02_events_AUDUSD.csv) · [TY](../cases/t02_events_TY.csv) · [Gold](../cases/t02_events_Gold.csv) · [WTI](../cases/t02_events_WTI.csv)

The code names use a for record window × pullback depth, b for run length × outer band or b60 for the final hour, c for the ATR threshold, d for the narrow-range window, and e for the bottom percentage. The three execution suffixes are close, Tokyo and globex. Generate the archived hour data via `t02_hour.py`, `t02_minute.py` and `t02_earlier_hour.py` if needed, then run `t02_run.py`, `t02_chart.py`, `t02_report.py` and `t02_verify.py` in the shared research environment. Rolling public intraday endpoints change with time. The dated derived hour ledgers preserve the event classifications.
