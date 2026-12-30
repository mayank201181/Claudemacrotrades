"""D14.1 fixed claims calendar. All changes are percent of the same price series."""
import numpy as np
import pandas as pd
from t01_calendar import D, NY, DAY, W, save
from markets import price
from intraday import five
from common import yahoo
from clocks import minutes
from paths import paths

def exact(s, marks, step, times):
    """Accept complete in-session bar grids only. No forward fill across an absent interval."""
    assert s.index.is_unique
    grid=pd.date_range('2001-01-01',periods=times[-1]//step+1,freq=f'{step}min')
    idx=(marks.to_numpy(dtype='datetime64[ns]')[:,None]+(grid-grid[0]).to_numpy()[None,:]).reshape(-1)
    a=s.reindex(pd.to_datetime(idx,utc=True)).to_numpy().reshape((len(marks),-1))
    good=np.minimum.accumulate(np.isfinite(a)&(a>0),axis=1)
    return pd.DataFrame({n:np.where(good[:,n//step],100*(a[:,n//step]/a[:,0]-1),np.nan) for n in times})

def run():
    events=pd.read_csv(D/'01_events.csv',parse_dates=['date'],keep_default_na=False)
    sessions=events.date
    marks=(sessions+pd.Timedelta('08:30:00')).dt.tz_localize(NY).dt.tz_convert('UTC')
    regular=events.clock_ET.eq('08:30')
    rows=[]
    for sym,key in [('ZT=F','TU'),('ZN=F','TY'),('EURUSD=X','EURUSD')]:
        x=price(sym)
        day=paths(x,(0,1)).reindex(sessions).reset_index(drop=True)
        q=events[['date','group']].copy()
        q['asset']=key
        q['prior_date']=day.pre
        q['next_date']=day.d1_date
        q['D0']=day.d0.where((sessions-day.pre).dt.days.le(5))
        q['next']=100*(day.d1_px/day.d0_px-1).where((day.d1_date-sessions).dt.days.between(1,2))
        # Daily legs begin at successive closes. A turn on the final close has a zero-length first leg.
        for col,beg,end in [('D0',day.pre,sessions),('next',sessions,day.d1_date)]:
            turn=beg.dt.year.ne(end.dt.year)&q[col].notna()
            q[col+'_to_year_close']=0.0
            q.loc[~turn,col+'_to_year_close']=np.nan
            q[col+'_from_year_close']=q[col].where(turn)
        horizon=510 if key=='EURUSD' else 390
        times=[30,60,horizon]
        if key=='EURUSD':
            raw=minutes('EURUSD',start='2007-01-01').close
            source='OANDA M1'
            step=1
        else:
            raw=five(sym)
            source=key+' M5'
            step=5
        print(key,raw.first_valid_index(),raw.last_valid_index(),flush=True)
        r=exact(raw,marks,step,times)
        mini=yahoo(sym,'5m').close
        mini.index=mini.index+pd.Timedelta(minutes=5)
        tail=exact(mini,marks,5,times)
        use_tail=marks.gt(raw.last_valid_index())
        q['source']=np.where(use_tail,'Yahoo M5',source)
        for n,col in zip(times,['m30','m60','release_close']):
            q[col]=r[n].where(~use_tail,tail[n]).where(regular)
        # Separate broad proxy, never combine with exact release marks.
        hourly=yahoo(sym,'1h').close
        hourly.index=hourly.index+pd.Timedelta(hours=1)
        proxy=exact(hourly,marks-pd.Timedelta(minutes=30),60,[60,horizon+30])
        q['hour_08_09']=proxy[60].where(regular&q.m30.isna())
        q['hour_08_close']=proxy[horizon+30].where(regular&q.release_close.isna())
        q.loc[q.m30.isna()&q.m60.isna()&q.release_close.isna(),'source']=''
        print(q.select_dtypes('number').count(),flush=True)
        rows.append(q)
        del raw
    out=pd.concat(rows,ignore_index=True)
    save(out,'marks')

if __name__=='__main__':run()
