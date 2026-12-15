"""Evidence for the three paths. Keep sources, time units and endpoints distinct."""
from __future__ import annotations
from pathlib import Path
import json
import numpy as np
import pandas as pd

from atlas import Context, table
from paths import day,bars
from diagnostics import select,keyset,after_text as pct,num,disp
from scenarios import CASES,TITLES,ANCHORS,EXTRA,state,slices
import chartbook


def all_sets(y):
    a=select(y)
    # Preserve each unpooled selection. The loss screens already occur in a.
    a.update({k:g for k,g in y.groupby('lens',sort=False) if k not in a})
    return a


def series_summary(label,name,rows,status):
    z=rows.loc[rows.scenario.eq(status)] if status!='All' else rows
    counts={c:int(z.scenario.eq(c).sum()) for c in CASES}
    d=dict(sample=label,title=name,scenario=status,n=len(z),rebound=counts['Rebound'],
           keep_falling=counts['Continue'],much_worse=counts['Worse'],
           first=z.match.min() if len(z) else '',last=z.match.max() if len(z) else '',
           sessions_apart_min=z.session.sort_values().diff().min(),
           trough_severe=int(z.deep_dip.sum()),severe_5pct=int(z.at_5pct.eq('Worse').sum()),
           green_first_week=int(z.next_5.gt(0).sum()),
           green_first_month=int(z.first_end.gt(0).sum()),
           green_second_month=int(z.next_month.gt(0).sum()),
           higher_after_5=int(z.after_5.gt(0).sum()),
           dipped_then_recovered=int((z.deep_dip&z.scenario.eq('Rebound')).sum()))
    for k in ('prior_5','prior_20','next_1','next_3','next_5','next_10','next_20','first_end','next_month',
              'after_5','final','final_sd','min_pct','min_session','max_pct','max_session','max_dd','run_up'):
        d[k]=z[k].median() if len(z) else np.nan
    p=z.final.quantile([0,.25,.75,1]).to_numpy()
    return dict(d,minimum=p[0],q25=p[1],q75=p[2],maximum=p[3],
        example=z.figure.iloc[0] if len(z) else '',dates=' '.join(z.match))


def daily_cases(work,out,y,sums,clock):
    sets=all_sets(y)
    era=bars(work/'core','VIX').index[0]
    active=sums.set_index('lens').name.to_dict()
    for key,g in list(select(y).items()):
        for k,mask,suffix in [('VIX',g.match.ge(day(era)),'from the first VIX close'),
                              ('EARLY',g.match.lt(day(era)),'before VIX coverage'),
                              ('L20',g.match.ge(day(pd.Timestamp(clock['spx_close'])-pd.DateOffset(years=20))),'last 20 years')]:
            if mask.any():
                label=key+'_'+k
                active[label]=active[key]+' · '+suffix
                sets[label]=g[mask]
    sample=keyset(sets)
    a=sets[sample]
    # Same width and spacing rule, unconditioned on future direction. Unlike
    # the original SPX searches, the loss group is already 60 sessions apart.
    ledger=display(work,out,a,sample,clock)
    rows=[]
    for key,z in sets.items():
        rows.extend([series_summary(key,active[key],z,c) for c in ('All',*CASES)])
    df=pd.DataFrame(rows)
    table(df,out/'daily_cases.csv','%.12g')
    return sets,df,ledger,day(era)


def indexed(x,i,h,sd):
    return (x.iloc[i-20:i+h+1].to_numpy()/x.iat[i]-1)*100/sd


