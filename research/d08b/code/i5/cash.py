"""Independent cash-leg check using each original ISIN in the Bundesbank noon tables."""
from __future__ import annotations

from datetime import datetime
from hashlib import sha256
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

# Nominal February and August Bundesanleihen in the observed 10y launch sequence.
# Identifiers, maturities and coupons checked against the pinned tables on download.
BONDS = {
    "DE0001102580": ("2032-02-15", 0.0), "DE0001102606": ("2032-08-15", 1.7),
    "DE000BU2Z007": ("2033-02-15", 2.3), "DE000BU2Z015": ("2033-08-15", 2.6),
    "DE000BU2Z023": ("2034-02-15", 2.2), "DE000BU2Z031": ("2034-08-15", 2.6),
    "DE000BU2Z049": ("2035-02-15", 2.5), "DE000BU2Z056": ("2035-08-15", 2.6),
    "DE000BU2Z064": ("2036-02-15", 2.9), "DE000BU2Z072": ("2036-08-15", 3.0),
}


def read_cash(cache: Path, receipts: pd.DataFrame) -> pd.DataFrame:
    """Extract only the nominal 10y cohorts. Never persist raw levels in the checkout."""
    files = receipts.loc[receipts.file.str.endswith("-excel-data.xlsx")]
    key = sha256(("".join(files.sha256) + sha256(Path(__file__).read_bytes()).hexdigest()).encode())
    compact = cache / ("noon-" + key.hexdigest() + ".csv")
    if not compact.exists():
        records = []
        for f in files.file:
            book = openpyxl.load_workbook(cache / f, read_only=True, data_only=True)
            for sheet in book:
                try:
                    date = datetime.strptime(sheet.title, "%d.%m.%Y")
                except ValueError:
                    continue
                rows = iter(sheet.values)
                # Labels on two tabs contain typographical errors. Give the dated
                # in-sheet price header precedence, conditional on month agreement.
                top = [next(rows) for _ in range(4)]
                if top[0][0] is None:
                    stamp = top[3][8]
                    if isinstance(stamp, datetime):
                        date = stamp
                        assert date.strftime("%Y-%m") == f[4:11]
                else:
                    rows = iter(top[2:] + list(rows))
                if date.strftime("%Y-%m") != f[4:11]:
                    continue
                for row in rows:
                    if len(row) < 9:
                        continue
                    if row[0] == "DE000":
                        isin = "".join(str(v) for v in row[:3] if v is not None)
                        # A few 2024 sheets omit this ISIN's check digit. Require
                        # agreement on coupon and legal maturity before using it.
                        if isin == "DE000BU2Z03":
                            isin = "DE000BU2Z031"
                        if isin not in BONDS:
                            continue
                        coupon, maturity, clean, y, dirty = row[3], row[5], *row[8:11]
                    elif row[0] in BONDS:
                        isin, coupon, maturity, clean, y, dirty = row[0], row[1], row[3], *row[6:9]
                    else:
                        continue
                    mat = pd.to_datetime(maturity, dayfirst=True)
                    assert BONDS[isin] == (mat.strftime("%Y-%m-%d"), float(coupon))
                    if all(isinstance(x, (float, int)) for x in (clean, y, dirty)):
                        records.append((date, isin, mat, float(coupon), float(y), clean, dirty))
            book.close()
        pd.DataFrame(records, columns=["date", "isin", "maturity", "coupon", "yield_pct",
                                       "clean", "dirty"]).to_csv(compact, index=False)
    df = pd.read_csv(compact, parse_dates=["date", "maturity"]).drop_duplicates()
    assert set(df["isin"]) == set(BONDS)
    assert not df.duplicated(["date", "isin"]).any()
    assert (df["dirty"] >= df["clean"] - 1e-6).all()
    assert (df["dirty"] - df["clean"] <= df.coupon * 1.2 + .001).all()
    return df


def fixed_cash(df, grid, rate):
    """Entry's most recently issued conventional 10y, unchanged until exit.

    Grid D0 + 5 to +20. Never substitute a new ISIN if a held issue lacks a quote.
    This is a noon yield-change diagnostic. Coupon/dirty diagnostics are separate.
    """
    first = df.sort_values(["date", "maturity"]).groupby("date").tail(1)
    initial = first.set_index("date").reindex(grid).shift(-5)
    out = initial[["isin", "maturity", "coupon", "yield_pct", "clean", "dirty"]].copy()
    exit_day = grid.to_series().shift(-20)
    lookup = pd.MultiIndex.from_arrays([exit_day, initial["isin"]], names=["date", "isin"])
    last = df.set_index(["date", "isin"]).reindex(lookup)
    for field in ("yield_pct", "clean", "dirty"):
        out["end_" + field] = last[field].to_numpy()
    out["fixed_bp"] = ((out.end_yield_pct - out.yield_pct) -
                       (rate.shift(-20) - rate.shift(-5))) * 100
    return out


def cash_dv01(day, maturity, coupon, y, accrued):
    """Central price change per bp per EUR 100 using annual coupons and ACT/ACT.

    December-to-January windows on new August maturities. Infer extra long-first
    coupon accrual from the published dirty-minus-clean entry mark.
    """
    dates = pd.date_range(end=maturity, periods=15, freq=pd.DateOffset(years=1))
    before, remaining = dates[dates <= day][-1], dates[dates > day]
    alpha = (day - before).days / (remaining[0] - before).days
    times = np.arange(1, len(remaining) + 1, dtype=float) - alpha
    cf = np.full(len(times), float(coupon))
    cf[0] += accrued - alpha * coupon
    cf[-1] += 100
    price = lambda bp: (cf * (1 + y / 100 + bp / 10000) ** -times).sum()
    return (price(-1) - price(1)) / 2, price(0)
