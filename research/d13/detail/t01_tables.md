# Weekend oil reports | audit and splits

The analysis counts report weekends once. [Event rules](oil_sources.md) · [Prices, rolls and states](t01_oil.csv) · [Asia](t01_asia.csv) · [Full conditional tables](t01_splits.csv) · [Pre-close targets](t01_state.csv) · [Additional 2005–25 oil and gold quote checks](t01_quotes.md).

### Reopening and retention

Nonzero signed gap = Monday-session open less Friday close. At each close, retained % = 100 × (close − Friday close) / gap. Negative values cross back through Friday’s mark. Tiny denominators can dominate. Medians show value (n) · base (n), counts show cases · base. The base includes all eligible weekends on the same clock and, where indicated, the same gap restriction. Both directions count.

| Daily mark | % kept Mon | % kept Tue | Kept ≥ half Mon | Kept ≥ half Tue |
|---|---:|---:|---:|---:|
| WTI all gaps | +121.42 (61) · +120.34 (918) | +256.16 (58) · +132.67 (864) | 39/61 · 520/918 | 39/58 · 476/864 |
| WTI abs ≥0.5% | +70.71 (25) · +109.46 (251) | +194.75 (25) · +129.27 (237) | 16/25 · 154/251 | 18/25 · 139/237 |
| WTI up ≥1% | +70.71 (13) · +101.20 (58) | +160.78 (13) · +80.77 (55) | 10/13 · 38/58 | 10/13 · 32/55 |
| WTI up ≥1% before 2026 | +70.71 (5) · +104.81 (42) | +67.72 (5) · +67.72 (39) | 3/5 · 26/42 | 4/5 · 22/39 |
| WTI up ≥1% in 2026 | +86.38 (8) · +78.29 (16) | +175.66 (8) · +127.63 (16) | 7/8 · 12/16 | 6/8 · 10/16 |
| Brent all gaps | +89.12 (62) · +92.31 (913) | +181.58 (59) · +93.91 (874) | 37/62 · 507/913 | 40/59 · 463/874 |
| Brent abs ≥0.5% | +97.90 (26) · +91.73 (302) | +181.19 (24) · +80.84 (286) | 18/26 · 185/302 | 19/24 · 157/286 |
| Brent up ≥1% | +92.89 (10) · +72.16 (58) | +160.26 (10) · +32.58 (55) | 8/10 · 34/58 | 9/10 · 26/55 |
| Brent up ≥1% before 2026 | +98.66 (4) · +69.29 (44) | +190.31 (4) · +30.00 (41) | 4/4 · 25/44 | 4/4 · 18/41 |
| Brent up ≥1% in 2026 | +92.89 (6) · +89.86 (14) | +160.26 (6) · +108.88 (14) | 4/6 · 9/14 | 5/6 · 8/14 |

### Ten Brent gaps of at least 1% with completed Tuesday marks

**THIN.** At least half remained at Tuesday’s close, timestamped reports 5/5 vs 26/55 (2.4% chance of at least 5), day-only reports 4/5 vs 26/55 (15.5% chance of at least 4). The chance references assume independent draws. Only the Abqaiq case had a verified physical cut in this subset. Nine remain unknown. A timestamp identifies a report in the archive and may follow the initial news.

Prices are cumulative % from Friday’s close to the Monday-session daily open, Monday close and Tuesday close. H1 is separate, from Friday 17:00 NY to Sunday 19:00 NY. The retained fraction uses the daily open. The [ledger](../data/oil_events.csv) provides evidence by date.

| Monday | Report and precision | Open % | H1 % | Mon % | Tue % | Gap kept Tue |
|---|---|---:|---:|---:|---:|---:|
| 2009-01-05 | Agip pipeline sabotaged, Nigeria · timed | +2.75 | — | +5.78 | +7.72 | +280.6% |
| 2010-02-08 | Militants claim Shell pipeline disabled · day only | +1.11 | — | +0.75 | +3.65 | +329.9% |
| 2014-10-20 | Saudi pipeline fire after shots at patrol · day only | +1.99 | — | +1.02 | +1.99 | +100.0% |
| 2019-09-16 | Abqaiq and Khurais struck · day only | +11.26 | — | +14.61 | +7.19 | +63.9% |
| 2026-04-20 | Tanker fired upon off Oman · timed | +6.45 | — | +5.64 | +8.96 | +138.9% |
| 2026-06-08 | Gunfire at four tankers in Hormuz · day only | +2.59 | +2.59 | +1.25 | -1.76 | -68.0% |
| 2026-06-29 | Kiku struck in Hormuz · timed | +1.64 | -0.20 | +1.61 | +1.29 | +78.8% |
| 2026-07-13 | Container ship hit in Hormuz · timed | +2.68 | +3.22 | +9.59 | +11.47 | +427.5% |
| 2026-07-20 | IRGC claims two tanker mine strikes · day only | +1.03 | +3.25 | +1.27 | +3.30 | +319.8% |
| 2026-09-14 | Projectile strike in Hormuz · timed | +2.18 | +2.86 | +1.02 | +3.96 | +181.6% |

