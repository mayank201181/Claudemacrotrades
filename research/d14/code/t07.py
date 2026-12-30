"""D14 currency basket. Run after t07_grid.py. Policy dates and FJ estimates are frozen manual inputs."""
from t07_grid import OUT, ONE, data, write
from common import DATES, CUT
from markets import price
from paths import paths
from t03 import iid
import pandas as pd
import numpy as np
import hashlib

HASHES = {'events':'e080ac1838fdadc2ad214e6a4ac78077a61a3a8f62d86bde0719a4857af35089',
          'policy_dates':'46ba4128885e950f11e07226396fa59a02949d1bc616036e0430ed9a0ff78676',
          'wire_estimates':'ab45822d04575e8143dab5258a9b5ca447c57c2f5fea22d08d7ead92a104fb80'}
FX = ['CNH=X','EURCNH','CNHJPY','SGDCNH']


def comparison(x, b, measure, unit, label, reference):
    x, b = x.dropna(), b.dropna()
    n, m = len(x), len(b)
    k, h = int(x.gt(0).sum()),int(b.gt(0).sum())
    return dict(sample=label,reference=reference,metric=measure,unit=unit,n=n,
                median=x.median(),positive=k,base_n=m,base_median=b.median(),base_positive=h,
                iid_tail=iid(k,n,h/m if m else np.nan),
                dates=' '.join(x.index.strftime('%Y-%m-%d')) if n<=12 else '')


def signed_gap(tracker,fixes):
    wire = pd.read_csv(OUT/'07_wire_estimates.csv',index_col=0,parse_dates=[0])
    assert wire.index.isin(fixes.index).all()
    f = tracker.join(wire.estimate.rename('wire'))
    url = f.forecast_url.fillna('')
    origin = url.str.contains('investinglive.com|fxstreet.com',regex=True)
    # Reject both copies of repeated links, unclear references and the broken July records.
    ok = origin & ~url.duplicated(keep=False) & ~f.quality_note.fillna('').str.match('^2026-')
    ok &= ~f.quality_note.fillna('').str.contains('official_api_missing')
    ok &= f.wire.isna() | f.wire.eq(f.reuters_estimate)
    f['est'] = f.reuters_estimate.where(ok)
    f['named'] = f.est.where(url.str.contains('reuters',case=False))
    f['independent'] = f.wire.where(f.est.isna())
    f['broad'] = f.est.combine_first(f.wire)
    for k in ['est','named','wire','broad']:
        f['gap_'+k] = ((f.official_fix-f[k])*10000).round(1)
    valid = f.reuters_estimate.notna()
    assert np.allclose((f.official_fix[valid]-f.reuters_estimate[valid])*10000,f.deviation_points[valid])
    assert np.allclose(f.official_fix,fixes.reindex(f.index))
    cols = ['official_fix','reuters_estimate','est','named','wire','broad','gap_est','gap_named','gap_wire','gap_broad']
    write(f[cols].rename_axis('date').reset_index(),'estimates')
    return f


