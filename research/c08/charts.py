"""Small deterministic PNGs from derived statistics only, plus a coverage index."""
from __future__ import annotations

import argparse
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image,ImageDraw,ImageFont,ImageColor

from panel import EXPOSED,activity_sign,lead_frame,phase,read_all,rng
from positioning import FX
from snapshots import ROOT,STUDY
from tails import FAMILIES,lead_path,sources
from turning import sample_index

HERE = ROOT/"charts"
FAMILY = dict(policy="Policy turns",equity15="Equity drawdowns · 15%",equity10="Equity drawdowns · 10%",
              fx="FX extremes",macro="Activity cycle")
INK="#132d3e"
DIM="#476275"
GRID="#dbE3e7"
DOWN="#b64b24"
UP="#007468"
PALE="#bfcdd5"
FONT = Path("/usr/share/fonts/truetype/liberation")


@lru_cache(None)
def font(px,bold):
    file="LiberationSans-"+("Bold" if bold else "Regular")+".ttf"
    return ImageFont.truetype(str(FONT/file) if (FONT/file).exists() else "DejaVuSans.ttf",px)


class Canvas:
    def __init__(self,w,h,scale=2):
        self.w,self.h,self.k=w,h,scale
        self.img=Image.new("RGB",(w*scale,h*scale),"white")
        self.pen=ImageDraw.Draw(self.img)

    def line(self,pts,fill,width=1):
        self.pen.line([(round(x*self.k),round(y*self.k)) for x,y in pts],
                      fill=fill,width=max(1,round(width*self.k)),joint="curve")

    def box(self,x,y,w,h,c):
        self.pen.rectangle((x*self.k,y*self.k,(x+w)*self.k-1,(y+h)*self.k-1),fill=c)

    def label(self,x,y,value,size=14,color=INK,bold=False,anchor="lm",bound=0):
        value=str(value)
        while bound and size>9 and font(size*self.k,bold).getlength(value)>bound*self.k:
            size-=1
        self.pen.text((x*self.k,y*self.k),value,fill=color,font=font(size*self.k,bold),anchor=anchor)

    def save(self,path,colors=16):
        path.parent.mkdir(exist_ok=True,parents=True)
        thumb=self.img.resize((self.w,self.h),Image.Resampling.LANCZOS)
        palette=["white",INK,DIM,GRID,DOWN,UP,PALE,"#91a6b2","#f4f7f9","#d0dce1",
                 "#a2b3bf","#697b87","#d78b6d","#ebc0b1","#5ba49e","#bededb"]
        if colors>16:
            palette+=COLORS+["#f5f6f7","#101b2b","#899cac"]
        if colors<=8:
            palette=["white",INK,DIM,GRID,DOWN,UP,PALE,"#91a6b2"]
        p=Image.new("P",(1,1))
        p.putpalette([channel for name in palette for channel in ImageColor.getrgb(name)])
        out=thumb.quantize(palette=p,dither=Image.Dither.NONE)
        out.save(path,optimize=True,compress_level=9,bits=4 if colors<=16 else 8)


def placebo(ix,states,selected,paths,seed):
    obs = selected & (states!="")
    generator=rng("chart",*seed)
    picks=[]
    free=0
    months=ix.month.to_numpy()
    for name,month in sorted(set(zip(states[obs],months[obs]))):
        candidates=np.flatnonzero((states==name)&(months==month))
        k=obs[candidates].sum()
        picks.append(candidates[sample_index(generator,len(candidates),k)])
        if len(candidates)>k:
            free+=k
    if not free:
        return None,0
    sample=paths[np.concatenate(picks,axis=1)]
    return np.median(np.median(sample,axis=1),axis=0),int(obs.sum())


