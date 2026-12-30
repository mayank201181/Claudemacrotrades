"""Frozen reporting rules and descriptive sensitivity checks, no new hypotheses."""
import numpy as np
import pandas as pd

from config import (CORE, DELAYED, DIR_H, ENTRIES, FREE, FX, IV, MANAGED, PERIODS,
                    SPLIT, TICKER, UNIVERSE)
from outcomes import P
from panel import measures
from tables import weight, worst_tenth, quantile


def market_grid(f):
    """One line per market. Keep all four side/clock decisions, no horizon shopping."""
    focus = f.loc[f.test.eq("mean_5")].set_index(["cell", "entry"])
    rows = []
    for m in UNIVERSE:
        row = dict(market=m, quote=TICKER[m], requested=m in CORE)
        for side in ("up", "down"):
            for entry in ENTRIES:
                key = f"{side}_{entry}_"
                ix = (f"{m}/{side}/all", entry)
                if ix not in focus.index:
                    row[key + "reading"] = "unobserved"
                    row[key + "n"] = 0
                    continue
                t = focus.loc[ix]
                row["tier"] = t.tier
                decision = "nothing"
                if t.holds and t.beats and t.grade in {"A", "B"}:
                    decision = "continues" if t.orientation == 1 else "fades"
                row[key + "reading"] = decision
                row[key + "grade"] = t.grade
                for name in ("n", "n_early", "n_late", "raw", "cost", "early", "late",
                             "cost_early", "cost_late", "effect", "q_early", "why"):
                    row[key + name] = getattr(t, name)
        rows.append(row)
    return pd.DataFrame(rows)


def warnings(e, y):
    """Rank early losses only. One market per warning, including an IV hurdle where available."""
    records = []
    assert y.entry == "close"
    for m in CORE:
        if m in DELAYED or m == "VIX":
            continue
        for side in (-1, 1):
            in_group = e.market.eq(m) & e.tier.eq("core") & e.sign.eq(side)
            for behaviour, factor in (("follow", 1), ("fade", -1), ("long IV", 1), ("short IV", -1)):
                vol = behaviour.endswith("IV")
                if vol and (m not in IV or m.startswith("US")):
                    continue
                j = P["rv_iv_21" if vol else "mean_5"]
                r = dict(market=m, quote=TICKER[m], side="up" if side > 0 else "down",
                         habit=behaviour, h=21 if vol else 5, unit="fraction of IV" if vol else "N",
                         index=IV.get(m) if vol else "", family="volatility" if vol else behaviour)
                for period, era in (("early", 0), ("late", 1), ("all", None)):
                    use = in_group if era is None else (in_group & e.era.eq(era))
                    ix = np.flatnonzero(use.to_numpy() & np.isfinite(y.raw[:, j]))
                    n = len(ix)
                    r["n_" + period] = n
                    if not n:
                        continue
                    gross = factor * y.raw[ix, j]
                    cost = (y.iv_cost if vol else y.cost)[ix]
                    net = gross - cost
                    other = factor * y.control[ix, j]
                    ok = np.isfinite(other)
                    r.update({k + "_" + period: v for k, v in dict(
                        gross=gross.mean(), cost=cost.mean(), net=net.mean(), wins=(net > 0).mean(),
                        worst_tenth=-worst_tenth(-net, np.ones(n)), matched=int(ok.sum()),
                        matched_gap=np.mean(gross[ok] - other[ok]) if ok.any() else np.nan,
                        visible_at_close=int(e.iv_close_ok.iloc[ix].sum()) if vol else n).items()})
                    if period == "early" and n >= 40 and net.std(ddof=1) and gross.mean() < 0:
                        r["loss_score"] = -np.sqrt(n) * net.mean() / net.std(ddof=1)
                if r.get("loss_score", 0) > 0:
                    records.append(r)
    f = pd.DataFrame(records).sort_values(["loss_score", "market", "side", "habit"],
                                          ascending=[False, True, True, True]).reset_index(drop=True)
    used, picks = set(), []
    for family in ["volatility", "follow", "fade", "", ""]:
        subset = f.loc[~f.market.isin(used)]
        if family:
            subset = subset.loc[subset.family.eq(family)]
        if len(subset):
            picks.append(subset.index[0])
            used.add(subset.iloc[0].market)
    if len(picks) < 5:
        for i, r in f.iterrows():
            if len(picks) < 5 and r.market not in used:
                picks.append(i)
                used.add(r.market)
    f["selected"] = pd.Series({i: rank for rank, i in enumerate(sorted(picks), 1)}, dtype="Int64")
    return f


