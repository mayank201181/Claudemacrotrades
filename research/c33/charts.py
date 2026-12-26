"""Static reading charts from the frozen price-free tables. No market requests."""
from pathlib import Path
from datetime import datetime
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import to_rgb
from matplotlib.patches import Rectangle
import pandas as pd
import numpy as np

BASE=Path(__file__).resolve().parent
OUT=BASE/'figures'
PAPER='#fbfaf6'
INK='#112c3c'
DARK='#133b4e'
BODY='#345061'
MUTED='#536977'
GRID='#d1dbdc'
SEA='#00766e'
CLAY='#b94728'
FOG='#91a5af'
SAND='#ebece6'
LABELS=['Oil supply disrupted','Ceasefire or supply return','Hot US core CPI','Weak US payrolls',
        'Hawkish surprise','Dovish surprise','Fiscal pressure','Adverse chip or AI news',
        'US restrictions on China','US–China easing','China credit or stimulus','Asian FX action']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'figure.facecolor':PAPER,
                     'axes.facecolor':PAPER,'text.color':INK,'axes.unicode_minus':True,
                     'savefig.facecolor':PAPER,'savefig.dpi':170})


def label(ax,x,y,text,size=11,color=INK,weight='normal',align='left',**kw):
    return ax.text(x,y,text,ha=align,va='center',fontsize=size,color=color,weight=weight,**kw)


def canvas(idx,tag,title,note,size):
    f=plt.figure(figsize=size)
    a=f.add_axes((0,0,1,1),xlim=(0,100),ylim=(0,100))
    a.axis('off')
    label(a,4,96,'C33     /     SHOCK LIBRARY                                      '+tag,10,SEA,'bold')
    label(a,96,96,'24 DEC 2026      /      '+idx+'   OF   03',10,MUTED,'bold','right')
    a.plot([4,96],[93.8,93.8],color=GRID,lw=1)
    label(a,4,89.9,title,21,INK,'bold')
    label(a,4,85.7,note,12,BODY)
    return f,a


def finish(f,a,name,notes):
    a.plot([4,96],[8.7,8.7],color=GRID,lw=1)
    for i,line in enumerate(notes):
        label(a,4,6.4-2.6*i,line,9.8,MUTED)
    OUT.mkdir(exist_ok=True)
    f.savefig(OUT/(name+'.png'),metadata={'Title':name.replace('_',' '),'Software':'C33 / Matplotlib'})
    plt.close(f)


def advantage():
    r=pd.read_csv(BASE/'retention.csv')
    x=r.loc[r.comparable]
    assert len(x)==36
    m=x.groupby('kind')[['early_lift','later_lift']].median()*100
    summary=x.groupby('kind').positive_again.sum()
    n=int(x.positive_again.sum())
    # Differences between two rates are percentage points, not percent changes.
    title=(f'The median hit-rate advantage fell from {100*x.early_lift.median():.1f} '
           f'to {100*x.later_lift.median():.1f} points')
    f,a=canvas('01','REPLICATION',title,
               f'Of 36 picks made on 2005–18 data, {n} still beat matched days from 2019. Two earned A for direction.',(14,9))
    def axis(v):
        return 28+(v+15)*.525
    for xp,txt,c in [(4,'NEWS TYPE',MUTED),(29,'MEDIAN LIFT OVER MATCHED DAYS',MUTED),
                      (71.4,'TO 2018',MUTED),(80.9,'2019–26',SEA),(91.3,'STILL AHEAD',MUTED)]:
        label(a,xp,79.5,txt,9.3,c,'bold','left' if xp<60 else 'center')
    for tick in [-10,0,10,20,30,40,50,60]:
        v=axis(tick)
        a.plot([v,v],[15.1,74.2],color=FOG if tick==0 else GRID,lw=1.2 if tick==0 else .7)
        label(a,v,76.1,str(tick).replace('-','−'),9,MUTED,align='center')
    for j,(k,row) in enumerate(m.iterrows()):
        y=71.7-4.9*j
        if k in [3,5,7,9,11]:
            a.plot([4,96],[y+2.45]*2,color=GRID,lw=.8)
        early,later=row
        color=SEA if later>=0 else CLAY
        label(a,4,y,LABELS[j],11,INK,'bold' if k==4 else 'normal')
        a.plot([axis(early),axis(later)],[y]*2,lw=2,color=FOG,zorder=2,solid_capstyle='round')
        a.scatter(axis(early),y,s=72,zorder=4,facecolor=PAPER,edgecolor=MUTED,lw=1.6)
        a.scatter(axis(later),y,s=85,zorder=5,facecolor=color,edgecolors=PAPER,lw=1.4)
        label(a,71.4,y,f'{early:+.1f}',11,MUTED,align='center')
        label(a,80.9,y,f'{later:+.1f}'.replace('-','−'),11.5,color,'bold','center')
        label(a,91.3,y,f'{int(summary[k])} / 3',11,INK,'bold' if summary[k]==3 else 'normal','center')
    label(a,4,11.7,'Each row shows the median for three early picks. The final column counts individual picks with positive later lift.',10.5,BODY)
    finish(f,a,'01_replication',[
        'Open circles show 2005–18. Filled circles show 2019–26, with negatives in rust. Lift is the event hit rate less the matched hit rate in percentage points.',
        'Source   C33 retention.csv and rankings.csv. First hour where supported for data and policy, first close elsewhere. Picks can share the same news dates.'])


