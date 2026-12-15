"""Phone-format figures. All plotted data are derived, endpoint-relative moves."""
from __future__ import annotations
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib import ticker
import numpy as np
import pandas as pd

PALETTE=('#00639D','#BE4A0B','#00866A','#8052A7','#AC7913')
INK='#102537'
CALM='#536879'
MUTE='#DCE4E7'
GREEN='#00674F'
RED='#A33E29'
PAPER='#FFFFFF'
PANEL='#F2F6F7'


def init():
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,
        'axes.edgecolor':'none','axes.labelcolor':CALM,'xtick.color':CALM,'ytick.color':CALM,
        'xtick.major.size':0,'ytick.major.size':0,'axes.unicode_minus':True,
        'lines.solid_capstyle':'round','axes.axisbelow':True,'path.simplify':False,
        'axes.facecolor':'none','figure.facecolor':PAPER,'figure.dpi':160,'savefig.dpi':170})


def fmt(v, unit, decimals=None, signed=True):
    if not np.isfinite(v):
        return '—'
    d=decimals if decimals is not None else (1 if unit=='bp' else 2)
    out=f'{abs(v):.{d}f}'
    if round(abs(v),d)==0:
        return out
    return (('+' if signed else '') if v>0 else '−')+out


def when(iso):
    return pd.Timestamp(iso).strftime('%d %b %Y')


def txt(f,x,y,v,size=11,c=INK,weight='normal',align='left',**kw):
    return f.text(x,y,v,fontsize=size,color=c,ha=align,va='center',weight=weight,**kw)


def line(f,y,x0=.055,x1=.95,c=MUTE,width=.8):
    f.add_artist(Line2D([x0,x1],[y,y],color=c,lw=width,transform=f.transFigure))


def section(f,l,r,y):
    txt(f,.055,y,l,10.7,GREEN,'bold')
    txt(f,.948,y,r,10.6,CALM,align='right')


