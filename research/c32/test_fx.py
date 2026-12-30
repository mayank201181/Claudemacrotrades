"""Synthetic C32 FX checks. These never fetch or open a market file."""
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest

from research.c32 import fx


def hours(start="2026-03-08 17:00", n=24):
    stamp = pd.date_range(start, periods=n, freq="h", tz=fx.NY).tz_convert("UTC")
    x = 10. + np.arange(n) / 100
    return pd.DataFrame(dict(open=x, high=x + .02, low=x - .01, close=x + .01), index=stamp)


@pytest.mark.parametrize("start, end, utc_hour", [
    ("2026-03-08 17:00", "2026-03-09", 20),
    ("2026-11-01 17:00", "2026-11-02", 21),
])
def test_ny_end_after_dst_change(start, end, utc_hour):
    h = hours(start, 25)
    assert h.index[-2].hour == utc_hour
    x = fx._hour_days(h)
    assert x.index.equals(pd.DatetimeIndex([end]))
    assert x.open.iloc[0] == h.open.iloc[0]
    assert x.close.iloc[0] == h.close.iloc[-2]
    assert x.high.iloc[0] == h.high.iloc[:-1].max()


def test_two_weekend_clocks_and_missing_hour():
    h = hours("2026-03-05 17:00", 119)
    x = fx._hour_days(h.drop(h.index[1]))
    assert x.index.tolist() == list(pd.to_datetime(["2026-03-06", "2026-03-09", "2026-03-10"]))
    assert x.iloc[0, :3].isna().all()
    assert x.iloc[0].close == h.iloc[23].close
    assert x.iloc[1].open == h.iloc[71].open
    assert x.iloc[1].close == h.iloc[94].close
    assert fx._hour_days(h.iloc[:23]).empty


def test_quote_that_never_updated_is_omitted():
    h = hours()
    h.iloc[-1] = h.iloc[-2].close
    assert fx._hour_days(h).empty
    h.iloc[-1] = h.iloc[-2].close + .01
    assert fx._hour_days(h).iloc[0].close == h.iloc[-1].close
    assert fx._hour_days(h.drop(h.index[-2])).empty


def test_invalid_source_and_wick():
    h = hours()
    h.loc[h.index[-1], "high"] = .1
    assert fx._hour_days(h).empty
    a = hours()
    a.loc[a.index[13], "high"] = 100.
    day = fx._hour_days(a)
    assert day.iloc[0, :3].isna().all() and day.iloc[0, 3] == a.iloc[-1, 3]


def test_christmas_and_appended_snapshot_are_excluded():
    assert fx._hour_days(hours("2025-12-24 17:00")).empty
    x = hours("2026-12-23 17:00", 48)
    appended = x.iloc[[23]].copy()
    appended.index += pd.Timedelta(minutes=3)
    assert fx._hour_days(pd.concat([x, appended]).sort_index()).index.tolist() == [fx.END]
    assert fx._hour_days(hours("2026-12-24 17:00")).empty


def test_broker_starts_and_malformed_input():
    a = hours().iloc[:4].copy()
    dates = pd.to_datetime(["2026-03-05 17:00", "2026-03-06 17:00",
                            "2026-03-08 17:00", "2026-12-01 17:00"]).tz_localize(fx.NY)
    a["time"] = [int(t.timestamp()) for t in dates]
    a["volume"] = 1
    x = fx._broker_days(a)
    assert x.index.tolist() == list(pd.to_datetime(["2026-03-06", "2026-03-09"]))
    assert x.open.iloc[1] == a.open.iloc[2]
    with pytest.raises(ValueError, match="Duplicate"):
        fx._broker_days(pd.concat([a, a]))
    a.loc[a.index[0], "time"] += 3600
    with pytest.raises(ValueError, match="stamp"):
        fx._broker_days(a)


