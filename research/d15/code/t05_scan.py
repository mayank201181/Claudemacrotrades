"""Match advance goods prints to the next forecast. Attach market outcomes only to frozen calendars."""
from hashlib import sha256
import json
import numpy as np
import pandas as pd
from scipy.stats import binom

from common import D, NY, END, AUDIT, nearest, state, tff, y2, y10
from t03_sources import grid, yahoo
from t05_events import events, save, W, CODES, fetch

FREEZE={'dates':'ed6688caa55e25d46f7729e4d9409e4b7d837b1077a5a3b4080254cc76ab91a2',
        'release_dates':'f9998eb83e5d3a63d41d4aad64e724ac20e9af02340adb2a70057c792808de5e'}
ATTR={'w5':0,'w21':0,'ma50':0,'ma200':0,'rv':1,'y5':0,'y21':0,'pos':0,'pctile':50}


def panels():
    model,goods,official,first=events()
    for key,pin in FREEZE.items():
        assert sha256((D/f't05_{key}.csv').read_bytes()).hexdigest()==pin
    # Release identity: use the BEA date in the matched forecast row. 2025 Q3 is a
    # first print even though its archived calendar label is "Prelim".
    bea=official[official.bea_date>='2015-01-01'].merge(
        first[['date','actual','forecast','name','gdp_surprise','gdp_z']].rename(
            columns=dict(date='bea_date',actual='first_gdp',forecast='gdp_forecast',name='archive_label')),
        on='bea_date',how='left',validate='one_to_one')
    assert len(bea)==48 and bea.gdp_surprise.notna().all()
    assert bea.bea_unrounded.round(1).eq(bea.first_gdp).all()
    hits=goods.copy()
    # First dated estimate on/after the 08:30 print. No search for a later favourable match.
    right=model.rename(columns={'date':'update'})
    hits=pd.merge_asof(hits,right,on=None,left_on='date',right_on='update',direction='forward')
    hits['lag']=(hits['update']-hits.date).dt.days
    hits['status']=np.select([hits.source.ne('ForexFactory'),hits.forecast.isna(),hits.delta.isna(),
                              hits.lag.gt(4),hits.also_full & ~hits.aei.eq(True),
                              ~hits['update'].dt.year.eq(hits.date.dt.year)],
                             ['different source','no forecast','new quarter or missing','over four days',
                              'no separate advance label','split year'],default='matched')
    assert not hits.loc[hits.status.eq('matched'),'update'].duplicated().any()
    hits['aei_confirmed']=hits.aei.eq(True)
    save(hits[['date','ny','source','actual','forecast','tv_after','surprise','z','also_full','update',
               'lag','target','status','aei_confirmed','delta','dnx','dinv','release']],'goods')
    final=model.groupby('target',as_index=False).tail(1)[['target','date','inv','nx','model']].rename(
        columns={'date':'last_update','inv':'last_inv','nx':'last_nx','model':'last_model'})
    model=model.merge(bea,how='left',on='target',validate='many_to_one').merge(final,on='target',validate='many_to_one')
    model['complete']=model.bea_date.notna()
    model['inv_after']=model.last_inv-model.inv
    model['inv_to_bea']=model.bea_inv-model.inv
    model['headline_after']=model.last_model-model.model
    model['inv_offsets_nx']=(model.inv_after >= -model.dnx).where(model.complete & model.dnx.lt(0))
    model['inv_offsets_cut']=(model.inv_after >= -model.delta).where(model.complete & model.delta.lt(0))
    model['bea_inv_offsets_nx']=(model.inv_to_bea >= -model.dnx).where(model.complete & model.dnx.lt(0))
    model['model_reversed']=(model.last_model>=model.prior).where(model.complete & model.delta.lt(0))
    model['display_cut']=(model.model.round(1)-model.prior.round(1)).round(1).le(-1)
    # For closed quarters crossing calendar years, keep the last December forecast as an explicit split.
    model['year_boundary']=model.date.dt.year.ne(model.last_update.dt.year)
    turns=[]
    for r in model[model.year_boundary].itertuples():
        last=model[(model.target==r.target)&(model.date.dt.year==r.date.year)].iloc[-1]
        turns.append(dict(date=r.date,target=r.target,last_december_update=last.date,end=r.last_update,
                          inv_dec=last.inv-r.inv,inv_jan=r.last_inv-last.inv,
                          first_release=r.bea_date,inv_jan_to_bea=r.bea_inv-last.inv,
                          model_dec=last.model-r.model,model_jan=r.last_model-last.model))
    save(pd.DataFrame(turns),'model_turns')
    columns=['date','target','previous','model','prior','delta','dnx','dinv','release','aei','cut',
             'trade_led','display_cut','last_update','inv_after','inv_to_bea','headline_after','inv_offsets_nx',
             'inv_offsets_cut','bea_inv_offsets_nx','model_reversed','complete','year_boundary','bea_date',
             'first_gdp','gdp_forecast','gdp_surprise','gdp_z']
    save(model.loc[model.cut | model.dnx.le(-1),columns],'cuts')
    save(model[['date','target','previous','model','prior','delta','dnx','dinv','inv','nx','release',
                'age_days','cut','display_cut','trade_led','last_update','last_inv','bea_date','bea_inv']],'updates')
    byq=model.groupby('target').agg(updates=('delta','count'),n_cuts=('cut','sum'),
                                  trade_cuts=('trade_led','sum'),first_cut=('date','min')).reset_index()
    byq['first_cut']=byq.target.map(model[model.cut].groupby('target').date.min())
    byq=byq.merge(bea,on='target',how='left',validate='one_to_one')
    save(byq[['target','updates','n_cuts','trade_cuts','first_cut','bea_date','archive_label',
              'first_gdp','gdp_forecast','gdp_surprise','gdp_z']],'first_gdp')
    return model[model.delta.notna()].reset_index(drop=True),hits,byq


