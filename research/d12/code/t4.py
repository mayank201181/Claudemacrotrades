"""D12.4. All consecutive HK trading sessions, then the two-weekday holiday screen."""
import numpy as np
import pandas as pd

from sources import TABLES, END, verify
from common import DAY, us, states, splits, nearest
from t4_inputs import START, HK, NAMES, inputs
from t4_plot import chart

OUT = ['gap','D0','D1','D2']


def export(frame, file):
    frame.to_csv(TABLES/f't4_{file}.csv',index=False,float_format='%.7f')


def clock(hk, ny, sh, prices):
    cal = pd.Series(hk.sessions)
    panel = pd.DataFrame({'pre':cal.shift(),'reopen':cal,'next':cal.shift(-1),'second':cal.shift(-2)})
    panel = panel[(panel.reopen>=START)&(panel.pre<=END)].reset_index(drop=True)
    pre, reopen = map(pd.DatetimeIndex,[panel.pre,panel.reopen])
    panel['weekdays'] = np.busday_count((pre+DAY).values.astype('datetime64[D]'),
                                         reopen.values.astype('datetime64[D]'))
    for market, name in [(ny,'US'),(sh,'CN')]:
        grid=market.sessions
        panel[name+'_closed_dates_traded'] = grid.searchsorted(reopen)-grid.searchsorted(pre,side='right')
    panel['current']=panel.reopen>END
    panel['eligible']=(panel.weekdays>=2)&((panel.US_closed_dates_traded+panel.CN_closed_dates_traded)>0)
    panel['late_dec']=panel.eligible&(pre.month==12)&(pre.day>=20)
    assert panel.current.sum()==1 and panel.iloc[-1].weekdays==1 and not panel.iloc[-1].eligible
    assert (panel.eligible==(panel.weekdays>=2)).all()
    assert (panel.loc[panel.eligible,'weekdays'].value_counts().to_dict()=={2:50,3:15})
    panel['pre_px']=prices.close.reindex(pre).values
    for name, date, col in [('gap','reopen','open'),('D0','reopen','close'),
                            ('D1','next','close'),('D2','second','close')]:
        stop = panel[date]
        values = prices[col].reindex(stop).to_numpy()
        # Match the same-year windows found for every qualifying holiday.
        valid=stop.le(END)&stop.dt.year.eq(pre.year)
        panel[name]=(100*(values/panel.pre_px-1)).where(valid)
    assert panel.loc[panel.eligible,OUT].notna().all().all()
    return panel


