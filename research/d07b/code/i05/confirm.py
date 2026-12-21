"""D07b 05. Run from research/d07b after rebuilding D07 panels. See i05/rules.md."""
from __future__ import annotations

import numpy as np
import pandas as pd

from inference import DRAWS, SAMPLES, SEED, evaluate, export, publish, stats
from i05.inputs import OUT, inputs

DESC = {
    "wti_1824": "18–24 Dec WPSR, nearby from prior close to issue close",
    "wti_other": "All other WPSR dates, nearby from prior close to issue close",
    "wti_excess": "Target net less same-year other releases' gross mean",
    "wti_liquidity": "Target net less other releases' gross mean, same year and volume bucket",
    "wti_fixed": "Target, EIA same maturity from prior close to issue close",
    "wti_next": "Target, nearby from issue close to next observed close",
    "wti_wide": "Target, nearby with double the spread cost",
}


def band(dates):
    return (dates.month == 12) & (dates.day >= 18) & (dates.day <= 24)


def expiry_dates(sessions, reference):
    """CFTC note 37. CL final day is three sessions before the last business day <= 25."""
    out = []
    for start in pd.date_range("1990-01-01", "2025-12-01", freq="MS"):
        day = start + pd.Timedelta(days=24)
        out.append(sessions[sessions < day][-3 if day in sessions else -4])
    expiry = pd.DatetimeIndex(out)
    covered = expiry[(expiry >= "2002-01-01") & (expiry <= "2024-03-31")]
    # A separate calendar using scheduled exchange holidays disagrees on four
    # November expiries. No disagreement in any target month. Keep the frozen rule.
    different = covered.difference(reference.expiry)
    assert list(different.strftime("%Y-%m")) == ["2005-11", "2006-11", "2011-11", "2012-11"]
    return expiry


def panel():
    px, first, second, issues, proxy, state, ratio, cost, expiry_ref, frozen, live = inputs()
    # A dated second-contract mark can reveal a missing front price. Do not
    # bridge that gap or use another instrument to fill it.
    sessions = px.index.union(second.index[second.index.year < 2011])
    dates = sessions.to_series()
    expiry = expiry_dates(sessions, expiry_ref)
    data = pd.DataFrame(index=sessions)
    data["date"] = dates
    data["era"] = np.where(sessions.year < 2011, "pre", "main")
    data["calendar"] = np.where(sessions.year < 2011, "EIA bulletin", "WPSR")
    data["release"] = sessions.isin(issues.union(proxy))
    data["holiday"] = band(sessions)
    data["target"] = data.release & data.holiday
    data["pre"] = dates.shift()
    data["next_day"] = dates.shift(-1)
    data["switch"] = data.pre.isin(expiry)
    data["ratio"] = ratio
    data["thin"] = data.ratio.lt(1).where(data.ratio.notna())
    for feature in ("w", "ma50", "ma200"):
        data[feature] = state[feature].reindex(sessions).shift()
    data["close"] = px
    data["prior_close"] = data.close.shift()
    data["next_close"] = data.close.shift(-1)
    data["fixed_close"] = first
    data["fixed_prior"] = first.reindex(sessions).shift().where(
        ~data.switch, second.reindex(sessions).shift())
    data["d0"] = 100 * (data.close / data.prior_close - 1)
    data["charge"] = 100 * cost / data.prior_close.abs()
    data["net"] = data.d0 - data.charge

    # Confirm exact date, sign, endpoint and thinness semantics against D07.
    check = data.loc[frozen.index]
    assert check.pre.equals(frozen.WTI_pre) and check.next_day.equals(frozen.WTI_next_day)
    assert check.target.equals(frozen.early)
    np.testing.assert_allclose(check.d0, frozen.WTI_D0, atol=1e-7)
    np.testing.assert_allclose(100 * (check.next_close / check.close - 1),
                               frozen.WTI_next, atol=1e-7)
    assert px.loc["2020-04-20"] < 0 and px.loc["2020-04-21"] > 0

    # Bound undocumented pre-sample dates before restricting non-events to the
    # periods for which a release calendar actually exists.
    bounds(data)
    eligible = ((sessions >= proxy.min()) & (sessions.year <= 2010)) | (
        (sessions >= issues.min()) & (sessions.year <= 2025))
    d = data[eligible].copy()
    assert d[d.release].index.equals(issues.union(proxy))
    ordinary = d[d.release & ~d.holiday]
    d["comparison"] = d.index.year.map(ordinary.groupby(ordinary.index.year).d0.mean().to_dict())
    d["ordinary_n"] = d.index.year.map(ordinary.groupby(ordinary.index.year).d0.count().to_dict())
    grouped = ordinary.groupby([ordinary.index.year, "thin"]).d0.agg(["mean", "count"])
    vol = grouped.reindex(pd.MultiIndex.from_arrays([d.index.year, d.thin]))
    d["liquid_comparison"] = vol["mean"].to_numpy()
    d["liquid_n"] = vol["count"].to_numpy()
    live.update(above_50=state.ma50.iloc[-1], above_200=state.ma200.iloc[-1],
                mean_50=state.mean50.iloc[-1], mean_200=state.mean200.iloc[-1])
    export(pd.DataFrame([live]), OUT / "current.csv")
    return d, cost


def bounds(data):
    """One eligible day per unknown week. Do not pool these extrema into inference."""
    rows = []
    for year in range(1990, 2011):
        week = data[(data.index.year == year) & data.holiday]
        actual = week[week.target]
        assert len(actual) == int(year >= 2002)
        allowed = actual if len(actual) else week
        values = allowed.net.dropna()
        rows.append(dict(year=year, issue=actual.date.min(), candidates=len(values),
                         basis=("undocumented" if not len(actual) else
                                "missing front" if not len(values) else "EIA bulletin"),
                         min_net_pct=values.min(), max_net_pct=values.max(),
                         min_hits=int(values.min() > 0) if len(values) else 0,
                         max_hits=int(values.max() > 0) if len(values) else 1))
    export(pd.DataFrame(rows), OUT / "presample_bounds.csv")


