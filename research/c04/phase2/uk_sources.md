# UK historical series

The [Bank of England’s Millennium workbook, version 3.1](https://www.bankofengland.co.uk/statistics/research-datasets) supplies 23 monthly and 14 annual histories. The [staged source record](https://github.com/mayank201181/Claudemacrotrades/blob/129a27a53f0e26708a1ac8dec02e5ee4936073f6/history/README.md) identifies the workbook and its terms. This research uses public sector information licensed under the Open Government Licence. The workbook itself stays outside the research files.

**Read the dates as reference periods.** A month carries its first day and a year carries 1 January. Some values measure the entire period or its final day. Publication could occur later, sometimes centuries later for retrospective reconstructions. The workbook preserves historical estimates and changing instruments, with no complete real-time vintage history. Its sterling series are monthly or annual historical quotations. Daily 17:00 New York FX conventions do not apply.

## Monthly histories

Each identifier starts with `BOE_` and ends with `_M`. The letters below are Excel columns. A source composite can include estimation or interpolation performed by the publisher. The extractor adds no interpolated observations.

| Series | Sheet and columns | Observation basis and material breaks |
|---|---|---|
| BANK, TBILL, LIBOR3M | M9 C, T, AE | Month-end official rates under successive policy conventions, month-end Treasury bill allotment or discount rates and monthly mean three-month LIBOR. The policy series begins in November 1694. The workbook uses Gregorian dates throughout. |
| GILT | M10 AE | The historical medium-term series begins with estimates from quarterly bond yields. It moves to monthly gilt observations, then to 10-year redemption yields in 1963 and 10-year zero yields in 2003. |
| CONSOL | M10 K | Long-yield history from August 1753, combining multiple consol quotations. The last segment uses a 20-year spot yield from July 2015. Maturity, tax features and observation clocks change. |
| CORP, CREDIT | M11 AI, AJ | Reconstructed corporate yields and spreads. Early railway securities, changing corporate universes, different reference yields and interpolated periods limit direct comparisons. |
| SHARES, INDUSTRIAL | M13 X, W | Share prices exclude dividends. The long series starts in April 1709 with a small basket. The workbook chains successive indices and adopts FTSE All-Share from April 1962. The industrial series covers non-financial shares. Both use an April 1962 base of 100. |
| GBPUSD | M15 C, M14 O | US dollars per pound from January 1791. Historical observations mix month-end and average rates. M15 already links to M14 in its final segment. The last 12 common values match exactly. M14 adds only February and March 2017. |
| GBPCAD, GBPEUR, GBPDEM, GBPJPY, GBPCHF | M14 B, D, G, J, N | Monthly average foreign currency units per pound. The mark and euro remain separate. |
| NEER, REER | M14 U, W | BIS narrow nominal and real sterling indices, 2010 base 100. |
| CPI, PPI, WAGES | M6 S, K, Z | Unadjusted consumer prices with 2015 base 100, unadjusted wholesale and producer prices with 2010 base 100 and seasonally adjusted weekly earnings in pounds. |
| CPIYOY, PPIYOY | M6 S, K | Percentage change from the same calendar month one year earlier, requiring both observations. |
| IP | M1 E | Seasonally adjusted industrial production, 2012 base 100. An 84-month gap remains. |

## Annual histories

Annual identifiers end with `_A`. These observations remain separate from monthly data. The extractor uses A1 directly and retains the workbook's annual estimates.

| Series | A1 columns | Basis |
|---|---|---|
| CPI, CPIYOY | AO, AP | Historical consumer prices from 1209 and inflation from 1210. Early baskets, sources and geographical coverage change. |
| GDP, GDPYOY | L, M | Real factor-cost output from 1270, indexed to 2013, and annual growth. The composite links early England to later UK estimates. |
| UNEMP, OIL | AB, AM | Unemployment in percent and crude prices in US dollars per barrel. Labour estimates before 1855 are approximate. |
| GILT, CONSOL | AU, AV | Calendar-year mean medium and long yields. The longer annual series starts in 1703 with early government issues and perpetual annuities. |
| SHARES | AZ | Annual share index from 1700. A31 W uses its own earlier constituents and annual weights. |
| REALGBPUSD | BB | Annual CPI-based sterling-dollar index, 1913 base 100. |
| BALANCE, FISCAL, DEBT, CURRENT | BI, BT, BV, CC | Consolidated central bank balance sheet, public sector net lending, par public debt under workbook measure 1 and current account, each as a percentage of GDP. Coverage and borders change. Negative net lending denotes borrowing. |

The workbook's gold references describe holdings and flows. No gold price series was identified. No synthetic price was inferred.

## Data handling

The [Python extractor](../code/history_uk.py) reads cached numeric cells, checks worksheet labels, reconciles eleven M1 summary columns to the underlying observations and verifies annual inflation and growth against their levels. Detailed tabs often extend beyond the last month in M1. Coverage records each contributing range and any missing periods. A second extraction matched all 38 private files byte for byte.

- `bp` stores yield or spread levels in basis points, converted from percent or percentage points.
- `pp` stores the original indicator in percent. Its differences are percentage points.
- `%` identifies positive levels for relative moves. The stored observations retain their native units, including index points, exchange ratios and dollars per barrel.

Source SHA-256 is `4c23dd392a498691eac92659aec283fb43f28118bd80511dc87fc595974195eb`.
