"""Compare the independent reconstruction to the frozen pipeline before CSV rounding."""
import numpy as np
import pandas as pd

from config import ASOF, CACHE, OUT, PERIODS
from groups import Cell
from independent import summarize
from outcomes import evaluate
from panel import measures, read
from run import event_set
from tables import direction_tables, path_tables, vol_tables

FIELDS = {
    "close_to_5": ("directions", "close", 5, "mean"),
    "next_open_to_5": ("directions", "open", 5, "mean"),
    "full_retrace_10": ("paths", "close", 10, "full"),
    "one_more_down_10": ("paths", "close", 10, "one"),
    "half_retrace_10": ("paths", "close", 10, "half"),
    "rms_ratio_21": ("volatility", "close", 21, "ratio"),
    "full_retrace_baseline_10": ("paths", "close", 10, "rw_full"),
}
CELL = "USCash/down/all"


def main_us():
    x = read()
    x = x.loc[x.market.isin(["SPX", "NDX", "RUT"])]
    x = pd.concat([measures(b, m) for m, b in x.groupby("market")], ignore_index=True)
    # These metrics use neither an IV mark nor control returns.
    x["iv"], x["iv_cost"], x["iv_close_ok"] = np.nan, np.nan, False
    events, e = event_set(x)
    ix = np.flatnonzero(e.sign.to_numpy() < 0)
    g = [Cell(CELL, ix)]
    outcome = [evaluate(x, events, np.full((len(e), 3), -1, np.int32), entry) for entry in ("close", "open")]
    close = outcome[0]
    return {"directions": pd.concat([direction_tables(e, y, g, 1) for y in outcome]),
            "paths": path_tables(e, close, g, 1)[0],
            "volatility": vol_tables(e, events, close, g, 1)}


def item(data, period, metric):
    tag, clock, h, col = FIELDS[metric]
    f = data[tag]
    rows = f.loc[f.cell.eq(CELL) & f.period.eq(period) & f.entry.eq(clock)]
    if "h" in f:
        rows = rows.loc[rows.h == h]
    assert len(rows) == 1
    t = rows.iloc[0]
    return int(t.n), int(t.dates), float(t[col])


def check_export(report):
    output = {name: pd.read_csv(OUT / (name + ".csv.gz")) for name in ("directions","paths","volatility")}
    for r in report.itertuples():
        cases, dates, value = item(output, r.period, r.metric)
        assert (cases, dates) == (r.cases, r.dates)
        np.testing.assert_allclose(value, r.independent, atol=6e-9, rtol=0)


def reconcile():
    output = main_us()
    labels = dict(zip(("all", "through_2018", "from_2019"), PERIODS))
    rows = []
    for segment, metric, n, d, y in summarize(CACHE / "cash" / "yahoo" / ASOF):
        period = labels[segment]
        cnt, dates, value = item(output, period, metric)
        result = dict(period=period, metric=metric, cases=cnt, dates=dates, study=value,
                      independent=y, difference=value-y, case_difference=cnt-n, date_difference=dates-d)
        rows.append(result)
    frame = pd.DataFrame(rows)
    frame.to_csv(OUT / "independent_check.csv", index=False, float_format="%.17g")
    assert frame.case_difference.abs().max() == frame.date_difference.abs().max() == 0
    assert frame.difference.abs().max() < 1.e-12
    if (OUT / "volatility.csv.gz").exists():
        check_export(frame)
    print(frame.to_string(index=False))


if __name__ == "__main__":
    reconcile()
