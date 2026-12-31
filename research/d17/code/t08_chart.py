"""January outcomes after a December S&P drawdown followed by a rebound."""
import common
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

INK, BLUE, TEAL, RED, GRAY = "#162638", "#185D9E", "#087461", "#B54330", "#51657A"


def create():
    events = pd.read_csv(common.D/"cases/t08_events.csv")
    data = events.loc[(events.status=="closed") & (events.horizon=="J10")]
    rows = data.pivot(index="signal_date",columns="asset",values="result")
    tests = pd.read_csv(common.D/"cases/t08_tests.csv")
    info = tests.loc[tests.rule.eq("peak_any") & tests.horizon.eq("J10")].set_index("asset")
    panels = [
        ("SPX","S&P 500  ·  %", .139, .205, (-9.8,8), [-6,-3,0,3,6]),
        ("Low - high momentum","Low − high momentum  ·  pp", .385, .267, (-4.7,24), [0,5,10,15,20]),
        ("Calendar losers - winners","Year’s losers − winners  ·  pp", .708, .267, (-4.7,24), [0,5,10,15,20]),
    ]
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11,"text.color":INK,
                         "axes.labelcolor":INK,"xtick.color":GRAY,"ytick.color":INK})
    fig=plt.figure(figsize=(13.25,7.35),dpi=154)
    fig.text(.028,.947,"08   /   JANUARY REVERSALS     •     DECEMBER FORMATION YEARS 1950 – 2025",
             fontsize=10.3,color=BLUE,weight="bold")
    fig.text(.028,.883,"Low-momentum shares led in all 11 Januaries",fontsize=21,weight="bold")
    fig.text(.028,.837,"Final December close to the tenth January S&P session. Each header compares positive outcomes with all eligible years.",
             fontsize=11.5,color=GRAY)
    fig.text(.028,.757,"Year-end",fontsize=11,weight="bold")
    fig.text(.028,.722,"Signal close",fontsize=10,color=GRAY)
    for name,title,left,width,limits,ticks in panels:
        r=info.loc[name]
        fig.text(left,.757,title,fontsize=11,weight="bold")
        fig.text(left,.722,f"{r.hits}/{r.n} positive  vs  {r.base_hits}/{r.base_n} all" + ("  •  THIN" if r.n<10 else ""),
                 fontsize=10.3,color=BLUE,weight="bold")
        ax=fig.add_axes([left,.178,width,.52])
        ax.set(ylim=(len(rows)-.50,-.50),xlim=limits,xticks=ticks,yticks=range(len(rows)))
        ax.set_yticklabels(rows.index if name=="SPX" else [])
        ax.tick_params(axis="both",length=0,labelsize=10,pad=7)
        ax.spines[:].set_visible(False)
        ax.grid(axis="x",color="#DBE3EB",lw=.7)
        ax.set_axisbelow(True)
        ax.axvline(0,color=INK,lw=.95)
        for k,(dt,v) in enumerate(rows[name].items()):
            if dt[:4]>="2010":
                ax.axhspan(k-.5,k+.5,color="#EEF5FB",zorder=-3)
            if pd.isna(v):
                ax.text(.21,k,"No constituent history",transform=ax.get_yaxis_transform(),
                        fontsize=9.6,color=GRAY,va="center")
                continue
            color=TEAL if v>=0 else RED
            ax.barh(k,v,height=.54,color=color)
            ax.text(v+(.035 if v>=0 else -.035)*(limits[1]-limits[0]),k,f"{v+np.sign(v)*1e-9:+.1f}",
                    color=color,ha="left" if v>=0 else "right",va="center",weight="bold",
                    fontsize=9.3,bbox={"facecolor":"white","edgecolor":"none","pad":.3})
    fig.text(.028,.092,
             "S&P close falls ≥5% from a running peak including November’s final close, then ends December above the low. Blue rows mark signals since 2010.",
             fontsize=9.6,color=GRAY)
    fig.text(.028,.058,
             "Middle panel sums daily inverse French momentum (days −250 to −21). Right panel uses available S&P names ranked at year-end from 1996.",
             fontsize=9.6,color=GRAY)
    fig.text(.028,.024,
             "Yahoo Finance, April 2026 French files and historical constituent lists. Calendar sorts have survivor bias. December 2026 remains open.",
             fontsize=9.6,color=GRAY)
    fig.savefig(common.D/"charts/t08_reversal.png",facecolor="white")
    plt.close(fig)


if __name__=="__main__":
    create()
