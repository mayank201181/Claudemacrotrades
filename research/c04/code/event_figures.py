"""Event-clock charts, searchable offline HTML and printable phone previews.

Chart data are arithmetic changes at observed closes, never source levels.
The source panel and event definitions are built by event_time.py.
"""
from __future__ import annotations

from pathlib import Path
import json

import numpy as np
import pandas as pd

HORIZONS = (5,10,20,30,60)
EVENT_NAMES = {"first_hike":"first hike", "first_cut":"first cut", "hawkish":"hawkish turn",
               "tariff":"tariff increases", "inauguration":"inauguration"}
BASES = {"elapsed_days":"Same day count","calendar_age":"Same months and days",
         "event":"First full close","interrupted_days":"Interrupted term · days",
         "interrupted_calendar":"Interrupted term · months and days"}
COLORS = ("#0c2138","#137f73","#ba4f0c","#614ebb","#ac2961","#246cad")
MONTH_DAYS = 365.2425/12
PAGE_SIZE = 5
SELECT = (
    ("Fed","first_hike","policy","elapsed_days","SPX"),
    ("ECB","first_hike","policy","elapsed_days","SPX"),
    ("US","inauguration","return","elapsed_days","SPX"),
    ("US","inauguration","return","interrupted_days","USH_DOW_D"),
    ("US","tariff","increase","elapsed_days","SPX"),
)


def _date(dt):
    return pd.Timestamp(dt).date().isoformat()


def _title(clock,event,cohort):
    return clock+" "+(cohort+" " if event=="inauguration" else "")+EVENT_NAMES[event]


def _slice(series,anchor,match,stop,pool):
    """Save one normalized array per asset and dated event, shared across clocks."""
    dates = series.dates
    first = dates.searchsorted(anchor,side="right")
    middle = dates.get_loc(match)
    last = dates.get_loc(stop)
    assert first<=middle<=last and (dates[first]-anchor).days<=7
    assert series.segment[first]==series.segment[last]
    key = series.name+"_"+_date(anchor)
    if key not in pool or len(pool[key][0])<last-first+1:
        levels = series.price[first:last+1]
        changes = levels-levels[0]
        if series.unit=="%":
            changes = 100*changes/abs(levels[0])
        days = (dates[first:last+1]-anchor).days
        assert np.isfinite(changes).all() and np.all(np.diff(days)>0)
        pool[key] = [days.tolist(),changes.round(5).tolist()]
    return dict(key=key,anchor=_date(anchor),start=_date(dates[first]),match=_date(match),
                last=_date(stop),i=int(middle-first),j=int(last-first))


def chart_data(history,series,summary):
    pool,views,links = {},[],[]
    keys = ["clock","event","cohort","basis","asset"]
    distinct = summary.set_index(keys).n_nonoverlap.to_dict()
    for tags,group in history.groupby(keys,sort=True):
        clock,event,cohort,basis,name = tags
        market = series[name]
        date = group.current_anchor.iloc[0]
        first = market.dates.searchsorted(date,side="right")
        i = first if basis=="event" else len(market.dates)-1
        j = min(i+max(HORIZONS),len(market.dates)-1)
        ref = _slice(market,date,market.dates[i],market.dates[j],pool)
        ordered = group.sort_values("anchor_date",ascending=False)
        pages = (len(ordered)+PAGE_SIZE-1)//PAGE_SIZE
        prefix = "-".join(tags)
        for start in range(0,len(ordered),PAGE_SIZE):
            part = start//PAGE_SIZE+1
            name_id = prefix+"-"+str(part)
            past = []
            for r in ordered.iloc[start:start+PAGE_SIZE].itertuples():
                path = _slice(market,r.anchor_date,r.end_date,r.through_60,pool)
                path["moves"] = [round(float(getattr(r,"next_"+str(h))),4) for h in HORIZONS]
                past.append(path)
                links.append(dict(chart_id=name_id,page=part,pages=pages,clock=clock,event=event,cohort=cohort,
                                  basis=basis,asset=name,slot=len(past),current_anchor=date,
                                  current_start=ref["start"],current_match=ref["match"],current_through=ref["last"],
                                  anchor_date=r.anchor_date,start_date=path["start"],align_date=r.align_date,
                                  end_date=r.end_date,through_60=r.through_60,url="event_paths.html#"+name_id))
            views.append(dict(id=name_id,group=prefix,clock=_title(clock,event,cohort),basis=BASES[basis],
                              asset=name,part=part,pages=pages,n=len(group),disjoint=int(distinct[tags]),unit=market.unit,
                              current=ref,past=past,immediate=basis=="event"))
    assert len(links)==len(history)
    return dict(traces=pool,views=views,colors=list(COLORS),month_days=MONTH_DAYS),pd.DataFrame(links)


def coordinates(model, view, trace, matched=True):
    """Only the display changes. Keep all dates, moves and the trace store intact."""
    days, values = model["traces"][trace["key"]]
    i, stop = trace["i"], trace["j"] + 1
    t = np.asarray(days[:stop], dtype=int)
    v = np.asarray(values[:stop], dtype=float)
    if matched:
        now = view["current"]
        age = model["traces"][now["key"]][0][now["i"]]
        t = t - t[i] + age
        # The stored series contains changes since the first observed close.
        # Percentage paths require a new denominator at the comparison close.
        if view["unit"] == "%":
            if v[i] <= -100:
                raise ValueError("Nonpositive level at match " + trace["key"])
            v = 100 * (v - v[i]) / (100 + v[i])
        else:
            v = v - v[i]
    return t / model["month_days"], v