### Friday close to Monday close by report and state

Each cell is up/observed · all up/all observed. No prints are inferred for unknown states. Late December uses Monday 18–31 Dec. The dedicated late-December denominator uses those dates only. The CSV also gives the full sample. THIN at n ≤ 10. Late-December story unknown.

| Split | WTI up | Brent up | WTI median % | Brent median % |
|---|---:|---:|---:|---:|
| all | 29/64 · 472/950 | 33/65 · 454/950 | -0.12 (64) · -0.01 (950) | +0.01 (65) · -0.05 (950) |
| confirmed yes | 3/6 · 472/950 | 4/6 · 454/950 | +0.62 (6) · -0.01 (950) | +1.39 (6) · -0.05 (950) |
| confirmed no | 17/40 · 472/950 | 20/39 · 454/950 | -0.12 (40) · -0.01 (950) | +0.01 (39) · -0.05 (950) |
| confirmed unknown | 9/18 · 472/950 | 9/20 · 454/950 | -0.16 (18) · -0.01 (950) | -0.17 (20) · -0.05 (950) |
| cut yes | 6/10 · 472/950 | 6/11 · 454/950 | +0.06 (10) · -0.01 (950) | +0.06 (11) · -0.05 (950) |
| cut no | 2/8 · 472/950 | 2/9 · 454/950 | -1.44 (8) · -0.01 (950) | -1.17 (9) · -0.05 (950) |
| cut unknown | 21/46 · 472/950 | 25/45 · 454/950 | -0.07 (46) · -0.01 (950) | +0.23 (45) · -0.05 (950) |
| week > 0 | 17/32 · 472/950 | 20/34 · 454/950 | +0.09 (32) · -0.01 (950) | +0.44 (34) · -0.05 (950) |
| week <= 0 | 12/32 · 472/950 | 13/31 · 454/950 | -0.58 (32) · -0.01 (950) | -0.34 (31) · -0.05 (950) |
| month > 0 | 13/28 · 472/950 | 18/30 · 454/950 | -0.25 (28) · -0.01 (950) | +0.83 (30) · -0.05 (950) |
| month <= 0 | 16/35 · 472/950 | 14/32 · 454/950 | -0.05 (35) · -0.01 (950) | -0.27 (32) · -0.05 (950) |
| ma50 > 0 | 15/32 · 472/950 | 15/27 · 454/950 | -0.12 (32) · -0.01 (950) | +0.78 (27) · -0.05 (950) |
| ma50 <= 0 | 14/30 · 472/950 | 16/31 · 454/950 | -0.04 (30) · -0.01 (950) | +0.01 (31) · -0.05 (950) |
| ma200 > 0 | 16/33 · 472/950 | 19/35 · 454/950 | -0.09 (33) · -0.01 (950) | +0.23 (35) · -0.05 (950) |
| ma200 <= 0 | 10/20 · 472/950 | 10/20 · 454/950 | +0.05 (20) · -0.01 (950) | -0.12 (20) · -0.05 (950) |
| y2w > 0 | 9/17 · 472/950 | 10/19 · 454/950 | +0.14 (17) · -0.01 (950) | +0.66 (19) · -0.05 (950) |
| y2w <= 0 | 20/47 · 472/950 | 23/46 · 454/950 | -0.14 (47) · -0.01 (950) | -0.12 (46) · -0.05 (950) |
| y2m > 0 | 19/33 · 472/950 | 19/34 · 454/950 | +0.41 (33) · -0.01 (950) | +0.48 (34) · -0.05 (950) |
| y2m <= 0 | 9/30 · 472/950 | 13/30 · 454/950 | -0.98 (30) · -0.01 (950) | -0.40 (30) · -0.05 (950) |
| rv > 1 | 5/16 · 472/950 | 8/21 · 454/950 | -1.07 (16) · -0.01 (950) | -1.17 (21) · -0.05 (950) |
| rv <= 1 | 13/26 · 472/950 | 15/27 · 454/950 | -0.13 (26) · -0.01 (950) | +0.06 (27) · -0.05 (950) |
| OVX high | 12/28 · 472/950 | 14/27 · 454/950 | -0.49 (28) · -0.01 (950) | +0.78 (27) · -0.05 (950) |
| OVX low | 16/34 · 472/950 | 18/35 · 454/950 | -0.12 (34) · -0.01 (950) | +0.01 (35) · -0.05 (950) |
| prior OVX high vs same condition | 12/31 · 168/352 | 14/31 · 152/354 | -1.01 (31) · -0.10 (352) | -0.30 (31) · -0.33 (354) |
| prior OVX low vs same condition | 16/31 · 230/452 | 18/31 · 221/436 | +0.03 (31) · +0.03 (452) | +0.18 (31) · +0.03 (436) |
| Dec 18–31 vs same condition | 1/2 · 14/28 | 1/2 · 15/31 | -0.18 (2) · +0.00 (28) | -0.19 (2) · -0.03 (31) |
| other dates | 28/62 · 472/950 | 32/63 · 454/950 | -0.12 (62) · -0.01 (950) | +0.01 (63) · -0.05 (950) |
| prior to 2026 | 14/40 · 472/950 | 19/43 · 454/950 | -0.59 (40) · -0.01 (950) | -0.25 (43) · -0.05 (950) |
| 2026 only vs same condition | 15/24 · 26/41 | 14/22 · 24/39 | +0.87 (24) · +0.90 (41) | +0.84 (22) · +0.84 (39) |

