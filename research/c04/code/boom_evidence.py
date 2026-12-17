"""Compile the historical investment-cycle exhibits from public point evidence.

Run with Python 3.10+ from any directory. Observations below are manually
transcribed from identified passages and tables. No graph digitisation, API
credentials, fiscal-to-calendar shifts, event imputation or market tape needed.
Use source IDs and locators to audit the transcription. The builder is offline
on purpose so changes to public pages cannot silently alter the observations.
"""
from __future__ import annotations

import csv
from datetime import date
from pathlib import Path
import re


OUT = Path(__file__).resolve().parents[1] / "phase4"
ACCESSED = "2026-12-15"
SOURCES = {}
ROWS = []
GAPS = {}
NOTES = {}
NAMES = {}


def source(key, title, url, retrieval):
    assert key not in SOURCES and url.startswith(("https://", "http://"))
    SOURCES[key] = dict(source_id=key, source=title, url=url,
                        retrieval=retrieval, accessed_utc=ACCESSED)


def period_type(period):
    if "/" in period:
        a, b = period.split("/")
        assert a <= b
        return period_type(a) + " to " + period_type(b)
    if re.fullmatch(r"\d{4}", period):
        return "year"
    if re.fullmatch(r"\d{4}-Q[1-4]", period):
        return "quarter"
    if re.fullmatch(r"\d{4}-\d{2}", period):
        date.fromisoformat(period + "-01")
        return "month"
    date.fromisoformat(period)
    return "day"


def cycle(code, name, observations, gaps):
    assert code not in NAMES
    NAMES[code] = name
    NOTES[code] = observations
    GAPS[code] = gaps

    def record(period, stage, dimension, metric, value, unit, ref, locator,
               basis="", qualifier="=", upper=None, second=""):
        # Stars flag point observations useful for identifying an economic phase.
        # Only MARKERS determines the main chart endpoint.
        assert stage.strip("*") in {"early", "acceleration", "peak", "stress", "reset"}
        assert (value is None) == (qualifier == "event")
        assert (upper is None) == (qualifier != "range")
        if upper is not None:
            assert value <= upper
        ROWS.append(dict(
            cycle=code, period=period, precision=period_type(period),
            stage=stage.strip("*"), phase_marker=int(stage.endswith("*")),
            dimension=dimension, metric=metric, qualifier=qualifier,
            value=value, upper=upper, unit=unit, basis=basis,
            **SOURCES[ref], locator=locator, related_id=second,
            related_url=SOURCES[second]["url"] if second else "",
        ))
    return record


def pct(n, d):
    return round(100 * n / d, 2)


# Railway finance and construction
source("UK1", "G. Campbell, Cross-Section of a Bubble (2010), MPRA 21821",
       "https://mpra.ub.uni-muenchen.de/21821/1/MPRA_paper_21821.pdf", "Exa fetch, public text")
source("UK2", "G. Campbell, Leveraging the British Railway Mania (2010), MPRA 21822",
       "https://mpra.ub.uni-muenchen.de/21822/1/MPRA_paper_21822.pdf", "Exa fetch, public text")
source("UK3", "G. Campbell, Deriving the Railway Mania (2013), citing Mitchell (1964)",
       "https://pureadmin.qub.ac.uk/ws/files/17386220/RailwayDeriving.pdf", "Exa fetch, public text")
source("UK4", "S. McCartney, Managerial Failure in early Victorian Britain (online 2022)",
       "https://www.tandfonline.com/doi/full/10.1080/00076791.2022.2096877", "Exa fetch, public text")
source("UK5", "M. Anson et al., Bank of England Staff Working Paper 794 (2019)",
       "https://www.bankofengland.co.uk/-/media/boe/files/working-paper/2019/the-bank-of-england-and-central-bank-credit-rationing-during-the-crisis-of-1847.pdf", "Exa fetch, public text")
source("US1", "R. M. Pereira, W. J. Hausman and A. M. Pereira, Railroads and Economic Growth in the Antebellum United States (2014)",
       "https://economics.wm.edu/wp/cwm_wp153.pdf", "Exa fetch, public text")
source("US2", "E. R. Wicker, Railroad Investment Before the Civil War (NBER, 1960)",
       "https://www.nber.org/system/files/chapters/c2488/c2488.pdf", "Exa fetch, public text")
source("US3", "R. Fels, American Business Cycles, 1865–79, American Economic Review (1951)",
       "https://www.ltadvisors.net/Info/research/1873cycle.pdf", "Exa fetch, public text")
source("US4", "J. E. Thompson, Role of financial accounting in investing in 1870s America (2011)",
       "https://egrove.olemiss.edu/cgi/viewcontent.cgi?article=1799&context=aah_journal", "Exa fetch, public text")
source("US5", "G. Richardson and T. Sablik, Banking Panics of the Gilded Age (Federal Reserve History)",
       "https://www.federalreservehistory.org/essays/banking-panics-of-the-gilded-age", "Exa fetch, public text")
source("US6", "R. E. Gallman and P. W. Rhode, Gallman’s Annual Product Series, 1834–1909 (NBER, 2020)",
       "https://www.nber.org/system/files/chapters/c14393/c14393.pdf", "Exa fetch, public text")

uk = cycle("UK_RAIL", "Britain · railway promotion, calls and construction",
           "Share prices peaked before commitments turned into cash calls. "
           "The peak in reported investment followed in 1847 and openings peaked a year later. "
           "The changing set of companies means the shrinking unpaid balance cannot all be treated as cash collected. "
           "Dividend on par measures distributions relative to capital paid in. Yield uses market value.",
           {"valuation": "No like-for-like leader P/E. Established-line dividend yield is available.",
            "concentration": "Industry and non-rail price indices lack contribution to a common index.",
            "earnings": "Dividends proxy payouts. No consistent aggregate EPS."})
for period, stage, val in [("1843", "early", 4.6), ("1844-02", "early*", 3.3),
                           ("1848-10", "reset", 7.3)]:
    uk(period, stage, "valuation", "Established rail dividend yield", val, "%",
       "UK1", "§4, Fig. 3 discussion", "Total dividends / market cap. First point at start of year.")
for period, stage, val in [("1843", "early", 4.3), ("1847-07", "peak", 7.2),
                           ("1850", "reset", 2.9)]:
    uk(period, stage, "payout", "Established rail dividend on par", val, "%",
       "UK1", "§4, Fig. 2 discussion", "Beginning 1843, peak July 1847, end 1850.")
for label, val in [("All rail", 1984), ("Established rail", 1718), ("Non-rail", 1152)]:
    uk("1845-08-08", "peak*" if label == "All rail" else "peak", "price",
       label + " price index", val, "Jan 1843 = 1000", "UK1", "§4, Fig. 1 discussion",
       "Weekly. All rail includes listed ordinary equity in Great Britain and Ireland.")
for period, stage, nominal, paid, n in [("1844-12-27", "early", 39.6, 3.7, 44),
                                         ("1845-12-26", "acceleration", 158, 15.6, 186),
                                         ("1846-12-25", "acceleration", 129, 24.8, 112),
                                         ("1847-12-31", "stress", 94.4, 36, 81),
                                         ("1848-12-29", "reset", 79, 48.5, 69)]:
    uk(period, stage, "breadth", "New rail companies on LSE", n, "companies",
       "UK2", "Table 5", "Sample of lines with nominal and paid values.")
    uk(period, stage + ("*" if n == 186 else ""), "funding", "Paid share of new rail commitments",
       pct(paid, nominal), "%", "UK2", "Table 5",
       f"Paid / nominal across listed new railways, £{paid}m / £{nominal}m. Cohort changes.")
for year, stage, miles in [("1845", "acceleration", 2816), ("1846", "peak", 4540)]:
    uk(year, stage, "commitments", "Parliamentary authorisations", miles, "miles", "UK4",
       "Paragraph on 272 Acts and mileage authorised", "Permission to build.")
uk("1848", "peak", "capacity", "Rail lines opened", 1400, "miles", "UK4",
   "Paragraph on 272 Acts and mileage authorised", "Physical opening peak.")
for year, stage, share in [("1846", "acceleration", 5.7), ("1847", "peak*", 6.7),
                           ("1848", "reset", 4.7)]:
    uk(year, stage, "capex", "Rail investment / GDP", share, "%", "UK3",
       "Accepted manuscript, discussion of Mitchell’s 1846–48 estimates", "UK railway investment.")
uk("1847-10-25", "stress*", "funding", "Government indemnifies Bank of England", None,
   "", "UK5", "Discussion of suspension immediately before n.21",
   "Systemic crisis. Permission to expand lending, legal note limit did not need to be exceeded.",
   "event")

us = cycle("US_RAIL", "United States · two railroad build-outs",
           "Prewar net capital formation and postwar gross new construction use different national-account concepts. "
           "The postwar building peak depends on the mileage series. Both show a decline before the failure of Jay Cooke. "
           "Securities counts reflect how rail-heavy the exchanges were, without measuring invested dollars. "
           "Gallman and Rhode’s qualification applies to the pooled construction estimates. "
           "“These series were not constructed for analysis as annual series.”",
           {"valuation": "No consistent railroad leader multiple.",
            "concentration": "Counts of securities only. Market-value weights and return contributions missing.",
            "earnings": "No aligned railroad earnings and price series."})
for years, stage, ratio in [("1840/1849", "early", 0.68), ("1850/1859", "acceleration*", 1.72)]:
    us(years, stage, "capex", "Net railroad capital formation / GDP", ratio, "%",
       "US1", "§2.1 and Table 1", "Decade summary. Both series in constant 1860 dollars.")
for year, stage, a, b in [("1840", "early*", 2818, 2755), ("1850", "acceleration", 9021, 8572),
                          ("1860", "acceleration", 30626, 28920)]:
    us(year, stage, "capacity", "Rail network estimates", min(a, b), "miles", "US2",
       "Table 1, columns 1–2", f"Poor {a}, Shuman {b}. Spread across series.", "range", max(a, b))
