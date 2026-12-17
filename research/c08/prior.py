"""Build C08's reading register and study preface from a dated source audit.

Run with Python 3, no packages or network required. Date, access type and
locator describe the actual reading, not a promise of future access. Indexed
copies can differ from the publisher's current page. An abstract or note gets
no credit for evidence outside the part checked.
"""

import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
AUDIT_UTC = "2026-12-17"

# Same first twelve columns as C01/C04. Source IDs keep the links in the
# preface tied to the version actually used for each observation.
HEADER = ("title", "authors", "year", "URL", "sample", "method", "headline_result",
          "comparison", "access", "locator", "supporting_URL", "id", "topic", "checked_utc")
SOURCES = {}


def cite(key, topic, title, authors, year, url, sample, method, headline, comparison,
         locator, access="Exa, paper sections opened", support=""):
    row = (title, authors, year, url, sample, method, headline, comparison,
           access, locator, support, key, topic, AUDIT_UTC)
    if key in SOURCES or any(not v for i, v in enumerate(row) if i != 10):
        raise ValueError(key)
    if not url.startswith("https://") or (support and not support.startswith("https://")):
        raise ValueError(url)
    if any("\n" in str(v) for v in row):
        raise ValueError(f"Multiline entry in {key}")
    SOURCES[key] = dict(zip(HEADER, row, strict=True))


cite("BB", "Dating", "Programmed Selection of Cyclical Turning Points",
     "Gerhard Bry, Charlotte Boschan", 1971,
     "https://www.nber.org/system/files/chapters/c2148/c2148.pdf",
     "51 US Business Cycle Developments series from 1948, selected for cyclical behaviour",
     "Compare programmed extrema against analyst dates. Require alternation, at least five months per phase and fifteen per cycle.",
     "The duration filters discard brief disruptions. Resolving short phases can move the surviving peak or trough.",
     "Fix the filters first and record when each extreme could be confirmed. These inputs were already selected for cyclicality.",
     "Cyclical Analysis of Time Series, ch. 2, duration tests and Description of Sample")

cite("HP", "Dating", "Dissecting the cycle: a methodological investigation",
     "Don Harding, Adrian Pagan", 2002,
     "https://openresearch-repository.anu.edu.au/items/9eb0c09c-5cd7-4670-95df-42297ecbdd43",
     "Quarterly GDP, US from 1947, UK from 1955, Australia from 1959, all through 1997Q1 in the working paper",
     "Locate extrema in levels using a quarterly Bry–Boschan variant. Compare phase durations, amplitudes and model cycles.",
     "Trend, volatility and persistence explain important aspects of cycles. The authors found little role for some nonlinearities.",
     "A fall in a growth rate and a contraction in output answer different questions.",
     "Journal of Monetary Economics abstract and working paper §§2.2–2.3",
     "Exa, repository abstract and 1999 working paper sections opened. Final full text restricted.",
     "https://melbourneinstitute.unimelb.edu.au/downloads/working_paper_series/old-wp/1999/wp1999n13.pdf")

cite("NBER", "Dating", "Business Cycle Dating Procedure: Frequently Asked Questions",
     "NBER Business Cycle Dating Committee", 2025,
     "https://www.nber.org/research/business-cycle-dating/business-cycle-dating-procedure-frequently-asked-questions",
     "US monthly and quarterly chronology. Announcement archive includes the determinations for turns from 1980.",
     "Assess depth, diffusion and duration across multiple indicators. Compare dated months with committee announcements.",
     "Committee decisions are retrospective. Even a brief contraction can qualify if it is sufficiently deep and widespread.",
     "A labelled peak is an event target. Only the later announcement can enter a contemporaneous information set.",
     "FAQ on criteria and the dated announcement list",
     "Exa, both official pages opened", "https://www.nber.org/research/business-cycle-dating/business-cycle-dating-committee-announcements")

cite("CEPR", "Dating", "Chronology of Euro Area Business Cycles",
     "CEPR–EABCN Euro Area Business Cycle Dating Committee", 2021,
     "https://eabcn.org/dbc/peaksandtroughs/chronology-euro-area-business-cycles",
     "Euro area quarters since 1970, through the 2020Q2 trough in the latest listed determination (2021)",
     "Read peak, trough and announcement dates separately. A contraction begins in the quarter after a peak.",
     "The committee announced several historical turns together in 2003, years after the underlying quarters.",
     "Preserve the date of recognition. Do not infer a daily announcement from a quarterly label.",
     "Announcement Date and Recession Indicators", "Exa, official chronology opened. Year denotes latest listed determination.")

cite("ECRI", "Dating", "FAQ",
     "Economic Cycle Research Institute (ECRI)", 2022,
     "https://www.businesscycle.com/faq",
     "International growth-rate and business-cycle chronologies, methodological account",
     "Use multiple leading indexes to anticipate changes in activity levels or in rates of growth.",
     "ECRI distinguishes recessions from slowdowns. A downturn in growth can coexist with rising activity.",
     "Name the target of each lead. The proprietary record is outside this public exercise.",
     "Questions on forecasting turning points and on business versus growth-rate cycles",
     "Exa, public FAQ opened. Client chronologies unavailable.")

