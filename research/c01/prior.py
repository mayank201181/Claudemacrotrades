"""Render the C01 evidence register and the PRIOR RESEARCH section.

Run with Python 3.10+, no credentials or network. The cited texts were opened through
Exa on 2026-12-14 UTC. This is a curated bibliography, not a scraper. Access
describes what was visible at review time. The additional link, when present,
supports the sample, version or publication metadata. No outside code was run.
"""

from __future__ import annotations

import csv
from pathlib import Path
from urllib.parse import urlsplit


HERE = Path(__file__).resolve().parent
FIELDS = (
    "title", "authors", "year", "URL", "sample", "method", "headline_result",
    "comparison", "access", "locator", "supporting_URL", "id",
)
ROWS: list[dict[str, str]] = []
PAPER = "opened paper, cited sections"
ABSTRACT = "opened abstract only"
CODE = "opened public repository README, results not independently reproduced"
SHANG = "https://edwards.usask.ca/centres/csfm/_files/papers2011/2a-Macroeconomic%20Factors%20and%20the%20Cross-Section%20of%20Commodity%20Returns,%20H.%20Shang.pdf"


def add(key, title, authors, year, url, sample, method, finding, comparison,
        access, locator, support=""):
    """Keep records one physical line each and reject missing or duplicate citations."""
    values = (title, authors, str(year), url, sample, method, finding, comparison,
              access, locator, support, key)
    if any((not value and name != "supporting_URL") or "\n" in value
           for name, value in zip(FIELDS, values, strict=True)):
        raise ValueError(key)
    if any(row["id"] == key or row["URL"] == url for row in ROWS):
        raise ValueError(f"Duplicate {key}")
    for link in (url, support):
        if link and (not urlsplit(link).netloc or urlsplit(link).scheme != "https"):
            raise ValueError(link)
    ROWS.append(dict(zip(FIELDS, values, strict=True)))


# Regime sensitivity, retrospective classification and dynamic factor allocation
add("IMR", "Exploring Macroeconomic Sensitivities: How Investments Respond to Different Economic Environments",
    "Antti Ilmanen, Thomas Maloney, Adrienne Ross", 2014,
    "https://www.aqr.com/-/media/AQR/Documents/Journal-Articles/JPM-Exploring-Macro-Economic-Sensitivities.pdf",
    "1972–2013, US macro data and asset-class and style portfolios",
    "Compare Sharpe ratios by contemporaneous macro state using annual observations sampled quarterly.",
    "Style premia showed less sensitivity than conventional asset premia. Diversification reduced variation across environments.",
    "Replicates the question of state sensitivity. C01 needs information known before entry and an incremental return for each signal.",
    PAPER, "Introduction and Exhibit 1")

add("CLOCK", "The Investment Clock",
    "Trevor Greetham, Michael Hartnett (Merrill Lynch)", 2004,
    "https://ks3-cn-beijing.ksyun.com/attachment/114caaf9991619a15e81a0a4b590837f",
    "US monthly observations, April 1973–July 2004 as reported, differing asset benchmarks",
    "Sort real total returns using retrospective OECD output-gap turning points, ISM timing and headline CPI.",
    "The relative performance of bonds, stocks, commodities and cash varied by growth and inflation phase.",
    "Replicates the four-way comparison. Retrospectively dated turns cannot establish a live CLI and CPI timing effect.",
    "opened report on third-party mirror", "Highlights, sections 3–4 and Tables 3–4")

add("BSVV", "Investing in Deflation, Inflation, and Stagflation Regimes",
    "Guido Baltussen, Laurens Swinkels, Bart van Vliet, Pim van Vliet", 2023,
    "https://doi.org/10.1080/0015198x.2023.2185066",
    "January 1875–December 2021 macro history, country and factor coverage varies",
    "Compare asset and factor returns across inflation levels and stagflation episodes.",
    "High inflation, especially stagflation, hurt real equity and bond returns. Factor premia partly offset those losses.",
    "Inflation levels differ from the six-month change in CPI inflation. Long-run real returns do not establish a short-horizon timing effect.",
    PAPER, "Financial Analysts Journal 79(3), abstract and Figure 1A")

