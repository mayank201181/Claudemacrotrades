"""Generated hourly fixtures. No network access or recorded market quotes."""
import json
from urllib.error import HTTPError

import numpy as np
import pandas as pd
import pytest

from analogs import fx


NY = "America/New_York"
SEED = 20261215
YEAR = SEED // 10000


def roll(month):
    """First Monday in the fixture month, after the weekend clock transition."""
    start = pd.Timestamp(year=YEAR, month=month, day=1)
    day = pd.offsets.Week(weekday=0).rollforward(start)
    return (day + pd.Timedelta(hours=17)).tz_localize(NY).tz_convert("UTC")


def hours(end):
    idx = pd.date_range(end=end, periods=25, freq="h")[:-1]
    v = np.random.default_rng(SEED).uniform(1, 1.005, len(idx))
    return pd.DataFrame(dict(open=v, high=v+.001, low=v-.001, close=v), index=idx)


def native(cache, symbol, frame, file="page", inactive=None):
    rows = [[int(t.timestamp())*1000, *values, int(i != inactive)]
            for i, (t, *values) in enumerate(frame.itertuples(name=None))]
    body = b"a45(" + json.dumps(rows).encode() + b");"
    fx.feeds.rawsave(cache / "fx" / "raw" / "duka" / symbol / f"{file}.json.gz", body)


def yahoo(cache, symbol, frame, *, fetched, interval="60m", identity=None):
    path = cache / "fx" / "raw" / "yahoo_hour" / symbol / "page.json.gz"
    meta = dict(symbol=identity or fx.feeds.yahoo_ticker(symbol), instrumentType="CURRENCY",
                dataGranularity=interval, exchangeTimezoneName="UTC")
    values = {k: [float(v) if pd.notna(v) else None for v in frame[k]] for k in fx.feeds.OHLC}
    result = dict(meta=meta, timestamp=[int(t.timestamp()) for t in frame.index],
                  indicators={"quote": [values]})
    fx.feeds.rawsave(path, json.dumps({"chart": {"result": [result]}}).encode())
    path.with_suffix("").with_suffix(".fetched").write_text(str(int(fetched.timestamp())))


def read(monkeypatch, cache, now, symbol="EURUSD"):
    monkeypatch.setattr(fx, "PAIRS", (symbol,))
    monkeypatch.setattr(fx.transport, "get_bytes", lambda *a, **k: pytest.fail("offline request"))
    return fx.collect(cache, now, offline=True)[symbol]


def test_direct_universe():
    assert {"EURUSD", "AUDJPY", "USDJPY", "USDCNH", "USDKRW", "USDTWD",
            "USDIDR", "USDMYR", "USDINR", "USDBRL", "USDZAR"} <= set(fx.PAIRS)
    assert not set(fx.PAIRS) & ({"DXY"} | fx.feeds.FX_METALS)
    majors = [a for a in fx.PAIRS if {a[:3], a[3:]} <= fx.feeds.G10]
    assert len({frozenset((a[:3], a[3:])) for a in majors}) == 45


@pytest.mark.parametrize("month,utc_hour", [(1, 22), (7, 21)])
def test_clock_partial_cut_and_weekend(tmp_path, monkeypatch, month, utc_hour):
    end = roll(month)
    assert end.hour == utc_hour
    h = hours(end)
    native(tmp_path, "EURUSD", h.iloc[::-1])
    before = read(monkeypatch, tmp_path, end-pd.Timedelta(seconds=1))
    day = end.tz_convert(NY).tz_localize(None).normalize()
    assert before["series"].empty and before["issue"]
    assert before["expected"] == str((day-pd.offsets.BDay()).date())
    result = read(monkeypatch, tmp_path, end)
    assert result["expected"] == str(day.date())
    assert result["group"] == result["calendar"] == "FX" and result["unit"] == "%"
    assert result["name"] == "EUR/USD" and "17:00" in result["source"]
    s = result["series"]
    assert list(s.index) == [day] and s.iloc[0] == h.close.iloc[-1]


