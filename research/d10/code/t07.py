"""BoJ Summary of Opinions. Run from research/d10 after source and market builds."""
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import (BRICK, GREY, NAVY, TEAL, finish, fmt, price, record,
                    report_states, states, table)
from sources import CODE, END, WORK
from t07_inputs import calendar, quotes, receipts
from t08 import jgbs

TITLE = 'BoJ Summary of Opinions'
FX = 'USDJPY'
ASSETS = {FX:'USDJPY, %', 'JP2Y':'JGB 2y, bp', 'JP10Y':'JGB 10y, bp'}
F = ['60m','D0','+1']
FXWINDOW = ('USDJPY %, last completed minute before 08:50 JST → +60 min, same-date 17:00 NY '
            'and next NY close. 8 Jan 2016 uses 09:00 JST per ForexFactory. '
            'One minute of tolerance on bar ends. Net positive = long JPY.')
BONDWINDOW = ('JGB bp from the prior Japanese MoF reference mark to the same-day and next '
              'MoF marks. No first-hour yield marks.')


def export(d,name):
    d.to_csv(CODE/f't07_{name}.csv',index=False,date_format='%Y-%m-%d',float_format='%.10g')


def reactions(asset, x, j, releases, intraday):
    """Pre-state uses completed closes. FX outcomes use the last pre-release bar."""
    is_fx = asset==FX
    z=states(asset,px=x,y2=j['2Y'],kind='price' if is_fx else 'yield',local=not is_fx)
    days=intraday.index
    previous=x.index.searchsorted(days,side='left')-1
    d=z.iloc[previous].copy()
    d.index=days
    assert (d.pre < days).all() and (days-d.pre).dt.days.max()<=11
    d=d.join(releases[['meeting','hiked','clock_JST','release_utc']])
    d['event']=days
    d['context']=np.where(d.hiked==True,'hike',np.where(d.meeting.notna(),'no hike','ordinary'))
    if is_fx:
        d=d.join(intraday)
        d['60m']=100*(d.hour/d.start-1)
        NY='America/New_York'
        t=pd.to_datetime(d.loc[releases.index,'release_utc'],utc=True)
        last=(d.loc[releases.index,'pre']+pd.Timedelta(hours=17)).dt.tz_localize(NY)
        assert (last<t).all()
    else:
        d['start']=d.level
    for h,key in enumerate(['D0','+1']):
        # Require the actual release-date mark before allowing either endpoint.
        d['end_'+key]=x.index.to_series().shift(-h).reindex(days)
        d['mark_'+key]=x.shift(-h).reindex(days)
        d[key]=(100*(d['mark_'+key]/d.start-1) if is_fx
                else (100*(d['mark_'+key]-d.start)).round(8))
    fields=F if is_fx else F[1:]
    e=d.loc[releases.index]
    assert e[fields].notna().all().all()
    assert len(e)==88 and e.hiked.sum()==6 and (e['end_+1']>e.event).all()
    desc='4 Jan 2016 – 23 Dec 2026 Tokyo trading days. '+(FXWINDOW if is_fx else BONDWINDOW)
    near={}
    for label,group in [('All summaries',e),('After a hike',e[e.hiked.eq(True)]),
                        ('Other summaries',e[e.hiked.eq(False)])]:
        near[label]=record('07',asset,group,z.iloc[-1],fields,desc,ASSETS[asset]+' · '+label,base=d)
    return d,near,z.iloc[-1]


def build():
    cal=calendar()
    assert cal.index[-1]>END
    settled=cal.loc[:END]
    j=jgbs()
    days=j.loc['2016':].index.rename('release_day')
    assert settled.index.isin(days).all()
    intra=quotes(days,settled)
    assert intra.loc[settled.index,['start','hour']].notna().all().all()
    assert (intra.loc[settled.index,'source']=='OANDA 1m').all()
    receipts()
    export(cal.reset_index(),'calendar')
    panels,matches,refs={},{},{}
    for key,x in [(FX,price(FX)),('JP2Y',j['2Y']),('JP10Y',j['10Y'])]:
        panels[key],matches[key],refs[key]=reactions(key,x,j,settled,intra)
    report_states('07',TITLE)
    return panels,matches,refs


