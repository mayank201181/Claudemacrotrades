"""Laggard scan (drivers_live/laggard.py): synthetic checks of the residual flag, direction and trigger."""
from datetime import date

import numpy as np
import pandas as pd

from drivers_live import laggard as L


def _panel(n=700, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2024-01-01", periods=n)
    common = rng.normal(0, 0.03, n).cumsum()
    df = pd.DataFrame({f"M{i}": 3 + common + rng.normal(0, 0.01, n).cumsum() for i in range(6)}, index=idx)
    return df


def test_laggard_flag_and_receive_direction():
    df = _panel()
    # Peers rally 40 bp over the last 21 sessions; M0 stays put: M0 is a laggard, catch-up = receive.
    ramp = np.linspace(0, -0.40, 21)
    for c in df.columns[1:]:
        df.loc[df.index[-21:], c] = df[c].iloc[-22] + ramp
    df.loc[df.index[-21:], "M0"] = df["M0"].iloc[-22]
    groups = {c: "g10" for c in df.columns}
    res = L.analyse(df, "bp", groups)
    assert res["M0"]["h"]["1m"]["flag"] == "laggard"
    from datetime import datetime, timezone
    now = datetime.combine(df.index[-1].date() + pd.offsets.BDay(1), datetime.min.time(), timezone.utc)
    rows = L.rows_out(res, df, "bp", None, {}, {c: 50 for c in df.columns}, now=now)
    m0 = next(r for r in rows if r["key"] == "M0")
    assert m0["flag"] == "laggard" and m0["direction"] == "receive"
    assert m0["trigger"]["rule"].startswith("close below")
    # A thin tape downgrades the flag.
    thin = L.rows_out(res, df, "bp", None, {}, {c: 3 for c in df.columns}, now=now)
    assert next(r for r in thin if r["key"] == "M0")["flag"] == "thin"
    L.audit({"rates": {"1Y": rows}})


def test_fx_direction_for_eurusd_quote():
    # EURUSD quoted inverse to USD: catch-up "USD up" means the quote must fall.
    s = pd.Series(np.linspace(1.10, 1.05, 30), index=pd.bdate_range("2026-01-01", periods=30))
    t = L.trigger(s, up=False)
    assert t["status"] == "TRIGGERED" and t["last"] < t["prior5_low"]
    flat = pd.Series([1.0] * 29 + [1.001], index=pd.bdate_range("2026-01-01", periods=30))
    assert L.trigger(flat, up=False)["status"] == "ARMED"


def test_rate_series_pools_thin_days():
    held = {"2026-12-01": {"GBP SONIA|2": [4.0, 4.01, 4.02]},
            "2026-12-02": {"GBP SONIA|2": [4.05]},
            "2026-12-03": {"GBP SONIA|2": [4.03, 9.0]}}
    s, n = L.rate_series(held, "GBP SONIA", 2)
    assert s[date(2026, 12, 1)] == 4.01
    assert date(2026, 12, 2) in s.index and n[date(2026, 12, 2)] == 1  # level pooled, count = own prints only
    assert all(v < 5 for v in s.values)  # the 9.0 print is off-market and dropped


def test_carried_level_keeps_its_date_and_makes_no_flag():
    df = _panel()
    ramp = np.linspace(0, -0.40, 21)
    for c in df.columns[1:]:
        df.loc[df.index[-21:], c] = df[c].iloc[-22] + ramp
    df.loc[df.index[-21:], "M0"] = df["M0"].iloc[-22]
    raw = df.copy()
    raw.loc[raw.index[-1], "M0"] = np.nan          # M0 missed the latest session
    filled = raw.ffill(limit=2)
    res = L.analyse(filled, "bp", {c: "g10" for c in df.columns}, raw=raw)
    h = res["M0"]["h"]["1m"]
    assert h["carried_sessions"] == 1 and h["date"] == raw.index[-2].date().isoformat()
    assert h["flag"] == ""


def test_delayed_panel_is_stale_not_armed():
    # The whole panel stops (no carried endpoints), but the build runs days later: the flag must not stay ARMED.
    from datetime import datetime, timezone
    df = _panel()
    ramp = np.linspace(0, -0.40, 21)
    for c in df.columns[1:]:
        df.loc[df.index[-21:], c] = df[c].iloc[-22] + ramp
    df.loc[df.index[-21:], "M0"] = df["M0"].iloc[-22]
    res = L.analyse(df, "bp", {c: "g10" for c in df.columns})
    last = df.index[-1].date()
    fresh = L.rows_out(res, df, "bp", None, {}, {c: 50 for c in df.columns},
                       now=datetime.combine(last + pd.offsets.BDay(1), datetime.min.time(), timezone.utc))
    m0 = next(r for r in fresh if r["key"] == "M0")
    assert m0["flag"] == "laggard" and m0["overdue_sessions"] == 0
    late = L.rows_out(res, df, "bp", None, {}, {c: 50 for c in df.columns},
                      now=datetime.combine(last + pd.offsets.BDay(4), datetime.min.time(), timezone.utc))
    m0 = next(r for r in late if r["key"] == "M0")
    assert m0["flag"] == "stale" and m0["stale_flag"] == "laggard" and m0["overdue_sessions"] == 3
    assert m0["trigger"]["status"] == "STALE"
