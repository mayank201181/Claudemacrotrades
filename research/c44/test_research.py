"""Offline synthetic tests. No result files or downloaded market series."""
import json

import numpy as np
import pandas as pd
import pytest

from . import curves, features
from .curves import Market, combine, link, scale, strip, winter
from .export import dump
from .features import collapse, lookup, news, seasonal, space, stocks, to_sessions
from .inference import (Book, DAYS, OFFSETS, bh, excess, grade, matched, path, rotate, scores)


def frame(n=140, start="2016-01-04", value=1.):
    d = pd.bdate_range(start, periods=n)
    m = np.arange(n, dtype=float) % 9 - 4
    return pd.DataFrame(dict(move=m*value, close=(m*value).cumsum()+50,
                             known=d, roll=False), index=d)


def market(name="Demo", **kwargs):
    return Market(name, frame(**kwargs), "USD/bbl", .1, .05)


def test_prior_scale():
    s = pd.Series([1.]*21+[-999., 0.])
    assert pd.isna(scale(s, .2)[20])
    assert scale(s, .2)[21] == pytest.approx(1.2533)
    assert scale(s, .2)[22] == pytest.approx(1019*1.2533/21)
    assert scale(s*0, .2)[21] == .2
    s.iloc[10] = np.nan
    assert pd.isna(scale(s, .2)[21])


def test_season_reset():
    x = frame()
    x.loc[x.index[32:91], "move"] = np.nan
    k = Market("test", x, "USD/bbl", .1, .05)
    assert np.isnan(k.f.z.iloc[91])
    assert np.isfinite(k.f.z.iloc[113])


def test_link_roll_switch_and_missing_bridge():
    ix = pd.bdate_range("2020-04-20", periods=4)
    months = pd.PeriodIndex(["2020-05", "2020-05", "2020-06", "2020-06"], freq="M")
    prices = pd.DataFrame({1: [-9., 3, 50, 51], 2: [32., 42, 67, 66],
                           3: [59., 63, 75, 76], 6: 1., 7: 1., 12: 1., 13: 1.}, index=ix)
    s = strip(prices, months, "synthetic")
    assert s[1].move.iloc[1] == 12
    assert s[1].move.iloc[2] == 8
    assert s[2].move.iloc[2] == 4
    assert s[2].switches.iloc[2] == 2
    prices.iloc[1, 2] = np.nan
    assert np.isnan(strip(prices, months, "synthetic")[2].move.iloc[2])
    incoming = prices[1] + 1
    assert np.isnan(link(prices, months, 1, "synthetic", incoming=incoming).move.iloc[2])


def test_ice_instrument_identity():
    ix = pd.bdate_range("2020-04-20", periods=3)
    ids = pd.DataFrame({1: [10, 11, 13], 2: [11, 12, 14]}, index=ix)
    prices = pd.DataFrame({1: [10., 16, 31], 2: [15., 20, 32]}, index=ix)
    s = link(prices, None, 1, "ICE", ids=ids)
    assert s.move.iloc[1] == 1
    assert np.isnan(s.move.iloc[2])


def test_common_fx_contributions():
    x, y, eur = market("TTF"), market("NG", value=.7), market("EURUSD", value=.001)
    eur.f["change"] = eur.f.move
    z = combine(x, y, "TTF_NG", eur)
    np.testing.assert_allclose(z.f.move.iloc[1:], z.f.close.diff().iloc[1:], atol=1e-10)
    assert z.cost == pytest.approx(.18)
    window = path(z, 5, "next").reindex(x.f.index)
    np.testing.assert_allclose(window.a+window.b+window.fx, window.y, atol=1e-9, equal_nan=True)


def test_calendar_intersection_respects_intervening_moves():
    a, b = market(), market("Other", value=.2)
    # The other exchange was on holiday, so its next valid move covers that interval.
    b.f = b.f.drop(b.f.index[2])
    z = combine(a, b, "pair")
    assert z.f.move.iloc[2] == pytest.approx(a.f.move.iloc[2:4].sum()-b.f.move.iloc[2])
    a.f.iloc[2, a.f.columns.get_loc("move")] = np.nan
    assert np.isnan(combine(a, b, "pair").f.move.iloc[2])


def test_seasonality_no_future_or_current_information():
    ix = pd.date_range("2000-01-01", "2012-01-01", freq="W-FRI")
    s = pd.Series(np.arange(len(ix), dtype=float), index=ix)
    z = seasonal(s, ix, weekly=True, changes=s.diff())
    target = ix[400]
    s.loc[target:] += 1000
    changed = seasonal(s, ix, weekly=True, changes=s.diff())
    assert changed.at[target, "prior_median"] == z.at[target, "prior_median"]
    assert changed.at[target, "season"] == z.at[target, "season"]
    assert changed.at[target, "years"] == 5
    assert np.isnan(z.season.iloc[200])
    assert changed.at[target, "gap"] == z.at[target, "gap"]+1000


