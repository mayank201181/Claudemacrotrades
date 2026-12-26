"""Three figures with dated inputs and the same axes on either side of the turn."""
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR",str(ROOT/".work"/"mpl"))
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

OUT = ROOT/"charts"
TAB = ROOT/"tables"
OUT.mkdir(exist_ok=True)
INK = "#112B3B"
TEXT = "#365060"
SUB = "#516978"
HAIR = "#CFD9DA"
BG = "#F8F9F6"
MINT = "#D9EEEA"
TEAL = "#00776D"
RUST = "#B84A2E"
YELLOW = "#FBEDD4"
BLUE = "#25518A"
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10.5,"text.color":INK,
                     "axes.labelcolor":TEXT,"xtick.color":SUB,"ytick.color":SUB,
                     "axes.spines.top":False,"axes.spines.right":False,"axes.spines.bottom":False,
                     "axes.spines.left":False,"axes.facecolor":BG,"figure.facecolor":BG,
                     "axes.unicode_minus":True,"xtick.major.size":0,"ytick.major.size":0})


def text(fig,x,y,s,size=11,color=INK,bold=False,**kwargs):
    return fig.text(x,y,s,ha=kwargs.pop("ha","left"),va=kwargs.pop("va","center"),fontsize=size,
                    color=color,weight="bold" if bold else "normal",**kwargs)


def rule(fig,y,x0=.043,x1=.957,color=HAIR,width=1):
    fig.add_artist(Line2D([x0,x1],[y,y],transform=fig.transFigure,color=color,lw=width))


def header(number,tag,title,byline,size=(14,9)):
    fig=plt.figure(figsize=size)
    text(fig,.044,.956,f"C18     /     {number}      {tag.upper()}",10,TEAL,True)
    text(fig,.956,.956,"USD    /    24 DEC 2026   •   NEW YORK",9.5,SUB,True,ha="right")
    rule(fig,.932,color=INK,width=1.3)
    text(fig,.043,.89,title,22,INK,True)
    text(fig,.044,.849,byline,11,TEXT)
    return fig


def finish(fig,name,note):
    rule(fig,.068)
    text(fig,.044,.041,note,9.2,SUB)
    fig.savefig(OUT/(name+".png"),dpi=150,metadata={"Software":"C18 research"})
    plt.close(fig)


def signed(v,n=2):
    return f"{v:+.{n}f}".replace("-","−")


def history():
    d=pd.read_csv(TAB/"turns.csv",parse_dates=["entry"])
    d=d[(d.asset=="D")&d.em.notna()].copy()
    d["year"]=d.entry.dt.year
    f=header("01","Observed paths","Dollar weakness clustered before 31 December",
             "Each bar is the signed change in the nine-currency dollar basket, in expected moves at entry. Left means a weaker dollar.",(14,10))
    spans=["24 Dec to 31 Dec","First post-Christmas close to 31 Dec","31 Dec to 8 Jan"]
    years=list(range(1999,2026))
    for j,w in enumerate(["W1","W1b","W2"]):
        sub=d[d.window==w].set_index("year").loc[years]
        main=sub.loc[2005:]
        x=.10+.303*j
        text(f,x,.792,w+"    /    "+spans[j],10.1,INK,True)
        text(f,x,.759,f"{(main.em<0).sum()} of {len(main)} lower",14.5,TEAL if (main.em<0).mean()>.5 else RUST,True)
        text(f,x+.267,.758,"Median "+signed(main.em.median()),9.3,TEXT,ha="right")
        ax=f.add_axes([x,.151,.267,.577])
        ax.set_xlim(-4.45,4.45)
        ax.set_ylim(26.7,-.7)
        ax.axhspan(-.7,5.5,color="#E8ECEA",lw=0)
        ax.axhspan(24.5,26.7,color=YELLOW,lw=0)
        for u in [-3,-2,-1,0,1,2,3]:
            ax.axvline(u,color=INK if u==0 else HAIR,lw=.95 if u==0 else .55,zorder=1)
        for y in [5.5,15.5]:
            ax.axhline(y,color=SUB,lw=.8,zorder=2,ls=(0,(3,3)))
        for i,v in enumerate(sub.em):
            clr=TEAL if v<0 else RUST
            ax.barh(i,v,height=.57,color=clr,zorder=3)
            ax.text(v+(-.10 if v<0 else .10),i,signed(v),color=clr,ha="right" if v<0 else "left",
                    va="center",fontsize=8.4,weight="bold" if i>=25 else "normal")
        ax.set_xticks([-3,-2,-1,0,1,2,3])
        ax.set_yticks(np.arange(27))
        ax.set_yticklabels(years if not j else [""]*27,fontsize=9)
        ax.tick_params(axis="y",pad=8)
        ax.tick_params(axis="x",labelsize=9)
    text(f,.045,.093,"Grey rows use Fed noon fixes for 1999–2004. The counts above use 2005–25 NY closes. D rose in both December windows in 2024 and 2025.",10.1,TEXT)
    finish(f,"turns","Source  /  OANDA daily, Fed H.10 and C18 calculations in turns.csv. No synthetic euro. One year is one observation. W2 is assigned to its December year.")


