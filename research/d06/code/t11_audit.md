# India · rates and liquidity on the same date

[Scan](../stands_out.md) · [Source receipts](t11_sources.csv) · [Prior states](t11_states.md) · [Event and exit dates](t11_events.csv)

## Inversion and positive net injection

Only 6 of 67 matched dates qualified from 2026-08-24 to 2026-12-10. Inversion alone occurred on 14. Each run starts at the first qualifying observation after a break. The two starts were 2026-11-23 and 2026-12-02. At a ₹1tn minimum deficit or higher the count falls to zero.

| Observation | Run | 1y less 5y bp | Deficit ₹tn | RBI publication |
| --- | ---: | ---: | ---: | ---: |
| 2026-11-23 | 1 | +1 | 0.064 | 2026-11-25 |
| 2026-11-25 | 1 | +5 | 0.322 | 2026-11-26 |
| 2026-11-26 | 1 | +5 | 0.476 | 2026-11-27 |
| 2026-11-27 | 1 | +8 | 0.192 | 2026-11-30 |
| 2026-12-02 | 2 | +6 | 0.129 | 2026-12-03 |
| 2026-12-03 | 2 | +6 | 0.116 | 2026-12-04 |

The latest usable inversion was +13 bp on 2026-12-10 (stale by 8 days). That day the RBI absorbed ₹0.223tn. A release summary on 18 Dec puts the 17 Dec injection at ₹3.064tn (stale by 1 day). Combining those dates would overstate the evidence.

### State before each run and elapsed moves

USDINR and Nifty are in %, India 10y par in bp. The 5 and 21 marks end on the last observation before each start. A/B means above / at or below the 50- then 200-mark averages. RV compares 20-mark volatility with its preceding 252 estimates' median. Domestic 2y par uses its last available observation through the prior date. The last column shows only the move from the run's first mark to 18 Dec 2026, over the stated number of later marks. No +20 or +60 observation has matured, so there are zero completed analogues.

| Start | Asset | Prior | 5 / 21 | MA | 2y 5 / 21 bp | RV× | Marks | To 18 Dec |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-11-23 | USDINR | 2026-11-20 | −1.67 / −1.89 | BB | −9 / 0 | 0.80 | 18 | −0.66 |
| 2026-11-23 | IN10Y | 2026-11-20 | −6 / −21 | AA | −9 / 0 | 1.55 | 16 | −3 |
| 2026-11-23 | NIFTY | 2026-11-20 | +2.61 / +13.10 | AA | −9 / 0 | 1.07 | 18 | +1.49 |
| 2026-12-02 | USDINR | 2026-12-01 | −0.44 / −2.90 | BB | +16 / −8 | 1.20 | 12 | −0.74 |
| 2026-12-02 | IN10Y | 2026-11-30 | +6 / −13 | AA | +16 / −8 | 1.64 | 11 | −14 |
| 2026-12-02 | NIFTY | 2026-12-01 | +2.14 / +12.89 | AA | +16 / −8 | 1.48 | 12 | +0.23 |

## Separate comparison using only the deficit

From 7 Feb 2023 through 17 Dec 2026 the stock and local par and equity calendars share 929 marks. Take the first observation above each threshold after five shared dates at or below it. The four samples can overlap. The published stock describes the observation date and arrives later. These are retrospective moves from that date, without a requirement on OIS. The event ledger includes the exact start, prior state and two exit dates by asset.

| Filter | Starts | USDINR % | India 10y bp | Nifty % |
| --- | ---: | ---: | ---: | ---: |
| Both conditions | 2 | — / — (0) | — / — (0) | — / — (0) |
| Any deficit alone | 17 | +0.16 / +1.35 (15) | −1.0 / 0.0 (15) | +0.81 / −0.58 (15) |
| Deficit > ₹1tn alone | 10 | +0.13 / +0.01 (9) | 0.0 / −14.0 (9) | +2.87 / +7.77 (9) |
| Deficit > ₹2tn alone | 9 | +0.13 / −0.02 (7) | −3.0 / −13.0 (8) | +1.79 / +2.48 (8) |
| Deficit > ₹3tn alone | 3 | +0.05 / −0.34 (2) | −7.0 / −19.5 (2) | +1.33 / +4.90 (2) |

Each cell shows the median from the observation mark to the +20 / +60 marks on that instrument's own calendar (n at each horizon). A USDINR rise is INR weakness. The 15 Jan 2024 H.10 observation is missing and is left empty. The remaining missing outcomes have fewer than 20 later observations through 18 Dec 2026.