add("VZ", "Time-Varying Factor Allocation",
    "Stefan Vincenz, Tom Oskar Karl Zeissler", 2024,
    "https://doi.org/10.3905/jpm.2024.1.589",
    "July 1967–December 2018, 21 unbalanced monthly factors across FX, commodities, bonds and equities in the 2022 draft",
    "Compare dynamic predictor-based global factor allocations with a static benchmark, including out-of-sample and cost tests.",
    "Inflation and business-cycle tilts helped the portfolio. Most other predictors added little or hurt.",
    "A positive precedent for conditioning at portfolio level. C01 tests whether it survives at single-market and fixed-horizon level.",
    "opened journal abstract and 2022 working paper", "Journal abstract and working paper data section", "https://wp.lancs.ac.uk/fofi2022/files/2022/08/FoFI-2022-030-Tom-Oskar-Karl-Zeissler.pdf")

# Price signals
add("MOP", "Time Series Momentum",
    "Tobias J. Moskowitz, Yao Hua Ooi, Lasse Heje Pedersen", 2012,
    "https://research-api.cbs.dk/ws/portalfiles/portal/58851003/time_series_momentum_lasse_heje.pdf",
    "58 instruments in four asset classes, main tests January 1985–December 2009, earlier history from 1965",
    "Regress excess returns on own lagged returns and signs. Test diversified volatility-scaled momentum portfolios.",
    "Returns persisted for one to twelve months and partly reversed at longer horizons.",
    "Replicates the return-sign hypothesis. Per-series next-open performance and conditional increments are separate questions.",
    PAPER, "Sections 2.1 and 3, Figure 1 and Table 2")

add("BK", "Momentum Strategies in Futures Markets and Trend-Following Funds",
    "Akindynos-Nikolaos Baltas, Robert Kosowski", 2013,
    "https://www.naaim.org/wp-content/uploads/2013/10/00S_Momentum_Strategies_in_Futures_Markets_Nick_Baltas.pdf",
    "71 futures contracts, December 1974–January 2012",
    "Construct daily, weekly and monthly time-series momentum portfolios and regress CTA index returns on the benchmarks.",
    "Momentum portfolios at different frequencies had low cross-correlations and explained substantial variation in CTA returns.",
    "Different horizons can carry distinct information. CTA explanatory power does not answer whether a regime improves one series.",
    PAPER, "February 2013 working paper, abstract and introduction")

add("HOP", "A Century of Evidence on Trend-Following Investing",
    "Brian Hurst, Yao Hua Ooi, Lasse Heje Pedersen", 2017,
    "https://www.aqr.com/-/media/AQR/Documents/Insights/Journal-Article/AQR-JPM-Fall-2017.pdf",
    "67 markets with staggered histories from January 1880 to December 2016",
    "Combine one-, three- and twelve-month signals with risk scaling, monthly rebalancing and simulated costs.",
    "The authors report positive average trend returns across decades and strong performance in extreme equity years.",
    "The three lookbacks motivate replication. An extreme year identified at its end cannot be the entry label.",
    PAPER, "Strategy construction and Exhibits 1–2")

add("WY", "Trading Activity and Price Reversals in Futures Markets",
    "Changyun Wang, Min Yu", 2004,
    "https://scholarbank.nus.edu.sg/entities/publication/0501208f-8abc-4a18-b263-ad6bfc903a29",
    "24 US futures markets, weekly, July 1983–June 2000",
    "Form contrarian portfolios, then interact prior returns with volume and open-interest changes.",
    "Weekly reversals were stronger after greater volume increases and smaller open-interest increases.",
    "C01 fixes the sign of each market's prior five-day move without using cross-sectional rankings or volume screens.",
    "opened university abstract and paper mirror", "Journal of Banking & Finance 28, abstract and sample description",
    "https://www.academia.edu/116743648/Trading_activity_and_price_reversals_in_futures_markets")

