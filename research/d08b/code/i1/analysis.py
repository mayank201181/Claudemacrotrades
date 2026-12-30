"""Predeclared screens on the original second delivery, including a WTI repeat."""
import numpy as np
import pandas as pd

from inference import evaluate, pvalue, stats
from inputs import HERE

PRIMARY = "rally_narrow"
COMPARISON = "rally_flat_or_wider"
LABEL = "Brent_rally_narrow_20"


def panel(p, h):
    """One row per observed date, retaining incomplete outcomes as skips."""
    dates = p.index.to_series()
    index = np.arange(len(p))
    first = p.CO1
    prior = first.shift(1)
    z = pd.DataFrame({"day": index, "signal": dates, "source": p.source, "month": dates.dt.month,
                      "weekday": dates.dt.weekday, "delivery": (p.front+1).astype(str),
                      "expiry": p.expiry, "spread": p.spread, "m1": first, "m2": p.CO2})
    z["week_pct"] = (prior/first.shift(6)-1)*100
    z["week_change"] = (prior - first.shift(6)).round(2)
    z["m1_month"] = first.diff(21).shift(1).round(2)
    z["m2_month"] = p.CO2.diff(21).shift(1).round(2)
    z["ds"] = p.spread.diff(21).shift(1).round(2)
    ma50, ma200 = [prior.rolling(n).mean() for n in (50, 200)]
    z["trend"] = pd.Series(np.where(prior > ma50, "above", "below"), index=p.index).str.cat(
        np.where(prior > ma200, "above", "below"), sep="/").where(ma200.notna())
    above = p.spread.gt(2)
    segment = above.ne(above.shift(1)).cumsum()
    known_start = above & p.spread.shift().le(2)
    z["known_start"] = known_start.groupby(segment).transform("max")
    z["run"] = known_start.cumsum().where(above & z.known_start)
    z["run_day"] = (above.groupby(segment).cumcount()+1).where(z.run.notna())
    z["entry"] = dates.shift(-1)
    z["exit"] = dates.shift(-h)
    # An absolute contract month, not a roll-adjusted index. Map each session
    # to the unadjusted M2 or M1 for that same delivery, including expiry day.
    target = p.front.astype(int).values + 1
    levels = []
    for step in range(1, h+1):
        rank = target - p.front.astype(int).shift(-step).values
        levels.append(np.where(rank == 1, p.CO2.shift(-step),
                               np.where(rank == 0, first.shift(-step), np.nan)))
    path = np.stack(levels, axis=1)
    z["entry_mark"] = path[:, 0]
    z["exit_mark"] = path[:, -1]
    z["pnl"] = (path[:, 0] - path[:, -1]).round(2)
    z["adverse"] = (path.max(axis=1) - path[:, 0]).round(2)
    z["worst_mark"] = p.index.take(np.minimum(len(p)-1, index + 1 + path.argmax(axis=1)))
    z["status"] = np.select(
        [z.entry.isna(), z.exit.isna(), z.expiry.lt(z.exit), np.isnan(path).any(axis=1),
         z.spread.isna()], ["pending entry", "open at cutoff", "expired", "missing delivery",
                            "missing pair"], default="complete")
    z.loc[z.status.ne("complete"), ["pnl", "adverse"]] = np.nan
    z.loc[z.status.ne("complete"), "worst_mark"] = pd.NaT
    return z, (path[:, :1] - path).round(2)


def screens(z):
    up = z.week_change.gt(0)
    return {
        PRIMARY: up & z.ds.lt(0),
        COMPARISON: up & z.ds.ge(0),
        "first": z.run_day.eq(1),
        "second": z.run_day.eq(2),
        "first_and_rally": z.run_day.eq(1) & up,
        "rally": up,
        "m1_rise": z.m1_month.gt(0),
        "m1_fall": z.m1_month.lt(0),
        "m2_rise": z.m2_month.gt(0),
        "m2_fall": z.m2_month.lt(0),
        "narrow": z.ds.lt(0),
        "unchanged": z.ds.eq(0),
        "wider": z.ds.gt(0),
    }