for years, stage, c, y in [
        ("1869/1871", "acceleration", [158, 233, 196], [5347, 5355, 5317.3]),
        ("1872/1874", "stress", [189, 125, 47], [6298.1, 6461.1, 6319.3])]:
    us(years, stage, "capex", "Gross new railroad construction / GNP ex inventories",
       pct(sum(c), sum(y)), "%", "US6", "Table 5.2, original columns, first six rows",
       f"Ratio of sums, $m in 1860 prices. Construction {c} / GNP {y}. "
       "These series were not constructed for analysis as annual series.")
for year, stage, a, b in [("1868", "early", 3179, 2468), ("1870", "acceleration", 6078, 5658),
                          ("1871", "peak*", 7379, 6660), ("1872", "peak*", 5870, 7439),
                          ("1873", "stress", 4097, 5217), ("1874", "reset", 2117, 2584)]:
    us(year, stage, "capacity", "Rail mileage built", min(a, b), "miles", "US3",
       "Table I, production series 4a and 4b", f"ICC {a}, 10th Census {b}. Spread across series.",
       "range", max(a, b))
for label, n, total in [("stocks", 192, 192 + 15 + 12 + 12 + 2 + 4 + 2 + 5 + 4 + 21),
                        ("bonds", 736, 736 + 30 + 29 + 8)]:
    us("1870", "acceleration", "breadth", f"Rail share of tabulated {label}", pct(n, total),
       "% of issues", "US4", "Table 1, principal cities",
       f"{n} / {total} issues. Street rail excluded from numerator. Local financial stocks omitted.")
us("1873-09-18", "stress*", "funding", "Jay Cooke & Co. fails", None, "", "US5",
   "The Panic of 1873, paragraph on Northern Pacific", "Railroad refinancing shock.", "event")
us("1873-09", "stress", "funding", "Northern Pacific bond placement by Jay Cooke",
   20, "USD m sold", "US4", "Text after Table 1, citing NYT 1873d",
   "Under $20m sold of at least $60m. Upper bound from reported limits. Underwriter owed interest on unsold bonds.",
   "<")
us("1873-09-12/1873-11-07", "stress", "price", "Average stock price change in NYT sample",
   -39.5, "%", "US4", "After Table 1, panic and n.6",
   "15 quoted stocks. Sample average only, range of losses 21.5% to 54%.")


# Electrical equipment, autos and radio
source("GDP", "BEA, annual nominal GDP, FRED series GDPA",
       "https://fred.stlouisfed.org/data/GDPA", "Exa fetch, public text")
source("EL1", "M. J. Ulmer, Capital in Transportation, Communications, and Public Utilities (1960), Appendix D",
       "https://www.nber.org/system/files/chapters/c1498/c1498.pdf", "Exa fetch, public text")
source("EL2", "A. R. Koch, The Financing of Large Corporations, 1920–39 (NBER, 1943), The Securities Market",
       "https://www.nber.org/system/files/chapters/c5892/c5892.pdf", "Exa fetch, public text")
source("EL3", "W. D. Devine Jr., From Shafts to Wires (1983)",
       "https://gwern.net/doc/economics/automation/1983-devine.pdf", "Exa fetch, public text")
source("EL4", "M. L. Olney, Avoiding Default (1999)",
       "http://www.parisschoolofeconomics.com/hautcoeur-pierre-cyrille/M1_Histoire/Olney_1929-credit.pdf", "Exa fetch, public text")
source("EL5", "General Motors, 1929 Annual Report",
       "https://dn721901.ca.archive.org/0/items/general-motors-annual-reports/gm1929.pdf", "Exa fetch, public text")
source("EL6", "G. Sirkin, The Stock Market of 1929 Revisited (1975), via FRASER",
       "https://fraser.stlouisfed.org/files/docs/meltzer/sirsto75.pdf", "Exa fetch, public text")
source("EL7", "E. N. White, The Stock Market Boom and Crash of 1929 Revisited (1990)",
       "https://www.rose-hulman.edu/%7Ebremmer/EMGT/paper/white.pdf", "Exa fetch, public text")
source("RA1", "P. Scott and J. T. Walker, Bringing radio into America’s homes (2016)",
       "https://centaur.reading.ac.uk/48682/3/US%20radio%20marketing%20paper%20formtted%20March%202015.pdf", "Exa fetch, public text")
source("RA2", "Radio Corporation of America, 1928 Annual Report",
       "https://www.worldradiohistory.com/Archive-Station-Albums/Networks/NBC-Annual-Reports/RCA-Annual-Report-1928.pdf", "Exa fetch, public text")
source("RA3", "Radio Corporation of America, 1929 Annual Report",
       "https://www.worldradiohistory.com/Archive-Station-Albums/Networks/NBC-Annual-Reports/RCA-Annual-Report-1929.pdf", "Exa fetch, public text")
source("RA4", "Radio Corporation of America, 1930 Annual Report",
       "https://www.worldradiohistory.com/Archive-Station-Albums/Networks/NBC-Annual-Reports/RCA-Annual-Report-1930.pdf", "Exa fetch, public text")
source("RA5", "Radio Corporation of America, 1931 Annual Report",
       "https://www.worldradiohistory.com/Archive-Station-Albums/Networks/NBC-Annual-Reports/RCA-Annual-Report-1931.pdf", "Exa fetch, public text")
source("RA6", "Radio Corporation of America, 1932 Annual Report",
       "https://www.worldradiohistory.com/Archive-Station-Albums/Networks/NBC-Annual-Reports/RCA-Annual-Report-1932.pdf", "Exa fetch, public text")

# GDP dollars billion. FRED label YYYY-01-01 denotes the year, not a release date.
gdp = {"1929": 104.556, "1930": 92.160, "1931": 77.391, "1932": 59.522, "1933": 57.154}

el = cycle("US_POWER_AUTO", "United States · electric power and autos",
           "The factory conversion was already well advanced before the equity boom. "
           "Power spending reached $791.6m in 1924. The smaller 1930 rebound came alongside a surge in securities issuance. "
           "In autos, the dollar volume of GMAC contracts grew even as instalment penetration fell from its 1924 reading. "
           "The 1929 multiples use each stock’s own high and the full year’s eventual earnings. They cannot date a common market peak.",
           {"concentration": "Issuer return contributions for these leaders are missing. See the separate breadth comparison.",
            "auto_capex": "GM reports the change in plant accounts. Standalone auto-industry cash capex is missing.",
            "funding_mix": "The historical financing split is multi-year. Single-year debt shares are unavailable."})
for year, stage, electric, all_hp in [
        ("1909", "early", 4582, 18563), ("1919", "early*", 15612, 29394),
        ("1929", "acceleration", 33844, 43158), ("1939", "reset", 44827, 52055)]:
    el(year, stage, "adoption", "Electric drive in US manufacturing", pct(electric, all_hp),
       "% of horsepower", "EL3", "Table 3, p.351, cols. 6 and 7",
       f"Motor / total drive capacity, {electric} / {all_hp} thousand horsepower.")
for year, stage, gross in [
        ("1920", "early", 296.5), ("1922", "acceleration", 383.8),
        ("1923", "acceleration*", 693.4), ("1924", "peak*", 791.6),
        ("1929", "peak", 699.4), ("1930", "stress", 769),
        ("1931", "stress", 469.4), ("1932", "stress", 233.6), ("1933", "reset", 128.7)]:
    el(year, stage, "capex", "Electric light and power gross expenditure", gross, "USD m",
       "EL1", "Table D-1, pp.320–321, col. 3", "Nominal plant and equipment expenditure.")
    if year in gdp:
        el(year, stage, "capex", "Electric light and power gross expenditure / GDP",
           round(gross / (10 * gdp[year]), 3), "%", "EL1",
           "Table D-1, pp.320–321, col. 3 and GDPA same-year row",
           f"Nominal USD {gross}m / US GDP USD {gdp[year]}bn, expressed in percent.", second="GDP")
for year, stage, issues in [
        ("1925", "early", 260), ("1927", "acceleration", 830), ("1929", "peak", 624),
        ("1930", "peak*", 894), ("1931", "stress", 424), ("1932", "stress", 166),
        ("1933", "reset", 7)]:
    el(year, stage, "funding", "Electric light and power new capital issues", issues, "USD m",
       "EL2", "p.100, Electric Light and Power Companies, Electrical World estimates",
       "Financing series. Coverage and timing can differ from construction outlays.")
for year, stage, share, new in [
        ("1924", "early", 70, 253649), ("1927", "acceleration", 58, 847994),
        ("1929", "peak", 61, 1133117), ("1930", "stress", 61, 911492),
        ("1932", "stress", 55, 412527)]:
    el(year, stage, "funding", "New US cars purchased on instalment", share, "%",
       "EL4", "Table II, new cars bought on instalment", "Retail financing.")
    el(year, stage, "funding", "GMAC new contracts", new / 1000, "USD m",
       "EL4", "Table II, GMAC column", "Reported $000s / 1000.")
for year, stage, loss in [("1929", "peak", 4.2), ("1930", "stress", 5.4),
                          ("1931", "stress", 8.5), ("1932", "stress*", 10.4)]:
    el(year, stage, "credit", "Car repossessions", loss, "%", "EL4",
       "Table III, national average, all cars", "National Association of Sales Finance Companies series.")
for year, earnings in [("1928", 6.14), ("1929", 5.49)]:
    el(year, "peak", "earnings", "GM common earnings per share", earnings, "USD/share",
       "EL5", "Earnings on $10 par value common shares", "Comparable basis per GM.")
el("1929", "peak", "investment_proxy", "GM increase in plant accounts / sales",
   pct(67, 1504.404472), "%", "EL5", "Real estate, plant and equipment discussion and consolidated sales",
   "Nearly $67m increase / $1,504,404,472 sales excluding intercompany items. Balance sheet change.", "about")

ra = cycle("US_RADIO", "United States · radio adoption and RCA",
           "Household penetration continued rising through the slump. "
           "The 1929 Victor acquisition changed the scope of consolidation. "
           "RCA transferred less to surplus in 1929 despite reporting more gross income. "
           "By 1930 preferred dividends absorbed almost all reported profit. RCA omitted its B preferred dividend the following fourth quarter. "
           "The inventory write-down charged against surplus also makes the income line an incomplete loss measure.",
           {"capex": "No clean sector or comparable RCA cash capex / sales.",
            "concentration": "RCA’s specific index contribution is unavailable."})
