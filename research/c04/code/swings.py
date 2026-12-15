"""Unpack each already-selected current and prior lead into comparable swings.

The high and low are descriptive, use the first tie, and never enter a rank.
Run as part of run_current.render before explorer.render. No input prices are
published. All outputs use observed dates and relative changes.
"""
from __future__ import annotations
from urllib.parse import urlencode
import gzip

import numpy as np
import pandas as pd

from paths import BASKET, ALIASES, native, day

SYMBOLS={v:k for k,v in ALIASES.items()}


def swing(tape,leg,w,body,rank,view):
    start,stop=((body['start'],body['end']) if rank else (view['current_start'],view['as_of']))
    j=tape.dates.get_loc(pd.Timestamp(stop))
    assert day(tape.dates[j-w])==start
    x=tape.values[j-w:j+1,leg]
    unit=view['unit']
    rate=unit=='bp'
    assert bool(tape.rates[leg])==rate
    opts=dict(asset=view['asset'],window=view['window'],method=view['method'])
    if rank:
        opts['rank']=rank
    sigma=tape.sigma[j,leg]
    y=np.asarray(body['path'][:w+1])
    assert y[-1]==0 and np.allclose(y,(x-x[-1])*tape.multiplier[j,leg],atol=1.e-10)
    d=dict(**opts,sessions=w,role="historic" if rank else "current",start=start,match=stop,unit=unit,
           daily_sigma=sigma,net=native(x[0],x[-1],rate),net_chart=-y[0],calendar_days=(tape.dates[j]-tape.dates[j-w]).days)
    d['rank']=rank
    for label,k in [('high',np.argmax(x)),('low',np.argmin(x))]:
        d[label+'_date']=day(tape.dates[j-w+k])
        d['since_'+label]=w-k
        d['to_'+label]=native(x[0],x[k],rate)
        d['from_'+label]=native(x[k],x[-1],rate)
        d['to_'+label+'_chart']=y[k]-y[0]
        d['from_'+label+'_chart']=-y[k]
        d['to_'+label+'_local_sd']=d['to_'+label]/sigma
        d['from_'+label+'_local_sd']=d['from_'+label]/sigma
    d['figure']='atlas.html#'+urlencode(opts)
    assert np.isclose(d['net_chart'], d['to_high_chart']+d['from_high_chart'])
    return d


def build(records,tapes,out):
    data=[]
    for v in records:
        basket=v['asset'].startswith('BASKET · ')
        name=SYMBOLS.get(v['asset'].split(' · ')[-1],v['asset'].split(' · ')[-1])
        t=tapes['BASKET' if basket else name]
        leg=BASKET.index(name) if basket else 0
        w=v['w']
        for n,item in enumerate([v,*v['matches']]):
            d=swing(t,leg,w,item,n,v)
            data.append(d)
            def pair(label):
                def fmt(v):
                    return float(f"{v:.7g}") if np.isfinite(v) else None
                return [d[label+'_date'], int(d['since_'+label]),
                        fmt(d['to_'+label]),fmt(d['from_'+label]),
                        fmt(d['to_'+label+'_chart']),fmt(d['from_'+label+'_chart'])]
            item['swings']=[pair('high'),pair('low')]
    df=pd.DataFrame(data)
    assert not df.duplicated(['asset','window','method','rank']).any()
    first=['asset','window','method','rank','role','start','match','sessions','unit']
    df=df[first+[k for k in df if k not in first]]
    raw=df.to_csv(index=False,float_format="%.11g",lineterminator="\n").encode()
    (out/"swings.csv.gz").write_bytes(gzip.compress(raw,mtime=0))
    note(df,out)
    return df


def note(df,out):
    w=df.loc[df.window.eq("120")&df.asset.isin(('SPX','BASKET · SPX'))]
    if not ((w.asset=='SPX')&(w.method=='vol')).any():
        (out/'swings.md').write_text('# Swing comparison\n\nNo 120-session SPX comparison is available.\n')
        return
    def value(v,sign='%'):
        return f"{v:+.2f}{sign}".replace('-','−')
    def description(row):
        return (f'{value(row.to_high)} into the high on {row.high_date}, '
                f'then {value(row.from_high)} in {row.since_high} observations')
    now=w[w.asset.eq('SPX')&w.method.eq('vol')].iloc[0]
    L=["# How much of the rise and reversal really matched?","",
       f"**SPX over 120 sessions to {now.match}.** From {now.start} the index moved {description(now)}. "
       f"On the chart that is {value(now.to_high_chart,'σ')} and {value(now.from_high_chart,'σ')}.","",
       "Each comparison below keeps its original rank. Tap a historical date in the [downloaded atlas](atlas.html) "
       "to isolate that line. The table under the chart compares that history with the latest path. "
       "[All windows, assets and basket legs](swings.csv.gz) · [Full follow-through](analogs_now.csv) · [Basket](basket_now.csv)","",
       "The high is the highest close in each lookback, taking the earliest date in a tie. "
       "If it falls on the first or last observation, one leg has zero length. Age counts subsequent observed changes. "
       "A similar endpoint can hide a shock that happened weeks earlier or later.",""]
    for asset,name in [('SPX','SPX alone'),('BASKET · SPX','SPX on six-market dates')]:
        sub=w[w.asset.eq(asset)]
        if sub.empty:
            continue
        L.extend(['## '+name,''])
        for method,label in [('vol','Volatility'),('shape','Shape'),('dtw','Time warp')]:
            group=sub[sub.method.eq(method)]
            if len(group)<2:
                continue
            r=group.iloc[0]
            other=group[group['rank']>0]
            highlighted=other.iloc[0]
            lengths=other.since_high
            moves=other.from_high
            L+=['### '+label,'',
               f'First by distance, [{highlighted.match}]({highlighted.figure}) moved {description(highlighted)}. '
               f'The {len(other)} historical moves from the high span {value(moves.min())} to {value(moves.max())}. '
               f'Their highs were {lengths.min()} to {lengths.max()} observations before the match.','',
               '|Match|High date|Age|To high|From high|To high σ|From high σ|',
               '|---|---|---:|---:|---:|---:|---:|']
            for t in group.itertuples():
                stamp=f'[{t.match}]({t.figure})' if t.rank else '**'+t.match+'**'
                L+=[f'|{stamp}|{t.high_date}|{t.since_high}|{value(t.to_high)}|{value(t.from_high)}|'
                    f'{value(t.to_high_chart,"")}|{value(t.from_high_chart,"")}|']
            L+=['']
    L+=['## Conventions','',
        'Each percentage is measured from the start of its own leg. The two leg returns compound. '
        'The σ columns use the vertical difference on the displayed path, with the **same endpoint denominator** throughout. '
        'They add to the vertical change. No square-root-of-time factor enters these columns. The data file also gives '
        'each native leg divided by the endpoint’s 60-change daily SD in columns ending in local_sd. '
        'For yields, both legs are ordinary bp changes. The low and the recovery from it are supplied symmetrically.','',
        'The six-market selection uses the intersection of available dates. The SPX high, age and starting close can '
        'therefore differ from the standalone SPX series. A lower shape distance can hide a different move size. '
        'The time-warp chart and the table both use the unwarped dates. The extrema here describe the period '
        'up to the match. The forward maximum drawdown and run-up in the outcome tables begin at the match.','']
    (out/'swings.md').write_text('\n'.join(L))
