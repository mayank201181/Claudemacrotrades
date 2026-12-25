"""D10b report figures. Plot only measurements in the output tables."""
from pathlib import Path
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

from inference import read
from inputs import G10, ASIA, CROSS, PROXY

OUT = Path(__file__).resolve().parents[1] / "charts"
INK, TEAL, GREY, RUST = "#172f49", "#007668", "#566d80", "#aa452b"
RULE, PALE = "#dae3e8", "#f3f7f8"
mpl.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
                     "axes.spines.left": False, "axes.spines.right": False, "axes.spines.top": False,
                     "axes.spines.bottom": False, "xtick.color": GREY, "ytick.color": GREY,
                     "xtick.major.size": 0, "ytick.major.size": 0, "axes.unicode_minus": True})


def text(fig, x, y, s, size=10, color=INK, weight="normal", ha="left", **kwargs):
    return fig.text(x, y, s, fontsize=size, color=color, weight=weight, ha=ha, va="center", **kwargs)


def rule(fig, y, a=.034, b=.966, color=RULE, lw=.8):
    fig.add_artist(Line2D([a, b], [y, y], transform=fig.transFigure, color=color, lw=lw, zorder=1))


def barfig(fig, x, y, w, h, color, z=-1):
    fig.add_artist(Rectangle((x, y), w, h, transform=fig.transFigure, fc=color, ec="none", zorder=z))


def signed(v):
    return (f"{v:+.1f}" if abs(v) >= .05 else "0.0").replace("-", "−")


def label(p):
    return p + ("*" if p in PROXY else "")


def finish(fig, name):
    OUT.mkdir(exist_ok=True)
    fig.savefig(OUT / f"{name}.png", dpi=155, facecolor="white", metadata={"Software": "D10b"})
    plt.close(fig)


def checks():
    z = read("ranking")
    z = z[z.region.isin(["G10", "Asia"])].reset_index(drop=True)
    fig = plt.figure(figsize=(13, 9.1))
    text(fig,.036,.954,"The smallest CNH gap is still +40 percentage points",20,weight="bold")
    text(fig,.036,.907,"23 Dec close → 8 Jan close   /   2005–25 starts   /   1 expected move on each side   /   excess gap in percentage points",
         11,GREY)
    text(fig,.036,.856,"Four checks per pair",11,weight="bold")
    text(fig,.282,.856,"Every check uses its own same-year, same-length controls. Figures in parentheses are turn counts.",10,GREY)
    cols = [(.445,"Full sample"),(.582,"2005–14"),(.710,"2015–25"),(.846,"Ex-DXY¹"),(.942,"BH q")]
    top, step = .779, .0375
    text(fig,.036,.812,"USD pair",9.6,GREY,"bold")
    text(fig,.248,.812,"Smallest gap",9.6,GREY,"bold","center")
    for x, h in cols:
        text(fig,x,.812,h,9.6,GREY,"bold","center")
    rule(fig,.796,color=GREY)
    for i, r in z.iterrows():
        y = top - i*step
        if i % 2 == 0:
            barfig(fig,.033,y-step*.49,.934,step*.98,PALE)
        c = TEAL if r.floor_pp > 0 else RUST if r.floor_pp < 0 else GREY
        text(fig,.036,y,label(r.asset),10.5,INK,"bold" if i<3 else "normal")
        p = .198
        width = r.floor_pp * .00335
        barfig(fig, min(p,p+width),y-.0075,abs(width),.015,c,0)
        text(fig,.379,y,signed(r.floor_pp),10.3,c,"bold","right")
        for (x, _), v, n in zip(cols, [r.excess_pp, r.early, r.late, r.resid_pp],
                                [r.n, r.early_n, r.late_n, r.resid_n]):
            text(fig, x+.008, y, signed(v),10.1,INK if v>=0 else RUST,"normal","right")
            text(fig, x+.013, y, f"({int(n)})",8.9,GREY)
        text(fig,.961,y,f"{r.q:.3f}",10.1,TEAL if r.BH10 else GREY,"bold" if r.BH10 else "normal","right")
    fig.add_artist(Line2D([.198,.198],[top+.017,top-step*(len(z)-.5)],transform=fig.transFigure,color=GREY,lw=.75))
    rule(fig,top-step*(len(z)-.5),color=GREY)
    text(fig,.036,.116,"Gap = USD-lower touch rate minus USD-higher rate, less the same spread on other starts. Positive favours USD lower. BH covers all 23 series.",9.3)
    text(fig,.036,.084,"¹ Closing paths after removing the prior 250-day DXY beta, scaled by residual volatility. CNH lacks a full beta in 2011. Counts vary by pair.",9.3,GREY)
    text(fig,.036,.053,"17:00 New York, weekends roll to Friday. * ECB fixes or Fed noon marks with Yahoo ranges. Other-start counts and clocks are in ranking.csv.",9.3,GREY)
    finish(fig, "checks")


