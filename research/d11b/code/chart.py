"""Render the single chart from the finished ledger and the same adjusted tape."""
import json
import os

from sources import CACHE, ROOT, verify

os.environ.setdefault('MPLCONFIGDIR', str(CACHE/'mpl'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

from analyse import cohort, mark, stats


def strip(x, dx=.103):
    """Stack close observations vertically. The x coordinate never moves."""
    x = np.array(sorted(x))
    y = np.zeros(len(x))
    for j in range(len(x)):
        gap = (x[j]-x[:j])/dx
        near = gap < 1
        lo = y[:j][near] - (1-gap[near]**2)**.5
        hi = y[:j][near] + (1-gap[near]**2)**.5
        candidates = sorted([0, *hi, *lo],key=abs)
        y[j] = next(a for a in candidates if not ((lo<a) & (hi>a)).any())
    return x, y


def draw():
    verify()
    report = json.loads((CACHE/'tests.json').read_text())
    d = pd.read_csv(ROOT/'events.csv')
    old = d[d['sample'].eq('scan')]
    control_dates = pd.to_datetime(' '.join(old.dates).split())
    base = mark(cohort()).set_index('release').loc[control_dates,'p10']
    new = d[d.independent]
    assert stats(old.p10) == report['next']['events']
    assert stats(base) == report['controls']['trend']
    assert stats(new.p10) == report['fresh']['unshared']['events']
    ink, label, rule = '#112F44','#4B6170','#CCD7DD'
    teal, grey, rust = '#006F71','#738492','#B74621'
    plt.rcParams.update({'font.family': 'DejaVu Sans','text.color':ink,
                         'axes.unicode_minus':True, 'font.size':11})
    fig = plt.figure(figsize=(12.5,5.85),dpi=144,facecolor='white')
    axes = fig.add_axes([.203,.245,.567,.495],xlim=(-4,3.5),ylim=(-.57,2.57))
    def label_at(x,y,s,**kw):
        fig.text(x,y,s,va='center',**kw)
    def rule_at(y, color=rule):
        fig.add_artist(Line2D([.036,.966],[y,y],lw=.8,c=color,transform=fig.transFigure))
    label_at(.036,.931,'TREASURY FUTURES    /    D11b',fontsize=10.5,color=teal,weight='bold')
    label_at(.966,.931,'Through 24 December 2026',fontsize=10,ha='right',color=label)
    label_at(.036,.847,'The median ZN move reversed in fresh episodes',fontsize=21.5,weight='bold')
    label_at(.036,.777,'Change in ZN points over ten settlements, measured from the first settlement after publication.',
             fontsize=11.5,color=label)
    axes.spines[:].set_visible(False)
    axes.tick_params(length=0,axis='x',labelcolor=label,pad=5,labelsize=10)
    axes.set_yticks([])
    axes.set_xticks(range(-4,4),[f'{v:+d}'.replace('-','−') if v else '0' for v in range(-4,4)])
    for x in range(-4,4):
        axes.axvline(x,c='#6A7C89' if x==0 else '#E1E8EB',lw=1.15 if x==0 else .7,zorder=0)
    for y in [0.5,1.5]:
        rule_at(.245+.495*(y+.57)/3.14, '#DEE6EA')
    label_at(.036,.714,'SAMPLE',weight='bold',fontsize=9.2,color=label)
    label_at(.85,.714,'LOWER',ha='center',weight='bold',fontsize=9.2,color=label)
    label_at(.965,.714,'MEDIAN',ha='right',weight='bold',fontsize=9.2,color=label)
    series = [
        (2,old.p10,'Original ZN','D11 discovery',teal),
        (1,base,'Trend matches','5 per original event',grey),
        (0,new.p10,'Fresh episodes','No overlap with D11',rust)]
    for row, values, name, note, color in series:
        yy = .245+.495*(row+.57)/3.14
        label_at(.036,yy+.015,name,color=ink,fontsize=12.4,weight='bold')
        label_at(.036,yy-.024,note,color=label,fontsize=9.4)
        x,y = strip(values)
        assert x.min()>-4 and x.max()<3.5 and abs(y).max()<=4.25
        axes.scatter(x,row+.106*y,s=43,facecolors=color,edgecolors='white',linewidths=.85,zorder=3)
        med = np.median(x)
        axes.vlines(med,row-.395,row+.395,color=ink,lw=2.4,zorder=2)
        label_at(.85,yy,f'{(x<0).sum()} / {len(x)}',fontsize=13.2,weight='bold',ha='center',color=color)
        label_at(.965,yy,f'{med:+.3f}'.replace('-','−'),fontsize=13.2,ha='right',weight='bold')
    rule_at(.158)
    label_at(.036,.112,'Each dot is one observation. Dark bars mark medians. The 40 matched observations span 38 release dates.',
             fontsize=10,color=label)
    label_at(.036,.058,'Sources   CFTC futures-only TFF and roll-adjusted ZN. Four early episodes use historical backfills.',
             fontsize=9.6,color=label)
    fig.savefig(ROOT/'zn_confirmation.png',dpi=144,metadata={'Software':'D11b'})
    plt.close(fig)


if __name__ == '__main__':
    draw()