def test_rebase_never_used_before_publication():
    ix = pd.date_range("2000-01-01", "2012-01-01", freq="W-FRI")
    a = pd.Series(10., index=ix)
    newer = a-3
    known = pd.Series(ix[400], index=ix)
    x = seasonal(a, ix, weekly=True, revised=newer, revised_on=known)
    assert x.prior_median.iloc[399] == 10
    assert x.prior_median.iloc[400] == 7


def test_batches_and_changes():
    f = frame(400).rename(columns={"close": "value", "move": "actual_change"})
    f.index = pd.date_range("2000-01-01", periods=400, freq="W-FRI")
    f["known"] = f.index+pd.Timedelta(days=5)
    f.loc[f.index[-2], "known"] = f.known.iloc[-1]
    x = stocks("crude", f)
    assert x.delta.equals(f.actual_change)
    assert x.z.iloc[-2:].isna().all()
    assert x.pre_rank.iloc[-3] == x.rank5.iloc[-4]


def test_time_order_and_age():
    d = pd.to_datetime(["2026-03-01", "2026-03-03", "2026-03-04", "2026-03-12"])
    r = lookup(d[:2], [1, 2], d, prior=True, age=7)
    assert pd.isna(r.iloc[0]) and pd.isna(r.iloc[-1])
    assert list(r.iloc[1:3]) == [1, 2]
    sessions = pd.bdate_range("2026-03-02", periods=4)
    assert to_sessions(d, sessions)[0] == sessions[0]
    assert pd.isna(to_sessions(d, sessions)[-1])
    x = collapse(pd.DataFrame({"known": [d[0], sessions[0]], "z": [1, -1]}), sessions, strict=True)
    assert x.empty
    assert list(np.flatnonzero(space(np.ones(45), 20))) == [0, 20, 40]


def test_news_deadline_and_mixed_announcements():
    a = pd.DataFrame(dict(date=["2023-04-01", "2023-04-03", "2023-04-03"], kind=[1, 1, 1],
                          source_date="", description=["Attack", "OFAC sanctions", "Closure"],
                          precision=["date", "minute", "retrospective"], source="dummy",
                          time_utc=["23:59", "17:30", "23:59"]))
    b = pd.DataFrame(dict(kind="opec_target", known_date=["2023-01-10"]*2, knowledge="by",
                          sign=[1, -1], source="dummy", label="test"))
    n = news(a, b)
    assert not n.loc[n.tag.eq("target"), "eligible"].any()
    assert not n.loc[n.precision.eq("retrospective"), "eligible"].any()
    assert n.loc[n.tag.eq("sanctions"), "known"].iloc[0] == pd.Timestamp("2023-04-04")


def test_window_timing_split_and_roll_costs():
    m = market(start="2018-11-01")
    y = m.f.move
    d = y.index[7]
    assert path(m, 5, "event").at[d, "y"] == y.iloc[8:13].sum()
    assert path(m, 5, "next").at[d, "y"] == y.iloc[9:14].sum()
    assert path(m, 5, "calendar").at[d, "y"] == y.iloc[7:12].sum()
    assert pd.isna(path(m, 20, "event").loc["2018-12-28", "y"])
    assert pd.notna(path(m, 10, "calendar").loc["2019-01-01", "y"])
    m.f.loc[y.index[9], "switches"] = 1
    assert path(m, 5, "event").at[d, "cost"] == .2
    m.f.loc[y.index[9], "move"] = np.nan
    assert np.isnan(path(m, 5, "event").at[d, "y"])


def test_same_shifts_and_missing_dates():
    a = np.array([1, 4])
    sign = np.array([1., -1.])
    scores_ = np.array([1., 0., np.nan, -.1, -.2])
    z, n = rotate(a, sign, scores_, np.arange(5))
    assert z[0] == pytest.approx(0.2/np.sqrt(2))
    assert z[1] == -1 and n[1] == 1
    assert len(OFFSETS) == len(set(OFFSETS)) == 2000 and 0 not in OFFSETS
    np.testing.assert_allclose(bh([.09, .02, .80, .01]), [.12, .04, .8, .04])


def test_matched_calendar_offsets():
    ctl, n = matched(np.arange(3000.), np.zeros(3000), np.arange(3000) < 7, np.array([2611]))
    assert ctl[2611] == 3 and n[2611] == 7
    assert np.isnan(ctl[2610])


