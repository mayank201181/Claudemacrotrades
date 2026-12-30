"""D11 observed market series. Normalized panels stay in the ignored .work cache.

Adapted from D10 b02281d and the CMT routine in D05 5c360926.
Oil histories and delivery changes are built in t07_inputs.py.
"""
from datetime import date, datetime
import csv
from io import TextIOWrapper
from hashlib import sha256
import json
import re
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd

from sources import CACHE, CODE, OUTPUT, WORK, C12, END, NY, DAILY, SPOT, FULL, FUT, verify

# Git-pinned public parsers, never a checkout of a data branch.
sys.path.insert(0, str(C12))
import fx
import tff
tff.CACHE = CACHE
CONTRACTS = {"USDJPY": "097741", "EURUSD": "099741", "AUDUSD": "232741",
             "DXY": "098662", "US2Y": "042601", "US10Y": "043602",
             "SPX": "13874A", "VIX": "1170E1", "USDCNH":"082744"}
MANAGED = {"Brent": "06765T", "WTI":"067651", "HO":"022651", "HG":"085692"}
LAST = date(2026, 12, 21)
PUBLISHED = date(2026, 12, 23)


def disaggregated(path):
    """Outright managed-money futures, by report date (including historical backfill)."""
    out = {}
    with ZipFile(path) as z:
        name, = z.namelist()
        with TextIOWrapper(z.open(name), encoding="latin-1") as stream:
            for r in csv.DictReader(stream):
                code = r["CFTC_Contract_Market_Code"].strip()
                if code not in MANAGED.values():
                    continue
                d = datetime.strptime(r["As_of_Date_In_Form_YYMMDD"].strip(), "%y%m%d").date()
                if d > LAST:
                    continue
                a, b, oi = (tff.integer(r[col]) for col in ("M_Money_Positions_Long_All",
                              "M_Money_Positions_Short_All", "Open_Interest_All"))
                assert r["FutOnly_or_Combined"].strip() == "FutOnly"
                assert oi > 0 and max(a, b) <= oi and (d, code) not in out
                out[d, code] = a, b, oi
    return out


def positions():
    """C12 publication clock. Match each contract to the report available on the observation date."""
    # Rebuild C12's panel before extending its date and market universe.
    tff.LAST = date(2026, 12, 14)
    # Restore the original seven-market set before verifying the C12 pins.
    tff.MARKETS = {k: v for k, v in tff.MARKETS.items() if k in fx.BANKS}
    c12 = tff.archives(True)
    tff.publication_dates(c12, True, False)
    tff.MARKETS.update(CONTRACTS)
    tff.LAST = LAST
    panel = {}
    for f in sorted(CACHE.glob("tff*.zip")):
        panel.update(tff.annual(f))
    panel.update({k: v for k, v in tff.annual(CACHE / "back.zip").items() if k[0] < tff.FIRST})
    assert all(panel[k] == v for k, v in c12.items())
    assert sum(k[1] == "082744" for k in panel) == 5
    # CNH futures traded intermittently and do not appear in the two latest
    # weekly reports. Include only the contracts actually listed in that check.
    del tff.MARKETS['USDCNH']
    assert tff.weekly(CACHE / "financial_lf121626.htm", date(2026,12,16), panel) == date(2026,12,18)
    assert tff.weekly(CACHE / "financial_lf122126.htm", LAST, panel) == PUBLISHED
    backfill = disaggregated(CACHE / "mmback.zip")
    panel.update({k: v for k, v in backfill.items() if k[0] < tff.FIRST})
    for f in sorted(CACHE.glob("mm20*.zip")):
        mm = disaggregated(f)
        assert all(d.year == int(f.stem[-4:]) for d, _ in mm)
        panel.update({k: v for k, v in mm.items() if k[0] >= tff.FIRST})
    # C12's weekly calendar is the release proxy for other CFTC reports.
    clock = pd.read_csv(C12 / "tff_calendar.csv", index_col=0)
    out = []
    for asset, code in (CONTRACTS | MANAGED).items():
        tape = []
        for (d, contract), (long, short, oi) in sorted(panel.items()):
            if contract != code:
                continue
            if d < tff.FIRST:
                released = tff.BACKFILL
            elif d == date(2026, 12, 16):
                released = date(2026, 12, 18)
            elif d == LAST:
                released = PUBLISHED
            else:
                field = "usable_dxy_ny" if asset == "DXY" else "usable_ny"
                released = date.fromisoformat(clock.at[d.isoformat(), field])
                # The 3 Apr 2019 CFTC correction affected these added contracts,
                # per special.htm in market_sources.csv.
                if d == date(2019, 3, 26) and code in {"095741", "043602", "13874A", "1170E1", "088691"}:
                    released = date.fromisoformat(clock.at[d.isoformat(), "updated"])
                    assert released == date(2019, 4, 3)
            tape.append((pd.Timestamp(d), pd.Timestamp(released), long - short, long, short, oi))
        # Use only previously released history for the rank and preceding weekly comparison.
        s = pd.DataFrame(tape, columns=["report", "released", "net", "long", "short", "oi"]).set_index("report")
        assert s.index.is_unique
        for release in sorted(s.released.unique()):
            public = s[s.released <= release]
            d = public.index[-1]
            if public.released.iloc[-1] != release:
                continue
            if d.date() < tff.FIRST:
                continue
            pool = public[public.index > d - pd.DateOffset(years=3)]
            if d.date() >= date(2026, 12, 16):  # Wednesday replaces Monday within the same week for the rank.
                pool = pool[pool.index != pd.Timestamp("2026-12-14")]
            values = pool.net.tolist()
            prev = len(values) > 1 and 4 <= (d - pool.index[-2]).days <= 10
            out.append(dict(asset=asset, contract=code, report=d, released=release,
                            long=pool.long.iat[-1], short=pool.short.iat[-1], oi=pool.oi.iat[-1],
                            z3=(values[-1]-np.mean(values))/np.std(values, ddof=1)
                            if len(values) >= 52 and max(values) > min(values) else None,
                            net=values[-1], pctile=tff.percentile(values), rank_n=len(values),
                            change=values[-1] - values[-2] if prev else None))
    p = pd.DataFrame(out)
    p = pd.concat([p, p[p.asset=="US10Y"].assign(asset="ZN")], ignore_index=True)
    assert (p.report < p.released).all() and p.released.max().date() == PUBLISHED
    assert not p.duplicated(["asset", "released"]).any()
    assert not p.report.eq(pd.Timestamp("2026-12-15")).any()
    p.to_csv(OUTPUT / "positions.csv.tmp", index=False)
    (OUTPUT / "positions.csv.tmp").replace(OUTPUT / "positions.csv")
    return p


