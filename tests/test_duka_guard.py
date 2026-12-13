"""Synthetic quotes only. No downloads in these tests."""
import calendar
from datetime import date, datetime, timedelta, timezone
import gzip
import json
import lzma
from urllib.parse import unquote

import pandas as pd
import pytest

from hybrid import cnh, cnh_repair, duka_guard as guard, fx_bridge, ny_fx
from scripts import cnh_audit, ny17_parity
from technicals import data, feeds
from vol import source_bars, sources

UTC = timezone.utc
SYMBOL = "USDCNH"
DAY = "2024-04-09"
END = datetime(2024, 4, 9, 21, tzinfo=UTC)
HOURS = [END - timedelta(hours=i) for i in range(24, 0, -1)]
BASE = 2 ** 3
ALIEN = BASE * 10


def candle(x):
    return (x, x*1.005, x*.995, x)


def chart():
    return [[int(t.timestamp()*1000), *candle(ALIEN if i in (1, 9, 23) else BASE), 1]
            for i, t in enumerate(HOURS)]


def hourly(symbol, drop=(), wrong=False):
    scale = {"EUR": 1.25, "GBP": 1.5, "USD": 1, "AUD": .5}[symbol[:3]]
    bar = candle(scale * (BASE if symbol.endswith("CNH") else 1) * (1.1 if wrong else 1))
    meta = dict(symbol="CNH=X" if symbol == SYMBOL else symbol+"=X",
                shortName=symbol[:3]+"/"+symbol[3:], dataGranularity="1h")
    stamps = [int(t.timestamp()) for i,t in enumerate(HOURS) if i not in drop]
    q = {k:[v]*len(stamps) for k,v in zip(feeds.OHLC,bar)}
    result = dict(meta=meta, timestamp=stamps, indicators=dict(quote=[q]))
    return json.dumps(dict(chart=dict(result=[result]))).encode()


def binary(anomaly):
    first = END.replace(day=1,hour=0)
    period = calendar.monthrange(first.year,first.month)[1]*24
    records = []
    for i in range(period):
        stamp = first + timedelta(hours=i)
        value = (ALIEN if anomaly and stamp == HOURS[-1] else BASE)*100000
        records.append(cnh_repair.RECORD.pack(i*3600, value, value, value-10, value+10, 1))
    return lzma.compress(b"".join(records))


def install(monkeypatch, *, missing=(), wrong="", archive=None):
    urls = []
    def fetch(url, timeout):
        urls.append(url)
        if ".bi5" in url:
            if archive:
                return archive
            raise TimeoutError()
        key = unquote(url.split("?")[0].split("/")[-1])[:-2]
        key = SYMBOL if key == "CNH" else key
        return hourly(key, missing if key == SYMBOL else (), key == wrong)
    monkeypatch.setattr(cnh_repair, "get_bytes", fetch)
    return urls


def test_guard_rejects_foreign_level_bounds_jumps_and_inactive():
    assert guard.reason(SYMBOL, *candle(ALIEN)) == "level"
    assert guard.reason("EURUSD", BASE, BASE*3, BASE, BASE) == "range"
    assert guard.reason("EURUSD", BASE, BASE-1, BASE-2, BASE) == "bounds"
    assert guard.reason("EURUSD", *candle(BASE), previous=BASE*10) == "jump"
    assert guard.reason("EURUSD", BASE, BASE, BASE, None) == "invalid"
    assert not guard.reason("XAUUSD", *candle(ALIEN))
    rows = chart()[::-1]
    rows[1][-1] = 0
    with guard.capture() as events:
        assert len(guard.chart(SYMBOL, rows)) == 20
    assert events == [dict(id=SYMBOL, date=DAY, reason="level", source="chart", action="quarantine")]


def test_no_inactive_or_rejected_prices_in_new_or_restored_raw_cache(monkeypatch, tmp_path):
    file = tmp_path / "raw" / "duka" / SYMBOL / "warm.json.gz"
    rows = chart()
    rows[2][-1] = 0
    wire = ("a45("+json.dumps(rows)+");").encode()
    monkeypatch.setattr(feeds.transport,"get_bytes",lambda *a,**kw:wire)
    for restore in (False, True):
        if restore:
            feeds.rawsave(file,wire)
        else:
            feeds.fetch(source_bars.DUKA,file)
        with guard.capture() as events:
            f = feeds.duka_frame(SYMBOL,tmp_path)
        assert f.close.isna().sum() == 4
        assert len(events) == 1 and events[0]["date"] == DAY
        safe = json.loads(gzip.decompress(file.read_bytes())[4:-2])
        assert all(safe[i][1:] == [0]*5 for i in (1, 2, 9, 23))
        assert data.ny_daily(f,SYMBOL,pd.Timestamp(END),[]).empty
        assert not any(str(ALIEN) in str(v) for v in events[0].values())