cite("CLI", "Leads", "Interpreting OECD Composite Leading Indicators (CLIs)",
     "OECD", 2020,
     "https://www.oecd.org/content/dam/oecd/en/data/methods/Interpreting_OECD_Composite_Leading_Indicators.pdf",
     "Country CLIs relative to trend GDP, methodological note",
     "Interpret the index level relative to trend and its direction jointly.",
     "The design aims to anticipate growth-cycle turns by six to nine months. The realised lead can vary.",
     "A rise below trend can mean a narrowing shortfall. Comparing a CLI with its own dated turns is circular.",
     "Opening definitions and interpretation scenarios", "Exa, official guide opened")

cite("VINT", "Leads", "OECD Composite Leading Indicators for G7 Countries: A Comparison of the Hodrick-Prescott Filter and the Multivariate Direct Filter Approach",
     "György Gyomai, Marc Wildi", 2012,
     "https://www.oecd.org/content/dam/oecd/en/publications/reports/2012/12/oecd-composite-leading-indicators-for-g7-countries_g17a2226/5k4dhnzw8xr3-en.pdf",
     "G7 data through October 2011, country-specific start dates",
     "Compare filters along successive revisions against a bandpass GDP target that requires future observations.",
     "The multivariate direct approach reduced error versus the HP filter across the revision sequence.",
     "A release lag alone cannot reconstruct an original vintage. Retrospective smoothness can exaggerate apparent timing.",
     "OECD Statistics Working Papers 2012/05, abstract and G7 baseline sample")

cite("LEI", "Leads", "The Conference Board Leading Economic Index for the United States in the 2007 Recession",
     "Jennelyn Tanchua, The Conference Board", 2010,
     "https://www.conference-board.org/pdf_free/economics/BCI_Feb_Essay.pdf",
     "US LEI before and during the 2007–09 contraction, including benchmark revisions",
     "Inspect duration, depth and diffusion of the decline using historical releases and revised levels.",
     "The sustained fall became clear late in 2007. Benchmark revisions altered the apparent earlier peaks.",
     "A single downward tick can be noise. Retain false alarms and report the vintage limitation.",
     "Business Cycle Indicators 15(2), charts 1–5")

cite("SW", "Leads", "A Procedure for Predicting Recessions With Leading Indicators: Econometric Issues and Recent Experience",
     "James H. Stock, Mark W. Watson", 1992,
     "https://www.nber.org/papers/w4014",
     "US real-time forecasting experience from 1988 into the 1990 recession",
     "Evaluate the experimental leading index and a six-month recession probability outside the estimation period.",
     "The growth forecast initially tracked the slowdown but missed the sharp declines in autumn 1990.",
     "A long-run association can miss an individual turn when the monetary backdrop changes.",
     "NBER Working Paper 4014, abstract", "Exa, NBER abstract opened")

cite("IC", "Leads", "How Well Do Initial Claims Forecast Employment Growth Over the Business Cycle and Over Time?",
     "Kevin L. Kliesen, David C. Wheelock", 2012,
     "https://doi.org/10.20955/es.2012.7",
     "Monthly US employment and initial claims, January 1952 to November 2011",
     "Add the monthly mean of weekly claims to lagged employment changes. Compare forecast errors by phase and period.",
     "In the later sample, claims improved estimates in expansions. Improvement during recessions was statistically unclear.",
     "Split eras and benchmark against the prevailing phase. A timely read on payrolls may provide little warning of a peak.",
     "St. Louis Fed Economic Synopses 2012-7, forecast error table and discussion")

cite("SAHM", "Leads", "Real-time Sahm Rule Recession Indicator",
     "Claudia Sahm via FRED", 2026,
     "https://fred.stlouisfed.org/data/SAHMREALTIME",
     "Monthly US unemployment, starting December 1959, real-time series",
     "Compare the three-month mean unemployment rate with the prior twelve-month low of that mean.",
     "The half-percentage-point threshold was designed to identify recession onset using information available at the time.",
     "Treat this as an onset benchmark. Job losses can follow the economic peak.",
     "SAHMREALTIME series metadata and notes", "Exa, FRED metadata opened. Year denotes snapshot.")

cite("WEI", "Leads", "Measuring Real Activity Using a Weekly Economic Index",
     "Daniel J. Lewis, Karel Mertens, James H. Stock, Mihir Trivedi", 2020,
     "https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr920.pdf?sc_lang=en",
     "US weekly activity and current-quarter GDP, including the first half of 2020",
     "Extract a common factor from ten weekly series and scale to real GDP growth.",
     "The index tracked the rapid collapse in activity and provided a useful current-quarter GDP estimate.",
     "Overlapping inputs such as claims and fuel demand can make several apparent confirmations dependent.",
     "New York Fed Staff Report 920, September revision, abstract and section II")

