"""Dot plot of each nominal 60–100% meeting-price observation."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from t04_inputs import D

p=pd.read_csv(D/'t04_episodes.csv',parse_dates=['date','meeting'])
f=p.loc[p.bin.eq('mostly')].copy()
fig,ax=plt.subplots(figsize=(10,5.9))
fig.subplots_adjust(left=.17,bottom=.19,right=.96,top=.79)
ink='#18314b'
teal='#087e7b'
red='#c34b29'
ax.axvspan(15,25,color='#eaf4f2')
ax.axvline(15,linewidth=1,linestyle='--',color='#7c8b89')
for y,r in enumerate(f.itertuples()):
    ax.plot([r.prior_bp,r.close_bp],[y,y],color=ink,lw=1.6)
    ax.scatter(r.prior_bp,y,s=53,c='white',edgecolor=ink,zorder=4)
    ax.scatter(r.close_bp,y,s=23,c=red if r.close_bp<=15 else teal,zorder=5)
    if pd.notna(r.next_bp):
        ax.scatter(r.next_bp,y+.18,s=18,c='#78859b',marker='v',zorder=6)
    ax.text(27.7,y,'Pending' if pd.isna(r.delivered) else 'Held' if not r.delivered else '+25',
            ha='center',va='center',color=ink,fontsize=9)
    if r.prior_bp!=r.stable_prior:
        ax.text(5.1,y-.15,'Prior falls to 4.5 with normalized fixing',fontsize=8,color=red,va='bottom')
ax.set_xlim(-1,29.7)
ax.set_ylim(len(f)-.45,-.65)
ax.set_yticks(range(len(f)),f.date.dt.strftime('%d %b %Y'))
ax.set_xticks([0,5,10,15,20,25])
ax.text(27.7,-.87,'Decision',color=ink,ha='center',fontsize=9)
ax.grid(axis='x',color='#8492a2',alpha=.2)
ax.tick_params(length=0,pad=7,colors=ink,labelsize=9)
for spine in ax.spines.values():spine.set_visible(False)
fig.text(.045,.93,'Only two clusters closed below the 60% line',fontsize=18,color=ink,weight='bold')
fig.text(.045,.875,'Fed funds futures  ·  expected change at next FOMC, bp  ·  12 clusters  ·  Jan 2007 to 28 Dec 2026',color=ink,fontsize=10)
fig.text(.045,.83,'○  Prior close      ●  Last release day close      ▼  Next close if before meeting      Shading  >15 to 25 bp',color=ink,fontsize=10)
fig.text(.045,.075,'At or below 15 bp by that close     2/12 clusters     ·     2/27 ordinary days     ·     9/68 all dates in range',color=ink,fontsize=10,weight='bold')
fig.text(.045,.032,'Yahoo ZQ, Fed H.15 and C12 strip method. The 31 May 2016 fixing distorted June pricing. March 2018 repeats one decision.',fontsize=9,color='#465c70')
fig.savefig(D/'charts/t04_fed.png',dpi=170)
