"""Match spending mechanisms, with dates and denominators, using the Phase 4 receipts.

Run after ai_spend.py, concentration.py and boom_evidence.py. No price path or
forecast outcome is used to choose the historical stage.
"""
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path
from statistics import mean

DEFAULT = Path(__file__).resolve().parents[1] / "phase4"
BUYERS = ("AMZN", "GOOGL", "META", "MSFT")


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def one(rows, **conditions):
    matches = [r for r in rows if all(r[k] == v for k, v in conditions.items())]
    if len(matches) != 1:
        raise ValueError(f"{conditions} produced {len(matches)} observations")
    return matches[0]


def growth(old, new):
    return 100 * (new / old - 1)


def contribution(rows, start, end):
    span = [r for r in rows if (r["opening_date"], r["end"]) == (start, end)]
    if sorted(r["security"] for r in span) != sorted((*BUYERS, "GOOG", "NVDA")):
        raise ValueError("Need each buyer quote including GOOG, plus NVDA, exactly once")
    fund, = {float(r["fund_total_return_pct"]) for r in span}
    buyer = sum(float(r["contribution_pp"]) for r in span if r["security"] != "NVDA")
    supplier = float(one(span, security="NVDA")["contribution_pp"])
    return buyer, supplier, fund, 100 * (buyer + supplier) / fund


