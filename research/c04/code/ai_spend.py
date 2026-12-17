"""Rebuild the AI investment comparison from issuer and public macro data.

Sources are the specified Form 10-Q and 10-K statements, a SPY N-30D,
Census private construction and BEA current-dollar GDP. Never annualize
a single company's quarter. The latest trailing year uses the last full
fiscal year plus current YTD minus its same-period comparator.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlencode

import numpy as np
import pandas as pd
import requests

# Exact issuer documents and public table URLs. To re-extract, archive indexed
# public Markdown, preserving the URL header, in raw/index/{key}_{offset}.txt.
# Offsets refer to characters in Exa's indexed text, up to 39,000 per page.
# For each SEC filing also save the EDGAR accession index's filing date and
# primary document table as {key}_IDX_0.txt with its URL. Supply --inputs to
# bypass extraction and use only the compact receipts already generated.
INDEX = {
    "AMZN_Q": ("https://www.sec.gov/Archives/edgar/data/1018724/000101872426000040/amzn-20260930.htm", [0,38999]),
    "AMZN_Y": ("https://www.sec.gov/Archives/edgar/data/1018724/000101872425000123/amzn-20250930.htm", [0]),
    "AMZN_K": ("https://www.sec.gov/Archives/edgar/data/1018724/000101872426000004/amzn-20251231.htm", [120000]),
    "GOOGL_Q": ("https://www.sec.gov/Archives/edgar/data/1652044/000165204426000084/goog-20260930.htm", [0,38993]),
    "GOOGL_Y": ("https://www.sec.gov/Archives/edgar/data/1652044/000165204425000091/goog-20250930.htm", [0,52000]),
    "GOOGL_K": ("https://www.sec.gov/Archives/edgar/data/1652044/000165204426000018/goog-20251231.htm", [191000]),
    "META_Q": ("https://www.sec.gov/Archives/edgar/data/1326801/000162828026066773/meta-20260930.htm", [0,39000]),
    "META_Y": ("https://www.sec.gov/Archives/edgar/data/1326801/000162828025047240/meta-20250930.htm", [0,37500]),
    "META_K": ("https://www.sec.gov/Archives/edgar/data/1326801/000162828026003942/meta-20251231.htm", [365000]),
    "MSFT_Q": ("https://www.sec.gov/Archives/edgar/data/789019/000119312526436133/msft-20260930.htm", [0,38994]),
    "MSFT_Y": ("https://www.sec.gov/Archives/edgar/data/789019/000119312525256321/msft-20250930.htm", [0,41000]),
    "MSFT_K": ("https://www.sec.gov/Archives/edgar/data/789019/000119312526323660/msft-20260630.htm", [172000]),
    "NVDA_Q": ("https://www.sec.gov/Archives/edgar/data/1045810/000104581026000101/nvda-20261025.htm", [0]),
    "NVDA_Y": ("https://www.sec.gov/Archives/edgar/data/1045810/000104581025000230/nvda-20251026.htm", [0]),
    "NVDA_K": ("https://www.sec.gov/Archives/edgar/data/1045810/000104581026000021/nvda-20260125.htm", [241000]),
    "SPY": ("https://www.sec.gov/Archives/edgar/data/884394/000119312525297563/d18808dn30d.htm", [0]),
    "SPY_END": ("https://www.sec.gov/Archives/edgar/data/884394/000119312526480231/d149828dn30d.htm", [0]),
    "META_FWD": ("https://www.sec.gov/Archives/edgar/data/1326801/000119312526438017/d183592d8k.htm", [0]),
    "GDP": ("https://fred.stlouisfed.org/data/GDP", [0]),
    "CENSUS": ("https://www.census.gov/construction/c30/pdf/privsa.pdf", [0]),
    "CENSUS_DATE": ("https://www.census.gov/construction/c30/pdf/release.pdf", [0]),
}


FIRMS = ("AMZN", "GOOGL", "META", "MSFT")
SECURITIES = (*FIRMS, "GOOG", "SPY", "NVDA")
FIELDS = ("sales", "operating_profit", "net_income", "operating_cash",
          "cash_capex", "net_financing", "debt_in", "debt_out", "debt_short_net")


def parse_usd(value):
    """USD millions. Parentheses are negative, em dashes are zero."""
    value = value.strip().replace(",", "").replace("$", "").replace(" ", "")
    if value in ("—", "–", "-"):
        return 0
    if not re.fullmatch(r"-?[\d.]+|\([\d.]+\)", value):
        raise ValueError("Unrecognized financial statement value " + value)
    return -float(value[1:-1]) if value.startswith("(") else float(value)


def tables(text):
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("|") and line.endswith("|"):
            yield [cell.strip(" *") for cell in line.split("|")[1:-1]]


def numeric(text, labels, width, missing=False):
    """Require an exact label, numeric row width and consistent duplicates."""
    labels = [labels] if isinstance(labels, str) else labels
    candidates = []
    for row in tables(text):
        if row[0] not in labels or len(row) != width + 1 or any("%" in x for x in row[1:]):
            continue
        if any(not x for x in row[1:]):
            continue
        candidates.append(tuple(map(parse_usd, row[1:])))
    unique = set(candidates)
    if not unique and missing:
        return np.zeros(width)
    if len(unique) != 1:
        raise ValueError(f"{labels} expected {width} fields, found {unique}")
    return np.array(candidates[0], float)


def receipt(raw, key):
    return (raw / "index" / (key + ".txt")).read_text(encoding="utf-8")


def source_url(text):
    return re.search(r"URL: (https://\S+)", text)[1]


def filing_info(raw, key, text):
    meta = receipt(raw, key + "_IDX_0")
    url = source_url(text)
    if (not url.startswith("https://www.sec.gov/Archives/edgar/data/")
            or url.rsplit("/", 1)[0] != source_url(meta).rsplit("/", 1)[0]
            or url.split("/")[-1] not in meta):
        raise ValueError(f"EDGAR source mismatch {key}")
    return dict(source=key, period=re.search(r"Period of Report (\d{4}-\d\d-\d\d)", meta)[1],
                filing_date=re.search(r"Filing Date (\d{4}-\d\d-\d\d)", meta)[1],
                form=re.search(r"Form ([0-9A-Z-]+) -", meta)[1], url=url,
                metadata_url=source_url(meta))


def fiscal_lines(ticker, text, annual):
    """Select the comparative pair, most recent fiscal period first."""
    order = [-1, -2] if ticker in ("AMZN", "GOOGL") else [0, 1]
    income_width = 3 if annual else (2 if ticker == "MSFT" else 4)
    cash_width = 3 if annual else (6 if ticker == "AMZN" else 2)

    def row(labels, income=False, optional=False):
        width = income_width if income else cash_width
        series = numeric(text, labels, width, missing=optional)
        if not annual and income and ticker != "MSFT":
            series = series[2:]
        if not annual and not income and ticker == "AMZN":
            series = series[2:4]
        return series[order]

    sales = {"AMZN": "Total net sales", "GOOGL": "Revenues",
             "MSFT": "Total revenue", "META": "Revenue"}[ticker]
    values = {
        "sales": row(sales, True),
        "operating_profit": row(["Income from operations", "Operating income"], True),
        "net_income": row("Net income", True),
        "operating_cash": row(["Net cash provided by operating activities",
                              "Net cash provided by (used in) operating activities",
                              "Net cash from operations"]),
        "cash_capex": -row(["Purchases of property and equipment", "Additions to property and equipment"]),
        "net_financing": row(["Net cash provided by (used in) financing activities",
                              "Net cash used in financing activities", "Net cash used in financing"]),
    }
    zero = np.zeros(2)
    if ticker == "AMZN":
        values["debt_in"] = row("Proceeds from long-term debt")
        values["debt_out"] = -row("Repayments of long-term debt")
        values["debt_short_net"] = (row("Proceeds from short-term debt, and other") +
                                     row("Repayments of short-term debt, and other"))
    elif ticker == "GOOGL":
        values["debt_in"] = row("Proceeds from issuance of debt, net of costs")
        values["debt_out"] = -row("Repayments of debt")
        values["debt_short_net"] = zero
    elif ticker == "META":
        values["debt_in"] = row("Proceeds from issuance of long-term debt, net")
        values["debt_out"] = zero
        values["debt_short_net"] = zero
    else:
        values["debt_in"] = row("Proceeds from issuance of debt", optional=not annual)
        values["debt_out"] = -row("Repayments of debt")
        values["debt_short_net"] = row(
            ["Proceeds from issuance (repayments) of debt, maturities of 90 days or less, net",
             "Repayments of debt, maturities of 90 days or less"], optional=not annual)
    if not all((values[k] > 0).all() for k in FIELDS[:5]):
        raise ValueError(f"Check statement signs {ticker}")
    return pd.DataFrame(values).replace(-0.0, 0.0)


def cover_shares(ticker, text):
    """Common shares in millions, as disclosed on the quarterly filing cover."""
    month = r"([A-Z][a-z]+ \d{1,2}, \d{4})"
    if ticker == "AMZN":
        cover = re.search(r"([\d,]+) shares of common stock,.*outstanding as of " + month, text, re.I)
        date = cover[2]
        counts = [parse_usd(cover[1]) / 1e6]
    elif ticker == "MSFT":
        date = re.search(r"Outstanding as of " + month, text, re.I)[1]
        shares = re.search(r"Common Stock,[^|\n]+?\|\s*([\d,]+) shares", text, re.I)
        counts = [parse_usd(shares[1]) / 1e6]
    elif ticker == "META":
        classes = re.findall(r"([\d,]+) \| shares outstanding as of " + month, text, re.I)
        if len(classes) != 2 or classes[0][1] != classes[1][1]:
            raise ValueError("Two Meta classes required on the same date")
        date = classes[0][1]
        counts = [parse_usd(c[0]) / 1e6 for c in classes]
    else:
        cover = next(line for line in text.splitlines() if "million shares of Alphabet" in line)
        date = re.search(r"As of " + month, cover)[1]
        counts = [parse_usd(c) for c in re.findall(r"([\d,]+) million shares of Alphabet", cover)]
        if len(counts) != 3:
            raise ValueError("Expected three Alphabet classes")
    return dict(share_date=pd.to_datetime(date, format="%B %d, %Y").date().isoformat(),
                common_m=sum(counts), class_c_m=counts[-1] if ticker == "GOOGL" else 0)


def filing_receipts(raw):
    statement, facts, shares = [], [], []
    for ticker in FIRMS:
        for suffix in ("Q", "K", "Y"):
            key = ticker + "_" + suffix
            file_key = key + "_" + str(INDEX[key][1][0])
            text = receipt(raw, file_key)
            info = filing_info(raw, key, text)
            statement.append(info)
            if suffix != "K":
                shares.append({"ticker":ticker, "period":info["period"], "source":key,
                               **cover_shares(ticker, text)})
            values = fiscal_lines(ticker, text, suffix == "K")
            for j, row in values.iterrows():
                end = pd.Timestamp(info["period"]) - pd.DateOffset(years=j)
                months = 12 if suffix == "K" else 3 if ticker == "MSFT" else 9
                start = end + pd.Timedelta(days=1) - pd.DateOffset(months=months)
                facts.append(dict(ticker=ticker, source=key, period_start=start.date().isoformat(),
                                  period_end=end.date().isoformat(), months=months, **row.to_dict()))
    return pd.DataFrame(statement), pd.DataFrame(facts), pd.DataFrame(shares)


def ttm(facts):
    """Roll historical periods only after reconciling the comparative YTD."""
    records = []
    for ticker in FIRMS:
        frame = facts.loc[facts.ticker == ticker]
        annual = frame.loc[frame.months == 12].sort_values("period_end")
        ytd = frame.loc[frame.months != 12].sort_values(["period_end", "source"])
        if len(annual) != 2 or len(ytd) != 4:
            raise ValueError("Incomplete TTM bridge " + ticker)
        if ytd.period_end.nunique() != 3 or not np.array_equal(
                ytd.iloc[1][list(FIELDS)].to_numpy(), ytd.iloc[2][list(FIELDS)].to_numpy()):
            raise ValueError("Prior YTD requires restatement review " + ticker)
        periods = ytd.drop_duplicates("period_end")
        for i, row in enumerate(annual.itertuples()):
            old = periods.iloc[i]
            new = periods.iloc[i+1]
            if (old.period_start != row.period_start or
                    pd.Timestamp(new.period_start) != pd.Timestamp(row.period_end) + pd.Timedelta(days=1)):
                raise ValueError("Non-adjoining fiscal periods " + ticker)
            flow = {k: float(getattr(row, k)) + float(new[k]) - float(old[k]) for k in FIELDS}
            records.append(dict(ticker=ticker, end=new.period_end,
                                start=(pd.Timestamp(old.period_end)+pd.Timedelta(days=1)).date().isoformat(),
                                **flow))
    values = pd.DataFrame(records)
    if not values.groupby("end").size().eq(len(FIRMS)).all():
        raise ValueError("Reporting periods differ")
    return values


def portfolio_snapshot(raw, key):
    text = receipt(raw, key + "_0")
    report = filing_info(raw, key, text)
    values = {
        "GOOGL": "Alphabet, Inc. Class A",
        "GOOG": "Alphabet, Inc. Class C",
        "MSFT": "Microsoft Corp.",
        "AMZN": "Amazon.com, Inc. (a)",
        "META": "Meta Platforms, Inc. Class A",
        "NVDA": "NVIDIA Corp.",
    }
    assets = numeric(text, "NET ASSETS", 1)[0]
    rows = []
    for ticker, label in values.items():
        units, valuation = numeric(text, label, 2)
        rows.append(dict(security=ticker, opening_date=report["period"], filed=report["filing_date"],
                         held_shares=units, holding_usd=valuation, net_assets_usd=assets, weight_pct=valuation / assets * 100))
    return report, pd.DataFrame(rows)


def quotes(raw, cutoff, start, fetch):
    """Only security and ETF closes. Adjusted for returns, raw closing prices for valuation."""
    values, sources = {}, []
    for security in SECURITIES:
        params = dict(period1=int(pd.Timestamp(start, tz="UTC").timestamp()),
                      period2=int((cutoff.normalize()+pd.Timedelta(days=1)).timestamp()), interval="1d")
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{security}?" + urlencode(params)
        file = raw / "market" / (security + "_" + hashlib.sha256(url.encode()).hexdigest()[:15] + ".json")
        if fetch and not file.exists():
            file.parent.mkdir(parents=True, exist_ok=True)
            reply = requests.get(url, timeout=30, headers={"User-Agent":"Mozilla/5.0"}, allow_redirects=False)
            reply.raise_for_status()
            if reply.is_redirect:
                raise RuntimeError("Unexpected market source redirect")
            file.write_bytes(reply.content)
        raw_text = file.read_bytes()
        quote = json.loads(raw_text)["chart"]["result"][0]
        if quote["meta"]["symbol"] != security or quote["meta"]["exchangeTimezoneName"] != "America/New_York":
            raise ValueError("Unexpected security " + security)
        index = pd.to_datetime(quote["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
        index = index.tz_localize(None).normalize()
        frame = pd.DataFrame({"price": quote["indicators"]["quote"][0]["close"],
                              "adj": quote["indicators"]["adjclose"][0]["adjclose"]}, index=index)
        bound = cutoff.tz_convert("America/New_York").tz_localize(None) - pd.Timedelta(hours=16)
        frame = frame.loc[:bound.normalize()].dropna()
        if not frame.index.is_unique or (frame <= 0).any().any() or frame.empty:
            raise ValueError("Unexpected quote history " + security)
        values[security] = frame
        sources.append(dict(source=security + "_prices", period=frame.index.max().date().isoformat(),
                            form="Equity or ETF", url=url, sha256=hashlib.sha256(raw_text).hexdigest()))
    return values, sources


def valuations(rolls, shares, weights, prices):
    """Common stock proxy and fixed opening holdings return decomposition."""
    ends = sorted(rolls.end.unique())
    if sorted(weights.opening_date.unique()) != ends:
        raise ValueError("Opening fund weights and accounting period mismatch")
    beginning, end = map(pd.Timestamp, ends)
    last = min(v.index.max() for v in prices.values())
    if end > last or beginning >= end:
        raise ValueError("No aligned end date for the reporting period")
    data, attribution = [], []
    for first_day, day in [(beginning, end), (end, last)]:
        if first_day >= day:
            continue
        frame = weights.loc[weights.opening_date == first_day.date().isoformat()].copy()
        frame["end"] = day.date().isoformat()
        for i, s in frame.security.items():
            p = prices[s]
            frame.loc[i, "total_return_pct"] = (p.loc[day, "adj"] / p.loc[first_day, "adj"] - 1) * 100
        frame["contribution_pp"] = frame.weight_pct * frame.total_return_pct / 100
        portfolio = prices["SPY"]
        frame["fund_total_return_pct"] = (portfolio.loc[day, "adj"] / portfolio.loc[first_day, "adj"] - 1) * 100
        attribution.append(frame[["opening_date", "end", "security", "weight_pct", "total_return_pct",
                                  "contribution_pp", "fund_total_return_pct"]])
    for firm in FIRMS:
        rep = shares[shares.ticker == firm].sort_values("period").iloc[-1]
        cap = rep.common_m * prices[firm].loc[last, "price"]
        if firm == "GOOGL":
            cap += rep.class_c_m * (prices["GOOG"].loc[last, "price"] - prices[firm].loc[last, "price"])
        price_move = (prices[firm].loc[end, "price"] / prices[firm].loc[beginning, "price"] - 1) * 100
        data.append(dict(ticker=firm, share_date=rep.share_date, market_date=last.date().isoformat(),
                         equity_value_m=cap, ttm_price_pct=price_move))
    return pd.DataFrame(data), pd.concat(attribution, ignore_index=True)


def combined(rolls, market, gdp):
    """Group ratios are ratios of sums. Group growth compares identical firms."""
    totals = rolls.groupby(["start", "end"], as_index=False)[list(FIELDS)].sum()
    totals["ticker"] = "FOUR"
    frame = pd.concat([rolls, totals], ignore_index=True).sort_values(["ticker", "end"])
    interval = frame.groupby("ticker")[["sales", "operating_profit", "net_income", "cash_capex",
                                        "operating_cash"]].pct_change(fill_method=None) * 100
    frame = frame.join(interval.add_suffix("_yoy_pct"))
    frame["cash_after_capex"] = frame.operating_cash - frame.cash_capex
    frame["net_borrowing"] = frame.debt_in - frame.debt_out + frame.debt_short_net
    frame["capex_to_sales_pct"] = frame.cash_capex / frame.sales * 100
    frame["capex_to_operating_cash_pct"] = frame.cash_capex / frame.operating_cash * 100
    denominator = totals.set_index("end").cash_capex
    frame["group_capex_share_pct"] = frame.cash_capex / frame.end.map(denominator) * 100
    frame["capex_change"] = frame.groupby("ticker").cash_capex.diff()
    increase = frame[frame.ticker == "FOUR"].set_index("end").capex_change
    frame["increment_share_pct"] = frame.capex_change / frame.end.map(increase) * 100
    market = market.copy()
    market.loc[len(market)] = dict(ticker="FOUR", market_date=market.market_date.max(),
                                   equity_value_m=market.equity_value_m.sum())
    market["end"] = frame.end.max()
    frame = frame.merge(market, on=["ticker", "end"], how="left", validate="one_to_one")
    frame["market_to_net_income_x"] = frame.equity_value_m / frame.net_income
    frame["market_to_operating_profit_x"] = frame.equity_value_m / frame.operating_profit
    for index, row in frame[frame.ticker == "FOUR"].iterrows():
        years = gdp[(gdp.period >= row.start) & (gdp.period <= row.end)]
        if len(years) != 4:
            raise ValueError("Need four quarters of contemporaneous US GDP")
        frame.loc[index, "us_nominal_gdp_m"] = years.value_m.mean()
    frame["global_capex_relative_to_us_gdp_pct"] = frame.cash_capex / frame.us_nominal_gdp_m * 100
    return frame


def macro(raw, cutoff, first, last):
    """Match BEA nominal GDP and private Census construction in current dollars."""
    text = receipt(raw, "GDP_0")
    if not all(v in text for v in ["| Series ID | GDP |", "| Units | Billions of Dollars |",
                                   "| Seasonal Adjustment | Seasonally Adjusted Annual Rate |"]):
        raise ValueError("GDP units or basis changed")
    vintage = re.search(r"Last Updated \| (\d{4}-\d\d-\d\d)", text)[1]
    pairs = re.findall(r"\| (\d{4}-\d\d-\d\d) \| ([\d.]+) \|", text)
    gdp = pd.DataFrame([(day, float(v) * 1000) for day, v in pairs if first <= day <= last],
                       columns=["period", "value_m"])
    gdp["source"] = "GDP"
    gdp["vintage"] = vintage
    census = receipt(raw, "CENSUS_0")
    cover = receipt(raw, "CENSUS_DATE_0")
    if "Seasonally Adjusted Annual Rate" not in census or "Millions of dollars" not in census:
        raise ValueError("Census units changed")
    release = re.search(r"([A-Za-z]+ \d{1,2}, \d{4})", cover)[1]
    vintage2 = pd.to_datetime(release, format="%B %d, %Y").date().isoformat()
    if max(vintage, vintage2) > cutoff.date().isoformat():
        raise ValueError("Remove post-cutoff data")
    columns = next(row for row in tables(census) if row[0] == "Type of Construction:")
    amounts = numeric(census, "Data center", 8)
    monthly = []
    for heading, value in zip(columns[1:], amounts):
        name = re.fullmatch(r"([A-Z][a-z]+ \d{4})[pr]?", heading)
        if name:
            day = pd.to_datetime(name[1], format="%b %Y").date().isoformat()
            monthly.append({"period":day, "value_m":value, "source":"CENSUS", "vintage":vintage2})
    series = pd.concat([gdp, pd.DataFrame(monthly)], ignore_index=True)
    sources = [dict(source="GDP", period=gdp.period.max(), filing_date=vintage,
                    form="BEA GDP, SAAR", url=source_url(text)),
               dict(source="CENSUS", period=monthly[0]["period"], filing_date=vintage2,
                    form="Census private construction, SAAR", url=source_url(census),
                    metadata_url=source_url(cover))]
    return series, sources


def obligations(raw, info):
    """Future payments on leases yet to commence. Never add these to capex."""
    rows = []
    for ticker in FIRMS:
        for suffix in ("Y", "Q"):
            code = ticker + "_" + suffix
            metadata = info[info.source == code].iloc[0]
            keys = sorted((raw / "index").glob(code + "_[0-9]*.txt"))
            text = "\n".join(p.read_text() for p in keys)
            if ticker == "AMZN":
                total_m = numeric(text, "Leases not yet commenced", 7)[-1]
                location = "Commitments, leases not yet commenced, total column"
            else:
                pattern, location = {
                    "MSFT": (r"additional leases, primarily for datacenters, that had not yet commenced of",
                             "Leases, additional datacenter leases subject to conditions"),
                    "GOOGL": (r"have not yet commenced with future lease payments of",
                              "Leases, future payments for uncommenced leases"),
                    "META": (r"These lease obligations were approximately",
                             "Commitments, operating and finance leases not yet commenced"),
                }[ticker]
                match = re.search(pattern + r"\s+\$\s*([\d,.]+) billion", text, re.I)
                if not match:
                    raise ValueError("Missing commitment " + code)
                total_m = parse_usd(match[1]) * 1000
            rows.append(dict(ticker=ticker, end=metadata.period, source=code,
                             uncommenced_lease_m=total_m, locator=location))
    return pd.DataFrame(rows)


def supplier(raw):
    """Separate fiscal calendar. Preserve NVIDIA's actual 52/53-week dates."""
    receipts, facts = [], []
    for suffix in ("Q", "K", "Y"):
        key = "NVDA_" + suffix
        offset = INDEX[key][1][0]
        text = receipt(raw, f"{key}_{offset}")
        receipt_row = filing_info(raw, key, text)
        receipts.append(receipt_row)
        if suffix == "Q":
            cover = re.search(r"outstanding as of ([A-Z][a-z]+ \d{1,2}, \d{4}), was ([\d.]+) billion", text)
            share_date = pd.to_datetime(cover[1], format="%B %d, %Y").date().isoformat()
            common_m = parse_usd(cover[2]) * 1000
        width = 3 if suffix == "K" else 4
        columns = [0, 1] if suffix == "K" else [2, 3]
        for j, position in enumerate(columns):
            facts.append(dict(source=key, comparator=j, sales=numeric(text, "Revenue", width)[position],
                              operating_profit=numeric(text, "Operating income", width)[position],
                              net_income=numeric(text, "Net income", width)[position]))
    frame = pd.DataFrame(facts)
    frame["share_date"] = share_date
    frame["common_m"] = common_m
    return receipts, frame


