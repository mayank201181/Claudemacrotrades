"""Build one portable phone edition from the existing five libraries.

No price retrieval, selection or scenario reclassification takes place here.
This view keeps the original series clocks and only reuses published comparisons.
"""
from __future__ import annotations
from pathlib import Path
from datetime import date
from html import escape
from urllib.parse import urlencode
import json

import numpy as np
import pandas as pd

from check_overlay_coverage import model
import chartbook


HERE = Path(__file__).resolve().parent
DISTANCE = {"vol": "Volatility", "shape": "Shape", "dtw": "Time warp"}
GROUPS = {"All":"Closest", "Rebound":"Flat or up", "Continue":"Smaller loss", "Worse":"Much worse"}
SHORT = {"All":"All", "Rebound":"Flat/up", "Continue":"Loss", "Worse":"Worse"}


def load(path):
    return pd.read_csv(path, float_precision='round_trip')


def when(s):
    return date.fromisoformat(s).strftime("%d %b %Y")


def signed(x,d=2):
    if x=="" or pd.isna(x):
        return "—"
    return f"{float(x):+.{d}f}%".replace("-","−")


def core(root):
    """Translate the compact mobile atlas without recomputing any price path."""
    db=model(root/"phase1/atlas.html")
    ledgers={}
    for f,label in [("analogs_now",""),("basket_now","BASKET · ")]:
        for row in load(root/f"phase1/{f}.csv").itertuples():
            ledgers[label+row.asset,str(row.window),row.method,row.rank]=row
    def order(row):
        seq=["SPX","BASKET · SPX","NDX"]
        return (seq.index(row["asset"]) if row["asset"] in seq else 3,
                row["asset"],("120","20","60","250","turn").index(str(row["window"])),list(DISTANCE).index(row["method"]))
    for v in sorted(db['views'],key=order):
        asset,w,meth=v["asset"],str(v["window"]),v["method"]
        if not v['matches']:
            continue
        is_leg=asset.startswith("BASKET")
        if asset=='SPX':
            group='SPX'
        elif is_leg:
            group='Basket'
        else:
            if w!='120' or meth!='vol':
                continue
            group='Markets'
        n=v['w']
        caption='From turn' if w=='turn' else f'{w} sessions'
        method=DISTANCE[meth]
        name=asset.replace(' · ','-')
        key=f'{name}-{w}-{meth}'
        def line(j,start,end,through,ix,moves=False,note=''):
            a=db["paths"][ix]
            assert len(a)==n+1+(60 if j else 0)
            return dict(start=start,end=end,through=through,y=a,x=list(range(-n,len(a)-n)),
                        zero=n,label=f'#{j}' if j else 'Current',moves=moves or None,note=note)
        now=line(0,v["current_start"],v["as_of"],v["as_of"],v["path"])
        past=[]
        for j,b in enumerate(v["matches"],1):
            row=ledgers[asset,w,meth,j]
            assert (row.start,row.end,row.as_of)==(b['start'],b['end'],v['as_of'])
            assert np.allclose(b["moves"],[row.next_5,row.next_10,row.next_20,row.next_60])
            past.append(line(j,b['start'],b['end'],row.expiry_60,b['path'],b['moves'],b['backdrop']))
        p=chartbook.page(key,asset+" · "+caption,v["name"]+" · "+method.lower()+
            (f" · {v['stale_days']} days stale" if v['stale_days'] else ''),
            "Daily volatility units",now,past,clock="Sessions from match",category="Daily · "+group,
            description="Select a historical line for its backdrop.",
            foot=("Same dates across SPX, DXY, US 10Y, Brent, gold and VIX. " if is_leg else "")+
                 "Moves below the chart use native units. Shape discards amplitude. Time warping only affects the choice of dates.")
        p["moveUnit"]=v["unit"]
        if 'swings' in v:
            # The screen and table use unwarped pre-match times, even on DTW pages.
            p["swings"]=[b['swings'] for b in (v,*v['matches'])]
        yield group,p,"../phase1/atlas.html#"+urlencode(dict(asset=asset,window=w,method=meth))