def current(out):
    ttm = read(out / "ai_ttm.csv")
    dates = sorted(r["end"] for r in ttm if r["ticker"] == "FOUR")
    prior, end = dates
    quartet = {d: one(ttm, ticker="FOUR", end=d) for d in dates}
    old, new = quartet[prior], quartet[end]
    companies = {t: one(ttm, ticker=t, end=end) for t in BUYERS}
    nv = max(read(out / "ai_supplier.csv"), key=lambda r: r["end"])
    close = new["market_date"]
    if any(row["market_date"] != close for row in (*companies.values(), nv)):
        raise ValueError("Equity snapshots differ")
    receipts = out / "ai_inputs"
    if not receipts.is_dir():
        receipts = DEFAULT / "ai_inputs"
    macro = read(receipts / "ai_macro_inputs.csv")
    gdp = max((r for r in macro if r["source"] == "GDP" and r["period"] <= end),
              key=lambda r: r["period"])
    monthly = [float(r["value_m"]) for r in macro
               if r["source"] == "CENSUS" and gdp["period"] <= r["period"] <= end]
    if len(monthly) != 3:
        raise ValueError("Need three months of domestic construction")
    leases = read(receipts / "ai_lease_commitments.csv")
    marks = read(receipts / "ai_valuation_context.csv")
    attribution = read(out / "ai_equity_contribution.csv")

    def mark(t, label):
        return float(one(marks, ticker=t, end=end, measure=label)["usd_m"]) / 1000

    def four(field, data=new):
        return float(data[field])

    def gross_leases(d):
        return sum(float(one(leases, ticker=t, end=d)["uncommenced_lease_m"])
                   for t in BUYERS) / 1000

    def buyer(t, field):
        return float(companies[t][field])

    def pn(t):
        return (f"{t} price {buyer(t, 'ttm_price_pct'):+.1f}% vs operating profit "
                f"{buyer(t, 'operating_profit_yoy_pct'):+.1f}%")

    annual = contribution(attribution, prior, end)
    stub = contribution(attribution, end, close)
    domestic = 100 * mean(monthly) / float(gdp["value_m"])
    common = dict(
        prior_year_end=prior, ttm_end=end, market_date=close,
        cash_capex_usd_m=four("cash_capex"), ocf_usd_m=four("operating_cash"),
        prior_capex_sales_pct=four("capex_to_sales_pct", old),
        prior_capex_ocf_pct=four("capex_to_operating_cash_pct", old),
        capex_sales_pct=four("capex_to_sales_pct"),
        capex_ocf_pct=four("capex_to_operating_cash_pct"),
        capex_yoy_pct=four("cash_capex_yoy_pct"), ocf_yoy_pct=four("operating_cash_yoy_pct"),
        sales_yoy_pct=four("sales_yoy_pct"), operating_profit_yoy_pct=four("operating_profit_yoy_pct"),
        net_income_yoy_pct=four("net_income_yoy_pct"), equity_to_net_income_x=four("market_to_net_income_x"),
        net_borrowing_usd_m=four("net_borrowing"), uncommenced_leases_usd_bn=gross_leases(end),
        us_data_center_construction_gdp_pct=domestic,
        global_purchases_vs_us_gdp_pct=four("global_capex_relative_to_us_gdp_pct"),
        buyer_spy_pp=annual[0], supplier_spy_pp=annual[1], spy_return_pct=annual[2],
        post_ttm_buyer_spy_pp=stub[0], post_ttm_supplier_spy_pp=stub[1], post_ttm_spy_return_pct=stub[2],
        buyer_price_vs_operating_profit=" / ".join(pn(t) for t in BUYERS),
        supplier_ttm_end=nv["end"], supplier_equity_to_net_income_x=float(nv["market_to_net_income_x"]),
        supplier_operating_profit_yoy_pct=float(nv["operating_profit_yoy_pct"]),
    )
    fiscal, pricing = common["ttm_end"], common["market_date"]
    shares = [r["ticker"] for r in companies.values() if float(r["cash_after_capex"]) < 0]
    if shares != ["AMZN"]:
        raise ValueError("Reassess the issuer comparison for new filings")
    concentration = buyer("AMZN", "group_capex_share_pct") + buyer("GOOGL", "group_capex_share_pct")
    lines = [
        f"**Spending.** In the year to {fiscal}, Amazon, Alphabet, Meta and Microsoft bought "
        f"USD {four('cash_capex')/1000:,.1f}bn of property and equipment in cash, "
        f"{four('cash_capex_yoy_pct'):+.1f}% against sales {four('sales_yoy_pct'):+.1f}%. "
        f"Amazon and Alphabet accounted for {concentration:.1f}% of the four buyers’ spending. "
        f"These companies include global operations and non-AI uses.",
        f"**Domestic scale.** US private data center construction ran at USD {mean(monthly)/1000:.1f}bn "
        f"annualized, {domestic:.2f}% of US GDP in the quarter ending {end}. That series covers other builders "
        f"but excludes most movable equipment. The four buyers’ global purchases equalled "
        f"{four('global_capex_relative_to_us_gdp_pct'):.2f}% of trailing US GDP as a size comparison. "
        "The two measures overlap. Neither measures AI’s total US GDP share.",
        f"**Funding.** Operating cash flow rose {four('operating_cash_yoy_pct'):.1f}%, "
        f"{four('cash_capex_yoy_pct')-four('operating_cash_yoy_pct'):.1f} percentage points behind capex growth. "
        f"Operating cash less purchases dropped from USD {four('cash_after_capex',old)/1000:.1f}bn to "
        f"{four('cash_after_capex')/1000:.1f}bn. Company-wide net borrowing rose from "
        f"USD {four('net_borrowing',old)/1000:.1f}bn to {four('net_borrowing')/1000:.1f}bn. "
        f"Over the nine months ended {end}, Alphabet raised USD "
        f"{mark('GOOGL','Common equity proceeds'):.1f}bn from common stock and "
        f"{mark('GOOGL','Mandatory convertible proceeds'):.1f}bn from mandatory convertibles. "
        "The statements do not assign these proceeds to individual projects.",
        f"**Commitments.** Gross uncommenced lease payments rose from USD {gross_leases(prior):,.1f}bn "
        f"to {gross_leases(end):,.1f}bn across the four. These commitments span multiple years, "
        "can be conditional and stay separate from annual capex and recognized debt.",
        f"**Earnings and price.** From {prior} to {fiscal}, {pn('GOOGL')} and {pn('AMZN')}. "
        f"Across all four, operating profit grew {four('operating_profit_yoy_pct'):.1f}% and GAAP net income "
        f"{four('net_income_yoy_pct'):.1f}%. In the last nine months of that window Amazon booked "
        f"USD {mark('AMZN','Private-company upward marks'):.1f}bn in upward private investment marks "
        f"and Alphabet USD {mark('GOOGL','Unrealized non-marketable equity marks'):.1f}bn in net unrealized "
        "gains on non-marketable equities. Both amounts are pre-tax.",
        f"**Valuation.** At the {pricing} US close, the buyers’ combined equity value was "
        f"{four('market_to_net_income_x'):.1f}× trailing GAAP net income. Supplier NVIDIA traded at "
        f"{float(nv['market_to_net_income_x']):.1f}× with operating profit {float(nv['operating_profit_yoy_pct']):+.1f}% "
        f"in the trailing year to {nv['end']}. Supplier sales stay outside buyer spending.",
        f"**Concentration.** For the year to {fiscal}, the buyers contributed about {annual[0]:+.2f} points "
        f"and NVIDIA {annual[1]:+.2f} to SPY’s {annual[2]:+.2f}% total return, together {annual[3]:.1f}% "
        f"of the gain. From then through {pricing}, {stub[0]:+.2f} and {stub[1]:+.2f} points of "
        f"{stub[2]:+.2f}% represented {stub[3]:.1f}% of the loss. Each interval uses its own opening "
        "weights, both Alphabet classes and a fixed five-company group. A short decline and a full "
        "year of gains answer different questions.",
    ]
    return common, lines, buyer


