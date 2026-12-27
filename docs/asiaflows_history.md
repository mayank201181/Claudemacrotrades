# Asia flows history

Tap a sum in Asia flows. Max uses all available history. Buy and sell ranks run from small to large on their own side.
The table uses a history badge only when its date and USD sum both match the tab. “Live pct” ranks signed dollars over the shorter tab history.
A dash can mean a missing report, an immature outcome, a clock break, no match or too few earlier cases. A flat move is zero.

The [Asia flows scanner](asiaflows_scanner.md) uses the same release clocks and moves. Its preview pools separate cases at or above a size floor. The sheet below uses individual bands.

## Flow coverage

First session or Saturday, source and benchmark as of the 27 Dec 2026 edition. Positive flow is net buying. Figures are USD millions.
The [C31 archive](https://github.com/mayank201181/Claudemacrotrades/blob/bbdcb0a69eeeb47621f85adeb3a6f2a21cda634c/research/c31/monthly/EXTENSIONS.md) supplies the seven earlier stretches, including empty slots. The live state wins every overlap.

| Flow | First | Source | Comparison |
| --- | --- | --- | --- |
| KOSPI foreigners | 3 Jan 2005 | KRX archive, Naver from 2019 | KOSPI, KRW |
| KOSDAQ foreigners | 3 Jan 2005 | KRX archive, Naver from 2019 | KOSDAQ, KRW |
| KOSPI individuals | 23 Mar 2009 | KRX archive, Naver from 2019 | KOSPI, KRW |
| KOSPI institutions | 23 Mar 2009 | KRX archive, Naver from 2019 | KOSPI, KRW |
| Korea buying US shares | 1 Jan 2026 | KSD settlements via Gorapick | S&P 500, KRW |
| Taiwan foreigners | 3 May 2004 | TWSE via FinMind, combined category from 2013, dealers included from 2018, BFI82U from 2024 | TAIEX, TWD |
| Hong Kong southbound | 2 Jan 2019 | HKEX via Eastmoney | Hang Seng, HKD |
| Vietnam foreigners | 2 Jan 2019 | HOSE via VNDirect | VN-Index, VND |
| Philippines foreigners | 3 Jan 2023 | PSE weekly report | PSEi, PHP |
| India FPI equity | 31 Dec 2009 | NSDL route totals, aggregate from 2017, live NSDL from 29 Dec 2023 | Nifty 50, INR |
| India FPI debt | 1 Apr 2021 | NSDL/CDSL direct debt, live NSDL from 29 Dec 2023 | India 10Y, INR |
| Japan nonresident equity | 8 Jan 2005 | MoF weekly | Nikkei 225, JPY |
| Japan nonresident bonds | 8 Jan 2005 | MoF weekly | Japan 10Y, JPY |
| Japan resident equity abroad | 8 Jan 2005 | MoF weekly | S&P 500 proxy, JPY |
| Japan resident bonds abroad | 8 Jan 2005 | MoF weekly | US 10Y proxy, JPY |

KRX includes Nextrade from 4 Mar 2025. The KSD series changes from all US shares to the top 50 on 17 Nov 2026.
Its 26 Nov monthly residual counts for tab parity and is dated as known on 1 Dec. Japan changed its fund category in 2014.
Japanese purchases abroad have no destination or hedge breakdown. India uses the NSE trading day before the printed report.
Earlier records are public transcriptions. Release dates follow C31, without a complete archive of original vintages.

## Reading the sheet

- Sum 1, 5, 20 or 60 sessions, or 1, 4 or 13 weeks in Japan. Any missing slot breaks the sum.
- Divide the absolute sum by the mean absolute sum of equal length over the 250 end dates before the first slot (52 weeks in Japan).
  Require 120 valid earlier sums (30 weekly) and a positive mean. The dollar rank uses the absolute sum directly.
- Ranks count smaller earlier windows plus half of ties, with at least 60 on the same side. Zero has no side.
  Use end dates from the 1, 2, 5, 10 or 20 year anniversary, or from inception. Exclude today's end date. Each rank shows its own count.
- Bands start at 0, 0.5, 1, 2 and 3 times usual. Shares use all complete past sums, including zeros and periods before scaling is possible.
  Take the oldest case in each band, then skip shared sessions. The all-days row has its own selection. Under ten times is grey.
- Same-side 2x windows linked by overlap form one episode. Show the full span, count qualifying ends and mark the earliest maximum and its window.
  Filter episodes by peak date. Weekly charts mark the last available close of the reporting week.
- During runs from the close before the window to its end. After runs from the first close strictly after release to 2 or 5 sessions later.
  Use the trade date for same-day prints, Friday for PSE, the next day for KSD and the printed report for NSDL.
  MoF uses the fourth open Tokyo day in a week after Saturday. Short weeks roll forward. Shared releases count once for forward outcomes.
- Moves are measured in logs and shown on the page as ordinary percentages, like Movers. Report medians, share positive and available cases. Positive FX means local strength against USD.
  Yields use bp. Continuation compares the next five report periods after release with the original direction, including for controls.
- Ordinary means signed dollars between the 25th and 75th percentiles of earlier flows after 60 sums (52 weekly).
  Match with replacement, 45–1,461 calendar days earlier, before the window and on the same side of 1 Jan 2019.
  Scale the index move by 1.2533 times the mean absolute prior 21 changes (floor 0.05% or 0.25 bp) times √sessions.
  Use the nearest within 0.5, preferring recent ties. Both must lie within ±0.25 or have the same direction and magnitude group (0.25–2 or ≥2).
- Freeze the match before outcomes. Compare complete pairs in the opening sentence. Resample those pairs 999 times with seed 20261227.
  Require ten pairs. “No difference that stands out” means the 90% interval includes zero or the median gap is within C31 round-trip cost.
  Costs are 0.12% for S&P and Nikkei, 0.25% for KOSDAQ, 0.40% for Vietnam and Philippines, 0.20% otherwise, 1 bp for India or 0.5 bp for other bonds.
  C31 found nothing past the 10% false-discovery cut. Heavy foreign selling in Korea persisted in 548 of 695 cases against 340 matched.

## Markets and delivery

Fed H.10 noon New York starts 3 Jan 2000 for KRW, TWD, HKD, INR and JPY. No noon series for VND or PHP.
From 13 Mar 2024 use completed 17:00 New York marks from Yahoo hourly bars, with Dukascopy bids preferred for JPY and HKD.
Hourly coverage rolls. The sheet gives the actual first dates. Never bridge clocks or use translation proxies for performance.
Yahoo daily opens can translate older flows. The live chart tail overrides all recomputed dollars, including any missing slots.
Yahoo Finance supplies cash closes and Cboe US 10Y. PSEi and VN-Index extend C31 cash archives with the final local hourly bar.
Japan uses GJGB10, cash benchmarks from 7 Feb 2006 and 1 Nov 2023, then next-day MoF constant maturity from 31 Mar 2025.
India uses archived 10Y then RBI via India Macro Finance with publication dates.
Gaps over seven days and source breaks stop moves. The US bond chart uses Treasury par yields. History lacks VN-Index, USD/VND and India 10Y.
Only the desk login can open available charts. Public files contain flow amounts, aggregates and rounded event moves, never price levels.
Withhold individual moves that could connect 21 consecutive closes across lines. They remain in the aggregates.
After the tab builds, `python -m asiaflows.history --out out` writes `flows_rank.json` and `flows_history/<id>.json` (100 KB each at most).
Install NumPy 2.3.5 and openpyxl 3.1.5 alongside the tab dependencies. Large details use gzip and base64.
The four daily runs restore dated files first and replace each atomically. A failed source leaves the prior detail and its date intact.
On the first run missing moves stay blank. The optional step has a four-minute limit and cannot block the base edition.
