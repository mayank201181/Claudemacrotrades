"""Fixed annual sweep and same-calendar tests. No price search over the peer markets."""
from collections import defaultdict
from itertools import combinations, product
from math import comb, sqrt

import numpy as np
import pandas as pd
from scipy.special import stdtr

from inputs import save
from t11 import DAY, marks, prior

SHIFTS = (-5, -3, -1, 0, 1, 3, 5)
EXITS = ("jan15", "jan_end_m3", "jan_end", "jan_end_p3", "feb14")
LAGS = (21, 42, 53, 63, 73, 84, 126)
THRESHOLDS = (-25, -10, 0, 10, 25)
SCREENS = ("none", "z_high", "z_other", "w_up", "w_other")
PRIMARY = "gold_up63"


def exit_dates(index, year, jan_end):
    j = index.get_loc(jan_end)
    cut = lambda month, day: index.asof(pd.Timestamp(year + 1, month, day))
    return dict(zip(EXITS, (cut(1, 15), index[j - 3], jan_end, index[j + 3], cut(2, 14)), strict=True))


def windows(px, rates, state, fee):
    rows = []
    for year in range(2000, 2026):
        ref, dec, jan = marks(px, year, 12)
        for shift in SHIFTS:
            entry = px.index[px.index.get_loc(ref) + shift]
            info = state.loc[entry]
            vals = prior(rates, entry - DAY)
            i = rates.index.get_loc(vals["real_date"])
            data = dict(year=year, shift=shift, entry=entry, initial=px.at[entry],
                        rate_date=rates.index[i], rate=rates.iat[i], z21=info.zm, w5=info.w,
                        ma50=info.ma50, ma200=info.ma200)
            for lag in LAGS:
                assert i >= lag
                base = rates.index[i - lag]
                gap = (rates.index[i] - base).days
                limit = {21: 40, 63: 105}.get(lag, 5 + 1.6 * lag)
                bp = round((rates.iat[i] - rates.iat[i - lag]) * 100, 7) if gap <= limit else np.nan
                if lag in (21, 63):
                    assert bp == vals[f"real{lag}_bp"]
                data.update({f"base{lag}": base, f"yield{lag}": rates.iat[i - lag], f"bp{lag}": bp})
            for key, exit_ in exit_dates(px.index, year, jan).items():
                span = (exit_ - entry).days
                # A +5-session shift can cross New Year. Keep the original season label.
                assert 0 < span < 90 and entry.year in (year, year + 1)
                gross = 100 * (px.at[exit_] / px.at[entry] - 1)
                cost = 100 * fee / px.at[entry]
                rows.append(dict(**data, horizon=key, exit=exit_, final=px.at[exit_], span=span,
                                 gross=gross, cost=cost, net=gross - cost))
    frame = pd.DataFrame(rows)
    assert not frame.duplicated(["entry", "exit"]).any()
    assert len(frame) == len(SHIFTS) * len(EXITS) * 26
    save(frame, "windows.csv.gz")
    return frame


def stats(v):
    """Faster D07b special case. All annual event pairs have zero Bartlett weights."""
    v = np.asarray(v, dtype=float)
    n = len(v)
    if not n:
        return dict(n=0, hits=0, hit_pct=np.nan, mean=np.nan, median=np.nan, se=np.nan, t=np.nan,
                    p=np.nan, drop_best=np.nan, worst=np.nan)
    assert np.isfinite(v).all()
    mean = v.mean()
    se = v.std(ddof=1) / sqrt(n) if n > 1 and v.max() > v.min() else np.nan
    t = mean / se if se > 0 else np.nan
    hits = int((v > 0).sum())
    return dict(n=n, hits=hits, hit_pct=100 * hits / n, mean=mean, median=np.median(v), se=se, t=t,
                p=stdtr(n - 1, -t) if np.isfinite(t) else np.nan,
                drop_best=(v.sum() - v.max()) / (n - 1) if n > 1 else np.nan, worst=v.min())