def plot(ax,record,small=False):
    w=record['w']
    matches=record['matches']
    x=np.arange(-w,61 if matches else 1)
    ax.set_xlim(-w,60 if matches else 0)
    ax.axhline(0,color='#8B9EAA',linewidth=1,zorder=1)
    ax.grid(axis='y',color=MUTE,linewidth=.65)
    if matches:
        ax.axvspan(0,60,facecolor='#EBF3F5',zorder=0)
        ax.axvline(0,color='#7D909D',linewidth=.95,zorder=1,linestyle='--')
        y=np.asarray([m['path'] for m in matches])
        q=np.quantile(y,[.25,.5,.75],axis=0)
        ax.fill_between(x[w:],q[0,w:],q[2,w:],color='#698A9D',alpha=.18,zorder=1.5,lw=0)
        for k,m in reversed(list(enumerate(matches))):
            z=np.array(m['path'])
            ax.plot(x[:w+1],z[:w+1],color=PALETTE[k],alpha=.72 if not small else .57,lw=1.05 if not small else .86)
            ax.plot(x[w:],z[w:],color=PALETTE[k],alpha=.99,lw=1.56 if not small else 1.15)
            ax.scatter([60],[z[-1]],s=20 if not small else 10,color=PALETTE[k],zorder=3,clip_on=False)
        ax.plot(x[w:],q[1,w:],color=INK,lw=1.6 if not small else 1.,linestyle=(0,(3,2)),zorder=4)
    tx=np.arange(-w,1)
    ax.plot(tx,record['path'],color='white',lw=3.7 if not small else 2.5,zorder=5)
    ax.plot(tx,record['path'],color=INK,lw=2.35 if not small else 1.55,zorder=6)
    ax.scatter([0],[0],color=INK,edgecolor='white',lw=.8,s=34 if not small else 14,zorder=7,clip_on=False)
    if matches:
        ticks=[-w,-w//2,0,30,60] if small else [-w,-3*w//4,-w//2,-w//4,0,20,40,60]
    else:
        ticks=[-w,-3*w//4,-w//2,-w//4,0]
    ax.set_xticks(ticks,labels=[f'+{a}' if a>0 else ('0' if a==0 else f'−{abs(a)}') for a in ticks])
    ax.yaxis.set_major_locator(ticker.MaxNLocator(nbins=4 if small else 6,steps=[1,2,2.5,5,10]))
    ax.tick_params(axis='x',labelsize=9 if small else 10.7,pad=6)
    ax.tick_params(axis='y',labelsize=9.5 if small else 10.5,pad=5)
    ax.margins(y=.09)


def card(r,path,first,dpi=170):
    init()
    fig=plt.figure(figsize=(6.6,9.6))
    assets=r['asset']
    stale=int(r.get('stale_days',0))
    title=r['name']
    section(fig,r['group'].upper()+'    /    '+assets,when(r['as_of']),.962)
    txt(fig,.055,.902,title,min(23.5,710/max(1,len(title))),INK,'bold')
    desc=(f"{r['w']} sessions   ·   Rebased to 0 at the match   ·   Daily σ")
    if stale:
        desc=f"{r['w']} sessions   ·   Daily σ   ·   {stale} days stale"
    txt(fig,.056,.852,desc,10.9,RED if stale else CALM)
    line(fig,.822)
    matches=r['matches']
    w=r['w']
    line(fig,.795,.057,.100,INK,2.45)
    txt(fig,.114,.795,f"Current   {when(r['current_start'])} – {when(r['as_of'])}",10.3,INK,'bold')
    if matches:
        fig.add_artist(Line2D([.658,.709],[.795,.795],linestyle=(0,(3,2)),color=INK,lw=1.6,transform=fig.transFigure))
        txt(fig,.735,.795,'Median after 0',10.6)
    else:
        txt(fig,.946,.795,'Daily σ',10.4,CALM,'bold','right')
    ax=fig.add_axes([.113,.485,.82,.283])
    plot(ax,r)
    if matches:
        txt(fig,.057,.415,'Historical moves',15.4,INK,'bold')
        unit=r['unit']
        txt(fig,.948,.415,'Basis points' if unit=='bp' else 'Percent',11,CALM,align='right')
        xpos=[.563,.69,.817,.946]
        txt(fig,.058,.377,'Start – match date',10.8,CALM,'bold')
        for x,h in zip(xpos,[5,10,20,60]):
            txt(fig,x,.377,f'+{h}',11,CALM,'bold','right')
        line(fig,.356)
        matrix=np.array([m['moves'] for m in matches])
        for k,m in enumerate(matches):
            pos=.331-.0395*k
            line(fig,pos,.057,.092,PALETTE[k],3.2)
            txt(fig,.108,pos,f"{when(m['start'])} – {when(m['end'])}",10.0,INK)
            for x,value in zip(xpos,m['moves']):
                txt(fig,x,pos,fmt(value,unit),10.7,GREEN if value>0 else RED if value<0 else CALM,align='right')
        fig.add_artist(Rectangle((.041,.077),.92,.075,transform=fig.transFigure,fc=PANEL,ec='none',zorder=0))
        for y,head,vals in [(.132,'Median',np.median(matrix,axis=0)),(.096,'Higher',(matrix>0).sum(axis=0))]:
            txt(fig,.057,y,head,11,INK,'bold')
            for x,value in zip(xpos,vals):
                txt(fig,x,y,fmt(value,unit) if head=='Median' else f'{value}/{len(matches)}',11,INK,'bold','right')
        txt(fig,.055,.051,'At 0, all paths meet. Shading shows the middle half thereafter.',9.55,CALM)
        txt(fig,.055,.026,f'60-session realised volatility  ·  History from {when(first)}',9.55,CALM)
    else:
        txt(fig,.055,.388,'No complete comparison',16.8,INK,'bold')
        txt(fig,.056,.326,'The public series is too short or fragmented\nto fit a full historical path and the next 60\nsessions before the current window.',12,INK,linespacing=1.5)
        line(fig,.228)
        txt(fig,.056,.183,'The chart ends at the last complete close.\nNo sessions were filled to create a match.',11,CALM,linespacing=1.5)
        txt(fig,.056,.06,f'Observed history from {when(first)}',10.7,CALM)
    fig.savefig(path,dpi=dpi,metadata={'Software':'C04 · Matplotlib'})
    plt.close(fig)


def basket_card(records,path):
    init()
    fig=plt.figure(figsize=(7.1,11.3))
    one=records[0]
    section(fig,'CROSS-MARKET PATHS',when(one['as_of']),.966)
    txt(fig,.054,.917,'Six markets on the same dates',19.5,INK,'bold')
    txt(fig,.055,.877,'Each panel uses its own daily σ. The right side is historical.',11.4,CALM)
    legend=[(INK,one['current_start'],one['as_of'])]+[
        (PALETTE[i],a['start'],a['end']) for i,a in enumerate(one['matches'])]
    for i,(color,start,end) in enumerate(legend):
        x=.056+(i%2)*.456
        y=.845-(i//2)*.030
        line(fig,y,x,x+.028,color,2.8)
        txt(fig,x+.041,y,when(start)+' – '+when(end),10.1,INK,'bold' if i==0 else 'normal')
    for idx,r in enumerate(records):
        row,col=divmod(idx,2)
        left=.10+col*.46
        bottom=.596-row*.238
        txt(fig,left,bottom+.162,r['asset'].split(' · ')[-1],13,INK,'bold')
        ax=fig.add_axes([left,bottom,.38,.137])
        plot(ax,r,True)
    line(fig,.071)
    txt(fig,.055,.048,'Solid black ends at day 0. Dashes trace the median of the five episodes.',10,CALM)
    txt(fig,.055,.024,'Horizons count common sessions. Each leg has an equal weight in the match.',10,CALM)
    fig.savefig(path,metadata={'Software':'C04 · Matplotlib'})
    plt.close(fig)


def generate(records,cov,output):
    folder=output/'charts'
    folder.mkdir(exist_ok=True,parents=True)
    core=cov.set_index('asset')
    desired={}
    basket=[]
    for r in records:
        if r['method']!='vol':
            continue
        if r['group']=='Basket':
            if r['window']=='120':
                basket.append(r)
            continue
        if r['window'] in ['120','60','20']:
            a=r['asset']
            if a not in desired or r['w']>desired[a]['w']:
                desired[a]=r
    for code,r in desired.items():
        card(r,folder/(code+'.png'),core.at[code,'first'])
    if basket:
        basket_card(basket,folder/'BASKET.png')
