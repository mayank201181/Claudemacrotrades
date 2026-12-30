"""Rebuild each joint-market discovery history using only data known at issue.

Run against the staged discovery captures. The original monthly function is
called with truncated inputs for every distinct issue. Existing series that
also have a later start are checked separately unless the inputs and the full
monthly ledger are exactly identical. No forecast or transfer data enter.
"""
from __future__ import annotations

import argparse
from collections import Counter
from itertools import product
import json
import multiprocessing as mp
from pathlib import Path

import numpy as np
import pandas as pd

from replay_full import HERE, digest, timestamp
from protocol import WORK
import joint_inputs as original

JOBS = {}


def prepare():
    frozen = json.loads((HERE/"grid_receipt.json").read_text())["sha256"]
    for name in ("joint_inputs.py", "grid.json", "joint_sources.csv", "joint_1976_sources.csv",
                 "cash_sources.csv", "fx_sources.csv"):
        assert digest(HERE/name) == frozen[name], name
    fingerprints = json.loads((HERE/"grid.json").read_text())["input_hashes"]
    directory = WORK/"inputs"
    prices = original.read_us(directory)
    for source, year in (("joint", 1970), ("joint_1976", 1976)):
        path = directory/(source+".csv")
        assert digest(path) == fingerprints[path.name]
        table = pd.read_csv(path, parse_dates=["date", "available"], float_precision="round_trip")
        assert list(table.columns) == original.COLUMNS
        assert table["available"].le(original.CUT).all() and (table.date < table.available).all()
        records = pd.read_csv(HERE/(source+"_sources.csv"))
        assert set(table.series) == set(records.series) and len(records) == 672
        for (a, b), t in product(original.PAIRS, original.c08.TENORS):
            floor = max(original.discovery_start(b), pd.Timestamp(year, 1, 1))
            left, right = [original.observed(prices[x], floor, original.CUT) for x in (a, b)]
            # Preserve the fixed H.15 reporting lag and its year-end order.
            known = original.publication(right.index, b in original.RATES)
            assert known.is_monotonic_increasing
            names = [original.series_id(a, b, t, sa, sb, w, mode)
                     for sa, w, sb, mode in product(original.SIGNS, original.LOOKBACKS, original.SIGNS, "JIX")]
            order = {s: i for i, s in enumerate(names)}
            data = table.loc[table.series.isin(names)]
            assert len(data) == records.loc[records.series.isin(names), "n"].sum()
            data = (data.assign(rank=data.series.map(order)).sort_values(["date", "rank"])
                    .reset_index(drop=True).drop(columns="rank"))
            assert data.available.is_monotonic_increasing and not data.duplicated(["date", "series"]).any()
            dates = data[["date", "available"]].drop_duplicates()
            assert dates.available.is_unique and dates.date.is_unique
            assert dates.date.dt.is_month_end.all()
            sizes = data.groupby("date").size().to_numpy()
            assert set(sizes) <= {12, 24}
            key = a, b, int(t), floor.year
            if key in JOBS:
                l, r, k, old, _, _, sources = JOBS[key]
                assert b in original.RATES and source == "joint_1976"
                assert l.equals(left) and r.equals(right) and k.equals(known) and old.equals(data)
                sources.append(source)
            else:
                JOBS[key] = (left, right, known, data, list(dates.itertuples(index=False, name=None)),
                             sizes.cumsum(), [source])
    assert len(JOBS) == 48 and sum(len(v[3])*len(v[-1]) for v in JOBS.values()) == 621600


def truncate(left, right, known, ref, cut):
    """First leg and driver stop at reference month end. Both must also be public."""
    a = left.iloc[:left.index.searchsorted(ref, side="right")]
    end = min(right.index.searchsorted(ref, side="right"), known.searchsorted(cut, side="right"))
    b = right.iloc[:end]
    assert a.index[-1] <= ref < cut and b.index[-1] <= ref and known[end-1] <= cut
    return a, b