cite("YC", "Leads", "Predicting U.S. Recessions: Financial Variables as Leading Indicators",
     "Arturo Estrella, Frederic S. Mishkin", 1996,
     "https://www.newyorkfed.org/medialibrary/media/research/staff_reports/research_papers/9609.pdf",
     "US quarterly indicators, 1959Q1–1995Q1 in the research paper",
     "Compare out-of-sample probit forecasts at horizons of one to eight quarters.",
     "Beyond one quarter the yield curve slope beat most individual predictors in their comparison.",
     "Test the timing and frequency of curve turns separately from the probability of a recession at a fixed horizon.",
     "New York Fed Research Paper 9609, abstract and empirical design")

cite("EBP", "Leads", "Recession Risk and the Excess Bond Premium",
     "Giovanni Favara, Simon Gilchrist, Kurt F. Lewis, Egon Zakrajšek", 2016,
     "https://www.federalreserve.gov/econresdata/notes/feds-notes/2016/recession-risk-and-the-excess-bond-premium-20160408.html",
     "Monthly US data, January 1973 to March 2016",
     "Decompose corporate spreads into expected defaults and a residual premium in recession probits.",
     "The residual premium accounted for the recession information in their aggregate spread.",
     "A raw spread also contains expected losses. Avoid attributing its whole move to risk appetite.",
     "Federal Reserve FEDS Notes, Table 1 and discussion", "Exa, Federal Reserve note opened")

cite("KCS", "Asian trade", "South Korea: First 20-Day Trade Data Showed Weakness In China",
     "Ho Woei Chen, UOB Global Economics & Markets Research", 2020,
     "https://www.uobgroup.com/web-resources/uobgroup/pdf/research/MN_200221A.pdf",
     "Korean first-20-day trade, February 2020 compared with the prior year",
     "Compare provisional totals and partner breakdowns against the Lunar New Year calendar.",
     "The headline rise concealed weak Chinese trade and a favourable holiday base.",
     "Match the same cutoff each year. Even month-matched controls can miss moving holidays.",
     "UOB Macro Note, February 21", "Exa, public note opened")

cite("KCS2", "Asian trade", "South Korea’s trade slowdown suggests US tariffs starting to hit global economy",
     "Min Joo Kang, ING", 2025,
     "https://think.ing.com/snaps/korean-trade-dropped-in-april-suggesting-the-us-tariffs-starting-to-bite-into-global-trade/",
     "First twenty days of April 2025, Korean Customs trade by product and destination",
     "Use the early export report as a read on global trade and separate sectors exposed to tariffs.",
     "A fall in aggregate shipments coexisted with semiconductor growth.",
     "An early view on traded goods may reflect a sector shock. This case offers no estimate of recurring global lead time.",
     "ING THINK, April 21", "Exa, public note opened")

cite("TW", "Asian trade", "The Relationships Between Export Orders and Exports in Taiwan",
     "Ruey S. Tsay, Chung-Shu Wu, Chien-Fu Chen", 2004,
     "https://www.airitilibrary.com/Article/Detail/a0000040-200403-34-2-129-158-a",
     "Taiwan export orders, actual exports and offshore production by industry. Dates absent from abstract.",
     "Examine timing between orders and shipments and the link between their gap and offshore production.",
     "The authors find contemporaneous movement. Offshore production explains little of the gap for most industries.",
     "Check whether the release actually arrives ahead of the target. An order need not precede a domestic shipment by months.",
     "臺灣經濟預測與政策 34(2), English and Chinese abstracts",
     "Exa, abstracts opened. Full article unverified.")

cite("TECH", "Asian trade", "A New Smartphone for Every Fifth Person on Earth: Quantifying the New Tech Cycle",
     "Benjamin Carton, Joannes Mongardini, Yiqun Li", 2018,
     "https://www.imf.org/-/media/files/publications/wp/2018/wp1822.pdf",
     "Asian smartphone supply chain in the post-2012 product cycle, including Taiwanese electronics orders and Chinese phone exports",
     "Regress activity on product launch dates and time trends to isolate the handset cycle.",
     "Taiwan electronics orders tracked China’s smartphone export cycle contemporaneously. Product launches displaced ordinary seasonality.",
     "Check the technology mix and the calendar before inferring a global cycle lead.",
     "IMF Working Paper 18/22, discussion of Figure 10 and Table 4")

cite("A69", "Prior desk work", "A69 · reading the evidence",
     "Macro Desk, public research documentation", 2026,
     "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/ed9ce0e3b785bc97c8fbfaba76cda49ada7b192d/docs/altdata.md",
     "Alternative indicators and official series through the 16 December study, plus 427 market tests",
     "Compare monthly transformations across shifts and separately check forecasts against lagged benchmarks.",
     "No market test passed the prior 5% gate. Korean 20-day imports improved a nowcast over AR(1).",
     "Reuse the target map. An official-data nowcast and the timing of a market turn are separate questions.",
     "docs/altdata.md and STATUS.md item 92, revision ed9ce0e",
     "Pinned repository sources opened via Git and HTTPS", "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/ed9ce0e3b785bc97c8fbfaba76cda49ada7b192d/STATUS.md")