def h10(cc):
    xml = ZipFile(CACHE / "h10.zip").read("H10_data.xml").decode()
    tag = "RXI_N.B." + cc
    segment = xml.split(f'SERIES_NAME="{tag}"', 1)[1].split("</kf:Series>", 1)[0]
    raw = re.findall(r'OBS_VALUE="([0-9.]+)" TIME_PERIOD="([0-9-]+)"', segment)
    x = pd.Series({pd.Timestamp(d): float(v) for v, d in raw}).sort_index().loc["1989":END]
    assert x.min() > 0 and x.index[-1] <= END
    return x


def ohlc(name):
    """OANDA bar stamped at 17:00 NY OPEN, mapped to next civil day in NY."""
    files = sorted(CACHE.glob(f"OANDA_{name}_*.parquet"))
    assert len(files) == (2 if name == "USDCNH" else 3)
    bars = pd.concat([pd.read_parquet(f) for f in files]).sort_values("time")
    t = pd.to_datetime(bars.time, unit="s", utc=True).dt.tz_convert(NY)
    assert t.dt.hour.eq(17).all() and t.dt.minute.eq(0).all()
    bars.index = t.dt.tz_localize(None).dt.normalize() + pd.Timedelta(days=1)
    bars = bars[bars.index.weekday < 5].loc[:END]
    assert bars.index.is_unique
    return bars


def cmt():
    """C12 and D09 Treasury constant maturities, extended to the cutoff."""
    body = ZipFile(CACHE / 'h15.zip').read('H15_data.xml')
    tsy = pd.read_csv(CACHE / 'tsy2026.csv', index_col='Date', parse_dates=['Date'],
                      date_format='%m/%d/%Y').sort_index().loc[:END]
    for n in (2,10):
        key = f'SERIES_NAME="RIFLGFCY{n:02d}_N.B"'.encode()
        raw = body.split(key, 1)[1].split(b'</kf:Series>', 1)[0]
        pairs = re.findall(r'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"',
                           raw.decode())
        fed = pd.Series({pd.Timestamp(d): float(v) for v,d in pairs}).sort_index().loc['1984':END]
        newest = tsy[str(n) + ' Yr'].dropna()
        overlap = newest.index.intersection(fed.index)
        assert len(overlap) >= 200 and np.allclose(newest[overlap], fed[overlap], atol=.01)
        x = newest.combine_first(fed)
        assert x.index[-1] == END
        yield f'US{n}Y', x


