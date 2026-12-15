"""Render C04's literature register and, optionally, its study section.

Curated from source documents and indexes opened with Exa on 14–15 Dec
2026 UTC. The retrieval log below records the queries, not a requirement
to contact those services to regenerate the table. Linked publisher text
and archives may change. All findings are attributed, never re-estimated.
Run with Python 3.10+ from any directory. No data or credentials required.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("title", "authors", "year", "URL", "sample", "method", "headline_result",
          "comparison", "access", "locator", "supporting_URL", "id")
ROWS: dict[str, dict[str, str]] = {}
PAPER = "opened paper, cited sections"
ABSTRACT = "opened abstract only"
NOTE = "opened institutional research note"
# Each completed search requested five records. The review also reopened
# C01 sources directly. A schema rejection before search returned no records.
SEARCHES = (
    "Diebold Nason 1990 nonparametric exchange rate forecasting nearest neighbors sample pdf",
    "Meese Rose 1990 exchange rate forecasting nonlinear nonparametric sample exchange rates nearest neighbor",
    "Mizrach 1992 Multivariate nearest neighbours exchange rates forecast EMS sample",
    "Fernandez Rodriguez nearest neighbor forecasting exchange rates stock returns predictive power out of sample financial markets",
    "Lorenz atmospheric predictability revealed by naturally occurring analogues 1969",
    "Van den Dool Constructed analogue weather forecast 1994 1989 records length climate analogues",
    "dynamic time warping stock return price prediction nearest neighbor out-of-sample financial time series sample results",
    "Regimes 2025 Mulliner Harvey Xia Fang van Hemert similarity based prediction returns full pdf",
    "economic similarity based prediction asset returns macro forecasting relevance Kritzman Kinlaw Czasonis regimes returns",
    "Federal Reserve rate cut cycles first cut performance market history past stock indexes first policy cut report historical sample",
    "presidential cycle stock returns election cycle Santa Clara Valkanov anomalies stock prices presidency sample",
    "site:schwab.com first cut S&P 500 market performance Fed easing cycles after first rate cut median historical data recessions",
    "site:morningstar.com what happened stocks bonds Fed rate hike cycles history first rate hike tightening cycles",
    "site:twosigma.com regime machine learning market turbulent regimes hidden regime clustering equities market regimes assets",
    "macroeconomic forecasting method nearest neighbors macro forecast GDP inflation analogues nearest neighbor out-of-sample empirical growth",
    "site:aqr.com macroeconomic sensitivities economic growth inflation asset classes investing regimes growth returns",
    "\"Nonlinear, Nonparametric, Nonessential\" Meese Rose exchange rate pdf 1990 Berkeley 1980s currencies forecasting dollar exchange rate U.S.",
    "Lo Mamaysky Wang 2000 foundations of technical analysis nonparametric pattern recognition sample technical indicators",
    "\"first rate cut\" \"S&P 500\" recession cuts easing cycles months first cut statistics returns site:schroders.com OR site:fidelity.com OR site:franklintempleton.com OR site:jpmorgan.com OR site:lordabbett.com",
    "oil shock Kilian not all oil price shocks alike performance stocks subsequent returns real oil price shock demand supply",
    "nearest neighbor prediction financial returns nearest neighbours stock prices stock market returns out-of-sample predictability sample nearest neighbor 1990s",
    "economic regime similar return predictability nearest neighbors asset allocation out of sample return forecasting equity market returns realized volatility nearest neighbors S&P 500 forecasting analogues",
    "Gneiting Raftery 2007 strictly proper scoring rules prediction estimation probability forecast CRPS quantile",
    "site:jstor.org \"Nonlinear, Nonparametric, Nonessential Exchange Rate Estimation\" Meese Rose 1990",
    "site:edu \"Multivariate Nearest-Neighbor Forecasts of EMS Exchange Rates\" daily Lira sample 1979 currencies Mizrach time period filetype:pdf",
    "correlation matrices historical similarity market states financial time series clustering cross correlation stock market 2012 Munnix financial markets",
    "Heston Sadka seasonality cross section of stock returns same calendar month predictability 2008",
    "\"The Impact of Oil Price Shocks on the U.S. Stock Market\" monthly market sample 1973 2006 Kilian Park data period pdf",
    "predicting stock returns nearest historical analogs market matches correlation past paths S&P 500 analogues nearest neighbours empirical study out of sample",
)


def add(key, title, authors, year, url, sample, method, finding, comparison,
        access, locator, support=""):
    record = dict(zip(FIELDS, (title, authors, str(year), url, sample, method, finding,
                               comparison, access, locator, support, key), strict=True))
    if key in ROWS or any(url == row["URL"] for row in ROWS.values()):
        raise ValueError(f"Duplicate record {key}")
    for field, value in record.items():
        if (not value and field != "supporting_URL") or len(value.splitlines()) > 1:
            raise ValueError((field, key))
    for link in (url, support):
        if link and (urlsplit(link).scheme != "https" or not urlsplit(link).netloc):
            raise ValueError(link)
    ROWS[key] = record


# Analogs, sample size and local forecasting
add("L69", "Atmospheric Predictability as Revealed by Naturally Occurring Analogues",
    "Edward N. Lorenz", 1969,
    "https://journals.ametsoc.org/view/journals/atsc/26/4/1520-0469_1969_26_636_aparbn_2_0_co_2.xml",
    "Five years of twice-daily Northern Hemisphere observations, 1,003 grid points",
    "Match atmospheric states by weighted root mean square distance within a seasonal window in other years.",
    "Even the closest natural matches differed materially. Their subsequent errors grew rapidly.",
    "A nearest date always exists in a nonempty pool. The best available match can still be poor.",
    ABSTRACT, "Journal of the Atmospheric Sciences 26, abstract")

add("VD94", "Searching for analogues, how long must we wait?", "H. M. van den Dool", 1994,
    "https://tellusjournal.org/articles/10.3402/tellusa.v46i3.15481",
    "Analytical relationship plus a US surface weather application",
    "Relate archive size and effective dimension to the expected distance to the closest state.",
    "Matching a large field to measurement precision requires implausibly long histories. Constructed analogs can help.",
    "A large feature set or intersecting filters can leave few genuinely comparable episodes.",
    ABSTRACT, "Tellus A 46, abstract")

add("GH05", "On the Use of Nearest Neighbors in Finance", "Dominique Guégan, Nicolas Huck", 2005,
    "https://shs.cairn.info/revue-finance-2005-2-page-67?lang=en",
    "Dow Jones, October 1996–October 2004, plus method diagnostics",
    "Examine how lag dimension and neighbour count affect resemblance and sign forecasts.",
    "Large windows and many neighbours can make matches poor and directional accuracy sensitive to trend.",
    "Freeze both the lookback and k. Use the asset's own drift and random dates as controls.",
    PAPER, "Finance 26(2), paragraphs 3, 45 and 56–58")

add("DN90", "Nonparametric exchange rate prediction?", "Francis X. Diebold, James M. Nason", 1990,
    "https://doi.org/10.1016/0022-1996(90)90006-8",
    "Ten weekly nominal USD spot rates, 1973–1987 in the Fed working paper",
    "Estimate local conditional means from lagged changes and compare forecasts with a martingale.",
    "Large in-sample reductions in mean squared error vanished out of sample.",
    "Historical FX analogs are descriptive. This is a caution against treating an in-sample fit as a directional forecast.",
    "opened journal metadata and Fed working paper", "JIE 28 and FEDS 81, abstract and empirical design",
    "https://fraser.stlouisfed.org/files/docs/publications/bog_feds/feds_1989-081.pdf")

add("MR90", "Nonlinear, Nonparametric, Nonessential Exchange Rate Estimation",
    "Richard A. Meese, Andrew K. Rose", 1990,
    "https://ideas.repec.org/a/aea/aecrev/v80y1990i2p192-96.html",
    "Fixed exchange rate regimes. Period and currency count unverified.",
    "Test nonlinear target-zone relationships with a nonparametric estimator.",
    "The indexed excerpt reports little support for a material improvement from nonlinearity.",
    "Model fit in target zones is a different test from weekly USD forecasts. See MR91 for separate evidence.",
    "opened citation only, full text inaccessible. Method and result from Exa indexed excerpt",
    "American Economic Review 80(2), 192–196, indexed introduction")

add("MR91", "An Empirical Assessment of Non-Linearities in Models of Exchange Rate Determination",
    "Richard A. Meese, Andrew K. Rose", 1991,
    "https://academic.oup.com/restud/article-abstract/58/3/603/1593096",
    "Nominal exchange rates and macro fundamentals for five OECD countries, 1974–1987",
    "Apply parametric and nonparametric nonlinear methods to five exchange rate models.",
    "Timing distortions and functional form did not explain weak model fit.",
    "A separate paper from MR90. It limits what a nonlinear macro match alone can establish.",
    ABSTRACT, "Review of Economic Studies 58(3), abstract")

add("MZ92", "Multivariate nearest-neighbour forecasts of EMS exchange rates", "Bruce Mizrach", 1992,
    "https://doi.org/10.1002/jae.3950070511",
    "Three European Monetary System currencies, daily returns. Dates absent from abstract.",
    "Compare multivariate local forecasts with random walks and check stability by cross-validation.",
    "Only the lira improved. Its 4.5% MSE reduction lacked significance and robustness.",
    "A gain for one pair need not survive a class test.",
    ABSTRACT, "Journal of Applied Econometrics 7, abstract")

add("FR99", "Exchange-rate forecasts with simultaneous nearest-neighbour methods: evidence from the EMS",
    "Fernando Fernández-Rodríguez, Simón Sosvilla-Rivero, Julián Andrada-Félix", 1999,
    "https://doi.org/10.1016/s0169-2070(99)00003-5",
    "Nine daily EMS currencies against the Deutsche mark, 1978–1994. Forecast starts vary by currency.",
    "Match groups of related exchange rate histories, refit recursively and forecast one day ahead.",
    "The authors report modest aggregate error gains and better directional forecasts than ARIMA and random walks.",
    "A contrary result to DN90. Managed bands, one-day forecasts and related FX inputs limit transfer to floating USD pairs.",
    "opened paper on academic mirror and journal record", "International Journal of Forecasting 15, abstract and sections 2–4",
    "https://www.aiecon.org/staff/shc/course/annga/Fernandez-Rodriguez99.pdf")

# Path matching and target choice
add("GS97", "Technical Trading Rules and the Size of the Risk Premium in Security Returns",
    "Ramazan Gençay, Thanasis Stengos", 1997,
    "https://scholar.lib.vt.edu/ejournals/SNDE/002/articles/v2n2001.pdf",
    "Daily Dow Jones Industrial Average returns, 1963–1988",
    "Use nearest-neighbour and neural network regressions on lagged returns and moving-average signals.",
    "The authors find nonlinear predictability using return history and moving-average indicators.",
    "A trend label can describe a matched episode without proving that a trend repeats.",
    PAPER, "Studies in Nonlinear Dynamics and Econometrics 2(2), abstract and introduction")

add("LMW00", "Foundations of Technical Analysis: Computational Algorithms, Statistical Inference, and Empirical Implementation",
    "Andrew W. Lo, Harry Mamaysky, Jiang Wang", 2000,
    "https://www.nber.org/papers/w7613",
    "US stocks, 1962–1996",
    "Identify chart patterns by kernel regression and compare conditional daily returns with their unconditional distribution.",
    "Several patterns contained incremental information about the return distribution.",
    "Different conditional distributions can coexist with poor forecast scores in later data.",
    ABSTRACT, "NBER Working Paper 7613, abstract")

add("K03", "Non-linear forecasts of stock returns", "Angelos Kanas", 2003,
    "https://doi.org/10.1002/for.858",
    "Annual US stock returns, 1872–1999",
    "Compare nearest neighbours, neural networks and two regime models by out-of-sample accuracy and encompassing.",
    "The Markov specification was preferred overall, including on forecast encompassing.",
    "Long history alone gives no assurance that nearest-neighbour methods win. Annual horizons differ.",
    ABSTRACT, "Journal of Forecasting, abstract")

add("HSS13", "A Test of Technical Analysis: Matching Time Displaced Generalized Patterns",
    "Jimmy E. Hilliard, Adam L. Schwartz, James C. Squire", 2013,
    "https://doi.org/10.1111/fima.12002",
    "66,000 US stock return patterns from CRSP histories going back to 1926",
    "Search across stocks and dates for a least-squares twin and compare subsequent returns.",
    "Post-match twin returns significantly predicted risk-adjusted target returns in the authors' regressions.",
    "Searching other stocks gives a much larger pool than a single index or currency pair.",
    ABSTRACT, "Financial Management, abstract")

add("NIY19", "Stock price prediction using k-medoids clustering with indexing dynamic time warping",
    "Kei Nakagawa, Mitsuyoshi Imamura, Kenichi Yoshida", 2019,
    "https://onlinelibrary.wiley.com/doi/10.1002/ecj.12140",
    "TOPIX, January 1989–March 2017. Tables 1–2 evaluate January 2007–March 2017.",
    "Cluster indexed daily paths within each month using dynamic time warping and forecast the next month.",
    "The five-cluster indexed version had the best reported accuracy among the compared methods.",
    "Cluster selection and monthly labels differ from matching weekly endpoints. A positive TOPIX result need not transfer.",
    PAPER, "Electronics and Communications in Japan, Tables 1–2 and conclusion")

add("CLWZ26", "When Price Charts Rhyme: Historical Visual Retrieval for Stock Return Prediction",
    "Hui Chen, Haoyu Liu, Ke Wu, Dexin Zhou", 2026,
    "https://arxiv.org/html/2611.23723",
    "US individual equities, training 1993–1999, validation 2000 and evaluation 2001–2025",
    "Retrieve similar historical charts with visual encoders, including one trained on subsequent five-day return ranks.",
    "The preprint reports cross-sectional forecast gains, concentrated in stocks with greater limits to arbitrage.",
    "Weekly target, different estimand. Supervised visual representation and individual-stock dispersion drive the comparison.",
    "opened preprint, no independent replication", "arXiv 2611.23723, abstract and introduction")

add("AFF16", "Combining nearest neighbor predictions and model-based predictions of realized variance: Does it pay?",
    "Julián Andrada-Félix, Fernando Fernández-Rodríguez, Ana-María Fuertes", 2016,
    "https://doi.org/10.1016/j.ijforecast.2015.10.004",
    "S&P 100 realized variance, January 1997–November 2012",
    "Compare nearest-neighbour and model-based variance forecasts using statistical losses and straddle profitability.",
    "During turbulence model-based forecasts were more accurate while nearest neighbours had higher risk-adjusted profitability.",
    "The target was realized variance. Keep return direction, distribution score and economic performance distinct.",
    PAPER, "International Journal of Forecasting, abstract and sample description")

add("HS08", "Seasonality in the cross-section of stock returns", "Steven L. Heston, Ronnie Sadka", 2008,
    "https://www.sciencedirect.com/science/article/abs/pii/S0304405X0700195X",
    "Individual stock monthly returns, annual lags up to twenty years",
    "Relate relative performance to the same month of prior years, controlling for other return patterns.",
    "The authors find persistent same-month cross-sectional seasonality.",
    "Relative stock rankings do not answer the question for one market through time.",
    "opened publisher abstract and introduction", "Journal of Financial Economics 87, abstract and introduction")

# Economic information, market dependence and macro forecasting
add("DKM20", "A Similarity-Based Approach for Macroeconomic Forecasting",
    "Y. Dendramis, G. Kapetanios, M. Marcellino", 2020,
    "https://academic.oup.com/jrsssa/article/183/3/801/7056445",
    "US monthly FRED-MD data, January 1961–April 2017. Recursive evaluation begins January 1980.",
    "Estimate time-varying coefficients by weighting past observations with similar economic conditions.",
    "Similarity methods performed well against other time-varying models, particularly in crisis periods.",
    "Predicting macro releases and using macro releases to predict future market returns are separate tests.",
    PAPER, "JRSS Series A 183, summary and section 5")

add("CKT20", "Addition by Subtraction: A Better Way to Forecast Factor Returns (and Everything Else)",
    "Megan Czasonis, Mark P. Kritzman, David Turkington", 2020,
    "https://doi.org/10.3905/jpm.2020.1.167",
    "Economic variables and factor returns. Dates absent from abstract.",
    "Recast regression prediction as a weighted average using Mahalanobis similarity and informativeness.",
    "The authors argue that discarding low-relevance observations can improve prediction.",
    "A fixed nearest-neighbour rule uses a different definition of relevance. Filtering requires a paired control.",
    ABSTRACT, "Journal of Portfolio Management, abstract and key findings")

add("REG25", "Regimes", "Amara Mulliner, Campbell R. Harvey, Chao Xia, Ed Fang, Otto Van Hemert", 2025,
    "https://people.duke.edu/~charvey/Research/Published_Papers/P176_Regimes.pdf",
    "Six long–short US equity factors, 1985–2024, with longer feature histories",
    "Compare monthly standardized states across seven features by Euclidean distance. Time factors using similar and dissimilar months.",
    "The authors report positive alpha on the similar-minus-dissimilar portfolio and a Sharpe ratio of 0.82.",
    "The spread across similarity extremes differs from buying or selling one asset on its nearest dates alone.",
    "opened author's journal PDF and DOI record, online 2025 and print February 2026",
    "Journal of Portfolio Management 52(4), key findings, Exhibits 2 and 10",
    "https://doi.org/10.3905/jpm.2025.1.798")

add("MSS12", "Identifying States of a Financial Market",
    "Michael C. Münnix, Takashi Shimada, Rudi Schäfer, Francois Leyvraz, Thomas H. Seligman, Thomas Guhr, H. Eugene Stanley", 2012,
    "https://www.nature.com/articles/srep00644",
    "S&P 500 constituents, 1992–2010, with intraday detail in 2007–2010",
    "Compare correlations across time windows and classify recurring dependence structures.",
    "The authors find distinct states and abrupt transitions near financial crises.",
    "Detecting transitions does not establish forward directional accuracy for any leg.",
    PAPER, "Scientific Reports 2, 644, abstract and discussion")

add("BB21", "A Machine Learning Approach to Regime Modeling", "Alex Botte, Doris Bao", 2021,
    "https://www.twosigma.com/wp-content/uploads/2021/10/Machine-Learning-Approach-to-Regime-Modeling_.pdf",
    "Two Sigma Factor Lens with varying start dates, historical illustration 1971–2020",
    "Fit a Gaussian mixture to factor returns and identify clusters by cross-validation.",
    "Four characteristic market conditions emerged, with persistent and short-lived episodes.",
    "Historical classification estimates use the sample through late 2020. Forecast-time features must be causal.",
    NOTE, "Two Sigma, executive summary, note 4 and historical regime analysis")

add("IMR14", "Exploring Macroeconomic Sensitivities: How Investments Respond to Different Economic Environments",
    "Antti Ilmanen, Thomas Maloney, Adrienne Ross", 2014,
    "https://www.aqr.com/-/media/AQR/Documents/Journal-Articles/JPM-Exploring-Macro-Economic-Sensitivities.pdf",
    "Global asset and style portfolios with US macro indicators, 1972–2013",
    "Compare contemporaneous returns in rising and falling macro environments.",
    "Style premia generally had less macro exposure than asset classes.",
    "Useful exposure evidence. A real-time forecast also requires release clocks and a future target.",
    PAPER, "AQR, Journal of Portfolio Management, Exhibit 1 and conclusion")

add("MP06", "The Information Content of Aggregate Data on Financial Futures Positions",
    "Caroline Mogford, Darren Pain", 2006,
    "https://www.bankofengland.co.uk/-/media/boe/files/quarterly-bulletin/2006/the-information-content-of-aggregate-data-on-financial-futures-positions.pdf",
    "Weekly futures positions in FX, oil, rates and equities, varying starts from 1993",
    "Test contemporaneous and lead-lag relationships between speculative positions and market moves.",
    "Large concurrent associations gave little systematic information on future moves.",
    "Lag the position vector to actual release. Same-week price comovement can otherwise dominate.",
    PAPER, "Bank of England Quarterly Bulletin, Spring 2006, introduction and data")

add("CHZ25", "Haven't We Seen This Before? Return Predictions from 200 Years of News",
    "AJ Chen, Gerard Hoberg, Miao Ben Zhang", 2025,
    "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5380343",
    "210 million newspaper articles, 1815–2021",
    "Build an economic-state predictor by averaging outcomes after similar news histories.",
    "The working paper reports aggregate equity return predictability lasting up to two years.",
    "An explicit text model can be evaluated historically. It provides no validation of discretionary one-off narrative matches.",
    "opened SSRN abstract, 2025 paper revised 2026", "SSRN 5380343, abstract")

# Event-time evidence and hindsight risks
add("SG26", "Take a Hike: Rate Hikes and Market Impacts", "Liz Ann Sonders, Kevin Gordon", 2026,
    "https://www.schwab.com/learn/story/take-hike-rate-hikes-and-market-impacts",
    "S&P 500, 18 postwar US tightening cycles in the analysis",
    "Index performance to the initial hike and split by subsequent hiking speed.",
    "Faster hiking cycles showed deeper drawdowns and weaker first-year performance.",
    "Future meeting frequency is unknowable at the first hike. Treat this split as retrospective.",
    NOTE, "Charles Schwab, tightening cycle comparison and chart definitions")

add("DL24", "How do stocks, bonds and cash perform when the Fed starts cutting rates?", "Duncan Lamont", 2024,
    "https://www.schroders.com/en-us/us/institutional/insights/how-do-stocks-bonds-and-cash-perform-when-the-fed-starts-cutting-rates-/",
    "US stocks, bonds and cash, 22 cutting cycles since 1928",
    "Compare twelve-month returns from first cuts, split by recession occurrence.",
    "Stocks did better on average when recession was avoided. Bond returns were stronger with recession.",
    "A recession starting after a cut cannot define that cut's regime in a live forecast.",
    NOTE, "Schroders, first-cut comparison and recession definition")

add("SV03", "The Presidential Puzzle: Political Cycles and the Stock Market",
    "Pedro Santa-Clara, Rossen Valkanov", 2003,
    "https://onlinelibrary.wiley.com/doi/10.1111/1540-6261.00590",
    "US stock excess returns. The working paper uses monthly observations over 1927–1998.",
    "Compare equal- and value-weighted returns under Democratic and Republican presidents.",
    "The authors find higher excess returns under Democrats, with no concentration around election dates.",
    "Party averages pool terms. Matching elapsed months and first versus returning presidents shrinks the effective sample.",
    "opened journal abstract and earlier working paper", "Journal of Finance 58, abstract and working paper sample section",
    "https://escholarship.org/content/qt00n6f3ph/qt00n6f3ph_noSplash_8ae82febc2f774d0a08e73953fb995e3.pdf?t=krn8e1")

add("CL04", "Alternative Estimates of the Presidential Premium", "Sean D. Campbell, Canlin Li", 2004,
    "https://www.federalreserve.gov/pubs/feds/2004/200469/200469pap.pdf",
    "US equity premium by presidential party, including the 1927–1998 comparison",
    "Re-estimate the premium by weighted least squares and GARCH to address changing volatility.",
    "Estimated differences shrink, vary by subsample and are consistent with no significant premium.",
    "An unusually volatile episode can dominate inference when only a few administrations are independent.",
    PAPER, "Federal Reserve FEDS 2004-69, abstract and introduction")

add("KP09", "The Impact of Oil Price Shocks on the U.S. Stock Market", "Lutz Kilian, Cheolbeom Park", 2009,
    "https://onlinelibrary.wiley.com/doi/10.1111/j.1468-2354.2009.00568.x",
    "US real stock returns and global oil market shocks. Dates absent from abstract.",
    "Distinguish stock responses to demand and supply disturbances behind oil price moves.",
    "The equity response to oil depends strongly on the source of the shock.",
    "Similar oil moves can have different causes. A matched market observation cannot identify a historical war or policy shock.",
    ABSTRACT, "International Economic Review, abstract")

# Scoring, joint inference and selection
add("GR07", "Strictly Proper Scoring Rules, Prediction, and Estimation",
    "Tilmann Gneiting, Adrian E. Raftery", 2007,
    "https://sites.stat.washington.edu/people/raftery/Research/PDF/Gneiting2007jasa.pdf",
    "Method paper with forecasting examples",
    "Develop scoring rules for predictive distributions and quantiles, including the continuous ranked probability score.",
    "Proper scores reward issuing the forecast distribution actually believed under expected score.",
    "Measure distributional skill separately from correct signs. A high hit rate can hide poor tail forecasts.",
    PAPER, "Journal of the American Statistical Association, abstract and introduction")

add("PR94", "The Stationary Bootstrap", "Dimitris N. Politis, Joseph P. Romano", 1994,
    "https://www.tandfonline.com/doi/abs/10.1080/01621459.1994.10476870",
    "Method paper on stationary weakly dependent sequences",
    "Resample random-length runs of consecutive observations.",
    "The procedure supports uncertainty estimates while retaining local dependence.",
    "Weekly forecasts can share many future sessions. Structural breaks remain a limitation.",
    ABSTRACT, "Journal of the American Statistical Association 89, abstract")

add("W00", "A Reality Check for Data Snooping", "Halbert White", 2000,
    "https://www.econometricsociety.org/publications/econometrica/2000/09/01/reality-check-data-snooping",
    "Method paper on testing a set of models against a benchmark",
    "Account for selection by testing the best observed performance across competing specifications.",
    "Chance alone may yield an apparently successful model when the same history is searched repeatedly.",
    "Reporting only a chosen match hides the size of the search.",
    ABSTRACT, "Econometrica 68(5), abstract")

add("H05", "A Test for Superior Predictive Ability", "Peter Reinhard Hansen", 2005,
    "https://cdr.lib.unc.edu/downloads/zp38wf793",
    "Monte Carlo experiments and annual US inflation forecasts",
    "Studentize benchmark loss differences and adapt the bootstrap null to the competing models.",
    "Hansen finds higher power and lower sensitivity to irrelevant alternatives than the Reality Check.",
    "A family-level rejection cannot identify which individual method, market or horizon works.",
    PAPER, "Journal of Business & Economic Statistics, abstract and sections 1–3")

add("RW05", "Stepwise Multiple Testing as Formalized Data Snooping",
    "Joseph P. Romano, Michael Wolf", 2005,
    "https://www.econ.uzh.ch/dam/jcr:ffffffff-935a-b0d6-ffff-ffffa286d4d1/etca.pdf",
    "Method paper with simulations and an empirical application",
    "Test successive maxima over the remaining hypotheses using a joint bootstrap.",
    "Accounting for dependence can improve power while controlling asymptotic familywise error.",
    "Common time resamples must preserve shared shocks across assets, lookbacks and horizons.",
    PAPER, "Econometrica 73(4), abstract and introduction")

add("BH95", "Controlling the False Discovery Rate: A Practical and Powerful Approach to Multiple Testing",
    "Yoav Benjamini, Yosef Hochberg", 1995,
    "https://www.math.tau.ac.il/~yekutiel/eBayes/bh_1995.pdf",
    "Method paper and simulations with an independence guarantee",
    "Apply an ordered step-up procedure to the individual p-values.",
    "Targeting false discovery rate instead of familywise risk can increase power.",
    "The original theorem assumes independence. Dependence across related cells warrants reading q alongside joint stepdown p.",
    PAPER, "JRSS Series B 57(1), summary and section 2")

add("BLP14", "The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting, and Non-Normality",
    "David H. Bailey, Marcos López de Prado", 2014,
    "https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf",
    "Analytical model of finite samples and multiple strategy trials",
    "Compare the observed Sharpe with an expected maximum, accounting for skewness, kurtosis and sample size.",
    "Searching more independent trials raises the Sharpe hurdle.",
    "Counting all correlated cells as trials is a conservative convention. Use the sign of the deflated statistic as the gate.",
    PAPER, "Journal of Portfolio Management, equations 1–3")

add("HLZ16", "… and the Cross-Section of Expected Returns",
    "Campbell R. Harvey, Yan Liu, Heqing Zhu", 2016,
    "https://people.duke.edu/~charvey/Research/Published_Papers/P118_and_the_cross.PDF",
    "Initial review of 313 cross-sectional papers, empirical tests starting in 1967",
    "Estimate significance hurdles accounting for historical searches across candidate factors.",
    "The authors recommend a t-statistic above three for their factor-discovery setting.",
    "The large search space makes a visually attractive match easy to find. There is no selection-adjusted performance claim.",
    PAPER, "Review of Financial Studies 29(1), abstract and section 1")


def section() -> str:
    """Give the study a compact synthesis with links to the consulted versions."""
    def cite(key: str, label: str) -> str:
        return f"[{label}]({ROWS[key]['URL']})"

    c01 = ("https://github.com/mayank201181/Claudemacrotrades/blob/"
           "c6cfd84df28b3c2a50497035727c343dff599985/research/c01/study.md")
    return f"""## PRIOR RESEARCH

