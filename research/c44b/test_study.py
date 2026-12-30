"""Pure constructed histories. No test accesses market inputs or outcomes."""
import numpy as np
import pandas as pd
import pytest

from book import FAMILY, Book, PEERS, best_years
from cases import date_clusters, december, groups, risk, comparisons_fixed
from comparisons import (BLOCKS, DRAWS, OFFSETS, Panel, attach, bh, grade, match,
                         midrank, rare, rotate)
from sources import END, LOCAL, curves
from tapes import archive, market
from windows import adverse, episodes, events, fixed, roll_audit, rolling, signal


def artificial(ix, a=None, key="NG"):
    if a is None:
        a = np.full(len(ix), .01)
    f = pd.DataFrame(dict(move=a, a=a, b=0., close=1., contract="2015-01/2015-06"), index=ix)
    return market(key, f)


def test_no_current_day_in_scale_and_floor():
    ix = pd.bdate_range("2005-01-03", periods=80)
    v = np.zeros(len(ix))
    v[21] = -.01
    m = artificial(ix, v)
    assert m.f.z.iloc[:21].isna().all()
    assert m.f.normal.iloc[21] == .005 and m.f.z.iloc[21] == -2
    assert events(signal(m)).sum() == 1
    m.f.iloc[20, m.f.columns.get_loc("close")] = 0.
    assert not events(signal(m)).any()
    x = artificial(ix, np.r_[np.ones(21), -80, np.zeros(58)])
    assert x.f.normal.iloc[21] == 1.2533 and x.f.normal.iloc[22] > 5


def test_stale_scale():
    ix = pd.bdate_range("2007-03-01", periods=21).append(pd.bdate_range("2007-11-01", periods=22))
    w = artificial(ix)
    assert np.isnan(w.f.z.iloc[21])
    assert np.isfinite(w.f.z.iloc[-1])


def test_lag_and_roll_cost():
    ix = pd.bdate_range("2011-01-03", periods=60)
    m = artificial(ix, np.r_[np.full(22, .01), -.22, -.99, np.full(36, -.01)])
    m.f.iloc[24, m.f.columns.get_loc("switches")] = 2
    r = rolling(m)
    assert r.f.entry.iloc[22] == ix[23]
    assert r.f.exit.iloc[22] == ix[43]
    assert r.f.gross.iloc[22] == .20 and r.f.cost.iloc[22] == .072
    assert r.f.gross.iloc[-1] != r.f.gross.iloc[-1]
    m.f.iloc[25, m.f.columns.get_loc("move")] = np.nan
    v = rolling(m)
    assert v.f.reason.iloc[22] == "missing link or leg"
    assert np.isnan(v.path[22, 1:]).all()


def test_jump_removed_and_missing_bridge():
    ix = pd.bdate_range("2014-07-21", periods=3)
    px = pd.DataFrame({1: [5., 6., 16.], 2: [10., 15., 17.], 4: [1., 2., 9.],
                       5: [6., 7., 8.]}, index=ix)
    months = pd.PeriodIndex(["2014-08", "2014-08", "2014-09"], freq="M")
    near = curves.link(px, months, 1, "test")
    far = curves.link(px, months, 4, "test")
    assert near.roll.iloc[-1] and near.move.iloc[-1] == 1
    assert far.move.iloc[-1] == 2
    assert np.isnan(curves.link(px.drop(columns=5), months, 4, "test").move.iloc[-1])
    assert len(roll_audit(market("NG", near), "NG")) == 1


def test_archive_ignores_post_expiry():
    import json
    raw = dict(meta=dict(market="HH", unit="USD/MMBtu"),
               contracts={"NGF91": dict(d0="1990-12-17", dt=[0, 1, 1], x="1990-12-19", p=[1, 2, 3])})
    cal = pd.Series([pd.Timestamp("1990-12-18")], index=pd.PeriodIndex(["1991-01"], freq="M"))
    assert len(archive(json.dumps(raw), cal)) == 2


def test_boundary_and_delayed_close():
    ix = pd.bdate_range("2018-11-01", periods=100)
    m = artificial(ix)
    m.f["known"] = ix+pd.offsets.BDay(1)
    w = rolling(m)
    assert w.f.obs.iloc[8] == ix[7] and w.f.entry.iloc[8] == ix[9]
    assert w.f.loc["2018-12-28", "reason"] == "era boundary"
    assert np.isfinite(w.f.loc["2019-01-02", "z"])


