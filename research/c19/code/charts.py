"""Three self-contained SVG figures drawn from exported C19 tables."""
from html import escape
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "charts"
W = 1260
PAPER, INK, MUTE, RULE = "#ffffff", "#142e42", "#4c6171", "#d8e1e6"
BLUE, TEAL, RED, GOLD = "#27539e", "#007467", "#b34a2f", "#8a6200"
BAND, WASH, TINT = "#e2f1ed", "#f1f5f8", "#fbf0df"


def read(name):
    return pd.read_csv(ROOT/"tables"/(name+".csv"))


def fmt(v, n=2):
    return (f"{v:+.{n}f}".replace("-","−") if abs(v) >= 0.5*10**-n
            else f"{0:.{n}f}") if np.isfinite(v) else "—"


class Figure:
    def __init__(self,height,number,title,sub,desc):
        self.height = height
        self.svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" '
                    f'viewBox="0 0 {W} {height}" role="img" aria-labelledby="title desc">',
                    '<title id="title">'+escape(title)+'</title>',
                    '<desc id="desc">'+escape(desc)+'</desc>',
                    '<g font-family="Arial, Liberation Sans, sans-serif" style="font-variant-numeric:tabular-nums">']
        self.rect(0,0,W,height,PAPER)
        self.rect(44,30,28,6,TEAL)
        self.text(83,39,"US SURVEYS     /     ISM SURPRISES",16,TEAL,700)
        self.text(W-44,39,f"26 DEC 2026      /      {number:02d}",16,MUTE,700,"end")
        self.text(44,90,title,37,INK,700)
        self.text(45,125,sub,21,MUTE)

    def text(self,x,y,t,size=19,color=INK,bold=400,align="start"):
        self.svg.append(f'<text x="{x:.2f}" y="{y:.2f}" fill="{color}" font-size="{size}" '
                        f'font-weight="{bold}" text-anchor="{align}">{escape(str(t))}</text>')

    def rect(self,x,y,w,h,col):
        self.svg.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{col}"/>')

    def line(self,x,y,X,Y,col=RULE,thick=1,dash=""):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.svg.append(f'<path d="M{x:.2f} {y:.2f} L{X:.2f} {Y:.2f}" stroke="{col}" '
                        f'stroke-width="{thick}" fill="none"{d}/>')

    def dot(self,x,y,col,rad=7,open_=False):
        fill = PAPER if open_ else col
        self.svg.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{rad}" stroke="{col}" '
                        f'stroke-width="2.5" fill="{fill}"/>')

    def mark(self,x,y,col,size=7):
        points = " ".join(f"{a:.2f},{b:.2f}" for a,b in
                          [(x,y-size),(x+size,y),(x,y+size),(x-size,y)])
        self.svg.append(f'<polygon points="{points}" fill="{col}"/>')

    def path(self,x,y,col):
        coords = " ".join(f"{a:.2f},{b:.2f}" for a,b in zip(x,y))
        self.svg.append(f'<polyline fill="none" points="{coords}" stroke="{col}" '
                        f'stroke-width="3.7" stroke-linecap="round" stroke-linejoin="round"/>')

    def save(self,name,notes):
        y = self.height-26*len(notes)-13
        self.line(44,y-22,W-44,y-22)
        for j,n in enumerate(notes):
            self.text(44,y+26*j,n,17,MUTE)
        FOLDER.mkdir(exist_ok=True)
        (FOLDER/(name+".svg")).write_text("\n".join(self.svg+["</g>","</svg>",""]),encoding="utf-8")