# Currency carry risk
add("BNP", "Carry Trades and Currency Crashes",
    "Markus K. Brunnermeier, Stefan Nagel, Lasse H. Pedersen", 2008,
    "https://www.nber.org/system/files/working_papers/w14473/w14473.pdf",
    "Eight developed currencies versus USD, 1986–2006, shorter derivatives subsamples",
    "Relate three-month interest differentials to subsequent currency skewness, positions and funding conditions.",
    "Large interest differentials predicted adverse skew. Carry unwinds coincided with tighter funding conditions.",
    "Tests the motivation for volatility conditioning. A policy-rate sign alone cannot measure funded excess return or skew.",
    PAPER, "NBER Working Paper 14473, introduction and Table 1")

add("MSSS", "Carry Trades and Global Foreign Exchange Volatility",
    "Lukas Menkhoff, Lucio Sarno, Maik Schmeling, Andreas Schrimpf", 2012,
    "https://faculty.washington.edu/ss1110/IF/Sarno%20JF%20Carry%20Trade%20(1).pdf",
    "Up to 48 countries versus USD including a 15-developed-country subset, November 1983–August 2009",
    "Sort currencies on forward discounts and estimate exposure to unexpected global FX volatility changes.",
    "High-yield currencies underperformed when global FX volatility rose unexpectedly. Low-yield currencies hedged that shock.",
    "A VIX level known at entry and a future surprise in FX volatility measure different things.",
    PAPER, "Journal of Finance 67(2), abstract and Data on Spot and Forward Rates")

# Futures risk premia and positioning
add("BC", "Time-varying Risk Premia and Forecastable Returns in Futures Markets",
    "Hendrik Bessembinder, Kalok Chan", 1992,
    "https://asu.elsevierpure.com/en/publications/time-varying-risk-premia-and-forecastable-returns-in-futures-mark/",
    "12 futures markets, January 1975–December 1989 per Shang (2011)",
    "Test T-bill yields, dividend yields and a risky bond spread as predictors, then compare latent risk premia across markets.",
    "These instruments forecast agricultural, metals and FX futures prices. The futures and equity latent factors differed.",
    "Relevant to conditional premia. The joint paper does not establish a COT signal. Bessembinder's solo paper addresses hedging pressure.",
    "opened university abstract, sample via secondary paper", "ASU abstract and Shang, Macroeconomic Factors and the Cross-Section of Commodity Returns", SHANG)

add("B", "Systematic Risk, Hedging Pressure, and Risk Premiums in Futures Markets",
    "Hendrik Bessembinder", 1992,
    "https://doi.org/10.1093/rfs/5.4.637",
    "22 futures markets plus equities, January 1967–December 1989 per Shang (2011)",
    "Test market integration and relate futures returns to net hedger holdings after controlling for systematic risk.",
    "Net hedger holdings were related to agricultural and currency futures returns after risk controls.",
    "A hedging-pressure premium does not identify a profitable post-publication speculator signal.",
    "opened journal abstract, sample via secondary paper", "Review of Financial Studies 5(4), abstract and Shang literature review", SHANG)

add("DNV", "Hedging Pressure Effects in Futures Markets",
    "Frans A. de Roon, Theo E. Nijman, Chris Veld", 2000,
    "https://repository.tilburguniversity.edu/bitstreams/81b4685f-66fa-4fe8-9c51-da6e3e5dcfdf/download",
    "20 futures markets in four groups, semimonthly, January 1986–December 1994",
    "Model own and related-market hedging pressures jointly with systematic risk.",
    "Both own-market and within-group hedging pressures mattered for futures returns after risk controls.",
    "Cross-market dependence weakens the case for counting several related contracts as independent confirmations.",
    PAPER, "Abstract and data description")