def supplier_analysis(inputs, sources, prices, asof):
    rows = []
    report_date = dict(zip(sources.source, sources.period))
    cols = ["sales", "operating_profit", "net_income"]
    for j, label in [(1, "NVDA_Y"), (0, "NVDA_Q")]:
        annual = inputs[(inputs.source == "NVDA_K") & (inputs.comparator == j)].iloc[0]
        ytd = inputs[inputs.source == label].sort_values("comparator").reset_index(drop=True)
        values = {k: annual[k] + ytd.loc[0, k] - ytd.loc[1, k] for k in cols}
        rows.append(dict(end=report_date[label], **values))
    out = pd.DataFrame(rows)
    out.loc[1, "share_date"] = inputs.share_date.iloc[0]
    out.loc[1, "market_date"] = asof.date().isoformat()
    cap = prices["NVDA"].loc[asof, "price"] * inputs.common_m.iloc[0]
    out.loc[1, "equity_value_m"] = cap
    out.loc[1, "market_to_net_income_x"] = cap / out.loc[1, "net_income"]
    for k in cols:
        out[k + "_yoy_pct"] = out[k].pct_change(fill_method=None) * 100
    return out


def equity_event(raw):
    text = receipt(raw, "META_FWD_0")
    filing = filing_info(raw, "META_FWD", text)
    close = re.search(r"Depositary Shares Offering closed on ([A-Z][a-z]+ \d{1,2}, \d{4})", text)
    agreement = re.search(r"issue and sell ([\d,]+) Series A depositary shares.+?a 1/(\d+)th interest"
                          r".+?liquidation preference \$([\d,.]+) per share", text)
    forward = re.search(r"initially relating to an aggregate of ([\d,]+) shares", text)
    if "will not initially receive any proceeds" not in text:
        raise ValueError("Check settlement of Meta forward")
    return filing, pd.DataFrame([dict(
        source="META_FWD", closed=pd.to_datetime(close[1], format="%B %d, %Y").date().isoformat(),
        base_liquidation_preference_m=parse_usd(agreement[1])*parse_usd(agreement[3])/int(agreement[2])/1e6,
        initial_forward_shares_m=parse_usd(forward[1])/1e6)])


