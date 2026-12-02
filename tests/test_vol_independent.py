from datetime import date,timedelta
import math
import numpy as np
import pytest
from vol import verify as v
from vol.verify_dtcc import invert


def test_entry_high_low_excluded_and_touch_inclusive():
    d=[date(2020,1,1)+timedelta(days=i) for i in range(3)]
    h=v.history(d,[[100,210,1],[95,103,92],[101,106,98]],2)[0]
    assert h["range"]==14 and h["up"]==6 and h["down"]==8
    assert h["rv"]==pytest.approx(abs(100*math.log(1.01))*math.sqrt(math.pi*63))
    assert v.events([h],"inside_1_5",1,4)==[False]
    assert v.events([h],"terminal",1,4)==[False]
    assert v.events([h],"up_1",1,6)==[True]
    h=v.history(d,[[100,None,None],[99,None,None],[101,103,95]],2)[0]
    assert h["range"] is None and v.events([h],"inside_1",1,3)==[None]


def test_point_in_time_and_swap_maturity():
    d=[date(2026,1,1)+timedelta(days=i) for i in range(10)]
    h=v.history(d,[[100,101,99] for _ in d],2)
    q=[(d[2],d[0],10),(d[2],d[1],11),(d[5],d[3],17),(d[-1],d[-2],999)]
    assert v.known(q,d[1]) is None
    assert v.known(q,d[2])==(d[1],11)
    s=v.swap(h,q,d,2)
    assert s["n"]==2 and s["mean_variance_pnl"]==(11**2+17**2)/2
    assert s["last_expiry"]==str(d[7])


def test_independent_block_and_hac():
    x=[float((i*i+7*i)%31) for i in range(360)]
    lo,hi=v.paired_ci(x,93,5)
    assert (lo,hi)==v.paired_ci(x,93,5) and lo<hi
    assert v.paired_ci(x,93,5,seed=808)!=(lo,hi)
    y=[True]*8+[False]*8+[True]*8+[None]+[False]*8
    p=sum(z for z in y if z is not None)/32
    a=np.asarray([0 if z is None else z-p for z in y])
    numerator=np.convolve(a,np.ones(5),'full')
    assert v.effective(y,5)==pytest.approx(p*(1-p)*32**2*5/(numerator@numerator))


def test_black_atm_call_matches_analytic_value():
    sigma=.075
    days=31
    cost=2*math.erf(sigma*math.sqrt(days/365)/(2*math.sqrt(2)))/2
    first,delta=invert((1.,days,1,cost),1.)
    assert first==pytest.approx(sigma,abs=1e-12)
    assert delta>.5