class Episode:
    """Carry source IDs and evidence locators with the observations used in a case."""

    def __init__(self, key, anchors, rows, attribution):
        self.key = key
        self.anchor = one(anchors, episode_id=key, role="main")
        self.rows = [r for r in rows if r["cycle"] == key and r["qualifier"] != "missing"]
        self.attribution = attribution
        self.refs = {}
        self.breadth = []
        self.note_source(self.anchor)

    def note_source(self, row):
        self.refs[row["source_id"]] = row["url"]
        if row.get("related_id"):
            self.refs[row["related_id"]] = row["related_url"]

    def record(self, period, metric):
        row = one(self.rows, period=str(period), metric=metric)
        self.note_source(row)
        return row

    def __call__(self, period, metric):
        return self.record(period, metric)["value"]

    def num(self, period, metric):
        return float(self(period, metric))

    def scope(self, period, universe, field="concentration"):
        row = one(self.attribution, period=period, universe=universe)
        self.breadth.append(row["url"])
        return row[field]

    def evidence(self, name, stage, current_comparison, break_point, spending,
                 financing, valuation, concentration, earnings_price, gap,
                 company="", year="", sales="", ocf=""):
        a = self.anchor
        return dict(episode_id=self.key, episode=name, stage=stage, parallel=current_comparison,
                    strongest_difference=break_point, spending=spending, financing=financing,
                    valuation=valuation, concentration=concentration, earnings_price=earnings_price,
                    comparability_limit=gap, marker_id=a["marker_id"], marker_period=a["period"],
                    marker_frequency=a["frequency"], marker=a["marker"],
                    path=f"boom_paths.md#{self.key}", historical_issuer=company,
                    historical_fy=year, capex_revenue_pct=sales, capex_ocf_pct=ocf,
                    evidence_source_ids=" ".join(self.refs), evidence_urls=" ".join(self.refs.values()),
                    breadth_urls=" ".join(dict.fromkeys(self.breadth)))


def amounts(ep, period, metric):
    """Read amounts in the source basis, preserving the published rounded ratio."""
    record = ep.record(period, metric)
    match = re.match(r"USD ([0-9.]+)m? / ([0-9.]+?)(?:m)?\. ", record["basis"])
    if not match:
        raise ValueError(record["basis"])
    a, b = map(float, match.groups())
    scale = 100 if record["unit"] == "%" else 1
    if abs(scale * a/b - float(record["value"])) > (0.0051 if scale == 100 else 0.051):
        raise ValueError(f"Amounts disagree with ratio {record}")
    return a, b


