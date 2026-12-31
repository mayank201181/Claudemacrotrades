"""Descriptive hourly extension. Requires only the two fixed panels."""
from state_B import *
from hour_panel import COLS, SYMBOLS, FUT, FX, NY
from stats_A import one

def window(sym,d):
    if sym=='CL=F':return (d.day>=11)&(d.day<=25)
    if sym not in FUT:return np.zeros(len(d),bool)
    lo,hi=(1,16) if sym=='NIY=F' else (7,23)
    return (d.month%3==0)&(d.day>=lo)&(d.day<=hi)

def trend(c):
    return np.sign((c.rolling(5).mean()-c.rolling(35).mean()).round(11))

def instrument(sym,raw):
    if sym in FUT:return FUT[sym][:2]
    if sym=='XAUUSD':return 'GOLD','metals'
    return sym,'dollar_pairs'

def build(sym,df):
    idx=pd.DatetimeIndex(pd.to_datetime(df.utc_start,unit='s',utc=True)).tz_convert(NY).tz_localize(None)
    assert idx.is_unique and idx.is_monotonic_increasing
    x=df[COLS].set_axis(idx)
    dt=idx+pd.Timedelta(hours=7)
    day=dt.normalize()
    win=window(sym,day)
    gap=(x.open-x.close.shift()).where(win,0).fillna(0)
    adj=x.sub(gap.cumsum(),axis=0)
    if sym in FUT:
        gapcheck=(adj.open-adj.close.shift()).to_numpy()[win]
        assert np.nanmax(abs(gapcheck))<1e-7
    log=pd.DataFrame(dict(symbol=sym,ny_hour_start=idx[win],session=day[win],
                         removed_ticks=gap.to_numpy()[win]/(FUT[sym][2] if sym in FUT else 1)))
    # Commit the daily mark if the last trading hour is present.
    z=dt.hour==23
    daily=pd.DataFrame(dict(close=adj.close.to_numpy()[z],raw=x.close.to_numpy()[z]),index=day[z])
    daily.index.name='session'
    adj=adj.assign(day=day,slot=dt.hour//4,raw=x.close)
    bars=adj.groupby(['day','slot']).agg(dict(open='first',high='max',low='min',close='last',raw='last'))
    bars['hours']=adj.groupby(['day','slot']).size()
    bars=bars.reset_index()
    required=np.where((bars.slot==0)&(sym not in FX),3,4)
    bars=bars.loc[bars.hours==required].copy().reset_index(drop=True)
    bars['end']=bars.day+pd.to_timedelta(4*bars.slot-3,unit='h')
    assert bars.end.is_unique and bars.end.is_monotonic_increasing
    bars['segment']=(bars.end.diff()>pd.Timedelta(days=30)).cumsum()
    return bars,daily,log

def signals(sym,part,daily):
    a=part.copy().reset_index(drop=True)
    d=daily.loc[a.day.min():a.day.max()].copy()
    if len(d)<150 or len(a)<35:return None
    d['D']=trend(d.close)
    week=d.index.to_period('W-FRI')
    wc=d.close.groupby(week).last()
    # Friday week close enters no earlier than the Friday 17 NY cutoff.
    wc.index=wc.index.to_timestamp(how='end').normalize()+pd.Timedelta(hours=17)
    end=pd.DatetimeIndex(a.end)
    dc=d.index+pd.Timedelta(hours=17)
    a['W']=trend(wc).reindex(end,method='ffill').to_numpy()
    a['D']=d.D.set_axis(dc).reindex(end,method='ffill',tolerance='5D').to_numpy()
    a['last_d']=pd.Series(dc,index=dc).reindex(end,method='ffill').to_numpy()
    a['last_w']=pd.Series(wc.index,index=wc.index).reindex(end,method='ffill').to_numpy()
    a['unit']=(1.2533*d.close.diff().abs().rolling(21).mean()).set_axis(dc).reindex(a.day,method='ffill').to_numpy()
    a['mom']=states.desk(a,.5 if sym in FX else .25)
    x=np.sign(a.mom.astype(float))
    x.iloc[:34]=np.nan
    mask=(x*x.replace(0,np.nan).ffill().shift()<0)&x.shift(3).notna()
    for j in (1,2,3):mask&=x!=x.shift(j)
    session,dates=pd.factorize(a.day)
    a['session_id']=session
    turn=np.zeros(len(a),int)
    prev=-5
    for i in np.flatnonzero(mask):
        if session[i]>=prev+5:
            turn[i]=int(x.iat[i])
            prev=session[i]
    a['turn']=turn
    assert (np.diff(session[turn!=0])>=5).all()
    mapped,cls=instrument(sym,a)
    a['cost']=costs(mapped,cls,a.raw.to_numpy())[0]/a.unit.where(a.unit>0)
    a['symbol']=sym
    a['market']=mapped
    a['group']='FX' if sym in FX else 'futures' if sym in FUT else 'gold'
    a['week']=np.asarray((a.day-pd.Timestamp(BASE)).dt.days//7)
    a['clock_week']=a.day.dt.to_period('W-FRI').dt.end_time.dt.normalize()
    return a

def outcomes(sym,a):
    valid=(a.turn!=0)&(a.D*a.W>0)&(a.unit>0)&(a.end.shift(-1)-a.end<=pd.Timedelta(days=4))
    i=np.flatnonzero(valid)
    if not len(i):return []
    out=[]
    e=i+1
    key=a.session_id.to_numpy()*6+a.slot.to_numpy()
    loc=pd.Index(key)
    dates=pd.DatetimeIndex(a.day)
    all_dates=pd.date_range(dates.min(),dates.max(),freq='D')
    role=np.cumsum(window(sym,all_dates))
    pos=all_dates.get_indexer(dates)
    c=a.close.to_numpy()
    for h in range(1,6):
        ex=loc.get_indexer(key[e]+6*h)
        take=(ex>=0)&((dates.year[i]<2019)==(dates.year[ex]<2019))
        t,j,k=i[take],e[take],ex[take]
        assert (a.slot.to_numpy()[j]==a.slot.to_numpy()[k]).all()
        assert (a.session_id.to_numpy()[k]-a.session_id.to_numpy()[j]==h).all()
        r=a.iloc[t][['symbol','market','group','segment','day','week','end','slot','last_d','last_w','D','W','mom','turn','unit','cost']].copy()
        r['h']=h
        r['entry']=a.end.to_numpy()[j]
        r['exit']=a.end.to_numpy()[k]
        r['exit_day']=dates[k]
        r['side']=np.where(r.turn*r.D>0,'with','against')
        r['gross']=r.turn*(c[k]-c[j])/r.unit
        r['net']=r.gross-r.cost
        r['roll_window']=(role[pos[k]]-role[pos[t]]+window(sym,dates[t]).astype(int))>0
        assert (r.last_d<=r.end).all() and (r.last_w<=r.end).all()
        out.append(r)
    return out

def summarize(ev):
    rows=[]
    year=ev.day.dt.year
    for slice_name,keep in [('outside_roll',~ev.roll_window),('adjusted_all',ev.day.notna())]:
        for period,sel in [('all',year>0),('through_2018',year<=2018),('2019_2026',year>=2019),('2025_2026',year>=2025)]:
            for h,q in ev[keep&sel].groupby('h'):
                for key,g in [('all',q),*q.groupby('group'),*q.groupby('symbol')]:
                    rec=dict(sample=slice_name,period=period,h=h,scope=key,markets=g.symbol.nunique(),
                             first=g.day.min(),last=g.day.max(),weeks=g.week.nunique())
                    for side in ['with','against']:
                        z=g[g.side==side]
                        r=one(z.week.to_numpy(),z.gross.to_numpy(),z.cost.to_numpy())[0]
                        rec.update({side+'_'+k:v for k,v in r.items() if k!='se'})
                    for stat in ['gross','net']:
                        rec[stat+'_gap']=rec['with_'+stat]-rec['against_'+stat]
                    rows.append(rec)
    return pd.DataFrame(rows)
def main():
    verify()
    for r in (OUT/'freeze_H4.sha256').read_text().splitlines():
        check,f=r.split('  ')
        assert hashlib.sha256((OUT/f).read_bytes()).hexdigest()==check
    b=states.read()
    data=pd.read_csv(OUT/'panel/hourly.csv.gz',float_precision='round_trip')
    assert set(SYMBOLS)==set(data.symbol)
    ev=[];coverage=[];rolls=[]
    for sym,d in data.groupby('symbol',sort=False):
        bars,daily,log=build(sym,d)
        if len(log):rolls.append(log)
        compare=b[(b.market==sym)&b.clock.str.startswith('17:00')].close
        chk=abs(daily.raw/compare-1).dropna()*1e4
        frames=[]
        for seg,z in bars.groupby('segment'):
            a=signals(sym,z,daily)
            if a is None:continue
            frames.append(a)
            ev.extend(outcomes(sym,a))
        s=pd.concat(frames)
        nturn=s.turn.ne(0)
        coverage.append(dict(symbol=sym,market=s.market.iat[0],source='Yahoo 60m' if sym in FUT else 'Dukascopy BID',
            hourly=len(d),slots=len(bars),days=bars.day.nunique(),daily_closes=len(daily),first=bars.day.min(),
            last=bars.day.max(),segments=len(frames),turns=nturn.sum(),both_judges_same=(nturn&(s.D*s.W>0)).sum(),
            candidate_roll_hours=len(log),nonzero_removed=(log.removed_ticks.abs()>1e-5).sum(),
            ny_fx_checks=len(chk),median_abs_bp=chk.median(),p99_abs_bp=chk.quantile(.99)))
        print(sym,len(bars),nturn.sum())
    all_ev=pd.concat(ev,ignore_index=True)
    save('h4_coverage.csv',coverage)
    save('rolls.csv',pd.concat(rolls))
    save('h4.csv',summarize(all_ev))
    save('h4_events.csv.gz',all_ev)
if __name__=='__main__':main()