def event_pages(root):
    """Put the same event-matched SPX and interrupted Dow charts on a relative clock."""
    d=model(root/"phase4/event_paths.html")
    for v in d["views"]:
        if v['asset'] not in ('SPX','USH_DOW_D') or v['immediate']:
            continue
        if v['asset']=='USH_DOW_D':
            if '-interrupted_days-' not in v['id']:
                continue
        elif '-elapsed_days-' not in v["id"] or not v['clock'].startswith(('Fed','ECB','US return','US tariff')):
            continue
        if v['current']['i']<1 or not all(b['i']>0 for b in v['past']):
            continue
        lines=[]
        for i,b in enumerate([v['current']]+v['past']):
            offsets,moves=d['traces'][b['key']]
            z=b['i']
            stop=b['j']+1
            base=moves[z]
            f=100/(100+base) if v["unit"]=="%" else 1
            x=[round((o-offsets[z])/d['month_days'],6) for o in offsets[:stop]]
            y=[round((a-base)*f,6) for a in moves[:stop]]
            if i:
                assert np.allclose([y[z+h] for h in (5,10,20,30,60)],b['moves'],atol=.001)
            lines.append(dict(label=("Event " if i else "Current event ")+when(b['anchor']),
                       start=b['start'],end=b['match'],through=b['last'],zero=z,x=x,y=y,
                       note="First observed close after "+when(b["anchor"])+"."))
        p=chartbook.page(v["id"],v['clock']+" · "+v['asset'],v["basis"]+f" · page {v['part']} of {v['pages']}",
            "Move from match ("+v["unit"]+")",lines[0],lines[1:],category="Policy and politics",
            clock="Months from event-age match",description="Age measured from the dated event. The last comparable close is zero.",
            foot=f"{v['n']} episodes across all pages, {v['disjoint']} with non-overlapping 60-session continuations. "
                "US return includes consecutive terms unless labelled interrupted. Political evidence is narrative.")
        yield "Events",p,"../phase4/event_paths.html#"+v['id']


def overnight(root):
    """Use only the already-published and synchronised overnight observations."""
    d=model(root/"phase1/divergence_paths.html")
    signals=[v for v in d['views'] if v['clock']=='futures' and v['kind']=='trigger' and
             all(b['forward'] and b['back'] for b in v['traces'])][:5]
    if not signals or 'futures' not in d['latest']:
        return
    for idx,now in enumerate(d['latest']['futures']['traces']):
        if not now['back']:
            continue
        lines=[]
        for i,b in enumerate([now]+[v['traces'][idx] for v in signals]):
            assert b['asset']==now['asset']
            pts=[pt for pt in b["points"] if pt[3] is not None]
            x=[round(pt[1]/d["month"],6) for pt in pts]
            y=[pt[3] for pt in pts]
            z=b['back']
            assert x[z]==y[z]==0
            sd_text=f"{b['sd']:+.2f}" if b['sd'] is not None else 'unavailable'
            lines.append(dict(label=('Screen' if i else 'Latest')+' · '+signed(b['pct'])+' overnight',
                              start=b['start'],end=b['match'],through=b['end'],zero=z,x=x,y=y,
                              note="Overnight move in trailing SD units "+sd_text))
        p=chartbook.page("Night-"+now["asset"],now["asset"]+' · US overnight',
            "ES ≤ −1.50 SD, GBPUSD and EURUSD each ≥ −0.25 SD. New York time.",
            "From 09:00 match (%)",lines[0],lines[1:],category="Overnight divergence",
            clock="Months from overnight event",description="The latest window is shown regardless of whether it qualifies.",
            foot="The window runs 18:00 to 09:00. These are the latest qualifying histories with at least one subsequent observation. "
                 "Recent paths end at the data cutoff. Adjacent events can overlap.")
        yield "Overnight",p,"../phase1/divergence_paths.html#"+signals[0]["id"]+"-"+now['asset']