def test_fixed_at_entry_before_expiry():
    ix = pd.bdate_range("2017-01-02", periods=70)
    m = artificial(ix)

    class Reader:
        @staticmethod
        def _delivery(cal, days):
            return cal.index[cal.searchsorted(days)]

    cols = pd.period_range("2017-02", periods=10, freq="M")
    cal = pd.Series([ix[6], ix[29], ix[53], ix[-1]+pd.Timedelta(days=15)], index=cols[:4])
    x = pd.DataFrame(np.ones((len(ix), len(cols))), index=ix, columns=cols)
    x[cols[1]] += np.arange(len(ix))*.02
    f = fixed(m, named=(Reader(), cal, x)).f
    assert f.iloc[6].held == "2017-03/2017-08" and f.iloc[6].planned == 20
    assert f.iloc[6].gross == -.4
    assert f.iloc[8].exit == ix[28] and f.iloc[8].planned == 19
    assert f.iloc[27].planned == 0 and np.isnan(f.iloc[27].gross)
    x.loc[ix[12], cols[6]] = np.nan
    assert fixed(m, named=(Reader(), cal, x)).f.iloc[8].reason == "missing link or leg"


def test_matching_not_peeking():
    ix = pd.to_datetime(["2008-01-05", "2009-01-06", "2009-01-08", "2009-01-09",
                         "2010-01-21", "2011-01-21", "2012-01-21", "2013-01-21",
                         "2014-01-21", "2014-02-03", "2015-01-21", "2019-01-21"])
    f = pd.DataFrame(dict(era=[1]*11+[2], prior=[.8, .8, .8, .9, .81, .79, .82, .84, .76, .8, .8, .8],
                          close=.5, cost=.036, z=[0, -3, .1, 0, -.3, 0, 0, 0, 0, 0, 3, 0],
                          delivery=[2]*8+[3, 2, 2, 2], month=ix.month,
                          gross=np.arange(len(ix), dtype=float)), index=ix)
    f["net"] = f.gross-f.cost
    x, choices = match(f)
    assert choices[ix[1]].tolist() == list(ix[[0, 4, 5, 6, 7]])
    assert not x.loc[ix[1], "after"] > 0
    f["gross"] *= -7
    _, again = match(f)
    assert choices[ix[1]].equals(again[ix[1]])
    assert not match(f, "past")[1].get(ix[1])
    assert ix[10] in match(f, "no_fall")[1][ix[1]]
    assert pd.isna(x.loc[ix[11], "control"])


def test_overlap_is_transitive_and_endpoint_is_not_overlap():
    ix = pd.bdate_range("2012", periods=66)
    f = pd.DataFrame({"entry": ix[[0, 15, 29, 49]], "exit": ix[[20, 35, 49, 65]]}, index=ix[:4])
    assert episodes(f).tolist() == [1, 1, 1, 2]
    assert best_years(pd.DataFrame({"net": [1., 1., .9]}, index=pd.to_datetime(
        ["2005-02-03", "2004-02-03", "2003-02-03"]))) == [2004, 2005]


def test_mae_excludes_final_and_exact_boundaries():
    row = adverse(np.r_[-.2, .6, -.5, np.zeros(16), -1.2])
    assert row["mae"] == 50 and row["mae_through_20"] == 120
    assert row["touch_20"] and row["first_20"] and row["day_20"] == 1
    assert row["touch_50"] and not row["first_50"] and not row["touch_100"]
    assert adverse(np.ones(20))["worst_day"] == 0
    with pytest.raises(ValueError):
        adverse(np.zeros(19))


def test_rotation_and_date_clustering():
    ix = np.array([[True, False, False, True], [True, True, False, False]])
    x = np.array([[1., 0., -1., 2.], [3., 1., 3., 1.]])
    s, n = rotate(Panel(ix, x), np.arange(4))
    assert s[0] == 5 and n[0] == 3
    assert s[1] == 4.5 and n[1] == 3
    for k, a in OFFSETS.items():
        assert len(np.unique(a)) == DRAWS and 0 < a.min() and a.max() < len(BLOCKS[k])
    assert np.allclose(midrank(np.array([4., 4., 4.])), 0)
    assert np.allclose(bh([.4, .01, .03, 1]), [.4*4/3, .04, .06, 1.])