def test_guard_all_legacy_chart_and_bi5_readers(monkeypatch):
    wire = ("a45("+json.dumps(chart())+");").encode()
    monkeypatch.setattr(source_bars,"get_bytes",lambda *a,**kw:wire)
    monkeypatch.setattr(cnh,"get_bytes",lambda *a,**kw:wire.replace(b"a45(",b"a43chart("))
    day = date.fromisoformat(DAY)
    with guard.capture() as events:
        assert len(source_bars.duka(SYMBOL,"1HOUR",END,24)) == 21
        with pytest.raises(ValueError,match="Incomplete"):
            cnh.chart_block(day,day)
        noon = [int(END.replace(hour=16).timestamp()*1000),*candle(ALIEN),1]
        assert not fx_bridge.duka_open([noon],day,day,SYMBOL)
    assert len(events) == 1
    blob = binary(True)
    monkeypatch.setattr(source_bars,"get_bytes",lambda *a,**kw:blob)
    with guard.capture() as events:
        assert DAY not in cnh.ny_close(2024,4,blob)
        assert HOURS[-1] not in source_bars.cn_month(2024,4)
    assert len(events) == 1 and events[0]["source"] == "bi5"


def test_native_bi5_cross_checked_and_labelled(monkeypatch):
    urls = install(monkeypatch,archive=binary(False))
    with guard.capture() as events:
        got = cnh_repair.verified(SYMBOL,[DAY])
    assert got[DAY][-1] == BASE
    assert events[0]["action"] == "verified_bi5"
    assert any(url.startswith("https://datafeed.dukascopy.com/") and "/2024/03/" in url for url in urls)


def test_strict_cut_and_two_quotes_no_carry(monkeypatch):
    install(monkeypatch,missing=(22,))
    assert cnh_repair.verified(SYMBOL,[DAY]) == {}
    close = cnh_repair.verified(SYMBOL,[DAY],allow_close_only=True)
    assert close == {DAY:(None,None,None,BASE)}
    install(monkeypatch,missing=(23,))
    assert not cnh_repair.verified(SYMBOL,[DAY],allow_close_only=True)
    install(monkeypatch,wrong="GBPCNH")
    assert not cnh_repair.verified(SYMBOL,[DAY])
    install(monkeypatch,archive=binary(True))
    with guard.capture() as events:
        assert cnh_repair.verified("AUDCNH",[DAY])[DAY][-1] == BASE/2
    assert events[0]["action"] == "verified_cross"


def test_replay_and_repair_across_private_stores(tmp_path,monkeypatch):
    technicals,hybrid,vol = (tmp_path/k for k in ("t","h","v"))
    old = {DAY:ny_fx.Bar(*candle(ALIEN),ny_fx.DUKA)}
    ny_fx._write_panel(hybrid,SYMBOL,old)
    sources.write_bars(vol,SYMBOL,{DAY:old[DAY][:4]})
    csv_file = technicals / "bars" / (SYMBOL+".csv")
    csv_file.parent.mkdir(parents=True)
    csv_file.write_text("date,open,high,low,close\n"+DAY+","+",".join(map(str,old[DAY][:4]))+"\n")
    report = cnh_audit.inspect(technicals,hybrid,vol)
    assert all(report[tab][SYMBOL]["bad_close"] == [DAY] for tab in ("Technicals","Hybrid NY17","Vol"))
    assert not sources.bars_at(vol,SYMBOL)
    assert not ny_fx.read_panel(hybrid,SYMBOL)
    assert not ny_fx.build(hybrid,technicals,[SYMBOL],DAY,{},refresh=False)[SYMBOL]
    urls = install(monkeypatch)
    with guard.record(technicals,SYMBOL) as events:
        guard.note(SYMBOL,DAY,"level","chart")
        assert cnh_repair.load(technicals,SYMBOL,events,refresh=True)[DAY] == candle(BASE)
    urls.clear()
    panel = ny_fx.build(hybrid,technicals,[SYMBOL],DAY,{},refresh=False)[SYMBOL]
    assert panel == {DAY:ny_fx.Bar(*candle(BASE),ny_fx.YAHOO)}
    assert ny17_parity.check_symbol(SYMBOL,panel,csv_file,DAY)["native_quarantined"] == 1
    checked = ny_fx.build(hybrid,tmp_path/"absent",[SYMBOL],DAY,{},refresh=False)
    assert checked[SYMBOL] == panel
    assert not urls
    with pytest.raises(ValueError,match="retained an impossible"):
        ny17_parity.check_symbol(SYMBOL,old,csv_file,DAY)


