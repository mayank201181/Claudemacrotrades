"""Independent H4 reconstruction. From workspace root use
OPENBLAS_NUM_THREADS=1 nice -n 15 flock work/heavy.lock python3 out/code/hourly.py
"""
import numpy as np
import pandas as pd
from pathlib import Path

P = Path("pack")
B = Path("out/b_small")
L = P / "b_large"
A = P / "a_out"
HOUR = pd.Timedelta(hours=1)
DAY = 24*HOUR
tick = {'CL=F':.01, 'NIY=F':5, 'NQ=F':.25, 'ES=F':.25}
under = dict(zip(['ES=F','NQ=F','NIY=F','CL=F','XAUUSD'],['SPX','NDX','N225','WTI','GOLD']))
costs = pd.read_csv(A/'costs.csv').fillna({'A33_quote_units':0}).set_index('market')
marks = pd.read_csv(A/'panel/bars.csv.gz',parse_dates=['date']).set_index(['market','date']).close
audit,removals,clockcheck = [],[],[]

def weekly_index(t):
    return (t-pd.Timestamp("2000-01-01"))//(7*DAY)

def prep(sym,z,adjust=True):
    # local wall time. No weekend session can span either DST transition.
    z = z.copy()
    z.index = pd.DatetimeIndex(pd.to_datetime(z.utc_start,unit='s',utc=True)).tz_convert("America/New_York").tz_localize(None)
    assert z.index.is_unique and z.index.is_monotonic_increasing
    assert (z.index.floor("h")==z.index).all()
    assert (z.low>0).all() and (z.low<=np.minimum(z.open,z.close)).all() and (z.high>=np.maximum(z.open,z.close)).all()
    d = (z.index+7*HOUR).normalize()
    md = d.month*100 + d.day
    assert (d.day_of_week<5).all() and not np.isin(md,[101,1225]).any()
    assert d.max()<=pd.Timestamp("2026-12-30")
    z['raw'] = z.close
    z['day'] = d
    z['slot'] = ((z.index.hour+7)%24)//4
    z['roll'] = False
    if sym in tick:
        lo,hi = {'CL=F':(11,25),'NIY=F':(1,16)}.get(sym,(7,23))
        q = (sym=='CL=F')|(d.month%3==0)
        z['roll'] = q & (lo<=d.day) & (d.day<=hi)
        gap = (z.open-z.close.shift()).where(z.roll,0).fillna(0)
        if adjust:
            removals.append(pd.DataFrame(dict(symbol=sym,ny_hour_start=z.index,session=d,removed_ticks=gap/tick[sym])).loc[z.roll])
            cols = ['open','low','high','close']
            z[cols] = z[cols].sub(gap.cumsum(),axis=0)
    s = z.groupby(['day','slot']).agg(open=('open','first'),high=('high','max'),low=('low','min'),close=('close','last'),raw=('raw','last'),n=('close','size')).reset_index()
    first3 = (s.slot==0)&(sym in under)
    assert not (sym in under and (z.index.hour==17).any())
    s = s.loc[s.n==np.where(first3,3,4)].copy()
    s["end"] = s.day+pd.to_timedelta(s.slot*4-3,unit='h')
    roll = z['roll'].groupby(d).max()
    s['rolln'] = s.day.map(roll.cumsum())
    s['roll0'] = s.rolln-s.day.map(roll)
    s['week'] = weekly_index(s.day)
    s['session'] = pd.factorize(s.day)[0]
    d17 = z.close[z.index.hour==16].copy()
    d17.index = d17.index.normalize()
    s['mark'] = s.day.map(d17)
    if adjust and sym not in under:
        endofday = d17
        c = marks.loc[sym].reindex(endofday.index)
        err = 1e4*(endofday/c-1).abs()
        # compare one-hour cut mistakes where corresponding hours exist
        early = z.close.reindex(endofday.index+15*HOUR).to_numpy()
        delta = 1e4*(early/c-1).abs()
        clockcheck.append(dict(symbol=sym,common=err.count(),missing=err.isna().sum(),nonzero=(err>1e-7).sum(),
            max_abs_bp=err.max(),summer=(endofday.index.month==7).sum(),winter=(endofday.index.month==1).sum(),
            hour_early_median_abs_bp=delta.median()))
    # check daily, weekly and roll date definitions against the raw hours
    return s

