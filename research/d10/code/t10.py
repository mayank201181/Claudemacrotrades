"""Mexico biweekly CPI. Keep first-half period changes and the latest YoY poll separate."""
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import (BRICK, GREY, NAVY, TEAL, fmt, price,
                    record, report_states, states, table)
from sources import CODE, END, WORK
from t10_inputs import calendar, quotes, rates, receipts

TITLE='Mexico · first-half CPI beats after a Banxico hold'
FX='USDMXN'
RATE='TIIE28'
H=['60m','D0','+1','+2']
CLOCK=('USDMXN %, last completed minute before 08:00 Mexico City through Jun 2019 or 06:00 thereafter '
       'to +60 min, 17:00 NY that day, then the next two NY closes.')
FIX=('TIIE 28d, bp from preceding Banxico daily fixing to the release-date fixing and next two fixings. '
     'No hourly mark.')
NET=('Position is leveraged funds net MXN futures, positive when long MXN, public by prior 17:00 NY. '
     'The 2y control is US Treasury.')


def reactions(asset,x,c,position=None):
    spot=asset==FX
    z=states(asset,px=x,kind='price' if spot else 'yield',local=not spot)
    dates=c.index[c.index>x.index[0]]
    assert dates.isin(x.index).all()
    d=z.shift().loc[dates].join(c.loc[dates])
    d['event']=dates
    d['context']=np.where(d.net>0,'long MXN','not long MXN')
    if spot:
        d['60m']=100*(d.hour/d.start-1)
        cutoff=(d.pre+pd.Timedelta(hours=17)).dt.tz_localize('America/New_York')
        assert (cutoff<d.release_utc).all()
    else:
        d=d.drop(columns=['start','hour','start_bar_utc','hour_bar_utc','fx_source','start_lag_min','hour_lag_min'])
        d['start']=d.level
        # The requested MXN split applies to both instruments. Match the same CFTC snapshot.
        pos=position.loc[dates,['net','report','released','pctile','change','context']]
        assert (pos.released<=d.pre).all()
        d[pos.columns]=pos
    for h,k in enumerate(H[1:]):
        d['end_'+k]=x.index.to_series().shift(-h).loc[dates]
        d['mark_'+k]=x.shift(-h).loc[dates]
        d[k]=100*(d['mark_'+k]/d.start-1) if spot else (100*(d['mark_'+k]-d.start)).round(8)
    assert d.pre.lt(d.event).all() and d.net.notna().all() and d.net.ne(0).all() and d.released.le(d.pre).all()
    assert (d.event-d.pre).dt.days.max()<=5
    assert d.index[-1]==END and pd.isna(d.loc[END,'+1'])
    return d


def build():
    target,tiie=rates()
    c=quotes(calendar(target))
    fx=reactions(FX,price(FX),c)
    t=reactions(RATE,tiie,c,fx)
    receipts()
    c.to_csv(CODE/'t10_calendar.csv',float_format='%.14g')
    p={FX:fx,RATE:t}
    matches={}
    for asset,f in p.items():
        fields=H if asset==FX else H[1:]
        base=f[f.eligible]
        assert base[fields].notna().all().all()
        desc=(f'{base.index[0]:%d %b %Y} – {base.index[-1]:%d %b %Y}. A positive period surprise '
              'after an unchanged last decision. The comparison includes every scored first-half print. '
              +(CLOCK if asset==FX else FIX)+' '+NET)
        matches[asset]=record('10',asset,base[base.beat_on_hold],f.loc[END],fields,desc,
                              asset+' · beat on hold',base=base)
    report_states('10',TITLE)
    full=fx.reset_index(drop=True)
    for col in ['start','D0','+1','+2','end_D0','end_+1','end_+2','mark_D0','mark_+1','mark_+2']:
        full['TIIE28_'+col]=full.event.map(t[col])
    full.to_csv(CODE/'t10_releases.csv',index=False,float_format='%.13g')
    return p,matches


def groups(panel):
    f=panel[panel.eligible]
    event=f.beat_on_hold
    yield 'Beat on hold', f[event]
    yield '↳ Net long MXN', f[event & (f.net>0)]
    yield '↳ Net short MXN', f[event & (f.net<=0)]
    yield 'Other holds',f[f.hold & ~event]
    yield 'All holds',f[f.hold]
    yield 'Ordinary',f[~event]
    yield 'All prints',f


