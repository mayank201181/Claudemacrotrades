"""Dated, zero-aligned mobile overlays for a fixed comparison or an offline book."""
from __future__ import annotations
from datetime import date
import base64
import gzip
import json
import math
from pathlib import Path
from textwrap import wrap

import numpy as np
import pandas as pd

HERE=Path(__file__).parent
COLORS=['#102537','#0067a2','#c25314','#008268','#825aa2','#a27304']


def parse_date(v):
    # Python dates also work before pandas' nanosecond range.
    if isinstance(v,(np.integer,int)):
        return date(int(v),12,31)
    return date.fromisoformat(str(v)[:10])


def readable(v):
    return parse_date(v).strftime('%d %b %Y')


def curve(label,dates,z,zero,*,months=False,step=1,x=None,note=None):
    """One displayed observation sequence, with explicit zero and endpoint."""
    z=np.asarray(z,dtype=float)
    if len(dates)!=len(z) or zero<=0 or zero>=len(z) or abs(z[zero])>1e-6:
        raise ValueError(f'Invalid alignment for {label}')
    if x is None:
        x=np.arange(-zero,len(z)-zero)*step
    if len(x)!=len(z) or x[zero]!=0 or not np.all(np.diff(x)>0):
        raise ValueError(f'Invalid clock for {label}')
    if not np.isfinite(z[[0,zero,-1]]).all():
        raise ValueError(f'Missing path boundaries for {label}')
    return dict(label=str(label),start=str(parse_date(dates[0])),end=str(parse_date(dates[zero])),
        through=str(parse_date(dates[-1])),x=[round(float(t),5) for t in x],
        y=[round(float(p),5) if np.isfinite(p) else None for p in z],zero=int(zero),
        note=note or '')


def page(key,title,subtitle,unit,now,past,*,clock='Months from match',foot='',
         description='',category='Historical paths'):
    if not 1<=len(past)<=5:
        raise ValueError('Use at most five histories per page.')
    assert now['zero']==len(now['y'])-1
    assert all(hist['zero']<len(hist['y'])-1 for hist in past)
    return dict(key=str(key),title=title,subtitle=subtitle,unit=unit,clock=clock,foot=foot,
                category=category,description=description,lines=[now,*past])


def label_line(line):
    return readable(line['start'])+' – '+readable(line['end'])


