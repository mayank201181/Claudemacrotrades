"""T11. Read only the frozen MOF auction sample and compute local close windows."""
from hashlib import sha256
from io import BytesIO
from itertools import product
import json
import numpy as np
import pandas as pd
import pandas_market_calendars as pmc

import common as cm
from t11_roster import OUT, CACHE, END, INPUTS, C27, blob

ROSTER = '769bf5565650d25c45aa408fb44f5dda1d365160695fbaa64c6325ef6eafec07'
MARKETS = ['yield','future','USDJPY']
STEPS = {'D0':(-1,0),'D1':(0,1),'D2':(1,2),'through_D1':(-1,1),'through_D2':(-1,2)}
CONTEXT = ['high','high5','hike_2m']


def save(q,name):
    q.to_csv(OUT/f't11_{name}.csv',index=False,float_format='%.8g')


def prices():
    kw = dict(encoding='cp932',skiprows=1,na_values='-',parse_dates=[0],index_col=0)
    past = pd.read_csv(CACHE/'long.csv',**kw)
    assert past.equals(pd.read_csv(BytesIO(blob(INPUTS,'jp/mof_jgb_yields.csv')),**kw))
    recent = pd.read_csv(CACHE/'short.csv',**kw,skipfooter=2,engine='python')
    jp = pd.read_csv(CACHE/'jpyields.csv',**{**kw,'parse_dates':False},skipfooter=2,engine='python')
    assert np.array_equal(jp.values,recent.values)
    assert list(jp.index)==[f'R8.12.{d.day}' for d in recent.index]
    y = pd.concat([past,recent],verify_integrity=True).loc['2001':END,['2Y','10Y','30Y']]
    assert y.index[-1]==pd.Timestamp('2026-12-25')
    for k in [2,10,30]:
        check = pd.read_csv(CACHE/f'alt{k}.csv',comment='#',index_col=0,parse_dates=[0]).loc['2001':END]
        assert y[f'{k}Y'].equals(check.value)
    jp_days = pmc.get_calendar('JPX').valid_days(y.index[0],END).tz_localize(None)
    assert list(y.index.difference(jp_days))==[pd.Timestamp('2020-10-01')]
    assert list(jp_days.difference(y.index))==list(pd.date_range('2026-12-28',END))
    y = y.reindex(y.index.union(jp_days))
    def dated(name):
        p = pd.read_csv(CACHE/name,parse_dates=['DATETIME'],index_col='DATETIME').at_time('23:00')
        p.index = p.index.normalize()
        return p[['PRICE','PRICE_CONTRACT','FORWARD','FORWARD_CONTRACT']]
    old,new = dated('oldose.csv'),dated('ose.csv')
    assert len(old)==5434 and old.iloc[:,:2].equals(new.loc[old.index].iloc[:,:2])
    c27 = pd.read_csv(BytesIO(blob(C27,'research/c27/inputs/jgb_extended.csv.gz')),compression='gzip',index_col=0,parse_dates=[0])
    ref = c27.dropna(subset=['future_price'])
    assert np.array_equal(ref[['future_price','contract']].values,new.reindex(ref.index).iloc[:,:2].values)
    f = new.reindex(y.index)
    c = f.PRICE_CONTRACT
    roll = c.notna() & c.shift().notna() & c.ne(c.shift())
    assert f.FORWARD_CONTRACT.shift()[roll].eq(c[roll]).all()
    # Adjust only for historical state. The event windows below always require a single contract.
    mult = (f.PRICE/f.FORWARD).shift().where(roll,1.)
    assert mult.gt(0).all()
    f['state_px'] = f.PRICE * mult.cumprod()
    fx = cm.long_usdjpy()
    assert fx.index[-1]==END and fx.index.is_unique
    tff = cm.tff('097741')
    files = [*sorted(cm.CACHE.glob('USDJPY_PS*.meta')),cm.CACHE/'h10.zip.meta']
    save(pd.DataFrame([json.loads(f.read_text()) for f in files]),'early_fx')
    levels = []
    for col in y:
        v = y[col].loc[:'2026-12-25']
        trailing = v.iloc[-756:]
        dec = v.loc['2026-12':]
        levels.append(dict(series=col,date=v.index[-1],yield_pct=v.iloc[-1],
                      high_756_pct=trailing.max(),high_756_date=trailing.idxmax(),
                      december_peak_pct=dec.max(),december_peak_date=dec.idxmax()))
    save(pd.DataFrame(levels),'levels')
    audit = pd.concat([y, f.PRICE.rename('JGB_future'), fx],axis=1).reindex(cm.AUDIT)
    audit['JP'] = np.where(~audit.index.isin(y.index),'closed',np.where(audit['10Y'].isna(),'blank','print'))
    audit['futures'] = np.where(~audit.index.isin(y.index),'closed','blank')
    audit['NY'] = np.where(~audit.index.isin(fx.index),'closed',np.where(audit.USDJPY.isna(),'blank','print'))
    audit = audit.join(tff[['obs','pos']].rename(columns={'obs':'yen_asof','pos':'net_yen'}))
    save(audit.reset_index(names='date'),'audit')
    save(pd.DataFrame([dict(series=k,first=x.first_valid_index(),last=x.last_valid_index(),
              missing_grid_2005_to_cut=int(x.loc['2005':END].isna().sum()),
              missing_grid_2005_to_last=int(x.loc['2005':x.last_valid_index()].isna().sum()))
              for k,x in [(c,y[c]) for c in y]+[('USDJPY',fx),('future',f.PRICE)]]),'coverage')
    print('Outside Tokyo grid',len(new.index.difference(y.index)),'rolls',roll.sum())
    return y,f,fx


