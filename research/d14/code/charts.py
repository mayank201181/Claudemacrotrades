"""D14 evidence charts. Run from reviewed CSVs, no data pulls or implicit joins."""
import os
from pathlib import Path
import argparse
ROOT=Path(__file__).resolve().parents[1]
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.work'/'mpl'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mt
import numpy as np
import pandas as pd
import textwrap

D=ROOT/'tables'
NAVY='#162E44'
BLUE='#2A6496'
TEAL='#007D75'
AMBER='#BE5929'
GREY='#536678'
BG='#F8FAFA'
GRID='#DCE3E7'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.edgecolor':GRID,'axes.labelcolor':GREY,
                     'text.color':NAVY,'xtick.color':GREY,'ytick.color':NAVY,'axes.spines.top':False,
                     'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,
                     'axes.facecolor':BG,'figure.facecolor':BG,'axes.axisbelow':True})


def page(k,label,title,subtitle,foot,extra=0):
    fig=plt.figure(figsize=(11,5.55+extra),dpi=155)
    fig.text(.04,.933,f'D14    /    {k:02}     {label.upper()}',color=TEAL,weight='bold',size=10)
    fig.text(.96,.933,'28 DEC 2026     •     DESCRIPTIVE SCAN',color=GREY,size=9,ha='right')
    fig.text(.04,.845,title,weight='bold',size=17.8)
    fig.text(.04,.787,subtitle,size=10.8,color=GREY)
    fig.add_artist(plt.Line2D([.04,.96],[.126,.126],lw=.8,color=GRID,transform=fig.transFigure))
    fig.text(.04,.089,foot[0],size=9.4,color=GREY)
    fig.text(.04,.047,foot[1],size=9.4,color=GREY)
    return fig


def finish(fig,k):
    fig.canvas.draw()
    bbox=fig.bbox
    for t in fig.findobj(matplotlib.text.Text):
        if t.get_visible() and t.get_text() and not t.get_clip_on():
            b=t.get_window_extent()
            assert b.x0>=-2 and b.y0>=-2 and b.x1<=bbox.width+2 and b.y1<=bbox.height+2,(k,t.get_text(),b)
    fig.savefig(ROOT/'charts'/f't{k:02}.png',dpi=155)
    plt.close(fig)


def claims():
    df=pd.read_csv(D/'01_stress.csv')
    q=df.query("series=='initial_claims' and target_release=='2026-12-31'").set_index('state')
    r=pd.read_csv(D/'01_surprise_stats.csv').query("measure=='surprise'").set_index('sample')
    fig=page(1,'US jobless claims','New Jersey alone could matter more than Maine and Maryland',
        '31 Dec 2026  •  Initial claims, thousands  •  Full omission at a 190k national baseline, with no federal estimate',
        ['THIN   Ranges use state shares in the five final December reference weeks, 2021–25. Actual disruption is unknown.',
         'Sources   ETA 539 via Claims Radar, ForexFactoryScraper and TradingView. Release history runs 4 Jan 2007–23 Dec 2026.'])
    ax=fig.add_axes([.22,.235,.71,.485])
    ax.set_xlim(0,19.8)
    ax.set_ylim(-.6,5.8)
    ax.set_xticks(range(0,19,3))
    ax.grid(axis='x',color=GRID)
    ax.tick_params(length=0,pad=8)
    ax.set_yticks([5,4,3,2,1,0],['Maryland','Maine + Maryland','ME + MD + KS','Texas','New Jersey','Last Dec |miss|'])
    for j,group in enumerate(['MD','MD+ME','MD+ME+KS','TX','NJ']):
        a,b=q.loc[group,['min_pressure_k','max_pressure_k']]
        y=5-j
        ax.plot([0,a],[y,y],color='#B7D7D0',lw=3,solid_capstyle='round')
        ax.plot([a,b],[y,y],color=TEAL,lw=11,solid_capstyle='round')
        ax.text(max(9.36,b+.36) if group=='TX' else b+.36,y,f'{a:.1f}–{b:.1f}k   (n=5)',va='center',weight='bold',color=TEAL,size=10.1)
    med=r.loc['last Dec','abs_median']
    base=r.loc['all','abs_median']
    ax.axvline(base,lw=1.25,ls='--',color=AMBER)
    ax.scatter(med,0,color=AMBER,marker='D',s=77,zorder=3)
    ax.text(med-.27,0,f'{med:g}k median  (n={int(r.loc["last Dec","n"])})',ha='right',va='center',weight='bold',color=AMBER)
    ax.text(base+.2,5.37,f'All releases    {base:g}k  (n={int(r.loc["all","n"]):,})',ha='left',va='center',color=AMBER,size=10.4)
    fig.text(.22,.153,'Absolute headline effect or absolute actual minus consensus, thousands',size=9.4,color=GREY)
    finish(fig,1)


def restrictions():
    a=pd.read_csv(D/'02_paired_size.csv').query("asset=='SOX' and group=='shut'").set_index('id')
    events=pd.read_csv(D/'02_windows.csv')
    marks=events[(events.asset=='SOX') & events.phase.isin(['notice','start']) &
                 events.id.isin(a.index) & events.sessions.eq(1)].pivot(index='id',columns='phase',values='pct')
    x=a.join(marks).sort_values('first_close',ascending=False)
    assert np.allclose(x.start.abs()-x.notice.abs(),x.difference_pp,atol=1e-5)
    assert len(x)==8
    fig=page(2,'Trade restrictions','SOX moved more on the notice in six of eight closed-market starts',
             'Absolute move in %   •   Previous close to first responsive close on each date   •   Paired by policy, 1 Jan 2017–24 Dec 2026',
             ['THIN   First US close on or after the start. If rules shared a reopening, pair the earliest notice. No export controls in this set.',
              'Dated policy ledger and Yahoo SOX. The start move was smaller in 50.8% of same-lag pairs (532–546 controls per row).'],.45)
    ax=fig.add_axes([.17,.215,.51,.475])
    ax.set_ylim(-.55,len(x)-.45)
    ax.set_xlim(-.1,5.1)
    ax.tick_params(length=0,pad=7)
    ax.grid(axis='x',color=GRID)
    ax.set_xticks(range(6),[f'{i}%' for i in range(6)])
    ax.set_yticks(range(len(x)),pd.to_datetime(x.first_close).dt.strftime('%d %b %Y'))
    for i,b in enumerate(x.itertuples()):
        ax.plot([abs(b.notice),abs(b.start)],[i,i],color='#B6C3CA',lw=2.2,zorder=2)
        for col,kind,place,marker in [(TEAL,'notice',.755,'o'),(AMBER,'start',.88,'D')]:
            v=getattr(b,kind)
            ax.scatter(abs(v),i,s=56,c=col,marker=marker,zorder=3)
            fig.text(place,.215+.475*(i+.55)/(len(x)+.1),f'{v:+.2f}%',ha='center',va='center',color=col,weight='bold')
    for x0,s,c in [(.04,'First close',NAVY),(.17,'Absolute daily move',NAVY),(.755,'Notice',TEAL),(.88,'Start',AMBER)]:
        fig.text(x0,.714,s,ha='center' if x0>.5 else 'left',size=10,weight='bold',color=c)
    finish(fig,2)


if __name__=='__main__':
    dispatch={1:claims,2:restrictions}
    parser=argparse.ArgumentParser()
    parser.add_argument('topics',type=int,nargs='*')
    for k in (parser.parse_args().topics or dispatch):
        dispatch[k]()
