"""The figure is sourced exclusively from the exported comparison table."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

from t01_inputs import D


def draw():
    table=pd.read_csv(D/'t01_splits.csv')
    tab=table[(table.asset=='USDJPY') & (table.split=='h1_dir') & (table.level=='down')].set_index('leg')
    ink,muted,teal,amber,sub='#112B40','#4E6476','#007969','#B15729','#E2E9EB'
    labels=[('miss','Miss ≥50k',teal),('ordinary','Within 50k',amber),('beat','Beat ≥50k',muted),('all','All releases',ink)]
    fig,axes=plt.subplots(1,3,figsize=(12.6,5.0),dpi=150)
    fig.subplots_adjust(left=.143,right=.963,bottom=.26,top=.695,wspace=.20)
    fig.text(.035,.925,'Payroll misses stand out before the New York close',ha='left',
             va='center',fontsize=20,weight='bold',color=ink)
    fig.text(.035,.83,'USDJPY rose in the window shown  •  Only releases with a fall from just before 08:30 to 09:30 New York',
             fontsize=12,color=muted)
    for i,(ax,(w,title)) in enumerate(zip(axes,[('to_c','09:30 to 17:00 that day'),
                                              ('c1','First close to next close'),
                                              ('c2','First close to two closes later')])):
        row=tab.loc[w]
        ax.set_axisbelow(True)
        ax.set_xlim(0,1.15)
        ax.set_ylim(-.55,3.65)
        ax.set_xticks([0,.25,.5,.75,1])
        ax.set_xticklabels(['0','25','50','75','100%'],fontsize=9,color=muted)
        ax.set_yticks([])
        ax.tick_params(length=0,pad=8)
        ax.grid(axis='x',ls='-',lw=.8,color=sub)
        ax.axvline(.5,color=muted,ls=':',lw=1.2,zorder=1)
        ax.set_title(title,loc='left',fontsize=11.7,weight='bold',color=ink,pad=13)
        for j,(g,label,col) in enumerate(labels):
            y=3-j
            n,h=int(row[g+'_n']),int(row[g+'_up'])
            width=h/n
            ax.barh(y,width,height=.43,color=col,zorder=3)
            ax.text(width+.025,y,f'{h}/{n}',ha='left',va='center',fontsize=10.5,weight='bold',color=col)
            if i==0:
                ax.text(-.06,y,label,ha='right',va='center',fontsize=11.3,color=col,weight='bold')
        for spine in ax.spines.values():
            spine.set_visible(False)
    fig.text(.035,.116,'Jan 2007 to Dec 2026   /   Each close is 17:00 New York. A rise need not recover the initial loss.',
             color=ink,fontsize=10.5)
    fig.text(.035,.049,'Sources   ForexFactoryScraper consensus, first-print payrolls verified against ALFRED, OANDA one-minute and daily bars.',
             color=muted,fontsize=9.4)
    fig.savefig(D/'charts/t01_payrolls.png',facecolor='white',dpi=160)
    plt.close(fig)


if __name__=='__main__':
    draw()
