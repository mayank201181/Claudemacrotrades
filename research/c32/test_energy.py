"""Deterministic, synthetic energy input and roll guards. No web or prices."""
from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest

from research.c32 import energy as e


def _dates(*dates):
    return pd.DatetimeIndex(dates)


def _prices(index, close):
    return pd.DataFrame({"close": close, "volume": 9}, index=index)


def _calendar():
    return pd.Series(_dates("2010-01-21", "2010-02-19", "2010-03-19"),
                     index=pd.period_range("2010-02", periods=3, freq="M"))


def test_rank_is_offset_from_live_month_and_keeps_expiry_day():
    dates = _dates("2010-01-20", "2010-01-21", "2010-01-22")
    assert list(e._names("CL", e._delivery(_calendar(), dates))) == ["CLG2010", "CLG2010", "CLH2010"]
    ranks = e._delivery(_calendar(), dates, 12)
    assert list(e._names("CL", ranks)) == ["CLF2011", "CLF2011", "CLG2011"]
    with pytest.raises(ValueError):
        e._delivery(_calendar(), _dates("2012-05-01"))


def test_roll_holds_one_delivery_on_both_ends_including_signed_wti():
    dates = _dates("2010-01-20", "2010-01-21", "2010-01-22", "2010-01-25")
    x = _prices(dates, [-1, -11, 40, 39])
    following = pd.Series([22, 33, 500, 800], index=dates)
    frame = e._link(x, "CL", e._delivery(_calendar(), dates), "test", following)
    assert frame["roll"].tolist() == [False, False, True, False]
    np.testing.assert_allclose(frame.delta, [np.nan, -10, 7, -1])
    np.testing.assert_allclose(frame.close, x.close)
    assert frame.iloc[2].roll_method == "incoming close on both dates"


def test_absent_or_stale_bridge_is_missing_not_zero_or_an_open_proxy():
    dates = _dates("2010-01-20", "2010-01-21", "2010-01-22")
    x = _prices(dates, [3, 4, 100])
    x["open"], x["high"], x["low"] = 2, 150, 1
    for bridge in (None, pd.Series([99., 50.], index=dates[[0, 2]])):
        f = e._link(x, "CL", e._delivery(_calendar(), dates), "test", bridge)
        assert np.isnan(f.delta.iat[2]) and f.roll.iat[2] and f.roll_method.iat[2] == "omitted"


def test_missing_dates_do_not_bridge_or_compress_sessions():
    dates = _dates("2010-01-19", "2010-01-20", "2010-01-21", "2010-01-22")
    used = dates[[0, 2, 3]]
    x = _prices(used, [1, 2, 3])
    f = e._link(x, "NG", e._delivery(_calendar(), used), "test",
                pd.Series([1., 1., 1.], index=used), dates)
    np.testing.assert_allclose(f.delta, [np.nan, np.nan, 2.])
    assert f.iloc[2].roll
    # A gap in the old and new archives carries no change either.
    y = _prices(_dates("2010-03-01"), [200])
    g = e._link(y, "NG", e._delivery(_calendar(), y.index), "new")
    assert np.isnan(e._combine([f, g]).iloc[-1].delta)


def test_price_matrix_never_takes_thirteenth_as_missing_twelfth():
    matrix = pd.DataFrame({"A": [2., 3.], "C": [10., 20.]})
    np.testing.assert_allclose(e._select(matrix, ["B", "A"]), [np.nan, 3.])


def test_named_contract_lookup_respects_volume_and_common_dates():
    t = _dates("2010-01-20", "2010-01-21", "2010-01-22")
    contracts = {
        "CLG2010": _prices(t, [7., 8., 9.]),
        "CLH2010": _prices(t, [3., 4., 5.]),
        "CLF2011": _prices(t, [80., 81., 83.]),
        "CLG2011": _prices(t, [90., 88., 85.]),
    }
    a, b = e._named_pair(contracts, "CL", _calendar(), t, "test")
    assert a.index.equals(b.index) and a.roll.equals(b.roll)
    np.testing.assert_allclose(a.delta, [np.nan, 1., 1.])
    np.testing.assert_allclose(b.delta, [np.nan, 1., -3.])
    contracts["CLF2011"].loc[t[1], "volume"] = 0
    a, b = e._named_pair(contracts, "CL", _calendar(), t, "test")
    assert a.index.equals(t[[0, 2]]) and b.index.equals(a.index)
    assert a.delta.isna().all() and b.delta.isna().all()


