"""Same-source exact release endpoints. No bar after 14:00 NY enters the pre mark."""
import io
import json
import numpy as np
import pandas as pd
from t08_inputs import D, W, save, NY, ROOT
from common import get, yahoo, audit
from markets import price
from intraday import five
from paths import paths

ARCHIVE='https://raw.githubusercontent.com/codetestlearn/gold-backtester/b3cdcc94990434087d951731144482c2521c919a/data/dxy/download/'
H1='https://raw.githubusercontent.com/mm01rahman/AFRP-Datasets/dfd18955373d9e549a706462b512d9a270c311fe/raw/dxy/dxy_1h_raw.csv'
SPXTAIL='https://raw.githubusercontent.com/Alexduanran/spx-0dte-archive/53495c43bb3c6df82a0ed0462b9ff0fa278f5fb6/features/intraday.csv'
DXYTAIL='https://raw.githubusercontent.com/Kubula-xu/claude-finance-data/6bc3bfcb8c536e20a879e87ced1e501b06ef34e8/data/dxy_15m.csv'
LABEL={'ZT=F':'TU','ZN=F':'TY','^GSPC':'SPX','DX-Y.NYB':'DXY'}
CLOSE={'TU':15,'TY':15,'SPX':16,'DXY':17}

def dxy():
    series=[]
    for year in range(2018,2027):
        end=str(year+1)+'-01-01' if year<2026 else '2026-07-19'
        name=f'dollaridxusd-m5-bid-{year}-01-01-{end}.csv'
        a=pd.read_csv(io.BytesIO(get(ARCHIVE+name,'08_'+name)))
        a.index=pd.to_datetime(a.timestamp,unit='ms',utc=True)+pd.Timedelta(minutes=5)
        series.append(a.close.where(a.close.between(a.low,a.high)&a.volume.gt(0)))
    out=pd.concat(series,verify_integrity=True).sort_index()
    audit('DXY USD index bid proxy',out.groupby(out.index.tz_localize(None).normalize()).last(),ARCHIVE,
          'M5 completed UTC bars','08_dxybid','5 minute proxy only, DXY index daily separate')
    h=yahoo('DX-Y.NYB','1h').close
    q=h[h.index.tz_convert(NY).hour==14].dropna()
    prior=q.index-pd.Timedelta(hours=1)
    valid=pd.DataFrame({'index':q.to_numpy()-h.reindex(prior).to_numpy(),
                        'bid':out.reindex(q.index+pd.Timedelta(hours=1)).to_numpy()-out.reindex(q.index).to_numpy()}).dropna()
    print('bid change against hourly index',len(valid),valid['index'].corr(valid.bid),flush=True)
    assert valid['index'].corr(valid.bid)>.95
    return out

