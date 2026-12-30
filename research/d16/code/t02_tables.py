"""Direction, size, paired residuals and opposite-sign winner tables."""
import numpy as np
import pandas as pd
from t02_inputs import DETAIL

WINDOWS=['m30','m60','close','next','after30','daily0','daily1','overnight']
LABELS={
    'm30':'10:00− to 10:30 NY','m60':'10:00− to 11:00 NY',
    'close':'10:00− to C0','next':'10:00− to C1','after30':'10:30 to C0, bp of pre',
    'daily0':'D−1 close to D0 close','daily1':'D−1 close to D+1 close','overnight':'D0 close to D+1 close'
}
THRESHOLDS=dict(w5=0,w21=0,ma50=0,ma200=0,rv=1,y5=0,y21=0,pos=0,pctile=50)
CELLS=['miss_beat','beat_miss','discord']


def read():
    x=pd.read_csv(DETAIL/'t02_reactions.csv')
    x['alignment']=np.select([x.headline.mul(x.employment).gt(0),x.prices.mul(x.employment).gt(0)],
                             ['with_headline','with_prices'],'no_vote')
    q=x.headline_z.abs()-x.prices_z.abs()
    x['larger_z']=np.select([q.gt(0),q.lt(0)],['headline','prices'],'unscaled_or_equal')
    return x


def reactions(g):
    out={}
    for w in WINDOWS:
        v=g[w].dropna().values
        out[w]=dict(n=len(v),up=int((v>0).sum()),down=int((v<0).sum()),
                    median_bp=np.median(v) if len(v) else np.nan,
                    median_abs_bp=np.median(abs(v)) if len(v) else np.nan)
    return out


def residue(g):
    p=g.dropna(subset=['m30','close'])
    total=p.close.abs().sum()
    return dict(n=len(p),net_pct_left=100*(np.sign(p.close)*p.after30).sum()/total if total else np.nan,
                abs_bp_after=p.after30.abs().mean(),abs_bp_day=p.close.abs().mean(),
                continuation=int((p.after30*p.m30>0).sum()))


def winner(g):
    # Keep flat futures in the denominator. A zero surprise has no directional call.
    rows={}
    for w in WINDOWS:
        v=g[g[w].notna()]
        row=dict(n=len(v),flat=int(v[w].eq(0).sum()))
        for k in ['headline','prices','employment']:
            product=(v[w]*v[k]).dropna()
            row[k+'_n']=int((v[k].notna()&v[k].ne(0)).sum())
            row[k+'_follow']=int(product.lt(0).sum())
        rows[w]=row
    return rows


def groups(g):
    for k in CELLS:
        yield k,g[g.discord] if k=='discord' else g[g.cell.eq(k)]


def write():
    x=read()
    stats,post,leaders,state=[],[],[],[]
    def name(tag,row):
        return {tag+k:v for k,v in row.items()}
    for asset,a in x.groupby('asset',sort=False):
        bonds=asset in ['TU','TY']
        for regime,block in [('all',a), *a.groupby('regime')]:
            ordinary=block[~block.discord]
            comp=reactions(ordinary),reactions(block)
            ref=residue(ordinary),residue(block)
            if bonds:
                wins=winner(ordinary),winner(block)
            for cell,data in groups(block):
                desc=dict(asset=asset,regime=regime,cell=cell)
                same_sign=block[block.headline.mul(1 if cell=='beat_miss' else -1).gt(0)] if cell!='discord' else block
                aligned=reactions(same_sign)
                regular=reactions(same_sign[~same_sign.discord])
                for w,row in reactions(data).items():
                    if not comp[1][w]['n']:
                        continue
                    stats.append(dict(**desc,window=w,interval=LABELS[w],**row,
                                      **name('ordinary_',comp[0][w]),**name('all_',comp[1][w]),
                                      **name('same_headline_',aligned[w]),**name('same_headline_ordinary_',regular[w])))
                post.append(dict(**desc,**residue(data),**name('ordinary_',ref[0]),**name('all_',ref[1])))
                if bonds:
                    cuts=[('none','all',data)]
                    if regime=='all':
                        for k in ['larger_z','alignment','emp_side']:
                            cuts.extend((k,v,f) for v,f in data.groupby(k))
                    for split,bucket,sub in cuts:
                        for w,row in winner(sub).items():
                            leaders.append(dict(**desc,split=split,bucket=bucket,window=w,interval=LABELS[w],
                                               **row,**name('ordinary_',wins[0][w]),**name('all_',wins[1][w])))
        for k,t in THRESHOLDS.items():
            label=np.select([a[k].gt(t),a[k].lt(t),a[k].eq(t)],['above','below','equal'],'missing')
            for val,b in a.groupby(label):
                controls=reactions(b[~b.discord]),reactions(b)
                for cell,c in groups(b):
                    for w,r in reactions(c).items():
                        if not controls[1][w]['n']:
                            continue
                        state.append(dict(asset=asset,split=k,threshold=t,bucket=val,cell=cell,window=w,
                                          **r,**name('ordinary_',controls[0][w]),**name('all_',controls[1][w])))
    for key,block in [('moves',stats),('remaining',post),('bond_votes',leaders),('state',state)]:
        pd.DataFrame(block).to_csv(DETAIL/f't02_{key}.csv',index=False,float_format='%.4f')


if __name__=='__main__':
    write()
