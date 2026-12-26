"""Three figures based strictly on the locked comparisons and their saved cases."""
import argparse
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
import numpy as np
import pandas as pd

PAPER = "#FCFCF9"
INK = "#132F40"
LIGHT = "#DAE2E2"
SOFT = "#EAF1F0"
DIM = "#4C6571"
TEAL = "#00766D"
RUST = "#B04423"
GRAY = "#82969E"
FONT = "DejaVu Sans"
mpl.rcParams.update({"font.family":FONT, "text.color":INK, "axes.unicode_minus":True,
                     "text.parse_math":False, "axes.facecolor":PAPER,
                     "figure.facecolor":PAPER, "savefig.facecolor":PAPER})


def num(x, places=2, suffix=""):
    if abs(x) < 0.5 * 10**-places:
        return f"{0.:.{places}f}" + suffix
    value = Decimal(str(x)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    return f"{value:+.{places}f}".replace("-", "−") + suffix


def label(f, x, y, text, sz=12, color=INK, bold=False, ha="left", **kwargs):
    return f.text(x,y,text,ha=ha,va="center",fontsize=sz,
                  weight="bold" if bold else "normal",color=color, **kwargs)


def line(f, x1, y1, x2, y2, color=LIGHT, lw=1., order=1):
    f.add_artist(Line2D([x1,x2], [y1,y2], transform=f.transFigure,
                        lw=lw,color=color,zorder=order,solid_capstyle="round"))


def page(index, area, title, subtitle):
    f = plt.figure(figsize=(13.4,7.75), dpi=150)
    f.add_artist(Rectangle((.048, .925), .027, .011, color=TEAL, transform=f.transFigure))
    label(f,.085,.93,f"C32     /     {index:02}      {area.upper()}",10,TEAL,True)
    label(f,.953,.93,"27 DEC 2026    /    SINGAPORE",9,DIM,True,ha="right")
    label(f,.047,.848,title,23,INK,True)
    label(f,.048,.782,subtitle,12.4,DIM)
    return f


def save(f, path, note, source):
    line(f,.048,.152,.953,.152)
    label(f,.048,.108,note,10.7,INK)
    label(f,.048,.057,source,9.3,DIM)
    f.savefig(path, dpi=150, metadata={"Software":"C32 · matplotlib"})
    plt.close(f)


def dot(f, x, y, fill=TEAL, size=10, hollow=False):
    f.add_artist(Line2D([x],[y], transform=f.transFigure, marker="o", markersize=size,
                        markeredgewidth=1.8, markerfacecolor=PAPER if hollow else fill,
                        markeredgecolor=fill, color=fill, linestyle="None",zorder=4))


def scale(f, ticks, limits, left, right, low, high, places, tick_y):
    def pos(v):
        return left + (right-left)*(v-limits[0])/(limits[1]-limits[0])
    for v in ticks:
        x=pos(v)
        line(f,x,low,x,high, "#A5B6B9" if v == 0 else LIGHT, 1.2 if v == 0 else .65)
        label(f,x,tick_y,num(v,places),10,DIM,ha="center")
    return pos


def curves(t, out):
    f = page(1, "Sovereign curves", "Flat 2s10s lagged matched days in all five markets",
             "Bottom 5% of the preceding year   /   Median change over the following 20 sessions, in basis points")
    label(f,.048,.684,"MARKET",9.5,DIM,True)
    label(f,.197,.684,"DATES",9.5,DIM,True,"right")
    dot(f,.257,.684,TEAL,7)
    label(f,.27,.684,"After the low",10,TEAL,True)
    dot(f,.433,.684,GRAY,7,True)
    label(f,.447,.684,"Ordinary dates",10,DIM)
    label(f,.818,.709,"Rebound after costs vs matched dates",10,INK,True,"center")
    for x,h in zip([.721,.823,.925],["≤ 2018","2019–26","ALL"]):
        label(f,x,.662,h,9,DIM,True,"center")
    line(f,.048,.627,.953,.627)
    line(f,.644,.24,.644,.61)
    pos = scale(f,[-4,-3,-2,-1,0,1],(-4.8,1.25),.221,.614,.247,.606,0,.211)
    for i,(k,country) in enumerate([("US","United States"),("DE","Germany"),("UK","United Kingdom"),
                                    ("JP","Japan"),("AU","Australia")]):
        r=t.loc[f"curve.{k}_2s10s.1y_low.curve.20"]
        y=.569-.072*i
        label(f,.048,y,country,11.5,INK,True)
        label(f,.197,y,str(r.n),11.5,DIM,ha="right")
        a,b = pos(r["median"]),pos(r.normal)
        line(f,a,y,b,y,"#B3C6C6",2.5,2)
        dot(f,b,y,GRAY,8,True)
        dot(f,a,y,TEAL,9)
        far = 1 if a>b else -1
        label(f,a+.014*far,y,num(r["median"],1),11,TEAL,True,"left" if far==1 else "right")
        for j,(x,key) in enumerate(zip([.721,.823,.925],["pre_matched_edge","post_matched_edge","matched_edge"])):
            v = r[key]
            label(f,x,y,num(v,1),12,RUST if v<0 else TEAL,j==2,"center")
    save(f,out/"01_curves.png",
         "Positive values mean steepening. Matches use the same era, recent volatility and trend. The estimated US round trip is 1.2 bp.",
         "Sources   US Treasury, Bundesbank, BoE, Japanese cash and MoF, RBA   /   C32 tests.csv   /   No row cleared the 10% false-discovery cut.")


def oil(t, out):
    f = page(2, "Energy", "WTI weakness persisted at the front of the curve",
             "After a one-day drop of at least two normal days from backwardation   /   Median changes in USD per barrel")
    label(f,.05,.676,"WTI",10,DIM,True)
    label(f,.249,.676,"DATES",9.5,DIM,True,"right")
    for i,h in enumerate((5,20)):
        lo = .282+.36*i
        label(f,lo+.145,.676,f"{h} SESSIONS",10,INK,True,"center")
    line(f,.048,.634,.953,.634)
    for i,(key,name) in enumerate([("WTIspot","Cushing spot"), ("WTI1","Front month"),
                                   ("WTI12","Twelfth month"),("spread","Front less twelfth")]):
        y=.568-.088*i
        label(f,.05,y,name,12,INK,True)
        c=[t.loc[f"energy.WTI_1v12.collapse.{key}.{h}","n"] for h in (5,20)]
        label(f,.249,y,f"{c[0]} / {c[1]}",11,DIM,ha="right")
    for i,h in enumerate((5,20)):
        lo=.282+.36*i
        pos=scale(f,[-.8,-.4,0,.4,.8],(-1.25,1.04),lo,lo+.307,.26,.617,1,.224)
        for j,k in enumerate(["WTIspot","WTI1","WTI12","spread"]):
            r=t.loc[f"energy.WTI_1v12.collapse.{k}.{h}"]
            y=.568-.088*j
            a,b = pos(r["median"]),pos(r.normal)
            line(f,a,y,b,y,"#CDD9D9",2.7,2)
            dot(f,b,y,GRAY,8,True)
            dot(f,a,y,RUST,9)
            label(f,a-.013,y,num(r["median"]),10.4,RUST,True,"right")
    dot(f,.055,.206,RUST,7)
    label(f,.068,.206,"After drop",9.6,RUST,True)
    dot(f,.157,.206,GRAY,7,True)
    label(f,.169,.206,"Ordinary",9.6,DIM)
    save(f,out/"02_wti.png",
         "Counts are for 5 / 20 sessions. The 20-session spread fell $0.83 versus $0.09 normally. Gross medians do not add across legs.",
         "Sources   EIA and contract archives in energy_sources.md   /   C32 tests.csv   /   The $0.18 spread allowance is separate. No discovery at 10%.")


def risk(t, out):
    which="credit.MOVE-VIX.high_low.stock_risk.5"
    r=t.loc[which]
    a=pd.read_csv(out/"thin.csv")
    s=a[a.test.eq(which)].sort_values("date").reset_index(drop=True)
    assert len(s) == r.n and not s.date.duplicated().any()
    f = page(3,"Volatility","High MOVE and low VIX preceded quiet equity markets",
             "All 15 dates with MOVE in its top tenth and VIX in its bottom quarter   /   S&P 500 daily move size over the next five sessions")
    for x,head,v in [(.05,"EVENT MEDIAN",r["median"]),(.236,"ORDINARY MEDIAN",r.normal),
                     (.45,"MATCHED MEDIAN",r.matched)]:
        label(f,x,.69,head,9.2,DIM,True)
        label(f,x,.628,f"{v:.2f}%",18,TEAL if x==.05 else INK,True)
    under=int((s.y < r.normal).sum())
    label(f,.951,.664,f"{under} of {r.n} below the ordinary median",12,TEAL,True,"right")
    def pos(v):
        return .249+.32*v
    a0,b0=.102,.954
    for v in (0.,.25,.5,.75,1.):
        y=pos(v)
        label(f,.089,y,("{:.2f}".format(v).rstrip("0").rstrip(".")+"%"),9.5,DIM,ha="right")
        line(f,a0,y,b0,y,LIGHT,.85)
    split=int(r.pre_n)
    width=(b0-a0)/(r.n+1)
    for i,row in s.iterrows():
        x=a0+width*(.58+i+(i>=split)*.9)
        value=row.y
        fill = TEAL if value<r.normal else RUST
        f.add_artist(Rectangle((x-width*.29,pos(0)),width*.58,pos(value)-pos(0),
                               transform=f.transFigure,color=fill,zorder=2))
        label(f,x,.214,pd.Timestamp(row.date).strftime("%b ’%y"),8.8,DIM,ha="center")
    mid=a0 + width * (split+.54)
    line(f,mid,.20,mid,.58,LIGHT,1.4,2)
    f.add_artist(Line2D([a0,b0],[pos(r.normal)]*2,transform=f.transFigure,
                        color=INK,linewidth=1.45,linestyle=(0,(4,3)),zorder=3))
    label(f,.95,pos(r.normal)+.028,"ORDINARY",8.9,INK,True,"right")
    save(f,out/"03_volatility.png",
         "Size is 1.2533 times the mean absolute log return. Matches use MOVE trend and volatility. A low VIX alone could explain the result.",
         "Sources   Global Macro Pulse MOVE, Yahoo ^VIX and ^GSPC   /   C32 thin.csv   /   MOVE ends 13 March 2026. Raw p 0.0005, adjusted q 0.739.")


def render(out):
    t=pd.read_csv(out/"tests.csv").set_index("test")
    curves(t,out)
    oil(t,out)
    risk(t,out)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",default=Path(__file__).resolve().parent,type=Path)
    render(p.parse_args().out)
