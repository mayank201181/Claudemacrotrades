"""Offline arithmetic, chronology, path, option and full sweep checks. --cache also checks originals."""
from __future__ import annotations

import argparse
from hashlib import sha256
from math import erf, log, sqrt

import numpy as np
import pandas as pd
from scipy.stats import t as student

from kgrid import COST, HORIZONS, OUT, PRIMARY, ROOT, states, sweep


def close(left, right):
    np.testing.assert_allclose(left, right, rtol=1e-9, atol=2e-9, equal_nan=True)


def read(name, *dates):
    return pd.read_csv(OUT / name, parse_dates=list(dates) if dates else False)


def synthetic():
    dates = pd.bdate_range("2020-01-02", periods=223)
    price = pd.Series(100., index=dates)
    flow = pd.Series([-1., 0., -1., np.nan] + [-2.] * 8 + [-1.] * 2, index=dates[-14:])
    x = states(price, flow)
    assert x.age.iloc[-14:].tolist() == [1, 0, 1, 0] + list(range(1, 11))
    assert x.weak.iat[-1] and x.slowing.iat[-1] and not x.slowing.iat[-3]
    price.iloc[-1] = 150.
    assert states(price, flow).weak.iat[-1]  # the signal-day mark cannot veto a prior trend
    flow.iloc[-2:] = -2
    assert not states(price, flow).slowing.iat[-1]  # equality is not slowing


def held(row, d):
    """Pairwise Bartlett arithmetic, independently checking every non-grid payoff."""
    main = d.sort_values("date")
    n = (3 * len(main) + 9) // 10
    x = main.tail(n)
    assert row.n_all == len(d) and row.n == n and row.hits == x.net.gt(0).sum()
    close([row.mean_all, row["mean"], row["median"]], [main.net.mean(), x.net.mean(), x.net.median()])
    if n > 1 and x.net.max() > x.net.min():
        residuals = x.net.to_numpy() - x.net.mean()
        days = list(pd.to_datetime(x.entry))
        variance = sum(a * b * max(0., 1 - abs((days[i]-days[j]).days) / (1 + row.lag_days))
                       for i, a in enumerate(residuals) for j, b in enumerate(residuals))
        se = sqrt(variance / (n * (n-1)))
        close([se, x.net.mean()/se, student.sf(x.net.mean()/se, n-1)], [row.se, row.t, row.p])


def check_sweep(variants):
    q = read("sweep_inputs.csv.gz", "date", "entry", "pre", *[f"exit{h}" for h in HORIZONS])
    assert q[["date", "delay"]].duplicated().sum() == 0
    assert (q.pre < q.date).all()
    assert q.slowing.equals(q.last2.lt(q.prev2))
    grid = sweep(q).set_index("variant")
    assert len(grid) == 8800 and (variants.instrument == "cash").sum() == len(grid)
    expected = variants.loc[grid.index]
    for c in ("n", "hits", "mean", "median", "n_all", "mean_all", "n_train", "mean_train",
              "disjoint", "excluded", "se", "t", "p", "p_for_bh"):
        close(grid[c], expected[c])
    assert variants.query("primary").index.tolist() == [PRIMARY]
    neighbors = variants[variants.neighbor]
    assert len(neighbors) == 161 and neighbors.n.ge(3).all() and neighbors["mean"].gt(0).all()
    histories = read("neighborhood.csv.gz").query("not primary")
    assert set(histories.variant) == set(neighbors.index)
    assert histories.origins.nunique() == 9
    assert len(histories[["entry_marks", "exit_marks"]].drop_duplicates()) == 48
    assert histories.mean_drop_best.gt(0).all()
    assert variants.direction.eq(1).all() and variants.unit.eq("%").all()
    close(variants.p_for_bh, variants.p.where(variants.n.ge(3) & variants.p.notna(), 1.))