def quote(key, tz=None):
    r, = json.loads((CACHE / (key+'.json')).read_text())['chart']['result']
    m = r['meta']
    name = key.split('_')[0]
    expected = (SPOT | DAILY).get(name, name+'=X')
    assert m['symbol'] == (name if name.endswith('.NYM') else expected)
    zone = tz or m['exchangeTimezoneName']
    t = pd.to_datetime(r.get('timestamp',[]), unit='s', utc=True).tz_convert(zone).tz_localize(None)
    v = pd.Series(r['indicators']['quote'][0].get('close',[]), index=t, dtype=float)
    return m, v


def taiwan():
    base = pd.read_csv(CACHE / 'taiex_long.csv', parse_dates=['date'],index_col='date')
    assert base.source.eq('TWSE').all()
    tw = json.loads((CACHE / 'tw202612.json').read_text())
    assert tw['stat']=='OK' and tw['fields'][-1]=='Closing Index'
    recent = pd.Series({pd.Timestamp(a[0]):float(a[-1].replace(',','')) for a in tw['data']}).loc[:END]
    assert recent.index[-1] == END
    assert base.close.loc['2026-12':].equals(recent.loc[:base.index[-1]])
    return recent.combine_first(base.close)


def save(name, x, note):
    assert x.index.is_unique and x.index.is_monotonic_increasing and x.index[-1] <= END
    assert x.index.equals(x.index.normalize()) and np.isfinite(x).all()
    path=OUTPUT / (name+'.csv')
    tmp = path.with_suffix('.csv.tmp')
    x.rename_axis('date').rename('value').to_csv(tmp, float_format='%.12g')
    tmp.replace(path)
    print(name,len(x), x.index[0].date(), x.index[-1].date(), x.tail(2).to_list(),flush=True)
    return dict(asset=name, source=note, start=x.index[0].date(), end=x.index[-1].date(),
                n=len(x), last=x.iloc[-1], stale_days=(END-x.index[-1]).days,
                sha256=sha256(path.read_bytes()).hexdigest())


CHECK = pd.date_range('2026-12-22', END)
BROKER_HOLS = pd.to_datetime(['2016-12-26', '2017-01-02', '2022-12-26'])


