"""US Daily Treasury Statement (FiscalData API, no key): withheld individual income and payroll (FICA) tax deposits,
the most timely read of the US wage bill. Two tables are spliced: 'Federal Tax Deposits' carried 'Withheld Income
and Employment Taxes' from Oct 2005 to 13 Feb 2023; from 14 Feb 2023 the redesigned statement reports 'Taxes -
Withheld Individual/FICA' in Deposits and Withdrawals of Operating Cash. Summed to weeks ending Friday ($ millions)."""
import datetime as dt
import urllib.parse

import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

from .http import get

API = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/"


def _pages(table, flt, amt):
    out, page = {}, 1
    while True:
        q = {"fields": f"record_date,{amt}", "filter": flt, "sort": "record_date", "page[size]": "10000",
             "page[number]": str(page)}
        d = get(API + table + "?" + urllib.parse.urlencode(q, safe=":,()/"), timeout=90).json()
        for r in d["data"]:
            try:
                out[dt.date.fromisoformat(r["record_date"])] = float(r[amt])
            except (TypeError, ValueError):
                pass
        if page >= int(d["meta"].get("total-pages") or 1):
            return out
        page += 1


def withheld_weekly(today=None):
    today = today or dt.date.today()
    old = _pages("federal_tax_deposits", "tax_deposit_type:eq:Withheld Income and Employment Taxes",
                 "tax_deposit_today_amt")
    new = _pages("deposits_withdrawals_operating_cash", "transaction_catg:eq:Taxes - Withheld Individual/FICA",
                 "transaction_today_amt")
    daily = {**{d: v for d, v in old.items() if d < dt.date(2023, 2, 14)}, **new}
    s = pd.Series(daily).dropna().sort_index()
    if len(s) < 4000 or max(s.index) < today - dt.timedelta(days=10):
        raise RuntimeError(f"DTS withheld: {len(s)} days, last {max(s.index) if len(s) else None}")
    s.index = pd.to_datetime(s.index)
    w = s.resample("W-FRI").sum(min_count=1).dropna()
    # Require each ordinary weekday. Retain actual receipts on observed holidays
    # and allow a Thursday finish when Friday is a holiday and has arrived.
    days = pd.bdate_range(w.index[0] - pd.Timedelta(days=4), w.index[-1])
    closed = USFederalHolidayCalendar().holidays(days[0], days[-1])
    missing = days.difference(closed).difference(s.index).to_period("W-FRI")
    w = w[(w.index <= pd.Timestamp(today)) & ~w.index.to_period("W-FRI").isin(missing)]
    return pd.Series(w.values, index=w.index.date).astype(float)


QUARTER_DUE = (1, 4, 6, 9)  # estimated payments are due mid-month; the cash arrives over the following days


def growth(daily, years=1, months=4):
    """Annual pace, in %, of receipts summed over the last `months` calendar months against the same dates `years`
    earlier. No single month is readable: payments bunch in January, April, June and September, so a four-month window
    always holds at least one instalment. While an instalment is arriving (10th to 23rd) at either end of the window,
    a day's shift in posting would move the result, so the last clean reading is carried instead."""
    s = pd.Series(daily).dropna().sort_index()
    s.index = pd.to_datetime(s.index)
    total = s.resample("D").sum().cumsum()

    def window(end):
        start = end - pd.DateOffset(months=months)
        return total[end] - total[start] if start >= total.index[0] else None

    out = {}
    for d in s.index:
        edge = {d.month, (d - pd.DateOffset(months=months)).month}
        if 10 <= d.day <= 23 and edge & set(QUARTER_DUE):
            continue
        now = window(d)
        past = window(d - pd.DateOffset(years=years)) if now is not None else None
        if past:
            out[d] = 100 * ((now / past) ** (1 / years) - 1)
    g = pd.Series(out)
    g = g.resample("D").ffill()  # between two readings only: never past the last one
    return pd.Series(g.values, index=g.index.date).astype(float)


def nonwithheld_daily(today=None):
    """Individual income tax not withheld from pay (estimated payments, balances due), $ millions a day. One line to
    13 Feb 2023, two (electronic, other) from the redesigned statement of 14 Feb 2023."""
    today = today or dt.date.today()
    cut = dt.date(2023, 2, 14)
    old = _pages("deposits_withdrawals_operating_cash",
                 "transaction_type:eq:Deposits,transaction_catg:eq:Individual Income and Employment Taxes, Not Withheld",
                 "transaction_today_amt")
    electronic, other = (_pages("deposits_withdrawals_operating_cash",
                                f"transaction_type:eq:Deposits,transaction_catg:eq:Taxes - Non Withheld Ind/SECA {k}",
                                "transaction_today_amt") for k in ("Electronic", "Other"))
    new = {d: electronic.get(d, 0.0) + other.get(d, 0.0) for d in {*electronic, *other}}
    daily = {**{d: v for d, v in old.items() if d < cut}, **{d: v for d, v in new.items() if d >= cut}}
    if len(daily) < 4000 or not electronic or not other or max(daily) < today - dt.timedelta(days=10):
        raise RuntimeError(f"DTS non-withheld: {len(daily)} days, last {max(daily) if daily else None}")
    return daily


def nonwithheld_growth(years=1):
    return growth(nonwithheld_daily(), years)
