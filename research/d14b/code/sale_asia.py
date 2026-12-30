"""Independent OANDA 2y CFD proxy for missing overnight TU, never combined in a return."""
import io
import zipfile
import numpy as np
import pandas as pd
from sale_tu import TICKS, COST_TICKS, move


def tape(years):
    frames=[]
    with zipfile.ZipFile('.cache/min/US2.zip') as z:
        for n in sorted(z.namelist()):
            if '/1/' not in n or not n.endswith('.parquet'):
                continue
            month=n.split('_1_')[-1].split('_to_')[0][:7]
            if month not in years:
                continue
            f=pd.read_parquet(io.BytesIO(z.read(n)))
            if len(f)<1000:
                continue
            ok=((f.volume>0)&(f.low>0)&f.close.between(f.low,f.high)&f.open.between(f.low,f.high)&(f.time%60==0))
            f=f.loc[ok]
            t=pd.to_datetime(f.time.astype('int64')+60,unit='s',utc=True)
            f=f.set_index(t.dt.tz_convert('America/New_York').dt.tz_localize(None))
            frames.append(f[['open','close','low','high']])
    out=pd.concat(frames).sort_index()
    return out[~out.index.duplicated(keep=False)]


def proxy(p,trading):
    years={month for y in p.date.dt.year.unique() for month in [f'{y}-11',f'{y}-12',f'{y+1}-01']}
    f=tape(years)
    dd=pd.DatetimeIndex(f.index-pd.Timedelta(minutes=1)+pd.Timedelta(hours=6)).normalize()
    groups=f.groupby(dd)
    adr=(groups.high.max()-groups.low.min()).where(groups.size()>=60)*TICKS
    out=[]
    for a in p.itertuples():
        d=a.date
        cal=dict(prior=a.pre+pd.Timedelta(a.prior_clock+':00'),open=d-pd.Timedelta(hours=6),
                 asia=d-pd.Timedelta(hours=2),ny0830=d+pd.Timedelta(hours=8,minutes=30),
                 ny1100=d+pd.Timedelta(hours=11),bid=d+pd.Timedelta(a.deadline_et+':00'),
                 close=d+pd.Timedelta(hours=15),next=a.next_date+pd.Timedelta(hours=15))
        row=dict(date=d,deadline=a.deadline_et,verified=a.verified_cut)
        for name,time in cal.items():
            if name=='open':
                g=f.loc[time+pd.Timedelta(minutes=1):time+pd.Timedelta(minutes=6)]
                px=g.open.iloc[0] if len(g) else np.nan
                error=(g.index[0]-time).total_seconds()/60-1 if len(g) else np.nan
            else:
                g=f.loc[time-pd.Timedelta(minutes=5):time]
                px=g.close.iloc[-1] if len(g) else np.nan
                error=(time-g.index[-1]).total_seconds()/60 if len(g) else np.nan
            row[name]=px
            row['lag_min_'+name]=error
        for start,end in [('prior','open'),('prior','asia'),('prior','ny0830'),('prior','ny1100'),('prior','bid'),
                          ('prior','close'),('open','asia'),('asia','ny0830'),('ny0830','ny1100'),('ny1100','bid'),
                          ('bid','close'),('bid','next'),('asia','bid'),('asia','close'),('asia','next'),('close','next')]:
            key=start+'_'+end
            row[key]=move(row[start],row[end])
            if end=='next':
                row[key+'_dec']=move(row[start],row['close']) if d.year!=a.next_date.year else np.nan
                row[key+'_jan']=move(row['close'],row[end]) if d.year!=a.next_date.year else np.nan
        row['asia_close_net']=row['asia_close']-COST_TICKS
        row['tu_prior_close']=a.prior_close
        row['tu_0830_close']=a.m0830_close
        row['cfd_0830_close']=move(row['ny0830'],row['close'])
        row['tu_asia_close']=a.asia_close
        row['adr20_ticks']=adr.reindex(trading[trading<d][-20:]).mean(skipna=False)
        for label in ['prior','asia']:
            h=f.loc[cal[label]+pd.Timedelta(minutes=1):cal['close']]
            row[label+'_bars']=len(h)
            row[label+'_max_gap_min']=h.index.to_series().diff().dt.total_seconds().max()/60
            for suffix,extreme in [('min',h.high.max()),('max',h.low.min())]:
                bp=move(row[label],extreme)-COST_TICKS
                row[label+'_'+suffix+'_net_price_bp']=bp*100/TICKS
                row[label+'_'+suffix+'_net_adr']=bp/row['adr20_ticks'] if row['adr20_ticks']>0 else np.nan
        out.append(row)
    return pd.DataFrame(out)
