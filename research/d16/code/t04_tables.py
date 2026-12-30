"""Joint payroll, unemployment and wage cells and the first revision to a negative month."""
from itertools import product
from math import comb
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

import common as c
from t04_prices import FIELDS, CLOSE, UNITS, OUT, D

THRESH = dict(w5=0,w21=0,ma50=0,ma200=0,rv=1,y5=0,y21=0,pos=0,pctile=50)
DIMS = ["jobs_side","jobless_side","pay_side"]
SECTIONS = ["u_against","w_against","both_against","both_support","following_negative",
            "small_dual","large_dual","u_only","pay_only","disagree"]
SPAN = {"m30":"08:30- to 09:00 NY, 30 min","m60":"08:30- to 09:30 NY, 60 min",
        "close":"08:30- NY to same {c}","next":"08:30- NY to next session {c}",
        "daily0":"prior daily mark to release-day mark","daily1":"prior daily mark to next-session mark",
        "overnight":"release-day mark to next-session mark"}


def describe(f, leg, polarity):
    x=f[leg].to_numpy()
    job=f.jobs.to_numpy()
    ok=np.isfinite(x)
    z=x[ok]
    aligned=z*np.sign(job[ok])*polarity
    aligned=aligned[job[ok]!=0]
    return dict(n=len(z),up=int((z>0).sum()),down=int((z<0).sum()),
                median=np.median(z) if z.size else None,abs_median=np.median(abs(z)) if z.size else None,
                n_nontie=len(aligned),follows_jobs=int((aligned>0).sum()),
                opposes_jobs=int((aligned<0).sum()),flat=int((aligned==0).sum()))


def panels(f):
    yield "all","all",f
    for key in SECTIONS:
        yield "direction",key,f[f[key]]
    for side in ("beat","miss","inline"):
        yield "payroll",side,f[f.jobs_side==side]
    for flag,cut in THRESH.items():
        if f[flag].notna().sum()==0:
            continue
        for code,keep in [("above",f[flag]>cut),("at_or_below",f[flag]<=cut),("unknown",f[flag].isna())]:
            s=f[keep]
            for group in ["all","disagree","both_against","small_dual"]:
                yield flag,code+" / "+group,s if group=="all" else s[s[group]]


def tail(n,k,p):
    if n==0 or p is None:
        return None
    return sum(comb(n,j)*p**j*(1-p)**(n-j) for j in range(k,n+1))


def tabulate(full):
    rows,nearest=[],[]
    target=pd.read_csv(OUT/"t04_targets.csv").set_index("asset")
    for asset,f in full.groupby("asset"):
        pol=-1 if asset in ("Gold","TU") else 1
        for restriction in ("all","disagree","both_against","small_dual","following_negative"):
            g=f if restriction=="all" else f[f[restriction]]
            g=g[g.close.notna()|g.daily0.notna()]
            near=c.nearest(g,target.loc[asset]).copy()
            near["set"]=restriction
            nearest.append(near)
            if g.m60.notna().sum()>=5:
                exact=c.nearest(g[g.m60.notna()],target.loc[asset]).copy()
                if len(exact)==5:
                    exact["set"]=restriction+" / observed 60m"
                    nearest.append(exact)
        for fed,scope in [("all",f),*f.groupby("fed")]:
            groups=[("joint"," / ".join(k),g) for k,g in scope.groupby(DIMS)]
            if fed=="all":
                groups += list(panels(scope))
            else:
                groups += [("direction",k,scope[scope[k]]) for k in SECTIONS]
                groups += [("all","all",scope)]
            for w in FIELDS:
                ordinary=describe(scope[scope.ordinary],w,pol)
                base=describe(scope,w,pol)
                same_state={}
                for kind,label,g in groups:
                    out=describe(g,w,pol)
                    n=out["n_nontie"]
                    thin=0<out["n"]<10
                    data=dict(asset=asset,unit=UNITS[asset],leg=w,window=SPAN[w].format(c=CLOSE[asset]),
                              fed=fed,split=kind,cell=label,releases=len(g),**out)
                    for tag,d in [("ordinary",ordinary),("all",base)]:
                        data.update({tag+"_"+k:v for k,v in d.items()})
                    if kind in THRESH:
                        state=(kind,label.split(" / ")[0])
                        if label.endswith(" / all"):
                            same_state[state]=(out,describe(g[g.ordinary],w,pol))
                        for tag,d in zip(("within","within_ordinary"),same_state[state]):
                            data.update({tag+"_"+k:v for k,v in d.items()})
                    data["thin"]="THIN" if thin else ""
                    if thin:
                        data["dates"]=" ".join(g.loc[g[w].notna(),"date"].dt.strftime("%F"))
                        if n and base["n_nontie"]:
                            side="follows_jobs" if out["follows_jobs"]>=out["opposes_jobs"] else "opposes_jobs"
                            data["chance_side"]=side
                            data["one_side_chance"]=tail(n,out[side],base[side]/base["n_nontie"])
                    rows.append(data)
    out=pd.DataFrame(rows)
    for label,mask in [("joint",out.split.eq("joint")),("comparison",out.split.isin(["all","direction","payroll"])),
                       ("state",out.split.isin(THRESH))]:
        out[mask].dropna(axis=1,how="all").to_csv(OUT/f"t04_{label}.csv",index=False,float_format="%.7g")
    z=pd.concat(nearest)
    z.to_csv(OUT/"t04_nearest.csv",index=False,float_format="%.7g")
    assert z.groupby(["asset","set"]).size().min()==5
    for _,g in out[(out.split=="joint")].groupby(["asset","fed","leg"]):
        assert g.n.sum()==g.all_n.iloc[0] and g.up.sum()==g.all_up.iloc[0]
    return out


