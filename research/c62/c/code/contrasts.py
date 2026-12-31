"""Construct independent left and right arms. No published outcomes enter."""
from stats import *
from matching import matched
class Panel:
    def __init__(self):
        x=self.x=pd.read_pickle(P/'data')
        self.info=dict(np.load(P/'p10.npz'))
        self.link={k:np.load(P/(k+'.npy')) for k in ['daily','match','nonturn']}
        self.w=x.week.values
        self.yr=x.year.values
        self.late=x.late.values
        self.cls=x['class'].to_numpy()
        self.mkt=x.market.to_numpy()
        self.classes=sorted(set(self.cls))
        self.period=[np.ones(len(x),bool),~self.late,self.late]
        self.t=x.turn_mom.values
        self.cost=x.cost.values
        self.month=x.month.values+x.segment.values*1000000
        self.safe=(~x.fx|x.verified).values
        self.timely=(~x['class'].isin(['yields','energy'])&x.market.ne('COPPER')).values
        self.strict=np.isfinite(x.move20)&(x.u>0)
        self.month_entry=x.groupby('segment').month.shift(-1).values+x.segment.values*1000000
        self.L=x.W_last_trend.values
        self.S=x.D_proxy.values
        self.N=x.W_now_trend.values
        self.daily_side=np.sign(x.close-x.groupby('segment').close.transform(lambda y:y.rolling(25).mean())).fillna(0).values
        slow=np.sign(x.close-x.groupby('segment').close.transform(lambda y:y.rolling(175).mean())).fillna(0).values
        self.both=np.where(slow==self.daily_side,slow,0)
    def design(self,p,variant='base'):
        x=self.x
        v=variant
        if p==10:
            tag=v if v in ['q2','q5','now','slow'] else 'last'
            ev,y,r=[self.info[tag+'_'+s] for s in ['event','hit','donor']]
            if v=='daily':
                ev=ev&np.isfinite(r)
                # A daily-only nonturn can already be on side. Count a new switch.
                m=x.W_last_mom_sign
                r=np.full(len(x),np.nan)
                for sign in [-1,1]:
                    step=((m==sign)&(m.shift()==-sign)).astype(float)
                    switch=step.rolling(20).max().shift(-20)
                    sel=self.t==sign
                    r[sel]=matched(switch,self.link['nonturn'])[sel]
            if v=='stay':
                m=x.W_last_mom_sign.shift(-20).values
                y=(m==self.t).astype(float)
                ix=np.load(P/'last.npy')
                r=np.where(ix[:,4]<0,np.nan,(m[ix]==self.t[:,None]).mean(1))
            return ev.astype(int),y,r,None
        tr={'slow':self.S,'now':self.N,'price_both':self.both}.get(v,self.L)
        if p<10:
            h=str([5,20,60][(p-1)%3])
            k='mom' if p<=6 else 'vote'
            if p>=4 and v not in ['slow','price_both']:
                tr=x[('W_now_' if v=='now' else 'W_last_')+k+'_sign'].values
            turn=x[(v if v in ('q2','q5') else 'turn_')+k].values
            y=x[(v if v in ['open','delay'] else 'move')+h].values
            c=self.cost*(2 if v=='double' else 1)
            if v=='daily':
                ix=self.link['daily']
                y=np.where(np.isfinite(y),matched(y,ix),np.nan)
                c=matched(c,ix)
            return turn*tr,turn*y,turn*y,c
        side=-tr*x.D_mom_sign.values
        prefix={'open':'intr','marks':'mark'}.get(v,'path')
        y=x[prefix+'_range'].values
        if p==12:
            u,d=[(x[prefix+'_'+k].values>=2*np.sqrt(20)).astype(float) for k in ['up','dn']]
            if v in ['daily','match']:
                u,d=matched(u,self.link[v]),matched(d,self.link[v])
            y=np.where(np.isfinite(y),np.where(tr>0,u,d),np.nan)
        elif v in ['daily','match']:y=np.where(np.isfinite(y),matched(y,self.link[v]),np.nan)
        return side,y,y,None
    def stat(self,p,a,ids):
        side,y,r,c=a
        l=ids if p==10 else ids[side[ids]>0]
        b=ids if p==10 else ids[side[ids]<0]
        return arms(self.w,l,b,y,r,c)
    def eligible(self,a):
        side,l,r,c=a
        return (side!=0)&np.isfinite(l+r)
    def monthly(self,ids):
        key=self.month_entry[ids]
        return ids[np.unique(key,return_index=True)[1]]
    def controls(self,p,base,alternative,ok):
        a=ok&self.eligible(base);b=ok&self.eligible(alternative)
        ix=np.flatnonzero(a&b)
        left,l=self.stat(p,base,np.flatnonzero(a) if p==10 else ix)
        right,r=self.stat(p,alternative,np.flatnonzero(b) if p==10 else ix)
        delta=left['gap']-right['gap'];se=hac(l-r)
        return dict(common=len(ix),agree=(base[0][ix]==alternative[0][ix]).mean() if len(ix) and p!=10 else np.nan,
                primary=left['gap'],alternative=right['gap'],increment=delta,se=se,lo90=delta-1.645*se,hi90=delta+1.645*se,
                lo95=delta-1.96*se,hi95=delta+1.96*se,left_net=left.get('left_net'),right_net=left.get('right_net'),
                other_left_net=right.get('left_net'),other_right_net=right.get('right_net'))
