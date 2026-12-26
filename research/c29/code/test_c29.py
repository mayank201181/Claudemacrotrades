"""No empirical outcomes. Synthetic clocks, overlap, timing and decision tests."""

from __future__ import annotations

from types import SimpleNamespace
from datetime import date

import numpy as np
import pandas as pd
import pytest

import anchors
import ledger
import market_data as md
import panel
import randomization as rr
import scaling
import study
import reporting
from scaling import days, iso


def test_baseline_prior_only_and_floor():
    x = pd.Series([2.0] * 21 + [200.0, 1.0])
    b = panel.baseline(x, 0)
    assert b[:21].isna().all()
    assert b[21] == pytest.approx(2 * 1.2533)
    assert b[22] == pytest.approx((40 + 200) / 21 * 1.2533)
    assert panel.baseline(x * 0, 10)[21] == 10
    x[15] = np.nan
    assert pd.isna(panel.baseline(x, 10)[21])


def test_peer_availability_and_round_trip():
    x = pd.Series([1.0, 2.0, np.nan])
    y = pd.Series([2.0, np.nan, np.nan])
    series = {k: panel.frame(v, c, 1) for k, v, c in [("X", x, 3), ("Y", y, 7)]}
    a, c = panel.basket(series, ["X", "Y"], 1)
    np.testing.assert_allclose(a, [1.5, 2.0, np.nan], equal_nan=True)
    np.testing.assert_allclose(c, [5, 3, np.nan], equal_nan=True)
    assert np.isnan(panel.basket(series, ["X", "Y"], 2)[0][1])


@pytest.mark.parametrize("stamp", ["2019-01-23", "2019-03-11", "2019-07-11", "2019-11-04"])
def test_17_ny_hour_boundary(stamp):
    end = pd.Timestamp(stamp, tz=md.NY) + pd.Timedelta(hours=17)
    t = pd.date_range(end - pd.Timedelta(hours=24), periods=25, freq="h").tz_convert("UTC")
    h = pd.DataFrame({"open": 100.0, "high": 100.4, "low": 99.5, "close": 100.2}, index=t)
    h.iloc[-1] = [101.0, 102.0, 101.0, 101.5]
    z = md.hour_session(h)
    assert list(z.index) == [pd.Timestamp(stamp)]
    assert z.iloc[0].close == 100.2
    assert z.iloc[0].high == 100.4
    h.iloc[-2] = 100.0
    assert md.hour_session(h).empty


def test_inversion_extremes():
    x = pd.DataFrame([[2.0, 5.0, 1.0, 4.0]], columns=md.OHLC)
    np.testing.assert_allclose(md.usd_value(x, "JPY").values, [[0.5, 1.0, 0.2, 0.25]])
    np.testing.assert_allclose(md.usd_value(x, "GBP").values, x.values)


def test_shift_direction_not_label_repair(monkeypatch):
    t = pd.bdate_range("2017-02-01", periods=130)
    x = pd.Series(np.exp(np.random.default_rng(42).normal(0, 0.001, len(t)).cumsum()), index=t)
    destination = []
    monkeypatch.setattr(md, "ALIGN", destination)
    md.alignment("JPY", x.shift(1), x, "other", "Yahoo daily labels")
    assert len(destination) == 5
    assert all(x["strongest_shift"] == -1 and x["used_for_primary"] == "No" for x in destination)


def test_crossing_gap_invalidates_full_window_only():
    a = panel.cumulative(np.array([np.nan, 2.0, np.nan, 70.0, -20.0]))
    got = panel.interval(a, np.array([0, 0, 2, 3]), np.array([1, 4, 4, 4]))
    np.testing.assert_allclose(got, [2.0, np.nan, 50.0, -20.0], equal_nan=True)


def test_window_has_right_number_of_returns():
    x = np.ones(70)
    grid = days(pd.bdate_range("2016-02-01", periods=len(x)))
    i = np.array([[25, 26]])
    for key, (left, right) in panel.WINDOWS.items():
        bp, n, s, a, b = panel.inspect_window(
            i,
            i > 0,
            left,
            right,
            panel.cumulative(x),
            x * 2,
            grid,
            np.array([False]),
            np.array([-1]),
            key == "early_less_late",
        )
        assert (bp == (right - left if key != "early_less_late" else 0)).all()
        assert (s == -1).all() and (n == 2).all()
        assert a[0] == grid[25 + left] and b[0] == grid[25 + right]