def moves(p,hk,ny,sh,american,cn,fx,cross):
    """No first local open, foreign close or US price after reopening enters the indications."""
    pre, op = pd.DatetimeIndex(p.pre),pd.DatetimeIndex(p.reopen)
    pr = hk.schedule.close.reindex(pre).dt.tz_convert(HK).reset_index(drop=True)
    ro = hk.schedule.open.reindex(op).dt.tz_convert(HK).reset_index(drop=True)
    entries = []

    def tally(key,start,end,a,b,reason,adjust=1.):
        x = pd.DataFrame({'asset':key,'start':start,'end':end,'start_px':a,'end_px':b,
                          'distribution_factor':adjust, 'status':reason})
        assert len(x)==len(p)
        ok=x.status.eq('observed')
        x['move_pct']=(100*(x.end_px*x.distribution_factor/x.start_px-1)).where(ok)
        assert x.move_pct.notna().equals(ok)
        p[key]=x.move_pct
        entries.append(p[['pre','reopen','current','eligible','late_dec']].join(x))

    for name, q in american.items():
        opi = q.index.searchsorted(pre)
        endi = q.index.searchsorted(op)-1
        # Do not truncate pre-inception periods to a first listed price.
        valid = (endi>=opi)&(pre>=q.index[0])
        first,last = np.minimum(opi,len(q)-1),np.maximum(endi,0)
        a,b = q.iloc[first],q.iloc[last]
        start = ny.schedule.open.reindex(a.index).dt.tz_convert(HK).reset_index(drop=True).where(valid)
        end = ny.schedule.close.reindex(b.index).dt.tz_convert(HK).reset_index(drop=True).where(valid)
        assert ((start>pr)&(end<ro))[valid].all()
        assert (end[valid].dt.tz_convert('America/New_York').dt.date<=END.date()).all()
        factor = b.factor.to_numpy()/a.factor.to_numpy()
        # Distributions between the first open and last close only. Ignore quote roundoff.
        factor[np.abs(factor-1)<1e-5]=1
        why = np.select([pre<q.index[0],~valid],['pre-inception','US shut'],default='observed')
        tally(name,start,end,np.where(valid,a.open,np.nan),np.where(valid,b.close,np.nan),
              why,np.where(valid,factor,np.nan))

    i = cn.index.searchsorted(pre,side='right')-1
    j = cn.index.searchsorted(op)-1
    valid = (i>=0)&(j>i)
    x,y = np.maximum(i,0),np.maximum(j,0)
    # Use the final HK session date's mainland close where possible, even on HK half-days.
    a = sh.schedule.close.reindex(cn.index[x]).dt.tz_convert(HK).reset_index(drop=True).where(valid)
    b = sh.schedule.close.reindex(cn.index[y]).dt.tz_convert(HK).reset_index(drop=True).where(valid)
    assert (b[valid]<ro[valid]).all()
    tally('CSI300',a,b,np.where(valid,cn.iloc[x],np.nan),np.where(valid,cn.iloc[y],np.nan),
          np.select([i<0,~valid],['pre-inception','mainland shut'],default='observed'))

    # Avoid the closing auction, and finish before the next opening auction.
    wanted0 = pr+pd.Timedelta(minutes=10)
    wanted1 = ro-pd.Timedelta(minutes=30)
    wanted1.loc[p.current] = pd.Timestamp('2026-12-25 16:00',tz=HK)
    i=fx.index.searchsorted(wanted0)
    j=fx.index.searchsorted(wanted1,side='right')-1
    a=pd.Series(fx.index[np.minimum(i,len(fx)-1)])
    b=pd.Series(fx.index[np.maximum(j,0)])
    hour = pd.Timedelta(hours=1)
    valid0=(a-wanted0).between(pd.Timedelta(0),hour)
    valid1=(wanted1-b).between(pd.Timedelta(0),hour)
    aa = fx.reindex(a).reset_index(drop=True).where(valid0)
    bb = fx.reindex(b).reset_index(drop=True).where(valid1)
    reason=np.select([wanted0<fx.index.min(),~valid0|~valid1|aa.isna()|bb.isna(),(a<cross)&(b>=cross)],
                     ['pre-history','missing endpoint','vendor switch'],default='observed')
    assert ((a>=pr)&(b<ro)&(b>a))[reason=='observed'].all()
    tally('USDCNH',a.where(valid0),b.where(valid1),aa,bb,reason)
    detail=pd.concat(entries,ignore_index=True)
    export(detail[detail.eligible|detail.current].sort_values(['reopen','asset']), 'marks')


def direction(x):
    y=x.dropna()
    return dict(n=len(y),up=int((y>0).sum()),up_pct=100*(y>0).mean(),median=y.median(),
                abs_median=y.abs().median())


def capture(p,name,h,select):
    """Reverse the sign of USD/CNH for directional comparisons only."""
    x=p[name]*(-1 if name=='USDCNH' else 1)
    y=p[h]
    mask=select&x.notna()&x.ne(0)&y.notna()
    z=np.sign(x[mask])*y[mask]
    g=np.sign(x[mask])*p.gap[mask]
    aligned=g.gt(0)
    return dict(n=len(z),same=int((z>0).sum()),same_pct=100*(z>0).mean(),
                move_paid_pct=100*z.sum()/x[mask].abs().sum() if len(z) else np.nan,
                aligned_opens=int(aligned.sum()),kept=int(z[aligned].ge(g[aligned]).sum()),
                kept_pct=100*z[aligned].ge(g[aligned]).mean(),
                still_aligned=int(z[aligned].gt(0).sum()),
                still_aligned_pct=100*z[aligned].gt(0).mean())


