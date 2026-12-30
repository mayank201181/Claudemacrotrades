"""Fixed-window inference. Each randomisation is keyed by signal calendar date.

One priority stream per calendar date couples related screens and horizons.
Resample without overlapping windows. No independent shuffling of daily returns.
"""
import numpy as np
import pandas as pd

DRAWS, SEED = 1000, 20261222


def stats(frame):
    """Intercept t with a finite-cluster correction for connected intervals."""
    x = frame.sort_values("entry")
    pnl = x.pnl.to_numpy()
    n = len(pnl)
    if n == 0:
        return dict(n=0, clusters=0, hit_pct=None, median=None, mean=None, t=None, max_adverse=None)
    cluster = x.entry.gt(x.exit.cummax().shift()).cumsum()
    scores = (x.pnl - pnl.mean()).groupby(cluster).sum().values
    g = len(scores)
    se = np.sqrt((scores @ scores) * g / (g - 1)) / n if g > 1 else np.nan
    return dict(n=n, clusters=g, hit_pct=(pnl > 0).mean()*100, median=np.median(pnl),
                mean=pnl.mean(), t=pnl.mean()/se if se > 1e-12 else None,
                max_adverse=x.adverse.max())


def pvalue(draws, observed):
    # Inclusive upper-tail test. Tolerance protects ties at a fraction of a cent.
    return (1 + np.count_nonzero(draws >= observed - 1e-10))/(1 + len(draws))


def sample(eligible, events, h, matched):
    """1,000 disjoint random sets, with or without exact pre-signal matching."""
    universe = eligible.day.to_numpy()
    pool = []
    if matched:
        exclude = np.any(np.abs(universe[:, None] - events.day.to_numpy()) <= h, axis=1)
        keep = ~exclude & eligible.trend.notna().to_numpy()
        universe = universe[keep]
        lookup = eligible.loc[keep].groupby(["month", "weekday", "trend"]).day.apply(np.array)
    for t in events.itertuples():
        choices = lookup.get((t.month, t.weekday, t.trend), []) if matched else universe
        if len(choices):
            pool.append((t.signal, t.pnl, choices))
    if not pool:
        return 0, None, None
    pool.sort(key=lambda row: (len(row[2]), row[0]))
    selected = np.empty((DRAWS, len(pool)), dtype=np.int32)
    for col, (d, _, options) in enumerate(pool):
        rng = np.random.default_rng([SEED, d.toordinal(), int(matched)])
        todo = np.arange(DRAWS)
        for _ in range(100):
            selected[todo, col] = rng.choice(options, size=len(todo))
            close = np.abs(selected[todo, :col] - selected[todo, col, None]) <= h
            todo = todo[close.any(axis=1)]
            if not len(todo):
                break
        if len(todo):
            raise ValueError(f"Cannot place disjoint controls for {d} at +{h}")
    outcomes = np.full(int(eligible.day.max()) + 1, np.nan)
    outcomes[eligible.day] = eligible.pnl
    return len(pool), np.mean([x[1] for x in pool]), outcomes[selected].mean(axis=1)


def evaluate(eligible, events, h):
    out = {}
    series = None
    for label in ("shuffled", "matched"):
        k, actual, draws = sample(eligible, events, h, label == "matched")
        out[f"n_{label}"] = k
        if k:
            out[f"p_{label}"] = pvalue(draws, actual)
            out[f"{label}_rank"] = 100 * (draws < actual - 1e-10).mean()
            out[f"{label}_actual"] = actual
            out[f"{label}_mean"] = draws.mean()
            out[f"{label}_sd"] = draws.std(ddof=1)
            if label == "shuffled":
                series = (draws - draws.mean()) / draws.std(ddof=1)
                out["z"] = (actual - draws.mean()) / draws.std(ddof=1)
    return out, series
