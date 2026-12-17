"""Post-freeze diagnostics of forecast fragility, no new predictors, no model selection."""
from score import *
def sensitivity(d):
    rows=[]
    cal=[]
    forecasts=pd.read_csv(ROOT/'predictions.csv.gz',parse_dates=['date'])
    live=json.loads((ROOT/'today.json').read_text())
    trial=scenarios(d,[live['close']]+[r['close'] for r in live['scenarios']])
    for h in H:
        y,end,release=labels(d,h)
        block=blocks(d,y)
        for group in ['A','B']:
            x=xdata(d,h)
            xs=xdata(trial,h)
            ok=y.notna()&((x.regime==1) if group=='A' else True)
            masks={'full':ok,'no_purchase_close':ok&x.buy.eq(0),'20_clear_sessions':ok&x.buy.rolling(20).sum().eq(0),
                   'modern_only':ok&(x.index.year>=2022),'year_start':ok&(end.dt.year<d.index[-1].year)}
            for b in sorted(set(block[ok])):
                masks['omit_'+b]=ok&block.ne(b)
            for k,mask in masks.items():
                f=Fit(x[mask],y[mask],FULL)
                pred=f.predict(xs)
                for at,p in zip(xs.close,pred):
                    rows.append(dict(universe=group,horizon=h,analysis=k,origins=mask.sum(),hits=int(y[mask].sum()),
                            n_episode_blocks=block[mask].nunique(),n_hit_episodes=block[mask&y.eq(1)].nunique(),
                            close=at,probability=p,unit='episode block, keep event history intact',single_class=f.single))
            sub=forecasts.query('universe==@group and horizon==@h and sample=="instant"').copy().set_index('date')
            # Use forecast bins, never choose the model by their fit.
            for label,tf in [('all',sub),('off_purchase_day',sub.loc[d.buy.reindex(sub.index).eq(0)]),
                             ('near',sub.loc[d.near.reindex(sub.index).eq(1)]),('near_and_BoJ',sub.loc[(d.near.eq(1)&d.boj.eq(1)).reindex(sub.index)])]:
                for low,high in [(0,1.01),(0,.01),(.01,.05),(.05,.10),(.10,.20),(.20,.30),(.30,1.01)]:
                    z=tf[(tf.full>=low)&(tf.full<high)]
                    cal.append(dict(universe=group,horizon=h,subset=label,p_low_inclusive=low,p_high_exclusive=high,origins=len(z),
                           hits=int(z.y.sum()),actual=z.y.mean(),predicted=z.full.mean(),n_episode_blocks=z.episode_block.nunique(),
                           n_hit_episodes=z.loc[z.y==1,'episode_block'].nunique(),unit='episode, descriptive calibration only'))
    t=pd.DataFrame(rows)
    t.to_csv(ROOT/'current_sensitivity.csv',index=False)
    c=pd.DataFrame(cal)
    c.to_csv(ROOT/'calibration.csv',index=False)
    s=t.loc[t.close==live['close']]
    print(s.query('universe=="A" and horizon==5').to_string(index=False))
    print(c.query('universe=="A" and horizon==5 and (p_low_inclusive==.1 or (p_high_exclusive==1.01 and p_low_inclusive==0))').to_string(index=False))
if __name__=='__main__':sensitivity(read('daily.csv'))