def intraday(k):
    raw=json.loads(fetch(k).read_bytes())['chart']['result'][0]
    assert raw['meta']['symbol']==('^TNX' if k=='ust10hour' else 'DX-Y.NYB')
    idx=pd.to_datetime(raw['timestamp'],unit='s',utc=True).tz_convert(NY).tz_localize(None)
    x=pd.DataFrame(raw['indicators']['quote'][0],index=idx)
    x=x[(x.index.second==0)&(x.index.normalize()<=END)]
    return x


def response_table(g,closes):
    exact=pd.DataFrame(index=pd.DatetimeIndex(g.date))
    # C33-clock Treasury futures from Topic 1. A proxy is never called a constant-maturity yield.
    for k in ['TU','TY']:
        q=pd.read_csv(D/f'.cache/t01/{k}_panel.csv',index_col='date',parse_dates=True).reindex(exact.index)
        good=q.whole.eq(True) & g.set_index('date').ny.eq('08:30')
        exact[f'{k}_0830_0930']=100*(q.h/q.p-1).where(good)
        same=q.tape.eq(q.mark)
        exact[f'{k}_0830_close']=100*(q.c/q.p-1).where(good&same)
        exact[f'{k}_end']=q.clock.where(good&same)
    # The Cboe ten-year yield series opens at 08:20 NY, one hour ending 09:20.
    t=intraday('ust10hour')
    d=intraday('dxyhour')
    m=intraday('dxy5')
    def at(x,time,field):
        v=x.between_time(time,time)[field].copy()
        v.index=v.index.normalize()
        assert v.index.is_unique
        return v.reindex(exact.index)
    a=at(t,'08:20','open')
    b=at(t,'08:20','close')
    exact['TNX_0820_0920_bp']=100*(b-a)
    exact['TNX_0820_close_bp']=100*(at(t,'14:20','close')-a)
    a=at(d,'08:00','open')
    exact['DXY_0800_0900']=100*(at(d,'08:00','close')/a-1)
    exact['DXY_0800_close']=100*(closes['DXY'].reindex(exact.index)/a-1)
    check=m.between_time('08:25','09:25').close
    good=check.groupby(check.index.normalize()).count().eq(13)
    a=at(m,'08:25','close').where(good.reindex(exact.index).eq(True))
    exact['DXY_0830_0900']=100*(at(m,'08:55','close')/a-1)
    exact['DXY_0830_0930']=100*(at(m,'09:25','close')/a-1)
    exact['DXY_0830_close']=100*(closes['DXY'].reindex(exact.index)/a-1)
    extra=exact.copy()
    extra['z']=g.set_index('date').z
    save(extra.reset_index(),'intraday')
    return exact


