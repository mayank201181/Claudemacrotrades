"""Render dated gas moves and the comparison chart."""
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache'/'t08'/'mpl'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

INK, TEAL, ORANGE = '#122942', '#087E7D', '#C45D27'
M1, WS = 'M1_pct','WIN1_SUM1_eur'


def signed(v, prec=2):
    if pd.isna(v):
        return '—'
    return f'{v:+.{prec}f}'.replace('-','−')


def chart(paths, scores):
    p=paths[paths.group.eq('advance')]
    keys = list(p.d0.drop_duplicates().sort_values())
    rows = np.arange(len(keys))
    fig, axes = plt.subplots(1,2,figsize=(12,7.4),gridspec_kw={'width_ratios':[1,1]})
    fig.subplots_adjust(left=.31,right=.966,top=.775,bottom=.182,wspace=.17)
    fig.text(.035,.932,'TTF rose by D+1 in only two of thirteen announced cuts',
             fontsize=19,fontweight='bold',color=INK)
    fig.text(.035,.879,'Bars show D−1 close to D+1 close (2 sessions).  D0 is the first close on or after the announced cutoff.',
             color=INK,fontsize=11)
    fig.text(.035,.83,'○   D−1 to D0, 1 session       │   D−1 to D+2, 3 sessions',fontsize=10.5,color=INK)
    for ax,asset,title,ticks in zip(axes,(M1,WS),('TTF next month   ·   %','Winter less summer   ·   €/MWh'),
                                   ([-15,-10,-5,0,5,10],[-5,0,5,10])):
        v=p[(p.asset==asset)&p.window.isin(['D0','D1','D2'])].pivot(index='d0',columns='window',values='change')
        v=v.reindex(keys)
        ax.set_ylim(len(keys)-.5,-.5)
        ax.set_xlim((-16.5,10) if asset==M1 else (-8.3,13.5))
        ax.set_xticks(ticks)
        ax.set_yticks([])
        ax.tick_params(axis='x',labelsize=10,color='none',labelcolor=INK)
        ax.set_title(title,fontsize=12,color=INK,loc='left',pad=8,fontweight='bold')
        ax.grid(axis='x',color='#E6EBF1',lw=.8,zorder=0)
        ax.axvline(0,lw=1.1,color='#95A6B7',zorder=1)
        for edge in ax.spines.values():
            edge.set_visible(False)
        for i,t in enumerate(keys):
            if t.year==2022:
                ax.axhspan(i-.5,i+.5,color='#F2F6FA',zorder=-1,lw=0)
            if asset==M1:
                title=p.loc[p.d0==t,'name'].iloc[0]
                ax.text(-.69,i,t.strftime('%d %b %y'),va='center',transform=ax.get_yaxis_transform(),
                        fontsize=9.6,color=INK)
                ax.text(-.42,i,title,va='center',transform=ax.get_yaxis_transform(),
                        fontsize=9.6,color=INK)
            if pd.isna(v.loc[t,'D1']):
                ax.text(.03,i,'Missing strip',transform=ax.get_yaxis_transform(),va='center',color='#64748B',fontsize=9)
        ax.barh(rows,v.D1,height=.47,color=np.where(v.D1>0,TEAL,ORANGE),zorder=2)
        ax.scatter(v.D0,rows,facecolor='white',edgecolor=INK,lw=1.15,s=40,zorder=4)
        ax.scatter(v.D2,rows,color=INK,s=105,marker='|',lw=1.8,zorder=5)
        r=scores[(scores.asset==asset)&scores.metric.eq('D1')&scores.group.eq('advance')&scores.split.eq('all')].iloc[0]
        ax.text(0,-.136,f"D+1 up   {r.above}/{r.n}    ·    All dates   {r.base_above:,}/{r.base_n:,}",
                transform=ax.transAxes,color=INK,fontsize=10,fontweight='bold')
    fig.text(.035,.045,'Shaded rows fall in 2022. Adjacent cuts overlap. Rolling tenors, 2005–12 Nov 2026. Source and holiday caveats in the event table.',
             fontsize=9.5,color='#435B73')
    fig.savefig(ROOT/'charts'/'t08.png',dpi=165,facecolor='white')
    plt.close(fig)


