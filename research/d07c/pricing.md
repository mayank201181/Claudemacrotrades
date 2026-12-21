# What would make the options worth pricing?

**The Korean vertical is closer to the target if March’s discount persists. Sterling’s modeled margin after a one-tenth upgrade is only half a pip.** All figures are scenario values at the 18 December 2026 reference marks. They are not executable quotes. [Price ledger](hurdles.csv) · [Recalculation and independent integration](code/hurdles.py)

## Gold and Korea

Hold the ATM vol fixed. Vary the volatility of the call sold against it by two vol points either way. The figures in the middle are all-in debits as a percentage of spot notional. The last two columns solve for the upper strike’s volatility at a one-third-width debit, including costs.

| Call spread | Forward per 100 spot | ATM vol | Wing −2 | Flat | Wing +2 | Required wing vol | Required premium over ATM |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gold 100/104 | 100.00 | 27.12 | 1.87% | 1.63% | 1.39% | 29.58 | +2.46 |
| KOSPI 100/110 | 100.00 | 44.17 | 4.17% | 3.81% | 3.44% | 46.74 | +2.57 |
| KOSPI 200 basis sensitivity | 98.95 | 44.17 | 3.98% | 3.63% | 3.27% | 45.80 | +1.63 |

- **Gold.** The [18 December GVZ](gold/current.csv) is a proxy for short-dated GLD implied volatility. Apply it to the 39 days from the 21 December entry through 29 January 2027, ACT/365, plus 5 bp. Higher vol at the strike sold reduces the net debit. At the 27.12 ATM assumption, even two points of rich upside would leave the spread above the 1.33% budget.
- **Korea.** Use [18 December VKOSPI](korea/option_marks.csv) over 60/252 years and 10 bp of assumed execution cost. The base model sets forward equal to spot. The [18 December KOSPI 200 close of 790.88 and March future of 782.55](korea/positioning.csv) instead imply a ratio of 0.98947. Applying that ratio reduces the flat debit by about 18 bp. The indicated spread still misses the 3.33% ceiling. A real quote needs the appropriate forward, strike vols and tenor. The March future and the 60-session cash test have different expiries and underlyings.
- **Sizing.** At exactly one third of width the maximum gain is twice the debit. The price limits are prospective judgments. Repricing the historical sample only at unusually attractive debits would introduce another selection decision.

## EURGBP

The [one-tenth holdout](uk/option_summary.csv) translates to 7.61 pips of mean expiry intrinsic at the 18 December spot reference. Removing its best payoff leaves 4.77 pips. Flat annualized volatility of **3.95%** and **2.19%**, respectively, equates the all-in debit to those amounts. The [model illustration](uk/scenario.csv) uses 3.62%, costing 7.10 pips. That leaves 0.51 pip against all six observations and a shortfall of 2.33 pips ex best. The historical spread itself lost 3.44 pips on average at the then-prevailing model inputs. The historical P&L and the current normalized hurdle answer different questions.

The ATM/99.5% EUR put spread starts at 07:30 UTC on 22 December and needs a bespoke 17:00 NY expiry. Use 870 minutes of a 24-hour trading day, 252 days per year, zero carry, an assumed total 1.2 pips of charges and Friday’s EURGBP 0.83542. The implied break-even spot of 0.83471 moves with the entry and premium. An early NY cut shortens the trade by seven hours. Even for the much stronger data package in the [decision sheet](uk/tuesday.md), my discretionary limit is 17% of width including costs. At the reference spot that is 7.10 pips, implying up to 4.88R. There are too few large surprises to estimate a fair premium for that scenario.

## Conventions

All option calculations use undiscounted Black prices. All hypothetical wing moves, forward sensitivities and price limits in this sheet are logged as current scenarios. They add no dated return series, signal filter or directional claim to the joint tests. The mark-to-expiry tests at historical entry conditions remain in the [registered family](variants.csv.gz).