def check_cash(variants):
    e = read("events.csv.gz", "date", "entry", "exit", "pre", "back_date", "low")
    a = read("paths.csv.gz", "date", "mark")
    assert not a.duplicated(["date", "delay", "session"]).any()
    for name, g in e.groupby("variant"):
        main = g[g.era.eq("main")]
        held(variants.loc[name], main)
        assert g.weak.all() and g.age.eq(10).all() and (g.pre < g.date).all()
        assert g.slowing.equals(g.last2.lt(g.prev2))
        assert (g.prior <= g.avg50).all() and (g.prior <= g.avg200).all()
        if name.endswith("_slowing"):
            assert g.slowing.all()
        close(g.net, 100 * (g.exit_level / g.entry_level - 1) - COST)
        for r in g.itertuples():
            d = int(r.entry > r.date)
            x = a[a.date.eq(r.date) & a.delay.eq(d)].sort_values("session")
            assert x.session.tolist() == list(range(61))
            assert x.mark.iat[0] == r.entry and x.mark.iat[-1] == r.exit
            v = x.gross_pct.to_numpy()
            dd = (100+v) / np.maximum.accumulate(100+v) * 100 - 100
            close(v[[0, -1]], [0, r.gross])
            close([v.min(), dd.min(), v[1:].min()], [r.mae_pct, r.max_drawdown_pct, r.worst_from_entry_pct])
            close(dd, x.drawdown_pct)
            assert x.mark.iloc[v.argmin()] == r.low
            hits = np.flatnonzero(v[v.argmin():] >= 0.)
            assert r.back_by_60 == bool(len(hits))
            if len(hits):
                assert hits[0] == r.low_to_entry
                assert x.mark.iloc[int(r.back_day)] == r.back_date
            assert r.intraday_mae_pct <= r.mae_pct + 1e-9
    s = read("primary.csv").set_index("sample")
    assert list(s.index) == ["is", "holdout", "main", "pre"]
    assert s.n.to_dict() == {"is": 14, "holdout": 6, "main": 20, "pre": 2}
    assert s.hits.to_dict() == {"is": 11, "holdout": 6, "main": 17, "pre": 0}
    for label in s.index:
        g = e[e.variant.eq(PRIMARY) & (e.era.eq("main") if label == "main" else e["sample"].eq(label))]
        row = s.loc[label]
        close([g.net.mean(), g.net.median()], [row["mean"], row["median"]])
        for kind in ("matched", "shuffle"):
            assert row[kind + "_draws"] == 1000
            close(row[kind + "_p"], (1001-row[kind + "_below"])/1001)
    close(s.loc["holdout", ["mean", "median", "t"]].astype(float), [15.7560461614, 9.90962708968, 3.2922947182])
    worst = e[e.variant.eq(PRIMARY)].nsmallest(1, "mae_pct").iloc[0]
    assert worst.slowing and worst.low_to_entry == 134 and worst.date == pd.Timestamp("2008-09-01")
    return set(e.variant)


def check_spreads(variants):
    a = read("option_events.csv.gz", "date", "entry", "exit", "vol_day")
    for key, frame in a.groupby("variant"):
        ok = frame[frame.reason.eq("ok")]
        held(variants.loc[key], ok[ok.era.eq("main")])
        assert frame["sample"].eq("open").sum() == 1
        assert variants.at[key, "excluded"] == (frame.reason.ne("ok") & frame.era.eq("main")).sum()
        assert (ok.exit > ok.entry).all() and (ok.entry >= ok.date).all()
        close(ok.risk, ok.premium + .10)
        payoff = 100 / ok.spot * ((ok.terminal-ok.lower).clip(lower=0) - (ok.terminal-ok.upper).clip(lower=0))
        close(payoff, ok.payoff)
        close(ok.net, payoff-ok.risk)
        close(ok.net/ok.risk, ok.realized_R)
        assert (ok.realized_R.ge(-1) & ok.realized_R.le(ok.max_R+1e-10)).all()
        if "_front_" in key:
            assert (ok.long_volume.gt(0) & ok.short_volume.gt(0)).all()
            assert (ok.lowest.le(ok.spot) & ok.highest.ge(ok.spot*1.10)).all()
            assert (ok.ym < ok.next_contract).all()
            close(ok.premium, 100*(ok.long_close-ok.short_close)/ok.spot)
            assert (ok.exit.dt.strftime("%Y%m").astype(int) == ok.ym).all()
            continue
        assert (ok.vol_day < ok.entry).all() and ok.sessions.eq(60).all()
        for r in ok.itertuples():
            scale = r.vol / 100 * sqrt(60/252)
            def call(k):
                z = -log(k)/scale + scale/2
                return 50 * (1+erf(z / sqrt(2)) - k * (1+erf((z-scale)/sqrt(2))))
            close(r.premium, call(1) - call(1.10))
            if r.source == "RV20x1.20":
                close(r.vol, 1.2*r.rv20)
    marks = read("option_marks.csv", "date", "vol_day")
    assert marks.vol_day.lt(marks.date).all()
    assert marks.vk_prior252_lower.between(0, 252).all()
    close(marks.risk, marks.debit + .10)
    close(marks.max_R, marks.max_gain/marks.risk)
    for delay in (0, 1):
        ref = a.loc[a.variant.eq(f"i04_model_d{delay}") & a.era.eq("main") & a.reason.eq("ok"), "risk"]
        assert marks[f"main_n_d{delay}"].eq(len(ref)).all()
        assert [int(ref.lt(x).sum()) for x in marks.risk] == marks[f"lower_debits_d{delay}"].tolist()
    return set(a.variant)