def test_yahoo_deferred_symbol_uses_rank_twelve_across_years():
    dates = _dates("2026-01-16", "2026-01-21")
    cal = pd.Series(_dates("2026-01-20", "2026-02-20"),
                    index=pd.period_range("2026-02", periods=2, freq="M"))
    raw = {"CL=F": _prices(dates, [4, 5]),
           "CLF27.NYM": _prices(dates, [10, 11]),
           "CLG27.NYM": _prices(dates, [15, 18])}
    near, far = e._yahoo_pair("WTI", raw, cal)
    assert far.contract.tolist() == ["CLF2027", "CLG2027"]
    assert np.isnan(near.delta.iat[1]) and far.delta.iat[1] == 3.


def test_twelve_month_archive_rejects_one_leg_mismatch_and_carried_day():
    dates = _dates("2010-01-18", "2010-01-19", "2010-01-20", "2010-01-21")
    ref = pd.DataFrame({"f1": [1, 1, 1], "f2": [2, 2, 2]}, index=dates[1:])
    data = pd.DataFrame({"f1": [1, 4, 1, 1], "f2": [2, 2, 2, 5]}, index=dates)
    assert e._same_day_pair(data, ref, .001).index.equals(dates[[2]])


def test_traded_candles_keep_settlement_but_never_fake_range():
    x = pd.DataFrame({"open": [2, 1, 0], "high": [3, 3, 1], "low": [1, 1, -2],
                      "close": [4, 1, -1]}, index=pd.bdate_range("2010-01-04", periods=3))
    y = e._candles(x)
    assert y.iloc[0][["open", "high", "low"]].isna().all()
    assert y.close.tolist() == [4, 1, -1]
    assert not y.iloc[1:][e.OHLC].isna().any().any()


def test_eex_reverses_old_header_and_rejects_carries_and_conflicts():
    raw = BytesIO()
    with ZipFile(raw, "w") as z:
        z.writestr("root/data/ttf_2010-01-08_h.csv",
                   "date,EOD,EGSI\n2010-01-04 12:00:00,20,9.7694\n"
                   "2010-01-05 12:00:00,20,19.5388\n"
                   "2010-01-06 12:00:00,20,19.5388\n"
                   "2010-01-07 12:00:00,20,29.3082\n")
        z.writestr("root/data/ttf_2010-01-09_h.csv",
                   "date,EGSI,EOD\n2010-01-07 12:00:00,99,39.0776\n"
                   "2010-01-08 12:00:00,99,0\n")

    class Fake:
        def read(self, _):
            return raw.getvalue()

        def stamp(self, *_):
            pass

    x = e._eex_day_ahead(Fake())
    assert x.index.tolist() == [pd.Timestamp("2010-01-05")]
    assert x.close.iat[0] == pytest.approx(2.0)


def test_digest_and_offline_guards(tmp_path):
    store = e.Store(tmp_path, offline=True)
    with pytest.raises(FileNotFoundError):
        store.read("ng1")
    original = b"synthetic"
    (store.raw / "ng1").write_bytes(original)
    (store.raw / "ng1.meta.json").write_text(json.dumps({
        "url": store.urls["ng1"], "sha256": sha256(original).hexdigest()
    }))
    assert store.read("ng1") == original
    (store.raw / "ng1").write_bytes(original + b"bad")
    with pytest.raises(ValueError):
        store.read("ng1")
    with pytest.raises(ValueError):
        e.Store(e.REPO)


def test_vintage_recovery_takes_only_explicit_identical_overlap():
    dated = pd.bdate_range("2001-01-01", periods=1003)
    old = pd.Series(np.arange(1002.), index=dated[:-1])
    current = pd.Series(np.arange(1003.), index=dated).drop(dated[4])
    restored = e._restore(current, old)
    np.testing.assert_array_equal(restored.values, np.arange(1003.))
    with pytest.raises(ValueError):
        e._restore(current, old.iloc[:500])
    old.iloc[-1] += .001
    with pytest.raises(ValueError):
        e._restore(current, old)


def test_whole_cent_gas_only_when_all_reference_legs_are_rounded():
    dates = _dates("2007-10-01", "2009-03-02", "2009-03-03", "2011-03-03")
    official = pd.DataFrame({"f1": 1., "f2": 2., "f4": [4., 4., 4.001, 4.]}, index=dates)
    incoming = pd.DataFrame({"f1": 1.004, "f2": 1.996}, index=dates)
    good = e._same_day_pair(incoming, official, e._eia_tolerance("NG", official))
    assert good.index.equals(dates[[1]])
    assert e._eia_tolerance("RB", official).gt(.0005).all()