def daily(name):
    """Cash close in exchange time or continuous unadjusted futures quote."""
    meta, x = quote(name)
    x.index = x.index.normalize()
    stamp = pd.Timestamp(meta['regularMarketTime'], unit='s', tz='UTC').tz_convert(meta['exchangeTimezoneName'])
    assert stamp.date() == END.date() and x.index.is_unique
    final = meta['regularMarketPrice']
    note = 'Yahoo ' + DAILY[name]
    if name in ('HSCEI', 'KOSPI'):
        # Hong Kong half session, full Seoul session. No propagation of the prior close.
        assert stamp.hour >= (12 if name == 'HSCEI' else 15)
        assert pd.isna(x.at[END]) or abs(x.at[END]-final) < .01
        note += ' incl. dated regularMarketPrice at ' + stamp.isoformat()
        x.at[END] = final
    if name == 'CSI300':
        d = pd.read_parquet(CACHE/'CSI300.parquet')
        assert d.source.eq('baostock').all() and not d.is_suspended.any()
        x = d.set_index(pd.to_datetime(d.date)).close.sort_index().loc['2005-04-08':END]
        assert x.notna().all() and abs(x.iloc[-2] - meta['chartPreviousClose']) < .001
        note = 'Baostock 000300.SH from launch, Yahoo verifies 23 and 24 Dec'
    assert abs(x.at[END] - final) < .01
    if name in FUT or name == 'DXY':
        _, t = quote(name+'_tail',NY)
        assert abs(t.loc[str(END.date())].dropna().iloc[-1] - final) < .001
        note += ', final early close quote on 24 Dec'
    if name in ('Brent', 'HO', 'WTI'):
        # Early-close generic feeds switched the last bar ahead of expiration.
        # Keep the prompt contract that traded on both sides of the move.
        sym = {'Brent':'BZG27.NYM', 'HO':'HOF27.NYM', 'WTI':'CLG27.NYM'}[name]
        named, out = quote(sym,NY)
        out.index = out.index.normalize()
        assert out.reindex(CHECK).notna().all()
        assert np.allclose(out.loc[CHECK[:-1]], x.loc[CHECK[:-1]],rtol=0,atol=1e-5)
        assert pd.Timestamp(named['regularMarketTime'],unit='s',tz='UTC').date() == END.date()
        assert abs(out.at[END]-named['regularMarketPrice']) < .0001
        if name=='Brent':
            _, second=quote('BZH27.NYM',NY)
            second.index=second.index.normalize()
            assert abs(second.at[END]-x.at[END])<.001 and abs(out.at[END]-x.at[END])>.01
        x.at[END]=out.at[END]
        note += ' replaced with named '+sym+' for 24 Dec to hold delivery fixed'
    if name == 'ZN':
        # Fill additional genuine sessions from a dated contract archive. Require
        # the same overlapping settlements both before and after each run.
        ty = pd.read_csv(CACHE/'TY.csv', index_col='date', parse_dates=['date'])
        days = pd.to_datetime(['2010-04-02','2012-04-06','2012-10-29','2012-10-30',
                               '2015-04-03','2016-10-10','2016-11-11'])
        leg = ty.loc[days]
        assert leg.volume.gt(0).all() and leg.high.gt(leg.low).all()
        assert x.reindex(days).isna().all() and leg.ret1.ne(0).all()
        for d in days:
            neighbors = x.dropna()
            j = neighbors.index.searchsorted(d)
            before, after = neighbors.index[j-1:j+1]
            assert ty.loc[before:after, 'front'].nunique() == 1
            assert np.allclose(ty.settle.loc[[before,after]],neighbors.loc[[before,after]],
                               atol=.00006,rtol=0)
        tick_price = (leg.settle*64).round()/64
        assert np.allclose(tick_price, leg.settle, atol=.00006,rtol=0)
        x = x.combine_first(tick_price)
        note += '. Seven matched sessions from the dated TY archive, rounded to 1/64'
    if name == 'DXY':
        # Missing rather than explicitly null on two US equity sessions.
        # Two dated uploads of the same spot series agree on both prices.
        days = pd.to_datetime(['2016-10-10','2016-11-11'])
        sp = pd.read_csv(OUTPUT/'SPX.csv', parse_dates=['date'],index_col='date')
        assert sp.loc['1990':].index.difference(x.dropna().index).equals(days)
        for f in ['dxy_ref0.csv','dxy_ref4.csv']:
            archive = pd.read_csv(CACHE/f, index_col=0, parse_dates=[0],
                                  date_format='%m/%d/%Y').sort_index()
            assert archive.index.is_unique and archive.High.loc[days].gt(archive.Low.loc[days]).all()
            assert archive.Price.loc[days].to_list() == [96.93,99.06]
            delta = (archive.Price - x).abs().loc['2016'].dropna()
            assert len(delta)==251 and delta.median()<.001
        x = x.combine_first(archive.Price.loc[days])
        note += '. Dated spot index archive fills 10 Oct and 11 Nov 2016'
    if name == 'KOSPI':
        a = pd.read_csv(CACHE/'kospi_long.csv',index_col='date',parse_dates=['date']).kospi
        assert a.index[-1] == CHECK[0] - pd.Timedelta(days=1)
        assert ((a/x-1).abs().dropna().loc['2022':] < 1e-6).all()
        x = a.combine_first(x.loc[CHECK[0]:])
        note = 'Naver through 21 Dec, '+note
    if name == 'HSCEI':
        # The four storm closures in 2012 onward have no cash session.
        x = x.loc['2011-01-01':]
        closed = x[x.isna() & (x.index.weekday < 5)].index
        assert closed.equals(pd.to_datetime(['2013-08-14','2016-08-02','2016-10-21','2017-08-23']))
    x = x.loc[:END]
    # Keep a ledger of the raw blank slots, including weekend and holiday rows.
    # Non-holiday gaps are masked by window in the consuming modules.
    x[x.isna()].rename_axis('date').to_csv(OUTPUT/(name+'_blank.csv'),header=['value'])
    x = x.dropna().round({'HG':4, 'DXY':3, 'ZN':7, 'HO':4, 'CSI300':4, 'SOX':3}.get(name,2))
    if name in ('HO','WTI','Brent'):
        note += '. T07 builds its historical panel from dedicated front and second contracts'
    return x, note