def test_no_2019_in_training_even_for_null():
    dn = days(pd.bdate_range("2018-12-01", "2019-01-31"))
    ones = np.ones(len(dn))
    i = np.array([[0, 19]])
    gross, *_ = panel.inspect_window(
        i, i >= 0, 0, 10, panel.cumulative(ones), ones, dn, np.array([False]), np.array([1])
    )
    assert gross[0, 0] == 10 and np.isnan(gross[0, 1])


def test_prior_information_hedge(monkeypatch):
    idx = pd.bdate_range("2017-12-01", "2018-02-28")
    values = pd.Series(100.0, index=idx)
    values.loc["2018-01-01":"2018-01-15"] = 99.0
    values.loc["2018-01-16":"2018-02-01"] = 102.0
    values.loc["2018-01-31"] = 60.0
    monkeypatch.setattr(panel, "index_base", lambda symbol: pd.DataFrame({"close": values}))
    t = days(["2018-01-15", "2018-01-30"])
    assert list(panel.hedge_sign(t[:, None], t).ravel()) == [-1, 1]
    v = panel.hedge_sign(t[:, None], t)
    values.loc["2018-01-31"] = 500.0
    np.testing.assert_array_equal(v, panel.hedge_sign(t[:, None], t))


def test_roll_real_events_never_fill_missing_pseudo():
    idx = pd.bdate_range("2018-01-02", "2018-01-31")
    d, ii, ok = panel.align(idx, days(["2018-01-06", "2018-01-06", "2018-02-01", "2017-09-15"]))
    assert list(iso(d)) == ["2018-01-08", "2018-01-08", "", ""]
    assert np.array_equal(ii[0], ii[1])
    assert ok[0].sum() == len(idx) and not ok[2:].any()


def test_null_is_permutation_common_within_month():
    for m in ["2008-02", "2015-07", "2020-04", "2026-12"]:
        ix = days(pd.bdate_range(m + "-01", pd.Period(m).end_time)) - panel.GRID_START
        offsets = panel.DATESHIFT[panel.MONTH[ix]]
        assert offsets.shape == (len(ix), 2000)
        assert (offsets == offsets[0]).all() and (offsets > 0).all()
        shifted = panel.GRID[ix[:, None], offsets]
        np.testing.assert_array_equal(
            np.sort(shifted, axis=0), np.broadcast_to(ix[:, None] + panel.GRID_START, shifted.shape)
        )


def test_bh_and_plus_one():
    p = np.array([0.001, 0.02, np.nan, 0.04, 0.7])
    expected = [0.004, 0.04, np.nan, 0.04 * 4 / 3, 0.7]
    np.testing.assert_allclose(rr.bh(p), expected, equal_nan=True)
    assert rr.pvalue(1, np.ones(2000)) == 1
    assert rr.pvalue(2, np.ones(2000)) == pytest.approx(2 / 2001)
    assert np.isnan(rr.pvalue(2, np.ones(1799)))


def test_date_clustering_gives_two_dates_two_votes():
    c = object.__new__(study.Cells)
    c.cal = np.array([10001, 10000, 10000, 10000])
    c.market = np.array([0, 0, 0, 1])
    cal, combine, index = c.select(np.arange(4))
    assert list(cal) == [10000, 10001]
    assert list(combine(np.array([10.0, 4.0, 6.0, 1.0]))) == [3.0, 10.0]
    assert list(index) == [1, 0, 0, 0]


def test_random_draws_match_exhaustive_synthetic_reference():
    cal = days(["2008-10-24", "2012-01-05", "2017-09-18", "2020-04-22", "2021-06-14", "2025-09-22"])
    m = panel.MONTH[cal - panel.GRID_START]
    table = np.random.default_rng(120).normal(size=(len(cal), panel.NF))
    prior = cal < rr.SPLIT
    size = np.arange(len(cal), dtype=float)
    v = rr.random_draws(table, m, panel.DATESHIFT, prior, ~prior, cal < rr.BREAK, size)
    for j in [0, 1, 207, 1743, 1999]:
        y = np.array([row[panel.DATESHIFT[mon, j]] for row, mon in zip(table, m)])
        assert v[0, j] == pytest.approx(y.mean())
        assert v[3, j] == pytest.approx(y[:2].mean() - y[2:].mean())
        assert v[6, j] == pytest.approx((y[~prior] > 0).mean())
        for i, sel in enumerate([np.ones(len(cal), bool), prior, ~prior]):
            assert v[7 + i, j] == pytest.approx(np.polyfit(size[sel], y[sel], 1)[0])
    r = rr.statistics(cal, table, np.ones(len(cal)), cal - 3, cal + 1, size)
    assert r["fit_n"] == r["hold_n"] == 3 and r["n"] == 6
    assert r["n_ex_best2"] == r["n_ex_2008_2020"] == 4
    assert r["net"] == pytest.approx(r["gross"] - 1)
    assert r["matched"] == pytest.approx(v[0].mean())


