"""Freeze Spanish CPI release dates and exclusions before loading asset responses."""
from io import BytesIO
from hashlib import sha256
import json
import numpy as np
import pandas as pd
from t10_inputs import W,D,c45,blob,INPUTS
from t03_sources import grid

BER='Europe/Berlin'
NY='America/New_York'
HOL='12-24'
XE=grid('XEUR')
FX=pd.bdate_range('2005-01-01','2026-12-28')
FX=FX[~FX.strftime('%m%d').isin(['0101','1225'])]


def dates(series):
    return pd.to_datetime(series,utc=True).dt.tz_convert(BER).dt.tz_localize(None).dt.normalize()


def check_next():
    survey=[]
    for name in ['fflive','mfb']:
        src=json.loads((W/(name+'.json')).read_text())
        for a in src['events']:
            if a['country']=='EUR' and a['date']=='2026-12-30':
                survey.append([name,src['updated_at'],a['datetime'],a['title'],a['forecast'],a['previous']])
    for a in json.loads((W/'fxs.json').read_text()):
        if (a['country'] in ['ES','FR','DE'] and
             a['date_utc'][:10] in ['2026-12-30','2027-01-05']):
            survey.append(['fxs','2026-12-28T15:40:36Z',a['date_utc'],a['country']+' '+a['name'],a['consensus'],a['previous']])
    tv=pd.read_csv(BytesIO(blob(INPUTS,'us_surveys/nonus_calendar_tradingview_20261226.csv')))
    for a in tv[tv.country.isin(['DE','FR','ES']) & tv.date.str.startswith(('2026-12-30','2027-01-05'))].itertuples():
        survey.append(['TV','2026-12-26',a.date,a.country+' '+a.title,a.forecast,a.previous])
    n=pd.DataFrame(survey,columns=['source','stamp','release','name','forecast','previous'])
    n.to_csv(D/'t10_upcoming.csv',index=False)
    es=n[n.name.isin(['Spanish Flash CPI y/y','ES Consumer Price Index (YoY)'])]
    assert set(es.source)=={'fflive','fxs'}
    assert all(str(v).rstrip('%')=='3.7' for v in es.forecast)
    assert all(v.startswith('2026-12-30T08:00') for v in es.release)


def freeze():
    check_next()
    main=c45('inputs/events')
    s=c45('inputs/indicators')
    states=c45('inputs/states')
    raw=pd.read_csv(D/'.cache/t01/ff.csv',header=None,
                    names=['release','ccy','impact','name','value','estimate','old'])
    raw['stamp']=pd.to_datetime(raw.release,utc=True)
    raw['date']=dates(raw.stamp)
    ff=raw[raw.name.eq('Spanish Flash CPI y/y')].copy()
    x=main[(main.release=='es')&main.actual.notna()].set_index('period')
    assert x.index.is_unique and len(x)==189
    assert x.index.tolist()==pd.period_range('2011-03','2026-11',freq='M').astype(str).tolist()
    x['stamp']=pd.to_datetime(x.time_utc,utc=True)
    assert x.stamp.tolist()==ff.stamp.tolist()
    for col,name in [('actual','value'),('consensus','estimate')]:
        assert np.allclose(x[col],ff[name].str.rstrip('%').astype(float),equal_nan=True)
    x['date']=dates(x.stamp)
    x['Madrid']=x.stamp.dt.tz_convert(BER).dt.strftime('%H:%M')
    x['holiday']=(x.date.dt.strftime('%m-%d')>=HOL)|(x.date.dt.strftime('%m-%d')<='01-02')
    x['gap']=(x.actual-x.consensus).round(4)
    x['prior_sd']=x.gap.shift().expanding(min_periods=12).std()
    x['z']=x.gap/x.prior_sd
    x['bin']=np.select([x.gap.isna(),x.gap.le(-.2),x.gap.lt(0),x.gap.eq(0),x.gap.lt(.2)],
                        ['unpolled','cold','small miss','inline','small beat'],default='hot')
    x['ordinary']=x.gap.abs().le(.1)
    for k in ['de','fr']:
        peers=s[s.series.eq(k+'m')].set_index('period')
        assert peers.index.is_unique
        assert peers.index.tolist()==pd.period_range({'de':'2007-01','fr':'2016-01'}[k],'2026-11',freq='M').astype(str).tolist()
        x[k+'_date']=dates(peers.time_utc)
        x[k+'_utc']=pd.to_datetime(peers.time_utc,utc=True).where(peers.market_ok.eq(1))
        x[k+'_mm_gap']=(peers.actual-peers.consensus).round(4)
        x[k+'_clock']=peers.origin
        annual=main[main.release.eq(k)].set_index('period')
        overlap=peers.index.intersection(annual.index)
        assert dates(peers.loc[overlap,'time_utc']).equals(dates(annual.loc[overlap,'time_utc']))
        x[k+'_yy_gap']=(annual.actual-annual.consensus).round(4)
    x['de_state_date']=dates(states.time_utc).groupby(states.period).min()
    mask=raw.ccy.eq('EUR')&raw.name.str.startswith(('German ','French '))&raw.value.notna()
    other=raw[mask]
    x['other_news']=x.date.map(other.groupby('date').name.apply('|'.join)).fillna('')
    x['same_cpi']=x.date.isin(other[other.name.str.contains('CPI')].date) | x.date.isin(
        pd.concat([x.de_date,x.fr_date,dates(states.time_utc)]).dropna())
    x['solo']=~x.same_cpi
    x['strict']=x.solo & x.other_news.eq('')
    x['first']=x.solo & x.de_date.gt(x.date) & (x.fr_date.gt(x.date)|x.fr_date.isna())
    x['both_covered']=x.fr_date.notna() & x.de_date.notna()
    for key,cal in [('fx',FX),('de',XE)]:
        lag=cal.searchsorted(x.de_date)-cal.searchsorted(x.date)
        x[key+'_lag']=np.where(x.de_date.isin(cal)&x.date.isin(cal),lag,np.nan)
    x['de_later']=x.de_utc.gt(x.stamp)
    x.to_csv(D/'t10_events.csv',float_format='%.7f')
    p=x[x.gap.notna()]
    agg=x.groupby(x.date.dt.year).agg(releases=('actual','size'),polled=('gap','count'),
            de_dates=('de_date','count'),fr_dates=('fr_date','count'),de_intraday=('de_utc','count'))
    for key in ['solo','first','strict','holiday']:
        agg[key]=p.groupby(p.date.dt.year)[key].sum()
    agg=agg.reindex(range(2007,2027),fill_value=0)
    agg.to_csv(D/'t10_roster_audit.csv',index_label='year')
    return p

if __name__=='__main__':
    p=freeze()
    print('Roster SHA256',sha256((D/'t10_events.csv').read_bytes()).hexdigest())
    print(pd.read_csv(D/'t10_roster_audit.csv').to_string(index=False))
    print(p.groupby(['solo','strict','holiday']).bin.value_counts())
    print(p[p.holiday][['date','gap','de_date','fr_date','de_lag','fx_lag','solo','first','other_news']].to_string())
    print(p.groupby(['solo','first','de_later']).size())