add("SB", "Does the CFTC Commitments of Traders Report Contain Useful Information?",
    "Dwight R. Sanders, Keith Boris", 2000,
    "https://ageconsearch.umn.edu/record/18929/files/cp00sa01.pdf",
    "Live cattle, corn, natural gas and crude oil, October 1992–December 1999, 378 weekly observations",
    "Measure simultaneous associations and run bidirectional Granger tests on net positioning and returns.",
    "Prices led positions. Net positions did not reliably lead returns.",
    "The date the position was measured and the date it became public need separate treatment.",
    PAPER, "Conference paper, abstract and Table 4")

add("MP", "The Information Content of Aggregate Data on Financial Futures Positions",
    "Caroline Mogford, Darren Pain", 2006,
    "https://www.bankofengland.co.uk/-/media/boe/files/quarterly-bulletin/2006/the-information-content-of-aggregate-data-on-financial-futures-positions.pdf",
    "Weekly FX, oil, rate and equity markets, January 1993–January 2006, varying starts",
    "Compare same-week moves, test lead-lag relations and examine extreme speculative positions.",
    "Strong contemporaneous comovement offered little systematic information about subsequent price changes.",
    "Direct caution against attributing the last price move to a forecast from the next COT release.",
    PAPER, "Bank of England Quarterly Bulletin, Spring 2006, Tables A–C")

add("TY", "Speculation and Hedging in the Currency Futures Markets: Are They Informative to the Spot Exchange Rates",
    "Aaron Tornell, Chunming Yuan", 2012,
    "https://onlinelibrary.wiley.com/doi/10.1002/fut.20511",
    "Weekly GBP, EUR, JPY and MXN COT futures and options, March 1995–December 2008 in the working paper",
    "Regress spot changes on position levels, changes, sentiment and peak or trough indicators.",
    "Peak and trough indicators had more predictive content than other measures. Speculator signals tended to predict continuation.",
    "Their dating algorithm uses an episode maximum or minimum. Replication with a trailing z-score cannot assume that endpoint is known.",
    "opened journal abstract and 2009 working paper", "Journal of Futures Markets, working paper equation 5 and section 3",
    "https://economics.umbc.edu/wp-content/uploads/sites/243/2014/09/wp_09_116.pdf")

add("DHC", "The Commitment of Traders (CoT) Report as a Trading Signal? Short-Term Price Reversals and Market Efficiency in the US-Futures Market",
    "Simon Dreesmann, Tim Alexander Herberger, Michel Charifzadeh", 2023,
    "https://doi.org/10.1504/ijfmd.2023.129093",
    "71 US futures markets with varying histories, portfolio benchmark 1986–2020",
    "Use 26-week trader-group pressure indices with a ten-week moving average. Compare single markets and portfolios to the S&P 500.",
    "A few contracts outperformed the benchmark. The tested portfolio scenarios failed to deliver excess Sharpe ratios.",
    "Closest reversal precedent. The 156-week z-score, release lag and same-signal unconditional comparator differ.",
    "opened paper and SSRN abstract", "Data and methodology, Figures 2–7 and Table 5", "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4407250")

add("GIT1", "cot-positioning", "gilhermanns", 2026,
    "https://github.com/gilhermanns/cot-positioning",
    "14 commodity markets, disaggregated futures-only reports from 2006, 2026 repository snapshot",
    "Normalize managed-money net by open interest, rank over three years and measure subsequent returns after extremes.",
    "The author found strong same-week associations and no dependable pooled fade of extreme positioning.",
    "The README flags roll gaps and assumed Friday releases. Its trader classification and normalization differ from C01.",
    CODE, "README, Findings 1–2, timing and limits. MIT license.")

add("GIT2", "COT Positioning Strategy: A Multi-Market Quantitative Research Toolkit", "useraya", 2026,
    "https://github.com/useraya/quant-risk-toolkit",
    "Gold, EUR/USD and USD/JPY. Historical start and end absent from the README.",
    "Combine a 156-week commercial percentile and z-score, evaluate forward correlations at five to sixty days, then apply a trend filter.",
    "The author reports evidence for EUR/USD, weaker evidence for gold and little for USD/JPY. Benchmark weakness helped EUR/USD.",
    "Similar window, different trader group. The README does not establish a separately locked test of the direction selection rule.",
    CODE, "README, methodology, results and limitations")

