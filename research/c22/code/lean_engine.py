"""C20 engine at 0f2aefc. C22 changes quarterly adjacency and the split/strata.
Walk-forward release-surprise research. Needs only numpy and pandas.

As a library call walk() per release, then evaluate() ONCE across all panels.
CLI input: events CSV (release,time_utc,period,actual,consensus), features CSV
(series,time_utc,period,actual,consensus), JSON list of release specifications.
Map every feature to the *target* period. Timestamps must carry a timezone.
Blank actual = prospective observation. Outputs include the unthresholded
innovation and the correction actually made. See frozen.md for conventions.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Rule:
    name: str
    kind: str
    inputs: tuple[str, ...] = ()
    minimum: int = 1
    sign: int = 1
    lead_hours: float = 0.0

    def __post_init__(self):
        if self.sign not in (-1, 1) or self.minimum < 1 or self.lead_hours < 0:
            raise ValueError("Bad direction, quorum or lead time")


def clock(col):
    """Fail closed on wall time without a zone or on missing dates."""
    if col.isna().any() or not col.astype(str).str.contains(r"(?:Z|[+-]\d\d:?\d\d)$").all():
        raise ValueError("Timezone-qualified timestamps required")
    return pd.to_datetime(col, format="mixed", utc=True, errors="raise")


def prior(s, stat, window=60, minimum=6):
    """Window contains the last *observed* values, never this one."""
    x = s.astype(float).replace([np.inf, -np.inf], np.nan).dropna()
    return getattr(x.rolling(window, min_periods=minimum), stat)().reindex(s.index).ffill().shift()


def z(s, window):
    scale = prior(s, "std", window)
    return ((s - prior(s, "mean", window)) / scale.where(scale > 1e-10)).clip(-3, 3)


def lag(s, consecutive):
    return s.shift().where(consecutive)


def seasonal(actual, season, consecutive):
    delta = actual - lag(actual, consecutive)
    past = delta.groupby(season).transform(lambda x: x.shift().expanding(2).median())
    return lag(actual, consecutive) + past


def _feature_panel(x, t, rule, cutoff):
    """Latest input for each target that was already public by its cutoff."""
    names = list(rule.inputs)
    r = x[x.series.isin(names)].copy()
    r = r.merge(t[["period", "time_utc"]].reset_index(names="row"), on="period",
                how="inner", suffixes=("", "_target"), validate="many_to_one")
    before = r.time_utc_target - pd.Timedelta(hours=rule.lead_hours)
    r = r[(r.time_utc < before) & (r.time_utc <= cutoff) & r.actual.notna()]
    if r.duplicated(["series", "row", "time_utc"]).any():
        raise ValueError(f"Ambiguous vintages for {rule.name}")
    r = r.sort_values("time_utc").drop_duplicates(["row", "series"], keep="last")
    def wide(column):
        return r.pivot(index="row", columns="series", values=column).reindex(
            index=t.index, columns=names)
    return wide("actual"), wide("consensus"), r


def walk(events, features, rules, *, benchmark="consensus", zone="UTC", weekly=False,
         as_of, exclude=(), start=2010, add_repeat=True, quarterly=False):
    """Return the out-of-sample panel and its dated input ledger.

    One row per monthly (YYYY-MM) or weekly (week-ending YYYY-MM-DD) period.
    No forward filling. Benchmarks must be forecasts available before release.
    """
    cutoff = pd.Timestamp(as_of)
    if cutoff.tzinfo is None:
        raise ValueError("as_of needs a timezone")
    t = events.copy()
    t["time_utc"] = clock(t.time_utc)
    t = t.sort_values("time_utc").reset_index(drop=True)
    if t.release.nunique() != 1 or t.time_utc.duplicated().any() or t.period.duplicated().any():
        raise ValueError("Supply a single, unique sequence of first prints")
    if len(rules) > 3 or len({r.name for r in rules} | {"repeat", "unbiased"}) != len(rules)+2:
        raise ValueError("Use up to three distinctly named rules plus the two controls")
    if benchmark not in ("consensus", "seasonal"):
        raise ValueError("Unknown benchmark")
    t.loc[t.time_utc > cutoff, "actual"] = np.nan
    t["actual"] = pd.to_numeric(t.actual)
    t["consensus"] = pd.to_numeric(t.consensus)
    local = t.time_utc.dt.tz_convert(zone)
    t["year"] = local.dt.year
    t["holiday"] = (local.dt.strftime("%m-%d") >= "12-24") | (local.dt.strftime("%m-%d") <= "01-02")
    t = t.loc[~t.year.isin(exclude)].reset_index(drop=True)
    ref = pd.to_datetime(t.period, format="%Y-%m-%d" if weekly else "%Y-%m")
    if not ref.is_monotonic_increasing:
        raise ValueError("Periods must be chronological")
    if weekly:
        consecutive = ref.diff().dt.days.eq(7)
        season = (pd.to_datetime(ref.dt.year.astype(str) + "-12-31") - ref).dt.days // 7
    else:
        consecutive = (ref.dt.year * 12 + ref.dt.month).diff().eq(3 if quarterly else 1)
        season = ref.dt.month
    window = 104 if weekly else 60
    y = t.actual
    base = t.consensus if benchmark == "consensus" else seasonal(y, season, consecutive)
    t["benchmark"] = benchmark
    t["base"] = base
    err = t["surprise"] = (y - base).round(10)
    scale = prior(err, "std", window, 12)
    t["sd"] = scale.where(scale > 1e-10)
    t["season"] = season
    x = features.copy()
    x["time_utc"] = clock(x.time_utc)
    x = x[~x.time_utc.dt.tz_convert(zone).dt.year.isin(exclude)]
    outputs, logs = [], []
    controls = [Rule("unbiased", "zero")]
    if add_repeat:
        controls.append(Rule("repeat", "repeat"))
    for rule in list(rules) + controls:
        a, c, ledger = _feature_panel(x, t, rule, cutoff)
        components = pd.DataFrame(index=t.index)
        if rule.inputs:
            ledger = ledger.assign(model=rule.name, release=t.release.iat[0], benchmark=benchmark)
            logs.append(ledger.drop(columns="row"))
        kind = rule.kind
        if kind in ("surprise", "value", "level", "change"):
            data = a - c if kind == "surprise" else a
            if kind == "change":
                data = a - a.apply(lag, consecutive=consecutive)
            components = data.apply(z, window=window)
            pulse = components.mean(axis=1).where(components.count(axis=1) >= rule.minimum)
            if kind in ("surprise", "value"):
                gap = pulse * t.sd
            elif kind == "level":
                gap = prior(y, "mean", window) + pulse * prior(y, "std", window) - base
            else:
                delta = y - lag(y, consecutive)
                gap = (prior(delta, "mean", window) + pulse * prior(delta, "std", window)
                       - (base - lag(y, consecutive)))
        elif kind in ("bridge", "direct", "delta", "flag"):
            v = a.iloc[:, 0]
            if kind == "bridge":
                gap = v + prior(y - v, "mean", window, 3) - base
            elif kind == "direct":
                gap = v - base
            elif kind == "flag":
                gap = v * t.sd
            else:
                gap = (v - lag(v, consecutive)) - (base - lag(y, consecutive))
        elif kind == "season":
            gap = err.groupby(season).transform(lambda s: s.shift().expanding(3).mean())
        elif kind == "repeat":
            gap = lag(err, consecutive)
        elif kind == "zero":
            gap = pd.Series(0., index=t.index)
        else:
            raise ValueError(f"Unknown rule type {kind!r}")
        raw = rule.sign * gap * (1. if kind in ("season", "repeat", "zero") else .25)
        raw = raw.where(base.notna())
        width = prior(raw, "std", window, 6)
        ready = base.notna() & t.sd.notna() & raw.notna() & t.year.ge(start)
        if kind != "zero":
            ready &= width.notna() & width.gt(1e-10)
        calls = ready & raw.abs().gt(.5 * width)
        lean = np.sign(raw.where(calls, 0.)).astype(int)
        out = t.copy()
        out["model"] = rule.name
        out["raw"] = raw
        out["rule_sd"] = width
        out["ready"] = ready
        out["lean"] = lean
        out["correction"] = raw.where(calls, 0.)
        out["hit"] = (lean * err > 0).where(calls & err.notna())
        out["components"] = components.count(axis=1) if len(components.columns) else a.count(axis=1)
        out["unanimous"] = (components.count(axis=1).ge(2) &
                             ((components.min(axis=1) > 0) | (components.max(axis=1) < 0)))
        # Probability is the prior same-direction hit rate with a Beta(1,1) prior.
        out["p"] = np.nan
        out["prior_calls"] = 0
        for side in [-1, 1]:
            known = lean.eq(side) & err.notna()
            n = known.cumsum().shift(fill_value=0)
            hits = (known & (err * side > 0)).cumsum().shift(fill_value=0)
            out.loc[lean.eq(side), "p"] = (hits + 1) / (n + 2)
            out.loc[lean.eq(side), "prior_calls"] = n
        outputs.append(out)
    return (pd.concat(outputs, ignore_index=True),
            pd.concat(logs, ignore_index=True) if logs else pd.DataFrame())


def metrics(g):
    """Full eligible-set error and same-date error on calls. Ties cannot win."""
    called = g.lean.ne(0)
    s, sign = g.surprise, g.lean
    aligned = sign * s
    big = s.abs().ge(g.sd)
    naive = s.abs()
    adjusted = (s - g.correction).abs()
    return dict(eligible=len(g), n=int(called.sum()), hits=int((aligned > 0).sum()),
                wrong=int((aligned < 0).sum()), ties=int((called & s.eq(0)).sum()),
                above=int((s > 0).sum()), below=int((s < 0).sum()), exact=int(s.eq(0).sum()),
                big_right=int(((aligned > 0) & big).sum()), big_wrong=int(((aligned < 0) & big).sum()),
                mae_base=naive.mean(), mae_adjusted=adjusted.mean(),
                mae_base_called=naive[called].mean(), mae_adjusted_called=adjusted[called].mean(),
                gain=(naive - adjusted).mean(),
                brier=((g.loc[called, "p"] - (aligned[called] > 0).astype(int)) ** 2).mean(),
                p_mean=g.loc[called, "p"].mean(), hit_rate=(aligned[called] > 0).mean())


def benjamini_hochberg(values):
    p = np.asarray(values, dtype=float)
    if not (np.isfinite(p) & (p >= 0) & (p <= 1)).all():
        raise ValueError("Invalid p-values")
    order = p.argsort()
    result = np.empty_like(p)
    ranks = np.arange(1, len(p)+1)
    result[order] = np.minimum.accumulate((p[order] * len(p) / ranks)[::-1])[::-1].clip(max=1)
    return result


KEY = ["release", "benchmark", "model"]


def _permutation(g, selections, draws, seed):
    """Conditional randomisation of realised surprise signs within release year.

    Freeze the OOS decisions. All scored observations, including abstentions,
    can donate outcomes within a year. Use identical draws for every slice.
    """
    signed = np.sign(g.surprise.to_numpy()).astype(np.int8)
    years = g.year.to_numpy()
    idx = [np.flatnonzero(years == y) for y in np.unique(years)]
    sides = np.stack([np.asarray(v, np.int8) for v in selections.values()])
    observed = ((sides * signed) > 0).sum(axis=1)
    rng = np.random.default_rng(seed)
    exceed = np.zeros(len(selections), dtype=int)
    for start in range(0, draws, 500):
        size = min(500, draws-start)
        shuffled = np.empty((size, len(g)), dtype=np.int8)
        for j in idx:
            perm = rng.random((size, len(j))).argsort(axis=1)
            shuffled[:, j] = signed[j[perm]]
        for k, side in enumerate(sides):
            m = side != 0
            exceed[k] += np.count_nonzero(((shuffled[:, m] * side[m]) > 0).sum(axis=1) >= observed[k])
    return (1 + exceed) / (draws + 1)


def evaluate(panel, *, draws=10_000, seed=20261226):
    """One global FDR family. Ex-pandemic replays use the same year boundaries."""
    rows, family, thin, calibration = [], [], [], []
    for key, data in panel.groupby(KEY, sort=True):
        labels = dict(zip(KEY, key))
        g = data[data.ready & data.surprise.notna()].sort_values("time_utc")
        whole = g[g.run.eq("all")]
        years = sorted(whole.year.unique())
        split = 2018
        for run in ("all", "ex2020_21"):
            r = g[g.run.eq(run)]
            first = r.year.le(split) if split is not None else r.year.lt(0)
            for part, mask in (("full", r.year.ge(0)), ("first", first), ("second", ~first)):
                h = r.loc[mask]
                rows.append({**labels, "run": run, "part": part, "year_min": h.year.min(),
                             "year_max": h.year.max(), "split": split, **metrics(h)})
        if key[-1] == "unbiased":
            continue
        for side in (-1, 1):
            c = whole[whole.lean.eq(side)]
            for bin_name, b in (("all", c), ("p<.45", c[c.p < .45]),
                                (".45-.55", c[c.p.between(.45, .55)]), ("p>.55", c[c.p > .55])):
                if len(b):
                    calibration.append({**labels, "side": side, "bin": bin_name, **metrics(b)})
        # Permute within the scored years, using the full dated target pool.
        pool = data[data.run.eq("all") & data.surprise.notna() & data.year.isin(years)].sort_values("time_utc")
        active = pool.lean.where(pool.ready, 0)
        selections = {"full": active}
        for name, filt in (("december", pool.season.eq(12)), ("january", pool.season.eq(1)),
                           ("q1", pool.season.le(3)), ("large_call", pool.raw.abs() >= 1.5*pool.rule_sd),
                           ("unanimous", pool.unanimous), ("all_calls", pool.ready)):
            for side in (-1, 1):
                choice = active.where(filt & active.eq(side), 0)
                if 3 <= choice.ne(0).sum() <= 10:
                    selections[f"{name}_{'up' if side > 0 else 'down'}"] = choice
        if not active.any():
            continue
        salt = int(hashlib.sha256("|".join(key[:2]).encode()).hexdigest()[:8], 16)
        pvals = _permutation(pool, selections, draws, seed + salt)
        for (case, v), pval in zip(selections.items(), pvals):
            selected = pool[v.ne(0)]
            hits = int((v * pool.surprise > 0).sum())
            family.append({**labels, "case": case, "n": len(selected), "hits": hits,
                           "draws": draws, "p_shuffle": pval})
            if case != "full" or len(selected) <= 10:
                for row in selected.itertuples():
                    thin.append({**labels, "case": case, "time_utc": row.time_utc,
                                 "direction": int(row.lean), "surprise": row.surprise,
                                 "right": int(row.lean * row.surprise > 0)})
    tests = pd.DataFrame(family, columns=KEY + ["case","n","hits","draws","p_shuffle"])
    tests["q"] = benjamini_hochberg(tests.p_shuffle)
    tests["pass_10pct"] = tests.q <= .10
    evidence = pd.DataFrame(rows)
    grades = []
    for key, data in evidence[evidence.run.eq("all")].groupby(KEY):
        halves = data[data.part.ne("full")]
        full = data[data.part.eq("full")].iloc[0]
        test = tests[(tests[KEY] == list(key)).all(axis=1) & tests.case.eq("full")]
        q = test.q.iloc[0] if len(test) else np.nan
        both = bool((halves.gain > 0).all())
        clears = bool(q <= .10)
        if key[-1] == "unbiased":
            grade, why = "C", "zero correction benchmark"
        elif full.n == 0:
            grade, why = "C", "no eligible calls"
        elif full.hits < full.wrong:
            grade, why = "D", "more wrong than right"
        elif full.n < 20 or halves.n.min() < 5:
            grade, why = "C", "thin history"
        else:
            grade = {0:"C", 1:"B", 2:"A"}[int(both) + int(clears)]
            why = ", ".join(s for ok,s in [(both,"MAE fails in at least one half"),
                                             (clears,"misses pooled FDR")] if not ok)
        grades.append({**dict(zip(KEY, key)), "grade":grade, "both_halves":both,
                       "q":q, "why":why})
    cases = pd.DataFrame(thin, columns=KEY+["case","time_utc","direction","surprise","right"])
    cases = cases.merge(tests, on=KEY+["case"], how="left", validate="many_to_one")
    return {"scores": evidence, "placebo": tests, "thin_cases": cases,
            "grades": pd.DataFrame(grades), "calibration": pd.DataFrame(calibration)}


def run_spec(events, features, specs, as_of):
    panels, ledgers = [], []
    for spec in specs:
        release = spec["release"]
        rules = [Rule(**r) for r in spec["rules"]]
        for bench in spec.get("benchmarks", ["consensus"]):
            for run, exclude in (("all", ()), ("ex2020_21", (2020, 2021))):
                p, l = walk(events[events.release.eq(release)], features, rules,
                            benchmark=bench, zone=spec.get("zone","UTC"), weekly=spec.get("weekly",False), quarterly=spec.get("quarterly",False),
                            as_of=as_of, exclude=exclude, start=spec.get("start",2010))
                panels.append(p.assign(run=run))
                if not exclude:
                    ledgers.append(l)
                # A vintage audit repeats the identical rule. It never replaces
                # a first print or earns the right to set the current view.
                for rule in rules:
                    mapping = spec.get("audit_vintage", {})
                    if not set(rule.inputs).intersection(mapping):
                        continue
                    spec_inputs = tuple(mapping.get(k, k) for k in rule.inputs)
                    audit = Rule(rule.name + "_revised", rule.kind, spec_inputs,
                                 rule.minimum, rule.sign, rule.lead_hours)
                    v, l = walk(events[events.release.eq(release)], features, [audit],
                                benchmark=bench, zone=spec.get("zone","UTC"), weekly=spec.get("weekly",False), quarterly=spec.get("quarterly",False),
                                as_of=as_of, exclude=exclude, start=spec.get("start",2010))
                    panels.append(v[v.model.eq(audit.name)].assign(run=run))
                    if not exclude:
                        ledgers.append(l)
    return pd.concat(panels, ignore_index=True), pd.concat(ledgers, ignore_index=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ["events", "features", "spec", "out"]:
        cli.add_argument(arg, type=Path)
    cli.add_argument("--as-of", required=True)
    args = cli.parse_args()
    panel, ledger = run_spec(pd.read_csv(args.events), pd.read_csv(args.features),
                             json.loads(args.spec.read_text()), args.as_of)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, table in {"panel":panel, "ledger":ledger, **evaluate(panel)}.items():
        table.to_csv(args.out / f"{name}.csv", index=False)