def test_disclosure_gate_excludes_unknown_and_same_day():
    d = pd.DataFrame(
        {
            "knowledge": ["exact", "by", "unknown", "post", "rule", "rule"],
            "known_date": ["2018-03-06", "2018-03-07", "2018-03-01", "2018-03-01", "", "2018-03-07"],
        }
    )
    assert list(scaling.dates_known(d) < days("2018-03-07")) == [True, False, False, False, True, False]


def test_cancellation_can_only_matter_once_known():
    meta = pd.DataFrame(
        dict(
            public=[5] * 4,
            inventory_reason=["", "cancelled", "cancelled", "context"],
            may_restore=[False, True, True, False],
            revised=[999, 12, 8, 999],
            historical=[True] * 4,
            unsigned=[False] * 4,
        )
    )
    x = SimpleNamespace(meta=meta, a=np.full((4, 1), 10), z=np.ones((4, 1, 1)), sign=np.ones((4, 1)))
    assert panel.Panel.dates_valid(x, 0).tolist() == [True, True, False, False]


def test_prior_quotes_and_size_boundaries():
    x = pd.Series([2.0, 3.0, 5.0], index=pd.date_range("2014-02-01", periods=3))
    a, b = scaling.lagged(x, days(["2014-02-01", "2014-02-03", "2014-02-04", "2014-06-01"]))
    np.testing.assert_allclose(a, [np.nan, 3.0, 5.0, np.nan], equal_nan=True)
    assert list(iso(b)) == ["", "2014-02-02", "2014-02-03", ""]
    assert list(scaling.bins([np.nan, 0, 0.00099, 0.001, 0.01, 0.1, 1.0])) == [-1, -1, 0, 1, 2, 3, 4]


def test_foreign_and_ceiling_and_amount_lags(monkeypatch):
    monkeypatch.setattr(scaling, "load", lambda k: pd.DataFrame())
    d = pd.DataFrame(
        dict(
            asset_class=["fx"] * 4,
            ccy=["USD"] * 4,
            origin=["x"] * 4,
            family=["x"] * 4,
            amount=["1000000"] * 4,
            foreign_share=[".5", "", "", ".5"],
            unit=["USD"] * 4,
            date=["2018-04-12"] * 4,
            amount_known=["2018-04-02"] * 3 + ["2018-04-10"],
            market=["USD"] * 4,
            planned_amount=[""] * 4,
            planned_known=[""] * 4,
            scale_basis=["gross", "gross", "foreign", "gross"],
        )
    )
    table = pd.DataFrame(
        dict(
            asset_class=["fx", "fx"],
            ccy=["USD"] * 2,
            available_by=["2017-01-01", "2018-04-10"],
            average_day=[1.0, 2.0],
            denominator_id=["A", "B"],
        )
    )
    entry = days([["2018-04-10", "2018-04-11"]] * 4)
    display, y, ceiling = scaling.scale(d, entry, table)
    np.testing.assert_allclose(display.turnover_multiple, [0.25, 0.5, 0.5, 0.25])
    np.testing.assert_allclose(y[:, 0], [0.5, np.nan, 1.0, np.nan], equal_nan=True)
    np.testing.assert_allclose(y[:, 1], [0.25, np.nan, 0.5, 0.25], equal_nan=True)
    assert ceiling[1, 0] == 1


def test_choice_does_not_use_holdout_or_p_values():
    t = pd.DataFrame(
        [
            dict(
                asset_class="fx",
                lens="usd",
                scope="type",
                flow="a",
                market="*",
                condition="all",
                measure="direction",
                window=w,
                fit_n=n,
                fit_matched=0,
                fit_net=v,
                hold_net=h,
            )
            for w, n, v, h in [("pre10", 100, 2, 9), ("day", 28, 1, 0), ("post2", 9, 30, 40)]
        ]
    )
    assert study.choose(t).fit_choice.tolist() == [False, True, False]
    t["hold_net"] = [-1e6, 1e6, 0]
    t["q"] = [0.0001, 1, 0.03]
    assert study.choose(t).fit_choice.tolist() == [False, True, False]


