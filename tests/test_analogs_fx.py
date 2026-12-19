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
    # Without a shared close, a gap of exactly two weeks still connects
    # returns. Keep the native date until the mandatory break applies.
    expected = old if weeks <= 2 else end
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


def _rolls(days):
    """Distinct synthetic 17:00 NY closes on both sides of the DST changes."""
    ends = (days + pd.Timedelta(hours=17)).tz_localize(NY).tz_convert("UTC")
    index = ends.repeat(24) - pd.to_timedelta(np.tile(np.arange(24, 0, -1), len(days)), unit="h")
    values = np.random.default_rng(20261219).uniform(1, 1.005, len(index))
    return pd.DataFrame(dict(open=values, high=values+.001, low=values-.001, close=values), index=index)


def test_overlapping_backup_keeps_the_native_history_and_refresh_cursor(monkeypatch, tmp_path):
    end = roll(7)
    days = pd.bdate_range(end=end.tz_convert(NY).date(), periods=5200)
    days_native = days[:-10]
    h = _rolls(days)
    bid = h.iloc[:len(days_native)*24]
    backup = h.iloc[-600*24:] * 1.001
    monkeypatch.setattr(fx, "PAIRS", ("EURUSD",))
    monkeypatch.setattr(fx, "_download", lambda *args: {})
    monkeypatch.setattr(fx, "_native", lambda *args: bid)
    monkeypatch.setattr(fx, "_yahoo", lambda *args: backup)
    got = fx.collect(tmp_path, end)["EURUSD"]
    s = got["series"]
    assert s.index.equals(days)
    np.testing.assert_array_equal(s.loc[:days_native[-1]], bid.close.iloc[23::24])
    np.testing.assert_array_equal(s.iloc[-10:], backup.close.iloc[23::24].tail(10))
    assert f"through {days_native[-1].date()}, then Yahoo" in got["source"]
    assert got["native_n"] == len(days_native) and got["native_last"] == str(days_native[-1].date())
    marker = pd.read_csv(tmp_path / "fx" / "bars" / "EURUSD.csv")
    assert pd.Timestamp(marker.date.iat[0]) == days_native[-1]


@pytest.mark.parametrize("fault", ["cut mismatch", "incomplete overlap"])
def test_continuous_splice_requires_a_verified_joint_close(tmp_path, monkeypatch, fault):
    end = roll(7)
    days = pd.bdate_range(end=end.tz_convert(NY).date(), periods=40)
    h = _rolls(days)
    bid = h.iloc[:-10*24]
    backup = h.copy()
    if fault == "cut mismatch":
        # The hourly median still agrees. Only the final native close disagrees.
        backup.loc[bid.index[-1]] *= 1.03
    else:
        backup = backup.drop(bid.index[-1])
    native(tmp_path, "EURUSD", bid)
    yahoo(tmp_path, "EURUSD", backup, fetched=end)
    got = read(monkeypatch, tmp_path, end)
    assert got["series"].index.equals(days[:-10])
    assert "withheld" in got["source"]


@pytest.mark.parametrize("fault", ["empty", "first", "middle", "last", "mismatch"])
def test_short_native_cannot_be_hidden_by_newer_quotes(tmp_path, monkeypatch, fault):
    end = roll(7)
    days = pd.bdate_range(end=end.tz_convert(NY).date(), periods=40)
    h = _rolls(days)
    old = days[:-10]
    prior = dict(n=len(old), first=str(old[0].date()), last=str(old[-1].date()), symbol="EURUSD",
                 source="Dukascopy BID hourly · 17:00 New York")
    if fault != "empty":
        if fault == "mismatch":
            bid = h * 2
        else:
            i = {"first": 0, "middle": 5, "last": len(old)-1}[fault]
            bid = h.drop(h.index[i*24:(i+1)*24])
        native(tmp_path, "EURUSD", bid)
    yahoo(tmp_path, "EURUSD", h, fetched=end)
    monkeypatch.setattr(fx, "PAIRS", ("EURUSD",))
    with pytest.raises(ValueError, match="EURUSD.*native"):
        fx.collect(tmp_path, end, offline=True, previous={"universe": [prior]})