for year, stage, pct_homes in [("1922", "early*", 1), ("1926", "acceleration*", 16),
                               ("1930", "stress", 45.8), ("1935", "reset", 67.3)]:
    ra(year, stage, "adoption", "US radio penetration", pct_homes, "% of homes", "RA1",
       "Introduction, n.iv", "Authors’ estimates. Survey definitions vary.",
       "<" if year == "1922" else "=")
for year, share in [("1928", 70), ("1930", 75)]:
    ra(year, "acceleration" if year == "1928" else "stress", "funding",
       "Sets sold on deferred payments", share, "%", "RA1", "Credit sales, n.lxv",
       "Retail estimates from different sources.", "about")
ra("1929-02", "acceleration", "funding", "Shareholders approve Victor purchase", None,
   "", "RA3", "Victor Talking Machine Company acquisition terms",
   "One B preferred, one new common plus $5 cash per Victor common share.", "event")
for year, stage, gross, profit, ref, place in [
        ("1927", "early", 65.418621, 8.478320, "RA2", "Comparative summary of operations"),
        ("1928", "acceleration", 101.851603, 19.834799, "RA2", "Comparative summary of operations"),
        ("1929", "peak", 182.137739, 15.892562, "RA3", "p.14, consolidated statement"),
        ("1930", "stress", 137.037596, 5.526293, "RA4", "Opening letter to shareholders"),
        ("1931", "stress", 102.645419, 0.768903, "RA5", "Opening letter to shareholders"),
        ("1932", "reset", 67.361143, -1.133586, "RA6", "Opening letter to shareholders")]:
    ra(year, stage, "scale", "RCA gross income, all sources", gross, "USD m", ref, place,
       "Period reporting convention. Victor acquisition changes scope in 1929.")
    ra(year, stage + ("*" if year == "1932" else ""), "earnings",
       "RCA profit before preferred distributions", profit, "USD m", ref, place,
       "1927–29 transfer to surplus. Subsequent net income or loss. Period accounting.")
ra("1930", "stress", "funding", "Preferred dividends / net income", pct(5206000, 5526293),
   "%", "RA4", "Opening letter to shareholders", "$5,206,000 / $5,526,293.")
ra("1931", "stress", "earnings", "Inventory write-down in surplus account", 10.359,
   "USD m", "RA5", "Consolidated surplus statement, write-down of inventories")
ra("1931-Q4", "stress*", "funding", "RCA omits B preferred dividend", None,
   "", "RA5", "Consolidated balance sheet, preferred B line",
   "No dividend paid for the last quarter. Preferred A still paid.", "event")

for group, name, high, growth in [(el, "GE", 44.9, 11.8), (el, "GM", 16.9, 7.9),
                                  (el, "Westinghouse", 28.8, 9.6), (ra, "RCA", 60, 16.2)]:
    group("1929", "peak*" if name in {"GE", "RCA"} else "peak", "valuation",
          name + " high price / full-year EPS", high, "x", "EL6", "p.225, Table I and **",
          "Retrospective. Stocks reached highs on different dates.")
    group("1925/1929", "acceleration", "earnings", name + " annual EPS change", growth, "%",
          "EL6", "p.225, Table I, right column", "Author’s annual change statistic.")
for group, name, change in [(el, "GM", 7), (ra, "RCA", 14)]:
    group("1929", "peak", "valuation", "Dow constituent median high price / full-year EPS",
          20.4, "x", "EL6", "p.225, Table I, median and *",
          "Profitable names only. Curtiss-Wright excluded. Retrospective high multiples.")
    group("1928-03-05", "acceleration", "price", name + " price change in week starting",
          change, "%", "EL7", "Discussion of Frederick Lewis Allen’s March date",
          "Period starts Monday. Through week-end, as described by White.", "about")


# Communications and internet investment
source("TC1", "BEA, annual nonresidential communication equipment, FRED C275RC1A027NBEA",
       "https://fred.stlouisfed.org/data/C275RC1A027NBEA", "Exa fetch, public text")
source("TC2", "BEA, annual information processing equipment, FRED Y034RC1A027NBEA",
       "https://fred.stlouisfed.org/data/Y034RC1A027NBEA", "Exa fetch, public text")
source("TC3", "Couper, Hejkal and Wolman, Boom and Bust in Telecommunications (Richmond Fed)",
       "https://www.richmondfed.org/~/media/richmondfedorg/publications/research/economic_quarterly/2003/fall/pdf/wolman.pdf", "Exa fetch, public text")
source("TC4", "Cisco Systems, fiscal 2000 annual report",
       "https://www.cisco.com/c/dam/en_us/about/ac49/ac20/downloads/annualreport/ar2000/pdf/Cisco_00_AR.pdf", "Exa fetch, public text")
source("TC5", "Cisco Systems, fiscal 2002 10-K, Exhibit 13",
       "https://www.sec.gov/Archives/edgar/data/858877/000089161802004345/f84358exv13.htm", "Exa fetch, public text")
source("TC6", "BIS Committee on the Global Financial System, IT innovations and financing patterns (2002)",
       "https://www.bis.org/publications/cgfs-paper-19-it-innovations-and-financing-patterns-implications-financial-system.pdf", "Exa fetch, public text")
source("TC7", "Fidelity Congress Street Fund, 1999 annual report to shareholders (SEC)",
       "https://www.sec.gov/Archives/edgar/data/23355/000002335500000001/0000023355-00-000001.txt", "Exa fetch, public text")
source("TC8", "Lenain and Paltridge, After the Telecommunications Bubble (OECD, 2003)",
       "https://www.oecd.org/content/dam/oecd/en/publications/reports/2003/06/after-the-telecommunications-bubble_g17a1480/311813664474.pdf", "Exa fetch, public text")
source("TC9", "WorldCom, restatement notice, Exhibit 99.1 (SEC)",
       "https://www.sec.gov/Archives/edgar/data/723527/000091205702025338/a2083227zex-99_1.txt", "Exa fetch, public text")
source("TC10", "WorldCom, Chapter 11 announcement, Exhibit 99.1 (SEC)",
       "https://www.sec.gov/Archives/edgar/data/723527/000090951802000544/mv7-22_ex991.txt", "Exa fetch, public text")

tc = cycle("US_TELECOM", "United States · telecoms and the internet",
           "Incumbents and new operators financed very different build-outs. In 2000 SBC and BellSouth covered "
           "cash capital spending with operating cash flows. Level 3 spent over five times its operating cash flow. "
           "SBC and BellSouth formed Cingular in October 2000, breaking comparability across years. Level 3 also had coal revenue. "
           "Cisco’s 2001 sales still exceeded 2000 sales, yet excess inventory and other charges drove a reported loss. "
           "The annual high multiple uses the highest closing price and earnings for the whole fiscal year. "
           "WorldCom’s disclosure shows why reported company capex warrants a separate check against asset-type expenditure.",
           {"issuer_coverage": "Cisco represents equipment suppliers. No clean carrier-group EPS series.",
            "concentration": "The technology return attribution covers the sector. The separate breadth study gives issuer contributions."})
for year, stage, comm, equipment, nominal in [
        ("1995", "early*", 63.455, 188.368, 7639.749), ("1996", "early", 70.753, 204.668, 8073.122),
        ("1997", "acceleration", 80.001, 222.795, 8577.552), ("1998", "acceleration", 87.056, 240.106, 9062.817),
        ("1999", "acceleration", 98.739, 259.759, 9631.172), ("2000", "peak*", 123.323, 293.795, 10250.952),
        ("2001", "stress", 109.102, 265.929, 10581.929), ("2002", "reset", 83.735, 236.735, 10929.108)]:
    for name, amount, ref in [("Communication", comm, "TC1"), ("Information processing", equipment, "TC2")]:
        tc(year, stage if ref == "TC1" else stage.strip("*"), "capex",
           name + " equipment investment / GDP", round(100 * amount / nominal, 3), "%",
           ref, "Annual observation and GDPA same year",
           f"US nominal USD {amount}bn / {nominal}bn. Private purchases across industries. "
           "Communication equipment is included in information processing equipment.", second="GDP")
for year, stage, n in [("1996", "early", 30), ("2000", "peak", 711)]:
    tc(year, stage, "breadth", "Competitive local exchange carriers", n, "firms",
       "TC3", "Discussion next to n.17", "US CLECs.")
for period, stage, level in [("1997-04", "early", 198), ("2000-03", "peak", 1230),
                             ("2003-05-16", "reset", 136)]:
    tc(period, stage, "price", "Nasdaq telecom index", level, "index points",
       "TC3", "§2, opening text on Nasdaq telecoms", "As published, before chart rebasing.")
tc("2001", "stress", "earnings", "Communications industry after-tax profit",
   -20, "USD bn", "TC3", "§2, discussion of Fig. 4", "US industry series, contemporary vintage.", "about")
tc("1999", "acceleration*", "concentration", "Technology share of S&P 500 total return", 70,
   "% of return", "TC7", "Manager discussion of 12 months ending 31 December 1999",
   "Manager estimate. Benchmark return 21.04%. Broad technology, distinct from telecoms.", "about")
for when, stage, bonds, loans in [("1998", "early", 52.7, 138.7),
                                  ("1999", "acceleration", 83.6, 167.8),
                                  ("2000", "peak*", 119.4, 333.8), ("2001", "stress", 145.4, 215.3)]:
    tc(when, stage, "funding", "Global telecom loan facilities", loans, "USD bn", "TC6",
       "Table 4, telecommunications", "Announced facilities. Unused commitments may be included.")
    tc(when, stage.strip("*"), "funding", "Global telecom bond issues", bonds, "USD bn", "TC6",
       "Table 4, telecommunications", "Announced domestic and international issues.")
tc("1998/2001", "acceleration", "funding", "US telecom bonds / (bonds + loan facilities)",
   pct(99.1, 99.1 + 411.3), "%", "TC6", "Table 4, US row, telecommunications",
   "USD 99.1bn bonds, USD 411.3bn facilities. Announcements over four years.")
for period, stage, amount in [("1999", "acceleration", 10.5),
                              ("2000-01/2000-06", "peak", 6.7),
                              ("2000-07/2000-12", "stress*", -0.8)]:
    tc(period, stage, "funding", "US internet firms net external funding", amount,
       "USD bn", "TC6", "n.27, citing Antoniewicz (2001)",
       "Annual 1999, half-year 2000. Sample of internet-related firms.")