**A close historical match can describe a state. The harder test is whether it beats the same asset's drift and random histories at the next forecast date.** The closest positive precedents change the target, the universe or both.

- **FX evidence is mixed.** {cite('DN90', 'Diebold and Nason')} lost the in-sample error gains on ten weekly USD rates out of sample. {cite('MZ92', 'Mizrach')} found one fragile improvement in three EMS currencies. {cite('FR99', 'Fernández-Rodríguez et al.')} found better directional accuracy using related currencies, one day ahead under managed exchange rates.
- **Paths and calendar.** {cite('NIY19', 'Nakagawa et al.')} reported gains for monthly TOPIX clusters. {cite('HSS13', 'US stock twins')} and {cite('HS08', 'same-month seasonality')} draw on the cross-section of individual stocks. Each market here must supply its own history. {cite('VD94', 'Van den Dool')} explains why the closest state can remain distant as dimensions increase.
- **Macro and market states.** {cite('DKM20', 'Dendramis et al.')} improved forecasts of macro variables, especially during crises. {cite('REG25', 'Mulliner et al.')} found value in both similar and dissimilar months for six US equity factors. {cite('BB21', 'Two Sigma')} and {cite('IMR14', 'AQR')} document recurring conditions and exposures. Those results leave near-term direction on a single instrument open.
- **Event clocks.** First-hike and first-cut studies condition on {cite('SG26', 'subsequent hiking speed')} or {cite('DL24', 'a later recession')}. Neither is known at the event. {cite('CL04', 'Volatility adjustment')} also weakens the {cite('SV03', 'presidential premium')}. Many Fridays can belong to the same cycle.
- **Earlier tests.** [C01]({c01}) reported zero PASS among 36,918 conditional tests, with 1,758 controls making 38,676 trials. [A49](https://github.com/mayank201181/Claudemacrotrades/blob/54d4739b5406689566a13c9ce4058c8af0eb1d0b/technicals/family_results.csv) and the [A58 protocol](https://github.com/mayank201181/Claudemacrotrades/blob/54d4739b5406689566a13c9ce4058c8af0eb1d0b/astra_tasks/A58_trend_momentum_states.md) supply bar and state conventions. No earlier grid was rerun. C04 is descriptive and assigns no statistical grade.

[Evidence register](prior_research.csv) · {len(ROWS)} works, including the scoring and multiple-testing references. The 14–15 December 2026 UTC review used Exa for {len(SEARCHES)} completed searches ({5*len(SEARCHES)} results, 138 distinct URLs) and opened 53 distinct URLs including direct checks. The register marks abstract-only access and the restricted Meese–Rose 1990 text.
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=ROOT / "prior_research.csv")
    parser.add_argument("--section", type=Path, help="Optional separate Markdown section")
    args = parser.parse_args()
    with args.csv.open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(ROWS.values())
    with args.csv.open(encoding="utf-8", newline="") as source:
        if list(csv.DictReader(source)) != list(ROWS.values()):
            raise ValueError("Register round-trip failed")
    if args.section:
        args.section.write_text(section(), encoding="utf-8")
    print(f"{len(ROWS)} works, {len(SEARCHES)} search queries")


if __name__ == "__main__":
    main()
