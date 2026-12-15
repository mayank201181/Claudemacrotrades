"""An end-year index to the same SPX distances, with unrestricted date ranks.

A year is a reader selection after the search. It never affects a main match.
"""
from pathlib import Path
import argparse
import base64
import gzip
import json

import numpy as np
import pandas as pd
from paths import METHODS,HORIZONS,DAILY_WINDOWS,day
from atlas import working_tape,Context
from wide import WIDTHS
from wide_view import pack_leg

# Calendar years supplied as examples in the brief. No month or day is fixed.
EXAMPLES=(2000,2008,2012)
LABELS={"vol":"Volatility","shape":"Shape","dtw":"Time warp"}
HERE=Path(__file__).resolve().parent


def search(core,folder):
    """For each populated calendar year take one lowest (distance,end) pair."""
    t=working_tape(core,'SPX')
    years=t.dates.year.to_numpy()
    first=np.r_[0,np.flatnonzero(np.diff(years))+1]
    axis=years[first]
    dlookup=t.lookup(WIDTHS)
    rank=np.zeros(t.t+1,dtype=np.int32)
    blocks=[]
    for w in WIDTHS:
        for k in range(len(METHODS)):
            d=dlookup[int(w)][:,k]
            valid=np.isfinite(d)
            ids=np.flatnonzero(valid)
            ordered=ids[np.argsort(d[ids],kind="stable")]
            n=len(ids)
            rank.fill(n+1)
            rank[ordered]=np.arange(1,n+1)
            local=np.minimum.reduceat(rank,first)
            count=np.add.reduceat(valid.astype(np.int32),first)
            avail=count>0
            chosen=ordered[local[avail]-1]
            assert np.all(chosen+60<t.t-max(int(w),60))
            assert np.array_equal(years[chosen],axis[avail])
            shape=dlookup[int(w)][chosen,1]
            blocks.append((np.full(len(chosen),w),np.full(len(chosen),k),axis[avail],
                  chosen,count[avail],np.full(len(chosen),n),local[avail],d[chosen],1-shape))
    del dlookup
    widths,methods,yr,ids,per,eligible,global_rank,score,corr=[np.concatenate(a) for a in zip(*blocks)]
    names=t.dates.strftime("%Y-%m-%d").to_numpy()
    df=pd.DataFrame(dict(window=widths.astype(np.int16),method=np.array(METHODS)[methods],
             year=yr.astype(np.int16),start=names[ids-widths],end=names[ids],eligible_year=per.astype(np.int16),
             eligible_total=eligible.astype(np.int32),rank_all=global_rank,distance=score,
             correlation=corr,z_euclidean=np.sqrt(2*(widths+1)*(1-corr)),
             current_start=names[t.t-widths.astype(np.int64)],as_of=names[-1]))
    file=folder/"year_windows.parquet"
    df.to_parquet(file,engine='pyarrow',compression='zstd',compression_level=9,index=False)
    print(len(df),"year comparisons in",file.stat().st_size,"bytes",flush=True)
    return t,df,ids


def end_data(core,t,folder,df,ids):
    """All continuations keyed by match date only, independent of length or rank."""
    ctx=Context(core)
    most=np.zeros(t.t+1,dtype=np.int32)
    np.maximum.at(most,ids,df.window.to_numpy())
    most[-1]=max(WIDTHS)
    ends=np.flatnonzero(most)
    leg=pack_leg(t,ends,most[ends],0,"SPX")
    entries=[]
    for j in ends[:-1]:
        rec=dict(end=day(t.dates[j]),**t.forward(j),**ctx.composite(t,j))
        rec.update({f'date_{h}':day(t.dates[j+h]) for h in HORIZONS})
        entries.append(rec)
    led=pd.DataFrame(entries)
    leg.update(backdrop=led.backdrop.tolist(),risk=led.daily_vol.round(7).tolist(),
               dd=led.drawdown_60.round(6).tolist(),runup=led.runup_60.round(6).tolist())
    f=folder/"year_endpoints.csv.gz"
    f.write_bytes(gzip.compress(led.to_csv(index=False,float_format="%.12g").encode(),mtime=0))
    return leg,led


