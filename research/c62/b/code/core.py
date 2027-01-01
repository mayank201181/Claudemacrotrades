"""Primary family estimates, uncertainty, control comparisons and deletions."""
from state_B import *
from matches import supported
from random_dates import follow
from paths import paths
from touch import groups
import subprocess,ctypes as ct

TESTS=['P10','P11','P12']
SIGNS=[1,1,-1]
FIELDS=['follow_20','range_U','weekly_touch_2sqrt20']
def avg(w,x):
    counts=np.bincount(w,minlength=NW)
    occupied=counts>0
    n=occupied.sum()
    score=np.zeros(NW)
    if not n:return np.nan,n,score
    means=np.bincount(w,x,minlength=NW)[occupied]/counts[occupied]
    value=means.mean()
    score[occupied]=(means-value)/n
    return value,n,score

def gap(w,left,a,right,b):
    ma,wa,sa=avg(w[left],a[left])
    mb,wb,sb=avg(w[right],b[right])
    g=ma-mb
    score=sa-sb
    se=hac(score) if wa and wb else np.nan
    return dict(left_n=len(left),left_weeks=wa,left=ma,right_n=len(right),right_weeks=wb,right=mb,
                weeks=np.count_nonzero(np.bincount(w[left],minlength=NW)+np.bincount(w[right],minlength=NW)),
                gap=g,se=se,lo95=g-1.96*se,hi95=g+1.96*se),score

def compare(base,ctrl,direction):
    diff=base[0]['gap']-ctrl[0]['gap']
    se=hac(base[1]-ctrl[1])
    return dict(**ctrl[0],primary_comparable=base[0]['gap'],increment=diff,increment_se=se,
                lo90=diff-1.645*se,hi90=diff+1.645*se,beats=direction*diff>1.645*se)

def shift_test(s,side,arm,target,d,p,primary):
    subprocess.run(['g++','-std=c++17','-O3','-fPIC','-shared',str(OUT/'code/shift.cpp'),'-o',str(WORK/'shift.so')],check=True)
    lib=ct.CDLL(str(WORK/'shift.so')).rotate_b
    lib.argtypes=[ct.c_int]*3+[ct.c_void_p]*6
    lib.restype=None
    shifts=pd.read_csv(A/'shifts.csv')
    assert (shifts.shift_weeks==SHIFTS).all() and (shifts.ring_weeks==NW).all()
    offsets,rev=np.unique(np.r_[0,SHIFTS],return_inverse=True)
    offsets=offsets.astype('i')
    date=(s.index-pd.Timestamp(BASE)).days.to_numpy()
    m=pd.factorize(s.market)[0]
    origin=np.ascontiguousarray(m*NW*7+date,dtype='i')
    lookup=np.full((m.max()+1)*NW*7,-1,'i')
    lookup[origin]=np.arange(len(s))
    assert (lookup>=0).sum()==len(s) and date.min()>=0 and date.max()<NW*7
    tags=np.ascontiguousarray(np.column_stack([1+(s.index.year>=2019),np.nan_to_num(side),arm,target]),dtype='i')
    resp=np.ascontiguousarray(np.column_stack([d,-side,p.range_u,p.up2,p.down2]),dtype='d')
    result=np.zeros((len(offsets),3,3))
    lib(len(s),NW,len(offsets),*(u.ctypes.data for u in [offsets,origin,lookup,tags,resp,result]))
    assert np.isfinite(result).all()
    out=[]
    for j,period in enumerate(PERIODS):
        y=result[rev[1:],j]
        for i,test in enumerate(TESTS):
            row=primary[test,period]
            val=row['gap']
            assert abs(result[0,j,i]-val)<1e-11
            pv=(1+(abs(y[:,i])>=abs(val)-1e-12).sum())/(1+len(y))
            row.update(zero_shift=result[0,j,i],shift_p=pv,
                       shift_lo95=np.quantile(y[:,i],.025),shift_hi95=np.quantile(y[:,i],.975))
        r=shifts.iloc[:,:2].copy()
        r['period']=period
        r[TESTS]=y
        out.append(r)
    save('placebos_B.csv',pd.concat(out))

def as_sign(x):
    return np.nan_to_num(np.sign(x.to_numpy())).astype('i')
def matchmean(x,idx):
    return np.where(idx[:,0]>=0,x[idx].mean(axis=1),np.nan)