def _preview(model, view, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator

    with plt.rc_context():
        plt.rcdefaults()
        plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11,"axes.unicode_minus":True})
        fig = plt.figure(figsize=(6.7,9.1),facecolor="white")
        ax = fig.add_axes([.125,.515,.84,.33])
        fig.text(.06,.954,view["asset"]+"   /   "+view["clock"],fontsize=17,weight="bold",color=COLORS[0])
        tag = "   ·   Narrative only" if view["disjoint"]<5 else ""
        fig.text(.06,.914,view["basis"]+"   ·   page "+str(view["part"])+" of "+str(view["pages"])+tag,
                 fontsize=11.5,color="#37536e")
        paths = [view["current"]]+view["past"]
        projected = [coordinates(model,view,r) for r in paths]
        age = projected[0][0][paths[0]["i"]]
        what = "first full close" if view["immediate"] else "matched close"
        fig.text(.06,.875,f"Change from each {what} ({view['unit']})   ·   Aligned at {age:.2f} months",
                 fontsize=10,color="#37536e")
        # The first quote can shift a few days left of zero. Preserve it.
        left = min(0., min(x[0] for x,y in projected))
        right = max(x[-1] for x,y in projected)
        ax.set_xlim(left, right + .015 * (right - left))
        ax.axvspan(age,right,facecolor="#eaf3f7",zorder=0)
        ax.axvline(age,color="#4d657b",lw=1.1,dashes=(3,3))
        ax.axhline(0,color="#8696a6",linewidth=.8)
        for k in range(len(paths)-1,-1,-1):
            i = paths[k]["i"]
            x,y = projected[k]
            assert x[i]==age and y[i]==0
            ax.plot(x[:i+1],y[:i+1],lw=2.6 if k==0 else 1.6,color=COLORS[k])
            ax.plot(x[i:],y[i:],lw=2.2 if k==0 else 1.5,color=COLORS[k],dashes=(4,2))
        ax.scatter([age],[0],s=40,color=COLORS[0],edgecolor="white",zorder=6)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=6,min_n_ticks=3))
        ax.yaxis.set_major_locator(MaxNLocator(nbins=6))
        ax.set_xlabel("Months since the current event")
        ax.spines[["top","right"]].set_visible(False)
        ax.grid(axis="y",color="#dae3ec",linewidth=.6)
        ax.set_axisbelow(True)
        for x,label in ((.06,"Event date"),(.278,"First close → match"),(.78,"Through")):
            fig.text(x,.432,label,fontsize=10.5,weight="bold")
        for k,row in enumerate(paths):
            z=.397-k*.053
            fig.text(.06,z,row["anchor"],color=COLORS[k],fontsize=10,weight="bold")
            fig.text(.278,z,row["start"]+" → "+row["match"],color=COLORS[k],fontsize=10)
            fig.text(.78,z,row["last"],color=COLORS[k],fontsize=10)
        fig.text(.06,.087,"Navy shows the current period. The dot aligns all comparison closes.",fontsize=9.6)
        fig.text(.06,.062,"Dashes show later closes. Dates above are actual observation dates.",fontsize=9.6)
        note = ("Railway-inclusive Dow predecessor. Saturday sessions included." if view["asset"]=="USH_DOW_D"
                else "Select Event time in the offline file for unshifted calendar ages.")
        fig.text(.06,.035,note,fontsize=9.4,color="#37536e")
        fig.savefig(path,dpi=156,metadata={"Software":"C04"})
        plt.close(fig)