def test_grades_suppress_small_and_unsigned():
    t = pd.DataFrame(
        [
            dict(
                n=24,
                measure="direction",
                lens="usd",
                window="day",
                gross=2.0,
                matched=0.5,
                net=1.0,
                fit_n=12,
                hold_n=12,
                fit_net=1.0,
                hold_net=1.0,
                cost=1.0,
                q=0.04,
                ex_best2=0.7,
                ex_2008_2020=0.5,
                hit=0.55,
                worst_net=-3.0,
                unit="price bp",
            )
            for i in range(6)
        ]
    )
    t.loc[1, "q"] = 0.11
    t.loc[2, "hold_net"] = -1
    t.loc[3, "gross"] = -1
    t.loc[4, "n"] = 5
    t.loc[5, "measure"] = "magnitude"
    t = study.grade(t)
    assert list(t.grade) == ["A", "B", "B", "D", "C", "C"]
    assert t.loc[3:, ["appeal", "break_point", "residual"]].ne("").all().all()
    assert list(reporting.reaction(np.array([4, 13, 25]), np.array([0.001, 0.15, 0.10]))) == [
        "too few cases",
        "did not move",
        "moved",
    ]


def test_tax_and_calendar_boundaries():
    assert anchors.tax_day(2023, 4) == date(2023, 4, 18)
    assert anchors.tax_day(2027, 1) == date(2027, 1, 15)
    assert ledger.START == "2026-12-28" and ledger.STOP == "2027-02-27"
    assert set(md.FX) == set(panel.PEERS)
    assert md.ASOF == "2026-12-24"


def test_end_to_end_on_artificial_data(monkeypatch, tmp_path):
    """Exercise catalogue, study, calendars, joins and top-ten with no real prices."""
    import json
    from pairs import comparison
    import pairs

    for m in (study, panel, reporting, pairs):
        monkeypatch.setattr(m, "OUT", tmp_path)
    for m in (study, panel, reporting):
        monkeypatch.setattr(m, "SHEET", tmp_path)
    monkeypatch.setattr(panel, "WORK", tmp_path)
    years = [y for y in range(2001, 2026) if y not in (2018, 2021)]
    dat = [f"{y}-05-08" for y in years] + ["2027-01-19"] * 10
    d = pd.DataFrame({"date": dat, "historical": np.arange(len(dat)) < len(years)})
    d["upcoming"] = ~d.historical
    d["row"] = np.arange(len(d))
    d["event_id"] = "mock" + d.row.astype(str)
    d["link_id"] = d.event_id
    d["asset_class"] = "fx"
    d["market"] = d["ccy"] = "JPY"
    d["origin"] = d["label"] = d["family"] = d["kind"] = "mock"
    d["knowledge"] = "rule"
    d["sign"] = 1
    d["unsigned"] = d["may_restore"] = False
    d["public"] = scaling.MISSING
    d["revised"] = scaling.FAR
    d["main_lens"] = "usd"
    for k in (
        "amount_type",
        "inventory_reason",
        "repeat",
        "known_date",
        "known_source",
        "amount_known",
        "proxy_share",
        "proxy_known",
        "flow_status",
        "foreign_share",
        "programme_start",
        "programme_end",
        "note",
        "leg",
    ):
        d[k] = ""
    d["source"] = "https://example.invalid/test"
    d["amount"] = "100"
    d["scale_basis"] = "foreign"
    d["unit"] = "USD"
    d.to_parquet(tmp_path / "dated.parquet", index=False)
    g = pd.concat(
        [
            d.assign(lens=k, primary=(k == "usd"), available=(k == "reference"), reference_clock="fed")
            for k in ["usd", "peer", "reference", "ref_peer"]
        ],
        ignore_index=True,
    )
    book = panel.Panel(g, True)
    art = np.random.default_rng(953)
    hd = g.historical.values
    book.anchor[hd] = days(pd.to_datetime(g.date[hd]) + pd.offsets.BDay(0))
    book.bp[hd] = art.normal(0, 20, size=book.bp[hd].shape)
    book.norm[hd] = 20
    book.z[hd] = book.bp[hd] / book.norm[hd, :, None]
    book.path[hd] = art.normal(size=book.path[hd].shape)
    book.fee[hd] = 2
    # Same size distribution on the four lenses, including the forward bucket.
    book.sz[hd] = np.tile(np.linspace(0.0008, 0.012, len(years)), 4)[:, None]
    book.sign[hd] = 1
    book.a[hd] = book.anchor[hd, None] - 12
    book.b[hd] = book.anchor[hd, None] + 10
    tape = pd.DataFrame(dict(day_bp=book.bp[:, 3, 0], day_cost=book.fee[:, 3], day_z=book.z[:, 3, 0]))
    tape.to_parquet(tmp_path / "day.parquet")
    for lens in ("usd", "local"):
        x = pd.DataFrame(
            dict(
                row=d.row,
                denominator_id="ABC",
                turnover_multiple=np.arange(len(d)) * 0.002,
                size_bucket="1–10%",
                known_at_outset=True,
                size_population="foreign or programme",
            )
        )
        (x if lens == "usd" else x.iloc[:0]).to_parquet(
            tmp_path / (lens + "_display.parquet"), index=False
        )
    pd.DataFrame({"denominator_id": ["ABC"], "source": ["https://example.invalid/benchmark"]}).to_csv(
        tmp_path / "turnover.csv", index=False
    )
    t = study.run(book)
    assert set(t.window) == set(panel.KEYS)
    assert not t.duplicated(study.ID).any()
    assert t.fit_choice.any()
    e = reporting.attach_type(reporting.linked(panel.records(book)), t)
    assert e.day_test.sum() == len(years)
    u = reporting.enrich_upcoming(book, e, t)
    assert len(u) == 10 and u.type_day_n.eq(len(years)).all()
    assert u.reaction.eq("too few cases").all()
    assert u.market_size_n.gt(0).all() and u.market_size_n.eq(u.same_size_n).all()
    assert u.fix_market_size_n.eq(u.fix_size_n).all()
    picked = t[(t.scope == "market") & (t.lens == "usd") & t.fit_choice].iloc[0]
    other = t[(t.scope == "market") & (t.lens == "peer") & (t.window == picked.window)].iloc[0]
    assert u.market_choice_window.eq(picked.window).all() and u.market_choice_n.eq(picked.n).all()
    assert u.market_choice_peer_grade.eq(other.grade).all()
    assert u.market_choice_peer_net.eq(other.net).all()
    reporting.top(u)
    today = json.loads((tmp_path / "today.json").read_text())
    assert today["flows"][0]["event_id"] == d.event_id.iloc[-1]
    reporting.rankings(t, e)
    reporting.coverage(e)
    comparison(book)
    assert (tmp_path / "paired.csv").is_file()