for period, stage, sales, earnings, eps, high in [
        ("1998-07-25", "early", 8489, 1331, 0.20, 17.20),
        ("1999-07-31", "acceleration", 12173, 2023, 0.29, 33.53),
        ("2000-07-29", "peak*", 18928, 2668, 0.36, 80.06),
        ("2001-07-28", "stress", 22293, -1014, -0.14, None),
        ("2002-07-27", "reset", 18915, 1893, 0.25, None)]:
    for metric, val in [("Cisco net sales", sales), ("Cisco net income", earnings)]:
        tc(period, stage.strip("*"), "earnings", metric, val, "USD m",
           "TC5", "Selected Financial Data", "Fiscal year ending on date. GAAP.")
    tc(period, stage.strip("*"), "earnings", "Cisco diluted EPS", eps, "USD/share",
       "TC5", "Selected Financial Data", "Fiscal year ending on date. GAAP.")
    if high:
        tc(period, stage, "valuation", "Cisco FY high close / FY diluted EPS",
           round(high / eps, 1), "x", "TC4",
           "Common stock information, quarterly highs and as-reported diluted EPS. See TC5.",
           f"USD {high} / {eps}. Split-adjusted. Date is fiscal year end. Ex post.", second="TC5")
tc("2001-07-28", "stress", "earnings", "Cisco additional excess inventory charge", 2.2,
   "USD bn", "TC5", "Product gross margin and inventory discussion",
   "Booked in fiscal Q3 of year ending on date.")
tc("2002-06-25", "stress", "accounting", "WorldCom discloses improperly capitalised line costs",
   round(3.055 + 0.797, 3), "USD bn", "TC9", "First paragraph",
   "Initial disclosure only, USD 3.055bn in 2001 plus USD 797m in 2002 Q1.")
tc("2002-07-21", "stress*", "funding", "WorldCom files for Chapter 11", None, "", "TC10",
   "Opening paragraph", "Company and substantially all active US subsidiaries.", "event")
tc("2002", "stress", "credit", "Telecom share of global corporate bond defaults", 56.4,
   "% of value", "TC8", "Discussion of Fig. 3, n.10",
   "Global default volume USD 163bn. Sector contribution to defaults.")

for period, stage, purchases, sales, ocf in [
        ("2000-07-29", "peak", 1086, 18928, 6141), ("2001-07-28", "stress", 2271, 22293, 6392),
        ("2002-07-27", "reset", 2641, 18915, 6587)]:
    for label, denominator in [("sales", sales), ("operating cash flow", ocf)]:
        tc(period, stage, "capex", "Cisco property and equipment purchases / " + label,
           pct(purchases, denominator), "%", "TC5",
           "Consolidated cash flows and Selected Financial Data. See capital expenditure discussion.",
           f"Fiscal year ending on date. USD {purchases}m / {denominator}m. "
           "FY2002 includes land and buildings acquired under synthetic leases.")


# US shale
source("SH9", "OPEC, 166th meeting communiqué",
       "https://www.opec.org/pr-detail/84-27-nov-2014.html", "Exa fetch, public text")
source("SH1", "BEA, investment in petroleum and gas exploration, shafts and wells, FRED C319RC1A027NBEA",
       "https://fred.stlouisfed.org/data/C319RC1A027NBEA", "Exa fetch, public text")
source("SH2", "US EIA, Annual Energy Outlook 2014, tight oil analysis",
       "https://www.eia.gov/outlooks/archive/aeo14/tight_oil.php", "Exa fetch, public text")
source("SH3", "US EIA, This Week in Petroleum, 10 September 2015",
       "https://www.eia.gov/petroleum/weekly/archive/2015/150910/includes/analysis_print.php", "Exa fetch, public text")
source("SH4", "Domanski et al., Oil and debt (BIS, March 2015)",
       "https://www.bis.org/publications/oil-and-debt", "Exa fetch, public text")
source("SH5", "EOG Resources, 2014 Form 10-K (SEC)",
       "https://www.sec.gov/Archives/edgar/data/821189/000082118915000010/a2014123110-k.htm", "Exa fetch, public text")
source("SH6", "EOG Resources, 2015 Form 10-K (SEC)",
       "https://www.sec.gov/Archives/edgar/data/821189/000082118916000054/a2015123110-k.htm", "Exa fetch, public text")
source("SH7", "US EIA, Today in Energy, 18 September 2015",
       "https://www.eia.gov/TodayinEnergy/detail.php?id=22992", "Exa fetch, public text")
source("SH8", "US EIA, This Week in Petroleum, 14 December 2016",
       "https://www.eia.gov/petroleum/weekly/archive/2016/161214/includes/analysis_print.php", "Exa fetch, public text")

sh = cycle("US_SHALE", "United States · tight oil and financing",
           "Tight-oil output rose before the fall in crude. "
           "The national accounts cover conventional wells and gas as well. "
           "EOG’s high-price multiple fell slightly between 2013 and 2014 as earnings caught up. "
           "Its 2015 spending fell in dollars but rose relative to operating cash flow. "
           "Impairments drove much of the loss. The comparison is sensitive to replenishment needs and the commodity price.",
           {"capex_scope": "US shale-only capex / GDP is missing. Use broader upstream expenditure as context.",
            "concentration": "The company sample lacks issuer-level index attribution. Sector figures are in the separate breadth study.",
            "valuation_gap": "EOG reported a loss in 2015. Its P/E is undefined."})
for year, stage, cap, nominal in [
        ("2010", "early", 86.634, 15048.971), ("2011", "acceleration", 113.462, 15599.732),
        ("2012", "acceleration", 141.900, 16253.970), ("2013", "acceleration", 140.789, 16880.683),
        ("2014", "peak*", 169.781, 17608.138), ("2015", "stress", 118.677, 18295.019),
        ("2016", "reset", 63.757, 18804.913)]:
    sh(year, stage, "capex", "Petroleum and gas exploration, shafts and wells / GDP",
       round(100 * cap / nominal, 3), "%", "SH1", "Annual observation with GDPA same year",
       f"US nominal USD {cap}bn / {nominal}bn. Includes conventional production.", second="GDP")
for date_, stage, amount, sign in [("2010", "early*", 1, "<"),
                                   ("2013-07/2013-12", "acceleration*", 3, ">")]:
    sh(date_, stage, "capacity", "US tight oil production", amount, "million bbl/day",
       "SH2", "Opening historical observations before scenarios", "AEO2014 vintage.", sign)
sh("2014-11-27", "stress*", "supply", "OPEC retains production target", 30, "million bbl/day", "SH9",
   "166th meeting decision", "Decision during the existing crude decline.", second="SH4")
sh("2014", "peak", "credit", "Global oil and gas bonds outstanding", 1.4,
   "USD tn", "SH4", "Graph 2 and accompanying text", "Global inventory including national oil companies.")
sh("2015-01/2015-06", "stress", "breadth", "EIA onshore sample share of Lower 48 production", 35,
   "%", "SH3", "U.S. onshore producers face challenging times, second paragraph",
   "44 producers averaging 2.7 million bbl/day, predominantly onshore shale operations.", "about")
sh("2014-07-01/2015-06-30", "stress*", "credit", "Principal repayments / operating cash flow",
   83, "%", "SH3", "Discussion of Fig. 2. See also SH7.",
   "44 US onshore producers. Four quarters, repayments can be refinanced.", second="SH7")
sh("2015-09-18", "stress", "credit", "US high-yield energy spread", 11, "percentage points",
   "SH7", "Third paragraph on energy issuance", "Average since August as reported on date.")
for quarter, profitable, bound in [("2016-Q1", 9, "="), ("2016-Q3", 50, ">")]:
    sh(quarter, "reset", "breadth", "US onshore firms with positive earnings", profitable,
       "%", "SH8", "Discussion of Fig. 2", "US onshore subset of 102-company global sample.", bound)
for year, stage, rev, net, eps, debt, assets, price, ref in [
        ("2010", "early", 6099896, 160654, 0.32, 5223341, 21624233, None, "SH5"),
        ("2011", "early", 10126115, 1091123, 2.05, 5009166, 24838797, None, "SH5"),
        ("2012", "acceleration", 11682636, 570279, 1.05, 6312181, 27336578, None, "SH5"),
        ("2013", "acceleration", 14487118, 2197109, 4.02, 5913221, 30574238, 94.15, "SH5"),
        ("2014", "peak", 18035340, 2915487, 5.32, 5909933, 34762687, 118.89, "SH5"),
        ("2015", "stress", 8757428, -4524515, -8.29, 6660264, 26975244, 101.36, "SH6")]:
    sh(year, stage, "earnings", "EOG net income", net / 1000, "USD m", ref,
       "Item 6, Selected Financial Data", "USD thousands / 1000. Consolidated issuer.")
    sh(year, stage, "earnings", "EOG diluted EPS", eps, "USD/share", ref,
       "Item 6, Selected Financial Data", "Adjusted for the 2014 split.")
    sh(year, stage, "funding", "EOG debt / assets", pct(debt, assets), "%", ref,
       "Item 6, balance sheet", f"USD thousands {debt} / {assets}, including current maturities.")
    if price:
        sh(year, stage, "price", "EOG annual high", price, "USD/share", ref,
           "Item 5, NYSE price range by quarter", "Highest trade, split-adjusted.")
        if eps > 0:
            sh(year, stage, "valuation", "EOG high price / full-year EPS", round(price / eps, 1),
               "x", ref, "Items 5 and 6", f"USD {price} / diluted EPS {eps}. Ex post.")
    sums = {"2013": (6697091, 363536, 7329414), "2014": (7519667, 727138, 8649155),
            "2015": (4725150, 288013, 3595165)}
    if year in sums:
        oil, other, ocf = sums[year]
        for label, base in [("operating cash flow", ocf), ("operating revenue", rev)]:
            sh(year, stage, "capex", "EOG property additions / " + label,
               pct(oil + other, base), "%", "SH6", "Consolidated cash flows and Item 6",
               f"USD thousands ({oil} oil and gas + {other} other PP&E) / {base}. "
               "Separate working capital adjustment excluded.")
