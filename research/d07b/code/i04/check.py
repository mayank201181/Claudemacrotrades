"""Independent checks on the published Korean study. Add --cache to recompute each path."""
from __future__ import annotations

import argparse
import hashlib
import re
from zipfile import ZipFile

import numpy as np
import pandas as pd

from acquire import CACHE, OUT, fetch, frozen

DATES = ("date", "entry", "exit", "start", "pre", "before", "peak", "trough", "worst_mark")


def close(x, y):
    np.testing.assert_allclose(x, y, atol=5e-8, rtol=5e-10)


def check_rows(events):
    summary = pd.read_csv(OUT / "summary.csv").set_index(["variant", "sample"], verify_integrity=True)
    risks = pd.read_csv(OUT / "path_risk.csv").set_index(["variant", "sample"], verify_integrity=True)
    variants = {f"i04_{clock}{age}_h{h}" for clock in "kdf" for age in (10, 11) for h in (20, 60)}
    assert set(events.variant) == variants and len(summary) == 48 and len(risks) == 36
    for key, d in events.groupby("variant"):
        sign, cost = (-1, .105) if "_f" in key else (1, .02)
        assert (d.direction == sign).all() and d.cost.eq(cost).all()
        assert d.date.is_monotonic_increasing and d.date.is_unique
        assert d["sample"].tolist() == ["is"] * (7 * len(d) // 10) + ["holdout"] * ((3 * len(d) + 9) // 10)
        assert (d.pre < d.date).all() and (d.before < d.date).all() and (d.date <= d.entry).all()
        assert ((d.entry <= d.peak) & (d.peak <= d.trough) & (d.trough <= d.exit)).all()
        assert (d.max_drawdown_pct <= d.worst_from_entry_pct + 1e-9).all()
        assert (d.k_ma50 + d.k_ma200).eq(0).all()
        close(100 * (d.exit_level / d.entry_level - 1), d.gross)
        close(sign * d.gross - cost, d.net)
        for sample, g in (("main", d), *d.groupby("sample")):
            s, risk = summary.loc[(key, sample)], risks.loc[(key, sample)]
            assert s.n == risk.n == len(g) and s.hits == (g.net > 0).sum()
            close([g.net.mean(), g.net.median(), 100 * (g.net > 0).mean()], [s["mean"], s["median"], s.hit_pct])
            close([g.max_drawdown_pct.median(), g.max_drawdown_pct.min()],
                  [risk.median_mdd_pct, risk.worst_mdd_pct])
            assert s.matched_draws == s.shuffle_draws == 1000
            # Independent pairwise Bartlett calculation on calendar gaps.
            z = g.net - g.net.mean()
            v = sum(z ** 2)
            for i, a in enumerate(g.itertuples()):
                for b in list(g.itertuples())[i+1:]:
                    v += 2 * z[a.Index] * z[b.Index] * max(0, 1 - (b.entry-a.entry).days/(1+s.lag_days))
            close(np.sqrt(v/(len(g)*(len(g)-1))), s.se)
            close(g.net.mean()/s.se, s.t)
    missing = events[events.variant.eq("i04_k10_h60")].date[lambda x: ~x.isin(
        events.loc[events.variant.eq("i04_f10_h60"), "date"])]
    assert missing.tolist() == [pd.Timestamp("2008-09-01")]
    assert events.loc[events.variant.eq("i04_k10_h60")].nsmallest(1, "net").date.iloc[0] == missing.iloc[0]


def raw_check(events):
    """Construct dates, states and paths without importing D07's calculation modules."""
    from positioning import current_tape
    fetch(offline=True)
    current_tape(CACHE, OUT, offline=True)
    work = CACHE.parents[1]
    receipts = pd.read_csv("code/market_sources.csv").set_index("file")
    for f in ("kospi_long.csv", "h10.zip", "KOSPI.json", "USDKRW.json"):
        assert hashlib.sha256((work / "cache" / f).read_bytes()).hexdigest() == receipts.at[f, "sha256"]
    k = pd.read_csv(work / "cache/kospi_long.csv", index_col="date", parse_dates=["date"]).kospi.sort_index()
    flow = pd.read_csv(CACHE / "kr_investors_krx.csv", parse_dates=["date"]).query(
        "market == 'kospi'").set_index("date").foreign
    assert flow.index.equals(k.loc[flow.index[0]:flow.index[-1]].index)
    k = k.loc[:flow.index[-1]]
    with ZipFile(work / "cache/h10.zip") as bundle:
        source = bundle.read("H10_data.xml").decode().split('SERIES_NAME="RXI_N.B.KO"', 1)[1].split("</kf:Series>", 1)[0]
    fixes = pd.Series({pd.Timestamp(date): float(rate) for rate, date in
                       re.findall(r'OBS_VALUE="([\d.]+)" TIME_PERIOD="([\d-]+)"', source)}).sort_index().loc[:k.index[-1]]
    weak = (k.le(k.rolling(50).mean()) & k.le(k.rolling(200).mean())).shift().loc[flow.index]
    coverage = pd.read_csv(OUT / "coverage.csv").set_index("variant")
    cells = pd.read_csv(OUT / "cells.csv")
    for key, d in events.groupby("variant"):
        clock, age, h = re.fullmatch(r"i04_([kfd])(\d+)_h(\d+)", key).groups()
        age, h = int(age), int(h)
        price = fixes if clock == "f" else k
        q = price.shift(-int(clock == "d"))
        valid = q.shift(-h).reindex(flow.index).notna() & q.reindex(flow.index).notna()
        streak = flow.lt(0).rolling(age).sum().eq(age) & flow.shift(age).ge(0)
        pool = flow.index[weak & valid & flow.lt(0).rolling(10).sum().ne(10)]
        assert len(pool) == coverage.at[key, "controls"]
        assert flow.index[weak & valid & streak].equals(pd.DatetimeIndex(d.date))
        first = d.loc[d["sample"].eq("holdout"), "date"].min()
        year = pd.Timestamp(first.year, 1, 1)
        boundary = first if d.loc[d["sample"].eq("is"), "date"].max() >= year else year
        for cell in cells[cells.variant.eq(key)].itertuples():
            targets = pool
            if cell.sample == "is":
                targets = pool[pool < boundary]
            elif cell.sample == "holdout":
                targets = pool[pool >= boundary]
            if cell.null == "matched":
                targets = targets[(targets.month == cell.month) & (targets.weekday == cell.weekday)]
            assert len(targets) == cell.non_events
        for r in d.itertuples():
            ix = k.index.get_loc(r.date)
            assert k.index[ix - age + 1] == r.start and k.index[ix - 1] == r.before
            close(-flow.loc[r.start:r.date].sum()/1e4, r.sale_tn)
            marks = price.loc[price.index < r.date]
            assert marks.index[-1] == r.pre
            close([100 * (marks.iloc[-1] / marks.iloc[-6] - 1),
                   float(marks.iloc[-1] > marks.tail(50).mean()), float(marks.iloc[-1] > marks.tail(200).mean())],
                  [r.w, r.ma50, r.ma200])
            start = price.index.get_loc(r.date) + int(clock == "d")
            x = price.iloc[start:start+h+1]
            assert x.index[0] == r.entry and x.index[-1] == r.exit
            wealth = 1 + r.direction * (x / x.iloc[0] - 1)
            dd = min(wealth.iloc[i] / wealth.iloc[:i+1].max() - 1 for i in range(len(x)))
            close([x.iloc[0], x.iloc[-1], 100 * dd, 100 * (wealth.iloc[1:].min()-1)],
                  [r.entry_level, r.exit_level, r.max_drawdown_pct, r.worst_from_entry_pct])
    tv = pd.read_csv(CACHE / "trading_value.csv", index_col="date", parse_dates=["date"]).kospi
    for s in pd.read_csv(OUT / "state.csv").itertuples():
        volume = tv.loc[s.start:s.date].sum() / 1e6
        close([k.loc[s.date], k.loc[s.start:s.date].min(), volume, -flow.loc[s.start:s.date].sum()/1e4,
               s.sale_tn / volume * 100], [s.kospi, s.streak_low, s.turnover_tn, s.sale_tn, s.share_pct])
        prior = events[events.variant.eq(f"i04_k{s.sale}_h60")]
        close([len(prior), prior.sale_tn.max(), prior.share_pct.count(), prior.share_pct.median(),
               (prior.share_pct >= s.share_pct).sum()],
              [s.prior_weak_n, s.prior_weak_sale_max_tn, s.prior_weak_turnover_n,
               s.prior_weak_share_median_pct, s.prior_weak_share_at_least_current])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", action="store_true", help="Check the actual D07b input files offline")
    args = parser.parse_args()
    frozen()
    events = pd.read_csv(OUT / "events.csv", parse_dates=list(DATES))
    check_rows(events)
    if args.cache:
        raw_check(events)
    print(f"Korea passed: {events.variant.nunique()} variants, {len(events)} event rows, raw replay={args.cache}")
