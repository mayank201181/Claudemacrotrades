"""Post-run audit of the sole confirmation, using the blind raw-data reader.

Rebuild the USDJPY reversal indicator and ordinary matches across all possible
calendar dates. Translate boolean event masks with roll(), independently of
the engine that shifts indices. Also verify the two period-specific tails.
"""
import argparse
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
import independent as raw

HERE = Path(__file__).resolve().parent


def check(root):
    new, _, blocked = raw.calendars(root / "sources/ff.csv")
    with ZipFile(root / "market/intraday_raw/USDJPY.zip") as z:
        bars = raw.daily(z, raw.hourly(root / "sources/USDJPY_60.json"))
    normal, multiplier, post = raw.measures(bars)
    z = bars.close.diff().to_numpy() * multiplier
    ok = np.asarray(bars.index >= raw.START)
    skip = bars.index.searchsorted(blocked)
    ok[skip[skip < len(ok)]] = False
    scores = pd.Series(index=bars.index, dtype=float)
    indices = np.arange(len(bars))
    for i in indices[np.isfinite(z + post) & (z != 0) & (bars.index >= raw.START)]:
        j = raw.match(i, indices, z, normal, bars.index, ok)
        j = j[np.isfinite(post[j])]
        if len(j):
            scores.iat[i] = int(z[i]*post[i] < 0) - np.mean(z[j]*post[j] < 0)
    days = pd.bdate_range(raw.START, raw.END)
    groups = [days[days < raw.SPLIT], days[days >= raw.SPLIT]]
    shifts = pd.read_csv(HERE / "audit/shifts.csv")
    rng = np.random.default_rng(411227)
    accum = []
    for group, col in zip(groups, ("early_offset", "late_offset")):
        # Preserve both missing observations and the original era of each observation.
        np.testing.assert_array_equal(shifts[col], rng.integers(21, len(group)-20, size=2000))
        dates = group.isin(new.index)
        score = scores.reindex(group).to_numpy()
        good = np.isfinite(score)
        aggregate = []
        for offset in [0, *shifts[col]]:
            select = np.roll(dates, offset) & good
            aggregate.append((select.sum(), score[select].sum()))
        accum.append(np.asarray(aggregate))
    audit = pd.DataFrame({"draw": np.arange(len(shifts)+1)})
    published = pd.read_csv(HERE / "tests.csv", nrows=1).iloc[0]
    assert published.test == "USDJPY/new/close/5/fade"
    for prefix, totals in zip(("", "early_", "late_"), (sum(accum), *accum)):
        count, total = totals.T
        excess = total / count
        audit[prefix + "n"] = count.astype(int)
        audit[prefix + "excess"] = excess
        tail = int((excess[1:] >= excess[0]-1e-12).sum())
        print(prefix or "pooled", int(count[0]), excess[0], tail, (tail+1)/2001)
        np.testing.assert_allclose([count[0], excess[0], (tail+1)/2001],
                                   [published[prefix+c] for c in ("n", "edge", "p")], atol=1e-9, rtol=0.)
    audit.to_csv(HERE / "audit/primary_null.csv", float_format="%.12g", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    check(parser.parse_args().cache)
