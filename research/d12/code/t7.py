"""D12.7. Run python code/t7.py from research/d12 after loading shared markets."""
import numpy as np
import pandas as pd
import common
from common import US_END
from t7_inputs import ASSETS, UNIT, SURVEY, FUTURE, calendar, quotes, write, receipts
from t8 import sources as checked_us
from t8 import change

HOUR, INTRA0, INTRA1 = 'pre10_to_11','pre10_to_D0','pre10_to_D1'
DAY, NEXT = 'prior_to_D0','prior_to_D1'
WINDOWS = [HOUR,INTRA0,INTRA1,DAY,NEXT]
JAN, ALL = '1–8 Jan','All months'


def paths(asset, px, cal):
    d = px.index.to_series()
    x = cal[['time_NY','early_Jan','group','z']].copy()
    x.insert(0,'asset',asset)
    x.insert(1,'unit',UNIT[asset])
    x['pre_date'], x['next_date'] = d.shift(1), d.shift(-1)
    x['prior'], x['close'], x['next_close'] = px.shift(1), px, px.shift(-1)
    assert x[['pre_date','next_date','prior','close','next_close']].notna().all().all()
    assert x.next_date.dt.year.eq(x.index.year).all()
    x[DAY], x[NEXT] = change(asset,x.prior,x.close), change(asset,x.prior,x.next_close)
    # For first-session releases the year-end start and the prior close coincide.
    crossing = x.pre_date.dt.year < x.index.year
    x['year_end'] = x.pre_date.where(crossing)
    x['prior_to_year_end'] = change(asset,x.prior,x.prior).where(crossing)
    x['year_end_to_D0'], x['year_end_to_D1'] = x[DAY].where(crossing), x[NEXT].where(crossing)
    audit = quotes(asset,px,x)
    for name, endpoint in zip([HOUR,INTRA0,INTRA1], ['at11','timed_close','timed_next']):
        x[name] = change(asset,x.pre10,x[endpoint])
    return x, audit


def stat(s, prefix=''):
    v = s.dropna()
    return {prefix+'n':len(v), prefix+'up':(v>0).sum(), prefix+'down':(v<0).sum(),
            prefix+'up_pct':100*(v>0).mean(), prefix+'median':v.median(), prefix+'med_abs':v.abs().median()}


def turn(asset, history, quotes, y2):
    """Show w/m legs split at the last observed close in December for every crossing."""
    rows = []
    cutoff = common.rate_cutoff(history.pre_date,asset)
    for (day,r),bound in zip(history.iterrows(),cutoff):
        series = [(asset,quotes,r.pre_date,'')]
        if asset!='2y':
            series.append(('2y',y2,bound,'y2'))
        else:  # identical moves for both the price and its 2y control
            assert r.w==r.y2w and r.m==r.y2m
        for key, px, last, prefix in series:
            j = px.index.searchsorted(last,side='right')-1
            for n,feature in [(5,'w'),(21,'m')]:
                i = j-n
                if px.index[i].year==px.index[j].year:
                    continue
                k = px.index.searchsorted(pd.Timestamp(px.index[i].year,12,31),side='right')-1
                assert i<=k<j and px.iloc[i:j+1].notna().all()
                def move(l,m):
                    a,b = px.iloc[l],px.iloc[m]
                    return 100*(b-a) if UNIT[key]=='bp' else 100*(b/a-1)
                field = prefix+feature
                assert np.isclose(move(i,j),r[field],atol=1e-7)
                rows.append(dict(asset=asset, release=day, field=field, measure=key,
                                 unit=UNIT[key], intervals=n, start=px.index[i],
                                 year_end=px.index[k], end=px.index[j],
                                 to_year_end=move(i,k), from_year_end=move(k,j)))
    return rows