def package(t,df,ids,leg,folder):
    """Index by length and distance. No market level is written to a book."""
    positions=np.searchsorted(leg['j'],ids)
    arr=np.column_stack((positions,df.rank_all.to_numpy(),df.eligible_year.to_numpy()))
    scores=df.distance.to_numpy()
    total=df.eligible_total.to_numpy()
    years=df.year.to_numpy()
    diagram=[]
    counts=df.groupby(["window","method"],sort=False).size().values
    off=0
    for w in WIDTHS:
        panel=[]
        for k,method in enumerate(METHODS):
            n=int(counts[len(diagram)*len(METHODS)+k])
            assert n>0
            assert df.method.iat[off]==method and df.window.iat[off]==w
            yr=years[off:off+n]
            assert np.all(np.diff(yr)>0)
            rows=arr[off:off+n].tolist()
            for i,line in enumerate(rows):
                line.append(round(float(scores[off+i]),8))
            panel.append([int(total[off]),rows])
            off+=n
        diagram.append(panel)
    assert off==len(df)
    payload={"title":"SPX · search by year","examples":list(EXAMPLES),"leg":leg,"windows":diagram,
             "methods":list(METHODS),"years":sorted(map(int,df.year.unique())),"turn":t.turn()[0]}
    raw=json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    packed="gzip:"+base64.b64encode(gzip.compress(raw.encode(),compresslevel=6,mtime=0)).decode("ascii")
    write_html(packed,folder)


def write_html(packed,folder):
    template=(HERE/"overlays.html").read_text()
    css,control,js=(HERE/"year_ui.html").read_text().split("\n<!--next-->\n")
    template=template.replace("</style>",css+"\n</style>")
    nav,article=template.index("<nav>"),template.index('<article id="box"')
    template=template[:nav]+control+"\n"+template[article:]
    template=template.replace('<!--BOOK-->',packed)
    start,finish=template.index("function initMenu()"),template.index("function plot()")
    template=template[:start]+template[finish:]
    start,finish=template.index("function stats()"),template.index("start().catch(fail);")
    template=template[:start]+js+"\n"+template[finish:]
    if len(template.encode())>=19_800_000:
        raise RuntimeError("Year browser too large")
    (folder/"spx_years.html").write_text(template)


