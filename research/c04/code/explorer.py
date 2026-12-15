"""Render a portable, zero-dependency explorer from the same data as the charts.

Only derived paths and outcome summaries are embedded. The SVG uses an
unwarped session axis, including for the DTW matches. Selection never reranks.
"""
from __future__ import annotations

import json
import math
from pathlib import Path


def _payload(records, as_of):
    """Share repeated windows across views and limit plot coordinates to 4 dp."""
    paths, index = [], {}

    def series(values, size, zero):
        values = tuple(round(float(value), 4) for value in values)
        if len(values) != size or abs(values[zero]) > .0001:
            raise ValueError("Check the path length and zero-day anchor")
        if values not in index:
            index[values] = len(paths)
            paths.append(values)
        return index[values]

    def num(value):
        return float(value) if value is not None and math.isfinite(float(value)) else None

    views = []
    for record in records:
        w = int(record["w"])
        view = {k: str(record[k]) for k in ("asset", "name", "group", "unit", "window",
                                            "method", "current_start", "as_of")}
        view.update(w=w, path=series(record['path'], w + 1, w),
                    stale_days=int(num(record.get("stale_days")) or 0), matches=[])
        if "swings" in record:
            view['swings']=record['swings']
        for episode in record["matches"]:
            match = {k: str(episode[k]) for k in ("start", "end", "backdrop")}
            match.update({k: num(episode.get(k)) for k in ("distance", "corr", "dd", "run")})
            match.update({k: [num(x) for x in episode[k]] for k in ("moves", "vols")})
            match["path"] = series(episode["path"], w + 61, w)
            if "swings" in episode:
                match['swings']=episode['swings']
            view["matches"].append(match)
        views.append(view)
    data = json.dumps({"cut": str(as_of), "paths": paths, "views": views},
                      ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    # A landmark or series name can contain literal HTML. The UI likewise
    # inserts all externally supplied labels as text nodes.
    return data.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")


def render(records: list[dict], output: Path, as_of: str) -> None:
    """Write a single HTML document, usable directly from local storage."""
    if not records:
        raise ValueError("The atlas needs at least one path")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    (output / "atlas.html").write_text(
        _HTML.replace("<!--DATA-->", _payload(records, as_of)), encoding="utf-8")


_HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';script-src 'unsafe-inline';base-uri 'none';form-action 'none'">
<title>Historical analogs · Path atlas</title>
<style>
*{box-sizing:border-box}
:root{color-scheme:light;--ink:#122c38;--faint:#576d77;--line:#d8e1e2;--sea:#046f6c;--paper:#f2f5f4;--white:#fff;
font:15px/1.42 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;color:var(--ink);background:var(--paper)}
body,h1,h2,h3,p,figure,fieldset{margin:0}
body{font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased}
header{color:#fff;background:#102c38}
.wrap{width:100%;max-width:1290px;margin:auto;padding:0 clamp(12px,3vw,40px)}
nav{min-height:62px;display:flex;align-items:center;justify-content:space-between;gap:10px}
h1{font-size:20px;line-height:1.05;font-weight:650;letter-spacing:-.5px}
.brand{display:flex;align-items:center;gap:11px}
.stamp{font-size:14px;text-align:right;color:#e9f6f3}
.stamp span{margin-right:6px;color:#b1d5d4}
.controls{display:grid;grid-template-columns:minmax(250px,1.2fr) minmax(265px,1fr) minmax(192px,.8fr);gap:16px;align-items:end;margin:21px 0}
.label{display:block;font-size:11px;font-weight:700;letter-spacing:1.2px;text-transform:uppercase;color:var(--faint);margin-bottom:6px}
button,select{font:inherit;color:var(--ink);border:1px solid var(--line);background:#fff;border-radius:6px;cursor:pointer;min-height:42px;min-width:0}
button:not(:disabled):hover,select:hover{border-color:#84a4a8}
button:disabled{color:#96a6aa;background:transparent;cursor:default}
button:focus-visible,select:focus-visible,svg:focus-visible,summary:focus-visible{outline:3px solid #00a6ac;outline-offset:2px;z-index:2}
select{border-radius:6px;width:100%;padding:0 28px 0 11px;appearance:none;white-space:nowrap;text-overflow:ellipsis}
.select{position:relative;min-width:0}
.select:after{position:absolute;content:"";width:6px;height:6px;right:13px;top:calc(50% - 6px);border-right:1.5px solid;border-bottom:1.5px solid;transform:rotate(45deg);pointer-events:none}
#asset{font-weight:650}
#cycle{display:grid;grid-template-columns:42px minmax(0,1fr) 42px;gap:4px}
.arrow{font-size:22px;line-height:1}
.segment{display:flex;gap:0}
.segment button{flex:1;padding:0 6px;font-weight:550;border-radius:0;background:var(--white);margin-left:-1px}
.segment button:first-child{border-radius:6px 0 0 6px;margin-left:0}
.segment button:last-child{border-radius:0 6px 6px 0}
.segment button[aria-pressed=true],.minor[aria-pressed=true]{background:var(--ink);border-color:var(--ink);color:white}
.segment button:disabled{color:#94a3a9;background:#f5f8f8}
.sheet{background:var(--white);border:1px solid var(--line);border-radius:10px;overflow:hidden}
.figure-head,.flex,.footline{display:flex;justify-content:space-between;gap:12px;align-items:center}
.figure-head{padding:20px 24px 0}
.figure-head .minor{flex:none}
#heading{font-weight:630;font-size:25px;line-height:1.13;letter-spacing:-.65px}
#subtitle{font-size:13px;color:var(--faint);margin-top:5px}
#stale{display:inline-block;color:#934113;font-weight:600}
#stale:not(:empty){padding-left:6px}
.minor{font-size:13px;font-weight:600;white-space:nowrap;padding:0 12px;min-height:36px}
#plotbox{position:relative;margin:0 19px;min-width:0}
#plot{height:clamp(320px,38vh,455px);width:100%;display:block;touch-action:pan-y;cursor:crosshair;overflow:visible}
#plot text{fill:var(--faint);font-size:12px;font-family:inherit}
#plot .tick{fill:#405964}
#plot .region{font-size:11px;fill:#506671;font-weight:600;letter-spacing:.3px}
#inspect{visibility:hidden;position:absolute;top:32px;font-size:12px;background:var(--ink);color:white;
border-radius:6px;padding:8px 11px;width:138px;pointer-events:none;box-shadow:0 1px 10px #18323a18}
.inspect-row{display:flex;align-items:center;justify-content:space-between;white-space:nowrap;line-height:1.65}
.inspect-time{color:#f0f5f6;margin-bottom:4px;padding-bottom:4px;border-bottom:1px solid #ffffff55}
.legend{display:flex;gap:7px 15px;flex-wrap:wrap;padding:4px 24px 13px;font-size:13px}
.legend-item{display:flex;align-items:center;gap:6px;white-space:nowrap}
.swatch{display:inline-block;height:3px;width:19px;border-radius:2px;background:var(--color);flex:none}
.legend button{min-height:32px;padding:1px 4px;color:var(--faint);border:1px solid transparent;background:none;border-radius:4px}
.legend button[aria-pressed=true]{color:var(--ink);background:#eaf3f3;border-color:#c3d7da}
.legend-item.now{font-weight:650;margin-right:3px}
.legend .now .swatch{height:4px}
#methodnote,.note{color:var(--faint);font-size:13px}
#methodnote{margin:0 24px;padding:0 0 17px;max-width:900px}
.bottom{display:grid;grid-template-columns:minmax(0,1.38fr) minmax(0,1fr);border-top:1px solid var(--line)}
.matches,.spread{min-width:0;padding:19px 24px}
#spotlight:not(:empty){margin:0 13px 10px}
#spotlight #context{padding:10px 12px 7px;border:0;background:#eff6f5;border-radius:5px}
#spotlight #context p{margin:3px 0}
#compare{margin:12px 0;max-width:none;background:white;border:1px solid var(--line);border-radius:8px}
#compare summary{padding:15px 23px}
#compare-body{padding:0 23px 9px}
#compare-body p{margin:0 0 8px}
#other thead th:first-child{width:30%}
#other th,#other td{padding-top:6px;padding-bottom:6px}
#other .sub{color:var(--faint);font-weight:400;font-size:12px;display:block}
#other button{padding:0;border:0;background:none;text-align:left;color:var(--sea);font-size:inherit;font-weight:600;min-height:38px}
#other button:hover{text-decoration:underline}
#other .picked th,#other .picked td{background:#edf4f3}
#other tr.break th,#other tr.break td{border-top:2px solid #b0c7c9}
#other th{padding-left:7px}
.spread{background:#f7fafa;border-left:1px solid var(--line)}
h3{font-weight:650;font-size:17px;letter-spacing:-.25px}
#units button{font-size:13px;min-height:34px;width:46px}
table{width:100%;border-collapse:collapse;table-layout:fixed;font-size:14px;font-weight:500;margin:9px 0}
th,td{text-align:right;white-space:nowrap;padding:8px 2px 8px 0;vertical-align:middle}
th:first-child,td:first-child{text-align:left}
thead th{font-size:11px;color:var(--faint);font-weight:600;letter-spacing:.35px}
tbody tr{border-top:1px solid #dae4e5}
tbody th{font-weight:inherit}
#episodes thead th:first-child{width:36%}
#episodes td{padding:6px 3px 6px 1px}
#episodes tbody th{padding:0}
#episodes tbody tr{cursor:pointer}
#episodes tbody tr:hover{background:#f1f6f6}
#episodes .active{box-shadow:inset 3px 0 var(--color);background:#edf5f4}
#episodes button{display:flex;align-items:center;text-align:left;gap:8px;min-height:45px;
font-size:inherit;border-radius:0;border:none;background:none;padding:4px;width:100%}
.rank{display:inline-flex;align-items:center;justify-content:center;min-width:20px;height:20px;border-radius:50%;
color:white;background:var(--color);font-size:12px;font-weight:600}
.end{font-weight:600}
.start{display:block;font-size:12px;color:var(--faint)}
#split thead th:nth-child(1){width:13%}
#split thead th:nth-child(2){width:25%}
#split thead th:nth-child(3){width:21%}
#split td{padding:11px 2px 11px 0}
#split td:last-child{font-size:13px}
.positive{color:#006c63}
.negative{color:#995128}
.hint{font-size:12px;color:var(--faint);font-weight:400}
#context{padding-top:14px;border-top:1px solid var(--line);font-size:14px}
#context p{margin:6px 0}
#context .detail{font-size:13px;color:var(--faint)}
.select-date{font-weight:650}
#empty{padding:14px 24px;border-top:1px solid var(--line);background:#f7fafa;color:var(--faint)}
details{margin:16px 0 24px;max-width:880px;color:var(--faint);font-size:13px}
summary{font-size:14px;font-weight:600;color:var(--ink);cursor:pointer}
details p{margin-top:8px}
[hidden]{display:none!important}
@media(max-width:930px){
 .controls{grid-template-columns:1fr 1fr;gap:10px 14px;margin:14px 0}
 .controls>div:first-child{grid-column:span 2}
 .bottom{display:block}.spread{border:0;border-top:1px solid var(--line)}
 #plot{height:340px}.matches,.spread{padding:16px 20px}
}
@media(max-width:600px){
 nav{min-height:52px;gap:7px}.brand{gap:7px}.brand svg{width:26px}h1{font-size:17px;letter-spacing:-.4px}
 .stamp{font-size:12px}.stamp span{margin-right:0;display:block;font-size:10px;line-height:1.15}
 .controls{display:flex;flex-direction:column;gap:9px;align-items:stretch;margin:12px 0}
 .controls>div{display:grid;grid-template-columns:58px minmax(0,1fr);align-items:center}
 .controls>div:first-child{display:block}
 .label{font-size:10px;letter-spacing:.6px;margin:0}
 #assetlabel{position:absolute;height:1px;width:1px;overflow:hidden;clip-path:inset(50%)}
 select,button{min-height:39px;font-size:14px}#cycle{grid-template-columns:39px minmax(0,1fr) 39px}
 .figure-head{padding:15px 13px 0;align-items:flex-start;gap:6px}
 #heading{font-size:20px;letter-spacing:-.4px}#subtitle{font-size:12px}
 #stale:not(:empty){display:block;padding:0}
 .minor{font-size:12px;min-height:35px;padding:0 9px}
 #plotbox{margin:1px 8px}#plot{height:clamp(255px,37vh,330px)}
 #plot text{font-size:11px}#plot .region{font-size:10px;letter-spacing:0}
 .legend{padding:0 12px 10px;gap:3px 7px;font-size:12px;display:grid;grid-template-columns:repeat(3,minmax(0,1fr))}
 .legend button{font-size:11.5px;min-height:34px;padding:0;gap:4px}
 .swatch{width:13px}
 #methodnote{margin:0 13px;font-size:12px;padding-bottom:13px}
 .matches,.spread{padding:13px}
 table{font-size:13px;margin-top:6px}
 #episodes thead th:first-child{width:33%}
 #episodes td{padding:6px 1px}
 #episodes button{font-size:12px;gap:5px}
 #split td:last-child{font-size:12px}
 .rank{min-width:17px;height:17px;font-size:11px}
 .start,.hint{font-size:11px}
 #context{font-size:13px}.note{font-size:12px}
 #empty{padding:13px;font-size:13px}
 #compare summary{padding:13px}
 #compare-body{padding:0 11px 4px}
 #other .sub{font-size:11px}
 #other thead th:first-child{width:33%}
 #other th{padding-left:3px}
}
@media(max-width:375px){
 .wrap{padding:0 7px}.matches,.spread{padding:11px 8px}
 .legend{gap:1px 4px;padding:2px 8px 9px}
 .legend button{font-size:10px;gap:3px}
 table,#split td:last-child{font-size:11px}
 #episodes .rank{display:none}#episodes button{box-shadow:inset 3px 0 var(--color);padding-left:7px}
 #episodes button,#episodes .start{font-size:11px}
 .hint,#other .sub{font-size:10px}#compare-body{padding:0 8px 4px}
}
@media print{body{background:white}.controls,details,.minor{display:none}header{color:#102c38;background:white}.stamp,.stamp span{color:inherit}.sheet{break-inside:avoid}#plot{height:290px}}
#legend{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr));gap:4px 12px}
#legend .legend-item{font-size:clamp(12px,3.3vw,13px);min-height:32px;justify-content:flex-start}
#legend .legend-item.now{padding-left:4px}
@media(max-width:520px){#legend{grid-template-columns:1fr;gap:1px}#legend button{padding:2px 4px}}
</style>
</head>
<body>
<header>
<div class="wrap"><nav aria-label="Atlas">
<div class="brand">
<svg width="34" height="27" viewBox="0 0 34 27" aria-hidden="true" fill="none" stroke-linecap="round" stroke-linejoin="round" stroke-width="2.25">
<path stroke="#69d6ba" d="M2 23 9 14 15 17 23 6 32 10"/>
<path stroke="#dceff0" d="M2 14 8 7 14 10 23 6 31 2"/>
<path stroke="#79b2da" d="M2 18 9 10 15 14 23 6 32 20"/>
</svg><h1>Historical analogs</h1></div>
<div class="stamp"><span>Snapshot</span> <time id="cut"></time></div>
</nav></div>
</header>
<main class="wrap">
<div class="controls">
<div><label class="label" id="assetlabel" for="asset">Market</label>
<div id="cycle"><button id="prev" class="arrow" aria-label="Previous market">‹</button>
<div class="select"><select id="asset"></select></div>
<button id="next" class="arrow" aria-label="Next market">›</button></div></div>
<div><span class="label" id="windowlabel">Window</span>
<div id="windows" class="segment" role="group" aria-labelledby="windowlabel"></div></div>
<div><label class="label" for="method">Distance</label>
<div class="select"><select id="method"></select></div></div>
</div>
<section class="sheet" aria-labelledby="heading">
<div class="figure-head"><div>
<h2 id="heading" tabindex="-1"></h2><p id="subtitle"><span id="dates"></span><span id="stale"></span></p>
</div><button class="minor" id="zoom" aria-pressed="false">Zoom +60</button></div>
<figure aria-labelledby="heading" aria-describedby="methodnote">
<div id="plotbox">
<svg id="plot" role="slider" tabindex="0" aria-label="Relative session. Arrow keys inspect the paths."></svg>
<div id="inspect" aria-hidden="true"></div>
</div>
<div class="legend" id="legend" role="group" aria-label="Focus a path by its start and match dates"></div>
<div id="spotlight"></div>
<figcaption id="methodnote"></figcaption>
</figure>
<div id="empty" hidden></div>
<div id="tables" class="bottom">
<section class="matches" aria-labelledby="matchtitle">
<div class="flex"><h3 id="matchtitle">Historical episodes</h3>
<div id="units" class="segment" role="group" aria-label="Outcome units">
<button id="quote" aria-pressed="true"></button><button id="vols" aria-pressed="false" aria-label="Horizon volatility units">σ</button>
</div></div>
<table id="episodes" aria-label="Moves after each match, in the selected units">
<thead><tr><th>Start → End</th><th>+5</th><th>+10</th><th>+20</th><th>+60</th></tr></thead>
<tbody></tbody></table>
<p class="note">Choose an episode for its backdrop and path. Choose it again to restore all lines.</p>
</section>
<section class="spread" aria-labelledby="summarytitle">
<div class="flex"><h3 id="summarytitle">Across the matches</h3><span class="hint" id="unitlabel"></span></div>
<table id="split" aria-label="All matched episodes by horizon">
<thead><tr><th>Day</th><th>↑ / = / ↓</th><th>Median</th><th>Min to max</th></tr></thead>
<tbody></tbody></table>
<div id="default-context"><div id="context" aria-live="polite"></div></div>
</section>
</div>
</section>
<details id="swingpanel"><summary>How far did each rise and fall?</summary>
<div id="swingtext" aria-live="polite"></div>
<p>Each leg uses its own starting quote. The σ figures use the common denominator of the chart. Age counts closes since the first occurrence of the high or low in the lookback.</p>
</details>
<details id="compare"><summary>Compare windows and methods</summary>
<div id="compare-body">
<p id="compare-caption"></p>
<table id="other" aria-label="Median moves and rising episodes in alternate views">
<thead><tr><th>Closest end</th><th>+5</th><th>+10</th><th>+20</th><th>+60</th></tr></thead>
<tbody></tbody></table></div>
</details>
<details><summary>How to read this view</summary>
<p>Each series is rebased at its own endpoint, day 0. The chart uses the realised volatility of the last 60 daily changes at each endpoint. Only historical paths extend beyond 0. The +60 zoom uses the original session clock.</p>
<p>The rows give cumulative moves after each historical close. Switch between native units and horizon volatility units. The counts show rises, unchanged closes and falls across all matches. A rise in a yield means a higher yield. A rise in 2s10s means steepening.</p>
<p>All windows use observed sessions. “Turn” starts at the latest qualifying major pivot. When a view is unavailable, its window is disabled. Basket components share the same historical dates and distance ranking.</p>
<p>These paths describe individual historical episodes. Small groups can disagree sharply. Recession labels use historical dating. For source coverage, clocks and exact matching rules see the accompanying research files.</p>
</details>
</main>
<noscript>Enable local JavaScript to view the embedded historical paths.</noscript>
<script type="application/json" id="dataset"><!--DATA--></script>
<script>
"use strict";
const dataset=JSON.parse(document.getElementById("dataset").textContent);
const views=dataset.views, paths=dataset.paths;
const $=id=>document.getElementById(id);
const byAsset=new Map(), groups=new Map();
const windows=["20","60","120","250","turn"];
const methods={vol:"Vol-adjusted distance",shape:"Shape · correlation",dtw:"Dynamic time warping",policy:"Policy cycle"};
const notes={
 vol:"Distance compares endpoint-aligned paths in daily volatility units. Each path uses its own realised volatility.",
 shape:"Correlation compares path shape. Z-scored Euclidean distance gives the same ranking. The chart preserves relative amplitude.",
 dtw:"Dynamic time warping allows local shifts in timing. The chart keeps the actual session clock.",
 policy:"Episodes are aligned by the policy cycle. The chart shows prices on their original session clock."
};
const palette=["#0068b6","#c35a16","#753ca6","#007b64","#ad345a"];
const ink="#102c38", horizons=[5,10,20,60];
const day=d=>new Intl.DateTimeFormat('en-GB',{timeZone:'UTC',day:'numeric',month:'short',year:'numeric'}).format(new Date(d.slice(0,10)+"T00:00:00Z"));
const el=(tag,cls="",label="")=>{
 const node=document.createElement(tag); if(cls)node.className=cls;
 node.textContent=label;return node;
};
const pressed=(node,on)=>node.setAttribute("aria-pressed",String(on));
const seriesLabel=i=>"Match "+(i+1);
const dot=(color)=>{const n=el("span","swatch");n.style.setProperty("--color",color);return n;};
const labelWindow=w=>w==="turn"?"Turn":w;
const signed=(x,digits=2)=>{
 if(x===null||x===undefined||!Number.isFinite(x))return "—";
 const abs=Math.abs(x).toFixed(digits);
 return (Number(abs)===0?"":x<0?"−":"+")+abs;
};
const format=(x,precision=3)=>Number.isFinite(x)?x.toFixed(precision).replace("-","−"):"—";
const signClass=x=>x>0?"positive":x<0?"negative":"";
const session=x=>x>0?"+"+x:x<0?"−"+Math.abs(x):"0";
const svg=(tag,attrs={},txt="")=>{
 const node=document.createElementNS("http://www.w3.org/2000/svg",tag);
 for(const [key,value] of Object.entries(attrs))node.setAttribute(key,value);
 if(txt)node.textContent=txt;
 return node;
};
$("cut").textContent=day(dataset.cut);
$("cut").dateTime=dataset.cut.slice(0,10);
for(const v of views){
 if(!byAsset.has(v.asset)){
  byAsset.set(v.asset,[]);
  if(!groups.has(v.group))groups.set(v.group,[]);
  groups.get(v.group).push(v.asset);
 }
 byAsset.get(v.asset).push(v);
}
for(const [group,assets] of groups){
 const opt=el('optgroup');opt.label=group;
 for(const a of assets){
  const v=byAsset.get(a)[0];
  const name=v.name && v.name!==a?" · "+v.name:"";
  opt.append(new Option(a+name,a));
 }
 $("asset").append(opt);
}
const ordered=Array.from($("asset").options,o=>o.value);
let view, active=-1, future=false, volUnits=false, plot, hover=null;
let preferredWindow="120", preferredMethod="vol";
const unit=()=>volUnits?"σ":view.unit;
const digits=()=>unit()==="bp"?1:2;
const quote=x=>signed(x,view.unit==="bp"?1:2)+(view.unit==="bp"?" bp":view.unit);
const fmt=x=>signed(x,digits());
const rowMoves=m=>volUnits?m.vols:m.moves;
const basket=()=>view.group==="Basket"||view.asset.startsWith("BASKET");

function permalink(){
 const params=new URLSearchParams({asset:view.asset,window:view.window,method:view.method});
 if(active>=0)params.set("rank",active+1);
 if(future)params.set("zoom","60");
 if(volUnits)params.set("unit","sigma");
 try{history.replaceState(null,"","#"+params.toString());}catch(_){}
}

function load(){
 const p=new URLSearchParams(location.hash.slice(1));
 const a=byAsset.has(p.get("asset"))?p.get("asset"):(byAsset.has("SPX")?"SPX":ordered[0]);
 preferredWindow=p.get("window")||"120";preferredMethod=p.get("method")||"vol";
 volUnits=p.get("unit")==="sigma";
 change(a,preferredWindow,preferredMethod,Number(p.get("rank"))-1,p.get("zoom")==="60");
}
for(const w of windows){
 const b=el("button","",labelWindow(w)); b.dataset.window=w;
 b.setAttribute("aria-label",w==="turn"?"Since the last major turn":w+" sessions");
 b.onclick=()=>{preferredWindow=w;change(view.asset,w,preferredMethod);};
 $("windows").append(b);
}
function change(asset,w,m,rank=-1,zoom=false){
 const set=byAsset.get(asset);
 const choices=set.filter(x=>x.window===w);
 const candidates=choices.length?choices:set.filter(x=>x.window==="120");
 const available=candidates.length?candidates:set.filter(x=>x.window===set[0].window);
 view=available.find(x=>x.method===m)||available.find(x=>x.method==="vol")||available[0];
 active=Number.isInteger(rank)&&rank>=0&&rank<view.matches.length?rank:-1;
 future=zoom&&view.matches.length>0;
 $("asset").value=view.asset;
 for(const b of $("windows").children){
  const candidate=set.find(x=>x.window===b.dataset.window);
  b.disabled=!candidate;
  b.title=candidate?(candidate.w+" observed sessions"):"No usable path";
  pressed(b,b.dataset.window===view.window);
 }
 $("method").replaceChildren();
 for(const code of Object.keys(methods)){
  if(available.some(x=>x.method===code))$("method").append(new Option(methods[code],code));
 }
 $("method").value=view.method;
 $("heading").textContent=view.asset+" · "+view.w+" sessions"+(view.window==="turn"?" from turn":"");
 $("dates").textContent=day(view.current_start)+" – "+day(view.as_of);
 $("stale").textContent=view.stale_days>0?"Stale by "+view.stale_days+(view.stale_days===1?" day":" days"):"";
 $("methodnote").textContent=(basket()?"Basket dates are shared across six markets. ":"")+
    (view.matches.length?notes[view.method]:"Only the latest observed path is available.");
 $("quote").textContent=view.unit;
 $("quote").setAttribute("aria-label",view.unit==="bp"?"Basis points":"Percentage moves");
 $("tables").hidden=!view.matches.length;
 $("swingpanel").hidden=!view.matches.length;
 $("zoom").hidden=!view.matches.length;
 $("empty").hidden=view.matches.length>0;
 $("empty").textContent="No distinct historical episodes satisfy the history and spacing rules for this window.";
 document.title=view.asset+" · "+view.w+" sessions · Historical analogs";
 redraw();
}
function choose(i){
 active=active===i?-1:i;
 redraw();
}
const narrow=window.matchMedia("(max-width:930px)");
function placeContext(){
 const slot=(active>=0&&narrow.matches)?"spotlight":"default-context";
 if($("context").parentElement.id!==slot)$(slot).append($("context"));
}
if(narrow.addEventListener)narrow.addEventListener("change",placeContext);
else narrow.addListener(placeContext);
function overview(){
 const cards=byAsset.get(view.asset).filter(v=>v.matches.length);
 const exact=cards.filter(v=>v.window===view.window);
 const other=cards.filter(v=>v.window!==view.window&&v.method===view.method);
 const tbody=$("other").tBodies[0];
 tbody.replaceChildren();
 $("compare").hidden=!view.matches.length||exact.length+other.length<2;
 $("compare-caption").textContent="Median in "+(volUnits?"horizon σ":view.unit==="bp"?"bp":"%")+
  " and count higher out of all matches. Dates mark the nearest episode end. Select a row to open that view.";
 const short={vol:"Vol",shape:"Shape",dtw:"DTW",policy:"Policy"};
 [...exact,...other].forEach((v,i)=>{
  const row=tbody.insertRow(), th=el("th"), pick=el("button");
  if(i===exact.length)row.classList.add("break");
  if(v===view)row.classList.add("picked");
  pick.textContent=short[v.method]+" · "+(v.window==="turn"?"Turn":v.window);
  pick.append(el("span","sub",v.matches[0].end));
  pick.setAttribute("aria-label",methods[v.method]+", "+v.w+" sessions, nearest ending "+v.matches[0].end);
  if(v===view)pick.setAttribute("aria-current","true");
  th.scope="row";th.append(pick);row.append(th);
  row.style.cursor="pointer";
  row.onclick=()=>{
   preferredWindow=v.window;preferredMethod=v.method;
   change(v.asset,v.window,v.method);
   $("heading").focus({preventScroll:true});
   document.querySelector(".controls").scrollIntoView({block:"start"});
  };
  horizons.forEach((h,j)=>{
   const a=v.matches.map(m=>rowMoves(m)[j]).filter(Number.isFinite).sort((a,b)=>a-b);
   const n=a.length, up=a.filter(t=>t>0).length;
   const median=n?(a[Math.floor((n-1)/2)]+a[Math.floor(n/2)])/2:null;
   const td=el("td",signClass(median),fmt(median));
   td.append(el("span","sub",up+"/"+n+" up"));
   row.append(td);
  });
 });
}
function paintTable(){
 placeContext();overview();
 const target=$("episodes").tBodies[0], spread=$("split").tBodies[0];
 target.replaceChildren();spread.replaceChildren();
 pressed($("vols"),volUnits);pressed($("quote"),!volUnits);
 $("unitlabel").textContent=volUnits?"Horizon σ":view.unit==="bp"?"Basis points":"Percent";
 view.matches.forEach((m,i)=>{
  const row=target.insertRow(),head=el("th");
  row.style.setProperty("--color",palette[i]);
  if(i===active)row.className="active";
  head.scope="row";
  const b=el("button");
  b.setAttribute("aria-label",seriesLabel(i)+", "+m.start+" to "+m.end);
  pressed(b,i===active);
  b.dataset.rank=i;
  const date=el("span");
  date.append(el("span","start",m.start),el("span","end",m.end));
  b.append(el("span","rank",i+1),date);head.append(b);row.append(head);
  row.onclick=()=>{
   const keep=document.activeElement===b;
   choose(i);if(keep)target.querySelector('[data-rank="'+i+'"]').focus({preventScroll:true});
  };
  for(const value of rowMoves(m))row.append(el("td",signClass(value),fmt(value)));
 });
 if(!view.matches.length)return;
 horizons.forEach((h,j)=>{
  const all=view.matches.map(x=>rowMoves(x)[j]).filter(Number.isFinite).sort((a,b)=>a-b);
  const n=all.length, up=all.filter(x=>x>0).length, down=all.filter(x=>x<0).length;
  const m=n?(all[Math.floor((n-1)/2)]+all[Math.floor(n/2)])/2:null;
  const r=spread.insertRow(),head=el("th","","+"+h);
  head.scope="row";r.append(head);
  const counts=el("td","",up+" / "+(n-up-down)+" / "+down);
  counts.setAttribute("aria-label",up+" up, "+(n-up-down)+" unchanged, "+down+" down");
  r.append(counts,el("td",signClass(m),fmt(m)),el("td","",n?fmt(all[0])+" to "+fmt(all[n-1]):"—"));
 });
 const i=Math.max(0,active),ep=view.matches[i],info=$("context");
 info.replaceChildren();
 const h=el("div","select-date");
 const chip=el("span","rank",i+1);chip.style.setProperty("--color",palette[i]);
 h.append(chip,document.createTextNode("  "+ep.start+" → "+ep.end));
 const score=el("p","detail","Distance "+format(ep.distance)+
               (Number.isFinite(ep.corr)?" · ρ "+format(ep.corr):""));
 const note=el("p","",ep.backdrop);
 const range=el("p","detail","60-session drawdown "+quote(ep.dd)+" · run-up "+quote(ep.run));
 info.append(h,score,note,range);
 const targetBox=$("swingtext");
 targetBox.replaceChildren();$("swingpanel").hidden=!ep.swings;
 if(ep.swings){
  for(const [label,s] of [["Current · "+day(view.as_of),view],["Match "+(i+1)+" · "+day(ep.end),ep]]){
   targetBox.append(el("h3","",label));
   for(let k=0;k<2;k++){
    const [d,age,to,after,up,down]=s.swings[k],kind=k?"low":"high";
    targetBox.append(el("p","",quote(to)+" into the "+kind+" on "+day(d)+", then "+quote(after)+" in "+age+" observations. Chart moves "+signed(up)+"σ and "+signed(down)+"σ."));
   }
  }
 }
}
function legend(){
 const box=$("legend");box.replaceChildren();
 const latest=el("span","legend-item now");
 latest.append(dot(ink),document.createTextNode((view.stale_days?"Last":"Now")+"  "+day(view.current_start)+" – "+day(view.as_of)));
 if(!future)box.append(latest);
 view.matches.forEach((m,i)=>{
  const b=el("button","legend-item");
  b.append(dot(palette[i]),document.createTextNode(day(m.start)+" – "+day(m.end)));
  b.dataset.rank=i;
  b.setAttribute("aria-label",seriesLabel(i)+" from "+m.start+" to "+m.end);
  pressed(b,active===i);
  b.onclick=()=>{
   const keep=document.activeElement===b;
   choose(i);if(keep)box.querySelector('[data-rank="'+i+'"]').focus({preventScroll:true});
  };
  box.append(b);
 });
}
function redraw(){
 $("zoom").textContent=future?"Full path":"Zoom +60";
 pressed($("zoom"),future);
 paintTable();legend();drawPlot();permalink();
}
function move(delta){
 const i=ordered.indexOf(view.asset);
 change(ordered[(i+delta+ordered.length)%ordered.length],preferredWindow,preferredMethod);
}
$("asset").onchange=e=>change(e.target.value,preferredWindow,preferredMethod);
$("method").onchange=e=>{preferredMethod=e.target.value;change(view.asset,view.window,preferredMethod);};
$("prev").onclick=()=>move(-1);
$("next").onclick=()=>move(1);
$("quote").onclick=()=>{volUnits=false;paintTable();permalink();};
$("vols").onclick=()=>{volUnits=true;paintTable();permalink();};
$("zoom").onclick=()=>{future=!future;redraw();};
window.addEventListener("hashchange",load);

function niceStep(r){
 const s=Math.pow(10,Math.floor(Math.log10(r)));
 for(const v of [1,2,2.5,5,10])if(v*s>=r)return v*s;
 return s*10;
}
function drawPlot(){
 const canvas=$("plot"),W=Math.floor(canvas.clientWidth),H=Math.floor(canvas.clientHeight);
 if(!view||W<50||H<50)return;
 resetCursor();canvas.replaceChildren();
 canvas.setAttribute("viewBox","0 0 "+W+" "+H);
 const count=view.matches.length;
 const left=future?0:-view.w,right=count?60:0;
 const list=view.matches.map((m,i)=>({coords:paths[m.path],color:palette[i],i}));
 if(!future)list.push({coords:paths[view.path],color:ink,i:-1});
 const values=list.flatMap(d=>d.coords.slice(view.w+left));
 const bottom=Math.min(-.1,...values),top=Math.max(.1,...values);
 const step=niceStep((top-bottom)/(H<310?5:7));
 const y0=bottom-(top-bottom)*.06,y1=top+(top-bottom)*.06;
 const x0=W<465?36:45,x1=W-(W<465?16:22),yt=31,yb=H-29;
 const xx=i=>x0+(i-left)/(right-left)*(x1-x0),yy=v=>yt+(y1-v)/(y1-y0)*(yb-yt);
 const xzero=xx(0),ybase=yy(0);
 const add=(tag,attrs,txt)=>canvas.append(svg(tag,attrs,txt));
 if(count)add("rect",{x:xzero,y:yt,width:x1-xzero,height:yb-yt,fill:"#eaf3f2"});
 const line=(x1,y1,x2,y2,stroke,width,dash)=>{
  const attr={x1,y1,x2,y2,stroke,"stroke-width":width};if(dash)attr["stroke-dasharray"]=dash;
  add("line",attr);
 };
 const text=(x,y,label,anchor="middle",cls="tick")=>add("text",{x,y,"text-anchor":anchor,class:cls},label);
 const round=v=>+v.toFixed(3);
 for(let j=Math.ceil(y0/step);j<=Math.floor(y1/step);j++){
  const z=round(j*step),y=yy(z);
  line(x0,y,x1,y,z===0?"#a1b5bb":"#dbe4e6",z===0?1.25:1);
  text(x0-6,y+4,String(z).replace("-","−"),"end");
 }
 text(x0-6,18,"σ","end","region");
 const before=left<0, space=xzero-x0;
 if(before&&space>50)text(x0,18,space>101?"Matched window":"Window","start","region");
 if(count){
  const available=x1-xzero;
  text(x1,18,available>135?"Historical follow-through":available>65?"Next 60":"+60","end","region");
 }
 const xticks=new Set([left,0,right]);
 for(const [a,b] of [[left,0],[0,right]]){
  const size=xx(b)-xx(a), minSpace=W<490?41:62;
  if(a===0&&size>=85&&size<155){xticks.add(20);continue;}
  if(size<2*minSpace)continue;
  const grid=Math.max(1,niceStep((b-a)/Math.floor(size/minSpace)));
  for(let v=Math.ceil(a/grid)*grid;v<b;v+=grid){
   if(xx(v)-xx(a)>=minSpace*.72&&xx(b)-xx(v)>=minSpace*.72)xticks.add(v);
  }
 }
 for(const v of [...xticks].sort((a,b)=>a-b)){
  if(v!==0 && Math.abs(xx(v)-xzero)<30)continue;
  if(v!==0&&v!==left&&v!==right)line(xx(v),yt,xx(v),yb,"#e2e9e9",1,"2 4");
  text(xx(v),yb+19,session(v));
 }
 line(xzero,yt,xzero,yb,"#6d9498",1.2,"4 3");
 function trace(data,emphasis){
  const latest=data.i<0;
  const pts=[];
  for(let j=view.w+left;j<data.coords.length;j++){
   pts.push(xx(j-view.w).toFixed(2)+","+yy(data.coords[j]).toFixed(2));
  }
  const thick=latest?2.65:emphasis?2.45:1.65;
  const alpha=latest||emphasis ? 1 : (active<0 ? .76 : .17);
  const common={points:pts.join(" "),fill:"none","stroke-linecap":"round","stroke-linejoin":"round"};
  if(emphasis||latest)add("polyline",{...common,stroke:"#fff","stroke-width":thick+1.9,opacity:.85});
  add("polyline",{...common,stroke:data.color,"stroke-width":thick,opacity:alpha});
  if(!latest)add("circle",{cx:x1,cy:yy(data.coords.at(-1)),r:emphasis?3.3:2.6,fill:data.color,opacity:alpha});
 }
 for(const d of list)if(d.i!==active&&d.i>=0)trace(d,false);
 if(active>=0)trace(list[active],true);
 if(!future)trace(list.at(-1),false);
 add("circle",{cx:xzero,cy:ybase,r:4.5,fill:ink,stroke:"#fff","stroke-width":1.6});
 const g=svg("g");canvas.append(g);
 plot={left,right,xx,yy,yt,yb,x0,x1,W,H,list,g};
 canvas.setAttribute('aria-valuemin',left);
 canvas.setAttribute('aria-valuemax',right);
 canvas.setAttribute('aria-valuenow',0);
 canvas.setAttribute('aria-valuetext','Day 0, all paths rebased to zero');
}
function resetCursor(){
 hover=null;if(plot)plot.g.replaceChildren();
 $("inspect").style.visibility="hidden";
}
function showCursor(dayIndex){
 const p=plot;
 if(!p)return;
 hover=Math.min(p.right,Math.max(p.left,Math.round(dayIndex)));
 const x=p.xx(hover), tip=$("inspect");
 p.g.replaceChildren(svg("line",{x1:x,x2:x,y1:p.yt,y2:p.yb,stroke:"#506972","stroke-dasharray":"2 2"}));
 tip.replaceChildren(el("div","inspect-time","Session "+session(hover)));
 const labels=[];
 for(const item of p.list){
  if(item.i===-1&&hover>0)continue;
  const v=item.coords[view.w+hover], name=item.i<0?"Latest":seriesLabel(item.i);
  const row=el("div","inspect-row");
  const label=el("span","",name);
  if(item.i===active||item.i===-1)row.style.fontWeight="bold";
  const group=el("span","legend-item");
  const marker=dot(item.color);marker.style.width="8px";marker.style.height="8px";
  marker.style.border="1px solid #ffffff88";group.append(marker,label);
  row.append(group,el("span","",signed(v)+"σ"));tip.append(row);
  labels.push(name+" "+signed(v));
  p.g.append(svg("circle",{cx:x,cy:p.yy(v),r:3.4,fill:item.color,stroke:"#fff","stroke-width":1.1}));
 }
 tip.style.left=Math.max(0,Math.min(p.W-tip.offsetWidth,x>p.W/2?x-tip.offsetWidth-12:x+12))+"px";
 tip.style.visibility="visible";
 $("plot").setAttribute("aria-valuenow",hover);
 $("plot").setAttribute("aria-valuetext","Session "+session(hover)+". "+labels.join(", ")+" in daily volatility units");
}
function pointer(ev){
 if(!plot)return;
 const box=$("plot").getBoundingClientRect();
 const rel=(ev.clientX-box.left-plot.x0)/(plot.x1-plot.x0);
 showCursor(plot.left+rel*(plot.right-plot.left));
}
$("plot").onpointermove=pointer;
$("plot").onpointerdown=pointer;
$("plot").onpointerleave=e=>{if(e.pointerType==="mouse")resetCursor();};
$("plot").onpointercancel=resetCursor;
$("plot").onblur=resetCursor;
$("plot").onkeydown=e=>{
 if(!plot)return;
 const val=hover??0;
 const pick={ArrowRight:val+1,ArrowUp:val+1,ArrowLeft:val-1,ArrowDown:val-1,Home:plot.left,End:plot.right};
 if(e.key==="Escape")resetCursor();
 if(e.key in pick){e.preventDefault();showCursor(pick[e.key]);}
};
document.addEventListener("pointerdown",e=>{if(!e.target.closest("#plot"))resetCursor();});
load();
if(typeof ResizeObserver==="function")new ResizeObserver(drawPlot).observe($("plot"));
else window.addEventListener("resize",drawPlot);
</script>
</body>
</html>
"""