sh("2015", "stress", "earnings", "EOG impairments", 6326, "USD m", "SH6",
   "2015 operating expenses, proved properties and other assets",
   "Company attributes most of the charge to commodity price declines.")


# China stimulus and infrastructure
source("CN1", "China Ministry of Finance carrying Xinhua, State Council measures",
       "http://www.mof.gov.cn/zhengwuxinxi/caijingshidian/xinhuanet/200811/t20081110_88926.htm", "Exa fetch, public text")
source("CN2", "China National Development and Reform Commission, revised investment plan",
       "https://www.ndrc.gov.cn/xwdt/xwfb/200903/t20090309_957337.html", "Exa fetch, public text")
source("CN3", "China NBS, 2009 preliminary economic results",
       "https://www.stats.gov.cn/english/NewsEvents/201001/t20100121_26281.html", "Exa fetch, public text")
source("CN4", "China NBS, 2013 preliminary economic results",
       "https://www.stats.gov.cn/sj/zxfb/202302/t20230203_1898430.html", "Exa fetch, public text")
source("CN5", "Bai, Hsieh and Song, The Long Shadow of a Fiscal Expansion (Brookings draft, 2016)",
       "https://www.brookings.edu/wp-content/uploads/2016/09/3_baihsiehsong.pdf", "Exa fetch, public text")
source("CN6", "Liu Shangxi, in Subnational Debt Management and Restructuring, World Bank hosted",
       "https://documents1.worldbank.org/curated/en/814051468001487842/pdf/102612-WP-P154694-PUBLIC-Box394846B.pdf", "Exa fetch, public text")
source("CN7", "Jin and Rial, Regulating Local Government Financing Vehicles and PPPs (IMF, 2016)",
       "https://www.imf.org/external/pubs/ft/wp/2016/wp16187.pdf", "Exa fetch, public text")
source("CN8", "BIS, Interbank volatility in China, Quarterly Review, September 2013",
       "https://www.bis.org/publications/interbank-volatility-china", "Exa fetch, public text")
source("CN9", "China Railway Group, Share Data",
       "https://zb.crec.cn/zgztywz/investor_relations/stock_information/share_data/index.html", "Exa fetch, public text")
source("CN10", "China Railway Group, 2011 results announcement via HKEX",
       "https://www1.hkexnews.hk/listedco/listconews/sehk/2012/0330/ltn201203307152.pdf", "Exa fetch, public text")

cn = cycle("CN_INFRA", "China · stimulus, construction orders and local funding",
           "The headline package was a multi-year plan with central, local and private participation. "
           "The major works and urban grid allocation covered only part of it. "
           "China Railway’s profits rose sharply from a depressed base. By 2011 new contract value was falling. "
           "The interbank squeeze came later. The audit’s local debt measure includes obligations outside infrastructure.",
           {"capex_scope": "Fixed asset investment (FAI) is an administrative measure. Its coverage differs across vintages and from national accounts.",
            "concentration": "No aligned contribution of infrastructure firms to index gains."})
cn("2008-11-09", "early*", "commitments", "Published stimulus estimate", 4, "CNY tn",
   "CN1", "Xinhua dateline and final paragraph", "Announcement after the 5 November meeting. Planned through end-2010.", "about")
cn("2009-03-09", "acceleration", "funding", "Planned central contribution", pct(1.18, 4),
   "% of package", "CN2", "Opening paragraph and funding sources",
   "CNY 1.18tn / 4tn over 2008 Q4–2010. Balance includes local, enterprise, bank and other sources.")
cn("2009-03-09", "acceleration", "commitments", "Major works and urban grids",
   1.5, "CNY tn", "CN2", "Revised allocation, item 3",
   "Plan of CNY 15,000 hundred million. Reconstruction is a separate line.", "about")
for period, stage, y in [("2008", "early", 16), ("2009", "acceleration", 18), ("2010", "peak", 20)]:
    cn(period, stage, "capex", "Non-residential structures / GDP", y,
       "%", "CN5", "§3, discussion of Fig. 4", "Includes private construction.")
for year, stage, fai, nominal, percentage, rail, ref, scope in [
        ("2009", "acceleration*", 4191.3, 33535.3, 44.3, 67.5, "CN3", "Ex electricity."),
        ("2013", "reset", 7169.5, 56884.5, 21.2, 6.3, "CN4", "Ex electricity, heat, gas and water supply.")]:
    cn(year, stage, "investment_proxy", "Infrastructure FAI growth", percentage, "% YoY", ref,
       "Fixed asset investment paragraph", scope)
    cn(year, stage.strip("*"), "investment_proxy", "Rail transport FAI growth", rail, "% YoY", ref,
       "Railway transport, fixed asset investment", scope)
    cn(year, stage.strip("*"), "investment_proxy", "Infrastructure FAI / GDP", pct(fai, nominal),
       "%", ref, "Preliminary GDP and infrastructure paragraphs",
       f"CNY {fai}bn / {nominal}bn. " + scope + " Within-vintage scale only.")
cn("2009", "acceleration", "credit", "Increase in financial institution loans", 9.6,
   "CNY tn", "CN3", "Outstanding loans paragraph", "Economy-wide balance change.")
for year, stage, price, multiple, eps, revenue, profit in [
        ("2008", "early", 5.42, 86.03, 0.063, 225029, 1350),
        ("2009", "acceleration", 6.30, 19.50, 0.323, 334045, 6875),
        ("2010", "peak*", 4.33, 12.30, 0.347, 456162, 7398),
        ("2011", "stress", None, None, 0.314, 442216, 6690)]:
    if price:
        cn(year, stage.strip("*"), "price", "China Railway Group A share close", price, "CNY/share",
           "CN9", "Share price, end of period", "Year-end A share.")
        cn(year, stage, "valuation", "China Railway Group A share P/E", multiple, "x",
           "CN9", "Price/earnings, end of period", "Issuer ratio as published. Later IFRS comparatives differ.")
    for name, val in [("revenue", revenue), ("attributable profit", profit)]:
        cn(year, stage.strip("*"), "earnings", "China Railway Group " + name,
           val, "CNY m", "CN10", "§2.1.1", "2011 IFRS comparative table.")
    cn(year, stage.strip("*"), "earnings", "China Railway Group basic EPS",
       eps, "CNY/share", "CN10", "§2.1.1", "IFRS comparatives in 2011. Not used to recalculate CN9.")
cn("2011", "stress*", "commitments", "China Railway Group new contract value change",
   -22.4, "% YoY", "CN10", "Financial Results, opening paragraph", "Group total CNY 570.8bn.")
cn("2013-06-20", "stress*", "credit", "Seven-day repo intraday range", 2329,
   "bp", "CN8", "Opening paragraph", "First five months averaged 154 bp. System-wide rates.")
cn("2013-06", "stress", "credit", "Local financing vehicle debt", 7.0, "CNY tn",
   "CN7", "NAO figures for end-June 2013", "Overlaps the subnational debt measures.")
cn("2013-06", "stress", "credit", "Direct local government debt", 10.9, "CNY tn",
   "CN7", "NAO figures for end-June 2013", "Excludes contingent liabilities.")
for kind, amount in [("Bank loans", 50.76), ("Bonds", 10.71), ("Trust financing", 7)]:
    cn("2013-06", "stress", "funding", kind + " share of direct local debt", amount,
       "%", "CN6", "Liu, Table 1, Structure of Fund Sources",
       "End-June debt repayable by local governments. Selected categories only.")


# Japanese collateral and fixed investment
source("JP1", "Okina, Shirakawa and Shiratsuka, The Asset Price Bubble and Monetary Policy (BoJ IMES, 2001)",
       "https://www.imes.boj.or.jp/research/papers/english/me19-s1-14.pdf", "Exa fetch, public text")
source("JP2", "Nishimura, Macro-Prudential Lessons from the Financial Crises (BoJ, 2010)",
       "https://www2.boj.or.jp/archive/en/announcements/press/koen_2010/ko1008a.htm", "Exa fetch, public text")
source("JP3", "French and Poterba, Are Japanese Stock Prices Too High? (NBER 3290, 1990)",
       "https://www.nber.org/system/files/working_papers/w3290/w3290.pdf", "Exa fetch, public text")
source("JP4", "S. Fries, Japanese Banks and the Asset Price Bubble (IMF, 1993)",
       "https://www.elibrary.imf.org/view/journals/001/1993/085/article-A001-en.xml", "Exa fetch, public text")
source("JP5", "Bank of Japan, Basic Discount Rate and Basic Loan Rate",
       "https://www.boj.or.jp/en/statistics/boj/other/discount/discount.htm", "Exa fetch, public text")
source("JP6", "Sonoda and Sudo, Is macroprudential policy instrument blunt? (BIS WP 536)",
       "https://www.bis.org/publications/working-paper-536-macroprudential-policy-instrument-blunt.pdf", "Exa fetch, public text")
source("JP7", "Ramaswamy, Explaining the Slump in Japanese Business Investment (IMF, 2000)",
       "https://www.elibrary.imf.org/display/book/9781557758729/ch04.xml", "Exa fetch, public text")
source("JP8", "Mori, Shiratsuka and Taguchi, Policy Responses to the Post-Bubble Adjustments in Japan (BoJ IMES, 2001)",
       "https://www.imes.boj.or.jp/research/papers/english/me19-s1-5.pdf", "Exa fetch, public text")

jp = cycle("JP_PROPERTY", "Japan · property collateral, equities and business investment",
           "The Nikkei 225, OTC shares and commercial land peaked at different times. "
           "Property developers also borrowed through nonbanks. "
           "The 1988 Tokyo multiple falls materially under French and Poterba’s accounting adjustments. "
           "The 1989 nonfinancial-company sample differs from their broad Tokyo series.",
           {"capex_scope": "Business investment covers the whole economy. Property-only investment is unavailable.",
            "concentration": "OTC divergence is available, constituent attribution is missing.",
            "earnings": "Market multiples only. No consistent company earnings bridge."})