def pages(root):
    """Repackage complete pages. Every page and legend has a source pointer."""
    def book(path):
        return model(root/path)['pages']
    cases=load(root/"phase5/case_dates.csv").set_index("match")
    clock=json.loads((root/"phase5/clock.json").read_text())
    h=clock['sessions']
    for p in book("phase5/case_paths.html"):
        group=p['key'].rsplit("-",1)[0]
        p['category']="SPX · "+("Both loss thresholds" if cases["sample"].iat[0]=="BOTH" else "Reference histories")
        p['rowLabels']=['+1','+5']+(['+20'] if h>20 else [])+[f'+{h}','Low']
        for line in p['lines'][1:]:
            r=cases.loc[line['end']]
            assert (r.start,r.through)==(line['start'],line['through'])
            line['data']=[r.next_1,r.next_5]+([r.next_20] if h>20 else [])+[r.final,r.min_pct]
            line['ending']=SHORT[r.scenario]
        p['tableUnit']='SPX %'
        yield group,p,'case_paths.html#'+p['key']
    yield from core(root)
    yield from overnight(root)
    # The historical annual and monthly windows retain their original instruments.
    for p in book('phase2/history_paths.html'):
        if p['key'].endswith('_12M_vol'):
            yield 'History',p,'../phase2/history_paths.html#'+p['key']
    macro=load(root/"phase3/outcomes.csv").set_index(['chart','slot'])
    for p in book('phase3/macro_paths.html'):
        if p['key'].endswith('-SPX') or p['key'].startswith('FULL-'):
            p['rowLabels']=['+1m','+3m','+6m','Low 6m']
            for j,t in enumerate(p['lines'][1:],1):
                row=macro.loc[p['key'],j]
                assert row.match==t['end']
                t['data']=[row.next_1m,row.next_3m,row.next_6m,row.min_6m]
            p['tableUnit']=str(row.unit)
            yield 'Macro',p,'../phase3/macro_paths.html#'+p["key"]
    for p in book("phase3/macro_signatures.html"):
        if p['key'].startswith('FULL-'):
            yield 'Inputs',p,'../phase3/macro_signatures.html#'+p['key']
    b=load(root/"phase4/boom_stage.csv").set_index("episode_id")
    stage={p['key']:p for p in book("phase4/boom_stage.html")}
    for k in sorted(b.index,key=lambda a:(a!='US_TELECOM',a)):
        p=stage[k]
        yield 'Booms',p,'../phase4/boom_stage.html#'+k
    for p in book("phase4/capex_facts.html"):
        if not p.get('snapshot'):
            p['levels']=True
            yield 'Spending',p,'../phase4/capex_facts.html#'+p['key']
    yield from event_pages(root)
    for p in book("phase5/seasonal.html"):
        if p['key'].startswith('SPX_both_'):
            yield 'Calendar',p,'seasonal.html#'+p['key']


def summary(root):
    """The source note and table use the identical historical group and terminal date."""
    folder=root/'phase5'
    meta=json.loads((folder/'clock.json').read_text())
    source=(folder/'synthesis.md').read_text()
    lead=source.split('\n\n')[1].split('**')
    description=lead[1] if len(lead)>1 else lead[0]
    main=load(folder/'case_dates.csv')['sample'].iat[0]
    cases=load(folder/'daily_cases.csv').set_index(['sample','scenario'])
    a=cases.loc[main,'All']
    h=meta['sessions']
    current=when(meta["spx_close"])
    closes=when(meta["through"])
    def buttons():
        for key in ('Rebound','Continue','Worse','All'):
            if (main,key) not in cases.index:
                continue
            r=cases.loc[main,key]
            label=GROUPS[key] if key!='All' else 'All dates'
            click=f'<button data-jump="{key}" type="button">{label}</button>' if r.n else escape(label)
            s=[r.next_5]+([r.next_20] if h>20 else [])+[r.final,r.min_pct]
            cells=''.join(f'<td>{signed(v) if r.n else "—"}</td>' for v in s)
            yield f'<tr><td>{click}</td><td>{r.n}</td>{cells}</tr>'
    screen=("Both the five- and 20-session declines matched or exceeded today’s losses in percent and volatility units. "
            "At least 60 sessions separate retained dates." if main=='BOTH' else
            "These are the dates selected by the five reference lenses. There is no joint loss sample.")
    split=''
    if (main+'_VIX','All') in cases.index:
        r=cases.loc[main+'_VIX','All']
        split=(f' From the first VIX observation, {r.rebound} of {r.n} closed flat or up. '
               f'The median was {signed(r.final)}.')
    parts=['<section id="intro">',
       f'<div class="over">SPX · {current} to {closes}</div>',
       f'<h2>{escape(description)}</h2>',
       f'<p id="start">5 sessions &nbsp;<strong>{signed(meta["prior_5"])}</strong> &nbsp; / &nbsp; '
       f'20 sessions &nbsp;<strong>{signed(meta["prior_20"])}</strong> &nbsp; / &nbsp; {a.n} dates</p>',
       '<table id="cases"><thead><tr><th>SPX ending</th><th>n</th><th>+5</th>'+
       ('<th>+20</th>' if h>20 else '')+f'<th>+{h}</th><th>Low</th></tr></thead><tbody>',
       *buttons(),'</tbody></table>',
       f'<p>Median SPX changes in %. Low is the median worst close from the match. Tap an ending for its histories.{split}</p>',
       '<details><summary>Which dates qualify</summary>',
       f'<p>{screen} “Much worse” means a closing loss of at least one local {h}-session SD, '
       f'{meta["one_horizon_sd_pct"]:.2f}% at the current scale. The categories describe realised endings. '
       'The counts are descriptive and do not estimate probabilities.</p></details>',
       '<details id="early"><summary>First signs to check by '+when(meta['first_five'])+'</summary>',
       f'<p>Median SPX change from the fifth close to close {h}. Parentheses give the number of usable episodes. '
       'Missing observations reduce the sample. The first five sessions are excluded from the move.</p>',
       '<table><thead><tr><th>By close five</th><th>Yes</th><th>No</th></tr></thead><tbody>']
    rows=load(folder/'early_conditions.csv')
    q=rows[(rows['sample']==main)&(rows.day==5)&(rows.initial_spx=='All')].set_index('flag')
    for f,name in [('reclaim','SPX above SMA5'),('low','Prior five-close low held'),('cp','AA paper gap narrows'),
                   ('usd','DXY lower'),('carry','DXY down, AUDJPY up'),('leaders','Banks & semis beat SPX')]:
        if f not in q.index:
            continue
        t=q.loc[f]
        cells=''.join(f'<td>{signed(v)} ({n})</td>' if n else '<td>—</td>' for v,n in
                      [(t.median_yes,t.yes),(t.median_no,t.no)])
        parts.append('<tr><td>'+escape(name)+'</td>'+cells+'</tr>')
    parts.extend(['</tbody></table><p>Funding uses the AA financial paper–bill gap. '
                  'Both the rates fixing and the FX close can differ from the US equity close. '
                  'Small subsets and overlapping criteria limit interpretation.</p></details></section>'])
    return '\n'.join(parts)