def delta(x,market,i,j,contract=None):
    """Exclusive start to inclusive end. Require all prices and, for futures, the same contract."""
    q = x.iloc[i:j+1]
    if i<0 or len(q)!=j-i+1 or q.isna().any():
        return np.nan
    if contract is not None and contract.iloc[i:j+1].nunique()!=1:
        return np.nan
    u,v=q.iloc[0],q.iloc[-1]
    return round({'yield':lambda:100*(v-u),'USDJPY':lambda:100*(v/u-1),'future':lambda:v-u}[market](),8)


def path(x,market,dt,contract=None):
    i = x.index.get_loc(dt)
    assert i>=6 and i+2<len(x) and x.index[i-1].year==x.index[i+2].year
    r = {f'd{j}':x.index[i+j] for j in [-6,-1,0,1,2]}
    r.update({s:delta(x,market,i+a,i+b,contract) for s,(a,b) in STEPS.items()})
    if r['d-6'].year==r['d-1'].year:
        r['pre5'] = delta(x,market,i-6,i-1,contract)
        r['pre_year_steps'] = 0
    else:
        cut = x.index.searchsorted(pd.Timestamp(dt.year,1,1))-1
        r.update(turn=x.index[cut],pre_year_steps=cut-(i-6),
                 pre_dec=delta(x,market,i-6,cut,contract),pre_jan=delta(x,market,cut,i-1,contract))
    if contract is not None:
        r['contract_D0'] = contract.iloc[i]
        r['contracts_pre'] = contract.iloc[i-6:i].nunique()
    return r


def split_state(x,market,dt,label,h,tenor):
    i = x.index.searchsorted(dt)-1
    if i<h or x.index[i-h].year==x.index[i].year:
        return None
    cut = x.index.searchsorted(pd.Timestamp(x.index[i].year,1,1))-1
    return dict(date=dt,tenor=tenor,market=market,feature=label,start=x.index[i-h],turn=x.index[cut],
                end=x.index[i],dec=delta(x,'yield' if label[0]=='y' or market=='yield' else 'USDJPY',i-h,cut),
                jan=delta(x,'yield' if label[0]=='y' or market=='yield' else 'USDJPY',cut,i))


def panel(a,y,f,fx):
    highs, touched, current, states = {}, {}, [], {}
    for t in [10,30]:
        x = y[f'{t}Y']
        z = x.rolling(756).max()
        highs[t] = x.eq(z).astype(float).where(z.notna())
        touched[t] = highs[t].rolling(5).max()
        for m,p in zip(MARKETS,[x,f.state_px,fx]):
            s = cm.state(p,'097741' if m=='USDJPY' else None,rates=y['2Y'],yield_asset=m=='yield')
            states[t,m] = s
            if m!='future':
                cutoff = p.last_valid_index()
                current.append(dict(tenor=t,market=m,as_of=cutoff,**s.loc[cutoff].to_dict()))
    curr = pd.DataFrame(current)
    save(curr,'current')
    rows, pieces = [], []
    for e,m in product(a.itertuples(index=False),MARKETS):
        d,t = e.date,e.tenor
        x = {'yield':y[f'{t}Y'],'future':f.PRICE,'USDJPY':fx}[m]
        k = y.index.get_loc(d)-1
        h = x.index.get_loc(d)-1
        s = states[t,m].iloc[h].copy()
        s.loc[['w5','w21','ma50','ma200','y5','y21']]=s[['w5','w21','ma50','ma200','y5','y21']].round(9)
        r = dict(date=d,tenor=t,market=m,jan=d.month==1,high=highs[t].iloc[k],high5=touched[t].iloc[k],
                 hike_2m=int(e.hike_2m),tail_bp=e.tail_bp,tail_sen=e.tail_sen,cover=e.cover,
                 prev_yield=y[f'{t}Y'].iloc[k],high_ref=y[f'{t}Y'].iloc[k-755:k+1].max(),
                 **s.to_dict(),**path(x,m,d,f.PRICE_CONTRACT if m=='future' else None))
        rows.append(r)
        state_x = f.state_px if m=='future' else x
        for var,px in [('w',state_x),('y',y['2Y'])]:
            for n in [5,21]:
                q = split_state(px,m,x.index[h]+pd.Timedelta(days=1),var+str(n),n,t)
                if q:
                    q['date']=d
                    pieces.append(q)
    q = pd.DataFrame(rows)
    assert q.high.notna().all() and q.high5.notna().all()
    # No cross-year total printed for the return features. Retain signs for the split.
    save(pd.DataFrame(pieces),'state_turns')
    disp = q.copy()
    for v in ['w5','w21','y5','y21']:
        disp[v+'_sign'] = np.sign(q[v])
        crossed = pd.MultiIndex.from_frame(pd.DataFrame(pieces).query('feature==@v')[['tenor','date','market']])
        disp.loc[pd.MultiIndex.from_frame(q[['tenor','date','market']]).isin(crossed),v]=np.nan
    save(disp,'windows')
    near = []
    for target in curr.to_dict('records'):
        candidates = q[(q.tenor==target['tenor']) & (q.market==target['market'])]
        for scope,frame in [('Jan',candidates[candidates.jan]),('All',candidates)]:
            picks = cm.nearest(frame,target)
            assert len(picks)==5
            near.append(picks.assign(scope=scope,rank=range(1,6),as_of=target['as_of']))
    hits = pd.concat(near)
    # Attach futures responses to the five cash neighbours, never rank on stale May prices.
    fut=q[q.market.eq('future')][['date','tenor',*STEPS]].rename(columns={k:'future_'+k for k in STEPS})
    hits=hits.merge(fut,on=['date','tenor'],how='left',validate='many_to_one')
    save(hits[['tenor','market','scope','as_of','rank','date','distance','blocks','high','high5','hike_2m',
               'tail_sen','tail_bp','cover',*STEPS,*['future_'+k for k in STEPS]]],'nearest')
    return q


