"""Descriptive diagnostics for the report. Count overlapping hits explicitly.

The largest contrary change is a post-screen illustration, not a fresh test.
The stress panels include zeros to avoid selecting on a positive joint hit.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from joint_screen import scored, source
from joint_freeze import OUT, verify_v2
from joint_market import contracts
from joint_regime import leg_date_support, states
from positioning import FX
from snapshots import ROOT, STUDY
from stabilisation import disjoint


def linked(which):
    orig = source({"regime":"fx_regime_corr","tail":"tail_corr"}[which])
    data = scored(which)
    z = data.join(orig.rename_axis("rho_id"),on="rho_id",rsuffix="_rho",validate="m:1")
    z["oriented_fr_diff"] = z.dir_a*z.dir_b*z.fr_diff
    z["opposite"] = z.oriented_fr_diff*z.correl_pp < -1e-12
    z["positive"] = z.dJ>1e-12
    z["x_led"] = z.positive & (z.correl_pp>z.legs_pp)
    z["legs_only"] = z.positive & (z.correl_pp<=1e-10)
    z["usable"] = (z.neff.ge(8)&z.neff_ref.ge(8)&z.p.notna()&
                   z.correl_lo.notna()&z.joint_lo.notna())
    z["residual_J_pp"] = 100*(z.J_cond-z.placebo_J)
    z["residual_X_pp"] = 100*(z.X_cond-z.placebo_X)
    return z


def stress(z):
    # v1's quote universe and minimum number of selected returns. Include all
    # four directions with paired entry dates and control draws, even at zero J.
    s=z[z.driver.isin(FX)&z.fr.notna()&z.n.ge(np.where(z.freq=="D",100,20))&
        z.n_windows.gt(0)&z.n_full.gt(z.n_windows)]
    rows=[]
    for (reg,freq,t),g in s.groupby(["regime","freq","tenor"]):
        assert g.groupby("rho_id").size().eq(4).all()
        assert g[["dJ","placebo_X","placebo_J"]].notna().all().all()
        u=g[g.usable]
        rows.append(dict(status=STUDY,regime=reg,freq=freq,tenor=t,pairs=g.rho_id.nunique(),
                         rows=len(g), no_joint=g.j_cond.eq(0).sum(), n_windows=g.n_windows.median(),
                         j_full_pct=g.J_full.median()*100, j_cond_pct=g.J_cond.median()*100,
                         mean_dJ_pp=g.dJ.mean()*100,mean_legs_pp=g.legs_pp.mean(),
                         mean_correl_pp=g.correl_pp.mean(),mean_matched_J_gap_pp=g.residual_J_pp.mean(),
                         mean_matched_X_gap_pp=g.residual_X_pp.mean(),
                         median_dJ_pp=g.dJ.median()*100,median_legs_pp=g.legs_pp.median(),
                         median_correl_pp=g.correl_pp.median(),median_matched_J_gap_pp=g.residual_J_pp.median(),
                         median_matched_X_gap_pp=g.residual_X_pp.median(),
                         higher_J=g.positive.sum(),excess_led=g.x_led.sum(),legs_only=g.legs_only.sum(),
                         supported=len(u),opposite_signed=u.opposite.sum(), above_match=u.residual_X_pp.gt(0).sum()))
    return pd.DataFrame(rows)


def episodes(r):
    q=contracts(r.pair,r.driver,int(r.tenor))[r.dir_a,r.dir_b]
    labels=states(r.pair,r.freq)[r.regime].reindex(leg_date_support(r.pair,r.freq,r.driver))
    case=q[labels.reindex(q.index).eq(1)]
    hits=case[case.a&case.b]
    assert len(case)==r.n_windows and len(hits)==r.j_cond
    years=hits.index.year.value_counts().sort_index()
    # Maximal number of nonoverlapping hit intervals of a fixed length.
    count=len(disjoint(hits.obs_ix.to_numpy(),r.tenor))
    largest=years.idxmax() if len(hits) else None
    rest=case[case.index.year!=largest]
    return dict(nonoverlap_hits=count,hit_years=len(years),max_year=largest,
                max_year_hits=years.max() if len(hits) else 0,
                other_hits=(rest.a&rest.b).sum(),other_n=len(rest),
                hit_vintage="|".join(f"{y}={n}" for y,n in years.items()))


def disagreement(z):
    return z[(z.freq=="D")&z.usable&z.opposite&(z.n_windows>=100)&
             (z.correl_lo*z.correl_hi>0)&(z.fr_diff_lo*z.fr_diff_hi>0)]


def illustrations(z):
    # v1 desk examples plus the largest positive ΔX among post-hoc disagreements.
    high=disagreement(z).nlargest(1,"correl_pp").iloc[0]
    cases = [("AUDUSD","USDJPY",r) for r in
             ("fed_hiking","fed_cutting","fed_hold","vix_hi","vix_lo","month_last3","big_move")]
    cases += [("USDJPY","SPX","fed_hiking"),("AUDUSD","GOLD","local_stab2"),
              ("USDSGD","local_equity","dec_last14"),("USDCNH","local_equity","lev_long_exit"),
              ("EURUSD","USDKRW","vix_hi"),(high.pair,high.driver,high.regime)]
    selected = z.merge(pd.DataFrame(cases,columns=["pair","driver","regime"]).drop_duplicates(),
                       how="inner",validate="m:1")
    cols = ("status rho_id pair driver instrument regime basis freq dir_a dir_b tenor strike_a strike_b unit_b "
            "r_full r fr fr_diff oriented_fr_diff n_windows neff n_full neff_full j_cond j_full "
            "J_full J_cond dJ legs_pp correl_pp X_full X_cond placebo_J placebo_X placebo_pctl "
            "placebo_x_pctl joint_lo joint_hi correl_lo correl_hi p_j p bh10_j bh10 reason").split()
    return pd.concat([selected[cols],pd.DataFrame(episodes(r) for r in selected.itertuples())],axis=1)


def main():
    verify_v2()
    z=linked("regime")
    stats=stress(z)
    stats.to_csv(ROOT/"joint_fx_summary.csv",index=False,float_format="%.7g")
    ex=illustrations(z)
    ex.to_csv(ROOT/"joint_fx_examples.csv",index=False,float_format="%.7g")
    print("DESCRIPTIVE",len(stats),"summary rows",len(ex),"illustrations",len(disagreement(z)),"conflicts")
    print(stats[(stats.freq=="D")&stats.regime.isin(
        ["vix_hi","big_move","fed_cutting","month_last3","lev_long_exit","rv_hi","sp_dd"])].round(3).to_string(index=False))
    print(ex[(ex.tenor==63)&(ex.dir_a==1)&(ex.j_cond>0)&ex.regime.isin(
        ["fed_hiking","fed_cutting","nc_short_exit","dec_last14"])][
        "rho_id pair driver regime freq dir_a dir_b tenor strike_b n_windows neff j_cond nonoverlap_hits max_year max_year_hits hit_vintage".split()].to_string(index=False))


if __name__=="__main__":
    main()
