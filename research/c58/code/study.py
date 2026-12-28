"""One test ledger across macro, controls, market windows, splits and diagnostics."""
import gzip
from collections import defaultdict
import json
from itertools import chain

import numpy as np
import pandas as pd
from scipy.stats import binom, fisher_exact
from scipy import sparse
from acquire import BASE, M, T, ROOT

NY='America/New_York'
DE='Europe/Berlin'
CUT=pd.Timestamp('2026-12-28 15:40Z')
SPLITS=('all','early','late','ex20','late_ex20','pandemic')
HORIZONS=['m5','m15','m30','m60','close','next']
EU={'es','fr','de','ea','ec','e_services'}
JOBS=['ADP','JOLTS','NFP','AHE','U3']
COMP=[x+'_'+y for x in 'MS' for y in ['prices','orders','employment']]
UNITS={'TU':('1/128',128,1),'TY':('1/64',64,1),'DX':('pt',1,.005),'ES':('pt',1,.25),
       'DXY':('pt',1,.005),'SPX':('pt',1,.25),'SPCFD':('pt',1,.25),'DollarCFD':('pt',1,.005),
       **{k:('pip',100 if k.endswith('JPY') else 10000,1)
          for k in ['EURUSD','USDJPY','EURCHF','EURJPY','EURGBP']},
       **{k:('0.01',100,1) for k in ['FGBL','FGBS','BundCFD']},
       **{k:('bp',100,None) for k in ['US2','US10','US10cash','DE2','DE10','BB2','BB10']}}
UNITS.update({'FGBLset':('0.01',100,1),'FGBSset':('0.01',100,1),'SPXd':('pt',1,None),'DXYd':('pt',1,None)})
UNITS.update(US2CFD=UNITS['TU'],US10CFD=UNITS['TY'])
USAS=['TU','TY','US2CFD','US10CFD','EURUSD','USDJPY','DX','ES','DXY','SPX','SPCFD','DollarCFD','US10cash','US2','US10','SPXd','DXYd']
EUAS=['EURUSD','EURGBP','FGBS','FGBL','BundCFD','BB2','BB10','DE2','DE10','FGBSset','FGBLset']


def save(name, d, compress=False):
    d=pd.DataFrame(d)
    dest=T/(name+'.csv')
    if compress:
        with gzip.GzipFile(filename=str(dest)+'.gz',mode='wb',mtime=0,compresslevel=6) as out:
            d.to_csv(out,index=False,float_format='%.11g')
    else:
        d.to_csv(dest,index=False,float_format='%.11g')
    return d


def read(name, cache=False):
    path=(BASE if cache else T)/name
    if not path.exists():
        path=path.with_suffix('.csv')
    if not path.exists():
        path=path.with_suffix('.csv.gz')
    return pd.read_csv(path,low_memory=False)


def utc(v):
    return pd.to_datetime(v,utc=True,format='mixed')


def prior(p):
    return (pd.PeriodIndex(p,freq='M')-1).astype(str)


def split(y):
    ok=(y>=2010)&(y<=2026)
    covid=(y==2020)|(y==2021)
    return zip(SPLITS,(ok,ok&(y<2019),ok&(y>=2019),ok&~covid,ok&(y>=2019)&~covid,covid))


def slices(d):
    for label,b in split(d.year.to_numpy()):
        yield label,d[b]


def zs(d):
    # Missing polls do not consume an observation in the trailing 60.
    a=d.dropna()
    return a.rolling(60,min_periods=12).std().reindex(d.index).ffill().shift()


def summary(v):
    v=np.asarray(v,float)
    a=v[np.isfinite(v)]
    return dict(n=len(a),pos=int((a>0).sum()),ties=int((a==0).sum()),
                mean=a.mean() if len(a) else np.nan,median=np.median(a) if len(a) else np.nan)


class Family:
    """One record per nonempty comparison. Persist contributing signs by event date."""
    def __init__(self,part):
        self.part=part
        self.log=[]
        self.inputs=[]
        self.extreme=[]

    def add(self,section,key,v,dates,tail='up',fisher=None):
        a=np.round(np.asarray(v,float),9)
        mask=np.isfinite(a)
        if not mask.any():
            return ''
        dates=np.asarray(dates)[mask].astype(str)
        a=a[mask]
        nz=a!=0
        signs=np.sign(a[nz]).astype(np.int8)
        n=len(signs)
        wins=int(np.sum(signs>0))
        num=self.part+str(len(self.log)+1)
        p=None
        if fisher is not None:
            p=fisher_exact(fisher,alternative='greater').pvalue
            tail='Fisher'
        i=np.argsort(-a if tail!='both' or wins*2>=n else a,kind='stable')
        self.log.append((num,section,'|'.join(map(str,key)),tail,len(a),wins,len(a)-n,
                         n-wins,a.mean(),dates[i[0]],dates[i[1]] if len(a)>1 else '',
                         a[i[1:]].mean() if len(a)>1 else None,
                         a[i[2:]].mean() if len(a)>2 else None,p))
        if n and tail!='Fisher':
            self.inputs.append((len(self.log)-1,dates[nz].tolist(),signs.tolist()))
        if 3<=n<=10 and (wins==n or (tail=='both' and not wins)):
            self.extreme.append([num,n,' '.join(dates[nz]),' '.join('%g'%i for i in a[nz])])
        return num

    def finish(self):
        p=BASE/('tests_'+self.part+'.json.gz')
        with gzip.open(p,'wt') as f:
            json.dump([self.log,self.inputs,self.extreme],f,allow_nan=False)


