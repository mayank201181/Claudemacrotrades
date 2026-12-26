"""Synthetic calendar, direction, source integrity and causality checks."""
import json
from hashlib import sha256

import numpy as np
import pandas as pd
import pytest

import curves as c


def bars(dates, rows):
    return pd.DataFrame(rows, index=pd.to_datetime(dates), columns=c.OHLC, dtype=float)


def test_signed_wti_expiry_and_prefix():
    x = bars(["2020-04-20", "2020-04-21", "2020-04-22", "2020-04-23"],
             [[2, 4, -7, -5], [-4, 3, -6, -1], [19, 20, 15, 16], [17, 19, 14, 18]])
    eia = pd.DataFrame({"f1": x.close, "f2": [8, 18, 25, 29]})
    y, audit = c.link_front("WTI", x, eia)
    assert y.close.tolist() == [-5, -1, -3, -1]
    assert y.native_close.tolist() == [-5, -1, 16, 18]
    assert y.open.tolist() == [2, -4, 0, -2]
    assert (y.high - y.low).equals(x.high - x.low)
    assert len(audit) == 1 and audit[0]["method"] == "same-day F2"
    assert str(audit[0]["date"]) == "2020-04-22"
    earlier, _ = c.link_front("WTI", x.iloc[:2], eia.iloc[:2])
    pd.testing.assert_frame_equal(y.iloc[:2], earlier)
    # No next-day F2 mark can affect a link made with yesterday's F2.
    eia.loc[x.index[2]:, "f2"] = 987.0
    pd.testing.assert_frame_equal(c.link_front("WTI", x, eia)[0], y)


@pytest.mark.parametrize("market,last", [
    ("WTI", "2026-11-20"), ("NG", "2026-11-25"), ("TTF", "2026-11-27"),
    ("BRENT", "2026-11-30"), ("COPPER", "2026-11-25"),
])
def test_scheduled_termination(market, last):
    d = pd.to_datetime(["2026-11-01", "2026-11-30"])
    assert c.expiries(market, d).tolist() == [pd.Timestamp(last)]


def test_switch_gap_is_not_an_overnight_move():
    data = bars(["2026-11-27", "2026-11-30", "2026-12-01"],
                [[21, 24, 18, 20], [40, 45, 39, 43], [41, 43, 39, 42]])
    y, records = c.link_front("TTF", data)
    assert y.close.tolist() == [20, 23, 22]
    assert records[0]["method"] == "omit switch gap"
    assert y.roll.tolist() == [0, 1, 0]
    # No observed opening and no second settlement means the series must restart.
    data.loc[data.index[1], c.OBSERVED] = np.nan
    z, records = c.link_front("TTF", data)
    assert records[0]["method"] == "reset, no open"
    assert z.break_before.tolist() == [False, True, False]


def test_daily_leg_uses_previous_same_contract():
    data = bars(["2026-11-30", "2026-12-01"],
                [[68, 73, 67, 69], [85, 86, 84, 85]])
    incoming = data.copy()
    incoming.loc[data.index[0], c.OHLC] = [81, 83, 80, 82]
    y, records = c.link_front("BRENT", data, listed=incoming)
    assert y.close.tolist() == [69, 72]
    assert records[0]["method"] == "dated leg"
    incoming.loc[data.index[1], "high"] += 1
    y, records = c.link_front("BRENT", data, listed=incoming)
    assert y.close.tolist() == [69, 69]
    assert records[0]["method"] == "omit switch gap"


def test_metal_session_is_ny_clock_and_rejects_missing_first_hours():
    def day(start, hours=23):
        t = pd.date_range(start, periods=hours, freq="h", tz=c.NY).tz_convert("UTC")
        return pd.DataFrame(dict(open=100, high=102, low=95, close=101), index=t)
    h = pd.concat([day("2026-01-08 18:00"), day("2026-07-08 18:00"),
                   day("2026-11-02 20:00", 21), day("2026-11-26 18:00", 19)])
    x = c.spot_sessions(h)
    assert x.close_utc.dt.hour.tolist() == [22, 21, 22, 18]
    assert x.open.notna().tolist() == [True, True, False, True]
    assert x.index[0] == pd.Timestamp("2026-01-09")
    assert x.index[-1] == pd.Timestamp("2026-11-27")