def profile(eco,fam,key,name,data,path,colors=16):
    c=Canvas(720,304)
    c.label(18,20,name,20,bold=True,bound=552)
    c.label(701,20,STUDY,12,DIM,True,"rm")
    c.label(18,44,f"{eco}   /   {FAMILY[fam]}   /   {key}",13,DIM)
    c.label(701,44,"Activity, standard deviations",13,DIM,False,"rm")
    allp=np.concatenate([p for p,_,_ in data if len(p)],axis=0)
    lo,hi=min(0,allp.min()),max(0,allp.max())
    span=max(hi-lo,.1)
    lo,hi=lo-.06*span,hi+.06*span
    if lo==hi:
        lo,hi=-1,1
    for j,(values,benchmark,nc) in enumerate(data):
        label,color=("Weakening expected",DOWN) if j==0 else ("Improvement expected",UP)
        left=48+350*j
        top,bottom,w=88,230,298
        c.label(left,70,label,14,color,True)
        c.label(left+w,70,f"n = {len(values)}   ·   matched {nc}",12,DIM,False,"rm")
        X=lambda k:left+w*k/24
        Y=lambda v:top+(hi-v)*(bottom-top)/(hi-lo)
        for v in np.unique([np.ceil(lo*10)/10,0,np.floor(hi*10)/10]):
            if v and abs(Y(v)-Y(0))<12:
                continue
            c.line([(left,Y(v)),(left+w,Y(v))],GRID,.85)
            c.label(left-6,Y(v),f"{v:g}",12,DIM,False,"rm")
        c.line([(X(12),top),(X(12),bottom)],"#91a6b2",1)
        for k in range(0,25,6):
            c.label(X(k),245,f"{k-12:+d}" if k!=12 else "0",12,DIM,k==12,"mm")
        if not len(values):
            c.label(left+w/2,(top+bottom)/2,"No complete paths",15,DIM,False,"mm")
            continue
        points=lambda v:[(X(k),Y(p)) for k,p in enumerate(v)]
        for row in values:
            c.line(points(row),PALE,.8)
        if benchmark is not None:
            q=points(benchmark)
            for (a,b),(e,f) in zip(q,q[1:]):
                c.line([(a,b),(a+.56*(e-a),b+.56*(f-b))],DIM,1.8)
        c.line(points(np.median(values,axis=0)),color,2.8)
    c.line([(18,279),(40,279)],PALE,1.3)
    c.label(46,279,"Event",13,DIM)
    c.line([(110,279),(132,279)],UP,2.5)
    c.label(138,279,"Median",13,DIM)
    c.line([(214,279),(221,279)],DIM,1.7)
    c.line([(226,279),(233,279)],DIM,1.7)
    c.label(240,279,"Matched median where available",13,DIM)
    c.label(701,279,"Months from event",13,DIM,False,"rm")
    c.save(path,colors)


def make_profiles(colors):
    events=read_all().copy()
    events["side"]=[activity_sign(a,b) for a,b in zip(events.instrument,events.event)]
    events["month"]=events.date.dt.to_period("M")
    names=sources().drop_duplicates("series").set_index("series").name
    rows=[]
    for key,g in lead_frame().groupby("series"):
        x=lead_path(g.set_index("month").sort_index())
        if not len(x) or not x.std()>0:
            continue
        x=(x-x.mean())/x.std()
        x=x.reindex(pd.period_range(x.index.min(),x.index.max(),freq="M"))
        if len(x)<25:
            continue
        a=np.lib.stride_tricks.sliding_window_view(x.to_numpy(),25)
        full=np.isfinite(a).all(axis=1)
        ix=x.index[12:-12][full]
        a=a[full]
        for iso in (g.economy.iloc[0],*EXPOSED.get(key,())):
            state=phase(iso,ix.to_timestamp())
            for fam in FAMILIES:
                e=events[(events.economy==iso)&(events.family==fam)&(events.instrument!=key)]
                n=int(ix.isin(e.month).sum())
                if n<5:
                    continue
                data=[]
                for sign in (-1,1):
                    on=ix.isin(e.month[e.side==sign])
                    bench,count=placebo(ix,state,on,a,(iso,fam,key,sign))
                    data.append((a[on],bench,count))
                path=HERE/"events"/iso/f"{key}_{fam}.png"
                profile(iso,fam,key,names[key],data,path,colors)
                rows.append(dict(status=STUDY,economy=iso,series=key,family=fam,n_months=n,
                                 n_down=len(data[0][0]),matched_down=data[0][2],
                                 n_up=len(data[1][0]),matched_up=data[1][2],
                                 file=path.relative_to(ROOT).as_posix()))
    return pd.DataFrame(rows)


