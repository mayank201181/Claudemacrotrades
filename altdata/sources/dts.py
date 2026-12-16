"""US Daily Treasury Statement (FiscalData API, no key): withheld individual income and payroll (FICA) tax deposits,
the most timely read of the US wage bill. Two tables are spliced: 'Federal Tax Deposits' carried 'Withheld Income
and Employment Taxes' from Oct 2005 to 13 Feb 2023; from 14 Feb 2023 the redesigned statement reports 'Taxes -
Withheld Individual/FICA' in Deposits and Withdrawals of Operating Cash. Summed to weeks ending Friday ($ millions)."""
import datetime as dt
import urllib.parse

import pandas as pd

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


def withheld_weekly():
    old = _pages("federal_tax_deposits", "tax_deposit_type:eq:Withheld Income and Employment Taxes",
                 "tax_deposit_today_amt")
    new = _pages("deposits_withdrawals_operating_cash", "transaction_catg:eq:Taxes - Withheld Individual/FICA",
                 "transaction_today_amt")
    daily = {**{d: v for d, v in old.items() if d < dt.date(2023, 2, 14)}, **new}
    s = pd.Series(daily).sort_index()
    if len(s) < 4000 or max(s.index) < dt.date.today() - dt.timedelta(days=10):
        raise RuntimeError(f"DTS withheld: {len(s)} days, last {max(s.index) if len(s) else None}")
    s.index = pd.to_datetime(s.index)
    last = s.index.max()
    w = s.resample("W-FRI").agg(["sum", "count"])
    w = w[w["count"] > 0]
    if last.weekday() != 4:  # drop the unfinished week
        w = w[w.index < last]
    return pd.Series(w["sum"].values, index=[d.date() for d in w.index]).astype(float)
