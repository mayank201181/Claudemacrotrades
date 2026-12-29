"""One aligned annual figure. No interpolation or common scale across panels."""
import os
from vix_sources import CACHE, OUT


def chart(cases):
    os.environ.setdefault('MPLCONFIGDIR',str(CACHE/'mpl'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import matplotlib.ticker as ticker

    fg = '#142d42'
    light = '#d8e1e7'
    fig, axes = plt.subplots(3,1,figsize=(12,7.8),sharex=True)
    fig.subplots_adjust(left=.085,right=.96,bottom=.16,top=.83,hspace=.48)
    fig.text(.085,.942,'The last three US sessions of each year',color=fg,size=21,weight='bold')
    fig.text(.085,.898,'Change in points   /   Settlement to settlement for fixed contracts   /   Vertical scales differ',size=12,color='#435d70')
    for ax,k,name in zip(axes,['VIX','Jan','Feb'],
                         ['VIX index','January future, net','February future, net'],strict=True):
        z=cases.dropna(subset=[k])
        if k!='VIX':
            ax.axvspan(1989.4,2003.5,color='#f0f3f6',zorder=0)
            ax.text(1996.5,.20,'Before VX launched',color='#697f90',fontsize=11,
                    transform=ax.get_xaxis_transform(),ha='center',va='bottom')
        ax.bar(z.year,z[k],width=.70,color=['#006d76' if x>0 else '#b44b2c' for x in z[k]])
        ax.set_axisbelow(True)
        ax.grid(axis='y',color=light,lw=.6)
        ax.axhline(0,color=fg,lw=.9)
        ax.yaxis.set_major_locator(ticker.MaxNLocator(nbins=4))
        ax.set_title(name,loc='left',color=fg,fontsize=13,weight='bold')
        hits=z[k].gt(0).sum()
        ax.set_title(f'{hits}/{len(z)} positive     Median {z[k].median():+.2f}',loc='right',color=fg,fontsize=12)
        ax.set_xlim(1989.4,2025.6)
        ax.set_xticks(range(1990,2026,5))
        ax.spines[:].set_visible(False)
        ax.tick_params(width=0,labelsize=10,colors=fg)
    fig.text(.085,.07,'VX cost of 0.10 point per round trip. The contract never changes during a window. Year labels refer to December.',color=fg,fontsize=10)
    fig.text(.085,.038,'D15 Yahoo VIX closes and Cboe Futures Exchange settlements, 1990–2025. The 2026 window is open.',color='#435d70',fontsize=10)
    fig.savefig(OUT/'year_end.png',dpi=170)
    plt.close(fig)
