"""D12.5 · One row per January. 5th, 10th and 20th Nifty sessions, same dates for ECB USDINR."""
import numpy as np
import pandas as pd
from common import US_END, states, splits, nearest, us
from t5_inputs import inputs, save

HORIZONS = (5,10,20)


def stats(x):
    assert x.notna().all()
    return dict(n=len(x), higher=int((x>0).sum()), higher_pct=100*(x>0).mean(), median_pct=x.median())


def summary(df):
    flow = df.flow_cr
    trend = df.Nifty_pre > df.Nifty_ma200_level
    oil = df.brent_pct
    assert not df.Nifty_pre.eq(df.Nifty_ma200_level).any()
    masks = [('all',df.index>0),('known flow',flow.notna()),('negative flow',flow<0),
             ('positive flow',flow>0),('unknown flow',flow.isna()),
             ('Nifty above 200',trend),('Nifty below 200',~trend),('Brent >= +5%',oil>=5),
             ('Brent <= -5%',oil<=-5),('Brent inside',oil.abs()<5)]
    assert (flow<0).sum()==6 and (flow>0).sum()==15 and flow.isna().sum()==4
    rows = []
    for asset in ('Nifty','USDINR'):
        for h in HORIZONS:
            y = df[f'{asset}_S{h}_pct']
            for label,mask in masks:
                row = dict(asset=asset, sessions=h, split=label, **stats(y[mask]))
                for prefix,sample in [('all_',y),('known_flow_',y[flow.notna()])]:
                    row.update({prefix+k:v for k,v in stats(sample).items()})
                rows.append(row)
    return pd.DataFrame(rows)


def scan():
    prices, oil, flow = inputs()
    n = prices['Nifty']
    # Pre = last valid own December mark. In 2001 the ECB calendar ended on 28 December.
    # There is no pre-to-year-end return to combine with the January leg.
    panels = oil.join(flow.rename('flow_cr')).reset_index()
    panels.index = pd.Index(panels.dec_year+1,name='january')
    panels['status'] = 'complete'
    panels.loc[2027,'status'] = 'provisional 24 Dec'
    for h in HORIZONS:
        panels[f'S{h}'] = [n.loc[f'{y}-01':].index[h-1] for y in panels.index[:-1]] + [pd.NaT]
    assert panels.index[panels.S20.dt.month==2].tolist()==[2005,2010]
    assert panels.at[2024,'S20']==pd.Timestamp('2024-01-29')
    u = us()['2y']
    all_states, all_splits, matches = [], [], []
    for asset,px in prices.items():
        pre = pd.Series([px.loc[f'{y}-12'].index[-1] for y in panels.dec_year],index=panels.index)
        st = states(px,pre,local=True)
        assert st.iloc[:,:7].notna().all().all()
        assert pre.loc[2027]==US_END and pre.equals(pre.sort_values())
        assert px.reindex(pre).notna().all()
        pos = px.index.get_indexer(pre)
        offsets = u.index.searchsorted(pre)-1
        detail = pd.DataFrame({'asset':asset,'pre':pre,'pre_px':px.loc[pre].values,
                               'Y2_pre':u.index[offsets]},index=pre.index)
        assert detail.Y2_pre.lt(pre).all()
        for h,f in [(5,'w'),(21,'m')]:
            detail[f+'_start'] = px.index[pos-h]
            detail['Y2_'+f+'_start'] = u.index[offsets-h]
            assert detail[f+'_start'].dt.year.equals(pre.dt.year)
            assert detail['Y2_'+f+'_start'].dt.year.equals(pre.dt.year)
            assert np.allclose(st[f],100*(px.iloc[pos].values/px.iloc[pos-h].values-1))
            assert np.allclose(st['y2'+f],100*(u.iloc[offsets].values-u.iloc[offsets-h].values))
        for z in [50,200]:
            key = f'ma{z}_level'
            detail[key] = px.rolling(z).mean().reindex(pre).values
            assert (st[f'ma{z}'].astype(bool) == detail.pre_px.gt(detail[key])).all()
        panels[asset+'_date'] = pre
        panels[asset+'_pre'] = detail.pre_px
        if asset=='Nifty':
            panels['Nifty_ma200_level'] = detail.ma200_level
        returns = pd.DataFrame(index=panels.index)
        for h in HORIZONS:
            key = f'S{h}'
            end = px.reindex(panels[key]).to_numpy()
            panels[f'{asset}_{key}'] = end
            returns[key+'_pct'] = 100*(end/detail.pre_px-1)
            panels[f'{asset}_{key}_pct'] = returns[key+'_pct']
        assert returns.iloc[:-1].notna().all().all() and returns.iloc[-1].isna().all()
        history, outcomes = st.loc[:2026],returns.loc[:2026]
        grid = splits(history,outcomes)
        grid = grid[~grid.feature.str.startswith('lev')]
        grid.insert(0,'asset',asset)
        all_splits.append(grid)
        analog = nearest(history,st.loc[2027],outcomes)
        assert len(analog)==5 and analog.blocks.eq(4).all()
        analog = analog.join(panels[['S5','S10','S20','flow_cr','brent_pct']]).join(pre.rename('pre'))
        analog.insert(0,'rank',range(1,6))
        analog.insert(0,'target',US_END)
        analog.insert(0,'asset',asset)
        matches.append(analog.reset_index())
        all_states.append(detail.join(st).reset_index())
    result = summary(panels.loc[:2026])
    check = result.set_index(['asset','sessions','split'])
    for a,h,label,hits,mid,all_hits,all_mid in [
            ('Nifty',5,'Brent <= -5%',0,-1.31,13,.04), ('USDINR',5,'Brent <= -5%',4,.43,14,.09),
            ('Nifty',10,'negative flow',4,2.03,13,.75), ('Nifty',10,'Brent <= -5%',2,-1.15,13,.75)]:
        row = check.loc[(a,h,label)]
        assert (row.higher,round(row.median_pct,2),row.all_higher,round(row.all_median_pct,2)) == (
            hits,mid,all_hits,all_mid)
    assert round(panels.at[2027,'brent_pct'],2)==-5.08
    save(panels.reset_index(),'windows')
    save(pd.concat(all_states),'states')
    save(pd.concat(all_splits),'splits')
    save(pd.concat(matches),'nearest')
    save(result,'summary')
    return panels,result


if __name__=='__main__':
    from t5_plot import chart
    q,table = scan()
    chart(q,table)
    print('India verified. 25 January windows, 21 prior flow signs, 10 matched setups.')
