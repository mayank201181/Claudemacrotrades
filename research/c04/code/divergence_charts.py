"""Dated event-time overlays for the three legs of each divergence occurrence.

Level paths stop before a roll or gap. The second view compares the last
30 independent within-window measurements and the event window itself,
without treating different futures deliveries as one continuous price.
All public traces contain relative changes, never vendor price levels.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import json
import math

import numpy as np
import pandas as pd


BEFORE, AFTER = 30, 60
MONTH = 365.2425 / 12
COLOR = {"ink": "#142d45", "today": "#155fb7", "past": "#097a6e",
         "after": "#bd521c", "muted": "#526a7c", "grid": "#d9e3ea"}
NAMES = {"trigger": "Screen match", "near_miss": "Near miss",
         "recent_near_miss": "Recent near miss", "cash_context": "Cash comparison"}
STEM = "divergence_paths"


def iso(date):
    return pd.Timestamp(date).date().isoformat()


def number(value):
    return round(float(value), 8) if pd.notna(value) and np.isfinite(value) else None


def quoted_cash(panel):
    """Include the additional close comparisons discussed in the note."""
    recent = panel.loc[panel.index >= panel.index[-1] - pd.Timedelta(days=14)].dropna(
        subset=["SPX_pct", "GBPUSD_pct", "EURUSD_pct"])
    if recent.empty:
        return []
    days = [recent.SPX_pct.idxmin()]
    resilient = recent.loc[(recent.GBPUSD_pct >= 0) & (recent.EURUSD_pct >= 0) & (recent.SPX_pct < 0)]
    if not resilient.empty:
        days.append(resilient.SPX_pct.idxmin())
    return list(dict.fromkeys(days))


def trace(panel, leg, i, current=False):
    """Break before invalid edges. A roll flag on day j affects j−1 to j."""
    ix = panel.index
    values = panel[leg].to_numpy()
    move = panel[leg + "_pct"].to_numpy()
    day = ix[i]
    roll = panel.roll_seen.to_numpy() if leg == "ES" else None
    start = max(i - BEFORE, 0)
    stop = i if current else min(i + AFTER, len(ix) - 1)
    # Session observations contain [session offset, calendar days, ISO date,
    # level relative to match, window move]. The prior-window view may extend
    # beyond the most recent roll when both endpoints of each window are valid.
    lb = i
    back = "complete" if start == i - BEFORE else "history starts"
    for j in range(i, start, -1):
        if (ix[j] - ix[j - 1]).days > 7:
            back = "gap before " + iso(ix[j])
            break
        lb = j - 1
    left, right = lb, stop
    reason = "latest" if current else ("complete" if stop == i + AFTER else "sample ends")
    has_anchor = np.isfinite(values[i]) and values[i] > 0
    if not has_anchor:
        left = right = i
        back = reason = "no verified anchor"
    else:
        for j in range(i, lb, -1):
            if roll is not None and roll[j]:
                back = "roll on " + iso(ix[j])
                left = j
                break
            if not np.isfinite(values[j-1]):
                back = "missing " + iso(ix[j-1])
                left = j
                break
        for j in range(i+1, stop+1):
            if (ix[j] - ix[j-1]).days > 7:
                reason = "gap before " + iso(ix[j])
            elif roll is not None and roll[j]:
                reason = "roll on " + iso(ix[j])
            elif not np.isfinite(values[j]):
                reason = "missing " + iso(ix[j])
            else:
                continue
            right = j-1
            break
    points = []
    for j in range(lb, right + 1):
        pct = number(100 * (values[j] / values[i] - 1)) if j >= left and has_anchor else None
        points.append([j - i, (ix[j] - day).days, iso(ix[j]), pct, number(move[j]) if j <= i else None])
    return dict(asset=leg, start=iso(ix[left]), context_start=iso(ix[lb]), match=iso(day),
                end=iso(ix[right]), back=i-left, forward=right-i, days=(ix[right]-day).days,
                before_reason=back, after_reason=reason, pct=number(move[i]),
                sd=number(panel[leg+"_sd"].iloc[i]), points=points)


def _check(row, historical, h):
    field = {"GBPUSD":"gbpusd", "EURUSD":"eurusd"}.get(historical["asset"], "equity")
    ledger = row[f"{field}_{h}_pct"]
    observed = next((p for p in historical["points"] if p[0] == h), None)
    if pd.isna(ledger):
        if observed is not None and observed[3] is not None:
            raise ValueError("Path crosses an excluded ledger horizon")
        return
    if (observed is None or observed[2] != iso(row[f"date_{h}"])
            or not math.isclose(ledger, observed[3], rel_tol=1e-8, abs_tol=1e-7)):
        raise ValueError(f"Path disagrees with {field} {h} at {historical['match']}")


def model(target, cutoff):
    from divergence import LABELS, CLOCKS, HORIZONS, _episodes, _expiry_date
    folder = Path(target) / "divergence"
    clocks = json.loads((folder / "receipt.json").read_text())["clocks"]
    views, links, current = [], [], {}
    expected = set()
    for clock, label in LABELS.items():
        if clock not in clocks:
            continue
        frame = pd.read_csv(folder / (clock + ".csv"), index_col="date", parse_dates=["date"],
                            float_precision="round_trip")
        if frame.empty:
            continue
        ix = frame.index
        if ix[-1] > _expiry_date(cutoff, clock) or not ix.is_monotonic_increasing or not ix.is_unique:
            raise ValueError("Invalid clock dates " + clock)
        ledger = _episodes(clock, frame, cutoff).set_index("date")
        legs = [frame.columns[0], "GBPUSD", "EURUSD"]
        latest = [trace(frame, asset, len(frame)-1, True) for asset in legs]
        current[clock] = dict(label=label, hours=CLOCKS[clock], traces=latest,
                              source=str(frame.iloc[-1].get("source", legs[0])),
                              kind="Screen match" if frame.trigger.iloc[-1] else
                              ("Outside screen" if frame.complete.iloc[-1] else "Unclassified"))
        dates = set(ledger.index) - {ix[-1]}
        expected.update((clock, iso(date), asset) for date in dates for asset in legs)
        if clock == "daily":
            dates |= set(quoted_cash(frame)) - {ix[-1]}
        for day in sorted(dates, reverse=True):
            present = day in ledger.index
            kind = ledger.at[day, "kind"] if present else "cash_context"
            event_id = f"{clock}-{iso(day)}"
            i = ix.get_loc(day)
            past = [trace(frame, asset, i) for asset in legs]
            views.append(dict(id=event_id, clock=clock, kind=kind, date=iso(day), traces=past,
                              source=str(frame.iloc[i].get("source", legs[0]))))
            for p, q in zip(past, latest):
                if present:
                    for h in HORIZONS:
                        _check(ledger.loc[day], p, h)
                chart_id = event_id + "-" + p["asset"]
                links.append(dict(chart_id=chart_id, clock=clock, window=CLOCKS[clock], kind=kind,
                                  in_episode_ledger=present, asset=p["asset"], date=iso(day),
                                  current_start=q["start"], current_end=q["match"],
                                  current_sessions=q["back"], current_status=q["before_reason"],
                                  start_date=p["start"], match_date=p["match"], through_60=p["end"],
                                  before_sessions=p["back"], forward_sessions=p["forward"],
                                  forward_days=p["days"], forward_months=p["days"]/MONTH,
                                  context_start=p["context_start"], current_context_start=q["context_start"],
                                  prior_status=p["before_reason"], forward_status=p["after_reason"],
                                  url=f"{STEM}.html#{chart_id}"))
    coverage = {(v["clock"], v["date"], v["asset"]) for v in links if v["in_episode_ledger"]}
    if coverage != expected or len(set(v["chart_id"] for v in links)) != len(links):
        raise ValueError("Incomplete or duplicate divergence map")
    # Most recent qualifying overnight event first. Never relabel a near miss.
    selected = next((v for v in views if v["kind"] == "trigger"), views[0] if views else None)
    default = selected["id"] if selected else ""
    return dict(views=views, latest=current, default=default, names=NAMES, month=MONTH,
                asof=cutoff.isoformat(), context=BEFORE), pd.DataFrame(links)


def _caption(p):
    return "—" if p["pct"] is None else f"{p['pct']:+.2f}%"


def preview(data, file):
    """Three aligned charts for the most recent match on the first available clock."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator
    fig = plt.figure(figsize=(6.6, 10.4), facecolor="white")
    if not data["views"]:
        fig.text(.07, .9, "No historical divergence to display", color=COLOR["ink"], fontsize=14)
        fig.savefig(file, dpi=165)
        plt.close(fig)
        return
    event = next(v for v in data["views"] if v["id"] == data["default"])
    now = data["latest"][event["clock"]]
    today = now["traces"]
    past = event["traces"]
    fig.text(.055, .952, now["label"], size=21, weight="bold", color=COLOR["ink"])
    fig.text(.055, .918, f'{now["hours"]} New York   ·   {NAMES[event["kind"]]}', size=12, color=COLOR["muted"])
    fig.text(.055, .874, "Latest", color=COLOR["today"], weight="bold", size=11)
    fig.text(.26, .874, f'{today[0]["start"]}  →  {today[0]["match"]}', color=COLOR["today"], size=11)
    fig.text(.055, .847, "Earlier", color=COLOR["past"], weight="bold", size=11)
    fig.text(.26, .847, f'{past[0]["start"]}  →  {event["date"]}', color=COLOR["past"], size=11)
    fig.text(.055, .820, "After", color=COLOR["after"], weight="bold", size=11)
    fig.text(.26, .820, "From the earlier match to each end date below", color=COLOR["after"], size=10)
    all_days = [x[1] for p in today + past for x in p["points"] if x[3] is not None]
    low, high = min(all_days + [-1]), max(all_days + [1])
    # Day-space placement, converted to average months only for tick labels.
    spacing = 15 if high-low < 93 else 30
    ticks = np.arange(-4*spacing, 10*spacing, spacing)
    ticks = ticks[(ticks >= low) & (ticks <= high)]
    for slot, (p, q) in enumerate(zip(past, today)):
        y = .612 - slot * .227
        ax = fig.add_axes([.13, y, .815, .138])
        ax.set_xlim(low-1, high+1)
        ax.axvspan(0, high+1, color="#fdf4ec", zorder=-2)
        ax.axhline(0, color=COLOR["muted"], alpha=.55, lw=.65)
        ax.axvline(0, color=COLOR["ink"], alpha=.7, lw=.9, ls="--")
        for group, color, width in ((p, "past", 1.65), (q, "today", 2.35), (p, "after", 1.9)):
            points = [x for x in group["points"] if x[3] is not None and
                      (x[0] >= 0 if color == "after" else x[0] <= 0)]
            if points:
                ax.plot([x[1] for x in points], [x[3] for x in points],
                        color=COLOR[color], lw=width, solid_capstyle="round")
                ax.scatter(*[points[-1][j] for j in (1, 3)], s=18, zorder=4, color=COLOR[color])
        ax.yaxis.set_major_locator(MaxNLocator(4))
        ax.grid(axis="y", color=COLOR["grid"], lw=.6)
        ax.spines[:].set_visible(False)
        ax.set_xticks(ticks, [f"{d/MONTH:+.1f}" if d else "0" for d in ticks])
        ax.tick_params(axis="both", colors=COLOR["muted"], length=0, labelsize=10)
        fig.text(.055, y+.161, p["asset"], weight="bold", color=COLOR["ink"], size=13)
        fig.text(.365, y+.161, "Latest " + _caption(q), size=10.8, color=COLOR["today"])
        fig.text(.673, y+.161, "Earlier " + _caption(p), size=10.8, color=COLOR["past"])
        end_label = f'{p["end"]}  ·  +{p["forward"]} sessions, +{p["days"]} days'
        if p["after_reason"] != "complete":
            end_label += "  ·  " + p["after_reason"]
        fig.text(.13, y-.034, end_label, size=9.1, color=COLOR["after"])
    fig.text(.055, .080, "Months from the match  ·  0 is the end of each window", size=11.1,
             weight="bold", color=COLOR["ink"])
    fig.text(.055, .052, "Lines show % from that mark. Headings show moves inside the window.", size=9.4,
             color=COLOR["muted"])
    fig.text(.055, .030, "Dates and the other episodes are in the offline chart viewer.", size=9.4,
             color=COLOR["muted"])
    fig.savefig(file, dpi=175, facecolor="white", metadata={"Software":"C04"})
    plt.close(fig)


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:">
<title>US equities and FX · Event paths</title>
<style>
*{box-sizing:border-box}
:root{--ink:#142d45;--blue:#155fb7;--teal:#097a6e;--fire:#b04c15;--dim:#526a7c;--line:#d9e3ea}
body{font:15px/1.45 system-ui,sans-serif;font-variant-numeric:tabular-nums;margin:auto;max-width:1040px;background:#f5f8fa;color:var(--ink);padding:24px}
h1,h2,h3,p{margin:0}
h1{font-size:clamp(22px,4vw,32px);letter-spacing:-.8px}
h2{font-size:20px;letter-spacing:-.4px}
h3{font-size:19px}
header,.intro,footer{padding-block:10px}
small,.fine,summary{color:var(--dim);font-size:13px}
.controls{display:grid;grid-template-columns:minmax(185px,1fr) minmax(250px,1.6fr) max-content;gap:10px;align-items:end;margin:12px 0}
label{font-size:13px;font-weight:650}
button,select{border:1px solid #b7c7d4;border-radius:7px;font-size:15px;padding:9px;background:white;color:var(--ink);cursor:pointer}
select{display:block;width:100%;max-width:100%;margin-top:4px}
button:disabled{cursor:auto;opacity:.38}
button:hover:enabled,select:hover{border-color:var(--blue)}
button[aria-pressed=true]{background:var(--ink);color:white;border-color:var(--ink)}
nav,.line{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
nav{justify-content:space-between;margin-block:10px}
#views{display:grid;gap:14px}
.panel{border-radius:12px;border:1px solid var(--line);background:white;padding:16px;scroll-margin-top:10px}
.panel:target,.focus{border-color:var(--blue)}
.row{display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:6px}
.today{color:var(--blue)}.history{color:var(--teal)}.after{color:var(--fire)}
.mark{display:inline-block;width:18px;border-top:3px solid currentColor;margin:0 6px 4px 0}
.legend{display:flex;gap:4px 18px;flex-wrap:wrap;font-size:13px;margin:10px 0 4px}
.figure{width:100%;display:block;touch-action:pan-y}
.read{min-height:42px;font-size:13px;padding:7px 11px;border-radius:7px;background:#f4f7f9}
.warn{border-left:3px solid #d18941;padding-left:9px;margin-top:8px;font-size:13px;color:#7e3c11}
.tab{overflow-x:auto;margin-top:6px}
table{border-collapse:collapse;font-size:13px;text-align:right;width:100%;white-space:nowrap}
td,th{padding:4px 7px;border-bottom:1px solid var(--line)}
th{color:var(--dim);font-weight:600}
th:first-child,td:first-child{text-align:left}
summary{cursor:pointer;font-weight:600;margin-top:10px}
a{color:var(--blue);text-underline-offset:3px}
.note{font-size:13px;color:var(--dim);line-height:1.5;max-width:85ch}
@media(max-width:700px){
body{padding:12px}.controls{grid-template-columns:minmax(0,1fr) auto;gap:7px}.controls label:nth-child(2){grid-column:1/-1;grid-row:2}
.panel{padding:10px}.legend{display:grid;gap:2px;margin-block:7px;font-size:12.5px}
#views{gap:10px}button{font-size:14px;padding:9px 8px}
.read{font-size:12px;padding:6px}.fine{font-size:12px}
}
@media print{body{background:white;padding:0}header .controls,nav,details,.read,footer{display:none}.panel{break-inside:avoid;padding:6px}}
</style></head><body>
<header>
<h1>US equities, sterling and the euro</h1>
<div class="fine" id="stamp"></div>
<div class="controls">
<label>New York clock<select id="clock"></select></label>
<label>Earlier window<select id="date"></select></label>
<div class="line"><button id="prev">← Older</button><button id="next">Newer →</button></div>
</div>
<nav><div class="line"><button id="level" aria-pressed="true">Rebased path</button>
<button id="window" aria-pressed="false">Window moves</button></div>
<label><input type="checkbox" id="only"> Screen matches only</label></nav>
</header>
<section class="intro" aria-live="polite"><h2 id="title"></h2>
<p id="current"></p><p id="help" class="note"></p></section>
<main id="views"></main>
<footer class="note">
<p>All dates are New York end dates. Each market has its own vertical scale. Months use elapsed calendar days divided by 30.436875. Move over a line or tap to inspect the nearest dates. Session offsets count observations shared by all three legs on that clock.</p>
<p>Equity moves of −1.50σ or less with GBPUSD and EURUSD each at least −0.25σ qualify. Each σ uses the prior 63 complete windows on the same clock. Positive currency moves mean the currency strengthened against USD. Near misses and cash comparisons stay outside the counts.</p>
<p>Close paths stop at suspected ES roll discontinuities, missing anchors and gaps over seven days. The USA500 CFD has its own sample. It never fills ES. Recent episodes can share dates with the latest context. All following moves were already observed by the cutoff.</p>
</footer>
<script type="application/json" id="model">__MODEL__</script>
<script>
"use strict";
const el=id=>document.getElementById(id), data=JSON.parse(el("model").textContent),
      views=data.views, labels=data.names, current=data.latest,
      clock=el("clock"), date=el("date"), only=el("only"), plot=el("views");
const colors={today:"#155fb7",history:"#097a6e",after:"#bd521c"};
const fmt=(v,suffix="%")=>v===null?"—":(v>0?"+":"")+v.toFixed(2)+suffix;
const offset=n=>(n>0?"+":"")+n;
const opt=(k,v)=>new Option(v,k);
let field=3, active=null, options=[], selectedLeg="";
const firstClock=k=>views.filter(v=>v.clock===k && (!only.checked||v.kind==="trigger"));
function getView(id){return views.find(v=>v.id===id || id.startsWith(v.id+"-"))}
function navigate(id){
 if(location.hash.slice(1)!==id)location.hash=id;
 else route()
}
function route(){
 const hash=location.hash.slice(1), match=getView(hash)||getView(data.default);
 if(!match){plot.textContent="No earlier episodes in this sample.";return}
 selectedLeg=hash.startsWith(match.id+"-")?hash.slice(match.id.length+1):"";
 active=match;clock.value=match.clock;
 if(match.kind!=="trigger")only.checked=false;
 options=firstClock(match.clock);
 date.replaceChildren(...options.map(v=>opt(v.id,v.date+" · "+labels[v.kind])));
 date.value=match.id;
 el("prev").disabled=date.selectedIndex===options.length-1;
 el("next").disabled=date.selectedIndex===0;
 draw();
 const target=selectedLeg&&el(hash);
 if(target)target.scrollIntoView({block:"start"});
 else window.scrollTo(0,0)
}
function setBasis(value){
 field=value;
 el("window").setAttribute("aria-pressed",field===4);
 el("level").setAttribute("aria-pressed",field===3);
 draw()
}
function switchClock(){
 let choices=firstClock(clock.value);
 if(!choices.length){only.checked=false;choices=firstClock(clock.value)}
 const choice=choices.find(v=>v.kind==="trigger")||choices[0];
 if(choice)navigate(choice.id)
}
function sampleRows(t,column=field){
 return t.points.filter(r=>r[column]!==null)
}
function report(t,klass,caption,column=field){
 const begin=column===4?t.context_start:t.start;
 return '<div class="'+klass+'"><i class="mark"></i>'+caption+" "+begin+" → "+t.match+"</div>"
}
function limits(episode,today,column=field){
 const x=episode.traces.concat(today.traces).flatMap(t=>sampleRows(t,column).map(r=>r[1]));
 return [Math.min(-2,...x)-1,Math.max(0,...x)+1]
}
function rowsToday(p,q){
 const list=[];
 for(const [series,txt] of [[q,"Latest"],[p,"Earlier"]]){
  for(const a of sampleRows(series)){
   const desc=a[0]>0?"After":txt;
   list.push("<tr><td>"+desc+"</td><td>"+a[2]+"</td><td>"+offset(a[0])+
    "</td><td>"+offset(a[1])+"</td><td>"+(a[1]/data.month).toFixed(2)+"</td><td>"+fmt(a[field])+"</td></tr>")
  }
 }
 return '<details><summary>All dates and offsets</summary><div class="tab"><table><thead><tr><th>Path</th><th>Date</th><th>Session</th><th>Days</th><th>Months</th><th>Move</th></tr></thead><tbody>'+list.join("")+'</tbody></table></div></details>'
}
function graph(card,p,q,range,column=field){
 const field=column,rows=t=>sampleRows(t,column);
 const svg=card.querySelector("svg"), read=card.querySelector(".read");
 const W=Math.max(265,Math.floor(svg.getBoundingClientRect().width)),H=W<500?207:231;
 svg.setAttribute("viewBox","0 0 "+W+" "+H);
 const L=45,R=W-12,T=10,B=H-39;
 const obs=rows(p).concat(rows(q)),vals=obs.map(r=>r[field]);
 const minimum=Math.min(0,...vals),maximum=Math.max(0,...vals);
 const expand=Math.max((maximum-minimum)*.12,.035);
 const y0=minimum-expand,y1=maximum+expand;
 const x=v=>L+(v-range[0])/(range[1]-range[0])*(R-L);
 const y=v=>T+(y1-v)/(y1-y0)*(B-T);
 const txt=(u,v,s,a="middle")=>'<text x="'+u+'" y="'+v+'" text-anchor="'+a+'" fill="#526a7c" font-size="11">'+s+'</text>';
 const rule=(x1,y1,x2,y2,c,more="")=>'<line x1="'+x1+'" y1="'+y1+'" x2="'+x2+'" y2="'+y2+'" stroke="'+c+'" '+more+'></line>';
 let markup='<rect x="'+x(0)+'" width="'+(R-x(0))+'" y="'+T+'" height="'+(B-T)+'" fill="#fdf4ec"/>';
 for(let j=0;j<=4;j++){
  const t=y0+(y1-y0)*j/4;
  markup+=rule(L,y(t),R,y(t),"#e1e9ef")+txt(L-6,y(t)+4,t.toFixed(y1-y0<1?2:1),"end")
 }
 const steps=(range[1]-range[0])/(W<480?5:8);
 const spacing=[1,2,5,10,15,20,30,45,60,90,120].find(v=>v>=steps)||180;
 for(let i=Math.ceil((range[0]+1)/spacing)*spacing;i<=range[1]-1;i+=spacing){
  const scale=(i/data.month).toFixed(spacing<=5?2:1);
  const align=x(i)>W-20?"end":"middle";
  markup+=txt(x(i),B+15,i===0?"0":scale+"m",align)+txt(x(i),B+29,i===0?"match":offset(i)+"d",align)
 }
 markup+=rule(L,y(0),R,y(0),"#8295a3")+rule(x(0),T,x(0),B,"#4b6479",'stroke-dasharray="4,4"');
 function stroke(points,role){
  if(!points.length)return "";
  let d="",last=null;
  for(const r of points){
   d+=(last===null||r[0]!==last+1?"M":"L")+x(r[1]).toFixed(2)+" "+y(r[field]).toFixed(2)+" ";
   last=r[0]
  }
  const tail=points[points.length-1];
  return '<path d="'+d+'" stroke="'+colors[role]+'" fill="none" stroke-width="'+(role==="today"?2.6:2)+'" stroke-linejoin="round"/><circle cx="'+x(tail[1])+'" cy="'+y(tail[field])+'" r="3" fill="'+colors[role]+'"/>'
 }
 markup+=stroke(rows(p).filter(r=>r[0]<=0),"history");
 if(field===3 && p.forward)markup+=stroke(rows(p).filter(r=>r[0]>=0),"after");
 markup+=stroke(rows(q),"today");
 markup+='<g class="probe"></g>';
 svg.innerHTML=markup;
 function inspect(day){
  const lines=[],dots=[];
  for(const [role,t] of [["today",q],["history",p]]){
   const a=rows(t);
   if(a.length===0 || day<Math.min(...a.map(r=>r[1])) || day>Math.max(...a.map(r=>r[1])))continue;
   const r=a.reduce((u,v)=>Math.abs(u[1]-day)<=Math.abs(v[1]-day)?u:v);
   const c=r[0]>0?"after":role;
   const name={today:"Latest",history:"Earlier",after:"After"}[c];
   dots.push('<circle cx="'+x(r[1])+'" cy="'+y(r[field])+'" r="4" fill="'+colors[c]+'" stroke="white"/>');
   lines.push('<div class="'+c+'">'+name+" · "+r[2]+" · "+offset(r[1])+"d · session "+offset(r[0])+" · <b>"+fmt(r[field])+"</b></div>")
  }
  if(lines.length){
   read.innerHTML=lines.join("");
   svg.querySelector("g").innerHTML=rule(x(day),T,x(day),B,"#708698",'stroke-dasharray="2 3"')+dots.join("")
  }
 }
 svg.onpointermove=svg.onpointerdown=e=>{
  const r=svg.getBoundingClientRect();
  const px=(e.clientX-r.left)*W/r.width;
  const day=Math.round(range[0]+(px-L)*(range[1]-range[0])/(R-L));
  inspect(day)
 };
 inspect(field===3 && p.forward?p.days:0)
}
function cardFor(p,q,range){
 const node=document.createElement("article"), anchor=active.id+"-"+p.asset;
 node.id=anchor; node.className="panel"+(p.asset===selectedLeg?" focus":"");
 let extra="", warning=[];
 if(field===3){
  extra='<div class="after"><i class="mark"></i>'+(p.forward?"After "+p.match+" → "+p.end:"No later mark")+"</div>";
  if(q.before_reason!=="complete")warning.push("Latest context · "+q.before_reason);
  if(p.before_reason!=="complete")warning.push("Earlier context · "+p.before_reason);
  if(p.after_reason!=="complete")warning.push("Forward path · "+p.after_reason+" after "+p.forward+" sessions");
  if(q.back<20||p.back<20)warning.push("The second panel retains earlier within-window changes.");
 }else{
  warning.push("Only within-window moves are compared here. Select Rebased path for follow-through.")
 }
 const after=field===3&&p.forward?' · +'+p.forward+' sessions / +'+p.days+' days':'';
 node.innerHTML='<div class="row"><h3>'+p.asset+'</h3><a href="#'+anchor+'">Link to leg</a></div>'+
  '<div class="row"><span class="today">Latest '+fmt(q.pct)+' · '+fmt(q.sd,"σ")+'</span><span class="history">Earlier '+fmt(p.pct)+' · '+fmt(p.sd,"σ")+'</span></div>'+
  '<div class="legend">'+report(q,"today","Latest")+report(p,"history","Earlier")+extra+'</div>'+
  '<div class="fine">'+(field===3?"% from each window end":"% inside each window")+' · months / elapsed days'+after+'</div>'+
  '<svg class="figure" role="img" aria-label="'+p.asset+' from '+p.start+' through '+p.end+' versus '+q.match+'"></svg>'+
  '<div class="read">No verified endpoint</div>'+
  (warning.length?'<div class="warn">'+warning.join("<br>")+'</div>':"")+rowsToday(p,q);
 plot.append(node);graph(node,p,q,range);
 if(field===3 && (q.back<20||p.back<20)){
  const context=document.createElement("div");
  context.style.marginTop="12px";
  context.innerHTML='<b>Prior windows · % move inside each</b><div class="legend">'+
   report(q,"today","Latest",4)+report(p,"history","Earlier",4)+'</div>'+
   '<svg class="figure" role="img" aria-label="Prior within-window comparisons"></svg><div class="read"></div>';
  node.append(context);
  graph(context,p,q,limits(active,current[active.clock],4),4)
 }
}
function draw(){
 if(!active)return;
 const q=current[active.clock],range=limits(active,q);
 el("title").textContent=active.date+" · "+labels[active.kind];
 el("current").textContent=q.hours+" NY · Latest "+q.traces[0].match+" · "+q.kind+(q.source!==active.source?" · "+q.source+" versus "+active.source:"");
 el("help").textContent=field===3?
 "Headings show the move within each window. Lines compare successive window ends, rebased to zero on the match date. Orange shows observed follow-through for up to 60 common sessions.":
 "Each point is one window's own move. This retains earlier context across delivery changes. No price return is calculated across a roll.";
 plot.replaceChildren();
 active.traces.forEach((p,i)=>cardFor(p,q.traces[i],range))
}
for(const [key,item] of Object.entries(current)){
 if(views.some(v=>v.clock===key))clock.add(opt(key,item.label))
}
el("stamp").textContent=views.length+" earlier windows across clocks · cut off "+data.asof.slice(0,16).replace("T"," ")+" UTC";
el("prev").onclick=()=>navigate(options[date.selectedIndex+1].id);
el("next").onclick=()=>navigate(options[date.selectedIndex-1].id);
clock.onchange=switchClock;date.onchange=()=>navigate(date.value);only.onchange=switchClock;
el("level").onclick=()=>setBasis(3);el("window").onclick=()=>setBasis(4);
window.addEventListener("hashchange",route);window.addEventListener("resize",draw);
route()
</script></body></html>
"""


def render(target: Path, output: Path, cutoff: pd.Timestamp):
    """All episodes and all three legs in one portable, network-free file."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    data, links = model(Path(target), cutoff)
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    (output / (STEM + ".html")).write_text(PAGE.replace("__MODEL__", payload))
    links.to_csv(output / "divergence_chart_map.csv", index=False, float_format="%.8g")
    preview(data, output / (STEM + ".png"))
    return links


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("target", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("cutoff", type=pd.Timestamp)
    args = cli.parse_args()
    print(len(render(args.target, args.output, args.cutoff)), "leg overlays")
