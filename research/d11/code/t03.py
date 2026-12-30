"""D11.3. The first sixth positive close is observable. The eventual run length is not."""
import json

import exchange_calendars as xc
import numpy as np
import pandas as pd
from matplotlib.ticker import PercentFormatter

from common import price, states, record, report_states, fmt, table, chart, finish, NAVY, TEAL
from sources import CODE, WORK, END, OUTPUT, verify

TITLE = 'Six consecutive SPX gains with VIX below 15'
ASSETS = {'SPX':'SPX %', 'VIX':'VIX points'}
HS = [1,5,10]
KEYS = ['+1','+5','+10']
START = pd.Timestamp('1990-01-02')
WINDOW = ('2 Jan 1990–24 Dec 2026. Each state stops one session before the sixth gain. '
          'Outcomes start at that sixth close and end 1 / 5 / 10 common US equity sessions later. '
          'The E-mini screen uses the latest public net at the sixth cash close. '
          '[31 Dec legs](t03_runs.md).')


def export(df, stem):
    df.to_csv(CODE/f't03_{stem}.csv',index=False,date_format='%Y-%m-%d',float_format='%.12g')


def move(a,x,y):
    return 100*(y/x-1) if a=='SPX' else y-x


def mark_grid():
    """Require complete XNYS sessions. Exclude VIX-only holidays from all close counts."""
    cal = xc.get_calendar('XNYS',start='1989-01-01',end='2026-12-31')
    dates = cal.sessions[(cal.sessions>=START) & (cal.sessions<=END)]
    s, v = price('SPX'),price('VIX')
    assert dates.equals(s.loc[START:].index)
    assert dates.difference(v.index).empty
    extras = v.index.difference(dates)
    assert extras.equals(pd.to_datetime(['2026-05-25','2026-09-07','2026-11-26']))
    for a,x in [('SPX',s),('VIX',v)]:
        blank = pd.read_csv(OUTPUT/f'{a}_blank.csv',parse_dates=['date'])
        assert not blank.date.isin(dates).any()
        assert x.reindex(pd.date_range('2026-12-22',END)).notna().all()
    v = v.reindex(dates)
    assert not v.isna().any() and len(dates)==9314
    # CFTC posts at 15:30 ET. No same-day US control is used on early closes.
    early = cal.schedule.close.dt.tz_convert('America/New_York').dt.hour.lt(15)
    cuts = early[early].index
    ss = states('SPX',px=s,local=s.index.isin(cuts))
    vs = states('VIX',px=v,local=dates.isin(cuts))
    vs['dxy5'] = ss.dxy5.reindex(dates)  # DXY may finish after both equities.
    pos = pd.read_csv(OUTPUT/'positions.csv',parse_dates=['released','report'])
    for a,z,c in [('SPX',ss,'13874A'),('VIX',vs,'1170E1')]:
        p = pos.loc[pos.asset.eq(a)].set_index('released')
        assert p.contract.eq(c).all() and p.index.is_monotonic_increasing
        asof = dates-pd.to_timedelta(dates.isin(cuts).astype(int),unit='D')
        expected = p.net.reindex(asof,method='ffill')
        np.testing.assert_allclose(z.loc[dates,'net'],expected,equal_nan=True)
    up = s.diff().gt(0)
    block = (~up).cumsum()
    run = up.groupby(block).cumsum()
    # Use the final positive date only to check the wording of the seasonal cut.
    # It is never used by the signal or selected outcomes.
    last = s.index.to_series().groupby(block).transform('max')
    schedule = cal.sessions[cal.sessions>END]
    assert run.at[END]==2 and schedule[6-int(run.at[END])-1]==pd.Timestamp('2026-12-31')
    d = pd.DataFrame({'event':dates,'SPX':s.reindex(dates),'VIX':v,'run':run.reindex(dates)},index=dates)
    d['signal'] = d.run.eq(6) & d.VIX.lt(15)
    d['last_gain'] = last.where(d.signal & last.lt(END))
    d['dec20'] = (d.index.month==12) & (d.index.day>=20)
    d['early'] = d.index.isin(cuts)
    for field in ('report','released','net'):
        d['emini_'+field] = ss[field].reindex(dates)
    d['position'] = np.select([d.emini_net.isna(),d.emini_net.lt(0)],
                              ['Unknown','Short'],default='Non-short')
    for h in HS:
        d[f'end_{h}'] = d.event.shift(-h)
        d[f'SPX_{h}'] = move('SPX',d.SPX,d.SPX.shift(-h))
        d[f'VIX_{h}'] = move('VIX',d.VIX,d.VIX.shift(-h)).round(8)
    assert d.loc[d.signal,'last_gain'].notna().all()
    assert not (d.signal & d.dec20).any()
    assert not (d.last_gain.dt.month.eq(12) & d.last_gain.dt.day.ge(20)).any()
    return d,{'SPX':ss,'VIX':vs}