def telecom(e, now, buyer):
    s = "SBC capex / operating cash flow"
    start_cap, start_ocf = amounts(e, 1999, s)
    end_cap, end_ocf = amounts(e, 2000, s)
    pe = "Cisco FY high close / FY diluted EPS"
    p0, eps0 = amounts(e, "1999-07-31", pe)
    p1, eps1 = amounts(e, "2000-07-29", pe)
    return e.evidence(
        "US telecoms and dotcom", "1999–2000 incumbent network expansion",
        f"Both moved from spending a little over three fifths of operating cash flow to about nine tenths. "
        f"Amazon alone spent more than it generated, at {buyer('AMZN','capex_to_operating_cash_pct'):.1f}% "
        "of operating cash flow.",
        f"SBC’s capex rose {growth(start_cap,end_cap):.1f}% as operating cash fell "
        f"{-growth(start_ocf,end_ocf):.1f}%. The buyers’ capex and operating cash both rose "
        f"({now['capex_yoy_pct']:+.1f}% and {now['ocf_yoy_pct']:+.1f}%).",
        f"US private communications equipment purchases rose from {e(1999,'Communication equipment investment / GDP')}% "
        f"to {e(2000,'Communication equipment investment / GDP')}% of GDP in 1999–2000.",
        f"SBC spent {e(1999,s)}% then {e(2000,s)}% of operating cash. In 2000 Level 3 spent "
        f"{e(2000,'Level 3 capex / operating cash flow')}% of operating cash from continuing operations. "
        f"Net external funding for a separate US internet sample moved from USD "
        f"{e('2000-01/2000-06','US internet firms net external funding')}bn in H1 to "
        f"{e('2000-07/2000-12','US internet firms net external funding')}bn in H2.",
        f"Cisco’s fiscal high close / full-year diluted EPS rose from {e('1999-07-31',pe)}× to "
        f"{e('2000-07-29',pe)}× in FY1999–2000.",
        "1999 S&P 500. " + e.scope("1999", "S&P 500, total returns"),
        f"Cisco’s high close rose from USD {p0:.2f} to {p1:.2f} ({growth(p0,p1):+.1f}%) "
        f"as diluted EPS moved from USD {eps0:.2f} to {eps1:.2f} ({growth(eps0,eps1):+.1f}%).",
        "The carrier ratio compares buyers. Cisco and NVIDIA are suppliers. The annual high price and "
        "the current closing price differ in timing. The seven historical contributors and today’s "
        "five companies differ in selection and weight.",
        "SBC", "2000", e.num(2000, "SBC capex / revenue"), e.num(2000, s))


def shale(e, now, buyer):
    cash = "EOG property additions / operating cash flow"
    sales = "EOG property additions / operating revenue"
    spend = "Petroleum and gas exploration, shafts and wells / GDP"
    pe = "EOG high price / full-year EPS"
    return e.evidence(
        "US shale", "2013–14 investment near the limits of operating cash",
        f"EOG and the four buyers each used over nine tenths of operating cash on investment. "
        f"The buyers still had USD {(now['ocf_usd_m']-now['cash_capex_usd_m'])/1000:.1f}bn left.",
        f"EOG was exposed to a common oil price and well depletion. Its 2015 ratio hit {e(2015,cash)}% "
        "even as dollar additions fell. The current buyers have rising cash generation in aggregate "
        "and several sources of operating income.",
        f"US exploration, shafts and wells reached {e(2014,spend)}% of GDP in 2014, "
        f"then {e(2015,spend)}% in 2015, including conventional oil and gas.",
        f"EOG property additions were {e(2013,cash)}% of operating cash in 2013 and {e(2014,cash)}% "
        f"in 2014. Debt / assets ended 2014 at {e(2014,'EOG debt / assets')}%.",
        f"EOG’s high price / annual diluted EPS eased from {e(2013,pe)}× to {e(2014,pe)}×.",
        "S&P 500 Energy. " + e.scope("2014-06 to 2015-12", "S&P 500 Energy sector"),
        f"From 2013 to 2014 EOG’s high rose from USD {e(2013,'EOG annual high')} to "
        f"{e(2014,'EOG annual high')}, diluted EPS from USD {e(2013,'EOG diluted EPS')} to "
        f"{e(2014,'EOG diluted EPS')}.",
        "The 2015 weights measure sector holdings. Shale producers’ return contributions are unavailable. "
        "EOG’s gross additions exclude a separate working-capital adjustment.",
        "EOG", "2014", e.num(2014,sales), e.num(2014,cash))


def britain(e, now, buyer):
    paid = "Paid share of new rail commitments"
    spend = "Rail investment / GDP"
    daily = e.scope("1843-01-01 to 1845-08-09", "British and Irish railway shares")
    return e.evidence(
        "British railways", "1845–47 commitments turning into cash demands",
        f"Large commitments preceded cash payments. The buyers disclose "
        f"USD {now['uncommenced_leases_usd_bn']:,.1f}bn of uncommenced lease payments.",
        "Rail investors owed calls on partly paid shares. Buyers today sign multi-year leases, "
        "some conditional. The obligation falls on a different party.",
        f"Rail investment climbed from {e(1846,spend)}% of GDP in 1846 to {e(1847,spend)}% in 1847.",
        f"Paid capital / nominal commitments for listed new lines rose from {e('1845-12-26',paid)}% "
        f"in December 1845 to {e('1847-12-31',paid)}% in December 1847. The listings changed.",
        f"Established lines yielded {e('1844-02','Established rail dividend yield')}% in February 1844. "
        "Comparable P/E missing.",
        "Daily railway index, January 1843 to August 1845. " + daily,
        f"The weekly all-rail index peaked at {e.num('1845-08-08','All rail price index'):,.0f} in August 1845 "
        f"(January 1843 = 1,000). Established-line payouts peaked at "
        f"{e('1847-07','Established rail dividend on par')}% of par in July 1847.",
        "Dividends proxy distributions. Matched earnings are missing. The daily return difference "
        "measures access to new subscriptions. No issuer contribution is available.")


