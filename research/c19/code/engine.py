"""Expanding, monthly surprise experiment. All predictors are in target points
or standardised before fitting. Calendar adapters live outside the estimator.
"""
import numpy as np
import pandas as pd

KEY = ["target", "month"]
REGIONS = ("NY", "PHL", "RIC", "DAL", "KC")
PARTS = ("orders", "production", "employment", "deliveries", "inventories")
SIMPLE = ("level", "news", "change", "components")
FEATURES = (*SIMPLE, "lag", "implied", "chicago", "flash", "mfg_now")
BASELINES = ("consensus", "repeat", "above", "below")
MIN_OBS, PENALTY, PRIOR_MASS = 12, 24., 10.
FIRST_YEAR = 2010
STAGES = ("final", "snapshot")
NAN = np.nan


def past(x, n=MIN_OBS):
    return x.shift().expanding(n)


def target_state(cal):
    """Input one regularly spaced monthly series, sorted by release."""
    a, c = cal.actual, cal.consensus
    y = (a - c).round(8)
    d = a.diff()
    return cal.assign(previous=a.shift(), surprise=y, lag=y.shift(), sd=past(y).std(),
                      avg_abs=past(y.abs()).mean(), level_mean=past(a).mean(),
                      level_sd=past(a).std(), delta_mean=past(d).mean(),
                      delta_sd=past(d).std(), year=cal.release_utc.dt.year)


def normalisers(raw):
    """Full-tape *previous* observations. Missing months break differences."""
    a = raw.actual
    p = raw.assign(previous=a.shift(), news=(a - raw.consensus).round(8), delta=a.diff())
    for k in ("actual", "news", "delta"):
        hist = past(p[k])
        p[k + "_mean"] = hist.mean()
        p[k + "_sd"] = hist.std().replace(0, NAN)
        p[k + "_n"] = past(p[k], 0).count()
    return p


def standardise(raw):
    """Same calculation used in replay and the offline update tool."""
    x = raw.copy()
    x["news"] = (x.get("news_actual", x.actual) - x.consensus).round(8)
    x["delta"] = (x.actual - x.previous).round(8)
    for k in ("actual", "news", "delta"):
        x[k + "_z"] = (x[k] - x[k + "_mean"]) / x[k + "_sd"]
    return x


def design(base, observations, drop=None):
    """Equal regional weights within field, then equal available ISM fields."""
    def wide(field):
        return observations[field].unstack("key").reindex(base.index)

    def choose(frame, suffix=""):
        return frame.reindex(columns=[r + suffix for r in REGIONS if r != drop])

    z, e, dz = wide("actual_z"), wide("news_z"), wide("delta_z")
    raw, news, delta = wide("actual"), wide("news"), wide("delta")
    levels, errs, changes = choose(z), choose(e), choose(dz)
    components = {}
    for part in PARTS:
        if part != drop:
            components[part] = choose(z, "." + part).mean(axis=1)
    comp = pd.DataFrame(components, index=base.index)
    service = base.index.get_level_values("target") == "S"
    if "inventories" in comp:
        comp.loc[service, "inventories"] = NAN
    # Require a breadth measure, not a single surviving component.
    parts = comp.mean(axis=1).where(comp.count(axis=1) >= 2)
    implied = base.consensus - base.previous
    x = pd.DataFrame(index=base.index)
    x["level"] = base.level_mean + levels.mean(axis=1) * base.level_sd - base.consensus
    x["news"] = errs.mean(axis=1) * base.sd
    x["change"] = base.delta_mean + changes.mean(axis=1) * base.delta_sd - implied
    x["components"] = base.level_mean + parts * base.level_sd - base.consensus
    x["lag"], x["implied"] = base.lag, implied
    for k in ("chicago", "flash", "mfg_now"):
        x[k] = news.get(k, NAN)
    # These diagnostics never enter the fit.
    diag = pd.DataFrame(index=base.index)
    diag["n_out"] = choose(raw).count(axis=1)
    diag["n_used"] = levels.count(axis=1)
    diag["n_components"] = comp.count(axis=1)
    for group, vals in (("poll", choose(news)), ("move", choose(delta)),
                        ("equiv", levels.mul(base.level_sd, axis=0)
                         .add(base.level_mean - base.consensus, axis=0))):
        diag[group + "_n"] = vals.count(axis=1)
        diag[group + "_up"] = vals.gt(0).sum(axis=1)
        diag[group + "_down"] = vals.lt(0).sum(axis=1)
    for k in ("NY","PHL","RIC"):
        diag[k+"_news"] = news.get(k, NAN)
    return x, diag


def fit(x, y):
    """One pooled slope vector, series-specific centres/scales. Missing = neutral."""
    mask = y.notna()
    x, y = x[mask], y[mask]
    by = x.groupby(level="target")
    mu, scale = by.mean().fillna(0.), by.std().where(by.count() >= MIN_OBS)
    scale = scale.where(scale > 1.e-9)
    z = ((x - mu) / scale).fillna(0.)
    g = y.groupby(level="target")
    y0, sy = g.mean(), g.std()
    v = (y - y0) / sy
    a = z.to_numpy()
    weights = np.linalg.solve(a.T @ a + PENALTY * np.eye(a.shape[1]), a.T @ v.to_numpy())
    rows = []
    for t in mu.index:
        for j, k in enumerate(x):
            rows.append(dict(target=t, feature=k, mu=mu.at[t, k], scale=scale.at[t, k],
                             beta=weights[j], center=y0[t], sigma=sy[t],
                             n=int(g.count()[t]), n_feature=int(by.count().at[t, k])))
    return pd.DataFrame(rows)


