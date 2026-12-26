"""D12.5 · Cases behind the first-five-session result."""
import matplotlib.pyplot as plt
import pandas as pd
from sources import ROOT


def chart(frame, summary):
    events = frame.loc[:2026].query('brent_pct <= -5')
    assert events.index.tolist()==[2005,2007,2009,2015,2016,2019,2024]
    assert events.Nifty_S5_pct.lt(0).sum()==7 and events.USDINR_S5_pct.gt(0).sum()==4
    base = summary[(summary.sessions==5) & (summary.split=='all')].set_index('asset')
    assert base.at['Nifty','higher']==13 and base.at['USDINR','higher']==14
    assert frame.loc[:2026].Nifty_S5_pct.ne(0).all()
    ink, muted, teal, clay = '#142E42','#4D6475','#006F78','#B04B19'
    fig = plt.figure(figsize=(11.8,6.5),facecolor='white')

    def mark(x,y,txt,sz=10,weight='normal',color=ink,ha='left'):
        fig.text(x,y,txt,color=color,fontsize=sz,weight=weight,ha=ha,va='center')

    def signed(x,digits=2):
        return f'{x:+,.{digits}f}'.replace('-', '−')

    mark(.033,.935,'After a December Brent fall of 5% or more, Nifty fell in 7 of 7 starts',16.9,'bold')
    mark(.033,.867,'All 25 Januaries, 2002–26  ·  Nifty fell in 12. USDINR rose in 14, against 4 of the 7 cases below.',11.6,color=muted)
    mark(.033,.810,'Last December mark → fifth Nifty session of January     /     Nifty close and same-date ECB USDINR reference',10.8,color=muted)
    mark(.033,.713,'January',10,'bold')
    mark(.178,.713,'Brent',10,'bold',ha='right')
    mark(.287,.713,'FPI flow',10,'bold',ha='right')
    mark(.178,.669,'Dec %',9.5,color=muted,ha='right')
    mark(.287,.669,'Dec INR cr',9.5,color=muted,ha='right')
    for asset,left,width,limits,ticks in [('Nifty',.325,.306,(-6.0,.25),range(-5,1)),
                                          ('USDINR',.668,.286,(-.42,1.58),[0,.5,1,1.5])]:
        mark(left,.713,asset+'    % change',11.4,'bold')
        z = events[asset+'_S5_pct']
        stats = 'Median  '+signed(z.median())+'  (7)   /   all  '+signed(base.at[asset,'median_pct'])+'  (25)'
        mark(left,.669,stats,9.8,color=muted)
        b,h=.249,.384
        ax=fig.add_axes([left,b,width,h])
        ax.set(xlim=limits,ylim=(6.5,-.5),xticks=list(ticks),yticks=[])
        ax.spines[:].set_visible(False)
        ax.tick_params(axis='x',labelsize=9.4,colors=muted,length=0,pad=7)
        ax.axvline(0,color='#8D9EA6',lw=1)
        ax.grid(axis='x',color='#D8E2E6',lw=.75)
        ax.set_axisbelow(True)
        for i,(yr,r) in enumerate(events.iterrows()):
            y=b+h*(6.5-i)/7
            if i%2==0:
                ax.axhspan(i-.5,i+.5,xmin=(-.97 if asset=='Nifty' else -.1),xmax=1.04,
                           color='#F4F7F8',zorder=-2,clip_on=False)
            if asset=='Nifty':
                mark(.033,y,str(yr),10.3)
                mark(.178,y,signed(r.brent_pct),10.3,ha='right')
                mark(.287,y,signed(r.flow_cr,0) if pd.notna(r.flow_cr) else 'unknown',
                     10.3,ha='right',color=muted if pd.isna(r.flow_cr) else ink)
            v=z[yr]
            ax.barh(i,v,height=.47,color=teal if v>0 else clay)
            ax.text(v+(.019 if v>0 else -.019)*(limits[1]-limits[0]),i,signed(v),va='center',
                    ha='left' if v>=0 else 'right',fontsize=9.8,color=ink)
    mark(.033,.133,'Brent fell 5.08% from 30 Nov to 24 Dec 2026. The month is incomplete and the nearby contract can roll.',10.7,'bold')
    mark(.033,.077,'Brent uses last November → last December close. FPI is net equity by report month. Sources   NSE and NSDL mirrors, ECB, nearby futures.',9.2,color=muted)
    fig.savefig(ROOT/'charts/t5.png',dpi=155)
    plt.close(fig)
