"""C12 pre-event state. No price availability after D-1 enters the distance."""
import io
from functools import lru_cache
from zipfile import ZipFile
from dateutil.easter import easter
import numpy as np
import pandas as pd
import pandas_market_calendars as mcal

from common import state, nearest, FIELDS, tff, y2
from t03_events import OUT, SIGNS
from t03_inputs import raw, CACHE, END, NY, BERLIN, LONDON, cfd
from t03_markets import cash, euro_minute, WINDOWS

DAYS = pd.date_range('2026-12-22', END)
AXES = dict(w5=0,w21=0,ma50=0,ma200=0,rv=1,y5=0,y21=0,de5=0,de21=0,pos=0,pctile=50)
BONDS = mcal.get_calendar('EUREX_Bond').valid_days('2010-01-01', END).tz_localize(None)


def target():
    days = pd.bdate_range('2010-01-01', END)
    days = days[~days.strftime('%m-%d').isin(['01-01','05-01','12-25','12-26'])]
    dates = [pd.Timestamp(easter(year)) + pd.Timedelta(days=i)
             for year in range(2010,2027) for i in [-2,1]]
    return days.difference(dates)


def oanda():
    with ZipFile(CACHE/'EURUSD.zip') as f:
        x = pd.concat([pd.read_parquet(io.BytesIO(f.read(n))) for n in f.namelist()
                       if '/D/' in n and n.endswith('.parquet')])
    v = (x.high > x.low) & x.volume.gt(0) & x.close.between(x.low,x.high)
    t = pd.to_datetime(x.time,unit='s',utc=True).dt.tz_convert(NY)
    v &= t.dt.hour.eq(17) & t.dt.minute.eq(0)
    dates = t.dt.tz_localize(None).dt.normalize() + pd.Timedelta(days=1)
    prices = pd.Series(x.close.values[v],index=dates[v])
    assert prices.index.is_unique
    grid = pd.bdate_range('2010-01-01', END)
    grid = grid[~grid.strftime('%m-%d').isin(['12-25','01-01'])]
    return prices.reindex(grid)


def spot():
    # Original archive through 10 Dec. Use the reconciled hourly observations
    # already captured by the separate Hong Kong and cross-country study.
    prices=oanda()
    extra=pd.read_csv(OUT/'t03_recent_ny.csv',index_col='date',parse_dates=['date'])
    assert len(extra)==12 and extra.index.equals(prices.loc['2026-12-11':END].index)
    assert prices.loc[extra.index].isna().all()
    prices.loc[extra.index]=extra.close
    return prices


def fixing():
    p = pd.read_csv(CACHE/'ecb.csv',index_col='TIME_PERIOD',parse_dates=True)
    assert p.KEY.eq('EXR.D.USD.EUR.SP00.A').all()
    y = p.OBS_VALUE.reindex(target())
    assert y.notna().all()
    return y


def bb2():
    p = pd.read_csv(CACHE/'bb2.csv',skiprows=9,header=None,index_col=0,parse_dates=True,na_values='.')[1]
    # Require every expected German session, including any extra observed weekdays.
    return p.reindex(BONDS.union(p.index[p.notna() & (p.index.weekday<5)]))


@lru_cache(None)
def futures(k):
    # Strict same-date European closing snapshot. Additive adjustment is used for
    # differences only. Rebase by the actual prior close to avoid future roll levels.
    x = pd.read_csv(CACHE/f'adj_{k}.csv',index_col='DATETIME',parse_dates=True).price
    a = raw(k).PRICE
    same = pd.concat([x.rename('adjusted'),a.rename('native')],axis=1,join='inner')
    same = same.loc['2010':].between_time('15:00','23:00')
    same = same[same.index.weekday<5]
    # Use the dated EOD field or the electronic close on that same day.
    # No opening or mid-session observation is used to repair a missing close.
    eod = same.between_time('23:00','23:00')
    hour = 19 if k=='BTP' else 22
    if k=='EURIBOR-ICE':
        hour = 21
    book = []
    for w in ([60] if k=='EURIBOR-ICE' else [15,60]):
        alt = same.between_time('06:00','20:59')
        alt = alt[(alt.index.second==0) & (alt.index.minute % w==0)]
        if k=='EURIBOR-ICE':
            alt = alt[(alt.index < '2023-07-01') | (alt.index >= '2023-08-01')]
            t = alt.index.tz_localize(LONDON)
            t = t.where(alt.index >= pd.Timestamp('2023-07-01'), alt.index.tz_localize('UTC').tz_convert(LONDON))
        elif w==15:
            alt = alt.loc[:'2019']
            t = (alt.index-pd.Timedelta(hours=5)).tz_localize(NY).tz_convert(BERLIN)
        else:
            alt = alt.loc['2022':]
            t = alt.index.tz_localize(LONDON).tz_convert(BERLIN)
        t += pd.Timedelta(minutes=w)
        book.append(alt[(t.hour==hour) & (t.minute==0)])
    candidates = pd.concat([eod,*book]).sort_index()
    valid = candidates[candidates.notna().all(axis=1)]
    q = valid.groupby(valid.index.normalize()).tail(1).copy()
    q.index = q.index.normalize()
    grid = target() if k=='EURIBOR-ICE' else BONDS
    grid = grid.union(q.index)
    returns = q.adjusted.diff()/q.native.shift()
    assert (returns.dropna().abs() < 0.20).all()
    # Reinsert every gap before measuring *any* state. No state can use a
    # window spanning even one missing session. Level scale cancels in ratios.
    p = 100*(1+returns.fillna(0)).cumprod()
    return p.reindex(grid)


