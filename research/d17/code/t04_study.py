"""Reproduce the prior conditional screen before extending the time and tenor tests."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import hypergeom

from common import states
from t04_inputs import ALL, I, move, save, replay, audit

HORIZONS = (4, 5, 6)
COSTS = (0, .25, .50, 1)
GATES = ("D16", "ungated", "UST_only")


def pre_move(x, starts, ends):
    """Compute each move on the full session grid, with explicit rejection of blanks."""
    a, b = ALL.get_indexer(starts), ALL.get_indexer(ends)
    assert min(a) >= 0 and (b >= a).all()
    v = x.reindex(ALL).to_numpy()
    bad = np.r_[0, np.isnan(v).cumsum()]
    return np.where((bad[b+1] - bad[a]) == 0, v[b] - v[a], np.nan).round(6)


def sign(v):
    return np.select([v > 0, v < 0, v == 0], ["wider", "narrower", "flat"], default="unknown")


def panel(z, cal, tenor, profile, label):
    """All January and comparison months. Prior states use the selected swap benchmark."""
    f = cal[["month", "year", "jan", "status", "start", "S1", "S4", "S5", "S6", "jobs_date",
             "jobs_5", "above", "d16_gate", "distance_10y_MA50_bp"]].copy()
    f.insert(0, "profile", profile)
    f.insert(1, "tenor", tenor)
    f["series"] = label
    f["source"] = f.series
    f["prior_month_start"] = ALL[ALL.searchsorted((f.start.dt.to_period("M")).dt.start_time)-1]
    f["prior5_start"] = ALL[ALL.get_indexer(f.start)-5]
    f["prior21_start"] = ALL[ALL.get_indexer(f.start)-21]
    f["last_dec_close"] = f.start.where(f.jan)
    for w in [40, 60]:
        d = 100 * (z.Y10 - z.Y10.rolling(w).mean())
        f[f"distance_10y_MA{w}_bp"] = d.round(6).reindex(f.start).to_numpy()
    # 30y CMT was suspended. Separately exclude affected paths in the sensitivity.
    proxy = z.Y30direct.isna().astype(float)
    f["proxy_30y"] = (proxy.rolling(7).max().shift(-6).reindex(f.start).eq(1).values
                      if tenor == 30 else False)
    for name, g in f.groupby("series"):
        x = z[name] if name != "No5y" else pd.Series(np.nan, index=I)
        rows = g.index
        if name.startswith("LIB"):
            f.loc[rows, "source"] = np.where(g.start <= "2016-10-28", "Fed_LIBOR", "Workbook_LIBOR")
        if name.startswith("OIS"):
            f.loc[rows, "source"] = "Workbook_SOFR"
        if name.startswith("FullUTC"):
            f.loc[rows, "source"] = "DTCC_full_UTC"
        if name == "No5y":
            f.loc[rows, "source"] = "no_reliable_workbook_SOFR_5y"
        f.loc[rows, "start_bp"] = x.reindex(g.start).values
        # Both legs use the same reference rate, including December 2021.
        f.loc[rows, "to_turn_bp"] = np.where(g.jan & f.loc[rows, "start_bp"].notna(), 0, np.nan)
        for h in [1, 4, 5, 6]:
            f.loc[rows, f"bp{h}"] = move(x, h, g.start)
        for leg in ["prior_month", "prior5", "prior21"]:
            f.loc[rows, leg + "_bp"] = pre_move(x, g[leg + "_start"], g.start)
        # Checks on timing. Do not use the actual release date in a prior signal.
        f.loc[rows, "S1_S5_bp"] = pre_move(x, g.S1, g.S5)
        after = g.loc[g.jobs_5 & (g.jobs_date < g.S5) & g.jobs_date.isin(ALL)]
        if len(after):
            f.loc[after.index, "jobs_S5_bp"] = pre_move(x, after.jobs_date, after.S5)
            f.loc[after.index, "jobs_to_S5_sessions"] = (ALL.get_indexer(after.S5)
                                                          - ALL.get_indexer(after.jobs_date))
        path = pd.concat([x.shift(-k) for k in range(6)], axis=1).reindex(g.start)
        f.loc[rows, "worst_widen_bp"] = (path.max(axis=1, skipna=False) - path.iloc[:, 0]).round(6).values
        f.loc[rows, "best_narrow_bp"] = (path.iloc[:, 0] - path.min(axis=1, skipna=False)).round(6).values
        st = states(x).reindex(g.start).fillna("unknown")
        for var in ["trend", "vix", "fed", "era"]:
            f.loc[rows, var] = st[var].to_numpy()
        for w in [50, 200]:
            ma = (x - x.rolling(w).mean()).round(8).reindex(g.start).to_numpy()
            f.loc[rows, f"ma{w}"] = np.select([ma > 0, ma <= 0], ["above", "at_or_below"], default="unknown")
    for var in ["prior5", "prior21", "prior_month"]:
        f[var] = sign(f[var + "_bp"])
    f["s5_eligibility"] = np.select([f.status.eq("pending"), f.series.eq("No5y"),
                                     f.start_bp.isna(), f.bp5.isna()],
                                    ["pending", "5y_quarantine", "missing_entry", "missing_path"],
                                    default="observed")
    return f


def panels(z, cal):
    pieces = []
    for n in [10, 5, 30]:
        mixed = np.where(cal.year <= 2021, f"LIB{n}", f"OIS{n}" if n != 5 else "No5y")
        pieces.append(panel(z, cal, n, "D16_clock", mixed))
        pieces.append(panel(z, cal, n, "full_day_tape", f"FullUTC{n}"))
    for name, label in [("all_LIBOR", "LIB10"), ("all_SOFR", "OIS10"),
                        ("workbook_LIBOR", "evirtz_10"), ("direct_SOFR", "Direct10")]:
        pieces.append(panel(z, cal, 10, name, label))
    f = pd.concat(pieces, ignore_index=True)
    save(f[f.profile.eq("D16_clock")], "cases")
    save(f[~f.profile.eq("D16_clock")], "alternate_cases")
    january = f[(f.profile == "D16_clock") & f.jan & (f.tenor == 10)]
    save(january[["month", "source", "prior_month_start", "prior5_start", "start", "last_dec_close",
                  "to_turn_bp", "prior_month_bp", "prior5_bp", "S4", "S5", "S6", "bp4", "bp5", "bp6",
                  "jobs_date", "distance_10y_MA50_bp", "d16_gate", "s5_eligibility",
                  "worst_widen_bp", "best_narrow_bp", "S1", "S1_S5_bp", "jobs_S5_bp"]], "jan10")
    return f


def choose(g, gate, outcome="bp5"):
    keep = {"D16": g.d16_gate, "ungated": True, "UST_only": g.above,
            "MA40_jobs": g.jobs_5 & g.distance_10y_MA40_bp.gt(0),
            "MA60_jobs": g.jobs_5 & g.distance_10y_MA60_bp.gt(0),
            "plus5_jobs": g.jobs_5 & g.distance_10y_MA50_bp.gt(5),
            "minus5_jobs": g.jobs_5 & g.distance_10y_MA50_bp.gt(-5)}[gate]
    ok = g.status.eq("complete") & g[outcome].notna() & keep
    return g.loc[ok].assign(delta=g.loc[ok, outcome])


def counts(x, prefix, cost=0):
    x = np.asarray(x)
    assert np.isfinite(x).all()
    pnl = (-x-cost).round(6)
    n = len(x)
    return {prefix + k: v for k, v in dict(
        n=n, wider=(x > 0).sum(), flat=(x == 0).sum(), narrower=(x < 0).sum(),
        median_change_bp=np.median(x) if n else np.nan, mean_change_bp=x.mean() if n else np.nan,
        net_wins=(pnl > 0).sum(), net_flats=(pnl == 0).sum(),
        net_mean_bp=pnl.mean() if n else np.nan, net_median_bp=np.median(pnl) if n else np.nan).items()}


def compare(g, cost=0):
    return {**counts(g[g.jan].delta, "jan_", cost), **counts(g[~g.jan].delta, "other_", cost),
            **counts(g.delta, "all_", cost)}


def chances(g, which):
    # "Did not widen" and "narrowed" are distinct, especially for integer-bp marks.
    hit = (g.delta <= 0) if which == "nonwiden" else (g.delta < 0)
    if not g.jan.any():
        return np.nan, np.nan
    k = hit[g.jan].sum()
    p = hypergeom.sf(k-1, len(g), hit.sum(), g.jan.sum())
    # Exact distribution of one uniformly relabelled eligible month in each
    # January-event year, conditional on the set of years that have a January.
    mass = np.array([1.0])
    by_year = hit.groupby(g.year).mean()
    for y in g.loc[g.jan, "year"]:
        mass = np.convolve(mass, [1-by_year[y], by_year[y]])
    assert np.isclose(mass.sum(), 1)
    return p, mass[k:].sum()


def tests(f):
    tests, costs = [], []

    def add(g, gate, h, outcome=None, variant=None):
        metric = outcome or f"bp{h}"
        group = choose(g, gate, metric)
        label = dict(profile=variant or g.profile.iat[0], tenor=g.tenor.iat[0], gate=gate,
                     horizon=h, outcome=metric,
                     window={"S1_S5_bp": "S1 close to S5 close, 4 sessions",
                             "jobs_S5_bp": "payroll day close to S5 close, 1 to 4 sessions"
                             }.get(metric, f"last prior month close to S{h} close, {h} sessions"))
        if label["profile"] == "full_day_tape":
            label["window"] = f"last prior UTC daily aggregate to S{h} aggregate, {h} sessions"
        row = {**label, "round_trip_bp": 0, **compare(group)}
        for tail in ["nonwiden", "narrow"]:
            row[f"{tail}_pool_p"], row[f"{tail}_year_p"] = chances(group, tail)
        tests.append(row)
        for c in COSTS:
            costs.append({**label, "round_trip_bp": c, **compare(group, c)})

    for (profile, tenor), g in f.groupby(["profile", "tenor"], sort=False):
        if profile == "D16_clock":
            for h in HORIZONS:
                for gate in GATES:
                    add(g, gate, h)
            if tenor == 10:
                for gate in ["MA40_jobs", "MA60_jobs", "plus5_jobs", "minus5_jobs"]:
                    add(g, gate, 5)
                for gate in GATES:
                    add(g, gate, 4, outcome="S1_S5_bp")
                add(g, "D16", "variable", outcome="jobs_S5_bp")
            if tenor == 30:
                for gate in ("D16", "ungated"):
                    add(g[~g.proxy_30y], gate, 5, variant="direct_CMT30")
        elif profile == "full_day_tape":
            for h in HORIZONS:
                add(g, "ungated", h)
        else:
            for gate in ("D16", "ungated"):
                add(g, gate, 5)
    out = pd.DataFrame(tests)
    columns = [k for k in out if k.endswith("_p")]
    m = len(columns) * len(out)
    for k in columns:
        out[k + "_adjusted"] = (out[k] * m).clip(upper=1)
    out["bonferroni_tests"] = m
    save(out, "tests")
    save(pd.DataFrame(costs), "costs")
    print(out[["profile", "tenor", "gate", "horizon", "outcome", "jan_n", "jan_wider", "jan_narrower",
               "jan_median_change_bp", "other_n", "other_wider", "other_narrower", "other_median_change_bp",
               "nonwiden_pool_p", "nonwiden_year_p", "narrow_pool_p", "narrow_year_p"]].round(4).to_string(index=False))
    print(m, "tests", out[columns].min(axis=None))


def run():
    z, cal = replay()
    audit(z, cal)
    f = panels(z, cal)
    tests(f)


if __name__ == "__main__":
    run()
