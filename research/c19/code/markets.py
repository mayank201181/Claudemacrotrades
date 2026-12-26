"""Timed ISM moves and directional attribution. Run after predictions, or --saved.

Each asset has one tape per path. No clock substitution, price filling or
extrapolation. Baselines with no side report raw moves, never dummy zero payoffs.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "tables"
NY = "America/New_York"
MODELS = ("ridge", "level", "news", "change", "components")
# Futures moves are PRICE bp. No fixed duration approximations to yield bp.
EXPOSURE = {"TU": -1, "TY": -1, "DX": 1, "DXY": 1, "SPX": 1, "US10Y": 1}
EXCEPTIONS = {("M", "2014-06-02"), ("M", "2015-08-03"), ("S", "2014-03-05")}
POST = ("m30", "m60", "close")
DRIFTS = ("regional", "regional_5", "mfg", "mfg_5")
KEY = ["target", "month"]


def write(frame, name):
    frame.to_csv(TABLES / f"market_{name}.csv", index=False, float_format="%.10g")


def signals():
    p = pd.read_csv(TABLES / "predictions.csv")
    p = p.loc[(p.stage == "final") & p.model.isin(MODELS) & p.surprise.notna()].copy()
    for field in ("release_utc", "anchor_utc"):
        p[field] = pd.to_datetime(p[field], utc=True, format="mixed")
    p = p[p.release_utc.dt.year.between(2010, 2026)]
    assert p.target.isin(["M", "S"]).all() and len(p)
    assert not p.duplicated(KEY + ["vintage", "model"]).any()
    assert p.side.dropna().isin([-1, 0, 1]).all()
    # A missing model and a scored "no lean" can have different meanings.
    assert p.groupby(KEY)[["release_utc", "surprise", "sd"]].nunique(dropna=False).le(1).all().all()
    return p


def signed_move(asset, start, end):
    """Market units. Orientation is applied later, independently for each lean."""
    if asset == "US10Y":
        return 100 * (end - start)
    return 10_000 * (end / start - 1)


def drift(tape, dt, anchor, pre, label):
    """Include the anchor reaction, then strip its first five minutes separately."""
    out = {label: np.nan, label + "_5": np.nan}
    if pd.isna(anchor):
        out[label + "_status"] = "no anchor"
        return out
    assert anchor < dt
    a = anchor.tz_convert(NY)
    start, end = a.date(), dt.date()
    sessions = tape.sessions
    n = sessions.searchsorted(end, side="right") - sessions.searchsorted(start)
    out[label + "_sessions"] = n
    if start not in sessions or end not in sessions:
        out[label + "_status"] = "outside session grid"
    elif n > 2:
        out[label + "_status"] = "over two sessions"
    elif a.minute % tape.width or a.second or a.microsecond:
        out[label + "_status"] = "off grid"
    else:
        prior = tape.prices.get(a - pd.Timedelta(minutes=tape.width), np.nan)
        if pd.isna(prior):
            out[label + "_status"] = "no pre-anchor bar"
        else:
            out[label + "_status"] = "observed"
            out[label] = signed_move(tape.asset, prior, pre)
            if tape.width == 5 and a + pd.Timedelta(minutes=5) < dt:
                out[label + "_5"] = signed_move(tape.asset, tape.prices.get(a, np.nan), pre)
    return out


def path(target, month, utc, anchor, mfg, asset, alternatives):
    """UTC from the calendar. Tapes are indexed by NY bar OPEN, including DST."""
    dt = utc.tz_convert(NY)
    out = dict(target=target, month=month, asset=asset, release_ny=dt.isoformat(),
               anchor_ny=anchor.tz_convert(NY).isoformat() if pd.notna(anchor) else "",
               mfg_ny=mfg.tz_convert(NY).isoformat() if pd.notna(mfg) else "",
               unit="yield bp" if asset == "US10Y" else "price bp",
               status="outside tape or incomplete hour")
    if ((target, str(dt.date())) in EXCEPTIONS or
            dt.strftime("%H:%M:%S") != "10:00:00"):
        return dict(out, status="intraday corrections" if str(dt.date()) == "2014-06-02" else "exceptional clock")
    for tape in alternatives:
        assert tape.asset == asset and tape.width in (5, 60)
        delta = pd.Timedelta(minutes=tape.width)
        idx = pd.date_range(dt - delta, periods=1 + 60 // tape.width, freq=delta)
        if idx[0] < tape.prices.index[0] or idx[-1] > tape.prices.index[-1]:
            continue
        bars = tape.prices.reindex(idx)
        if bars.isna().any():
            continue
        pre = bars.iloc[0]
        if tape.daily is not None:
            close = tape.daily.get(dt.date(), np.nan)
            close_label = "official daily index"
        else:
            close = tape.prices.get(dt.replace(hour=tape.end_hour) - delta, np.nan)
            close_label = f"{tape.end_hour:02}:00 NY"
        out.update(status="observed", tape=tape.name, bar_minutes=tape.width,
                   pre_bar_open_ny=idx[0].isoformat(), close_clock=close_label,
                   m30=signed_move(asset, pre, bars.iloc[6]) if tape.width == 5 else np.nan,
                   m60=signed_move(asset, pre, bars.iloc[-1]), close=signed_move(asset, pre, close))
        if asset == "TY":
            out.update(ticks30=(bars.iloc[6] - pre) * 64, ticks60=(bars.iloc[-1] - pre) * 64)
        out.update(drift(tape, dt, anchor, pre, "regional"))
        out.update(drift(tape, dt, mfg, pre, "mfg"))
        break
    return out


def events(p, tapes):
    assert set(tapes) == set(EXPOSURE)
    times = p[KEY + ["release_utc", "anchor_utc"]].drop_duplicates().sort_values(KEY)
    assert not times.duplicated(KEY).any(), "expect one common calendar per target/month"
    m_dates = times[times.target == "M"].set_index("month").release_utc
    rows = []
    for t in times.itertuples():
        mfg = m_dates.get(t.month, pd.NaT) if t.target == "S" else pd.NaT
        if pd.notna(mfg) and (mfg >= t.release_utc or
                               ("M", str(mfg.tz_convert(NY).date())) in EXCEPTIONS):
            mfg = pd.NaT
        for asset, alternatives in tapes.items():
            rows.append(path(t.target, t.month, t.release_utc, t.anchor_utc,
                             mfg, asset, alternatives))
    return pd.DataFrame(rows)


def stats(group, field, oriented=True):
    """Positive payoff = market moved in the direction associated with the lean."""
    q = group[group[field].notna()]
    raw = q[field].to_numpy()
    y = raw * q.direction.to_numpy() if oriented else np.empty(0)
    return dict(n=len(q), raw_mean_bp=raw.mean() if len(raw) else np.nan,
                raw_median_bp=np.median(raw) if len(raw) else np.nan,
                abs_mean_bp=np.abs(raw).mean() if len(raw) else np.nan,
                abs_median_bp=np.median(np.abs(raw)) if len(raw) else np.nan,
                aligned_mean_bp=y.mean() if len(y) else np.nan,
                aligned_median_bp=np.median(y) if len(y) else np.nan,
                positive=int((y > 0).sum()) if len(y) else np.nan,
                zero=int((y == 0).sum()) if len(y) else np.nan)


def attribution(p, e):
    assert e.groupby(KEY).asset.nunique().eq(len(EXPOSURE)).all()
    assert not e.duplicated(KEY + ["asset"]).any()
    a = p.merge(e, on=KEY, how="left", validate="many_to_many")
    assert len(a) == len(p) * len(EXPOSURE) and a.asset.notna().all()
    a["direction"] = a.side * a.asset.map(EXPOSURE)
    a["result"] = np.sign(a.side * a.surprise)
    rows, priced, periods = [], [], []
    for keys, g in a.groupby(["target", "vintage", "model", "asset"], sort=True):
        base = dict(zip(["target", "vintage", "model", "asset"], keys))
        yes = g[g.side.abs() == 1]
        no = g[(g.side == 0) & g.forecast.notna()]
        ordinary = g[g.surprise.abs() < g.sd]
        groups = {"all": g, "ordinary": ordinary, "no lean": no, "lean": yes,
                  "right": yes[yes.result > 0], "wrong": yes[yes.result < 0],
                  "tie": yes[yes.result == 0],
                  "lean ordinary": yes[yes.surprise.abs() < yes.sd]}
        for name, group in groups.items():
            for field in ("regional", *POST):
                rows.append(dict(**base, group=name, horizon=field,
                                 **stats(group, field, name not in ("all", "ordinary", "no lean"))))
        # Attribution by release year uses the same splits as the survey test.
        yr = yes.year
        for period, mask in (("early", yr.between(2010, 2018)), ("late", yr >= 2019),
                             ("ex_20_21", ~yr.isin([2020, 2021])),
                             ("late_ex_20_21", (yr >= 2019) & ~yr.isin([2020, 2021])),
                             ("2020_21", yr.isin([2020, 2021]))):
            for horizon in ("regional", *POST):
                periods.append(dict(**base, period=period, horizon=horizon,
                                    **stats(yes[mask], horizon)))
        for field in DRIFTS:
            if field.startswith("mfg") and base["target"] != "S":
                continue
            case = yes.dropna(subset=[field])
            samples = {"all": case}
            if field.startswith("regional") and base["asset"] in ("TY", "TU"):
                risk = case.anchor_ny.str[5:7].isin(["02", "05", "08", "11"])
                samples["excluding roll months"] = case[~risk]
            if base["asset"] == "DX":
                # The futures file has no contract IDs. Drop the whole
                # quarterly delivery month rather than infer a roll date.
                quarterly = ["03", "06", "09", "12"]
                stamp = case.anchor_ny if field.startswith("regional") else case.mfg_ny
                risk = stamp.str[5:7].isin(quarterly) | case.release_ny.str[5:7].isin(quarterly)
                samples["excluding roll months"] = case[~risk]
            for sample, sub in samples.items():
                aligned = sub[field] * sub.direction > 0
                for name, part in [("both", sub), ("priced", sub[aligned]),
                                   ("unpriced", sub[~aligned])]:
                    for horizon in (field, *POST):
                        priced.append(dict(**base, anchor=field, sample=sample, drift=name,
                                           horizon="drift" if horizon == field else horizon,
                                           **stats(part, horizon)))
    return pd.DataFrame(rows), pd.DataFrame(priced), pd.DataFrame(periods)


def check_counts(payoff, pricing, periods):
    """Reconstruct all leaned means from disjoint subsets, including ties."""
    keys = ["target", "vintage", "model", "asset", "horizon"]

    def subtotal(frame, fields):
        sums = frame.assign(total=(frame.n * frame.aligned_mean_bp).fillna(0))
        return sums.groupby(fields)[["n", "total"]].sum().sort_index()

    full = subtotal(payoff[payoff.group == "lean"], keys)
    hit = subtotal(payoff[payoff.group.isin(["right", "wrong", "tie"])], keys)
    halves = subtotal(periods[periods.period.isin(["early", "late"])], keys)
    for computed in (hit, halves):
        assert computed.index.equals(full.index)
        np.testing.assert_allclose(full, computed, atol=1.e-8, rtol=1.e-10)
    fields = [*keys, "anchor", "sample"]
    both = subtotal(pricing[pricing.drift == "both"], fields)
    parts = subtotal(pricing[pricing.drift != "both"], fields)
    assert parts.index.equals(both.index)
    np.testing.assert_allclose(both, parts, atol=1.e-8, rtol=1.e-10)


def main(saved):
    p = signals()
    if not saved:
        from markets_data import load_tapes, reconcile

        book = load_tapes()
        e = events(p, book)
        reconcile(e)
        write(e, "events")
    # Always use the saved precision so both modes are identical.
    e = pd.read_csv(TABLES / "market_events.csv")
    for label in ("regional", "mfg"):
        ok = e[label].notna()
        assert e.loc[ok, label + "_sessions"].between(1, 2).all()
        assert (~e[label + "_5"].notna() | ok).all()
    assert e.loc[e.bar_minutes == 60, "m30"].isna().all()
    assert e.loc[e.status != "observed", [*DRIFTS, *POST]].isna().all().all()
    a, b, c = attribution(p, e)
    check_counts(a, b, c)
    write(a, "payoff")
    write(b[b.n > 0], "pricing")
    write(c[c.n > 0], "splits")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saved", action="store_true", help="reuse dated market_events.csv")
    main(parser.parse_args().saved)
