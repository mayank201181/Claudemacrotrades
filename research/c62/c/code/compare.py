"""Audit comparisons. Run after own state, return, draw and secondary calculations."""
from stats import *
def main():
    atk=pd.read_csv(O/'attacks.csv')
    baseline=atk[(atk.group=='all')&(atk.attack=='base')].set_index(['test','period'])
    origA=pd.read_csv(A/'tests_A.csv').set_index(['test','period'])
    origB=pd.read_csv(B/'tests_B.csv').set_index(['test','period'])
    fam=pd.read_csv(B/'family.csv').set_index('test')
    controlA=pd.read_csv(A/'controls.csv').set_index(['test','period','control'])
    controlB=pd.read_csv(B/'controls_B.csv').set_index(['test','period','method'])
    inc=pd.read_csv(O/'increments.csv')
    inc=inc[inc.group=='all'].set_index(['test','period','method'])
    R=np.load(P/'draw.npy')
    proba=(1+(abs(R[1:])>=abs(R[0])).sum(axis=0))/2001
    pval=np.r_[[origA.loc['P'+str(i),'all'].placebo_p for i in range(1,7)],proba[0]]
    q=bh(pval)
    audit=[];summary=[];draws=[]
    def compare(name,period,metric,a,b,origin):
        audit.append(dict(test=name,first=a,second=b,difference=b-a,period=period,metric=metric,source=origin))
    for j,period in enumerate(periods):
        for n in range(1,13):
            p='P'+str(n);k=(p,period)
            ours=baseline.loc[k]
            src='A' if n<=9 else 'B'
            ref=origA.loc[k] if n<=9 else origB.loc[k]
            campos=['gap','weeks','left_n','right_n','left_weeks','right_weeks','left','right','se','lo95','hi95']
            if n<=9:campos+=['left_cost','right_cost','left_net','right_net','left_win_net','right_win_net','net_gap']
            for name in campos:
                col=name if n>9 else dict(gap='gross_gap',left='with_gross',right='against_gross',left_n='with_events',right_n='against_events').get(name,name.replace('left_','with_').replace('right_','against_'))
                compare(p,period,name,ref[col],ours[name],src)
            compare(p,period,'share_positive',np.nan,ours.share_positive,'C only')
            compare(p,period,'paired_weeks',np.nan,ours.both,'C only')
            p0=ref.placebo_p if n<=9 else ref.shift_p
            pr=p0 if n<=6 else proba[j,n-7]
            if n>6:
                assert abs(R[0,j,n-7]-ours.gap)<1e-8
                compare(p,period,'zero_shift',ref.gross_gap if n<=9 else ref.gap,R[0,j,n-7],src)
                compare(p,period,'shift_p',p0,pr,src)
                for v,key in [('slow','C1'),('daily','C2'),('now','C4')]+([('match','C2')] if n>=11 else []):
                    old=controlA.loc[p,period,key] if n<=9 else controlB.loc[p,period,('nonturn_daily_only' if n==10 and v=='daily' else v)]
                    new=inc.loc[p,period,v]
                    compare(p,period,v+'_alternative',old.alternative_common if n<=9 else old.gap,new.alternative,src)
                    if not (n==10 and v=='daily'):
                        compare(p,period,v+'_increment',old.increment,new.increment,src)
                        compare(p,period,v+'_increment_se',old.increment_se,new.se,src)
            if j==0:
                compare(p,period,'q12',fam.loc[p].q12,q[n-1],'B family')
                compare(p,period,'pass10',int(fam.loc[p].passes_cut),int(q[n-1]<=.1),'B family')
            summary.append(dict(test=p,period=period,**ours.to_dict(),shift_p=pr,p_source='desk/A' if n<=6 else 'C',
                        q12=q[n-1] if not j else np.nan,pass10=q[n-1]<=.1 if not j else None))
        # Keep one row per distinct shift and frequency for a compact replay.
        offsets=pd.read_csv(A/'shifts.csv').shift_weeks.values
        vals,idx,count=np.unique(offsets,return_index=True,return_counts=True)
        for v,i,mass in zip(vals,idx,count):
            draws.append(dict(period=period,offset=v,multiplicity=mass,**{'P'+str(h+7):R[1+i,j,h] for h in range(6)}))
        ref=pd.read_csv(B/'placebos_B.csv')
        for h in range(3,6):
            name='P'+str(7+h)
            diff=abs(R[1:,j,h]-ref.loc[ref.period==period,name].values)
            compare(name,period,'shift_rows_above_1e-9',0,(diff>1e-9).sum(),'B placebos')
            compare(name,period,'max_abs_shift_error',0,diff.max(),'B placebos')
    write(summary,'tests_C.csv');write(draws,'shifts_C.csv.gz')
    pred=pd.read_csv(O/'prediction.csv');old=pd.read_csv(B/'features.csv')
    for row in old.itertuples():
        if row.model=='best_single':continue
        v=pred[(pred.period==row.period)&(pred.variant=='last')&(pred.attack=='base')&(pred.model==row.model)].iloc[0]
        for key,col in [('brier','brier'),('bottom_hit','hit_bottom'),('top_hit','hit_top'),('events','n'),('weeks','weeks')]:
            compare(row.model,row.period,key,getattr(row,key),v[col],'B model')
    t=pd.read_csv(O/'timing.csv')
    for row in t[t.group=='all'].itertuples():
        compare('lag_'+row.clock+'_'+row.target,row.period,'rate_'+str(row.h),row.first,row.rate,'B lag')
    for row in pd.read_csv(O/'hourly.csv').dropna(subset=['B_net_gap']).itertuples():
        compare('H4_'+row.scope+'_'+row.attack,row.period,'net_'+str(row.h),row.B_net_gap,row.net_gap,'B H4')
    for row in pd.read_csv(O/'persistence_C.csv').itertuples():
        label={'running':'running_by20','still':'aligned_at20','retracted':'first_running_hit_missing_at_week_close','interim_retracted':'interim_only_missing_at_week_close'}.get(row.measure)
        if not label:continue
        d=pd.read_csv(B/'persistence.csv')
        a=d[(d.period==row.period)&(d.group=='all')&(d.measure==label)].iloc[0]
        compare('persistence',row.period,label,a.rate,row.rate,'B persistence')
    states(audit)
    write(audit,'recount.csv')
    adverse(atk)
