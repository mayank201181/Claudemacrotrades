"""Describe the frozen all-district omission on identical release dates.

This is a reporting diagnostic. Neither the definition of a call nor the live
model is chosen from the labels. The two forecasts use separate past scales.
"""
import numpy as np
import pandas as pd

from engine import calls, FEATURES, KEY, SIMPLE, slices, yearly
from inputs import TABLES, write


def read(name):
    return pd.read_csv(TABLES / (name + ".csv"))


def ledger():
    base = read("target_history").set_index(KEY)
    saved = read("predictions").query("vintage=='first' and model=='ridge' and year<=2026")
    x = read("features").query("vintage=='first'").set_index(KEY)
    cols = [k for k in FEATURES if k not in SIMPLE]
    train = x.loc[x.stage == "final", cols]
    ty = read("market_events").query("asset=='TY'").set_index(KEY)
    rows = []
    for stage in ["final", "snapshot"]:
        apply = x.loc[x.stage == stage, cols]
        assert train.index.equals(base.index) and apply.index.equals(base.index)
        reduced, _ = yearly(base, train, apply)
        for t, b in base.groupby(level="target"):
            spec = (saved.target == t) & (saved.stage == stage)
            p = saved[spec].set_index(KEY).sort_index()
            assert len(p) == 204 and p.surprise.notna().all()
            for gate, prefix in [("surprise", ""), ("forecast", "own_")]:
                r = calls(b, reduced.loc[b.index], "ridge", own=bool(prefix)).loc[p.index]
                f = p[["year", "release_utc", "surprise", "forecast"]].copy()
                f["threshold"] = p[prefix + "threshold"]
                f["side"] = p[prefix + "side"].astype(int)
                f["without_forecast"] = r.forecast
                f["without_threshold"] = r.threshold
                f["without_side"] = r.side
                assert f[["forecast","without_forecast"]].notna().all().all()
                a, z, y = f.side, r.side, f.surprise
                f["decision"] = np.select(
                    [a*z > 0, a*z < 0, a != 0, z != 0],
                    ["same_call", "reversed", "added", "removed"], "neither")
                f["right"] = (a*y > 0).astype(int)
                f["without_right"] = (z*y > 0).astype(int)
                f["gain"] = y.abs() - (y-p[prefix + "adjustment"]).abs()
                f["without_gain"] = y.abs() - (y-r.adjustment).abs()
                f["increment"] = f.gain - f.without_gain
                f["raw_increment"] = (y-r.forecast).abs() - (y-f.forecast).abs()
                # Signed price bp. The event window always starts just before ISM.
                # Keep the historical day-26 diagnostic separate from market results.
                if stage == "final":
                    f["ty60"] = -ty.m60.reindex(p.index)*a.where(a != 0)
                    f["without_ty60"] = -ty.m60.reindex(p.index)*z.where(z != 0)
                rows.append(f.assign(stage=stage, gate=gate, vintage="first"))
    return pd.concat(rows).reset_index()


def overview(dates):
    out = []
    for (t, stage, gate), frame in dates.groupby(["target", "stage", "gate"]):
        for period, mask in slices(frame.year).items():
            g = frame[mask]
            n = len(g)
            # Resample whole paired years. Every year contains 12 releases.
            by_year = g.groupby("year").increment
            assert by_year.size().eq(12).all()
            means = by_year.mean().to_numpy()
            rng = np.random.default_rng(20261226)
            dist = rng.choice(means, size=(10000, len(means))).mean(axis=1)
            lo, hi = np.quantile(dist, [.05, .95])
            groups = {"all":g, "changed":g[g.side != g.without_side]}
            for label in ["same_call", "added", "removed", "reversed", "neither"]:
                groups[label] = g[g.decision == label]
            assert sum(len(v) for k, v in groups.items() if k not in ("all", "changed")) == n
            for label, h in groups.items():
                out.append(dict(target=t, stage=stage, gate=gate, vintage="first",
                                period=period, decision=label, n=len(h), releases=n,
                                calls=int(h.side.ne(0).sum()), right=int(h.right.sum()),
                                without_calls=int(h.without_side.ne(0).sum()),
                                without_right=int(h.without_right.sum()),
                                gain=h.gain.mean(), without_gain=h.without_gain.mean(),
                                increment=h.increment.mean(), contribution=h.increment.sum()/n,
                                raw_increment=h.raw_increment.mean(),
                                year_p05=lo if label=="all" else np.nan,
                                year_p95=hi if label=="all" else np.nan,
                                ty_n=h.ty60.count(), ty_mean=h.ty60.mean(), ty_median=h.ty60.dropna().median(),
                                without_ty_n=h.without_ty60.count(), without_ty_mean=h.without_ty60.mean(),
                                without_ty_median=h.without_ty60.dropna().median()))
    return pd.DataFrame(out)


if __name__ == "__main__":
    dates = ledger()
    summary = overview(dates)
    write(dates, "paired_dates")
    write(summary, "paired")