def test_grade_and_thin():
    s = dict(n=12, edge=.01)
    a = dict(q=.1, stat=1., matched_n=12, n=24, after=.01, gross=.01)
    assert grade(a, s, s)["grade"] == "A"
    assert grade(dict(a, q=.11), s, s)["grade"] == "B"
    assert grade(dict(a, gross=-.01), s, s)["grade"] == "D"
    assert grade(dict(a, gross=-.01, n=9), s, s)["grade"] == "C"
    w = rolling(artificial(pd.bdate_range("2009-04-01", periods=64)))
    f = attach(w.f)[0]
    rows = rare("test", "all", f, f.iloc[:3], .5, "unit")
    assert len(rows) == 3 and rows[0]["n"] == 3


def simulated():
    """Generated weekdays, artificial impulses and marks. No source loaders."""
    rng = np.random.default_rng(71)
    ix = pd.bdate_range("2000-01-03", END)
    x = rng.normal(0, .005, len(ix))
    x[ix.get_loc("2026-12-17")] = -.06
    x[ix.get_loc("2005-12-15")] = -.08
    m = artificial(ix, x)
    old_ix = pd.bdate_range("1990-01-01", "1999-12-31")
    early = artificial(old_ix, x[:len(old_ix)])
    book = Book()
    w = rolling(m)
    old = rolling(early, old=True)
    for i, label in enumerate(FAMILY[:3]):
        book.primary(label, old if i != 1 else w, "demo")
    for h in [20, 5]:
        v = w if h == 20 else rolling(m, 5)
        for side in ["fall", "rise"]:
            z = book.primary(f"T2_{side}"+("5" if h == 5 else ""), v, "demo", side)
            book.matched_checks(z)
    c = book.cases["T2_fall"]
    alt = [book.primary(key, w, "demo", subset=ix.month == 12 if key == "T3_Mar" else None)
           for key in FAMILY[7:14]]
    comparisons_fixed(book, c, alt)
    groups(book, c, w)
    risk_ = risk(book, c, w, include_evidence=False)
    dec, cur = december(book, c, w, m, risk_["paths"], get_context=lambda day: {})
    for code in PEERS:
        u = rolling(artificial(ix, 10*x, code))
        book.primary("T7_"+code, u, "demo")
    book.pool()
    clusters = date_clusters(book)
    assert (clusters.loc[clusters.panel.eq("peers"), "n_markets"] == 5).all()
    frames = book.finish()
    assert len(frames["tests"]) == len(FAMILY)
    assert len(frames["shifts"]) == 2000
    assert frames["tests"].n.iloc[-1] == frames["tests"].n.iloc[3]
    from charts import render
    from run import dump
    assert "2026-12-17" in dump(cur)
    out = LOCAL/"synthetic"
    out.mkdir(parents=True, exist_ok=True)
    render(out, {**frames, **dec, **risk_}, cur)
    return out


if __name__ == "__main__":
    print(simulated())


@pytest.mark.parametrize("month", (1, 2, 3))
def test_winter_year_changes_every_june(monkeypatch, month):
    """Pandas 2.2 interprets Index-valued year fields as one repeated year."""
    import tapes
    ix = pd.bdate_range("2011-05-20", "2014-01-30")
    columns = pd.period_range("2011-01", "2014-06", freq="M")
    cal = pd.Series(columns.to_timestamp()-pd.offsets.BDay(3), index=columns)
    x = pd.DataFrame(np.ones((len(ix), len(columns))), index=ix, columns=columns)

    class Reader:
        @staticmethod
        def _delivery(calendar, dates):
            return calendar.index[calendar.searchsorted(dates)]

        @staticmethod
        def _select(prices, names):
            return pd.Series(prices.to_numpy()[np.arange(len(prices)), columns.get_indexer(names)],
                             index=prices.index)

    named = Reader(), cal, x
    monkeypatch.setattr(tapes, "hh_raw", lambda: named)
    m = tapes.winter(month, ix)
    f = fixed(m, month, named=named).f
    for year in [2011, 2012, 2013]:
        new = f"{year+1}-{month:02d}/{year+1}-04"
        june = pd.Timestamp(year, 6, 1)
        june = ix[ix.searchsorted(june)]
        assert m.f.at[june, "contract"] == new
        assert pd.isna(m.f.at[june, "move"])
        assert f.at[ix[ix.get_loc(june)-1], "held"] == new
        assert m.f.loc[f"{year}-11", "close"].notna().all()
        assert (f.loc[f"{year}-09", "planned"] == 20).all()
