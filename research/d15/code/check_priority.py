"""Independent checks on the D15 headline denominators using cached public inputs."""
from io import BytesIO
from hashlib import sha256
from zipfile import ZipFile
import numpy as np
import pandas as pd

import common as c


def verify_clock():
    # Compare each C12 event for which a leveraged-fund feature was published.
    raw = c.blob(c.C12, "research/c12/events.csv")
    ev = pd.read_csv(BytesIO(raw), parse_dates=["pre_date"], dtype={"tff_code": str})
    count = 0
    for code, events in ev.dropna(subset=["tff_net"]).groupby("tff_code"):
        h = c.tff(code).reindex(events.pre_date, method="ffill")
        np.testing.assert_allclose(events.tff_net, h.pos, atol=0)
        np.testing.assert_allclose(events.tff_pctile, h.pctile, atol=1e-6, equal_nan=True)
        count += len(h)
    fed = ev.loc[ev.bank.eq("Fed") & ev.pre_date.notna()]
    for n in (5, 21):
        rate = c.y2().diff(n).mul(100).reindex(fed.pre_date, method="ffill")
        np.testing.assert_allclose(rate, fed[f"y2_{n}_bp"], atol=.01, equal_nan=True)
    print(f"C12 agrees on {count} TFF net and percentile pairs, {len(fed)} Fed 5- and 21-print moves.")
    # No state survives an interior blank in its own lookback.
    fx = c.usdjpy().copy()
    fx.iloc[-4] = np.nan
    invalid = c.state(fx).iloc[-1][["w5", "w21", "ma50", "ma200", "rv"]]
    assert invalid.isna().all()
    assert c.tff("097741").index[-1] == pd.Timestamp("2026-12-23")
    assert c.tff("097741").obs.iloc[-1] == pd.Timestamp("2026-12-21")
    for s in [c.y2(), c.y10(), c.usdjpy()]:
        assert s.reindex(c.AUDIT).notna().tolist() == [True, True, True, False, False, False, True]
    # A state for an early close cannot use a later US publication that day.
    late = c.state(c.usdjpy(), "097741")
    early = c.state(c.usdjpy(), "097741", early=True)
    assert late.loc["2026-12-23", "pos"] != early.loc["2026-12-23", "pos"]
    assert late.loc["2026-12-22", "pos"] == early.loc["2026-12-23", "pos"]
    # Missing fields are penalised, less than three matched blocks are ineligible.
    target = late.iloc[-1]
    a = pd.DataFrame([target.copy() for _ in range(3)] + [target + 2., target - 2.]).reset_index(drop=True)
    a.loc[1, "w5"] = np.nan
    a.loc[2, ["w5", "w21", "ma50", "ma200", "rv"]] = np.nan
    near = c.nearest(a, target)
    assert near.index.tolist()[:2] == [0, 1] and 2 not in near.index and near.distance.iloc[0] == 0 < near.distance.iloc[1]


