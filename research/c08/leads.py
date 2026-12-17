"""Build the monthly activity clocks without inspecting a single outcome."""
from __future__ import annotations

import argparse
import gzip
import numpy as np
import pandas as pd

from panel import LOCAL, cycle, macro
from snapshots import CACHE, END, ROOT

DAY = pd.Timedelta(days=1)


def archive(frame, path):
    """Compact, deterministic metadata for offline checks. No raw price files."""
    body = frame.to_csv(index=False, lineterminator="\n").encode()
    path.write_bytes(gzip.compress(body, compresslevel=9, mtime=0))


def raw_data(partial=False):
    blocks, meta = [], []
    for prefix in (["classic"] if partial else ["classic", "alt"]):
        r = pd.read_csv(CACHE / (prefix + ".csv"), parse_dates=["date", "available"],
                        float_precision="round_trip")
        m = pd.read_csv(ROOT / (prefix + "_map.csv"), keep_default_na=False)
        m = m[["series", "economy", "name", "official", "transform", "orientation", "freq", "source"]]
        if prefix == "alt":
            assert m.series.nunique() == 67
        blocks.append(r)
        meta.append(m.assign(origin=prefix))
    # CLI and PMI as leads. National IP serves as a target and, at monthly
    # frequency, as an activity comparator on other families.
    mx = macro().copy()
    if (CACHE / "china_orders.csv").exists():
        mx = pd.concat([mx, pd.read_csv(CACHE / "china_orders.csv",parse_dates=["date","available"])],
                       ignore_index=True)
    mx = mx[mx.freq == "M"].copy()
    names = {"CLI": "OECD CLI", "IP": "Industrial production YoY", "PMI": "Manufacturing PMI",
             "ORDERS": "Manufacturing new orders"}
    added = []
    for series, x in mx.groupby("series"):
        country = x.economy.iloc[0]
        code = series.split("_")[0]
        target = ("CLI_" if code == "IP" else "IP_")+country
        if code=="IP" and target not in set(mx.series):
            target = country+"_EXP"
        added.append(dict(series=series, economy=country, name=country+" "+names[code],
                          official=target, transform="level", orientation=1,
                          freq="M", source=x.source.iloc[-1], origin="macro"))
    blocks.append(mx)
    meta.append(pd.DataFrame(added))
    cols = ["series","economy","date","available","value","vintage","eligible"]
    data = pd.concat([b[cols] for b in blocks],ignore_index=True)
    registry = pd.concat(meta, ignore_index=True)
    assert not registry[["series","economy","name","transform","orientation","freq"]].drop_duplicates().series.duplicated().any()
    assert set(data.series) <= set(registry.series)
    assert set(registry.economy) <= set(LOCAL)
    assert data.date.le(data.available).all() and not data.duplicated(["series","date"]).any()
    return data, registry


def rolling_release(s, n):
    days = s.to_numpy(dtype="datetime64[D]").astype("int64")
    # Require every component rather than propagating a missing calendar date.
    x = pd.Series(days, index=s.index).where(s.notna())
    r = x.rolling(n).max()
    return pd.to_datetime(r.fillna(0).astype("int64"), unit="D").where(r.notna())