def check_transfers(variants):
    coverage = read("transfer_summary.csv.gz").set_index("variant", verify_integrity=True)
    dates = read("transfer_events.csv.gz", "date", "entry", "exit")
    for key, row in coverage.iterrows():
        e = dates[dates.variant.eq(key)]
        completed = e[e.exit.notna()]
        assert len(e) == row.eligible and len(completed) == row.completed
        if variants.loc[key, "fast"]:
            assert e.weak.all()
        assert e.age.eq(10).all() and e.sale10.gt(0).all()
        held(variants.loc[key], completed)
        close(completed.net, (completed.exit_level / completed.entry_level - 1) * 100 - COST)
    assert coverage.at["i04_twse_d0", "completed"] == 16
    assert coverage.at["i04_nsdl_full_d0", "completed"] == 21
    assert coverage.at["i04_set_wire_d0", "eligible"] == 0
    assert coverage.at["i04_idx_cash_d0", "eligible"] == 1
    assert coverage.at["i04_idx_cash_d0", "completed"] == 0
    tw = read("twse_checks.csv.gz")
    assert tw.sign_agrees.dropna().all() and tw.same_prices.sum() > 500
    return set(coverage.index)


def check_originals():
    from acquire import acquire
    from panels import START, korea, table
    acquire(offline=True)
    s, bars = korea()
    e = read("events.csv.gz", "date", "entry", "exit", "low", "back_date")
    weak = s.price.le(s.price.rolling(50).mean()) & s.price.le(s.price.rolling(200).mean())
    for delay, variant in enumerate((PRIMARY, "i04_d10_h60")):
        g = e[e.variant.eq(variant)].sort_values("date")
        mask = s.flow.lt(0).rolling(10).sum().eq(10) & s.flow.shift(10).ge(0)
        dates = s.index[mask & weak.shift(1).eq(True) & s.price.shift(-60-delay).notna()]
        assert dates.equals(pd.DatetimeIndex(g.date))
        for event in g.itertuples():
            i = s.index.get_loc(event.date)
            assert s.index[i+delay] == event.entry and s.index[i+delay+60] == event.exit
            x = s.flow.iloc[i-9:i+1]
            close(-x.sum()/1e4, event.sale_tn)
            assert event.slowing == bool(abs(x.iloc[-2:].sum()) < abs(x.iloc[-4:-2].sum()))
            low = bars.low.loc[event.entry:event.exit].iloc[1:].min()
            close(min(0., 100*(low/event.entry_level-1)), event.intraday_mae_pct)
            recovery = s.price.loc[event.low:]
            first = recovery.index[recovery.ge(event.entry_level)][0]
            assert event.back_date == first and event.low_to_entry == recovery.index.get_loc(first)
    assert s.flow.loc[START:"2026-12-18"].count() == 5419
    vk = table("vkospi_18.csv").vkospi
    for m in read("option_marks.csv", "date", "vol_day").itertuples():
        prior = s.price.loc[:m.date].iloc[-22:-1]
        assert prior.index[-1] == m.vol_day and s.price.at[m.date] == m.spot
        close(vk.at[m.vol_day], m.vkospi)
        close(np.std(np.diff(np.log(prior)), ddof=1)*sqrt(252)*100, m.rv20)
        past = vk.loc[:m.vol_day].iloc[-253:-1]
        assert len(past) == 252 and past.lt(m.vkospi).sum() == m.vk_prior252_lower
        close(np.median(past), m.vk_prior252_median)
    first = read("publication.csv", "date")
    assert first.same_sign.all() and first.change_krw_bn.ne(0).all()
    close(first.later_krw_bn - first.first_krw_bn, first.change_krw_bn)
    assert first.date.is_unique and len(first) == 11
    close(s.loc[first.date].flow / 10, first.later_krw_bn)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", action="store_true")
    args = parser.parse_args()
    assert __debug__
    assert sha256((OUT / "freeze.md").read_bytes()).hexdigest() == (
        "76aeec9a7edee1fc7e6d4f1831a33a52d222332298ce0444dee5ea10ce44082d")
    synthetic()
    v = read("variants.csv.gz").set_index("variant", verify_integrity=True)
    check_sweep(v)
    assert check_cash(v).issubset(v.index)
    extra = check_spreads(v) | check_transfers(v)
    assert set(v.index[v.instrument.ne("cash")]) == extra
    for chart in ("korea_grid", "korea_path"):
        assert (ROOT / "charts" / (chart + ".png")).read_bytes().startswith(b"\x89PNG\r\n")
    if args.cache:
        check_originals()
    print(f"Korea checked {len(v):,} variants. Cache audit {args.cache}.")


if __name__ == "__main__":
    main()
