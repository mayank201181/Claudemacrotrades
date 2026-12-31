"""Secondary checks for topic 7. Called by t07_study.main()."""

import holidays
import numpy as np
import pandas as pd
from common import END
from scipy.stats import hypergeom
from t07_sources import CODES, LOOKBACKS, extrema, save


def breadth(groups):
    """Comparable mainland months, counting each instrument once, all signs known."""
    rows = []
    main = groups["main"]
    marks = pd.DataFrame({k: s.close for k, s in main.items()})
    for n in LOOKBACKS:
        lag = pd.DataFrame({k: extrema(marks[k], n)[0] for k in CODES})
        hits = (marks < lag).where(marks.notna() & lag.notna())
        for period, block in hits.groupby(hits.index.to_period("M")):
            for first, last in [(15, 30), (15, 31), (22, 31)]:
                x = block[(block.index.day >= first) & (block.index.day <= last)]
                names = [k for k in CODES if x[k].eq(True).any()]
                unknown = [k for k in CODES if x[k].isna().any()]
                rows.append(
                    dict(
                        month=str(period),
                        k=n,
                        first=first,
                        last=last,
                        seen_to=x.index[-1],
                        clear=not unknown,
                        unknown=" ".join(unknown),
                        breadth=len(names),
                        names=" ".join(names),
                        unfinished=(str(period) == "2026-12" and last > 30),
                    )
                )
    result = pd.DataFrame(rows)
    save(result, "breadth")


def scheduled(groups, events, lunar):
    """Provisional mainland schedule for the live observations, through Q1 2027."""
    proxy = holidays.CN(years=[2026, 2027], language="en_US")
    dates = pd.bdate_range("2026-12-01", "2027-03-31")
    cn = dates[[t not in proxy for t in dates]]
    actual = groups["main"]["CU"].t
    assert cn[cn <= END].equals(actual[actual >= dates[0]])
    turn = pd.Timestamp("2026-12-31")
    rows = []
    selected = events[
        (events.panel == "main") & events.dec & events["first"] & (events.signal.dt.year == 2026)
    ]
    for event in selected.itertuples():
        i = cn.get_loc(event.signal)
        for h in (5, 21, 42, "LNY", "Q1"):
            j = (
                i + h
                if isinstance(h, int)
                else cn.searchsorted(lunar[-1]) - 1
                if h == "LNY"
                else len(cn) - 1
            )
            end = cn[j]
            cross = end > turn
            rows.append(
                dict(
                    event=event.event,
                    start=event.signal,
                    h=h,
                    exit=end,
                    provisional=end > END,
                    through_dec_sessions=min(cn.get_loc(turn), j) - i,
                    cut=turn if cross else pd.NaT,
                    after_dec_sessions=max(j - cn.get_loc(turn), 0),
                    calendar="weekdays ex CN holidays " + holidays.__version__,
                )
            )
    save(pd.DataFrame(rows), "schedule")


def summary(a, prefix):
    a = np.asarray(a)
    a = a[np.isfinite(a)]
    return {
        prefix + "_n": len(a),
        prefix + "_up": int((a > 0).sum()),
        prefix + "_median_pct": np.median(a) if len(a) else np.nan,
    }


def matched(data):
    """For every late December episode, expose same-metal, same-signature denominators."""
    primary = data[data["first"]].copy()
    dec = primary[primary.dec]
    controls = primary[~primary.dec & (primary.status == "complete")]
    rows = []
    for e in dec.itertuples():
        c = controls[
            (controls.panel == e.panel)
            & (controls.k == e.k)
            & (controls.h == e.h)
            & (controls.asset == e.asset)
            & (controls.metal == e.metal)
        ]
        same = (
            (c.trend == e.trend)
            & (c.w5 == e.w5)
            & (c.w21 == e.w21)
            & (c.vix == e.vix)
            & (c.fed == e.fed)
        )
        pmi = (c.pmi == e.pmi) & (e.pmi != "unknown")
        r = dict(
            event=e.event,
            asset=e.asset,
            h=e.h,
            start=e.start,
            cut=e.year_cut,
            end=e.end,
            status=e.status,
            ret_pct=e.ret_pct,
            pre_pct=e.year_first_pct,
            post_pct=e.year_last_pct,
            **summary(c.ret_pct, "metal"),
            **summary(c.loc[same, "ret_pct"], "metal_states"),
            **summary(c.loc[pmi, "ret_pct"], "metal_pmi"),
            **summary(c.loc[same & pmi, "ret_pct"], "metal_states_pmi"),
        )
        for p in ("first", "last"):
            r.update(summary(c[f"month_{p}_pct"], f"metal_month_{p}"))
        rows.append(r)
    save(pd.DataFrame(rows), "matched")


def randomization(data):
    """Exact same-metal and same-year shuffles. The latter keeps metals tied by month."""
    rows = []
    x = data[data["first"] & (data.status == "complete")].copy()
    for tags, g in x.groupby(["panel", "k", "asset", "h"]):
        a = g[g.dec]
        if not len(a):
            continue
        d = np.array([1.0])
        for m, block in g.groupby("metal"):
            n = block.dec.sum()
            if n:
                prob = hypergeom.pmf(np.arange(n + 1), len(block), (block.ret_pct > 0).sum(), n)
                d = np.convolve(d, prob)
        assert np.isclose(d.sum(), 1.0)
        k = (a.ret_pct > 0).sum()
        # Conditional on observing eligible months each year. Each year gets one
        # vote and all symbols in a month stay together. The uniform null draws
        # a single eligible month in each year that actually contained a Dec low.
        # 60 is the LCM of group sizes 1..5, so no rounding of monthly shares.
        probs = np.array([1.0])
        obs = 0
        informative = 0
        other = []
        for year in a.signal.dt.year.unique():
            group = g[g.signal.dt.year == year]
            month = (group.ret_pct > 0).groupby(group.signal.dt.month).mean()
            assert len(group.metal.unique()) <= 5
            scores = (60 * month).round().astype(int)
            obs += int(scores.loc[12])
            other.extend(month[month.index != 12].tolist())
            informative += int(len(month) > 1)
            pr = np.bincount(scores, minlength=61) / len(scores)
            probs = np.convolve(probs, pr)
        assert np.isclose(probs.sum(), 1.0)
        yrs = a.signal.dt.year.nunique()
        rows.append(
            dict(zip(["panel", "k", "asset", "h"], tags))
            | dict(
                n=len(a),
                up=k,
                base_n=len(g) - len(a),
                base_up=int((g.ret_pct > 0).sum() - k),
                metal_p_ge=d[k:].sum(),
                metal_p_le=d[: k + 1].sum(),
                years=yrs,
                years_with_another_month=informative,
                avg_dec_positive_pct=100 * obs / 60 / yrs,
                other_months_in_dec_years=len(other),
                avg_other_positive_pct=100 * np.mean(other) if other else np.nan,
                year_p_ge=probs[obs:].sum(),
                year_p_le=probs[: obs + 1].sum(),
            )
        )
    save(pd.DataFrame(rows), "chance")


def checks(data, groups, events, lunar):
    breadth(groups)
    scheduled(groups, events, lunar)
    matched(data)
    randomization(data)
