"""D16.3 reaction windows. Coverage stays explicit even for empty cells."""
from hashlib import sha256
import numpy as np
import pandas as pd

from t03_events import events, table, OUT, C58, SIGNS
from t03_inputs import (CACHE, BERLIN, NY, LONDON, END, MIN, carver_quotes,
                        verify, raw, clocks)

WINDOWS = ['m30','m60','close','next','close_to_next']
UNITS = dict(EURUSD='pip', FGBL='0.01 price', FGBS='0.01 price',
             FGBLset='0.01 price', FGBSset='0.01 price', BundCFD='0.01 price',
             ER='0.01 price', ERset='0.01 price', ERZ6='0.01 price',
             BTP_Bund='bp yield', FBTP_proxy='relative log price bp')
START = {'FGBLset':'prior weekday EOD','FGBSset':'prior weekday EOD',
         'ERset':'prior weekday EOD','BTP_Bund':'prior weekday EOD'}
CLOSE = dict(EURUSD='17:00 New York', FGBL='22:00 Berlin', FGBS='22:00 Berlin',
             FGBLset='Carver EOD', FGBSset='Carver EOD', BundCFD='17:15 Berlin',
             ER='21:00 London', ERset='Carver EOD', ERZ6='21:00 London',
             BTP_Bund='TWEB bid EOD', FBTP_proxy='19:00 Berlin')


def cash():
    # Quote convention documented by the source workbook's companion analysis.
    frame = pd.read_excel(CACHE/'spread.xlsx', skiprows=[1], index_col='Date')
    assert 'as.numeric(data$spread) * -1' in (CACHE/'spread.rmd').read_text()
    x = -frame['IT10DE10=TWEB (BID)'].sort_index()
    assert x.index.is_unique and x.min()>0 and x.max()<500
    return x


def daily_prices(k):
    p = raw(k).between_time('23:00','23:00').copy()
    p.index = p.index.normalize()
    assert p.index.is_unique
    return p


def eod_changes(p, days, asset):
    out = pd.DataFrame(index=days)
    prior = days - pd.offsets.BDay()
    for name,end in [('close',days),('next',days+pd.offsets.BDay())]:
        q, r = p.reindex(prior), p.reindex(end)
        ok = q.PRICE_CONTRACT.values == r.PRICE_CONTRACT.values
        out[name] = np.where(ok,(r.PRICE.values-q.PRICE.values)*(1 if asset=='BTP_Bund' else 100), np.nan)
    out['contract'] = p.PRICE_CONTRACT.reindex(prior).values
    return out


def end_of_day(times, zone, hour, following=False):
    day = times.tz_convert(zone).tz_localize(None).normalize()
    if following:
        day = day + pd.offsets.BDay()
    return (day + pd.Timedelta(hours=hour)).tz_localize(zone).tz_convert('UTC')


def selected_tape(key, width, checks):
    q = carver_quotes(key,width)
    ok = checks[(checks.asset==key) & (checks.width==width) &
                (checks.peak_min==width) & (checks.n>=200) &
                (checks.peak_corr >= (0.20 if key=='BTP' and width==15 else 0.40))]
    good = set(zip(ok.year,ok.season))
    pairs = zip(q.index.year,q.index.tz_convert(LONDON).strftime('%Z'))
    q = q.loc[[pair in good for pair in pairs]].copy()
    q.index += width*MIN
    return q


def euro_minute():
    x = pd.read_parquet(CACHE/'er_Z6.parquet')
    x.index = pd.to_datetime(x.time,utc=True) + MIN
    assert x.index.is_unique and x.index.is_monotonic_increasing
    ok = x.close.between(x.low,x.high) & x.open.between(x.low,x.high)
    return pd.DataFrame(dict(PRICE=x.close.where(ok),PRICE_CONTRACT='ERZ6'))


def react(p, times, width, zone, hour, relative=False):
    entry = p.reindex(times)
    out = pd.DataFrame(index=times)
    out['contract'] = entry.PRICE_CONTRACT
    for name,end in [('m30',times+30*MIN),('m60',times+60*MIN),
                     ('close',end_of_day(times,zone,hour)),
                     ('next',end_of_day(times,zone,hour,True))]:
        if name=='m30' and width>30:
            continue
        stop = p.reindex(end)
        valid = entry.PRICE_CONTRACT.values == stop.PRICE_CONTRACT.values
        if name.startswith('m'):
            for step in range(width,int(name[1:])+1,width):
                mid = p.reindex(times+step*MIN)
                valid &= mid.PRICE.notna().values
                valid &= entry.PRICE_CONTRACT.values == mid.PRICE_CONTRACT.values
        if relative:
            delta = 1e4*np.log(stop.PRICE.values / entry.PRICE.values)
        else:
            delta = (stop.PRICE.values - entry.PRICE.values)*100
        out[name] = np.where(valid,delta,np.nan)
    out.index = times.tz_localize(None).normalize()
    return out


