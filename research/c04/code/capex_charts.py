"""Annual, date-labelled spending and funding comparisons for phase 4.

build(output) reads the published issuer, cycle and market evidence under
output/phase4. Extra SEC and BEA table observations are embedded as compact
fact receipts below. To verify them against original archived public text,
use --verify-raw PATH where PATH contains capex_supp/ and ai_spend/index/.
Statement-date values use public fund holdings. No order assumptions or
forecast outcomes enter these calculations.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
import re

import numpy as np
import pandas as pd

import ai_spend as ai
import chartbook as cb

HERE = Path(__file__).resolve().parents[1]
MONEY = ("sales", "operating_cash", "cash_capex", "net_income", "net_borrowing")
SBC_DEBT = ("maturities of three months or less", "Issuance of other short-term borrowings",
            "Repayment of other short-term borrowings", "Issuance of long-term debt",
            "Repayment of long-term debt")
L3_DEBT = ("Long-term debt borrowings, net of issuance costs",
           "Payments and repurchases of long-term debt, including current portion")
ANNUAL_REAL = ("B275RA3A086NBEA", "Y034RA3A086NBEA")
QUARTER = ("Y034RC1Q027SBEA", "GDP")
BEA = {"TC1": "C275RC1A027NBEA", "TC2": "Y034RC1A027NBEA"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def three(text, label):
    """Three dollar columns from older EDGAR fixed-width exhibits."""
    row = re.search(r"(?im)^[ \t]*"+re.escape(label)+r"[. \t]+([\d$(), \t-]+)$", text)
    require(row is not None, label)
    cells = row[1].replace("$", "").split()
    require(len(cells) == 3, f"{label} {cells}")
    return np.array([ai.parse_usd(v) for v in cells])


def add_year(text, ticker):
    """Third, oldest fiscal-year column of the same four 10-K statements."""
    position = 0 if ticker in ("AMZN", "GOOGL") else -1

    def col(label):
        return ai.numeric(text, label, 3)[position]

    sales = col({"AMZN": "Total net sales", "GOOGL": "Revenues",
                 "META": "Revenue", "MSFT": "Total revenue"}[ticker])
    ocf = col(["Net cash provided by operating activities",
               "Net cash provided by (used in) operating activities", "Net cash from operations"])
    cap = -col(["Purchases of property and equipment", "Additions to property and equipment"])
    debt_rows = {
        "AMZN": ["Proceeds from long-term debt", "Repayments of long-term debt",
                 "Proceeds from short-term debt, and other", "Repayments of short-term debt, and other"],
        "GOOGL": ["Proceeds from issuance of debt, net of costs", "Repayments of debt"],
        "META": ["Proceeds from issuance of long-term debt, net"],
        "MSFT": ["Proceeds from issuance of debt", "Repayments of debt",
                 "Proceeds from issuance (repayments) of debt, maturities of 90 days or less, net"],
    }
    return np.array([sales, ocf, cap, col("Net income"), sum(col(r) for r in debt_rows[ticker])])


def as_money(flow):
    return np.array([flow.sales, flow.operating_cash, flow.cash_capex, flow.net_income,
                     flow.debt_in - flow.debt_out + flow.debt_short_net])


def end_from_url(text):
    return str(pd.to_datetime(re.search(r"-(\d{8})\.htm", ai.source_url(text))[1]).date())


def eog_table(text, label, *, first=False, paper=False):
    """EOG XBRL statement columns in USD thousands, with blank note cells."""
    rows = [r[1:] for r in ai.tables(text) if r[0] == label]
    require(rows and (first or len(set(map(tuple, rows))) == 1), label)
    cells = rows[0]
    if paper:
        cells = [c or "0" for c in cells[-3:]]
    else:
        cells = [c for c in cells if c and not c.startswith("[")]
    require(len(cells) == 3, label)
    return np.array([ai.parse_usd(c) for c in cells])


def load_fred(text):
    dates = {r[0]: float(r[1]) for r in ai.tables(text) if re.fullmatch(r"\d{4}-\d\d-\d\d", r[0])}
    return pd.Series(dates).rename(index=pd.Timestamp).sort_index()


def extract(raw: Path, root: Path):
    """Recompute supplemental receipts from archived plain-text public tables."""
    statements, receipts, hashes = {}, {}, {}
    file_url = {}
    evidence = pd.read_csv(root / "boom_evidence.csv")
    filing = pd.read_csv(root / "ai_inputs/ai_filing_flows.csv")
    sources = pd.read_csv(root / "ai_inputs/ai_public_sources.csv").set_index("source")
    comparisons = pd.read_csv(root / "capex_comparison.csv").set_index("historical_issuer")
    telecom = int(comparisons.at["SBC", "historical_fy"])
    shale = int(comparisons.at["EOG", "historical_fy"])

    def read(name, *, existing=False):
        folder = raw / ("ai_spend/index" if existing else "capex_supp")
        data = (folder / (name + ".txt")).read_bytes()
        text = data.decode("utf-8")
        file_url[name] = ai.source_url(text)
        hashes[name] = sha256(data).hexdigest()
        return text

    for ticker, offset in zip(ai.FIRMS, (120000, 191000, 365000, 172000)):
        annual = read(f"{ticker}_K_{offset}", existing=True)
        prior = read(ticker + "_P_0")
        require(ai.source_url(annual) == sources.at[ticker+"_K", "url"], ticker + " FY")
        prior = prior.replace("Purchases of property and equipment, net |",
                              "Purchases of property and equipment |").replace(
                                  "Net cash from (used in) financing |", "Net cash used in financing |")
        two = ai.fiscal_lines(ticker, prior, False)
        overlap = filing[filing.source == ticker+"_Y"].sort_values("period_end").iloc[0]
        require(end_from_url(prior) == overlap.period_end and np.array_equal(
            two.iloc[0].values, overlap[list(ai.FIELDS)].values), ticker + " YTD bridge")
        annual_base = add_year(annual, ticker)
        old = as_money(two.iloc[1])
        bridge = annual_base + as_money(two.iloc[0]) - old
        if ticker == "AMZN":
            require(ai.numeric(prior, "Purchases of property and equipment", 6)[-1] == -bridge[2],
                    "Amazon reported TTM purchases")
            require(ai.numeric(prior, "Net cash provided by (used in) operating activities", 6)[-1]
                    == bridge[1], "Amazon reported TTM operating cash")
        receipts[ticker] = (overlap.period_end, annual_base.astype(int).tolist(), old.astype(int).tolist())

    # Supplier years span 52/53 weeks. Take actual period ends from each filing.
    nvda = {}
    for code, name in (("K", "NVDA_K_241000"), ("Q", "NVDA_Q_0"),
                       ("Y", "NVDA_Y_0"), ("P", "NVDA_P_0")):
        text = read(name, existing=code != "P")
        income, cash = (3, 3) if code == "K" else (4, 2)
        if code != "P":
            require(sources.at["NVDA_" + code, "url"] == ai.source_url(text), name + " FY")
        amounts = [ai.numeric(text, "Revenue", income)[-cash:],
                   ai.numeric(text, "Net cash provided by operating activities", cash),
                   -ai.numeric(text, "Purchases related to property and equipment and intangible assets", cash),
                   ai.numeric(text, "Net income", income)[-cash:]]
        nvda[code] = (end_from_url(text), np.array(amounts, int).T.tolist())

    def record(issuer, year, row, origin):
        key = str(year)
        line = [round(float(v), 3) for v in row]
        if issuer not in statements:
            statements[issuer] = {}
        if key in statements[issuer]:
            require(line == statements[issuer][key][0], f"{issuer} has revised its {year} numbers")
        else:
            statements[issuer][key] = (line, origin)

    # Use SBC's original report at the anchor. Retain the subsequent comparative
    # to quantify the restatement, never mix its denominator with the old report.
    text = read("TC12_122000")
    require(ai.source_url(text) == evidence[evidence.source_id == "TC12"].url.iloc[0], "SBC")
    debt = sum(three(text, label) for label in SBC_DEBT)
    require(int(re.search(r"Annual Report (\d{4})", text)[1]) == telecom, "SBC FY")
    old_income = three(text, "Net income")
    capex = -three(text, "Construction and capital expenditures")
    ocf = three(text, "Net Cash Provided by Operating Activities")
    for i, year in enumerate(range(telecom, telecom-3, -1)):
        reported = evidence[(evidence.period == str(year)) & (evidence.metric == "SBC capex / revenue")]
        revenue = int(re.search(r"/ (\d+)m", reported.basis.item())[1])
        record("SBC", year, [revenue, ocf[i], capex[i], old_income[i], debt[i]], "TC12_122000")
    later = read("SBC_AR_144000")
    years = read("SBC_AR_0")
    require(ai.source_url(later) == ai.source_url(years), "SBC exhibit")
    later_years = ai.numeric(years, "At December 31 or for the year ended:", 5).astype(int)[:3]
    revised = np.array([ai.numeric(years, "Financial Data 1 Operating revenues", 5)[:3],
                        ai.numeric(later, "Net Cash Provided by Operating Activities", 3),
                        -ai.numeric(later, "Construction and capital expenditures", 3),
                        ai.numeric(later, "Net Income", 3),
                        sum(ai.numeric(later, label, 3) for label in SBC_DEBT)]).T
    require(later_years[-1] == telecom, "SBC overlap")
    for year, row in zip(later_years[:-1], revised[:-1]):
        record("SBC", year, row, "SBC_AR_144000")

    for name in ("BS0_157000", "BS2_220000"):
        text = read(name)
        year = int(re.search("period ended December 31, (....)", text)[1])
        order = list(range(year-2, year+1))
        require(any(row[1:] == list(map(str, order)) for row in ai.tables(text)), name)
        short = ai.numeric(text, ["Net (repayments) borrowings of short-term debt",
                                  "Net borrowings (repayments) of short-term debt"], 3)
        debt = short + ai.numeric(text, "Proceeds from long-term debt", 3) + ai.numeric(
            text, "Repayments of long-term debt", 3)
        amounts = np.array([ai.numeric(text, "Total Operating Revenues", 3),
                            ai.numeric(text, "Net cash provided by operating activities", 3),
                            -ai.numeric(text, "Capital expenditures", 3),
                            ai.numeric(text, "Net income", 3), debt]).T
        for year, row in zip(order, amounts):
            record("BellSouth", year, row, name)

    text = read("TC14_236000")
    require(ai.source_url(text) == evidence[evidence.source_id == "TC14"].url.iloc[0], "Level 3")
    l3 = evidence[evidence.metric == "Level 3 capex / revenue"].sort_values("period", ascending=False)
    years = [int(d) for d in l3.period]
    require(" ".join(map(str, years)) in text, "L3 years")
    revenues = [int(re.search(r"/ (\d+)m", basis)[1]) for basis in l3.basis]
    amounts = np.array([revenues, three(text, "Net Cash Provided by Continuing Operations"),
                        -three(text, "Capital expenditures"), three(text, "Net Loss"),
                        sum(three(text, label) for label in L3_DEBT)]).T
    for year, row in zip(years, amounts):
        record("Level 3", year, row, "TC14_236000")
    text = read("L3K_387000")
    year = int(re.search("period ended December 31, (....)", text)[1])
    amounts = np.array([ai.numeric(text, "Total revenue", 3),
                        ai.numeric(text, "Net Cash Provided by (Used in) Continuing Operations", 3),
                        -ai.numeric(text, "Capital expenditures", 3), ai.numeric(text, "Net Loss", 3),
                        sum(ai.numeric(text, label, 3) for label in L3_DEBT)]).T
    for yr, row in zip(range(year, year-3, -1), amounts):
        record("Level 3", yr, row, "L3K_387000")
    release = ai.numeric(text, "Release of capital accruals", 3)[0]

    for prefix in ("EOG14", "EOG"):
        cf, income = read(prefix + "_CF_0"), read(prefix + "_IN_0")
        header = list(re.finditer(r"\bDec\. 31, (\d{4})", cf))[:3]
        years = [int(m[1]) for m in header]
        require(years == [int(y) for y in re.findall(r"Dec\. 31, (\d{4})", income)[:3]]
                and shale in years, prefix+" periods")
        cash = eog_table(cf, "Net Cash Provided by Operating Activities")
        additions = -(eog_table(cf, "Additions to Oil and Gas Properties")
                      + eog_table(cf, "Additions to Other Property, Plant and Equipment"))
        debt = eog_table(cf, "Long-Term Debt Borrowings") + eog_table(cf, "Long-Term Debt Repayments")
        if "Commercial Paper" in cf:
            debt += (eog_table(cf, "Proceeds from Issuance of Commercial Paper", paper=True)
                     + eog_table(cf, "Repayments of Commercial Paper", paper=True))
        amounts = np.array([eog_table(income, "Total", first=True), cash, additions,
                            eog_table(income, "Net Income (Loss)" if "Net Income (Loss)" in income
                                      else "Net Income"), debt]).T / 1000
        for year, row in zip(years, amounts):
            record("EOG", year, row, prefix+"_CF_0")

    # The earlier exhibit contributes the one pre-peak Cisco cash-flow pair.
    cisco = read("CSCO_K_40200")
    earlier = [three(cisco, label) for label in ("Total net sales", "Net cash provided by operating activities",
                                                "Acquisition of property and equipment")]
    csco = evidence[evidence.source_id == "TC5"]
    yr = csco.loc[csco.metric == "Cisco net sales"].sort_values("period", ascending=False)
    require(earlier[0].tolist() == yr.value.tolist()[1:4], "Cisco comparatives")
    cisco_pair = (earlier[1].astype(int).tolist(), (-earlier[2]).astype(int).tolist())

    # Same domestic BEA equipment definitions, annual GDP and quarterly prices.
    values, releases = {}, {}
    for code in (*BEA.values(), "GDPA", *ANNUAL_REAL, *QUARTER, "GDPDEF"):
        text = read(code + "_0")
        values[code] = load_fred(text)
        releases[code] = re.search(r"Last Updated \| (\d{4}-\d\d-\d\d)", text)[1]
    common = pd.DataFrame({code: v for code, v in values.items() if code not in (*QUARTER, "GDPDEF")}).dropna()
    last = common.index[-1].year
    old = sorted(evidence[evidence.source_id == "TC1"].period.astype(int))
    selected = old + list(range(last - (telecom-min(old)), last+1))
    equipment = {str(d.year): a.to_list() for d, a in common.iterrows() if d.year in selected}
    # Match domestic quarterly equipment spending to the exact reporting
    # quarter of the four buyers and to the SBC year-end quarter. Prices and
    # volumes use the official annual equipment quantity indexes separately.
    quarterly = pd.DataFrame({code: values[code] for code in QUARTER}).dropna()
    require(releases[QUARTER[0]] == releases[QUARTER[1]], "BEA vintage")
    cutoff = pd.Timestamp(pd.read_csv(root / "ai_ttm.csv").end.max())
    q_now = cutoff.to_period("Q").start_time
    q_old = pd.Timestamp(str(telecom)+"-10-01")
    points = [q-pd.DateOffset(months=3*i) for q, end in ((q_old, -8), (q_now, 0))
              for i in range(16, end-1, -1)]
    spending = {str((d+pd.offsets.QuarterEnd()).date()): quarterly.loc[d].tolist() for d in points}
    close = set(pd.read_csv(root / "ai_ttm.csv").end) | {receipts[ai.FIRMS[0]][0]}
    close |= {str(yr)+"-12-31" for company in statements.values() for yr in company}
    deflator = {}
    for d in sorted(close):
        stop = pd.Timestamp(d)
        starts = pd.date_range(stop-pd.DateOffset(years=1)+pd.Timedelta(days=1), stop, freq="QS")
        require(len(starts) == 4, "GDPDEF quarter alignment")
        deflator[d] = round(float(values["GDPDEF"].loc[starts].mean()), 6)
    return dict(prior=receipts, nvda=nvda, statements=statements, sbc_revised=revised[-1].astype(int).tolist(),
                l3_release=int(release), cisco=cisco_pair, equipment=equipment, quarterly=spending,
                deflator=deflator,
                vintages=releases, urls=file_url, sha256=hashes)


# Supplemental facts generated by extract(). Values in USD millions except BEA
# equipment and GDP in USD billions and the mean quarterly GDPDEF price index.
SUPPLEMENT = {'prior': {'AMZN': ('2024-09-30',
                    [574785, 84946, 52729, 30425, -11224],
                    [404824, 42481, 38141, 19801, -5330]),
           'GOOGL': ('2024-09-30', [307394, 101746, 32251, 73795, -760], [221084, 82831, 21232, 53108, -323]),
           'META': ('2024-09-30', [134902, 71113, 27045, 39098, 8455], [94791, 51709, 19453, 25081, 8455]),
           'MSFT': ('2024-09-30', [245122, 118548, 44477, 88136, 575], [56517, 30583, 9917, 22291, 24265])},
 'nvda': {'K': ('2026-01-25',
                [[215938, 102718, 6042, 120067], [130497, 64089, 3236, 72880], [60922, 28090, 1069, 29760]]),
          'Q': ('2026-10-25', [[293681, 122675, 8856, 183297], [147811, 66530, 4758, 77107]]),
          'Y': ('2025-10-26', [[147811, 66530, 4758, 77107], [91166, 47460, 2159, 50789]]),
          'P': ('2024-10-27', [[91166, 47460, 2159, 50789], [38819, 16591, 815, 17475]])},
 'statements': {'SBC': {'2000': ([51476.0, 14299.0, 13124.0, 7967.0, 5128.0], 'TC12_122000'),
                        '1999': ([49531.0, 16578.0, 10304.0, 8159.0, -2350.0], 'TC12_122000'),
                        '1998': ([46241.0, 12981.0, 8882.0, 7690.0, -565.0], 'TC12_122000'),
                        '2002': ([43138.0, 15210.0, 6808.0, 5653.0, -4139.0], 'SBC_AR_144000'),
                        '2001': ([45908.0, 14805.0, 11189.0, 7008.0, 274.0], 'SBC_AR_144000')},
                'BellSouth': {'1998': ([23123.0, 7741.0, 5212.0, 3527.0, 899.0], 'BS0_157000'),
                              '1999': ([25224.0, 8199.0, 6200.0, 3448.0, 4375.0], 'BS0_157000'),
                              '2000': ([26151.0, 8590.0, 6995.0, 4220.0, 2585.0], 'BS0_157000'),
                              '2001': ([24130.0, 7998.0, 5997.0, 2570.0, -146.0], 'BS2_220000'),
                              '2002': ([22440.0, 8246.0, 3785.0, 1423.0, -2614.0], 'BS2_220000')},
                'Level 3': {'2001': ([1533.0, 141.0, 2325.0, -4978.0, -51.0], 'TC14_236000'),
                            '2000': ([1184.0, 1036.0, 5576.0, -1455.0, 3174.0], 'TC14_236000'),
                            '1999': ([515.0, 433.0, 3385.0, -487.0, 1243.0], 'TC14_236000'),
                            '2002': ([3148.0, -427.0, 218.0, -858.0, 331.0], 'L3K_387000')},
                'EOG': {'2014': ([18035.34, 8649.155, 8246.805, 2915.487, -3.78], 'EOG14_CF_0'),
                        '2013': ([14487.118, 7329.414, 7060.627, 2197.109, -400.0], 'EOG14_CF_0'),
                        '2012': ([11682.636, 5236.777, 7355.116, 570.279, 1234.138], 'EOG14_CF_0'),
                        '2016': ([7650.632, 2359.063, 2582.795, -1096.686, 167.55], 'EOG_CF_0'),
                        '2015': ([8757.428, 3595.165, 5013.163, -4524.515, 749.943], 'EOG_CF_0')}},
 'sbc_revised': [51374, 14066, 13124, 7800, 5128],
 'l3_release': 215,
 'cisco': ([6392, 6141, 4325], [2271, 1086, 602]),
 'equipment': {'1995': [63.455, 188.368, 7639.749, 8.812, 11.4],
               '1996': [70.753, 204.668, 8073.122, 10.009, 13.773],
               '1997': [80.001, 222.795, 8577.552, 11.404, 16.611],
               '1998': [87.056, 240.106, 9062.817, 13.167, 20.547],
               '1999': [98.739, 259.759, 9631.172, 15.981, 25.062],
               '2000': [123.323, 293.795, 10250.952, 20.704, 30.245],
               '2001': [109.102, 265.929, 10581.929, 19.375, 29.882],
               '2002': [83.735, 236.735, 10929.108, 15.821, 28.583],
               '2020': [121.595, 400.187, 21375.281, 108.46, 112.006],
               '2021': [132.065, 443.368, 23745.848, 122.286, 124.407],
               '2022': [147.417, 480.833, 26059.709, 138.428, 132.683],
               '2023': [145.278, 480.601, 27825.886, 137.057, 130.601],
               '2024': [143.368, 514.057, 29380.991, 133.298, 137.373],
               '2025': [169.955, 652.654, 30861.292, 152.037, 170.106]},
 'quarterly': {'1996-12-31': [208.299, 8259.771],
               '1997-03-31': [211.934, 8362.655],
               '1997-06-30': [218.676, 8518.825],
               '1997-09-30': [230.481, 8662.823],
               '1997-12-31': [230.087, 8765.907],
               '1998-03-31': [238.572, 8866.48],
               '1998-06-30': [240.28, 8969.699],
               '1998-09-30': [237.573, 9121.097],
               '1998-12-31': [243.998, 9293.991],
               '1999-03-31': [250.787, 9411.682],
               '1999-06-30': [262.144, 9526.21],
               '1999-09-30': [266.149, 9686.626],
               '1999-12-31': [259.955, 9900.169],
               '2000-03-31': [279.456, 10002.179],
               '2000-06-30': [293.504, 10247.72],
               '2000-09-30': [298.379, 10318.165],
               '2000-12-31': [303.843, 10435.744],
               '2001-03-31': [291.335, 10470.231],
               '2001-06-30': [269.716, 10599.0],
               '2001-09-30': [253.728, 10598.02],
               '2001-12-31': [248.938, 10660.465],
               '2002-03-31': [241.778, 10783.5],
               '2002-06-30': [237.735, 10887.46],
               '2002-09-30': [237.824, 10984.04],
               '2002-12-31': [229.604, 11061.433],
               '2022-09-30': [488.49, 26335.374],
               '2022-12-31': [474.99, 26774.117],
               '2023-03-31': [478.127, 27241.282],
               '2023-06-30': [475.146, 27533.925],
               '2023-09-30': [476.813, 28064.032],
               '2023-12-31': [492.319, 28464.306],
               '2024-03-31': [489.65, 28793.191],
               '2024-06-30': [503.399, 29232.964],
               '2024-09-30': [532.687, 29568.256],
               '2024-12-31': [530.492, 29929.552],
               '2025-03-31': [597.127, 30171.979],
               '2025-06-30': [630.152, 30630.174],
               '2025-09-30': [663.284, 31180.493],
               '2025-12-31': [720.051, 31462.523],
               '2026-03-31': [795.551, 31906.274],
               '2026-06-30': [836.42, 32563.03],
               '2026-09-30': [940.159, 33056.203]},
 'deflator': {'1998-12-31': 70.11525,
              '1999-12-31': 71.1065,
              '2000-12-31': 72.718,
              '2001-12-31': 74.3595,
              '2002-12-31': 75.51375,
              '2012-12-31': 93.1835,
              '2013-12-31': 94.76725,
              '2014-12-31': 96.4165,
              '2015-12-31': 97.3145,
              '2016-12-31': 98.23775,
              '2024-09-30': 124.82675,
              '2025-09-30': 127.93125,
              '2026-09-30': 132.32075},
 'vintages': {'C275RC1A027NBEA': '2026-09-30',
              'Y034RC1A027NBEA': '2026-09-30',
              'GDPA': '2026-09-30',
              'B275RA3A086NBEA': '2026-09-30',
              'Y034RA3A086NBEA': '2026-09-30',
              'Y034RC1Q027SBEA': '2026-11-25',
              'GDP': '2026-11-25',
              'GDPDEF': '2026-11-25'},
 'urls': {'AMZN_K_120000': 'https://www.sec.gov/Archives/edgar/data/1018724/000101872426000004/amzn-20251231.htm',
          'AMZN_P_0': 'https://www.sec.gov/Archives/edgar/data/1018724/000101872424000161/amzn-20240930.htm',
          'GOOGL_K_191000': 'https://www.sec.gov/Archives/edgar/data/1652044/000165204426000018/goog-20251231.htm',
          'GOOGL_P_0': 'https://www.sec.gov/Archives/edgar/data/1652044/000165204424000118/goog-20240930.htm',
          'META_K_365000': 'https://www.sec.gov/Archives/edgar/data/1326801/000162828026003942/meta-20251231.htm',
          'META_P_0': 'https://www.sec.gov/Archives/edgar/data/1326801/000132680124000081/meta-20240930.htm',
          'MSFT_K_172000': 'https://www.sec.gov/Archives/edgar/data/789019/000119312526323660/msft-20260630.htm',
          'MSFT_P_0': 'https://www.sec.gov/Archives/edgar/data/789019/000095017024118967/msft-20240930.htm',
          'NVDA_K_241000': 'https://www.sec.gov/Archives/edgar/data/1045810/000104581026000021/nvda-20260125.htm',
          'NVDA_Q_0': 'https://www.sec.gov/Archives/edgar/data/1045810/000104581026000101/nvda-20261025.htm',
          'NVDA_Y_0': 'https://www.sec.gov/Archives/edgar/data/1045810/000104581025000230/nvda-20251026.htm',
          'NVDA_P_0': 'https://www.sec.gov/Archives/edgar/data/1045810/000104581024000316/nvda-20241027.htm',
          'TC12_122000': 'https://www.sec.gov/Archives/edgar/data/732717/000073271701000019/exh13.htm',
          'SBC_AR_144000': 'https://www.sec.gov/Archives/edgar/data/732717/000073271703000210/exhibit13.htm',
          'SBC_AR_0': 'https://www.sec.gov/Archives/edgar/data/732717/000073271703000210/exhibit13.htm',
          'BS0_157000': 'https://www.sec.gov/Archives/edgar/data/732713/000091205701007097/a2039107z10-k.htm',
          'BS2_220000': 'https://www.sec.gov/Archives/edgar/data/732713/000104746903007358/a2104641z10-k.htm',
          'TC14_236000': 'https://www.sec.gov/Archives/edgar/data/794323/000079432302000015/0000794323-02-000015.txt',
          'L3K_387000': 'https://www.sec.gov/Archives/edgar/data/794323/000104746903010185/a2106446z10-k.htm',
          'EOG14_CF_0': 'https://www.sec.gov/Archives/edgar/data/821189/000082118915000010/R7.htm',
          'EOG14_IN_0': 'https://www.sec.gov/Archives/edgar/data/821189/000082118915000010/R2.htm',
          'EOG_CF_0': 'https://www.sec.gov/Archives/edgar/data/821189/000082118917000017/R7.htm',
          'EOG_IN_0': 'https://www.sec.gov/Archives/edgar/data/821189/000082118917000017/R2.htm',
          'CSCO_K_40200': 'https://www.sec.gov/Archives/edgar/data/858877/000109581101505065/f75710ex13.txt',
          'C275RC1A027NBEA_0': 'https://fred.stlouisfed.org/data/C275RC1A027NBEA',
          'Y034RC1A027NBEA_0': 'https://fred.stlouisfed.org/data/Y034RC1A027NBEA',
          'GDPA_0': 'https://fred.stlouisfed.org/data/GDPA',
          'B275RA3A086NBEA_0': 'https://fred.stlouisfed.org/data/B275RA3A086NBEA',
          'Y034RA3A086NBEA_0': 'https://fred.stlouisfed.org/data/Y034RA3A086NBEA',
          'Y034RC1Q027SBEA_0': 'https://fred.stlouisfed.org/data/Y034RC1Q027SBEA',
          'GDP_0': 'https://fred.stlouisfed.org/data/GDP',
          'GDPDEF_0': 'https://fred.stlouisfed.org/data/GDPDEF'},
 'sha256': {'AMZN_K_120000': '33971695dc4d22b67c5d274da0c0ffb99ea77db83fa7d58cc6551d079c8e410c',
            'AMZN_P_0': '991459eedc9e4e9f112a7e6b4928ed5f8ff81d99ee3d9aa187ddac949e02f5f6',
            'GOOGL_K_191000': '97ffb52ab2a8787dffe2c6a36a3adc3ee2b3b124448077e015ff23db8103ea0b',
            'GOOGL_P_0': 'a75378a3fd73c73fde596af9445bc3f53432a6e4328748ce0588b4a233e197a7',
            'META_K_365000': 'c7a9783bd10853efb8f4af744aaf0cdfb5f017610709a57513d9a58df77eb41d',
            'META_P_0': 'b154044b1df7d5241a1aefce19b49b71d440f475a8ed5f4762a61edfbf9cb710',
            'MSFT_K_172000': '7f29c4e531c6af9351c90a77432d710e977b74c2c934ddea6369abf84285f3dd',
            'MSFT_P_0': '926fd5c93e97561b8a9f76e65de3acbca18c07bb3cd4d986b52f4707ebc20bd4',
            'NVDA_K_241000': '8380b6900c1658fcbce619c89c1f813f5dab84af24f1c83f1e0fb2bed3fcc16d',
            'NVDA_Q_0': 'fb9f106ad5ace141d37be1e0bbb74c6d03928b19eecf05d04220b0275489a126',
            'NVDA_Y_0': 'e461acd861c70d334a1ad867fd4e78966f1c5d013f4297d47d9473b061519a25',
            'NVDA_P_0': '4688a3fd22367475353b4a87b6720ff03947eeb88ba296d669765e94e8965fda',
            'TC12_122000': 'd6eefb041c76750382d69ba21f11f0cca420032df0ba1fc4a7e0694e39d9f7d1',
            'SBC_AR_144000': 'e5453973b855bc6b045b3a4fd14801f9755be606d237767d6378c6d2e1890e73',
            'SBC_AR_0': '16aa6d33ada78ccae2ce456ff2262f4845db3f09d842f7d376698e7cd613ce8e',
            'BS0_157000': 'c44ebd00a5cfcf9d4367ffa6ccb9b31c1a853002519ef54d5a9bb3cab8e7dd40',
            'BS2_220000': 'a811353e8b01f77ba6f0207bdc08a982754baf5d6395fbc7c1b795fda4d234d7',
            'TC14_236000': 'f28111cdecefdf89552fad9ba4a114891fcc09671bc8752e8a5d6acf7b7fcabe',
            'L3K_387000': '726b8b48235fe03143dbf257fc359a1dbf4af28a2a5c0b61d170ca28339cae18',
            'EOG14_CF_0': '8b441fe6050586ff9da2fcdec91f05870f827a839841bcdfabefc57bc37db2cb',
            'EOG14_IN_0': 'cdd696c4ad678b9dc5e9c46e4b10d625c199099ff2ea3428a8aa154bb3558cf8',
            'EOG_CF_0': '714551b027e8359c5a37c43b07dae1fe2327b5ad853eb05ee066228067483412',
            'EOG_IN_0': '2dfa347c491e5dd309f2c098d9b5e662843cccc1b2deec7132d48c579ea0cdaf',
            'CSCO_K_40200': 'afbf1859cf4756f2676d3917ddf0b5245638096f26b8e9e87342476e85ce0d46',
            'C275RC1A027NBEA_0': 'fb55430a6d1acd895a54b187a2f66d8a7ad7fe1b9466bbde1e0c33e6576549f6',
            'Y034RC1A027NBEA_0': '4853308b1a7390b8e6a40104910dc4e7545f0c009f6bf826b2209a78c16705c2',
            'GDPA_0': '06457c5505236b43ef7bfeca5b9035662568375d6b82938cc0b7bcf64094a129',
            'B275RA3A086NBEA_0': 'c2224f1abe4502ad748553babdcdcbb123712b49b57a221977bf24d485ac5670',
            'Y034RA3A086NBEA_0': 'c394f5270c7ee9722f4ea45e61bae32fbe72cb1947009bf6267ce489b0abfb6e',
            'Y034RC1Q027SBEA_0': 'c060dc9f2ee81d021eafbacaf636a3b8f2d2a9afc70454d113b7feb9015179e4',
            'GDP_0': '04d6f716832f80f5e5e5641c715e7061cbbb539862fb7842802d3a7e4098c20b',
            'GDPDEF_0': '038a9835e0a3b0e274545eb8493ba23e5d64910cd2808af8dc1c6105539cdd1f'}}


def combine(*items):
    return " ".join(dict.fromkeys(s for s in items if s))


def december(y):
    return pd.Timestamp(year=int(y), month=12, day=31).date().isoformat()


def month_offset(end, match):
    a, b = pd.Timestamp(end), pd.Timestamp(match)
    return 12*(a.year-b.year) + a.month-b.month


def near(actual, expected, what, eps=1e-6):
    require(np.isclose(actual, expected, atol=eps, rtol=1e-10),
            f"{what} mismatch {actual} / {expected}")


def numeric_case(frame, code, issuer):
    """Reconcile each already-published annual comparison to the statements."""
    for r in frame[frame.source_id == code].itertuples():
        if r.dimension != "capex" and not r.metric.endswith(("net income", "net debt cash raised")):
            continue
        key = r.period if len(r.period) > 4 else december(r.period)
        dated = issuer.loc[key]
        if r.dimension == "capex":
            denom = dated.operating_cash if "operating cash flow" in r.metric else dated.sales
            near(100*dated.cash_capex/denom, r.value, r.metric + " " + key, .0051)
        elif r.metric.endswith("net income"):
            near(dated.net_income, r.value, r.metric + " " + key)
        else:
            near(dated.net_borrowing, r.value, r.metric + " " + key)


def prior_frame(root):
    """Older buyer TTM from a year plus current YTD less old YTD."""
    filing = pd.read_csv(root / "ai_inputs/ai_filing_flows.csv")
    records = []
    for ticker, (date, annual, earlier) in SUPPLEMENT["prior"].items():
        row = filing[(filing.source == ticker+"_Y") & (filing.period_end == date)]
        require(len(row) == 1, "The historical TTM receipts need refreshing")
        base = as_money(row.iloc[0]) + np.array(annual) - np.array(earlier)
        records.append(dict(ticker=ticker, end=date, **dict(zip(MONEY, base))))
    require(len({r["end"] for r in records}) == 1, "Buyer reporting period mismatch")
    group = pd.DataFrame(records)
    return pd.concat([group, pd.DataFrame([dict(ticker="FOUR", end=records[0]["end"],
                                                **group[list(MONEY)].sum())])], ignore_index=True)


def data(root):
    evidence = pd.read_csv(root / "boom_evidence.csv")
    comp = pd.read_csv(root / "capex_comparison.csv").dropna(subset=["historical_issuer"])
    comp = comp.set_index("historical_issuer")
    telecom, shale = [december(comp.at[issuer, "historical_fy"]) for issuer in ["SBC", "EOG"]]
    refs = pd.read_csv(root / "ai_inputs/ai_public_sources.csv").set_index("source").url.to_dict()
    urls = SUPPLEMENT["urls"]
    frames = {}
    readme = {}
    ttm = pd.read_csv(root / "ai_ttm.csv")
    buyers = pd.concat([prior_frame(root), ttm[["ticker", "end", *MONEY]]])
    now = ttm.end.max()
    for d, block in buyers.groupby("end"):
        for field in MONEY:
            near(block.loc[block.ticker != "FOUR", field].sum(), block.loc[block.ticker == "FOUR", field].item(),
                 field + " " + d)
    present = buyers[buyers.ticker == "FOUR"].copy().set_index("end").sort_index()
    require(len(present) == 3 and now == comp.at["SBC", "current_ttm_end"], "Buyer period mismatch")
    for k, d in enumerate(present.index):
        links = []
        for ticker in ai.FIRMS:
            links.append(refs[ticker + "_K"])
            if k != 2:
                links.append(refs[ticker + "_Y"])
            if k != 1:
                links.append(urls[ticker + "_P_0"] if k == 0 else refs[ticker+"_Q"])
        present.loc[d, "urls"] = combine(*links)
    present["match"] = now
    present["reference"] = ["ai_filing_flows.csv + supplemental comparative YTD and FY",
                            "ai_ttm.csv", "ai_ttm.csv"]
    frames["Four buyers"] = present
    readme["Four buyers"] = ("Amazon, Alphabet, Meta and Microsoft. Sum the worldwide cash flows before dividing. "
                              "Includes investment outside AI and excludes noncash lease additions.")
    for name, code in (("SBC", "TC12"), ("BellSouth", "TC13"), ("Level 3", "TC14"), ("EOG", "SH6")):
        entries = []
        for year, (values, origin) in SUPPLEMENT["statements"][name].items():
            src = [urls[origin]]
            if name == "EOG":
                src.append(urls[origin.replace("_CF_", "_IN_")])
            block = evidence[(evidence.source_id == code) & (evidence.period == year)]
            if len(block):
                src.append(block.url.iloc[0])
            entries.append(dict(end=december(year), match=shale if name == "EOG" else telecom,
                                urls=combine(*src), reference=origin + (" + " + code if len(block) else ""),
                                **dict(zip(MONEY, values))))
        frame = pd.DataFrame(entries).set_index("end").sort_index()
        numeric_case(evidence, code, frame)
        frames[name] = frame
        if name in comp.index:
            event = frame.loc[frame.match.iloc[0]]
            for field, expected in (("sales", "capex_revenue_pct"), ("operating_cash", "capex_ocf_pct")):
                near(100*event.cash_capex/event[field], comp.at[name, expected], name + " " + expected, .0051)
            for field, expected in (("sales", "current_capex_sales_pct"), ("operating_cash", "current_capex_ocf_pct")):
                near(100*present.at[now, "cash_capex"]/present.at[now, field], comp.at[name, expected], expected)
    readme["SBC"] = ("Construction and capital expenditures. Original annual report at the match. "
                     "Later figures reflect the Cingular reorganisation and changes in consolidation.")
    readme["BellSouth"] = ("Company capital expenditures. Wireless licences were a separate cash outlay. "
                          "The Cingular venture changed the perimeter.")
    readme["EOG"] = ("Oil and gas plus other property additions before a separate working-capital adjustment. "
                     "The revenue line includes commodity derivative marks.")
    readme["Level 3"] = ("Continuing operating cash, consolidated sales including coal and consolidated losses. "
                         "The final capex amount precedes the separately reported release of capital accruals.")
    nvda = SUPPLEMENT["nvda"]
    rows = []
    for i, code in enumerate(("Q", "Y", "P")):
        d, periods = nvda[code]
        if i:
            require(periods[0] == nvda[("Q", "Y")[i-1]][1][1], "NVIDIA comparative YTD")
        amounts = np.array(nvda["K"][1][i]) + np.array(periods[0]) - np.array(periods[1])
        rows.append(dict(end=d, match=nvda["Q"][0], urls=combine(urls["NVDA_K_241000"], urls[f"NVDA_{code}_0"]),
                         reference="NVIDIA FY and comparative nine months", **dict(zip(MONEY, amounts))))
    frames["NVIDIA"] = pd.DataFrame(rows).set_index("end").sort_index()
    for record in pd.read_csv(root / "ai_supplier.csv").itertuples():
        for col in ("sales", "net_income"):
            near(frames["NVIDIA"].at[record.end, col], getattr(record, col), "Supplier " + col)
    cisco = evidence[evidence.source_id == "TC5"]
    cs_end = cisco[cisco.metric == "Cisco net sales"].sort_values("period").period.to_list()
    cs_event = next(d for d in cs_end if d[:4] == telecom[:4])
    c_annual = cisco.pivot(index="period", columns="metric", values="value")
    cash, purchases = SUPPLEMENT["cisco"]
    # TC5 gives a longer series of income statements than the cash flow
    # statements. Retain the first fiscal year for revenue and profit only.
    cs = {d: dict(match=cs_event, sales=c_annual.at[d, "Cisco net sales"],
                  net_income=c_annual.at[d, "Cisco net income"],
                  reference="TC5", urls=cisco.url.iloc[0]) for d in cs_end}
    for i, d in enumerate(cs_end[1:]):
        sub = cisco[(cisco.period == d) & cisco.metric.str.endswith("/ operating cash flow")]
        links = [cisco.url.iloc[0]]
        if len(sub):
            spend, operating = map(int, re.search(r"USD (\d+)m / (\d+)m", sub.basis.item()).groups())
        if i < len(cash):
            links.append(urls["CSCO_K_40200"])
            if len(sub):
                require((spend, operating) == (purchases[-i-1], cash[-i-1]), "Cisco prior-year filing")
            spend, operating = purchases[-i-1], cash[-i-1]
        require(len(sub) or i < len(cash), "Cisco cash flow missing")
        cs[d].update(cash_capex=spend, operating_cash=operating,
                     reference="TC5" + (" + CSCO_K_40200" if i < len(cash) else ""), urls=combine(*links))
    frames["Cisco"] = pd.DataFrame.from_dict(cs, orient="index").sort_index()
    numeric_case(cisco, "TC5", frames["Cisco"])
    readme["NVIDIA"] = ("Trailing fiscal year. Purchases combine PP&E and intangible assets. "
                        "Investment by foundry suppliers sits outside NVIDIA.")
    readme["Cisco"] = (f"July fiscal years. Sales and net income begin {cs_end[0]}, cash flows {cs_end[1]}. "
                       f"The loss in the year to {cs_end[-2]} included an inventory charge. PP&E in the year "
                       f"to {cs_end[-1]} includes formerly leased land and buildings.")
    for name, f in frames.items():
        require(f.index.is_unique and f.match.nunique() == 1, "Observation dates " + name)
        cash_rows = f.iloc[1:] if name == "Cisco" else f
        require(f.sales.gt(0).all() and f.net_income.notna().all(), "Income statement " + name)
        require(cash_rows.cash_capex.gt(0).all() and cash_rows.operating_cash.notna().all(),
                "Cash statements " + name)
        for key, numerator, denom in (("burden", "cash_capex", "operating_cash"),
                                      ("intensity", "cash_capex", "sales"),
                                      ("cover", "operating_cash", "cash_capex"),
                                      ("earnings", "net_income", "sales"),
                                      ("borrow", "net_borrowing", "sales"),
                                      ("debt_capex", "net_borrowing", "cash_capex")):
            if numerator in f:
                # An operating cash deficit has no meaningful capex burden ratio.
                pos = f[denom].where(f[denom].gt(0))
                f[key] = 100*f[numerator]/pos
        f["residual"] = 100*(f.operating_cash-f.cash_capex)/f.sales
        if name not in ("NVIDIA", "Cisco"):
            f["deflator"] = [SUPPLEMENT["deflator"][d] for d in f.index]
            for field in ("cash_capex", "sales"):
                real = f[field]/f.deflator
                f[field+"_real"] = 100*real/real.loc[f.match.iloc[0]]
    equip = pd.DataFrame.from_dict(SUPPLEMENT["equipment"], orient="index", columns=[
        "communication_bn", "processing_bn", "gdp_bn", "communication_quantity", "processing_quantity"])
    equip.index = [december(y) for y in equip.index]
    for i, (key, code) in enumerate(BEA.items()):
        field = ("communication", "processing")[i]
        equip[field] = 100*equip[field+"_bn"]/equip.gdp_bn
        for r in evidence[evidence.source_id == key].itertuples():
            near(equip.at[december(r.period), field], r.value, r.metric + " " + r.period, .00051)
            require(urls[code+"_0"] == r.url, "BEA source " + key)
    qdata = pd.DataFrame.from_dict(SUPPLEMENT["quarterly"], orient="index", columns=["processing_bn", "gdp_bn"])
    qdata["processing_q"] = 100*qdata.processing_bn/qdata.gdp_bn
    for row in pd.read_csv(root / "ai_inputs/ai_macro_inputs.csv").query('source == "GDP"').itertuples():
        end = str((pd.Timestamp(row.period)+pd.offsets.QuarterEnd()).date())
        near(qdata.at[end, "gdp_bn"]*1000, row.value_m, "Quarterly GDP " + end)
    for dataset, source in ((equip, "Annual"), (qdata, "Quarterly")):
        cutoff = pd.Timestamp(telecom) + pd.DateOffset(years=2)
        for recent, label in ((True, "Current US"), (False, "Telecom US")):
            name = source + " " + label
            f = dataset.loc[(pd.to_datetime(dataset.index)>cutoff) == recent].copy().sort_index()
            match = f.index[-1] if recent else telecom
            f["match"] = match
            f["reference"] = "BEA " + source + " data via FRED"
            for measure in ("communication", "processing"):
                raw = measure + "_quantity"
                if raw in f:
                    f[raw+"_index"] = 100*f[raw]/f.loc[match, raw]
            frames[name] = f
            readme[name] = ("All US industries. The wider information processing category includes communications "
                            "equipment. Purchases and quantities can move differently with quality and price.")
    require(frames["Quarterly Current US"].index[-1] == now, "Quarterly data need refreshing")
    concentration = pd.read_csv(root / "concentration.csv", dtype=str)
    historical = concentration[concentration.universe == "S&P 500, total returns"].iloc[0]
    given = float(re.search(r"Seven stocks supplied ([\d.]+)%", historical.concentration)[1])
    equity = pd.read_csv(root / "ai_equity_contribution.csv")
    block = equity[equity.end == now]
    require(block.security.nunique() == len(block) == len(ai.SECURITIES)-1
            and block.fund_total_return_pct.nunique() == 1, "SPY decomposition")
    spy = block.fund_total_return_pct.iloc[0]
    active = block.loc[block.security != "NVDA", "contribution_pp"].sum()
    supplier = block.loc[block.security == "NVDA", "contribution_pp"].item()
    for given_field, value in (("current_buyer_spy_pp", active), ("current_supplier_spy_pp", supplier),
                                ("current_spy_return_pct", spy)):
        near(comp.at["SBC", given_field], value, given_field)
    require(spy > 0, "Positive-return share needs a positive full-year denominator")
    current_share = 100*(active + supplier)/spy
    quote_files = pd.read_csv(root / "ai_market_sources.csv").url.to_list()
    paired = [
        dict(label="Five firms", start=block.opening_date.iloc[0], end=now, value=current_share,
             numerator_pp=active+supplier, index_return_pct=spy, reference="SPY, fixed opening weights",
             urls=combine(refs["SPY"], *quote_files),
             note="Amazon, Alphabet, Meta, Microsoft and NVIDIA. Both Alphabet share classes count."),
        dict(label="Seven stocks", start=historical.period+"-01-01", end=december(historical.period),
             value=given, reference=historical.source, urls=historical.url, note=historical.caveat.split(". ")[0]+"."),
    ]
    extra_histories(root, frames, readme, paired)
    return frames, readme, paired, buyers


def extra_histories(root, frames, notes, paired):
    """Annual comparisons with genuine observations on both sides of each old match."""
    evidence = pd.read_csv(root / "boom_evidence.csv")
    markers = pd.read_csv(root / "boom_anchors.csv").set_index("marker_id")
    sources = pd.read_csv(root / "ai_inputs/ai_public_sources.csv").set_index("source")

    def annual(metric, unit, marker):
        rows = evidence.loc[evidence.metric == metric].sort_values("period")
        require(rows.period.str.fullmatch(r"\d{4}").all() and rows.unit.eq(unit).all()
                and rows.qualifier.eq("=").all() and rows.value.notna().all(), metric + " annual basis")
        out = []
        for r in rows.fillna("").itertuples():
            out.append(dict(end=december(r.period), observed=float(r.value),
                            reference=combine(r.source_id, r.related_id, marker),
                            urls=combine(r.url, r.related_url, markers.at[marker, "url"])))
        x = pd.DataFrame(out).set_index("end")
        require(x.index.is_unique and len(x) >= 3, metric + " annual rows")
        return x

    # Select documented historical years before looking at the series. China's
    # programme announcement was late in its calendar year. The following year
    # is both its first full year and the dated funding breakdown in the record.
    china = "CN_INFRA_budget"
    plan = pd.Timestamp(markers.at["CN_INFRA_plan", "period"])
    cn = int(markers.at[china, "period"][:4])
    require(cn == plan.year + 1, "First complete calendar year after stimulus")
    for name, key, profit, scale, unit in (
        ("RCA", "US_RADIO_price", "RCA profit before preferred distributions",
         "RCA gross income, all sources", "USD m"),
        ("China Railway", china, "China Railway Group attributable profit",
         "China Railway Group revenue", "CNY m"),
    ):
        f = annual(profit, unit, key).rename(columns={"observed": "reported_profit"})
        amounts = annual(scale, unit, key)
        # Both figures must come from the same annual source and accounting
        # period. A new report with different comparatives needs review.
        require(amounts[["reference", "urls"]].equals(f[["reference", "urls"]]),
                "Income statement sources or dates differ for " + name)
        f["reported_scale"] = amounts.observed
        f["profit_basis"], f["scale_basis"] = profit, scale
        f["match"] = december(markers.at[key, "period"][:4])
        f["profit_unit"], f["scale_unit"] = unit, unit
        frames[name] = f
    victor = markers.at["US_RADIO_deal", "period"]
    frames["RCA"].attrs["acquisition"] = victor
    rca_basis, = evidence.loc[evidence.metric.eq("RCA profit before preferred distributions"), "basis"].unique()
    china_basis, = evidence.loc[evidence.metric.eq("China Railway Group revenue"), "basis"].unique()
    years, transfer, _ = rca_basis.partition(" transfer to surplus.")
    require(transfer and "Subsequent net income or loss." in rca_basis, "RCA accounting basis changed")
    profit_rule = (f"Profit before preferred distributions uses transfers to surplus for {years}, "
                   "then reported net income or loss.")
    frames["RCA"].attrs["profit_rule"] = profit_rule
    frames["China Railway"].attrs["statement"] = china_basis
    notes["RCA"] = (f"Gross income from all sources. The Victor acquisition was approved in {victor}. "
                    f"{profit_rule}")
    notes["China Railway"] = (f"The contractor’s revenue and profit attributable to shareholders come from "
                              f"the {china_basis} {cn} was the first complete year "
                              f"after the stimulus announcement on {plan.date()}.")
    for name in ("NVIDIA", "Cisco", "RCA", "China Railway"):
        f = frames[name]
        if "reported_profit" not in f:
            f["reported_profit"], f["profit_unit"] = f.net_income, "USD m"
            f["reported_scale"], f["scale_unit"] = f.sales, "USD m"
            f["profit_basis"] = "GAAP net income"
            f["scale_basis"] = "Revenue" if name == "NVIDIA" else "Net sales"
        require(f.reported_scale.gt(0).all(), "Reported amount " + name)
        for measure in ("scale", "profit"):
            field = "reported_" + measure
            base = f.at[f.match.iloc[0], field]
            require(base > 0, name + " match " + measure)
            f[measure + "_index"] = 100 * f[field] / base

    # Valuation at the statement period end, separate from today's quoted
    # valuation. Share counts and earnings were reported after those dates.
    weights = pd.read_csv(root / "ai_inputs/ai_fund_weights.csv")
    shares = pd.read_csv(root / "ai_inputs/ai_share_counts.csv")
    ttm = pd.read_csv(root / "ai_ttm.csv")
    snapshots = weights.assign(per_share=weights.holding_usd / weights.held_shares)
    prices = snapshots.pivot(index="opening_date", columns="security", values="per_share").sort_index()
    require(set(prices.index) == set(ttm.end) == set(shares.period) and len(prices) == 2,
            "Need both reporting dates for price and share count")
    for firm in ai.FIRMS:
        # Fund fair value per share and unadjusted closes are rounded differently.
        observed = 100 * (prices[firm].iloc[-1] / prices[firm].iloc[0] - 1)
        market = ttm.loc[ttm.ticker.eq(firm), "ttm_price_pct"].dropna().item()
        near(observed, market, "Fund price change " + firm, .001)
    rows = []
    for day, marks in prices.iterrows():
        report = weights[weights.opening_date == day]
        fund = sources[sources.index.isin(["SPY", "SPY_END"]) & sources.period.eq(day)]
        require(len(fund) == 1 and report.filed.eq(fund.filing_date.item()).all(), day + " SPY date")
        units = shares.loc[shares.period.eq(day)].set_index("ticker")
        require(set(units.index) == set(ai.FIRMS) and units.index.is_unique
                and units.share_date.ge(day).all() and marks.gt(0).all(), "Share basis " + day)
        # Unlisted classes take their firm's Class A mark. Value separately
        # quoted Alphabet Class C at its own mark rather than double-counting.
        value = sum((r.common_m-r.class_c_m) * marks[k] + r.class_c_m * marks.GOOG
                    for k, r in units.iterrows())
        base = frames["Four buyers"].loc[day]
        require(base.net_income > 0, "Nonpositive earnings " + day)
        rows.append(dict(end=day, match=prices.index[-1], report_pe=value/base.net_income,
                         report_equity_usd_m=value, report_earnings_usd_m=base.net_income,
                         share_counts_first=units.share_date.min(), share_counts_last=units.share_date.max(),
                         fund_filed=fund.filing_date.item(), urls=combine(fund.url.item(), base.urls),
                         reference=combine(fund.index[0], "ai_share_counts.csv", "ai_ttm.csv")))
    frames["Buyer basket"] = pd.DataFrame(rows).set_index("end")
    notes["Buyer basket"] = ("Retrospective September value per share from SPY annual reports, "
                             "times later filing-cover share counts. Sum market values and divide by "
                             "combined trailing net income. Both inputs became public later.")
    f = annual("China Railway Group A share P/E", "x", china).rename(columns={"observed": "report_pe"})
    f["match"] = december(cn)
    frames["Railway A"] = f
    notes["Railway A"] = ("China Railway Group A shares. Published December P/E, without substitution "
                          "of the later IFRS earnings comparatives. Match is the first full programme year.")

    # Match spending markers from the historical register, independently of
    # the market-price dates. Observations use the original local GDP.
    f = frames["Annual Current US"].copy()
    f["share_gdp"] = f.processing
    f["reference"] = combine("BEA", BEA["TC2"], "GDPA")
    f["urls"] = combine(SUPPLEMENT["urls"][BEA["TC2"]+"_0"], SUPPLEMENT["urls"]["GDPA_0"])
    frames["US info tech"] = f
    notes["US info tech"] = ("US private domestic purchases of information processing equipment by all "
                             "industries. Includes communications equipment and non-AI spending.")
    for label, metric, marker, caveat in (
        ("UK rail", "Rail investment / GDP", "UK_RAIL_spend",
         "UK railway investment. Historical estimates cited by Campbell."),
        ("US power", "Electric light and power gross expenditure / GDP", "US_POWER_AUTO_issue",
         "US electric light and power gross expenditure. Match is the financing surge, after the equity break."),
        ("US telecom", "Communication equipment investment / GDP", "US_TELECOM_spend",
         "US private communications equipment purchases, a subset of the broader current category."),
        ("US oil & gas", "Petroleum and gas exploration, shafts and wells / GDP", "US_SHALE_spend",
         "US petroleum and gas exploration, shafts and wells including conventional production."),
    ):
        f = annual(metric, "%", marker).rename(columns={"observed": "share_gdp"})
        f["match"] = december(markers.at[marker, "period"])
        if label == "US telecom":
            # Resolve rounded boom table values to the underlying annual
            # BEA inputs already checked against every original observation.
            full = frames["Annual Telecom US"].communication.reindex(f.index)
            require(full.notna().all() and (f.share_gdp - full).abs().max() <= .00051,
                    "US communications GDP shares")
            f["share_gdp"] = full
        frames[label], notes[label] = f, caveat

    # Avoid confusing the contribution of a fixed initial portfolio with
    # actual benchmark concentration. This group has just two dated weights.
    require(set(weights.security) == set(ai.SECURITIES) - {"SPY"}, "Fund holdings cohort")
    selected = weights.groupby("opening_date").weight_pct.sum().sort_index()
    require(np.allclose(weights.weight_pct, 100*weights.holding_usd/weights.net_assets_usd,
                        atol=1e-9, rtol=1e-10), "Reported holdings and NAV")
    for label, date in (("opening_weight_pct", "start"), ("closing_weight_pct", "end")):
        paired[0][label] = selected.at[paired[0][date]]
    paired[0]["urls"] = combine(paired[0]["urls"], sources.at["SPY_END", "url"])
    paired[0]["reference"] += ". SPY and SPY_END report the same six holdings at both endpoints."
    paired[0]["note"] += (f" The five companies accounted for {selected.iloc[0]:.2f}% and "
                          f"{selected.iloc[-1]:.2f}% of reported SPY assets at the two endpoints.")


def native_curve(name, frame, metric, note):
    """Validate the chartbook event clock, then display the original native levels."""
    dates = frame.index.tolist()
    zero = dates.index(frame.match.iloc[0])
    months = [month_offset(d, dates[zero]) for d in dates]
    y = frame[metric].to_numpy(dtype=float)
    require(np.isfinite(y).all(), f"Invalid level {name} / {metric}")
    require(np.all(np.diff(months) == (3 if metric == "processing_q" else 12)), "Gap " + name)
    label = name.replace("Annual ", "").replace("Quarterly ", "")
    line = cb.curve(label, dates, y-y[zero], zero, x=months, note=note)
    line["y"] = [float(f"{v:.12g}") for v in y]
    line["dates"] = dates
    return line


def observations(frames, notes):
    pages, records = [], []
    urls = SUPPLEMENT["urls"]
    vintages = SUPPLEMENT["vintages"]
    buyers = ["Four buyers", "SBC", "BellSouth", "EOG"]
    challenger = ["Four buyers", "Level 3"]
    suppliers = ["NVIDIA", "Cisco"]
    annual, quarterly = ([freq+" Current US", freq+" Telecom US"] for freq in ("Annual", "Quarterly"))
    source_codes = {
        "processing_q": QUARTER, "processing": (BEA["TC2"], "GDPA"),
        "communication": (BEA["TC1"], "GDPA"),
        "processing_quantity_index": (ANNUAL_REAL[1],), "communication_quantity_index": (ANNUAL_REAL[0],),
        "sales_real": ("GDPDEF",), "cash_capex_real": ("GDPDEF",),
    }
    wide = {"profit_index", "sales_real", "cash_capex_real", "scale_index", "processing_quantity_index",
            "communication_quantity_index"}

    def center(name, measure):
        frame = frames[name]
        return frame.at[frame.match.iloc[0], measure]

    def row_at(group, var, decimals=1):
        return " · ".join(f"{name} {center(name, var):.{decimals}f}%" for name in group)

    def add(key, title, metric, group, unit, sub, foot, category):
        clock = "Months from period end" if group != quarterly else "Months from matched quarter-end"
        visible = [frames[name].iloc[1:] if name == "Cisco" and metric in ("burden", "intensity")
                   else frames[name] for name in group]
        lines = [native_curve(name, frame, metric, notes[name]) for name, frame in zip(group, visible)]
        frequency = "Quarterly" if group == quarterly else "Annual"
        detail = (("Four buyers = Amazon, Alphabet, Meta and Microsoft. " if group[0] == "Four buyers" else "")
                  + frequency + " observations. Lines connect reported periods. "
                  "Tap a historical series to see its accounting basis.")
        page = cb.page(key, title, sub, unit, lines[0], lines[1:], clock=clock, foot=foot,
                       description=detail, category=category)
        pages.append(page)
        for idx, (label, line, frame) in enumerate(zip(group, lines, visible)):
            codes = source_codes.get(metric, ())
            for t, (d, r) in enumerate(frame.iterrows()):
                fields = {k: r[k] for k in MONEY if k in r}
                if metric in ("profit_index", "scale_index"):
                    fields.update({k: r[k] for k in ("reported_profit", "profit_unit", "profit_basis",
                                                      "reported_scale", "scale_unit", "scale_basis")})
                if metric == "report_pe":
                    fields.update({k: r[k] for k in ("report_equity_usd_m", "report_earnings_usd_m",
                                  "share_counts_first", "share_counts_last", "fund_filed") if k in r})
                if "deflator" in r and metric.endswith("_real"):
                    fields["gdpdef_four_quarter_mean"] = r.deflator
                if metric.startswith(("processing", "communication")):
                    if metric.endswith("_index"):
                        fields["bea_quantity_index"] = r[metric.removesuffix("_index")]
                    else:
                        fields["investment_usd_bn"] = r[metric.split("_")[0]+"_bn"]
                        fields["gdp_usd_bn"] = r.gdp_bn
                records.append(dict(chart=key, title=title, entity=line["label"],
                    role="current" if not idx else "historical", date=d, match_date=r.match,
                    months_from_match=line["x"][t], series_first=line["start"], series_through=line["through"],
                    frequency=frequency, measure=metric, unit="match = 100" if metric in wide else "x" if metric == "report_pe" else "%",
                    chart_unit=unit, value=r[metric], nominal_issuer_unit="USD m" if "sales" in r else "",
                    **fields, reference=combine(r.reference, *codes),
                    vintage=" ".join(f"{code} {vintages[code]}" for code in codes),
                    urls=combine(r.get("urls", ""), *(urls[code+"_0"] for code in codes)),
                    note=notes[label], figure="capex_facts.html#"+key, png="capex_charts/"+key+".png"))

    inc = "Buyers and incumbents"
    add("burden", "Capex as a share of operating cash", "burden", buyers, "Capex / operating cash, %",
        "At the match, " + row_at(buyers, "burden") + ".",
        "Annual cash spending. Above 100%, operating cash fell short of purchases. EOG cut spending "
        "after the match, but its operating cash fell even faster over the first year.", inc)
    add("intensity", "Capex relative to sales", "intensity", buyers, "Capex / sales, %",
        "At the match, " + row_at(buyers, "intensity") + ".",
        "The four firms’ worldwide PP&E purchases include businesses outside AI. EOG includes oil, gas "
        "and other property additions. The carriers’ wireless perimeter changed.", inc)
    add("residual", "Who had cash left after capex?", "residual", buyers, "Cash left / sales, %",
        "At the match, " + row_at(buyers, "residual") + ".",
        "Annual operating cash less cash capex, divided by sales. Acquisition outlays, lease payments "
        "in financing activities and dividends are outside this comparison.", inc)
    add("borrowing", "How much did they borrow?", "borrow", buyers, "Net borrowing / sales, %",
        "At the match, " + row_at(buyers, "borrow", 2) + ".",
        "New borrowings less debt repayments. Negative values mean net repayment. These company cash flows "
        "cannot identify the uses of each dollar raised.", inc)
    add("investment", "Real spending across cycles", "cash_capex_real", buyers+["Level 3"], "Real capex • match = 100",
        "At a given month before zero, a lower value means spending rose faster into the match.",
        "The US GDP deflator adjusts broad purchasing power. It cannot measure the number of servers, "
        "wells or miles of fibre built. Each issuer has its own base.", inc)
    add("revenue", "Did sales keep up?", "sales_real", buyers, "Real sales • match = 100",
        "Annual revenue in constant US dollars, using the same deflator and reporting dates as capex.",
        "EOG’s sales reflect oil prices and derivative marks. Cingular changed the reporting perimeter "
        "for the two US carriers. The four buyers have global operations.", inc)
    add("earnings", "Earnings at the same stage", "earnings", buyers, "Net income / sales, %",
        "At the match, " + row_at(buyers, "earnings") + ".",
        "Annual consolidated net income includes investment marks and impairments. EOG’s first "
        "post-match loss included major property write-downs.", inc)
    l3 = "Buyers and Level 3"
    add("fibre", "How far beyond revenue?", "intensity", challenger, "Capex / sales, %",
        "At the match, " + row_at(challenger, "intensity") + ". Consolidated Level 3 sales included coal.",
        f"Level 3’s last annual capex figure of USD {frames['Level 3'].cash_capex.iloc[-1]:,.0f}m precedes "
        f"a separate USD {SUPPLEMENT['l3_release']:,}m release of capital accruals. Acquisitions also changed its mix.", l3)
    add("coverage", "Cash available per dollar spent", "cover", challenger, "Operating cash / capex, %",
        "At the match, " + row_at(challenger, "cover") + ". Coverage above 100% met cash purchases.",
        "Level 3’s continuing operations consumed cash in the final year. Spending stays in the denominator "
        "so the negative sign flags an operating deficit.", l3)
    add("fibre_debt", "External funding in the build-out", "borrow", challenger, "Net borrowing / sales, %",
        "At the match, " + row_at(challenger, "borrow") + ".",
        "Level 3’s long-term debt cash flows include repurchases. It also raised equity. Debt alone "
        "understates its external financing.", l3)
    supply = "Suppliers"
    issuers = suppliers + ["RCA", "China Railway"]
    add("supplier_sales", "Revenue and RCA gross income", "scale_index", issuers,
        "Nominal amount • match = 100", "Annual amounts in each issuer’s currency, rebased at its own period end.",
        f"RCA reported gross income from all sources. The Victor deal was approved in "
        f"{frames['RCA'].attrs['acquisition']}. China Railway uses IFRS revenue. NVIDIA and Cisco report US GAAP.", supply)
    add("supplier_spend", "What suppliers spent themselves", "intensity", suppliers, "Capex / sales, %",
        "At the match, " + row_at(suppliers, "intensity") + ".",
        "NVIDIA combines PP&E and intangible purchases. Its foundries invest separately. Cisco reports "
        "PP&E and acquired previously leased property in its last year here.", supply)
    add("supplier_cash", "Supplier cash reinvestment", "burden", suppliers, "Capex / operating cash, %",
        "At the match, " + row_at(suppliers, "burden") + ".",
        "NVIDIA reports purchases of PP&E and intangibles together. Cisco’s cash spending includes "
        "formerly leased land and buildings in its last year here.", supply)
    add("supplier_profit", "Supplier earnings margins", "earnings", suppliers, "Net income / sales, %",
        "At the match, " + row_at(suppliers, "earnings") + ".",
        "Annual GAAP net income. An excess inventory charge contributed to Cisco’s first post-match loss. "
        "NVIDIA’s income includes non-operating gains.", supply)
    us = "US equipment investment"
    add("us_quarter", "The US investment share", "processing_q", quarterly, "Purchases / nominal GDP, %",
        f"Information processing equipment reached {center(quarterly[0], 'processing_q'):.3f}% of US GDP "
        f"against {center(quarterly[1], 'processing_q'):.3f}% in the carrier match quarter.",
        "BEA private domestic purchases and GDP, both at seasonally adjusted annual rates. "
        "All US industries. This wider category includes communications equipment.", us)
    add("us_it", "Information processing equipment", "processing", annual, "Purchases / nominal GDP, %",
        "The annual US equipment share includes computers, peripherals and communications gear.",
        "BEA complete calendar years. The quarterly chart reaches a later date. Domestic equipment "
        "purchases span all industries and exclude expenditure abroad.", us)
    add("us_network", "Communications equipment", "communication", annual, "Purchases / nominal GDP, %",
        "This narrower US category sits inside information processing equipment.",
        "Annual BEA figures in current dollars. The numerator covers private domestic investment "
        "across industries. Adding the two categories would count communications twice.", us)
    for metric, label, title in (("processing", "Information processing equipment", "Real equipment volumes"),
                                 ("communication", "Communications equipment", "Real communications volumes")):
        add("volume_"+metric, title, metric+"_quantity_index", annual, "Quantity • match = 100",
            label + " in the US. Each annual series is rebased at its own match.",
            "BEA chain-type quantity indexes incorporate category-specific prices and quality adjustments. "
            "They measure domestic investment volume across all industries.", us)
    add("debt_capex", "Borrowing relative to purchases", "debt_capex", buyers + ["Level 3"],
        "Net borrowing / capex, %", "Debt raised less repayments compared with each company’s cash investment.",
        "Cash is fungible. Borrowing may fund other uses. Negative readings show net repayments. "
        "Level 3 also issued equity. Cash purchases exclude new noncash leases.", "Corporate funding")
    add("supplier_income", "Profits through the build-out", "profit_index",
        issuers, "Reported profit • match = 100",
        "Nominal earnings relative to each firm’s match. A crossing below zero marks an annual loss.",
        "RCA uses period profit before preferred distributions. China Railway uses attributable profit. "
        "US suppliers use net income. Accounting and ownership claims differ.", supply)
    add("report_pe", "Earnings multiples at period end", "report_pe", ["Buyer basket", "Railway A"],
        "Equity value / earnings, ×", "Four buyers in September against China Railway A shares in December.",
        "The buyers use SPY marks and later share counts and profits. Railway uses reported year-end P/E. "
        "Different industries and accounting. Both series are retrospective.", "Valuation")
    add("sector_gdp", "Capital spending across sectors", "share_gdp",
        ["US info tech", "UK rail", "US power", "US telecom", "US oil & gas"],
        "Reported investment / domestic GDP, %", "Annual spending markers. US power aligns on its financing surge.",
        "The current category is US information processing equipment, including telecom. Coverage differs by "
        "country and industry. Each denominator is local GDP.", "Domestic investment")
    return pages, records


def leadership(paired, folder, records):
    """Separate two annual snapshots from paths. There is no post-event series."""
    from figures import section, line, txt, init, plt, INK, CALM, MUTE, Rectangle
    init()
    key = "leadership"
    title = "Share of the market’s return"
    subtitle = "Two observed annual contributions. The groups and the index calculations differ."
    foot = ("The current five firms were selected by business role. The historical manager reported "
            "seven large contributors after the year ended. No matched follow-through is available.")
    image = folder / (key+".png")
    f = plt.figure(figsize=(6.6, 9.6))
    section(f, "EQUITY LEADERSHIP", "Two annual snapshots", .962)
    txt(f, .055, .91, title, 20, INK, "bold")
    txt(f, .055, .852, "Contribution to benchmark total return during each period.\n"
        "The groups differ in size and selection.", 11, CALM, linespacing=1.45)
    line(f, .803)
    labels = ["Four buyers plus NVIDIA", "Seven reported S&P 500 stocks"]
    lines = []
    for i, (row, label) in enumerate(zip(paired, labels)):
        a, b, value = row["start"], row["end"], row["value"]
        role = "historical" if i else "current"
        y = .755-i*.23
        txt(f, .055, y, label, 13.5, INK, "bold")
        txt(f, .945, y, f"{value:.1f}%", 16, cb.COLORS[i], "bold", "right")
        txt(f, .055, y-.041, cb.readable(a)+" – "+cb.readable(b), 11, CALM)
        txt(f, .945, y-.041, "S&P 500" if i else "SPY estimate", 10.7, CALM, align="right")
        for fraction, color in [(1., MUTE), (value/100, cb.COLORS[i])]:
            f.add_artist(Rectangle((.055, y-.11), fraction*.89, .04, facecolor=color,
                                   transform=f.transFigure))
        text = (f"{row['numerator_pp']:.2f} pp of a {row['index_return_pct']:.2f}% fund return. Opening weights."
                if not i else "Annual report attribution. Group selected after year-end.")
        txt(f, .055, y-.145, text, 10.7, CALM)
        records.append(dict(chart=key, title=title, entity=row["label"], role=role, date=b,
                            match_date=b, months_from_match=0, series_first=a, series_through=b,
                            frequency="Annual snapshot", measure="benchmark_return_contribution",
                            unit="%", chart_unit="% of benchmark total return", value=value,
                            opening_weight_pct=row.get("opening_weight_pct"),
                            closing_weight_pct=row.get("closing_weight_pct"),
                            contribution_pp=row.get("numerator_pp"), index_return_pct=row.get("index_return_pct"),
                            reference=row["reference"], urls=row["urls"], note=row["note"],
                            figure="capex_facts.html#"+key, png="capex_charts/"+key+".png"))
        lines.append(dict(label=label, start=a, end=b, through=b, zero=0,
                          x=[0], y=[float(value)], dates=[b], note=row["note"], caption=text))
    line(f, .326)
    txt(f, .055, .28, "What differs", 13, INK, "bold")
    txt(f, .055, .19, "Amazon, Microsoft, Alphabet, Meta and NVIDIA together\n"
        f"weighed {paired[0]['opening_weight_pct']:.2f}% of SPY at the start and "
        f"{paired[0]['closing_weight_pct']:.2f}% at the end. Both\n"
        "Alphabet share classes count. The attribution holds initial\n"
        "weights fixed. The older report covers a different group.", 10.8, CALM, linespacing=1.53)
    line(f, .089)
    txt(f, .055, .048, "No paired subsequent periods. Each grey bar totals 100%.", 10.55, INK, "bold")
    f.savefig(image, dpi=150, metadata={"Software": "C04 · Matplotlib"})
    plt.close(f)
    return dict(key=key, title=title, category="Equity leadership", subtitle=subtitle,
                clock="Annual snapshots", unit="% of benchmark total return", foot=foot, lines=lines,
                description=foot, snapshot=True)


# Only this issue-specific book adds the native observation table and switches
# to a single paired image for leadership. No changes to shared templates.
BOOK_ROWS = r"""
function facts(){
 const snap=Boolean(preview.snapshot), box=$('stats');
 for(const el of [$('vis'),$('xlab'),$('legend'),$('unit').parentElement,$('desc'),$('help')])el.hidden=snap;
 box.replaceChildren();
 if(snap){
   preview.lines.forEach((l,i)=>{
      const head=make('div',undefined,'pairHead'), value=make('strong',l.y[0].toFixed(1)+'%');
      value.style.color=colors[i]; head.append(make('span',l.label),value);
      const bar=make('div',undefined,'pairBar'),portion=make('div');
      portion.style.background=colors[i];portion.style.width=l.y[0]+'%';bar.append(portion);
      box.append(head,make('p',date(l.start)+' – '+date(l.end)),bar,make('p',l.caption),make('p',l.note))
   });
   return
 }
 const table=make('table'),header=make('tr');
 header.append(make('th','Month'));
 for(const [i,line] of preview.lines.entries()){
   const th=make('th',line.label);th.style.color=colors[i];header.append(th)
 }
 table.append(header);
 const offsets=[...new Set(preview.lines.flatMap(l=>l.x))].sort((a,b)=>a-b);
 for(const x of offsets){
   const tr=make('tr');tr.append(make('td',x===0?'Match':(x>0?'+':'')+x));
   if(x===0){tr.style.background='#eaf4f3';tr.style.fontWeight='700'}
   for(const l of preview.lines){
      const i=l.x.indexOf(x),cell=make('td',i<0?'—':l.y[i].toFixed(preview.precision));
      if(i>=0)cell.title=date(l.dates[i]);
      tr.append(cell)
   }
   table.append(tr)
 }
 box.append(table);
 const dates=make('details');
 dates.append(make('summary','Exact dates and values for each series'));
 preview.lines.forEach((l,i)=>{
    const h=make('p',l.label);h.style.color=colors[i];h.style.fontWeight='bold';dates.append(h);
    const t=make('table');t.setAttribute('aria-label',l.label);
    l.x.forEach((m,j)=>{
       const tr=make('tr');
       tr.append(make('td',date(l.dates[j])),make('td',(m>0?'+':'')+m+' mo'),
          make('td',l.y[j].toFixed(preview.precision)));
       if(m===0){tr.style.background='#eaf4f3';tr.style.fontWeight='700'}
       t.append(tr)
    });dates.append(t)
 });
 box.append(dates);legend();plot()
}
"""


def offline_book(path, pages):
    for p in pages:
        p["precision"] = 3 if p["unit"] == "Purchases / nominal GDP, %" else 2
    cb.save_book(path, "Investment cycles • spending and finance", pages=pages)
    doc = path.read_text()
    require("function stats(){" in doc and "legend();stats();plot()" in doc, "Review chart template changes")
    doc = doc[:doc.index("function stats(){")] + BOOK_ROWS + doc[doc.index("function show(){"):]
    doc = doc.replace("<p>Tap a dated", '<p id="help">Tap a dated')
    doc = doc.replace("function plot(){", "function plot(){if(preview?.snapshot)return;")
    doc = doc.replace("legend();stats();plot()", "facts()")
    doc = doc.replace("p.key+' · '+p.title+' · '+p.subtitle", "p.title")
    doc = doc.replace("</style>", """
    .pairHead{display:flex;font-size:16px;gap:10px;justify-content:space-between;align-items:center;
      padding-top:14px;font-weight:690;margin-top:14px;border-top:1px solid #d5e2e9}
    .pairHead strong{font-size:22px}.pairBar{height:24px;background:#dce4e7;margin:12px 0}
    .pairBar div{height:100%}
    tr:last-child{font-weight:normal;background:white}
    th{vertical-align:bottom}#stats{overflow-x:auto}
    summary{font-weight:600;color:#00674f;margin:12px 0 3px;cursor:pointer}
    @media(max-width:475px){table{font-size:11.5px}th{font-size:10.5px}}
    @media(max-width:365px){table{font-size:10px}th{font-size:9px}}
    </style>""")
    path.write_text(doc)


def calc(root):
    frames, notes, paired, buyers = data(root)
    pages, records = observations(frames, notes)
    directory = root / "capex_charts"
    directory.mkdir(exist_ok=True)
    for page in pages:
        cb.png(page, directory / (page["key"]+".png"))
    pages.append(leadership(paired, directory, records))
    offline_book(root / "capex_facts.html", pages)
    table = pd.DataFrame(records)
    require(not table.duplicated(["chart", "entity", "date"]).any(), "Repeated chart observations")
    require(table.value.notna().all() and table.urls.str.startswith("https://").all(), "Value or source gap")
    table.to_csv(root / "capex_facts.csv", index=False, float_format="%.12g")
    return frames, buyers, pages, paired


def change_share(frames, name):
    frame = frames[name]
    z = frame.index.get_loc(frame.match.iloc[0])
    return frame.processing_q.iloc[z] - frame.processing_q.iloc[z-4]


def narrative(frames, buyers, pages, paired):
    def period(name, offset=0):
        f = frames[name]
        return f.iloc[f.index.get_loc(f.match.iloc[0])+offset]

    def change(name, field, end=0, start=-1):
        return 100*(period(name, end)[field]/period(name, start)[field]-1)

    def pair(name, field):
        return " → ".join(f"{period(name, i)[field]:.1f}%" for i in (-1, 0))

    def figure(key):
        title = next(page["title"] for page in pages if page["key"] == key)
        return f"![{title}](capex_charts/{key}.png)"

    def signed(x):
        return f"{x:+.1f}".replace("-", "−")

    group, sbc, level, eog = (period(l) for l in ("Four buyers", "SBC", "Level 3", "EOG"))
    now = group.match
    annual = period("Annual Current US")
    actual = period("Quarterly Current US")
    old = period("Quarterly Telecom US")
    then = period("Quarterly Telecom US", 8)
    revised = SUPPLEMENT["sbc_revised"]
    prior = period("Four buyers", -2)
    rows = [
        "# The cost of the build-out",
        "",
        f"**SBC in {sbc.match[:4]} comes closest on cash pressure. The four buyers expanded much faster.** "
        f"Capex rose from {period('Four buyers', -1).burden:.1f}% to {group.burden:.1f}% of operating cash "
        f"at Amazon, Alphabet, Meta and Microsoft combined. SBC moved from {period('SBC', -1).burden:.1f}% "
        f"to {sbc.burden:.1f}%. In the two years before each match, inflation-adjusted spending rose "
        f"{change('Four buyers','cash_capex_real',0,-2):.0f}% at the four firms and "
        f"{change('SBC','cash_capex_real',0,-2):.0f}% at SBC.",
        "",
        f"In the last year the four firms grew operating cash {change('Four buyers','operating_cash'):.1f}% "
        f"and purchases {change('Four buyers','cash_capex'):.1f}%. SBC’s operating cash fell "
        f"{abs(change('SBC','operating_cash')):.1f}% as purchases rose {change('SBC','cash_capex'):.1f}%.",
        "",
        "[Download the offline charts](capex_facts.html) · [Values, dates and public sources](capex_facts.csv) · "
        "[Current filings](ai_spend.md) · [Historical evidence](boom_evidence.csv)",
        "",
        f"Zero aligns period ends. For the four buyers it is the trailing year ending **{now}**. "
        "Each start label marks the first observed period end. The shaded area shows later historical periods. "
        "Filing dates come later. [Market milestones](boom_paths.md) have separate dates.",
        "",
        figure("burden"),
        "",
        "| Buyer at match | Capex / operating cash, prior → match | Real capex YoY | Real sales YoY | Net borrowing / sales |",
        "|---|---:|---:|---:|---:|",
    ]
    for name in ("Four buyers", "SBC", "BellSouth", "EOG", "Level 3"):
        current = period(name)
        rows.append(f"| {name} · {current.match} | {pair(name, 'burden')} | "
                    f"{signed(change(name,'cash_capex_real'))}% | {signed(change(name,'sales_real'))}% | "
                    f"{current.borrow:.2f}% |")
    rows.extend([
        "",
        f"After one year, SBC’s ratio fell to {period('SBC',1).burden:.1f}%. EOG began near the same point "
        f"at {eog.burden:.1f}% but reached {period('EOG',1).burden:.1f}%. Oil and gas exposure mattered. "
        f"EOG cut additions {abs(change('EOG','cash_capex',1,0)):.1f}% while operating cash fell "
        f"{abs(change('EOG','operating_cash',1,0)):.1f}%. Level 3 already spent "
        f"{level.intensity:.1f}% of sales at the match. Its last year shows a cash deficit, so "
        "[cash divided by spending](capex_charts/coverage.png) keeps the denominator positive.",
        "",
        figure("investment"),
        "",
        "## Which buyers consumed the cash?",
        "",
        "The first three columns show cash purchases as a share of operating cash. "
        "The last two show the latest trailing year, in USD billions.",
        "",
        "| Company | " + " | ".join(frames["Four buyers"].index) + " | Cash left¹ | Net debt raised² |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for ticker in (*ai.FIRMS, "FOUR"):
        f = buyers[buyers.ticker == ticker].sort_values("end")
        b = f.iloc[-1]
        shares = " | ".join(f"{v:.1f}%" for v in 100*f.cash_capex/f.operating_cash)
        rows.append(f"| {'Combined' if ticker == 'FOUR' else ticker} | {shares} | "
                    f"{signed((b.operating_cash-b.cash_capex)/1000)} | {signed(b.net_borrowing/1000)} |")
    rows.extend([
        "",
        "¹ Operating cash less worldwide cash purchases. Includes non-AI projects and excludes noncash lease additions. "
        "The combined surplus masks Amazon’s deficit.",
        "",
        "² Borrowing proceeds less repayments. Includes short-term debt where disclosed and Amazon’s combined short-term "
        "debt and other line. The filings do not allocate debt issuance to AI.",
        "",
        figure("borrowing"),
        "",
        f"**How large were debt flows beside investment?** Net borrowing equalled "
        f"{period('Four buyers',-1).debt_capex:.1f}% of the buyers’ cash capex a year earlier and "
        f"{group.debt_capex:.1f}% at the match. SBC reached {sbc.debt_capex:.1f}% and "
        f"BellSouth {period('BellSouth').debt_capex:.1f}% at their matches. Borrowing and "
        "spending sit on the same cash flow statements. The filings do not trace proceeds to projects.",
        "",
        figure("debt_capex"),
        "",
        "## The US domestic comparison",
        "",
        f"US private investment in information processing equipment reached **{actual.processing_q:.3f}%** of GDP "
        f"in the quarter ending {actual.match}. The share rose {change_share(frames, 'Quarterly Current US'):.2f} "
        f"percentage points over the year. At {old.match} the share was **{old.processing_q:.3f}%**, up "
        f"{change_share(frames, 'Quarterly Telecom US'):.2f} points over the year. It fell to "
        f"{then.processing_q:.3f}% by {then.name}. These annualised purchases span US industries. "
        "Global company purchases and US construction spending measure different activity.",
        "",
        figure("us_quarter"),
        "",
        f"The detailed annual comparisons end {annual.match}. Within the broader category, communications gear "
        f"accounted for {annual.communication:.2f}% of US GDP, against "
        f"{period('Annual Telecom US').communication:.2f}% in the telecom match year. "
        "BEA quantity indexes capture changes in prices and quality.",
        "",
        "### Domestic scale in earlier investment waves",
        "",
        f"The current US information processing category reached {period('US info tech').share_gdp:.2f}% "
        f"of GDP in {period('US info tech').match[:4]}. British railway investment reached "
        f"{period('UK rail').share_gdp:.1f}% of UK GDP in {period('UK rail').match[:4]}. The "
        "[historical register](boom_anchors.csv) supplies the spending dates for railways, US communications "
        "equipment and US upstream structures. Electric power uses the documented financing surge in "
        f"{period('US power').match[:4]}. The numerator changes by sector, so compare scale and timing only. "
        "The current US total includes investment outside AI.",
        "",
        figure("sector_gdp"),
        "",
        "## Suppliers and equity leadership",
        "",
        f"NVIDIA’s purchases were {period('NVIDIA').intensity:.1f}% of sales over the year to {period('NVIDIA').match}. "
        f"Cisco reported {period('Cisco').intensity:.1f}% at {period('Cisco').match} and "
        f"{period('Cisco',2).intensity:.1f}% two years later. NVIDIA includes intangibles and excludes investment "
        "by its foundry partners. Cisco acquired previously leased buildings and land in the final year.",
        "",
        figure("supplier_spend"),
        "",
        "### Did profit keep pace with sales?",
        "",
        "In the next reported year all three historical firms showed higher sales or gross income. "
        "Only China Railway also showed higher profit. Bold dates mark the comparison years. "
        "The charts set each issuer’s nominal amount to 100 in that year. A negative profit index marks a loss.",
        "",
        "| Issuer | Year ended | Revenue or gross income YoY | Profit YoY |",
        "|---|---|---:|---:|",
    ])
    for name in ("NVIDIA", "Cisco", "RCA", "China Railway"):
        for i in ((0,) if name == "NVIDIA" else (0, 1)):
            end = period(name, i).name
            stamp = end if i else f"**{end}**"
            rows.append(f"| {name} | {stamp} | {signed(change(name,'reported_scale',i,i-1))}% | "
                        f"{signed(change(name,'reported_profit',i,i-1))}% |")
    rows.extend([
        "",
        f"- **Equipment suppliers.** NVIDIA and Cisco report US GAAP net income. Cisco’s series here start "
        f"at {frames['Cisco'].index[0]} for earnings and {frames['Cisco'].cash_capex.first_valid_index()} for cash flows. "
        f"An inventory charge contributed to the loss in the year to {period('Cisco',1).name}.",
        f"- **RCA.** Zero marks the year its shares accelerated. RCA reported gross income from all sources. "
        f"The Victor acquisition, approved in {frames['RCA'].attrs['acquisition']}, changed the group. "
        f"{frames['RCA'].attrs['profit_rule']}",
        f"- **China Railway.** Zero marks the first full year after the stimulus announcement. "
        f"Revenue and profit attributable to shareholders come from the contractor’s "
        f"{frames['China Railway'].attrs['statement']} By {period('China Railway',2).name} profit was "
        f"{abs(change('China Railway','reported_profit',2,0)):.1f}% below the match.",
        "",
        figure("supplier_sales"),
        "",
        figure("supplier_income"),
        "",
        "### Valuation at period end",
        "",
        f"The four buyers’ combined equity value grew {change('Buyer basket','report_equity_usd_m'):.1f}% "
        f"over the year to {period('Buyer basket').match}. Reported net income grew "
        f"{change('Buyer basket','report_earnings_usd_m'):.1f}%. The implied multiple fell from "
        f"{period('Buyer basket',-1).report_pe:.2f}× to {period('Buyer basket').report_pe:.2f}×. "
        f"China Railway’s reported A-share multiple moved from {period('Railway A',-1).report_pe:.2f}× to "
        f"{period('Railway A').report_pe:.2f}× in its first full stimulus year, then to "
        f"{period('Railway A',1).report_pe:.2f}× a year later. The chart compares how reported multiples "
        "changed across firms with different businesses and accounting.",
        "",
        "**Both series are retrospective.** SPY’s September holding values divided by shares held give "
        "the price marks. Apply the subsequent filing-cover share counts, value Alphabet Class C separately, "
        "then divide combined equity by trailing group net income. The earnings and counts became public "
        "after the period end. See [current filings](ai_spend.md) for non-operating gains and the later "
        "market date. China Railway’s issuer-reported P/E stays separate from its later IFRS earnings history. "
        "Annual high-price multiples from other booms use a different price basis.",
        "",
        figure("report_pe"),
        "",
        "### Leadership and participation",
        "",
        f"The four buyers and NVIDIA accounted for {paired[0]['opening_weight_pct']:.2f}% of SPY net assets at "
        f"{paired[0]['start']} and {paired[0]['closing_weight_pct']:.2f}% at {paired[0]['end']}, "
        "counting both Alphabet share classes. These are reported holdings weights.",
        "",
        f"The buyers and NVIDIA contributed an estimated {paired[0]['value']:.1f}% of SPY’s total return over the "
        f"year ending {paired[0]['end']}. The manager’s {paired[1]['end'][:4]} figure of "
        f"{paired[1]['value']:.1f}% covers seven stocks selected after the year. "
        "The [historical participation table](concentration.md) has sector weights, contributions "
        "and breadth for other episodes. None provides a continuous series on the same five-company basis.",
        "",
        figure("leadership"),
        "",
        "## All comparisons",
        "",
        "| Group | Chart | Period ends at zero, current vs historical |",
        "|---|---|---|",
    ])
    for p in pages:
        lines = p["lines"]
        earlier = ", ".join(dict.fromkeys(l["end"] for l in lines[1:]))
        label = f"{lines[0]['end']} vs {earlier}"
        rows.append(f"| {p['category']} | [{p['title']}](capex_charts/{p['key']}.png) | {label} |")
    rows.extend([
        "",
        "## Calculation notes",
        "",
        f"- **Buyer years.** The TTM bridge adds current year-to-date flows to the previous fiscal year and deducts "
        f"the prior comparator. Microsoft’s fiscal year ends in June. The earliest period, ending {prior.name}, "
        "uses the older comparative columns of the same annual filings plus additional quarterly statements. "
        "All four overlapping year-to-date statements reconcile. Meta’s earlier filing labels purchases net.",
        f"- **Reporting changes.** SBC’s later filing restated {sbc.match[:4]} operating cash from "
        f"USD {sbc.operating_cash:,.0f}m to USD {revised[1]:,}m. The original {sbc.burden:.2f}% "
        f"would be {100*revised[2]/revised[1]:.2f}% on the later basis. The charts keep the original match. "
        "Cingular changed both carrier groups’ wireless consolidation. Level 3 combines continuing operating cash "
        "with consolidated revenue, including coal. EOG excludes a separate working-capital adjustment.",
        "- **Real amounts.** Company figures use the mean of the four quarterly US GDP implicit price deflators "
        "for each reporting year. This adjusts purchasing power only. The domestic quantity panels instead use "
        "BEA chain-type indexes for each equipment category. Both real comparisons set each matched value to 100.",
        "- **Timing.** Annual dates identify fiscal or calendar endpoints. A year without a finer source "
        "date is labelled December 31. Supplier years can span 52 or 53 weeks. "
        "Monthly offsets count differences in calendar months. Historical reports and revised national accounts "
        "describe the period with hindsight. There is no estimated path between observations.",
        "- **Scope.** US railroad shares of national investment use multi-year windows. Japan’s dated "
        "business-investment estimates are sparse. Neither series supports an annual path into and beyond a "
        "match. [Sector evidence](history_notes.md) and [market overlays](boom_paths.md) give the available context.",
        "- **Reproduction.** [Python](../code/capex_charts.py) reads the local phase 4 inputs, including "
        "[the annual comparison](capex_comparison.csv), [equity attribution](ai_equity_contribution.csv) "
        "and [the historical concentration source](concentration.csv). Supplemental SEC and BEA figures come "
        "from public tables in the Exa text index. The module includes extracted facts, exact URLs, archive hashes "
        "and the extraction routine. The statement and release dates are fixed until those inputs are refreshed.",
        "",
    ])
    return "\n".join(rows)


def phase_directory(output):
    output = Path(output)
    return output if (output / "ai_ttm.csv").exists() else output / "phase4"


def build(output: Path):
    root = phase_directory(output)
    frames, buyers, pages, paired = calc(root)
    (root / "capex_charts.md").write_text(narrative(frames, buyers, pages, paired), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE)
    parser.add_argument("--verify-raw", type=Path, help="Re-extract and verify supplemental statement receipts")
    args = parser.parse_args()
    if args.verify_raw:
        base = phase_directory(args.output)
        require(extract(args.verify_raw, base) == SUPPLEMENT, "Supplemental receipts changed")
    build(args.output)