def first_only(frame, condition, h):
    """D consumes its run before the expiry, data and overlap tests."""
    first = frame[condition & frame.run.notna()].groupby("run", sort=False).head(1).copy()
    blocked = -1
    for i, r in first.iterrows():
        if r.day <= blocked:
            first.at[i, "status"] = "overlap"
        elif r.status in ("complete", "open at cutoff"):
            blocked = r.day + h
    first["split"] = "skip"
    done = first.status.eq("complete")
    first.loc[~done, ["pnl", "adverse", "entry_mark", "exit_mark"]] = np.nan
    first.loc[~done, "worst_mark"] = pd.NaT
    first.loc[done & (first.index.year < 1990), "split"] = "pre"
    tradable = first.index[done & (first.index.year >= 1990)]
    cut = 7 * len(tradable) // 10
    first.loc[tradable[:cut], "split"] = "fit"
    first.loc[tradable[cut:], "split"] = "holdout"
    return first


def run(brent, wti, d08_events, fees):
    """Joint reselection at the +5 and +20 exits, conditional on sample counts."""
    results, shuffled, ledger, paths, exclusions = [], [], [], [], []
    sensitivity = []
    for oil, prices in [("Brent", brent), ("WTI", wti)]:
        costs = fees["BRENT_W" if oil == "Brent" else "CRUDE_W"]["round_trip"]
        for h in [20, 5]:
            z, marks = panel(prices, h)
            pool = z.loc[(z.index.year >= 1990) & z.status.eq("complete")].copy()
            if oil == "Brent":
                # D08's existing next_fixed2 marked D+1 -> D+h in percent.
                # An independent conversion checks sign, roll day and units.
                chk = z.loc[d08_events.index]
                np.testing.assert_allclose(chk.pnl, -chk.entry_mark * d08_events[f"next_fixed2_{h}"]/100,
                                           equal_nan=True, atol=1e-9)
                np.testing.assert_allclose(chk.ds, d08_events.month_spread)
                np.testing.assert_allclose(chk.week_pct, d08_events.week1)
            for name, cond in screens(z).items():
                variant = f"{oil}_{name}_{h}"
                first = first_only(z, cond, h)
                first["asset"] = oil
                first["variant"] = variant
                first["horizon"] = h
                first["screen"] = name
                first["cost_scenario"] = first.pnl - costs
                ledger.append(first)
                trade = first[first.split.isin(["fit", "holdout"])]
                role = "primary" if variant == LABEL else ("test" if len(trade) else "unavailable")
                obs = stats(trade)
                assert obs["clusters"] == obs["n"]
                null, sims = evaluate(pool, trade, h)
                results.append(dict(variant=variant, role=role, **obs, **null))
                if sims is not None:
                    shuffled.append(sims)
                if name in [PRIMARY, COMPARISON] and h == 20:
                    if name == PRIMARY:
                        for candidate in z[z.spread.gt(2) & (~z.known_start |
                                z.week_change.isna() | z.ds.isna())].itertuples():
                            exclusions.append(dict(asset=oil, signal=candidate.signal,
                                                   reason="unseen run start" if not candidate.known_start
                                                   else "prior quote missing"))
                        for r in first[first.status.eq("complete")].itertuples():
                            for j, pnl in enumerate(marks[r.day], start=1):
                                paths.append(dict(asset=oil, signal=r.signal, delivery=r.delivery,
                                                  split=r.split, step=j, date=z.index[r.day+j], pnl=pnl))
                    holdout = trade[trade.split.eq("holdout")]
                    nh, _ = evaluate(pool, holdout, h)
                    sensitivity.append(dict(variant="holdout_"+variant, role="test",
                                            **stats(holdout), **nh))
    best = np.max(np.stack(shuffled), axis=0)
    for row in results:
        if row["n"]:
            row["p_selected"] = pvalue(best, row["z"])
    cols = ["variant", "role", "n", "p_shuffled", "p_matched", "p_selected"]
    variants = pd.DataFrame(results + sensitivity)
    variants = variants[cols + [c for c in variants if c not in cols]]
    fields = ["variant", "asset", "screen", "horizon", "signal", "status", "split", "run",
              "run_day", "source", "spread", "week_pct", "ds", "trend", "delivery", "expiry",
              "entry", "exit", "entry_mark", "exit_mark", "pnl", "adverse", "worst_mark", "cost_scenario"]
    ledger = pd.concat(ledger, ignore_index=True)[fields]
    write_csv(variants, "variants.csv")
    write_csv(pd.DataFrame(sensitivity), "holdout_nulls.csv")
    write_csv(pd.DataFrame(exclusions, columns=["asset", "signal", "reason"]), "excluded.csv")
    write_csv(pd.DataFrame(paths), "paths.csv")
    return ledger, variants


def write_csv(x, name):
    x.to_csv(HERE / name, index=False, date_format="%Y-%m-%d", float_format="%.13g")
