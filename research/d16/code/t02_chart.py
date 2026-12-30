"""Two sides of a mixed ISM. No inferred or blended D0/D−1 starting marks."""
import os
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR',str(Path(__file__).resolve().parents[1]/'.cache/t02/mpl'))
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

from t02_inputs import HOME, DETAIL


def draw():
    x=pd.read_csv(DETAIL/'t02_reactions.csv')
    rates=x[x.asset.eq('TY')&x.headline.ne(0)]
    metal=x[x.asset.eq('Gold')]
    fig,axes=plt.subplots(ncols=2,figsize=(13.2,6.5),dpi=150)
    navy,gray,blue,amber='#132e47','#4f6476','#026c82','#ae5508'
    fig.patch.set_facecolor('#ffffff')
    fig.subplots_adjust(left=.07,right=.98,bottom=.20,top=.71,wspace=.17)
    fig.text(.037,.93,'What moved when ISM prices and the headline diverged?',fontsize=19,
             fontweight='bold',color=navy)
    fig.text(.038,.875,'From the last bar before 10:00 New York to each endpoint  •  Bars show shares, labels show counts',
             fontsize=11,color=gray)
    times=['m30','m60','close','next']
    for ax,a,left,right,clr,title,clock in [
            (axes[0],rates,rates.discord,~rates.discord,blue,'10y futures followed the headline','15:00'),
            (axes[1],metal,metal.cell.eq('beat_miss'),~metal.discord,amber,'Gold fell when the headline beat and prices missed','13:30')]:
        ax.text(0,1.19,title,transform=ax.transAxes,color=navy,fontsize=12,fontweight='bold')
        labels=['Opposite signs' if ax==axes[0] else 'Beat / prices miss','Ordinary ISM','All eligible']
        marks=np.arange(4)*1.28
        for j,(label,sub,col) in enumerate(zip(labels,[a[left],a[right],a],[clr,'#97a7b9','#e1e6eb'])):
            votes=[]
            for w in times:
                e=sub[sub[w].notna()]
                wins=(e[w]*e.headline<0).sum() if ax==axes[0] else e[w].lt(0).sum()
                votes.append((wins,len(e)))
            vals=[100*p/n for p,n in votes]
            bars=ax.bar(marks+(j-1)*.35,vals,width=.317,color=col,label=label,zorder=3)
            for b,(p,n) in zip(bars,votes):
                ax.text(b.get_x()+b.get_width()/2,b.get_height()-2.5,f'{p}/{n}',
                        color='white' if j==0 else navy,fontsize=9.2,rotation=90,va='top',weight='bold',ha='center')
        ax.legend(frameon=False,loc='lower left',bbox_to_anchor=(-.02,1.03),ncols=3,fontsize=9,
                  handlelength=1.1,columnspacing=1.4,labelcolor=gray)
        ax.spines[:].set_visible(False)
        ax.set_xticks(marks,['10:30','11:00',f'Day 0\n{clock}',f'Next session\n{clock}'])
        ax.set_yticks([0,25,50,75,100],['0','25','50','75','100%'])
        ax.set_ylim(0,100)
        ax.set_xlim(-.64,marks[-1]+.64)
        ax.tick_params(axis='both',colors=gray,length=0,labelsize=9,pad=6)
        ax.grid(axis='y',color='#e7ebef',zorder=0)
    fig.add_artist(Line2D([.04,.98],[.115,.115],transform=fig.transFigure,color='#d7dee5'))
    fig.text(.04,.072,'TY  •  Jan 2007–Dec 2026. Futures up on a miss or down on a beat. Flat prices count as neither. Next close on 3 Jul 2007 was 14:00 NY.',
             color=gray,fontsize=8.8)
    fig.text(.04,.034,'Gold  •  May 2017–Dec 2026, spot then GC. Ordinary includes same-sign prints and ties. Sources include Forex Factory, nl2992, Exness and Yahoo.',
             color=gray,fontsize=8.8)
    fig.savefig(HOME/'charts/t02_ism.png',dpi=145)
    plt.close(fig)


if __name__=='__main__':
    draw()