cite("C01", "Prior desk work", "C01 | Does a macro regime improve the same signal?",
     "Macro Desk, public research branch", 2026,
     "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/c6cfd84df28b3c2a50497035727c343dff599985/research/c01/study.md",
     "C01 study of price, carry and positioning across macro regimes",
     "Compare conditional and unconditional stopped performance under a frozen gate.",
     "No candidate cleared that study’s final gate.",
     "Reuse its regime definitions where applicable. A dependence estimate cannot establish incremental profitability.",
     "Study conclusion at c6cfd84", "Pinned research branch opened via Git and HTTPS")

cite("LAST", "Policy", "Market performance when the Fed pauses",
     "Chris Galipeau, Rick Polsinello, Taylor Topousis, Putnam", 2023,
     "https://www.fpa-neo.org/wp-content/uploads/Putnam-Active-Insights-_-Market-Performance-after-Fed-Pause.pdf",
     "Nine US tightening cycles since 1980, shorter high-yield history",
     "Measure six- and twelve-month equity returns and bond excess returns from the final hike.",
     "Major equity averages were positive and the bond indexes beat cash on average at both horizons.",
     "These windows begin at a retrospectively identified last hike. The date of recognition is economically material.",
     "Background, Equity style and size performance, Fixed income performance",
     "Exa, Putnam report opened on FPA mirror")

cite("PAUSE", "Policy", "Asset Returns Post Rate Peaks",
     "BNY Mellon Investment Management, Global Macro Research", 2024,
     "https://insuranceaum.com/sites/default/files/2024-03/US%20-%20Global%20Macro%20-%20Asset%20returns%20post%20rate%20peaks.pdf",
     "US policy cycles since the early 1970s, including ten extended plateaus",
     "Compare equity and Treasury experience during long pauses and where tightening resumed.",
     "Pauses followed by renewed tightening were harder on stocks and bonds than genuine rate peaks.",
     "Only subsequent decisions distinguish a durable pause from a short interruption.",
     "Checking the outlook through the rate-cycle lens, Figure 7",
     "Exa, published analysis via Insurance AUM mirror")

cite("CUT", "Policy", "How could Fed rate cuts affect asset returns?",
     "Martin Hochstein, Allianz Global Investors", 2024,
     "https://www.allianzgi.com/en/insights/fed-rate-cuts-and-asset-returns",
     "Nine Fed easing cycles from 1981 to 2019, five pre-recession and four insurance episodes",
     "Compare excess returns over cash by subsequent growth outcome.",
     "Treasuries generally held up in both groups. Equities fared markedly better in insurance cycles.",
     "The eventual recession classification is unavailable on the first-cut date. Avoid using that label in contemporaneous comparisons.",
     "Exhibit 1 and classification note", "Exa, public analysis opened")

cite("FIRST", "Policy", "What’s Next for the Markets and Economy After the Fed Rate Cut?",
     "Danny Noonan, Morningstar, citing Ned Davis Research", 2024,
     "https://www.morningstar.com/financial-advisors/whats-next-markets-economy-after-fed-rate-cut",
     "S&P 500 following first cuts since 1974. Recession comparison excludes cuts during an existing recession.",
     "Compare subsequent one-year returns according to whether a recession followed.",
     "The favourable average masked losses on average in the small subgroup followed by recession.",
     "The treatment of cuts already inside recessions changes the sample. Retain the exact inclusion criteria.",
     "Stocks & Rate Cuts and recession footnote", "Exa, article opened. Underlying proprietary analysis unavailable.")

cite("FXCUT", "Policy", "Focusing on FX Reactions to Central Bank Actions",
     "Saktiandi Supaat, Fiona Lim, Alan Lau, Shaun Lim, Maybank", 2024,
     "https://www.maybank2u.com.sg/iwov-resources/sg/pdf/investment-insurance/fx/2024/mar/insight28.pdf",
     "Fed easing starts in 1995, 2001, 2007 and 2019",
     "Compare dollar-index and developed currency performance around the first cut over several horizons.",
     "The dollar strengthened in the first two episodes and weakened in the other two at the longer horizon.",
     "The growth backdrop can reverse the rate-differential intuition. Four episodes constrain generalisation.",
     "FX Insight, Fed’s Easing Cycles Have Different Effects on Currencies in Past Episodes",
     "Exa, public note opened")

cite("CROSS", "Policy", "Revisiting what happens when the Fed cuts?",
     "Hong Leong Bank Global Markets Research", 2024,
     "https://www.hlb.com.my/content/dam/hlb/my/docs/pdf/Global_Markets/research/12-09-2024.pdf",
     "Four prior easing cycles in the cross-asset comparison, with longer histories for pause length",
     "Compare Treasury slope, equities, DXY and regional FX after the initial easing.",
     "In three of four cases DXY fell over three months. The Treasury curve also tended to steepen.",
     "Sample choice and horizon differ from the Maybank comparison. Preserve denominators and quote direction.",
     "Research Alert, Figures 3–6", "Exa, public note opened")