def valuation_context(raw, info):
    """Do not subtract pre-tax gains directly from after-tax earnings."""
    rows = []
    specs = (
        ("AMZN", "Upward adjustments relating to equity investments in private companies",
         "Private-company upward marks", 4),
        ("GOOGL", "Unrealized net gain (loss) on non-marketable equity securities "
         "accounted for under the measurement alternative", "Unrealized non-marketable equity marks", 4),
        ("GOOGL", "Proceeds from issuance of common stock, net of costs", "Common equity proceeds", 2),
        ("GOOGL", "Proceeds from issuance of mandatory convertible preferred stock, net of costs",
         "Mandatory convertible proceeds", 2),
        ("META", "Provision for income taxes", "Tax provision", 4),
    )
    for ticker, label, measure, width in specs:
        key = ticker + "_Q"
        full = "\n".join(receipt(raw, f"{key}_{off}") for off in INDEX[key][1])
        values = numeric(full, label, width)[-2:]
        earnings = numeric(full, "Income before income taxes", 4)[-2:]
        end = pd.Timestamp(info.loc[info.source == key, "period"].item())
        if ticker == "META":
            values, earnings = values[::-1], earnings[::-1]
        for i, (x, pre) in enumerate(zip(values, earnings)):
            day = end - pd.DateOffset(years=1-i)
            rows.append(dict(ticker=ticker, source=key, months=9, end=day.date().isoformat(),
                             measure=measure, usd_m=x, filing_label=label,
                             pretax_m=pre if width == 4 else None))
    return pd.DataFrame(rows)