def main():
    verify()
    s=pd.read_pickle(WORK/'state.pkl')
    b=states.read()
    p=paths(b,s,20)
    seg=s.segment.to_numpy()
    w=np.asarray((s.index-pd.Timestamp(BASE)).days//7)
    yr=s.index.year.to_numpy()
    unit=s.unit.to_numpy()
    ok=unit>0
    days=np.arange(len(s))
    mo=as_sign(s.W_last_mom)
    dm=as_sign(s.D_mom)
    side=as_sign(s.W_last_trend)
    turn=s.turn_mom.to_numpy()
    match={k:np.load(WORK/(k+'.npy')) for k in ['last','now','slow','nonturn','daily','match']}
    judges={'last':side,'now':as_sign(s.W_now_trend),'slow':as_sign(s.D_proxy)}
    no=(turn==0)&(s.turn_vote.to_numpy()==0)
    complete=ok&supported(s,20)
    f={}; lift={}; risk={};event={};matched={};obs={};arm={}
    levels=p.range_u.to_numpy()
    def touches(j,kind=''):
        return np.where(j>0,p[kind+'up2'],p[kind+'down2'])
    for name,j in judges.items():
        tape=as_sign(s.W_now_mom) if name=='now' else mo
        f[name]=follow(tape,-j,20)
        risk[name]=complete&(j*tape>0)
        event[name]=risk[name]&(turn*j<0)
        matched[name]=matchmean(f[name],match[name])
        lift[name]=np.where(risk[name],f[name]-matched[name],np.nan)
        obs[name]=[None,levels,touches(j)]
        arm[name]=np.where(j*dm<0,0,np.where(j*dm>0,1,-1))
    target=np.where((turn*side<0)&(turn*mo<0),turn,0)
    # On unscreened dates require a real transition into the direction, not t+1 occupancy.
    prev=pd.Series(mo.astype(float)).replace(0,np.nan).groupby(seg).ffill().groupby(seg).shift().to_numpy()
    flips=np.where(prev*mo<0,mo,0)
    anydir=np.where(turn>0,matchmean(follow(flips,1,20),match['nonturn']),
                      matchmean(follow(flips,-1,20),match['nonturn']))
    opt={}
    for k in ['daily','match']:
        opt[k]=[None,matchmean(levels,match[k]),np.where(side>0,matchmean(p.up2.to_numpy(),match[k]),
                                               matchmean(p.down2.to_numpy(),match[k]))]
    price_basis={'closes':[None,p.close_range_u.to_numpy(),touches(side,'close_')],
                 'first_exclusive':[None,levels,touches(side,'first_')]}
    sample=np.ones(len(s),bool)
    ny=~s['class'].isin(states.FX).to_numpy()|(s.clock.str.startswith('17:00').groupby(seg).transform(lambda x:x.rolling(1000).min()).to_numpy()==1)
    fx=s['class'].isin(states.FX).to_numpy()
    lagged=s['class'].isin(['energy','yields']).to_numpy()|s.market.eq('COPPER').to_numpy()
    cls={k:v for k,v in groups(s) if k in s['class'].unique()}
    _,reg=dollar(b)
    usd=reg.reindex(s.index-pd.Timedelta(days=1),method='ffill',tolerance='5D').to_numpy()
    slices={**dict(groups(s)),'vol_high':s.vol_high.to_numpy()==1,'vol_low':s.vol_high.to_numpy()==0,
            'above200':s.side200.to_numpy()==1,'below200':s.side200.to_numpy()==-1,'usd_up':usd>0,'usd_down':usd<0}
    prim={};ctl=[];strata=[];years=[];thin=[];cpass={};weekly=[]
    for ti,(test,direction) in enumerate(zip(TESTS,SIGNS)):
        def eligible(name):
            if ti==0:return event[name]&np.isfinite(lift[name])
            return (arm[name]>=0)&np.isfinite(levels)
        def estimate(mask,name='last',alternative=None):
            ids=np.flatnonzero(mask&eligible(name))
            if ti==0:
                return gap(w,ids,f[name],ids,matched[name] if alternative is None else alternative)
            y=obs[name][ti] if alternative is None else alternative
            group=arm[name][ids]
            return gap(w,ids[group==0],y,ids[group==1],y)
        for period,periodmask in zip(PERIODS,[sample,yr<=2018,yr>=2019]):
            meta=dict(test=test,period=period)
            z=periodmask&eligible('last')
            est=estimate(z)
            prim[test,period]=dict(**meta,metric=FIELDS[ti],h=20,expected_sign=direction,
                left_arm='turn' if ti==0 else 'conflict',right_arm='matched_nonturn' if ti==0 else 'agreement',
                **est[0])
            checks=[]
            for label,key in [('C1','slow'),('C4','now')]:
                v=periodmask&eligible(key)
                common=z&v
                use=periodmask if ti==0 else common
                res=compare(estimate(use),estimate(use,key),direction)
                ctl.append(dict(**meta,control=label,method=key,common_n=common.sum(),
                    judge_same=(side[common]==judges[key][common]).mean(),alternative_all=estimate(v,key)[0]['gap'],**res))
                if label=='C1':checks.append(res['beats'])
            if ti==0:
                # The P10 control criterion includes the registered non-turn match itself.
                checks.append(est[0]['gap']>1.645*est[0]['se'])
                use=z&np.isfinite(anydir)
                result=estimate(use,alternative=anydir)
                se=result[0]['se']
                checks.append(result[0]['gap']>1.645*se)
                ctl.append(dict(**meta,control='C2',method='nonturn_daily_only',common_n=use.sum(),**result[0],
                                 primary_comparable=estimate(use)[0]['gap'],beats=checks[-1]))
                use=periodmask&risk['last']&no
                y=f['last']
            else:
                for key in ['match','daily']:
                    ctrl=opt[key][ti]
                    use=z&np.isfinite(ctrl)
                    res=compare(estimate(use),estimate(use,alternative=ctrl),direction)
                    checks.append(res['beats'])
                    ctl.append(dict(**meta,control='C2',method=key,common_n=use.sum(),**res))
                use=periodmask&no&(side!=0)&np.isfinite(levels)
                y=obs['last'][ti]
            m,nweeks,score=avg(w[use],y[use])
            ctl.append(dict(**meta,control='C3',method='weekly_only',left_n=use.sum(),left_weeks=nweeks,left=m,se=hac(score)))
            cpass[test,period]=all(checks)
            for key,sel in slices.items():
                strata.append(dict(**meta,group=key,**estimate(z&sel)[0]))
            yr_scores={}
            for y0 in np.unique(yr[z]):
                q=estimate(z&(yr==y0))[0]
                if np.isfinite(q['gap']):yr_scores[y0]=direction*q['gap']
                if period=='all':years.append(dict(test=test,year=y0,**q))
            best=sorted(yr_scores,key=yr_scores.get,reverse=True)[:2]
            drops={'drop_best_two':~np.isin(yr,best),'drop_2008_2020':~np.isin(yr,[2008,2020]),
                   **{'drop_'+k:~v for k,v in cls.items()},
                   'no_late_releases':~lagged,'verified_fx_plus_others':ny,'verified_fx_only':ny&fx,
                   'Mon_Thu':np.asarray(s.index.day_of_week<4)}
            if ti:
                drops.update(full_high_low=p.high_low.to_numpy()==1,close_fixings=p.close_only.to_numpy()==1,
                             fresh=turn!=0,no_turn=no)
                for kind,vec in price_basis.items():
                    if ti==1 and kind=='first_exclusive':continue
                    thin.append(dict(**meta,stress=kind,**estimate(z,alternative=vec[ti])[0]))
            for label,keep in drops.items():
                thin.append(dict(**meta,stress=label,omitted_years=','.join(map(str,best)) if label=='drop_best_two' else '',
                                 **estimate(z&keep)[0]))
        print('Estimated',test)
    for file,rows in [('controls_B',ctl),('thin',thin),('groups_B',strata),('years_B',years)]:save(file+'.csv',rows)
    shift_test(s,side,arm['last'],target,lift['last'],p,prim)
    old=pd.read_csv(A/'tests_A.csv').query("period=='all'")
    pv=[*old.placebo_p,*[prim[k,'all']['shift_p'] for k in TESTS]]
    q=bh(pv)
    family=[]
    for i,k in enumerate([*old.test,*TESTS]):
        if i<9:
            a=old.iloc[i]
            good=a.gross_gap>0
            stable=bool(a.positive_both)
            beat=bool(a.beats_C1_C2)
            rev=(a.grade=='D')
        else:
            row=prim[k,'all'];d=row['expected_sign']
            good=row['gap']*d>0
            early=prim[k,PERIODS[1]]['gap']*d
            later=prim[k,PERIODS[2]]['gap']*d
            stable=early>0 and later>0
            rev=(not good or (early>0 and later<=0))
            beat=cpass[k,'all']
        passes=bool(q[i]<=.1)
        count=sum([passes and good,stable,beat])
        grade='D' if rev else ['C','C','B','A'][count]
        result=dict(q12=q[i],passes_cut=passes,expected_both=stable,beats_controls=beat,grade=grade)
        if i>=9:prim[k,'all'].update(**result)
        family.append(dict(test=k,p=pv[i],**result))
    save('tests_B.csv',list(prim.values()))
    save('family.csv',family)
    # Release compact row keys and labels for independent checking. No price levels.
    records=s[['market','class','segment','basis','unit','distance','D_trend','D_mom','W_last_trend','W_last_mom',
               'W_now_trend','W_now_mom','D_proxy','turn_mom']].reset_index()
    records.insert(0,'id',days)
    records['week']=w
    records['rank21']=np.load(WORK/'rank.npy')
    records['entry_date']=records.groupby('segment').date.shift(-1)
    records['follow_end']=records.groupby('segment').date.shift(-20).where(complete)
    records['exit_date']=records.groupby('segment').date.shift(-21).where(np.isfinite(levels))
    records['p10_at_risk']=risk['last']
    records['follow']=np.where(risk['last'],f['last'],np.nan)
    records['p10_match']=np.where(risk['last'],matched['last'],np.nan)
    records['p10_event']=event['last']&np.isfinite(lift['last'])
    records['range_u']=levels
    records['weekly2']=np.where(side!=0,obs['last'][2],np.nan)
    records['full_hl']=p.high_low
    save('events_B.csv.gz',records)
    for key,idx in match.items():
        take=np.flatnonzero((idx[:,0]>=0)&((turn!=0) if key in ['last','slow','now','nonturn'] else True))
        table=pd.DataFrame(idx[take],columns=['m1','m2','m3','m4','m5'])
        table.insert(0,'id',take)
        save('matches_'+key+'.csv.gz',table)
if __name__=='__main__':main()