def display(ledger, paths, scores, near, storage):
    chart(paths,scores)
    out = ['# European gas cutoffs and contract dates','',
           'D0 is the first curve date on or after the event. All reaction columns start at the preceding close. '
           'The 1, 2 and 3 sessions end at D0, D+1 and D+2. Pairs show **TTF next month in % / change in next winter less next summer in €/MWh**. '
           'Fill is the EU18 gas-day percentage on the effective date and its gap in percentage points versus that same date in the prior five years. '
           'A dash means unknown. The 2014-based workbook is in [storage](../data/t08_storage.csv).','',
           '[Notice dates and evidence](../data/t08_events.csv) · [Daily windows and fixed-delivery controls](../data/t08_paths.csv) · '
           '[Matched all-date counts](../data/t08_splits.csv) · [Methods](t08_extra.md)','']
    p=paths[paths.asset.isin([M1,WS])]
    data=p.set_index(['effective','window','asset','leg'])['change'].to_dict()
    def cell(t, key):
        legs=p.loc[(p.effective==t)&(p.window==key),'leg'].drop_duplicates().tolist()
        return ' → '.join(' / '.join(signed(data.get((t,key,x,leg),np.nan)) for x in [M1,WS]) for leg in legs)
    d0=p.drop_duplicates('effective').set_index('effective').d0
    for group,label in [('advance','Prior-day evidence or earlier'),('policy','Secondary policy dates'),
                        ('scheduled','Nord Stream dates with unverified lead time'),
                        ('control','Deferrals, renewals and expiries'),('context','Other reports, outside the advance sample')]:
        out += ['## '+label,'','| Effective | D0 date | Event | D0 | D+1 | D+2 | Fill % / gap pp |',
                '|---|---|---|---:|---:|---:|---:|']
        for r in ledger.loc[ledger.group==group].itertuples():
            t=r.effective
            s=storage.loc[t]
            fill = f'{s.EU18_fill:.1f}' if pd.notna(s.EU18_fill) else '—'
            out.append(f'| {t.date()} | {d0[t].date()} | {r.name} | {cell(t,"D0")} | {cell(t,"D1")} | '
                       f'{cell(t,"D2")} | {fill} / {signed(s.EU18_gap_pp,1)} |')
        out.append('')
    out+=['## Background only, not caused by the event','',
          'Each pair is again M1 % / spread €/MWh. D−20 and D−5 are closes that many curve sessions before D0. '
          'An arrow splits the interval at the last curve close on or before 31 Dec. The first pair ends there. '
          'The second starts there. Each leg is checked separately for gaps. '
          'The last two columns contain 25 and 10 sessions across both legs. '
          '[All start and end dates, individual leg lengths and missing observations](../data/t08_paths.csv).','',
          '| Effective | Event | −20 to −1 (19) | −5 to −1 (4) | −1 to +5 (6) | −20 to +5 (25) | −5 to +5 (10) |',
          '|---|---|---:|---:|---:|---:|---:|']
    for r in ledger.loc[ledger.group!='pending'].itertuples():
        t=r.effective
        out.append(f'| {t.date()} | {r.name} | {cell(t,"pre20")} | {cell(t,"pre5")} | '
                   f'{cell(t,"to5")} | {cell(t,"full20")} | {cell(t,"full5")} |')
    out+=['','## Five closest advance cases to 24 Dec 2026','',
          'Yahoo TTF=F throughout this table. D−1 close to D0, D+1 and D+2, in per cent. '
          '[Distances and separate 12 Nov matches for both archived tenors](../data/t08_nearest.csv).','',
          '| D0 | Event | Matched blocks | D0 | D+1 | D+2 |','|---|---|---:|---:|---:|---:|']
    for r in near.loc[(near.pool=='advance')&(near.asset=='TTF_yahoo_pct')].itertuples():
        out.append(f'| {r.d0.date()} | {r.name} | {r.blocks} | {signed(r.D0)} | {signed(r.D1)} | {signed(r.D2)} |')
    (ROOT/'detail'/'t08_tape.md').write_text('\n'.join(out)+'\n')
