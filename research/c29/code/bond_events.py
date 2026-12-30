"""Dated central bank operations and bond extension calendar. No auction outcome is used to forecast its own day."""

from __future__ import annotations
from datetime import date, datetime
from io import BytesIO
import re

from bs4 import BeautifulSoup
import holidays
import openpyxl
import pandas as pd
import QuantLib as ql

from providers import OUT, get
from anchors import GIT, FIELDS, row, FROM, UNTIL

BOE = "https://www.bankofengland.co.uk/"
APF = BOE + "-/media/boe/files/markets/asset-purchase-facility/"
NOTICES = BOE + "markets/market-notices/"
RBA = "https://www.rba.gov.au/"
AU = RBA + "mkt-operations/announcements/"
AUREVIEW = RBA + "monetary-policy/reviews/bond-purchase-program/"
END = RBA + "media-releases/2022/mr-22-02.html"
AUFINAL = AU + "long-dated-open-market-operations-results.html"
QL = GIT + "lballabio/QuantLib/v1.44/ql/time/calendars/"
INDEX = "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7601879"
SALES = """2022/october/asset-purchase-facility-gilt-sales-market-notice-20-october-2022
2022/december/asset-purchase-facility-gilt-sales-market-notice-16-december-2022
2023/march/apf-gilt-sales-market-notice-24-march-2023
2023/june/apf-gilt-sales-market-notice-23-june-2023
2023/september/apf-gilt-sales-market-notice-1-sept-2023
2023/september/apf-gilt-sales-schedule-market-notice-21-september-2023
2023/december/apf-gilt-sales-market-notice-15-december-2023
2024/march/apf-gilt-sales-market-notice-22-march-2024
2024/june/apf-gilt-sales-market-notice-21-june-2024
2024/apf-gilt-sales-market-notice-19-september-2024
2024/december/apf-gilt-sales-market-notice-20-december-2024
2025/march/apf-gilt-sales-market-notice-21-march-2025
2025/april/apf-gilt-sales-market-notice-10-april-2025
2025/june/apf-gilt-sales-market-notice-20-june-2025
2025/september/apf-gilt-sales-market-notice-18-september-2025
2025/december/apf-gilt-sales-market-notice-19-december-2025
2026/january/apf-gilt-sales-market-notice-8-january-2026
2026/march/apf-gilt-sales-market-notice-20-march-2026
2026/june/apf-gilt-sales-market-notice-19-june-2026"""
PAUSE = NOTICES + "2026/asset-purchase-facility-gilt-sales-market-notice-17-september-2026"


def business(calendar, d):
    return calendar.isBusinessDay(ql.Date(d.day, d.month, d.year))


def calendar_sources():
    assert ql.__version__ == "1.44"
    return {
        "US10Y": ("USD", "unitedstates", ql.UnitedStates(ql.UnitedStates.GovernmentBond)),
        "UK10Y": ("GBP", "unitedkingdom", ql.UnitedKingdom(ql.UnitedKingdom.Settlement)),
        "DE10Y": ("EUR", "germany", ql.Germany(ql.Germany.Eurex)),
        "JP10Y": ("JPY", "japan", ql.Japan()),
        "NZ10Y": ("NZD", "newzealand", ql.NewZealand()),
        "CA10Y": ("CAD", "canada", ql.Canada(ql.Canada.Settlement)),
        "AU10Y": ("AUD", "australia", ql.Australia()),
    }


def extension():
    for symbol, (cc, name, cal) in calendar_sources().items():
        link = QL + name + ".cpp"
        get(link)
        for d in pd.date_range(FROM, "2027-02-28", freq="ME"):
            while not business(cal, d):
                d -= pd.Timedelta(days=1)
            if d.date() <= UNTIL:
                yield row(
                    "index_extension",
                    cc,
                    1,
                    d,
                    "Month-end duration demand | " + symbol,
                    link + "|" + INDEX,
                    "Local last bond business day. Common extension proxy. Actual benchmark duration "
                    "change and exact index fixing time not published here.",
                    family="bonds",
                    asset="bond",
                    market=symbol,
                    flow_status="rule",
                )