def test_no_quiet_fill_or_revised_inactive_hour(tmp_path, monkeypatch):
    end = roll(1)
    h = hours(end)
    native(tmp_path, "EURUSD", h)
    native(tmp_path, "EURUSD", h.iloc[[7]], file="warm", inactive=0)
    h.iloc[9] = np.nan
    yahoo(tmp_path, "EURUSD", h, fetched=end)
    result = read(monkeypatch, tmp_path, end)
    assert result["series"].empty and "24-hour" in result["issue"]


@pytest.mark.parametrize("fault", ["partial", "missing", "daily", "other", "misaligned", "bounds"])
def test_reject_bad_hourly_feed(tmp_path, monkeypatch, fault):
    end = roll(7)
    h = hours(end)
    if fault == "misaligned":
        h.index = h.index + pd.Timedelta(minutes=1)
    if fault == "bounds":
        h.loc[h.index[4], "high"] = 0
    yahoo(tmp_path, "USDINR", h,
          fetched=end-pd.Timedelta(seconds=int(fault == "partial")),
          interval="1d" if fault == "daily" else "60m",
          identity="EURUSD=X" if fault == "other" else None)
    if fault == "missing":
        (tmp_path / "fx/raw/yahoo_hour/USDINR/page.fetched").unlink()
    result = read(monkeypatch, tmp_path, end+pd.Timedelta(days=1), "USDINR")
    assert result["series"].empty and result["issue"]


def test_wrong_native_identity_uses_whole_hourly_backup(tmp_path, monkeypatch):
    end = roll(7)
    h = hours(end)
    native(tmp_path, "USDJPY", h*2)
    yahoo(tmp_path, "USDJPY", h, fetched=end)
    result = read(monkeypatch, tmp_path, end, "USDJPY")
    assert result["source"].startswith("Yahoo")
    assert result["series"].iat[-1] == h.close.iat[-1]


@pytest.mark.parametrize("weeks,observations", [(1, 1), (2, 1), (3, 2)])
def test_only_disjoint_source_epochs(tmp_path, monkeypatch, weeks, observations):
    end = roll(7)
    old = end-pd.Timedelta(weeks=weeks)
    native(tmp_path, "USDTHB", hours(old))
    yahoo(tmp_path, "USDTHB", hours(end), fetched=end)
    result = read(monkeypatch, tmp_path, end, "USDTHB")
    s = result["series"]
    assert len(s) == observations and s.index.is_unique and s.index.is_monotonic_increasing
    expected = old if weeks == 1 else end
    assert s.index[-1].date() == expected.tz_convert(NY).date()
    assert ("then" in result["source"]) == (weeks == 3)


def test_host_refusal_stops_requests_and_excludes_diagnostics(tmp_path, monkeypatch):
    monkeypatch.setattr(fx, "PAIRS", ("EURUSD", "GBPUSD"))
    calls = []

    def reject(symbol, *args, **kwargs):
        calls.append(symbol)
        raise HTTPError("https://example.invalid", 403, "fixture", {}, None)

    monkeypatch.setattr(fx.feeds, "fetch_yahoo", reject)
    monkeypatch.setattr(fx.feeds, "fetch_duka", reject)
    result = fx.collect(tmp_path, roll(7))
    assert calls == ["EURUSD", "EURUSD"]
    for row in result.values():
        assert row["series"].empty and "source_blocked" in row["issue"]
        assert "example.invalid" not in row["issue"]


def test_public_hourly_refresh_and_stale_expected_date(tmp_path, monkeypatch):
    end = roll(7)
    monkeypatch.setattr(fx, "PAIRS", ("EURUSD",))
    calls = []

    def bid(pair, root, now, mode):
        calls.append(("native", mode))
        native(tmp_path, pair, hours(end))

    def backup(pair, root, now, mode, *, hourly):
        assert hourly
        calls.append(("hourly", mode))
        yahoo(tmp_path, pair, hours(end), fetched=now)

    monkeypatch.setattr(fx.feeds, "fetch_duka", bid)
    monkeypatch.setattr(fx.feeds, "fetch_yahoo", backup)
    initial = fx.collect(tmp_path, end)["EURUSD"]
    later = fx.collect(tmp_path, end+pd.Timedelta(days=1))["EURUSD"]
    assert sorted(calls) == sorted((p, m) for p in ("native", "hourly") for m in ("backfill", "refresh"))
    pd.testing.assert_series_equal(initial["series"], later["series"])
    assert later["expected"] > str(later["series"].index[-1].date())