def shade(z):
    base=np.array(to_rgb(PAPER))
    strong=np.array(to_rgb(SEA if z<0 else CLAY))
    s=.075+.9*min(abs(z)/2,1)**.77
    return tuple(base*(1-s)+strong*s), '#ffffff' if s>.78 else INK


def payrolls():
    x=pd.read_csv(BASE/'moves.csv')
    r=x.loc[x.kind.eq(4)&x.market.eq('USDJPY')&x.date.ge('2019')].copy()
    steps=['h1','close','next','d5','late']
    r=r.dropna(subset=[h+'_matched_z' for h in steps]).sort_values('date')
    n=len(r)
    assert n==21
    f,a=canvas('02','TIMING','The yen gained in the first hour on 17 of 21 weak payroll prints',
               'On the same dates it gained just four times between the first New York close and close +5.',(14,11.4))
    label(a,4,81.3,'USDJPY  /  2019–26',10,MUTED,'bold')
    label(a,31.1,81.3,'Yen stronger  (−)',10,SEA,'bold','center')
    label(a,49,81.3,'Yen weaker  (+)',10,CLAY,'bold','center')
    label(a,96,81.3,'Quoted move in normal days',10,MUTED,align='right')
    px=[28,42.2,56.4,70.6,87.9]
    label(a,4,77.6,'RELEASE  /  UTC',9,MUTED,'bold')
    for xc,txt in zip(px,['FIRST HOUR','FIRST CLOSE','CLOSE +1','CLOSE +5','AFTER CLOSE TO +5']):
        label(a,xc,77.6,txt,9,MUTED,'bold','center')
    span=2.66
    for i,(_,row) in enumerate(r.iterrows()):
        y=74.45-i*span
        day=datetime.fromisoformat(row.date)
        if i and r.iloc[i-1].date[:4]!=row.date[:4]:
            a.plot([4,18.3],[y+span/2]*2,color=GRID,lw=.95)
        label(a,4,y,day.strftime('%d %b %Y'),10.2,BODY)
        for h,u in zip(steps,px):
            z=row[h+'_z']
            bg,fg=shade(z)
            a.add_patch(Rectangle((u-6.98,y-span*.47),13.96,span*.94,edgecolor='none',facecolor=bg))
            label(a,u,y,f'{z:+.2f}'.replace('-','−'),10,fg,'bold' if abs(z)>=2 else 'normal','center')
    a.plot([79.24]*2,[11.0,78.4],color=GRID,lw=1.3)
    for i,key in enumerate(['Yen gained','Matched rate','Median cost (z)']):
        label(a,4,17.2-i*2.75,key,10.5,INK if i==0 else MUTED,'bold' if i==0 else 'normal')
        for h,u in zip(steps,px):
            summary=[f'{int((r[h+"_z"]<0).sum())} / {n}',f'{r[h+"_base_hit"].mean():.0%}',f'{r[h+"_cost_z"].median():.2f}']
            label(a,u,17.2-i*2.75,summary[i],10.8,INK if i==0 else MUTED,'bold' if i==0 else 'normal','center')
    finish(f,a,'02_yen_timing',[
        'First hour starts at release. Daily windows start at the previous close. The final column isolates the subsequent five sessions. Colours saturate at ±2z.',
        'Source   C33 events.csv and moves.csv. First print ≥50k below poll. 3 Apr 2020 lacked a volatility match. A 4 bp round trip is shown separately.'])