cite("BGL", "Dependence", "Pitfalls in Tests for Changes in Correlations",
     "Brian H. Boyer, Michael S. Gibson, Mico Loretan", 1999,
     "https://www.federalreserve.gov/pubs/ifdp/1997/597/ifdp597.pdf",
     "Daily German and Japanese exchange rates versus USD, 1991–98, and statistical examples",
     "Study the effect of conditioning on realised values even when the underlying distribution is stable.",
     "Sorting a sample by observed moves can generate apparent correlation breaks mechanically.",
     "A large-move screen is selected on an outcome. Report it separately from an observable prior state.",
     "Federal Reserve IFDP 597, March revision, data and conclusions")

cite("LS", "Dependence", "Extreme Correlation of International Equity Markets",
     "François Longin, Bruno Solnik", 2001,
     "https://longin.fr/Recherche_Publications/Articles_pdf/Longin_Solnik_Extreme_corelation_of_international_equity_market.pdf",
     "Monthly equity returns in US, UK, France, Germany and Japan, January 1959–December 1996",
     "Estimate exceedance correlations and compare with Gaussian predictions at the same thresholds.",
     "At large negative thresholds they reject normality. Large positive exceedances were consistent with normality.",
     "Separate lower from upper tails. Joint truncation itself changes Pearson correlation even at fixed dependence.",
     "Journal of Finance, empirical sections A–B, Tables I–IV, conclusion")

cite("AC", "Dependence", "Asymmetric Correlations of Equity Portfolios",
     "Andrew Ang, Joseph Chen", 2002,
     "https://www.sciencedirect.com/science/article/abs/pii/S0304405X02000685",
     "US CRSP and Compustat portfolios, July 1963–December 1998 in authors’ manuscript",
     "Compare upside and downside conditional correlations against model-implied values with an asymmetry statistic.",
     "Downside comovement was stronger. Small firms, value stocks and previous losers showed larger asymmetries.",
     "Equity asymmetry motivates a two-sided comparison. The sign need not carry over to a given currency quote.",
     "Journal of Financial Economics abstract and author manuscript data section",
     "Exa, journal preview and Columbia manuscript sections opened", "https://business.columbia.edu/sites/default/files-efs/pubfiles/1516/corr.pdf")

cite("FR", "Dependence", "No Contagion, Only Interdependence: Measuring Stock Market Comovements",
     "Kristin J. Forbes, Roberto Rigobon", 2002,
     "https://onlinelibrary.wiley.com/doi/10.1111/0022-1082.00494",
     "1987 US crash, 1994 Mexican devaluation and 1997 Asian crisis",
     "Adjust conditional correlation for the change in variance of the specified origin market.",
     "The evidence for additional contagion largely disappeared after adjustment in those episodes.",
     "Show both raw and adjusted differences and name the variance leg. The model requires assumptions on other shocks.",
     "Journal of Finance abstract and NBER Working Paper 7267, §3.1, equations 7–8",
     "Exa, journal abstract and NBER working paper sections opened", "https://www.nber.org/system/files/working_papers/w7267/w7267.pdf")

cite("CPS", "Dependence", "Correlation Analysis of Financial Contagion: What One Should Know Before Running a Test",
     "Giancarlo Corsetti, Marcello Pericoli, Massimo Sbracia", 2001,
     "https://elischolar.library.yale.edu/cgi/viewcontent.cgi?article=1829&context=egcenter-discussion-paper-series",
     "Factor model and country equity pairs",
     "Examine the restrictions imposed on country-specific variances in adjusted correlation tests.",
     "Conclusions on contagion depend on assumptions about the variance of country shocks.",
     "Even a surviving adjusted difference may reflect a changing mix of shocks. Treat it as a sensitivity.",
     "Yale Economic Growth Center, abstract", "Exa, working paper abstract opened")

cite("TC", "Dependence", "The t Copula and Related Copulas",
     "Stefano Demarta, Alexander J. McNeil", 2005,
     "https://onlinelibrary.wiley.com/doi/10.1111/j.1751-5823.2005.tb00254.x",
     "Theoretical bivariate margins of multivariate copulas",
     "Derive limiting conditional exceedance probabilities and compare with finite-quantile behaviour.",
     "At a nondegenerate correlation the finite-degree t copula has positive symmetric tail dependence. The Gaussian limit has none.",
     "A finite-tail Pearson coefficient and the limiting probability of a joint exceedance measure different objects.",
     "International Statistical Review and ETH manuscript §3.2",
     "Exa, journal record and ETH manuscript sections on RiskNET opened", "https://www.risknet.de/fileadmin/eLibrary/t-Copula-Demarta-ETH.pdf")