def combine():
    log,indices,thin=[],[],[]
    for part in ('macro','jobs','poll','euro','market'):
        with gzip.open(BASE/('tests_'+part+'.json.gz'),'rt') as f:
            a,b,c=json.load(f)
        indices.extend((i+len(log),dates,s) for i,dates,s in b)
        log.extend(a)
        thin.extend(c)
    cols='id section comparison tail N wins ties losses mean first second mean_drop1 mean_drop2 p'.split()
    frame=pd.DataFrame(log,columns=cols)
    assert frame.id.is_unique and not frame.duplicated(['section','comparison']).any()
    win,loss=frame.wins.to_numpy(),frame.losses.to_numpy()
    n=win+loss
    two=frame['tail'].eq('both').to_numpy()
    for k in (0,1,2):
        w=np.where(two,np.maximum(win,loss),win)
        test=binom.sf(np.maximum(w-k,0)-1,n-np.minimum(w,k),.5)*np.where(two,2,1)
        sig=np.minimum(1,test)
        if k==0:
            frame['p']=frame.p.fillna(pd.Series(sig))
        else:
            frame[f'p_drop{k}']=np.where(frame['tail']=='Fisher',np.nan,sig)
    order=np.argsort(frame.p.to_numpy())
    m=len(frame)
    q=frame.p.to_numpy()[order]*m/np.arange(1,m+1)
    frame.loc[order,'q']=np.minimum(1,np.minimum.accumulate(q[::-1])[::-1])
    frame['pass10']=frame.q<=.10
    frame['fragile_mean']=(((frame['mean']*frame.mean_drop1)<=0)|((frame['mean']*frame.mean_drop2)<=0))&(frame['mean']!=0)
    frame=frame.sort_values(['p','id'])
    save('tests',frame,True)
    save('discoveries',frame[frame.pass10])
    save('thin',pd.DataFrame(thin,columns=['id','nonzero','dates','values']).merge(frame.iloc[:,:9],on='id'),True)
    # Same date, one common multiplier. Preserve overlapping windows, signs and cells.
    # Restrict exact computation to cells whose attainable p can reach the threshold.
    best=frame.p.min()
    bsign=frame.loc[frame['tail']!='Fisher','p'].min()
    threshold=max(best,bsign)
    possible=np.exp2(-n.astype(float)+two)<=threshold*(1+1e-10)
    selected=[(i,dates,s) for i,dates,s in indices if possible[i]]
    ids=np.array([x[0] for x in selected],dtype=int)
    di={d:i for i,d in enumerate(sorted(set(chain.from_iterable(d for _,d,_ in selected))))}
    offsets=np.r_[0,np.cumsum(n[ids])]
    x=sparse.csr_matrix((np.array(list(chain.from_iterable(s for _,_,s in selected)),np.int16),
                        [di[d] for _,dates,_ in selected for d in dates],offsets),shape=(len(ids),len(di)))
    size=20000
    rng=np.random.default_rng(581228)
    limit=np.arange(n.max()+1)
    def cut(count,t):
        k=np.arange(count+1)
        prob=binom.sf(k-1,count,.5)*(2 if t else 1)
        return np.min(np.r_[2*k[prob<=threshold*(1+1e-10)]-count,count+1])
    cuts=np.array([[cut(count,t) for count in limit] for t in [False,True]])
    targets=cuts[two[ids].astype(int),n[ids]]
    count=0
    for z in range(0,size,200):
        flips=rng.integers(0,2,size=(len(di),200),dtype=np.int16)*2-1
        dots=x@flips
        dots[two[ids]]=abs(dots[two[ids]])
        count+=int(np.sum((dots>=targets[:,None]).any(axis=0)))
    save('family',[dict(tests=m,passes=int(frame.pass10.sum()),best=best,first_id=frame.id.iloc[0],
        union_upper=min(m*best,1),independent=-np.expm1(m*np.log1p(-best)),sign_min=threshold,
        draws=size,seed=581228,at_least_as_good=count,randomization=(1+count)/(size+1),
        attainable=len(selected),sign_comparisons=int((frame['tail']!='Fisher').sum()))])
    print(read('family').to_string(index=False),flush=True)


if __name__=='__main__':
    combine()
