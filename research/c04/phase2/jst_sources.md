# JST annual research archive

The [Jordà–Schularick–Taylor Macrohistory Database, release 6](https://www.macrohistory.net/database/) covers 18 countries from 1870 through 2020. The [staged release](https://github.com/mayank201181/Claudemacrotrades/blob/129a27a53f0e26708a1ac8dec02e5ee4936073f6/history/README.md) is a Stata file. The [R6 codebook](https://sfff5b3ac9317c4be.jimcontent.com/download/version/1676279836/module/9834516169/name/JST_documentationR6.pdf) describes national sources and changes in definition.

**Terms.** The database and any shared adaptations of it are subject to [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) and the [provider's terms](https://www.macrohistory.net/database/licence-terms/). Noncommercial research use only. Do not redistribute commercially. Preserve attribution, identify changes and share adaptations under the same terms. The original data, normalized panel and reconstructed index levels remain outside the repository.

**Attribution**

- Òscar Jordà, Moritz Schularick and Alan M. Taylor (2017). “Macrofinancial History and the New Business Cycle Facts.” *NBER Macroeconomics Annual 2016*, vol. 31, edited by Martin Eichenbaum and Jonathan A. Parker. Chicago, University of Chicago Press.
- Òscar Jordà, Katharina Knoll, Dmitry Kuvshinov, Moritz Schularick and Alan M. Taylor (2019). “The Rate of Return on Everything, 1870–2015.” *Quarterly Journal of Economics* 134(3), 1225–1298.
- Òscar Jordà, Björn Richter, Moritz Schularick and Alan M. Taylor (2021). “Bank Capital Redux: Solvency, Liquidity, and Crisis.” *Review of Economic Studies* 88(1), 260–286.

## Reference years and transformations

[The Python extractor](../code/history_jst.py) keys records by country ISO code and calendar year. A 1 January label denotes the annual reference period. Publication and revision dates are unknown. The panel preserves all 2,718 country-years. More recent data, national-account vintages and daily market quotations require separate sources.

| Annual file stem | R6 fields | Construction |
|---|---|---|
| GDPG | rgdpmad, pop | Percentage growth of real output per person times population. This estimates aggregate growth. See the parallel per-capita series when borders change. |
| INFL | cpi | Annual percent change in the domestic price index. Both growth measures require adjacent years. |
| INVEST | iy | Investment share of GDP in percent. It spans the economy. Business spending, technology investment and project commitments require different data. |
| DEBT | debtgdp | Public debt as a percent of GDP. Historical government coverage varies. |
| FISCAL | revenue, expenditure, gdp | Revenue less expenditure as a percent of nominal GDP. Negative means deficit. The sector and fiscal calendar vary across countries. |
| SHORT, LONG, SLOPE | stir, ltrate | Annual nominal rates converted from percent to basis points. Slope is long less short on the same country-year. Instruments and maturities vary. |
| FX | xrusd | Annual local currency units per US dollar, including fixed rates. Legacy national currency scales continue after monetary union. Several series then reflect the same currency. |
| HOUSE | hpnom | Direct nominal house price index. The housing total return includes rental income separately. |
| EQTR, HTR | eq_tr, housing_tr | Locally denominated nominal total return indices reconstructed within uninterrupted runs as described below. |

A series identifier is `JST_{ISO}_{stem}_A`. In the private `jst_panel.csv`, fields ending in `_pct` are percentage levels or percentage changes and `_bp` means basis points. Additional columns include per-capita output growth, population growth, unemployment, revenue and expenditure shares, current account, private loans and business loans as percentages of GDP. The credit measures use tloans and tbus. The panel also retains the source's crisis and peg flags. A missing flag stays missing. The annual files label positive price or index levels with `%` for relative changes, yields with `bp` and percentage indicators with `pp`.

## Return coverage and breaks

- Each uninterrupted run starts with a notional 100 immediately before the first observed annual return. For each valid observation multiply by one plus the supplied decimal return. No extra base-year row is written. A missing or flagged return breaks the run. The next valid observation starts a separate index. Never compare levels across runs. Use `equity_run` and `housing_run` in the private panel.
- The equity screen excludes observations flagged by eq_tr_interp, eq_capgain_interp or eq_dp_interp. The housing screen uses rent_ipolated and housing_capgain_ipolated. Seven equity and eight housing observations with otherwise available total returns were excluded. Publisher flags do not certify that every other historical observation was measured directly.
- Canada and Ireland lack both total-return series. The US dollar identity is omitted. The coverage file keeps those five empty entries and lists internal gaps explicitly. Across 216 possible histories, 211 have data. The two return indices contain 2,256 and 1,901 valid country-years respectively.
- Germany's 1923 hyperinflation creates extraordinary nominal CPI, equity and currency changes. They remain in the source data. Wartime breaks and changing borders can dominate annual output comparisons, including Germany in 1946 and 1991. A tiny early price level may reflect units after a currency reform. No values were clipped or carried forward.

Source SHA-256 is `b0ebb74a8d1b5b1bc9033fc46a6dcc578736afff8ce1e1086b7840f2649e79b3`. Independent re-extraction from the staged bytes reproduced all 213 private files.