def comparison_figure(t,source,path):
    """Main unrestricted date and three reader-supplied benchmarks at 120 sessions."""
    from figures import init,section,txt,line,INK,MUTE,CALM,PALETTE,when
    from matplotlib import pyplot as plt
    from matplotlib.ticker import MaxNLocator
    init()
    w=120
    first=source[source.window.eq(w)&source.method.eq('vol')].sort_values("rank_all")
    nearest=first.iloc[0]
    primary=first[first.year.isin(EXAMPLES)]
    # If the globally closest date is already shown, never draw it twice.
    # No adjacent-year conflict is allowed to remove a requested example.
    shown=t.dates.get_indexer(pd.to_datetime(primary.end))
    top=t.dates.get_loc(nearest.end)
    include=np.all(np.abs(shown-top)>=60)
    if include:
        primary=pd.concat([first.head(1),primary])
    ids=t.dates.get_indexer(pd.to_datetime(primary.end))
    assert min(np.diff(np.sort(ids)),default=60)>=60
    fig=plt.figure(figsize=(6.6,9.6))
    section(fig,"SPX    /    YEAR COMPARISONS",when(day(t.dates[-1])),.965)
    txt(fig,.055,.91,"How close were the named years?",18.9,INK,"bold")
    txt(fig,.055,.863,f"{w} sessions   ·   Daily volatility units   ·   Any start month",11,CALM)
    line(fig,.825)
    ax=fig.add_axes([.112,.478,.82,.315])
    ax.set_xlim(-w,60)
    ax.axvspan(0,60,color="#e8f2f5")
    ax.axhline(0,lw=.8,color="#879da7")
    ax.axvline(0,lw=1,ls="--",color="#8295a4")
    ax.grid(axis="y",lw=.65,color=MUTE)
    for k,j in reversed(list(enumerate(ids))):
        path_y=t.normalized(j,w,60)
        ax.plot(np.arange(-w,1),path_y[:w+1],lw=1.35,color=PALETTE[k],alpha=.80)
        ax.plot(np.arange(61),path_y[w:],lw=1.65,color=PALETTE[k])
        ax.scatter([60],[path_y[-1]],s=17,color=PALETTE[k],clip_on=False)
    x,y=np.arange(-w,1),t.normalized(t.t,w)
    ax.plot(x,y,lw=4,color="white")
    ax.plot(x,y,lw=2.5,color=INK)
    ax.scatter([0],[0],s=24,color=INK,zorder=10)
    ax.yaxis.set_major_locator(MaxNLocator(6))
    ax.set_xticks([-w,-90,-60,-30,0,20,40,60])
    ax.set_xlabel("Sessions from match",fontsize=10.5,color=CALM)
    ax.tick_params(labelsize=10.2)
    txt(fig,.055,.38,"Start – match date",10.7,INK,"bold")
    for x,h in zip((.653,.796,.944),("Rank","+20","+60")):
        txt(fig,x,.38,h,10.4,INK,"bold","right")
    line(fig,.354)
    for k,j in enumerate([t.t,*ids]):
        at=.324-.044*k
        line(fig,at,.055,.088,INK if k==0 else PALETTE[k-1],2.9)
        txt(fig,.105,at,when(day(t.dates[j-w]))+" – "+when(day(t.dates[j])),10.3,INK,"normal" if k else "bold")
        if k:
            s=primary.iloc[k-1]
            txt(fig,.653,at,f"{s.rank_all:,}",10.35,INK,"bold","right")
            for x,h in zip((.796,.944),(20,60)):
                txt(fig,x,at,f"{s['next_'+str(h)]:+.2f}%".replace("-","−"),10.3,INK,"normal","right")
        else:
            txt(fig,.653,at,"Now",10,INK,"bold","right")
    line(fig,.115)
    how=("The closest overall is included with the best date in each example year."
         if include else "The nearest in each example year is shown. Each line appears once.")
    txt(fig,.055,.065,f"Rank among {nearest.eligible_total:,} eligible end dates, before 60-session spacing.\n"
        +how+"\nShading shows the following 60 closes. The table gives percent changes.",9.35,CALM,linespacing=1.4)
    fig.savefig(path,dpi=155,metadata={"Software":"C04 · Matplotlib"})
    plt.close(fig)