def test_central_bank_publication_is_later_than_observation():
    ix = pd.to_datetime(["2026-12-16", "2026-12-17"])
    for market, expected in (("AU10", "2026-12-18 04:00"), ("UK10", "2026-12-17 13:00"),
                             ("JP10", "2026-12-17 01:00"), ("DE2", "2026-12-16 16:30")):
        x = c.rates_close(market, {market: pd.Series([2.0, 2.5], index=ix)})
        assert (x.available_utc > x.close_utc).all()
        assert x.available_utc.iloc[0] == pd.Timestamp(expected, tz="UTC")
        y = c.finish(market, x)
        assert y.quality.eq("close").all() and y.open.isna().all()
        assert y.break_before.tolist() == [1, 0]


def test_missing_or_invalid_range_no_invention():
    ix = ["2026-01-08", "2026-01-09", "2026-01-19"]
    x = bars(ix, [[5, 7, 3, 5], [4, 4, 4, 4], [9, 10, 8, 11]])
    x["close_utc"] = x["available_utc"] = c.utc(x.index, c.NY, 900)
    x["source"] = "synthetic"
    z = c.finish("US10", x)
    assert z.close.tolist() == [5, 4, 11]
    assert z.quality.tolist() == ["ohlc", "close", "close"]
    assert z.high.isna().tolist() == [False, True, True]
    assert z.break_before.tolist() == [1, 0, 1]


def test_offline_verifies_exact_response_hash(tmp_path):
    cache = c.PublicCache(tmp_path, offline=True)
    url = c.YAHOO + "test"
    with pytest.raises(FileNotFoundError):
        cache.get("US10", "test", url)
    p = tmp_path / "raw" / sha256(url.encode()).hexdigest()
    p.parent.mkdir()
    p.write_bytes(b"test")
    p.with_suffix(".json").write_text(json.dumps({"url": url, "sha256": sha256(b"test").hexdigest()}))
    assert cache.get("US10", "test", url) == b"test"
    p.write_bytes(b"bad")
    with pytest.raises(ValueError, match="hash"):
        cache.get("US10", "test", url)
    with pytest.raises(ValueError, match="outside"):
        c.PublicCache(c.REPO / "example")


def test_full_synthetic_build_handles_seams_and_all_16_series():
    days = pd.bdate_range("2001-01-01", periods=5200)
    data = {"US2": pd.DataFrame({k: 4.0 for k in (2, 5, 10, 30)}, index=days)}
    for m in ("US5", "US10", "US30"):
        data[m] = pd.DataFrame(dict(open=3.9, high=4.1, low=3.8, close=4.0), index=days)
    for m in ("DE2", "DE10", "JP10", "UK10", "AU10"):
        data[m] = pd.Series([1., 2.], index=days[:2])
    for m in c.METALS:
        ix = pd.date_range("2026-07-08 18:00", periods=23, freq="h", tz=c.NY).tz_convert("UTC")
        data[m] = pd.DataFrame(dict(open=50., high=51., low=49., close=50.), index=ix)
        data[m + "_fix"] = pd.Series([51., 50.], index=days[:2])
    for m, start in c.CURRENT_FIRST.items():
        t = pd.Timestamp(start)
        prior = pd.Timestamp("2026-11-25") if m in ("NG", "COPPER") else t - pd.offsets.BDay(1)
        dates = [prior, t]
        data[m] = bars(dates, [[20., 23., 18., 21.], [40., 43., 39., 42.]]).assign(volume=100.)
        data[m + "_leg"] = bars(dates, [[38., 41., 36., 39.], [40., 43., 39., 42.]])
    panel, audit = c.build(data)
    assert panel.market.nunique() == 16
    assert len(audit) == 5 and audit.method.eq("dated leg").all()
    assert panel.loc[panel.market.eq("GOLD"), "break_before"].tolist() == [1, 0, 1]
    assert not panel.duplicated(["market", "date"]).any()
    assert panel.available_utc.ge(panel.close_utc).all()