def test_holiday_run_drops_only_copied_pair_without_trading_evidence():
    dates = pd.bdate_range("2018-01-01", periods=4)
    x = pd.DataFrame({"f1": 1., "f2": [2., 2., 3., 3.]}, index=dates)
    traded = _prices(dates[[0, 3]], [1., 1.])
    assert e._sessions(x, traded).index.equals(dates[[0, 2, 3]])


def test_gap_splits_segment_even_without_change_of_contract():
    dates = _dates("2018-01-01", "2018-01-02", "2018-01-10")
    x = _prices(dates, [10., 11., 15.])
    f = e._link(x, "TTF", dates.to_period("M"), "feed")
    assert f.segment.tolist() == ["feed", "feed", "feed / 2"]
    assert np.isnan(f.delta.iat[-1]) and not f.roll.iat[-1]


def test_eikon_fourth_is_always_calendar_month_plus_four():
    dates = _dates("2016-12-30", "2017-01-03", "2017-01-04")

    def fake(prices):
        return e._candles(_prices(dates, prices))

    data = {"TTFFM": fake([3, 10, 11]),
            "TTF0117": fake([3, np.nan, np.nan]),
            "TTF0217": fake([7, 10, 11]),
            "TTF0417": fake([10, 20, 30]),
            "TTF0517": fake([16, 18, 20])}
    near, far = e._eikon(data, 1), e._eikon(data, 4)
    np.testing.assert_allclose(near.delta, [np.nan, 3., 1.])
    np.testing.assert_allclose(far.delta, [np.nan, 2., 2.])
    assert far.contract.tolist() == ["TTFJ2017", "TTFK2017", "TTFK2017"]
    data["TTF0117"].loc[dates[0], "close"] = 9.
    with pytest.raises(ValueError):
        e._eikon(data, 1)


def test_generic_front_bridge_requires_traded_incoming_match_on_switch():
    dates = _dates("2010-01-21", "2010-01-22")
    inputs = {"CLH10.NYM": _prices(dates, [7., 12.])}
    front = _prices(dates, [1., 12.])
    x = e._yahoo_front(front, "CL", inputs, _calendar())
    assert x.delta.iat[1] == 5 and x.roll.iat[1]
    for i in (0, 1):
        inputs["CLH10.NYM"].loc[dates[i], "volume"] = 0
        y = e._yahoo_front(front, "CL", inputs, _calendar())
        assert np.isnan(y.delta.iat[1]) and y.roll.iat[1]
        inputs["CLH10.NYM"].loc[dates[i], "volume"] = 5
    inputs["CLH10.NYM"].loc[dates[1], "close"] = 14.
    y = e._yahoo_front(front, "CL", inputs, _calendar())
    assert np.isnan(y.delta.iat[1]) and y.roll.iat[1]


def test_fourth_month_bridge_requires_fourth_month_agreement():
    dates = _dates("2010-01-21", "2010-01-22")
    official = pd.DataFrame({"f4": [10., 14.]}, index=dates)
    earlier = pd.DataFrame({"f4": [10., 14.], "f5": [13., 17.]}, index=dates)
    later = earlier.iloc[0:0]
    x = e._fourth("WTI", official, earlier, later, _calendar())
    assert x.delta.iat[1] == 1 and x.roll.iat[1]
    earlier.loc[dates[0], "f4"] = 8.
    y = e._fourth("WTI", official, earlier, later, _calendar())
    assert np.isnan(y.delta.iat[1]) and y.roll.iat[1]


def test_brent_uses_ice_while_available_and_marks_venue_boundary():
    dates = _dates("2010-01-21", "2010-01-22", "2010-01-25")
    co = {1: _prices(dates[:2], [10., 12.]), 2: _prices(dates[:2], [11., 16.])}
    bz = _prices(dates, [10., 14., 15.])
    bz["open"], bz["low"], bz["high"] = 11., 8., 20.
    x = e._brent_front(co, {"BZ=F": bz}, _calendar())
    np.testing.assert_allclose(x.close, [10., 12., 15.])
    np.testing.assert_allclose(x.open, [11., np.nan, 11.])
    np.testing.assert_allclose(x.delta, [np.nan, 1., np.nan])
    assert x.segment.tolist() == ["ICE archive", "ICE archive", "Yahoo"]
