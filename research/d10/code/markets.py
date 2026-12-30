"""D10 observed market series. Normalized panels stay in the ignored .work cache.

Adapted from D09 a8454d2. Its D05 dependency for CMT, validation and the
Brent splice is included below from 5c360926, research/d05/code/prices.py.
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

from sources import CACHE, CODE, OUTPUT, WORK, C12, END, NY, DAILY, SPOT, EARLY, verify

# Git-pinned public parsers, never a checkout of a data branch.
sys.path.insert(0, str(C12))
import fx
import tff
tff.CACHE = CACHE
CONTRACTS = {"USDJPY": "097741", "EURUSD": "099741", "AUDUSD": "232741",
             "GBPUSD": "096742", "USDMXN": "095741", "DXY": "098662",
             "USDBRL": "102741", "USDZAR": "122741", "USDCAD": "090741",
             "USDCHF": "092741", "NZDUSD": "112741",
             "US5Y": "044601", "NDX": "209742", "US2Y": "042601", "US10Y": "043602", "SPX": "13874A",
             "Nikkei": "240743"}
MANAGED = {"Brent": "06765T", "Gold": "088691"}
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
    """C12 publication clock. A report not listing a market does not extend a stale quote."""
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


def brent(x):
    """Earlier, nearby Brent futures. Use the actual quote with the matching delivery month."""
    data = pd.read_csv(CACHE / 'BRENT_W.csv', parse_dates=[0], index_col=0)
    data = data[(data.index.hour == 23) & (data.index.weekday < 5)].loc['1989':'2011']
    data.index = data.index.normalize()
    y = data.CARRY.copy()
    # Near-leg archive retained an expired month in these two runs. Use the
    # following observed contract through the roll, not that leg's stale last print.
    for start, end, month in [('2002-12-17', '2002-12-27', 20030200),
                              ('2003-08-15', '2003-08-18', 20031000)]:
        assert data.loc[start:end, 'PRICE_CONTRACT'].eq(month).all()
        y.loc[start:end] = data.loc[start:end, 'PRICE']
    assert y.loc[:x.index.min()].notna().all()
    delta = (x - y).dropna().abs()
    window = delta[((delta.index.month == 12) & (delta.index.day >= 21)) |
                   ((delta.index.month == 1) & (delta.index.day <= 10))]
    assert len(window) == 60 and window.max() < .011
    assert len(delta) == 1082 and (delta < .011).sum() == 1042
    # These are observed ICE near-leg quotes on dates absent from the US series.
    # Keep BZ=F where available. Stop the cross-fill at the 2011 boundary,
    # before the two sources diverge. No last-sale carry-forward.
    extra = y[y.index >= x.index[0]].loc[lambda s: ~s.index.isin(x.index)]
    assert len(extra) == 62
    for day in ('2009-01-15', '2011-01-14'):
        neighbors = pd.concat([delta.loc[:day].tail(5), delta.loc[day:].head(5)])
        assert len(neighbors) == 10 and neighbors.max() < .011
        assert data.at[pd.Timestamp(day), 'CARRY_CONTRACT'] == int(day[:4] + '0200')
    supplement = data.loc[extra.index, ['CARRY', 'CARRY_CONTRACT']]
    supplement.to_csv(OUTPUT / 'brent_supplement.csv')
    # Two overlapping archived exports of the same nearby future. Restrict
    # the supplement to actual sessions. No-range, no-volume 1 Jan 2014 and
    # 2 Jan 2017 placeholders fail both checks.
    bars = []
    for file, fmt in [('Brent05.csv', '%m/%d/%Y'), ('Brent16.csv', '%d/%m/%Y')]:
        panel = pd.read_csv(CACHE / file, index_col=0, parse_dates=[0], date_format=fmt).sort_index()
        assert panel.index.is_unique and (panel.index.weekday < 5).all()
        bars.append(panel)
    shared = (bars[0].Price - bars[1].Price).dropna()
    assert len(shared) == 2166 and shared.eq(0).all()
    alt = bars[0].combine_first(bars[1])
    active = alt['Vol.'].notna() & alt.High.gt(alt.Low)
    assert list(alt.loc['2012':].index[~active.loc['2012':]]) == list(
        pd.to_datetime(['2014-01-01', '2017-01-02']))
    tradable = alt.Price[active]
    tradable.rename_axis('date').rename('value').to_csv(OUTPUT / 'BrentAlt.csv')
    extra = tradable[(tradable.index.year >= 2012) & (~tradable.index.isin(x.index))]
    assert len(extra) == 115
    assert np.allclose(extra.loc[['2012-12-17', '2012-12-18', '2013-12-18', '2021-12-24']],
                       [107.64, 108.84, 109.63, 76.14])
    extra.to_csv(OUTPUT / 'brent_supplement_2012.csv')
    return x.combine_first(y).combine_first(extra)


def cmt():
    """C12/D09 Treasury constants, extended to both requested TIPS tenors."""
    body = ZipFile(CACHE / 'h15.zip').read('H15_data.xml')
    curves = {}
    for real, file, tenors in [(False,'tsy2026.csv',(2,5,10)), (True,'tips2026.csv',(5,10))]:
        tsy = pd.read_csv(CACHE / file, index_col='Date', parse_dates=['Date'],
                          date_format='%m/%d/%Y').sort_index().loc[:END]
        for n in tenors:
            key = f'SERIES_NAME="RIFLGFCY{n:02d}{"_XII" if real else ""}_N.B"'.encode()
            raw = body.split(key, 1)[1].split(b'</kf:Series>', 1)[0]
            pairs = re.findall(r'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"',
                               raw.decode())
            fed = pd.Series({pd.Timestamp(d): float(v) for v,d in pairs}).sort_index().loc['1984':END]
            newest = tsy[str(n) + (' YR' if real else ' Yr')].dropna()
            overlap = newest.index.intersection(fed.index)
            assert len(overlap) >= 200 and np.allclose(newest[overlap], fed[overlap], atol=.01)
            x = newest.combine_first(fed)
            assert x.index[-1] == END
            if real:
                yield f'USREAL{n}', x
                yield f'USBE{n}', (curves[n] - x).dropna().round(6)
            else:
                curves[n] = x
                yield f'US{n}Y', x


def quote(key, tz=None):
    r, = json.loads((CACHE / (key+'.json')).read_text())['chart']['result']
    m = r['meta']
    name = key.split('_')[0]
    expected = (SPOT | DAILY).get(name, name+'=X')
    assert m['symbol'] in (expected, name+'=X', 'BZG27.NYM' if name=='BZG27' else expected)
    zone = tz or m['exchangeTimezoneName']
    t = pd.to_datetime(r.get('timestamp',[]), unit='s', utc=True).tz_convert(zone).tz_localize(None)
    v = pd.Series(r['indicators']['quote'][0].get('close',[]), index=t, dtype=float)
    return m, v


def cash(name):
    """Keep the completed exchange-day close even when the rolling daily file is blank."""
    from sources import read_git, PINS
    from io import BytesIO
    pinned = pd.read_csv(BytesIO(read_git(PINS['d09'], 'research/d09/code/market_coverage.csv')),
                         index_col='asset')
    m, s = quote(name)
    h, _ = quote(name + '_tail')
    s.index = s.index.normalize()
    stamp = pd.Timestamp(h['regularMarketTime'], unit='s', tz='UTC').tz_convert(h['exchangeTimezoneName'])
    last = END - pd.Timedelta(days=1)
    assert pinned.at[name,'end'] == str(last.date()) and pd.isna(s.at[last])
    if name in ('SPX','SOX'):
        assert stamp.date() == END.date() and stamp.hour >= 16
        assert abs(s.at[END]-h['regularMarketPrice']) < .01
        assert abs(h['previousClose']-pinned.at[name,'last']) < .01
        s.at[last] = h['previousClose']
        s.at[END] = h['regularMarketPrice']
    elif name in ('Nikkei','KOSPI'):
        assert stamp.date() == (END+pd.Timedelta(days=1)).date()
        s.at[last] = pinned.at[name,'last']
        s.at[END] = h['previousClose']
    elif name == 'DXY':
        _, v = quote('DXY_tail',NY)
        cut = v[(v.index.hour==16) & (v.index.minute==0) & (v.index.weekday<5)]
        cut.index = cut.index.normalize()
        assert cut.index.equals(pd.bdate_range('2026-12-16',END))
        assert abs(cut.at[last]-pinned.at[name,'last']) < .001
        s.loc[cut.index] = cut.round(3)
    assert s.loc[last:END].notna().all() and len(s.loc[last:END]) == 2
    x = s.loc[:END].dropna()
    if name == 'KOSPI':
        k = pd.read_csv(CACHE / 'kospi_long.csv', index_col='date', parse_dates=['date']).kospi
        assert k.index[-1] == pd.Timestamp('2026-12-21')
        assert ((k/x-1).abs().dropna().loc['2022':] < 1e-6).all()
        x = k.combine_first(x.loc[k.index[-1]:])
    return x


def taiwan():
    base = pd.read_csv(CACHE / 'taiex_long.csv', parse_dates=['date'],index_col='date')
    assert base.source.eq('TWSE').all()
    tw = json.loads((CACHE / 'tw202612.json').read_text())
    assert tw['stat']=='OK' and tw['fields'][-1]=='Closing Index'
    recent = pd.Series({pd.Timestamp(a[0]):float(a[-1].replace(',','')) for a in tw['data']}).loc[:END]
    assert recent.index[-1] == END
    assert base.close.loc['2026-12':].equals(recent.iloc[:-1])
    return recent.combine_first(base.close)


def ny_mark(name):
    _, s = quote(name, NY)
    x = s[(s.index.hour==16) & (s.index.minute==0) & (s.index.weekday<5)].loc['2026-12-01':'2026-12-22']
    x.index = x.index.normalize()
    _, minute = quote(name+'_last', NY)
    final = minute.loc[(minute.index.normalize()==END) & (minute.index.hour<17)].dropna()
    assert len(final) and final.index[-1].hour>=16
    x.at[END]=final.iloc[-1]
    assert x.index.equals(pd.bdate_range('2026-12-01',END)) and x.notna().all()
    return x, final.index[-1].strftime('%H:%M')


def fx_price(name):
    y, stamp = ny_mark(name)
    if name in ('USDKRW','USDTWD'):
        x = h10({'USDKRW':'KO','USDTWD':'TA'}[name])
        note = 'H.10 noon NY'
    else:
        x = ohlc(name).close.dropna().loc['2005':]
        y = y.loc['2026-12-02':]
        delta = ((x/y-1)*1e4).abs().dropna()
        assert len(delta) >= 7 and delta.max()<50
        note = 'OANDA 17:00 NY'
        if name=='USDJPY':
            # C12 early_fx.minute_prices (BoJ, 1999–2004), D09 early_prices.
            frames=[pd.read_csv(CACHE/f'USDJPY_PS_M1_{year}.csv.gz',usecols=['ts','close','tick_volume'])
                    for year in range(1999,2005)]
            df=pd.concat(frames,ignore_index=True)
            assert df.tick_volume.gt(0).all()
            t=pd.to_datetime(df.ts,unit='s')-pd.Timedelta(hours=7)
            series=pd.Series(df.close.to_numpy(),index=t)
            assert series.index.is_unique and series.index.is_monotonic_increasing
            hour=series[(series.index.hour==16)&(series.index.weekday<5)]
            last=hour.groupby(hour.index.normalize()).tail(1)
            last.index=last.index.normalize()
            x=pd.concat([last,x])
            note='C12 MT5 last 16:xx NY minute 1999–2004, '+note
    x = pd.concat([x[x.index<y.index[0]],y])
    x = x[~x.index.strftime('%m-%d').isin(['12-25','01-01'])]
    return x, note + ' then Yahoo 16–17 NY from ' + str(y.index[0].date()) + ', ' + stamp + ' NY minute on 23 Dec'


def save(name, x, note):
    assert x.index.is_unique and x.index.is_monotonic_increasing and x.index[-1] <= END
    assert x.index.equals(x.index.normalize()) and np.isfinite(x).all()
    path=OUTPUT / (name+'.csv')
    x.rename_axis('date').rename('value').to_csv(path, float_format='%.12g')
    print(name,len(x), x.index[0].date(), x.index[-1].date(), x.tail(2).to_list(),flush=True)
    return dict(asset=name, source=note, start=x.index[0].date(), end=x.index[-1].date(),
                n=len(x), last=x.iloc[-1], stale_days=(END-x.index[-1]).days,
                sha256=sha256(path.read_bytes()).hexdigest())


def oil():
    """Use the same February 2027 delivery either side of the latest fall."""
    meta, x = quote('Brent', NY)
    # The last record already tracks March intraday. It is not February settlement.
    assert pd.isna(x.at[END])
    x = x.loc[x.index < END].dropna().round(2)
    x.index = x.index.normalize()
    listed, _ = quote('BZG27', NY)
    check, hours = quote('BZG27_check', NY)
    assert pd.Timestamp(listed['regularMarketTime'], unit='s', tz='UTC') >= pd.Timestamp('2026-12-23 23:00Z')
    assert listed['chartPreviousClose'] == check['previousClose']
    assert abs(hours.at[END+pd.Timedelta(hours=15)] - listed['chartPreviousClose']) < .01
    assert x.index[-1] == END-pd.Timedelta(days=1)
    assert abs(x.iloc[-1]-93.90)<1e-9  # D09 February close
    x.at[END] = listed['chartPreviousClose']
    return brent(x)


def gold():
    """Unadjusted nearby COMEX series. Use the completed settlement, never the overnight tick."""
    _,raw = quote('Gold',NY)
    m,_ = quote('Gold_cut_1d',NY)
    h,_ = quote('Gold_ny',NY)
    assert pd.Timestamp(m['regularMarketTime'],unit='s',tz='UTC')>=pd.Timestamp('2026-12-23 23:00Z')
    assert h['previousClose']==m['chartPreviousClose']
    daily = raw[raw.index<END].dropna()
    assert daily.index[-1]==END-pd.Timedelta(days=1) and daily.index.is_unique
    daily.index=daily.index.normalize()
    daily.loc[END]=m['chartPreviousClose']
    return daily


def build():
    from sources import jobs
    verify()
    rows = []
    for name, x in cmt():
        rows.append(save(name, x, 'Fed H.15 + Treasury 2026, %' +
                         (' nominal less real' if name.startswith('USBE') else '')))
    for k, note in {
        'SPX': 'Yahoo ^GSPC. Previous close 22 Dec and dated final quote 23 Dec',
        'SOX': 'Yahoo ^SOX. Previous close 22 Dec and dated final quote 23 Dec',
        'Nikkei': 'Yahoo ^N225. 22 Dec pinned D09, 23 Dec prior close in 24 Dec Tokyo quote',
        'KOSPI': 'Naver archive. 22 Dec pinned D09, 23 Dec prior close in 24 Dec Seoul ^KS11 quote',
        'DXY': 'Yahoo DX-Y.NYB daily, 16–17 NY hours from 16 Dec 2026 through 23 Dec'
    }.items():
        x = cash(k)
        if k == 'DXY':
            _, m = quote('DXY_last', NY)
            assert abs(m.at[END+pd.Timedelta(hours=16, minutes=59)]-x.at[END]) < .001
        rows.append(save(k, x, note))
    rows.append(save('TAIEX', taiwan(), 'TWSE archive incl. Saturdays and TWSE December daily closes'))
    rows.append(save('Brent', oil(), 'D09 nearby chain, BZ=F historical settlements and Feb 2027 BZG27.NYM on 23 Dec'))
    for k in ('USDJPY','USDMXN','USDKRW','USDTWD'):
        rows.append(save(k, *fx_price(k)))
    rows.append(save('Gold', gold(), 'COMEX nearby GC=F unadjusted, 23 Dec prior settlement in next-session quote'))
    coverage = pd.DataFrame(rows)
    pos = positions()
    p = OUTPUT / 'positions.csv'
    assert pos.released.max() <= END
    sources = [json.loads((CACHE / (key+'.meta')).read_text()) for key, url, pin in jobs()]
    sources.append(json.loads((CACHE/'wires.zip.meta').read_text()))
    pd.DataFrame(sources).sort_values('file').to_csv(WORK/'market_sources.csv',index=False)
    coverage.to_csv(WORK/'market_coverage.csv',index=False,float_format='%.12g')
    (WORK/'positions.sha256').write_text(sha256(p.read_bytes()).hexdigest()+'  positions.csv\n')
    for key in ('market_coverage.csv','positions.sha256'):
        if (CODE/key).exists() and (CODE/key).read_bytes() != (WORK/key).read_bytes():
            raise RuntimeError('Market vintage or selected closes changed. Compare '+key+' before using.')


if __name__ == '__main__':
    build()
