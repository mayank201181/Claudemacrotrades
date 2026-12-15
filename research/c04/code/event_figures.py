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


def _preview(model,view,path):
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
        fig.text(.06,.875,"Change from the first observed close ("+view["unit"]+")",fontsize=10,color="#37536e")
        paths = [view["current"]]+view["past"]
        for k,trace in reversed(list(enumerate(paths))):
            days,values = model["traces"][trace["key"]]
            i,j = trace["i"],trace["j"]
            x = np.array(days[:j+1])/MONTH_DAYS
            y = np.array(values[:j+1])
            if k==0:
                ax.axvline(x[i],color="#7b899a",lw=1.2,dashes=(3,3))
            ax.plot(x[:i+1],y[:i+1],lw=2.6 if k==0 else 1.6,color=COLORS[k])
            ax.plot(x[i:],y[i:],lw=2.2 if k==0 else 1.5,color=COLORS[k],dashes=(4,2))
            ax.scatter([x[i]],[y[i]],s=29,color=COLORS[k],edgecolor="white",zorder=6)
        ax.axhline(0,color="#8696a6",linewidth=.7)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=6,min_n_ticks=3))
        ax.yaxis.set_major_locator(MaxNLocator(nbins=6))
        ax.set_xlim(left=0)
        ax.set_xlabel("Months since event")
        ax.spines[["top","right"]].set_visible(False)
        ax.grid(axis="y",color="#dae3ec",linewidth=.6)
        ax.set_axisbelow(True)
        for x,label in ((.06,"Event date"),(.278,"Observed start → match"),(.78,"Through")):
            fig.text(x,.432,label,fontsize=10.5,weight="bold")
        for k,row in enumerate(paths):
            z=.397-k*.053
            fig.text(.06,z,row["anchor"],color=COLORS[k],fontsize=10,weight="bold")
            fig.text(.278,z,row["start"]+" → "+row["match"],color=COLORS[k],fontsize=10)
            fig.text(.78,z,row["last"],color=COLORS[k],fontsize=10)
        fig.text(.06,.087,"Navy shows the current period. Dots mark the comparison closes.",fontsize=9.8)
        fig.text(.06,.062,"Dashed paths extend for 60 observed sessions. No dates are filled.",fontsize=9.8)
        note = ("Railway-inclusive Dow predecessor. Saturday sessions included." if view["asset"]=="USH_DOW_D"
                else "The x-axis starts on the event date. One month equals 365.2425 / 12 days.")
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
@media(max-width:480px){td,th{padding:7px 2px}#legend td:nth-child(2){white-space:normal}#legend td:nth-child(2) span{display:block}}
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
<h2 id="unit"></h2>
<svg id="plot" viewBox="0 0 540 352" role="img" aria-label="Observed market paths from the event, with follow-through"></svg>
<p id="detail"></p>
<p id="caveat" hidden></p>
<div class="scroll"><table id="legend"><thead><tr><th>Event</th><th>Start → match</th><th>Through</th></tr></thead><tbody></tbody></table></div>
<p class="sub">Navy marks the current period. Dots mark comparison closes. Dashed lines show later observations. Tap an event date to toggle its path.</p>
<h2>Changes after each historical match</h2>
<div class="scroll"><table id="moves"><thead><tr><th>Match</th><th>+5</th><th>+10</th><th>+20</th><th>+30</th><th>+60</th></tr></thead><tbody></tbody></table></div>
<p class="sub" id="units"></p>
<p class="sub">The axis starts at the actual event. Days are divided by 365.2425 / 12 for the display. Paths begin at the first observed close after the event. Only observed sessions enter. A holiday may move a dot a few days before the nominal age.</p>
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
function render(v){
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
 el("unit").textContent="Change from the first observed close ("+v.unit+")";
 el("units").textContent=(v.unit==="bp"?"Values are yield changes in bp.":"Values are percentage changes in the quoted asset.")+" Horizons count observed sessions after the match.";
 el("detail").textContent=(v.immediate?
 "The comparison starts at each first complete close after the event. The current trace stops at its latest available close or session 60.":
 "The vertical line marks the current comparison close. Each historical path continues for 60 sessions after its own marked close.");
 let caveat=v.asset==="USH_DOW_D"?"One interrupted term. The Dow predecessor includes railways and Saturday sessions.":(["HYG","LQD"].includes(v.asset)?"ETF price only. Rates exposure is included and cash distributions are excluded.":"");
 if(v.disjoint<5)caveat+=" Narrative only. Fewer than five nonoverlapping prior windows.";
 el("caveat").textContent=caveat;el("caveat").hidden=!caveat;
 const rows=[v.current,...v.past];
 let maxX=0,minY=0,maxY=0;
 for(const r of rows){
  const [x,y]=model.traces[r.key];
  maxX=Math.max(maxX,x[r.j]/model.month_days);
  for(let i=0;i<=r.j;i++){minY=Math.min(minY,y[i]);maxY=Math.max(maxY,y[i])}
 }
 const pad=.1*(maxY-minY||1); minY-=pad;maxY+=pad;
 const x=t=>67+460*t/maxX,y=t=>17+270*(maxY-t)/(maxY-minY);
 const axis=(a,b,c,d,color,dash="")=>'<line x1="'+a+'" y1="'+b+'" x2="'+c+'" y2="'+d+'" stroke="'+color+'" stroke-dasharray="'+dash+'"/>';
 const label=(a,b,t,anchor="middle")=>'<text x="'+a+'" y="'+b+'" text-anchor="'+anchor+'" font-size="17" fill="#37536e">'+t+'</text>';
 let svg="";
 const stepY=(maxY-minY)/5,precision=stepY<.1?2:stepY<1?1:0;
 for(let n=0;n<=5;n++){
  let t=minY+n*stepY;
  svg+=axis(67,y(t),527,y(t),"#d4dfe8")+label(59,y(t)+6,t.toFixed(precision),"end");
 }
 svg+=axis(67,17,67,287,"#8296a9")+axis(67,y(0),527,y(0),"#8296a9");
 const interval=[.25,.5,1,2,3,4,6,12,18,24,36,48,60].find(z=>z>=maxX/6)||Math.ceil(maxX/5);
 for(let t=0;t<maxX*1.001;t+=interval){svg+=label(x(t),313,String(t))}
 svg+=label(297,343,"Months since event");
 const compare=x(model.traces[v.current.key][0][v.current.i]/model.month_days);
 svg+=axis(compare,17,compare,287,"#4a637d","5 4");
 for(let k=rows.length-1;k>=0;k--){
  let r=rows[k], [dx,dy]=model.traces[r.key];
  const point=i=>x(dx[i]/model.month_days).toFixed(2)+","+y(dy[i]).toFixed(2);
  const line=(a,b,dash)=>{
   let d="M"+point(a);
   for(let i=a+1;i<=b;i++)d+=" L"+point(i);
   return '<path fill="none" d="'+d+'" stroke="'+colors[k]+'" stroke-width="'+(k?2.05:3.2)+'" stroke-linejoin="round" stroke-dasharray="'+dash+'"/>';
  };
  svg+='<g id="trace'+k+'">'+line(0,r.i,"")+line(r.i,r.j,"5 3")
       +'<circle cx="'+x(dx[r.i]/model.month_days)+'" cy="'+y(dy[r.i])+'" r="4.6" stroke="white" stroke-width="1.5" fill="'+colors[k]+'"/></g>';
 }
 el("plot").innerHTML=svg;
 const body=el("legend").tBodies[0],moves=el("moves").tBodies[0];
 body.replaceChildren();moves.replaceChildren();
 for(let k=0;k<rows.length;k++){
  const r=rows[k],tr=body.insertRow();
  tr.style.color=colors[k];
  const b=document.createElement("button");
  b.textContent=r.anchor;
  b.setAttribute("aria-pressed","true");
  b.onclick=()=>{const z=el("trace"+k);z.style.display=z.style.display==="none"?"":"none";b.setAttribute("aria-pressed",String(z.style.display!=="none"))};
  tr.insertCell().append(b);
  tr.insertCell().innerHTML="<span>"+r.start+" → </span>"+r.match;
  tr.insertCell().textContent=r.last;
  if(k){
   const mr=moves.insertRow();mr.style.color=colors[k];
   mr.insertCell().textContent=r.match;
   for(const a of r.moves)mr.insertCell().textContent=(a>0?"+":"")+a.toFixed(v.unit==="bp"?1:2);
  }
 }
}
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
                    "The chart map gives each comparison a page and slot. All overlays start at event time zero. "
                    "The first full close after the event sets the baseline. The dots mark the comparison dates "
                    "and the dashed lines trace the following sessions. The display converts calendar days to "
                    "months using 365.2425 / 12. The actual dates govern alignment.\n\n"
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