def restrictions():
    t=pd.read_csv(BASE/'tests.csv')
    z=t[t.kind.eq(9)&t.test.eq('close')&t.measure.eq('median')].set_index('market')
    hits=t[t.kind.eq(9)&t.test.eq('close')&t.measure.eq('hit')].set_index('market')
    names=[('HSI','Hang Seng'),('HSCEI','HSCEI'),('TOPIX','TOPIX'),('KOSPI','KOSPI'),('TAIEX','TAIEX'),
           ('JCI','Jakarta'),('NDX','Nasdaq 100'),('USDCNH','USD/CNH')]
    assert hits.at['HSI','n']==40 and hits.at['USDCNH','n']==33
    f,a=canvas('03','US RESTRICTIONS ON CHINA','The Hang Seng fell on 30 of 40 dates. The yuan weakened on 16 of 33.',
               'First-close median versus matched days. Positive z means a fall in the equity index or a rise in USD/CNH.',(14.8,8.4))
    def axis(v,off):
        return off+(v+.5)*12
    label(a,4,78.9,'MARKET',10,MUTED,'bold')
    label(a,18.1,78.9,'DATES',10,MUTED,'bold','center')
    label(a,18.1,75.6,'early / later',9,MUTED,align='center')
    for off,txt in [(24,'2005–18'),(51,'2019–26')]:
        label(a,off+10.7,78.9,txt,10,INK,'bold','center')
        for tick in [-.5,0,.5,1.]:
            xp=axis(tick,off)
            a.plot([xp,xp],[21.5,73.3],lw=1.1 if tick==0 else .7,color=FOG if tick==0 else GRID)
            label(a,xp,75.5,f'{tick:+.1f}'.replace('-','−') if tick else '0',9,MUTED,align='center')
    label(a,85.9,78.9,'BOTH PERIODS',10,MUTED,'bold','center')
    for x,s in [(77,'grade'),(85,'cost'),(93,'net z')]:
        label(a,x,75.6,s,9.5,MUTED,align='center')
    for i,(m,txt) in enumerate(names):
        row=z.loc[m]
        y=70.1-6.39*i
        if m in ('KOSPI','NDX','USDCNH'):
            a.plot([4,96],[y+3.2]*2,color=GRID,lw=.8)
        label(a,4,y,txt,11.5,INK,'bold' if m in ('HSI','USDCNH') else 'normal')
        label(a,18.1,y,f'{int(row.early_n)} / {int(row.late_n)}',10.7,MUTED,align='center')
        for off,p in [(24,'early_'),(51,'late_')]:
            event=row[p+'event']
            base=row[p+'control']
            left,right=axis(base,off),axis(event,off)
            a.plot([left,right],[y,y],lw=2.2,color=FOG,zorder=2)
            a.scatter(left,y,s=71,facecolor=PAPER,edgecolor=MUTED,lw=1.6,zorder=3)
            a.scatter(right,y,s=94,facecolor=SEA if event>=0 else CLAY,edgecolor=PAPER,lw=1.15,zorder=4)
            label(a,off+22.4,y,f'{event:+.2f}'.replace('-','−'),10.6,SEA if event>=0 else CLAY,'bold','center')
        label(a,77,y,row.grade,11.5,SEA if row.grade=='A' else MUTED,'bold','center')
        label(a,85,y,f'{row.cost_z:.2f}',11,MUTED,align='center')
        label(a,93,y,f'{row.net_z:+.2f}'.replace('-','−'),11,INK,'bold','center')
    label(a,4,16.4,'Filled dots and values show the event median. Open dots show the matched median. Markets have different closing hours and sample dates.',10.5,BODY)
    label(a,4,12.5,'Grades apply to the median. Net figures deduct the full round-trip allowance from each observation before taking the median.',10.5,BODY)
    finish(f,a,'03_china_restrictions',[
        'Source   C33 tests.csv, kind 9. The eight markets include all three early leaders, the US watchlist comparison, Asian index discoveries and USD/CNH.',
        'Only nine of the 40 cases have minute timestamps. With FX tests omitted, no remaining individual comparison passes the 10% false-discovery cut.'])


if __name__=='__main__':
    advantage()
    payrolls()
    restrictions()
