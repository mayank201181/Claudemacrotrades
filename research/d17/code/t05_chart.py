"""D17 §5. Show every first trigger and its independent outcomes, including pending."""
from common import D
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

C = D/'cases'
ink, blue, teal, red, gray, faint = '#162638', '#185D9E', '#087461', '#B54330', '#51657A', '#D7E2ED'

def chart():
    c=pd.read_csv(C/'t05_cases.csv').query('primary').copy()
    w=pd.read_csv(C/'t05_windows.csv').query("h=='21'")
    s=pd.read_csv(C/'t05_summary.csv').query("era=='all' and h=='21' and base=='post_low'").set_index('rule')
    m=c.merge(w[['date','rv_minus_vix','spx_pct','vix_delta']],on='date')
    m=m.sort_values(['rule','date']).reset_index(drop=True)
    y=np.arange(len(m))+.52*m.rule.eq('ltmed').to_numpy()
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'text.color':ink,
                         'axes.labelcolor':ink,'xtick.color':gray,'ytick.color':ink})
    fig=plt.figure(figsize=(13.6,7.7),dpi=156,facecolor='white')
    fig.text(.034,.95,'05   /   S&P 500     •     VIX AFTER A 10% CORRECTION     /     1990 – 30 DEC 2026',
             fontsize=10,color=blue,weight='bold')
    fig.text(.034,.883,'Realised volatility exceeded a sub-17 VIX twice, both in 2018',fontsize=21,weight='bold')
    fig.text(.034,.835,'First VIX close below each threshold within 1–10 sessions of a running low. The two rules can share a correction.',
             fontsize=11.5,color=gray)
    cols=[(.033,.176),(.221,.148),(.398,.24),(.691,.263)]
    tab,flags,price,vol = [fig.add_axes([a,.274,b,.48]) for a,b in cols]
    for ax in [tab,flags,price,vol]:
        ax.set_ylim(y[-1]+.55,-.55)
        ax.tick_params(axis='both',length=0,labelsize=9.5,pad=7)
        ax.set_yticks([])
        ax.spines[:].set_visible(False)
        for i,r in m.iterrows():
            if pd.isna(r.spx_pct):
                ax.axhspan(y[i]-.47,y[i]+.47,color='#EAF2FA',lw=0,zorder=-2)
            elif i%2==0:
                ax.axhspan(y[i]-.47,y[i]+.47,color='#F5F8FA',lw=0,zorder=-2)
        ax.axhline((y[3]+y[4])/2,color='#93A6BA',lw=.9)
    tab.set_xlim(0,1)
    tab.set_xticks([])
    flags.set_xlim(0,1)
    flags.set_xticks([])
    for ax in [price,vol]:
        ax.set_axisbelow(True)
        ax.grid(axis='x',lw=.7,color=faint)
        ax.axvline(0,color='#768697',lw=1)
    price.set_xlim(-13.5,13)
    price.set_xticks([-10,-5,0,5,10],[f'{p}%' for p in [-10,-5,0,5,10]])
    vol.set_xlim(-10.7,21)
    vol.set_xticks([-10,-5,0,5,10,15,20])
    for ax,head,x in [(tab,'Cut',.036),(tab,'Decision',.42),(flags,'Linked',.24),
                      (flags,'Regime',.76),(price,'S&P return, %',.5),(vol,'Realised less VIX, vol pts',.5)]:
        ax.text(x,1.037,head,transform=ax.transAxes,fontsize=10.8,weight='bold',
                ha='left' if ax is tab else 'center')
    for i,r in m.iterrows():
        tab.text(.036,y[i],'< 17' if r.rule=='lt17' else '< median',va='center',fontsize=10,color=blue,weight='bold')
        tab.text(.42,y[i],pd.Timestamp(r.date).strftime('%d %b %Y'),va='center',fontsize=10.1)
        for label,x in [('linked',.24),('regime',.76)]:
            k=r[label+'_known']
            n=r[label+'_yes']
            if k!=5:
                flags.text(x,y[i],'n/a',va='center',ha='center',color=gray,fontsize=10)
                continue
            coords=np.linspace(x-.155,x+.155,5)
            flags.scatter(coords,[y[i]]*5,s=38,c=[blue if j<n else '#D0DCE7' for j in range(5)],
                          edgecolors='white',linewidths=.4,zorder=2)
        for ax,num in [(price,r.spx_pct),(vol,r.rv_minus_vix)]:
            if pd.isna(num):
                ax.text(.505,y[i],'pending',ha='center',va='center',transform=ax.get_yaxis_transform(),
                        color=blue,fontsize=9.8,weight='bold',bbox=dict(facecolor='#EAF2FA',edgecolor='none',pad=1))
                continue
            color=teal if num>0 else red
            ax.barh(y[i],num,height=.37,color=color)
            label=f'{num:+.2f}'.replace('-','−')
            dx=.43 if num>=0 else -.43
            ax.text(num+dx,y[i],label,ha='left' if num>=0 else 'right',va='center',fontsize=9.6,weight='bold',color=ink)
    fig.text(.034,.182,'THIN    /    Median vs all comparable post-low dates at +21 sessions',fontsize=10.4,color=ink,weight='bold')
    for rule,x,name in [('lt17',.034,'< 17'),('ltmed',.508,'< median')]:
        z=s.loc[rule]
        val=(f'{name}   {z.n:.0f} / {z.base_n:.0f}      S&P {z.spx_median_pct:+.2f}% vs {z.base_spx_median_pct:+.2f}%'
             f'      RV gap {z.rv_minus_vix_median:+.2f} vs {z.base_rv_minus_vix_median:+.2f}').replace('-','−')
        fig.text(x,.143,val,fontsize=10.25,color=blue,weight='bold')
    fig.text(.034,.087,'S&P from next open to +21 close. Annualised close-to-close volatility from decision to +21 less decision VIX. No option premium observed.',
             fontsize=9.5,color=gray)
    fig.text(.034,.049,'Blue dots count confirmations out of five per layer. Missing inputs give n/a. Post-low dates overlap. Sources and December legs in the study files.',
             fontsize=9.5,color=gray)
    fig.savefig(D/'charts/t05_volatility.png',facecolor='white')
    plt.close(fig)

if __name__=='__main__':
    chart()
