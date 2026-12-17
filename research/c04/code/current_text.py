"""Commentary on paths, computed only from the descriptive atlas."""
from pathlib import Path
import numpy as np
import pandas as pd
from paths import CORE, MAIN, BASKET, NAMES, HORIZONS, alias, day, native
from figures import fmt


def amount(v,u):
    return fmt(v,u)+(' bp' if u=='bp' else '%')


def trajectory(tape,w,leg=0):
    q=tape.values[-w-1:,leg]
    rate=tape.rates[leg]
    u='bp' if rate else '%'
    hi,lo=np.argmax(q),np.argmin(q)
    def change(i,j):
        return float(native(q[i],q[j],rate))
    # The extreme further from the line between endpoints picks the main
    # swing without relying on what happened in the historical episodes.
    ix=max([hi,lo],key=lambda i:abs(q[i]-(q[0]+(q[-1]-q[0])*i/w)))
    if ix==0 or ix==w:
        return f'{amount(change(0,-1),u)} over {w} sessions'
    d=day(tape.dates[-w-1+ix])
    return (f'{amount(change(0,ix),u)} to the {d} '+('high' if ix==hi else 'low')+
            f', then {amount(change(ix,-1),u)}')


def split(values):
    values=np.asarray(values)
    flat=(values==0).sum()
    return f'{(values>0).sum()} up, {(values<0).sum()} down'+(f', {flat} flat' if flat else '')


def medrange(df,h,u):
    col=df[f'next_{h}']
    return f'{amount(col.median(),u)} ({amount(col.min(),u)} to {amount(col.max(),u)})'


def divergence_sentence(all_rows,primary,u):
    """Report the observed sensitivity to a change of lens."""
    base=primary.next_20.median()
    x=all_rows[all_rows.window.eq('120')].groupby('method',sort=False).next_20.median()
    hv=all_rows[all_rows.method.eq('vol') & ~all_rows.window.eq('120')].groupby(
        'window',sort=False).next_20.median()
    alt={**{'shape':'shape','dtw':'time warping'}}
    views=[(alt[k],v) for k,v in x.items() if k in alt]+[
        ('the last turn' if k=='turn' else k+' sessions',v) for k,v in hv.items()]
    opposite=[(k,v) for k,v in views if np.sign(v)!=np.sign(base)]
    if opposite:
        name,v=opposite[0]
        return f'The 20-session median changes to {amount(v,u)} using {name}.'
    if views:
        key,v=max(views,key=lambda e:abs(e[1]-base))
        a=primary.next_20
        if a.min()<0<a.max():
            return f'The medians agree on direction, but the five paths span {amount(a.min(),u)} to {amount(a.max(),u)}.'
        return f'The medians agree on direction. Using {key} gives {amount(v,u)}.'
    return ''