def check_path(x,start,minutes,step):
    stamps=pd.date_range(start,periods=minutes//step+1,freq=f'{step}min')
    path=x.reindex(stamps)
    ok=path.notna()&path.gt(0)
    return path.where(ok.cummin())

def pct(x,y):
    return 100*(y/x-1) if pd.notna(x) and pd.notna(y) and x>0 and y>0 else np.nan

def window(x,key,step,date,next_day):
    started=date.tz_localize(NY)+pd.Timedelta(hours=14)
    delta=(CLOSE[key]-14)*60
    path=check_path(x,started,delta,step)
    before=path.iloc[0]
    close=path.iloc[-1]
    next_close=np.nan
    if pd.notna(next_day) and (next_day-date).days<=2 and pd.notna(close):
        next_close=x.get(next_day.tz_localize(NY)+pd.Timedelta(hours=CLOSE[key]),np.nan)
    return {'m30':pct(before,path.iloc[30//step]) if step<=30 else np.nan,
            'm60':pct(before,path.iloc[60//step]),'release_close':pct(before,close),
            'release_next':pct(before,next_close),'next_leg':pct(close,next_close)}

def run():
    x=pd.read_csv(D/'08_calendar.csv',parse_dates=['date'])
    x=x[~x.scheduled_only].copy()
    rows=[]
    for sym,key in LABEL.items():
        day=paths(price(sym),(0,1)).reindex(x.date)
        hist=dxy() if key=='DXY' else five(sym)
        name={'DXY':'USD index bid M5 proxy','SPX':'SPX M1 on M5 grid','TU':'TU M5','TY':'TY M5'}[key]
        m5=yahoo(sym,'5m').close
        m5.index=m5.index+pd.Timedelta(minutes=5)
        h1=yahoo(sym,'1h').close
        if key=='DXY':
            afr=pd.read_csv(io.BytesIO(get(H1,'08_DXY_H1.csv')),index_col=0,parse_dates=[0]).close
            assert (h1-afr).abs().dropna().lt(.001).mean()>.99
            h1=pd.concat([afr.loc[:'2024-12-28'],h1],verify_integrity=True)
            audit('DXY H1 archive',afr.groupby(afr.index.tz_localize(None).normalize()).last(),H1,
                  'hourly UTC opening stamps','08_dxyhour')
        h1.index=h1.index+pd.Timedelta(hours=1)
        if key=='SPX':
            r=pd.read_csv(io.BytesIO(get(SPXTAIL,'08_spx5.csv')))
            r.index=pd.to_datetime(r.date+' '+r.time).dt.tz_localize(NY).dt.tz_convert('UTC')+pd.Timedelta(minutes=5)
            patch=r.close
            matches=(patch-m5).abs().dropna()
            assert len(matches)>=2500 and set(matches[matches>.001].index.strftime('%Y-%m-%d'))<={'2026-11-12','2026-11-19'}
            # Only the 7 and 8 October paths are used from this archive. Yahoo handles November.
            patch=patch.loc[:'2026-10-31']
            audit('SPX 5m tail',r.close.groupby(r.index.tz_localize(None).normalize()).last(),
                  SPXTAIL,'NY start, translated to completed bar','08_spx5')
        elif key=='DXY':
            r=pd.read_csv(io.BytesIO(get(DXYTAIL,'08_dxy15.csv')),parse_dates=[0],index_col=0)
            patch=r.Close
            patch.index=patch.index+pd.Timedelta(minutes=15)
            accuracy=(patch-h1).abs().dropna()
            assert len(accuracy)>100 and accuracy.median()<.001
            audit('DXY M15',patch.groupby(patch.index.tz_localize(None).normalize()).last(),
                  DXYTAIL,'UTC start, translated to completed bar','08_dxy15')
        print(key,hist.first_valid_index(),hist.last_valid_index(),flush=True)
        for p in x.itertuples():
            d=p.date
            q=day.loc[d]
            nextdate=q.d1_date if pd.notna(q.d1_date) and (q.d1_date-d).days<=2 else pd.NaT
            obs=dict(date=d,asset=key,prior=q.pre,next_date=nextdate,D0=q.d0,
                     next_day=pct(q.d0_px,q.d1_px) if pd.notna(nextdate) else np.nan,
                     d0_dec=q.d0_dec,d0_jan=q.d0_jan,source='',nominal=False)
            if pd.notna(nextdate) and nextdate.year!=d.year:
                obs.update(next_dec=0.,next_jan=obs['next_day'])
            start=d.tz_localize(NY)+pd.Timedelta(hours=14)
            # Never silently substitute 14:00 for an early release or a clock discrepancy.
            if p.status!='clock conflict' and (p.fed_et=='14:00' or pd.isna(p.fed_et)):
                obs['nominal']=pd.isna(p.fed_et)
                if hist.index.min()<=start<=hist.index.max():
                    tape,step,src=hist,5,name
                elif m5.index.min()<=start<=m5.index.max():
                    tape,step,src=m5,5,'Yahoo M5'
                elif key in ('SPX','DXY') and patch.index.min()<=start<=patch.index.max():
                    tape,step,src=(patch,5,'SPX M5 tail') if key=='SPX' else (patch,15,'DXY M15 tail')
                elif h1.index.min()<=start<=h1.index.max() and key!='SPX':
                    tape,step,src=h1,60,'Yahoo H1'
                else:
                    tape=None
                if tape is not None:
                    moves=window(tape,key,step,d,nextdate)
                    obs.update(moves)
                    obs['source']=src
                    if pd.notna(nextdate) and nextdate.year!=d.year:
                        obs.update(release_next_dec=moves['release_close'],release_next_jan=moves['next_leg'])
            rows.append(obs)
        del hist
        five.cache_clear()
    q=pd.DataFrame(rows)
    for first in ['m30','m60']:
        for end in ['m60','release_close','release_next']:
            if first==end:continue
            good=q[first].notna()&q[first].ne(0)&q[end].notna()
            q['keep_'+first+'_'+end]=np.sign(q[first]).eq(np.sign(q[end])).astype(float).where(good)
    q['keep_D0_D1']=(q.D0*(100*((1+q.D0/100)*(1+q.next_day/100)-1))>0).astype(float).where(q.D0.ne(0)&q.D0.notna()&q.next_day.notna())
    for col in ['next_dec','next_jan','release_next_dec','release_next_jan']:
        if col not in q:q[col]=np.nan
    save(q,'marks')
    rows=[json.loads(p.read_text()) for p in sorted((ROOT/'.work/public').glob('08_*.json'))]
    save(pd.DataFrame(rows),'market_sources')
    print(q.groupby('asset')[['m30','m60','release_close','release_next','D0','next_day']].count())
    print(q.groupby(['asset','source']).size())

if __name__=='__main__':run()
