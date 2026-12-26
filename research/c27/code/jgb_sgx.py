"""Independent SGX mini JGB daily FINAL cross-check. Never join to main futures prices.

Acquisition only: python code/jgb_sgx.py
After publication of the Japan windows: python code/jgb_sgx.py --score
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import time

import numpy as np
import pandas as pd

from jgb import INPUT, TABLE, WINDOWS
from jgb_data import CACHE
from jgb_extension import public

BASE = ("https://raw.githubusercontent.com/houmingyuan/pysystemtrade/"
        "66cb745ebee6a7bf8f2aae02db2cf72af61d4413/")
CONTRACTS = [f"{y}{m:02}" for y in range(2016, 2027) for m in [3, 6, 9, 12]]
SOURCE = INPUT / "jgb_sgx_sources.csv"
META = {
    "instrument": ("data/futures/csvconfig/instrumentconfig.csv",
                   b"JGB-SGX-mini,SGX Mini JGB Index,100000,JPY"),
    "exchange": ("sysbrokers/IB/config/ib_config_futures.csv",
                 b"JGB-SGX-mini,SGB,SGX,JPY,100000,1,FALSE"),
}


def acquire(name):
    filepath = (META[name][0] if name in META else
                f"data/futures/norgate_export/JGB-SGX-mini_{name}00.csv")
    url = BASE + filepath
    path = CACHE / f"SGX_{name}.csv"
    if not path.exists():
        path.write_bytes(public(url))
        time.sleep(.8)
    raw = path.read_bytes()
    receipt = dict(contract=name, source=url, sha256=sha256(raw).hexdigest(), bytes=len(raw),
                   fetched_utc=datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
                   .isoformat(timespec="seconds"))
    if name in META:
        assert META[name][1] in raw
        return receipt, None
    df = pd.read_csv(BytesIO(raw), parse_dates=["DATETIME"], index_col="DATETIME",
                     usecols=["DATETIME", "FINAL", "VOLUME"])
    assert df.index.is_unique and df.index.is_monotonic_increasing
    assert df.index.equals(df.index.normalize())
    assert df.index.max() < pd.Timestamp("2026-12-26")
    receipt.update(first=df.index[0].date(), last=df.index[-1].date(), rows=len(df),
                   positive_volume=int(df.VOLUME.gt(0).sum()))
    return receipt, df


def get_inputs():
    CACHE.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(3) as pool:
        data = list(pool.map(acquire, [*META, *CONTRACTS]))
    receipts = pd.DataFrame([row for row, _ in data])
    comparison = ["contract", "source", "sha256", "bytes"]
    if SOURCE.exists():
        pinned = pd.read_csv(SOURCE, dtype={"contract": str})
        assert pinned[comparison].equals(receipts[comparison])
    else:
        receipts.to_csv(SOURCE, index=False, float_format="%.10g")
    print("Dated SGX mini sources:", len(CONTRACTS), "through", receipts.iloc[-1]["last"])
    return {rec["contract"]: x for rec, x in data if x is not None}


def select_contract(day):
    """First quarterly expiry strictly after the final Tokyo session's calendar month."""
    if pd.isna(day):
        return ""
    return next((c for c in CONTRACTS if c > pd.Timestamp(day).strftime("%Y%m")), "")


def one_block(frame, marks):
    """Use a single expiry on three consecutive cash dates, or no proxy at all."""
    frame = frame.set_index("window")
    dates = [frame.at["D0", "cash_start"], frame.at["D0", "cash_end"],
             frame.at["D1", "cash_end"]]
    contract = select_contract(dates[-1])
    out = dict(date=frame.at["D0", "date"], event_id=frame.at["D0", "event_id"],
               start=dates[0], d0=dates[1], d1=dates[2], contract=contract,
               D0_points=np.nan, D1_points=np.nan, D01_points=np.nan)
    if not contract or any(pd.isna(d) for d in dates):
        return dict(**out, status="outside_coverage")
    q = marks[contract].reindex(dates)
    if q.isna().any().any():
        return dict(**out, status="missing_mark")
    if not q.VOLUME.gt(0).all():
        return dict(**out, status="inactive")
    if not q.FINAL.between(50, 250).all():
        return dict(**out, status="price_check")
    a, b, c = q.FINAL.values
    out.update(D0_points=round(b-a, 8), D1_points=round(c-b, 8), D01_points=round(c-a, 8))
    return dict(**out, status="same_expiry_active")


def score(marks):
    rows = []
    for file in ["windows", "quarter_ends", "implementation"]:
        frame = pd.read_csv(TABLE / f"jgb_{file}.csv", parse_dates=["date", "cash_start", "cash_end"])
        for _, block in frame.groupby("event_id", sort=False):
            assert tuple(block.window) == WINDOWS
            rows.append(dict(sample=file, **one_block(block, marks)))
    out = pd.DataFrame(rows)
    out.to_csv(TABLE / "jgb_sgx.csv", index=False, date_format="%Y-%m-%d", float_format="%.10g")
    print(out.groupby(["sample", "status"]).size())


def self_test():
    assert select_contract("2026-06-16") == "202609"
    assert select_contract("2019-12-30") == "202003"
    assert select_contract("2026-12-01") == ""
    d = list(pd.to_datetime(["2025-03-28", "2025-03-31", "2025-04-01"]))
    sample = pd.DataFrame(dict(window=list(WINDOWS), date=d[1], event_id="test",
                               cash_start=[d[0], d[1], d[0]], cash_end=[d[1], d[2], d[2]]))
    prices = pd.DataFrame(dict(FINAL=[120., 121., 119.5], VOLUME=[100, 20, 1]), index=d)
    a = one_block(sample, {"202506": prices})
    assert a["contract"] == "202506" and a["D0_points"] == 1 and a["D1_points"] == -1.5
    assert a["D01_points"] == -.5
    prices.loc[d[1], "VOLUME"] = 0
    assert one_block(sample, {"202506": prices})["status"] == "inactive"
    assert one_block(sample, {"202506": prices.iloc[1:]})["status"] == "missing_mark"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--score", action="store_true")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    self_test()
    if not args.test:
        marks = get_inputs()
        if args.score:
            score(marks)