def test_distinct_peer_must_be_observed_at_the_exact_cut(tmp_path, monkeypatch):
    install(monkeypatch)
    peer = tmp_path / "raw" / "duka" / "AUDCNH" / "window.json.gz"
    rows = [[int(t.timestamp()*1000), *candle(BASE*.5),1] for t in HOURS]
    feeds.rawsave(peer, ("a45("+json.dumps(rows[:-1])+");").encode())
    assert cnh_repair._peer_cuts(tmp_path, SYMBOL, [DAY]) == {}
    feeds.rawsave(peer, ("a45("+json.dumps(rows)+");").encode())
    with guard.record(tmp_path,SYMBOL) as events:
        guard.note(SYMBOL,DAY,"level","chart")
        fixed = cnh_repair.load(tmp_path,SYMBOL,events,refresh=True)
    assert fixed == {DAY:candle(BASE)}
    assert events[0]["action"] == "verified_yahoo"
    with guard.record(tmp_path,SYMBOL) as events:
        assert cnh_repair.load(tmp_path,SYMBOL,events,refresh=False) == fixed
    assert not cnh_repair.verified(SYMBOL,[DAY],peer_cut={DAY:BASE*.6})
    with guard.capture() as events:
        assert cnh_repair.verified("AUDCNH",[DAY],peer_cut={DAY:BASE})
    assert events[0]["action"] == "verified_yahoo"


def test_old_cross_cannot_hide_an_unverified_session(tmp_path):
    cache, tech = tmp_path/"cache", tmp_path/"tech"
    for symbol, level in (("AUDUSD",.5),(SYMBOL,BASE),("AUDCNH",ALIEN)):
        ny_fx._write_panel(cache,symbol,{DAY:ny_fx.Bar(*candle(level),ny_fx.DUKA)})
    prices = {"AUDCNH":{DAY:BASE/2}}
    panels = ny_fx.build(cache,tech,["AUDUSD",SYMBOL,"AUDCNH"],DAY,prices,refresh=False)
    assert panels["AUDCNH"] == {}
    assert DAY in panels[SYMBOL] and DAY in panels["AUDUSD"]


def test_technicals_overlay_requires_full_hours_and_replays_offline(tmp_path,monkeypatch):
    from technicals import fx_tail, publish

    prior = "2024-04-08"
    path = tmp_path/"bars"/(SYMBOL+".csv")
    path.parent.mkdir(parents=True)
    first = prior+","+",".join(map(str,candle(BASE-1)))
    path.write_text("date,open,high,low,close\n"+first+"\n")
    row = dict(asset=SYMBOL,last=prior,source="Dukascopy BID hourly -> 17:00",asset_class="FX Asia/EM")
    now = pd.Timestamp(END) + pd.Timedelta(minutes=1)
    with guard.record(tmp_path,SYMBOL):
        guard.note(SYMBOL,DAY,"level","chart")
    urls = install(monkeypatch)
    fx_tail.offshore([row],tmp_path,now,refresh=True)
    assert row["state_rows"] == 2 and row["status"] == "fresh"
    assert row["last"] == prior and row["state_last"] == DAY
    assert publish.load_frames(tmp_path,row)["D"].loc[DAY].tolist() == list(candle(BASE))
    urls.clear()
    fx_tail.offshore([row],tmp_path,now,refresh=False)
    assert not urls
    (tmp_path/"duka_verified"/(SYMBOL+".json")).unlink()
    install(monkeypatch,missing=(1,))
    fx_tail.offshore([row],tmp_path,now,refresh=True)
    assert row["state_last"] == prior and row["status"] == "stale"
    assert row["state_rows"] == 1