def test_minute_candle_cutoff():
    t = pd.date_range("2000-01-02 17:00", periods=1441, freq="min")
    values = np.array([[1, 3, 1, 2]] * len(t))
    values[-2:, 3] = [3, 1]
    day = fx._minute_days(t, values)
    assert day.index.tolist() == [pd.Timestamp("2000-01-03")]
    assert day.iloc[0].tolist() == [1, 3, 1, 3]
    assert fx._minute_days(t[:-61], values[:-61]).empty
    assert fx._minute_days(t[61:], values[61:]).iloc[0, :3].isna().all()


def test_alignment_sign_common_dates_no_fill():
    t = pd.bdate_range("2001-01-01", periods=100)
    ref = pd.Series(np.exp(np.random.default_rng(42).normal(0, .01, len(t)).cumsum()), index=t)
    late = ref.shift(1)
    result = fx._alignment(late, ref, t[0], t[-1])
    assert result["n"] == 96 and result["best_relabel"] == "minus1"
    assert result["corr_minus1"] == pytest.approx(1.)
    assert result["med_abs_gap_bp_minus1"] == pytest.approx(0.)
    assert fx._alignment(ref.shift(-1), ref, t[0], t[-1])["best_relabel"] == "plus1"
    assert fx._alignment(ref, ref, t[0], t[-1])["best_relabel"] == "same"
    with_gap = fx._alignment(late.drop(t[50]), ref, t[0], t[-1])
    assert with_gap["n"] == 92
    thin = fx._alignment(late, ref, t[0], t[20])
    assert thin["n"] > 0 and thin["best_relabel"] == ""
    empty = fx._alignment(pd.Series(dtype=float), ref, t[0], t[-1])
    assert empty["n"] == 0 and np.isnan(empty["corr_same"])


def test_empty_daily_metadata_and_incorrect_identity(tmp_path):
    meta = dict(symbol="CNH=X", instrumentType="CURRENCY", dataGranularity="1d", shortName="USD/CNH")
    path = tmp_path / "USDCNH_1d.json"
    path.write_text(json.dumps({"chart": {"result": [{"meta": meta}]}}))
    assert fx._yahoo(tmp_path, "USDCNH", "1d").empty
    meta["shortName"] = "USD/CNY"
    path.write_text(json.dumps({"chart": {"result": [{"meta": meta}]}}))
    with pytest.raises(ValueError, match="Wrong FX"):
        fx._yahoo(tmp_path, "USDCNH", "1d")


def test_feeds_wont_write_raw_to_checkout():
    assert len(set(fx.PAIRS)) == len(fx.PAIRS) == 21
    assert len(fx.BROKERS) == 14
    with pytest.raises(ValueError, match="outside git"):
        fx._root(Path(__file__).parent)


def test_official_cross_does_not_reuse_missing_usd_fix(tmp_path):
    entries = ["<feed xmlns:k='urn:test'>"]
    for p in ["BRL", "KRW", "TWD", "MYR", "INR"]:
        entries.append(f'<k:Series SERIES_NAME="RXI_N.B.{p}" CURRENCY="{p}">'
                       '<k:Obs OBS_STATUS="A" OBS_VALUE="2" TIME_PERIOD="2001-01-01"/>'
                       '<k:Obs OBS_STATUS="M" TIME_PERIOD="2001-01-02"/></k:Series>')
    with ZipFile(tmp_path / "h10.zip", "w") as z:
        z.writestr("H10_data.xml", "".join(entries) + "</feed>")
    obs = [dict(KEY=f"EXR.D.{c}.EUR.SP00.A", CURRENCY=c, OBS_STATUS="A", UNIT_MULT=0,
                OBS_VALUE=v, TIME_PERIOD=date)
           for date in ["2001-01-01", "2001-01-02"] for c, v in [("USD", 2), ("IDR", 8), ("PHP", 6)]
           if (c, date) != ("USD", "2001-01-01")]
    pd.DataFrame(obs).to_csv(tmp_path / "ecb.csv", index=False)
    out = fx._reference(tmp_path)
    assert out["USDBRL"][1].tolist() == [2]
    assert out["USDIDR"][1].tolist() == [4]
    assert out["USDPHP"][1].tolist() == [3]