def timing():
    w = read("windows")
    w = w[w["sample"] == "2005-25"].set_index(["window", "asset"])
    fig = plt.figure(figsize=(13.3, 11.25))
    text(fig,.035,.965,"All nine G10 gaps favour USD lower before year-end",20,weight="bold")
    text(fig,.035,.925,"2005–25 starts   /   1 expected move   /   each leg resets the entry, volatility and session count   /   positive favours USD or cross base lower",
         10.8,GREY)
    text(fig,.035,.886,"Excess gap (pp)",10.3,weight="bold")
    text(fig,.208,.886,"USD higher",10.0,RUST,"bold")
    text(fig,.327,.886,"USD lower",10.0,TEAL,"bold")
    text(fig,.456,.886,"For crosses, read higher and lower on the first currency. n counts turns / other starts.",9.7,GREY)
    rows, ypos, headings = [], [], []
    pos = .804
    for title, group in [("G10",G10), ("Index",["DXY"]), ("Asia",ASIA), ("Crosses",CROSS)]:
        headings.append((title, pos))
        for name in group:
            rows.append(name)
            ypos.append(pos)
            pos -= .0291
        pos -= .013
    starts = [.18,.448,.716]
    for i, (window, heading) in enumerate([("Dec23","23 Dec → 31 Dec"), ("Dec24","24 Dec → 31 Dec"),
                                            ("Jan","31 Dec → 8 Jan")]):
        x0 = starts[i]
        center = x0+.095
        text(fig,x0+.084,.843,heading,11,INK,"bold","center")
        text(fig,x0+.233,.843,"n",9,GREY,"bold","center")
        for k, (p,y) in enumerate(zip(rows,ypos)):
            if i==0:
                if k%2==0:
                    barfig(fig,.033,y-.014,.935,.028,PALE)
                text(fig,.086,y,label(p),10.1,INK,"bold" if p in {"USDCNH","USDNOK","USDSEK","DXY"} else "normal")
            r = w.loc[(window,p)]
            v = r.excess_pp
            c = TEAL if v>0 else RUST if v<0 else GREY
            width = v*.00117
            barfig(fig,min(center,center+width),y-.0063,abs(width),.0126,c,0)
            text(fig,center+width+(.004 if v>=0 else -.004),y,signed(v),8.7,c,"bold",
                 "left" if v>=0 else "right")
            text(fig,x0+.25,y,f"{int(r.scaled_n)}/{int(r.scaled_other_n)}",8.4,GREY,"normal","right")
        fig.add_artist(Line2D([center,center],[ypos[-1]-.014,.819],transform=fig.transFigure,color="#8ca1ac",lw=.7))
    for name,y in headings:
        rule(fig,y+.015)
        text(fig,.035,y,name,8.6,GREY,"bold")
    rule(fig,ypos[-1]-.016)
    text(fig,.035,.067,"Gap = lower minus higher touch rates, less the same spread on other starts with the same year and number of sessions. The columns do not add.",9.4)
    text(fig,.035,.043,"Close to close, 17:00 New York. Weekends roll to Friday. January includes the first session. * ECB or Fed noon marks with Yahoo ranges. DXY uses daily index bars.",9.2,GREY)
    finish(fig, "timing")


if __name__ == "__main__":
    checks()
    timing()