def summary(t,df,led,folder):
    widths=sorted({5,10,*DAILY_WINDOWS,504,756,t.turn()[0]}-{None})
    highlight=df[df.window.isin(widths)&(df.year.isin(EXAMPLES)|df.rank_all.eq(1))].copy()
    highlight["tag"]=np.where(highlight.year.isin(EXAMPLES),'Example year','Overall')
    highlight["figure"]=["spx_years.html#"+str(r.year)+"/"+str(r.window)+"/"+r.method
                             for r in highlight.itertuples()]
    joined=highlight.merge(led,on="end",how="left",validate="many_to_one")
    joined.to_csv(folder/"year_examples.csv",index=False,float_format="%.12g")
    comparison_figure(t,joined,folder/"spx_years.png")
    dates=t.dates.strftime("%Y-%m-%d")
    def focus(w,m):
        return joined[joined.method.eq(m)&joined.window.eq(w)].sort_values("rank_all")
    def signed(n):
        return f"{n:+.2f}%".replace("-","−")
    base=focus(120,"vol")
    subset=base[base.year.isin(EXAMPLES)]
    top=base.iloc[0]
    ranks=", ".join(f"{r.year} ranked {r.rank_all:,}" for r in subset.itertuples())
    L=["# SPX · How close were the example years?","",
       f"**{ranks}.** These are the best dates from each year on the 120-session volatility comparison "
       f"ending {dates[-1]}, among {top.eligible_total:,} eligible closes. The closest across all years was "
       f"[{top.end}](spx_years.html#examples/120/vol).","",
       "[Download the year browser](spx_years.html) · [Example dates and excursions](year_examples.csv) · "
       "[Original unrestricted matches](analogs_now.md)","",
       "![SPX, example years and unrestricted nearest date](spx_years.png)","",
       "Each year is an **end-year** constraint applied after the same search. A path may start in a different year. "
       "The three example years came from the original question. No date was chosen by its subsequent return. "
       "Ranks count every eligible close before any spacing, so several high ranks may identify one episode. "
       "This diagnostic leaves [the five distinct matches](method.md) unchanged.","",
       "## The 120-session comparison","",
       "Distances have different units across methods. The year with the most similar shape can have a very different amplitude. "
       "The last four columns give subsequent percentage changes. The chart legends give both dates.",
       "","|Distance|Match|Rank|Value|+5|+10|+20|+60|","|---|---|---:|---:|---:|---:|---:|---:|"]
    for m in METHODS:
        for r in focus(120,m).itertuples():
            v="|".join(signed(getattr(r,"next_"+str(h))) for h in HORIZONS)
            L.append(f"|{LABELS[m]}|[{r.end}]({r.figure})|{r.rank_all:,}|{r.distance:.4f}|{v}|")
    L+=["","## What changes with the length?","",
        "Each cell gives the best rank in that year on volatility-adjusted distance. "
        "Use the link to see the dated overlay. Windows include the [objective turn](method.md) where defined.",
        "","|Sessions|Closest overall|"+"|".join(map(str,EXAMPLES))+"|","|---:|---|"+"---:|"*len(EXAMPLES)]
    for w in widths:
        cur=focus(w,"vol")
        a=cur.iloc[0]
        label=str(w)+(" · turn" if w==t.turn()[0] else "")
        ranks="|".join(f"[{r.rank_all:,}]({r.figure})" for r in cur[cur.year.isin(EXAMPLES)].sort_values("year").itertuples())
        L.append(f"|{label}|[{a.end}](spx_years.html#examples/{w}/vol)|{ranks}|")
    L+=["","## Inspect another year","",
        f"The [browser](spx_years.html) covers {df.year.nunique()} end years, every length from {df.window.min()} to {df.window.max()} "
        f"sessions and all three distances. It contains {len(df):,} year and method comparisons. Each historical line continues "
        "for 60 sessions. Select a year, enter a length or use the slider. Tap the line for its backdrop, drawdown and run-up. "
        "Expand the list below to inspect all years ordered by distance. Very early and recent years have fewer eligible dates. "
        "When the two endpoints would be less than 60 sessions apart, the named date takes precedence over the overall winner.","",
        "For the complete table join [windows](year_windows.parquet) to [endpoint outcomes](year_endpoints.csv.gz) "
        "on "+chr(96)+"end"+chr(96)+". The first table contains the start, end, unspaced rank, counts and distances. The second contains "
        "macro context, actual horizon dates, percentage and volatility changes, intraperiod extrema, drawdowns and run-ups. "
        "The forward path for a given historical close is independent of how that close was selected. "
        "In the downloaded viewer the fragment is #year/window/method, where method is vol, shape or dtw. "
        "The example view uses examples in place of the year.",""]
    (folder/"spx_years.md").write_text("\n".join(L))


def build(core,folder):
    core,folder=Path(core),Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    t,d,idx=search(core,folder)
    leg,led=end_data(core,t,folder,d,idx)
    package(t,d,idx,leg,folder)
    summary(t,d,led,folder)
    print("Year browser",len(d),"dated entries",len(led),"continuations",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("core",type=Path)
    p.add_argument("folder",type=Path)
    a=p.parse_args()
    build(a.core,a.folder)
