"""Independent implementation of the common and target fits.

This expands every target row and optimizes the objective with SciPy. It does
not call the production IRLS, date aggregation or individual fitting kernels.
"""
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

from acquire import TABLES, END
from design import SHOW, RULES, FLAGS, LINKS
from feeds import table
from panel import make

TERMS = ("any","calendar","linked","regime","interaction")


def estimate(X,z,weights,offset,lam):
    ok = np.isfinite(z[:,0])&(weights>0)
    a,b,w,off = X[ok],z[ok],weights[ok],offset[ok]
    def objective(beta):
        eta = off[:,0]+a@beta
        value = w@(np.logaddexp(0,eta)-b[:,0]*eta)+.5*(lam*beta)@beta
        deriv = a.T@(w*(expit(eta)-b[:,0]))+lam*beta
        return value,deriv
    fit = minimize(objective,np.zeros(len(lam)),method="L-BFGS-B",jac=True,
                   options={"gtol":1e-9,"ftol":1e-15,"maxiter":250})
    assert np.max(abs(fit.jac))<2e-4,fit.message
    ridge = np.linalg.solve(a.T@(a*w[:,None])+np.diag(4*lam),
                            a.T@(w*(b[:,1]-off[:,1])))
    return np.column_stack([fit.x,ridge])


def direct(p,year,explain=None):
    if year==END.year:
        q = p.train()
        x,gap,group = q.add_query()
        truth = np.concatenate([q.y,np.full((1,len(p.names),2),np.nan)])
        date = END
    else:
        ix = (p.clock.end<pd.Timestamp(year,1,1))&(p.clock.entry.dt.year>=year-21)
        target = (p.clock.Y==1)&(p.clock.entry.dt.year==year)
        dates = np.r_[np.where(ix)[0],np.where(target)[0]]
        date = p.a.iat[dates[-1]]
        truth = p.y[dates].copy()
        truth[-1,:,:] = np.nan
        group,gap = p.group[dates],p.own[dates]
        x = p.x.reshape(-1,2,47)[dates].reshape(-1,47)
    n,m,_ = truth.shape
    use = np.isfinite(truth[:,:,0])
    wt = use/np.maximum(use.sum(axis=1)[:,None],1)
    half = use[:,0]&(use.sum(axis=1)>1)
    wt[half] = use[half]*.5/(use[half].sum(axis=1)[:,None]-1)
    wt[half,0] = .5
    assert np.allclose(wt.sum(axis=1),use.any(axis=1))
    actual = 2*np.arange(n)[:,None]+group
    design = x[actual]
    base = np.zeros_like(truth)
    delta = np.zeros_like(truth)
    blocks = [(0,1,[.25]),(1,4,[12.,8.,5.]),(4,15,[12.]*11),
              (15,23,[12.]*8),(23,47,[12.]*24)]
    labels = ["base","month","quarter","year"]+LINKS+["gap_D"]+FLAGS+[
        family+" x "+flag for family in ("month","quarter","year") for flag in FLAGS]
    out = []
    for k,(start,end,cost) in enumerate(blocks):
        before = base[-1].copy()+delta[-1]
        a = design[:,:,start:end]
        coef = estimate(a.reshape(n*m,-1),truth.reshape(n*m,2),wt.ravel(),
                        base.reshape(n*m,2),np.array(cost))
        base += a@coef
        for name in SHOW:
            j = p.names.index(name)
            features = [(labels[start+l],"common",a[-1,j,l],coef[l]) for l in range(end-start)]
            if k<2 or (k==2 and j!=0):
                local = a[:,j,:] if k<2 else gap[:,j,None]
                term = estimate(local,truth[:,j],np.ones(n),base[:,j]+delta[:,j],
                                np.full(local.shape[1],(5,15,20)[k]))
                delta[:,j] += local@term
                features.extend([(labels[start+l] if k!=2 else "gap_"+name,"own",local[-1,l],term[l])
                                 for l in range(local.shape[1])])
            z = base[-1,j]+delta[-1,j]
            if year==END.year and explain is not None:
                # Integrate the logistic slope along the straight line from
                # the preceding offset to the full rung. Exactly additive in pp.
                move = z[0]-before[j,0]
                pi,pf = expit(before[j,0]),expit(z[0])
                slope = (pf-pi)/move if abs(move)>1e-10 else pi*(1-pi)
                for key,scope,val,beta in features:
                    explain.append(dict(window=p.rule,asset=name,as_of=date,stage=TERMS[k],feature=key,
                                        scope=scope,encoded=val,logit_beta=beta[0],logit_change=val*beta[0],
                                        pp=100*slope*val*beta[0],mean_em=val*beta[1],from_p=pi,to_p=pf))
            out.append(dict(window=p.rule,asset=name,entry=date,stage=TERMS[k],
                            p=expit(z[0]),mean_em=z[1]))
    return out


def verify():
    f = pd.read_csv(TABLES/"forecast_history.csv.gz",parse_dates=["entry"])
    matrix = f[f.Y==1].set_index(["window","asset","entry"])
    records,explain = [],[]
    for w in RULES:
        p = make(w)
        for year in (2005,2015,2025,2026):
            for row in direct(p,year,explain):
                k = row["stage"]
                if year<2026:
                    a = matrix.loc[w,row["asset"],row["entry"]]
                    row.update(p_error=row["p"]-a["p_"+k],
                               em_error=row["mean_em"]-a["em_"+k])
                records.append(row)
        print("SciPy cross-check",w,flush=True)
    contribution = table("contributions",explain)
    for _,g in contribution.groupby(["asset","window","stage"]):
        assert np.isclose(g.pp.sum(),100*(g.to_p.iloc[0]-g.from_p.iloc[0]))
    t = table("model_audit",records)
    print(t[["p_error","em_error"]].abs().max())
    assert t.p_error.abs().max()<2e-6 and t.em_error.abs().max()<2e-8
    print(t[(t.asset=="D")&(t.entry==END)].to_string(index=False))


if __name__=="__main__":
    verify()