def test_prior_mixed_tape_protects_the_native_interval_only(tmp_path, monkeypatch):
    from analogs import daily

    end = roll(7)
    days = pd.bdate_range(end=end.tz_convert(NY).date(), periods=50)
    h = _rolls(days)
    native_days = days[:-10]
    bid = h.iloc[:-10*24]
    native(tmp_path, "EURUSD", bid)
    yahoo(tmp_path, "EURUSD", h, fetched=end)
    monkeypatch.setattr(fx, "PAIRS", ("EURUSD",))
    prior = dict(symbol="EURUSD", n=len(days)-2, first=str(days[0].date()), last=str(days[-3].date()),
                 source=f"Dukascopy BID through {native_days[-1].date()}, then Yahoo hourly · 17:00 New York")
    got = fx.collect(tmp_path, end, offline=True, previous={"universe": [prior]})["EURUSD"]
    assert got["series"].index.equals(days)
    # Only the FX input is under test. Exercise the actual index builder
    # with a minimal generated basket on the same clock.
    monkeypatch.setattr(daily.paths, "BASKET", ("SPX",))
    monkeypatch.setattr(daily, "clock", lambda symbol: ("FX", lambda *args: got["expected"]))
    spx = {k: v for k, v in got.items() if k not in ("native_last", "native_n")}
    universe, *_ = daily.prepare({"SPX": spx, "EURUSD": got}, end)
    prior = next(r for r in universe if r["symbol"] == "EURUSD")
    assert prior["native_n"] == len(native_days) and prior["native_last"] == str(native_days[-1].date())
    assert prior["n"] == len(days) and "windows" not in prior
    again = fx.collect(tmp_path, end, offline=True, previous={"universe": [prior]})["EURUSD"]
    pd.testing.assert_series_equal(got["series"], again["series"])
    # The linked source's moving 730-day window must not hide a hole in the native part.
    native(tmp_path, "EURUSD", bid.drop(bid.index[24:48]))
    with pytest.raises(ValueError, match="EURUSD.*native"):
        fx.collect(tmp_path, end, offline=True, previous={"universe": [prior]})


def test_prior_backup_only_can_roll_but_never_advances_native_cursor(tmp_path, monkeypatch):
    end = roll(7)
    days = pd.bdate_range(end=end.tz_convert(NY).date(), periods=10)
    monkeypatch.setattr(fx, "PAIRS", ("EURUSD",))
    monkeypatch.setattr(fx, "_download", lambda *args: {})
    yahoo(tmp_path, "EURUSD", _rolls(days[1:]), fetched=end)
    prior = dict(symbol="EURUSD", n=len(days)-1, first=str(days[0].date()), last=str(days[-2].date()),
                 source="Yahoo hourly · 17:00 New York")
    got = fx.collect(tmp_path, end, previous={"universe": [prior]})["EURUSD"]
    assert got["series"].index.equals(days[1:]) and "native_last" not in got
    assert not (tmp_path / "fx" / "bars" / "EURUSD.csv").exists()


def test_previous_edition_guard_runs_before_derived_books(tmp_path, monkeypatch):
    from analogs import daily

    end = roll(7)
    days = pd.bdate_range(end=end.tz_convert(NY).date(), periods=10)
    cache, out = tmp_path / "cache", tmp_path / "publish"
    index = tmp_path / "index.json"
    prior = dict(symbol="EURUSD", n=len(days)-1, first=str(days[0].date()), last=str(days[-2].date()),
                 source="Dukascopy BID hourly · 17:00 New York")
    index.write_text(json.dumps({"universe": [prior]}))
    yahoo(cache, "EURUSD", _rolls(days), fetched=end)
    monkeypatch.setattr(fx, "PAIRS", ("EURUSD",))
    for module in (daily.markets, daily.rates):
        monkeypatch.setattr(module, "collect", lambda *a, **kw: {})
    monkeypatch.setattr(daily, "generate", lambda *a, **kw: pytest.fail("short FX reached derived stats"))
    with pytest.raises(ValueError, match="EURUSD.*native"):
        daily.run(cache, out, end, offline=True, previous=index)
    assert not out.exists()