def build(root):
    records=[]
    entries=[]
    for group,p,source in pages(root):
        p['section']=group
        p['origin']=source
        entries.append(p)
        for i,b in enumerate(p["lines"]):
            records.append(dict(chart=p['key'],section=group,title=p['title'],rank=i,label=b['label'],
                start=b['start'],match=b['end'],through=b['through'],clock=p['clock'],
                origin=(source if group!='Overnight' or not i else
                        f'../phase1/divergence_paths.html#futures-{b["end"]}-{p["key"].split("-")[-1]}'),
                figure="brief.html#"+p['key']))
    dest=root/'phase5/brief.html'
    chartbook.save_book(dest,'Risk paths  /  C04',pages=entries)
    template=dest.read_text()
    styles,js=(HERE/'brief_ui.html').read_text().split('<!--INTERACTIONS-->')
    template=template.replace('</style>',styles+'</style>')
    header=summary(root)+'<div id="band"><select id="group" aria-label="Evidence group"></select>'+(
        '<select id="datepick" aria-label="Find episode by date"><option value="">Find a date</option></select></div>')
    template=template.replace('<nav>',header+'\n<nav>')
    template=template.replace('<th>SPX ending</th>', '<th>Medians</th>')
    template=template.replace('function show(){',js+'\nfunction show(){')
    template=template.replace('legend();stats();plot()', 'legend();stats();summaryTable();plot()')
    template=template.replace("pages.forEach(p=>opt(picker,p.key,p.key+' · '+p.title+' · '+p.subtitle));","prepareMenu(picker)")
    template=template.replace('<p id="foot"></p>', '<p id="foot"></p><p id="source"></p>')
    template=template.replace('Tap a dated line to isolate it, then tap again for all comparisons.',
        'Tap a date range to isolate a path. Tap again for all comparisons.')
    if load(root/"phase5/case_dates.csv")["sample"].iat[0]!="BOTH":
        template=template.replace("All:'Nearest declines'", "All:'Closest histories'")
    dest.write_text(template)
    pd.DataFrame(records).to_csv(root/"phase5/brief_index.csv",index=False)
    print("Phone edition",len(entries),"panels",len(records)-len(entries),"historical lines",dest.stat().st_size,"bytes")


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    build(parser.parse_args().root)