### Independent intraday paths

Hourly open = first available print in Sunday 18:00–19:00 NY. Gap uses Friday 17:00 NY. The final observation of that hour is H1. SG = Monday 09:00 Singapore. Delay cost = signed extension in the direction of that gap, measured from open to H1 or SG, greater than max(0, directional reversal from open by Monday 17:00 NY). A report already known at Friday 17:00 is excluded. Counts compare with all usable hourly weekends. Matched opens use the daily Friday and Monday closes only when both open marks agree within one cent.

**THIN · Hourly gaps of at least +1% on their own clock.** Using Friday 17:00 NY through the Sunday 18:00 NY opening bar to qualify the gap, the first hour cost more than the Monday giveback on 0/6 vs 1/17 overall in Brent and 1/8 vs 2/16 overall in WTI. For Brent, a zero count in six draws has probability 69.5% at the hourly base. Only one of the six Brent gaps extended during the first hour. The corresponding count for all such openings was 4/17. [Dates and chances](t01_splits.csv) use the separate hourly gap filter. The Brent report dates differ from the daily selection. On 29 June 2026, for example, the daily gap was +1.64% and the hourly gap −0.29%.

| Market | Hourly gap % | H1 kept % | Cost > giveback H1 | Cost > giveback SG | H1 cost on matched opens |
|---|---:|---:|---:|---:|---:|
| WTI | +0.26 (22) · +0.18 (80) | +79.32 (22) · +76.62 (77) | 4/22 · 17/71 | 4/22 · 17/71 | 1/2 · 8/33 |
| Brent | +0.11 (21) · +0.11 (79) | +88.45 (21) · +76.00 (77) | 4/21 · 14/71 | 6/21 · 16/71 | 0/1 · 2/23 |