def us_rails(e, now, buyer):
    spend = "Gross new railroad construction / GNP ex inventories"
    net = "Net railroad capital formation / GDP"
    placement = e.record("1873-09", "Northern Pacific bond placement by Jay Cooke")
    return e.evidence(
        "US railroads", "1869–71 heavy construction before funding stress",
        f"Large physical expansion coincided with demand for external funds. Net borrowing across "
        f"today’s four buyers reached USD {now['net_borrowing_usd_m']/1000:.1f}bn.",
        "Northern Pacific depended on a bond underwriter with exposure to unsold debt. Cash generation "
        "already exceeds purchases at three of the four current companies.",
        f"Net rail formation was {e('1840/1849',net)}% of GDP in the 1840s and {e('1850/1859',net)}% "
        f"in the 1850s. Gross new construction / GNP excluding inventory changes was "
        f"{e('1869/1871',spend)}% over 1869–71 and {e('1872/1874',spend)}% over 1872–74.",
        f"Rail represented {e(1870,'Rail share of tabulated bonds')}% of bond issues counted in 1870. "
        f"By September 1873 Jay Cooke had sold under USD {placement['value']}m of a Northern Pacific "
        "offering of at least USD 60m.",
        "Comparable railroad issuer P/E missing.",
        f"Rail made up {e(1870,'Rail share of tabulated stocks')}% of stock issues counted in 1870. "
        "No index return attribution.",
        f"A 15-stock newspaper sample averaged "
        f"{e('1873-09-12/1873-11-07','Average stock price change in NYT sample')}% from 12 September "
        "to 7 November 1873. No matched rail EPS.",
        "Security counts give no dollar weights. Pooled constant-price GNP ratios and earlier net "
        "formation are separate measures. The funding shock came after the chart anchor.")


def power(e, now, buyer):
    spend = "Electric light and power gross expenditure / GDP"
    issues = "Electric light and power sources, new "
    eps = "GM common earnings per share"
    return e.evidence(
        "US electrification and autos", "1928–30 network expansion alongside widespread adoption",
        f"Large infrastructure budgets coexisted with very different results at users and suppliers. "
        f"Today buyer operating profit grew {now['operating_profit_yoy_pct']:.1f}% and supplier NVIDIA’s "
        f"grew {now['supplier_operating_profit_yoy_pct']:.1f}%, with different fiscal ends.",
        f"Electric motors already supplied {e(1929,'Electric drive in US manufacturing')}% of US factory "
        "drive capacity in 1929. The buyer filings give no equivalent measure of AI adoption or use.",
        f"Electric light and power gross spending was {e(1929,spend)}% of GDP in 1929 and "
        f"{e(1930,spend)}% in 1930.",
        f"New bonds accounted for {e('1928/1937',issues+'bond issues')}% and new stocks "
        f"{e('1928/1937',issues+'stock issues')}% of power-company funds across 1928–37, "
        "including the slump.",
        f"1929 highs were {e(1929,'GE high price / full-year EPS')}× annual EPS at GE and "
        f"{e(1929,'GM high price / full-year EPS')}× at GM.",
        "Month-end indices. " + e.scope("1929 to 1932", "US common stocks, month-end indices"),
        f"GM rose about {e('1928-03-05','GM price change in week starting')}% in the week of "
        f"5 March 1928. Annual common EPS fell from USD {e(1928,eps)} in 1928 to {e(1929,eps)} in 1929.",
        "Electric utility capex and GM earnings cover different businesses. The weekly price and "
        "annual profit observations show sequence only. The index peaks do not establish GM’s "
        "contribution.")