def save_book(path,title,*,pages=None,markets=None):
    """No CDN or server. data-gzip is optional for large books, file:// safe."""
    if not (bool(pages)^bool(markets)):
        raise ValueError('Pass a list of pages or a packed market database.')
    if pages:
        assert len(pages)==len({p['key'] for p in pages})
    data=dict(title=title)
    data.update(dict(pages=pages) if pages else dict(markets=markets))
    raw=json.dumps(data,allow_nan=False,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    if len(raw)>3_000_000:
        raw='gzip:'+base64.b64encode(gzip.compress(raw.encode(),compresslevel=6,mtime=0)).decode('ascii')
    path.parent.mkdir(parents=True,exist_ok=True)
    template=(HERE/'overlays.html').read_text()
    path.write_text(template.replace('<!--BOOK-->',raw))
    if path.stat().st_size>19_800_000:
        raise RuntimeError(f'Partition the book {path.name}')


def write_index(path,pages,filename):
    rows=[]
    for p in pages:
        for rank,l in enumerate(p['lines']):
            rows.append(dict(chart=p['key'],title=p['title'],category=p['category'],rank=rank,
                             role='historical' if rank else 'current',label=l['label'],start=l['start'],
                             match=l['end'],through=l['through'],clock=p['clock'],
                             figure=filename+'#'+p['key']))
    pd.DataFrame(rows).to_csv(path,index=False)


def png(p,path,dpi=150):
    """Paired with the interactive page. Use first and last printed dates."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator
    from figures import init,txt,section,line,INK,CALM,MUTE
    init()
    f=plt.figure(figsize=(6.6,9.6))
    section(f,p['category'].upper()[:30],readable(p['lines'][0]['end']),.963)
    txt(f,.055,.908,p['title'],min(21,695/max(len(p['title']),1)),INK,'bold')
    txt(f,.055,.858,'\n'.join(wrap(p['subtitle'],64)[:2]),10.4,CALM,linespacing=1.4)
    line(f,.81)
    txt(f,.055,.782,p['unit'],10.4,CALM,'bold')
    txt(f,.947,.782,'Historical continuation  →',10,CALM,'normal','right')
    ax=f.add_axes([.116,.47,.812,.287])
    lo=min(l['x'][0] for l in p['lines'])
    hi=max(l['x'][-1] for l in p['lines'])
    ax.set_xlim(lo,hi)
    ax.axvspan(0,hi,facecolor='#e8f2f5',zorder=0)
    ax.axhline(0,color='#8b9eaa',lw=.85,zorder=1)
    ax.axvline(0,color='#667f8d',lw=1,ls='--')
    ax.grid(axis='y',color=MUTE,lw=.7)
    for i,l in reversed(list(enumerate(p['lines']))):
        x=l['x']
        z=l['zero']
        y=np.asarray(l['y'],float)
        if not i:
            ax.plot(x,y,color='white',lw=3.75,zorder=7)
        markers='o' if len(x)<=19 else None
        ax.plot(x[:z+1],y[:z+1],color=COLORS[i],lw=2.4 if not i else 1.35,
                zorder=8 if not i else 3,alpha=1 if not i else .79,marker=markers,ms=3)
        if i:
            ax.plot(x[z:],y[z:],color=COLORS[i],lw=1.8,zorder=5,marker=markers,ms=3)
        ax.scatter([x[-1]],[y[-1]],color=COLORS[i],s=20 if i else 34,clip_on=False,zorder=10)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=6))
    ticks=[lo,lo/2,0,hi/2,hi]
    show=lambda q:'0' if not q else f'{q:+.2f}'.rstrip('0').rstrip('.').replace('-','−')
    ax.set_xticks(ticks,[show(v) for v in ticks])
    ax.set_xlabel(p['clock'],color=CALM,fontsize=10.5,labelpad=6)
    ax.tick_params(labelsize=10,pad=5)
    txt(f,.056,.377,'Start – match date',11,INK,'bold')
    txt(f,.94,.377,'Through',10.7,CALM,'bold','right')
    line(f,.352)
    for i,l in enumerate(p['lines']):
        y=.326-i*.043
        line(f,y,.056,.09,COLORS[i],3)
        txt(f,.105,y,l['label'],min(10.5,96/max(1,len(l['label']))),INK,'bold' if not i else 'normal')
        txt(f,.338,y,label_line(l),10.3,INK,'bold' if not i else 'normal')
        txt(f,.94,y,readable(l['through']) if i else '—',10.1,CALM,'normal','right')
    if "two_dates" in p:
        # The two-row example leaves space for the historical daily changes.
        h=p["two_dates"]["sessions"]
        indexes=[i for i,k in enumerate((1,3,5,10,20)) if k<h]+[5]
        positions=np.linspace(.27,.94,len(indexes))
        line(f,.205)
        txt(f,.056,.178,"SPX",10.7,INK,"bold")
        for i,xpos in zip(indexes,positions):
            txt(f,xpos,.178,"+"+str((1,3,5,10,20,h)[i]),10,CALM,"bold","right")
        for j,(label,changes) in enumerate(p["two_dates"]["rows"]):
            y=.147-.035*j
            line(f,y,.056,.09,COLORS[j+1],3)
            txt(f,.105,y,label,10.5,INK,"bold")
            for i,xpos in zip(indexes,positions):
                v=changes[i]
                value="—" if v is None else f"{v:+.2f}%".replace("-","−")
                txt(f,xpos,y,value,10,INK,"normal","right")
    line(f,.086)
    txt(f,.055,.05,'\n'.join(wrap(p['foot'] or
        'The black line ends at 0. Each coloured history continues beyond its own match.',68)[:3]),
        9.55,CALM,linespacing=1.3)
    path.parent.mkdir(parents=True,exist_ok=True)
    f.savefig(path,dpi=dpi,metadata={'Software':'C04 · Matplotlib'})
    plt.close(f)
