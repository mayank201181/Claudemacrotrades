"""Recompute pre-event states directly from the frozen common prices for an independent check.

Requires the normalized external cache. Local fixes, custom contract series and venue-specific
calendars have separate clocks. Their own topic code validates their original observations.
"""
from functools import lru_cache
from hashlib import sha256

import numpy as np
import pandas as pd

from sources import CODE, END, OUTPUT, verify


@lru_cache(maxsize=None)
def load(asset):
    return pd.read_csv(OUTPUT / (asset + ".csv"), index_col=0, parse_dates=[0]).value


def same(a, b):
    np.testing.assert_allclose(a, b, rtol=2e-7, atol=2e-7, equal_nan=True)


def state(d, asset, x=None):
    if x is None:
        x = load(asset)
    i = x.index.get_indexer(pd.DatetimeIndex(d.pre))
    assert (i >= 0).all()
    same(d.level, x.iloc[i])
    rates = asset in {"US2Y", "US10Y", "JP2Y"}
    for n, col, z in [(5, "w", "zw"), (21, "m", "zm")]:
        old = x.index.to_series().shift(n).iloc[i]
        assert old.fillna(pd.Timestamp(0)).tolist() == pd.to_datetime(d[col + "_start"]).fillna(pd.Timestamp(0)).tolist()
        r = (x.diff(n) * 100).round(9) if rates else x.pct_change(n, fill_method=None) * 100
        same(d[col], r.iloc[i])
        prev = r.rolling(252)
        same(d[z], ((r - prev.mean().shift()) / prev.std().shift()).iloc[i])
    for n in (50, 200):
        same(d["mean" + str(n)], x.rolling(n).mean().iloc[i])
    daily = x.diff() if rates else np.log(x).diff()
    vol = daily.rolling(20).std()
    same(d.rv, (vol / vol.rolling(252).median().shift()).iloc[i])
    return x, i


def returns(d, x, start, end, col, delta, bp=False):
    mask = d[end].notna() & d[col].notna()
    finish = x.index.get_indexer(pd.DatetimeIndex(d.loc[mask, end]))
    entry = start[mask.to_numpy()]
    assert (finish >= 0).all() and (finish - entry == delta).all()
    a, b = x.values[entry], x.values[finish]
    same(d.loc[mask, col], (b - a if bp else b / a - 1) * 100)
    return len(a)