for period, stage, rate in [("1987-02-23", "early*", 2.5), ("1989-05-31", "acceleration*", 3.25),
                            ("1989-12-25", "peak", 4.25), ("1990-08-30", "stress", 6.0),
                            ("1991-07-01", "reset", 5.5)]:
    jp(period, stage, "funding", "BoJ official discount rate", rate, "% pa", "JP5",
       "Effective date, commercial bills column", "Selected effective rate changes.")
for year, stage, loans, assets in [
        ("1985", "early", 25.3, 279.2), ("1987", "acceleration", 37.4, 330.9),
        ("1989", "peak", 48.8, 397.8), ("1990", "stress", 48.9, 413.3),
        ("1992", "reset", 54.1, 428)]:
    jp(year, stage, "credit", "Direct real estate loans / all bank loans, FY",
       pct(loans, assets), "%", "JP4", "Table 2, all banks, real estate row",
       f"Source fiscal year-end. JPY {loans}tn / {assets}tn. Excludes overdrafts and indirect exposure from numerator.")
for basis, val in [("reported", 54.3), ("US accounting estimate", 32.1)]:
    jp("1988", "acceleration", "valuation", "Tokyo Stock Exchange P/E, " + basis,
       val, "x", "JP3", "Abstract", "Year-end. Consolidation and depreciation adjustments.")
jp("1989", "peak", "valuation", "NRI 350 P/E", 53.7, "x", "JP3", "Opening paragraph",
   "Japanese nonfinancial firms, year-end.")
jp("1989-12-29", "peak*", "price", "Nikkei 225", 38915, "index points",
   "JP2", "n.6, peak confirmed by JP1", "Rounded by source.", "about", second="JP1")
jp("1990-03-27", "stress*", "credit", "Property lending growth restriction", None,
   "", "JP6", "Guideline No. 555, n.19", "Real estate lending growth capped relative to total lending.", "event")
jp("1990-07-09", "peak", "breadth", "Nikkei OTC rise from end-1989 to its peak",
   pct(4149 - 2597, 2597), "%", "JP1", "p.397, n.2", "Rounded levels 2597 to 4149.")
jp("1990-09", "peak*", "price", "Commercial land index peaks", None, "", "JP1",
   "Figure 2 discussion", "JREI six major cities, commercial areas.", "event")
for year, stage, ratio in [("1990", "peak", 20), ("1998", "reset", 16)]:
    jp(year, stage, "capex", "Japanese business investment / GDP", ratio, "%", "JP7",
       "Text around Fig. 4.1", "Whole-economy business investment, author’s convention.", "about")
for year, stage, pp in [("1990", "peak", 2), ("1991", "stress", 1.2), ("1992", "reset", -1.1),
                        ("1993", "reset", -1.9)]:
    jp(year, stage, "growth", "Business investment contribution to real GDP growth", pp,
       "percentage points", "JP8", "Table 2", "Calendar-year growth contribution.")


source("EL9", "M. J. Ulmer, The Evolution of Financial Structures (NBER, 1960)",
       "https://www.nber.org/system/files/chapters/c1496/c1496.pdf", "Exa fetch, public text")
source("TC12", "SBC Communications, Annual Report 2000 (SEC, Exhibit 13)",
       "https://www.sec.gov/Archives/edgar/data/732717/000073271701000019/exh13.htm", "Exa fetch, public text")
source("TC13", "BellSouth, 2002 Form 10-K (SEC)",
       "https://www.sec.gov/Archives/edgar/data/732713/000104746903007358/a2104641z10-k.htm", "Exa fetch, public text")
source("TC14", "Level 3 Communications, 2001 Form 10-K (SEC)",
       "https://www.sec.gov/Archives/edgar/data/794323/000079432302000015/0000794323-02-000015.txt", "Exa fetch, public text")

for label, weight in [("Retained profits", 7.3), ("Depreciation", 16.3),
                      ("New stock issues", 36.4), ("New bond issues", 38.6)]:
    el("1928/1937", "stress", "funding", "Electric light and power sources, " + label.lower(),
       weight, "% of funds", "EL9", "Table 47, third window, rows 6, 7, 9a, 9b",
       "Period spans expansion and depression. Author’s historical approximation. Selected categories only.")

# Individual historical operators. Level 3's operating cash is continuing operations.
# Neither the carrier samples nor these issuers as a group form an industry index.
carrier_data = [
    # name, source, year, capex, operating revenue, operating cash, net income
    ("SBC", "TC12", "1998", 8882, 46241, 12981, 7690),
    ("SBC", "TC12", "1999", 10304, 49531, 16578, 8159),
    ("SBC", "TC12", "2000", 13124, 51476, 14299, 7967),
    ("BellSouth", "TC13", "2000", 6995, 26151, 8590, 4220),
    ("BellSouth", "TC13", "2001", 5997, 24130, 7998, 2570),
    ("BellSouth", "TC13", "2002", 3785, 22440, 8246, 1423),
    ("Level 3", "TC14", "1999", 3385, 515, 433, -487),
    ("Level 3", "TC14", "2000", 5576, 1184, 1036, -1455),
    ("Level 3", "TC14", "2001", 2325, 1533, 141, -4978),
]
for name, ref, year, cap, revenue, cash, profit in carrier_data:
    stage = "acceleration" if year < "2000" else "peak" if year == "2000" else "stress"
    loc, caveat = {
        "TC12": ("Selected Financial and Operating Data and consolidated cash flows",
                 "Construction and capital expenditures. Cingular formed October 2000."),
        "TC13": ("Consolidated operating revenues and net income, cash flows p.54",
                 "Cingular formed October 2000. Wireless licence purchases shown separately."),
        "TC14": ("Consolidated operations F-3, cash flows F-5 to F-6",
                 "Consolidated revenue includes coal. Cash from continuing operations. Net loss includes discontinued operations."),
    }[ref]
    for key, amount in [("revenue", revenue), ("operating cash flow", cash)]:
        tc(year, stage, "capex", name + " capex / " + key, pct(cap, amount), "%", ref, loc,
           f"USD {cap}m / {amount}m. " + caveat)
    tc(year, stage, "earnings", name + " net income", profit, "USD m", ref, loc, caveat)

for name, ref, amount, calc in [
        ("SBC", "TC12", 5169 + 1087 - 1128, "5169 net short + 1087 issued − 1128 repaid"),
        ("BellSouth", "TC13", -1140 + 4176 - 451, "−1140 net short + 4176 issued − 451 repaid"),
        ("Level 3", "TC14", 3195 - 21, "3195 net long-term proceeds − 21 repaid or repurchased")]:
    tc("2000", "peak", "funding", name + " net debt cash raised", amount, "USD m", ref,
       "Consolidated cash flows, financing activities", calc + ". Whole company.")
tc("2000", "peak", "funding", "Level 3 common stock issuance", 2406, "USD m", "TC14",
   "Consolidated cash flows, financing activities", "After issuance costs, excluding option exercises.")


# Additional chart landmarks
source("US7", "US Statutes at Large, 9 Stat. 466",
       "https://www.govinfo.gov/content/pkg/STATUTE-9/pdf/STATUTE-9-Pg466.pdf", "Exa fetch, public text")
source("US8", "Library of Congress, Completion of the Transcontinental Railroad",
       "https://guides.loc.gov/this-month-in-business-history/may/completion-transcontinental-railroad/", "Exa fetch, public text")
source("EL8", "Federal Reserve History, Stock Market Crash of 1929",
       "https://www.federalreservehistory.org/essays/stock-market-crash-of-1929", "Exa fetch, public text")
source("RA7", "Library of Congress, The National Broadcasting Company",
       "https://guides.loc.gov/nbc", "Exa fetch, public text")
source("TC11", "US Government Publishing Office, Statement on Signing the Telecommunications Act of 1996",
       "https://www.govinfo.gov/content/pkg/PPP-1996-book1/html/PPP-1996-book1-doc-pg188.htm", "Exa fetch, public text")