def turn_legs(d,base):
    dates=d.index
    final=d.event.groupby(dates.year).transform('max')
    captures=[]
    for h in HS:
        end=base[f'end_{h}']
        eligible=base.loc[end.dt.year.gt(base.event.dt.year)].copy()
        leg=eligible[['event','signal','dec20','position']].copy()
        leg['horizon']=h
        leg['dec31']=final.reindex(leg.index)
        leg['end']=end.reindex(leg.index)
        leg['sessions_to_turn']=dates.get_indexer(leg.dec31)-dates.get_indexer(leg.event)
        leg['sessions_after']=h-leg.sessions_to_turn
        for a in ASSETS:
            begin=d[a].reindex(leg.event).to_numpy()
            dec=d[a].reindex(leg.dec31).to_numpy()
            jan=d[a].reindex(leg.end).to_numpy()
            first=move(a,begin,dec)
            second=move(a,dec,jan)
            leg[a+'_to_turn']=np.where(leg.sessions_to_turn.gt(0),first,np.nan)
            leg[a+'_from_turn']=second
            joined=100*((1+first/100)*(1+second/100)-1) if a=='SPX' else first+second
            np.testing.assert_allclose(joined,eligible[f'{a}_{h}'],atol=1e-8)
        captures.append(leg)
    turns=pd.concat(captures,ignore_index=True)
    assert turns.signal.sum()==1
    assert turns.loc[turns.signal,'event'].item()==pd.Timestamp('1994-12-16')
    assert turns.loc[turns.signal,'sessions_to_turn'].item()==9
    assert turns.dec31.ge(turns.event).all() and turns.end.gt(turns.dec31).all()
    export(turns,'turns')
    return turns


def condition(base,setup):
    for a, name in ASSETS.items():
        panel=setup[a].shift(1).reindex(base.index).copy()
        for col in ['event','SPX','VIX','position','emini_report','emini_released','emini_net']:
            panel[col]=base[col]
        for h,key in zip(HS,KEYS):
            panel[f'end_{h}']=base[f'end_{h}']
            panel[key]=base[f'{a}_{h}']
        assert panel.pre.lt(panel.event).all()
        panel['context']=np.where(panel.position.eq('Short'),'E-mini short','E-mini unavailable')
        for filter_short in [False,True]:
            mask=base.position.eq('Short') if filter_short else base.VIX.lt(15)
            label='E-mini short' if filter_short else 'All low VIX'
            window=f'{WINDOW} {name}. Base · VIX <15'+(' and public E-mini net below zero.' if filter_short else '.')
            record('03',a,panel[base.signal & mask],setup[a].loc[END],KEYS,window,
                   name+' · '+label,base=panel[mask])
    report_states('03',TITLE)


def up(x):
    v=x.dropna()
    return f'{v.gt(0).sum():,}/{len(v):,}' if len(v) else '— (n=0)'


def cell(x):
    v=x.dropna()
    if v.empty:
        return '— (n=0)'
    value=v.median()
    return fmt(value, 3 if 0 < abs(value) < .005 else 2)+' · '+up(v)


def comparison(base):
    short=base.position.eq('Short')
    rows=[]
    for a,name in ASSETS.items():
        for group,mask in [('All',base.VIX.lt(15)),('Sixth gain',base.signal),
                           ('All short',short),('Sixth gain · short',base.signal & short),
                           ('20–31 Dec · all',base.dec20),('20–31 Dec · sixth',base.dec20 & base.signal)]:
            rows.append([f'{name} · {group}']+[cell(base.loc[mask,f'{a}_{h}']) for h in HS])
    return table(['Low-VIX starts','+1','+5','+10'],rows)