def trend(c):
    return np.sign((c.rolling(5).mean()-c.rolling(35).mean()).round(11))

def momentum(s,b):
    h,l,c = s.high,s.low,s.close
    tr = np.maximum(h,c.shift())-np.minimum(l,c.shift())
    ma = c.rolling(5).mean()
    gap = c-ma
    band = b*tr.rolling(20).mean()
    override = np.select([c<l.rolling(5).min().shift(),c>h.rolling(5).max().shift(),c < ma-band,c > ma+band],[-2,2,-1,1])
    m = np.zeros(len(s),int)
    side = np.sign(gap.to_numpy())
    for i in range(34,len(s)):
        a = m[i-1]
        m[i] = override[i] or (a//2 if a*side[i]<0 and abs(a)==2 else a)
    return m

def turn(m,sessions,q):
    prior,accepted = 0,-10
    fl = np.zeros_like(m)
    last = {-1:-100,1:-100}
    for i,d in enumerate(np.sign(m)):
        if d:
            if prior==-d and i>=q and i-last[d]>q and sessions[i]-accepted>=5:
                fl[i] = d
                accepted = sessions[i]
            last[d] = i
            prior = d
    return fl

def events(sym,s,mode='base',q=3):
    asset = under.get(sym,sym)
    cl = 'futures' if sym in tick else ('gold' if sym=='XAUUSD' else 'FX')
    s = s.reset_index(drop=True)
    daily = s.loc[s.mark.notna(),["day","mark"]].drop_duplicates().rename(columns={"mark":"close"})
    daily = daily.set_index(daily.day+17*HOUR)
    wd = daily.groupby(weekly_index(daily.day)).close.last()
    wd.index = pd.Timestamp("2000-01-01")+pd.to_timedelta(7*wd.index+6,unit='D')+17*HOUR
    # the timestamp mapped to each row is the last available observation or publication
    for key,ser in [('D',daily.close),('W',wd)]:
        r = pd.DataFrame({key:trend(ser),'last_'+key:ser.index}).reindex(s.end,method='ffill')
        s[key] = r[key].to_numpy()
        s['last_'+key] = r['last_'+key].to_numpy()
        assert not (s['last_'+key]>s.end).any()
    s['unit'] = (1.2533*daily.close.diff().abs().rolling(21).mean()).reindex(s.day,method='ffill').to_numpy()
    s['cost'] = np.maximum(s.raw.abs()*int(costs.loc[asset,'floor'].split()[0])/1e4,2*costs.loc[asset,'A33_quote_units'])/s.unit
    s['mom'] = momentum(s,.5 if cl=='FX' else .25)
    s['turn'] = turn(s.mom.to_numpy(),s.session.to_numpy(),q)
    s['entry'] = s.end.shift(-1)
    m = (s.D==s.W)&(s.D.abs()==1)&s.turn.ne(0)&(s.unit>0)&(s.end-s.last_D<=5*DAY)
    if mode=='base':
        audit.append(dict(symbol=sym,slots=len(s),days=s.session.nunique(),daily_closes=len(daily),turns=s.turn.ne(0).sum(),both_judges_same=m.sum()))
    s['side'] = np.where(s.D==s.turn,'with','against')
    m &= s.entry-s.end<=4*DAY
    sel = s.loc[m,['day','slot','end','week','turn','D','W','mom','last_D','last_W','unit','cost','entry','side']].copy()
    sel['symbol'],sel['scope'],sel['mode'] = sym,cl,mode
    res = []
    key = s.set_index(['session','slot'])
    for h in range(1,6):
        entry = s.loc[sel.index+1]
        ix = pd.MultiIndex.from_arrays([entry.session+h,entry.slot])
        exits = key.reindex(ix)
        y = sel.copy()
        y['h'] = h
        y['exit'] = exits.end.to_numpy()
        y['exit_day'] = exits.day.to_numpy()
        y['entry_day'] = entry.day.to_numpy()
        y['gopen'] = y.turn*(exits.close.to_numpy()-entry.open.to_numpy())/y.unit
        y['gross'] = y.turn*(exits.close.to_numpy()-entry.close.to_numpy())/y.unit
        y['net'] = y.gross-y.cost
        y['roll_window'] = exits.rolln.to_numpy()>s.loc[y.index,'roll0']
        y = y.loc[y.exit.notna()&((y.day.dt.year>=2019)==(y.exit_day.dt.year>=2019))]
        res.append(y)
    return pd.concat(res,ignore_index=True)

def build():
    hourly = pd.read_csv(L/'panel/hourly.csv.gz')
    samples = []
    for sym,z in hourly.groupby("symbol",sort=False):
        s = prep(sym,z)
        for _,g in s.groupby(s.day.diff().gt(30*DAY).cumsum()):
            for quiet in [3,2,5]:
                samples.append(events(sym,g,'base' if quiet==3 else 'quiet'+str(quiet),quiet))
        if sym in tick:
            samples.append(events(sym,prep(sym,z,False),'unadjusted'))
    return pd.concat(samples,ignore_index=True)

def compare(x):
    ref = pd.read_csv(B/'h4_coverage.csv').set_index('symbol')
    a = pd.DataFrame(audit).groupby('symbol').sum()
    print('Coverage deltas',a-ref[a.columns])
    r = pd.read_csv(B/'rolls.csv',parse_dates=['ny_hour_start','session'])
    check = pd.concat(removals).merge(r,on=['symbol','ny_hour_start','session'],how='outer',indicator=True)
    print('Roll comparison',check._merge.value_counts(), (check.removed_ticks_x-check.removed_ticks_y).abs().max())
    print('Clock checks',pd.DataFrame(clockcheck).to_string(index=False))
    orig = pd.read_csv(L/'h4_events.csv.gz',parse_dates=['day','end','entry','exit','last_d','last_w']).rename(columns={'last_d':'last_D','last_w':'last_W'})
    m = x[x['mode']=='base'].merge(orig,on=['symbol','end','h'],how='outer',indicator=True,validate='1:1')
    print('Events',pd.crosstab(m.symbol,m._merge))
    both = m.loc[m._merge=='both']
    for f in ['turn','mom','D','W','last_D','last_W','day','entry','exit','roll_window','week','side','gross','cost','unit','net']:
        a,b = both[f+'_x'],both[f+'_y']
        n = (~np.isclose(a,b,rtol=1e-9,atol=1e-9)) if f in ['gross','cost','unit','net'] else (a!=b)
        if n.any():
            print(f,n.sum(),both.loc[n,['symbol','end','h',f+'_x',f+'_y']].head())
    print(m.loc[m._merge!='both',['symbol','end','h','_merge']].head(20))


def summarize(x):
    # For each h, form means of weekly means within arm and Bartlett(12)
    # standard errors of net contrasts using all calendar weeks.
    rows=[]
    def record(df,scope,period,attack):
        for h,g in df.groupby('h'):
            scores = np.zeros(1410)
            r = dict(attack=attack,scope=scope,period=period,h=h,weeks=g.week.nunique())
            for side,sign in [('with',1),('against',-1)]:
                a = g[g.side==side]
                t = a[['week','gross','cost','net']].assign(win=a.net>0).groupby('week').mean()
                r[side+'_events'] = len(a)
                r[side+'_weeks'] = len(t)
                for k,v in t.mean().items():
                    r[side+'_'+k] = v
                if len(t):
                    scores[t.index] += sign*(t.net-t.net.mean())/len(t)
            r['gross_gap'] = r['with_gross']-r['against_gross']
            r['net_gap'] = r['with_net']-r['against_net']
            r['net_se'] = np.sqrt(scores@scores+2*sum((1-j/13)*(scores[j:]@scores[:-j]) for j in range(1,13)))
            rows.append(r)
    for scope in ['all','FX','gold','futures']:
        data = x if scope=='all' else x.loc[x.scope==scope]
        yr = data.day.dt.year
        for period,sub in [('all',data),('through_2018',data[yr<2019]),('2019_2026',data[yr>=2019]),('2025_2026',data[yr>=2025])]:
            pool = sub[sub['mode']=='base']
            base = pool[~pool.roll_window]
            record(base,scope,period,'outside_roll')
            if scope in ['all','futures']:
                record(pool,scope,period,'adjusted_all')
            if not ((scope=='futures' and period=='2025_2026') or (scope in ['all','FX'] and period=='2019_2026')):
                continue
            for quiet in ['quiet2','quiet5']:
                record(sub[(sub['mode']==quiet)&~sub.roll_window],scope,period,quiet)
            record(base.assign(gross=base.gopen,net=base.gopen-base.cost),scope,period,'next_open')
            record(base.assign(cost=2*base.cost,net=base.gross-2*base.cost),scope,period,'cost_x2')
            record(base.sort_values('end').assign(month=base.entry_day.dt.to_period("M")).drop_duplicates(['symbol','h','month']),scope,period,'first_month')
            for y in sorted(base.day.dt.year.unique()):
                record(base[base.day.dt.year!=y],scope,period,'omit_'+str(y))
            if scope=='all':
                for label in ['FX','gold','futures']:
                    record(base[base.scope!=label],scope,period,'omit_'+label)
            else:
                for sym in sorted(base.symbol.unique()):
                    record(base[base.symbol!=sym],scope,period,'omit_'+sym)
                    if scope=='futures':
                        record(base[base.symbol==sym],scope,period,'only_'+sym)
            if scope=='futures':
                raw=sub[(sub['mode']=='unadjusted')&~sub.roll_window]
                record(raw,scope,period,'raw_history')
                record(base[~wider(base)],scope,period,'roll_plus3')
                record(base[base.groupby(['week','h']).side.transform('nunique')==2],scope,period,'both_arms')
    result = pd.DataFrame(rows)
    orig = pd.read_csv(B/'h4.csv').rename(columns={'sample':'attack','with_win_net':'with_win','against_win_net':'against_win'})
    comp = result.merge(orig,on=['attack','scope','period','h'],how='left',suffixes=('','_B'),validate='1:1')
    for field in result.columns:
        if field+'_B' in comp:
            comp[field+'_diff'] = comp[field]-comp[field+'_B']
    print(comp.filter(regex='_diff$').abs().max())
    print(comp[(comp.h==5)&(comp.period=='2025_2026')&(comp.scope=='futures')][['attack','weeks','with_events','against_events','with_net','against_net','gross_gap','net_gap','net_se']].to_string(index=False))
    print(comp[(comp.h==5)&(comp.period=='2019_2026')&(comp.scope=='FX')][['attack','weeks','with_events','against_events','with_net','against_net','gross_gap','net_gap','net_se']].to_string(index=False))
    result['B_net_gap'] = comp.net_gap_B
    result['delta_net'] = comp.net_gap_diff
    result.to_csv('out/hourly.csv',index=False,float_format='%.9g')

def wider(base):
    spans = {}
    for sym in tick:
        d = pd.date_range('2024-07-01','2027-01-31')
        lo,hi = {'CL=F':(11,25),'NIY=F':(1,16)}.get(sym,(7,23))
        flags = pd.Series((((sym=='CL=F')|(d.month%3==0)) & (lo<=d.day) & (d.day<=hi)),index=d)
        spans[sym] = flags.rolling(7,center=True).max().fillna(0).cumsum()
    return np.array([spans[r.symbol][r.exit_day]>spans[r.symbol][r.day-DAY] for r in base.itertuples()])

if __name__=='__main__':
    x = build()
    compare(x)
    summarize(x)
