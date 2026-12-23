"""The provider's backward cursor is exclusive. A retry must reach the wire."""
from datetime import datetime, timedelta
import gzip
import json
from urllib.parse import parse_qs, urlsplit

import pandas as pd
import pytest

from scripts.trendlabels import trendlabels as tl
from technicals import daily, data, feeds


END = pd.Timestamp("2026-12-14T22:00:00Z")  # incident cut
NOW = END + pd.Timedelta(minutes=15)
DAY = str(END.date())
PREV = str((END - pd.offsets.BDay()).date())
SYMBOL = "EURUSD"


def test_exclusive_cursor_retries_a_warm_head_in_the_same_hour(tmp_path, monkeypatch):
    wire = []
    # Keep the warm window short. A second, historical request is not necessary.
    data.atomic_csv(pd.DataFrame({"date": [PREV]}), tmp_path / "bars/EURUSD.csv")

    def request(url, **_):
        cursor = int(parse_qs(urlsplit(url).query)["last_update"][0])
        wire.append(cursor)
        stamps = pd.date_range(end=END, periods=25, freq="h")
        if len(wire) == 1:
            stamps = stamps[:-2]  # publisher omitted the most recent hour
        rows = [[int(t.timestamp()*1000), 1., 1.02, .99, 1., 1]
                for t in [END - pd.Timedelta(days=27), *stamps] if t.timestamp()*1000 < cursor]
        return ("a45(" + json.dumps(rows) + ");").encode()

    monkeypatch.setattr(feeds.transport, "get_bytes", request)
    for n in (1, 2):
        feeds.fetch_duka(SYMBOL, tmp_path, NOW, "refresh")
        assert len(wire) == n
        frame = feeds.duka_frame(SYMBOL, tmp_path)
        sessions = data.ny_daily(frame, SYMBOL, NOW, [])
        assert (pd.Timestamp(DAY) in sessions.index) == (n == 2)
        assert wire[-1] == int(END.timestamp() - 1)*1000
        assert END not in frame.index


def _row(s, day, kind="spot_fx", group="FX G10"):
    return dict(asset=s, last=day, expected=DAY, state_last=day, reason="",
                status="fresh" if day == DAY else "stale",
                instrument_type=kind, asset_class=group)


def test_retry_updates_complete_manifest_but_only_refetches_late_symbols(tmp_path, monkeypatch):
    initial = [_row("DXY", DAY, "index"), _row(SYMBOL, PREV), _row("GBPUSD", PREV)]
    asked = []

    def refresh(root, now, mode, symbols, workers):
        assert now == NOW and mode == "refresh"
        asked.append(symbols)
        return [_row(s, DAY) for s in symbols]

    monkeypatch.setattr(daily.SHARED, "pause", lambda *_: None)
    monkeypatch.setattr(data, "run", refresh)
    receipt = daily.retry_late(initial, tmp_path, NOW, 3)
    assert asked == [[SYMBOL, "GBPUSD"]]
    assert receipt["requested"] == [2] and receipt["current"] == 3
    merged = pd.read_csv(tmp_path / "coverage.csv")
    assert len(merged) == 3 and merged.state_last.eq(DAY).all()


def test_late_futures_cohort_is_retried_then_published_as_late(tmp_path, monkeypatch):
    rows = [_row(SYMBOL, DAY), _row("CPER", DAY, "etf", "Commodities"),
            _row("WTI", PREV, "continuous_front_future", "Commodities")]
    calls = []

    def refresh(*args, **kwargs):
        symbols = kwargs.get("symbols")
        calls.append(symbols)
        return [row for row in rows if not symbols or row["asset"] in symbols]

    monkeypatch.setattr(daily.SHARED, "pause", lambda *_: None)
    monkeypatch.setattr(data, "run", refresh)
    out = daily.retry_late(rows, tmp_path, NOW, 1)
    assert calls == [["WTI"], ["WTI"]]
    # A cohort that stays late is published with its own stale dates, never an aborted release.
    assert out["late_cohorts"] == ["front futures"] and out["current"] == 2