def leg_table(turns):
    """Compare each split with the identical number of sessions on both sides."""
    rows=[]
    for (h,n),g in turns.groupby(['horizon','sessions_to_turn']):
        for label,w in [('All low VIX',g),('20–31 Dec',g[g.dec20]),('E-mini short',g[g.position.eq('Short')])]:
            if w.empty:
                continue
            cells=[f'+{h} · {n} / {h-n}',label]
            for a in ASSETS:
                cells.append(cell(w[a+'_to_turn']) if n else 'No first leg')
                cells.append(cell(w[a+'_from_turn']))
            rows.append(cells)
    return table(['End · sessions before / after','Base','SPX to %','SPX from %','VIX to pt','VIX from pt'],rows)


def detail(d,b,t):
    runs=[]
    for _,r in b[b.signal].iterrows():
        def triplet(a):
            return ' / '.join(fmt(r[f'{a}_{h}']) for h in HS)
        net='—' if pd.isna(r.emini_net) else f'{r.emini_net:,.0f}'.replace('-','−')
        day='—' if pd.isna(r.emini_released) else f'{r.emini_released:%Y-%m-%d}'
        runs.append([f'{r.event:%Y-%m-%d}',f'{r.last_gain:%Y-%m-%d}',f'{r.SPX:,.2f}',f'{r.VIX:.2f}',
                     day,net,triplet('SPX'),triplet('VIX')])
    known=b[b.emini_net.notna()]
    old=(known.event-known.emini_report).dt.days.gt(14)
    assert old.sum()==21 and not known.loc[old,'signal'].any()
    late_six=d[d.dec20 & d.run.eq(6)]
    assert late_six.event.tolist()==list(pd.to_datetime(['1991-12-30','2009-12-28']))
    assert late_six.VIX.tolist()==[17.63,19.93]
    cohort=t[(t.horizon==10)&(t.sessions_to_turn==9)]
    actual=cohort[cohort.signal].iloc[0]
    rows=[]
    for a,label in ASSETS.items():
        rows.append([label,fmt(actual[a+'_to_turn']),cell(cohort[a+'_to_turn']),
                     fmt(actual[a+'_from_turn']),cell(cohort[a+'_from_turn'])])
    md=f"""# SPX streaks · first sixth gains with VIX below 15

[Scan](../stands_out.md) · [All low-VIX starts and endpoints](t03_paths.csv) · [Each year-end leg](t03_turns.csv) · [Prior states and five closest runs](t03_states.md) · [Closing marks](market_coverage.csv) · [Data receipts](market_sources.csv)

## Signal and timing

- Use the first close on which SPX has risen for six consecutive cash sessions. A flat or down session resets the count. Test VIX strictly below 15 on day six. A later fall in VIX during a longer run cannot qualify it. The last up day is a retrospective calendar check only. Neither that label nor the length of the completed run affects selection.
- **2 Jan 1990–24 Dec 2026.** An earlier SPX history warms the streak counter. Every one of the 9,314 XNYS closes has both prices. Exclude the three VIX-only dates 25 May, 7 Sep and 26 Nov 2026. All counts use this common clock. [exchange_calendars](https://github.com/gerrymanoim/exchange_calendars) {xc.__version__} identifies scheduled early closes and the four remaining sessions through 31 Dec 2026. Observed outcomes stop at 24 Dec.
- SPX and VIX use their own reported closing marks on the same date. The VIX mark may follow the cash close. These are descriptive paths. SPX is the price return in %, VIX the change in index points. +1, +5 and +10 start at the signal close and end at that many later joint closes. The 24 Dec low-VIX start has no observed forward close. Benchmarks include the signals and can overlap.
- **Positioning.** CFTC TFF futures only, E-mini S&P 500 code 13874A, leveraged-funds longs less shorts. Use the last release public by the SPX close on the signal date. Allow 15:30 ET publications on full sessions, use the prior day’s information on early closes. Before the first public release on 23 Jul 2010 the position is unknown. Retain the last published report during delays. Of the 1,454 covered low-VIX starts, 21 use a report dated more than 14 days earlier and none of these is a signal. No signal with a known position had a nonnegative net. The five non-short low-VIX starts were 4–10 May 2018.
- **Pre-event state.** Each asset’s controls stop at its previous common close. Its own futures series is used for that split, 13874A for SPX and 1170E1 for VIX. The E-mini screen is a separate signal-day flag for both markets. On early closes, the US 2y control stops at the prior day. DXY always stops at the prior day. [C12 definitions](README.md).
- **Calendar.** Two sixth gains fell on 20–31 Dec. VIX closed at 17.63 on 30 Dec 1991 and 19.93 on 28 Dec 2009. Neither qualifies. The three December low-VIX sixth gains were 16 Dec 1994, 9 Dec 2016 and 14 Dec 2023. All three runs ended on those same dates. Seasonal story unknown.

## Median change · rises / n, +1 / +5 / +10 from the starting close

The short base contains every low-VIX date with a public short. The December base contains all low-VIX closes in the specified calendar interval. An empty event row means there was no qualifying run.

{comparison(b)}

## Split at the final close on or before 31 Dec

Only one qualifying path crosses year-end. The +10 from 16 Dec 1994 comprised nine sessions through 30 Dec and one through 3 Jan 1995. The base uses exactly nine and one sessions, respectively, for every crossing low-VIX +10 with those leg lengths.

{table(['Series','16 → 30 Dec','All · first leg','30 Dec → 3 Jan','All · second leg'],rows)}

The next table separates **every** crossing base by horizon and number of joint sessions on either side of the final December mark. Cells show median change · rises / n. Where the start is already that mark the first leg is empty. [Exact start, 31 Dec mark and end for each path](t03_turns.csv).

{leg_table(t)}

## All 42 sixth closes, 1990–2026

The outcome columns are individual changes from the sixth close through **+1 / +5 / +10** joint closes. The E-mini publication column dates the net used. A dash marks unavailable positioning.

{table(['Sixth gain','Final gain','SPX','VIX','TFF public','Net contracts','SPX %','VIX points'],runs)}
"""
    (CODE/'t03_runs.md').write_text(md)


