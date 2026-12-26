"""Additional public options calendar rules. Track settlement proxies without a dealer sign."""

from datetime import date, timedelta
from io import BytesIO
import json

import holidays
import pandas as pd
import QuantLib as ql

from anchors import FIELDS, UNTIL, HOL, NSE_CAL, TW
from bond_events import QL
from equity_events import equity, EXTRA
from providers import get, OUT, receipts, WORK

EU = "https://www.cftc.gov/sites/default/files/idc/groups/public/@otherif/documents/ifdocs/eub76formfbotexhibitgattachm.pdf"
UK = "https://www.cftc.gov/sites/default/files/groups/public/@otherif/documents/ifdocs/orgfbotlseexhbta4160506.pdf"
KQ = "https://www.cftc.gov/csl/08-20/download"
HKQ = "https://www.cftc.gov/sites/default/files/idc/groups/public/@lrlettergeneral/documents/letter/09-01.pdf"
JP = "https://raw.githubusercontent.com/jasonhnd/finwiki/c3d48b5123ee334549db552aef0e62ef7b88d5a4/derivatives/japan-equity-derivatives-product-matrix.md"
HK = "https://raw.githubusercontent.com/deeleeramone/openbb-danglewood/207e1a8e304debc0a0a3c2a37723775b3b11f99f/providers/hkex/openbb_hkex/utils/calendar.py"
KR = "https://raw.githubusercontent.com/pos911/StockData/d577b9e937ec8b8200d1e931a62fa1a1c284f5a9/src/collectors/derivatives_collector.py"
TX = "https://raw.githubusercontent.com/chrisli-kw/AutoTradingPlatform/d0180bb378a7295c3f4b7836e6c249b2456b91ab/gui/static/modules/payoff.js"
IND = "https://raw.githubusercontent.com/ansarimajid2003/indian-options-research-platform/e422230d4371afe56e98eb964590e98f5202a926/docs/design/nifty_expiry_calendar.md"