### Each observation above ₹2tn after five clear local marks

Pairs are +20 / +60 moves from the stock date. The last column starts the 10y clock at the first par mark **strictly after** the dated release and counts forward from there. The reference state remains the close before the stock date. The later start gives a median of −4.0 / −11.5 bp (n=8).

| Stock date | ₹tn | USDINR % | 10y bp | Nifty % | Released | Later start | Later 10y bp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2023-12-18 | 2.018 | +0.13 / −0.22 | 0 / −7 | +2.87 / +2.70 | 2023-12-19 | 2023-12-20 | +2 / −6 |
| 2024-01-15 | 2.110 | — / — | −7 / −4 | −1.60 / +1.91 | 2024-01-16 | 2024-01-17 | −9 / −5 |
| 2024-02-12 | 2.132 | −0.22 / +0.68 | −3 / −4 | +3.32 / +2.26 | 2024-02-13 | 2024-02-14 | −3 / −11 |
| 2024-05-21 | 2.557 | +0.37 / +0.77 | −3 / −13 | +4.38 / +8.93 | 2024-05-22 | 2024-05-24 | −1 / −12 |
| 2024-12-23 | 2.427 | +1.55 / +1.07 | −3 / −13 | −3.07 / −3.56 | 2024-12-24 | 2024-12-26 | −3 / −10 |
| 2025-01-09 | 2.009 | +1.82 / −0.02 | −8 / −29 | +0.72 / −5.80 | 2025-01-10 | 2025-01-13 | −11 / −43 |
| 2025-02-12 | 2.071 | +0.12 / −1.42 | −1 / −51 | −2.81 / +8.57 | 2025-02-13 | 2025-02-14 | −5 / −50 |
| 2025-03-17 | 2.429 | −0.89 / −1.41 | −33 / −44 | +5.97 / +10.83 | 2025-03-18 | 2025-03-19 | −32 / −36 |
| 2026-12-16 | 2.853 | — / — | — / — | — / — | 2026-12-17 | 2026-12-18 | — / — |

Keeping the earliest completed 10y start and skipping all starts through its +60 mark, then repeating, leaves only 3 windows. Their starts were 2023-12-18, 2024-05-21, 2024-12-23, with +60 moves of −7, −13, −13 bp respectively. Large declines late in the cluster should receive less weight than a simple count implies.

## Sources and measurement

- The dated [receipts](t11_sources.csv) pin each public GitHub object and SHA-256. The common market files supply USDINR and Nifty. USDINR uses Fed H.10 at noon New York through 11 Dec 2026, then the last active hourly mark through 17:00 New York on 14–18 Dec. The 18 Dec mark is 17:00. Nifty uses local cash closes. These clocks differ.
- The debt-market dashboard reports FBIL MIBOR OIS. Require identified 6m, 1y and 5y buckets and compare 1y with 5y. Three incomplete or differently specified dates are excluded. All 30 values on 10 overlapping dates match the separate option-pricing archive. The dashboard's fallback reuses the last full curve and its previous quotes. All six fields repeated on 11 and 14–18 Dec, including mismatched previous quotes. These six rows are excluded.
- SovereignDesk supplies the RBI Money Market Operations history and FBIL G-sec semiannual par yields. The 10y is a par yield, distinct from the yield of a specific on-the-run issue. The isolated 2022 par marks are excluded. WhiteChair's FBIL snapshots match both tenors at the 19 Oct 2026 join and extend to 18 Dec. The archive captured the 18 Dec valuation on 19 Dec at 00:58 UTC. The source gives the local valuation date without an intraday quote time. No par observation was available for 1 or 14 Dec. The 2y changed by −46 bp between the observed marks on 11 and 15 Dec, which affects the short-window state. Earlier missing vol and trend inputs reflect warm-up. No matching CFTC leveraged-funds series was available for these assets.
- Positive RBI net injection measures a funding deficit. Use item F, the stock outstanding **including** that day's operations, divided by 100,000 to convert crore to ₹tn. The RBI transcript archive confirms all eight mature ₹2tn starts and seven overlapping dates in October, then extends through 16 Dec. The 17 Dec observation is from a secondary release summary in exchange-circulars, dated 18 Dec 09:00 IST (RBI 64215). Direct source confirmation remains outstanding.