def plot(b):
    fig,ax=chart('SPX finished higher at +10 in 19 of 21 runs with E-mini data',
                 '2 Jan 1990–24 Dec 2026  •  Share higher than the start close after 1, 5 or 10 cash sessions  •  VIX below 15',5.1)
    fig.subplots_adjust(left=.20,right=.73,bottom=.245,top=.73)
    ticks=[5.4,4.4,3.4,2,1,0]
    labels=[]
    for j,(name,g) in enumerate([('All',b),('E-mini short',b[b.position.eq('Short')])]):
        for k,h in enumerate(HS):
            y=ticks[j*3+k]
            labels.append(f'{name}   +{h}')
            marked=g.loc[g.signal,f'SPX_{h}'].dropna()
            base=g[f'SPX_{h}'].dropna()
            pos=100*marked.gt(0).mean()
            ref=100*base.gt(0).mean()
            ax.plot([ref,pos],[y,y],color='#b9cbd2',linewidth=2.5,zorder=2)
            ax.scatter(ref,y,s=55,facecolors='white',edgecolors=NAVY,linewidths=1.6,zorder=3)
            ax.scatter(pos,y,s=57,color=TEAL,zorder=4)
            for loc,c,v in [(1.09,TEAL,marked),(1.33,NAVY,base)]:
                ax.text(loc,y,up(v),va='center',ha='center',transform=ax.get_yaxis_transform(),
                        color=c,fontsize=9.5,weight='bold' if c==TEAL else 'normal')
    for pos,label,c in [(1.09,'Sixth',TEAL),(1.33,'Base',NAVY)]:
        ax.text(pos,6.12,label,transform=ax.get_yaxis_transform(),ha='center',va='bottom',weight='bold',color=c)
    ax.text(0,6.12,'SPX rises / observations',weight='bold',va='bottom')
    ax.set_yticks(ticks,labels)
    ax.set_xlim(0,100)
    ax.set_xticks(np.arange(0,101,20))
    ax.xaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
    ax.set_ylim(-.54,5.91)
    ax.grid(axis='y',visible=False)
    ax.grid(axis='x')
    ax.axhline(2.7,color='#dfe7ea',linewidth=.8)
    finish(fig,'03','Filled dots mark the sixth gain. Open dots use every low-VIX close in the same group. All 21 runs with TFF data had net shorts. '
           'No qualifying run reached six on 20–31 Dec. Sources · Yahoo ^GSPC and ^VIX, CFTC TFF futures only.')


