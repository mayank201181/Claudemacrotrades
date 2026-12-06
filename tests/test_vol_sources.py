import json
import math
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
from urllib.parse import parse_qs,urlsplit
import struct,lzma,calendar
from vol import source_bars as bars,sources
UTC=timezone.utc
BAR=(1.,1.3,.9,1.2)

def test_sunday_contributes_to_monday_without_inventing_a_session():
    sun=datetime(2026,11,29,tzinfo=UTC);mon=sun+timedelta(days=1)
    path={sun:(1,2,.7,1.2),mon:(1.2,1.3,.9,1.1)}
    assert bars.from_daily(path,sun.date(),mon.date())=={str(mon.date()):(1,2,.7,1.1)}
    assert bars.from_daily({sun:BAR},sun.date(),mon.date())=={}

def test_incomplete_daily_path_never_masquerades_as_full_partial():
    start=datetime(2026,12,2,tzinfo=UTC)
    series={start+timedelta(hours=i):BAR for i in (0,2,3)}
    now=start+timedelta(hours=4,minutes=16)
    assert bars.intraday(series,date(2026,12,1),now) is None
    series[start+timedelta(hours=1)]=BAR
    x=bars.intraday(series,date(2026,12,1),now)
    assert x['as_of_utc'].startswith('2026-12-02T04:00') and x['high']==1.3
    assert bars.intraday(series,date(2026,12,1),now+timedelta(hours=4)) is None

def test_ny_close_dst_and_gap_invalidate_only_range():
    for day,hour in [(date(2026,7,1),21),(date(2026,12,2),22)]:
        end=datetime.combine(day,datetime.min.time(),UTC)+timedelta(hours=hour)
        rec={end-timedelta(hours=i):BAR for i in range(1,25)}
        rec[end-timedelta(hours=24)]=(1.1,2.,.8,1.2)
        assert bars.ny_daily(rec,day,day)[str(day)]==(1.1,2.,.8,1.2)
        del rec[end-timedelta(hours=3)]
        assert bars.ny_daily(rec,day,day)[str(day)]==(None,None,None,BAR[3])
        del rec[end-timedelta(hours=1)]
        assert str(day) not in bars.ny_daily(rec,day,day)

def test_daily_backfill_keeps_overlapping_older_bucket(monkeypatch):
    ends=[]
    def read(sym,iv,end,limit):
        ends.append(end)
        when=(2014,2,28) if end.year==2026 else (2005,1,3)
        return {datetime(*when,tzinfo=UTC):BAR}
    monkeypatch.setattr(bars,'duka',read)
    got=bars.daily_history('EURUSD',date(2005,1,1),date(2026,12,1))
    assert min(got)=='2005-01-03' and len(ends)==2

def test_noon_derived_cross_touches_are_missing(monkeypatch,tmp_path):
    from hybrid import cache
    for s,v in [('USDJPY',150.),('USDKRW',1500.)]:
        cache.store_series(tmp_path,s,{'2025-02-10':v})
        cache.save_meta(tmp_path,s,{'fixing':'12:00 America/New_York'})
    q,meta=sources.noon_cross('KRWJPY',tmp_path,date(2025,1,1),date(2025,12,31))
    assert q['2025-02-10'][:3]==(None,None,None) and math.isclose(q['2025-02-10'][3],.1)
    assert 'H.10' in meta['provider']

def test_never_join_source_identity_or_venue_cut():
    original={'2012-06-26':BAR};new={'2014-01-02':BAR}
    one={'provider':'Dukascopy','fixing':'UTC'}
    two={'provider':'Dukascopy','fixing':'NY17'}
    assert sources.merge_cache(original,one,new,two)==new
    assert sources.merge_cache(original,one,new,one)==original|new

def test_unconfirmed_flat_is_a_close_only_record():
    rows={'1':BAR,'2':(1.2,1.2,1.2,1.2),'3':BAR}
    assert sources.clear_unconfirmed_ranges(rows)==1
    assert rows['2']==(None,None,None,1.2) and rows['1']==BAR

def test_g10_one_orientation_per_pair():
    from itertools import combinations
    syms=sources.fx_universe()
    for a,c in combinations(sources.G10,2):assert int(a+c in syms)+int(c+a in syms)==1

