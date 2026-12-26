"""Year-end windows of the 10y constant-maturity yield."""
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import pandas as pd

from sources import ROOT, TABLES


def chart():
    data = pd.read_csv(TABLES/'t8_releases.csv', parse_dates=['release'])
    days = data.loc[data.asset.eq('10y') & data.turn].reset_index(drop=True)
    assert len(days) == 21 and days.release.dt.month.eq(12).sum() == 1
    g = pd.read_csv(TABLES/'t8_groups.csv')
    g = g[g.asset.eq('10y') & g.group.eq('26 Dec–8 Jan')].set_index('window')
    ink, muted, teal, gold = '#142E42', '#4D6475', '#006F78', '#BC501B'
    fig = plt.figure(figsize=(11, 7.35), facecolor='white')

    def label(x, y, txt, color=muted, size=10.4, strong=False, align='left'):
        fig.text(x, y, txt, fontsize=size, color=color, weight='bold' if strong else 'normal', ha=align)

    label(.04, .936, 'FOMC minutes at year-end    |    US 10-year yield', ink, 18.5, True)
    label(.04, .885, '21 releases from 26 December through 8 January, 2004–26. Only one fell in December.', muted, 11.5)
    label(.04, .824, '●   Prior close to release close', teal, 11.2, True)
    label(.38, .824, '◆   Same prior close to next close', gold, 11.2, True)
    label(.96, .824, 'Basis points', muted, 10.3, True, 'right')
    ax = fig.add_axes([.075,.339,.885,.443])
    ax.set(xlim=(-.68,20.7),ylim=(-15.4,15.4))
    ax.set_yticks(range(-15,16,5))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:+.0f}'.replace('-','−') if v else '0'))
    ax.set_xticks(days.index, days.release.dt.strftime('%d %b %y'), rotation=55, ha='right', rotation_mode='anchor')
    ax.tick_params(axis='both', labelsize=9.4, colors=muted, length=0, pad=6)
    ax.spines[:].set_visible(False)
    ax.grid(axis='y', color='#DCE5E9',lw=.7)
    ax.axhline(0, color='#738C99', lw=1)
    ax.axvspan(19.5,20.68, color='#FFF2DF', zorder=-1)
    for i,d in days.iterrows():
        x, y = d.prior_close_to_D0, d.prior_close_to_D1
        ax.plot([i-.11,i+.11], [x,y], color='#9CB0BB', lw=1.8, zorder=2)
        ax.scatter(i-.11,x,s=59,c=teal,zorder=3,edgecolors='white',linewidths=.7)
        ax.scatter(i+.11,y,s=44,c=gold,marker='D',zorder=4,edgecolors='white',linewidths=.7)
    for x,title in zip([.04,.46,.70,.96],['MEDIAN ABSOLUTE MOVE', '26 DEC–8 JAN', 'ALL MINUTES', 'OTHER DAYS']):
        label(x,.164,title,muted,9.6,True,'left' if x==.04 else 'right')
    for y, name, window, color in [(.118,'Release close','prior_close_to_D0',teal),
                                   (.078,'Next close','prior_close_to_D1',gold)]:
        row = g.loc[window]
        label(.04,y,name,color,11.1,True)
        for x, key in zip([.46,.70,.96],['','all_','ordinary_']):
            label(x, y, f"{row[key+'med_abs']:g} bp  (n={int(row[key+'n']):,})", ink, 10.9, False, 'right')
    label(.04,.022,'Board release dates and H.15 closes. Each pair uses one start. Other news shares both windows.', muted, 9.6)
    fig.savefig(ROOT/'charts/t8.png', dpi=160)
    plt.close(fig)


if __name__ == '__main__':
    chart()