def closes(q, zone, hour, minute, grid):
    w = q.tz_convert(zone)
    w = w[(w.index.hour==hour) & (w.index.minute==minute)]
    w.index = w.index.tz_localize(None).normalize()
    return w.reindex(grid.union(w.index[w.index.weekday<5]))


def histories():
    c = futures('BUND')
    it = futures('BTP')
    schatz = futures('SHATZ')
    er = futures('EURIBOR-ICE')
    spread = cash()
    return dict(EURUSD=spot(), ECB=fixing(), FGBL=c, FGBS=schatz,
                ER=er, ERZ6=closes(euro_minute().PRICE,LONDON,21,0,target()),
                BTP_Bund=spread.reindex(target().union(spread.index)),
                FBTP_proxy=(c/it), BundCFD=closes(cfd(),BERLIN,17,15,BONDS))


def historical_state(levels, asset, days, german, us, fx):
    # Even when the price is stale, the separate US and German yield
    # observations may still be usable. Those fields do not rescue the price.
    features = state(levels, yield_asset=(asset=='BTP_Bund'))
    idx = features.index.searchsorted(days,side='left')-1
    assert (idx>=0).all()
    last = features.index[idx]
    history = features.iloc[idx].copy().reset_index(drop=True)
    history['date'] = days.strftime('%Y-%m-%d')
    history['price_date'] = last.where(levels.iloc[idx].notna().values)
    limit = days - pd.Timedelta(days=1)
    for m in (5,21):
        history[f'y{m}'] = us[f'w{m}'].reindex(limit,method='ffill',tolerance=pd.Timedelta(days=5)).values
        history[f'de{m}'] = german[f'w{m}'].reindex(limit,method='ffill',tolerance=pd.Timedelta(days=5)).values
    if asset in ['EURUSD','ECB']:
        history[['pos','pctile']] = fx.reindex(limit,method='ffill')[['pos','pctile']].values
    history['asset'] = asset
    return history


def prestate(panel):
    hist = histories()
    ref = bb2()
    us = y2()
    fx = tff('099741')
    checks = []
    for name,x in {**hist,'DE2':ref,'US2':us,'CME EUR LF, release date':fx.pos}.items():
        checks.append(dict(series=name,first=x.first_valid_index().date(),last=x.last_valid_index().date(),
                           **{d.strftime('%b%d'):x.get(d,np.nan) for d in DAYS}))
    pd.DataFrame(checks).to_csv(OUT/'t03_endpoints.csv',index=False,float_format='%.8g')
    days = pd.DatetimeIndex(pd.to_datetime(panel.date.unique())).sort_values()
    days = days.append(pd.DatetimeIndex([END+pd.Timedelta(days=1)]))
    de_state, us_state = state(ref,yield_asset=True), state(us,yield_asset=True)
    states = pd.concat([historical_state(x,name,days,de_state,us_state,fx) for name,x in hist.items()],ignore_index=True)
    for k in ('ER','FGBL','FGBS'):
        states = pd.concat([states,states.loc[states.asset==k].assign(asset=k+'set')],ignore_index=True)
    states.to_csv(OUT/'t03_state.csv',index=False,float_format='%.7g')
    p = panel.merge(states,on=['date','asset'],validate='one_to_one')
    h = states[states.asset.eq('ECB')].merge(panel[panel.asset.eq('EURUSD')].drop(columns='asset'),on='date')
    h = h[h.packet.isin(SIGNS)].copy()
    proxy = states.loc[states.asset.eq('ECB') & states.date.eq('2026-12-30')].iloc[0]
    assert proxy.price_date == END and proxy[FIELDS].notna().all()
    picks = []
    for title,z in [('paired', h),('opposed', h[h.packet.isin(['-+','+-'])])]:
        sel = nearest(z,proxy).copy()
        assert len(sel)==5
        sel['sample'] = title
        picks.append(sel)
    match = p[p.asset.eq('EURUSD') & p.packet.isin(SIGNS)].copy()
    current = states.loc[states.asset.eq('EURUSD') & states.date.eq('2026-12-30')].iloc[0]
    assert current.price_date == END and current[FIELDS].notna().all()
    for title,z in [('NY paired',match),('NY opposed',match[match.packet.isin(['-+','+-'])])]:
        sel=nearest(z,current).copy()
        assert len(sel)==5
        sel['sample']=title
        picks.append(sel)
    fields = ['sample','date','packet','distance','blocks','price_date',*FIELDS,*WINDOWS]
    neighbours = pd.concat(picks,ignore_index=True)[fields]
    neighbours.to_csv(OUT/'t03_nearest.csv',index=False,float_format='%.7g')
    return p, neighbours, proxy


if __name__=='__main__':
    q = pd.read_csv(OUT/'t03_windows.csv')
    p,n,b = prestate(q)
    print(b)
    print(n[['sample','date','packet','m60','close']])
    print(p[p.packet.isin(['-+','+-'])].groupby('asset')[list(AXES)].count())