def predict(x, fit_table, contributions=False):
    rows, terms = [], []
    for t, xx in x.groupby(level="target"):
        b = fit_table[fit_table.target == t].set_index("feature")
        assert b.index.is_unique and len(b)
        zz = ((xx[b.index] - b.mu) / b.scale).fillna(0.)
        parts = zz * b.beta * b.sigma.iloc[0]
        parts["intercept"] = b.center.iloc[0]
        rows.append(parts.sum(axis=1))
        terms.append(parts)
    return pd.concat(terms).reindex(x.index) if contributions else pd.concat(rows).reindex(x.index)


def yearly(base, train_x, apply_x):
    """Only finished release years enter the fit, beginning with 2007–08."""
    result = pd.Series(index=base.index, dtype=float)
    coefs = []
    for yr in sorted(base.year.unique()):
        if yr < FIRST_YEAR - 1:
            continue
        before, test = base.year < yr, base.year == yr
        f = fit(train_x[before], base.surprise[before])
        result.loc[test] = predict(apply_x[test], f)
        coefs.append(f.assign(year=yr))
    return result, pd.concat(coefs, ignore_index=True)


def bin_id(forecast, sd):
    z = forecast / sd
    return np.select([z <= -1, z < -.5, z >= 1, z > .5, z.notna()],
                     [-2, -1, 2, 1, 0], default=NAN)


def likelihood(y, bins):
    """Expanding shrunk frequencies. Exact prints are a separate outcome."""
    b = pd.Series(bins, index=y.index)
    prior = b.groupby(b).cumcount()
    tab = pd.DataFrame({"band": b, "n_prior": prior})
    for label, flag in (("up", y > 0), ("down", y < 0), ("flat", y == 0)):
        hit = flag.astype(float).where(y.notna())
        base = past(hit, 1).mean()
        count = hit.fillna(0).groupby(b).cumsum() - hit.fillna(0)
        tab["p_" + label] = (count + PRIOR_MASS * base) / (prior + PRIOR_MASS)
        tab["prior_" + label] = count
    return tab


def calls(base, f, model, own=False):
    """One series only. Gate a correction, and leave consensus intact off-signal."""
    # A constant warm-up path has no usable scale. This matters for
    # services in January 2010, after 12 identical 2009 ridge estimates.
    scale = past(f).std().replace(0., NAN) if own else base.sd
    side = np.sign(f).where(f.abs() > .5 * scale, 0).astype(int)
    if model in ("above", "below"):
        side[:] = 1 if model == "above" else -1
    if model == "consensus":
        side[:] = 0
    bands = bin_id(f, scale) if model not in BASELINES[2:] else side.to_numpy()
    stats = likelihood(base.surprise, bands)
    return stats.assign(forecast=f, threshold=.5 * scale, side=side,
                        adjustment=f.where(side != 0, 0.),
                        p_side=np.where(side == 1, stats.p_up, np.where(side == -1, stats.p_down, NAN)))


def score(g):
    """One aligned set of out-of-sample predictions. Ties are strict non-hits."""
    y, s, a = g.surprise, g.side, g.adjustment
    aligned, tail = y * s, y.abs() >= g.sd
    on = s != 0
    hit = aligned > 0
    err, adj = y.abs(), (y - a).abs()
    return dict(releases=len(g), available=int(g.forecast.notna().sum()),
                calls=int(on.sum()), right=int(hit.sum()), wrong=int((aligned < 0).sum()),
                flat=int((on & y.eq(0)).sum()), hit=hit[on].mean(),
                up_calls=int(s.eq(1).sum()), down_calls=int(s.eq(-1).sum()),
                above=int(y.gt(0).sum()), below=int(y.lt(0).sum()),
                tail_right=int((tail & hit).sum()), tail_wrong=int((tail & (aligned < 0)).sum()),
                tail_total=int(tail.sum()), mae_cons=err.mean(), mae_rule=adj.mean(),
                gain=(err-adj).mean(), mae_cons_on=err[on].mean(), mae_rule_on=adj[on].mean(),
                mae_gain_on=(err-adj)[on].mean(), stated=g.p_side[on].mean(),
                brier=((g.p_side[on] - hit[on].astype(float))**2).mean(),
                p_above=g.p_up.mean(), obs_above=y.gt(0)[g.p_up.notna()].mean(),
                brier_above=((g.p_up - y.gt(0).astype(float))**2).mean())


def slices(year):
    return {"all": year >= FIRST_YEAR, "early": year.between(2010, 2018),
            "late": year.between(2019, 2026), "ex_20_21": ~year.isin([2020, 2021]),
            "late_ex_20_21": (year >= 2019) & ~year.isin([2020, 2021]),
            "2020_21": year.isin([2020, 2021])}