def policies(pan):
    steps = pd.read_csv(OUT/'07_policy_dates.csv',parse_dates=['announcement','effective'])
    idx = pan.index.searchsorted(steps.announcement, side='left')-1
    assert (idx>=0).all()
    ref = pan.iloc[idx].reset_index()
    steps['lag_to_effect_days'] = (steps.effective-steps.announcement).dt.days
    steps['days_since_print'] = (steps.announcement-ref.observation).dt.days
    for col in ['observation','level','pct7','pct28','high','start7','start28','dec7','jan7','dec28','jan28']:
        steps[col] = ref[col]
    write(steps,'policy')
    rows=[]
    for dt,r in pan[pan.high].iterrows():
        w=steps[steps.announcement.between(dt,dt+28*ONE)].copy()
        for a in w.itertuples():
            rows.append(dict(observation=dt,announcement=a.announcement,days=(a.announcement-dt).days,
                             leg='same year' if dt.year==a.announcement.year else 'after Dec',
                             type=a.kind,direction=a.direction,measure=a.measure))
    write(pd.DataFrame(rows),'news_after_high')
    p=pan.loc['2016':]
    rates=[]
    for name,sel in [('all_high',p.high),('first',p.episode),('other',~p.high),
                     ('level >= 100',p.level.ge(100)),('level < 100',p.level.lt(100)),
                     ('28d >= 1pct',p.pct28.ge(1)),('28d < 1pct',p.pct28.lt(1)),
                     ('28d >= 2pct',p.pct28.ge(2)),('level >= 105',p.level.ge(105))]:
        for kind, acts in [('FX deposit hike',steps[(steps.kind=='FX deposit') & (steps.direction=='resist')]),
                           ('resist appreciation',steps[steps.direction=='resist'])]:
            for days in [7,28]:
                dates = p.index[p.index<=CUT-days*ONE]
                hits = pd.Series(False,index=dates)
                for mark in acts.announcement:
                    hits.loc[(dates>=mark-days*ONE)&(dates<mark)]=True
                x = hits[sel.reindex(dates)]
                k,n,h,m = int(x.sum()),len(x),int(hits.sum()),len(hits)
                rates.append(dict(group=name,test=kind,after_days=days,n=n,hits=k,base_n=m,
                                  base_hits=h,iid_tail=iid(k,n,h/m),hit_observations=' '.join(x[x].index.strftime('%Y-%m-%d'))))
    write(pd.DataFrame(rates),'policy_rates')


