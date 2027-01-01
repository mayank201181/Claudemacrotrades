"""Audit estimated metal and Brent switches on the original frozen calendar.

No price level is exported. The signed gap is the percentage of the outgoing
front that the additive splice removes, including any real overnight news.
"""
from __future__ import annotations

from bisect import bisect_right
import csv
from pathlib import Path

import numpy as np
import pandas as pd

from panel import H, ROOT, WORK
from sources import RAW_FRONT, TICKERS, _expiry_days


def touches(days, left, right):
    """The gap dated t belongs to a change interval (left, right]."""
    if not left or not right or right <= left:
        return []
    return days[bisect_right(days, left):bisect_right(days, right)]


def large_dates():
    with (ROOT/"brent_switches.csv").open() as f:
        return sorted(row["incoming"] for row in csv.DictReader(f))


def switch_rows(tape, market, check_open=False):
    front = tape[tape.segment == "Yahoo"]
    ix = front.index
    planned = _expiry_days(market, ix)
    positions = ix.searchsorted(planned, side="right")
    used = (positions > 0) & (positions < len(front))
    where = positions[used]
    assert len(np.unique(where)) == len(where)
    raw = front.close
    edited = front.value_adjusted if market in RAW_FRONT else front.value
    if market in RAW_FRONT:
        np.testing.assert_array_equal(raw, front.value)
    # Read what the original path actually removed. Calendar includes zero gaps.
    spread = raw.diff() - edited.diff()
    off_dates = ~np.isin(np.arange(len(front)), where)
    assert spread[off_dates].abs().max() < 1e-7
    if check_open:
        from sources import exchange_frame
        quote, _ = exchange_frame(market)
        assert quote.index.equals(ix)
        np.testing.assert_allclose(spread.iloc[where], (quote.open-quote.close.shift()).iloc[where],
                                   atol=1e-7, rtol=0)
    raw_pct = 100*raw.diff()/raw.shift()
    edited_pct = 100*edited.diff()/raw.shift()
    gap = 100*spread/raw.shift()
    for expiry, i in zip(planned[used], where):
        gross, net, remove = raw_pct.iat[i], edited_pct.iat[i], gap.iat[i]
        if abs(remove) < 1e-7:
            remove = 0.
        if abs(net) < 1e-7:
            net = 0.
        yield dict(market=market, start_year=ix[0].year, source="Yahoo "+TICKERS[market],
                   primary="raw" if market in RAW_FRONT else "adjusted",
                   scheduled_last=expiry.date(), prior=ix[i-1].date(), incoming=ix[i].date(),
                   gap_pct=remove, abs_gap_gt_1=int(abs(remove) > 1), abs_gap_gt_3=int(abs(remove) > 3),
                   raw_move_pct=gross, adjusted_move_pct=net,
                   whole_change_removed=int(net == 0 and gross != 0),
                   no_usable_range=int(pd.isna(front.high.iat[i])))


def moves(tape, market):
    """Signed native and scaled outcomes, on identically dated raw and check paths."""
    group = tape.segment.ne(tape.segment.shift()).cumsum()
    out = pd.DataFrame(dict(market=market, start_year=tape.index[0].year, source=tape.segment,
                            date=tape.index.strftime("%Y-%m-%d")), index=tape.index)
    assert tape.value.equals(tape.close)
    for prefix, v in (("raw", tape.close), ("adjusted_check", tape.value_adjusted)):
        vol = v.groupby(group).diff().rolling(60).std()
        vol = vol.where(vol > 0)
        out[prefix+"_daily_sd_pct"] = 100*vol/tape.close.abs()
        for h in H:
            z = (v.shift(-h)-v).where(group.shift(-h).eq(group))
            out[f"{prefix}_move{h}_pct"] = 100*z/tape.close.abs()
            out[f"{prefix}_s{h}"] = z/(vol*np.sqrt(h))
    return out


def audit(folder=WORK, check_open=False):
    items, paths = [], []
    for market in sorted(RAW_FRONT | {"BRENT"}):
        tape = pd.read_csv(Path(folder)/"bars"/(market+".csv"), index_col="date", parse_dates=["date"])
        items.extend(switch_rows(tape, market, check_open))
        if market in RAW_FRONT:
            paths.append(moves(tape, market))
    all_switches = pd.DataFrame(items)
    brent = all_switches[(all_switches.market == "BRENT") & (all_switches.abs_gap_gt_3 == 1)]
    for table, file in [(all_switches, "switch_nights.csv"), (brent, "brent_switches.csv")]:
        table.to_csv(ROOT/file, index=False, float_format="%.9g")
    detail = pd.concat(paths, ignore_index=True)
    detail.to_csv(ROOT/"metals_move_check.csv.gz", index=False, float_format="%.10g",
                  compression=dict(method="gzip", mtime=0, compresslevel=6))
    print(all_switches.groupby("market").agg(n=("incoming", "size"), above1=("abs_gap_gt_1", "sum"),
          above3=("abs_gap_gt_3", "sum"), entire=("whole_change_removed", "sum")))
    silver = detail[(detail.market == "SILVER_FUT") & (detail.date == "2014-10-28")].iloc[0]
    np.testing.assert_allclose([silver[f"raw_move{h}_pct"] for h in (2, 5, 10)],
                               [-4.6203, -7.3203, -8.8507], atol=.0001)
    np.testing.assert_allclose([silver[f"adjusted_check_move{h}_pct"] for h in (2, 5, 10)],
                               [.4364, -2.2636, -3.7940], atol=.0001)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-open", action="store_true")
    audit(check_open=parser.parse_args().check_open)