def measure(z,b):
    a=z.dropna()
    b=b.dropna()
    n=len(a)
    hits=int(a.lt(0).sum())
    base=int(b.lt(0).sum())
    p=base/len(b) if len(b) else np.nan
    tail=np.nan
    if 0<n<10:
        tail=binom.cdf(hits,n,p) if hits<=n*p else binom.sf(hits-1,n,p)
    return dict(n=n,lower=hits,lower_pct=100*hits/n if n else np.nan,
                median=a.median() if n else np.nan,all_n=len(b),all_lower=base,all_lower_pct=100*p,
                all_median=b.median() if len(b) else np.nan,
                thin='THIN' if 0<n<10 else '',chance_pct=tail*100,
                dates=' '.join(a.index.strftime('%Y-%m-%d')) if 0<n<10 else '')


def daily(k,x):
    # Ordinary dates come from the identical report/update calendar, NOT every market day.
    diff=x.diff()*100 if k!='DXY' else (x/x.shift()-1)*100
    ix=x.index.to_series()
    same=ix.dt.year.eq(ix.dt.year.shift())
    return pd.DataFrame(dict(pre=ix.shift(),post=ix.shift(-1),D0=diff.where(same),
                             next=diff.where(same).shift(-1),raw=diff))


def run():
    u,g,quarterly=panels()
    u=u.set_index('date',drop=False)
    g=g.set_index('date',drop=False)
    # DXY is evaluated on the NYSE calendar, retaining missing closes on that grid.
    x={'US2':y2(),'US10':y10(),'DXY':yahoo('DXY').close.reindex(grid('XNYS'))}
    h=response_table(g.reset_index(drop=True),x)
    audit=[]
    for k,y in x.items():
        row={'asset':k,'last':y.last_valid_index(),'tff':CODES[k],
             'tff_release':tff(CODES[k]).index.max()}
        for d in AUDIT:
            row[str(d.date())]='closed' if d not in y.index else 'unknown' if pd.isna(y.loc[d]) else 'observed'
        audit.append(row)
    save(pd.DataFrame(audit),'availability')
    pre={}
    for k,y in x.items():
        p=state(y,CODES[k],yield_asset=k!='DXY')
        p['pre']=p.index
        pre[k]=p.shift()
    sides={'Miss':g.surprise.lt(0),'Meet or beat':g.surprise.ge(0),'z <= -1':g.z.le(-1),
           '-1 < z < 1':g.z.abs().lt(1),'z >= 1':g.z.ge(1)}
    valid=g.source.eq('ForexFactory') & g.surprise.notna()
    rows=[]
    for group,eligible in [('linked',g.status.eq('matched')),('named',g.status.eq('matched')&g.aei_confirmed)]:
        for cat,ok in sides.items():
            pool=eligible & (g.z.notna() if 'z' in cat else valid)
            for k in ['delta','dnx','dinv','one_point']:
                if k=='one_point':
                    g[k]=-g.delta.le(-1).astype(int).where(g.delta.notna())
                rows.append(dict(event=group,condition=cat,measure=k,**measure(g.loc[pool&ok,k],g.loc[pool,k])))
    for cat,ok in sides.items():
        pool=valid & (g.z.notna() if 'z' in cat else True)
        for k in h.columns:
            if k.endswith('_end'):
                continue
            rows.append(dict(event='intraday',condition=cat,measure=k,
                             **measure(h.loc[pool&ok,k],h.loc[pool,k])))
    pools=[('updates',u,{'cut':u.cut,'not cut':~u.cut,'trade and cut':u.trade_led,
                         'cut ex 2020':u.cut & (u.index.year!=2020),'displayed cut':u.display_cut}),
           ('goods',g,sides)]
    for cat,q in [('any cut',quarterly.n_cuts>0),('trade and cut',quarterly.trade_cuts>0)]:
        a=quarterly.set_index('bea_date').gdp_surprise
        rows.append(dict(event='first GDP',condition=cat,measure='gdp_surprise',
                         **measure(a[q.to_numpy()],a)))
    # Compare post-shock inventory revisions across complete target quarters only.
    # Same unit as an update hit, with repeat quarters possible in the control.
    tests=[]
    broad=u.complete & u.cut & u.dnx.lt(0)
    for name,subset in [('headline and NX',u.trade_led),('advance and both',u.trade_led & u.aei),
                        ('advance and majority',u.trade_led & u.aei & u.dnx.le(.5*u.delta)),
                        ('all advance headline cuts',u.aei & u.cut & u.dnx.lt(0))]:
        for action in ['inv_offsets_nx','inv_offsets_cut','bea_inv_offsets_nx','model_reversed']:
            binary=-pd.to_numeric(u[action],errors='coerce')
            vals=measure(binary.loc[broad & subset],binary.loc[broad])
            tests.append(dict(condition=name,measure=action,n=vals['n'],yes=vals['lower'],
                              all_n=vals['all_n'],all_yes=vals['all_lower'],dates=vals['dates'],
                              thin=vals['thin'],chance_pct=vals['chance_pct']))
    save(pd.DataFrame(tests),'inventory')
    pre_rows=[]
    near=[]
    cases=[]
    crossings=[]
    for event,z,rules in pools:
        for k,y in x.items():
            step=daily(k,y)
            p=step.reindex(z.index)
            a=pre[k].reindex(z.index)
            a['date']=z.index
            for label,flag in rules.items():
                mask=(valid & (g.z.notna() if 'z' in label else True) if event=='goods' else
                      pd.Series(u.index.year!=2020,index=u.index) if label=='cut ex 2020' else
                      pd.Series(True,index=u.index))
                for win in ('D0','next'):
                    key=k+'_'+win
                    rows.append(dict(event=event,condition=label,measure=key,
                                     **measure(p.loc[mask&flag,win],p.loc[mask,win])))
                    if label not in ('cut','Miss','z <= -1'):
                        continue
                    for f,level in ATTR.items():
                        for side,q in [('above',a[f].gt(level)),('at_or_below',a[f].le(level))]:
                            pre_rows.append(dict(event=event,condition=label,measure=key,field=f,side=side,
                                                 **measure(p.loc[mask&flag&q,win],p.loc[mask&q,win])))
                if label in ('cut','Miss','z <= -1'):
                    use=mask & flag & p.D0.notna() & p.next.notna() & (p.index<END)
                    n=nearest(a.loc[use].rename_axis(None),pre[k].loc[END])
                    for rank,(dt,rec) in enumerate(n.iterrows(),1):
                        near.append(dict(event=event,condition=label,asset=k,rank=rank,
                                         **rec.to_dict(),D0=p.at[dt,'D0'],next=p.at[dt,'next'],
                                         next_date=p.at[dt,'post'],model_change=(z.at[dt,'delta'] if event=='updates' or z.at[dt,'status']=='matched' else np.nan)))
            for dt,r in p.iterrows():
                if event=='goods' or u.at[dt,'cut']:
                    cases.append(dict(event=event,date=dt,asset=k,pre=pd.to_datetime(r.pre),D0=p.at[dt,'D0'],
                                      following=pd.to_datetime(r.post),next=p.at[dt,'next']))
                if pd.isna(r.pre):
                    continue
                for win,start,finish in [('D0',r.pre,dt),('next',dt,r.post)]:
                    if pd.notna(finish) and finish.year!=start.year:
                        crossings.append(dict(event=event,asset=k,date=dt,window=win,pre=start,
                                              december_close=start,first_leg=0,end=finish,second_leg=step.at[finish,'raw']))
    # For futures proxies, condition on the underlying yield state and its own TFF contract.
    for value in h:
        if value.endswith('_end') or not h.loc[valid,value].notna().any():
            continue
        asset='US2' if value.startswith('TU') else 'DXY' if value.startswith('DXY') else 'US10'
        a=pre[asset].reindex(g.index)
        for label in ['Miss','z <= -1']:
            mask=valid & (g.z.notna() if 'z' in label else True)
            for f,level in ATTR.items():
                for side,pick in [('above',a[f].gt(level)),('at_or_below',a[f].le(level))]:
                    pre_rows.append(dict(event='intraday',condition=label,measure=value,field=f,side=side,
                                         **measure(h.loc[mask&sides[label]&pick,value],h.loc[mask&pick,value])))
    save(pd.DataFrame(rows),'summary')
    save(pd.DataFrame(pre_rows),'pre')
    save(pd.DataFrame(near),'nearest')
    save(pd.DataFrame(cases),'paths')
    save(pd.DataFrame(crossings),'market_turns')
    save(pd.DataFrame([dict(asset=k,**v.loc[END].to_dict())for k,v in pre.items()]),'target')
    return u,g,quarterly


if __name__=='__main__':
    u,g,q=run()
    print(u.cut.sum(),u.trade_led.sum(),g.status.value_counts())