def currency(name):
    if name in ('USDMYR','USDIDR','USDINR','USDSGD','USDKRW'):
        fixes = pd.read_csv(CACHE/'cross.csv',parse_dates=['TIME_PERIOD'])
        f = fixes.pivot(index='TIME_PERIOD',columns='CURRENCY',values='OBS_VALUE').sort_index()
        x = (f[name[-3:]] / f.USD).loc[:END]
        assert x.notna().all()
        return x, 'ECB same-day reference cross, both legs from EXR against EUR'
    _, s = quote(name,NY)
    tail = s[(s.index.hour==16) & (s.index.minute==0) & (s.index.weekday<5)].loc['2026-12-01':]
    tail.index = tail.index.normalize()
    assert tail.index.equals(pd.bdate_range('2026-12-01',END)) and tail.notna().all()
    if name == 'USDTWD':
        x = h10('TA')
        note = 'Fed H.10 noon NY'
    else:
        x = ohlc(name).close.loc['2004':]
        delta = ((x/tail-1)*1e4).abs().dropna()
        assert len(delta) >= 7 and delta.max()<50
        note = 'OANDA 17:00 NY close, session open date +1 calendar day'
    result = pd.concat([x.loc[:'2026-11-30'],tail])
    result = result[~result.index.strftime('%m-%d').isin(['12-25','01-01'])]
    if name in FULL:
        sessions = pd.bdate_range(result.index.min(), END).difference(BROKER_HOLS)
        sessions = sessions[~sessions.strftime('%m-%d').isin(['12-25','01-01'])]
        holes = sessions.difference(result.index)
        assert holes.empty or holes.max()<pd.Timestamp('2005-01-01') or (name=='USDCNH' and holes.max()<pd.Timestamp('2015-01-01')), (name,holes)
        pd.Series(holes,name='date').to_csv(OUTPUT/(name+'_blank.csv'),index=False)
    return result, note + ', Yahoo 16:00–17:00 NY hourly bar from 1 Dec 2026'


def fixing():
    """CNY per USD. Keep the official central parity field, never a survey or a spot quote."""
    old = pd.read_excel(CACHE/'fix_long.xlsx', usecols=['日期','美元'], parse_dates=['日期'])
    a = old.set_index('日期')['美元'].sort_index().astype(float).div(100).round(4).loc['2014':]
    daily = pd.read_csv(CACHE/'check_pboc_fixing.csv',parse_dates=['date']).set_index('date')
    assert daily.actual_source.eq('chinamoney').all()
    b = daily.official_fix.loc[:END]
    overlap = a.index.intersection(b.index)
    assert len(overlap) == 486 and a.loc[overlap].equals(b.loc[overlap])
    x = a.combine_first(b)
    sessions = pd.read_csv(OUTPUT/'CSI300.csv',parse_dates=['date'],index_col='date').loc['2015':].index
    assert sessions.difference(x.index).empty
    assert x.index.is_unique and x.between(5,8).all()
    return x


def instruments():
    for name, x in cmt():
        yield name, x, 'Fed H.15 + Treasury 2026, percent'
    yield 'TAIEX', taiwan(), 'TWSE archive + TWSE December daily closes'
    for name in DAILY:
        yield name, *daily(name)
    yield 'CNYfix', fixing(), 'RMB central parity per USD, SAFE series /100 then ChinaMoney actuals from Jan 2026 via public extracts'
    for name in SPOT:
        yield name, *currency(name)


def build():
    from sources import jobs
    verify()
    rows=[]
    for name,x,note in instruments():
        marks=x.reindex(CHECK)
        assert marks.notna().all(), (name,marks)
        rows.append({**save(name,x,note), **{str(d.date()):v for d,v in marks.items()}})
    pos=positions()
    assert pos.released.max() <= END
    receipts=[json.loads((CACHE/(key+'.meta')).read_text()) for key,_,_ in jobs()]
    receipts.append(json.loads((CACHE/'wires.zip.meta').read_text()))
    pd.DataFrame(receipts).sort_values('file').to_csv(WORK/'market_sources.csv',index=False)
    pd.DataFrame(rows).to_csv(WORK/'market_coverage.csv',index=False,float_format='%.12g')
    (WORK/'positions.sha256').write_text(sha256((OUTPUT/'positions.csv').read_bytes()).hexdigest()+'  positions.csv\n')
    for key in ('market_coverage.csv','positions.sha256'):
        if (CODE/key).exists() and (CODE/key).read_bytes() != (WORK/key).read_bytes():
            raise RuntimeError('Data changed. Compare '+key+' to the original vintage before using.')


if __name__ == '__main__':
    build()