def uk_sales():
    get(PAUSE)
    records = {}
    flat = {"2022-10-20": 750, "2022-12-16": 650, "2023-03-24": 770, "2023-06-23": 790}
    for path in SALES.splitlines():
        url = NOTICES + path
        doc = BeautifulSoup(get(url), "lxml")
        heading = doc.select_one("h1").get_text(" ", strip=True)
        pub = pd.Timestamp(re.search(r"\d{1,2} [A-Za-z]+ 20\d\d", heading)[0])
        day = pub.date().isoformat()
        t = pd.read_html(BytesIO(get(url)), encoding="utf-8")[0]
        for cells in t.itertuples(index=False, name=None):
            text = str(cells[0]).strip()
            dt = re.search(r"(\d{1,2})\s*([A-Za-z]+)", text)
            if not dt:
                continue
            when = datetime.strptime(f"{dt[1]} {dt[2]} {pub.year + int(pub.month == 12)}", "%d %B %Y")
            if when <= pub:
                continue
            d = when.date().isoformat()
            sector = str(cells[1]).strip().lower()
            m = re.search(r"(\d+)\s*m", str(cells[2]), re.I) if len(cells) > 2 else None
            planned = int(m[1]) if m else flat.get(day)
            if d not in records or records[d][3] != sector:
                records[d] = (day, url, planned, sector)
            elif planned and planned != records[d][2]:
                # Keep the original notice date but gate the amended quantity separately.
                records[d] = (records[d][0], records[d][1] + "|" + url, planned, sector, day)
    return records


def uk_buys():
    periods = [
        ("2016-01-14", "2016-01-25", "2016-02-03", "012", 1400),
        ("2016-08-04", "2016-08-08", "2016-11-02", "012", 1170),
        ("2016-11-03", "2016-11-07", "2017-02-01", "012", 1000),
        ("2020-06-18", "2020-06-23", "2020-08-06", "13", 3453),
        ("2020-08-06", "2020-08-10", "2020-12-16", "012", 1473),
        ("2020-12-17", "2021-01-04", "2021-02-03", "012", 1480),
        ("2021-02-04", "2021-02-08", "2021-03-17", "012", 1480),
        ("2021-03-18", "2021-03-22", "2021-05-05", "012", 1480),
        ("2021-05-06", "2021-05-10", "2021-08-04", "012", 1147),
        ("2021-08-05", "2021-08-09", "2021-12-15", "012", 1147),
    ]
    moves = {
        "2016-11-23": "2016-11-24",
        "2020-08-31": "2020-09-03",
        "2021-04-05": "2021-04-08",
        "2021-05-03": "2021-05-06",
        "2021-05-31": "2021-06-03",
        "2021-08-30": "2021-09-02",
    }
    records = {}
    for day, start, end, weekdays, amount in periods:
        t = pd.Timestamp(day)
        month = t.strftime("%B").lower()
        suffix = ("market-notice-" if t.year == 2016 else "") + month + "-" + str(t.year)
        url = (
            NOTICES
            + str(t.year)
            + "/"
            + (month + "/" if t.year == 2021 else "")
            + "asset-purchase-facility-gilt-purchases-"
            + suffix
        )
        get(url)
        for d in pd.date_range(start, end):
            iso = d.date().isoformat()
            if (
                str(d.weekday()) not in weekdays
                or iso == "2016-08-29"
                or "2016-12-19" <= iso < "2017-01-09"
            ):
                continue
            records[moves.get(iso, iso)] = (day, url, 1052 if iso == "2016-11-08" else amount, "APF")
    return records