# Within each episode, the first row is the main historical comparison.
# Secondary events split funding or policy shocks. Context rows do not reset
# the chart. The period field preserves the actual precision of each source.
MARKERS = [
    ("UK_RAIL", "price", "main", "1845-08-08", "British rail price high", "UK1", "§4, Fig. 1"),
    ("UK_RAIL", "calls", "context", "1845-12-26", "New rail commitments and paid capital", "UK2", "Table 5"),
    ("UK_RAIL", "spend", "context", "1847", "Rail investment peak", "UK3", "Mitchell estimates"),
    ("UK_RAIL", "payout", "context", "1847-07", "Dividend on par peaks", "UK1", "§4, Fig. 2"),
    ("UK_RAIL", "bank", "secondary", "1847-10-25", "Government indemnifies Bank of England", "UK5", "Before n.21"),
    ("UK_RAIL", "capacity", "context", "1848", "Openings peak", "UK4", "Paragraph on 272 Acts"),
    ("US_RAIL", "build", "main", "1871", "Postwar construction peak in ICC series", "US3", "Table I, 4a"),
    ("US_RAIL", "baseline", "context", "1840", "Prewar operating mileage estimates", "US2", "Table 1"),
    ("US_RAIL", "grant", "secondary", "1850-09-20", "Chicago–Mobile rail land grant", "US7", "Chapter LXI, p.466"),
    ("US_RAIL", "act", "context", "1862-07-01", "Pacific Railroad Act", "US8", "Timeline"),
    ("US_RAIL", "open", "context", "1869-05-10", "Transcontinental rail opens for through traffic", "US8", "Golden Spike"),
    ("US_RAIL", "census", "context", "1872", "Alternative construction peak in Census series", "US3", "Table I, 4b"),
    ("US_RAIL", "bank", "secondary", "1873-09-18", "Jay Cooke failure", "US5", "Panic of 1873"),
    ("US_POWER_AUTO", "price", "main", "1928-03-05", "Start of GM acceleration week", "EL7", "Allen chronology"),
    ("US_POWER_AUTO", "spend", "context", "1924", "Power expenditure high in the 1920s", "EL1", "Table D-1"),
    ("US_POWER_AUTO", "crash", "secondary", "1929-10-28", "Black Monday", "EL8", "Crash account"),
    ("US_POWER_AUTO", "issue", "context", "1930", "Electricity financing surge", "EL2", "Electric Light and Power Companies"),
    ("US_POWER_AUTO", "credit", "context", "1932", "Car repossession spike", "EL4", "Table III"),
    ("US_RADIO", "price", "main", "1928-03-05", "Start of RCA acceleration week, shared with GM", "EL7", "Allen chronology"),
    ("US_RADIO", "network", "context", "1926-11-15", "NBC starts network broadcasting", "RA7", "Introduction"),
    ("US_RADIO", "deal", "context", "1929-02", "Victor acquisition approved", "RA3", "Victor acquisition terms"),
    ("US_RADIO", "crash", "secondary", "1929-10-28", "Black Monday", "EL8", "Crash account"),
    ("US_RADIO", "preferred", "secondary", "1931-Q4", "RCA omits B preferred dividend", "RA5", "Balance sheet"),
    ("JP_PROPERTY", "price", "main", "1989-12-29", "Nikkei 225 peak", "JP2", "n.6 and JP1"),
    ("JP_PROPERTY", "hike", "secondary", "1989-05-31", "BoJ discount-rate increase", "JP5", "Commercial bills column"),
    ("JP_PROPERTY", "limit", "secondary", "1990-03-27", "Property credit guidance", "JP6", "Guideline 555, n.19"),
    ("JP_PROPERTY", "breadth", "context", "1990-07-09", "Nikkei OTC peak", "JP1", "n.2"),
    ("JP_PROPERTY", "land", "context", "1990-09", "Six-city commercial land index peak", "JP1", "Fig. 2 discussion"),
    ("US_TELECOM", "price", "main", "2000-03", "Nasdaq telecom index boom endpoint", "TC3", "§2, Fig. 1 discussion"),
    ("US_TELECOM", "act", "context", "1996-02-08", "Telecommunications Act signed", "TC11", "pp.188–190"),
    ("US_TELECOM", "spend", "context", "2000", "Communication equipment investment high", "TC1", "Annual series"),
    ("US_TELECOM", "fye", "context", "2000-07-29", "Cisco FY2000 end", "TC5", "Selected Financial Data"),
    ("US_TELECOM", "restatement", "secondary", "2002-06-25", "WorldCom restatement notice", "TC9", "First paragraph"),
    ("US_TELECOM", "chapter11", "secondary", "2002-07-21", "WorldCom files for Chapter 11", "TC10", "First paragraph"),
    ("CN_INFRA", "plan", "main", "2008-11-09", "Stimulus announced", "CN1", "Xinhua dateline"),
    ("CN_INFRA", "budget", "context", "2009-03-09", "Revised programme breakdown", "CN2", "Revised allocation"),
    ("CN_INFRA", "orders", "context", "2011", "China Railway new contract value falls", "CN10", "Financial Results"),
    ("CN_INFRA", "repo", "secondary", "2013-06-20", "Interbank repo squeeze", "CN8", "First paragraph"),
    ("US_SHALE", "supply", "main", "2014-11-27", "OPEC leaves output target unchanged", "SH9", "166th meeting decision"),
    ("US_SHALE", "spend", "context", "2014", "Upstream structures investment high", "SH1", "Annual series"),
    ("US_SHALE", "principal", "context", "2015-06-30", "Onshore principal repayment observation", "SH3", "Fig. 2, published 10 September"),
    ("US_SHALE", "credit", "secondary", "2015-09-18", "EIA reports energy credit strain", "SH7", "Publication date"),
]


def anchor_rows():
    markers, seen = [], set()
    for episode, suffix, role, period, label, ref, locator in MARKERS:
        assert episode in NAMES and role in {"main", "secondary", "context"}
        assert (episode not in seen) == (role == "main")
        seen.add(episode)
        markers.append(dict(episode_id=episode, marker_id=f"{episode}_{suffix}",
                            role=role, period=period, frequency=period_type(period),
                            marker=label, **SOURCES[ref], locator=locator))
    assert seen == set(NAMES) and len(markers) == len({x["marker_id"] for x in markers})
    return markers


