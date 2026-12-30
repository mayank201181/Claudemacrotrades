"""Three fixed, price-free exhibits. Run with Matplotlib after the CSV study."""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, StrMethodFormatter
import numpy as np
import pandas as pd

NAVY, BLUE, ORANGE, GRID, GREEN = "#122C42", "#156594", "#C04A23", "#DDE4E9", "#057168"
TEXT, GRAY = "#203C52", "#597082"
HERE = Path(__file__).resolve().parent


def setup():
    plt.rcParams.update({"font.family":"DejaVu Sans", "font.size":10.5, "axes.labelcolor":TEXT,
                         "axes.spines.top":False, "axes.spines.right":False,
                         "axes.spines.left":False,"axes.spines.bottom":False, "axes.edgecolor":GRID,
                         "xtick.color":GRAY, "ytick.color":GRAY, "text.color":TEXT,
                         "xtick.major.size":0, "ytick.major.size":0, "axes.titlelocation":"left"})


def make(number, title, heading, height=6.1, *, rows=1):
    fig, axes = plt.subplots(rows, 3 if rows==1 else 1, figsize=(13.6,height), layout=None)
    fig.subplots_adjust(left=.069, right=.97, bottom=.246 if rows==1 else .19, top=.703 if rows==1 else .77,
                        wspace=.29, hspace=.60)
    fig.text(.04,.935,f"ASIA FLOWS     /     {number:02d}     •     C31",fontsize=10,weight="bold",color=GREEN)
    fig.text(.04,.858 if rows==1 else .88,title,fontsize=21,weight="bold",color=NAVY)
    fig.text(.04,.795 if rows==1 else .83,heading,fontsize=11.2)
    for ax in axes:
        ax.set_axisbelow(True)
        ax.grid(axis="y",color=GRID,lw=.8)
        ax.axhline(0, color=GRAY, lw=1.1)
        ax.tick_params(axis="both", pad=5)
        ax.yaxis.set_major_locator(MaxNLocator(5))
        ax.margins(y=.19)
    return fig, axes


def save(fig, path, first, second):
    fig.text(.04,.090,first,fontsize=9.5,color=TEXT)
    fig.text(.04,.048,second,fontsize=9.1,color=GRAY)
    fig.savefig(path,dpi=150,facecolor="white",metadata={"Software":"C31"})
    plt.close(fig)


def korea(tests,out):
    a=tests.query("line=='kr_foreign_kospi' and window==5 and side=='sell' and screen=='p10' and family=='tail'")
    fig, axes = make(1,"Foreign selling in Korea, before and after publication",
                     "Bottom decile of five-session net buying. Medians against earlier ordinary flows with a similar KOSPI move.")
    for ax,(k,title) in zip(axes,[("KOSPI","KOSPI  ·  %"),("USDKRW","Won against USD  ·  %"),("KR10","Korea 10-year yield  ·  bp")]):
        z=a[a.market==k].set_index("h").loc[[1,5,10,20]]
        p=z.loc[5]
        x=np.arange(6)
        y=np.r_[p.before,p.during,z["median"]]
        ctrl=np.r_[p.normal_before,p.normal_during,z.normal_median]
        ax.axvspan(-.5,1.5,color="#F2F6F8",zorder=-2)
        ax.bar(x-.17,y,width=.32,color=BLUE,label="Heavy sales")
        ax.bar(x+.17,ctrl,width=.32,color="#9AB0BD",label="Ordinary")
        ax.set_title(title,fontsize=12.5,fontweight="bold",pad=12)
        ax.set_xticks(x,["Prior","Flow","+1","+5","+10","+20"],fontsize=9.2)
        ax.set_xlabel(f"Matched dates at +5     {int(p.n):,}",fontsize=9.8,labelpad=10)
        ax.set_xlim(-.55,5.6)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper right", ncol=2, frameon=False,
               bbox_to_anchor=(.978,.976),fontsize=10)
    save(fig,out/"korea.png","Prior and Flow span five reporting sessions each, on the +5 sample. Each post period starts at the first later close and has its own count.",
         "KRX and Nextrade via public archives, Yahoo, Bank of Korea ECOS   •   Cut 26 Dec 2026   •   Positive FX means won strength. Panels have different histories.")