def apf():
    for side, file, schedule in [
        ("buy", "gilt-purchase-operational-results.xlsx", uk_buys()),
        ("sale", "gilt-sales-time-series.xlsx", uk_sales()),
    ]:
        url = APF + file
        workbook = openpyxl.load_workbook(BytesIO(get(url, timeout=100)), data_only=True, read_only=True)
        records = []
        for values in workbook.worksheets[0].iter_rows(min_row=3, max_col=8, values_only=True):
            r = values[1:] if side == "sale" else values
            if (
                isinstance(r[0], datetime)
                and isinstance(r[1], datetime)
                and r[0].date() <= date(2026, 12, 26)
            ):
                records.append([r[0].date().isoformat(), r[1].date().isoformat(), r[2], r[5], r[6]])
        book = pd.DataFrame(records, columns=["date", "settlement", "isin", "cash", "nominal"])
        assert not book.duplicated(["date", "isin"]).any()
        for (d, settlement), g in book.groupby(["date", "settlement"]):
            assert d <= settlement and (pd.Timestamp(settlement) - pd.Timestamp(d)).days <= 10
            leg = schedule.pop(d, ("", "", None, ""))
            amount = round(pd.to_numeric(g.cash, errors="raise").sum() * 1e6, 2)
            # Full operation by cash day, not one independent case per gilt.
            for settle in (False, True):
                day = settlement if settle else d
                known = d if settle else leg[0]
                kind = "cb_" + side + ("_settlement" if settle else "")
                yield row(
                    kind,
                    "GBP",
                    1 if side == "buy" else -1,
                    day,
                    "BoE APF | " + ("settlement " if settle else "auction ") + d,
                    url,
                    "Proceeds allocated, GBP. Settlement is the same cash. "
                    "Operation date not backdated without a prior market notice. UK 10y benchmark.",
                    family="bonds",
                    market="UK10Y",
                    asset="bond",
                    amount=amount,
                    unit="GBP",
                    known=known,
                    how=("by" if settle else "exact") if known else "post",
                    known_source=url if settle else leg[1],
                    scale_basis="gross",
                    metric_known=d,
                    planned_amount=leg[2] * 1e6 if leg[2] else "",
                    planned_known=(leg[4] if len(leg) == 5 else leg[0]) if leg[2] else "",
                    amount_type="allocated proceeds",
                    flow_status="reported",
                    event_id=f"apf_{kind}_{d}_{settlement}",
                )
        for d, leg in schedule.items():
            # These include displaced announcements, notably 9 March 2026.
            yield row(
                "cb_superseded",
                "GBP",
                0,
                d,
                "BoE APF | unmatched earlier schedule",
                leg[1],
                "Scheduled date without a matching operation sheet row. Never score as an execution.",
                family="bonds",
                market="UK10Y",
                asset="bond",
                amount=leg[2] * 1e6 if leg[2] else "",
                unit="GBP",
                known=leg[0],
                how="exact",
                metric_known=leg[0],
                flow_status="unmatched notice",
            )