def main():
    for k,v in HASHES.items():
        assert hashlib.sha256((OUT/f'07_{k}.csv').read_bytes()).hexdigest()==v
    pan, fixes, tracker, official, fresh = data()
    policies(pan)
    f = signed_gap(tracker,fixes)
    audit=[]
    def check(label,s):
        audit.append(dict(series=label,last=s.last_valid_index(),**{str(t.date()):(
            (s.loc[t] if pd.notna(s.loc[t]) else 'blank') if t in s.index else 'absent') for t in DATES}))
    check('CFETS observation',pan.level)
    check('CFETS monthly mirror including provisional Dec',official)
    check('USD/CNY fix',fixes)
    check('Reuters-labelled tracker retained',f.est)
    check('pre-fix wire estimates',f.wire)
    check('carried CFETS feed, not extra observations',fresh.CFETS)
    p=pan.loc['2016':].copy()
    obs=p.index
    pos=fixes.index.searchsorted(obs,side='right')
    horizon=[0,1,2,4,19]
    frames=[]
    cross=[]
    legrows=[]
    for asset in FX:
        s=price(asset)
        check(asset,s)
        q=paths(s,horizon)
        r=q.iloc[q.index.searchsorted(p.date)].set_axis(obs)
        r['asset']=asset
        r['group']=p.group
        # Delaying the starting mark by one close guards against an unknown publication clock.
        r['one_mark_later'] = (100*(r.d2_px/r.d0_px-1)).where(r.d2.notna())
        turn=r.d0_date.dt.year.lt(r.d2_date.dt.year)
        dec=s.groupby(s.index.year).last().reindex(r.d0_date.dt.year).set_axis(obs)
        active=turn & r.one_mark_later.notna()
        r['later_dec']=(100*(dec/r.d0_px-1)).where(active)
        r['later_jan']=(100*(r.d2_px/dec-1)).where(active)
        # End state at the final NY close no later than the index observation.
        h=s.rolling(22).count().eq(22)
        spread=(100*(s/s.shift(21)-1)).where(h)
        z=spread.reindex(r.pre).set_axis(obs)
        p[asset+'_21d']=z
        for dt in r.index[r.pre.dt.month<=2]:
            t=r.at[dt,'pre']
            j=s.index.get_loc(t)
            if s.index[j-21].year == t.year or not np.isfinite(z[dt]):
                continue
            last=s.loc[:str(t.year-1)+'-12-31'].iloc[-1]
            legrows.append(dict(asset=asset,observation=dt,start=s.index[j-21],end=t,
                                to_dec=100*(last/s.iloc[j-21]-1),from_dec=100*(s.iloc[j]/last-1)))
        frames.append(r)
        cross.append(z)
    write(pd.DataFrame(audit),'audit')
    write(pd.DataFrame(legrows),'pre_cross_legs')
    p['cross_setup'] = (cross[0].abs().le(1) & cross[1].lt(0) & cross[2].gt(0) & cross[3].lt(0)).where(
        pd.concat(cross,axis=1).notna().all(axis=1))
    for j in range(5):
        dates=fixes.index.take(pos+j)
        p[f'fix{j}_date']=dates
        p[f'fix{j}']=fixes.iloc[pos+j].to_numpy()
        for k in ['est','broad','named','wire']:
            p[f'{k}{j}']=f['gap_'+k].reindex(dates).to_numpy()
    for k in ['est','broad','named','wire']:
        p[k+'_first3']=p[[k+str(j) for j in range(3)]].mean(axis=1,skipna=False)
    p['first3_dec'] = np.where(p.fix0_date.dt.year.ne(p.fix2_date.dt.year),
                                  p[['est0','est1','est2']].where(pd.DataFrame(
                                      {f'est{j}':p[f'fix{j}_date'].dt.year.eq(p.fix0_date.dt.year) for j in range(3)}
                                  )).mean(axis=1),np.nan)
    p['first3_jan'] = np.where(p.fix0_date.dt.year.ne(p.fix2_date.dt.year),
                                  p[['est0','est1','est2']].where(pd.DataFrame(
                                      {f'est{j}':p[f'fix{j}_date'].dt.year.eq(p.fix2_date.dt.year) for j in range(3)}
                                  )).mean(axis=1),np.nan)
    p.loc[p.est_first3.isna(),['first3_dec','first3_jan']]=np.nan
    write(p[p.high].reset_index(),'highs')
    write(p[p.fix0_date.dt.year.ne(p.fix2_date.dt.year)].reset_index(),'fix_turns')
    write(pd.concat([q[q.group!='ordinary'] for q in frames]).reset_index(),'paths')
    turn=pd.concat([q[q.d19_turn.notna()|q.d2_turn.notna()|q.d4_turn.notna()] for q in frames])
    write(turn.reset_index(),'turns')
    out=[]
    recent=p.index>='2024-01-01'
    clean=p.index>='2018-03-01'
    for label,m,b,kind in [
        ('all highs',p.high,True,'all prints'),('episode',p.episode,True,'all prints'),
        ('repeat',p.group.eq('repeat'),True,'all prints'),
        ('monthly or weekly mirror',p.high&p.observed.notna(),p.observed.notna(),'mirror observations'),
        ('full component period',p.high&clean,clean,'from Mar 2018'),
        ('stronger against EUR JPY SGD, flat USD',p.high&p.cross_setup.eq(True),p.cross_setup.eq(True),'same FX setup'),
        ('level >= 100',p.high&p.level.ge(100),p.level.ge(100),'same level'),
        ('level >= 105',p.high&p.level.ge(105),p.level.ge(105),'same level'),
        ('28d >= 1pct',p.high&p.pct28.ge(1),p.pct28.ge(1),'same speed'),
        ('28d < 1pct',p.high&p.pct28.lt(1),p.pct28.lt(1),'same speed'),
        ('2024 onward',p.high&recent,recent,'from 2024'),
        ('2024 and 2025',p.high&recent&(obs.year<2026),recent&(obs.year<2026),'2024 and 2025'),
        ('2026',p.high&(obs.year==2026),obs.year==2026,'2026 only')]:
        base=p.index if b is True else p.index[b]
        chosen=p.index[m]
        for r in frames:
            for k in ['d0','d1','d2','one_mark_later','d4','d19']:
                out.append(comparison(r.loc[chosen,k],r.loc[base,k],r.asset.iloc[0]+' '+k,'pct',label,kind))
        for prefix in ['est','named','wire','broad']:
            for k in ['0','1','2','3','4','_first3']:
                c=prefix+k
                out.append(comparison(p.loc[chosen,c],p.loc[base,c],c,'fix minus estimate in pips',label,kind))
    write(pd.DataFrame(out),'matched')
    if (OUT/'07_state_paths.csv').exists():
        test=pd.read_csv(OUT/'07_state_paths.csv')
        for r in frames:
            other=test[test.asset==r.asset.iloc[0]].sort_values('d0_date')
            for k in horizon:
                assert np.allclose(other['d'+str(k)],r.loc[p.high,'d'+str(k)],equal_nan=True)


if __name__=='__main__':
    main()