def conditioning(asset, scope, hist, panel):
    def grid(x):
        return common.splits(hist, x)
    y = panel[WINDOWS]
    out = grid(y)
    out['med_abs'] = grid(y.abs())['median']
    out['base_med_abs'] = grid(y.abs())['base_median']
    ref = y.where(panel.group=='Ordinary')
    ctl = grid(ref)
    for key in ['n','up_pct','median']:
        out['ordinary_'+key] = ctl[key]
    out['ordinary_med_abs'] = grid(ref.abs())['median']
    # Every feature sign and tie adds to the count with known state.
    for h in WINDOWS:
        counts = out.loc[out.horizon==h].groupby('feature').n.sum()
        assert (counts==hist.loc[y[h].notna()].count().reindex(counts.index)).all()
    return out.assign(asset=asset,unit=UNIT[asset],scope=scope)


def study():
    cal = calendar()
    data = checked_us()
    paths_all, groups, states, turns, near, splits, checks = [], [], [], [], [], [], []
    for a in ASSETS:
        px = data[a]
        x, check = paths(a,px,cal)
        checks.extend(check)
        paths_all.append(x.reset_index())
        pre = pd.concat([x.pre_date,pd.Series({FUTURE:US_END})]).rename_axis('release')
        st = common.states(px,pre,kind='yield' if UNIT[a]=='bp' else 'price',tff=a)
        st = st.assign(pre_date=pre,asset=a)
        assert st[['w','m','ma50','ma200','y2w','y2m','rv']].notna().all().all()
        states.append(st.reset_index())
        turns.extend(turn(a,st,px,data['2y']))
        for scope, obs in [(JAN,x.loc[x.early_Jan]),(ALL,x)]:
            hs = st.loc[obs.index,list(common.FEATURES)]
            for h in WINDOWS:
                base = stat(obs[h],'base_')
                ordinary = stat(obs.loc[obs.group=='Ordinary',h],'ordinary_')
                for label in SURVEY:
                    sample = obs if label=='All' else obs.loc[obs.group==label]
                    groups.append(dict(asset=a,unit=UNIT[a],scope=scope,horizon=h,group=label,
                                       **stat(sample[h]),**ordinary,**base))
            splits.append(conditioning(a,scope,hs,obs))
            rank = common.nearest(hs,st.loc[FUTURE],obs[[DAY,NEXT]])
            assert len(rank)==5 and rank.index.is_unique
            extra = obs[['pre_date','next_date','group','z',HOUR,INTRA0,INTRA1]]
            match = rank.join(extra).assign(asset=a,unit=UNIT[a],scope=scope,rank=range(1,6))
            near.append(match.rename_axis('release').reset_index())
    view = pd.DataFrame(groups)
    refs = view[(view.asset=='10y') & (view.scope==JAN) & (view.horizon==DAY)].set_index('group')
    s = refs.loc['Miss']
    assert (s.n,s.down,s['median'],s.med_abs)==(5,4,-8,10)
    assert (s.ordinary_n,s.ordinary_median,s.ordinary_med_abs)==(13,0,3)
    assert (s.base_n,s.base_median,s.base_med_abs)==(20,-1.5,4)
    timed = view[(view.asset=='10y') & (view.scope==ALL) & (view.horizon==HOUR)].set_index('group')
    m = timed.loc['Miss']
    assert (m.n,m.down,m['median'])==(9,9,-3.3)
    assert (m.ordinary_n,m.ordinary_down,m.ordinary_median)==(75,34,0)
    assert (m.base_n,m.base_down,m.base_median)==(95,48,-.18)
    for name,frame in [('reactions',pd.concat(paths_all)),('groups',view),('states',pd.concat(states)),
                       ('splits',pd.concat(splits)),('nearest',pd.concat(near)),
                       ('check',pd.DataFrame(checks)),('turn',pd.DataFrame(turns))]:
        if name in ('nearest','splits'):
            front = ['asset','unit','scope']+(['rank'] if name=='nearest' else [])
            frame = frame[front+[k for k in frame if k not in front]]
        write(frame,name)
        print(name,len(frame))
    receipts()


if __name__=='__main__':
    from t7_plot import chart
    from t7_notes import notes
    study()
    chart()
    notes()