def summary(p):
    rows=[]
    for asset,f in p.items():
        for label,g in groups(f):
            row=[('**'+('USDMXN %' if asset==FX else 'TIIE 28d bp')+'** · ' if label=='Beat on hold' else '')+label]
            for k in H:
                if k not in f or not len(g):
                    row.append('— (n=0)')
                    continue
                v=g[k].dropna()
                n=3
                row.append(f"{fmt(v.median(),n)} · {fmt(v.abs().median(),n,False)} · {(v<0).sum()}/{len(v)}")
            rows.append(row)
    return table(['Market · group','First hour','D0','+1','+2'],rows)


def chart(panel):
    """All bars use the same pre-release anchor and fully observed release dates."""
    fig,ax=plt.subplots(figsize=(10.5,4.8))
    fig.subplots_adjust(left=.085,right=.975,top=.72,bottom=.217)
    fig.text(.024,.923,'USDMXN fell by the close after a quiet first hour',fontsize=14,weight='bold')
    fig.text(.024,.853,'Median USDMXN change from just before Mexican CPI   ·   24 Sep 2015 – 24 Jun 2026',
             fontsize=10,color=GREY)
    fig.text(.024,.797,'08:00 Mexico City through Jun 2019, then 06:00   ·   +60 minutes, same-day 17:00 NY and next two NY closes',
             fontsize=9.4,color=GREY)
    x=np.arange(4)
    groups_by_name=dict(groups(panel))
    for j,(label,color) in enumerate([('Beat on hold',TEAL),('Ordinary',BRICK),('All prints',NAVY)]):
        f=groups_by_name[label]
        y=f[H].median().to_numpy()
        tx=x+.263*(j-1)
        ax.bar(tx,y,width=.235,color=color,label=f'{label} (n={len(f)})')
        for a,b in zip(tx,y):
            ax.text(a,b+(.01 if b>=0 else -.01),fmt(b,3),ha='center',va='bottom' if b>=0 else 'top',
                    color=color,weight='bold',fontsize=8.5)
    ax.set_xticks(x,['First hour','D0 close','+1 close','+2 closes'])
    ticks=[-.30,-.20,-.10,0]
    ax.set_yticks(ticks,[fmt(n,2)+'%' for n in ticks])
    ax.set_ylim(-.37,.098)
    ax.axhline(0,lw=.8,color=GREY)
    ax.grid(axis='y')
    fig.legend(loc='lower center',bbox_to_anchor=(.5,.07),ncol=3,fontsize=9.5)
    fig.text(.024,.042,'Investing.com calendar and OANDA   ·   Positive first-half period surprise after an unchanged policy decision. Ordinary excludes these 22 dates.',
             color=GREY,fontsize=8.3)
    fig.savefig(CODE.parent/'charts/t10.png',dpi=160,bbox_inches='tight',
                pad_inches=.15,facecolor='white',metadata={'Software':'D10'})
    plt.close(fig)