def ecb_check():
    """Is the managed differential present at one common published fixing?"""
    from fx import official, proxy, Receipts
    h, e = official(Receipts(offline=True))
    chunks = []
    for m in ("INR IDR MYR PHP KRW SGD THB BRL MXN ZAR NOK SEK").split():
        f = proxy(m, h, e).rename_axis("date").reset_index()
        f["available_utc"] = f.close_utc  # ECB reference publication cut, as in panel.read.
        f["native_close"] = f.close
        f[["open", "high", "low"]] = np.nan
        f["segment"] = f.date.diff().gt("7D").cumsum()
        f["market"] = m
        f["group"] = "managed" if m in MANAGED else "free"
        f["era"] = f.date.ge(SPLIT)
        f = measures(f, m)
        for horizon in DIR_H:
            d = f.close.shift(-horizon) - f.close
            usable = f.segment.eq(f.segment.shift(-horizon)) & f.era.eq(f.era.shift(-horizon))
            f[str(horizon)] = (f.sign * d / f.normal).where(usable)
        chunks.append(f.loc[f.z.abs() >= 2])
    panel = pd.concat(chunks, ignore_index=True)
    rows = []
    for era, period in enumerate(PERIODS):
        sample = panel if not era else panel.loc[panel.era.eq(era-1)]
        for h in DIR_H:
            ok = sample.dropna(subset=[str(h)])
            common = ok.groupby("date").group.nunique()
            for comparison, f in (("all dates", ok), ("both groups hit", ok.loc[ok.date.isin(common.index[common > 1])])):
                for tag in ["managed", "free", *sorted(f.market.unique())]:
                    g = f.loc[f.group.eq(tag) | f.market.eq(tag)]
                    if len(g):
                        w = weight(g.date.to_numpy())
                        movement = g[str(h)].to_numpy()
                        fee = g.cost.to_numpy()
                        rows.append(dict(period=period, sample=comparison, group=tag, h=h,
                                         n=len(g), dates=g.date.nunique(), first=g.date.min().date(),
                                         last=g.date.max().date(), fade=w @ (movement < 0),
                                         same=w @ (movement > 0), mean=w @ movement, cost=w @ fee,
                                         net_fade=w @ (-movement-fee), net_follow=w @ (movement-fee)))
    return pd.DataFrame(rows)


def clock_bridge(e, closing, opening, cells, nb):
    """Decompose the apparent move into the overnight and residual on identical events."""
    from tables import select
    rows = []
    days = e.day.to_numpy()
    for _, c, _, period, ids in select(e, cells, nb):
        for j, h in enumerate(DIR_H):
            i = ids[np.isfinite(closing.raw[ids, j]) & np.isfinite(opening.raw[ids, j])]
            if not len(i):
                continue
            w = weight(days[i])
            cc, oc = closing.raw[i, j], opening.raw[i, j]
            rows.append(dict(cell=c.key, period=period, h=h, n=len(i), dates=len(np.unique(days[i])),
                             from_close=w @ cc, gap=w @ (cc - oc), from_open=w @ oc,
                             median_gap=quantile(cc - oc, w), cost=w @ closing.cost[i],
                             same_close=w @ (cc > 0), same_open=w @ (oc > 0)))
    return pd.DataFrame(rows)



def alternate_iv(e, events, y):
    """Additional, deliberately separate reference clocks or underliers."""
    from config import CACHE, VOL_H
    from outcomes import VOL
    marks = pd.read_csv(CACHE / "cash" / "iv.csv.gz", parse_dates=["date"])
    rows = []
    for m, index, buffer in [("SPX", "VIX9D", 1.), ("HSCEI", "VXFXI", 2.), ("VIX", "VVIX", 5.)]:
        q = marks.loc[marks.iv_index.eq(index)].set_index("date").reindex(e.date)
        iv = q.iv.to_numpy()
        ready = pd.to_datetime(q.available_utc, utc=True).array <= e.close_utc.array
        for j, h in enumerate(VOL_H):
            rv = y.data[events, VOL + j]
            valid = e.market.eq(m).to_numpy() & np.isfinite(rv) & np.isfinite(iv)
            for era, period in enumerate(PERIODS):
                same_period = valid if not era else valid & (e.era.to_numpy() == era-1)
                for label in ("both", "up", "down"):
                    use = same_period if label == "both" else same_period & (e.sign.to_numpy() == (1 if label == "up" else -1))
                    if not use.any():
                        continue
                    gap = rv[use] - iv[use]
                    rows.append(dict(market=m, index=index, entry=y.entry, period=period, side=label,
                                     n=len(gap), h=h, known_at_close=int(ready[use].sum()),
                                     iv_gap=gap.mean(), median_gap=np.median(gap),
                                     cost=buffer, net_long=gap.mean()-buffer, net_short=-gap.mean()-buffer,
                                     long_share=(gap > buffer).mean(), short_share=(gap < -buffer).mean()))
    return pd.DataFrame(rows)