LABELS={
    "vix_hi":"VIX above its trailing 80th percentile","vix_lo":"VIX at or below its trailing 80th percentile",
    "rv_hi":"Realized FX volatility above its 80th percentile","rv_lo":"Realized FX volatility at or below its 80th percentile",
    "iv_hi":"DTCC implied volatility above its 80th percentile","iv_lo":"DTCC implied volatility at or below its 80th percentile",
    "big_move":"Absolute FX move greater than two standard deviations",
    "quarter_last3":"Last three sessions of the quarter","month_last3":"Last three sessions of the month",
    "month_first2":"First two sessions of the month","march":"March","march_last3":"March · final three sessions",
    "dec_last14":"December · final two weeks","jan_first7":"January · first week","us_tax":"US tax deadline",
    "fed_hold":"Fed · latest meeting unchanged","vix_above":"VIX above its one-year median",
    "vix_below":"VIX below its one-year median"}
for k,v in (("sp","S&P 500"),("local","Local equity index")):
    LABELS.update({k+"_dd":v+" · at least 10% below the high",
                   k+"_stab1":v+" · first month after stabilisation",
                   k+"_stab2":v+" · second month after stabilisation",
                   k+"_joint":v+" · after stabilisation with crowded USD"})
for k,v in (("am","Asset managers"),("nc","Non-commercial"),("lev","Leveraged funds")):
    for key,side in (("long90","above the 90th percentile"),("short10","below the 10th percentile"),
                     ("long_exit","six weeks after long unwind starts"),
                     ("short_exit","six weeks after short unwind starts")):
        LABELS[k+"_"+key]=v+" · "+side
for k,v in (("dollar","Dollar"),("growth_us","US growth"),("growth_oecd","OECD growth"),
            ("inflation","Inflation"),("fed","Fed"),("local","Local central bank")):
    for s in ("up","down","hiking","cutting","pause"):
        LABELS[k+"_"+s]=v+" · "+s

COLORS=["#a04020","#c66939","#ea965c","#ffcca3","#f9e8db","#edf0f1",
        "#d6eeea","#a5dcd3","#5bb9ac","#228979","#03635d"]
MAJOR=["US2Y","spread","SPX","local_equity","VIX","BRENT","GOLD"]
ABBR=["US2Y","L−US","SPX","Local","VIX","Brent","Gold"]
SHORT = ["DXY","EUR","JPY","GBP","AUD","NZD","CAD","CHF","KRW","TWD","CNH","INR","SGD",
         "IDR","THB","E/J","A/J","E/G"]


def shade(f):
    if not np.isfinite(f):
        return "#f5f6f7"
    step=int(np.searchsorted([.025,.05,.10,.20,.35],abs(f),side="right"))
    return COLORS[5+int(np.sign(f))*step]