def radio(e, now, buyer):
    profit = "RCA profit before preferred distributions"
    penetration = "US radio penetration"
    return e.evidence(
        "US radio and RCA", "1928–29 adoption with uneven conversion to profit",
        f"Growth in sales and profits can diverge within a technology cycle. Meta sales rose "
        f"{buyer('META','sales_yoy_pct'):.1f}% while its operating profit fell "
        f"{-buyer('META','operating_profit_yoy_pct'):.1f}%.",
        f"RCA reported a decline in profit during its expansion. The four buyers’ combined operating "
        f"profit grew {now['operating_profit_yoy_pct']:.1f}% and supplier NVIDIA’s grew "
        f"{now['supplier_operating_profit_yoy_pct']:.1f}%. One buyer’s decline does not establish a "
        "sector-wide earnings reversal.",
        f"Comparable sector capex missing. Household adoption rose from {e(1926,penetration)}% in "
        f"1926 to {e(1930,penetration)}% in 1930.",
        f"Consumers financed about {e(1928,'Sets sold on deferred payments')}% of 1928 sets through "
        f"deferred payments. Preferred dividends absorbed {e(1930,'Preferred dividends / net income')}% "
        "of RCA’s 1930 net income.",
        f"RCA’s 1929 high was {e(1929,'RCA high price / full-year EPS')}× eventual full-year EPS.",
        "Month-end indices. " + e.scope("1929 to 1932", "US common stocks, month-end indices"),
        f"RCA rose about {e('1928-03-05','RCA price change in week starting')}% in the week of "
        f"5 March 1928. Between 1928 and 1929 reported gross income rose from USD "
        f"{e.num(1928,'RCA gross income, all sources'):.1f}m to "
        f"{e.num(1929,'RCA gross income, all sources'):.1f}m while transfers to surplus fell from "
        f"USD {e.num(1928,profit):.1f}m to {e.num(1929,profit):.1f}m.",
        "The Victor acquisition changed consolidation. Consumer credit measures purchases of sets. "
        "No issuer share of index performance or equivalent operating-profit series.")


def china(e, now, buyer):
    pe = "China Railway Group A share P/E"
    price = "China Railway Group A share close"
    earnings = "China Railway Group attributable profit"
    breadth = e.scope("2009-07", "CSI 300, monthly price change")
    return e.evidence(
        "China infrastructure", "2009–10 rapid investment and contractor profit growth",
        f"Suppliers can see strong earnings even as prices lag. NVIDIA’s operating profit grew "
        f"{now['supplier_operating_profit_yoy_pct']:.1f}%. Among buyers, Amazon’s share price "
        f"rose {buyer('AMZN','ttm_price_pct'):.1f}% against operating profit growth of "
        f"{buyer('AMZN','operating_profit_yoy_pct'):.1f}%.",
        f"China’s central government planned to provide {e('2009-03-09','Planned central contribution')}% "
        "of a stimulus program. A state-led package and local borrowing give no timing rule for "
        "private buyers’ procurement decisions.",
        f"In 2009 infrastructure fixed asset investment excluding electricity grew "
        f"{e(2009,'Infrastructure FAI growth')}% and equalled {e(2009,'Infrastructure FAI / GDP')}% "
        "of that vintage’s GDP.",
        f"By June 2013 bank loans made up {e('2013-06','Bank loans share of direct local debt')}% of direct "
        "local debt across uses. This later observation includes non-infrastructure debt.",
        f"China Railway Group’s reported A-share P/E fell from {e(2008,pe)}× at end-2008 "
        f"to {e(2009,pe)}× at end-2009 and {e(2010,pe)}× at end-2010.",
        "July 2009 CSI 300. " + breadth,
        f"From end-2009 to end-2010 its A-share close fell from CNY {e.num(2009,price):.2f} to "
        f"{e(2010,price)}, even as annual attributable profit rose from CNY "
        f"{e.num(2009,earnings)/1000:.3f}bn to {e.num(2010,earnings)/1000:.3f}bn.",
        "The CSI ranks measure a single month across sectors. The company’s historical P/E uses "
        "its original reporting basis. Later IFRS comparatives differ.")