def dates():
    ql_dates = {
        "N225": ("japan", ql.Japan()),
        "KOSPI": ("southkorea", ql.SouthKorea(ql.SouthKorea.KRX)),
        "TAIEX": ("taiwan", ql.Taiwan()),
        "HSI": ("hongkong", ql.HongKong()),
        "SX5E": ("germany", ql.Germany(ql.Germany.Eurex)),
        "FTSE": ("unitedkingdom", ql.UnitedKingdom(ql.UnitedKingdom.Exchange)),
    }
    ql_dates["DAX"] = ql_dates["SX5E"]
    ql_dates["HSCEI"] = ql_dates["HSI"]
    india = pd.read_csv(BytesIO(get(NSE_CAL)))
    closed = {date.fromisoformat(k) for k in india.loc[india.type == "CLOSED", "date"]}
    closed.update(holidays.India(years=2027, observed=False))
    tclosed = set()
    tsrc = {}
    for year in (2026, 2027):
        tsrc[year] = TW.replace("2027", str(year))
        for day, tag, _ in json.loads(get(tsrc[year]))["data"]:
            if "開始交易" not in tag and "最後交易" not in tag:
                tclosed.add(date.fromisoformat(day))
    sources = {
        "N225": ("JPY", JP, 2000),
        "TAIEX": ("TWD", TX, 2002),
        "HSI": ("HKD", HK + "|" + HKQ, 2009),
        "HSCEI": ("HKD", HKQ, 2009),
        "KOSPI": ("KRW", KR + "|" + KQ, 2008),
        "NIFTY": ("INR", IND + "|" + NSE_CAL + "|" + HOL + "countries/india.py", 2010),
        "SX5E": ("EUR", EU, 2014),
        "DAX": ("EUR", EU, 2014),
        "FTSE": ("GBP", UK, 2016),
    }
    for m, (c, url, first) in sources.items():
        if m != "NIFTY":
            name, cal = ql_dates[m]
            url += "|" + QL + name + ".cpp"
        for item in url.split("|"):
            get(item)
        for p in pd.period_range(f"{first}-01", "2027-02", freq="M"):
            month = pd.date_range(p.start_time, p.end_time)
            if m == "NIFTY":
                active = [t.date() for t in month if t.dayofweek < 5 and t.date() not in closed]
            elif m == "TAIEX" and p.year in tsrc:
                active = [t.date() for t in month if t.dayofweek < 5 and t.date() not in tclosed]
            else:
                active = [t.date() for t in month if cal.isBusinessDay(ql.Date(t.day, t.month, t.year))]

            def prior(t):
                return max(a for a in active if a <= t.date())

            src = url + ("|" + tsrc[p.year] if m == "TAIEX" and p.year in tsrc else "")
            dates = []
            if m == "N225":
                d = prior(month[month.weekday == 4][1])
                dates.append(
                    (
                        "options_expiry",
                        d,
                        "Nikkei 225 SQ. Second Friday morning. Daily reaction uses the close.",
                    )
                )
            elif m == "KOSPI":
                d = prior(month[month.weekday == 3][1])
                dates.append(
                    (
                        "options_expiry",
                        d,
                        "Second Thursday rule. KOSPI 200 options, broad KOSPI proxy. CFTC confirms quarterly futures only.",
                    )
                )
            elif m in ("HSI", "HSCEI"):
                dates.append(
                    (
                        "options_expiry" if m == "HSI" else "index_future_expiry",
                        active[-2],
                        "Penultimate business day. HK letter 09-01 on index futures. Half-days and special arrangements can differ.",
                    )
                )
            elif m in ("SX5E", "DAX", "FTSE"):
                ref = "LSE historical specification §3.4" if m == "FTSE" else "Eurex §2.4.5"
                dates.append(
                    (
                        "options_expiry",
                        prior(month[month.weekday == 4][2]),
                        ref + ". Third Friday or previous trading session.",
                    )
                )
            elif m == "TAIEX":
                for t in month[month.weekday == 2]:
                    d = next((a for a in active if a >= t.date()), None)
                    if d and t == month[month.weekday == 2][2]:
                        dates.append(
                            (
                                "options_expiry",
                                d,
                                "Third Wednesday. Joint TX and TXO calendar proxy. Next trading day on holiday.",
                            )
                        )
                    elif d and p.year >= 2026 and d == t.date():
                        dates.append(
                            (
                                "options_weekly",
                                d,
                                "Weekly Wednesday eligibility. Actual series and OI unverified.",
                            )
                        )
                if p.year >= 2026:
                    dates.extend(
                        ("options_weekly", t, "Friday eligibility. Actual series unverified.")
                        for t in active
                        if t.weekday() == 4
                    )
            else:
                cycle = month[month.weekday == (1 if p >= pd.Period("2025-09") else 3)]
                for t in cycle:
                    if t != cycle[-1] and p < pd.Period("2024-12"):
                        continue
                    # A weekly expiry in the first week can move into the previous month.
                    d = t.date()
                    while d.weekday() >= 5 or d in closed:
                        d -= timedelta(days=1)
                    dates.append(
                        (
                            "options_expiry" if t == cycle[-1] else "options_weekly",
                            d,
                            "Nifty options. Thursday to Tuesday in September 2025. Preceding session for holiday. "
                            "NSE/FAOP/68747 dated 25 June 2025 per archive. 2027 uses national holiday proxy.",
                        )
                    )
            for kind, dt, note in dates:
                if dt > UNTIL:
                    continue
                yield equity(
                    kind,
                    c,
                    m,
                    0,
                    dt,
                    m + " | " + str(p),
                    src,
                    note,
                    known="2025-06-25" if m == "NIFTY" and p >= pd.Period("2025-09") else "",
                    flow_status="expiry rule",
                )


def save():
    x = pd.DataFrame(dates()).reindex(columns=FIELDS + EXTRA)
    assert x.event_id.is_unique
    x.sort_values(["date", "event_id"]).to_csv(OUT / "sources/expiry.csv", index=False)
    receipts().to_csv(WORK / "expiry_receipts.csv", index=False)
    print(x.groupby("market").size())


if __name__ == "__main__":
    save()