def yen(tests,out):
    a=tests.query("line=='jp_res_bonds' and window==1 and side=='buy' and screen=='p10' and family=='tail'")
    fig,axes = make(3,"After Japanese residents bought foreign bonds",
                    "Top decile of weekly net purchases. Mean change less the mean on comparable ordinary-flow dates.")
    for ax,(k,title) in zip(axes,[("US10Y","US 10-year yield  ·  bp"),("FR10","France TEC10  ·  bp"),("USDJPY","USD/JPY  ·  %")]):
        z=a[a.market==k].set_index("h").loc[[1,5,10,20]]
        x=np.arange(4)
        for p,lab,c,mark in [("pre","Through 2018",BLUE,"o"),("late","2019–26",ORANGE,"s")]:
            y=z[p+"_excess"]*(-1 if k=="USDJPY" else 1)
            ax.plot(x,y,linewidth=2.4,marker=mark,color=c,label=lab,markersize=6)
        ax.set_xticks(x,["+1","+5","+10","+20"])
        ax.set_title(title,fontsize=12.5,fontweight="bold",pad=12)
        ax.set_xlabel(f"Matched dates at +5     {int(z.loc[5].pre_n)} early  /  {int(z.loc[5].late_n)} late",
                      fontsize=9.5,labelpad=10)
        ax.margins(x=.1)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper right",ncol=2,frameon=False,
               bbox_to_anchor=(.978,.976),fontsize=10)
    save(fig,out/"japan.png","Sessions after the first close following the release day. Matches use the US 10-year yield move. Positive USD/JPY here means a weaker yen.",
         "Japan MOF weekly securities file, Cboe, Banque de France and public FX archives   •   Cut 26 Dec 2026   •   Destination and hedge shares are unknown.")


def yearly(currency,out):
    fig,axes = make(2,"How much did the currency move per $1bn of buying?",
                    "Foreign cash equity purchases against same-day local currency returns. Each slope includes an intercept.",
                    height=8.1,rows=2)
    for ax,(key,label) in zip(axes,[("kr_foreign_kospi","KOSPI  ·  won"), ("tw_foreign","TWSE  ·  Taiwan dollar")]):
        for mode,name,color,shift in [("Fed H10","Fed noon fixing",BLUE,0),("NY17_asof","As of NY 17:00",ORANGE,.17)]:
            b=currency[(currency.line==key)&(currency.clock==mode)&currency.period.str.match(r"^\d{4}$")
                       &(currency.n>=30)].sort_values("period")
            # An omitted year must leave a break in the line.
            years=np.arange(2004,2027)
            b=b.set_index("period").reindex(years.astype(str))
            x=years+shift
            y=b.beta
            ax.errorbar(x,y,yerr=1.96*b.hac_se,marker="o",ms=4.8,color=color,elinewidth=1.2,
                        ecolor=color,linewidth=1.6,capsize=2,label=name,zorder=3)
        ax.set_title(label+"    /    % per USD bn",fontsize=12,weight="bold",pad=8)
        ax.set_xlim(2003.55,2026.75)
        ax.set_xticks(range(2004,2027,2),[str(v) for v in range(2004,2027,2)])
        ax.axvline(2018.5,color=GRAY,linestyle=":",linewidth=1.4)
    fig.legend(*axes[0].get_legend_handles_labels(),loc="upper right",ncol=2,frameon=False,
               bbox_to_anchor=(.978,.966),fontsize=10)
    save(fig,out/"currency.png","Whiskers show pointwise 95% HAC intervals. The dotted line separates the two samples. At least 30 paired dates per point. Positive means local strength.",
         "KRX, Nextrade, TWSE, Federal Reserve H.10 and Yahoo hourly observations   •   Cut 26 Dec 2026   •   Same-day association cannot identify an FX order.")


def main(out):
    setup()
    t = pd.read_csv(out/"tests.csv",low_memory=False)
    c = pd.read_csv(out/"currency.csv",dtype={"period":str})
    korea(t,out)
    yearly(c,out)
    yen(t,out)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=HERE)
    main(p.parse_args().out)