def negative(f):
    keep=["date","period","prior_first_k","prior_revision_k","jobs_actual","jobs_survey","jobs","jobs_side","jobs_z"]
    after=f[f.following_negative]
    after[keep].to_csv(OUT/"t04_negative.csv",index=False,float_format="%.7g")
    def summary(g):
        return dict(n=len(g),beat=g.jobs.gt(0).sum(),miss=g.jobs.lt(0).sum(),
                    median_gap_k=g.jobs.median(),n_revision=g.prior_revision_k.count(),
                    revised_lower=g.prior_revision_k.lt(0).sum(),median_revision_k=g.prior_revision_k.median())
    rows=[]
    for k,g in [("2007-26",f),("2007-10",f[f.date.dt.year<=2010]),("2011-26",f[f.date.dt.year>=2011])]:
        eligible=g[g.prior_first_k.notna()]
        rows.append(dict(sample=k,**summary(eligible[eligible.following_negative]),
                         **{"all_"+key:v for key,v in summary(eligible).items()}))
    pd.DataFrame(rows).to_csv(OUT/"t04_revision_summary.csv",index=False)
    assert len(after)==37 and after.jobs.lt(0).sum()==21 and after.prior_revision_k.lt(0).sum()==21


def chart(frame):
    tu=frame[(frame.asset=="TU") & frame.jobs.ne(0)]
    series=[("small_dual","Both oppose, |NFP gap| < 50k","#005c67"),
            ("large_dual","Both oppose, |NFP gap| ≥ 50k","#cc6225"),
            ("ordinary","All gaps below 50k in magnitude","#566a83"),("all","All nonzero gaps","#8c949d")]
    fig,ax=plt.subplots(figsize=(10,4.7),dpi=170)
    bands=np.arange(4)*1.4
    for r,(key,label,color) in enumerate(series):
        g=tu if key=="all" else tu[tu[key]]
        x=bands+(.19*(r-1.5))
        for j,k in enumerate(["m30","m60","close","next"]):
            z=(g[k]*np.sign(g.jobs)).dropna()
            wins=(z>0).sum()
            if key=="small_dual" and j==1:
                assert (wins,len(z))==(12,13)
            ax.bar(x[j],wins/len(z),width=.169,color=color,label=label if j==0 else None,zorder=3)
            ax.text(x[j],wins/len(z)+.016,f"{wins}/{len(z)}",ha="center",fontsize=8.5,rotation=45,color="#102f43")
    ax.set_ylim(0,1.1)
    ax.set_yticks(np.arange(0,1.01,.25))
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.grid(axis="y",color="#d9e3e9")
    ax.tick_params(length=0,pad=6)
    ax.set_xticks(bands,["09:00  ·  30 min","09:30  ·  60 min","15:00  ·  same day","15:00  ·  next session"])
    ax.spines[:].set_visible(False)
    fig.text(.055,.925,"Two-year futures often ignored a small payroll surprise",weight="bold",fontsize=16,color="#102f43")
    fig.text(.055,.858,"Share moving against payrolls in yield terms, from 08:30− New York to each endpoint  ·  Jan 2007 – Dec 2026",fontsize=10)
    ax.legend(loc="upper left",bbox_to_anchor=(0,1.23),ncol=2,frameon=False,fontsize=9)
    fig.text(.055,.035,"TU price up on a beat or down on a miss. Both oppose = unemployment and earnings each contradict payrolls. Flats count in n.",fontsize=8.6)
    fig.subplots_adjust(top=.70,bottom=.17,left=.085,right=.985)
    fig.savefig(D/"charts/t04_jobs.png",facecolor="white")
    plt.close(fig)


def run():
    q=pd.read_csv(OUT/"t04_paths.csv",parse_dates=["date","pre"])
    q["small_dual"]=q.both_against & q.ordinary
    q["large_dual"]=q.both_against & ~q.ordinary
    q["u_only"]=q.u_against & ~q.w_against
    q["pay_only"]=q.w_against & ~q.u_against
    q["disagree"]=q.u_against | q.w_against
    assert len(q)==8*239
    assert (q.pre<q.date).all()
    f=q[q.asset=="TU"]
    negative(f)
    t=tabulate(q)
    chart(q)
    f.loc[f.small_dual,["date","jobs","jobless","pay","fed",*FIELDS[:4]]].to_csv(OUT/"t04_small_dual.csv",index=False)
    print(t[(t.asset=="TU")&(t.leg=="m60")&(t.fed=="all")&(t.split=="direction")][
        ["cell","n","follows_jobs","opposes_jobs","abs_median","ordinary_n_nontie","ordinary_opposes_jobs","all_n_nontie","all_opposes_jobs"]])
    print("One-sided independent chance reference",tail(13,12,41/112))


if __name__=="__main__":
    run()