def test_acquisition_grace_is_local_and_bounded_across_dst(monkeypatch):
    for period in [END, END - pd.Timedelta(weeks=20)]:
        now = period.tz_convert(tl.NY).replace(hour=17, minute=7)
        delays = []

        class Clock(datetime):
            @classmethod
            def now(cls, tz):
                return now.astimezone(tz) + timedelta(seconds=sum(delays))

        with monkeypatch.context() as m:
            m.setattr(tl.dt, "datetime", Clock)
            m.setattr(tl.time, "sleep", delays.append)
            assert tl.acquisition_time().astimezone(tl.NY).minute == 15
        assert delays == [8 * 60]


def _cache(path, result, when):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(json.dumps({"chart": {"result": [result]}}).encode()))
    path.with_suffix("").with_suffix(".fetched").write_text(str(int(when.timestamp())))


def test_overnight_heads_are_observed_then_replaced_by_settled_history(tmp_path):
    symbol = "WTI"
    meta = dict(symbol=feeds.yahoo_ticker(symbol), exchangeTimezoneName=tl.NY.key)
    head = tmp_path / "raw/yahoo_day/WTI/warm.json.gz"
    dates = [int(pd.Timestamp(d, tz=tl.NY).timestamp()) for d in (PREV, DAY)]
    daily = dict(meta=meta, timestamp=dates,
                 indicators={"quote": [{k: [3., 9.] for k in feeds.OHLC}]})
    _cache(head, daily, NOW)
    body, _ = feeds.yahoo_frame(symbol, tmp_path, False)
    assert str(body.index[-1].date()) == PREV
    hourly = dict(meta=dict(meta, dataGranularity="1h"),
                  timestamp=[int(t.timestamp()) for t in pd.date_range(end=END, periods=24, freq="h")],
                  indicators={"quote": [{k: [4.] * 23 + [11.] for k in feeds.OHLC}]})
    hourly["meta"].update(exchangeName="NYM", shortName="Crude Oil Jan 27")
    prior = END - pd.Timedelta(days=3)
    hourly["timestamp"].extend(int(t.timestamp()) for t in pd.date_range(end=prior, periods=24, freq="h")[:-1])
    for column in hourly["indicators"]["quote"][0].values():
        column.extend([3.] * 23)
    _cache(tmp_path / "raw/yahoo_overnight/WTI" / f"{DAY}.json.gz", hourly, NOW)
    body, _ = feeds.yahoo_frame(symbol, tmp_path, False)
    assert str(body.index[-1].date()) == PREV
    contract = tl.dated_contract(hourly["meta"])
    leg = feeds.contract_file(tmp_path, symbol, DAY, contract)
    _cache(leg, dict(hourly, meta=dict(hourly["meta"], symbol=contract)), NOW)
    body, _ = feeds.yahoo_frame(symbol, tmp_path, False)
    assert body.loc[DAY, "close"] == 4 and body.attrs["tail_note"] == tl.PROVISIONAL
    leg.write_bytes(b"corrupt optional tail")
    body, _ = feeds.yahoo_frame(symbol, tmp_path, False)
    assert str(body.index[-1].date()) == PREV
    _cache(head, daily, NOW + pd.Timedelta(days=1))
    body, _ = feeds.yahoo_frame(symbol, tmp_path, False)
    assert body.loc[DAY, "close"] == 9