def register(variant, family, asset, years, values, *, pre=False, neighbor=False, **params):
    yr = np.asarray(years, dtype=int)
    y = np.asarray(values, dtype=float)
    assert len(yr) == len(y) and np.all(np.diff(yr) > 0) and np.isfinite(y).all()
    n = (3 * len(y) + 9) // 10 if not pre else 0
    start = len(y) - n
    held, full = stats(y[start:]), stats(y)
    train = stats(y[:start] if not pre else [])
    return dict(variant=variant, primary=variant == PRIMARY, neighbor=neighbor, family=family,
                asset=asset, direction=1, unit="%", pre_only=pre,
                years="|".join(map(str, yr)), held_years="|".join(map(str, yr[start:])),
                first_hold=int(yr[start]) if n else np.nan,
                p_for_bh=held["p"] if n >= 3 and np.isfinite(held["p"]) else 1.,
                **held, **{k + "_all": v for k, v in full.items()},
                **{k + "_is": v for k, v in train.items()}, **params)


def grid_id(shift, exit_key, lag, cutoff, screen):
    if (shift, exit_key, lag, cutoff) == (0, "jan_end", 63, 0) and screen in SCREENS[:3]:
        return PRIMARY if screen == "none" else f"{PRIMARY}_{screen}"
    return f"gold_e{shift:+d}_{exit_key}_r{lag}_gt{cutoff:+d}_{screen}".replace("-", "m").replace("+", "p")


def sweep(frame):
    results = []
    for (shift, horizon), block in frame.groupby(["shift", "horizon"], sort=False):
        order = block.sort_values("year")
        gap = order.entry.diff().dt.days.min()
        assert gap > max(60, order.span.max())
        years, net = order.year.to_numpy(), order.net.to_numpy()
        masks = dict(none=np.ones(len(order), bool), z_high=order.z21.to_numpy() > 1,
                     z_other=order.z21.to_numpy() <= 1, w_up=order.w5.to_numpy() > 0,
                     w_other=order.w5.to_numpy() <= 0)
        fixed = years >= 2017

        def record(key, test, lag, threshold, screen, condition, local=False):
            # Same years and marks for the seasonal benchmark, whether or not the yield filter fires.
            active = test & fixed
            all_era = net[test].mean() if test.any() else np.nan
            held_era = net[active].mean() if active.any() else np.nan
            results.append(register(
                key, "grid" if condition == "gt" else "seasonal", "GC", years[test], net[test],
                neighbor=local, shift=shift, horizon=horizon, lag=lag, cutoff=threshold,
                screen=screen, comparison=condition, n_since17=int(active.sum()), mean_since17=held_era,
                calendar_since17=net[fixed].mean(), lift_since17=held_era - net[fixed].mean(),
                calendar_all=net.mean(), lift_all=all_era - net.mean()))

        for lag, threshold, screen in product(LAGS, THRESHOLDS, SCREENS):
            key = grid_id(shift, horizon, lag, threshold, screen)
            local = (key != PRIMARY and abs(shift) <= 1 and horizon in EXITS[1:4]
                     and 53 <= lag <= 73 and abs(threshold) <= 10 and screen == "none")
            test = (order[f"bp{lag}"].to_numpy() > threshold) & masks[screen]
            record(key, test, lag, threshold, screen, "gt", local)
        suffix = "" if shift == 0 and horizon == "jan_end" else f"_{shift}_{horizon}".replace("-", "m")
        record("gold_calendar" + suffix, masks["none"], np.nan, np.nan, "none", "all")
        record("gold_not_up63" + suffix, order.bp63.to_numpy() <= 0, 63, 0, "none", "le")
    assert len(results) == 6195 and sum(row["neighbor"] for row in results) == 80
    return results


