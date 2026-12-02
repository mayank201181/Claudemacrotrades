"""Deterministic, independently valued bivariate and paired-bootstrap cases."""
import math
import numpy as np
import pytest
from scipy.special import ndtr
from hybrid import implied,evolving
from hybrid.verify_a44 import normal_joint,independent_ci,hac_neff


@pytest.mark.parametrize("a,b,pa,pb,signa,signb",[("EURUSD","USDJPY",1.0,2.0,1,1),
    ("EURUSD","USDJPY",3.,1.,-1,1),("EURUSD","GBPUSD",1.5,2.5,-1,-1),
    ("AUDUSD","USDJPY",2.,3.,1,-1),("USDCAD","USDJPY",2.,1.,1,1)])
def test_independent_logshares(a,b,pa,pb,signa,signb):
    # Fixed synthetic vol inputs, independent of trade coverage; actual cells get a separate ledger.
    va,vb,vc,days=.08,.11,.13,39
    corr,prob=normal_joint(va,vb,vc,a,b,days,signa,signb,pa,pb)
    assert prob==pytest.approx(implied.joint("up" if signa>0 else "down","up" if signb>0 else "down",
        pa,pb,va,vb,corr,days/365),abs=2e-12)
    rho,p0=normal_joint(va,vb,math.hypot(va,vb),a,b,days,signa,signb,0.,0.)
    t=math.sqrt(days/365)
    assert abs(rho)<1e-12
    assert p0==pytest.approx(ndtr(-signa*.5*va*t)*ndtr(-signb*.5*vb*t),abs=2e-12)


def test_circular_paired_difference_independent_seed():
    rng=np.random.default_rng(20261202)
    a=np.r_[np.repeat([0,1,1,0,0,1],25),rng.random(145)>.6]
    b=np.r_[np.repeat([0,1,0,1,0,0],25),rng.random(145)>.6]
    first=150;t=21
    reference=independent_ci(a,b,first,t)
    replica=evolving._block_intervals(a,b,first,t)
    assert np.allclose(reference,replica[:4],rtol=1e-12,atol=1e-12)
    assert reference==independent_ci(a,b,first,t)
    assert reference!=independent_ci(a,b,first,t,seed=20261203)
    eff=hac_neff(a[first:].astype(float),b[first:].astype(float),t)
    assert np.allclose(eff,evolving.cohort_stats(a,b,[first],t)[0,4:6],atol=1e-10)