# Dependence, false discoveries and selection
add("PR", "The Stationary Bootstrap", "Dimitris N. Politis, Joseph P. Romano", 1994,
    "https://www.tandfonline.com/doi/abs/10.1080/01621459.1994.10476870",
    "Method paper for weakly dependent stationary observations",
    "Resample blocks of consecutive observations of random length.",
    "The procedure supports stationary resampling for standard errors and confidence regions under dependence.",
    "Motivates block inference for overlapping outcomes. It does not establish stationarity across structural breaks.",
    ABSTRACT, "Journal of the American Statistical Association 89(428), abstract")

add("W", "A Reality Check for Data Snooping", "Halbert White", 2000,
    "https://www.econometricsociety.org/publications/econometrica/2000/09/01/reality-check-data-snooping",
    "Method paper, a set of models evaluated on a common time series",
    "Test the best specification encountered against its benchmark while accounting for the specification search.",
    "A best-in-sample result can occur under a joint null of no model superiority.",
    "The question concerns the whole search. White's test provides context for SPA and is not an extra grid or gate.",
    ABSTRACT, "Econometrica 68(5), abstract")

add("H", "A Test for Superior Predictive Ability", "Peter Reinhard Hansen", 2005,
    "https://cdr.lib.unc.edu/downloads/zp38wf793",
    "Monte Carlo and US inflation forecasts, 160 evaluation quarters from 1961Q1 to 2000Q4",
    "Studentize the performance differential and use a sample-dependent null distribution.",
    "SPA improved power relative to the Reality Check when the set included many poor alternatives.",
    "Tests superiority within each family and asset class. An omnibus result cannot identify an individual winner.",
    PAPER, "Abstract and sections 4–5")

add("RW", "Stepwise Multiple Testing as Formalized Data Snooping",
    "Joseph P. Romano, Michael Wolf", 2005,
    "https://www.econ.uzh.ch/dam/jcr:ffffffff-935a-b0d6-ffff-ffffa286d4d1/etca.pdf",
    "Method paper with simulation studies and an empirical application",
    "Use successive bootstrap maxima of the remaining test statistics, accounting for their joint dependence.",
    "Stepdown testing controls asymptotic familywise error and can reject more false nulls than a single-step procedure.",
    "Joint time resampling matters because related assets, horizons and regime buckets share shocks.",
    PAPER, "Econometrica 73(4), abstract and introduction")

add("BH", "Controlling the False Discovery Rate: A Practical and Powerful Approach to Multiple Testing",
    "Yoav Benjamini, Yosef Hochberg", 1995,
    "https://www.math.tau.ac.il/~yekutiel/eBayes/bh_1995.pdf",
    "Methods and simulations, original guarantee under independent test statistics",
    "Apply an ordered step-up rule to marginal p-values to target the expected false discovery proportion.",
    "False discovery rate control can improve power relative to familywise error procedures.",
    "The original independence guarantee does not cover arbitrary dependence across this grid. Report q alongside stepdown p.",
    PAPER, "Summary and sections 1–2")

add("BLP", "The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting, and Non-Normality",
    "David H. Bailey, Marcos López de Prado", 2014,
    "https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf",
    "Analytical treatment of a strategy chosen from multiple trials with finite, non-normal return samples",
    "Use the expected maximum trial Sharpe as a hurdle and adjust the probabilistic Sharpe for sample size, skewness and kurtosis.",
    "Selection among more alternatives raises the hurdle for a given observed Sharpe ratio.",
    "C01 specifies all trials. The paper uses independent trials. A positive signed statistic differs from a probability above zero.",
    PAPER, "Equations 1–3 and The Deflated Sharpe Ratio")

