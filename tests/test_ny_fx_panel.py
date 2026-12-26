import csv
import gzip
import json
from pathlib import Path

import pandas as pd
import pytest

from hybrid import ny_fx
from technicals import data, feeds


def native(root, symbol, values, source):
    folder = root / "bars"
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / (symbol + ".csv")).open("w", newline="") as f:
        rows = csv.writer(f)
        rows.writerow(("date", *feeds.OHLC))
        rows.writerows((d, p, p+1, p-1, p) for d,p in values.items())
    stats = root / "coverage.csv"
    first = not stats.exists()
    with stats.open("a", newline="") as f:
        fields = ("asset", "source", "first", "last", "rows")
        w = csv.DictWriter(f,fields)
        if first:
            w.writeheader()
        w.writerow(dict(asset=symbol, source=source, first=min(values), last=max(values), rows=len(values)))


def test_native_then_synchronous_synthetic_then_official(tmp_path):
    root, cache = tmp_path / "technicals", tmp_path / "hybrid"
    fri, mon, tue, wed, thu = ("2024-03-08","2024-03-11","2024-03-12","2024-03-13","2024-03-14")
    duka = "Dukascopy BID hourly -> 17:00 America/New_York"
    yahoo = "Yahoo chart 60m -> 17:00 America/New_York"
    native(root, "EURUSD", {fri:4.,tue:7.,wed:8.}, duka)
    native(root, "USDJPY", {fri:3.,mon:2.,tue:2.,thu:2.}, yahoo)
    native(root, "EURJPY", {fri:13.}, duka)
    official = {"EURUSD":{fri:5.,mon:2.,tue:3.,wed:7.}, "USDJPY":{fri:3.,mon:3.,tue:3.,thu:3.}}
    p = ny_fx.build(cache,root,["EURJPY","EURUSD","USDJPY"],wed,official,refresh=False)
    eurjpy = p["EURJPY"]
    assert eurjpy[fri] == ny_fx.Bar(13.,14.,12.,13.,ny_fx.DUKA)
    assert eurjpy[mon] == ny_fx.Bar(None,None,None,6.,ny_fx.H10)
    assert eurjpy[tue] == ny_fx.Bar(None,None,None,14.,ny_fx.CROSS)
    assert wed not in eurjpy and thu not in eurjpy
    assert eurjpy == ny_fx.read_panel(cache,"EURJPY")
    assert p["USDJPY"][fri].source == ny_fx.YAHOO
    assert ny_fx.coverage(eurjpy)["h10_ranges"] == [[mon,mon]]
    check = json.loads((cache / "ny17_checks.json").read_bytes())["EURJPY"]
    assert check["matched"] == 2  # H.10 Monday did not validate itself.
    assert set(check) == {"matched","median_abs_bp","p99_abs_bp"}
    # An official withdrawal removes Monday from the cross. Valid NY bars
    # remain usable if the upstream vault is absent on a later run.
    del official["EURUSD"][mon]
    updated = ny_fx.build(cache,tmp_path / "empty",list(p),wed,official,refresh=False)
    assert updated["EURJPY"] == {fri:eurjpy[fri],tue:eurjpy[tue]}


def test_quiet_hour_and_ny_roll_share_the_frozen_computation(tmp_path):
    root, cache = tmp_path / "technicals", tmp_path / "hybrid"
    symbol = "USDINR"
    now = pd.Timestamp("2024-03-12 00:00", tz="UTC")
    # Sunday 17:00 through Monday 16:00 EDT, on the first weekday after DST.
    hours = pd.date_range("2024-03-10 21:00", periods=24, freq="h", tz="UTC")
    q = {name:[2. + i*.1 + delta for i in range(24)]
         for name,delta in (("open",0),("high",.3),("low",-.4),("close",.1))}
    for col in q:
        for i in (5,6,7,23):
            q[col][i]=None
    reply={"chart":{"result":[{"meta":{"symbol":"USDINR=X","exchangeTimezoneName":"UTC"},
           "timestamp":[int(t.timestamp()) for t in hours],
           "indicators":{"quote":[q]}}]}}
    directory = root / "raw" / "yahoo_hour" / symbol
    directory.mkdir(parents=True)
    (directory/"window.json.gz").write_bytes(gzip.compress(json.dumps(reply).encode()))
    frozen = data.clean(data.ny_daily(feeds.yahoo_frame(symbol,root,True)[0],symbol,now,[]),symbol,[])
    result = ny_fx.build(cache,root,[symbol],"2024-03-11",{},refresh=False)[symbol]
    assert len(frozen) == len(result) == 1
    assert result["2024-03-11"] == ny_fx.Bar(*frozen.iloc[0].tolist(),ny_fx.YAHOO)
    assert result["2024-03-11"].close == pytest.approx(q["close"][-2])


