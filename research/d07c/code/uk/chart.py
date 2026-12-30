"""Report graphics from the event, path, option and timing ledgers only."""
from pathlib import Path

from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.patches import Rectangle
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
IN, OUT = ROOT/'uk', ROOT/'charts'
INK, MUTED, GRID = '#112c42', '#506477', '#dce4e8'
UP, DOWN, OCHRE = '#00766d','#b64732','#b26a0b'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.labelcolor':MUTED,
                     'text.color':INK,'axes.edgecolor':GRID,'xtick.color':MUTED,'ytick.color':INK})


def init(heading, sub, height):
    fig = plt.figure(figsize=(13.1,height),dpi=150,facecolor='white')
    fig.text(.037,.947,'D07c    /    STERLING     •     21 DEC 2026',size=9,weight='bold',color=UP)
    fig.text(.035,.876,heading,size=19,weight='bold')
    fig.text(.037,.825,sub,size=11,color=MUTED)
    return fig


def save(fig, name, footer):
    fig.text(.037,.045,footer,size=9.1,color=MUTED)
    fig.savefig(OUT/(name+'.png'),dpi=150,facecolor='white')
    plt.close(fig)


def basic(ax,xlim,n,xticks):
    ax.set_xlim(*xlim)
    ax.set_ylim(n-.48,-.52)
    ax.set_axisbelow(True)
    ax.set_xticks(xticks)
    ax.set_yticks(range(n))
    ax.grid(axis='x',color=GRID,lw=.8)
    ax.axvline(0,color=MUTED,lw=.8)
    ax.spines[:].set_visible(False)
    ax.tick_params(axis='both',length=0,pad=6,labelsize=9.5)


def comparison():
    z = pd.read_csv(IN/'paths.csv',parse_dates=['date'])
    held = z[z['sample'].eq('holdout')].reset_index(drop=True)
    options = pd.read_csv(IN/'options.csv.gz',parse_dates=['date'])
    x = options[(options.cut=='ny1700')&(options.mult==1.2)&(options.revision_pp==.1)].tail(6)
    small = x.merge(z[['date','trade_net_pips']],on='date',validate='one_to_one')
    fig = init('A one-tenth upgrade rarely covered the put spread debit',
               'Short EURGBP from +30 minutes to 17:00 New York. Each panel uses the last 30% of its own events, in pips.',6.4)
    left = fig.add_axes([.144,.18,.356,.49])
    right = fig.add_axes([.645,.18,.309,.49])
    fig.text(.037,.742,'All upgrades   /   6 of 7 won in spot',size=13,weight='bold')
    fig.text(.037,.693,'○  Worst move from entry, gross',color=OCHRE,size=9.9)
    fig.text(.257,.693,'●  Spot result, net',color=UP,size=9.9)
    fig.text(.571,.742,'+0.1 pp   /   5 of 6 in spot, 1 of 6 in options',size=13,weight='bold')
    fig.text(.571,.693,'■  Spot result, net',size=9.9,color=UP)
    fig.text(.715,.693,'■  Put spread, net',size=9.9,color=INK)
    basic(left,(-24,98),len(held),[-20,0,20,40,60,80])
    left.set_yticklabels([f'{e.date:%b %Y}    +{e.revision_pp:.1f} pp' for e in held.itertuples()])
    for i,row in held.iterrows():
        lo,y = -row.mae_pips,row.trade_net_pips
        left.plot([lo,y],[i,i],color='#b8c9ce',lw=2,zorder=2)
        left.scatter(lo,i,s=51,facecolor='white',edgecolor=OCHRE,lw=1.65,zorder=3)
        left.scatter(y,i,s=66,facecolor=UP,edgecolor='white',lw=1,zorder=3)
        left.annotate(f'{y:+.1f}',(y,i),xytext=(7,0),textcoords='offset points',
                      ha='left',va='center',size=9.7,weight='bold',color=INK)
    basic(right,(-16,27),len(small),[-10,0,10,20])
    right.set_yticklabels([d.strftime('%b %Y') for d in small.date])
    for j,col,color in [(-.15,'trade_net_pips',UP),(.15,'net_pips',INK)]:
        y = small[col].to_numpy()
        right.barh(np.arange(len(y))+j,y,height=.235,color=color)
        for i,p in enumerate(y):
            right.text(p+np.sign(p)*.52,i+j,f'{p:+.1f}',ha='left' if p>0 else 'right',
                       va='center',fontsize=9,color=color)
    fig.text(.037,.095,'The four large 2021–22 revisions produced 92.5% of summed net returns. Only the three most recent dates appear in both panels.',
             size=9.8,weight='bold')
    save(fig,'eurgbp','OANDA M1 archive and D07b releases. Spot cost 1.2 pips. Bespoke ATM / 99.5% put spread at 1.2 × prior 20-day RV plus 1.2 pips. Indicative only.')


def sweep():
    df = pd.read_csv(IN/'variants.csv.gz')
    df = df[(df.instrument=='EURGBP')&(df.screen=='all')]
    fig = init('Positive near the NY close, less reliable earlier in the day',
               'Held mean net return in bp. Columns show minutes from release to entry. The outlined cell is the +30 minute entry and NY close.',6.9)
    cmap = LinearSegmentedColormap.from_list('profit',[DOWN,'#f7f8f5', '#006a67'])
    norm = TwoSlopeNorm(vmin=-12,vcenter=0,vmax=35)
    order = ['plus60','plus120','plus240','plus360','ldn1600','ny1000','ny1200','ny1500','ny1600','ny1630','ny1700']
    labels = ['Hold 1h','Hold 2h','Hold 4h','Hold 6h','16:00 LDN','10:00 NY','12:00 NY',
              '15:00 NY','16:00 NY','16:30 NY','17:00 NY']
    for l,bucket,title in [(.106,'up','Any upgrade'),(.595,'up1','+0.1 pp upgrade only')]:
        ax=fig.add_axes([l,.178,.372,.527])
        p = df[df.bucket.eq(bucket)].pivot(index='cut',columns='delay',values='mean').loc[order]*100
        ax.imshow(p.to_numpy(),cmap=cmap,norm=norm,aspect='auto')
        ax.set_xticks(np.arange(len(p.columns)), p.columns)
        ax.set_yticks(np.arange(len(p.index)), labels)
        ax.tick_params(axis='both',length=0,pad=5,labelsize=9.7)
        ax.spines[:].set_visible(False)
        ax.set_title(title+'   /   '+str((p>0).to_numpy().sum())+' of 132 positive',
                     loc='left',size=12.3,weight='bold',pad=12)
        for (i,j),v in np.ndenumerate(p.values):
            ax.text(j,i,f'{v:.0f}' if abs(v)>=.5 else '0',size=9,ha='center',va='center',
                    color='white' if v>20 or v< -6 else INK)
        ax.add_patch(Rectangle((4.52,9.52),.96,.96,fill=False,ec='#f2ae2d',lw=2.7))
    fig.text(.037,.085,'All 41 eligible local variants kept the sign. They reuse three sets of held dates. A further 21 local variants had fewer than three holds.',
             size=9.8,weight='bold')
    save(fig,'eurgbp_clocks','OANDA EURGBP, 2008–26. Separate chronological split per cell. Figures rounded to whole bp for display. One common colour scale. Includes 1.2 pips.')


if __name__=='__main__':
    comparison()
    sweep()