def plateau(variants):
    rows = []
    frame = pd.DataFrame(variants)
    grouped = {"neighbors": frame[frame.neighbor], "grid": frame[frame.family == "grid"]}
    for name, d in grouped.items():
        for period, column, minimum, labels in [
            ("own_holdout", "mean", "n", "held_years"),
            ("2017_25", "mean_since17", "n_since17", "years"),
            ("full", "mean_all", "n_all", "years")
        ]:
            for unique in (False, True):
                table = d.copy()
                if unique:
                    if period == "2017_25":
                        table["years"] = table.years.map(
                            lambda s: "|".join(y for y in s.split("|") if y and int(y) >= 2017))
                    table = table.drop_duplicates(["shift", "horizon", labels])
                t = table[table[minimum] >= 3]
                lift = {"full": "lift_all", "2017_25": "lift_since17"}.get(period)
                rows.append(dict(scope=name, period=period, deduplicate=unique, candidates=len(table),
                                 eligible=len(t), positive=int((t[column] > 0).sum()),
                                 share_pct=100 * (t[column] > 0).mean(), median_net_pct=t[column].median(),
                                 above_calendar=int((t[lift] > 0).sum()) if lift else np.nan,
                                 above_share_pct=100 * (t[lift] > 0).mean() if lift else np.nan))
    save(pd.DataFrame(rows), "plateau.csv")


def subset_tail(values, k, target):
    """Count the exact upper tail of k-of-n December label assignments, ties included."""
    halves = np.array_split(np.asarray(values, dtype=float), 2)
    partial = []
    for half in halves:
        buckets = defaultdict(list)
        for j in range(min(k, len(half)) + 1):
            buckets[j] = np.sort([sum(x) for x in combinations(half, j)])
        partial.append(buckets)
    total = count = 0
    for j, x in partial[0].items():
        z = partial[1][k - j]
        if len(z):
            total += len(z) * len(x)
            count += int(np.sum(len(z) - np.searchsorted(z, target - x - 1.e-10)))
    assert total == comb(len(values), k)
    return total, count


def filter_check(frame, survey):
    """One preselected signal, fixed December calendars. No re-optimization."""
    annual = frame[(frame["shift"] == 0) & frame.horizon.eq("jan_end")].copy()
    challenges = [("TIPS", annual.query("@start <= year <= @end"), "bp63", "net")
                  for start, end in ((2000, 2016), (2017, 2025), (2000, 2025))]
    challenges.extend([("PGDP", survey.query("1975 <= year <= 1999"), "pg_bp63", "pm_net_pct"),
                       ("CPI10", survey.query("1992 <= year <= 1999"), "cpi10_bp63", "pm_net_pct")])
    output = []
    for key, data, yield_col, column in challenges:
        y = data[column].to_numpy()
        signal = data[yield_col].to_numpy() > 0
        k = int(signal.sum())
        assert 0 < k < len(y)
        up, off = y[signal], y[~signal]
        total, exceed = subset_tail(y, k, up.sum())
        rotate = np.array([y[np.roll(signal, j)].mean() for j in range(len(y))])
        assert np.isclose(rotate.mean(), y.mean())
        up_omit = up.sum() - up.max()
        output.append(dict(
            proxy=key, first=data.year.min(), last=data.year.max(), n=len(y),
            hits=int((y > 0).sum()), calendar=y.mean(), calendar_median=np.median(y),
            signals=k, wins=int((up > 0).sum()), up=up.mean(), median_up=np.median(up),
            other=len(off), wins_other=int((off > 0).sum()), non_up=off.mean(), median_non_up=np.median(off),
            lift=up.mean() - y.mean(), spread=up.mean() - off.mean(),
            net_per_year_cash_zero=up.sum() / len(y), total_count=total, at_least=exceed,
            label_p=exceed / total, rotations=len(rotate),
            rotation_p=(rotate >= up.mean() - 1.e-10).mean(),
            up_ex_best=up_omit / (k - 1), lift_ex_best=up_omit / (k - 1) - (y.sum() - up.max()) / (len(y)-1),
            lift_ex_worst_non_up=up.mean() - (y.sum() - off.min()) / (len(y)-1)))
    save(pd.DataFrame(output), "filter.csv")