def test_reject_spurious_intraday_end_tick_and_delayed_quotes(monkeypatch):
    base=datetime(2026,12,2,8,tzinfo=UTC);sec=int(base.timestamp())
    def payload(*_,**__):
        vals={k:[v]*3 for k,v in zip(('open','high','low','close'),BAR)}
        return json.dumps({'chart':{'result':[{'meta':{'symbol':'DI','exchangeTimezoneName':'UTC',
             'currentTradingPeriod':{'regular':{'start':sec,'end':sec+8*3600}}},
             'timestamp':[sec,sec+300,sec+397],'indicators':{'quote':[vals]}}]}}).encode()
    monkeypatch.setattr(bars,'get_bytes',payload)
    live,closed=bars.yahoo_open('DI',date(2026,12,1),base+timedelta(minutes=15))
    assert closed is None and live['completed_5min_count']==2
    assert live['as_of_utc'].startswith('2026-12-02T08:10:')
    assert bars.yahoo_open('DI',date(2026,12,1),base+timedelta(hours=2))==(None,None)

def test_local_cash_completion_requires_verified_native_daily_symbol_and_cut(monkeypatch):
    when=datetime(2026,12,2,11,tzinfo=UTC)
    info={'ticker':'^N225','fixing':'Tokyo exchange date'}
    monkeypatch.setattr(bars,'yahoo_open',lambda *args:(None,'2026-12-02'))
    monkeypatch.setattr(bars,'yahoo',lambda *args:({'2026-12-02':BAR},info))
    assert sources.completed_local('N225',info,date(2026,12,1),when)==(None,{'2026-12-02':BAR},'2026-12-02')
    assert sources.completed_local('N225',info,date(2026,12,1),when,'2026-12-02')==(None,{},'2026-12-02')
    monkeypatch.setattr(bars,'yahoo',lambda *args:({'2026-12-02':BAR},{'ticker':'WRONG','fixing':info['fixing']}))
    assert sources.completed_local('N225',info,date(2026,12,1),when)==(None,{},None)
    monkeypatch.setattr(bars,'yahoo',lambda *args:({'2026-12-02':(None,None,None,10.)},info))
    assert sources.completed_local('N225',info,date(2026,12,1),when)==(None,{},None)

def test_same_cut_reread_without_highs_keeps_verified_path_but_only_at_identical_close():
    meta={'provider':'Dukascopy','fixing':'NY'}
    old={'d':(1,1.2,.9,1.1)}
    assert sources.merge_cache(old,meta,{'d':(None,None,None,1.1)},meta)==old
    assert sources.merge_cache(old,meta,{'d':(None,None,None,1.11)},meta)=={'d':(None,None,None,1.11)}


def test_authoritative_fx_panel_replaces_old_values_and_preserves_missing_ranges(tmp_path, monkeypatch):
    from hybrid import cache, ny_fx
    from hybrid.audit_output import validate_fx_coverage
    from vol import engine
    import numpy as np
    import pandas as pd

    pair = "EURUSD"
    hybrid, vol = tmp_path / "hybrid", tmp_path / "vol"
    days = pd.bdate_range("2025-01-06", periods=10).strftime("%Y-%m-%d").tolist()
    panel = {}
    for i, day in enumerate(days):
        close = 1 + i / 1000
        src = ny_fx.H10 if i == 3 else ny_fx.CROSS if i == 6 else ny_fx.DUKA
        ohl = (None,) * 3 if src in (ny_fx.CROSS, ny_fx.H10) else (close, close + .02, close - .02)
        panel[day] = ny_fx.Bar(*ohl, close, src)
    ny_fx._write_panel(hybrid, pair, panel)
    coverage = ny_fx.coverage(panel)
    cache.save_meta(hybrid, pair, dict(as_of=days[-1], fx_history="ny17-v1", fx_coverage=coverage))
    symbols = {pair}
    monkeypatch.setattr(sources, "fx_universe", lambda: symbols)
    monkeypatch.setattr(sources, "MARKETS", {})
    monkeypatch.setattr(sources, "RATES", set())
    monkeypatch.setattr(sources, "METALS", set())
    monkeypatch.setattr(bars, "copper", lambda *args: ({days[-1]: BAR}, {"provider":"test"}))
    sources.write_json(hybrid/"ny17/manifest.json", dict(as_of=days[-1], fx_history="ny17-v1", symbols=list(symbols)))
    sources.write_bars(vol, pair, {"1999-01-05":BAR, **dict.fromkeys(days, BAR)})
    # Saturday, so no live session or external provisional request.
    now = datetime.fromisoformat(days[-1]).replace(tzinfo=UTC) + timedelta(days=1)
    rows = sources.refresh(vol, days[-1], hybrid_cache=hybrid, now=now, workers=1)
    meta = next(r for r in rows if r["symbol"] == pair)
    validate_fx_coverage(meta)
    got = sources.bars_at(vol, pair)
    assert got == {d: tuple(bar[:4]) for d, bar in panel.items()}
    assert meta["fx_coverage"] == coverage and meta["ohlc_rows"] == len(days) - 2
    assert meta["fx_coverage"]["h10_ranges"] == [[days[3], days[3]]]
    assert meta["fixing"].startswith("17:00") and not meta["stale"]
    assert sources.offline_catalog(vol, days[-1]) == rows
    f = engine._book(vol, meta, engine.day(days[-1]))
    windows = engine.outcomes(f, meta, 2)
    assert np.isfinite(windows["classic_rv"]).all()
    assert (~np.isfinite(windows["range"])).tolist() == [
        bool({days[3], days[6]} & set(days[i+1:i+3])) for i in range(len(days)-2)]


