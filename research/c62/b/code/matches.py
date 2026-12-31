from state_B import *
import subprocess, ctypes as ct

def supported(s,lead):
    seg=s.segment.to_numpy()
    era=np.asarray(s.index.year<2019)
    ans=np.zeros(len(s),bool)
    ans[:-lead]=(seg[:-lead]==seg[lead:])&(era[:-lead]==era[lead:])
    return ans

def rank21(b):
    parts=[]
    for _,d in b.groupby('segment',sort=False):
        price=d.close*(100 if d['class'].iat[0]=='yields' else 1)
        rms=np.sqrt(price.diff().pow(2).shift(1).rolling(21).mean())
        parts.append(rms.rolling(252).rank(pct=True))
    return pd.concat(parts).to_numpy()

def run():
    verify()
    subprocess.run(['g++','-fPIC','-shared','-O3','-ffp-contract=off','-std=c++17',str(OUT/'code/nearest.cpp'),'-o',str(WORK/'nearest.so')],check=True)
    nn=ct.CDLL(str(WORK/'nearest.so')).nearest
    nn.argtypes=[ct.c_int]+[ct.c_void_p]*6
    nn.restype=None
    b=states.read()
    s=pd.read_pickle(WORK/'state.pkl')
    rank=rank21(b)
    np.save(WORK/'rank.npy',rank)
    raw=s.distance.to_numpy()
    ok=np.isfinite(raw)&(s.unit.to_numpy()>0)
    no=s.turn_mom.to_numpy()==0
    tr=np.nan_to_num(s.D_trend.to_numpy()).astype(int)
    p20,p61=supported(s,20),supported(s,61)
    seg=s.segment.to_numpy()
    def generate(label,key,donor,events,rv=False):
        out=np.full((len(s),5),-1,dtype=np.int32)
        r=rank if rv else np.zeros(len(s))
        valid=ok&np.isfinite(r)
        arr=[np.ascontiguousarray(a,dtype=(np.float64 if j<2 else np.int32)) for j,a in enumerate([raw,r,key,donor&valid,events&valid])]
        nn(len(s),*(a.ctypes.data for a in arr),out.ctypes.data)
        ii=np.flatnonzero(out[:,0]>=0)
        assert (out[ii]>=0).all() and (ii[:,None]-out[ii]>=61).all()
        assert (key[out[ii]]==key[ii,None]).all() and donor[out[ii]].all()
        np.save(WORK/(label+'.npy'),out)
        print(label,len(ii))
    generate('match',seg,p61,np.ones(len(s),bool),True)
    daily=seg*3+tr
    generate('daily',daily,p61&(tr!=0),tr!=0)
    generate('nonturn',daily,p20&no&(tr!=0),~no&(tr!=0))
    for name,judge,mom in [('last',s.W_last_trend,s.W_last_mom_sign),('now',s.W_now_trend,s.W_now_mom_sign),('slow',s.D_proxy,s.W_last_mom_sign)]:
        side=np.nan_to_num(judge.to_numpy()).astype(int)
        align=(side*mom.to_numpy()>0)&(tr!=0)
        generate(name,daily*3+side,align&no&p20,align)
if __name__=='__main__':run()