def c58_panels(times):
    w = table('tables/windows.csv.gz',C58)
    w.time_utc = pd.to_datetime(w.time_utc,utc=True)
    s = w.loc[w.asset.isin(['EURUSD','FGBL','FGBS','FGBLset','FGBSset','BundCFD'])]
    s = s[s.time_utc.isin(times)]
    assert not s.duplicated(['asset','time_utc']).any()
    for asset,g in s.groupby('asset'):
        p = g.set_index('time_utc').reindex(times)
        p.index = times.tz_localize(None).normalize()
        yield asset, p[[*WINDOWS[:4],*[k+'_src' for k in WINDOWS[:4]]]].copy()


def reactions(e, checks):
    times = pd.DatetimeIndex(e.ea_time_utc)
    days = times.tz_localize(None).normalize()
    frames = dict(c58_panels(times))
    for key,asset in [('BUND','FGBLset'),('SHATZ','FGBSset'),('EURIBOR-ICE','ERset')]:
        calc = eod_changes(daily_prices(key),days,asset)
        if asset in frames:
            for window in ['close','next']:
                np.testing.assert_allclose(calc[window],frames[asset][window],atol=1e-6,equal_nan=True)
        else:
            frames[asset] = calc
    frames['BTP_Bund'] = eod_changes(pd.DataFrame(dict(PRICE=cash(),PRICE_CONTRACT=1)),days,'BTP_Bund')
    frames['ER'] = react(selected_tape('EURIBOR-ICE',60,checks),times,60,LONDON,21)
    frames['ERZ6'] = react(euro_minute(),times,1,LONDON,21)
    for width in (15,60):
        b = selected_tape('BUND',width,checks)
        i = selected_tape('BTP',width,checks)
        q = pd.DataFrame(dict(PRICE=b.PRICE/i.PRICE,PRICE_CONTRACT=b.PRICE_CONTRACT))
        q = q.where(b.PRICE_CONTRACT.eq(i.PRICE_CONTRACT), axis=0)
        x = react(q,times,width,BERLIN,19,relative=True)
        if width == 15:
            frames['FBTP_proxy'] = x
        else:
            frames['FBTP_proxy'] = frames['FBTP_proxy'].combine_first(x)
    output = []
    for asset,g in frames.items():
        # Do not bridge a missing D0 mark when computing the next close.
        g.loc[g.close.isna(),'next'] = np.nan
        g['close_to_next'] = g.next - g.close
        g['asset'] = asset
        g['unit'] = UNITS[asset]
        g['start'] = START.get(asset,'immediately pre-release')
        g['end'] = CLOSE[asset]
        g['next_date'] = (days + pd.offsets.BDay()).strftime('%Y-%m-%d')
        g.index = g.index.strftime('%Y-%m-%d')
        g.index.name = 'date'
        output.append(g.reset_index())
    out = pd.concat(output,ignore_index=True)
    assert not (out.next.notna() & out.close.isna()).any()
    assert (out.date.str[:4] == out.next_date.str[:4]).all()
    out[WINDOWS] = out[WINDOWS].round(6)
    return out


def concurrent(e):
    f = pd.read_csv(CACHE/'ff.csv',header=None,names='time currency impact name actual poll prev'.split())
    f.time = pd.to_datetime(f.time,utc=True)
    f = f[(f.currency=='USD') & f.impact.str.startswith('High')]
    x = {}
    for r in e.itertuples():
        close = pd.Timestamp(r.date+' 17:00',tz=NY).tz_convert('UTC')
        g = f[(f.time>=r.ea_time_utc) & (f.time<close)]
        x[r.date] = ' / '.join(g.time.dt.strftime('%H:%M')+' '+g.name)
    return pd.Series(x)


def panel(e,checks):
    q = e[['date','period','ea_time_utc','packet','country','prior_triple','fr_monthly']].copy()
    q['us_high_impact_utc'] = q.date.map(concurrent(e))
    p = q.merge(reactions(e,checks),on='date',validate='one_to_many')
    assert len(p)==168*len(UNITS)
    p.to_csv(OUT/'t03_windows.csv',index=False,float_format='%.7g')
    return p


def frozen():
    s = OUT/'t03_events.csv'
    assert sha256(s.read_bytes()).hexdigest() == '3b249a2687c05376c99624f4acce4f7d32df6d2858ce42efaf0ac4ed73a32f48'
    x = events()
    assert x.to_csv(index=False,float_format='%.8g') == s.read_text()
    return x


if __name__ == '__main__':
    e = frozen()
    verify()
    p = panel(e,clocks())
    print(p[p.packet.isin(SIGNS)].groupby('asset')[WINDOWS].count())
    print(p[p.packet.isin(['-+','+-']) & p.asset.isin(['ER','BTP_Bund','FBTP_proxy'])][['date','packet','asset',*WINDOWS,'contract']].to_string(index=False))