def test_yahoo_providers_date_and_intraday_snapshot(tmp_path):
    # British summer time. Midnight London is still the previous UTC day.
    for freq, dates in [("1d", ["2026-06-01 23:00", "2026-06-02 23:00"]),
                        ("1h", ["2026-12-24 21:00", "2026-12-24 21:13", "2026-12-24 22:00"])]:
        meta = dict(symbol="JPY=X", instrumentType="CURRENCY", dataGranularity=freq,
                    shortName="USD/JPY", exchangeTimezoneName="Europe/London")
        stamp = [int(t.timestamp()) for t in pd.to_datetime(dates, utc=True)]
        series = dict(meta=meta, timestamp=stamp,
                      indicators=dict(quote=[{c: [1.] * len(stamp) for c in fx.COLUMNS}]))
        path = tmp_path / f"USDJPY_{freq}.json"
        path.write_text(json.dumps({"chart": {"result": [series]}}))
    assert fx._yahoo(tmp_path, "USDJPY", "1d").index.tolist() == list(
        pd.to_datetime(["2026-06-02", "2026-06-03"]))
    assert fx._yahoo(tmp_path, "USDJPY", "1h").index.tolist() == [
        pd.Timestamp("2026-12-24 21:00", tz="UTC")]


def test_mt5_wall_clock_and_no_zero_volume(tmp_path):
    times = pd.date_range("2000-01-03", periods=25, freq="h", tz="UTC")
    a = pd.DataFrame({"ts": [int(d.timestamp()) for d in times], "open": 1., "high": 2.,
                      "low": .5, "close": 1.1, "tick_volume": 1})
    file = tmp_path / "EURUSD_PS_M1_2000.csv.gz"
    a.to_csv(file, index=False)
    got = fx._mt5(tmp_path, "EURUSD", pd.Timestamp("2000-06-01"))
    assert got.index.tolist() == [pd.Timestamp("2000-01-03")]
    assert got.iloc[0].tolist() == [1., 2., .5, 1.1]
    a.loc[23, "tick_volume"] = 0
    a.to_csv(file, index=False)
    assert fx._mt5(tmp_path, "EURUSD", pd.Timestamp("2000-06-01")).empty


def test_mt4_qhs_skips_daily_proxies_and_reads_minute_grid(tmp_path):
    import struct
    import zstandard
    day = int(pd.Timestamp("2000-01-02", tz="UTC").timestamp() / 86400)
    # Use a zero-filled synthetic dictionary to exercise the binary layout.
    data = bytes(102400)
    (tmp_path / "qhs_xquotes_dictionary_candles.hpp").write_text("0x00," * len(data))
    codec = zstandard.ZstdCompressor(dict_data=zstandard.ZstdCompressionDict(data))
    body, directory = bytearray(4), bytearray()
    for d in range(3):
        raw = np.zeros((1440, 4), dtype="<u4")
        slots = (np.arange(1320, 1440, 60) if d == 0 else
                 np.arange(0, 1320, 60) if d == 1 else [1320])
        raw[slots] = [100000, 120000, 80000, 105000]
        packed = codec.compress(raw.tobytes())
        directory += struct.pack("<HII", day+d, len(packed), len(body))
        body += packed
    struct.pack_into("<I", body, 0, len(body))
    file = tmp_path / "qhs_GBPUSD.qhs4"
    file.write_bytes(body + struct.pack("<I", 3) + directory + bytes(4))
    day = fx._mt4(tmp_path, "GBPUSD", pd.Timestamp("2000-02-01"))
    assert day.index.tolist() == [pd.Timestamp("2000-01-03")]
    assert day.iloc[0].tolist() == [1, 1.2, .8, 1.05]
    file.write_bytes(file.read_bytes()[:-1])
    with pytest.raises(ValueError, match="directory"):
        fx._mt4(tmp_path, "GBPUSD", pd.Timestamp("2000-02-01"))