def display(work,out,g,label,info):
    """Within each realised case, order by similarity to the past 20 sessions."""
    h=info['sessions']
    x=bars(work/'core','SPX')
    s=x.pct_change(fill_method=None).rolling(60).std()*100
    current=indexed(x,len(x)-1,0,s.iat[-1])
    elapsed=not g.original_clock.eq('daily').all()
    def make(i,h,name,note=''):
        r=x.iloc[i-20:i+h+1]
        coord=(r.index-x.index[i]).days.to_numpy()/(365.2425/12) if elapsed else None
        return chartbook.curve(name,r.index,indexed(x,i,h,s.iat[i]),20,x=coord,note=note)
    ctx=Context(work/'core')
    d=g.copy()
    d['distance20']=[np.sqrt(np.mean((indexed(x,i,0,s.iat[i])-current)**2)) for i in d.session]
    d=d.sort_values(['distance20','match'],kind='stable')
    d['rank_in_set']=np.arange(1,len(d)+1)
    d['rank_in_case']=d.groupby('scenario',sort=False).cumcount()+1
    info_rows=[ctx.describe(pd.Timestamp(date)) for date in d.match]
    d['context']=[u['backdrop'] for u in info_rows]
    d['landmark_url']=[u['source_url'] for u in info_rows]
    d['sample']=label
    d['start']=[day(x.index[i-20]) for i in d.session]
    d['chart']=''
    d['case_chart']=''
    d['slot']=0
    d['case_slot']=0
    pages=[]
    for code in ('All',*CASES):
        item=d[d.scenario.eq(code)] if code!='All' else d
        for j,c in enumerate(slices(item),1):
            lines=[]
            key=code+'-'+str(j)
            for k,t in enumerate(c.itertuples(),1):
                case=code!='All'
                r=t.rank_in_case if case else t.rank_in_set
                note=f'{t.context} · SPX {pct(t.final)} by session {h}'
                lines.append(make(t.session,h,'#'+str(r),note))
                prefix='case_' if case else ''
                d.at[t.Index,prefix+'chart']='case_paths.html#'+key
                d.at[t.Index,prefix+'slot']=k
            title=TITLES.get(code,'Twenty-session resemblance')
            msg=(f'{len(item)} dates. Sorted on pre-match distance alone.' if code=='All' else
                 f'{len(item)} dates grouped by final outcome, then ordered by pre-match distance.')
            page=chartbook.page(key,title,msg,'SPX in daily volatility units',make(len(x)-1,0,'Current'),
                lines,clock='Months from comparison' if elapsed else 'US sessions from comparison',
                category='SPX · '+label,
                foot=f'Page {j} of {(len(item)+4)//5}. Each scale uses 60 changes before and including zero. '
                     f'The forward {h} closes keep the same scale.')
            pages.append(page)
            if j==1:
                chartbook.png(page,out/'cases'/(code+'.png'))
    cols='sample rank_in_set scenario rank_in_case distance20 start match through prior_5 prior_20 daily_sd next_1 next_3 next_5 next_10 first_end next_20 final next_month after_5 min_pct min_session max_dd max_pct run_up context landmark_url chart slot case_chart case_slot'.split()
    table(d[cols],out/'case_dates.csv','%.12g')
    chartbook.save_book(out/'case_paths.html','SPX · the three outcomes',pages=pages)
    chartbook.write_index(out/'case_charts.csv',pages,'case_paths.html')
    return d[cols]


def monthly_cases(out):
    """Group native equity moves, never converting a month into session 21."""
    base=out.parent
    two=base/'phase2'
    three=base/'phase3'
    four=base/'phase4'
    archive=pd.read_csv(two/'history_matches.csv.gz',low_memory=False)
    panels=pd.read_csv(three/'panels.csv')
    states=pd.read_csv(three/'outcomes.csv')
    stages=pd.read_csv(four/'boom_stage.csv')
    markers=pd.read_csv(four/'boom_outcomes.csv')
    episodes=pd.read_csv(four/'capex_comparison.csv').set_index('episode_id').episode.to_dict()
    records=[]
    def attach(phase,group,name,rows):
        for i,t in enumerate(rows.itertuples(),1):
            a=phase==2
            dt=t.end if a else t.match
            sd=t.local_sd if a else t.monthly_sd
            asset=t.lens if a else t.asset
            figure=('history_paths.html#'+t.chart_id) if a else t.figure
            c=dict(phase=phase,group=group,name=name,series=asset,rank=i,start=t.start,match=dt,
                   figure=f'../phase{phase}/'+figure,episode=episodes[t.episode_id] if phase==4 else '',
                   monthly_sd=sd)
            for k in (1,3,6):
                v=getattr(t,'next_'+str(k)+'m')
                case=state(v,np.sqrt(k)*sd).item() if pd.notna(v) and sd>0 else ''
                c['move_'+str(k)]=v
                c['case_'+str(k)]=case
            records.append(c)
    for asset,name in [('US_STOCK','Shiller prices'),('US_REAL','Real US stocks'),('DOW','Dow and predecessors')]:
        a=archive[(archive.window==12)&archive.lens.eq(asset)&archive.method.eq('vol')].sort_values('rank')
        attach(2,asset,name,a)
    for p in panels.itertuples():
        if p.selected<=0:
            continue
        a=states[states.panel.eq(p.panel)]
        g=next((a[a.asset.eq(k)] for k in ('SPX','SHILLER') if a.asset.eq(k).sum()==p.selected),None)
        if g is not None:
            attach(3,p.panel,p.label,g.sort_values('rank'))
    m=markers.loc[markers.role.eq('main')&markers.category.eq('Equity')].drop_duplicates(['asset','match'])
    attach(4,'MARKER','Local shares · published milestone',m)
    attach(4,'CLOSEST','Local shares · closest price month',stages)
    z=pd.DataFrame(records)
    stats=[]
    for code,g in z.groupby('group',sort=False):
        for k in (1,3,6):
            v=g['move_'+str(k)]
            a=g['case_'+str(k)]
            stats.append(dict(group=code,name=g.name.iat[0],market='Local' if g.phase.iat[0]==4 else g.series.iat[0],
                   months=k,n=v.count(),rebound=a.eq('Rebound').sum(),keep_falling=a.eq('Continue').sum(),
                   much_worse=a.eq('Worse').sum(),unclassified=a.eq('').sum(),median=v.median(),low=v.min(),
                   high=v.max(),figure=g.figure.iat[0]))
    table(z,out/'monthly_dates.csv','%.12g')
    stats=pd.DataFrame(stats)
    table(stats,out/'monthly_cases.csv','%.12g')
    return z,stats