def australian():
    nov = AU + "rba-purchases-of-government-securities-2020-11.html"
    mar = AU + "rba-purchases-of-government-securities-2021-03.html"
    jul = AU + "rba-purchases-of-government-securities-2021-07.html"
    sep = RBA + "media-releases/2021/mr-21-19.html"
    for u in (nov, mar, jul, sep, END, AUREVIEW):
        get(u)
    closing = pd.read_html(BytesIO(get(AUFINAL)))[0]
    total = pd.to_numeric(closing.iloc[:, 3]).sum() * 1e6
    nsw = holidays.Australia(subdiv="NSW", years=[2020, 2021, 2022])
    # Only the Commonwealth leg. Omit the uncertain summer pause around New Year 2022.
    for t in pd.date_range("2020-11-05", "2022-02-10"):
        d = t.date().isoformat()
        if (
            t.weekday() not in (0, 3)
            or t.date() in nsw
            or d == "2021-08-02"
            or "2020-12-24" <= d <= "2021-01-07"
            or "2021-12-20" <= d <= "2022-01-09"
        ):
            continue
        src, known = (nov, "2020-11-03") if d < "2021-04-01" else (mar, "2021-03-02")
        if d >= "2021-09-06":
            src, known = (jul, "2021-07-06") if d <= "2021-11-11" else (jul + "|" + sep, "2021-09-07")
        if d == "2022-02-10":
            src += "|" + END + "|" + AUFINAL
        yield row(
            "cb_buy",
            "AUD",
            1,
            d,
            "RBA | scheduled Commonwealth purchases",
            src,
            "AGS only. Monday/Thursday rule, not fills. Earlier size indicative. "
            "September changeover date not used for sizes until Board confirmation. AU 10y benchmark.",
            family="bonds",
            market="AU10Y",
            asset="bond",
            amount=1600000000 if d > "2021-09-07" else (2000000000 if d < "2021-09-01" else ""),
            unit="AUD",
            known=known,
            how="rule",
            scale_basis="gross",
            metric_known=known,
            flow_status="indicative schedule",
            amount_type="indicative per auction" if d < "2021-09-01" else "planned per auction",
        )
    yield row(
        "cb_buy_settlement",
        "AUD",
        1,
        "2022-02-14",
        "RBA | last settlement",
        AUFINAL,
        "Aggregate face amount bought on 10 February, same cash as final operation.",
        family="bonds",
        market="AU10Y",
        asset="bond",
        amount=total,
        unit="AUD",
        known="2022-02-10",
        how="by",
        scale_basis="gross",
        metric_known="2022-02-10",
        flow_status="reported",
    )


def more_operations():
    from providers import MESA

    src = MESA + "history/jpy/boj_ops_v04.csv"
    units = MESA + "ingest/ops_jpy.py"
    assert b"100 million" in get(units)
    operations = pd.read_csv(BytesIO(get(src)), dtype=str).fillna("")
    bonds = operations[operations.kind == "jgb_purch"]
    tenors = {
        "up to 1 year": "JP1Y",
        "more than 1 year": "JP2Y",
        "more than 3 year": "JP4Y",
        "more than 5 year": "JP7Y",
        "more than 10 years": "JP20Y",
        "more than 25 years": "JP30Y",
        "inflation-indexed": "JP10Y_LINKED",
    }
    for i, x in bonds.iterrows():
        market = next(k for text, k in tenors.items() if text in x.instrument_en)
        for kind, d in [("cb_buy", x.date), ("cb_buy_settlement", x.start)]:
            if not d:
                continue
            yield row(
                kind,
                "JPY",
                1,
                d,
                "BoJ | " + x.instrument_en,
                src + "|" + units,
                "Offer on " + x.date + ". Allocated face in units of JPY 100m. First schedule and "
                "result timestamps unavailable. Tenor proxy. Settlement repeats the same operation.",
                event_id=f"boj_{kind}_{market}_{i}",
                family="bonds",
                market=market,
                asset="bond",
                amount=int(float(x.allotted) * 1e8) if x.allotted else "",
                unit="JPY",
                planned_amount=int(float(x.offered) * 1e8) if x.offered else "",
                how="post",
                amount_type="allocated",
                flow_status="operation record",
            )
    for x in operations[operations.kind == "usd_funds"].itertuples():
        amount = int(float(x.allotted) * 1e6) if x.allotted else ""
        for kind, d in [
            ("official_repo_tender", x.date),
            ("official_repo_start", x.start),
            ("official_repo", x.end),
        ]:
            if d:
                yield row(
                    kind,
                    "JPY",
                    (-1 if kind == "official_repo" and amount else 0),
                    d,
                    "BoJ | USD funds against pooled collateral",
                    src + "|" + units,
                    "Tender " + x.date + ". USD million translated to USD. A blank allotment leaves "
                    "the maturity conditional. Same funds at each stage. No verified first release.",
                    event_id=f"boj_{kind}_{x.date}",
                    family="official",
                    known="2026-12-26" if d > "2026-12-26" else "",
                    how="by" if d > "2026-12-26" else "post",
                    amount=amount,
                    unit="USD",
                    flow_status="allocation missing" if amount == "" else "reported",
                )
    src = RBA + "statistics/tables/csv/a3-omo-outright-transaction-detail.csv"
    data = pd.read_csv(BytesIO(get(src)), skiprows=11, header=None, names=range(14))
    for i, x in data.iterrows():
        d = pd.to_datetime(x[0], format="%d-%b-%Y").date().isoformat()
        for col, kind in [(1, "bond"), (8, "discount")]:
            if pd.isna(x[col]):
                continue
            value = x[5] if col == 1 else x[11]
            central = x[col] == "AGS"
            yield row(
                "cb_buy" if central else "cb_buy_state",
                "AUD",
                1,
                d,
                "RBA | " + x[col] + " " + kind,
                src,
                "A3 outright purchases, face value. No dated prior notice. AU 2y for short AGS. "
                "State securities retained without a matched curve.",
                family="bonds",
                asset="bond",
                event_id=f"rba_omo_{i}_{col}",
                market="AU2Y" if central else "AU_STATE",
                amount=int(float(value) * 1e6),
                unit="AUD",
                how="post",
                flow_status="reported",
            )