def render(target,output,tapes,dfs,cov,cutoff):
    one,all6=dfs['analogs'],dfs['basket']
    coverage=cov.set_index('asset')
    def main(f):
        return f[f.method.eq('vol') & f.window.eq('120')]
    uni=main(one)
    bag=main(all6)
    spx=uni[uni.asset=='SPX']
    vs=bag[bag.asset=='SPX']
    first=spx.iloc[0]
    lines=['# Historical path atlas','',
        f'**SPX · {trajectory(tapes["SPX"],120)}.** The closest single-market path ended {first.end}. '
        f'After 20 sessions the five comparisons split {split(spx.next_20)} with a median of {amount(spx.next_20.median(),"%")}. '
        f'Standardizing away the size of the swings changes the median to {amount(one.loc[(one.asset=="SPX")&(one.window=="120")&(one.method=="shape"),"next_20"].median(),"%")}. '
        f'The six-market search starts with {vs.end.iloc[0]} and its five SPX moves split {split(vs.next_20)}, median {amount(vs.next_20.median(),"%")}.','',
        f'Cutoff {cutoff:%d %B %Y, %H:%M UTC}. Each chart uses the last close shown and **120 sessions** unless unavailable. '
        'The coloured paths continue for 60 sessions. The black path stops at the match date. All moves are close to close. '
        'A positive rate move means higher yields or a steeper 2s10s curve.','',
        '[Download the offline atlas](atlas.html) · [Rise, reversal and time from the high](swings.md) · '
        '[SPX by end year](spx_years.md) · '
        '[All matches](analogs_now.csv) · [Counts and ranges](analogs_spread.csv) · '
        '[Six-market basket](basket_now.md) · [Overnight divergence](divergence_now.md) · [Data starts](coverage.csv) · [Method](method.md)','',
        'The offline file opens in a browser after download. Select the 20, 60, 120, 250 or last-turn window and switch between volatility-scaled distance, '
        'shape and dynamic time warping. A shape correlation and Euclidean distance between standardized shapes give the same ranking. '
        'Adjacent windows and related markets often repeat an episode. The counts are descriptions of selected histories, not probabilities.','',
        '![S&P 500 historical paths](charts/SPX.png)','',
        '## At a glance','',
        'The 120-session volatility-adjusted matches are ordered by distance. The last two columns show actual outcomes after 20 sessions.','',
        '|Chart|History from|Last close|Closest end|Higher|Median and range|',
        '|---|---|---|---|---:|---:|']
    for a in MAIN:
        k=alias(a)
        r=coverage.loc[k]
        fs=uni[uni.asset.eq(k)]
        clock=r['last']+(f' · {int(r.stale_days)}d stale' if r.stale_days else '')
        left=f'|[{k}](charts/{k}.png)|{r["first"]}|{clock}|'
        lines.append(left+(
            f'{fs.end.iloc[0]}|{(fs.next_20>0).sum()}/{len(fs)}|{medrange(fs,20,fs.unit.iloc[0])}|' if len(fs)
            else 'insufficient|—|—|'))
    for g,assets in CORE.items():
        lines.extend(['',f'## {g}',''])
        for a in assets:
            k=alias(a)
            fs=uni[uni.asset.eq(k)]
            r=coverage.loc[k]
            prefix=f'**[{k}](charts/{k}.png)**'
            if r.stale_days:
                prefix+=f' · {r["last"]}, {int(r.stale_days)} days stale'
            if fs.empty:
                lines.extend([f'{prefix} · {int(r.n):,} completed observations. The latest uninterrupted stretch has {int(r.last_clean_run)} closes. '
                    'There is no complete, disjoint historical comparison. The chart shows the shorter available path alone.',''])
                continue
            u=fs.unit.iloc[0]
            best=fs.iloc[0]
            alt=divergence_sentence(one[one.asset.eq(k)],fs,u)
            figures=f'Median moves at 5, 20 and 60 sessions were {amount(fs.next_5.median(),u)}, {amount(fs.next_20.median(),u)} and {amount(fs.next_60.median(),u)}.'
            lines.extend([f'{prefix} · {trajectory(tapes[a],120)}. Closest to {best.start} through {best.end} (ρ {best.correlation:.2f}). '
                          f'{figures} {alt}',''])
    support=pd.read_csv(output/'search_coverage.csv')
    holes=[f"{asset} ({', '.join(x.window.astype(str))})" for asset,x in
           support[(support.method=='vol')&(support.retained<5)].groupby('asset',sort=False)]
    lines.extend(['## Limits','',
        'Sparse histories have no imputed dates. Gaps can suppress a long window even when shorter ones are usable. '
        'See [window-level coverage](search_coverage.csv). '+('Windows with fewer than five distinct volatility-adjusted matches include '
        +', '.join(holes)+'.' if holes else 'Each volatility-adjusted search found five matches.'),'',
        'US recession dates are retrospective. Proxies before official target history are identified. '
        'A nearby [landmark](../landmarks.csv) supplies context and does not imply a causal explanation. '
        'Early SPX and dollar observations include predecessor or reconstructed history. Brent, gold and copper use front-contract histories with vendor roll gaps. '
        'WTI is chained at contract changes. Source choices and freshness are recorded in [coverage](coverage.csv).',''])
    (output/'analogs_now.md').write_text('\n'.join(lines))
    basket_note(output,tapes['BASKET'],bag,all6)


