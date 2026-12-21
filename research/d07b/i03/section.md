# 3 · Gold after a rise in US real yields

**B · Lean long through January with defined risk.** Gold gained in all five holdout windows, averaging +6.19% net. Comparable December dates already offered +3.62%. The difference falls short of the matched-date test. The zero-return test survives [joint BH](../variants.csv) at q = 0.016. To upgrade, I would need the same rule to beat both nulls at 5% as new eligible Decembers enter, with the other [grade conditions](../rules.md) intact.

## This week

- **The yield condition is met.** Friday 18 Dec 2026 US 10y real closed at 2.84%, +23 bp over 63 observations from 17 Sep and −4 bp over 21. Friday is the eligible yield mark for Monday 21 Dec. Friday’s GC=F close was **$3,677.90/oz**. The tested window starts at Monday’s still-unobserved close and runs to January’s final close.
- **The momentum match is missing.** Gold fell 1.76% over five sessions and 1.71% over 21, with z = −0.12. All four historical 63-up / 21-down yield combinations had gold z > +1. That would take a Monday close above roughly $3,931.63, up 6.90% from Friday. Only the broader z ≤ +1 comparison fits Friday’s price state.
- **The upside risk is funds chasing a rebound.** Managed money was net long 106,910 COMEX contracts on 16 Dec, up 8,059 on the weekly comparison but only at the 27th percentile in three years, released 18 Dec. This measures futures positioning. I have no dated option-implied consensus. [Current inputs](current.csv) · [Public market receipts](../code/market_sources.csv)
- **I would price a 29 Jan 2027 XAUUSD 100% / 104% call spread** struck off entry spot. Capping the debit at one third of width risks 1.33% for up to 2.67% of spot notional before execution costs. Those are limits, without a live premium or option backtest. I would abandon the lean on the [D07](https://github.com/mayank201181/Claudemacrotrades/blob/f580dbf56997dcdec98ad019a99623f5df4f688e/research/d07/code/t11_gold.md) combination of real yields above December’s 2.95% high and GC=F below the $3,627.70 closing low.

## What survives

Long GC=F from the last observed close **before 22 Dec** to the last close of the next January, 25–27 sessions. Compare the strictly prior US real yield with 63 observations earlier. Net return in %, entry years shown. The original scan included the recent years. This split measures stability after selection.

| Rising yield | Positive | Hit rate | Median | Mean | HAC t | Matched rank | Shuffled rank |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1975–99 proxy | 4/10 | 40% | −1.17 | +2.12 | 0.49 | 61.0 | 80.8 |
| In sample, 2000–16 | 9/10 | 90% | +4.98 | +5.16 | 2.88 | 93.1 | 98.9 |
| Holdout, 2017–25 | 5/5 | 100% | +5.68 | +6.19 | 11.95 | 93.0 | 97.4 |
| All direct, 2000–25 | 14/15 | 93% | +5.68 | +5.51 | 4.62 | 97.2 | 100.0 |

![Annual gold returns and the exact matched December comparison](../charts/i03.png)

- **Different benchmarks explain the apparent conflict.** Held returns ranged from +5.22% to +8.14%, so the 60-calendar-day HAC standard error is just 0.52 percentage points. The one-sided test against zero gives p = 0.00014. Among 1,000 draws per null, shuffled dates averaged +1.60% (p = 0.027) and month/weekday matches +3.58% (p = 0.071).
- **Counting all possible matched sets also puts p above 5%.** The [four matched cells](cells.csv) allow 36 × 35 × 34 × C(34,2) combinations after preserving holding length. [Enumerating the same comparison](matched_exact.csv) gives a mean of +3.62% and 2,029,948 of 24,033,240 sets at least as good as the holdout (p = 0.0845). Those are combinations of just 105 alternative closes across nine Decembers. Windows starting on 56 of those dates overlap a held exposure and can share the January move. Both calculations miss 5%.
- **Dropping the best year leaves the direct mean at +4.78% on 14.** Removing the best holdout leaves +5.71% on four. Net means by entry decade were +8.95%, +3.33% and +6.71% for the 2000s, 2010s and 2020s (n = 4, 8, 3). Five-session gains preceded +6.66% on seven versus +4.49% on eight flat/down entries. All five wins below the 50- and 200-session means came in 2012–16, entirely in sample. Three of 15 paths closed at least 2% under entry, worst −5.03% before costs. [All splits](robustness.csv)

### Six registered variants

Each row reserves its own last 30% rounded up. These windows overlap across rows. Bold q values pass joint BH at 10%. The high-z variant has only two holdouts, so its adjusted input p is 1. [Full sample and null statistics](summary.csv) · [Joint adjustment](../variants.csv) · [Event ledger](events.csv)

| Window or condition | In sample, hits and mean | Held, hits and mean | Held median | Held t | Matched p | Shuffled p | BH q |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rising, primary | 9/10 +5.16% | 5/5 +6.19% | +5.68% | 11.95 | .071 | .027 | **.016** |
| Rising, z > +1 | 2/2 +9.42% | 2/2 +5.45% | +5.45% | 23.74 | .254 | .109 | 1.000 |
| Rising, z ≤ +1 | 6/7 +3.71% | 4/4 +6.72% | +6.56% | 12.60 | .082 | .022 | **.031** |
| Every December | 13/18 +4.07% | 6/8 +3.86% | +5.45% | 2.84 | .428 | .095 | .158 |
| Flat or falling | 3/7 +2.29% | 2/4 +1.39% | +0.08% | 0.68 | .864 | .591 | .998 |
| Rising, fixed April | 7/9 +5.09% | 4/4 +5.61% | +5.70% | 10.94 | .016 | .019 | **.031** |

## Two limits on interpretation

**Unadjusted nearby gold can include roll gaps.** The [pysystemtrade cost files](prior_receipts.csv) imply USD 0.096/oz each way plus USD 2.47 per 100 oz per side. Allow USD 0.2414/oz per round trip, doubled to USD 0.4828 for a possible nearby roll. This lowers the holdout mean from +6.22% to +6.19% but cannot remove a jump between contracts. Holding one April contract through the same dates turns 2012 from +0.06% to −0.03%. Its stronger secondary test cannot upgrade the primary. The fixed-contract holdout covers 2016, 2017, 2018 and 2022. The archive ends in March 2024 and its file timestamps do not establish a common execution cut. [Calendar and missing marks](calendar.csv) · [Control coverage](control_coverage.csv)

**1975–99 measures a different exposure.** The [prior literature](prior_research.csv) documents turn-of-year seasonality and dates the daily fitted TIPS curve to 1999. Earlier, use London PM USD gold with one round-trip cost as a proxy and subtract two-month-lagged year-on-year CPI from nominal 10y yields. The +37.97% window beginning Dec 1979 drives the mean. Excluding it leaves −1.87%. Fixed April gained in only 2/10. The [signal audit](proxy_audit.csv) shows the proxy and TIPS rose together in 1999 but agreed on rise versus no rise in only 12/23 subsequent entries through 2022. This earlier result has little power to validate or refute the TIPS condition. [Inputs](sources.csv) · [Frozen specification](rules.md) · [Commit and blob](../freeze.csv)

## Sources wanted

- Executable gold spreads through history, uniform contract marks for 2024–25 entries, real-time vintages of fitted yields and a current Jan option spread. No observed TIPS curve spans 1975–98.
- The [search log](prior_receipts.csv) records SSRN search failure (500), NBER full text (403, abstract available), AQR’s missing page and FRED metadata requests (503). None supplied market observations.