def write_csv(filename, rows):
    with (OUT / filename).open("w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


# Each narrative links to exactly the cited primary or research passage via
# the key in boom_evidence.csv. Multiple records may share a source.
SNAPSHOTS = {
    "UK_RAIL": [
        ("Promotion", "LSE new rail listings rose from 44 to 186 in the year to December 1845. "
         "Only 9.87% of the new lines’ £158m nominal capital had been paid at that point.", "UK2"),
        ("Pricing", "On 8 August 1845 the all-rail price index was 1,984 and non-rail 1,152, "
         "both from 1,000 in January 1843. Established rail dividends peaked at 7.2% of par in July 1847.", "UK1"),
        ("Build", "Parliament authorised 4,540 miles in 1846. Investment was 5.7%, 6.7% and 4.7% of GDP "
         "in 1846, 1847 and 1848. Openings peaked at 1,400 miles in 1848.", "UK3 UK4"),
        ("Stress", "On 25 October 1847 the government agreed to indemnify the Bank against a breach "
         "of the note limit. The Bank did not need to breach it.", "UK5"),
    ],
    "US_RAIL": [
        ("Prewar", "Net rail formation rose from 0.68% of GDP in the 1840s to 1.72% in the 1850s. "
         "By 1860 network estimates spanned 28,920–30,626 miles.", "US1 US2"),
        ("Postwar", "Gross new rail construction / GNP excluding inventory changes was 3.66% over "
         "1869–71 and 1.89% over 1872–74, pooling the original constant-price columns.", "US6"),
        ("Timing", "ICC mileage built reached 7,379 in 1871. The tenth Census series reached 7,439 in 1872. "
         "Both show lower construction in 1873.", "US3"),
        ("Funding", "Rail accounted for 736 of the 803 bond issues tabulated in 1870. "
         "Jay Cooke placed under $20m of at least $60m of Northern Pacific bonds while owing interest "
         "on the unplaced bonds. The firm failed on 18 September 1873.", "US4 US5"),
    ],
    "US_POWER_AUTO": [
        ("Build", "Electric motors supplied 53.11% of factory drive capacity in 1919 and 78.42% in 1929. "
         "Electric light and power gross expenditure was 0.669% of US GDP in 1929, 0.834% in 1930 "
         "and 0.225% in 1933.", "EL3 EL1 GDP"),
        ("Pricing", "1929 highs were 44.9× full-year earnings at GE, 28.8× at Westinghouse and "
         "16.9× at GM. The median profitable Dow constituent was 20.4×. GM EPS fell from $6.14 in 1928 to $5.49.", "EL6 EL5"),
        ("Funding", "Electric power companies’ new capital issues rose from $624m in 1929 to $894m in 1930, "
         "then fell to $7m by 1933. In 1929 buyers financed 61% of new cars on instalment. "
         "Car repossessions rose from 4.2% in 1929 to 10.4% in 1932.", "EL2 EL4"),
        ("Funding mix", "Across 1928–37, stocks provided 36.4% of electric light and power funds, "
         "bonds 38.6%, retained profits 7.3% and depreciation 16.3%. This approximation includes the slump.", "EL9"),
    ],
    "US_RADIO": [
        ("Adoption", "Radio penetration rose from 16% of homes in 1926 to 45.8% in 1930 and 67.3% "
         "in 1935. Estimates put deferred payments at about 70% of sets sold in 1928.", "RA1"),
        ("Pricing", "RCA’s 1929 high was 60× eventual full-year EPS. From 1928 to 1929 gross income "
         "rose from $101.9m to $182.1m while profit transferred to surplus fell from $19.8m to $15.9m.", "EL6 RA2 RA3"),
        ("Stress", "Preferred dividends absorbed 94.2% of 1930 net income. The 1931 accounts show a "
         "$10.359m inventory write-down against surplus, versus $0.769m of net income. "
         "The 1932 net loss was $1.134m.", "RA4 RA5 RA6"),
    ],
    "JP_PROPERTY": [
        ("Build", "All banks’ direct real estate loans rose from ¥25.3tn in FY1985 to ¥48.8tn in FY1989, "
         "from 9.06% to 12.27% of loans. Business investment was about 20% of GDP in 1990.", "JP4 JP7"),
        ("Pricing", "The 1988 TSE P/E was 54.3× reported or an estimated 32.1× on US accounting. "
         "The nonfinancial NRI 350 ended 1989 at 53.7×.", "JP3"),
        ("Timing", "The BoJ raised its discount rate on 31 May 1989. The Nikkei 225 peaked on 29 December. "
         "Property lending guidance followed on 27 March 1990. The OTC index rose almost 60% after end-1989 "
         "to its 9 July 1990 peak, and six-city commercial land peaked that September.", "JP5 JP2 JP6 JP1"),
        ("Reset", "Business fixed investment contributed 2.0 percentage points of real growth in 1990, "
         "then −1.1 in 1992 and −1.9 in 1993.", "JP8"),
    ],
    "US_TELECOM": [
        ("Build", "US private communication equipment investment went from 0.831% of GDP in 1995 "
         "to 1.203% in 2000 and 0.766% in 2002. Broader information processing equipment reached "
         "2.866% in 2000, including communications.", "TC1 TC2 GDP"),
        ("Pricing", "Fidelity attributed about 70% of the S&P 500’s 1999 total return to technology. "
         "Cisco’s high close / full-year diluted EPS rose from 115.6× in FY1999 to 222.4× in FY2000.", "TC7 TC4 TC5"),
        ("Funding", "Global telecom borrowers announced $333.8bn of loan facilities and $119.4bn of bonds in 2000. "
         "Net external funding for a US internet sample shifted from +$6.7bn in H1 to −$0.8bn in H2.", "TC6"),
        ("Stress", "Cisco moved from $2.668bn profit to a $1.014bn loss in FY2001, with a $2.2bn excess inventory "
         "charge. Telecom accounted for 56.4% of global corporate bond defaults by value in 2002.", "TC5 TC8"),
        ("Accounting", "WorldCom’s 25 June 2002 announcement identified $3.852bn of line costs improperly "
         "capitalised in 2001 and 2002 Q1. Chapter 11 followed on 21 July.", "TC9 TC10"),
    ],
    "CN_INFRA": [
        ("Policy", "The November 2008 announcement covered about CNY 4tn through end-2010. "
         "The March 2009 plan specified CNY 1.18tn from the centre, with CNY 1.5tn of total spending "
         "allocated to major infrastructure and urban grids.", "CN1 CN2"),
        ("Build", "Infrastructure FAI excluding electricity grew 44.3% in 2009. "
         "Broader non-residential structures rose from 16% of GDP in 2008 to 20% in 2010.", "CN3 CN5"),
        ("Pricing", "China Railway Group A shares ended 2008, 2009 and 2010 at 86.03×, 19.50× and 12.30×. "
         "Prices were CNY 5.42, 6.30 and 4.33. Group attributable profit rose from CNY 1.35bn in 2008 "
         "to CNY 7.398bn in 2010. New contract value fell 22.4% in 2011.", "CN9 CN10"),
        ("Funding", "Bank loans provided 50.76%, bonds 10.71% and trusts 7% of June 2013 direct local debt. "
         "The seven-day repo intraday range hit 2,329 bp on 20 June. Local financing vehicle debt overlaps direct local debt.", "CN6 CN7 CN8"),
    ],
    "US_SHALE": [
        ("Build", "US tight oil rose from under 1m barrels/day in 2010 to over 3m in 2013 H2. "
         "US petroleum and gas wells and exploration rose from 0.576% of GDP in 2010 to 0.964% "
         "in 2014 and fell to 0.339% by 2016.", "SH2 SH1 GDP"),
        ("Pricing", "EOG’s high price / diluted EPS was 23.4× in 2013 and 22.3× in 2014. "
         "EPS moved from $5.32 in 2014 to −$8.29 in 2015 with $6.326bn of impairments.", "SH5 SH6"),
        ("Funding", "Property additions absorbed 95.35% of EOG operating cash in 2014 and 139.44% in 2015. "
         "At 44 onshore producers, principal repayments used 83% of operating cash in the year to June 2015. "
         "Refinancing means that share cannot be subtracted directly from an investment budget.", "SH6 SH3"),
        ("Shock", "OPEC retained its output target on 27 November 2014. EIA reported an average "
         "11 percentage point high-yield energy spread since August in its 18 September 2015 release.", "SH9 SH7"),
    ],
}


def assembled_records():
    """Store explicit gaps alongside evidence so blank observations never become zero."""
    rows = list(ROWS)
    for episode, missing in GAPS.items():
        for dim, reason in missing.items():
            row = dict.fromkeys(ROWS[0], "")
            row.update(cycle=episode, phase_marker=0, dimension=dim, metric="Unavailable",
                       qualifier="missing", basis=reason)
            rows.append(row)
    order = {key: i for i, key in enumerate(SNAPSHOTS)}
    return sorted(rows, key=lambda r: (order[r["cycle"]], r["period"] or "z", r["metric"], r["dimension"]))


def write_report(markers):
    def links(refs):
        return " ".join(f"[{ref}]({SOURCES[ref]['url']})" for ref in refs.split())

    header = [
        "# Investment cycles and their turning points",
        "",
        "**Prices, spending and funding turned at different times.** British rail shares peaked two years "
        "before investment did. US electric power companies still raised more capital in 1930 than in 1929. "
        "A US internet-company sample had negative net external funding in the second half of 2000, "
        "well before the 2002 telecom defaults.",
        "",
        "**Valuation compression took different routes.** China Railway’s first step down in P/E came with "
        "much higher profits and a higher share price. In the following year the price fell while profit rose. "
        "Radio adoption kept growing as RCA’s residual earnings disappeared.",
        "",
        "## How the overlays are dated",
        "",
        "The [marker file](boom_anchors.csv) has one main endpoint per episode. Secondary events allow "
        "a separate alignment around a shock. Context rows preserve other chronology. "
        "An annual marker identifies a year only. A later disclosure, full-year EPS or ex-post high "
        "does not establish what an investor knew on that date. GM and RCA share one market window.",
        "",
        "| Episode | Main period | Economic marker | Source |",
        "|---|---|---|---|",
    ]
    for row in markers:
        if row["role"] == "main":
            header.append(f"| {NAMES[row['episode_id']]} | {row['period']} | {row['marker']} | {links(row['source_id'])} |")
    header.extend([
        "",
        "## Measurement",
        "",
        f"The [evidence table](boom_evidence.csv) contains {len(ROWS)} dated records. "
        "Each gives the period, units, calculation, source and locator. The anchor file and evidence table "
        f"together cite {len(SOURCES)} public documents or series reviewed on {ACCESSED} UTC through Exa. "
        "Source years and fiscal year ends retain their published meaning. A slash separates the start and end of a range. "
        "A numeric range gives two source estimates. Missing rows identify unfilled comparisons.",
        "",
        "The phase labels describe the cited measure within its own cycle. Several measures can peak in different years. "
        "The `phase_marker` flag identifies useful reference points. Only the marker file assigns chart roles. "
        "The historical peaks are selected with hindsight and are unsuitable as real-time signals.",
        "",
        "Capital commitments, gross investment, net formation, financing flows and debt stocks are separate. "
        "GDP shares use the coverage stated, and a percentage point of annual growth is a different unit. "
        "Issuer P/E ratios use the denominator shown in the evidence table. Annual high / annual EPS is retrospective. "
        "Issuer examples are selected case studies. Sector-wide earnings cannot be inferred from them.",
        "",
        "The [concentration and breadth study](concentration.md) separates return contributions from weights. "
        "For Britain it uses a daily rail series with alternative treatment of first-day gains. "
        "That estimate and the weekly price series below date the highs one day apart.",
    ])

    header.extend([
        "",
        "## Cash funding at selected issuers",
        "",
        "Operating cash flow measures internally generated funding before distributions. "
        "Positive net borrowing also finances acquisitions, dividends and other uses. "
        "Ratios below divide the same expenditure by two different denominators.",
        "",
        "| Fiscal year | Issuer | Capital spending / sales | Capital spending / operating cash | Sources |",
        "|---|---|---:|---:|---|",
    ])
    for year, label, ref, first, second in [
            ("1999", "SBC", "TC12", "SBC capex / revenue", "SBC capex / operating cash flow"),
            ("2000", "SBC", "TC12", "SBC capex / revenue", "SBC capex / operating cash flow"),
            ("2000", "BellSouth", "TC13", "BellSouth capex / revenue", "BellSouth capex / operating cash flow"),
            ("2000", "Level 3", "TC14", "Level 3 capex / revenue", "Level 3 capex / operating cash flow"),
            ("2000-07-29", "Cisco, equipment", "TC5", "Cisco property and equipment purchases / sales",
             "Cisco property and equipment purchases / operating cash flow"),
            ("2014", "EOG", "SH6", "EOG property additions / operating revenue",
             "EOG property additions / operating cash flow"),
            ("2015", "EOG", "SH6", "EOG property additions / operating revenue",
             "EOG property additions / operating cash flow")]:
        pair = {r["metric"]: r["value"] for r in ROWS
                if r["period"] == year and r["source_id"] == ref and r["metric"] in {first, second}}
        header.append(f"| {year[:4]} | {label} | {pair[first]:.2f}% | {pair[second]:.2f}% | {links(ref)} |")
    header.extend([
        "",
        "In 2000 Level 3 issued $2.406bn of common stock and raised $3.174bn net in long-term debt. "
        "It reported $1.184bn in revenue and $5.576bn in capital spending. SBC raised $5.128bn net in debt "
        "and BellSouth $2.585bn. Use the separate company ratios. A total would obscure differences "
        "in revenue scale, customer maturity and business mix.",
        "",
        "Level 3 uses cash from continuing operations. EOG uses the two gross property-addition lines "
        "without the separate investing working-capital adjustment. Cisco reports on a July fiscal year. "
        "The other selected fiscal years end in December.",
    ])
    for episode, snapshots in SNAPSHOTS.items():
        header.extend(["", f"## {NAMES[episode]}", "", NOTES[episode], "",
                       "| Measure | Dated evidence | Sources |", "|---|---|---|"])
        for topic, detail, refs in snapshots:
            header.append(f"| {topic} | {detail} | {links(refs)} |")
        header.extend(["", "**Coverage limits**", "", " ".join(GAPS[episode].values())])
    (OUT / "history_notes.md").write_text("\n".join(header).replace("$", r"\$") + "\n", encoding="utf-8")


def verify(markers):
    import math
    with (OUT / "boom_evidence.csv").open(encoding="utf-8", newline="") as f:
        data = list(csv.DictReader(f))
    with (OUT / "boom_anchors.csv").open(encoding="utf-8", newline="") as f:
        assert list(csv.DictReader(f)) == markers
    assert len(data) == len(ROWS) + sum(map(len, GAPS.values()))
    for row in data:
        assert row["cycle"] in NAMES
        flag = row["qualifier"]
        if flag == "missing":
            assert row["basis"] and not (row["value"] or row["period"] or row["url"])
            continue
        assert flag in {"=", "range", "about", "event", "<", ">"}
        assert period_type(row["period"]) == row["precision"]
        assert row["url"] == SOURCES[row["source_id"]]["url"] and row["locator"]
        if flag == "event":
            assert not row["value"]
        else:
            assert math.isfinite(float(row["value"])) and row["unit"]
        if flag == "range":
            assert float(row["upper"]) >= float(row["value"])
        if row["related_id"]:
            assert row["related_url"] == SOURCES[row["related_id"]]["url"]
    assert all(SOURCES[key]["url"] for x in SNAPSHOTS.values() for _, _, refs in x
               for key in refs.split())


def build(output):
    global OUT
    previous=OUT
    try:
        OUT=Path(output)
        main()
    finally:
        OUT=previous


def main():
    markers = anchor_rows()
    assert set(SNAPSHOTS) == set(NAMES)
    assert len({(r["cycle"], r["period"], r["metric"]) for r in ROWS}) == len(ROWS)
    assert all(any(r["phase_marker"] for r in ROWS if r["cycle"] == name) for name in NAMES)
    assert set(SOURCES) == ({r["source_id"] for r in ROWS + markers} |
                            {r["related_id"] for r in ROWS if r["related_id"]})
    OUT.mkdir(exist_ok=True, parents=True)
    write_csv("boom_anchors.csv", markers)
    write_csv("boom_evidence.csv", assembled_records())
    write_report(markers)
    verify(markers)


if __name__ == "__main__":
    main()