def fmt_n(z):
    return f'{z.rebound} / {z.keep_falling} / {z.much_worse}'


def label(k):
    return dict(BOTH='Both loss thresholds',DROP='Raw losses',SHOCK='Volatility-scaled losses',
        CORE='Five reference lenses',EXTENDED='Wider selection',CORE_WEAK='Reference · both signs down',
        EXTENDED_WEAK='Wider · both signs down').get(k,k)


def native_cases(out,z,stats):
    def cell(t):
        return f'{pct(t["median"])} · {fmt_n(t)}'
    L=['# The monthly and annual evidence','',
       '**Keep the calendar of the series.** A one-month change in the reference instrument starts at that historical observation. '
       'A monthly average and a final close can point different ways. These tables preserve both. '
       'The [US session comparison](daily_evidence.md) separately applies the same SPX clock to every usable date.','',
       'Each cell shows median change, then counts **flat or up / down / much worse**. A severe loss equals or exceeds the '
       'episode’s own monthly sample volatility times the square root of elapsed months. Scales come from the original '
       'comparison and vary by frequency and available lead-in. These groups have small samples and share dates.','',
       '[Every monthly selection, date and figure](monthly_dates.csv) · [Monthly counts and extremes](monthly_cases.csv) · '
       '[Long histories](../phase2/history.md) · [Macro states](../phase3/macro_state.md) · [Boom clocks](../phase4/boom_paths.md)','',
       '|What picked the month|Outcome|n|+1 month|+3 months|+6 months|','|---|---|---:|---:|---:|---:|']
    for code,a in stats.groupby('group',sort=False):
        g=a.set_index('months')
        t=g.loc[1]
        L.append(f'|[{t["name"]}]({t.figure})|{t.market}|{t.n}|'+
                 '|'.join(cell(g.loc[n]) for n in (1,3,6))+'|')
    L+=['','The initial charts for each method open above. The local milestone and price comparisons each cover seven distinct '
        'market windows. Electric power, autos and radio share a US date. The table below links each window.','',
        '## Investment cycles at two different points','',
        '|Local market|Marker|+1m|+3m|Price match|+1m|+3m|','|---|---|---:|---:|---|---:|---:|']
    for t in z[z.group.eq('MARKER')].itertuples():
        u=z[z.group.eq('CLOSEST')&z.episode.eq(t.episode)].iloc[0]
        L.append(f'|{t.episode} · {t.series}|[{t.match}]({t.figure})|{pct(t.move_1)}|{pct(t.move_3)}|'
                 f'[{u.match}]({u.figure})|{pct(u.move_1)}|{pct(u.move_3)}|')
    L+=['','The economic markers include retrospectively identified peaks. The price clock chooses the closest twelve monthly '
       'changes in a pre-specified period. Neither identifies the date when investment or earnings must turn.','',
       '## Macro states within each outcome','',
       'These links open the matched broad US equity series, using SPX when all dates are covered and Shiller otherwise. '
       'Months are classified here by the next **one** month. Parentheses show the three-month change from the same start.','']
    for outcome in CASES:
        L.extend(['### '+TITLES[outcome],''])
        for code,g in z[(z.phase==3)&z.case_1.eq(outcome)].groupby('group',sort=False):
            L.append('- **'+g.name.iat[0]+'** · '+', '.join(f'[{r.match}]({r.figure}) ({pct(r.move_3)})' for r in g.itertuples()))
        L.append('')
    j=pd.read_csv(out.parent/'phase2/jst_world.csv')
    eq=j[j.metric.eq('equity')]
    L+=['## Where the much longer record fits','',
        'Each JST window matches five **annual total returns**. Dividends matter. The dates stop at the last usable annual period. '
        'These numbers say little about the coming weeks. They stay out of the daily and monthly counts. '
        '[Method, coverage and attribution](../phase2/jst_world.md).','',
        '|Comparator|Current through|Matches|+1 year|+2|+3|','|---|---:|---:|---:|---:|---:|']
    for name,g in eq.groupby('pool',sort=False):
        L.append(f'|[{name.upper()}](../phase2/{g.figure.iat[0]})|{g.current_match.iat[0]}|{len(g)}|'+
                 '|'.join(f'{pct(g[k].median())} · {g[k].gt(0).sum()}/{len(g)} up' for k in ['plus_12m','plus_24m','plus_36m'])+'|')
    L+=['','International observations use the [JST research licence](../phase2/jst_sources.md). '
       'That material has noncommercial conditions. Review those terms before any commercial reuse.','']
    (out/'monthly_evidence.md').write_text('\n'.join(L))