def verify_minutes():
    # Re-read archive with no study clock or event-filter functions.
    d = c.D
    f = pd.read_csv(d / "t01_events.csv", parse_dates=["date", "release_utc"])
    ev = f.set_index("date")
    assert len(ev) == 239 and ev.index.is_unique
    np.testing.assert_allclose(ev.jobs_actual - ev.jobs_survey, ev.jobs)
    np.testing.assert_allclose(ev.jobs / ev.jobs.expanding(12).std().shift(1), ev.jobs_z,
                               equal_nan=True, atol=1e-6)
    release = ev.release_utc.astype("int64") // 10**9
    start = release - 60
    hour = release + 59 * 60
    # Locate the final print finishing by 17:00, at most two minutes old.
    close = (ev.index + pd.Timedelta(hours=16, minutes=59)).tz_localize(c.NY).asi8 // 10**9
    times = np.concatenate([start, hour, close, close-60, close-120])
    observed = []
    extremes = []
    with ZipFile(d / ".cache/t01/USDJPY.zip") as archive:
        for name in archive.namelist():
            if "/1/" not in name or not name.endswith(".parquet"):
                continue
            frame = pd.read_parquet(BytesIO(archive.read(name)))
            frame = frame.loc[frame.volume.gt(0) & frame.close.between(frame.low, frame.high)]
            observed.append(frame.loc[frame.time.isin(times), ["time", "close"]])
            for a, b in (("2007-12-28 08:00", "2008-01-04"), ("2018-12-28 08:00", "2019-01-04")):
                t0, t1 = [pd.Timestamp(t, tz="UTC").timestamp() for t in [a, b]]
                sub = frame.loc[frame.time.between(t0 - 60, t1, inclusive="left")]
                if len(sub):
                    extremes.append((a[:10], sub))
    s = pd.concat(observed).set_index("time").close
    assert s.index.is_unique
    recalc = pd.DataFrame({"pre": s.reindex(start).values, "hour": s.reindex(hour).values,
                           "close": s.sort_index().reindex(close, method="ffill", tolerance=120).values}, index=ev.index)
    q = pd.read_csv(d / ".cache/t01/USDJPY_panel.csv", index_col=0, parse_dates=True)
    for a, b in zip(["pre", "hour", "close"], ["p", "h", "c"]):
        good = recalc[a].notna()
        n = int(good.sum())
        assert n == 239
        np.testing.assert_allclose(recalc.loc[good, a], q.loc[ev.index[good], b], atol=1e-8)
        print(a, n, "minute endpoints checked")
    one = q.c.shift(-1).reindex(ev.index)
    for name, mask in [("miss", ev.jobs <= -50), ("ordinary", ev.jobs.abs() < 50),
                       ("all", ev.jobs.notna())]:
        event = mask & recalc.hour.lt(recalc.pre)
        late = int((event & recalc.close.gt(recalc.hour)).sum())
        nex = int((event & one.gt(recalc.close)).sum())
        assert recalc.close[event].notna().all() and one[event].notna().all()
        print(name, int(event.sum()), late, nex)
        assert (int(event.sum()), late, nex) == {
            "miss": (43, 26, 24), "ordinary": (48, 17, 28), "all": (107, 49, 59)}[name]
    cases = pd.read_csv(d / "t02_cases.csv", index_col="start")
    for stamp in {k for k, _ in extremes}:
        part = pd.concat([f for k, f in extremes if k == stamp]).sort_values("time")
        lo = 100 * (part.low.iloc[1:].min() / part.close.iloc[0] - 1)
        assert abs(cases.at[stamp, "shut_low"] - lo) < .00001
        print(stamp, "to first Tokyo open, extreme verified", round(lo, 3))
    turn = cases.loc[cases.family.eq("Turn"), ["dec", "jan", "shut"]].dropna()
    np.testing.assert_allclose(100 * ((1+turn.dec/100)*(1+turn.jan/100) - 1),
                               turn.shut, atol=.00002)
    assert len(turn) == 24


def verify_vol():
    from t03_sources import checked_panel
    panel, _ = checked_panel()
    assert panel.loc["2026-12-28", "VIX"] > panel.loc["2026-12-24", "VIX"]
    assert panel.MOVE.iloc[-1] / panel.MOVE.iloc[-2] > 1.05
    assert panel.MOVE.iloc[-1] / panel.MOVE.iloc[-6] < 1.05
    summary = pd.read_csv(c.D / "t03_summary.csv")
    starts = pd.read_csv(c.D / "t03_dates.csv", index_col=0, parse_dates=True)
    for screen, horizon in [("Both1", 1), ("Both5", 5)]:
        days = starts.index[starts[screen] == 1]
        idx = panel.index.get_indexer(days)
        assert np.all(idx >= 63) and np.all(np.diff(idx) > 10)
        # Inspect the exact selection and compute each subsequent five-session
        # size from raw S&P closes, before comparing to the stored all-date cut.
        paths = []
        for j in idx:
            assert panel.VIX.iloc[j] == panel.VIX.iloc[j-62:j+1].min()
            assert panel.MOVE.iloc[j] >= 1.05 * panel.MOVE.iloc[j-horizon]
            if j+5 < len(panel) and panel.index[j+5].year == panel.index[j].year:
                p = panel.SPX.iloc[j:j+6].to_numpy()
                paths.append(125.33 * abs(np.log(p[1:] / p[:-1])).mean())
        row = summary.loc[(summary.screen == screen) & (summary.h == 5)
                          & (summary.asset == "Size") & (summary.era == "1990-2026")].iloc[0]
        assert len(paths) == row.n and (np.array(paths) < row.all_median).sum() == row.hits
        print(screen, int(row.hits), "/", len(paths), "S&P sizes below all-date median")


if __name__ == "__main__":
    target = c.D.parents[1] / "astra_tasks/D15_daily_2026-12-29.md"
    assert sha256(target.read_bytes()).hexdigest() == "c2e1c8c4e0fd895175de45fc13c9cdafaf8ee662086d574dedf2ad6fd8ae56b9"
    verify_clock()
    verify_minutes()
    verify_vol()