cite("PAT", "Dependence", "Modelling Asymmetric Exchange Rate Dependence",
     "Andrew J. Patton", 2006,
     "https://public.econ.duke.edu/~ap172/Patton_IER_2006.pdf",
     "Daily DEM and JPY against USD, January 1991–December 2001, straddling the euro launch",
     "Estimate asymmetric conditional copulas for joint currency appreciation and depreciation.",
     "The currencies were more dependent when both weakened against USD. Dependence shifted around the euro launch.",
     "Keep the currency convention explicit. Moving both pairs to a common USD direction changes the tail labels.",
     "International Economic Review, abstract and exchange-rate data section")

cite("DCC", "Dependence", "Dynamic Conditional Correlation: A Simple Class of Multivariate Generalized Autoregressive Conditional Heteroskedasticity Models",
     "Robert Engle", 2002,
     "https://www.tandfonline.com/doi/abs/10.1198/073500102288618487",
     "Simulations, equity and bond returns, and European exchange rates leading up to the euro",
     "Estimate individual GARCH variances and then dynamic correlations of standardised innovations.",
     "Estimated correlations among the lira, franc and mark converged towards unity as monetary union approached.",
     "DCC separates volatility dynamics from correlation dynamics. A discrete regime comparison does not estimate the DCC process.",
     "Journal of Business & Economic Statistics abstract and author paper, currency applications",
     "Exa, journal abstract and NYU manuscript sections opened", "https://pages.stern.nyu.edu/%7Erengle/dccfinal.pdf")

cite("HTZ", "Dependence", "Asymmetries in Stock Returns: Statistical Tests and Economic Evaluation",
     "Yongmiao Hong, Jun Tu, Guofu Zhou", 2007,
     "https://hong.economics.cornell.edu/papers/Asymmetries%20in%20Stock%20Returns-%20Statistical%20Tests%20and%20Economic%20Evaluation.pdf",
     "Monthly US size, value and momentum portfolios, January 1965–December 1999",
     "Test equality of upper and lower conditional correlations, betas and covariances without specifying a return distribution.",
     "Asymmetry was strong for size and momentum portfolios. They found little for book-to-market portfolios.",
     "The symmetry hypothesis differs from equality with a full-sample coefficient. A future direct asymmetry test needs both tails.",
     "Review of Financial Studies 20(5), §§1.1 and 2")

cite("VIX", "FX regimes", "The Behavior of Currencies during Risk-off Episodes",
     "Reinout De Bock, Irineu de Carvalho Filho", 2013,
     "https://www.imf.org/external/pubs/ft/wp/2013/wp1308.pdf",
     "G10 and emerging currencies, weekly VARs from 2000 through June 2012",
     "Identify jumps in global risk aversion from VIX and compare subsequent currency paths and cross-sectional characteristics.",
     "JPY, CHF and USD tended to appreciate relative to other currencies. External balances and interest rates helped explain differences.",
     "Volatility need not move every currency in the same direction. A high level and a sudden jump also select different dates.",
     "IMF Working Paper 13/8, abstract and empirical design")

cite("SMILE", "FX regimes", "The Dollar Smile",
     "Eurizon SLJ Capital, Stephen Li Jen and Fatih Yilmaz", 2022,
     "https://www.eurizonsljcapital.com/dollar-smile/",
     "Illustrative US versus global growth episodes, qualitative framework",
     "Distinguish US outperformance, intermediate global growth and severe stress.",
     "The hypothesis allows dollar strength both when the US leads and when global demand for safety rises.",
     "A single dollar-equity coefficient can obscure opposing channels. The framework does not estimate a turning date.",
     "The Origination and What is the smile of the US Dollar?",
     "Exa, public practitioner account opened. No independent test in this entry.")

cite("FIX", "FX regimes", "Equity hedging and exchange rates at the London 4 p.m. fix",
     "Michael Melvin, John Prins", 2015,
     "https://www.sciencedirect.com/science/article/abs/pii/S1386418114000779",
     "Eight liquid currencies, 2004–13",
     "Relate monthly equity gains to FX returns before the end-of-month London fix, when hedge adjustments cluster.",
     "Local equity gains predicted depreciation of that market’s currency going into the fix.",
     "A New York close can dilute a short fixing effect. Calendar correlations alone cannot establish the amount traded.",
     "Journal of Financial Markets, abstract and introduction", "Exa, journal preview opened")

cite("FUNDS", "FX regimes", "Global Portfolio Rebalancing and Exchange Rates",
     "Nelson Camanho, Harald Hau, Hélène Rey", 2022,
     "https://doi.org/10.1093/rfs/hhac023",
     "Quarterly holdings of 7,940 internationally invested equity funds, 1999–2015",
     "Relate excess foreign returns to fund-level reallocations, exchange rates and flows.",
     "Funds rebalanced more intensively when FX volatility was higher. The behaviour varied by fund characteristics.",
     "Quarterly portfolio adjustments support a mechanism. Holdings frequency cannot identify which session carries that flow.",
     "Review of Financial Studies, abstract and holdings description",
     "Exa, journal record and indexed paper sections opened")