add("HLZ", "… and the Cross-Section of Expected Returns",
    "Campbell R. Harvey, Yan Liu, Heqing Zhu", 2016,
    "https://people.duke.edu/~charvey/Research/Published_Papers/P118_and_the_cross.PDF",
    "Initial review of 313 papers on cross-sectional return patterns, empirical studies from 1967",
    "Estimate historical significance thresholds accounting for factor searches and publication selection.",
    "The authors argue for a t-statistic exceeding three in their factor-discovery setting.",
    "Motivates counting all tests. Their specific cutoff is not a C01 threshold.",
    PAPER, "Review of Financial Studies 29(1), abstract and section 1", "https://academic.oup.com/rfs/article-abstract/29/1/5/1843824")


def section():
    """Only read finished desk summaries, never generate historical trade outcomes."""
    root = HERE.parents[1]
    with (root / "technicals" / "family_results.csv").open(encoding="utf-8-sig") as stream:
        pass_count = sum(int(row["PASS"]) for row in csv.DictReader(stream))
    citations = {row["id"]: row["URL"] for row in ROWS}
    return f"""## PRIOR RESEARCH

**The unresolved question is whether a regime available at entry improves the same signal on the same market after costs.** Evidence for a diversified portfolio or a contemporaneous association cannot establish that increment over 5, 20 or 60 trading days.

- **Regimes.** [Ilmanen, Maloney and Ross]({citations['IMR']}) found style premia less sensitive to macro shocks than asset premia. [The Investment Clock]({citations['CLOCK']}) dated growth and inflation turns retrospectively. [Vincenz and Zeissler]({citations['VZ']}) found out-of-sample gains from some macro tilts in a diversified factor portfolio. Most predictors added little.
- **Price.** The simple lookbacks revisit [time-series persistence]({citations['MOP']}), [frequency effects]({citations['BK']}), [diversified trend]({citations['HOP']}) and [weekly reversal]({citations['WY']}). The single-market stop, next-open fill and unconditional comparator change the test.
- **Carry.** [Brunnermeier, Nagel and Pedersen]({citations['BNP']}) found crash exposure. [Menkhoff et al.]({citations['MSSS']}) linked returns to unexpected FX volatility. Neither establishes that a known VIX bucket improves a policy-rate sign.
- **Positioning.** [Mogford and Pain]({citations['MP']}) found little systematic lead. [Tornell and Yuan]({citations['TY']}) found predictive peaks and troughs, but their dating procedure uses episode endpoints. [Dreesmann, Herberger and Charifzadeh]({citations['DHC']}) found isolated gains without a portfolio Sharpe advantage. Two public backtests in the register use different trader groups and report uneven results.
- **Desk record.** [A49](../../technicals/family_results.csv) recorded {pass_count} PASS under its [own payoff and gates](../../technicals/definitions.md). The [A58 protocol](../../astra_tasks/A58_trend_momentum_states.md) and [verification summary](../../STATUS.md) document the separate trend-state test and lack of tradable edge. C01 reuses the headline specification. Neither earlier grid was rerun.
- **Inference.** White and Hansen address selecting the strongest model. Romano–Wolf tests individual hypotheses jointly. Benjamini–Hochberg concerns false discoveries. Bailey–López de Prado and Harvey–Liu–Zhu explain why one attractive statistic after a large search is weak evidence.

[Source register](prior_research.csv) · {len(ROWS)} works with samples, access limits and comparisons. Bessembinder and Chan (1992) examine macro predictors. Bessembinder's separate paper examines hedging pressure. I could not verify a COT paper by the cited Dreesmann, Hoffmann and Sauer combination or by Hoffmann and Sauer together.

*Source audit, 14 December 2026 UTC. Exa returned 173 results in 34 searches (142 distinct URLs). 44 distinct URLs were opened, including all primary and supporting links in the register. Access records distinguish articles, abstracts, mirrors and repository documentation. Counts refer to links, not independent studies.*
"""


def main():
    target = HERE / "prior_research.csv"
    with target.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(ROWS)
    with target.open(encoding="utf-8", newline="") as stream:
        if list(csv.DictReader(stream)) != ROWS:
            raise RuntimeError("Source register failed round-trip")
    (HERE / "prior.md").write_text(section(), encoding="utf-8")


if __name__ == "__main__":
    main()