def test_independent_range_check_uses_recorded_ny_cut_across_dst(tmp_path, monkeypatch):
    from collections import defaultdict
    from zoneinfo import ZoneInfo
    from vol import verify_ohlc

    pair = "EURUSD"
    ny = ZoneInfo("America/New_York")
    start = datetime(2025, 2, 24, tzinfo=UTC)
    records, daily = [], defaultdict(list)
    for i in range(24 * 85):
        stamp = start + timedelta(hours=i)
        local = stamp.astimezone(ny)
        label = local.date() + timedelta(days=local.hour >= 17)
        if label.weekday() > 4:
            continue
        close = 1 + i / 10000
        high, low = close * (1 + (i % 11) / 100), close * (1 - (i % 13) / 100)
        records.append((stamp.timestamp()*1000, close, high, low, close, 1))
        daily[label].append((close, high, low, close))
    monkeypatch.setattr(verify_ohlc, "SYMBOLS", (pair,))
    tape = ("hourcheck(" + json.dumps(records) + ");").encode()
    bars_by_day = {str(d):(path[0][0], max(v[1] for v in path), min(v[2] for v in path), path[-1][3])
                   for d, path in daily.items()}
    sources.write_bars(tmp_path, pair, bars_by_day)
    sources.write_json(tmp_path/"metadata"/(pair+".json"), {"fx_history":"ny17-v1"})
    checks = verify_ohlc.compare(tmp_path, max(daily), fetch=lambda *a, **kw: tape)
    assert all(row["status"] == "PASS" for row in checks)
    assert next(r for r in checks if r["measure"]=="maximum_absolute_range_gap_pct_of_prior_spot")["observed"] == 0


def test_republication_of_same_service_date_reads_current_official_rate_snapshot(tmp_path, monkeypatch):
    from hybrid import cache
    hybrid, vol = tmp_path / "hybrid", tmp_path / "vol"
    symbol, cutoff = "JP10Y", "2026-12-04"
    monkeypatch.setattr(sources, "fx_universe", lambda: set())
    monkeypatch.setattr(sources, "RATES", {symbol})
    monkeypatch.setattr(sources, "MARKETS", {})
    monkeypatch.setattr(sources, "METALS", set())
    monkeypatch.setattr(bars, "copper", lambda *args: ({cutoff: BAR}, {"provider": "fixture", "fixing": "fixture"}))
    sources.write_json(hybrid / "ny17" / "manifest.json", {"as_of": cutoff, "fx_history": "ny17-v1", "symbols": []})
    meta = {"provider": "Japan Ministry of Finance", "fixing": "Official 15:00 Tokyo", "last_date": cutoff}
    cache.save_meta(hybrid, symbol, meta)
    cache.store_series(hybrid, symbol, {"2026-12-03": 1., cutoff: 2., "2026-12-07": 3.})
    sources.write_bars(vol, symbol, {"2026-12-03": (None,None,None,1.)})
    sources.write_json(vol / "metadata" / (symbol + ".json"), dict(meta, as_of=cutoff, status="ok",
                       last_date="2026-12-03", range_source=sources.NO_RANGE))
    def update():
        rows = sources.refresh(vol, cutoff, hybrid, now=datetime(2026,12,6,tzinfo=UTC), workers=1)
        return next(row for row in rows if row["symbol"] == symbol)
    result = update()
    assert result["last_date"] == cutoff and result["provider"] == meta["provider"]
    assert sources.bars_at(vol,symbol)[cutoff] == (None,None,None,2.)
    cache.store_series(hybrid,symbol,{"2026-12-03": 1.1})
    assert update()["last_date"] == "2026-12-03"
    assert sources.bars_at(vol,symbol) == {"2026-12-03": (None,None,None,1.1)}