cite("QFLOW", "FX regimes", "Institutional Insights: Month/Quarter End FX Rebalancing",
     "Patrick Munnelly, Tickmill", 2024,
     "https://www.tickmill.com/blog/institutional-insights-month-quarter-end-fx-rebalancing",
     "September 2024 month-end and quarter-end FX projections",
     "Contrast bank estimates of hedging demand based on changes in regional asset values.",
     "Model estimates differed in magnitude even on a common reporting date.",
     "The quarter-end and month-end samples overlap. Forecasts of flow are not observations of hedge execution.",
     "September 26 model comparison", "Exa, secondary commentary opened. Bank models unavailable.")

cite("CIP", "FX regimes", "Deviations from Covered Interest Rate Parity",
     "Wenxin Du, Alexander Tepper, Adrien Verdelhan", 2017,
     "https://doi.org/10.3386/w23170",
     "Developed currency bases against USD, daily quarter-end analysis through September 2016 in the working paper",
     "Compare otherwise similar maturities whose contracts span or avoid bank reporting dates.",
     "Short-tenor deviations rose when the contract crossed a quarter-end. The effect strengthened after regulatory changes.",
     "Funding pressure can start before the reporting day. Spot direction is a separate question.",
     "NBER Working Paper 23170, quarter-end dynamics", "Exa, working paper sections opened")

cite("YEAR", "FX regimes", "Financial markets remain vulnerable to year-end stress",
     "Bank for International Settlements", 2019,
     "https://www.bis.org/publications/financial-markets-remain-vulnerable-year-end-stress",
     "Late 2018 relative to earlier year-ends, USD swaps against EUR and JPY and collateral markets",
     "Trace swap bases and funding prices before and across reporting dates.",
     "Prefunding shifted part of the pressure earlier. Late December FX swaps were comparatively quiet that year.",
     "A fixed December window can miss funding stress. A spot-return effect cannot be presumed from the basis.",
     "BIS Quarterly Review, March, pp. 8–9", "Exa, BIS feature opened")

cite("JPY", "FX regimes", "ニッセイ為替インデックス／決算期末要因による円高は幻か？",
     "Akimasa Okada, NLI Research Institute", 2001,
     "https://www.nli-research.co.jp/report/detail/id=35593?site=nli",
     "USD/JPY around Japan’s fiscal year-end, three five-year blocks from 1986 through 2000",
     "Align first-quarter paths by trading day and remove medium-term variation.",
     "The analysis found no reliable support for the March repatriation rally. The detrended yen tended to weaken.",
     "Test the March window without imposing a yen appreciation prior. Quarter-end overlaps mechanically.",
     "Weekly Economist Letter, March 2, fiscal year-end section and Figure 1",
     "Exa, Japanese summary and mirrored original report opened", "https://nkk-test.r-cms.jp/files/topics/35593_ext_18_0.pdf?site=nli")

cite("KW", "FX regimes", "Exchange Rate Changes and Net Positions of Speculators in the Futures Market",
     "Thomas Klitgaard, Laura Weir", 2004,
     "https://www.newyorkfed.org/medialibrary/media/research/epr/04v10n1/0405klitpdf.pdf",
     "Weekly CME currency positions and major exchange rates, 1993–2003",
     "Compare changes in speculators’ net exposures with concurrent and following-week FX moves.",
     "The same-week relationship was strong. Predictive content for the following week was weak.",
     "Start forward comparisons only after the release. Price action during the reporting interval may have driven the positioning.",
     "New York Fed Economic Policy Review, May, opening findings")

cite("TY", "FX regimes", "Speculation and Hedging in the Currency Futures Markets: Are They Informative to the Spot Exchange Rates",
     "Aaron Tornell, Chunming Yuan", 2012,
     "https://onlinelibrary.wiley.com/doi/10.1002/fut.20511",
     "GBP, EUR, JPY and MXN, CFTC futures and options combined, 1995–2008 study window with later EUR coverage",
     "Compare levels, changes, extreme sentiment and dated positioning peaks and troughs.",
     "Peaks and troughs were more informative than most other measures. Speculator measures generally pointed to continuation, hedgers to reversal.",
     "A trailing extreme differs from a completed peak. Determine unwind status using only published data through the observation date.",
     "Journal of Futures Markets abstract and 2009 working paper §§2–3",
     "Exa, journal abstract and UMBC manuscript sections opened", "https://economics.umbc.edu/wp-content/uploads/sites/243/2014/09/wp_09_116.pdf")

cite("COT", "FX regimes", "CFTC Announces December 16 Launch Date for Semiweekly Publication of the COT Report",
     "Commodity Futures Trading Commission", 2026,
     "https://www.cftc.gov/PressRoom/PressReleases/9336-26",
     "All COT reports including Traders in Financial Futures, December 2026 transition",
     "Link reporting dates to actual release days and publication times.",
     "Beginning December 16 the regular publication days became Wednesday and Friday for Monday and Wednesday snapshots, respectively.",
     "Respect release timing and holidays. A fixed number of reports can cease to span the intended number of weeks.",
     "Press release 9336-26 and release schedule", "Exa, official release and calendar opened", "https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm")