def daily_evidence(out,y,sets,df,ledger,era,info,sums):
    k=keyset(sets)
    h,m=info['sessions'],info['to_first_month_end']
    base=df[df.scenario.eq('All')].set_index('sample')
    agg=sums.set_index('lens')
    wide=sets['EXTENDED']
    n=len(set(sets['CORE'].match)&set(wide.match))
    first=pd.Timestamp(info['first_month_end'])
    second=pd.Timestamp(info['through'])
    L=['# Which comparisons support each outcome?','',
       f'**Common clock.** Match the latest SPX close on {info["spx_close"]} to a historical SPX close. '
       f'There are {m} scheduled NYSE sessions to {info["first_month_end"]} and {h} through {info["through"]}. '
       'Each past episode uses that number of observed US closes. This preserves the length of today’s question. '
       'The historical endpoints usually differ from calendar month-ends. Only the [seasonal study](seasonal.md) matches the actual month-ends.','',
       f'For each historical date, take the same or preceding SPX close within five calendar days. Require 60 prior changes, '
       f'a complete continuation and no overlap with the current 60-session lead-in. '
       f'Of {info["rows"]+info["excluded"]:,} references, {info["rows"]:,} qualify on {y.match.nunique():,} different dates. '
       f'[Omissions and reasons](scenario_exclusions.csv) retain {info["excluded"]} others. Monthly comparisons use the '
       'calendar month-end as the bridge even when the local market’s last session fell earlier.','',
       '**Outcome order in each row** is flat or higher / a smaller loss / much worse. A severe loss is at least one '
       f'local horizon SD. For each episode this is the sample SD of 60 daily SPX percentage changes ending at the match, times √{h}. '
       f'At today’s volatility the distance is {info["one_horizon_sd_pct"]:.2f}%. The final column reclassifies using a fixed '
       '5% loss for all eras. “Low” is the median minimum close relative to day zero. It includes zero.','',
       '[All dates and source figures](scenarios.csv) · [Daily distributions](daily_cases.csv) · '
       '[Assumptions and clock](clock.json) · [Historical overlays](scenarios.html) · [Native frequencies](monthly_evidence.md)','',
       '## How the selection changes the result','',
       '**Reference** takes the 120-session volatility-scaled SPX, six-market basket and Dow paths, the full macro state, '
       'and time since a first Fed hike. **Wider** repeats selection from scratch with the additional lenses in the clock file. '
       'Within each set, visit all first-ranked dates in listed order, then all second-ranked dates and so on. Event clocks '
       'start with the most recent occurrence. Reject dates less than 60 SPX observations from a previously retained date. '
       f'The wider set contains {n} of the {len(sets["CORE"])} reference dates. “Both signs down” filters the selected dates '
       'after spacing. It requires two losses of any size. The sets are not independent.','']
    if 'BOTH' in sets:
        count=len(sets['BOTH'])
        shares=[len(set(sets['BOTH'].match)&set(sets[c].match)) for c in ('DROP','SHOCK')]
        L += [f'**Loss screens.** SPX changed {pct(info["prior_5"])} over five sessions and {pct(info["prior_20"])} over 20. '
              'Raw requires past losses at least as large at both lengths. Scaled divides each episode’s moves by its own '
              'trailing daily SD, including today’s for the current hurdle. Both applies all four inequalities before spacing. '
              'Each scan separately takes the first qualifying close and skips the next 59 sessions. A 60-session reserve '
              f'precedes today’s lead-in. The {count} dual matches share {shares[0]} dates with Raw and {shares[1]} with Scaled. '
              f'The VIX-era row begins on {era}, the first observed VIX close. The last 20 years use a calendar cutoff.','']
    else:
        L+=['The last two lookbacks do not both have a loss, or no dual matches clear the availability checks. '
            'No historical crash screen is substituted for an absent comparison.','']
    extra='+20|' if h>20 else ''
    def heading():
        return [f'|Selection|n|Flat/up, down, worse|+5|{extra}End|Low|≤ −5%|',
                '|---|'+'---:|'*(7 if h>20 else 6)]
    def row(c,target=None):
        v=base.loc[c]
        b=c if c in agg.index else c.rsplit('_',1)[0]
        caption=target or (label(c) if label(c)!=c else v.title)
        if c in agg.index:
            cell=f'[{caption}]({agg.at[b,"first_page"]})'
        else:
            cell=caption
        middle=f'{pct(v.next_20)}|' if h>20 else ''
        return f'|{cell}|{v.n}|{fmt_n(v)}|{pct(v.next_5)}|{middle}{pct(v.final)}|{pct(v.min_pct)}|{v.severe_5pct}|'
    L+=heading()
    for c in select(y):
        L.append(row(c))
        for suffix,name in [('EARLY','Before VIX'),('VIX','VIX era'),('L20','Last 20 years')]:
            if c+'_'+suffix in base.index and c not in ('CORE_WEAK','EXTENDED_WEAK'):
                L.append(row(c+'_'+suffix,'↳ '+name))
    L+=['','The first link in each family opens its complete date set. The age subsets reuse exactly the same underlying '
       'dates and figures. [Membership, return ranges and path lows](daily_cases.csv) include every subset.','',
       '## By original selection','',
       'Here a row keeps all its source dates before cross-family de-duplication. Counts can overlap within a clock. '
       'For the basket the first 20 days below mean 20 US sessions from the selected date. The [basket report](../phase1/basket_now.md) '
       'uses 20 common observations across all six legs. [Policy caveats](../phase4/event_cautions.md) include instrument changes, '
       'restarts and changes of president. A past divergence is a separate conditional example and may be absent today.','']
    names={1:'Market paths and divergence',2:'Long price histories',3:'Macro states',4:'Policy, political and investment clocks',5:'Calendar on the fixed clock'}
    for phase,title in names.items():
        L+=['### '+title,'']+heading()
        for c in y[y.phase.eq(phase)].lens.drop_duplicates():
            if c not in ('BOTH','DROP','SHOCK'):
                L.append(row(c))
        L.append('')
    L+=['## The paths within each scenario','',
       f'For **{label(k)}**, each of the {len(ledger)} historical leads uses 20 sessions. The sort is the root mean square gap '
       'to today in daily volatility units. The [complete set](case_paths.html#All-1) uses distance alone. The following pages '
       'first group by realised outcome, then display the closest leads in each group. Their ordering illustrates the paths. '
       'It does not alter the frequencies. Backdrop labels are retrospective.','']
    for case in CASES:
        d=ledger[ledger.scenario.eq(case)]
        if d.empty:
            continue
        L += [f'### {TITLES[case]}','',f'![{TITLES[case]} comparisons](cases/{case}.png)','',
            f'|Historical close|Before · 5d|Before · 20d|+5|{extra}End|Low|Context|',
            '|---|'+'---:|'*(6 if h>20 else 5)+'---|']
        for t in d.itertuples():
            text=t.context.replace(' | ',' · ')
            if t.landmark_url:
                text+=' [source]('+t.landmark_url+')'
            middle=f'{pct(t.next_20)}|' if h>20 else ''
            L.append(f'|[{t.match}]({t.case_chart})|{pct(t.prior_5)}|{pct(t.prior_20)}|{pct(t.next_5)}|'
                 f'{middle}{pct(t.final)}|{pct(t.min_pct)}|{text}|')
        L.append('')
    (out/'daily_evidence.md').write_text('\n'.join(L))


def build(work,out):
    clock=json.loads((out/'clock.json').read_text())
    y=pd.read_csv(out/'scenarios.csv')
    sums=pd.read_csv(out/'scenario_summary.csv')
    sets,df,ledger,era=daily_cases(work,out,y,sums,clock)
    z,monthly=monthly_cases(out)
    native_cases(out,z,monthly)
    daily_evidence(out,y,sets,df,ledger,era,clock,sums)
    print('Outcome references',len(y),'monthly',len(z),'classified sets',len(df)//4)
    return clock,y,sets,df,ledger,z,monthly,era