def monthly(g, spec):
    """A fixed backward filter. Index is reference month, publication is a separate clock."""
    g = g.sort_values("date").dropna(subset=["value","available"])
    g = g[(g.available <= END) & (g.date.dt.to_period("M") < END.to_period("M"))].copy()
    if g.empty:
        return None
    g["month"] = g.date.dt.to_period("M").dt.start_time
    g["eligible"] = g.eligible.astype(int)
    g["live"] = g.vintage.ne("prelaunch")
    a = g.groupby("month").agg(value=("value","mean"), available=("available","max"),
                               inputs=("value","size"), strict=("eligible","min"),live=("live","min"),
                               vintage=("vintage","last"), last=("date","max"))
    floor = {"D": 15, "W": 3, "M": 1}[spec.freq]
    a = a.reindex(pd.date_range(a.index.min(), a.index.max(), freq="MS", name="month"))
    a.loc[a.inputs.fillna(0)<floor, "value"] = np.nan
    # Close the aggregation period first, including on a weekend. Intraday
    # publication times are not assumed for macro data.
    if spec.freq != "M":
        last_day = pd.Series(a.index+pd.offsets.MonthEnd(0),index=a.index)
        a.loc[(last_day - a["last"]).dt.days > 7, "value"] = np.nan
        a["available"] = pd.concat([a.available, last_day+DAY], axis=1).max(axis=1, skipna=False)
    if spec['transform'] in ("yoy","delta"):
        den = a.value.shift(12)
        if spec['transform'] == "yoy":
            a["value"] = 100*(a.value/den.where(den>0)-1)
        else:
            a["value"] -= den
        a["strict"] = a.strict.eq(1) & a.strict.shift(12).eq(1)
        a["available"] = pd.concat([a.available,a.available.shift(12)],axis=1).max(axis=1,skipna=False)
    elif spec['transform'] != "level":
        raise ValueError((spec.series, spec['transform']))
    a["value"] *= int(spec.orientation)
    # Confirmation at t of an extremum at t-2 in the MA3. Both flanks require
    # two distinct, strictly less (or strictly greater) values than the centre.
    sm = a.value.rolling(3).mean().round(10)
    center = sm.shift(2)
    others = pd.concat([sm.shift(k) for k in (0,1,3,4)],axis=1)
    top = center > others.max(axis=1,skipna=False)
    bottom = center < others.min(axis=1,skipna=False)
    a["direction"] = bottom.astype(int) - top.astype(int)
    a["clock"] = a.available
    a["available"] = rolling_release(a.available,7)
    a["usable"] = (sm.rolling(5).count().eq(5) & a.available.notna() & a.available.le(END)
                   & (a.available <= a.index+pd.offsets.MonthEnd(0)+125*DAY))
    # A historical bundle may supply an already-released denominator.
    # It cannot supply a new observation in the seven-month turn path.
    a["usable"] &= a.live.eq(True).rolling(7).sum().eq(7)
    # Each series updates its state once on a release day. If a delayed
    # reference clears several windows, use only the latest reference.
    release = a.loc[a.usable,"available"]
    a.loc[release.index[release.duplicated(keep="last")], "usable"] = False
    a["eligible"] = a.usable & a.strict.eq(1).rolling(7).sum().eq(7)
    a.loc[~a.usable, "direction"] = 0
    a.loc[a.available.isna(), "available"] = a.clock
    a["series"] = spec.series
    a["economy"] = spec.economy
    cols = ["economy","series","month","clock","available","value","vintage",
            "direction","usable","eligible","inputs","live"]
    a = a[a.value.notna() & a.available.notna() & a.available.le(END)].reset_index()
    a["inputs"] = a.inputs.astype(int)
    return a[cols]


def build(partial=False):
    data, registry = raw_data(partial)
    specs = registry.drop_duplicates("series").set_index("series",drop=False)
    rows, frames = [], []
    for key, g in data.groupby("series"):
        spec = specs.loc[key]
        a = monthly(g,spec)
        if a is None or a.empty:
            continue
        frames.append(a)
        r = a[a.usable]
        rows.append(dict(series=key, economy=spec.economy, origin=spec.origin,
                         first=g.date.min().date(), last=g.date.max().date(), n_raw=len(g),
                         first_release=g.available.min().date(), last_release=g.available.max().date(),
                         n_months=len(a), n_usable=len(r), n_eligible=int(r.eligible.sum()),
                         n_turns=int(r.direction.ne(0).sum()), first_use=r.available.min(),
                         last_use=r.available.max(), transform=spec['transform'], sign=spec.orientation))
    panel = pd.concat(frames,ignore_index=True)
    coverage = pd.DataFrame(rows)
    stats = specs[["series","economy","origin"]].reset_index(drop=True).merge(
        coverage,how="left",on=["series","economy","origin"],validate="1:1")
    for name in ["n_raw","n_months","n_usable","n_eligible","n_turns"]:
        stats[name] = stats[name].fillna(0).astype(int)
    print(stats.groupby(["origin"]).agg(inputs=("series","size"),monthly=("n_months","sum"),
                                         usable=("n_usable","sum"),strict=("n_eligible","sum")).to_string())
    if not partial:
        panel.to_csv(CACHE/"lead_panel.csv",index=False)
        registry.to_csv(CACHE/"lead_registry.csv",index=False)
        stats.to_csv(ROOT/"lead_coverage.csv",index=False)
        a = panel[panel.usable][["economy","series","month","available","direction","eligible"]].copy()
        a.eligible = a.eligible.astype(int)
        archive(a,ROOT/"lead_calendar.csv.gz")
        tracks = []
        for economy in sorted(LOCAL):
            x = cycle(economy)
            z = x[x != x.shift()].rename("phase").rename_axis("date").reset_index()
            tracks.append(z.assign(economy=economy))
        archive(pd.concat(tracks,ignore_index=True),ROOT/"phase_changes.csv.gz")


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--partial",action="store_true")
    build(args.parse_args().partial)