def sterling():
    from subprocess import check_output

    iltr = (
        BOE
        + "-/media/boe/files/markets/sterling-monetary-framework/indexed-long-term-repo-omos-by-operation.pdf"
    )
    source = BOE + "-/media/boe/files/letter/2026/governor-apf-letter-november-2026.pdf"
    get(source)
    yield row(
        "cb_pause",
        "GBP",
        0,
        "2026-09-17",
        "BoE | APF auction pause",
        PAUSE,
        "Consultation on switching remaining sales to government. No sale ticket.",
        family="bonds",
        asset="bond",
        market="UK10Y",
        known="2026-09-17",
        how="exact",
    )
    yield row(
        "cb_pause",
        "GBP",
        0,
        "2026-11-10",
        "BoE | APF governor letter",
        source,
        "Operational details promised by April 2027. No January or February sale inferred.",
        family="bonds",
        asset="bond",
        market="UK10Y",
        known="2026-11-10",
        how="exact",
    )
    text = check_output(["pdftotext", "-layout", "-", "-"], input=get(iltr)).decode()
    pattern = r"(\d{2}/\d{2}/\d{4}) +06 Month +(\d{2}/\d{2}/\d{4}) +([\d.]+)"
    rows = re.findall(pattern, text)
    assert len(rows) >= 440
    for original, maturity, total in rows:
        a, b = (datetime.strptime(day, "%d/%m/%Y").date().isoformat() for day in [original, maturity])
        for kind, dt in [("iltr_tender", a), ("iltr_maturity", b)]:
            if dt > UNTIL.isoformat():
                continue
            known = "2026-12-26" if dt > "2026-12-26" else ""
            yield row(
                kind,
                "GBP",
                0,
                dt,
                "BoE | six-month ILTR from " + a,
                iltr,
                "Sterling funding against mixed collateral. Full allocation, no interest or rollover netting. "
                "UK 2y is context. Release date of results unverified.",
                family="funding",
                market="UK2Y",
                asset="bond",
                known=known,
                how="by" if known else "post",
                event_id=f"{kind}_{a}_{b}",
                amount=round(float(total) * 1e6),
                unit="GBP",
                metric_known=known,
                amount_type="allocation",
                flow_status="funding",
            )


def save():
    events = (
        list(sterling()) + list(extension()) + list(apf()) + list(australian()) + list(more_operations())
    )
    df = pd.DataFrame(events).reindex(
        columns=FIELDS + ["planned_amount", "planned_known", "amount_type", "flow_status"]
    )
    assert df.event_id.is_unique
    df.sort_values(["date", "event_id"]).to_csv(OUT / "sources/bonds.csv", index=False)
    print(df.groupby(["kind", "knowledge"]).size())


if __name__ == "__main__":
    save()
    import providers as inputs

    inputs.receipts().to_csv(inputs.WORK / "bond_events_receipts.csv", index=False)
