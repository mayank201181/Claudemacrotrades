"""D15 topic 5. Audit event dates before joining either official GDP or market outcomes."""
from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
import json

import numpy as np
import pandas as pd
import requests
from common import D, INPUTS, END, blob, NY

W=D/'.cache/t05'
W.mkdir(exist_ok=True,parents=True)
RAW='https://raw.githubusercontent.com/'
CHART='https://query1.finance.yahoo.com/v8/finance/chart/'
SOURCES={
    'tv_current':RAW+'worrawoot-git/economic-calendar/36ae8785135229c551a781135fc1da0bcac40b61/data.json',
    'fred1':RAW+'cool1990/Invest_Dashboard_V2/32d0e0db3b511672cabc7ddece2dcd9a0d798600/data/raw/fred/GDPNOW.csv',
    'dxy5':CHART+'DX-Y.NYB?interval=5m&period1=1793404800&period2=1798502400',
    'dxyhour':CHART+'DX-Y.NYB?interval=1h&period1=1735689600&period2=1798502400',
    'ust10hour':CHART+'%5ETNX?interval=1h&period1=1735689600&period2=1798502400'}
FF='bd1ae1c482d5c1af28693b30f338bda4fdcdb89b81909bf4ac1b73e86eeab9f5'
BEA='First BEA GDP Estimate'
CODES={'US2':'042601','US10':'043602','DXY':'098662'}


def save(df,name):
    df.to_csv(D/f't05_{name}.csv',index=False,date_format='%Y-%m-%d',float_format='%.7g')


def fetch(k):
    path=W/k
    meta=W/(k+'.json')
    if not path.exists():
        r=requests.get(SOURCES[k],timeout=50,allow_redirects=False,
                       headers={'User-Agent':'D15-public-research/1.0','Accept':'*/*'})
        assert r.status_code==200
        path.write_bytes(r.content)
        meta.write_text(json.dumps(dict(url=SOURCES[k],utc=datetime.now(UTC).isoformat(),
                                        sha256=sha256(r.content).hexdigest())))
    rec=json.loads(meta.read_bytes())
    assert rec['url']==SOURCES[k] and rec['sha256']==sha256(path.read_bytes()).hexdigest()
    return path


def estimates():
    """The complete archive restores five 2025 updates missing in the Contributions view."""
    data=blob(INPUTS,'us_surveys/gdpnow_history.xlsx')
    book=pd.ExcelFile(BytesIO(data))
    regular=pd.read_excel(book,'Contributions',header=1,usecols=range(12))
    regular.columns=['date','target','pce','business','housing','inv','nx','gov','published_delta',
                     'model','prior','release']
    done=regular[regular.release.eq(BEA)].copy()
    regular=regular[regular.release.ne(BEA)]
    cols=['date','target','inv','nx','model','release']
    archive=pd.read_excel(book,'ContribArchives',usecols=[0,1,21,22,23,25])
    archive.columns=['date','target','nx','inv','model','release']
    cross=pd.read_excel(book,'TrackingArchives',usecols=[0,1,27,31,32])
    cross.columns=['date','target','model','advance','publication']
    assert len(archive)==len(cross)==1909
    assert archive[['date','target']].equals(cross[['date','target']])
    assert (archive.model-cross.model).abs().max()<.001
    keys=['date','target']
    joined=archive.merge(regular,on=keys,suffixes=('','_reg'),how='left',validate='one_to_one')
    missing=joined.loc[joined.model_reg.isna(),'date']
    assert len(missing)==5
    assert (joined.model-joined.model_reg).abs().max()<.001
    latest=regular.loc[regular.target.eq(pd.Timestamp('2026-12-31')),cols]
    full=pd.concat([archive,latest],ignore_index=True).sort_values(['target','date'])
    assert full.date.is_unique and full.date.is_monotonic_increasing
    assert full[['inv','nx','model']].notna().all().all()
    assert full.date.max()==pd.Timestamp('2026-12-23')
    full['release']=full.release.fillna('').str.replace(r'\s+',' ',regex=True).str.strip()
    full['restored']=full.date.isin(missing)
    g=full.groupby('target')
    full['previous']=g.date.shift()
    full['prior']=g.model.shift()
    full['delta']=g.model.diff()
    full['dnx']=g.nx.diff()
    full['dinv']=g.inv.diff()
    full['age_days']=(full.date-full.previous).dt.days
    full['cut']=full.delta.le(-1)
    full['aei']=full.release.str.contains(r'adv(?:anced?)?\.?\s*econ|adv(?:ance)?\.?\s*(?:goods|trade)|\baei\b',
                                         case=False,regex=True)
    full['trade_story']=full.aei|full.release.str.contains(r'\btrade\b',case=False)
    full['trade_led']=full.trade_story & full.dnx.le(-1) & full.cut
    # Avoid using "TrackRecord" dates. Contributions contains dated BEA first-print rows.
    first=done.sort_values('date')[['date','target','model','inv','nx']].copy()
    first.columns=['bea_date','target','bea_unrounded','bea_inv','bea_nx']
    assert first.target.is_unique
    assert sha256(data).hexdigest()
    return full,first,sha256(data).hexdigest()


def standardize(x):
    """Signed actual less archived forecast, using only past observations of the same series."""
    prior=x.shift().expanding(min_periods=12)
    return (x-prior.mean())/prior.std()