def stats(v):
    v=v.dropna()
    k=int((v>0).sum())
    return dict(up=k,n=len(v),flat=int((v==0).sum()),median=v.median() if len(v) else np.nan)


def compare(q):
    rows = []
    for (t,m),a in q.groupby(['tenor','market']):
        cols = [*STEPS,'pre5']
        if m=='yield':
            cols += ['tail_sen','tail_bp','cover']
        overall = {c:stats(a[c]) for c in cols}
        for scope,b in [('All',a),('Jan',a[a.jan]),('Feb-Dec',a[~a.jan])]:
            splits = [('none','all',b)]
            for col in [*CONTEXT,*cm.FIELDS]:
                if col in ['pos','pctile'] and m!='USDJPY':
                    continue
                v=b[col]
                groups = np.select([v.isna(),v.gt(1 if col=='rv' else 50 if col=='pctile' else 0),
                                    v.lt(1 if col=='rv' else 50 if col=='pctile' else 0)],
                                   ['unknown','above','below'],default='equal')
                if col in CONTEXT:
                    groups=np.where(v==1,'yes','no')
                for name,g in b.groupby(groups):
                    splits.append((col,name,g))
            for split,sign,g in splits:
                for c in cols:
                    s=stats(g[c])
                    if c in ['tail_sen','tail_bp','cover']:
                        s['up']=s['flat']=np.nan
                    rows.append(dict(tenor=t,market=m,scope=scope,split=split,bucket=sign,events=len(g),window=c,
                           **s,**{'all_'+k:v for k,v in overall[c].items() if c not in ['tail_sen','tail_bp','cover'] or k in ['n','median']}))
    save(pd.DataFrame(rows),'summary')


def matched(q,y,f,fx):
    rows = []
    for (t,m),a in q.groupby(['tenor','market']):
        x={'yield':y[f'{t}Y'],'future':f.PRICE,'USDJPY':fx}[m]
        j = a[a.jan & a.turn.notna()]
        for k,b in j.groupby('pre_year_steps'):
            for label,(s,e) in [('pre_dec',(-6,k-6)),('pre_jan',(k-6,-1))]:
                if s==e:
                    continue
                hist=a[a.turn.isna() | a.pre_year_steps.eq(k)]
                def sample(z):
                    return pd.Series([delta(x,m,i+s,i+e,f.PRICE_CONTRACT if m=='future' else None)
                                      for i in x.index.get_indexer(z.date)])
                assert np.allclose(sample(b),b[label],equal_nan=True)
                others, overall = stats(sample(a[~a.jan])), stats(sample(hist))
                for group,cuts in [('all',b),('hike',b[b.hike_2m==1]),('no_hike',b[b.hike_2m==0]),
                                   ('high',b[b.high==1]),('below_high',b[b.high==0]),
                                   ('high5',b[b.high5==1]),('no_high5',b[b.high5==0])]:
                    if len(cuts):
                        rows.append(dict(tenor=t,market=m,split=group,leg=label,from_D=s,to_D=e,
                                   **stats(cuts[label]),**{'other_'+u:v for u,v in others.items()},
                                   **{'all_'+u:v for u,v in overall.items()}))
    save(pd.DataFrame(rows),'turn_comps')


if __name__=='__main__':
    file=OUT/'t11_auctions.csv'
    assert sha256(file.read_bytes()).hexdigest()==ROSTER
    a=pd.read_csv(file,parse_dates=['date'])
    y,f,fx=prices()
    q=panel(a,y,f,fx)
    print(q[q.jan & q.market.eq('yield')].groupby('tenor')[CONTEXT].sum())
    compare(q)
    matched(q,y,f,fx)