def test_exact_h10_runs_split_on_gaps_and_primary_days():
    h, d = ny_fx.Bar(None,None,None,1.,ny_fx.H10), ny_fx.Bar(1.,2.,.5,1.,ny_fx.DUKA)
    p = {"2024-03-08":h,"2024-03-11":h,"2024-03-13":h,"2024-03-14":d,"2024-03-15":h}
    c = ny_fx.coverage(p)
    assert c["h10_ranges"] == [["2024-03-08","2024-03-11"],["2024-03-13","2024-03-13"],["2024-03-15","2024-03-15"]]
    assert (c["ny17_rows"],c["h10_rows"],c["ny17_pct"],c["latest_source"]) == (1,4,20,ny_fx.H10)


def test_native_withdrawal_and_temporary_shorter_file(tmp_path):
    root, cache = tmp_path / "technicals", tmp_path / "hybrid"
    symbol = "EURUSD"
    days = ["2024-03-07", "2024-03-08", "2024-03-11", "2024-03-12", "2024-03-13"]
    provider = "Dukascopy BID hourly -> 17:00 America/New_York"
    native(root, symbol, {day: 2. for day in days}, provider)
    official = {symbol: {day: 3. for day in days}}
    ny_fx.build(cache, root, [symbol], days[-1], official, refresh=False)
    # The vendor has withdrawn Monday, while this snapshot omits both
    # ends of our prior archive. Only the in-range withdrawal is binding.
    native(root, symbol, {days[1]: 4., days[3]: 5.}, provider)
    corrected = ny_fx.build(cache, root, [symbol], days[-1], official, refresh=False)[symbol]
    assert [corrected[d].source for d in days] == [
        ny_fx.DUKA, ny_fx.DUKA, ny_fx.H10, ny_fx.DUKA, ny_fx.DUKA]
    assert corrected[days[3]].close == 5.


def test_refresh_preserves_the_released_ohlc_until_next_technicals_release(tmp_path, monkeypatch):
    root, cache = tmp_path / "technicals", tmp_path / "hybrid"
    symbol, source = "EURUSD", "Dukascopy BID hourly -> 17:00 America/New_York"
    mon, tue, wed = "2005-01-03", "2005-01-04", "2005-01-05"
    native(root, symbol, {mon: 2., tue: 3.}, source)

    def provider_refresh(symbol, root, now, mode):
        assert mode == "refresh"
        # A revision, a withdrawal and a new qualifying bar in one fetch.
        native(root, symbol, {mon: 4., wed: 6.}, source)
        with (root / "coverage.csv").open() as f:
            return list(csv.DictReader(f))[-1], []

    monkeypatch.setattr(data, "get", provider_refresh)
    result = ny_fx.build(cache, root, [symbol], wed, {})[symbol]
    assert {d: b.close for d, b in result.items()} == {mon: 2., tue: 3., wed: 6.}
    # On the next run the matching newly restored release is authoritative.
    updated = ny_fx.build(cache, root, [symbol], wed, {}, refresh=False)[symbol]
    assert {d: b.close for d, b in updated.items()} == {mon: 4., wed: 6.}


def test_non_technicals_pair_retries_primary_after_a_same_day_yahoo_close(tmp_path, monkeypatch):
    symbol, day = "USDDKK", "2026-12-04"
    assert symbol not in feeds.assets()
    root, cache = tmp_path / "technicals", tmp_path / "hybrid"
    backup = ny_fx.Bar(7., 8., 6., 7., ny_fx.YAHOO)
    primary = ny_fx.Bar(7., 9., 6., 8., ny_fx.DUKA)
    ny_fx._write_panel(cache, symbol, {day: backup})
    calls = []
    monkeypatch.setattr(feeds, "fetch_duka", lambda *a: calls.append("primary"))
    monkeypatch.setattr(feeds, "fetch_yahoo", lambda *a: None)
    monkeypatch.setattr(ny_fx, "_hourly_panels", lambda *a, **k: ({day: primary}, False))
    result = ny_fx.build(cache, root, [symbol], day, {})
    assert calls == ["primary"] and result[symbol][day] == primary
    # Once the primary has arrived the same-day replay needs no requests.
    second = ny_fx.build(cache, root, [symbol], day, {})
    assert calls == ["primary"] and second == result


@pytest.mark.parametrize("symbol", ("EURUSD", "USDTWD"))
def test_a_saved_christmas_carry_is_dropped_but_a_dukascopy_session_is_kept(tmp_path, symbol):
    cache = tmp_path / "hybrid"
    bar = lambda p, source: ny_fx.Bar(p, p+.1, p-.1, p, source)
    ny_fx._write_panel(cache, symbol, {
        "2025-12-25": bar(1., ny_fx.DUKA), "2025-12-26": bar(2., ny_fx.YAHOO),
        "2026-01-01": bar(3., ny_fx.YAHOO), "2026-12-24": bar(4., ny_fx.YAHOO),
        "2026-12-25": bar(5., ny_fx.YAHOO)})
    panel = ny_fx.build(cache, tmp_path / "technicals", [symbol], "2026-12-25", {}, refresh=False)[symbol]
    assert sorted(panel) == ["2025-12-25", "2025-12-26", "2026-12-24"]
    assert ny_fx.read_panel(cache, symbol) == panel
