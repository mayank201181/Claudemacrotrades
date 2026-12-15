# Investment cycles and their turning points

**Prices, spending and funding turned at different times.** British rail shares peaked two years before investment did. US electric power companies still raised more capital in 1930 than in 1929. A US internet-company sample had negative net external funding in the second half of 2000, well before the 2002 telecom defaults.

**Valuation compression took different routes.** China Railway’s first step down in P/E came with much higher profits and a higher share price. In the following year the price fell while profit rose. Radio adoption kept growing as RCA’s residual earnings disappeared.

## How the overlays are dated

The [marker file](boom_anchors.csv) has one main endpoint per episode. Secondary events allow a separate alignment around a shock. Context rows preserve other chronology. An annual marker identifies a year only. A later disclosure, full-year EPS or ex-post high does not establish what an investor knew on that date. GM and RCA share one market window.

| Episode | Main period | Economic marker | Source |
|---|---|---|---|
| Britain · railway promotion, calls and construction | 1845-08-08 | British rail price high | [UK1](https://mpra.ub.uni-muenchen.de/21821/1/MPRA_paper_21821.pdf) |
| United States · two railroad build-outs | 1871 | Postwar construction peak in ICC series | [US3](https://www.ltadvisors.net/Info/research/1873cycle.pdf) |
| United States · electric power and autos | 1928-03-05 | Start of GM acceleration week | [EL7](https://www.rose-hulman.edu/%7Ebremmer/EMGT/paper/white.pdf) |
| United States · radio adoption and RCA | 1928-03-05 | Start of RCA acceleration week, shared with GM | [EL7](https://www.rose-hulman.edu/%7Ebremmer/EMGT/paper/white.pdf) |
| Japan · property collateral, equities and business investment | 1989-12-29 | Nikkei 225 peak | [JP2](https://www2.boj.or.jp/archive/en/announcements/press/koen_2010/ko1008a.htm) |
| United States · telecoms and the internet | 2000-03 | Nasdaq telecom index boom endpoint | [TC3](https://www.richmondfed.org/~/media/richmondfedorg/publications/research/economic_quarterly/2003/fall/pdf/wolman.pdf) |
| China · stimulus, construction orders and local funding | 2008-11-09 | Stimulus announced | [CN1](http://www.mof.gov.cn/zhengwuxinxi/caijingshidian/xinhuanet/200811/t20081110_88926.htm) |
| United States · tight oil and financing | 2014-11-27 | OPEC leaves output target unchanged | [SH9](https://www.opec.org/pr-detail/84-27-nov-2014.html) |

## Measurement

The [evidence table](boom_evidence.csv) contains 325 dated records. Each gives the period, units, calculation, source and locator. The anchor file and evidence table together cite 71 public documents or series reviewed on 2026-12-15 UTC through Exa. Source years and fiscal year ends retain their published meaning. A slash separates the start and end of a range. A numeric range gives two source estimates. Missing rows identify unfilled comparisons.

The phase labels describe the cited measure within its own cycle. Several measures can peak in different years. The `phase_marker` flag identifies useful reference points. Only the marker file assigns chart roles. The historical peaks are selected with hindsight and are unsuitable as real-time signals.

Capital commitments, gross investment, net formation, financing flows and debt stocks are separate. GDP shares use the coverage stated, and a percentage point of annual growth is a different unit. Issuer P/E ratios use the denominator shown in the evidence table. Annual high / annual EPS is retrospective. Issuer examples are selected case studies. Sector-wide earnings cannot be inferred from them.

The [concentration and breadth study](concentration.md) separates return contributions from weights. For Britain it uses a daily rail series with alternative treatment of first-day gains. That estimate and the weekly price series below date the highs one day apart.

## Cash funding at selected issuers

Operating cash flow measures internally generated funding before distributions. Positive net borrowing also finances acquisitions, dividends and other uses. Ratios below divide the same expenditure by two different denominators.

| Fiscal year | Issuer | Capital spending / sales | Capital spending / operating cash | Sources |
|---|---|---:|---:|---|
| 1999 | SBC | 20.80% | 62.15% | [TC12](https://www.sec.gov/Archives/edgar/data/732717/000073271701000019/exh13.htm) |
| 2000 | SBC | 25.50% | 91.78% | [TC12](https://www.sec.gov/Archives/edgar/data/732717/000073271701000019/exh13.htm) |
| 2000 | BellSouth | 26.75% | 81.43% | [TC13](https://www.sec.gov/Archives/edgar/data/732713/000104746903007358/a2104641z10-k.htm) |
| 2000 | Level 3 | 470.95% | 538.22% | [TC14](https://www.sec.gov/Archives/edgar/data/794323/000079432302000015/0000794323-02-000015.txt) |
| 2000 | Cisco, equipment | 5.74% | 17.68% | [TC5](https://www.sec.gov/Archives/edgar/data/858877/000089161802004345/f84358exv13.htm) |
| 2014 | EOG | 45.73% | 95.35% | [SH6](https://www.sec.gov/Archives/edgar/data/821189/000082118916000054/a2015123110-k.htm) |
| 2015 | EOG | 57.24% | 139.44% | [SH6](https://www.sec.gov/Archives/edgar/data/821189/000082118916000054/a2015123110-k.htm) |

In 2000 Level 3 issued \$2.406bn of common stock and raised \$3.174bn net in long-term debt. It reported \$1.184bn in revenue and \$5.576bn in capital spending. SBC raised \$5.128bn net in debt and BellSouth \$2.585bn. Use the separate company ratios. A total would obscure differences in revenue scale, customer maturity and business mix.

Level 3 uses cash from continuing operations. EOG uses the two gross property-addition lines without the separate investing working-capital adjustment. Cisco reports on a July fiscal year. The other selected fiscal years end in December.

## Britain · railway promotion, calls and construction

Share prices peaked before commitments turned into cash calls. The peak in reported investment followed in 1847 and openings peaked a year later. The changing set of companies means the shrinking unpaid balance cannot all be treated as cash collected. Dividend on par measures distributions relative to capital paid in. Yield uses market value.

| Measure | Dated evidence | Sources |
|---|---|---|
| Promotion | LSE new rail listings rose from 44 to 186 in the year to December 1845. Only 9.87% of the new lines’ £158m nominal capital had been paid at that point. | [UK2](https://mpra.ub.uni-muenchen.de/21822/1/MPRA_paper_21822.pdf) |
| Pricing | On 8 August 1845 the all-rail price index was 1,984 and non-rail 1,152, both from 1,000 in January 1843. Established rail dividends peaked at 7.2% of par in July 1847. | [UK1](https://mpra.ub.uni-muenchen.de/21821/1/MPRA_paper_21821.pdf) |
| Build | Parliament authorised 4,540 miles in 1846. Investment was 5.7%, 6.7% and 4.7% of GDP in 1846, 1847 and 1848. Openings peaked at 1,400 miles in 1848. | [UK3](https://pureadmin.qub.ac.uk/ws/files/17386220/RailwayDeriving.pdf) [UK4](https://www.tandfonline.com/doi/full/10.1080/00076791.2022.2096877) |
| Stress | On 25 October 1847 the government agreed to indemnify the Bank against a breach of the note limit. The Bank did not need to breach it. | [UK5](https://www.bankofengland.co.uk/-/media/boe/files/working-paper/2019/the-bank-of-england-and-central-bank-credit-rationing-during-the-crisis-of-1847.pdf) |

**Coverage limits**

No like-for-like leader P/E. Established-line dividend yield is available. Industry and non-rail price indices lack contribution to a common index. Dividends proxy payouts. No consistent aggregate EPS.

## United States · two railroad build-outs

Prewar net capital formation and postwar gross new construction use different national-account concepts. The postwar building peak depends on the mileage series. Both show a decline before the failure of Jay Cooke. Securities counts reflect how rail-heavy the exchanges were, without measuring invested dollars. Gallman and Rhode’s qualification applies to the pooled construction estimates. “These series were not constructed for analysis as annual series.”

| Measure | Dated evidence | Sources |
|---|---|---|
| Prewar | Net rail formation rose from 0.68% of GDP in the 1840s to 1.72% in the 1850s. By 1860 network estimates spanned 28,920–30,626 miles. | [US1](https://economics.wm.edu/wp/cwm_wp153.pdf) [US2](https://www.nber.org/system/files/chapters/c2488/c2488.pdf) |
| Postwar | Gross new rail construction / GNP excluding inventory changes was 3.66% over 1869–71 and 1.89% over 1872–74, pooling the original constant-price columns. | [US6](https://www.nber.org/system/files/chapters/c14393/c14393.pdf) |
| Timing | ICC mileage built reached 7,379 in 1871. The tenth Census series reached 7,439 in 1872. Both show lower construction in 1873. | [US3](https://www.ltadvisors.net/Info/research/1873cycle.pdf) |
| Funding | Rail accounted for 736 of the 803 bond issues tabulated in 1870. Jay Cooke placed under \$20m of at least \$60m of Northern Pacific bonds while owing interest on the unplaced bonds. The firm failed on 18 September 1873. | [US4](https://egrove.olemiss.edu/cgi/viewcontent.cgi?article=1799&context=aah_journal) [US5](https://www.federalreservehistory.org/essays/banking-panics-of-the-gilded-age) |

**Coverage limits**

No consistent railroad leader multiple. Counts of securities only. Market-value weights and return contributions missing. No aligned railroad earnings and price series.

## United States · electric power and autos

The factory conversion was already well advanced before the equity boom. Power spending reached \$791.6m in 1924. The smaller 1930 rebound came alongside a surge in securities issuance. In autos, the dollar volume of GMAC contracts grew even as instalment penetration fell from its 1924 reading. The 1929 multiples use each stock’s own high and the full year’s eventual earnings. They cannot date a common market peak.

| Measure | Dated evidence | Sources |
|---|---|---|
| Build | Electric motors supplied 53.11% of factory drive capacity in 1919 and 78.42% in 1929. Electric light and power gross expenditure was 0.669% of US GDP in 1929, 0.834% in 1930 and 0.225% in 1933. | [EL3](https://gwern.net/doc/economics/automation/1983-devine.pdf) [EL1](https://www.nber.org/system/files/chapters/c1498/c1498.pdf) [GDP](https://fred.stlouisfed.org/data/GDPA) |
| Pricing | 1929 highs were 44.9× full-year earnings at GE, 28.8× at Westinghouse and 16.9× at GM. The median profitable Dow constituent was 20.4×. GM EPS fell from \$6.14 in 1928 to \$5.49. | [EL6](https://fraser.stlouisfed.org/files/docs/meltzer/sirsto75.pdf) [EL5](https://dn721901.ca.archive.org/0/items/general-motors-annual-reports/gm1929.pdf) |
| Funding | Electric power companies’ new capital issues rose from \$624m in 1929 to \$894m in 1930, then fell to \$7m by 1933. In 1929 buyers financed 61% of new cars on instalment. Car repossessions rose from 4.2% in 1929 to 10.4% in 1932. | [EL2](https://www.nber.org/system/files/chapters/c5892/c5892.pdf) [EL4](http://www.parisschoolofeconomics.com/hautcoeur-pierre-cyrille/M1_Histoire/Olney_1929-credit.pdf) |
| Funding mix | Across 1928–37, stocks provided 36.4% of electric light and power funds, bonds 38.6%, retained profits 7.3% and depreciation 16.3%. This approximation includes the slump. | [EL9](https://www.nber.org/system/files/chapters/c1496/c1496.pdf) |

**Coverage limits**

Issuer return contributions for these leaders are missing. See the separate breadth comparison. GM reports the change in plant accounts. Standalone auto-industry cash capex is missing. The historical financing split is multi-year. Single-year debt shares are unavailable.

## United States · radio adoption and RCA

Household penetration continued rising through the slump. The 1929 Victor acquisition changed the scope of consolidation. RCA transferred less to surplus in 1929 despite reporting more gross income. By 1930 preferred dividends absorbed almost all reported profit. RCA omitted its B preferred dividend the following fourth quarter. The inventory write-down charged against surplus also makes the income line an incomplete loss measure.

| Measure | Dated evidence | Sources |
|---|---|---|
| Adoption | Radio penetration rose from 16% of homes in 1926 to 45.8% in 1930 and 67.3% in 1935. Estimates put deferred payments at about 70% of sets sold in 1928. | [RA1](https://centaur.reading.ac.uk/48682/3/US%20radio%20marketing%20paper%20formtted%20March%202015.pdf) |
| Pricing | RCA’s 1929 high was 60× eventual full-year EPS. From 1928 to 1929 gross income rose from \$101.9m to \$182.1m while profit transferred to surplus fell from \$19.8m to \$15.9m. | [EL6](https://fraser.stlouisfed.org/files/docs/meltzer/sirsto75.pdf) [RA2](https://www.worldradiohistory.com/Archive-Station-Albums/Networks/NBC-Annual-Reports/RCA-Annual-Report-1928.pdf) [RA3](https://www.worldradiohistory.com/Archive-Station-Albums/Networks/NBC-Annual-Reports/RCA-Annual-Report-1929.pdf) |
| Stress | Preferred dividends absorbed 94.2% of 1930 net income. The 1931 accounts show a \$10.359m inventory write-down against surplus, versus \$0.769m of net income. The 1932 net loss was \$1.134m. | [RA4](https://www.worldradiohistory.com/Archive-Station-Albums/Networks/NBC-Annual-Reports/RCA-Annual-Report-1930.pdf) [RA5](https://www.worldradiohistory.com/Archive-Station-Albums/Networks/NBC-Annual-Reports/RCA-Annual-Report-1931.pdf) [RA6](https://www.worldradiohistory.com/Archive-Station-Albums/Networks/NBC-Annual-Reports/RCA-Annual-Report-1932.pdf) |

**Coverage limits**

No clean sector or comparable RCA cash capex / sales. RCA’s specific index contribution is unavailable.

## Japan · property collateral, equities and business investment

The Nikkei 225, OTC shares and commercial land peaked at different times. Property developers also borrowed through nonbanks. The 1988 Tokyo multiple falls materially under French and Poterba’s accounting adjustments. The 1989 nonfinancial-company sample differs from their broad Tokyo series.

| Measure | Dated evidence | Sources |
|---|---|---|
| Build | All banks’ direct real estate loans rose from ¥25.3tn in FY1985 to ¥48.8tn in FY1989, from 9.06% to 12.27% of loans. Business investment was about 20% of GDP in 1990. | [JP4](https://www.elibrary.imf.org/view/journals/001/1993/085/article-A001-en.xml) [JP7](https://www.elibrary.imf.org/display/book/9781557758729/ch04.xml) |
| Pricing | The 1988 TSE P/E was 54.3× reported or an estimated 32.1× on US accounting. The nonfinancial NRI 350 ended 1989 at 53.7×. | [JP3](https://www.nber.org/system/files/working_papers/w3290/w3290.pdf) |
| Timing | The BoJ raised its discount rate on 31 May 1989. The Nikkei 225 peaked on 29 December. Property lending guidance followed on 27 March 1990. The OTC index rose almost 60% after end-1989 to its 9 July 1990 peak, and six-city commercial land peaked that September. | [JP5](https://www.boj.or.jp/en/statistics/boj/other/discount/discount.htm) [JP2](https://www2.boj.or.jp/archive/en/announcements/press/koen_2010/ko1008a.htm) [JP6](https://www.bis.org/publications/working-paper-536-macroprudential-policy-instrument-blunt.pdf) [JP1](https://www.imes.boj.or.jp/research/papers/english/me19-s1-14.pdf) |
| Reset | Business fixed investment contributed 2.0 percentage points of real growth in 1990, then −1.1 in 1992 and −1.9 in 1993. | [JP8](https://www.imes.boj.or.jp/research/papers/english/me19-s1-5.pdf) |

**Coverage limits**

Business investment covers the whole economy. Property-only investment is unavailable. OTC divergence is available, constituent attribution is missing. Market multiples only. No consistent company earnings bridge.

## United States · telecoms and the internet

Incumbents and new operators financed very different build-outs. In 2000 SBC and BellSouth covered cash capital spending with operating cash flows. Level 3 spent over five times its operating cash flow. SBC and BellSouth formed Cingular in October 2000, breaking comparability across years. Level 3 also had coal revenue. Cisco’s 2001 sales still exceeded 2000 sales, yet excess inventory and other charges drove a reported loss. The annual high multiple uses the highest closing price and earnings for the whole fiscal year. WorldCom’s disclosure shows why reported company capex warrants a separate check against asset-type expenditure.

| Measure | Dated evidence | Sources |
|---|---|---|
| Build | US private communication equipment investment went from 0.831% of GDP in 1995 to 1.203% in 2000 and 0.766% in 2002. Broader information processing equipment reached 2.866% in 2000, including communications. | [TC1](https://fred.stlouisfed.org/data/C275RC1A027NBEA) [TC2](https://fred.stlouisfed.org/data/Y034RC1A027NBEA) [GDP](https://fred.stlouisfed.org/data/GDPA) |
| Pricing | Fidelity attributed about 70% of the S&P 500’s 1999 total return to technology. Cisco’s high close / full-year diluted EPS rose from 115.6× in FY1999 to 222.4× in FY2000. | [TC7](https://www.sec.gov/Archives/edgar/data/23355/000002335500000001/0000023355-00-000001.txt) [TC4](https://www.cisco.com/c/dam/en_us/about/ac49/ac20/downloads/annualreport/ar2000/pdf/Cisco_00_AR.pdf) [TC5](https://www.sec.gov/Archives/edgar/data/858877/000089161802004345/f84358exv13.htm) |
| Funding | Global telecom borrowers announced \$333.8bn of loan facilities and \$119.4bn of bonds in 2000. Net external funding for a US internet sample shifted from +\$6.7bn in H1 to −\$0.8bn in H2. | [TC6](https://www.bis.org/publications/cgfs-paper-19-it-innovations-and-financing-patterns-implications-financial-system.pdf) |
| Stress | Cisco moved from \$2.668bn profit to a \$1.014bn loss in FY2001, with a \$2.2bn excess inventory charge. Telecom accounted for 56.4% of global corporate bond defaults by value in 2002. | [TC5](https://www.sec.gov/Archives/edgar/data/858877/000089161802004345/f84358exv13.htm) [TC8](https://www.oecd.org/content/dam/oecd/en/publications/reports/2003/06/after-the-telecommunications-bubble_g17a1480/311813664474.pdf) |
| Accounting | WorldCom’s 25 June 2002 announcement identified \$3.852bn of line costs improperly capitalised in 2001 and 2002 Q1. Chapter 11 followed on 21 July. | [TC9](https://www.sec.gov/Archives/edgar/data/723527/000091205702025338/a2083227zex-99_1.txt) [TC10](https://www.sec.gov/Archives/edgar/data/723527/000090951802000544/mv7-22_ex991.txt) |

**Coverage limits**

Cisco represents equipment suppliers. No clean carrier-group EPS series. The technology return attribution covers the sector. The separate breadth study gives issuer contributions.

## China · stimulus, construction orders and local funding

The headline package was a multi-year plan with central, local and private participation. The major works and urban grid allocation covered only part of it. China Railway’s profits rose sharply from a depressed base. By 2011 new contract value was falling. The interbank squeeze came later. The audit’s local debt measure includes obligations outside infrastructure.

| Measure | Dated evidence | Sources |
|---|---|---|
| Policy | The November 2008 announcement covered about CNY 4tn through end-2010. The March 2009 plan specified CNY 1.18tn from the centre, with CNY 1.5tn of total spending allocated to major infrastructure and urban grids. | [CN1](http://www.mof.gov.cn/zhengwuxinxi/caijingshidian/xinhuanet/200811/t20081110_88926.htm) [CN2](https://www.ndrc.gov.cn/xwdt/xwfb/200903/t20090309_957337.html) |
| Build | Infrastructure FAI excluding electricity grew 44.3% in 2009. Broader non-residential structures rose from 16% of GDP in 2008 to 20% in 2010. | [CN3](https://www.stats.gov.cn/english/NewsEvents/201001/t20100121_26281.html) [CN5](https://www.brookings.edu/wp-content/uploads/2016/09/3_baihsiehsong.pdf) |
| Pricing | China Railway Group A shares ended 2008, 2009 and 2010 at 86.03×, 19.50× and 12.30×. Prices were CNY 5.42, 6.30 and 4.33. Group attributable profit rose from CNY 1.35bn in 2008 to CNY 7.398bn in 2010. New contract value fell 22.4% in 2011. | [CN9](https://zb.crec.cn/zgztywz/investor_relations/stock_information/share_data/index.html) [CN10](https://www1.hkexnews.hk/listedco/listconews/sehk/2012/0330/ltn201203307152.pdf) |
| Funding | Bank loans provided 50.76%, bonds 10.71% and trusts 7% of June 2013 direct local debt. The seven-day repo intraday range hit 2,329 bp on 20 June. Local financing vehicle debt overlaps direct local debt. | [CN6](https://documents1.worldbank.org/curated/en/814051468001487842/pdf/102612-WP-P154694-PUBLIC-Box394846B.pdf) [CN7](https://www.imf.org/external/pubs/ft/wp/2016/wp16187.pdf) [CN8](https://www.bis.org/publications/interbank-volatility-china) |

**Coverage limits**

Fixed asset investment (FAI) is an administrative measure. Its coverage differs across vintages and from national accounts. No aligned contribution of infrastructure firms to index gains.

## United States · tight oil and financing

Tight-oil output rose before the fall in crude. The national accounts cover conventional wells and gas as well. EOG’s high-price multiple fell slightly between 2013 and 2014 as earnings caught up. Its 2015 spending fell in dollars but rose relative to operating cash flow. Impairments drove much of the loss. The comparison is sensitive to replenishment needs and the commodity price.

| Measure | Dated evidence | Sources |
|---|---|---|
| Build | US tight oil rose from under 1m barrels/day in 2010 to over 3m in 2013 H2. US petroleum and gas wells and exploration rose from 0.576% of GDP in 2010 to 0.964% in 2014 and fell to 0.339% by 2016. | [SH2](https://www.eia.gov/outlooks/archive/aeo14/tight_oil.php) [SH1](https://fred.stlouisfed.org/data/C319RC1A027NBEA) [GDP](https://fred.stlouisfed.org/data/GDPA) |
| Pricing | EOG’s high price / diluted EPS was 23.4× in 2013 and 22.3× in 2014. EPS moved from \$5.32 in 2014 to −\$8.29 in 2015 with \$6.326bn of impairments. | [SH5](https://www.sec.gov/Archives/edgar/data/821189/000082118915000010/a2014123110-k.htm) [SH6](https://www.sec.gov/Archives/edgar/data/821189/000082118916000054/a2015123110-k.htm) |
| Funding | Property additions absorbed 95.35% of EOG operating cash in 2014 and 139.44% in 2015. At 44 onshore producers, principal repayments used 83% of operating cash in the year to June 2015. Refinancing means that share cannot be subtracted directly from an investment budget. | [SH6](https://www.sec.gov/Archives/edgar/data/821189/000082118916000054/a2015123110-k.htm) [SH3](https://www.eia.gov/petroleum/weekly/archive/2015/150910/includes/analysis_print.php) |
| Shock | OPEC retained its output target on 27 November 2014. EIA reported an average 11 percentage point high-yield energy spread since August in its 18 September 2015 release. | [SH9](https://www.opec.org/pr-detail/84-27-nov-2014.html) [SH7](https://www.eia.gov/TodayinEnergy/detail.php?id=22992) |

**Coverage limits**

US shale-only capex / GDP is missing. Use broader upstream expenditure as context. The company sample lacks issuer-level index attribution. Sector figures are in the separate breadth study. EOG reported a loss in 2015. Its P/E is undefined.