PAGE = r'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>C04 · Event clocks</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#eef2f6;color:#0c2138;font:15px/1.42 system-ui,sans-serif}
main{background:#fff;max-width:880px;margin:auto;padding:18px clamp(10px,3vw,28px) 40px}
h1{font-size:clamp(21px,4vw,30px);margin:.2em 0}
h2{font-size:18px;margin:20px 0 5px}
small,.sub{font-size:13px;color:#426079}
p{margin:8px 0}
.head{color:#006e63;font-weight:700;font-size:12px;letter-spacing:.12em}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:14px}
label{display:flex;flex-direction:column;font-size:13px;color:#426079;gap:2px}
select,button{background:white;color:#0c2138;border:1px solid #b3c3d1;border-radius:6px;padding:8px 5px;font:inherit;min-width:0;min-height:40px}
select{width:100%;font-size:15px}
button{cursor:pointer;font-weight:600}
button[disabled]{color:#8696a6;cursor:default}
#page{display:flex;justify-content:space-between;align-items:end;gap:4px}
#page span{line-height:40px;white-space:nowrap;font-variant-numeric:tabular-nums}
#page button{padding:4px 10px;font-size:18px;flex:1}
svg{width:100%;display:block;overflow:visible}
table{width:100%;border-collapse:collapse;font-size:clamp(12px,2.1vw,15px);font-variant-numeric:tabular-nums}
th{background:#edf3f8;font-weight:600}
td,th{padding:7px 4px;border-bottom:1px solid #dae3ec;text-align:right;white-space:nowrap}
td:first-child,th:first-child{text-align:left}
#legend td:nth-child(2){text-align:left}
#legend th:nth-child(2){text-align:left}
.scroll{overflow-x:auto}
#caveat{background:#fbf1dc;border-radius:5px;padding:5px 8px;color:#674609}
#legend button{padding:0 4px;min-height:30px;color:inherit;border:0}
#legend button[aria-pressed="false"]{text-decoration:line-through;opacity:.55}
.grid label{min-width:0}
.modes{display:grid;grid-template-columns:1fr 1fr 1fr;gap:5px;margin:14px 0 8px}
.modes button{font-size:14px;padding:7px 4px;line-height:1.15}
.modes button[aria-pressed=true]{background:#123751;border-color:#123751;color:white}
.modes #zoom{border-color:#127369;color:#006e63}
.modes #zoom[aria-pressed=true]{background:#006e63;color:white}
.modes #zoom:disabled{background:#f3f6f8;color:#708598;border-color:#c3d0db}
#unit{font-size:16px;margin:10px 0 0}
#detail{font-size:13px;color:#37536e;margin:5px 0 7px}
#legend th{white-space:normal;vertical-align:middle}
#legend tr[data-current=true]{background:#f1f7fa;font-weight:600}
#legend button{padding:4px 2px;min-height:36px;background:transparent}
#legend .shift{display:block;font-size:11px;color:#5a6974;font-weight:400}
#legend td:first-child{width:25%}
#legend td:last-child{width:24%}
#legend td:nth-child(2) span{white-space:nowrap}
#legend .match{font-weight:650}
#plot{overflow:hidden}
@media(max-width:480px){
 td,th{padding:6px 2px}
 #legend td:nth-child(2){white-space:normal}
 #legend td:nth-child(2) span{display:block}
 #legend td:first-child{width:31%}
 #legend td:last-child{width:29%}
 #legend td{font-size:13px}
 .modes button{font-size:12.5px}
 #moves td{font-size:11.5px}
 #unit{font-size:15px}
}
@media(max-width:355px){#legend td{font-size:12px}#moves td{font-size:10.4px}.modes button{font-size:11.5px}}
</style></head><body>
<main>
<div class="head">C04 · EVENT CLOCKS</div><h1 id="title">Historical overlays</h1>
<p class="sub" id="subtitle"></p>
<div class="grid">
<label>Clock<select id="clock"></select></label>
<label>Alignment<select id="basis"></select></label>
<label>Market<select id="asset"></select></label>
<div id="page"><button id="back" aria-label="Previous page">←</button><span id="part"></span><button id="next" aria-label="Next page">→</button></div>
</div>
<div class="modes" aria-label="Display controls">
<button id="matched" aria-pressed="true">Matched close</button>
<button id="elapsed" aria-pressed="false">Event time</button>
<button id="zoom" aria-pressed="false">Zoom forward</button>
</div>
<h2 id="unit"></h2>
<p id="detail" aria-live="polite"></p>
<svg id="plot" viewBox="0 0 540 352" role="img" aria-label="Observed market paths with historical continuations"></svg>
<p id="caveat" hidden></p>
<div class="scroll"><table id="legend"><thead><tr><th>Event</th><th id="firstLabel">First close → match</th><th>Through</th></tr></thead><tbody></tbody></table></div>
<p class="sub">Navy marks the reference period. Dots mark comparison closes. Dashes trace later observations. Tap an event date to hide or restore its path.</p>
<h2 id="movesTitle">Changes after each historical match</h2>
<div class="scroll"><table id="moves"><thead><tr><th id="moveLabel">Match</th><th>+5</th><th>+10</th><th>+20</th><th>+30</th><th>+60</th></tr></thead><tbody></tbody></table></div>
<p class="sub" id="units"></p>
<p class="sub"><b>Matched close</b> sets every change to zero at its own comparison close and shifts the path by the difference in calendar days so those closes coincide. The horizontal axis uses the current event’s clock. An early point can shift just before month zero.</p>
<p class="sub"><b>Event time</b> keeps the original day count since each event. Changes start at the first observed close after that event. Holidays and calendar alignment can leave dots at slightly different ages.</p>
<p class="sub">One display month equals 365.2425 / 12 days. The dates in the legend and observations in the table stay fixed in both views.</p>
<p class="sub">All panels are in this file and work offline. Each page holds at most five historical matches, newest first. Nearby windows can overlap. Counts are descriptive.</p>
<noscript>Enable JavaScript to switch charts in this offline viewer.</noscript>
</main>
<script id="payload" type="application/json">__DATA__</script>
<script>
"use strict";
const el=id=>document.getElementById(id);
const model=JSON.parse(el("payload").textContent),views=model.views,colors=model.colors;
const clocks=[...new Set(views.map(x=>x.clock))].sort();
let current=null;
function choose(id,values,value){
 const box=el(id);
 box.replaceChildren(...values.map(k=>new Option(k,k)));
 box.value=values.includes(value)?value:values[0];
}
function go(view){
 if(!view)return;
 if(location.hash.slice(1)===view.id)render(view);
 else location.hash=view.id;
}
function selection(){
 let group=views.filter(v=>v.clock===el("clock").value);
 let set=group.filter(v=>v.basis===el("basis").value);
 if(!set.length)set=group;
 go(set.find(v=>v.asset===el("asset").value)||set.find(v=>v.asset==="SPX")||set[0]);
}
function step(delta){go(views.find(q=>q.group===current.group&&q.part===current.part+delta))}
let matched=true,zoomed=false;
const hidden=new Set();
function coordinates(v,r,align){
 const [days,moves]=model.traces[r.key];
 const shift=align?model.traces[v.current.key][0][v.current.i]-days[r.i]:0;
 const base=align?moves[r.i]:0;
 // Each stored percent is from a positive first close. Rebase the
 // denominator to the observed match. Rate changes remain in bp.
 if(align && v.unit==="%" && base<=-100)throw new Error("Nonpositive match");
 const factor=align && v.unit==="%"?100/(100+base):1;
 const x=[],y=[];
 for(let i=0;i<=r.j;i++){
  x.push((days[i]+shift)/model.month_days);
  y.push((moves[i]-base)*factor);
 }
 return {x,y,shift}
}
function ticks(lo,hi,count){
 const raw=(hi-lo)/count, scale=10**Math.floor(Math.log10(raw));
 const step=[1,2,2.5,5,10].find(n=>n*scale>=raw)*scale;
 const vals=[];
 for(let i=Math.ceil(lo/step-1e-9);i*step<=hi+1e-9;i++)vals.push(Number((i*step).toFixed(6)));
 return vals
}
function draw(){
 const v=current,forward=zoomed&&!v.immediate;
 const rows=[v.current,...v.past], curves=rows.map(r=>coordinates(v,r,matched));
 const age=curves[0].x[rows[0].i], ageTag=age.toFixed(2)+" months";
 const first=v.immediate?"first post-event close":"matched close";
 el("matched").textContent=v.immediate?"First closes":"Matched close";
 el("matched").setAttribute("aria-pressed",String(matched));
 el("elapsed").setAttribute("aria-pressed",String(!matched));
 el("zoom").setAttribute("aria-pressed",String(forward));
 el("zoom").disabled=v.immediate;
 el("zoom").textContent=forward?"Full path":"Zoom forward";
 el("unit").textContent="Change from "+(matched?first:"first post-event close")+" ("+v.unit+")";
 el("units").textContent=(v.unit==="bp"?"Values are yield changes in bp.":"Values are percentage changes in the quoted asset.")+" Horizons count observed sessions after each "+first+".";
 el("firstLabel").textContent=v.immediate?"First full close":"First close → match";
 el("moveLabel").textContent=v.immediate?"First close":"Match";
 el("movesTitle").textContent=v.immediate?"After each first post-event close":"Changes after each historical match";
 el("detail").textContent=v.immediate?
   "Immediate comparison. Reference "+v.current.start+" through "+v.current.last+" ("+(v.current.j-v.current.i)+" subsequent sessions). "+(matched?"First closes coincide.":"Actual calendar ages."):
   (matched?"Each comparison close is zero at "+ageTag+" on the current clock.":"Actual event ages. The vertical line marks the reference close at "+ageTag+".")
   +(forward?" Showing only the follow-through.":" Historical paths extend 60 sessions.");
 let lo=forward?Infinity:0,hi=-Infinity,minY=0,maxY=0;
 rows.forEach((r,k)=>{
  const a=curves[k],start=forward?r.i:0;
  lo=Math.min(lo,a.x[start]);hi=Math.max(hi,a.x[r.j]);
  for(let t=start;t<=r.j;t++){minY=Math.min(minY,a.y[t]);maxY=Math.max(maxY,a.y[t])}
 });
 const pad=.09*(maxY-minY||1);minY-=pad;maxY+=pad;
 const element=el("plot");
 const W=Math.max(332,Math.min(770,Math.floor(element.clientWidth))),H=W<450?289:339;
 const left=W<450?45:56,right=W-17,top=25,bottom=H-54;
 element.setAttribute("viewBox","0 0 "+W+" "+H);
 const x=t=>left+(right-left)*(t-lo)/(hi-lo),y=t=>top+(bottom-top)*(maxY-t)/(maxY-minY);
 const axis=(a,b,c,d,color,dash="")=>'<line x1="'+a+'" y1="'+b+'" x2="'+c+'" y2="'+d+'" stroke="'+color+'" stroke-dasharray="'+dash+'"/>';
 const label=(a,b,t,anchor="middle",size=12)=>'<text x="'+a+'" y="'+b+'" text-anchor="'+anchor+'" font-size="'+size+'" fill="#37536e">'+t+'</text>';
 const compare=x(age);
 let svg="";
 if(matched)svg+='<rect x="'+compare+'" y="'+top+'" width="'+Math.max(0,right-compare)+'" height="'+(bottom-top)+'" fill="#edf6fa"/>';
 for(const t of ticks(minY,maxY,5)){
  const value=String(t).replace("-","−");
  svg+=axis(left,y(t),right,y(t),"#d4dfe8")+label(left-6,y(t)+4,value,"end",value.length>6?10:12);
 }
 svg+=axis(left,top,left,bottom,"#8296a9")+axis(left,y(0),right,y(0),"#8296a9");
 for(const t of ticks(lo,hi,W<450?4:6))svg+=label(x(t),bottom+20,t);
 svg+=label((left+right)/2,H-7,matched?"Months since the current event":"Months since each event","middle",13);
 svg+=axis(compare,top,compare,bottom,"#4a637d","5 4");
 svg+=label(Math.max(left+40,Math.min(right-42,compare)),15,v.immediate?"First close":(matched?"Match":"Reference"),"middle",12);
 for(let k=rows.length-1;k>=0;k--){
  const r=rows[k],a=curves[k];
  const point=i=>x(a.x[i]).toFixed(2)+","+y(a.y[i]).toFixed(2);
  const line=(start,end,dash)=>{
   if(start>=end)return "";
   let d="M"+point(start);
   for(let i=start+1;i<=end;i++)d+=" L"+point(i);
   return '<path fill="none" d="'+d+'" stroke="'+colors[k]+'" stroke-width="'+(k?1.8:2.8)+'" stroke-linejoin="round" stroke-dasharray="'+dash+'"/>';
  };
  svg+='<g id="trace'+k+'" data-shift="'+a.shift+'" style="display:'+(hidden.has(k)?"none":"inline")+'">'
       +line(forward?r.i:0,r.i,"")+line(r.i,r.j,"5 3")
       +'<circle cx="'+x(a.x[r.i])+'" cy="'+y(a.y[r.i])+'" r="4.2" stroke="white" stroke-width="1.3" fill="'+colors[k]+'"/></g>';
 }
 element.innerHTML=svg;
 const body=el("legend").tBodies[0],moves=el("moves").tBodies[0];
 body.replaceChildren();moves.replaceChildren();
 for(let k=0;k<rows.length;k++){
  const r=rows[k],tr=body.insertRow();
  tr.style.color=colors[k];tr.dataset.current=String(!k);
  const b=document.createElement("button");
  b.textContent=r.anchor;
  b.setAttribute("aria-pressed",String(!hidden.has(k)));
  b.setAttribute("aria-label","Toggle "+(k?"historical":"reference")+" path from "+r.anchor);
  b.onclick=()=>{
   const z=el("trace"+k);
   if(hidden.has(k))hidden.delete(k);else hidden.add(k);
   z.style.display=hidden.has(k)?"none":"inline";
   b.setAttribute("aria-pressed",String(!hidden.has(k)))
  };
  const tag=tr.insertCell();tag.append(b);
  const delta=curves[k].shift;
  if(delta){
   const d=document.createElement("span");d.className="shift";
   d.textContent=(delta>0?"+":"")+delta+"d shift";tag.append(d)
  }
  tr.insertCell().innerHTML=(v.immediate?"":"<span>"+r.start+" → </span>")+'<span class="match">'+r.match+"</span>";
  tr.insertCell().textContent=r.last;
  if(k){
   const mr=moves.insertRow();mr.style.color=colors[k];
   mr.insertCell().textContent=r.match;
   for(const a of r.moves)mr.insertCell().textContent=(a>0?"+":"")+a.toFixed(v.unit==="bp"?1:2);
  }
 }
}
function render(v){
 if(!current||v.id!==current.id)hidden.clear();
 current=v;
 choose("clock",clocks,v.clock);
 const same=views.filter(q=>q.clock===v.clock);
 choose("basis",[...new Set(same.map(q=>q.basis))],v.basis);
 const subset=same.filter(q=>q.basis===v.basis);
 choose("asset",[...new Set(subset.map(q=>q.asset))].sort(),v.asset);
 el("part").textContent=v.part+" / "+v.pages;
 el("back").disabled=v.part===1;
 el("next").disabled=v.part===v.pages;
 el("title").textContent=v.asset+" · "+v.clock;
 el("subtitle").textContent=v.basis+"  ·  "+v.n+" complete historical windows · "+v.disjoint+" nonoverlapping";
 let caveat=v.asset==="USH_DOW_D"?"One interrupted term. The Dow predecessor includes railways and Saturday sessions.":(["HYG","LQD"].includes(v.asset)?"ETF price only. Rates exposure is included and cash distributions are excluded.":"");
 if(v.disjoint<5)caveat+=" Narrative only. Fewer than five nonoverlapping prior windows.";
 el("caveat").textContent=caveat;el("caveat").hidden=!caveat;
 draw();
}
el("matched").onclick=()=>{matched=true;draw()};
el("elapsed").onclick=()=>{matched=false;draw()};
el("zoom").onclick=()=>{zoomed=!zoomed;draw()};
window.addEventListener("resize",()=>{if(current)draw()});
for(const k of ["clock","basis","asset"])el(k).addEventListener("change",selection);
el("back").onclick=()=>step(-1);el("next").onclick=()=>step(1);
function fromURL(){render(views.find(v=>v.id===location.hash.slice(1))||views.find(v=>v.id===model.initial)||views[0])}
window.addEventListener("hashchange",fromURL);fromURL();
</script>
</body></html>
'''


BANKS = ("Fed","ECB","BoE","BoJ","RBA","BoC")
EVENTS = ("first_hike","first_cut","hawkish")
LABELS = EVENT_NAMES


def _period(start,end):
    months = (end.year-start.year)*12+end.month-start.month
    if start+pd.DateOffset(months=months)>end:
        months -= 1
    return months,(end-(start+pd.DateOffset(months=months))).days


def _filter(history,coverage,series,today):
    """Both paths need an observed start and an unbroken event-to-match history."""
    kept,reasons = [],{}
    for idx,r in enumerate(history.itertuples(index=False)):
        s = series[r.asset]
        def observed(day,last):
            begin = s.dates.searchsorted(day,side="right")
            return (begin<=last and (s.dates[begin]-day).days<=7
                    and s.segment[begin]==s.segment[last] and s.price[begin]!=0)
        if r.is_current:
            reason = "reference_only"
        elif pd.isna(r.current_anchor):
            reason = "no_current_anchor"
        elif not observed(r.anchor_date,s.dates.get_loc(r.through_60)):
            reason = "missing_history_from_event"
        else:
            p = s.dates.searchsorted(r.current_anchor,side="right")
            q = min(p+max(HORIZONS),len(s.dates)-1) if r.basis=="event" else len(s.dates)-1
            if not observed(r.current_anchor,q) or (r.basis!="event" and (today-s.dates[q]).days>7):
                reason = "missing_reference_path"
            else:
                kept.append(idx)
                continue
        key = (r.clock,r.event,r.anchor_date,r.basis)
        reasons.setdefault(key,{}).setdefault(reason,[]).append(r.asset)
    coverage = coverage.copy()
    keys = ["clock","event","anchor_date","basis"]
    index = list(coverage[keys].itertuples(index=False,name=None))
    assert len(index)==len(set(index))
    for reason in sorted({item for row in reasons.values() for item in row}):
        coverage[reason] = [" ".join(reasons.get(k,{}).get(reason,[])) for k in index]
    return history.iloc[kept].copy().reset_index(drop=True),coverage


def _overlays(target,history,series,summary):
    model,links = chart_data(history,series,summary)
    names = {v["id"]:v for v in model["views"]}
    assert len(names)==len(model["views"]) and len(names)>0
    assert all(1<=len(v["past"])<=PAGE_SIZE for v in model["views"])
    assert all(p["j"]-p["i"]==max(HORIZONS) for v in model["views"] for p in v["past"])
    featured = ["-".join(tags)+"-1" for tags in SELECT]
    model["initial"] = next((x for x in featured if x in names),model["views"][0]["id"])
    text = json.dumps(model,separators=(",",":"),allow_nan=False).replace("<","\\u003c")
    page = PAGE.replace("__DATA__",text)
    (target/"event_paths.html").write_text(page,encoding="utf8")
    charts = target/"event_charts"
    charts.mkdir(exist_ok=True)
    gallery = ["## Selected overlays","",
               "Each preview shows at most five earlier episodes. The offline file includes every page. "
               "Select the same clock and market to inspect earlier matches.",""]
    for slug in featured:
        if slug not in names:
            continue
        view = names[slug]
        path = charts/(slug+".png")
        _preview(model,view,path)
        gallery += ["### "+view["clock"]+" · "+view["asset"],"",
                    "!["+view["clock"]+" overlay](event_charts/"+path.name+")",""]
    return links,"\n".join(gallery)


def finish(panels,target,events,banks,history,coverage,today,series,summarize):
    """Finalize complete comparison sets, outcomes and overlays together."""
    history,coverage = _filter(history,coverage,series,today)
    summary = summarize(history)
    links,gallery = _overlays(target,history,series,summary)
    group = ["clock","event","cohort","basis","asset"]
    key = group+["anchor_date","end_date"]
    history = history.merge(links[key+["chart_id","slot","start_date"]],on=key,validate="one_to_one")
    summary = summary.merge(links[group+["url"]].drop_duplicates(group),on=group,validate="one_to_one")
    assert len(history)==len(links)==summary.n.sum()
    for name,frame in [("event_inventory",events),("event_alignment",coverage),("event_time",history),
                       ("event_summary",summary),("event_chart_map",links)]:
        frame.to_csv(target/(name+".csv"),index=False,date_format="%Y-%m-%d",
                     float_format="%.10g",lineterminator="\n")
    md = report(events,banks,history,summary,today,panels)
    md = md.replace("## Where each clock starts",
                    "[Download all overlays](event_paths.html) · [Chart map](event_chart_map.csv) · "
                    "[Selected charts](#selected-overlays)\n\n"
                    "Open the downloaded HTML file locally. Choose the clock, alignment, market and page. "
                    "The chart map gives each comparison a page and slot. **Matched close** sets each move "
                    "to zero at its comparison close and shifts each path by the difference in elapsed calendar "
                    "days. The dots coincide at the current event’s age. Dashed lines show subsequent closes. "
                    "**Zoom forward** isolates the continuation. **Event time** keeps original day counts and "
                    "measures change from the first full close after each event. The immediate panel uses "
                    "that first close as its comparison and reports the actual observed end date. "
                    "One month equals 365.2425 / 12 days. All legend dates and tabulated moves are unchanged.\\n\\n"
                    "## Where each clock starts")
    (target/"event_time.md").write_text(md+"\n"+gallery,encoding="utf8")
    return history


def _fmt(x,unit="%"):
    return (f"{x:+.1f}" if unit=="bp" else f"{x:+.2f}%").replace("-","−")


def report(events,banks,history,summary,today,panels):
    latest = events[events.is_current].set_index(["clock","event"])
    indexed = summary.set_index(["clock","event","cohort","basis","asset"])

    def cell(bank,kind,cohort="policy",basis="elapsed_days",asset="SPX"):
        key = (bank,kind,cohort,basis,asset)
        return indexed.loc[key] if key in indexed.index else None

    def title(bank,kind,cohort):
        if bank!="US":
            return bank+" "+LABELS[kind]
        return {"first":"First addresses","return":"Repeat addresses","increase":"Tariff increases"}[cohort]

    def numbers(row,prefix="median_"):
        return " | ".join(_fmt(row[prefix+str(h)]) for h in HORIZONS)

    def age(bank,kind):
        if (bank,kind) not in latest.index:
            return "—"
        r = latest.loc[(bank,kind)]
        return f"{_date(r.anchor_date)} · {int(r.age_days)}d"

    def move20(row):
        return "—" if row is None else f"[{_fmt(row.median_20,row.unit)} ({int(row.n)})]({row.url})"

    def table_line(label,r):
        if r is None:
            return f"| {label} | — | — | — | — | — | — | — |"
        mark = "*" if r.n_nonoverlap<5 else ""
        return (f"| [{label}]({r.url}) | {int(r.n)} / {int(r.n_nonoverlap)}{mark} | {numbers(r)} | "
                f"{int(r.up_20)} / {int(r.down_20)} / {int(r.flat_20)} |")

    fed = cell("Fed","first_hike")
    repeat = cell("US","inauguration","return")
    duty = cell("US","tariff","increase")
    current = latest.loc[("US","inauguration")]
    months,days = _period(current.anchor_date,today)
    lines = ["# Policy and political clocks",""]
    if fed is not None and repeat is not None:
        lines += [
            f"**At the current age of the Fed hiking cycle, SPX rose in {int(fed.up_20)} of {int(fed.n)} "
            f"prior windows over the following 20 sessions.** The median was {_fmt(fed.median_20)} "
            f"and the range was {_fmt(fed.min_20)} to {_fmt(fed.max_20)}. "
            f"At the same age after repeat inaugural addresses, the count was {int(repeat.up_20)} of {int(repeat.n)}, "
            f"with a median of {_fmt(repeat.median_20)}. The interrupted presidency has a separate comparison below.",""]
    lines += [
        f"Through the US equity close on {_date(today)}. Two clocks can point to the same date. "
        "These selected episodes provide no estimate of forecast accuracy.","",
        "[All events and sources](event_inventory.csv) · [Age matches and exclusions](event_alignment.csv) · "
        "[Market moves and end dates](event_time.csv) · [Medians, ranges and sign counts](event_summary.csv)","",
        "## Where each clock starts","",
        "Dates are effective dates. Ages use calendar days. A cut clock keeps running when the bank starts hiking. "
        "A dash means the current uninterrupted policy record contains no qualifying move of that kind.","",
        "| Bank | First hike | First cut | Hawkish turn | Source coverage |",
        "|---|---|---|---|---|"]
    for row in banks.itertuples():
        clocks = " | ".join(age(row.bank,k) for k in EVENTS)
        lines.append(f"| {row.bank} | {clocks} | [{_date(row.first)} to {_date(row.last)}]({row.source}) |")
    same = [b for b in BANKS if (b,"hawkish") in latest.index and age(b,"first_hike")==age(b,"hawkish")]
    if same:
        lines += ["","The latest hike and hawkish turn share an anchor for "+", ".join(same)+
                  ". Their histories overlap. Count each shared episode once."]
    lines += ["","## SPX at the same age","",
              "The matched dates use elapsed calendar days. The second count retains the earliest window "
              "then skips all overlapping 60-session intervals in that row. Medians use every complete window. "
              "An asterisk flags fewer than five nonoverlapping windows, **narrative only**. "
              "Other rows also have small and correlated samples.","",
              "| Clock | All / disjoint | +5 | +10 | +20 | +30 | +60 | Up / down / flat at +20 |",
              "|---|---:|---:|---:|---:|---:|---:|---:|"]
    groups = [(b,e,"policy") for b in BANKS for e in EVENTS]
    groups.extend([("US","inauguration","first"),("US","inauguration","return"),("US","tariff","increase")])
    for bank,kind,cohort in groups:
        lines.append(table_line(title(bank,kind,cohort),cell(bank,kind,cohort)))
    lines += ["","## What happened across markets","",
              "Each cell gives the next 20-session median and the number of complete windows in parentheses. "
              "Yields are in bp. Currency pairs rise when the first currency strengthens. LQD and HYG are "
              "investment-grade and high-yield ETF price moves. They include rates exposure and exclude "
              "reinvested distributions. [Credit source restrictions](../credit_notes.md) apply to the separate "
              "corporate spread histories.","",
              "| Clock | LQD | HYG | US 2Y | US 10Y | EURUSD | USDJPY |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for bank,kind,cohort in groups:
        cells = [move20(cell(bank,kind,cohort,asset=k)) for k in ("LQD","HYG","US2Y","US10Y","EURUSD","USDJPY")]
        lines.append(f"| {title(bank,kind,cohort)} | "+" | ".join(cells)+" |")
    lines += ["","## US presidential terms","",
              f"The [inaugural address register]({current.source}) dates {current.description}’s "
              f"latest address to {_date(current.anchor_date)}. The two clocks advance each previous date by "
              f"{int(current.age_days)} calendar days or by {months} whole months and {days} residual days. "
              "A public address can fall after the oath. Presidents who took office by succession can have "
              "their first recorded address later.","",
              "| SPX cohort | All / disjoint | +5 | +10 | +20 | +30 | +60 | Up / down / flat at +20 |",
              "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for cohort in ("return","first"):
        for basis,label in (("elapsed_days","days"),("calendar_age","months and days")):
            lines.append(table_line(f"{cohort.title()} · {label}",cell("US","inauguration",cohort,basis)))
    lines += ["","### Returning after another president",""]
    interrupted = events[events.interrupted & ~events.is_current]
    exact = history[history.asset.eq("USH_DOW_D")]
    lines += [f"**Narrative only.** The register contains {len(interrupted)} earlier return after an intervening president. "
              "The [linked Dow predecessor](../phase2/us_sources.md) includes railways and Saturday sessions. "
              "It has a different constituent mix from the industrial average. "
              "The alignments below describe the same historical presidency.",""]
    if exact.empty:
        lines.append("No complete historical window in the available predecessor file.")
    else:
        lines += ["| President | Address | Alignment | Matched close | +5 | +10 | +20 | +30 | +60 |",
                  "|---|---|---|---|---:|---:|---:|---:|---:|"]
        for _,r in exact.iterrows():
            person = interrupted.loc[interrupted.anchor_date.eq(r.anchor_date),"description"].iloc[0]
            desc = "Days" if r.basis=="interrupted_days" else "Months and days"
            lines.append(f"| {person} | {_date(r.anchor_date)} | [{desc}](event_paths.html#{r.chart_id}) | {_date(r.end_date)} | {numbers(r,'next_')} |")
    lines += ["","### Earlier repeat addresses with an SPX match","",
              "| President | Address | Elapsed-day close | Calendar-age close | +5 | +10 | +20 | +30 | +60 |",
              "|---|---|---|---|---:|---:|---:|---:|---:|"]
    spx = history[(history.event=="inauguration") & (history.cohort=="return") & (history.asset=="SPX")]
    calendar = spx[spx.basis=="calendar_age"].set_index("anchor_date")
    for _,r in spx[spx.basis=="elapsed_days"].iterrows():
        person = events.loc[events.anchor_date.eq(r.anchor_date) & events.event.eq("inauguration"),"description"].iloc[0]
        other = _date(calendar.loc[r.anchor_date,"end_date"]) if r.anchor_date in calendar.index else "—"
        lines.append(f"| {person} | {_date(r.anchor_date)} | [{_date(r.end_date)}](event_paths.html#{r.chart_id}) | {other} | {numbers(r,'next_')} |")
    lines += ["","Moves in this table start at the elapsed-day close. Both alignments appear in the market file.",
              "","## US tariff increases on Chinese imports",""]
    tariffs = events[events.event=="tariff"].sort_values("anchor_date")
    recent = tariffs.iloc[-1]
    lines += [f"The most recent selected duties took effect on {_date(recent.anchor_date)}, {int(recent.age_days)} days before the cutoff. "
              f"The [PIIE timeline]({tariffs.iloc[0].source}) and [subsequent duty chronology]({recent.source}) "
              f"supply {len(tariffs)} selected increases. These dates track duties taking effect. "
              "Announcements may have preceded them. The list omits reductions, exemptions and other countries.",""]
    if duty is not None:
        lines += [f"**Narrative only.** Of {int(duty.n)} complete SPX windows at this age, "
                  f"{int(duty.n_nonoverlap)} do not overlap. A later increase can fall between the original "
                  "date and its matched close. The final column counts those increases.","",
                  "| Implementation | Matched close | +5 | +10 | +20 | +30 | +60 | Later increases |",
                  "|---|---|---:|---:|---:|---:|---:|---:|"]
        for _,r in history[(history.event=="tariff") & (history.basis=="elapsed_days") & (history.asset=="SPX")].iterrows():
            lines.append(f"| {_date(r.anchor_date)} | [{_date(r.end_date)}](event_paths.html#{r.chart_id}) | {numbers(r,'next_')} | {r.later_same_events} |")
    lines += ["","## Immediately after implementation","",
              "This separate panel begins at the first full close after each event. Each past event needs all 60 "
              "subsequent sessions. The current anchor is reserved for the comparison path.","",
              "| Clock | SPX +20 | HYG +20 | US 2Y +20 | US 10Y +20 | DXY +20 |",
              "|---|---:|---:|---:|---:|---:|"]
    for bank,kind,cohort in groups:
        cells = [move20(cell(bank,kind,cohort,"event",k)) for k in ("SPX","HYG","US2Y","US10Y","DXY")]
        lines.append(f"| {title(bank,kind,cohort)} | "+" | ".join(cells)+" |")
    lines += ["","## Construction","",
              "- A first hike or cut requires a preceding move. The new move must reverse its direction or follow "
              "a pause of at least 180 calendar days. A hawkish turn is the first cumulative rise of 25 bp or "
              "more from the target after the latest cut. Each cut resets that reference. Delivered changes "
              "can lag guidance or market repricing. No future decision confirms an earlier date.",
              "- [Fed and ECB dates](../backdrop_notes.md) use the funds target, later its upper bound, and the "
              "ECB deposit rate. The [Fed archive](https://www.federalreserve.gov/monetarypolicy/openmarket_archive.htm) "
              "predates systematic announcements. Changes in the ECB corridor can create mechanical turns. "
              "No historical proxy rate creates an event.",
              "- [BIS records](https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip) use the UK repo rate then Bank Rate, "
              "Canada’s overnight target from the first full month under the midpoint convention, and the Japanese "
              "short rate or target midpoint. A gap over 14 days resets the series. Its first restored level is a seed. "
              "The [RBA](https://www.rba.gov.au/statistics/cash-rate/) supplies effective cash targets, initially "
              "the midpoint of a range. Each clock is limited to the reported coverage above. More recent decisions "
              "may be absent when a source lags.",
              "- The matched-age endpoint is the last observed close on or before the anniversary. For an immediate "
              "window it is the first close strictly after the event date. Reject a shift of more than seven days. "
              "Each asset uses its own calendar. Session gaps over 14 days invalidate the entire forward window, "
              "or over seven for the Dow predecessor. Incomplete paths from the event to the comparison date "
              "also drop out. Every retained row has all five horizons. Small samples "
              "and overlapping dates can make medians unstable.",
              "- The market file uses `anchor_date` for the original event, `align_date` for the target, "
              "`end_date` for the observed starting close and `through_*` for the end of each move. "
              "`later_same_events` counts subsequent starts of that clock by the target date. Such starts "
              "remain in the history. Baselines and outcomes are historical observation dates. Assets close "
              "and publish at different times. These comparisons do not imply executable timing or causation.",""]
    return "\n".join(lines)
