"""Synthetic unit and integration tests. None requires a market download."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from . import design, export, inference as inf
from .instruments import (Book, combine, energy_usd, normal, released, spec,
                          REQUESTED, G10, EXTRA, PAIRS, CUTOFF, SPLIT)


def toy(key, arr, start="2010-01-04", days=None, **kw):
    days = pd.bdate_range(start, periods=len(arr)) if days is None else days
    return pd.DataFrame(dict(close=arr, **kw), index=days)


def markets(n=510, start="2017-01-03"):
    rng = np.random.default_rng(36)
    keys = set(REQUESTED + EXTRA + [
        "US2", "DE5", "DE30", "REAL10", "JP20", "JP40", "FR10", "IT10", "ES10", "HY", "MOVE",
        "BRN1", "WTI1", "TTF1", "NG1", "BRN12", "WTI12", "TTF12", "NG12", "NG4", "WTI4",
        "TTF4", "BRNspot", "WTIspot", "TTFspot", "NGspot", "RB", "HO"])
    keys.update(cc + str(k) for cc in design.COUNTRIES for k in [2, 5, 10, 30])
    out = {}
    for i, k in enumerate(sorted(keys)):
        data = 250 + rng.normal(size=n).cumsum() * (2 if spec(k).unit == "bp" else .50)
        out[k] = toy(k, data, start)
        if spec(k).group == "energy":
            out[k]["delta"] = out[k].close.diff()
            out[k]["roll"] = False
            out[k]["segment"] = "synthetic"
    return out


def test_no_self_scaling():
    x = pd.Series([1., -1.] * 11 + [1.e8])
    result = normal(x)
    assert np.isnan(result.iloc[20])
    assert result.iloc[21] == pytest.approx(1.2533)
    assert result.iloc[-1] == pytest.approx(1.2533)
    assert normal(x, 8.).iat[-1] == 8


def test_all_clocks_and_descriptions():
    assert len(REQUESTED) == len(set(REQUESTED)) == 56
    for k in [*markets(), *export.SUPP.values()]:
        x = spec(k)
        assert x.clock and x.source and x.cost > 0 and x.floor > 0


def test_forward_starts_later_and_does_not_straddle():
    x = toy("US10", np.arange(45.)**2, "2018-12-17")
    g = combine({"US10": x})
    y, fee, entry, end = g.forward(g.days, 5, (1,))
    assert y[0] == 6**2 - 1
    assert np.all(fee == .60)
    assert entry[0] == g.days[1] and end[0] == g.days[6]
    assert np.isnan(y[g.days.get_loc("2018-12-28")])
    assert np.isnan(y[-6:]).all()


def test_roll_and_gap():
    f = toy("WTI", [10, 12, 31, 32, 30], delta=[np.nan, 2, np.nan, 1, -2])
    g = combine({"WTI": f})
    assert g.delta.WTI.dropna().tolist() == [2, 1, -2]
    assert f.index[2] not in g.days
    f["segment"] = ["A", "A", "A", "B", "B"]
    new = combine({"WTI": f})
    assert not new.history(2).iloc[-1]
    x = toy("US10", [1, 2, 3], days=pd.to_datetime(["2002-02-01","2002-02-04","2006-04-05"]))
    assert np.isnan(combine({"US10": x}).delta.iloc[-1, 0])


def test_unequal_calendars_and_matched_switch():
    f = toy("BRN", [10, 12, 31, 32, 30], delta=[np.nan, 2, 1, 1, -2])
    a = toy("WTI", [9, 11, 12, 12], days=f.index.delete(2))
    g = combine({"BRN": f, "WTI": a})
    assert g.changes([1, -1]).dropna().tolist() == [0, 1, -2]
    f.iloc[2, 1] = np.nan
    assert a.index[2] not in combine({"BRN": f, "WTI": a}).days


def test_au_weekly_uk_pause_japan_release():
    d = pd.to_datetime(["2025-02-03", "2025-02-05", "2025-02-06"])
    au = released("AU10", d)
    assert list(au.strftime("%Y-%m-%d")) == ["2025-02-07", "2025-02-07", "2025-02-14"]
    assert released("UK10", pd.to_datetime(["2026-12-18"]))[0] == pd.Timestamp("2027-01-04")
    assert released("JP10", pd.to_datetime(["2026-12-30"]))[0] == pd.Timestamp("2027-01-04")
    t = design.Test("curve", "AU", "s", "", ("AU10",), d, au, np.ones(3), np.ones(3),
                    np.ones(3), np.ones(3), [])
    assert t.select()[2].tolist() == [1]


def test_signals_not_using_future():
    m = markets()
    subset = {k: x.iloc[:370] for k, x in m.items()}
    def build(arr):
        b = Book(dict(arr))
        wanted = ["US_2s10s", "US-JP_10y", "DE_2s5s10s", "GOLD-USD", "KOSPI-SOX", "gold-macro"]
        return {f.key: f for f in [*design.curves(b), *design.links(b)] if f.market in wanted}
    all_data, before = build(m), build(subset)
    for k, test in before.items():
        other = all_data[k]
        n = len(test.z)
        np.testing.assert_allclose(test.z, other.z[:n], equal_nan=True)
        np.testing.assert_equal(test.firing, other.firing[:n])
        assert len(test.select()[2]) <= 18


def test_curve_sides_fly_and_auction():
    d = pd.bdate_range("2015-01-01", periods=50)
    a = np.arange(len(d)) % 2
    x = pd.Series(a, index=d).astype(float)
    data = markets(len(d), "2015-01-01")
    data["US2"]["close"] = 100.
    data["US10"]["close"] = 200. + x
    data["US10"].iloc[-1, 0] += 5
    out = [r for r in design.curves(Book(data)) if r.market == "US_2s10s" and r.rule.startswith("1d_")]
    assert [r.rule for r in out if r.firing[-1]] == ["1d_bear_steepening"]
    assert out[0].z[-1] == pytest.approx(6/1.2533)
    issue = pd.Series([2., 3., 2., 3., 10., 4.], index=pd.date_range("2005-02-01", periods=6, freq="MS"))
    assert np.isnan(design.auction_z(issue, .05).iloc[3])
    assert design.auction_z(issue, .05).iloc[4] == pytest.approx(7.5 / issue.iloc[:4].std())


def test_basket_complete_and_orientation():
    m = {k: toy(k, [100., 101., 102.]) for k in G10}
    m["EURUSD"].iloc[1, 0] = np.nan
    m["USDJPY"].iloc[2, 0] = 104.
    x = Book(m).marks["USD9"]
    assert len(x) == 2 and x.close.iat[-1] > x.close.iat[0]


def test_common_release_and_ttf_conversion():
    f = toy("TTF", [34.12, 37.532, 85.3], delta=[np.nan, 3.412, 0.],
            segment="exchange", roll=[False, False, True])
    r = toy("EURUSD", [1., 1.1, 1.1])
    z = energy_usd(f, r)
    assert z.close.iat[0] == pytest.approx(10.)
    assert z.delta.iat[1] == pytest.approx(2.1)
    assert z.delta.iat[2] == pytest.approx(0.)
    r.iloc[2, 0] = 1.2
    assert energy_usd(f, r).delta.iat[2] == pytest.approx(2.5)


def test_pregap_scale_unchanged_by_shock():
    d = pd.bdate_range("2017-01-02", periods=65)
    x = np.where(np.arange(65) % 2, 1, -1).astype(float)
    x[-20:] = 4.
    a = pd.DataFrame({"close": np.exp(x.cumsum() / 100)}, index=d)
    b = pd.DataFrame({"close": 100.}, index=d)
    g = combine({"SOX": a, "SPX": b})
    _, _, z, _ = design.gap_data(g, [1, 0], [0, 1], 1, False)
    assert z.iat[-1] == pytest.approx(80 / (1.2533 * np.sqrt(20)))


def test_tied_ranks_bh_and_shared_shifts():
    assert len(inf.SHIFT) == len(set(inf.SHIFT)) == 2000
    np.testing.assert_allclose(inf.bh([.3, .02, .01, 1]), [.4, .04, .04, 1])
    d = inf.CAL[::7]
    v = (np.arange(len(d)) % 9).astype(float)
    hit = d[5::43]
    observed, null, p, n, usable, _ = inf.shift_test(d, v, hit, 1)
    assert p == (n + 1) / 2001 and usable <= 2000
    scores = inf.percentile_scores(v, d >= SPLIT)
    test = pd.Series(scores, index=d).reindex(inf.CAL)
    assert observed == pytest.approx(test.loc[hit].sum()/np.sqrt(len(hit)))
    for i in (3, 27, 101):
        vals = np.roll(test.to_numpy(), -inf.SHIFT[i])[inf.CAL.get_indexer(hit)]
        if np.isfinite(vals).sum() == 0:
            assert np.isnan(null[i])
        else:
            assert null[i] == pytest.approx(np.nansum(vals) / np.sqrt(np.isfinite(vals).sum()))


def test_match_excludes_event_and_grade_edges():
    x = np.arange(16.)
    rising = (x % 2 == 1).astype(int)
    med, cnt = inf.matched(x, rising, x < 3, np.arange(3))
    assert list(med) == [9., 9., 9.] and list(cnt) == [6, 7, 6]
    r = dict(q=.09, edge=1, pre_n=20, post_n=10, pre_edge=2, post_edge=.5,
             matched_n=30, n=30, matched_edge=1, post_gross_edge=1, pre_gross_edge=2, gross_edge=1)
    assert inf.classify(r)["grade"] == "A"
    assert inf.classify(dict(r, q=.15))["grade"] == "B"
    assert inf.classify(dict(r, q=.15, post_n=3))["grade"] == "C"
    assert inf.classify(dict(r, post_gross_edge=-1, post_edge=-1))["grade"] == "D"
    assert inf.classify(dict(r, n=9))["grade"] == "C"


def test_pooling_does_not_double_count():
    n = 700
    data = markets(n)
    b = Book(data)
    hourly = inf.Results()
    for t in design.curves(b):
        if t.market.endswith("_2s10s") and t.rule == "5d_bull_flattening":
            inf.run_one(t, hourly)
    inf.pool_tests(hourly)
    f = hourly.final()
    cases = pd.concat(hourly.tape).rename_axis("date").reset_index()
    single = f[(f.scope == "single") & f.test.str.endswith(".curve.5")]
    group = f[(f.scope == "pooled") & f.test.str.endswith(".curve.5")].iloc[0]
    assert group.n == cases[cases.test.isin(single.test)].date.nunique()
    assert f.q.between(0, 1).all()


def test_smoke_all_families():
    b = Book(markets())
    issues = pd.DataFrame(dict(market="US10", date=pd.bdate_range("2017-02-01", periods=18, freq="20B"),
                               cover=([2, 2.2, 2.1, 2.3, 1, 4]*3), tail=np.nan))
    families = set()
    result = inf.Results()
    for t in design.all_tests(b, issues):
        assert len(t.date) == len(t.z) == len(t.firing)
        if t.family not in families or t.market in ("TTF-Henry", "gold-macro", "MOVE-VIX", "three-down"):
            inf.run_one(t, result)
            families.add(t.family)
    assert families == {"curve", "auction", "supply", "equity", "energy", "metal", "joint", "credit"}
    table = result.final()
    assert table.test.is_unique and table.grade.isin(list("ABCD")).all()
    assert np.all(table.pre_n + table.post_n == table.n)

def test_attribution_recovers_net_and_bh_exclusions():
    book = Book(markets(550))
    rows = inf.Results()
    for t in design.curves(book):
        if t.market in ["US_2s5s", "DE_5s30s"] and t.rule == "20d_bear_flattening":
            inf.run_one(t, rows)
    for t in design.links(book):
        if t.market in ["gold-macro", "SOX-SPX"]:
            inf.run_one(t, rows)
    data = rows.final()
    cases = pd.concat(rows.tape).rename_axis("date").reset_index()
    t = export.contributions(book, data, cases)
    means = cases.groupby("test").net.mean()
    check = t.loc[t.period == "all"].groupby("test").net_mean.sum()
    np.testing.assert_allclose(means.loc[check.index], check, atol=1e-8)
    dropped = export.stress_cut(data)
    assert dropped.iloc[0].min_q == data.q.min()
    assert dropped.loc[dropped.omit == "rates", "tests"].iat[0] == (~data.classes.str.contains("rates")).sum()


def test_first_tradable_day_and_cooldown():
    days = pd.bdate_range("2018-01-02", periods=20)
    t = toy("TTFspot", 2 * np.arange(len(days)), days=days)
    y, _, enter, _ = combine({"TTFspot": t}).forward(days, 5, (1,))
    assert enter[0] == days[2] and y[0] == 10
    assert design.spaced(np.array([1, 6, 20, 21, 22, 30]), 20).tolist() == [1, 22]
    g = combine({"US10": t, "JP10": t})
    assert g.ready[0] > g.days[0]
    assert (g.forward(g.ready, 1, (1, -1))[2][0] > g.ready[0])


def test_screen_suppresses_old_events(tmp_path):
    import json
    x = pd.DataFrame([dict(signal="a", family="curve", market="UK_2s5s", condition="curve",
                           assets=["UK2", "UK5"], obs="2026-12-17", date="2026-12-18",
                           z=3., valid=True, active=True, new_case=True, target="curve")])
    export.screen(pd.DataFrame(columns=["test"]), pd.DataFrame(), x, pd.DataFrame(), tmp_path)
    today = json.loads((tmp_path/"today.json").read_text())
    assert today["current"] == 0 and today["stale_active"] == ["a"]
    assert today["signals"][0]["stale_days"] == 7

def test_bundesbank_metadata_is_not_a_date():
    from .sources import bund_csv
    raw = "Kommentar;Test;\nStand vom;01.01.2005 12:00 Uhr;\n2004-12-31;1,35;\n2005-01-01;.;Kein Wert"
    result = bund_csv(raw.encode())
    assert list(result.index) == [pd.Timestamp("2004-12-31")]
    assert result.iloc[0] == pytest.approx(1.35)

def test_exact_quoted_tie_is_never_a_win_or_reversal():
    y = np.asarray([1.5 + 7.105e-15, 1.5-7.105e-15, 1.5-2.931e-14])
    ref = np.full(3, 1.5)
    r = inf.summary(y, ref, ref, ref, 1, ref)
    assert r["gross_edge"] == 0 and r["net"] == 0 and r["hit"] == 0
    assert (inf.percentile_scores(y, np.ones(3, bool)) == 0).all()
    assert inf.precise(1e-9) == 1e-9