def today():
    df = read("today").set_index(["target","vintage","model"])
    f = Figure(905,1,"Both December ISM forecasts stay inside the threshold",
               "Raw corrections to the poll in ISM points. Shading spans half the past surprise SD on either side.",
               "The first-print ridge estimates are slightly negative in both sectors. Manufacturing components "
               "point higher while services levels and components point lower. Neither pooled estimate crosses its gate.")
    x = lambda v: 290+(v+4)*109
    f.dot(53,165,TEAL,6)
    f.text(72,171,"First prints",18)
    f.dot(228,165,BLUE,6,True)
    f.text(247,171,"Revised histories",18)
    f.rect(470,155,25,18,BAND)
    f.text(506,171,"No lean",18)
    f.text(805,171,"Below poll   ←   0   →   Above poll",18,MUTE)
    for panel,(t,label) in enumerate([("M","Manufacturing"),("S","Services")]):
        y = 202+panel*309
        h = df.loc[(t,"first","ridge")]
        f.line(44,y-10,W-44,y-10,INK,1.4)
        f.text(44,y+18,label,24,INK,700)
        f.text(285,y+17,f"Poll {h.consensus:.1f}     /     threshold ±{h.threshold:.2f}",19,MUTE,700)
        f.text(1076,y+17,"FIRST",16,TEAL,700,"end")
        f.text(1214,y+17,"REVISED",16,BLUE,700,"end")
        f.rect(44,y+42,1172,42,WASH)
        f.rect(x(-h.threshold),y+42,x(h.threshold)-x(-h.threshold),210,BAND)
        for tick in range(-4,3):
            f.line(x(tick),y+42,x(tick),y+252,MUTE if not tick else RULE,1.6 if tick==0 else 1)
            f.text(x(tick),y+275,fmt(tick,0),16,MUTE,400,"middle")
        for j,(key,word) in enumerate([("ridge","Pooled ridge"),("level","Regional levels"),
                                       ("news","Regional surprises"),("change","Monthly changes"),
                                       ("components","ISM components")]):
            a,b = [df.loc[(t,v,key)].forecast for v in ("first","revised")]
            cy = y+63+42*j
            f.text(54,cy+7,word,20,INK,700 if not j else 400)
            if np.isfinite(a) and np.isfinite(b):
                f.line(x(a),cy-5,x(b),cy+5,"#8a9fae",2)
                f.dot(x(a),cy-5,TEAL,6)
                f.dot(x(b),cy+5,BLUE,5,True)
            else:
                f.text(x(-3.9),cy+6,"Insufficient poll history",17,MUTE)
            f.text(1076,cy+7,fmt(a),21,TEAL,700,"end")
            f.text(1214,cy+7,fmt(b),21,BLUE,700,"end")
    f.save("december",["The first-print ridge sets the call. Revised histories substitute district data where dated and retain first prints elsewhere.",
                       "The services surprise rule lacks 12 earlier polls for any one district. Sources include TradingView, FF and ALFRED."])


def running():
    p = read("predictions").query('stage=="final" & vintage=="first" & model=="ridge" & year<=2026')
    f = Figure(872,2,"The 2020 errors erased years of small gains",
               "Cumulative absolute error saved versus consensus, in ISM points. A rising line means the correction helped.",
               "Both gates lose ground in 2020, especially in services. By December 2026 both forecast-SD lines "
               "end just above zero. Neither improves on consensus in both halves of the sample.")
    f.line(47,164,87,164,BLUE,4)
    f.text(100,171,"Half the surprise SD   ·   primary",19,BLUE,700)
    f.line(493,164,533,164,TEAL,4)
    f.text(546,171,"Half the forecast SD   ·   alternative",19,TEAL,700)
    f.rect(1013,154,26,18,TINT)
    f.text(1051,171,"2020–21",18,GOLD,700)
    x = lambda i: 104+i*954/204
    for j,(t,label) in enumerate([("M","Manufacturing"),("S","Services")]):
        sub = p[p.target==t].sort_values("month")
        y0 = 235+j*300
        yy = lambda val: y0+104-10.4*val
        f.text(44,y0-16,label,24,INK,700)
        f.text(1208,y0-16,"NET POINTS",15,MUTE,700,"end")
        f.rect(x(120),y0,x(144)-x(120),208,TINT)
        for value in (-8,-4,0,4,8):
            f.line(x(0),yy(value),x(204),yy(value),MUTE if value==0 else RULE,1.4 if value==0 else 1)
            f.text(x(0)-15,yy(value)+6,fmt(value,0),16,MUTE,400,"end")
        f.line(x(108),y0,x(108),y0+208,MUTE,1.4,"5 5")
        f.text(x(108)-9,y0+16,"Split",15,MUTE,400,"end")
        for year in [2010,2012,2014,2016,2018,2020,2022,2024,2026]:
            pos = x((year-2010)*12)
            f.line(pos,y0+208,pos,y0+214,MUTE)
            f.text(pos,y0+235,year,16,MUTE,400,"middle")
        for field,col in (("adjustment",BLUE),("own_adjustment",TEAL)):
            gain = sub.surprise.abs()-(sub.surprise-sub[field]).abs()
            curve = np.r_[0.,gain.cumsum()]
            f.path(x(np.arange(len(curve))),yy(curve),col)
            f.dot(x(204),yy(curve[-1]),col,4.5)
            f.text(1207,yy(curve[-1])+7,fmt(curve[-1]),22,col,700,"end")
    f.save("walk_forward",["First-print ridge, refit annually. Each line includes all 204 releases in its sector, including zero adjustment on silent dates.",
                           "Dashed lines mark January 2019. End labels are cumulative totals. Divide by 204 for the average error saved per release."])