def estimate(key, d, cost):
    next_day = key == "wti_next"
    fixed = key == "wti_fixed"
    if next_day:
        x, y = d.close, d.next_close
    elif fixed:
        x, y = d.fixed_prior, d.fixed_close
    else:
        x, y = d.prior_close, d.close
    ledger = d[["date", "era", "pre", "w", "ma50", "ma200", "calendar", "ratio"]].copy()
    ledger["entry"] = d.date if next_day else d.pre
    ledger["exit"] = d.next_day if next_day else d.date
    ledger["gross"] = 100 * (y / x - 1)
    ledger["cost"] = 100 * cost * (2 if key == "wti_wide" else 1) / x.abs()
    if not next_day:
        ledger["prior_is_expiry"] = d.switch
    if key in ("wti_excess", "wti_liquidity"):
        adjusted = key == "wti_liquidity"
        ledger["other_gross_pct"] = d.liquid_comparison if adjusted else d.comparison
        ledger["other_n"] = d.liquid_n if adjusted else d.ordinary_n
        ledger["gross"] -= ledger.other_gross_pct
    keep = d.release & ~d.holiday if key == "wti_other" else d.target
    valid = np.isfinite(ledger.gross) & np.isfinite(ledger.cost)
    ev = ledger[keep & valid]
    controls = ledger[~d.release & valid]
    assert not ev.index.intersection(controls.index).size
    result = evaluate(key, ev, controls, direction=1, lag_days=7, description=DESC[key])
    omitted = ledger.loc[keep & ~valid, ["date", "era", "calendar"]].copy()
    omitted["variant"] = key
    reason = pd.Series(np.select([x.isna(), y.isna()], ["no entry price", "no exit price"],
                                 default="no volume comparison"), index=d.index)
    omitted["reason"] = reason.loc[omitted.index]
    return result, omitted


def diagnostic(d, result):
    """Compare like years, then randomly move the calendar labels within EIA dates."""
    rows, ranks, support = [], [], []
    for i, sample in enumerate(SAMPLES):
        e = result.events
        anchor = e[e.era == sample] if sample in ("main", "pre") else e[e["sample"] == sample]
        same_year = d[d.index.year.isin(anchor.date.dt.year) & d.net.notna()].copy()
        compare = {"18–24 Dec issues": same_year.target,
                   "all other issues": same_year.release & ~same_year.holiday,
                   "18–24 Dec non-issues": ~same_year.release & same_year.holiday}
        for cohort, mask in compare.items():
            g = same_year[mask].copy()
            g["entry"], g["exit"] = g.pre, g.date
            g["gross"], g["cost"] = g.d0, g.charge
            st = stats(g, 7)
            rows.append(dict(sample=sample, cohort=cohort, **st, vol_n=g.ratio.count(),
                             below_median_n=g.ratio.lt(1).sum(), vol_ratio_median=g.ratio.median()))

        # No replacement within each year. Exactly one target each qualifying year.
        assert anchor.date.dt.year.is_unique
        rng = np.random.default_rng([SEED, 5, i])
        pools = same_year[same_year.release].groupby(same_year[same_year.release].index.year)
        actual = anchor.net.mean()
        means = np.mean([rng.choice(part.net.to_numpy(), DRAWS) for _, part in pools], axis=0)
        ties = np.isclose(means, actual, rtol=1e-12, atol=1e-13)
        below = int(((means < actual) & ~ties).sum())
        ranks.append(dict(sample=sample, n=len(anchor), pool=sum(pools.size()), draws=DRAWS,
                          actual_net_mean=actual, null_mean=means.mean(), q05=np.quantile(means, .05),
                          q95=np.quantile(means, .95), below=below, ties=int(ties.sum()),
                          rank=100 * (below + ties.sum() * .5) / DRAWS,
                          p=(DRAWS + 1 - below) / (DRAWS + 1)))

        # The shared null includes every covered year on its side of the split,
        # including 2025, which has no target. Disclose the actual thin support.
        cell = result.cells[(result.cells["sample"] == sample) & (result.cells.null == "matched")]
        assert len(cell) == 1 and cell.iloc[0].weekday == 2 and cell.iloc[0].month == 12
        cut = result.summary.iloc[0].control_boundary
        period = {"main": d.era == "main", "pre": d.era == "pre",
                  "is": (d.era == "main") & (d.date < cut), "holdout": d.date >= cut}[sample]
        candidates = d[period & ~d.release & (d.index.month == 12)
                       & (d.index.weekday == 2) & d.net.notna()]
        assert len(candidates) == cell.iloc[0].non_events
        for row in candidates.itertuples():
            support.append(dict(sample=sample, date=row.date, entry=row.pre, net_pct=row.net))
    for name, records in (("comparisons", rows), ("within_eia", ranks), ("matched_dates", support)):
        export(pd.DataFrame(records), OUT / (name + ".csv"))


def main():
    d, cost = panel()
    results, missing = zip(*(estimate(name, d, cost) for name in DESC))
    summary = publish("i05", results)
    export(pd.concat(missing, ignore_index=True), OUT / "missing.csv")
    diagnostic(d, results[0])
    print(summary[["variant", "sample", "n", "hits", "mean", "median", "t", "p",
                   "matched_rank", "shuffle_rank"]].to_string(index=False))


if __name__ == "__main__":
    main()