def summary(d,b,setup):
    short=b[b.position.eq('Short')]
    events=b[b.signal]
    assert len(b)==2963 and len(events)==42 and b.dec20.sum()==105
    assert len(short)==1449 and b.emini_net.count()==1454
    assert events.emini_net.count()==21 and short.signal.sum()==21
    assert up(events.SPX_10)=='29/42' and up(b.SPX_10)=='1,831/2,962'
    assert up(short.loc[short.signal,'SPX_10'])=='19/21' and up(short.SPX_10)=='905/1,448'
    assert d.VIX.iat[-1]==14.82 and d.emini_net.iat[-1]==-376183
    assert d.emini_report.iat[-1]==pd.Timestamp('2026-12-21') and d.emini_released.iat[-1]==pd.Timestamp('2026-12-23')
    previous=setup['SPX'].rv.shift(1).reindex(b.index)
    assert setup['SPX'].rv.loc[END]>1
    for mask, counts in [(previous.gt(1),['11/17','636/989']),(previous.le(1),['18/25','1,195/1,973'])]:
        assert [up(b.loc[mask & b.signal,'SPX_10']),up(b.loc[mask,'SPX_10'])]==counts
    note=f"""## 3. SPX · no six-gain run with VIX below 15 on 20–31 December

**24 Dec close.** VIX was 14.82, but SPX had risen twice in a row. Four more gains would first reach six on 31 Dec. VIX must close below 15 that day. No sixth gain qualified on 20–31 Dec (0/105 low-VIX starts vs 42/2,963 overall). None of the 42 runs ended then either. Seasonal story unknown.

**SPX closed higher ten sessions after the sixth gain in 19/21 E-mini short cases vs 905/1,448 short low-VIX starts.** All 21 runs with published TFF data had net shorts, as did 1,449/1,454 covered low-VIX starts. The screen cannot separate positioning from the period. The 21 Dec net was −376,183 contracts, published 23 Dec.

**2 Jan 1990–24 Dec 2026 · median change · rises/n.** From the sixth consecutive up close or any VIX <15 base close through +1, +5 and +10 common sessions. Short means the latest public leveraged-funds net was negative by that cash close. The 21 earlier runs lack position data. The latest start has no forward closes.

{comparison(b)}

**Only one qualifying window crossed year-end.** From 16 to 30 Dec 1994 and then to 3 Jan 1995 (+10), SPX returned +0.10% / −0.03% and VIX moved +0.41 / +1.05 points. [All dates, split bases and clocks](code/t03_runs.md)

**Prior volatility.** With SPX 20-day realised volatility above its one-year median through the previous close, as on 24 Dec, SPX closed higher ten sessions later in 11/17 vs 636/989 low-VIX starts. At or below it, 18/25 vs 1,195/1,973. [Splits and five closest runs](code/t03_states.md)

![SPX rises from the sixth close against all low-VIX starts at +1, +5 and +10](charts/t03.png)
"""
    (WORK/'t03.md').write_text(note)
    item=dict(topic=TITLE,headline='SPX rose from the sixth consecutive up close to +10 in 19/21 low-VIX runs with net-short E-minis, median +0.80%.',
              n=21,base_rate='2 Jan 1990–24 Dec 2026, same +10 window. Among all VIX <15 closes with a public short, 905/1,448 rose, median +0.47%. Across all runs, 29/42 rose vs 1,831/2,962 low-VIX starts.',
              caveat='All 21 runs with public TFF data and 1,449/1,454 covered low-VIX starts had shorts. No 20–31 Dec match in 105 low-VIX starts. On 24 Dec SPX was up only two days in a row.',
              assets=['SPX','VIX','E-mini S&P 500'],as_of=str(END.date()),
              why_rejected='The 19/21 rise count looks specific to shorts, but no covered run had a nonnegative E-mini net. There is no contrasting group.')
    (WORK/'t03.json').write_text(json.dumps(item,ensure_ascii=False,indent=2)+'\n')
    (WORK/'t03.bullet').write_text('**SPX.** From the sixth gain to +10 SPX rose 19/21 times vs 905/1,448 low-VIX short starts. All 21 covered runs had shorts and none qualified on 20–31 Dec.\n')


if __name__=='__main__':
    verify()
    marks,states_at_close=mark_grid()
    low=marks[marks.VIX.lt(15)].copy()
    export(low,'paths')
    legs=turn_legs(marks,low)
    condition(low,states_at_close)
    detail(marks,low,legs)
    plot(low)
    summary(marks,low,states_at_close)
