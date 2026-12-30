"""Run from the repository checkout with python -B research/d13b/equity/study.py."""
import json
import os

import numpy as np
import pandas as pd

import baskets
import chance
import panel
import paths
from sources import ROOT, CACHE


def chart(main, fresh):
    os.environ.setdefault('MPLCONFIGDIR', str(CACHE / 'matplotlib'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter
    plt.rcParams.update({'font.family': 'DejaVu Sans','font.size':10,'axes.edgecolor':'#d4dce2',
                         'axes.labelcolor':'#263a49','xtick.color':'#3e5567','ytick.color':'#3e5567',
                         'text.color':'#172b3b','axes.titleweight':'bold','axes.titlecolor':'#172b3b'})
    fig = plt.figure(figsize=(12.5,7.2))
    fig.subplots_adjust(left=.085, right=.955, top=.81, bottom=.18, wspace=.43)
    a, b = fig.subplots(1,2,gridspec_kw={'width_ratios':[1.35,1]})
    colors = ['#0a6969','#9aaebf']
    fig.text(.055,.924,'January reversals after a strong dollar',fontsize=19,weight='bold')
    fig.text(.055,.875,'DXY above its 50-close average at year-end  •  Winners and losers ranked on the prior calendar year',fontsize=11)
    prices = pd.read_csv(ROOT/'paths.csv')
    p = prices[prices.test=='D13'].pivot(index='session', columns='year', values='winners_less_losers_pp')
    for col in p:
        if main.loc[col,'gap50']>0:
            a.plot(p.index,p[col],color=colors[0],lw=.85,alpha=.32)
    for select, color, label in [(main.gap50>0, colors[0], 'DXY above'),(main.gap50<=0, '#768699','DXY at or below')]:
        ys = p.columns.intersection(main.index[select])
        a.plot(p.index,p[ys].median(axis=1),color=color,lw=3,label=f'{label} · n={len(ys)}')
    a.set_title('Winners less losers  •  percentage points',loc='left',pad=15,fontsize=12)
    a.axhline(0,color='#435665',lw=.9,ls='--')
    a.set_xlim(0,20)
    a.set_xticks(range(0,21,5))
    a.set_xlabel('Local session from the last December close',labelpad=8)
    a.legend(frameon=False,fontsize=9,loc='best')
    a.grid(axis='y',color='#e7edf0')
    a.set_axisbelow(True)
    for ax in (a,b):
        ax.spines[['left','top','right']].set_visible(False)
        ax.tick_params(length=0,pad=6)
    b.set_title('Years in which winners lagged',loc='left',pad=15,fontsize=12)
    f = fresh.set_index('test')
    for i, (key, name) in enumerate([('D13','D13 local'),('Early','Pre-1995'),('USD','USD indices'),
                                    ('ETFs','Country ETFs'),('Fed broad','Fed broad¹'),('AQR thirds','AQR thirds²')]):
        for j, flag in enumerate(['high','all']):
            y = i + .30*j
            n, x = int(f.loc[key,flag+'_n']), int(f.loc[key,flag+'_hits'])
            value = x/n if n else 0
            b.barh(y,value,height=.22,color=colors[j],label=['Above','All'][j] if i==0 else '')
            b.text(value+.025,y,f'{x}/{n}' if n else 'n/a', va='center',fontsize=9)
    b.set_yticks(np.arange(6)+.15,['D13 local','Pre-1995','USD indices','Country ETFs','Fed broad¹','AQR thirds²'])
    b.set_ylim(5.75,-.55)
    b.set_xlim(0,1.29)
    b.set_xticks([0,.25,.5,.75,1])
    b.xaxis.set_major_formatter(PercentFormatter(1))
    b.legend(frameon=False,ncol=2,loc='upper center',bbox_to_anchor=(.45,-.05),fontsize=9)
    fig.text(.055,.07,'Left: medians across complete 1995–2026 baskets. Thin lines show each DXY-high path. Right: session 20 unless marked.',fontsize=9)
    fig.text(.055,.038,'¹ Fed broad index replaces DXY.  ² Published full-January equity-index momentum. Samples overlap. Sources: D13, Yahoo, Fed, ECB, BIS, AQR.',fontsize=9)
    fig.savefig(ROOT / 'equity.png', dpi=155, facecolor='white')
    plt.close(fig)


def main():
    local, etfs, dxy, vix, world, usd, old, broad = panel.load()
    dollar = baskets.signals(dxy, old, broad)
    print('Inputs checked', flush=True)
    listed = baskets.make(local, range(1972,2027), 'local')
    baskets.lock_scan(listed)
    dollars = baskets.make(usd, range(1995,2027), 'USD')
    funds = baskets.make(etfs, range(1997,2027), 'ETFs')
    panel.export(pd.concat([listed, dollars, funds], ignore_index=True), 'members')
    base, primary, direction, reps, events = baskets.fresh(listed, dollars, funds, dollar)
    assert len(base.dropna(subset=['spread'])) == 25
    assert reps.iloc[0].high_n == 10 and reps.iloc[0].high_hits == 9 and reps.iloc[0].all_hits == 13
    print('Reproduced D13, beginning shuffles', flush=True)
    stats = chance.run()
    stats.update(baskets.matches(base, vix, world))
    baskets.fragile(listed, dollar)
    universes = {'D13': (local,listed), 'Early 3+': (local,listed), 'USD': (usd,dollars), 'ETFs': (etfs,funds)}
    paths.run(universes, events)
    stats.update(fresh=direction, primary=primary, today=baskets.today(dxy, local))
    (ROOT/'stats.json').write_text(json.dumps(stats, indent=2, allow_nan=False)+'\n')
    chart(base, reps)
    print(reps.to_string(index=False))
    print(stats)


if __name__ == '__main__':
    main()