@pytest.mark.parametrize("s", ["ASX200", "SX5E"])
def test_cash_index_blank_revision_never_erases_a_proven_close(tmp_path, monkeypatch, s):
    target, _ = data.clock(s, NOW)
    dates = pd.bdate_range(end=target, periods=130)
    daily = pd.DataFrame({"close": range(11, len(dates) + 11)}, index=dates).astype(float)
    daily["open"] = daily.close
    daily["high"] = daily.close + 1
    daily["low"] = daily.close - 1
    monkeypatch.setattr(feeds, "fetch_yahoo", lambda *a: None)
    monkeypatch.setattr(feeds, "verified_last_close", lambda *a, **kw: None)
    monkeypatch.setattr(feeds, "yahoo_frame", lambda *a: (daily.copy(), None))
    prior, _ = data.get(s, tmp_path, NOW, "refresh")
    assert prior["status"] == "fresh"
    data.atomic_csv(pd.DataFrame([prior]), tmp_path / "coverage.csv")
    daily.loc[target, feeds.OHLC if s == "ASX200" else ["close"]] = float("nan")
    refreshed, _ = data.get(s, tmp_path, NOW, "refresh")
    assert refreshed["status"] == "fresh" and "prior completed" in refreshed["reason"]
    mismatched = daily.copy()
    mismatched.loc[target, "high"] = 99.
    assert not feeds.previous_cash_bar(s, tmp_path, target, mismatched)
    data.atomic_csv(pd.DataFrame([dict(prior, source="other")]), tmp_path / "coverage.csv")
    assert not feeds.previous_cash_bar(s, tmp_path, target, daily)
    data.atomic_csv(pd.DataFrame([dict(prior, expected=PREV)]), tmp_path / "coverage.csv")
    assert not feeds.previous_cash_bar(s, tmp_path, target, daily)
    data.atomic_csv(pd.DataFrame([prior]), tmp_path / "coverage.csv")
    assert data.get(s, tmp_path, NOW, "replay")[0]["status"] == "stale"


def test_a_us_fund_keeps_its_close_when_yahoo_blanks_it_in_the_evening(tmp_path, monkeypatch):
    # From 20:00 New York the day's bar has no close, but the quote stamped at the end of the session still has it.
    monkeypatch.setattr(feeds, "fetch_yahoo", lambda *a: None)
    now = END + pd.Timedelta(hours=4)
    at = lambda day, hour: int(pd.Timestamp(f"{str(day)[:10]} {hour}", tz=tl.NY).timestamp())  # noqa: E731
    dates = pd.bdate_range(end=DAY, periods=130)
    closes = [100. + n % 7 for n in range(len(dates))]
    bars = dict(open=closes, high=[c + 1 for c in closes], low=[c - 1 for c in closes], close=closes[:-1] + [None])
    meta = dict(symbol="GLD", exchangeTimezoneName=tl.NY.key, instrumentType="ETF", regularMarketPrice=closes[-1] + .5,
                regularMarketTime=at(DAY, "16:00"),
                currentTradingPeriod={"regular": {"start": at(DAY, "09:30"), "end": at(DAY, "16:00")}})
    head = tmp_path / "raw/yahoo_day/GLD/warm.json.gz"
    chart = dict(meta=meta, timestamp=[at(d, "09:30") for d in dates], indicators={"quote": [bars]})
    _cache(head, chart, now)
    row, _ = data.get("GLD", tmp_path, now, "refresh")
    assert (row["status"], row["last"]) == ("fresh", DAY)
    assert pd.read_csv(tmp_path / "bars/GLD.csv").close.iloc[-1] == closes[-1] + .5
    _cache(head, dict(chart, meta=dict(meta, regularMarketTime=at(DAY, "15:59"))), now)   # still a trade of the session
    assert data.get("GLD", tmp_path, now, "refresh")[0]["last"] == PREV


def test_expired_deadline_publishes_late_cohort(tmp_path, monkeypatch):
    rows = [_row(SYMBOL, DAY), _row("WTI", PREV, "continuous_front_future", "Commodities")]
    monkeypatch.setattr(daily.SHARED, "remaining", lambda: 0)
    monkeypatch.setattr(data, "run", lambda *a, **k: pytest.fail("no retry without budget"))
    out = daily.retry_late(rows, tmp_path, NOW, 1)
    assert out["late_cohorts"] == ["front futures"] and out["requested"] == []
