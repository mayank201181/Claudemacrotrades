import math
import numpy as np
from hybrid import corr_shift


def test_window_corr_matches_numpy():
    rng=np.random.default_rng(1);x=rng.normal(size=300);y=.5*x+rng.normal(size=300)
    prefix=np.vstack((np.zeros(5),np.column_stack((x,y,x*x,y*y,x*y)).cumsum(axis=0)))
    r,n=corr_shift._window_corr(prefix,280,300)
    assert n==20 and abs(r-np.corrcoef(x[280:],y[280:])[0,1])<1e-9
    r,n=corr_shift._window_corr(prefix,30,280)
    assert n==250 and abs(r-np.corrcoef(x[30:280],y[30:280])[0,1])<1e-9


def test_p_value():
    assert abs(corr_shift._p_two_sided(1.959964)-.05)<1e-4
