"""Joint-tail diagnostics. Longin & Solnik (2001), equations 1–4 and appendix 2.

All Gaussian references have the paired full-history Pearson correlation. The
logistic dependence parameter is not a within-subsample Pearson coefficient.
"""
from __future__ import annotations

from functools import lru_cache
import numpy as np
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, logit, ndtr, ndtri, owens_t, chdtrc

from association import adjust,bootstrap,mc_p,moments
from panel import rng


def normal_tail(r,mass):
    """Equal-threshold truncated bivariate Gaussian moments, including FR."""
    r = np.asarray(r,dtype=float)
    u = ndtri(1-mass)
    with np.errstate(invalid="ignore",divide="ignore",over="ignore"):
        k = np.sqrt((1-r)/(1+r))
        prob = mass-2*owens_t(u,k)
        a = np.exp(-.5*u*u)/np.sqrt(2*np.pi)
        b = a*ndtr(-u*k)
        c = np.sqrt(1-r*r)*a*np.exp(-.5*(u*k)**2)/np.sqrt(2*np.pi)
        mu = (1+r)*b/prob
        var = 1+(u*(1+r*r)*b+r*c)/prob-mu**2
        cov = r+(2*r*u*b+c)/prob-mu**2
        valid = (var>1e-8)&(prob>1e-10)&(np.abs(r)<1)
        rho = np.where(valid,cov/var,np.nan)
    return rho,adjust(rho,var,1.),prob


def log_likelihood(alpha,t,z,ex,ey):
    """Censored logistic copula. Marginal density terms handled separately."""
    u,v = np.log(t),np.log(z)
    ll = alpha*np.logaddexp(u/alpha,v/alpha)
    L = np.exp(ll)
    c = 1/alpha-1
    return (-L.sum() + c*((u-ll)[ex].sum()+(v-ll)[ey].sum())
            + np.log1p(c/L[ex&ey]).sum())


@lru_cache(1)
def normal_draws():
    return rng("longin","finite").standard_normal((2,65536))


def alpha_fit(t,z,ex,ey):
    def loss(a):
        return -log_likelihood(a,t,z,ex,ey)
    result = minimize_scalar(loss,bounds=(.02,1.),method="bounded",
                             options=dict(xatol=2e-6))
    if not result.success:
        return np.nan
    return 1. if loss(1.)<=result.fun else result.x


def null_alpha(r,mass):
    x,d = normal_draws()
    y = x*r+np.sqrt(1-r*r)*d
    cut = ndtri(1-mass)
    t = -np.log(ndtr(np.maximum(x,cut)))
    z = -np.log(ndtr(np.maximum(y,cut)))
    return alpha_fit(t,z,x>cut,y>cut)


def margin(x,q):
    excess = np.maximum(0,x-np.quantile(x,q))
    flag = excess>0
    if flag.sum()<50 or len(np.unique(excess[flag]))<30:
        return None
    a = excess[flag]/excess[flag].mean()
    top = a.max()
    def fit(p,u,v):
        # Positive scale. Support is strictly positive throughout the search.
        scale = np.exp(u)
        lower = max(-.49,-.999999*scale/top)
        shape = lower+(1.5-lower)*expit(v)
        t = a/scale
        log_sf = -np.log1p(shape*t)/shape if abs(shape)>1e-7 else -t+.5*shape*t*t
        base = np.full(len(x),-np.log1p(-p),dtype=float)
        base[flag] = -np.log1p(-p*np.exp(log_sf))
        # log f(x)/F(x) where the GPD exceedance density is observed.
        density = (len(a)*(np.log(p)-u)+(1+shape)*log_sf.sum()+base[flag].sum())
        return base,density
    lower = max(-.49,-.999999/top)
    return flag,fit,[flag.mean(),0.,logit((.05-lower)/(1.5-lower))]


def longin_solnik(x,y,mass,r):
    """Constrained and unconstrained joint MLE with GPD marginal refits."""
    a,b = margin(x,1-mass),margin(y,1-mass)
    if a is None or b is None or r<=0 or r>.995:
        return {}
    ex,fx,x0 = a
    ey,fy,y0 = b
    alpha0 = null_alpha(r,mass)
    if not np.isfinite(alpha0) or alpha0<=.021 or alpha0>=.999:
        return {}
    def nll(theta):
        t,i = fx(*theta[:3])
        z,j = fy(*theta[3:6])
        alpha = theta[6] if len(theta)==7 else alpha0
        return -(log_likelihood(alpha,t,z,ex,ey)+i+j)/len(t)

    bounds = [(.005,.55),(-4.,4.),(-14.,9.)]*2
    options = dict(ftol=1e-12,gtol=1e-7,maxiter=500,maxls=60)
    constrained = minimize(nll,x0+y0,method="L-BFGS-B",bounds=bounds,options=options)
    if not constrained.success:
        return {}
    unconstrained = minimize(nll,np.r_[constrained.x,alpha0],method="L-BFGS-B",
                             bounds=bounds+[(.02,1.)],options=options)
    if not unconstrained.success or not np.isfinite(unconstrained.fun):
        return {}
    alpha = unconstrained.x[-1]
    if alpha<=.021 or unconstrained.fun>constrained.fun+1e-8:
        return {}
    lr = max(0,2*len(x)*(constrained.fun-unconstrained.fun))
    return dict(ls_rho=1-alpha**2,ls_null=1-alpha0**2,ls_lr=lr,ls_p=chdtrc(1,lr))


def tail_test(x,y,mask,block,mass,d):
    d.update(method="block",p=np.nan)
    if not np.isfinite(d["r_full"]):
        return d
    r = d["r_full"]
    g,f,p = normal_tail(r,mass)
    d.update(gauss_r=float(g),gauss_fr=float(f),gauss_n=float(p*len(x)))
    if not np.isfinite(f) or not np.isfinite(d["r"]) or d["reason"]:
        return d
    # Fixed thresholds, paired rows and label. Recompute the Gaussian
    # counterfactual at the unconditional r from each resampled history.
    _,b = bootstrap(moments(x,y),mask,block)
    _,ref,_ = normal_tail(b[:,0]-b[:,2],mass)
    z = b[:,1]-ref
    z = z[np.isfinite(z)]
    if len(z)<800:
        d["reason"]="unstable"
        return d
    diff = d["fr"]-f
    p = mc_p(z-diff,diff)
    d.update(p_gauss=p,p=p)
    if len(x)>=250 and d["n"]>=25:
        fit = longin_solnik(x,y,mass,r)
        if fit:
            d.update(fit,method="LS",p=max(p,fit["ls_p"]))
    return d