cite("BNP", "FX regimes", "Carry Trades and Currency Crashes",
     "Markus K. Brunnermeier, Stefan Nagel, Lasse H. Pedersen", 2008,
     "https://www.nber.org/system/files/working_papers/w14473/w14473.pdf",
     "Eight developed currencies versus USD, 1986–2006, shorter derivatives coverage",
     "Relate differentials to currency skewness, speculator exposures and funding liquidity.",
     "Negative skew and sudden carry losses coincided with falling risk appetite and tighter funding. Currencies with similar yields moved together.",
     "A squeeze can produce common moves across currencies. Co-movement alone cannot identify liquidation or its cause.",
     "NBER Working Paper 14473, abstract and data section")

cite("BOOT", "Inference", "The Jackknife and the Bootstrap for General Stationary Observations",
     "Hans R. Künsch", 1989,
     "https://projecteuclid.org/journals/annals-of-statistics/volume-17/issue-3/The-Jackknife-and-the-Bootstrap-for-General-Stationary-Observations/10.1214/aos/1176347265.full",
     "Stationary sequences, theoretical results and illustrations",
     "Resample consecutive blocks to preserve local dependence.",
     "Resampling blocks extends standard-error estimation to dependent series under regularity conditions.",
     "Resample contiguous observations and count episodes. A long row count can conceal few independent cycles.",
     "Annals of Statistics 17(3), abstract", "Exa, publisher abstract opened")

cite("BH", "Inference", "Controlling the False Discovery Rate: A Practical and Powerful Approach to Multiple Testing",
     "Yoav Benjamini, Yosef Hochberg", 1995,
     "https://academic.oup.com/jrsssb/article/57/1/289/7035855",
     "Independent test statistics and simulation examples",
     "Order marginal p-values and compare to rank-scaled cutoffs.",
     "Under independence, the procedure controls the expected false discovery proportion while retaining power.",
     "Use one descriptive screen across the grid. Shared dates and currencies mean the original independent-test guarantee cannot be assumed.",
     "Journal of the Royal Statistical Society B 57(1), summary", "Exa, publisher summary opened")


def preface():
    def link(key, label):
        return f"[{label}]({SOURCES[key]['URL']})"

    urls = {r[k] for r in SOURCES.values() for k in ("URL", "supporting_URL") if r[k]}
    return f"""## PRIOR RESEARCH

**The open question is whether a turn visible at publication adds information once price momentum has changed.** {link("A69", "A69")} found no qualifying result in its full-sample market tests. {link("C01", "C01")} found no improvement that cleared its conditional performance tests. We reuse their inputs and leave those tests closed.

- **Which clock matters?** {link("BB", "Bry–Boschan")} dates historical extremes. The {link("NBER", "NBER")} and {link("CEPR", "euro-area committee")} announce them later. The {link("CLI", "OECD CLI")} anticipates fluctuations around trend, which can turn while output is still growing. The timing comparison needs separate observation, publication and recognition dates.
- **Early release versus early warning.** {link("KCS", "Korea’s first twenty days")} can reflect holiday shifts. {link("TECH", "Taiwan electronics orders")} tracked the handset export cycle almost simultaneously. A useful nowcast can still give no advance warning of a market turn.
- **Policy.** Returns measured from a {link("LAST", "final hike")} benefit from hindsight. {link("CUT", "Insurance and recession cuts")} had very different equity outcomes. {link("FXCUT", "The dollar moved both ways")} after easing began. Those retrospective averages provide context only.
- **Tails.** {link("LS", "Longin–Solnik")} found stronger downside dependence in equities. {link("FR", "Forbes–Rigobon")} showed how higher variance alone can exaggerate comovement. Even after adjustment, {link("BGL", "selecting on the move itself")} can distort the comparison.
- **FX.** {link("FIX", "Fixing flows")}, {link("YEAR", "year-end funding")} and {link("BNP", "carry unwinds")} act on different clocks. {link("KW", "CFTC changes")} closely tracked concurrent returns and gave little guidance for the next week. A regime correlation describes joint risk. Any incremental warning needs a separate comparison against matched dates.

[Source register](prior_research.csv) · {len(SOURCES)} entries and {len(urls)} distinct links checked on {AUDIT_UTC} UTC. Access notes distinguish public reports, extracts, abstracts and repository sources. Exa supplied indexed text where direct publisher access was limited. All C08 comparisons are **DESCRIPTIVE**.
"""


def build():
    register = HERE / "prior_research.csv"
    with register.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=HEADER, lineterminator="\n")
        writer.writeheader()
        writer.writerows(SOURCES.values())
    with register.open(encoding="utf-8", newline="") as f:
        rebuilt = list(csv.DictReader(f))
    if rebuilt != [{k: str(v) for k, v in row.items()} for row in SOURCES.values()]:
        raise ValueError("Source register failed CSV round-trip")
    (HERE / "prior.md").write_text(preface(), encoding="utf-8")
    print(f"{len(rebuilt)} source records, {len({r['topic'] for r in rebuilt})} topic groups")


if __name__ == "__main__":
    build()