def basket_note(output,tape,bag,all6):
    one=bag[bag.asset.eq('SPX')]
    l=['# Six markets, one set of dates','',
        f'**The closest 120-session basket ended {one.end.iloc[0]}.** SPX over the next 20 common sessions split {split(one.next_20)}, with '
        f'a median of {medrange(one,20,"%")}. The joint match can contain a poor fit on one leg.','',
        f'Current path {day(tape.dates[-121])} to {day(tape.dates[-1])}. Common daily history starts {day(tape.dates[0])}. '
        'SPX, DXY, US10Y, Brent, gold and VIX have equal weight in daily volatility units. '
        'All six must have a print on the same date. Different market closing times remain. The history uses no filled dates.','',
        '![Six matched paths](charts/BASKET.png)','',
        '## What followed the 120-session matches','',
        'Each cell is the next 20 common sessions in percent except US10Y in basis points. The shape column is the mean correlation across legs.','',
        '|End|Shape|SPX|DXY|US10Y|Brent|Gold|VIX|','|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in one.itertuples():
        q=bag[bag['rank']==r.rank].set_index('asset')
        l.append('|'+r.end+f'|{r.correlation:.2f}|'+'|'.join(fmt(q.at[alias(a),'next_20'],q.at[alias(a),'unit']) for a in BASKET)+'|')
    l.extend(['','|Leg|5 median|10 median|20 higher|20 median and range|60 median|',
        '|---|---:|---:|---:|---:|---:|'])
    for a in BASKET:
        q=bag[bag.asset==alias(a)]
        u=q.unit.iloc[0]
        l.append(f'|{alias(a)}|{amount(q.next_5.median(),u)}|{amount(q.next_10.median(),u)}|'
                 f'{(q.next_20>0).sum()}/{len(q)}|{medrange(q,20,u)}|{amount(q.next_60.median(),u)}|')
    l.extend(['','## Where the resemblance breaks','',
        'The distance contributions below measure the share of total squared volatility-adjusted deviation. The weakest leg contributes most.','',
        '|End|Weakest leg|Share|Strongest leg|Backdrop|','|---|---|---:|---|---|'])
    now=np.column_stack([tape.normalized(tape.t,120,leg=j) for j in range(6)])
    for r in one.itertuples():
        i=tape.dates.get_loc(pd.Timestamp(r.end))
        xx=np.column_stack([tape.normalized(i,120,leg=j) for j in range(6)])
        dif=((xx-now)**2).sum(axis=0)
        l.append(f'|{r.end}|{alias(BASKET[np.argmax(dif)])}|{dif.max()/dif.sum():.0%}|{alias(BASKET[np.argmin(dif)])}|'
                 +r.backdrop.replace(' | ',' · ')+'|')
    l.extend(['','## Window sensitivity','',
        '|Sessions|Volatility match|Shape match|Time warp|SPX 20-session medians in the same order|',
        '|---|---|---|---|---:|'])
    for lab,q in all6[all6.asset=='SPX'].groupby('window',sort=False):
        top=q[q['rank']==1]
        desc=lab if lab!='turn' else f"Turn ({q.sessions.iloc[0]})"
        l.append('|'+desc+'|'+'|'.join(top.end)+'|'+' / '.join(amount(x,'%') for x in q.groupby('method',sort=False).next_20.median())+'|')
    l.extend(['','[All matches](basket_now.csv) · [All ranges](basket_spread.csv) · [Single markets](analogs_now.md)',''])
    (output/'basket_now.md').write_text('\n'.join(l))