def compare(item):
    key, offset, stop = item
    a, b, t, start = key
    left, right, known, data, dates, cumulative, sources = JOBS[key]
    stats = Counter(releases=0, monthly_rows=0, rows_compared=0, lag_over_one_day=0, withheld=0,
                    differences=0)
    failure = ""
    for i in range(offset, stop):
        ref, cut = dates[i]
        one, two = truncate(left, right, known, ref, cut)
        earlier = original.monthly(one, two, t, cut)
        count = int(cumulative[i])
        if not earlier.equals(data.iloc[:count]):
            if not failure:
                failure = cut.date().isoformat()
            stats["differences"] += 1
        stats.update(releases=1, monthly_rows=count-(int(cumulative[i-1]) if i else 0),
                     rows_compared=count, lag_over_one_day=int((cut-ref).days > 1),
                     withheld=int(right.index.searchsorted(ref, side="right")-len(two)))
    return dict(anchor=a, driver=b, tenor=t, start=start, sources=len(sources), offset=offset, stop=stop,
                first=dates[offset][1].date().isoformat(), last=dates[stop-1][1].date().isoformat(),
                **stats, first_difference=failure)


def run(folder, threads, pilot):
    folder.mkdir(parents=True, exist_ok=False)
    stamp = dict(start=timestamp(), code=digest(Path(__file__)), pilot=pilot)
    print(stamp, flush=True)
    prepare()
    tasks = []
    for key, (_, _, _, _, dates, _, _) in JOBS.items():
        if pilot:
            if key not in (("SPX", "US2Y", 63, 1976), ("SPX", "NDX", 63, 1970),
                           ("SPX", "DXY", 63, 1976), ("DXY", "GOLD", 21, 1970)):
                continue
            for i in sorted(set([0, len(dates)//2, len(dates)-1])):
                tasks.append((key, i, i+1))
        else:
            tasks.extend((key, i, min(i+10, len(dates))) for i in range(0, len(dates), 10))
    print("Schedules", len(JOBS), "distinct cutoffs by schedule", sum(t-k for _, k, t in tasks), flush=True)
    # Start with later releases, which have the longest prefixes to check.
    tasks.sort(key=lambda item: -item[1])
    pieces = []
    totals = Counter()
    with (folder/"progress.jsonl").open("x") as f, mp.get_context("fork").Pool(threads) as workers:
        for idx, result in enumerate(workers.imap_unordered(compare, tasks), 1):
            print(json.dumps(result), file=f, flush=True)
            pieces.append(result)
            totals.update({k: result[k] for k in ("releases", "monthly_rows", "rows_compared", "differences")})
            if idx % 40 == 0 or result["differences"]:
                print(timestamp(), idx, dict(totals), result["first_difference"], flush=True)
    table = pd.DataFrame(pieces).sort_values(["anchor", "driver", "tenor", "start", "offset"])
    output = []
    for key, part in table.groupby(["anchor", "driver", "tenor", "start"], sort=True):
        if not pilot:
            assert part.offset.iat[0] == 0 and part.stop.iat[-1] == len(JOBS[key][4])
            assert np.array_equal(part.stop.to_numpy()[:-1], part.offset.to_numpy()[1:])
            assert part.monthly_rows.sum() == len(JOBS[key][3])
        output.append(dict(anchor=key[0], driver=key[1], tenor=key[2], start=key[3],
                           sources=int(part.sources.iat[0]), first=part["first"].min(), last=part["last"].max(),
                           **{k: int(part[k].sum()) for k in ("releases", "monthly_rows", "rows_compared",
                                                               "lag_over_one_day", "withheld", "differences")},
                           first_difference=max(part.first_difference)))
    final = folder/"joint_prefix.csv"
    pd.DataFrame(output).to_csv(final, index=False, lineterminator="\n")
    stamp.update(end=timestamp(), **totals, ledger_rows=sum(r["monthly_rows"]*r["sources"] for r in output),
                 sha256=digest(final))
    assert digest(Path(__file__)) == stamp["code"]
    (folder/"receipt.json").write_text(json.dumps(stamp, sort_keys=True, indent=2)+"\n")
    print(stamp, flush=True)
    assert not totals["differences"] and (pilot or stamp["ledger_rows"] == 621600)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--private", type=Path, required=True)
    cli.add_argument("--threads", type=int, default=1)
    cli.add_argument("--sample", action="store_true")
    args = cli.parse_args()
    if not __debug__ or args.private.resolve().is_relative_to(HERE.parents[1]):
        raise SystemExit("Use assertions and a new private folder outside the checkout")
    run(args.private, args.threads, args.sample)
