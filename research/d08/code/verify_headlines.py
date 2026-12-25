"""Independent arithmetic checks for D08, using only the committed ledgers.

These reconcile descriptive numbers, units and clocks. They do not assess performance.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

CODE = Path("code")


def data(name):
    return pd.read_csv(CODE / (name + ".csv"), low_memory=False)


def same(a, b, tol=1e-6):
    np.testing.assert_allclose(a, b, rtol=0, atol=tol, equal_nan=False)


def pce():
    snap = data('t01_snapshot').iloc[0]
    live = data('t17_live').iloc[0]
    legs = data('t01_legs')
    base = legs[~legs.asset.isin(['USDMXN', 'USDBRL', 'USDZAR'])]
    assert len(base) == 7 and snap.g10_n == 157
    same(base.usd_bn.sum(), snap.g10_bn)
    same(base.loc[base.asset.eq('EURUSD'), 'usd_bn'].sum() / snap.g10_bn, .59, .005)
    same([snap.g10_rank, snap.ice_rank], [95.9, 67.2], .05)
    same([live.priced_bp, live.binary_pct], [snap.next_step_bp, snap.hike_pct])
    same(31 / 27 * live.feb_minus_jan_rate_bp, live.priced_bp)
    assert snap.consensus_mm == '0.2%' and snap.scheduled_utc == '2026-12-23T13:30:00+00:00'
    p = data('t01_events').query("asset == 'EURUSD'").set_index('event')
    z = p[p.surprise < 0]
    minute = data('t01_minutes').set_index('event').sort_index()
    assert len(p) == 177 and len(z) == 47 and len(minute) == len(z)
    same(z.sort_index().D0, minute.D0)
    assert not (z.g10_rank.gt(90) & z.hike_pct.gt(70)).any()
    for crowd, n, higher, med, late in [(True, 5, 3, .53, .06), (False, 42, 26, .08, -.01)]:
        g = minute[minute.g10_rank.gt(90) == crowd]
        assert len(g) == n and (g.D0 > 0).sum() == higher
        same([g.D0.median(), g.after30.median()], [med, late], .005)
    assert minute.query("g10_rank > 90").timing.eq("retrospective").sum() == 4


def equity_futures():
    reports = data("t02_reports").sort_values("position")
    current = reports.iloc[-1]
    assert current.position == "2026-12-16" and current.previous == "2026-12-08"
    assert current.disclosed == "2026-12-18" and current.es_net == -176284
    same((current.es_net - current.mean_net) / current.sd_net, current.z3)
    same([current.z3, current.spx_move, current.oi_move], [2.25, -3.90, 22.81], .005)
    assert current.chg_oi == 491896 and current.chg_spread == 378665
    assert current.chg_lf_long - current.chg_lf_short == current.chg_es_net
    assert current.chg_lf_long == 62974 and current.chg_lf_short == 10380
    cash = data("market_coverage").set_index("asset").at["SPX", "last"]
    same((cash / current.spx - 1) * 100, 5.38, .005)
    same((current.SPX_R / current.spx - 1) * 100, 4.69, .005)
    same(current.chg_spread / current.chg_oi, .77, .005)
    hist = reports[~reports.live]
    assert len(hist) == 32 and hist.z3.gt(2).all()
    g = hist[(hist.spx_move < 0) & (hist.oi_move > 0)]
    assert len(g) == 16 and g.SPX_R_20.gt(0).sum() == 12
    same(g.SPX_R_20.median(), 2.13, .005)
    for higher, n, up, med in [(True, 14, 6, -.71), (False, 18, 15, 2.40)]:
        y = hist[hist.SPX_R_y5.gt(0) == higher]
        assert len(y) == n and y.SPX_R_20.gt(0).sum() == up
        same(y.SPX_R_20.median(), med, .005)


def rupiah():
    x = data("t12_events")
    local = x[x["sample"] == "16:00 Jakarta"].sort_values("event")
    assert len(local) == local.event.nunique() == 35 and local.D.gt(local.record_before).all()
    assert local.D.is_monotonic_increasing and local.D.is_unique
    assert local.event.iat[-1] == "2026-12-17" and local.start2.iat[-1] == "2026-12-21"
    same([local.D.iat[-1], local.level2.iat[-1]], [18425, 18393])
    assert np.array_equal(pd.to_datetime(local.month_start),
                          pd.to_datetime(local.event) - pd.DateOffset(months=1))
    for group, n, up, med in [("Yes", 6, 3, .12), ("No", 20, 17, 1.52)]:
        a = local[local.hike == group].dropna(subset=["+20"])
        assert len(a) == n and a["+20"].gt(0).sum() == up
        same((a.price20 / a.D - 1) * 100, a["+20"])
        same(a["+20"].median(), med, .005)
    x = local[local.hike == "Yes"].dropna(subset=["+60"])
    assert len(x) == 5 and x.last_hike.eq("2026-05-20").all()
    assert x["+60"].lt(0).all() and x.next_hikes60.eq(2).all()
    reports = data("t12_reports").query("rule == 'BI active'")
    assert reports.date.nunique() == 7 and reports.jakarta_record.sum() == 3
    assert reports[~reports.status.str.contains("quarantined")].date.nunique() == 5


def won():
    d = data("t03_events")
    ny = d[(d.clock == "NY17") & (d.asset == "KOSPI")]
    assert len(ny) == 39 and (ny.fx_move_pct <= -.5).all()
    assert (ny.foreign_5_tn <= ny.cutoff_tn).all()
    a = ny[ny.w > 0]
    assert len(a) == 14 and a.Late20.gt(0).sum() == 10
    same(a.Late20.median(), 4.53, .005)
    control = data("t03_comparisons")
    b = control[(control.clock == "NY17") & (control.screen == "KRX 1260")
                & (control.subset == "Outside decile, up week")].iloc[0]
    assert (b.n, b.k_Late20_up) == (36, 28)
    same(b.k_Late20, 8.74, .005)
    live = data("t03_live").sort_values("date")
    same(live.net_tn.tail(5).sum(), -4.855134)
    same((live.NY17.iat[-1] / live.NY17.iat[-2]-1) * 100, -.75, .005)
    rank = data("t03_ranks").query("date == '2026-12-21'").set_index("screen")
    same(rank.loc[["KRX 1260", "KRX 756", "KRX 252"], "pctile"], [9.0, 14.9, 41.7], .05)
    same(rank.at["KRX 1260", "next_day_max_net_tn"], -2.05, .005)


def chips():
    s = data("t04_events").query("asset == 'SOX'")
    laws = s[s.group == "Statute"]
    assert len(laws) == 2 and laws["+20"].gt(0).all() and laws["+60"].lt(0).all()
    b = s[s.group == "Rule"].dropna(subset=["SOX_vs_SPX_60"])
    for trend, n, lag, med in [(0, 5, 5, -8.21), (1, 10, 1, 6.92)]:
        y = b.loc[b.ma200 == trend, "SOX_vs_SPX_60"]
        assert len(y) == n and (y < 0).sum() == lag
        same(y.median(), med, .005)


def brent():
    x = data("t05_paths").sort_values("event")
    assert x.event.is_unique and x.spread0.gt(2).all()
    assert x.pre.lt(x.event).all()
    assert x.iloc[-1].pair == "2027-02/2027-03"
    same(x.iloc[-1].spread0, 2.02)
    for horizon, n in [(5, 279), (20, 267)]:
        h = str(horizon)
        a = x.dropna(subset=["exit" + h])
        assert len(a) == n
        for month in ["1_", "2_"]:
            suffix = month + h
            same(a["quoted" + suffix] + a["roll" + suffix], a["pnl" + suffix])
        assert (a["floor" + h] <= .5 * a.spread0 + 1e-10).equals(a["half" + h].eq(1))
    assert (x.half20.sum(), x.same_half20.sum()) == (133, 43)
    qualify = x[(x.week1 > 0) & (x.month_spread < 0)]
    unique = qualify.drop_duplicates("run")
    assert unique.event.iat[-1] == "2026-12-21"
    for a, n, down, med in [(qualify, 34, 29, -11.69), (unique, 9, 6, -2.89)]:
        y = a.fixed2_20.dropna()
        assert (len(y), (y < 0).sum()) == (n, down)
        same(y.median(), med, .005)


def predictions():
    d = data("t06_daily")
    assert d.event.nunique() == 503 and d.event.duplicated().sum() == 216
    assert (d.prev2 < d.pre).all() and (d.pre < d.event).all() and (d.event < d.end1).all()
    assert not d.duplicated(["event", "theme"]).any() and d.event.le("2026-09-23").all()
    for key, n, corrs, against, catch in [
        ("Ceasefire", 364, [-.037, -.237, .016], 57, 30), ("Strike", 355, [-.057, .292, .002], 19, 10)
    ]:
        z = d[d.theme == key]
        assert len(z) == n
        same([z.pp.corr(z[col]) for col in ["prev", "D0", "next"]], corrs, .0005)
        expected = np.sign(z.pp) * (-1 if key == "Ceasefire" else 1)
        select = (z.pp.abs() >= 5) & (expected * z.D0 < 0)
        assert select.sum() == against and (select & (expected * z.next > 0)).sum() == catch
    a = d[(d.theme == "Ceasefire") & (d.pp >= 5) & (d.D0 < 0)]
    gap = (pd.to_datetime(a.event) - pd.to_datetime(a.pre)).dt.days
    assert len(a) == 39 and (gap == 1).sum() == 28 and (gap == 3).sum() == 11
    assert a.loc[gap == 1, "next"].gt(0).sum() == 23 and a.loc[gap == 3, "next"].gt(0).sum() == 3


def thailand():
    d = data("t07_events")
    th = d[d.asset == "TH2Y"]
    fx = d[d.asset == "USDTHB"]
    assert (len(fx), len(th)) == (125, 86)
    assert fx.poll_type.eq("Panel").sum() == 5 and th.poll_type.eq("Panel").sum() == 0
    y = th[th.gap_bp.lt(0)]
    assert len(y) == 7 and y.gap_bp.eq(-25).all()
    assert y.title_gap_bp.eq(-25).sum() == 3 and y.event.max().startswith("2020")
    same(y["+5"] - y.D0, y.after_D0)
    same(y["+5"] - y["+1"], y.after_D1)
    assert y.after_D0.lt(0).all() and y.after_D1.lt(0).sum() == 5
    same([y.after_D0.median(), y.after_D1.median()], [-6.7, -1])
    assert (y.pre < y.event).all() and (y.day0 < y.day1).all() and (y.day1 < y.end5).all()


def tokyo():
    a = data('t08_minutes')
    assert len(a) == a.event.nunique() == 239 and a.hike28.sum() == 6
    q = a[a.timing.eq("pre_release") & a.surprise.ne(0)]
    assert len(q) == 25 and q.hike28.sum() == 2
    assert not q.event.str.endswith('12-25').any()
    assert ((a.surprise > 0) & a.hike28).sum() == 1
    for start, end, followed in [("0", "1", 23), ("1", "5", 11), ("1", "30", 18)]:
        moves = q["price_" + end] / q["price_" + start] - 1
        assert ((moves * q.surprise) < 0).sum() == followed
    x = data("t08_events").query("asset == 'USDJPY'")
    x = x[x["sample"].str.endswith("all prints")]
    assert len(x) == 239 and x.D0.isna().equals(x.event.str.endswith("12-25"))
    assert x.D0.isna().sum() == 3


def bunds():
    q = data("t09_events")
    d = q[q["sample"].str.endswith("Reported records")].sort_values("event")
    s = d[d.asset == "EUR10YMinusBund"]
    b = d[d.asset == "Bund10Y"]
    assert list(s.event) == list(b.event) == ["2022-12-14", "2025-12-18"]
    same(b.from_D2_to_20, [-2.70, -2.11], .005)
    same(s.from_D2_to_20, [-8.7, -3.59], .005)
    assert s.from_D2_to_5.gt(0).all()
    same(s.from_D2_to_20 - s.from_D2_to_5, [-11.8, -5.4], .005)
    control = q[q.asset.eq("EUR10YMinusBund") & ~q.event.isin(s.event)]
    assert len(control) == 5 and control["D+20 bp"].lt(0).sum() == 4
    assert control.from_D2_to_20.lt(0).all()


def holiday():
    x = data("t14_events")
    dec = x[x["sample"].str.endswith("holiday")]
    opening = x[x["sample"].str.endswith("January")]
    assert len(dec) == len(opening) == 156
    for a, matched, below in [("ES", 26, 24), ("EURUSD", 16, 14), ("USDJPY", 11, 7),
                              ("AUDUSD", 21, 18), ("Gold", 18, 14), ("Brent", 19, 16)]:
        d = dec[dec.asset == a]
        j = opening[opening.asset == a]
        assert len(d) == len(j) == d.dec_year.nunique() == 26
        assert d.implied.count() == matched and (d.RV < d.implied).sum() == below
        assert d.exit.tolist() == j.pre.tolist()
        same(j["Abs close %"], j["Close %"].abs())
    high = dec[(dec.asset == "ES") & dec.rv.gt(1)]
    assert len(high) == 9 and high.RV.lt(high.implied).sum() == 8
    same(np.sqrt(np.mean(high.RV ** 2)), 21.89, .005)
    es = dec[dec.asset == "ES"].dropna(subset=["short_iv"])
    assert len(es) == 15 and (es.short_rv < es.short_iv).sum() == 14
    same([np.sqrt((es[f] ** 2).mean()) for f in ["short_rv", "short_iv"]], [15.04, 15.90], .005)
    v = es.short_rv ** 2
    same(v.loc[es.dec_year.eq(2018)].sum() / v.sum(), .69, .005)
    moves = opening[opening.asset == "ES"]
    same([moves[f].abs().quantile(.90) for f in ["Open %", "Close %"]], [.68, 2.32], .005)


def india():
    x = data("t11_events").query("asset == 'INR1Y OIS'")
    assert x.event.is_unique and x.prior_crore.gt(200000).all() and x.gross_crore.gt(0).all()
    assert not x.recent_hike.any() and x.cut_date.nunique() == 2
    assert (x.pre < x.event).all() and (x.event < x.exit5).all() and (x.exit5 < x.exit20).all()
    same((x.mark20 - x.level) * 100, x['D+20'])
    for a, n, med in [(x, 39, -11), (x[x.cut_date.notna()], 20, -15), (x[x.cut_date.isna()], 19, 1)]:
        assert len(a) == n
        same(a["D+20"].median(), med)


def korea():
    x = data('t13_ratios')
    current = x[x.reference_month == "2026-12"].iloc[0]
    prior = x[(x.reference_month < "2026-12") & x.reference_month.str.endswith("-12")]
    assert len(prior) == 10 and pd.isna(current.quote) and pd.isna(current.actual)
    same(prior.daily_ratio.median(), current.ratio_fit)
    same([current.flash_yoy, current.estimate_bn, current.estimate], [83.5, 129.1, 85.6], .05)
    same(prior.if_current_dec.median(), current.estimate)
    recent = x[x.reference_month.str.startswith("2026") & x.type.eq("pre-release")]
    assert len(recent) == 10 and (recent.quote < recent.actual).all()
    same([(recent[c] - recent.actual).abs().mean() for c in ["estimate", "quote"]], [6.11, 5.81], .005)


def january_stocks():
    x = data("t15_events")
    assert len(x) == 7 * 27 and x.year.min() == 2000 and x.year.max() == 2026
    assert x.groupby(["asset", "tercile"]).size().eq(9).all()
    assert x.tercile.ne(x.interim_group).sum() == 72
    for _, a in x.groupby("asset"):
        order = a.sort_values("dec_pct").tercile.tolist()
        assert order == ["Low"] * 9 + ["Mid"] * 9 + ["High"] * 9
    for group, n, med in [("Low", 36, .71), ("High", 44, 1.57)]:
        y = x[x.tercile.eq(group)]
        assert len(y) == 63 and (y.J5 > 0).sum() == n
        same(y.J5.median(), med, .005)
    nikkei = x[x.asset.eq("Nikkei")]
    for above, n, med in [(1, 19, 1.31), (0, 8, -1.62)]:
        y = nikkei[nikkei.ma50.eq(above)]
        assert len(y) == n
        same(y.J5.median(), med, .005)
    b = data("t15_baskets")
    for group, wins, med in [("Local rank", 14, .25), ("Joint rank", 12, -.15)]:
        q = b[b.rule.eq(group)]
        assert len(q) == 27 and q.cal.gt(0).sum() == wins
        same(q.cal.median(), med, .005)
        assert q.shared_by8.ge(5).sum() == 3
        same(q.long_cal - q.short_cal, q.cal)


def treasury():
    q = data("t16_crossings")
    assert (q.y_level < q.threshold).all() and (q.y_D >= q.threshold).all()
    assert q.below.ge(20).equals(q.fresh) and q.event.min() >= "1990-01-01"
    assert (~q.duplicated(["event", "threshold"])).all()
    assert ((q.y_level < q.y_mean50) & (q.y_level > q.y_mean200)).equals(q.between)
    assert (q.iloc[-1].event, q.iloc[-1].y_D, q.iloc[-1].below) == ("2026-12-21", 5.02, 8)
    five = q[q.threshold.eq(5)].dropna(subset=["y_D20"])
    assert (len(five), five.dip20.sum(), five.back20.sum()) == (25, 17, 8)
    assert five.fresh.sum() == 6 and five[five.fresh].y_D20.gt(0).all()
    same([five[five.fresh].y_D20.median(), five[~five.fresh].y_D20.median()], [11.5, 0])
    mixed = q[q.between].dropna(subset=["y_D12"])
    assert len(mixed) == 17 and mixed.y_D12.lt(0).sum() == 14
    assert len(mixed[mixed.threshold == 5]) == 5 and mixed.threshold.eq(4.5).sum() == 9
    same([mixed.y_D12.median(), mixed[mixed.threshold == 5].y_D12.median()], [-16, -4])
    dd = mixed[mixed.kept12].y_D12
    assert len(dd) == 13 and dd.lt(0).sum() == 11
    same(dd.median(), -9)


def fed():
    x = data("t17_meetings")
    assert (x.quote.dropna() <= x.loc[x.quote.notna(), "cutoff"]).all()
    y = x[x.over80.eq(True)]
    assert (len(y), y.actual_bp.gt(0).sum()) == (38, 35)
    small = y[y.priced_bp.le(25)]
    assert (len(small), small.actual_bp.gt(0).sum()) == (17, 14)
    assert small[small.actual_bp.le(0)].event.lt('2001-01-01').all()
    assert y[y.priced_bp.gt(25)].actual_bp.gt(0).all()
    q = data("t17_moves")
    for group, n, mean in [("Surprise", 24, 2.43), ("Speaker", 86, 1.21)]:
        group_dt = q[(q.scope == "US releases and Fed") & (q.kind == group)].market_bp.dropna()
        assert len(group_dt) == n
        same(group_dt.abs().mean(), mean, .005)
    current = data("t17_live").iloc[0]
    same([current.priced_bp, 25 - current.priced_bp, current.binary_pct], [21.24, 3.76, 84.96], .005)


def yen():
    tape = data("t10_events")
    assert tape.groupby("asset").dec_hike.sum().eq(1).all()
    assert tape.loc[tape.dec_hike, "year"].eq(2026).all()
    x = tape[tape.asset == "USDJPY"]
    quiet = x[(x.ma50 == 1) & (x.ma200 == 1) & (x.rv <= 1)]
    assert len(x) == 27 and len(quiet) == 8
    assert quiet.J5.gt(0).sum() == 5 and quiet.J10.gt(0).sum() == 7
    same([quiet.J5.median(), quiet.J10.median()], [.57, 1.23], .005)
    path = data("t10_paths")
    assert path[path.year.isin(quiet.year)].low5_pct.le(-1).sum() == 2
    high = x[x.rv.gt(1)]
    assert len(high) == 15 and high.J10.lt(0).sum() == 14
    near = data("t10_nearest").query("asset == 'USDJPY'")
    assert len(near) == 7
    same([near.J5.median(), near.J10.median()], [-.18, -.45], .005)


def carry():
    x = data("t18_turns")
    others = data("t18_other_months")
    assert len(x) == 21 and len(others) == 231
    cc = ["MXN", "BRL", "ZAR", "INR", "IDR"]
    def weights(rates):
        order = rates.argsort()
        raw = np.zeros(5)
        raw[order[:2]], raw[order[-2:]] = -.5, .5
        return np.array([raw[rates == value].mean() for value in rates])
    target = data("t18_live").set_index("asset").loc[["USD" + name for name in cc]]
    same(weights(target.local_rate.values), [-.25, .50, .50, -.50, -.25])
    same(target.weight, weights(target.local_rate.values))
    for frame in [x, others]:
        assert (frame.pre < frame.event).all() and (frame.event < frame.exit8).all()
        assert (frame.exit8 < frame.exit15).all() and (frame.event <= frame.planned).all()
        rr, ww, local = (frame[[stem + key for key in cc]].to_numpy() for stem in ("rate_", "weight_", "local_"))
        same(np.stack([weights(r) for r in rr]), ww)
        same((ww * local).sum(axis=1), frame.spot15)
    assert (x.spot8.gt(0).sum(), x.spot15.gt(0).sum(), x.fixed15.gt(0).sum(),
            x.ex_BRL.gt(0).sum(), others.spot15.gt(0).sum()) == (17, 17, 11, 15, 121)
    same([x.spot8.median(), x.spot15.median(), x.fixed15.median(), x.ex_BRL.median(),
          others.spot15.median(), x.worst.min()], [.83, 1.83, .43, .44, .08, -3.04], .005)
    assert x.fixed8.gt(0).sum() == 13
    same([x.fixed8.median(), x.fixed8.min(), x.spot8.min()], [.25, -4.64, -1.23], .005)
    same(x.spot15.quantile([.25, .75]), [.48, 2.98], .005)
    assert x.loc[x.worst.idxmin(), "worst_date"] == "2023-01-04"


def headlines():
    # The digest denominator is the sample in each headline, not the number of asset rows.
    tests = [
        (pce, 5), (equity_futures, 16), (won, 14), (chips, 2), (brent, 9), (predictions, 503),
        (thailand, 7), (tokyo, 25), (bunds, 2), (yen, 8), (india, 39), (rupiah, 6),
        (korea, 10), (holiday, 26), (january_stocks, 27), (treasury, 17), (fed, 17), (carry, 21)
    ]
    digest = json.loads(Path("codex_research.json").read_text())
    for (test, n), quote in zip(tests, digest, strict=True):
        test()
        assert quote["n"] == n, quote["topic"]
    print("Headline arithmetic agrees with the event ledgers")


if __name__ == "__main__":
    headlines()