def verify_prices():
    verify()
    coverage = pd.concat([pd.read_csv(CODE / s) for s in ["market_coverage.csv", "reference_coverage.csv"]])
    for row in coverage.itertuples():
        f = OUTPUT / (row.asset + ".csv")
        assert sha256(f.read_bytes()).hexdigest() == row.sha256
        x = load(row.asset)
        assert (x.index.min().date().isoformat(), x.index.max().date().isoformat(), len(x)) == (row.start, row.end, row.n)
        assert x.index.max() <= END and x.index.is_unique and x.index.is_monotonic_increasing
        same(x.iat[-1], row.last)
    assert sha256((OUTPUT / "positions.csv").read_bytes()).hexdigest() == (CODE / "positions.sha256").read_text().split()[0]
    us = load("US10Y")
    raw = pd.read_csv(CODE / "t16_crossings.csv", parse_dates=["event"])
    for level in [4., 4.5, 5., 5.5]:
        first = us[(us.shift() < level) & (us >= level)].loc["1990":]
        assert first.index.tolist() == raw.loc[raw.threshold == level, "event"].tolist()
    checked, exits = 0, 0
    for k in [1, 2, 3, 4, 8, 9, 10, 13, 14, 15, 16, 17, 18]:
        events = pd.read_csv(CODE / f"t{k:02d}_events.csv", low_memory=False)
        for asset, d in events.groupby("asset"):
            if (asset not in set(coverage.asset) and k != 10) or (k == 14 and asset == "Brent"):
                continue
            if k == 3 and asset == "USDKRW":
                # USDKRW has a separate noon history and an intraday comparison in this study.
                continue
            override = None
            if k == 10 and asset != "USDJPY":
                cc = asset[:3]
                usd_value = load(cc + "USD") if cc in ["GBP", "EUR", "AUD", "NZD"] else 1 / load("USD" + cc)
                override = (usd_value * load("USDJPY")).dropna()
            if k == 14 and asset == "Gold":
                # A duplicate 2 January 2007 print lacked a fresh settlement.
                override = load(asset).drop(pd.Timestamp("2007-01-02"))
            x, i = state(d, asset, override)
            checked += len(d)
            if k == 1:
                for h in (0, 5):
                    exits += returns(d, x, i, f"end{h}", f"D{h}", h + 1, asset == "US2Y")
            if k == 2:
                s = load("SPX")
                ix = s.index.get_indexer(pd.DatetimeIndex(d.entry))
                assert (ix > 0).all() and (s.index[ix - 1] == pd.DatetimeIndex(d.pre)).all()
                p = x.loc[s.index[ix]].to_numpy()
                same(p, d.entry_level)
                for h in [5, 20, 60]:
                    assert (s.index[ix + h] == pd.DatetimeIndex(d[f"exit{h}"])).all()
                    q = x.loc[s.index[ix + h]].to_numpy()
                    same(d[f"+{h}"], q - p if asset == "VIX" else (q / p - 1) * 100)
                    exits += len(d)
            if k == 3:
                assert pd.to_datetime(d.event).tolist() == x.index[i+1].tolist()
                assert pd.to_datetime(d.entry).tolist() == x.index[i+2].tolist()
                for h in (5, 20):
                    exits += returns(d, x, i+1, f"exit{h}", f"D{h}", h)
                    exits += returns(d, x, i+2, f"exit{h}", f"Late{h}", h-1)
            if k == 4:
                for h in (0, 20, 60):
                    exits += returns(d, x, i, f"end_{h}", "D0" if h == 0 else f"+{h}", h + 1)
            if k == 8:
                for h in (0, 5):
                    exits += returns(d, x, i, f"exit{h}", f"D{h}", h + 1, asset == "JP2Y")
            if k == 9 and asset == "EURUSD":
                for h in (0, 2, 5, 20):
                    exits += returns(d, x, i, f"exit_{h}", f"D+{h} %", h + 1)
            if k == 10:
                for window in d.itertuples():
                    pre = x.loc[:f"{window.year-1}-12-23"]
                    jan = x.loc[f"{window.year}-01"]
                    assert str(pre.index[-1].date()) == window.pre
                    for j in (5, 10):
                        assert str(jan.index[j-1].date()) == getattr(window, f"exit{j}")
                        same((jan.iat[j-1] / pre.iat[-1] - 1) * 100, getattr(window, f"J{j}"))
                        exits += 1
            if k == 13:
                if asset == "USDKRW":
                    # Topic 13 keeps H.10 noon through its last observed event, including December.
                    from markets import h10
                    x = h10("KO")
                    i = x.index.get_indexer(pd.DatetimeIndex(d.pre))
                    assert (i >= 0).all()
                assert d["+5"].isna().equals((pd.to_datetime(d.exit5) - pd.to_datetime(d.exit0)).dt.days.gt(13))
                for h in (0, 5):
                    exits += returns(d, x, i, f"exit{h}", "D0" if h == 0 else "+5", h + 1)
            if k == 14:
                for r in d.itertuples():
                    a = pd.Timestamp(r.pre)
                    b = pd.Timestamp(r.exit)
                    if pd.isna(r.RV):
                        assert x.index[x.index.get_loc(a)+1] == b
                        continue
                    assert a < pd.Timestamp(r.dec_year, 12, 24) <= b <= pd.Timestamp(r.dec_year, 12, 31)
                    days = x.loc[a:b]
                    assert len(days) == r.sessions + 1 and b == x.loc[:f"{r.dec_year}-12-31"].index[-1]
                    assert days.index[1].day >= 24 and days.index[1].month == 12
                    same(np.sqrt(252 * np.mean(np.diff(np.log(days.to_numpy())) ** 2)) * 100, r.RV)
                    exits += 1
                month = d.RV.isna()
                exits += returns(d[month], x, i[month], "exit", "Close %", 1)
            if k == 15:
                for r in d.itertuples():
                    nov = x.loc[f"{r.year - 1}-11"].iat[-1]
                    dec = x.loc[f"{r.year - 1}-12"]
                    assert str(dec.index[-1].date()) == r.pre
                    same((dec.iat[-1] / nov - 1) * 100, r.dec_pct)
                for h in [5, 10]:
                    exits += returns(d, x, i, f"exit{h}", f"J{h}", h)
                    exits += returns(d, x, i+1, f"exit{h}", f"late{h}", h-1)
            if k == 16:
                assert (x.index[i+1] == pd.DatetimeIndex(d.entry)).all()
                same(x.iloc[i+1], d.D)
                for h in (5, 12, 20, 60):
                    exits += returns(d, x, i+1, f"exit{h}", f"D{h}", h, asset == "US10Y")
            if k == 17:
                for h in (0, 5):
                    exits += returns(d, x, i, f"date_{h}", f"d{h}_bp", h + 1, True)
            if k == 18:
                a = x.loc[pd.DatetimeIndex(d.event)].to_numpy()
                same(a, d.entry_px)
                for h in [8, 15]:
                    b = x.loc[pd.DatetimeIndex(d[f"exit{h}"])].to_numpy()
                    same((b / a - 1) * 100, d[f"spot{h}"])
                    if h == 15:
                        same((a / b - 1) * 100, d.local15)
                    exits += len(d)
    print(f"{len(coverage)} price hashes and positions checked. Recomputed {checked} common states and {exits} outcomes.")


if __name__ == "__main__":
    verify_prices()