An opening print can be economically important. [EIA on Abqaiq](https://www.eia.gov/todayinenergy/detail.php?id=42675) gives ICE Brent $71.57 at the 15 Sep 2019 reopening and $67.00 within 23 minutes. The BZ daily open for 16 Sep is $67.00. A Brent Last Day contract and ICE Brent are distinct. No ICE hour mark is inferred. [Named February 2027 contracts](t01_february_contracts.csv) separately track December weekends over the WTI roll and show the intraday discrepancy even within a named contract.

### The 24 December starting mark

The [delivery-month check](t01_delivery.csv) compares each Yahoo close with the named February and March 2027 close at the identical label to one cent. The requested dates are 22–25 December New York. Each series ends on 24 December. The last intraday label is 13:00 NY, the provider’s bar timestamp. Exactly 51 common hourly observations are present, with blank 17:00 rows on the 22nd and 23rd. No return is calculated across those blanks. The right column covers 1–25 December on the same clock. These counts describe quote identity, with repeated marks, not independent events.

| Feed and delivery | Last generic | Last named | Equal closes on 22–25 Dec | Equal closes on 1–25 Dec |
|---|---:|---:|---:|---:|
| Brent daily, February | 90.80 | 90.80 | 3/3 | 18/18 |
| Brent hourly, February | 88.22 | 90.80 | 0/51 | 112/396 |
| Brent hourly, March | 88.22 | 88.22 | 51/51 | 284/396 |
| WTI daily, February | 80.93 | 80.93 | 3/3 | 3/18 |
| WTI hourly, February | 80.93 | 80.93 | 51/51 | 117/396 |

At the final Thursday mark, March less February Brent was −$2.58/bbl, or −2.84% of February. The two prices are contemporaneous. The generic daily series alone cannot fix the contract of a future hourly reopening. The February and March clocks must each start and finish in their own delivery. For WTI, the front series and the February-only history also differ over the five-session run-up because the generic daily contract changed on 22 Dec.

### Monday in Asia

Local stock indices use Friday close to Monday close. Others use Friday 15:00 to Monday 15:00 Singapore. Intraday is Monday 08:00–09:00 Singapore except INR 12:00–13:00. Positive is up in the printed quote. Each cell shows reports · all comparable dates. Holiday closures and absent endpoints stay blank.

| Asset | Weekend up | Weekend median % | First hour up | First hour median % |
|---|---:|---:|---:|---:|
| USDJPY | 38/76 · 578/1096 | +0.00 (76) · +0.03 (1096) | 36/77 · 541/1105 | -0.00 (77) · -0.00 (1105) |
| USDINR | 9/23 · 50/99 | -0.14 (23) · +0.00 (99) | 13/26 · 63/103 | +0.01 (26) · +0.02 (103) |
| USDKRW | 8/26 · 43/101 | -0.18 (26) · -0.08 (101) | 8/25 · 48/101 | -0.07 (25) · -0.01 (101) |
| Nikkei | 35/66 · 510/948 | +0.17 (66) · +0.10 (948) | 11/23 · 39/88 | -0.09 (23) · -0.10 (88) |
| KOSPI | 33/65 · 533/1014 | +0.04 (65) · +0.04 (1014) | 10/23 · 51/94 | -0.01 (23) · +0.06 (94) |
| Gold | 11/24 · 47/89 | -0.17 (24) · +0.09 (89) | 11/26 · 44/98 | -0.02 (26) · -0.03 (98) |
| US 10y future | 8/24 · 33/89 | -0.09 (24) · -0.09 (89) | 12/25 · 44/86 | +0.00 (25) · +0.01 (86) |

### Clocks and omissions

- Daily Brent comes from the [dated archive](https://github.com/abdoulayebalde-bit/exchange-rate-forecast/blob/63f20c4a27d983f38130eebf1e5e207479358b70/data/raw/Brent_Oil_Futures_Historical_Data.csv) through 2011 and Yahoo BZ=F thereafter. WTI uses CL=F. Daily closes proxy settlements. Exclude roll crossings by horizon using the [C33 calendar](https://github.com/mayank201181/Claudemacrotrades/blob/b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba/research/c33/roll_days.csv). The Monday move needs both Friday and Monday closes. Tuesday also needs Monday, Wednesday needs Tuesday. Year-crossing controls are excluded. Zero gaps cannot have retention ratios.
- All oil daily data, OVX and Treasury futures through 24 Dec 2026. Nikkei through 25 Dec. KOSPI, gold and FX observations used through 24 Dec. Yahoo hourly data start 30 Dec 2024 or later for local sessions. For USDJPY, OANDA completed minutes precede Yahoo from October 2026. Missing first minutes, indirect quotes, contract rolls and holidays all limit comparability. [Series audit](../data/market_dates.csv).
- State uses the last Friday mark, ECB same-date reference cross for FX. The US two-year control uses the latest prior US date to avoid intraday lookahead. OVX is Friday’s index vs the preceding 252 closes, a weekend context variable that can include news after the oil settlement. “Prior OVX” moves back one OVX session, with its own earlier 252-close median. Weekly and monthly moves use 5 and 21 closes, trend signs use 50 and 200 sessions, and RV is 20-day volatility over its prior 252-day median. CFTC leveraged funds are available for JPY, Nikkei and TY. Oil has no direct TFF series. Commodity managed money is a different population.
- [Nearest five](t01_nearest.csv) use the 24/25 Dec target, at least three common C12 blocks and completed price comparisons. The first five for each asset are ordered by distance. For oil, gap and Monday and Tuesday closes must all be available. The thin-case probability in the CSV is the one-direction binomial tail at the displayed reference rate. Clustering makes it illustrative.

### Sources wanted

Exchange first trades and 60-minute marks, ICE contracts and unbroken settlement histories, complete wire timestamps and independent throughput reports. Cboe OVX CSV was blocked (403), FRED graph returned 503, and Dukascopy oil minute requests timed out or returned 503. Expired January 2027 named Yahoo oil contracts returned 404. The Yahoo OVX index is used directly.
