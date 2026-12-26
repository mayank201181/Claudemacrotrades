"""Transcribe operations from a public RBNZ D3 workbook, excluding all prices."""

from datetime import datetime
from io import BytesIO

import openpyxl
import pandas as pd

from providers import get, OUT, MESA, WORK, receipts
from anchors import row, FIELDS, UNTIL

LINK = MESA + "logs/nzd/raw/D3.xlsx"
NODE = MESA + "logs/nzd/raw/B2.xlsx"


def dstr(v):
    if isinstance(v, datetime):
        return v.date().isoformat()
    for form in ("%d-%b-%y", "%d-%b-%Y"):
        try:
            return datetime.strptime(v, form).date().isoformat()
        except ValueError:
            continue
    raise ValueError(v)


def issue(kind, t, amount, desc, sign, i, note, market="NZ10Y"):
    return row(
        kind,
        "NZD",
        sign,
        t,
        "RBNZ | " + desc,
        LINK,
        note + " Original timetable publication unverified.",
        family="bonds",
        market=market,
        asset="bond",
        amount=amount,
        unit="NZD",
        how="post",
        event_id=f"nz_{kind}_{i}",
        flow_status="reported",
        amount_type="face amount",
    )


def money(v, factor=1):
    if v in ("-", None, ""):
        return ""
    return round(float(v) * factor)


def rows():
    book = openpyxl.load_workbook(BytesIO(get(LINK)), read_only=True, data_only=True)
    for sheet, k, desc, m, sgn in [
        ("LSAP bond sales - NZGBs", "cb_sale_dmo", "Sale to NZDM", "NZ10Y", 0),
        ("LSAP bond sales - LGFAs", "cb_sale_state", "Local government sale", "NZ_LGFA", -1),
        ("Govt Bond Repurchases", "cb_repurchase", "Government bond repurchase", "NZ2Y", 1),
    ]:
        for n, r in enumerate(book[sheet].values, 1):
            if not isinstance(r[0], datetime):
                continue
            label = desc + " | " + dstr(r[2])
            note = (
                sheet
                + f", row {n}. Sale to debt office has no inferred open-market impact. Same cash on both dates."
            )
            for j, tag in enumerate(["", "_settlement"]):
                yield issue(k + tag, dstr(r[j]), money(r[3]), label, sgn, n, note, m)
    for sheet, k, m in [
        ("LSAP - NZGBs", "cb_buy", "NZ10Y"),
        ("LSAP - LGFAs", "cb_buy_state", "NZ_LGFA"),
    ]:
        for n, r in enumerate(book[sheet].values, 1):
            if not isinstance(r[0], datetime):
                continue
            yield issue(
                k,
                dstr(r[0]),
                money(r[5], 1e6),
                sheet + " | " + str(r[1]),
                1,
                n,
                f"D3 row {n}. Successful offers NZDm. National 10y proxy for sovereign dates.",
                m,
            )
    for i, r in enumerate(book["RB Bills - OMO&Tender"].values, 1):
        if not isinstance(r[0], datetime):
            continue
        for tag, col in [("tender", 0), ("settlement", 1), ("maturity", 4)]:
            d = dstr(r[col])
            if d > UNTIL.isoformat():
                continue
            yield issue(
                "rb_bill_" + tag,
                d,
                money(r[8], 1e6),
                str(r[2]) + " | RB bill " + tag,
                0,
                i,
                f"D3 RB Bills row {i}. Successful amount at auction, issue and maturity. "
                "RBNZ bill and bank bill yields are distinct.",
                "RB_BILL",
            )


if __name__ == "__main__":
    data = pd.DataFrame(rows()).reindex(columns=FIELDS + ["flow_status", "amount_type"])
    assert data.event_id.is_unique and data.date.ge("2000-01-01").all()
    data.sort_values(["date", "event_id"]).to_csv(OUT / "sources/rbnz.csv", index=False)
    receipts().to_csv(WORK / "rbnz_receipts.csv", index=False)
    print(data.groupby("kind").size())