def groups(d):
    yield 'All summaries',d[d.meeting.notna()]
    yield 'After hike',d[d.hiked.eq(True)]
    yield 'No hike',d[d.hiked.eq(False)]
    yield 'Ordinary',d[d.meeting.isna()]
    yield 'All dates',d


def details(panels):
    rows=[]
    for a,d in panels.items():
        for label,g in groups(d):
            row=[('**'+ASSETS[a]+'** · ' if label=='All summaries' else '↳ ')+label]
            for key in F:
                if key not in g:
                    row.append('— (n=0)')
                    continue
                v=g[key].dropna()
                row.append(f"{fmt(v.median(),3 if a==FX else 2)} · {fmt(v.abs().median(),3 if a==FX else 2,False)} · {(v>0).sum():,}/{len(v):,}")
            rows.append(row)
    return table(['Market and sample', 'First hour','D0 close','Next close'],rows)


def chart(d):
    """Compare like-for-like absolute FX moves and show the complete base by horizon."""
    fig,ax=plt.subplots(figsize=(10.4,5.05))
    fig.subplots_adjust(left=.18,right=.955,top=.705,bottom=.198)
    fig.text(.033,.927,'BoJ Summary after hikes  ·  USDJPY moved twice as far in the first hour',
             fontsize=14,weight='bold')
    fig.text(.033,.854,'Median absolute change from immediately before the Summary  ·  08:50 Tokyo to each endpoint  ·  4 Jan 2016 – 23 Dec 2026',
             fontsize=9.3,color=GREY)
    labels=['After hike','No hike','All dates']
    colours=[TEAL,'#90aabe',NAVY]
    y=np.arange(3)[::-1]
    for i,(label,colour) in enumerate(zip(labels,colours)):
        series=dict(groups(d))[label]
        vals=series[F].abs().median().values
        pos=y+(.22*(1-i))
        slots=series[F].count().values
        leg=['After a hike (6)','Other summaries (82)','All dates (2,662 / 2,662 / 2,661)'][i]
        ax.barh(pos,vals,.184,color=colour,label=leg)
        for j,(p,v,n) in enumerate(zip(pos,vals,slots)):
            assert n==([6,82,2662][i]-(i==2 and j==2))
            ax.text(v+.009,p,f'{v:.3f}%',va='center',size=9,color=NAVY,
                    weight='bold' if i==0 else 'normal')
    ax.set_yticks(y,['+60 minutes','17:00 NY\nSame date','17:00 NY\nNext close'])
    ax.set_xlim(0,.57)
    ax.set_xticks(np.arange(6)/10,[f'{i/10:.1f}%' for i in range(6)])
    ax.grid(axis='x')
    ax.legend(loc='lower left',bbox_to_anchor=(-.19,.99),ncol=3,handlelength=1.15,fontsize=9.5)
    finish(fig,'07','All six post-hike releases fall in 2024–26. Three coincided with other Japanese data. '
           'ForexFactory shows 09:00 Tokyo for 8 Jan 2016. Ordinary days use the same 08:50 clock. '
           'OANDA minutes, Yahoo and the MoF session calendar.')