def markets():
    f = Figure(1044,3,"The one-hour move depends on which calls qualify",
               "Signed price bp from just before ISM to 60 minutes later. Positive means a move in the direction of the call.",
               "Mean signed price changes after correct or incorrect first-print ridge calls. The largest Treasury "
               "futures losses occur on incorrect manufacturing calls. Labels show all observed calls including exact prints.")
    f.dot(53,165,TEAL,6)
    f.text(69,171,"Right, mean",18)
    f.mark(248,165,RED,8)
    f.text(265,171,"Wrong, mean",18)
    f.text(476,171,"Right and wrong refer to the sign of the ISM surprise.",18,MUTE)
    x = lambda val: 262+(val+15)*17
    anchors = [878,984,1094,1212]
    for k in range(-15,16,5):
        f.text(x(k),210,fmt(k,0),16,MUTE,400,"middle")
    for j,h in enumerate(["RIGHT","WRONG","ALL","N"]):
        f.text(anchors[j],210,h,16,[TEAL,RED,INK,MUTE][j],700,"end")
    for j,(t,name,suffix,gate) in enumerate([("M","Manufacturing","","surprise SD"),
             ("S","Services","","surprise SD"),("M","Manufacturing","_forecast","forecast SD"),
             ("S","Services","_forecast","forecast SD")]):
        z = read("market_payoff"+suffix)
        z = z[(z.target==t)&(z.model=="ridge")&(z.vintage=="first")&(z.horizon=="m60")]
        z = z.set_index(["asset","group"])
        top = 224+182*j
        f.rect(44,top,1172,33,WASH)
        f.text(53,top+23,name+"   /   "+gate,19,INK,700)
        f.text(1208,top+23,"Mean price bp",16,MUTE,400,"end")
        for k in range(-15,16,5):
            f.line(x(k),top+33,x(k),top+173,MUTE if k==0 else RULE,1.6 if k==0 else 1)
        for m,(asset,title) in enumerate([("TY","10-year futures"),("TU","2-year futures"),
                                          ("DX","Dollar futures"),("SPX","S&P 500")]):
            r,w,a = [z.loc[(asset,g)] for g in ["right","wrong","lean"]]
            v,b,c = [o.aligned_mean_bp for o in [r,w,a]]
            assert max(abs(v),abs(b))<15
            y = top+51+m*34
            f.text(52,y+6,title,18)
            f.line(x(v),y-4,x(b),y+4,"#9fb1b9",2.5)
            f.dot(x(v),y-4,TEAL,5.5)
            f.mark(x(b),y+4,RED,8)
            for k,val in enumerate([fmt(v),fmt(b),fmt(c),str(int(a.n))]):
                f.text(anchors[k],y+6,val,19,[TEAL,RED,INK,MUTE][k],700 if k!=3 else 400,"end")
    f.save("one_hour",["First-print ridge, 2010–26. All includes exact prints. Price bp for futures and cash S&P 500. Treasury futures signs are reversed.",
                        "The dollar series is DX futures. See markets.md for cash DXY and yields, group counts, medians, clocks and the ordinary-release comparison."])


if __name__=="__main__":
    today()
    running()
    markets()
