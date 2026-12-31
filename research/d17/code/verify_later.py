"""Independent D17 headline reconciliations on exported ledgers. --raw also reprices US paths."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import fisher_exact, hypergeom

C = Path(__file__).resolve().parents[1] / 'cases'


def read(name):
    return pd.read_csv(C / f'{name}.csv')


def chance_and_timing():
    a = read('t04_cases')
    a = a[(a.profile == 'D16_clock') & (a.tenor == 10) & a.bp5.notna()]
    assert len(a) == 310 and a.jan.sum() == 26
    assert np.allclose(a.bp1+a.S1_S5_bp, a.bp5, atol=1e-5)
    q = a[a.d16_gate]
    assert len(q) == 125 and q.bp5.gt(0).sum() == 56
    for jan,n,wider,narrower,early,late in [(True,11,1,8,2.07,-.96), (False,114,55,54,-.81,-.95)]:
        part = q[q.jan == jan]
        assert (len(part),sum(part.bp5>0),sum(part.bp5<0)) == (n,wider,narrower)
        assert round(-part.bp5.mean()-.50,2) == early
        assert round(-(part.bp5-part.bp1).mean()-.50,2) == late
    p = hypergeom.sf(7,125,62,11)
    assert round(p,3)==.098 and round(hypergeom.cdf(1,125,56,11),4)==.0113
    print('4 | D16 reconstruction, exclusive controls, exact tails and delayed entry verified')


def volatility(raw):
    s = read('t05_summary')
    m = s[(s.base=='post_low') & (s.era=='all') & (s.h=='21')].set_index('rule')
    w = read('t05_windows')
    w = w[(w.h=='21') & (w.status=='complete')]
    assert np.allclose(w.spx_pct,100*(w.spx_end_px/w.spx_entry_px-1),atol=1e-6)
    assert np.allclose(w.rv_minus_vix,w.rv-w.vix_start,atol=1e-6)
    if raw:
        from common import daily
        cash = daily('^GSPC')
        v = daily('^VIX').close.reindex(cash.index)
        cand = read('t05_candidates').set_index('date')
        cand.index = pd.to_datetime(cand.index)
    for rule,n,k,base,up,volup in [('lt17',3,1,529,329,151), ('ltmed',4,3,488,305,140)]:
        d = w[w[rule+'_primary']]
        ref = m.loc[rule]
        assert (len(d),(d.spx_pct>0).sum(),ref.base_n,ref.base_spx_up,ref.base_vix_up)==(n,k,base,up,volup)
        assert np.isclose(d.rv_minus_vix.median(),ref.rv_minus_vix_median)
        if raw:
            dates = cand[cand.eligible].index
            med = v.rolling(252).median()
            result = []
            for t in dates:
                if pd.isna(v[t]) or (rule=='ltmed' and pd.isna(med[t])):
                    continue
                i = cash.index.get_loc(t)
                window = cash.iloc[i:i+22]
                vols = v.iloc[i:i+22]
                if len(window)!=22 or window.close.isna().any() or vols.isna().any():
                    continue
                r = 100*(window.close.iloc[-1]/window.open.iloc[1]-1)
                vol = np.sqrt(252*np.mean(np.diff(np.log(window.close))**2))*100
                result.append((t.strftime('%Y-%m-%d'),r,vol-v[t],vols.iloc[-1]-vols.iloc[0]))
            f = pd.DataFrame(result,columns=['date','ret','gap','vol_change']).set_index('date')
            assert len(f)==base and (f.ret>0).sum()==up and (f.vol_change>0).sum()==volup
            assert np.isclose(f.gap.median(),ref.base_rv_minus_vix_median)
            assert np.allclose(f.loc[d.date,'ret'],d.spx_pct,atol=1e-6)
            assert np.allclose(f.loc[d.date,'gap'],d.rv_minus_vix,atol=1e-6)
    print('5 | First-cut SPX direction and realised less VIX verified', 'including controls repriced' if raw else '')


def europe():
    e = read('t06_episodes')
    x = e[e.complete]
    assert np.allclose((1+x.eu_eur/100)*(1+x.fx/100),1+x.eu_usd/100)
    assert np.allclose((1+x.sp_eur/100)*(1+x.fx/100),1+x.sp_usd/100)
    assert ((x.fx>x.eu_eur)==x.converged).all()
    for k in ['fx','eu_eur','eu_usd','sp_usd','sp_eur']:
        g = x[x[k+'_a'].notna()]
        assert len(g)>0 and np.allclose((1+g[k+'_a']/100)*(1+g[k+'_b']/100),1+g[k]/100)
    view = x[x.rule=='52w'].pivot(index='signal',columns='h',values='converged')
    assert view.count().tolist()==[18,16,15] and view.sum().tolist()==[12,5,3]
    assert view.dropna().sum().tolist()==[10,4,3]
    ref = read('t06_fixed_sample').query("rule=='52w' and subset=='same_complete' and clock=='SP'").sort_values('h')
    assert ref.base_n.eq(5171).all() and ref.base_converged_k.tolist()==[2382,2272,2077]
    print('6 | Portfolio FX identities, calendar compounding and common 15 cases verified')


def metals():
    e = read('t07_events')
    m = e[(e.panel=='serial') & (e.k==12) & e.late & e['first']]
    assert m.path_id.is_unique
    assert (pd.to_datetime(m.pmi_at,utc=True).dropna() <= pd.to_datetime(m.utc,utc=True)[m.pmi_at.notna()]).all()
    p = read('t07_paths')
    d = p[p.status=='complete']
    g = d[d.year_first_pct.notna() & d.year_last_pct.notna()]
    assert len(g)>0 and np.allclose((1+g.year_first_pct/100)*(1+g.year_last_pct/100),1+g.ret_pct/100,atol=2e-7)
    z = m.merge(d,on='path_id',validate='one_to_many')
    for h,k,c,n in [('5',5,38,79),('21',5,31,77),('42',3,31,75),('LNY',5,33,63)]:
        x = z[(z.asset=='own') & (z.h==h)]
        assert (x.dec.sum(),sum(x.dec & (x.ret_pct>0)),sum(~x.dec & (x.ret_pct>0)),sum(~x.dec))==(6,k,c,n)
    y = z[(z.asset=='AUDUSD') & (z.h=='21')]
    assert y.dec.sum()==6 and (y.loc[y.dec,'year_first_pct']>0).all()
    assert ((~y.dec).sum(),sum(y.loc[~y.dec,'month_first_pct']>0))==(76,37)
    print('7 | PMI order, six metal episodes, controls, AUD month ends and year splits verified')


def january(raw):
    years = read('t08_calendar')
    a = years[years.status=='closed']
    assert len(a)==76 and a.peak_any.sum()==11 and years.iloc[-1].status=='pending'
    assert a.peak_any.equals((a.drawdown_pct<=-5)&(a.bounce_pct>0))
    s = read('t08_paths')
    q = s[(s.horizon=='J10') & (s.status=='closed') & s.result.notna()]
    for label,k,n,c,N in [('SPX',7,11,48,76),('Low - high momentum',11,11,51,76),
                          ('Calendar losers - winners',5,6,14,30),('SMB',9,11,54,76)]:
        d = q[q.asset==label]
        assert (sum(d.peak_any & (d.result>0)),sum(d.peak_any),sum(d.result>0),len(d))==(k,n,c,N)
    exact = fisher_exact([[11,0],[40,25]]).pvalue
    assert round(exact,4)==.0127 and exact*180>1
    if raw:
        from common import daily
        close = daily('^GSPC').close
        outcomes = q[q.asset=='SPX'].set_index('year')
        for r in years.itertuples():
            x = close.loc[r.nov:r.as_of].to_numpy()
            assert np.isclose(min(100*(x[j]/x[:j+1].max()-1) for j in range(1,len(x))),r.drawdown_pct)
            if r.status=='closed':
                exit_px = close.loc[str(r.year+1)+'-01'].iloc[9]
                assert np.isclose(outcomes.at[r.year,'result'],100*(exit_px/x[-1]-1))
    print('8 | Drawdowns, 10-session counts, inclusive controls and exact momentum result verified')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--raw',action='store_true')
    opt = parser.parse_args()
    chance_and_timing()
    volatility(opt.raw)
    europe()
    metals()
    january(opt.raw)