def summarize(panels,matches,refs):
    d=panels[FX]
    hike=d[d.hiked.eq(True)]
    assert d['60m'].isna().sum()==19 and d['D0'].isna().sum()==19
    names=['All summaries','After hike','No hike','Ordinary','All dates']
    assert list(dict(groups(d)))==names
    def absolute(frame,col):
        return f'{frame[col].abs().median():.3f}%'
    def rises(frame):
        return f"{(frame['60m']>0).sum():,}/{frame['60m'].count():,}"
    def before(positive):
        side=d[d.w.gt(0) if positive else d.w.lt(0)]
        return rises(side[side.meeting.notna()])+' vs '+rises(side)
    near=matches[FX]['After a hike']
    close=near.iloc[0]
    assert refs[FX].w<0 and refs[FX].net<0
    hh,bb=absolute(hike,'60m'),absolute(d,'60m')
    hd,bd=absolute(hike,'D0'),absolute(d,'D0')
    hn,bn=absolute(hike,'+1'),absolute(d,'+1')
    count=d['60m'].count()
    co=refs[FX]
    text=f"""## 7. BoJ Summary of Opinions · Mon 28 Dec, 07:50 SGT

**After a hike, USDJPY’s median absolute move in the first hour was {hh} (n=6) vs {bb} on all {count:,} starts.** By the New York close the figures were {hd} vs {bd}. All six came in 2024–26 and three shared the minute with Japanese data, including Tankan on 1 Oct 2026. The 18 Dec meeting raised rates 25 bp.

4 Jan 2016 – 23 Dec 2026, Tokyo sessions. **Median move · median absolute move · up/n**. USDJPY runs from just before 08:50 Tokyo to +60 minutes, 17:00 New York on that date and the next NY close. The 8 Jan 2016 calendar shows 09:00 Tokyo. JGBs run from the prior MoF mark to D0 and the next MoF close. Ordinary excludes the 88 releases. All dates include them.

{details(panels)}

**Before the release.** USDJPY fell {abs(co.w):.2f}% over five sessions to 23 Dec. After prior declines it rose in the first hour on {before(False)} matched starts. After gains the counts were {before(True)}. The closest post-hike setup to the provisional 23 Dec state, {close.event:%-d %b %Y}, saw {fmt(close['60m'],3)}% in the hour and {fmt(close['D0'],3)}% by the NY close. [All splits and five nearest](code/t07_states.md)

[Meeting and release dates](code/t07_calendar.csv) · [Sources](code/t07_sources.csv) · [MoF marks](code/t08_sources.csv). ForexFactory and the XAUUSD calendar cover 88 releases. The [22 May 2020 special meeting](https://raw.githubusercontent.com/gtfintechlab/WorldCentralBanks/70a90d3c004a8fdb6d74df9e88455a42c0654022/raw_data/bank_of_japan/2020/bank_of_japan_22-05-2020.txt) explicitly had no Summary. OANDA minute closes cover every release. The 8 Feb 2017 starting mark is one minute early. Yahoo five-minute bars cover 14–23 Dec 2026. Missing FX marks exclude 19 ordinary dates. **Sources wanted** — dated first-hour JGB futures or cash yields. MoF provides daily observations only.

![USDJPY median absolute moves from the pre-Summary mark to each endpoint](charts/t07.png)"""
    digest=dict(topic=TITLE,headline=f'Following six rate hikes, the median absolute USDJPY move from just before 08:50 Tokyo to +60 minutes was {hh}, to the same date’s 17:00 NY close {hd} and to the next NY close {hn}.',
                n=len(hike),base_rate=f'All Tokyo starts from 4 Jan 2016 to 23 Dec 2026 at those horizons gave {bb}, {bd} and {bn} (n={count:,}, {count:,}, {d["+1"].count():,}).',
                caveat='All six observations came in 2024–26. Three shared the release minute with other Japanese data. First-hour JGB prices unavailable.',
                assets=[FX,'JGB 2y','JGB 10y'],as_of=str(END.date()),
                why_rejected=f'The first-hour excess over all starts nearly disappeared by the NY close. At the next NY close the median absolute move was {hn} after hikes (6) vs {bn} across {d["+1"].count():,} starts.')
    bullet=f'- **BoJ, 28 Dec** · After hikes the median absolute USDJPY move from pre-08:50 Tokyo to +60 minutes was {hh} (6) vs {bb} ({count:,}), to 17:00 NY {hd} vs {bd}. Three of six had simultaneous data.'
    for ext,body in [('md',text),('json',json.dumps(digest,ensure_ascii=False,indent=2)),('bullet',bullet)]:
        (WORK/f't07.{ext}').write_text(body+'\n')


if __name__=='__main__':
    panels,matches,refs=build()
    chart(panels[FX])
    summarize(panels,matches,refs)