def test_first_half_peak_and_trough():
    x = np.r_[np.zeros(5), -1.0, -2.0, 1.0, 3.0, 5.0, 5.0, np.linspace(4, 1, 11)]
    a = study.describe_path(x)
    assert a["first_positive_step"] == -4
    assert a["half_day"] == -3 and a["peak_day"] == -2
    assert a["over_early"] == "yes"
    assert np.isnan(study.describe_path(-np.arange(22.0))["half_day"])


def test_type_reaction_never_calls_missing_an_effect():
    values = reporting.reaction(pd.Series([4, 30, 30, 30]), pd.Series([0.009, np.nan, 0.1, 0.7]))
    assert list(values) == ["too few cases", "too few cases", "moved", "did not move"]


def test_eia_published_precision_and_contract_mismatch():
    for name in ["RBOB", "HO", "NATGAS"]:
        assert abs(1.2335 - 1.234) < md.settlement_tolerance(name) < abs(1.233 - 1.234)
    assert 0.005 < md.settlement_tolerance("WTI") < 0.01


def test_flat_spread_is_exactly_flat():
    earlier = pd.Series([0.25 - 0.21, 1.50 - 1.51])
    later = pd.Series([0.26 - 0.22, 2.50 - 2.51])
    assert md.spread_change(later, earlier).eq(0).all()
    np.testing.assert_allclose(md.spread_change(later + 0.001, earlier), 0.001)


def test_dukascopy_hourly_offer_side_codes():
    from urllib.parse import parse_qs, urlparse

    for side, expected in [("BID", "B"), ("ASK", "A")]:
        q = parse_qs(urlparse(md.p.spread_url("EUR", side)).query)
        assert q["offer_side"] == [expected]
        assert q["last_update"] == ["1546300800000"]


def test_clock_order_respects_utc_day_boundary():
    x = pd.DataFrame(
        {
            "mark_clock": ["15:30 Asia/Tokyo", "17:00 America/New_York", "23:59 America/New_York"],
            "utc_jan": ["06:30", "22:00", "04:59"],
            "utc_jul": ["06:30", "21:00", "03:59"],
        }
    )
    clocks = panel.ordered_clocks(x)
    assert clocks.order_jan.tolist() == clocks.order_jul.tolist() == [1, 2, 3]
    assert clocks.utc_day_offset_jan.tolist() == clocks.utc_day_offset_jul.tolist() == [0, 0, 1]
