"""Check the entire upward ray for crossings using the frozen logistic coefficients.

x is the final percentage return. q(x) is its updated twenty-day variance.
The varying part of log odds is a*x + b*sqrt(q) + r(x)/sqrt(q), r linear.
Differentiate, multiply by q^(3/2), square to obtain a polynomial of degree
at most six. Test every real candidate including any extraneous squared roots.
This concerns the fitted equation only. Economic support ends much earlier.
"""
from model import *
from numpy.polynomial import Polynomial as Poly
def continuous(d,t):
    c=d.close.to_numpy()
    u=np.diff(c[-21:-1])/c[-21:-2]*100
    v=c[-2]
    x=Poly([0,1])
    q=((x*x+float(u@u))-(x+float(u.sum()))**2/20)/19
    assert q(q.deriv().roots()[0])>0
    spot=(1+x/100)*v
    gap=(spot/t['line']-1)*100
    lo=100*(c[-1]/v-1)
    rows=[]
    for h in H:
        model=t['models']['A_full']
        p=model['fit'][str(h)]
        beta={k:b/p['training_scale'][k] for k,b in p['coefficients'].items()}
        a=beta['gap_pct']*gap.coef[1]
        b=beta['rv20']*float(np.sqrt(252))
        r=gap*beta['gap_sd']+sum((spot/c[-j-1]-1)*100*beta[f'move{j}_sd'] for j in (5,20))
        numer=q.deriv()*q*b/2+r.deriv()*q-r*q.deriv()/2
        poly=q**3*a*a-numer**2
        roots=poly.roots()
        assert a+b*np.sqrt(q.coef[2])<0
        candidates=[lo]+[z.real for z in roots if abs(z.imag)<1e-6 and z.real>=lo]
        def g(z):return a*z+b*np.sqrt(q(z))+r(z)/np.sqrt(q(z))
        p0=t['now']['p'+str(h)]
        def prob(z):return expit(np.log(p0/(1-p0))+g(z)-g(lo))
        for trial in t['scenarios']:
            assert np.isclose(prob(100*(trial['close']/v-1)),trial['p'+str(h)],rtol=1e-9)
        peak=max(candidates,key=prob)
        assert abs(a+numer(peak)/q(peak)**1.5)<1e-7
        assert abs(spot(peak)-model['peak_by_horizon'][str(h)]['close'])<.0051
        rows.append(dict(horizon=h,peak_close=spot(peak),peak_probability=prob(peak),
              tail_logit_slope=a+b*np.sqrt(q.coef[2]),real_candidates_above_current=len(candidates)-1,
              crosses_25=prob(peak)>.25,crosses_50=prob(peak)>.50,n_hit_episodes=p['episodes'],
              interpretation='A mathematical check only. Sample support is by episode. Outside historical closes the equation extrapolates.'))
    pd.DataFrame(rows).to_csv(ROOT/'curve_bound.csv',index=False)
    return rows
if __name__=='__main__':
    print(continuous(read('daily.csv'),json.loads((ROOT/'today.json').read_text())))
