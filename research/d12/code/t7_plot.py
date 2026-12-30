"""Release marks, ordered chronologically within each observation window."""
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import pandas as pd
from sources import ROOT, TABLES


def chart():
    x = pd.read_csv(TABLES/'t7_reactions.csv', parse_dates=['release'])
    x = x[x.asset=='10y']
    misses = x[(x.group=='Miss') & x.pre10_to_11.notna()]
    jan = x[x.early_Jan]
    assert len(misses)==9 and len(jan)==20 and (misses.pre10_to_11<0).all()
    g = pd.read_csv(TABLES/'t7_groups.csv').query('asset=="10y"').set_index(['scope','horizon','group'])
    navy, grey, teal, rust, pale = '#142E42','#4D6475','#006F78','#B74919','#BCCAD3'
    colors = {'Miss':rust,'Ordinary':'#547689','Beat':teal,'Warm-up':pale}
    fig = plt.figure(figsize=(11.7,8.35),facecolor='white')
    def text(x,y,s,size=11,color=grey,bold=False,align='left'):
        fig.text(x,y,s,fontsize=size,color=color,weight='bold' if bold else 'normal',ha=align)
    def number(v):
        if not v:
            return '0'
        return f'{v:+.2f}'.replace('-','−').rstrip('0').rstrip('.')
    def plot(y,source,col,ylim,ticks,fmt):
        ax = fig.add_axes([.071,y,.89,.223])
        values = source[col].values
        groups = source.group
        ax.bar(range(len(source)),values,width=.62,color=[colors[q] for q in groups],zorder=3)
        ax.set(ylim=ylim,xlim=(-.65,len(source)-.35))
        ax.set_yticks(ticks)
        ax.set_xticks(range(len(source)),source.release.dt.strftime(fmt))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _:number(y)))
        ax.tick_params(axis='both',labelsize=9.5,length=0,pad=6,colors=grey)
        ax.spines[:].set_visible(False)
        ax.grid(axis='y',color='#DDDFE6',linewidth=.66,zorder=0)
        ax.axhline(0,color='#8CA2AE',linewidth=1)
        for i,v in enumerate(values):
            ax.annotate(number(v),(i,v),xytext=(0,4 if v>=0 else -4),
                        ha='center',va='bottom' if v>=0 else 'top',textcoords='offset points',
                        fontsize=9.8,color=navy,weight='bold',bbox=dict(facecolor='white',edgecolor='none',pad=.3))
    def comparisons(y,scope,h):
        text(.036,y,'Lower / n   ·   median bp',10.1,grey,True)
        for loc,key in zip([.256,.431,.65,.813],['Miss','Ordinary','Beat','All']):
            r = g.loc[(scope,h,key)]
            text(loc,y,f'{key}  {r.down}/{r.n}   ·   {number(r["median"])}',
                 10.2,colors.get(key,navy),True)
    text(.036,.94,'ISM manufacturing and the US 10-year yield',19.5,navy,True)
    text(.036,.897,'All nine large misses with first-hour data saw yields fall. Only two were in January.',12.5)
    text(.036,.835,'First hour  |  All months, misses of at least 1 SD',13.2,navy,True)
    text(.962,.835,'Just before 10:00 → 11:00 New York, bp',10.4,align='right')
    plot(.588,misses,'pre10_to_11',(-11.6,.6),[-10,-8,-6,-4,-2,0],'%d %b %y')
    comparisons(.515,'All months','pre10_to_11')
    text(.036,.446,'Full day  |  Every January release, 2007–26',13.2,navy,True)
    text(.962,.446,'Prior close → release close, bp',10.4,align='right')
    plot(.195,jan,'prior_to_D0',(-18,26),[-15,-10,-5,0,5,10,15,20],'%Y')
    comparisons(.124,'1–8 Jan','prior_to_D0')
    text(.036,.068,'Miss / beat uses actual minus ForexFactory forecast divided by prior error SD. January 2007 is unscored.',10)
    text(.036,.035,'Sources   TradingView US10Y and Yahoo ^TNX for 95 timed releases since 2019. Fed / Treasury for daily yields.',10)
    fig.savefig(ROOT/'charts/t7.png',dpi=160)
    plt.close(fig)


if __name__=='__main__':
    chart()
