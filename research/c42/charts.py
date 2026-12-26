"""Render three fixed comparisons from the published tables alone."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

from name_day import NAMES

ROOT = Path(__file__).resolve().parent
INK, GREY, RULE, STAT, PALE, GRID = "#132C3E", "#496175", "#007568", "#B24D21", "#F8F7F2", "#D6DEDF"
COLORS = LinearSegmentedColormap.from_list("edge",["#A23D20","#F6D5C2","#FBF9F3","#B5E2D9","#006B61"])
NICE = ["Growth", "Inflation", "Central bank", "Term premium", "Risk aversion",
        "Dollar funding", "Energy supply", "China", "AI and chips"]
PERIOD = {"early":"2000–18", "late":"2019–26"}
plt.rcParams.update({"font.family":"DejaVu Sans","text.color":INK,"axes.labelcolor":INK,
                     "axes.facecolor":PALE,"figure.facecolor":PALE,"axes.spines.top":False,
                     "axes.spines.right":False,"axes.spines.left":False,"axes.spines.bottom":False,
                     "xtick.color":GREY, "ytick.color":GREY,"xtick.major.size":0,"ytick.major.size":0})


def begin(number, title, subtitle, height):
    f = plt.figure(figsize=(13,height))
    f.text(.045,.955,"MOVERS    /    C42     •     "+number,fontsize=10,color=RULE,weight="bold")
    f.text(.955,.955,"THROUGH  24 DEC 2026",fontsize=10,ha="right",color=GREY)
    f.text(.045,.890,title,fontsize=23,weight="bold")
    f.text(.045,.845,subtitle,fontsize=12,color=GREY)
    return f


def end(fig, filename, lines):
    fig.add_artist(Line2D([.045,.955],[.103,.103],color=GRID,transform=fig.transFigure))
    for y, text in zip([.064,.032],lines):
        fig.text(.045,y,text,fontsize=10,color=GREY)
    fig.savefig(ROOT/filename,dpi=150)
    plt.close(fig)


def calendar():
    a = pd.read_csv(ROOT/"agreement.csv").set_index(["period","method","family"])
    f = begin("01   /   IDENTIFICATION","Prices missed most dated events",
              "Share of dated events given the corresponding name. Each date gets one vote within a row.",8.8)
    for x,c,t in ((.045,RULE,"●   Sign rules"),(.218,STAT,"◆   Pre-2019 clusters"),
                  (.45,GREY,"│   Random rule label")):
        f.text(x,.785,t,fontsize=11,color=c,weight="bold")
    for ix,(p,dt) in enumerate(PERIOD.items()):
        ax = f.add_axes([.18+.418*ix,.188,.318,.51])
        ax.set_ylim(8.6,-.6)
        ax.set_xlim(0,45)
        ax.set_xticks(range(0,41,10),[str(i)+"%" for i in range(0,41,10)])
        ax.grid(axis="x",color=GRID,zorder=-1)
        ax.set_yticks(range(9), NICE if ix==0 else [""]*9, fontsize=11)
        ax.tick_params(axis="y",pad=12)
        ax.text(0,1.067,dt,transform=ax.transAxes,weight="bold",fontsize=14)
        ax.text(1.1,1.067,"Days",transform=ax.transAxes,ha="right",color=GREY,fontsize=10)
        for i,k in enumerate(NAMES):
            r,s = a.loc[p,"rule",k],a.loc[p,"cluster",k]
            ax.text(49.5,i,str(int(r.dates)),ha="right",va="center",color=GREY)
            if r.dates==0:
                ax.text(4,i,"No events",color=GREY,va="center")
                continue
            ax.plot([100*r.random_share,100*r.agreement],[i,i],lw=3,color=GRID)
            ax.scatter(100*r.random_share,i,marker="|",s=280,color=GREY,zorder=4)
            ax.scatter(100*r.agreement,i-.14,s=58,color=RULE,zorder=5,clip_on=False)
            ax.scatter(100*s.agreement,i+.14,marker="D",s=29,color=STAT,zorder=4,clip_on=False)
            ax.text(100*max(r.agreement,s.agreement,r.random_share)+3,i,f"{r.agreement:.0%}",
                    va="center",color=RULE,fontsize=10,weight="bold")
    end(f,"01_calendar.png",["Random uses the period’s label frequencies, including unnamed days. Percentages beside dots show the sign rules.",
        "C33 surprises, C24 release dates, French budget votes and Fed records. A matching date cannot establish the cause."])


def follow(t):
    columns = [("leader",1),("leader",5),("leader",20),("Asian_FX",5),("KOSPI",5),
               ("TAIEX",5),("COPPER",5),("DE10Y",5),("GB10Y",5)]
    f = begin("02   /   FOLLOW-THROUGH","The leader’s advantage often changed sign",
              "Net gap to earlier days of another kind with the same leader move, in normal days of the receiving market.",11)
    for ix,(p,dt) in enumerate(PERIOD.items()):
        ax = f.add_axes([.186,.487-.353*ix,.765,.274])
        ax.set_xlim(-.5,8.5)
        ax.set_ylim(8.5,-.5)
        ax.set_yticks(range(9),NICE,fontsize=11)
        ax.tick_params(axis="y",pad=10)
        ax.set_xticks(range(9),["Lead 1","Lead 5","Lead 20","Asia FX","KOSPI","TAIEX","Copper","DE 10y","UK 10y"])
        ax.xaxis.tick_top()
        ax.text(-.183,1.035,dt,fontsize=12,weight="bold",transform=ax.transAxes)
        for i,k in enumerate(NAMES):
            for j,(ticker,h) in enumerate(columns):
                row = t.loc[f"3/{k}/{ticker}/{h}"]
                n,g = row[p+"_n"],row[p+"_edge"]
                color = COLORS(np.clip(.5+g,0,1)) if n>=10 else "#E7E9E6"
                ax.add_patch(plt.Rectangle((j-.49,i-.48),.98,.96,facecolor=color))
                value = (f"{g:+.2f}" if abs(g) >= .005 else "0.00") if n>=10 else (f"n={n}" if n else "–")
                ax.text(j,i,value,ha="center",va="center",fontsize=10,
                        color="white" if n>=10 and abs(g)>.41 else INK if n>=10 else GREY)
        ax.axvline(2.5,lw=3,color=PALE)
    end(f,"02_follow.png",["Green favours continuation or catch-up. Rust favours the matched days. The scale saturates at ±0.50. Grey means fewer than ten dates.",
        "Leader horizons are 1, 5 and 20 sessions. All other columns show 5. The gap is descriptive. See tests.csv for the joint correction."])


def reversal(t):
    f = begin("03   /   REVERSALS","Unnamed jumps reversed more often only after 2018",
              "An initial move of at least two normal days. Each comparison keeps the same market, sign and similar size.",8.6)
    for x,c,tit in ((.045,RULE,"●   Unnamed"),(.22,STAT,"◆   Matched named days")):
        f.text(x,.78,tit,color=c,fontsize=11,weight="bold")
    for ix,(unit,title) in enumerate([("reversal","Reversal frequency"),("net_fade","Mean reversal after costs")]):
        ax = f.add_axes([.155+ix*.445,.205,.325,.464])
        ax.set_ylim(6.6,-.6)
        ax.text(0,1.10,title,fontsize=13,weight="bold",transform=ax.transAxes)
        numbers = []
        for k,p in enumerate(PERIOD):
            for j,h in enumerate((1,5,20)):
                r = t.loc[f"6/pooled/{unit}/{h}"]
                y = k*4+j
                a,b = r[p+"_value"],r[p+"_match"]
                numbers.extend([a,b])
                ax.plot([a,b],[y,y],lw=3,color=GRID)
                ax.scatter(a,y,color=RULE,s=76,zorder=4)
                ax.scatter(b,y,color=STAT,s=46,marker="D",zorder=3)
                txt = f"{100*(a-b):+.1f} pp" if not ix else f"{a-b:+.3f}"
                ax.text(1.04,y,txt,va="center",color=INK,fontsize=10,transform=ax.get_yaxis_transform())
            if ix==0:
                ax.text(-.34,k*4+1,PERIOD[p],weight="bold",va="center",fontsize=11,transform=ax.get_yaxis_transform())
        center = 0 if ix else .5
        extent = max(.05,1.22*np.nanmax(np.abs(np.array(numbers)-center)))
        ax.set_xlim(center-extent,center+extent)
        ax.axvline(center,lw=1,color=GREY,ls="--",zorder=0)
        ax.axhline(3,lw=1,color=GRID)
        ax.set_yticks([0,1,2,4,5,6],["1d","5d","20d"]*2)
        ax.grid(axis="x",color=GRID)
        ax.set_axisbelow(True)
        ax.tick_params(axis="y",pad=9)
        if ix==0:
            ax.xaxis.set_major_formatter(lambda v,_:f"{v:.0%}")
        ax.set_xlabel("Share moving back" if ix==0 else "Starting normal days",labelpad=9)
        ax.text(1.04,1.10,"Gap",color=GREY,fontsize=10,transform=ax.transAxes)
    end(f,"03_reversal.png",["Gaps subtract the matched named day. Dates carry equal weight. The left panel counts any move back, including a partial reversal.",
        "The right panel deducts one round trip on each side. Local close paths can contain moves before the evening label was known."])


if __name__=="__main__":
    tests = pd.read_csv(ROOT/"tests.csv").set_index("test")
    calendar()
    follow(tests)
    reversal(tests)