def write(p,matches):
    f=p[FX]
    a=f[f.eligible]
    e=a[a.beat_on_hold]
    l=e[e.net>0]
    k=a[a.net>0]
    b=p[RATE]
    r=b[b.eligible & b.beat_on_hold]
    assert (len(e),len(a),len(l),len(k),len(r))==(22,129,19,96,6)
    assert (r.net>0).all()
    assert [int((e[col]<0).sum()) for col in H]==[10,14,14,15]
    assert [int((a[col]<0).sum()) for col in H]==[59,66,73,68]
    assert (l['+1']<0).sum()==13 and (k['+1']<0).sum()==57
    assert f.loc[END,'net']==13509 and f.loc[END,'pre']==pd.Timestamp('2026-12-22')
    assert f.loc[END,'released']==pd.Timestamp('2026-12-18')
    assert f.loc[END,'report']==pd.Timestamp('2026-12-16')
    assert f.loc[END,'surprise_pp']==.64 and b.loc[END,'D0']==3.01
    assert (e.w>0).sum()==13 and (e.w<0).sum()==9
    assert len(matches[FX])==len(matches[RATE])==5
    assert f[['start_lag_min','hour_lag_min']].eq(0).all().all()
    c=f.loc[END]
    current=(f"**23 Dec.** Inflation in the first half of December ran at {c.actual:.2f}% YoY vs a {c.survey:.2f}% Reuters poll via Wallstreetcn "
             f"({fmt(c.surprise_pp)} pp) after Banxico held at {c.rate:.2f}% on 17 Dec. From just before 06:00 Mexico City, "
             f"USDMXN moved {fmt(c['60m'],3)}% in the hour and {fmt(c.D0,3)}% by 17:00 NY. "
             f"The 28-day TIIE fixing rose {b.loc[END,'D0']:.2f} bp from 22 Dec. +1 and +2 are pending.")
    clock=('**Median · median absolute move · down/n.** '+CLOCK+' '+FIX+
           ' Scored prints run from 24 Sep 2015 for FX and 24 Jan 2024 for TIIE through 24 Jun 2026. '
           'Ordinary excludes beats on hold. Other holds are releases in that policy state at or below consensus.')
    split=(f"**Prior close.** Leveraged funds were net long {int(c.net):,} MXN contracts as of 16 Dec, published 18 Dec. "
           f"From just before CPI to +1 NY close, USDMXN fell 13/19 times on beats after a hold with funds long vs 57/96 across all long observations. "
           f"USDMXN gained {c.w:.2f}% over five sessions to 22 Dec. The D0 median after prior rises was "
           f"{fmt(e.loc[e.w>0,'D0'].median(),3)}% (13) vs {fmt(e.loc[e.w<0,'D0'].median(),3)}% after falls (9) and "
           f"{fmt(a.D0.median(),3)}% across all 129 prints. [All pre-event splits and five nearest](code/t10_states.md)")
    source=('**Survey basis.** [Investing.com calendar](code/t10_calendar.csv) first-half changes use actual less consensus '
            'divided by the SD of the prior three years’ errors (minimum 12). June 2019 lacks a forecast. '
            'A hold compares successive policy decisions known before CPI. The 2 Aug 2018 decision repeated June’s 7.75% despite '
            'a stale previous field. No YoY history to standardise 23 Dec, so we exclude it from the table. '
            '[Release ledger](code/t10_releases.csv) · [Dated sources and hashes](code/t10_sources.csv)')
    gaps=('**Sources wanted** — July–December 2026 period surveys, historical first-half YoY polls, intraday or longer TIIE history '
          'and direct BIS policy verification (HTTP 503). Historical surveys are retrospective. SIE SF43783 is a daily fixing.')
    intro=('**From just before CPI, USDMXN fell in the first hour on 10/22 beats after a hold vs 59/129 releases. At +2 NY closes '
           'the counts were 15/22 vs 68/129.** Funds were net short MXN in just three cases. On 24 Jun 2021 Banxico hiked 25 bp later that day.')
    body=[f'## 10. {TITLE}',intro,current,clock,summary(p),split,
          '![USDMXN changes after above-consensus first-half CPI during a Banxico hold](charts/t10.png)',
          source,gaps]
    digest=dict(topic=TITLE,
            headline='USDMXN fell in 10/22 cases from just before a first-half CPI beat on hold to +60 minutes, in 14/22 by 17:00 NY that day and 15/22 by the second subsequent NY close.',
            n=22,
            base_rate='59/129, 66/129 and 68/129 on all scored releases, 24 Sep 2015–24 Jun 2026. Release at 08:00 Mexico City through June 2019 and 06:00 thereafter.',
            caveat='Funds were net long MXN in 19/22 cases. Historical surprises use period changes. The 23 Dec Reuters poll is YoY and lacks a comparable surprise history. Banxico hiked after CPI on 24 Jun 2021.',
            assets=['USDMXN','TIIE 28d'],as_of='2026-12-23',
            why_rejected='The stronger peso by the second subsequent NY close was absent in the first hour. USDMXN fell in 10/22 first hours vs 59/129 overall.')
    bullet=('**Mexico, pre-CPI → +60 min / second subsequent NY close.** USDMXN fell in 10/22 then 15/22 beats after a hold '
            'vs 59/129 then 68/129 releases. Only three net-short MXN observations. December’s YoY poll differs from the historical period surveys.')
    (WORK/'t10.md').write_text('\n\n'.join(body)+'\n')
    (WORK/'t10.bullet').write_text(bullet+'\n')
    (WORK/'t10.json').write_text(json.dumps(digest,indent=2,ensure_ascii=False,allow_nan=False)+'\n')


if __name__=='__main__':
    panels,matches=build()
    chart(panels[FX])
    write(panels,matches)
