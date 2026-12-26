"""One row per late-December closure. Actual HSCEI moves retain their market sign."""
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

from sources import ROOT, TABLES


def chart():
    data=pd.read_csv(TABLES/'t4_events.csv',parse_dates=['pre','reopen'])
    dec=data.loc[data.late_dec].reset_index(drop=True)
    assert len(dec)==16 and dec.open_aligned.sum()==12 and dec.full_gap_kept.sum()==6
    assert data.full_gap_kept.sum()==27 and data.open_aligned.sum()==51
    controls=pd.read_csv(TABLES/'t4_signals.csv').query(
        "asset=='FXI' and group=='holiday' and signal=='either sign' and horizon=='D0'").iloc[0]
    assert (controls.all_kept,controls.all_aligned_opens)==(2030,3923)
    ink,muted,teal,gold='#142E42','#4D6475','#006F78','#BC501B'
    fig=plt.figure(figsize=(11.5,7.5),facecolor='white')
    fig.text(.035,.937,'Hong Kong held the full gap on 6 of 12 openings in FXI’s direction',
             fontsize=16.2,color=ink,weight='bold')
    fig.text(.035,.89,'16 late-December closures, 2005–26   ·   HSCEI from the last Hong Kong close to the reopening open, close and next close',
             fontsize=10.15,color=muted)
    for x,label,ha in [(.035,'REOPEN','left'),(.19,'FXI¹','right'),(.735,'OPEN','right'),
                       (.804,'CLOSE','right'),(.875,'NEXT','right'),(.90,'GAP²','left')]:
        fig.text(x,.83,label,fontsize=9.9,weight='bold',ha=ha,color=muted)
    fig.text(.239,.83,'○   HSCEI open',color=ink,weight='bold',fontsize=10.4)
    fig.text(.42,.83,'●   First close',color=ink,weight='bold',fontsize=10.4)
    fig.text(.615,.83,'%',color=muted,weight='bold',fontsize=10)
    ax=fig.add_axes([.215,.19,.438,.616])
    ax.set(xlim=(-2,7.45),ylim=(len(dec)-.4,-.6),yticks=[],xticks=np.arange(-2,8))
    ax.spines[:].set_visible(False)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v,pos:f'{v:.0f}'.replace('-','−')))
    ax.tick_params(axis='x',labelsize=9,length=0,pad=4,colors=muted)
    ax.grid(axis='x',color='#E1EAEE',lw=.8)
    ax.axvline(0,color='#91A4B1',lw=1.15)
    for i,d in dec.iterrows():
        y=.806-.616*(i+.6)/(len(dec)+.2)
        color,word=(muted,'Opposite') if not d.open_aligned else (
                    (teal,'Held') if d.full_gap_kept else (gold,'Faded'))
        ax.plot([d.gap,d.D0],[i,i],color=color,lw=2.2,zorder=2)
        ax.plot(d.gap,i,marker='o',mec=color,mfc='white',ms=8,mew=1.7,zorder=3)
        ax.plot(d.D0,i,marker='o',mec=color,mfc=color,ms=5.3,zorder=4)
        fig.text(.035,y,d.reopen.strftime('%d %b %Y'),color=ink,fontsize=10.1,va='center')
        for x,r in [(.19,d.FXI),(.735,d.gap),(.804,d.D0),(.875,d.D1)]:
            fig.text(x,y,f'{r:+.2f}'.replace('-','−'),color=ink,ha='right',va='center',fontsize=10.1)
        fig.text(.90,y,word,fontsize=10,weight='bold',color=color,va='center')
    fig.text(.035,.115,'¹ FXI return from the first US open after Hong Kong closed to the last US close before it reopened. All figures in %.',
             fontsize=9.7,color=muted)
    fig.text(.035,.08,'² Held means the first close preserved or extended the entire FXI-aligned gap. Opposite opens are excluded from retention.',
             fontsize=9.7,color=muted)
    fig.text(.035,.039,'Whole gap held    ·    late December 6/12    ·    all eligible closures 27/51    ·    all comparable intervals 2,030/3,923',
             fontsize=10.2,color=teal,weight='bold')
    fig.savefig(ROOT/'charts/t4.png',dpi=155)
    plt.close(fig)


if __name__=='__main__':
    chart()
