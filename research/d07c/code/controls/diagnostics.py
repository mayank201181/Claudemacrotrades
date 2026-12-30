"""Directional controls and descriptive release regressions for the UK study."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import t as student

from events import OUT, export
from inference import stats


def read():
    return [pd.read_csv(OUT / (name + ".csv.gz"), parse_dates=["date"])
            for name in ["finals", "monthly", "calendar"]]


def variant(name, description, x):
    eligible = len(x)
    x = x[x.net.notna()].sort_values("date").copy()
    assert x.date.is_unique
    x["entry"] = x["exit"] = x.date
    held = x.tail((3 * len(x) + 9) // 10)
    train = x.iloc[:len(x)-len(held)]
    result = stats(held, 7)
    p = result["p"]
    return dict(variant="gbpctl_" + name, primary=False, neighbor=False, unit="%", direction=-1,
                description=description, eligible=eligible,
                **{k: result[k] for k in ("n", "hits", "mean", "median", "t", "se", "first", "last")},
                p_for_bh=p if len(held) >= 3 and np.isfinite(p) else 1.,
                n_all=len(x), mean_all=x.net.mean(), hits_all=x.net.gt(0).sum(),
                median_all=x.net.median(), mean_train=train.net.mean(),
                held_dates="|".join(held.date.dt.strftime("%F")),
                all_dates="|".join(x.date.dt.strftime("%F")))


def variants(gdp, monthly, cal):
    for label, item in monthly.groupby("item"):
        y = item[item.revision.notna()]
        up = y.gbp_rev.gt(0)
        for key, mask in [
            ("positive", up), ("flat", y.gbp_rev.eq(0)), ("negative", y.gbp_rev.lt(0)),
            ("positive_confirmed", up & y.confirmed),
            ("positive_news_nonpos", up & y.gbp_news.le(0)),
            ("positive_confirmed_news_nonpos", up & y.confirmed & y.gbp_news.le(0)),
            ("headline_beat", y.gbp_news.gt(0)),
        ]:
            yield variant(label + "_" + key, f"{label} {key} on GBP-favourable sign", y[mask])
    base = gdp[gdp.feed.eq("direct") & gdp.era.eq("main")]
    for bucket, select in [("up", base.revision_pp.gt(0)), ("small", base.revision_pp.eq(.1)),
                           ("nonup", base.revision_pp.le(0))]:
        for label, surprise in [("primary", base.ca_surprise_bn), ("ff", base.ff_surprise_bn)]:
            for split, mask in [("beat", surprise.gt(0)), ("nonbeat", surprise.le(0)),
                                ("big", surprise.ge(5))]:
                yield variant(f"final_{bucket}_{label}_{split}",
                              f"GDP {bucket}, {label} CA {split}", base[select & mask])
            if bucket in ("up", "small"):
                for period, select_month in [("dec", base.date.dt.month.eq(12)),
                                             ("other", base.date.dt.month.ne(12))]:
                    yield variant(f"final_{bucket}_{label}_beat_{period}",
                                  f"Post hoc GDP {bucket}, {label} CA beat, {period}",
                                  base[select & surprise.gt(0) & select_month])
    for name in ["quarter", "month"]:
        dates = cal[cal.role.eq(name) & cal.date.ge("2008-01-01")]
        yield variant("calendar_" + name, f"Non-final {name} end", dates)
        yield variant("calendar_" + name + "_early_bst",
                      f"Non-final {name} end at 07:00 BST", dates[dates.summer & dates.clock.eq("07:00")])


def fit(x, category, feed, name, terms):
    z = x[["net", *terms]].dropna().astype(float)
    lhs = z.net.to_numpy()
    design = np.column_stack([np.ones(len(z)), z[terms].to_numpy()])
    rank = np.linalg.matrix_rank(design)
    record = dict(feed=feed, category=category, model=name, terms=" ".join(terms),
                  n=len(z), positives=int(z[terms[0]].sum()), rank=rank, k=len(terms)+1)
    if rank < design.shape[1]:
        yield dict(**record, variable=terms[0], status="no variation or collinear")
        return
    projection = np.linalg.pinv(design)
    coef = projection @ lhs
    resid = lhs - design @ coef
    hat = (design * projection.T).sum(axis=1)
    r2 = 1 - (resid @ resid) / ((lhs - lhs.mean()) @ (lhs - lhs.mean()))
    # HC3 is undefined for an observation with leverage one.
    if np.max(hat) >= 1-1e-10:
        yield dict(**record, variable=terms[0], status="unit leverage")
        return
    hc = projection * (resid / (1 - hat))
    se = np.sqrt((hc * hc).sum(axis=1))
    cv = student.ppf(.975, len(z)-rank)
    for i, col in enumerate(["intercept", *terms]):
        yield dict(**record, variable=col, beta=coef[i], hc3=se[i], low=coef[i]-cv*se[i],
                   high=coef[i]+cv*se[i], max_leverage=hat.max(), r2=r2, status="ok")


def regressions(gdp, monthly):
    for feed, g in gdp[gdp.era.eq("main")].groupby("feed"):
        a = g.assign(upgrade=g.revision_pp.gt(0), surprise=g.surprise_pp.gt(0),
                     early=g.clock.eq("07:00"), ca_10=g.ca_surprise_bn/10, ff_10=g.ff_surprise_bn/10)
        clocks = ["quarter_end", "early", "summer"]
        common = ["upgrade", "ca_10", *clocks]
        for name, panel, fields in [
            ("raw", a, ["upgrade"]),
            ("raw_common", a[a.ca_10.notna()], ["upgrade"]),
            ("calendar", a[a.ca_10.notna()], ["upgrade", *clocks]),
            ("ca_calendar", a, common),
            ("ff_calendar", a, ["upgrade", "ff_10", *clocks]),
            ("lagged", a, [*common, "retail", "claims", "pay", "cpi"]),
            ("no_large", a[a.revision_pp.lt(.2)], common),
            ("forecast_beat", a, ["surprise", "ca_10", *clocks]),
        ]:
            yield from fit(panel, "GDP", feed, name, fields)
    for label, g in monthly[monthly.revision.notna()].groupby("item"):
        a = g.assign(upgrade=g.gbp_rev.gt(0), early=g.clock.eq("07:00"))
        yield from fit(a, label, "direct", "raw", ["upgrade"])
        yield from fit(a, label, "direct", "headline_clock", ["upgrade", "gbp_news", "early"])


def cell(name, feed, group):
    n = len(group)
    g = group[group.net.notna()]
    fixed = g[g.pre_1540.notna()]
    return dict(group=name, feed=feed, eligible=n, n=len(g), hits=g.net.gt(0).sum(), net_mean=g.net.mean(),
                net_median=g.net.median(), gross_mean=g.gross.mean(), cost=g.cost.mean(),
                fix_coverage=len(fixed), pre_1540=fixed.pre_1540.mean(), to_1600=fixed.to_1600.mean(),
                to_1620=fixed.to_1620.mean(), post_1620=fixed.post_1620.mean(),
                fix_40m=(fixed.to_1600 + fixed.to_1620).mean(),
                gross_outside_fix=(fixed.pre_1540 + fixed.post_1620).mean(),
                dates="|".join(g.date.dt.strftime("%F")))


def summary(gdp, cal):
    for feed, rows in gdp[gdp.era.eq("main")].groupby("feed"):
        held = rows[rows.date.ge("2021-01-01")]
        up = rows[rows.revision_pp.gt(0)]
        yes = held[held.revision_pp.gt(0)]
        no = held[held.revision_pp.le(0)]
        for key, group in [
            ("all_up", up), ("all_small", up[up.revision_pp.eq(.1)]),
            ("dec", up[up.date.dt.month.eq(12)]),
            ("dec_small", up[up.date.dt.month.eq(12) & up.revision_pp.eq(.1)]),
            ("dec_0700", up[up.date.dt.month.eq(12) & up.clock.eq("07:00")]),
            ("dec_0700_small", up[up.date.dt.month.eq(12) & up.clock.eq("07:00") & up.revision_pp.eq(.1)]),
            ("held", yes), ("held_big", yes[yes.revision_pp.ge(.2)]),
            ("held_small", yes[yes.revision_pp.eq(.1)]),
            ("held_beat", yes[yes.ca_surprise_bn.gt(0)]),
            ("held_miss", yes[yes.ca_surprise_bn.lt(0)]),
            ("held_qe_bst_nonup", no[no.quarter_end & no.summer]),
            ("held_qe_bst_nonup_beat", no[no.quarter_end & no.summer & no.ca_surprise_bn.gt(0)]),
            ("held_qe_bst_nonup_miss", no[no.quarter_end & no.summer & no.ca_surprise_bn.lt(0)]),
            ("held_nonqe_up", yes[~yes.quarter_end]), ("held_nonqe_nonup", no[~no.quarter_end]),
            ("split_gdp", rows[~rows.current_account_row]),
        ]:
            yield cell(key, feed, group)
    for name in ["month", "quarter"]:
        dates = cal[cal.role.eq(name) & cal.date.ge("2021-01-01") & cal.summer & cal.clock.eq("07:00")]
        yield cell("held_nonfinal_" + name + "_bst", "direct", dates)
    yield cell("split_ca", "direct", cal[cal.role.eq("ca_only_vs_gdp")])


def run():
    panels = read()
    v = pd.DataFrame(variants(*panels))
    assert v.variant.is_unique and v.p_for_bh.between(0, 1).all()
    export(v, "variants.csv.gz")
    export(pd.DataFrame(regressions(*panels[:2])), "regressions.csv")
    export(pd.DataFrame(summary(panels[0], panels[2])), "splits.csv")


if __name__ == "__main__":
    run()