def test_rank_and_grade():
    y = np.arange(len(DAYS), dtype=float)
    v = scores(y)
    assert np.isclose(v[DAYS.year >= 2019].mean(), 0.)
    r = dict(n=55, q=.07, stat=2, pre_n=25, post_n=30, pre_edge=.1, post_edge=.2,
             matched_n=50, matched_edge=.05, oriented=.20)
    assert grade(r)[0] == "A"
    assert grade(dict(r, stat=-2))[0] == "B"
    assert grade(dict(r, q=.4, matched_edge=-1))[0] == "C"
    assert grade(dict(r, oriented=-1))[0] == "D"
    assert grade(dict(r, n=8))[0] == "C"


def test_empty_and_thin_cells():
    m = market()
    b = Book({"Demo": m})
    for n in (0, 4):
        b.test("demo", str(n), "Demo", 1, m.f.iloc[2:2+n][["z"]])
    tests, cases, thin, _, _, draw = b.finish()
    assert tests.n.to_list() == [0, 4] and tests.p.iloc[0] == 1
    assert len(thin) == 8 and thin.date.nunique() == 4 and len(cases) == 4
    assert len(draw) == 2000 and set(tests.grade) == {"C"}


def test_reject_duplicates_lookahead_and_nonfinite_json(tmp_path):
    m = market()
    b = Book({"Demo": m})
    s = m.f.iloc[3:6][["z"]]
    with pytest.raises(ValueError):
        b.test("test", "duplicate", "Demo", 1, pd.concat([s, s]))
    with pytest.raises(ValueError):
        b.test("test", "late", "Demo", 1, s.assign(fact=s.index+pd.Timedelta(days=4)), mode="next")
    dest = tmp_path/"check.json"
    dump({"x": np.nan, "y": np.inf, "d": pd.NaT}, dest)
    assert json.loads(dest.read_text()) == dict(x=None, y=None, d=None)


def test_winter_no_new_cycle_or_expired_leg():
    class Calendar:
        @staticmethod
        def _names(symbol, period):
            return period.astype(str)

        @staticmethod
        def _select(df, names):
            return pd.Series([df.loc[d, k] if k in df else np.nan for d, k in zip(df.index, names)],
                             index=df.index)
    ix = pd.bdate_range("2023-05-31", "2024-03-01")
    months = pd.period_range("2023-01", periods=16, freq="M")
    marks = pd.DataFrame({str(k): np.arange(len(ix))*2-k.month for k in months}, index=ix)
    last = pd.Series(months.start_time-pd.offsets.BDay(3), index=months)
    cfg = {"gas": {"NG": marks}, "cal": {"NG": last}}
    result = winter(Calendar, cfg, "NG", 1, ix)
    assert result.loc["2023-06-01", "contract"] == "2024-01/2024-02"
    assert np.isnan(result.loc["2023-06-01", "move"])
    assert result.loc["2023-06-02", "close"] == 1
    assert result.loc["2024-01":].close.isna().all()
    ma = winter(Calendar, cfg, "NG", 3, ix)
    assert ma.loc["2024-01-03", "close"] == 1
    assert np.isnan(ma.loc["2024-02-29", "close"])


def test_gulf_tax_proxy_cannot_see_later_publications():
    from .study import gulf_window
    ix = pd.date_range("2022-12-02", periods=8, freq="W-FRI")
    gulf = pd.DataFrame({"known": ix+pd.Timedelta(days=5), "actual_change": np.arange(8),
                         "vintage": "first synthetic"}, index=ix)
    # The Dec 28 issue has not been seen before the Dec 28 prior close.
    answer = gulf_window(gulf, 2023, pd.Timestamp("2022-12-28"))
    assert answer["prior_gulf_kbbl"] == 3
    assert answer["after_gulf_kbbl"] == 18
    gulf.loc[ix[3]:, "actual_change"] = -100
    other = gulf_window(gulf, 2023, pd.Timestamp("2022-12-28"))
    assert answer["prior_gulf_kbbl"] == other["prior_gulf_kbbl"]
    assert other["after_gulf_kbbl"] == -300


def test_exact_decimal_ties_in_costs_and_ranks():
    # A genuine tick above cost still wins. A decimal break-even must count
    # as zero even when binary operands reproduce the value differently.
    m = market()
    m.cost = .036
    m.f["move"] = 0.
    m.f.loc[m.f.index[2:5], "move"] = [1.12-1.084, .036, .037]
    b = Book({m.key: m})
    v = b.window(m.key, 1, "next")
    dates = m.f.index[:3]
    assert list(v.frame.loc[dates, "y"]) == [.036, .036, .037]
    assert len(set(v.score[DAYS.get_indexer(dates[:2])])) == 1
    b.test("check", "exact", m.key, 1, m.f.loc[dates, ["z"]], mode="next")
    assert b.rows[0]["hit_pct"] == pytest.approx(100/3)
    assert list(b.cases[0].net.round(12)) == [0., 0., .001]