def calendars():
    raw=(D/'.cache/t01/ff.csv').read_bytes()
    assert sha256(raw).hexdigest()==FF
    a=pd.read_csv(BytesIO(raw),header=None,names=['stamp','currency','impact','name','actual','forecast','prev'])
    a=a[a.currency.eq('USD')].copy()
    ts=pd.to_datetime(a.stamp,utc=True).dt.tz_convert(NY).dt.tz_localize(None)
    a['date']=ts.dt.normalize()
    a['ny']=ts.dt.strftime('%H:%M')
    a=a.sort_values('date')
    ff=a.loc[a.name.eq('Goods Trade Balance'),['date','ny','actual','forecast']].copy()
    ff['source']='ForexFactory'
    ff['also_full']=ff.date.isin(a.loc[a.name.eq('Trade Balance'),'date'])
    for c in ('actual','forecast'):
        ff[c]=ff[c].str.rstrip('B').astype(float)
    tv=json.loads(fetch('tv_current').read_bytes())
    rec,=[e for e in tv['events'] if e['country']=='US' and e['title']=='Goods Trade Balance Adv'
          and e['date'].startswith('2026-12-28')]
    vintage=pd.read_csv(BytesIO(blob(INPUTS,'us_surveys/us_calendar_tradingview_20261226.csv')))
    prior=vintage[vintage.id.astype(str).eq(rec['id'])].iloc[0]
    assert np.isnan(prior.actual) and prior.forecast==-148 and rec['actual']==-162.7
    ff.loc[len(a)+1000000]=[END,'08:30',rec['actual'],prior.forecast,'TradingView 26 Dec',False]
    ff['tv_after']=np.where(ff.date.eq(END),rec['forecast'],np.nan)
    ff['surprise']=(ff.actual-ff.forecast).round(4)
    ff['z']=standardize(ff.surprise.where(ff.source.eq('ForexFactory')))
    ff.loc[ff.date.eq(END),'z']=np.nan
    ff['ref_month']=(ff.date.dt.to_period('M')-1).astype(str)
    # Irregular calendars are not necessarily for the month immediately before the release.
    ff.loc[ff.also_full|ff.date.between('2018-12-01','2019-05-31'),'ref_month']=None
    assert ff.date.is_unique and len(ff)==134
    first=a[a.name.eq('Advance GDP q/q') | ((a.date=='2025-12-23')&(a.name=='Prelim GDP q/q'))].copy()
    for c in ('actual','forecast'):
        first[c]=first[c].str.rstrip('%').astype(float)
    first['gdp_surprise']=(first.actual-first.forecast).round(4)
    first['gdp_z']=standardize(first.gdp_surprise)
    return ff.reset_index(drop=True),first


def events():
    full,official,checksum=estimates()
    goods,first=calendars()
    # Date checks independent of market responses or subsequent GDP outcomes.
    aud=[]
    for yr in range(2015,2027):
        u=full[full.date.dt.year==yr]
        g=goods[goods.date.dt.year==yr]
        missing=set(range(7 if yr==2015 else 1,13))-set(g.date.dt.month)
        dupe=g.date[g.date.dt.month.duplicated(keep=False)]
        aud.append(dict(year=yr,goods=len(g),without_forecast=g.forecast.isna().sum(),
                        missing_months=' '.join(str(x) for x in sorted(missing)),
                        repeated_months=' '.join(dupe.dt.strftime('%Y-%m-%d')),
                        gdpnow_rows=len(u),changes=u.delta.notna().sum(),longest_days=u.age_days.max(),
                        gaps_gt10=' '.join(u.loc[u.age_days>10,'date'].dt.strftime('%Y-%m-%d')),
                        restored_from_archives=' '.join(u.loc[u.restored,'date'].dt.strftime('%Y-%m-%d')),
                        first_gdp=len(first[first.date.dt.year==yr])))
    assert full.target.dt.to_period('Q').nunique()==51
    assert len(first[first.date>='2015-01-01'])==48
    assert all(r['gdpnow_rows']>80 for r in aud)
    save(pd.DataFrame(aud),'audit')
    # Preserve every candidate and every same-quarter update before examining responses.
    use=full[full.date>='2015-01-01'].copy()
    save(use[['date','target','previous','cut','trade_led','aei','restored']],'dates')
    save(goods[['date','ny','source','also_full']],'release_dates')
    records=[]
    for k in SOURCES:
        fetch(k)
        records.append(dict(id=k,**json.loads((W/(k+'.json')).read_text())))
    records.extend([dict(id='Atlanta Fed',url=f'https://github.com/mayank201181/Claudemacrotrades/blob/{INPUTS}/us_surveys/gdpnow_history.xlsx',sha256=checksum,utc='2026-12-26 via codex-inputs'),
                    dict(id='TradingView preliminary',url=f'https://github.com/mayank201181/Claudemacrotrades/blob/{INPUTS}/us_surveys/us_calendar_tradingview_20261226.csv',sha256=sha256(blob(INPUTS,'us_surveys/us_calendar_tradingview_20261226.csv')).hexdigest(),utc='2026-12-26 via codex-inputs'),
                    dict(id='ForexFactory',**json.loads((D/'.cache/t01/ff.csv.json').read_text()))])
    save(pd.DataFrame(records),'sources')
    fred=pd.read_csv(fetch('fred1'))
    assert fred.iloc[-1].date=='2026-10-01' and abs(fred.value.iloc[-1]-use.model.iloc[-1])<.0001
    return use,goods,official,first


if __name__=='__main__':
    u,g,_,_=events()
    print(len(u),len(g))