def japan(e, now, buyer):
    loans = "Direct real estate loans / all bank loans, FY"
    return e.evidence(
        "Japan property", "1985–89 credit expansion with an accounting caveat",
        f"Accounting choices affect comparisons of market multiples. Today’s group net income grew "
        f"{now['net_income_yoy_pct']:.1f}% against operating profit growth of "
        f"{now['operating_profit_yoy_pct']:.1f}%, with large investment marks in reported earnings.",
        "Japan’s bank exposure to real estate rose as lenders took land as collateral. "
        "The buyer filings measure corporate cash flows and cannot establish a similar "
        "banking-system exposure.",
        f"Total business investment reached about {e(1990,'Japanese business investment / GDP')}% of "
        "GDP in 1990. No matching property-only series.",
        f"Direct real estate loans rose from {e(1985,loans)}% of all bank loans in FY1985 "
        f"to {e(1989,loans)}% in FY1989.",
        f"1988 Tokyo Stock Exchange P/E was {e(1988,'Tokyo Stock Exchange P/E, reported')}× reported "
        f"and an estimated {e(1988,'Tokyo Stock Exchange P/E, US accounting estimate')}× on a US basis. "
        f"The separate nonfinancial NRI 350 ended 1989 at {e(1989,'NRI 350 P/E')}×.",
        f"Nikkei OTC rose {e('1990-07-09','Nikkei OTC rise from end-1989 to its peak')}% from end-1989 "
        "to its July 1990 peak. No constituent attribution.",
        f"The Nikkei 225 peaked on {e.anchor['period']}. No aligned issuer profit and price pair.",
        "Index multiples and an individual buyer group differ. A bank loan share is a stock measure. "
        "Annual company borrowing measures a flow.")


EPISODES = {
    "US_TELECOM": telecom, "US_SHALE": shale, "UK_RAIL": britain, "US_POWER_AUTO": power,
    "US_RADIO": radio, "CN_INFRA": china, "US_RAIL": us_rails, "JP_PROPERTY": japan,
}


def funding_rows(tele, shale_case, now):
    data = []
    for e, firm, year in [(tele, "SBC", 1999), (tele, "SBC", 2000),
                          (tele, "BellSouth", 2000), (tele, "Level 3", 2000),
                          (shale_case, "EOG", 2014), (shale_case, "EOG", 2015)]:
        sales = ("EOG property additions / operating revenue" if firm == "EOG"
                 else f"{firm} capex / revenue")
        ocf = ("EOG property additions" if firm == "EOG" else f"{firm} capex") + " / operating cash flow"
        share, cash = e.num(year, sales), e.num(year, ocf)
        src = e.record(year, sales)
        previous = firm == "SBC" and year == 1999
        prefix = "prior_" if previous else ""
        gap_sales = now[prefix + "capex_sales_pct"] - share
        gap_cash = now[prefix + "capex_ocf_pct"] - cash
        data.append(f"| [{firm} {year}]({src['url']}) | {share:.2f}% | {cash:.2f}% | "
                    f"{now['prior_year_end' if previous else 'ttm_end']} | {gap_sales:+.2f} | "
                    f"{gap_cash:+.2f} |")
    return data