def observations(p):
    valid=p.pre.dt.year.eq(p.reopen.dt.year)&~p.current
    subsets={'all comparable':valid,'holiday':p.eligible,'late December':p.late_dec}
    response=[]
    for h in OUT:
        for view,select in list(subsets.items())[1:]:
            response.append(dict(group=view,horizon=h,**direction(p.loc[select,h]),
                                 **{'holiday_'+k:v for k,v in direction(p.loc[p.eligible,h]).items()},
                                 **{'all_'+k:v for k,v in direction(p.loc[valid,h]).items()}))
    export(pd.DataFrame(response),'responses')
    rows=[]
    for name in NAMES:
        for h in OUT:
            all_stats = capture(p,name,h,valid)
            holiday_stats = capture(p,name,h,p.eligible)
            for view,select in list(subsets.items())[1:]:
                cells = [('either sign',select),('rise',select&p[name].gt(0)),('fall',select&p[name].lt(0))]
                for side,mask in cells:
                    conditioned = capture(p,name,h,mask)
                    rows.append(dict(asset=name,group=view,signal=side,horizon=h,**conditioned,
                        **{'holiday_'+k:v for k,v in holiday_stats.items()},
                        **{'all_'+k:v for k,v in all_stats.items()}))
    export(pd.DataFrame(rows),'signals')
    return pd.DataFrame(response).query('group=="holiday"').set_index('horizon')


def lookbacks(s,pre,key):
    """Record both sides of any December boundary in the 5/21-mark state changes."""
    records=[]
    for date in pre:
        bound=date-DAY if key=='2y' else date
        j=s.index.searchsorted(bound,side='right')-1
        for n in (5,21):
            i=j-n
            if s.index[i].year==s.index[j].year:
                continue
            k=s.index.searchsorted(pd.Timestamp(s.index[i].year,12,31),side='right')-1
            assert i<=k<j
            def diff(x,y):
                return 100*(s.iloc[y]-s.iloc[x]) if key=='2y' else 100*(s.iloc[y]/s.iloc[x]-1)
            records.append((date,key,n,s.index[i],s.index[k],s.index[j],diff(i,k),diff(k,j)))
    return records


def study():
    verify()
    hk,ny,sh,prices,american,cn,fx,cross=inputs()
    p=clock(hk,ny,sh,prices)
    moves(p,hk,ny,sh,american,cn,fx,cross)
    controls=observations(p)
    q=p[p.eligible|p.current].set_index('reopen')
    all_states=states(prices.close,q.pre,local=True)
    st=all_states
    st=st.loc[:,~st.columns.str.startswith('lev')]
    assert st.notna().all().all()
    events=q.join(st)
    us_dates=us()['2y'].index
    events['US2_date'] = us_dates[us_dates.searchsorted(q.pre)-1]
    assert (events.US2_date<events.pre).all()
    for n,key in [(5,'w'),(21,'m')]:
        events[key+'_start']=prices.index[prices.index.searchsorted(q.pre)-n]
        events['y2'+key+'_start']=us_dates[us_dates.searchsorted(q.pre)-1-n]
    # Show which of the gaps in the FXI direction survived until the first close.
    g=events.gap*np.sign(events.FXI)
    c=events.D0*np.sign(events.FXI)
    events['open_aligned']=g.gt(0).astype('boolean').where(g.notna())
    events['full_gap_kept']=c.ge(g).astype('boolean').where(g.gt(0))
    events['direction_kept']=c.gt(0).astype('boolean').where(g.gt(0))
    export(events.reset_index(),'events')
    full=all_states.loc[q.eligible]
    matches=nearest(full,all_states.iloc[-1],q.loc[q.eligible,OUT])
    assert len(matches)==5
    top=matches[['distance','blocks']].join(events)
    top.insert(0,'rank',range(1,6))
    export(top.reset_index(),'nearest')
    frames=[]
    for group,mask in [('holiday',q.eligible),('late December',q.late_dec)]:
        frame=splits(all_states.loc[mask],q.loc[mask,OUT])
        frame.insert(0,'group',group)
        frames.append(frame[~frame.feature.str.startswith('lev')])
    split=pd.concat(frames,ignore_index=True)
    split=split.join(controls[['holiday_n','holiday_up_pct','holiday_median',
                               'all_n','all_up_pct','all_median']],on='horizon')
    export(split,'splits')
    legs=lookbacks(prices.close,q.pre,'HSCEI')+lookbacks(us()['2y'],q.pre,'2y')
    export(pd.DataFrame(legs,columns=['pre','asset','prints','start','year_end','end',
                                      'to_year_end_pct_or_bp','from_year_end_pct_or_bp']),'turn')
    chart()
    print('Holiday rows',q.eligible.sum(),'Late December',q.late_dec.sum(),'Current',q.index[-1].date())
    print(events.loc[events.current].to_string())
    print(top[OUT].to_string())


if __name__=='__main__':
    study()
