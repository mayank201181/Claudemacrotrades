"""Frozen W1 single-sided test and common factor diagnostics, from the committed score panel."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

CODE = Path(__file__).resolve().parent
SEED, DRAWS = 20261224, 2000


def read(name):
    return pd.read_csv(CODE / (name + ".csv"))


def write(x, name):
    x.to_csv(CODE / (name + ".csv"), index=False, float_format="%.10g")


def current(x):
    return x[(x.window == "W1") & (x["sample"] == "2005-25")].copy()


def bh(p):
    order = np.argsort(p, kind="stable")
    q = np.empty(len(p))
    q[order] = np.minimum.accumulate((p[order] * len(p) / np.arange(1, len(p)+1))[::-1])[::-1]
    return q.clip(max=1)


def shuffled():
    q = read("w1_scores").set_index("entry")
    q.index = pd.to_datetime(q.index)
    ctl = read("w1_controls")
    ctl.entry = pd.to_datetime(ctl.entry)
    names = q.columns
    assert len(names) == len(set(ctl.asset)) and q.index.is_unique
    assert np.isin(q.stack().values, [-1, 0, 1]).all()
    rng = np.random.Generator(np.random.PCG64(SEED))
    sampled = np.zeros((DRAWS, len(names)), dtype=int)
    support = []
    for year, f in ctl.groupby("start_year", sort=True):
        dates = f.entry.unique()
        assert len(dates) == 1 and dates[0].year == year
        active = f.asset.tolist()
        ix = names.get_indexer(active)
        assert (ix >= 0).all()
        y = q.loc[q.index.year == year, active]
        assert y.loc[dates[0]].tolist() == f.score.tolist()
        assert (y.count().values == f.other_score_n.values + 1).all()
        assert (y.sum().values == f.other_score_sum.values + f.score.values).all()
        pool = y.dropna()
        assert dates[0] in pool.index
        pick = rng.integers(0, len(pool), size=DRAWS)
        sampled[:, ix] += pool.to_numpy(dtype=int)[pick, :]
        support.append(dict(start_year=year, observed_entry=dates[0].date(), active_n=len(ix),
                            common_dates_n=len(pool), first_date=pool.index.min().date(),
                            last_date=pool.index.max().date(), draws=DRAWS, seed=SEED))
    ev = ctl.groupby("asset").score.agg(["sum", "count"]).reindex(names)
    n, obs = ev["count"].values, ev["sum"].values
    m, total = q.count().values - n, q.sum().values
    assert (m > 0).all() and (n > 0).all()

    def statistic(z):
        # Return old events to the comparator when they are no longer the selected date.
        return 100 * (z/n - (total-z)/m)

    stat, null = statistic(obs), statistic(sampled)
    assert np.allclose(stat, current(read("windows")).set_index("asset").loc[names, "excess_pp"])
    exceed = (null >= stat - 1e-11).sum(axis=0)
    p = (1 + exceed) / (DRAWS + 1)
    max_stat = null.max(axis=1)
    winner = int(stat.argmax())
    chosen = int(np.sum(max_stat >= stat[winner] - 1e-11))
    adj = bh(p)
    out = pd.DataFrame(dict(asset=names, n=n, other_n=m, excess_pp=stat, null_ge=exceed,
                            draws=DRAWS, p=p, q=adj, BH10=adj <= .1))
    info = dict(n_assets=len(names), draws=DRAWS, seed=SEED, best=names[winner],
                observed_max_pp=float(stat[winner]), max_ge=chosen, selection_p=(chosen+1)/(DRAWS+1),
                common_min=min(a["common_dates_n"] for a in support),
                common_max=max(a["common_dates_n"] for a in support))
    write(pd.DataFrame(support), "null_support")
    return out, info


def sensitivity():
    scores = current(read("events"))[["asset", "start_year", "close_score", "resid_score"]]
    ctl = read("w1_controls").merge(scores, on=["asset", "start_year"], validate="1:1")
    rows = []
    for name, g in ctl.groupby("asset"):
        def gap(f):
            return 100 * (f.score.mean() - f.other_score_sum.sum() / f.other_score_n.sum())
        row = dict(asset=name)
        for tag, f in [("early", g[g.start_year <= 2014]), ("late", g[g.start_year >= 2015])]:
            row.update({tag: gap(f), tag + "_n": len(f), tag + "_other_n": f.other_score_n.sum()})
        merit = g.score - g.other_score_sum/g.other_score_n
        best = g.assign(merit=merit).sort_values(["merit", "start_year"], ascending=[False, True]).head(2)
        left = g.drop(best.index)
        row.update(drop_n=len(left), drop_other_n=left.other_score_n.sum(), drop_pp=gap(left),
                   removed=",".join(map(str, best.start_year)))
        for key in ["close", "resid"]:
            score = key + "_score"
            f = g.dropna(subset=[score])
            m = f[score + "_n"].sum()
            t, b = f[score].mean(), f[score + "_sum"].sum()/m if m else np.nan
            row.update({key + "_n": len(f), key + "_other_n": m, key + "_turn": 100*t,
                        key + "_base": 100*b, key + "_pp": 100*(t-b)})
        rows.append(row)
    return pd.DataFrame(rows)


def factors():
    q = current(read("events"))
    wide = q.pivot(index="start_year", columns="asset", values="ret")
    pair = wide.corr()
    present = wide.notna().astype(int)
    count = present.T @ present
    write(pd.DataFrame({"correlation": pair.stack(), "n": count.stack()})
          .rename_axis(index=["asset", "other"]).reset_index(), "correlations")
    bilateral = [a for a in wide.columns if a.startswith("USD") or a.endswith("USD")]
    complete = wide[bilateral].dropna()
    assert len(complete) >= 3
    corr = complete.corr()
    val, vec = np.linalg.eigh(corr)
    assert val.min() > -1e-8 and np.isclose(val.sum(), len(bilateral))
    sign = np.sign(vec[:, -1].sum())
    loadings = pd.DataFrame({"asset": bilateral, "pc1_loading": sign * vec[:, -1] * np.sqrt(val[-1]),
                             "n_years": len(complete)})
    write(loadings, "loadings")
    asia_set = {"USDKRW", "USDIDR", "USDINR", "USDMYR", "USDTHB", "USDCNH", "USDSGD", "USDTWD"}
    asia = sorted(asia_set)
    g10 = [a for a in bilateral if a not in asia_set]
    cross = corr.loc[g10, asia]
    summary = dict(n_years=len(complete), years=list(map(int, complete.index)), n_pairs=len(bilateral),
                   pc1_pct=100*val[-1]/val.sum(), effective=val.sum()**2/(val**2).sum(),
                   region_corr=float(cross.values.mean()), n_cross=int(cross.size))
    out = q[["asset", "start_year", "entry", "end", "clock", "sessions", "ret", "beta_asof",
             "beta", "dxy_log_pct", "resid_log_pct", "resid_ret", "matched_closes",
             "close_em", "close_L", "close_H", "close_score", "resid_em", "resid_L", "resid_H", "resid_score"]]
    write(out, "hedge")
    return summary


def compute():
    w = current(read("windows"))
    null, info = shuffled()
    z = w.merge(null.drop(columns=["n", "excess_pp"]).rename(columns={"other_n": "test_other_n"}),
                on="asset", validate="1:1").merge(sensitivity(), on="asset", validate="1:1")
    assert (z.n == z.scaled_n).all() and (z.scaled_other_n == z.test_other_n).all()
    z["both"] = z.early.gt(0) & z.late.gt(0)
    take = z.p.le(.10).astype(int) + z.BH10.astype(int) + z.both.astype(int)
    z["grade"] = np.select([take == 3, take == 2, z.excess_pp > 0], ["A", "B", "C"], "D")
    z["floor_pp"] = z[["excess_pp", "early", "late", "resid_pp"]].min(axis=1, skipna=False)
    z["survives"] = z.floor_pp.gt(0)
    z = z.sort_values(["floor_pp", "excess_pp", "asset"], ascending=[False, False, True],
                      na_position="last").reset_index(drop=True)
    z["rank"] = np.arange(len(z)) + 1
    write(z, "tests")
    details = dict(window="23 Dec close to 8 Jan close, 2005-25 starts", null=info, factor=factors())
    (CODE / "diagnostics.json").write_text(json.dumps(details, indent=2) + "\n")
    print(details)
    print(z[["asset", "n", "excess_pp", "early", "late", "close_pp", "resid_pp", "floor_pp",
             "p", "q", "drop_pp", "grade"]].round(3).to_string(index=False))


if __name__ == "__main__":
    compute()