def build(output: Path):
    output = Path(output)
    now, detail, buyer = current(output)
    anchors = read(output / "boom_anchors.csv")
    evidence = read(output / "boom_evidence.csv")
    breadth = read(output / "concentration.csv")
    eps = {k: Episode(k, anchors, evidence, breadth) for k in EPISODES}
    if {a["episode_id"] for a in anchors if a["role"] == "main"} != set(eps):
        raise ValueError("Crosswalk does not match the episode list")
    cases = [func(eps[k], now, buyer) for k, func in EPISODES.items()]
    for c in cases:
        for metric in ("sales", "ocf"):
            base = c["capex_revenue_pct" if metric == "sales" else "capex_ocf_pct"]
            c[f"current_less_historical_capex_{metric}_pp"] = (
                round(now[f"capex_{metric}_pct"] - base, 6) if base != "" else "")
        c.update({f"current_{k}": round(v, 7) if isinstance(v, float) else v
                  for k, v in now.items()})
    rows = funding_rows(eps["US_TELECOM"], eps["US_SHALE"], now)
    with (output / "capex_comparison.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cases[0], lineterminator="\n")
        w.writeheader()
        w.writerows(cases)
    s = "SBC capex / operating cash flow"
    cash_step = now["capex_ocf_pct"] - now["prior_capex_ocf_pct"]
    sbc_step = eps["US_TELECOM"].num(2000, s) - eps["US_TELECOM"].num(1999, s)
    doc = [
        "# Where the AI build resembles earlier investment cycles", "",
        f"**Closest on funding pressure — incumbent US telecoms in 1999–2000.** Cash purchases "
        f"rose from {now['prior_capex_ocf_pct']:.2f}% to {now['capex_ocf_pct']:.2f}% of operating "
        f"cash flow at the four buyers, a {cash_step:.2f} point increase. At SBC the ratio rose "
        f"from {eps['US_TELECOM'](1999,s)}% to {eps['US_TELECOM'](2000,s)}%, up {sbc_step:.2f} "
        f"points. {cases[0]['strongest_difference']} The buyers now spend "
        f"{cases[0]['current_less_historical_capex_sales_pp']:.2f} points more as a share of sales "
        "than SBC did in 2000.", "",
        "**The spending expansion is advanced relative to internally generated cash.** "
        "EOG in 2014 is a second comparison on the level of that burden. British railways help "
        "separate commitments from actual payments. Rising aggregate operating profit and continued "
        "external financing give little support to matching RCA’s earnings decline or the later "
        "telecom funding contraction. None of these measures dates an equity peak.", "",
        "[Spending and financing overlays](capex_charts.md) · [Eight-episode comparison](capex_comparison.csv) · [Price paths](boom_paths.md) · "
        "[Issuer filings and calculations](ai_spend.md) · [Historical evidence](history_notes.md) · "
        "[Concentration](concentration.md)", "",
        "## Where the cash-flow comparison works", "",
        f"The four buyers spent {now['prior_capex_sales_pct']:.2f}% of sales in the year to "
        f"{now['prior_year_end']} and {now['capex_sales_pct']:.2f}% in the year to {now['ttm_end']}. "
        "Each gap is the buyers’ ratio in the indicated year less the historical issuer’s ratio, "
        "in percentage points. Historical ratios use each filing’s definition of spending and revenue.", "",
        "| Fiscal year | Spend / revenue | Spend / operating cash | Buyers’ year ended | Revenue gap | Cash gap |",
        "|---|---:|---:|---|---:|---:|", *rows, "",
        "SBC and BellSouth formed Cingular during 2000. Level 3 reports cash from continuing "
        "operations and consolidated revenue includes coal. EOG uses gross property additions and "
        "operating revenue. These selected companies show how widely the funding burden varied "
        "within a single expansion. No sector average is implied.", "",
        "## Current evidence", "",
        *[item for line in detail for item in (line, "")],
        "## Stage comparisons", "",
        "The stage describes a shared feature of the expansions. Each chart uses a separate dated "
        "marker, sometimes a peak recognized only with hindsight. A later fiscal result supplies "
        "context and was unavailable at the earlier marker. The full-year SBC cash ratio postdates "
        f"the {cases[0]['marker_period']} telecom milestone. GM and RCA share one price window. "
        "Differences in GDP coverage, valuation dates and constituent selection preclude a single "
        "numerical ranking.", "",
    ]
    for c in cases:
        e = eps[c["episode_id"]]
        refs = [f"[{tag}]({e.refs[tag]})" for tag in c["evidence_source_ids"].split()]
        refs += [f"[Breadth]({url})" for url in c["breadth_urls"].split()]
        doc += [
            f"### {c['episode']} · {c['stage']}", "",
            c["parallel"], "",
            f"**Principal difference.** {c['strongest_difference']}", "",
            f"- **Spending and financing.** {c['spending']} {c['financing']}",
            f"- **Pricing and earnings.** {c['valuation']} {c['earnings_price']}",
            f"- **Concentration.** {c['concentration']}",
            f"- **Limit.** {c['comparability_limit']}", "",
            f"[{c['marker_period']} · {c['marker']}]({c['path']}) · " + " ".join(refs), "",
        ]
    doc += [
        "## What would change the comparison", "",
        "If spending slows and operating cash keeps rising, the incumbent funding comparison weakens. "
        "Falling operating cash across several buyers, combined with a rising capex share even as cash "
        "purchases shrink, would look closer to EOG in 2015. A weaker share price alone cannot establish "
        "either change. The missing tests are comparable utilization, realized returns on AI assets and "
        "how much outside funding depends on the same customers.", "",
        "The [historical ledger](boom_evidence.csv) gives units, source locations and gaps. "
        "The [marker file](boom_anchors.csv) separates main endpoints from context. "
        "[Return attribution](concentration.csv) records its own universes and intervals. "
        "The comparison CSV repeats today’s denominators for each historical case. Blank ratio gaps "
        "indicate unavailable issuer comparators. Rebuild with [capex_compare.py](../code/capex_compare.py) "
        "after regenerating the source tables.", "",
    ]
    (output / "capex_comparison.md").write_text("\n".join(doc), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT)
    build(parser.parse_args().output)