def extract(raw, cutoff):
    for key, (url, offsets) in INDEX.items():
        for offset in offsets:
            if source_url(receipt(raw, f"{key}_{offset}")) != url:
                raise ValueError("Unexpected public document " + key)
    sources, facts, shares = filing_receipts(raw)
    series = ttm(facts)
    # Amazon also publishes outright trailing-year cash flows in the latest
    # quarter. Reconcile them to the two independently bridged annual results.
    check = series[series.ticker == "AMZN"].sort_values("end")
    q = receipt(raw, "AMZN_Q_0")
    for name, field, sign in (
        ("Purchases of property and equipment", "cash_capex", -1),
        ("Net cash provided by (used in) operating activities", "operating_cash", 1),
        ("Net cash provided by (used in) financing activities", "net_financing", 1),
        ("Net income", "net_income", 1),
    ):
        if not np.array_equal(numeric(q, name, 6)[-2:] * sign, check[field].values):
            raise ValueError("Amazon trailing-year reconciliation failed for " + field)
    reporting = sources.copy()
    fund0, weights0 = portfolio_snapshot(raw, "SPY")
    fund1, weights1 = portfolio_snapshot(raw, "SPY_END")
    supplier_src, supplier_data = supplier(raw)
    event, event_data = equity_event(raw)
    macro_data, macro_src = macro(raw, cutoff, series.start.min(), series.end.max())
    reporting = pd.concat([reporting, pd.DataFrame([fund0, fund1, *supplier_src, event, *macro_src])],
                          ignore_index=True)
    if max(reporting.filing_date) > cutoff.date().isoformat():
        raise ValueError("Future-dated release")
    archives = []
    for key in reporting.source:
        paths = [raw / "index" / f"{key}_{off}.txt" for off in INDEX[key][1]]
        more = list((raw / "index").glob(key + "_IDX_0.txt"))
        if key == "CENSUS":
            more.append(raw / "index" / "CENSUS_DATE_0.txt")
        if not paths:
            raise ValueError("Missing text for " + key)
        for path in paths + more:
            archives.append(dict(source=key, name=path.stem, bytes=path.stat().st_size,
                                 sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    return {
        "ai_filing_flows":facts, "ai_share_counts":shares,
        "ai_lease_commitments":obligations(raw, reporting),
        "ai_valuation_context":valuation_context(raw, reporting),
        "ai_fund_weights":pd.concat([weights0, weights1], ignore_index=True),
        "ai_macro_inputs":macro_data, "ai_nvda_flows":supplier_data, "ai_post_quarter":event_data,
        "ai_public_sources":reporting, "ai_excerpt_hashes":pd.DataFrame(archives),
    }


def write_table(frame, file):
    frame.to_csv(file, index=False, float_format="%.12g")


def read_inputs(path):
    keys = ("ai_public_sources", "ai_share_counts", "ai_filing_flows", "ai_fund_weights", "ai_macro_inputs",
            "ai_lease_commitments", "ai_nvda_flows", "ai_post_quarter", "ai_excerpt_hashes",
            "ai_valuation_context")
    return {k:pd.read_csv(path / (k + ".csv")) for k in keys}


def build(raw: Path, output: Path, cutoff: pd.Timestamp, fetch=False, inputs=None):
    cutoff = pd.Timestamp(cutoff)
    cutoff = cutoff.tz_localize("UTC") if cutoff.tz is None else cutoff.tz_convert("UTC")
    output = Path(output)
    raw = Path(raw)
    initial = read_inputs(inputs) if inputs else extract(raw, cutoff)
    sources = initial["ai_public_sources"]
    if sources.filing_date.max() > cutoff.date().isoformat():
        raise ValueError("Calendar cutoff precedes source publication")
    flows = ttm(initial["ai_filing_flows"])
    weights = initial["ai_fund_weights"]
    quotes_in, market_sources = quotes(raw, cutoff, flows.end.min(), fetch)
    opening = weights[weights.opening_date == flows.end.min()].copy()
    closing = weights[weights.opening_date == flows.end.max()].copy()
    if len(opening) != len(SECURITIES)-1 or len(closing) != len(opening):
        raise ValueError("Missing fund positions")
    for row in weights.itertuples():
        security_close = quotes_in[row.security].loc[pd.Timestamp(row.opening_date), "price"]
        if abs(security_close * row.held_shares / row.holding_usd - 1) > .002:
            raise ValueError(f"Fund price mismatch {row.opening_date} {row.security}")
    weights["weight_pct"] = weights.holding_usd / weights.net_assets_usd * 100
    market, attribution = valuations(flows, initial["ai_share_counts"], weights, quotes_in)
    gdp = initial["ai_macro_inputs"].query("source == 'GDP'")
    result = combined(flows, market, gdp)
    asof = pd.Timestamp(market.market_date.max())
    chip = supplier_analysis(initial["ai_nvda_flows"], sources, quotes_in, asof)
    file_tables = {**initial, "ai_ttm":result, "ai_equity_contribution":attribution,
                   "ai_market_sources":pd.DataFrame(market_sources), "ai_supplier":chip}
    report = document(file_tables, cutoff)
    output.mkdir(parents=True, exist_ok=True)
    (output / "ai_inputs").mkdir(exist_ok=True)
    for name, frame in file_tables.items():
        dest = output / "ai_inputs" if name in initial else output
        write_table(frame, dest / (name + ".csv"))
    (output / "ai_spend.md").write_text(report)
    return result


def usd(millions):
    sign = "−" if millions < 0 else ""
    return f"{sign}" + "$" + f"{abs(millions)/1000:,.1f}bn"


def document(tables_by_name, cutoff):
    t = tables_by_name
    src = t["ai_public_sources"].set_index("source")
    series = t["ai_ttm"]
    dates = sorted(series.end.unique())
    now, old = [series[series.end == d].set_index("ticker") for d in dates[::-1]]
    n, o = now.loc["FOUR"], old.loc["FOUR"]
    leases = t["ai_lease_commitments"].pivot(index="ticker", columns="end", values="uncommenced_lease_m")
    chip = t["ai_supplier"].iloc[-1]
    financing = t["ai_post_quarter"].iloc[0]
    macro_df = t["ai_macro_inputs"]
    start = pd.Timestamp(dates[-1]).to_period("Q").start_time.date().isoformat()
    gdp = macro_df[(macro_df.source == "GDP") & (macro_df.period == start)].iloc[0]
    us = macro_df[macro_df.source == "CENSUS"].sort_values("period")
    us_period = us[(us.period >= start) & (us.period <= dates[-1])]
    if len(us_period) != 3:
        raise ValueError("Domestic capex scale needs exact quarterly matching")
    construction = us_period.value_m.mean()
    last_month = us.iloc[-1]
    previous_month = (pd.Timestamp(last_month.period) - pd.DateOffset(years=1)).date().isoformat()
    annual_change = (last_month.value_m / us.loc[us.period == previous_month, "value_m"].iloc[0] - 1) * 100
    attribution = t["ai_equity_contribution"]
    aligned = attribution[(attribution.end == dates[-1]) & (attribution.security != "NVDA")]
    vendor = attribution[(attribution.end == dates[-1]) & (attribution.security == "NVDA")].iloc[0]
    closing = t["ai_fund_weights"].query("security != 'NVDA'").groupby("opening_date").weight_pct.sum()
    buyer = now.loc[list(FIRMS)]
    big = buyer.cash_capex.nlargest(2)
    deficit = buyer.loc[buyer.cash_after_capex < 0].index.tolist()
    gap_note = ("Cash purchases exceeded operating cash flow at " + " and ".join(deficit) + "."
                if deficit else "Each buyer covered cash purchases with operating cash flow.")
    group_contribution = aligned.contribution_pp.sum()
    total_return = aligned.fund_total_return_pct.iloc[0]
    biggest = buyer.capex_change.idxmax()
    label = pd.Timestamp(dates[-1]).to_period("Q")
    context = t["ai_valuation_context"].pivot(index="measure", columns="end", values="usd_m")
    amazon_mark = context.loc["Private-company upward marks", dates[-1]]
    alphabet_mark = context.loc["Unrealized non-marketable equity marks", dates[-1]]
    tax = context.loc["Tax provision"]
    issues = context.loc[["Common equity proceeds","Mandatory convertible proceeds"], dates[-1]]
    since = attribution[attribution.opening_date == dates[-1]]
    update = []
    if not since.empty:
        post = since.loc[since.security != "NVDA", "contribution_pp"].sum()
        vendor_post = since.loc[since.security == "NVDA", "contribution_pp"].item()
        update = [
            f"From {dates[-1]} to {n.market_date}, SPY returned {since.fund_total_return_pct.iloc[0]:+.2f}%. "
            f"Using the new opening weights, the four buyers contributed {post:+.2f} points "
            f"and NVIDIA {vendor_post:+.2f} points.", "",
        ]
    lines = [
        "# AI infrastructure spending and financing", "",
        f"**{label} reporting window.** Four infrastructure buyers spent **{usd(n.cash_capex)}** "
        f"on property and equipment in cash over the twelve months to {dates[-1]}, "
        f"{n.cash_capex_yoy_pct:+.1f}% year on year. Operating cash flow changed "
        f"{n.operating_cash_yoy_pct:+.1f}%. Cash left after purchases moved from "
        f"{usd(o.cash_after_capex)} to **{usd(n.cash_after_capex)}**. "
        f"{gap_note}", "",
        "This measures the global businesses of four large US buyers of computing infrastructure. "
        "Cash purchases also fund warehouses, offices and other activities. The filings do not "
        "isolate a common AI-only numerator.", "",
        "## Funding and concentration", "",
        "USD billions. The last two columns show cash capex as a share of sales and of operating cash flow.", "",
        "| Buyer | Cash capex | YoY | Operating cash | Cash left | Net debt raised¹ | Sales % | OCF % |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for ticker in [*FIRMS, "FOUR"]:
        q = now.loc[ticker]
        lines.append(f"| {ticker} | {q.cash_capex/1000:.1f} | {q.cash_capex_yoy_pct:+.0f}% | "
                     f"{q.operating_cash/1000:.1f} | {q.cash_after_capex/1000:+.1f} | "
                     f"{q.net_borrowing/1000:+.1f} | {q.capex_to_sales_pct:.1f} | "
                     f"{q.capex_to_operating_cash_pct:.1f} |")
    lines.extend([
        "", f"One year earlier the two ratios were {o.capex_to_sales_pct:.1f}% and "
        f"{o.capex_to_operating_cash_pct:.1f}%. {' and '.join(big.index)} accounted for "
        f"{big.sum()/n.cash_capex*100:.1f}% of spending. {biggest} alone supplied "
        f"{now.loc[biggest, 'increment_share_pct']:.1f}% of the dollar increase.", "",
        f"¹ Reported cash borrowing less repayments moved from {usd(o.net_borrowing)} to "
        f"{usd(n.net_borrowing)}. Net financing cash flow, including buybacks, dividends and equity, "
        f"moved from {usd(o.net_financing)} to {usd(n.net_financing)}. These are "
        "company-wide cash flows. The statements do not assign proceeds to specific projects. "
        f"[Alphabet]({src.loc['GOOGL_Q','url']}) raised {usd(issues.iloc[0])} from common stock and "
        f"{usd(issues.iloc[1])} from mandatory convertibles in the nine months through {dates[-1]}.", "",
        f"Uncommenced lease payments across the four went from {usd(leases[dates[0]].sum())} "
        f"to **{usd(leases[dates[1]].sum())}**. This gross sum spans multiple years, includes "
        "infrastructure beyond AI and can include contingent commitments. "
        "The [issuer breakdown](ai_inputs/ai_lease_commitments.csv) "
        "keeps those obligations separate from current spending and recognized debt.", "",
        f"After quarter end, [Meta]({src.loc['META_FWD','url']}) closed a mandatory convertible "
        f"preferred issue on {financing.closed} with {usd(financing.base_liquidation_preference_m)} "
        "of base liquidation preference before any overallotment. A separate forward covered "
        f"{financing.initial_forward_shares_m:.0f}m shares initially and supplied no initial cash to Meta.", "",
        "## Domestic scale", "",
        f"The [Census construction survey]({src.loc['CENSUS','url']}) reports private US data centers "
        f"at a {usd(construction)} annual rate in {label}, **{construction/gdp.value_m*100:.2f}%** "
        f"of matching [BEA nominal GDP]({src.loc['GDP','url']}). {last_month.period[:7]} was "
        f"{annual_change:+.1f}% year on year. This domestic measure includes other builders and "
        "focuses on construction. It excludes most movable servers and accelerator purchases.", "",
        f"Global cash purchases by these four businesses alone were equivalent in size to "
        f"{n.global_capex_relative_to_us_gdp_pct:.2f}% of trailing US GDP versus "
        f"{o.global_capex_relative_to_us_gdp_pct:.2f}% previously. Their overseas spending makes "
        "that ratio unsuitable as a US GDP contribution. The two measures overlap.", "",
        "## Earnings, valuation and index concentration", "",
        f"Price changes run from {dates[0]} to {dates[1]} for the reporting interval. "
        f"Equity value / trailing GAAP net income uses the {n.market_date} US close.", "",
        "| Buyer | Sales YoY | Operating profit YoY | Net income YoY | Price | Equity / net |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for ticker in FIRMS:
        q = now.loc[ticker]
        lines.append(f"| {ticker} | {q.sales_yoy_pct:+.1f}% | {q.operating_profit_yoy_pct:+.1f}% | "
                     f"{q.net_income_yoy_pct:+.1f}% | {q.ttm_price_pct:+.1f}% | {q.market_to_net_income_x:.1f}× |")
    lines.extend([
        "", f"Group operating profit changed {n.operating_profit_yoy_pct:+.1f}% against "
        f"{n.net_income_yoy_pct:+.1f}% for net income. The four traded at a combined "
        f"{n.market_to_net_income_x:.1f}× trailing net income on the closing-price snapshot.", "",
        f"**Why the multiples need care.** In the nine months to {dates[-1]}, "
        f"[Amazon]({src.loc['AMZN_Q','url']}) reported {usd(amazon_mark)} in upward adjustments "
        f"to private investments. [Alphabet]({src.loc['GOOGL_Q','url']}) recorded "
        f"{usd(alphabet_mark)} of net unrealized gains on non-marketable equities. "
        "Both enter pre-tax earnings. "
        f"[Meta’s]({src.loc['META_Q','url']}) nine-month tax provision fell from "
        f"{usd(tax.iloc[0])} to {usd(tax.iloc[1])}. The [filing lines](ai_inputs/ai_valuation_context.csv) "
        "show why the operating comparison matters.", "",
        f"The four buyers’ combined weight in SPY moved from {closing.iloc[0]:.2f}% to "
        f"{closing.iloc[-1]:.2f}%. Holding their starting weights fixed, they contributed "
        f"**{group_contribution:+.2f} percentage points** of the fund’s {total_return:+.2f}% total "
        f"return over the reporting interval. [NVIDIA]({src.loc['NVDA_Q','url']}) added "
        f"{vendor.contribution_pp:+.2f} points separately.", "", *update,
        f"NVIDIA is a supplier and sits outside the buyer totals. Its fiscal trailing year to "
        f"{chip.end} saw sales {chip.sales_yoy_pct:+.1f}%, operating profit "
        f"{chip.operating_profit_yoy_pct:+.1f}% and net income {chip.net_income_yoy_pct:+.1f}% "
        f"year on year. Equity value / net income was {chip.market_to_net_income_x:.1f}×. "
        "Adding supplier revenue to buyer capex would count some of the same investment twice.", "",
        "## Scope and source trail", "",
        f"- **Information cutoff** {cutoff.isoformat()}. Each statement and its SEC filing date "
        "appear in [the public-source ledger](ai_inputs/ai_public_sources.csv). "
        "The latest reported fiscal year plus year-to-date less the prior comparable period gives "
        "each rolling year. Microsoft closes its fiscal year in June. The other buyers close in December.",
        "- **Cash capex** uses gross additions or purchases of property and equipment before sales "
        "or incentives. It excludes finance-lease additions and principal repayments. A company’s own "
        "free cash flow or headline capex can therefore differ. Net debt issuance includes Amazon’s "
        "combined short-term debt and other line. It excludes lease principal as a separate add-on.",
        "- **Valuation** uses closing prices and the latest quarterly filing’s common share counts. "
        "Alphabet Class C uses GOOG. Unquoted Class B uses the Class A price for Alphabet and Meta. "
        "Subsequent share changes and preferred conversions are excluded. Net income includes "
        "non-operating items. NVIDIA discloses rounded cover counts.",
        f"- **Concentration** uses SPY [opening]({src.loc['SPY','url']}) and "
        f"[closing]({src.loc['SPY_END','url']}) annual reports. Starting weights times adjusted security "
        "returns approximate contribution. Rebalancing and tracking differences remain. "
        "Both listed Alphabet classes count once each. The filed holdings and their market values "
        "cross-check opening and closing prices within 20 bp. See [security returns](ai_equity_contribution.csv).",
        "- **GDP basis** uses the mean of four nominal quarterly annual rates. The domestic calculation "
        "takes the average of three monthly annual rates divided by the matching quarterly annual rate.",
        "- **Units** in the CSVs are USD millions for statement amounts, millions for issuer share "
        "counts and USD for the fund holdings. Returns are percentages and contributions are percentage points. "
        "Blank fields indicate unavailable or inapplicable comparisons.",
        "- **Rebuild** using [ai_spend.py](../code/ai_spend.py). The published input receipts keep selected "
        "statement amounts, filing URLs and extraction digests. Raw SEC text and market histories stay "
        "outside Git. The market refresh uses the same filings until the statement inputs are renewed. "
        "From the repository root, change the cutoff for a new market snapshot.", "",
        "```bash",
        "python research/c04/code/ai_spend.py --inputs research/c04/phase4/ai_inputs "
        f"--cutoff {cutoff.isoformat()} --raw ../c04-private/ai_spend --output ../c04-private/ai_report --fetch",
        "```",
        "", "[Financial bridge](ai_ttm.csv) · [Supplier](ai_supplier.csv) · "
        "[Market source ledger](ai_market_sources.csv) · [Statement inputs](ai_inputs/ai_filing_flows.csv)", "",
    ])
    return "\n".join(lines).replace("$", r"\$")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--raw", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--cutoff", type=pd.Timestamp, required=True)
    cli.add_argument("--inputs", type=Path, help="Directory containing published ai_inputs files")
    cli.add_argument("--fetch", action="store_true", help="Download missing daily equity and ETF data")
    args = cli.parse_args()
    result = build(args.raw, args.output, args.cutoff, args.fetch, args.inputs)
    print(result[["ticker", "end", "sales", "cash_capex", "operating_cash"]].to_string(index=False))
