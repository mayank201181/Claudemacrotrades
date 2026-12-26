"""C23 addendum 8. Pinned FRED copies and the supplied dollar basket.

Read the owner's series as is. Validate the dates, units and file identity.
Raw remote sources and all private working tapes stay outside this checkout.
"""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
import pandas as pd

if __package__:
    from .source_fetch import AS_OF, OUT, ROOT, get, RECEIPTS
else:
    from source_fetch import AS_OF, OUT, ROOT, get, RECEIPTS

INPUTS = OUT.parent / "c23_inputs"
BASKET_SHA = "ef41e636fb06606392f6c8c4e7f23d009433a0e1a39d9d16c157ede6cec0b20b"
FRED = {
    "u": ("https://raw.githubusercontent.com/UstDoesTech/economic-history-data/"
          "7032ee99c3f0ac19bac177125ba6c1157413d465/fred-alfred-macro-series/fred/"),
    "e": ("https://raw.githubusercontent.com/emilvide/regime-glidepath-thesis/"
          "3bad5457eaea1f5b427f5cf3e88e46b7c7fc2b60/data/raw/fred/")
}
FIRST = {"VXOCLS": "1986-01-02", "VIXCLS": "1990-01-02", "T10Y2Y": "1976-06-01"}


def _public(prefix, name):
    url = FRED[prefix] + name + ".csv"
    path = ROOT / "regime_inputs" / (prefix + "_" + name + ".csv")
    if path.exists():
        raw = path.read_bytes()
        receipt = json.loads(Path(str(path)+".json").read_text())
        if receipt["url"] != url or receipt["sha256"] != sha256(raw).hexdigest():
            raise ValueError("Regime cache digest mismatch")
    else:
        raw = get(url)
        receipt = RECEIPTS[url]
    data = pd.read_csv(BytesIO(raw), parse_dates=["observation_date"], na_values=["."])
    x = data.set_index("observation_date")[name].dropna().astype(float)
    x = x.loc[:AS_OF].rename_axis("date")
    _validate(x, FIRST[name], name != "T10Y2Y")
    if name == "T10Y2Y":
        x = (100*x).round(8)
    return x, receipt


def _validate(x, first, positive):
    days = x.index
    if (not len(days) or not days.is_monotonic_increasing or not days.is_unique or
            days.hasnans or (days.weekday >= 5).any() or days[0] != pd.Timestamp(first)
            or not np.isfinite(x).all() or (positive and x.min() <= 0)):
        raise ValueError(f"Unexpected observations in {x.name}")


def _basket():
    path = INPUTS / "dollar_basket.csv"
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != BASKET_SHA:
        raise ValueError("Supplied basket changed. Check the owner input before proceeding.")
    x = pd.read_csv(BytesIO(raw), parse_dates=["date"]).set_index("date")["dollar_basket"]
    _validate(x, "1973-03-19", True)
    if x.index[-1] != pd.Timestamp(AS_OF):
        raise ValueError("Unexpected basket cutoff")
    weights = pd.read_csv(INPUTS / "dollar_basket_weights.csv", index_col="from")
    sums = weights.sum(axis=1).round(4)
    notes = (f"Max gap {x.index.to_series().diff().dt.days.max():.0f} calendar days. "
             f"{x.eq(x.shift()).sum()} adjacent repeats. Printed weight totals "
             f"{sums.min():.2f} to {sums.max():.2f}%. No rebuild or repair.")
    receipt = dict(url="research/c23_inputs/dollar_basket.csv", sha256=BASKET_SHA,
                   utc="2026-12-26", notes=notes)
    return x, receipt


def _report(name, series, receipt, usage, reference=None):
    report = dict(series=name, usage=usage, start=series.index[0].date(),
                  end=series.index[-1].date(), n=len(series), **receipt)
    if reference is not None:
        other, main = series.align(reference, join="inner")
        same = np.isclose(other, main, rtol=0, atol=1e-4)
        report.update(common_dates=len(main), within_0_0001=int(same.sum()),
                      other_dates=len(series)-len(other))
    return report


def inputs(frames, meta):
    """Keep archive observations unchanged. Extend only after the last print."""
    ledger = []
    data = {}
    for name in FIRST:
        data[name], receipt = _public("u", name)
        ledger.append(_report(name, data[name], receipt, "FRED archive"))
        second, receipt = _public("e", name)
        ledger.append(_report(name, second, receipt, "second copy check", data[name]))
    data["basket"], receipt = _basket()
    ledger.append(_report("our dollar basket", data["basket"], receipt, "supplied"))
    for market, name in [("VIX", "VIXCLS"), ("US2Y10Y", "T10Y2Y"), ("DXY", "DXY")]:
        x = frames[market].set_index("date").close.astype(float).loc[:AS_OF]
        base = data.get(name)
        # data_sources.csv and source receipts record the URLs and hashes of the market inputs.
        note = dict(url="data_sources.csv / " + market, notes=meta.at[market, "source"])
        usage = "all" if base is None else "only after " + str(base.index[-1].date())
        ledger.append(_report(market, x, note, usage, reference=base))
        if base is not None:
            data[name] = pd.concat([base, x[x.index > base.index[-1]]])
            data[name+"_end"] = base.index[-1]
        else:
            data[name] = x
    pd.DataFrame(ledger).to_csv(OUT / "regime_sources.csv", index=False, float_format="%.0f")
    return data
