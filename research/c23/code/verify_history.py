"""Independent replay from dated public inputs, without the production episode engine.

Reconstruct lines and causal state with a scalar counter, audit every saved
date and forward scale, and reconcile the case populations to the ledgers.
Requires the external cache and the existing study outputs.
"""
from __future__ import annotations

from collections import defaultdict
from hashlib import sha256

import numpy as np
import pandas as pd

from build import Study
from panel import H, K, SIDES, MARGIN, OUT, WORK, write


def replay(hits, clears, boundary):
    ready = False
    last = None
    strikes = 0
    for i, (hit, clear, reset) in enumerate(zip(hits, clears, boundary)):
        if reset:
            if last is not None:
                yield dates, None, i
            last, strikes, ready = None, 0, False
        if hit and ready:
            if last is None:
                dates = []
            dates.append(i)
            last = i
        strikes = strikes+1 if clear else 0
        if strikes == 3:
            ready = True
            if last is not None:
                yield dates, i, i+1
                last = None
    if last is not None:
        yield dates, None, len(hits)


def scale(value, block):
    windows = np.lib.stride_tricks.sliding_window_view(np.diff(value), 60)
    v = np.r_[np.full(60, np.nan), windows.std(axis=1, ddof=1)]
    v[60:][block[:-60] != block[60:]] = np.nan
    v[v <= 0] = np.nan
    return v


def verify_paths(f, block, subset, tape, positions):
    """Independent rolling scale and forward counts at all three anchors."""
    v = f.value.to_numpy()
    sd = scale(v, block)
    z = np.full(len(v), np.nan)
    observed = 0
    for h in H:
        same = block[h:] == block[:-h]
        z.fill(np.nan)
        z[:-h] = np.where(same, (v[h:]-v[:-h])/(sd[:-h]*np.sqrt(h)), np.nan)
        np.testing.assert_allclose(z, tape["r"+str(h)][positions], atol=2e-7, rtol=2e-7)
        for name, key in [("start", "start"), ("end", "end"), ("confirmed", "confirmed_on")]:
            ok = subset[key].notna()
            ix = pd.Index(f.date).get_indexer(subset.loc[ok, key])
            assert (ix >= 0).all()
            y = subset.loc[ok, name+"_s"+str(h)]
            np.testing.assert_allclose(y, z[ix], atol=2e-7, rtol=2e-7)
            observed += y.notna().sum()
    return observed


def check_ledger():
    x = Study()
    saved = pd.read_csv(OUT/"stays.csv")
    rarity = pd.read_csv(OUT/"rarity.csv").set_index(["market", "L", "side"])
    assert len(rarity) == len(x.meta)*10 and rarity.index.is_unique
    assert set(saved.margin) == {MARGIN} and set(rarity.margin) == {MARGIN}
    assert not saved.duplicated(["market", "side", "L", "start"]).any()
    assert not {"close", "high", "low", "value"} & set(saved)
    expected = defaultdict(list)
    rows = []
    for market, meta in x.meta.iterrows():
        path = WORK/"bars"/(market+".csv")
        assert sha256(path.read_bytes()).hexdigest() == meta.tape_sha256
        f = pd.read_csv(path)
        day = f.date.to_numpy()
        assert len(f) == meta.n and (day[1:] > day[:-1]).all()
        positions = np.arange(int(meta.offset), int(meta.offset+meta.n))
        assert (day == x.date(positions)).all()
        hard = pd.to_datetime(f.date).diff().dt.days.gt(30)
        block = (hard | (f.segment != f.segment.shift())).cumsum().to_numpy()
        cal = pd.read_csv(WORK/"atr"/(market+".csv"), float_precision="round_trip")
        assert (cal.date == f.date).all()
        close = f.close.to_numpy()
        c = f.close.shift().where(np.r_[False, block[1:] == block[:-1]])
        observed = (f.high > f.low) & (f.high >= f.close) & (f.low <= f.close) & c.notna()
        tr = pd.concat([f.high-f.low, (f.high-c).abs(), (f.low-c).abs()], axis=1).max(axis=1)
        real = tr.where(observed).rolling(14).mean()
        proxy = (f.close-c).abs().rolling(14).mean()*cal.ratio
        np.testing.assert_allclose(real.fillna(proxy), cal.atr, atol=1e-10, rtol=1e-10)
        np.testing.assert_equal((real.isna() & proxy.notna()).to_numpy(), cal.is_proxy.to_numpy().astype(bool))
        is_proxy, atr = cal.is_proxy.to_numpy(), cal.atr.to_numpy()
        subset = saved[saved.market == market]
        paths = verify_paths(f, block, subset, x, positions)
        aliases = subset.fillna("").groupby(["L", "side"])
        seen = 0
        for length in [63, 126, 252, 504, 1260]:
            grouped = f.close.groupby(hard.cumsum())
            lo = grouped.transform(lambda g: g.rolling(length).min()).to_numpy()
            hi = grouped.transform(lambda g: g.rolling(length).max()).to_numpy()
            width = hi-lo
            reset = np.r_[True, block[1:] != block[:-1]] | ~(width > 0)
            for s, label in SIDES.items():
                inward = (close-lo if s == 1 else hi-close)
                edge = (.1+1.e-12)*width
                hit = (inward <= edge) & (width > 0)
                clear = inward > edge + MARGIN*atr
                runs = list(replay(hit, clear, reset))
                count = rarity.loc[market, length, label]
                assert len(runs) == count.starts, (market, length, label, len(runs), count.starts)
                if not runs:
                    continue
                g = aliases.get_group((length, label))
                assert len(g) == len(runs) and g.end.ne("").sum() == count.ended
                assert g.proxy_atr.sum() == count.proxy_stays
                assert g.age.max() == count.longest
                for j, (row, (active, end, until)) in enumerate(zip(g.itertuples(), runs, strict=True)):
                    a, b = active[0], active[-1]
                    assert row.segment == f.segment.iat[a] and block[a] == block[until-1]
                    assert row.start == day[a] and row.last_inside == day[b]
                    assert row.age == b-a+1 and row.closes_outside == b-a+1-len(active)
                    assert row.end == (day[b] if end is not None else "")
                    assert row.confirmed_on == (day[end] if end is not None else "")
                    assert row.proxy_atr == int(is_proxy[a:until].any())
                    record = a + (close[a:b+1]*s).argmin()
                    assert row.record_date == day[record]
                    if end is not None and b+60 < len(day) and block[b] == block[b+60]:
                        assert row.lasting60 == int((s*close[b+1:b+61]).min() >= s*close[record])
                    for k in (1, 5, 10, 20, 21, 41, 45):
                        when = next((i for i in active if i-a+1 >= k), None)
                        if k > 1:
                            assert getattr(row, "first"+str(k)) == (day[when] if when is not None else "")
                        if length == 252 and k in K and when is not None:
                            expected[k, s].append(positions[when])
                    seen += 1
        assert seen == len(subset)
        rows.append(dict(market=market, sessions=len(f), stays=seen, proxy_n=subset.proxy_atr.sum(),
                         nonmissing_scaled_moves=paths, last_date=day[-1], replay="passed"))
    for (k, s), entries in expected.items():
        assert np.array_equal(x.cases["B", str(k), "reached", "once", s], entries)
    results = pd.DataFrame(rows)
    print("Replayed", results.stays.sum(), "stays and", results.nonmissing_scaled_moves.sum(), "scaled moves")
    write(results, "history_checks.csv")


if __name__ == "__main__":
    check_ledger()
