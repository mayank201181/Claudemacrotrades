"""C06 regression checks. No transport, chart account or stored market series."""
import datetime as dt
import json
from urllib.error import HTTPError

import numpy as np
import pandas as pd
import pytest

from technicals import h4, h4_digest

SEED = 20261216
DAY = pd.Timestamp(dt.datetime.strptime(str(SEED), "%Y%m%d"), tz="UTC")
NY = "America/New_York"
HOUR = pd.Timedelta(hours=1)


def tape(index):
    rng = np.random.default_rng(SEED)
    series = np.cumsum(rng.random(len(index))) + 1
    return pd.DataFrame({k: series for k in ("open", "high", "low", "close")}, index=index)


def test_fx_closed_hours_cannot_enter_history_or_age(monkeypatch):
    # Yahoo sometimes prints a Friday 17:00 New York candle or an off-hour tail.
    stamps = pd.date_range(DAY - pd.Timedelta(weeks=8), DAY, freq="h")
    loc = stamps.tz_convert(NY).tz_localize(None)
    cash = stamps[(loc + 7 * HOUR).weekday < 5]
    raw = tape(cash)
    asset = {"id": "EURUSD", "group": "FX G10"}
    expected = h4.four_hour(raw, DAY)
    contaminated = raw.copy()
    for t in stamps[(loc.weekday == 4) & (loc.hour == 17)]:
        contaminated.loc[t] = raw.loc[:t].iloc[-1]
    contaminated.loc[cash[-4] - HOUR / 2] = raw.iloc[-5]
    monkeypatch.setattr(h4, "hourly", lambda sym: (contaminated.sort_index(), DAY, sym))
    result = h4.one(asset, DAY)
    assert result["bars"] == len(expected)
    assert result["trend"] == h4.trend_states(expected, "fx")


def test_ny_grid_restarts_on_both_dst_sundays():
    # Derive DST dates from the time-zone database. Markets reopen after each clock change.
    span = pd.date_range(DAY - pd.Timedelta(weeks=52), DAY, freq="h")
    ny = span.tz_convert(NY)
    offsets = np.array([stamp.utcoffset().total_seconds() for stamp in ny])
    transitions = ny[np.r_[False, offsets[1:] != offsets[:-1]]]
    assert len(transitions) == 2
    for change in transitions:
        reopen = change.replace(hour=17)
        raw = tape(pd.date_range(reopen, periods=24, freq="h").tz_convert("UTC"))
        bars = h4.four_hour(raw, raw.index[-1] + HOUR)
        assert list(bars.index.tz_convert(NY).hour) == [21, 1, 5, 9, 13, 17]
        assert bars.close.tolist() == raw.close.iloc[3::4].tolist()


def test_missed_equity_session_is_stale_even_inside_the_overnight_allowance(monkeypatch):
    local = DAY.tz_convert("Asia/Bangkok").replace(hour=17)
    stamp = local - pd.Timedelta(days=1)
    raw = tape(pd.date_range(end=stamp-HOUR, periods=24*20, freq="h").tz_convert("UTC"))
    monkeypatch.setattr(h4, "hourly", lambda sym: (raw, stamp, sym))
    asset = {"id": "SET", "group": "Indices"}
    assert h4.one(asset, stamp + HOUR)["current"]
    assert not h4.one(asset, local + 4*HOUR)["current"]


def test_symbol_and_granularity_checked_before_grouping(monkeypatch):
    tick = int(DAY.timestamp())
    q = {k: [1] for k in ("open", "high", "low", "close")}
    meta = {"symbol": "JPY=X", "shortName": "USD/JPY", "dataGranularity": "1h"}
    fixture = {"meta": meta, "timestamp": [tick], "indicators": {"quote": [q]}}
    monkeypatch.setattr(h4, "get_json", lambda _: {"chart": {"result": [fixture]}})
    assert h4.hourly("USDJPY=X")[-1] == meta["symbol"]
    with pytest.raises(ValueError):
        h4.hourly("EURUSD=X")
    meta["dataGranularity"] = "1d"
    with pytest.raises(ValueError):
        h4.hourly("USDJPY=X")


def test_h4_error_output_omits_provider_text_and_marks_refusals(monkeypatch):
    def failed(sym):
        if sym.startswith("EUR"):
            raise HTTPError("https://example.invalid", 403, "fixture marker", {}, None)
        raise ValueError("fixture marker")

    monkeypatch.setattr(h4, "hourly", failed)
    doc = h4.build(now=DAY, assets=[{"id": "EURUSD"}, {"id": "USDJPY"}], workers=1)
    assert doc["errors"]["EURUSD"] == "source_blocked"
    assert "fixture marker" not in json.dumps(doc)


def test_digest_dates_every_current_bar_and_distinguishes_flags():
    cut = (DAY - 2*HOUR).isoformat()
    row = dict(current=True, last_bar_end_utc=cut, confluence={"strength": 0, "fresh_s1": 1})
    text = h4_digest.render({"assets": {"EURUSD": row}, "errors": {"SKIP": "source_blocked"}}, {})
    assert cut[:16].replace("T", " ") in text
    assert "fresh flips" not in text.lower() and "SKIP" in text
    assert "COMEX" in text