def states(audit):
    x=pd.read_pickle(P/'data')
    old=pd.read_csv(L/'events_B.csv.gz')
    assert np.all(old.market==x.market) and np.all(old.date==x.date.dt.strftime('%Y-%m-%d'))
    record=[];mismatches=[]
    for k in ['D_mom','W_last_mom','W_now_mom','D_trend','W_last_trend','W_now_trend','D_proxy','turn_mom','unit','rank21','p10_match','p10_event']:
        if k.startswith('p10_'):
            u=np.load(P/'p10.npz')
            now=u['last_donor'] if k=='p10_match' else u['last_event']&np.isfinite(u['last_donor'])
        else:now=x['rank' if k=='rank21' else k].values
        a=old[k].values.astype(float);valid=np.isfinite(a)
        bad=valid&~np.isclose(a,now,atol=1e-9,rtol=1e-8)
        record.append(dict(field=k,n=valid.sum(),differences=bad.sum(),sign_differences=((np.sign(a)!=np.sign(now.astype(float)))&valid).sum()))
        for i in np.flatnonzero(bad):mismatches.append(dict(field=k,date=x.date[i].date(),market=x.market[i],first=a[i],second=now[i]))
    for m,f in x.groupby('market'):
        before=(old.turn_mom[f.index]!=0).sum();after=(f.turn_mom!=0).sum()
        audit.append(dict(test=m,period='all',metric='momentum_turns',first=before,second=after,difference=after-before,source='B events'))
    write(record,'historical.csv');write(mismatches,'historical_diff.csv')
    print(record)
def adverse(a):
    options=['open','monthly','q2','q5','now','slow']
    v=a[(a.group=='all')&(a.attack.isin(options)|a.attack.str.match('^omit_'))].copy()
    v['type']=np.select([v.attack.str.match('^omit_[0-9]'),v.attack.str.startswith('omit_')],['year','class'],'setting')
    v['objective']=v.gap*np.where(v.test.isin(['P11','P12']),-1,1)
    r=[]
    for (p,period),d in v.groupby(['test','period'],sort=False):
        row=dict(test=p,period=period)
        for label in ['all','year','class','setting']:
            pool=d if label=='all' else d[d.type==label]
            b=pool.loc[pool.objective.idxmin()]
            row[label]=b.attack;row[label+'_gap']=b.gap
        r.append(row)
    write(r,'weakest.csv')
if __name__=='__main__':main()
