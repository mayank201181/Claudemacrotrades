"""Reproduce the forecast-comparison panel."""
from pathlib import Path
import os

from t01_inputs import CACHE, OUT, ROOT

os.environ.setdefault('MPLCONFIGDIR',str(CACHE/'mpl'))
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import pandas as pd


def render():
    matplotlib.rcParams.update({'svg.fonttype':'none','svg.hashsalt':'d16-china',
                                'font.family':'DejaVu Sans','text.color':'#1C324A'})
    rates=pd.read_csv(OUT/'t01_hit.csv').set_index(['split','subset'])
    order=[('All eligible pairs','all','all'),
           ('Under 0.5σ','size','<0.5'),('0.5σ to under 1σ','size','0.5 to <1'),('1σ or larger','size','>=1'),
           ('Regular weekday','calendar','ordinary'),('Weekend','calendar','weekend'),
           ('Pre-holiday','calendar','pre-holiday'),('Holiday  ·  THIN','calendar','on holiday'),
           ('Dec to Jan  ·  THIN','year_turn','cross turn'),('RatingDog era','era','RatingDog')]
    fig=plt.figure(figsize=(10.6,5.8),facecolor='white')
    ax=fig.add_axes([.036,.165,.93,.635])
    teal='#006F68';coral='#AC4D21';gray='#576C80';light='#E1E8ED'
    fig.text(.036,.93,'The official surprise matched the private one in half the pairs',
             fontsize=16.5,weight='bold')
    fig.text(.036,.875,'Jan 2010–Nov 2026 reference months  •  NBS first, then the same month’s private final  •  No ties',
             fontsize=11,color=gray)
    ax.set_xlim(9,98);ax.set_ylim(-.6,10.45);ax.axis('off')
    for v in range(40,81,10):
        ax.plot([v,v],[-.45,9.43],color=light if v!=50 else '#9DAAB4',lw=1,zorder=0)
        ax.text(v,10,f'{v}%',color=gray,ha='center',va='center',fontsize=10)
    ax.text(9,10,'NBS release',fontsize=10,weight='bold',va='center')
    ax.text(86,10,'NBS',color=teal,fontsize=10,ha='center',weight='bold',va='center')
    ax.text(95,10,'Mode',color=coral,fontsize=10,ha='center',weight='bold',va='center')
    for i,(label,group,key) in enumerate(order):
        y=9-i
        if i in (1,4,8):
            ax.plot([9,98],[y+.5,y+.5],color=light,lw=1,zorder=0)
        r=rates.loc[(group,key)]
        a=100*r.same_rate;b=100*r.subset_mode_rate
        ax.text(9,y,label,fontsize=10.7,weight='bold' if not i else 'normal',va='center')
        ax.plot([a,b],[y+.09,y-.09],color='#A5B7C3',lw=1.5,zorder=1)
        ax.scatter([a],[y+.09],s=64,c=teal,ec='white',lw=.9,zorder=3)
        ax.scatter([b],[y-.09],s=53,c=coral,marker='D',ec='white',lw=.9,zorder=2)
        for xx,hits,col in [(86,r.same,teal),(95,r.subset_mode_hits,coral)]:
            ax.text(xx,y,f'{int(hits)}/{int(r.n)}',color=col,fontsize=10.8,ha='center',va='center',
                    weight='bold' if not i else 'normal')
    fig.text(.036,.102,'●  Follow the NBS sign',color=teal,weight='bold',fontsize=10)
    fig.text(.30,.102,'◆  Always guess the more common private sign within each row, in hindsight',color=coral,
             weight='bold',fontsize=10)
    fig.text(.036,.045,'ForexFactoryScraper  •  Actual less own forecast, scaled by prior 36 months’ surprise SD (min 12). Forecasts may reflect models.',
             color=gray,fontsize=9.3)
    fig.savefig(ROOT/'charts/t01.svg', metadata={'Date':None,'Title':'Official and private Chinese manufacturing PMI surprises'})
    svg=ROOT/'charts/t01.svg'
    svg.write_text('\n'.join(row.rstrip() for row in svg.read_text().splitlines())+'\n')
    fig.savefig(CACHE/'preview.png',dpi=125)
    plt.close(fig)


if __name__=='__main__':
    render()
