"""Joint sign counts, current-state examples and chart for the daily MAS scan."""
from math import comb

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from common import D


def draw(x,cur):
    fig,(ax,bx)=plt.subplots(1,2,figsize=(11.7,5.55),gridspec_kw={'width_ratios':[1.1,1]})
    ink='#192f43'
    grey='#5a7081'
    pale='#ebf0f4'
    labels=['tighten','unchanged','ease']
    colors=['#087b72','#96aebf','#c35b2e']
    fig.subplots_adjust(top=.725,bottom=.235,left=.08,right=.972,wspace=.38)
    fig.text(.035,.912,'Rising Singapore yields preceded 10 tightenings and 12 holds',size=18.5,weight='bold',color=ink)
    fig.text(.036,.85,'41 MAS statements, April 2011 to October 2026   •   Changes over 20 sessions to the last Singapore close before each decision',size=11,color=grey)
    for a in ax,bx:
        a.spines[['top','bottom','left','right']].set_visible(False)
        a.tick_params(axis='both',length=0,colors=ink,pad=6,labelsize=10)
        a.set_axisbelow(True)
    ax.set_title('Singapore and US two-year yields',loc='left',size=13,color=ink,weight='bold',pad=14)
    ax.set_xlim(-67,68)
    ax.set_ylim(-55,55)
    ax.set_xticks(np.arange(-60,61,20))
    ax.grid(color=pale,lw=.9)
    ax.axhline(0,color='#7791a6',lw=1)
    ax.axvline(0,color='#7791a6',lw=1)
    for key,color,marker,title in zip(labels,colors,['^','o','v'],['Tightened','Held','Eased']):
        q=x[x.stance==key]
        ax.scatter(q['US2 matched'],q.SGS2,c=color,marker=marker,edgecolors='white',s=80,lw=.65,label=title,zorder=3)
    ax.set_xlabel('US move over matching dates (bp)',size=10,color=ink)
    ax.set_ylabel('Singapore move (bp)',size=10,color=ink)
    ax.scatter(cur['US2 matched'],cur.SGS2,marker='*',s=190,c=ink,edgecolors='white',zorder=5)
    ax.annotate('28 Dec',xy=(cur['US2 matched'],cur.SGS2),xytext=(31,-16),color=ink,size=9.5,
                arrowprops=dict(arrowstyle='-',color=ink,lw=1),weight='bold')
    for year in [2022]:
        q=x[x.index.year==year]
        ax.scatter(q['US2 matched'],q.SGS2,facecolors='none',s=190,edgecolors='#08534f',lw=.8,zorder=4)
    ax.legend(ncol=3,loc='upper center',bbox_to_anchor=(.5,-.22),frameon=False,
              columnspacing=1.5,handletextpad=.3,labelcolor=ink,fontsize=10)
    bx.set_title('Decisions by Singapore yield move',loc='left',size=13,color=ink,weight='bold',pad=14)
    bx.set_xlim(0,100)
    bx.set_ylim(-.6,2.7)
    bx.set_yticks([2,1,0],['Up\n23 dates','Down\n18 dates','All\n41 dates'])
    bx.set_xticks([])
    for pos,q in [(2,x[x.SGS2>0]),(1,x[x.SGS2<0]),(0,x)]:
        left=0.
        for key,c in zip(labels,colors):
            n=(q.stance==key).sum()
            w=n/len(q)*100
            bx.barh(pos,w,left=left,height=.55,color=c)
            bx.text(left+w/2,pos,str(n),ha='center',va='center',color='white' if key!='unchanged' else ink,
                    size=11.5 if w>=8 else 10,weight='bold')
            left+=w
    bx.axhline(.48,color=pale,lw=1.2)
    bx.text(0,-.112,'Counts in bars. No unchanged 20-session yields.',transform=bx.transAxes,color=grey,size=10)
    bx.text(0,-.23,'Rings mark the four 2022 tightenings.\nStar shows 27 Nov to 28 Dec 2026, a provisional comparison.',transform=bx.transAxes,color=grey,size=9.5,va='top')
    fig.text(.035,.033,'SGS benchmark, US Treasury on matching dates, MAS statement archive. Year-end legs and underlying marks in t09_turn.csv and t09_spread_dates.csv.',size=8.6,color=grey)
    fig.savefig(D/'charts/t09_mas.png',dpi=170,facecolor='white')
    plt.close(fig)


def render(frame):
    q=frame[frame.asset=='SGS2'].set_index('date')
    x=frame.pivot(index='date',columns='asset',values='pre20').join(q[['stance','off_cycle']])
    cur=pd.read_csv(D/'t09_current.csv').set_index('asset').pre20
    for k,short in [('SGS2','SGS'),('Basket','basket'),('USDSGD','spot')]:
        y=frame[frame.asset==k].set_index('date')
        for h in ['D0','D1','D2']:x[short+'_'+h]=y[h]
    assert np.allclose(x.SGS2-x['US2 matched'],x['SG-US'],atol=1e-7)
    x['SGS_sign']=np.sign(x.SGS2).astype(int)
    x['US_sign']=np.sign(x['US2 matched']).astype(int)
    x['relation']=np.select([x.SGS_sign*x.US_sign<0,x.SGS_sign*x.US_sign==0],['opposite','tie'],'same')
    x['same_as_current']=(np.sign(x[['SGS2','SG-US','Basket']])==np.sign(cur[['SGS2','SG-US','Basket']])).all(axis=1)
    x['policy_sign']=x.stance.map({'tighten':1,'ease':-1,'unchanged':0})
    x['SGS_hit']=x.policy_sign==x.SGS_sign
    x['US_hit']=x.policy_sign==x.US_sign
    x.to_csv(D/'t09_joint.csv',index_label='date',float_format='%.7g')
    for name,rows in [('same',x),('excluding 2022',x[x.index.year!=2022]),('scheduled',x[~x.off_cycle])]:
        print(name,pd.crosstab(rows.relation,rows.stance).to_string(),rows[rows.same_as_current].stance.value_counts().to_dict())
        for k in ['SGS2','SG-US','US2 matched','Basket','Basket 2020-22','BIS']:
            z=rows[rows.stance!='unchanged']
            print(k,len(z),(np.sign(z[k])==z.policy_sign).sum())
    change=x[x.stance!='unchanged']
    assert len(change)==19 and len(x)==41 and change.SGS_hit.sum()==17
    # Illustrative frequencies only, using unconditional observed rates as independent draws.
    print('17 or more aligned, fixed 11 positive and 11 tightenings among 19',
          (1+comb(11,10)*comb(8,1))/comb(19,11))
    for numer,denom,n,k in [(11,41,9,5),(22,41,8,6),(11,41,23,10),(23,41,4,4),(27,41,11,10)]:
        p=numer/denom
        print(f'{k}+ in {n} at {numer}/{denom}',sum(comb(n,i)*p**i*(1-p)**(n-i) for i in range(k,n+1)))
    draw(x,cur)
