"""Render a dated comparison with independent holdout labels and matched controls."""
import os
os.environ.setdefault('MPLCONFIGDIR',str(__import__('pathlib').Path('.cache/mpl').resolve()))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def draw(paths,targets):
    comp=pd.read_csv('tables/1_comparisons.csv').set_index('test')
    pairs=pd.read_csv('tables/1_matches.csv')
    colors=['#073b59','#138074','#c06323','#5b6478']
    fig=plt.figure(figsize=(11.4,6.3),facecolor='#f5f7fa')
    fig.text(.055,.904,'Two-year yields on auction days after Christmas',fontsize=19,weight='bold',color=colors[0])
    fig.text(.055,.847,'26–31 December  •  Treasury par yield at close less prior close  •  flats count as misses',fontsize=11,color=colors[3])
    axes=fig.subplots(1,2,gridspec_kw={'width_ratios':[1.45,1]})
    fig.subplots_adjust(top=.72,bottom=.20,left=.085,right=.95,wspace=.54)
    for ax in axes:
        ax.spines[:].set_visible(False)
        ax.set_facecolor('none')
        ax.tick_params(axis='both',length=0,labelsize=10,labelcolor=colors[0])
        ax.set_axisbelow(True)
    ax=axes[0]
    ax.set_title('Every eligible sale   /   bp',loc='left',fontsize=12,color=colors[0],weight='bold',pad=16)
    values=paths.cash_d0_bp
    idx=np.arange(len(paths))
    ax.bar(idx,values,color=[colors[2] if y<2003 else colors[1] for y in paths.date.dt.year],width=.65)
    ax.set_xticks(idx,paths.date.dt.strftime('’%y'),rotation=45)
    ax.axhline(0,lw=.85,color=colors[3])
    ax.grid(axis='y',color='#d9dfe6',lw=.6)
    if (paths.date.dt.year<2003).any():
        ax.axvline((paths.date.dt.year<2003).sum()-.5,lw=1,ls='--',color=colors[3])
    ax=axes[1]
    ax.set_title('Share closing higher',loc='left',fontsize=12,color=colors[0],weight='bold',pad=16)
    stats=[('D14 holiday','scan_all_holiday'),('All D14 sales','scan_all_base'),
           ('Matched',None),('Pre-2003','before_2003_all_holiday'),('No coupon¹','2003_first_no_coupon_weekly')]
    for j,(label,key) in enumerate(stats):
        if key:
            h,n=comp.loc[key,['up','n']]
        else:
            h,n=pairs.match_d0.gt(0).sum(),len(pairs)
        rate=h/n if n else 0
        ax.barh(4-j,rate,color=[colors[1],colors[0],colors[0],colors[2],colors[0]][j],height=.53)
        ax.text(rate+.025,4-j,f'{int(h)}/{int(n)}' if n else 'No cases',va='center',fontsize=9.5,color=colors[0])
    ax.set_yticks(np.arange(4,-1,-1),[k for k,_ in stats])
    ax.set_xticks([0,.5,1],['0%','50%','100%'])
    ax.set_xlim(0,1.17)
    ax.grid(axis='x',color='#d9dfe6',lw=.6)
    fig.text(.055,.075,'¹ First session after Christmas if free of coupon supply since 2003. Each sale has five distinct matches, without reuse.',
             color=colors[3],fontsize=9)
    fig.text(.055,.039,'Sources   US Treasury, Fed H.15, FRED and D14. Orange identifies the earlier auction sample.',color=colors[3],fontsize=9)
    fig.savefig('charts/1.png',dpi=165)
    plt.close(fig)