def validation():
    d=pd.read_csv(TAB/"walk.csv")
    d=d[(d.family=="Y")&(d.asset=="D")].set_index(["window","stage"])
    f=header("02","Walk-forward test","Only the December calendar clearly improved the score",
             "Brier gain for D at 21 year-ends, 2005–25. Positive is better. Bars span the 95% paired year-block bootstrap interval.",(14,8))
    labels=["Calendar","Linked markets","Regime","Calendar × regime","Past-only selection"]
    for j,w in enumerate(["W1b","W2"]):
        x=.045+j*.47
        title="W1b    /    First post-Christmas close to 31 Dec" if not j else "W2    /    31 Dec to 8 Jan"
        text(f,x,.775,title,12.3,INK,True)
        rule(f,.744,x,x+.43)
        ax=f.add_axes([x+.145,.245,.217,.462])
        ax.set_ylim(4.65,-.65)
        ax.set_xlim(-.048,.147)
        ax.set_xticks([0,.05,.10])
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v,_: f"{v:+.2f}" if v else "0"))
        ax.grid(axis="x",lw=.65,color=HAIR)
        ax.axvline(0,lw=1.15,color=INK)
        ax.set_yticks([])
        ax.tick_params(axis="x",labelsize=9.4,pad=6)
        for i,k in enumerate(["calendar","linked","regime","interaction","online"]):
            r=d.loc[(w,k)]
            y=.245+.462*(4.65-i)/5.3
            if i==4:
                rule(f,y+.044,x,x+.43)
            color=TEAL if r.brier_gain_l>0 else (RUST if r.brier_gain<0 else BLUE)
            text(f,x,y,labels[i],10.4,INK,i==4)
            ax.plot([r.brier_gain_l,r.brier_gain_u],[i,i],color=color,lw=2.1,solid_capstyle="round")
            ax.scatter(r.brier_gain,i,s=52,c=color,zorder=4,edgecolor=BG,lw=1)
            text(f,x+.429,y,signed(r.brier_gain,4),10.8,color,True,ha="right")
    text(f,.045,.150,"Each of the first four rows compares with the layer just above it, starting at the all-month rate.",10.7,TEXT)
    text(f,.045,.112,"Past-only selection repeats the retention decision using completed earlier folds and compares with the all-month rate.",10.7,TEXT)
    finish(f,"walk","Source  /  walk.csv and rolling_gates.csv. Refit every January. 2,000 year resamples. Earlier research had already exposed this calendar split.")


def ladder():
    t=pd.read_csv(TAB/"ladder.csv").set_index(["window","asset","stage"])
    f=header("03","State at the last close","The remaining December tilt fades at the turn",
             "Estimated chance D ends lower. The full sequence is shown before dropping layers that failed the score test. State held at 24 December.",(14,9))
    labels=["Normal","Calendar","+ Linked markets","+ Regime","+ Interaction","Retained"]
    for j,w in enumerate(["W1b","W2"]):
        x=.045+.47*j
        title="W1b    /    28 to 31 Dec 2026" if not j else "W2    /    31 Dec 2026 to 8 Jan 2027"
        h=t.loc[(w,"D","any")]
        text(f,x,.782,title,13,INK,True)
        text(f,x,.747,f"{int(h.dates):,} dates   •   {int(h.turns)} year-ends   •   1 EM = {h.scale_pct:.2f}%",10.3,SUB)
        ax=f.add_axes([x+.147,.326,.22,.371])
        ax.set_xlim(0,1)
        ax.set_ylim(5.55,-.6)
        ax.set_yticks([])
        ax.set_xticks([.1,.3,.5,.7,.9])
        ax.set_xticklabels(["10%","30%","50%","70%","90%"],fontsize=9)
        ax.grid(axis="x",color=HAIR,lw=.7)
        ax.axvline(.5,color=INK,lw=1.,ls=(0,(3,2)))
        ax.tick_params(axis="x",pad=6)
        for i,k in enumerate(["any","calendar","linked","regime","interaction","selected"]):
            r=t.loc[(w,"D",k)]
            y=.326+.371*(5.55-i)/6.15
            if i==5:
                rule(f,y+.031,x,x+.43)
            keep=i==5 or int(r["mask"])&(1<<i)
            color=TEAL if i==5 else INK if keep else SUB
            text(f,x,y,labels[i],10.9,color,i==5)
            ax.plot([r.p_l,r.p_u],[i,i],color=color,lw=2.4 if keep else 1.3,solid_capstyle="round")
            ax.scatter(r.p,i,s=76 if i==5 else 44,facecolor=color if keep else BG,edgecolor=color,lw=1.4,zorder=5)
            text(f,x+.43,y,f"{r.p:.1%}",11.5,color,True,ha="right")
        rule(f,.261,x,x+.43)
        text(f,x,.232,"Retained estimates by pair",10,SUB,True)
        for i,p in enumerate(["USDNOK","USDSGD","USDSEK"]):
            r=t.loc[(w,p,"selected")]
            text(f,x+.148*i,.191,"USD/"+p[3:],10,TEXT)
            text(f,x+.148*i,.151,f"{r.p:.1%}",15,TEAL if j==0 else INK,True)
    text(f,.045,.098,"Hollow points failed retention. Lines show 95% intervals from 2,000 year-block refits, conditional on the retained terms.",9.8,TEXT)
    finish(f,"ladder","Source  /  ladder.csv. The dashed line is a symmetric no-drift benchmark. Neither future entry state was observable on 24 December.")


if __name__=="__main__":
    for name in sys.argv[1:] or ["history","validation","ladder"]:
        {"history":history,"validation":validation,"ladder":ladder}[name]()
