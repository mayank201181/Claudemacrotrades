# Observation order and round-trip assumptions

Read down for the usual UTC sequence. Each row uses the latest observation basis. Times tied at the same cut can see one another. Daylight saving, holidays and previous-day releases can change the order. The last two timestamps give the actual final observation and the modelled availability of the complete record in UTC.

The usual times are the UTC cutoffs still recorded in 2026 that account for at least 10% of observations among those clocks. See [all cuts](clocks.csv) for every combination, including shorter sessions and prefix sources, and [coverage](coverage.csv) for first dates, floors, costs and attribution by tier.

Cost is the **larger** of the fixed native-unit amount and the stated fraction of preceding mean true range. The fixed amount is twice the [A33 mapping](../../technicals/a33_cost_map.csv) when present or an explicit yield/VIX scenario. A zero fixed amount still incurs the range charge. See [protocol](frozen.md) for incomplete candles and IV buffers.

An asterisk marks an additional index. A dagger identifies delayed fixings and a double dagger marks limited-hour FX. The New York 17:00 buckets for these four currencies can contain an older final observation. Their earlier ECB records have their own clock.

| Usual UTC | Market | Last 2026 | Available | History from | Ranges | Floors used | Fixed cost | Range × |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 05:00, 06:00 | ASX 200 | 24 Dec 03:10 | 24 Dec 03:10 | 2000-04-03 | 6,754 | 0 | 3.474 | 6% |
| 05:30 | TAIEX | 24 Dec 05:30 | 24 Dec 05:30 | 2000-01-04 | 6,615 | 0 | 21.293 | 6% |
| 06:00 | Japan 10y † | 24 Dec 06:00 | 25 Dec 01:00 | 2000-01-04 | 0 | 97 | 0.5 | 6% |
| 06:00, 07:00 | Australia 10y † | 16 Dec 06:00 | 18 Dec 04:00 | 2000-01-04 | 0 | 0 | 0.5 | 6% |
| 06:30 | KOSDAQ ∗ | 24 Dec 06:30 | 24 Dec 06:30 | 2000-10-16 | 6,454 | 0 | 0 | 6% |
| 06:30 | KOSPI | 24 Dec 06:30 | 24 Dec 06:30 | 2000-01-04 | 6,642 | 0 | 0 | 6% |
| 06:30 | Nikkei 225 | 25 Dec 06:30 | 25 Dec 06:30 | 2000-01-04 | 6,607 | 0 | 29.585 | 6% |
| 06:30 | TOPIX | 25 Dec 06:30 | 25 Dec 06:30 | 2004-04-01 | 5,562 | 0 | 0 | 6% |
| 07:00 | CSI 300 | 25 Dec 07:00 | 25 Dec 07:00 | 2006-08-01 | 4,954 | 0 | 0 | 6% |
| 07:00 | SHCOMP ∗ | 25 Dec 07:00 | 25 Dec 07:00 | 2000-01-04 | 6,533 | 0 | 0 | 6% |
| 08:00 | HSCEI | 24 Dec 04:00 | 24 Dec 04:00 | 2000-01-03 | 6,649 | 0 | 0 | 6% |
| 08:00 | Hang Seng | 24 Dec 04:00 | 24 Dec 04:00 | 2000-01-03 | 6,649 | 0 | 6.031 | 6% |
| 08:50 | JCI | 23 Dec 08:50 | 23 Dec 08:50 | 2000-01-04 | 6,541 | 0 | 0 | 6% |
| 09:00 | STI | 24 Dec 09:00 | 24 Dec 09:00 | 2000-01-03 | 6,752 | 0 | 0 | 6% |
| 09:00, 10:00 | Germany 10y † | 23 Dec 10:00 | 23 Dec 16:30 | 2000-01-03 | 0 | 0 | 0.5 | 6% |
| 09:00, 10:00 | Germany 2y † | 23 Dec 10:00 | 23 Dec 16:30 | 2000-01-03 | 0 | 40 | 0.5 | 6% |
| 10:00 | Nifty | 24 Dec 10:00 | 24 Dec 10:00 | 2007-09-17 | 4,727 | 0 | 45 | 6% |
| 10:00 | SENSEX ∗ | 24 Dec 10:00 | 24 Dec 10:00 | 2000-01-03 | 6,651 | 0 | 0 | 6% |
| 15:00, 16:00 | TTF | 24 Dec 12:00 | 24 Dec 22:00 | 2017-10-23 | 1,758 | 0 | 0 | 6% |
| 15:30, 16:30 | AEX ∗ | 24 Dec 13:05 | 24 Dec 13:05 | 2000-01-03 | 6,900 | 0 | 0 | 6% |
| 15:30, 16:30 | CAC ∗ | 24 Dec 13:05 | 24 Dec 13:05 | 2000-01-03 | 6,896 | 0 | 0 | 6% |
| 15:30, 16:30 | DAX | 23 Dec 16:30 | 23 Dec 16:30 | 2000-01-03 | 6,852 | 0 | 0 | 6% |
| 15:30, 16:30 | Euro Stoxx 50 | 24 Dec 16:30 | 24 Dec 16:30 | 2007-03-30 | 4,941 | 0 | 0 | 6% |
| 15:30, 16:30 | FTSE 100 | 24 Dec 12:30 | 24 Dec 12:30 | 2000-01-04 | 6,817 | 0 | 0 | 6% |
| 15:30, 16:30 | IBEX ∗ | 24 Dec 13:00 | 24 Dec 13:00 | 2000-01-03 | 6,865 | 0 | 0 | 6% |
| 15:30, 16:30 | SMI ∗ | 23 Dec 16:30 | 23 Dec 16:30 | 2000-01-04 | 6,770 | 0 | 0 | 6% |
| 15:30, 16:30 | UK 10y † | 17 Dec 16:30 | 18 Dec 13:00 | 2000-01-04 | 0 | 0 | 0.5 | 6% |
| 17:00, 18:00 | Copper | 24 Dec 17:00 | 24 Dec 22:00 | 2000-08-30 | 6,115 | 0 | 0 | 4% |
| 18:30, 19:30 | Brent | 24 Dec 17:00 | 24 Dec 22:00 | 2007-07-30 | 4,666 | 0 | 0.034509 | 6% |
| 18:30, 19:30 | US natural gas | 24 Dec 17:00 | 24 Dec 22:00 | 2000-01-04 | 5,741 | 0 | 0 | 6% |
| 18:30, 19:30 | WTI | 24 Dec 17:00 | 24 Dec 22:00 | 2000-01-04 | 6,314 | 0 | 0.035607 | 6% |
| 19:00, 20:00 | US 10y | 24 Dec 19:00 | 24 Dec 19:00 | 2000-01-03 | 6,736 | 0 | 0.25 | 6% |
| 19:00, 20:00 | US 30y | 24 Dec 19:00 | 24 Dec 19:00 | 2000-01-03 | 6,736 | 0 | 0.25 | 6% |
| 19:00, 20:00 | US 5y | 24 Dec 19:00 | 24 Dec 19:00 | 2000-01-03 | 6,735 | 0 | 0.25 | 6% |
| 19:30, 20:30 | US 2y † | 24 Dec 19:00 | 24 Dec 23:00 | 2000-01-03 | 0 | 0 | 0.25 | 6% |
| 20:00, 21:00 | DJI ∗ | 24 Dec 18:00 | 24 Dec 18:00 | 2000-01-03 | 6,786 | 0 | 0 | 6% |
| 20:00, 21:00 | Nasdaq 100 | 24 Dec 18:00 | 24 Dec 18:00 | 2000-01-03 | 6,786 | 0 | 0 | 6% |
| 20:00, 21:00 | Russell 2000 | 24 Dec 18:00 | 24 Dec 18:00 | 2000-01-03 | 6,786 | 0 | 0 | 6% |
| 20:00, 21:00 | S&P 500 | 24 Dec 18:00 | 24 Dec 18:00 | 2000-01-03 | 6,786 | 0 | 0.6792 | 6% |
| 20:00, 21:00 | SOX ∗ | 24 Dec 18:00 | 24 Dec 18:00 | 2000-01-03 | 6,785 | 0 | 0 | 6% |
| 20:00, 21:00 | TSX ∗ | 24 Dec 18:00 | 24 Dec 18:00 | 2000-01-04 | 6,767 | 0 | 0 | 6% |
| 20:15, 21:15 | VIX | 24 Dec 18:15 | 24 Dec 18:15 | 2003-09-22 | 5,853 | 0 | 0.2 | 6% |
| 21:00 | Bovespa | 23 Dec 21:00 | 23 Dec 21:00 | 2000-01-03 | 6,685 | 0 | 0 | 6% |
| 21:00 | MXX ∗ | 24 Dec 21:00 | 24 Dec 21:00 | 2000-01-03 | 6,772 | 0 | 0 | 6% |
| 21:00, 22:00 | AUDUSD | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-03 | 6,992 | 0 | 0.00022083 | 4% |
| 21:00, 22:00 | EURUSD | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-03 | 6,983 | 0 | 0.00013479 | 4% |
| 21:00, 22:00 | GBPUSD | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-03 | 6,990 | 0 | 0.00022036 | 4% |
| 21:00, 22:00 | Gold | 24 Dec 19:00 | 24 Dec 19:00 | 2000-01-04 | 6,034 | 0 | 0 | 4% |
| 21:00, 22:00 | NZDUSD | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-03 | 6,984 | 0 | 0.00022766 | 4% |
| 21:00, 22:00 | Silver | 24 Dec 19:00 | 24 Dec 19:00 | 2000-01-04 | 3,185 | 0 | 0 | 4% |
| 21:00, 22:00 | USDBRL | 23 Dec 22:00 | 23 Dec 22:00 | 2000-01-13 | 691 | 0 | 0 | 6% |
| 21:00, 22:00 | USDCAD | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-03 | 6,989 | 0 | 0.00032539 | 4% |
| 21:00, 22:00 | USDCHF | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-03 | 6,992 | 0 | 0.00023147 | 4% |
| 21:00, 22:00 | USDCNH | 24 Dec 22:00 | 24 Dec 22:00 | 2011-02-07 | 4,082 | 678 | 0.00087018 | 6% |
| 21:00, 22:00 | USDIDR ‡ | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-03 | 613 | 54 | 5.879 | 6% |
| 21:00, 22:00 | USDINR ‡ | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-13 | 713 | 573 | 0.0088732 | 6% |
| 21:00, 22:00 | USDJPY | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-03 | 6,981 | 0 | 0.019761 | 4% |
| 21:00, 22:00 | USDKRW | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-03 | 695 | 0 | 1.5574 | 6% |
| 21:00, 22:00 | USDMXN | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-03 | 5,700 | 0 | 0 | 6% |
| 21:00, 22:00 | USDMYR ‡ | 24 Dec 22:00 | 24 Dec 22:00 | 2005-07-22 | 680 | 210 | 0.010235 | 6% |
| 21:00, 22:00 | USDNOK | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-03 | 6,061 | 0 | 0.0054522 | 4% |
| 21:00, 22:00 | USDPHP ‡ | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-03 | 717 | 22 | 0.015619 | 6% |
| 21:00, 22:00 | USDSEK | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-03 | 6,062 | 0 | 0.0054143 | 4% |
| 21:00, 22:00 | USDSGD | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-03 | 5,730 | 7 | 0.00037733 | 6% |
| 21:00, 22:00 | USDTHB | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-03 | 5,685 | 85 | 0.025925 | 6% |
| 21:00, 22:00 | USDTWD | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-03 | 703 | 465 | 0.0061095 | 6% |
| 21:00, 22:00 | USDZAR | 24 Dec 22:00 | 24 Dec 22:00 | 2000-01-03 | 5,699 | 0 | 0 | 6% |

The history column includes earlier references. Range and floor counts sum all bases. Sourcing and clock caveats are in the [FX](fx_notes.md), [yield and commodity](curves_notes.md) and [calendar](calendar_notes.md) notes.

Scheduled closures can differ from the exchange-calendar proxy. The screen compares the last observation with each calendar separately. A feed that has stopped publishing does not become current because it has five historical observations.
