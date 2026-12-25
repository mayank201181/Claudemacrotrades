"""TWSE calendar repair and independent flow checks. No network calls."""
from __future__ import annotations

import numpy as np
import pandas as pd

from kgrid import OUT, write
from panels import RAW, OLD, raw_json, table

FLOW_FILE = "twh1_2_taiwan-foreign-investor-net-buying.csv"
INDEX_FILE = "twh1_2_taiex.csv"


def extract_twse():
    """Optional audit from the original TWSE cache. No retry of the blocked service."""
    price = table(INDEX_FILE).value
    flow = table(FLOW_FILE).value
    corrections, checks = [], []
    names = sorted(RAW.glob("TWSE_*.json"))
    assert len(names) == 89, "Original TWSE receipts required only to regenerate the calendar diffs"
    for f in names:
        record = raw_json(f.name)
        requested = pd.Timestamp(f.stem.rsplit("_", 1)[-1])
        info = dict(file=f.name, date=requested, status=record["stat"])
        if record["stat"] != "OK":
            checks.append(info)
            continue
        assert pd.Timestamp(record["date"]) == requested
        if "FMTQIK" in f.name:
            official = pd.Series({pd.Timestamp(r[0]): float(r[4].replace(",", ""))
                                  for r in record["data"]})
            current = price.loc[requested.strftime("%Y-%m")]
            both = official.index.intersection(current.index)
            np.testing.assert_allclose(official.loc[both], current.loc[both], atol=.005, rtol=0)
            for d in official.index.symmetric_difference(current.index):
                corrections.append(dict(file=f.name, date=d, old=current.get(d), patch=official.get(d)))
            checks.append(dict(**info, same_prices=len(both), add=len(official)-len(both),
                               drop=len(current)-len(both)))
        else:
            row, = [r for r in record["data"] if r[0].startswith("Foreign Investors")]
            direct = int(row[3].replace(",", "")) / 1e6  # TWD million, ex-dealers where separated
            checks.append(dict(**info, foreign_twd_m=direct, archive_twd_m=flow.at[requested],
                               sign_agrees=bool(np.sign(direct) == np.sign(flow.at[requested]))))
    write(checks, "twse_checks.csv.gz")
    write(corrections, "twse_diffs.csv")


def corrected():
    price = table(INDEX_FILE).value
    flow = table(FLOW_FILE).value
    patch = pd.read_csv(OUT / "twse_diffs.csv", parse_dates=["date"]).set_index("date")
    assert patch.index.is_unique and patch.old.isna().sum() == 27 and patch.patch.isna().sum() == 2
    np.testing.assert_allclose(price.reindex(patch.index), patch.old, equal_nan=True)
    fixed = pd.concat([price.drop(patch.index, errors="ignore"), patch.patch.dropna()]).sort_index()
    assert fixed.loc[flow.index.min():OLD].index.equals(flow.index)
    return fixed, flow


if __name__ == "__main__":
    extract_twse()
    corrected()