def heat(name,z,path):
    w,h=38,20
    W=1068
    c=Canvas(W,973,1)
    c.label(20,23,LABELS[name],22,bold=True,bound=810)
    c.label(W-19,22,STUDY+"  /  "+name,13,DIM,True,"rm")
    c.label(20,51,"Change in correlation   ·   left half raw   /   right half adjusted   ·   rows are quoted FX returns",15,DIM)
    for i,color in enumerate(COLORS):
        c.box(751+24*i,44,24,13,color)
    c.label(745,50,"−.35",12,DIM,False,"rm")
    c.label(1020,50,"+.35",12,DIM)
    cols=MAJOR+FX
    for j,freq in enumerate(("D","W")):
        base=92+420*j
        c.label(18,base-13,"DAILY" if j==0 else "WEEKLY",13,DIM,True)
        for k,title in enumerate(ABBR+SHORT):
            c.label(92+(k+.5)*w,base-13,title,12,DIM,True,"mm")
        for i,pair in enumerate(FX):
            c.label(18,base+(i+.5)*h,pair,13,INK,True)
        for row in z[z.freq==freq].itertuples():
            x=92+w*cols.index(row.driver)
            y=base+h*FX.index(row.pair)
            c.box(x,y,w//2,h-1,shade(row.diff))
            c.box(x+w//2,y,w//2-1,h-1,shade(row.fr_diff))
            if np.isfinite(row.fr_diff):
                if row.n<10:
                    c.label(x+w/2,y+h/2,"·",14,INK,True,"mm")
                if row.bh10:
                    c.box(x+2,y+2,5,5,"#101b2b")
            else:
                c.line([(x+15,y+12),(x+22,y+6)],"#bfcdd5",1)
        for k in (7,22):
            c.box(91+k*w,base-2,1,h*len(FX)+2,"#899cac")
    c.label(18,904,"Orange means a lower correlation and teal a higher one. A slash marks missing data. A dot marks n < 10. A square marks BH 10%.",14,DIM)
    c.label(18,928,"L−US is the local 2Y less US 2Y. Local is the primary equity index. Three-letter columns retain the quote shown in the corresponding row.",14,DIM)
    c.label(18,952,"E/J, A/J and E/G are EURJPY, AUDJPY and EURGBP. Exact counts, intervals, coverage and placebo estimates are in fx_regime_corr.csv.",14,DIM)
    c.save(path,48)


def make_heat():
    z=pd.read_csv(ROOT/"fx_regime_corr.csv",low_memory=False)
    rows=[]
    for name,g in z.groupby("regime",sort=True):
        path=HERE/"regimes"/(name+".png")
        heat(name,g,path)
        rows.append(dict(status=STUDY,regime=name,label=LABELS[name],file=path.relative_to(ROOT).as_posix()))
    return pd.DataFrame(rows)


def build(colors):
    from freeze import verify
    verify()
    q=make_profiles(colors) if colors else pd.read_csv(HERE/"event_index.csv")
    q.to_csv(HERE/"event_index.csv",index=False)
    h=make_heat()
    h.to_csv(HERE/"regime_index.csv",index=False)
    md=["# C08 chart index","","**DESCRIPTIVE** · [Definitions](../definitions.md) · "
        "[Counts and matches](event_index.csv) · [FX grid](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/fx_regime_corr.csv)","",
        '## Joint hit rates\n\n[Offline viewer](joint/paths.html) · [Study](../study.md#joint-hit-rate-vs-rho-where-they-disagree) · [Table guide](../README.md#joint-tables)\n\nDownload the HTML file and open it in a browser. Choose a quote and turn, enter a path ID, inspect the group mean or select a dated event. The event CSV contains monthly counts and recognition dates. Each matched path refers to the full group.\n\n| Selected example | Mean and placebo | Individual paths and median |\n|---|---|---|\n| USDJPY down with NKY down into SPX stabilisations | [Excess led](joint/correl.png) | [Dated turns](joint/events_2731.png) |\n| AUDJPY up with gold up into second RBA hikes | [Legs only](joint/legs.png) | [Dated turns](joint/events_20324.png) |',"",
        "## FX regimes","","Both frequencies appear in each image. Left halves show raw changes and right halves the Forbes–Rigobon adjustment.",""]
    for row in h.itertuples():
        md.append(f"- [{row.label}]({Path(row.file).relative_to('charts').as_posix()})")
    md+=["","## Event-time profiles","","Each link gives the number of distinct complete event months. "
         "Each direction has its own median. A missing link means fewer than five complete months.",""]
    for eco,g in q.groupby("economy"):
        md.extend([f"### {eco}","","| Series | Policy | Equity 15% | Equity 10% | FX | Macro |",
                   "|---|---:|---:|---:|---:|---:|"])
        for key,t in g.groupby("series"):
            cells=[]
            for kind in FAMILIES:
                a=t[t.family==kind]
                cells.append("—" if a.empty else f"[{a.n_months.iat[0]}]({Path(a.file.iat[0]).relative_to('charts').as_posix()})")
            md.append("| "+key+" | "+" | ".join(cells)+" |")
        md.append("")
    (HERE/"README.md").write_text("\n".join(md).rstrip()+"\n")
    print("Profiles",len(q),"regimes",len(h),"PNG bytes",sum(p.stat().st_size for p in HERE.rglob("*.png")))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--colors",type=int,default=8)
    build(parser.parse_args().colors)
