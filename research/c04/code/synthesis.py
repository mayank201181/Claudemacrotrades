"""Reader notes for the current descriptive inquiry. All figures come from the published tables."""
from __future__ import annotations

import argparse
from pathlib import Path
import compare_dates
import json
import numpy as np
import pandas as pd
from outcome_paths import build as evidence,fmt_n,pct,num,disp,label
from diagnostics import keyset,highlights,ratio
from scenarios import CASES, TITLES
from paths import day
from atlas import table


def date(t):
    return pd.Timestamp(t).strftime('%d %b %Y')


def month(t):
    return pd.Timestamp(t).strftime('%B')


def units(x,unit,dp=2):
    if pd.isna(x):
        return '—'
    return num(x,dp)+('' if unit=='%' else ' ')+unit


def file(out):
    def read(name,phase=5):
        return pd.read_csv(out.parent/f'phase{phase}'/name,low_memory=False)
    return read


def linked(row,f='chart'):
    return '['+date(row.match)+']('+row[f]+')'


def lead(v,modern,clock,dual):
    if not dual:
        return ('**No dual loss comparison is available for this close.** The five reference lenses supply the '
                'dates below. Read them as chart, macro and policy context. They do not constitute a selloff sample.')
    sizes=[v.rebound,v.keep_falling,v.much_worse]
    choice=int(np.argmax(sizes))
    if sizes.count(max(sizes))>1:
        return 'No single path leads on the two loss screens together. The tied outcomes merit equal attention.'
    target=month(clock['through'])
    if choice==0:
        if modern is not None and modern.rebound<=modern.n/2:
            return (f'**My lean is a stabilisation attempt over the next few weeks. A durable rebound through {target} '
                    'has much weaker support.** The broad chart comparisons are more optimistic than the episodes '
                    'that match the size of both losses. I give the latter more weight.')
        return (f'**I lean towards stabilisation and a rebound into {target}.** It is the largest group among '
                'episodes that meet all four loss thresholds. The downside cases below show how early that reading can fail.')
    if choice==1:
        return (f'**I lean towards further losses through {target}.** The largest group after comparable declines '
                'finished lower by less than one period of trailing volatility.')
    return (f'**A materially deeper decline by the end of {target} deserves most weight in this comparison.** '
            'Large negative endings outnumber either of the other scenarios in the loss sample.')


def case_pair(entries,read,clock):
    # Deliberate, retrospective contrast. Never change a path ranking.
    pair, contrast=compare_dates.pair_default(entries)
    if not contrast:
        return []
    x=entries[entries.match.isin(pair)].sort_values('match')
    a,b=x.iloc[0],x.iloc[1]
    c=read('diagnostic_matches.csv.gz')
    t=read('diagnostic_now.csv').set_index('metric')
    z=c[c.match.isin(x.match)].pivot(index='metric',columns='match',values='value')
    recent=read('early_by_date.csv.gz')
    early=recent[(recent.day==5)&recent.match.isin(x.match)].set_index('match')
    L=[f'## Two paths from {a.match[:4]}','',
       f'I chose {linked(a)} and {linked(b)} from the first five by distance because they came from the same year '
       'and finished at opposite extremes. The first table uses the [diagnostic publication rules](diagnostics.md), '
       'including revised monthly credit data. The second shows what changed over the next five sessions.','',
       '![Current SPX and two earlier paths with the same match year](two_dates.png)','',
       'The overlay gives 60 sessions of context in percent. The ranking above uses the last 20 in volatility units. '
       'In the [downloaded cross-market book](companions.html), tap **Compare two dates** to see this pair in the other '
       'markets, change either date or hide the continuation. Each legend retains the actual local dates.','',
       f'|At the match|Today|{date(a.match)}|{date(b.match)}|','|---|---:|---:|---:|']
    for key in ['mom20','vix','curve','usd21','GZ_SPREAD3']:
        if key not in z.index:
            continue
        v=t.loc[key]
        L.append(f'|{v.title} ({v.unit})|{disp(v.value)}|{disp(z.at[key,a.match])}|{disp(z.at[key,b.match])}|')
    L+=['',f'|Next five sessions|{date(a.match)}|{date(b.match)}|','|---|---:|---:|']
    for key,name,unit in [('spx','SPX','%'),('vix','VIX','pts'),('sox','SOX relative to SPX','%'),('usd','DXY','%')]:
        def display(u):
            path=early.at[u.match,'path_'+key]
            value=units(early.at[u.match,'move_'+key],unit)
            return f'[{value}]({path})' if pd.notna(path) else value
        L.append(f'|{name}|{display(a)}|{display(b)}|')
    drawdown=(a if a.final>b.final else b).min_pct
    L+=['',f'By session {clock["sessions"]}, SPX was {pct(a.final)} and {pct(b.final)} respectively. '+
        (f'The path that rebounded still closed {abs(drawdown):.2f}% below its match at one point.'
         if drawdown<0 else
         f'Their lowest closes relative to the match were {pct(a.min_pct)} and {pct(b.min_pct)}.'),
        '']
    return L


def companions(read,which):
    # The companion study publishes its own collection names.
    col={'CORE':'CORE','EXTENDED':'WIDER','BOTH':'BOTH','DROP':'DROP'}[which]
    z=read('companions_summary.csv')
    f=z[z.collection==col].set_index(['asset','scenario'])
    L=['## If SPX follows one of these paths','',
       'Median moves to the same US horizon, measured from local closes. Parentheses give the available observations. '
       'Each link opens that market’s dated comparisons. The equity outcome defines the row groups after the fact. '
       'Check the counts before applying the severe US path to a newer market.','',
       '|Market|Flat or up|Down|Much worse|','|---|---:|---:|---:|']
    for a in ['NDX','SOX','BKX','N225','KOSPI','TAIEX','HSI','DXY','AUDJPY','EURUSD','US10Y','VIX','HYG_LQD','BRENT','GOLD_FUT']:
        parts=[]
        for s in CASES:
            t=f.loc[a,s]
            caption=units(t.median_final,t.unit,1 if t.unit=='bp' else 2)
            parts.append(f'[{caption} ({int(t.n_final)})](companions_index.html#{col}/{s}/{a}/final)' if t.n_final else '—')
        L.append('|'+a.replace('_',' / ').replace('GOLD / FUT','Gold')+'|'+'|'.join(parts)+'|')
    L+=['','HYG/LQD is a price ratio affected by duration and distributions. A positive yield move means a higher rate. '
        'The [cross-market report](companions.md) also shows how much the Treasury comparison changes with the episode set.','']
    return L


def cross_balance(read,out,df,main,info,sets):
    c=read('diagnostic_summary.csv').set_index(['sample','metric'])
    now=read('diagnostic_now.csv').set_index('metric')
    desk=read('desk_state.csv')
    s=read('technical_states.csv')
    state=s[(s['sample']==main)&s.current]
    has=bool(len(state))
    current=state.iloc[0] if has else None
    season=read('seasonal_summary.csv')
    def pick(cat,name):
        z=desk[desk.category.eq(cat)&desk.series.eq(name)&desk.available_by_cutoff]
        if z.empty:
            return 'No contemporaneous file'
        t=z.iloc[0]
        stale=' · stale' if t.stale else ''
        return f'{t.derived_reading} ({t.observation_date}{stale})'
    L=['# Where the public desk picture fits','',
       f'At {info["as_of_utc"]}. The [public files as captured](desk_state.md) establish what the screens displayed. '
       'The historical comparisons use separately reconstructed measures with explicit dates. Some match the desk definition '
       'closely. Others provide context for markets where the branch retains a short history.','',
       f'**Comparison group.** {label(main)}. A reading resembles one side more clearly when today lies in that side’s '
       'middle half and outside the other side’s middle half, with at least three observations each. '
       'The alternative set starts with all chart, macro and event histories, then removes nearby dates. The same episode can appear '
       'in both sets. A closer median alone can be misleading.','',
       '[Dated readings and sample counts](diagnostics.md) · [Every underlying comparison](diagnostic_summary.csv) · '
       '[Disclosure dates and URLs](desk_state.csv) · [Funding](funding.md) · [Positioning](cftc.md)','',
       '## How the indicators line up','',
       'The number in each pair is the sample median. Counts are in parentheses. “Overlap” means today falls in both middle halves. '
       '“Outside” means it falls in neither. “Thin” leaves the reading unassigned.','',
       '|Measure|Now|Before rebounds|Before losses|Closest distribution|Wider set|',
       '|---|---:|---:|---:|---|---|']
    keys='trend ma200 breadthshort mom5turn rvpct term tffSPX tffNDX cotVIX cotUST10 JP_EQ_FLOW ROW_US_EQ ETF_US_EQ rhondx252 rhousd252 rhoten60 usd21 usdres ujres cpi_yoy growth_us credit20 credit5 GZ_SPREAD3 EBP3 AA_CP_BILL_3M SOFR_IORB EFFR_IORB'.split()
    def interpretation(t):
        return {'Both':'Overlap','Neither':'Outside','Rebound':'Rebound','Falling':'Losses'}.get(t.inside_iqr,t.nearer)
    for k in keys:
        a=c.loc[main,k]
        b=c.loc['EXTENDED',k]
        v=now.loc[k]
        L.append(f'|{v.title} ({v.unit})|{disp(a.current)}|{disp(a.med_r)} ({a.n_r})|{disp(a.med_fall)} ({a.n_fall})|'
                 f'{interpretation(a)}|{interpretation(b)}|')
    L+=['','## Positioning, breadth and the dollar','']
    if has:
        L+=[f'- **Trend and turns.** The raw A58 state is {current.trend} {current.state}. On this subset '
            f'{current.rebound} of {current.n} ended flat or up, {current.continued} ended with smaller losses and '
            f'{current.worse} with much larger losses. TL1 on the desk reads SPX {pick("TL1 trend and momentum","SPX")} '
            f'and NDX {pick("TL1 trend and momentum","NDX")}. The magnitude can improve while the sign stays negative.']
    a=now.loc['tffSPX']
    b=now.loc['tffNDX']
    if (pd.notna(a.reference) and a.reference==b.reference and a.value>90 and b.value>90):
        L += [f'- **Crowding.** The SPX and NDX leveraged net readings are high even against their own histories '
            f'(p{a.value:.1f} and p{b.value:.1f} on {a.reference}). A large existing directional short to squeeze is hard '
            'to establish from these aggregates. Relative rank, net exposure and gross leverage answer different questions.']
    term=now.loc['term']
    term_note=(f'The daily atlas measures {num(term.value)} points on {term.reference} using both available closes. '
               'The two printed dates matter.' if pd.notna(term.value) and pd.notna(term.reference)
               else 'There is no complete contemporaneous pair of closes in the daily atlas.')
    L+=[f'- **Dollar.** {pick("Dollar positioning","USD versus seven currencies, leveraged funds")}. '
        f'The DXY contract has a separate leveraged percentile of {disp(now.at["tffDXY","value"],1)}. '
        f'{pick("Dollar drivers","USD versus EUR")}. {pick("Dollar drivers","USD versus JPY")}. '
        'The residuals above use earlier betas. They neither establish safe-haven demand nor identify a causal policy shock.',
        f'- **Volatility.** {pick("Realized volatility","SPX")}. The desk term print was '
        f'{pick("Implied term","VIX less VIX3M")}. '+term_note,
        f'- **Co-movement.** {pick("SPX correlations","NDX")}. A broad equity move can generate many similar US growth-stock '
        'paths in the same event. The 60-session SPX versus Treasury yield coefficient is shorter and uses yield differences.',
        '', '## Flows, economy and credit','',
        f'- **Asia.** Taiwan {pick("Flows","Taiwan foreign_equity_flow")}. India {pick("Flows","India foreign_equity_flow")}. '
        f'Korea {pick("Flows","South Korea foreign_equity_flow")}. Japan {pick("Flows","Japan foreign_equity_flow")}. '
        'The first two observations do not establish a regional flow trend. Japan has weekly comparisons. The quarterly US flow rows '
        'measure transactions and cannot confirm the latest cash session.',
        f'- **Cycle.** US activity on the public weekly index reads {pick("Countries","United States Weekly Economic Index")}. '
        f'US core CPI reads {pick("Countries","United States Core CPI y/y")}. China manufacturing PMI reads '
        f'{pick("Countries","China NBS manufacturing PMI")}. The monthly vintage comparison above uses headline prices and earlier reference months.',
        f'- **Financing.** NFCI reads {pick("Credit and funding","United States Chicago NFCI")}. '
        f'Against the observation three months earlier, the GZ spread changed {num(now.at["GZ_SPREAD3","value"],1)} bp and '
        f'its excess premium changed {num(now.at["EBP3","value"],1)} bp. The [funding table](funding.md) separates financial paper, '
        'overnight transactions and collateral effects. There are too few observations to infer that today’s reserve spreads discriminate reliably.',
        '','## Calendar cross-check','',
        'Each market uses the same historical anniversaries. The second group keeps only dates after five- and 20-session '
        'losses of any size.'+('' if info['to_first_month_end'] else
        ' The first month has closed. Only the comparison through the next month-end is shown.'),'',
        '|Index|Prior condition|Endpoint|n|Higher|Median|Range|','|---|---|---|---:|---:|---:|---|']
    periods=['to_month_end','to_next_month_end'] if info['to_first_month_end'] else ['next_month']
    for t in season[season.group.isin(['all','both'])&season.slice.isin(periods)].itertuples():
        end=info['first_month_end'] if t.slice=='to_month_end' else info['through']
        L.append(f'|{t.asset}|[{"5d and 20d losses" if t.group=="both" else "All years"}]({t.chart})|{end}|'
                 f'{t.n}|{t.up}|{pct(t.median_pct)}|{pct(t.low_pct)} to {pct(t.high_pct)}|')
    L+=['','[Seasonal comparisons](seasonal.md) keep the actual month-end in each past year. SPX paths in '
        '[scenarios.csv](scenarios.csv) end after a fixed number of sessions. The two may disagree even on the sign.','']
    (out/'desk_balance.md').write_text('\n'.join(L))


def lens_notes(read,out,info,sets,sums,z,monthly):
    h=info['sessions']
    ten=read('tenor_context.csv.gz')
    ref=ten[ten.window.eq(120)].set_index(['asset','method'])
    def result(a,m):
        return ref.at[(a,m),'median_20_pct']
    def density(a,m):
        w=ten[ten.asset.eq(a)&ten.method.eq(m)&ten.window.between(110,130)]
        return f'{w.median_20_pct.gt(0).sum()}/{len(w)}'
    b=sums.set_index('lens')
    L=['## Where the families split','',
       f'- **Path.** The volatility-adjusted 120-session SPX comparison gives {pct(result("SPX","vol"))} after 20 sessions. '
       f'Pure shape gives {pct(result("SPX","shape"))}. The respective medians are positive at '
       f'{density("SPX","vol")} and {density("SPX","shape")} nearby lengths from 110 to 130. '
       f'The SPX leg of the basket gives {pct(result("BASKET","vol"))} over 20 common observations. '
       'Adjacent windows recycle dates. [All lengths](tenor_context.md).','']
    L+=['Historical SPX changes over **US sessions** below, regardless of which market selected the date. '
       'The three counts are **flat or up / down / much worse**. No row is a new independent vote.','',
       '|What picked the dates|Counts|+5|'+('+20|' if h>20 else '')+f'+{h}|',
       '|---|'+'---:|'*(4 if h>20 else 3)]
    for code,title in [('SPX60','SPX · 60'),('SPX120','SPX · 120'),('SHAPE','SPX · 120, shape'),
                          ('SPXTURN','SPX · since turn'),('DTW','SPX · 120, time warp'),('BASKET120','Six markets'),
                          ('NDX120','Nasdaq 100'),('SOX120','Semiconductors'),('DOW120','Dow · 120'),('FULL','Full macro state'),
                          ('RELEASE','Release-based macro'),('FED_HIKE','Fed · first hike'),('ECB_HIKE','ECB · first hike'),
                          ('BOOM','Capex milestones'),('BOOMPATH','Capex price matches'),('RETURN','Repeat inaugural address'),
                          ('TARIFF','Tariff increases')]:
        if code not in b.index:
            continue
        a=b.loc[code]
        extra=f'{pct(a.median_20)}|' if h>20 else ''
        L.append(f'|[{title}]({a.first_page})|{a.rebound} / {a.continue_down} / {a.worse}|'
                 f'{pct(a.median_5)}|{extra}{pct(a["median"])}|')
    L.append('')
    p=monthly[monthly.months.eq(3)].set_index('group')
    L += [f'- **Very long prices.** From the 12-month matches the median three-month change was '
        f'{pct(p.at["US_STOCK","median"])} in Shiller prices, {pct(p.at["US_REAL","median"])} in real prices '
        f'and {pct(p.at["DOW","median"])} in the Dow. Inflation adjustment changes the dates selected. '
        '[Pre-SPX and annual comparisons](monthly_evidence.md) stay on their own clocks.']
    nearest=z[z.group.eq('FULL')].sort_values('rank')
    if len(nearest)>=2:
        a,t=nearest.iloc[0],nearest.iloc[1]
        dif=read('differences.csv',3)
        f=dif[(dif.panel=='FULL')&dif['rank'].eq(1)&dif.feature.isin(['eps','cape'])]
        L+=[f'- **Macro.** The first two full-state matches, {linked(a,"figure")} and {linked(t,"figure")}, gave '
            f'{pct(a.move_3)} and {pct(t.move_3)} over three months on {a.series}. '
            f'CAPE and earnings growth account for {f.share_pct.sum():.0f}% of the first match’s squared distance. '
            'The full state uses revised monthly valuation and earnings histories. '
            '[How those two states differ](../phase3/macro_contrast.md).']
        m=read('months.csv',3)
        def members(name):
            return set(m.loc[m.panel.eq(name),'month'])
        full=members('FULL')
        same=[]
        for key,title in [('EX_VAL','removing valuation and earnings'),('CORPORATE','adding corporate spreads')]:
            if full==members(key):
                same.append(title)
        # The edition and reference month can differ even when the economic unit agrees.
        now=read('state_now.csv',3).set_index(['panel','feature'])
        both=[('FULL','delta_cpi'),('RELEASE','vintage_delta')]
        tail=''
        if all(k in now.index and pd.notna(now.at[k,'observation']) and pd.notna(now.at[k,'reference']) for k in both):
            left,right=(now.loc[k] for k in both)
            tail=(f' The six-month inflation change is {num(left.observation)} pp through {str(left.reference)[:7]} in FULL and '
                  f'{num(right.observation)} pp through {str(right.reference)[:7]} in RELEASE. '
                  'The available months and variables both change.')
        if members('RELEASE'):
            dup=(' The same dates recur after '+' and '.join(same)+'.' if same else '')
            released=m[m.panel.eq('RELEASE')].sort_values('rank').iloc[0]
            L.append(f'- **Sensitivity to dates.** The first-edition panel [RELEASE](../phase3/macro_state.md) '
                     f'shares {len(full&members("RELEASE"))}/{len(full)} months with FULL and ranks {released.month} first.'
                     +dup+tail)
        gaps=[]
        for key,name in [('tips','real yield'),('cape','CAPE')]:
            pool=dif[dif.panel.eq('FULL')&dif.feature.eq(key)]
            if len(pool)==len(full) and pool.difference.lt(0).all():
                gaps.append(name)
        if gaps:
            L.append('  The current US '+' and '.join(gaps)+
                     (' both exceed' if len(gaps)>1 else ' exceeds')+
                     ' every counterpart in the FULL matches. Treat the closest state as an incomplete resemblance.')
    cap=read('capex_comparison.csv',4).set_index('episode_id').loc['US_TELECOM']
    a=z[z.group.eq('MARKER')&z.episode.eq(cap.episode)].iloc[0]
    t=z[z.group.eq('CLOSEST')&z.episode.eq(cap.episode)].iloc[0]
    L += [f'- **Investment.** The four buyers’ cash purchases rose from {cap.current_prior_capex_ocf_pct:.1f}% '
         f'to {cap.current_capex_ocf_pct:.1f}% of operating cash in the year to {cap.current_ttm_end}. '
         f'{cap.historical_issuer} reached {cap.capex_ocf_pct:.1f}% for fiscal {int(cap.historical_fy)}. '
         'That full-year ratio is retrospective and played no role in dating either historical comparison. '
         f'The buyers still grew operating cash {pct(cap.current_ocf_yoy_pct)}. Their total purchases include non-AI spending. '
         f'For telecoms, the published milestone {linked(a,"figure")} and the nearest price month {linked(t,"figure")} '
         f'gave three-month NDX changes of {pct(a.move_3)} and {pct(t.move_3)}. These dates share the same boom. '
         '[Cash-flow overlays](../phase4/capex_charts.md).']
    chosen=read('scenarios.csv')
    milestones=chosen[chosen.lens.eq('BOOM')]
    pricing=chosen[chosen.lens.eq('BOOMPATH')]
    shared=set(milestones.detail)&set(pricing.detail)
    if shared and len(milestones)==len(pricing)==len(shared):
        note=(f'Both rows use the same {len(shared)} booms with modern SPX paths out of {len(z[z.group.eq("CLOSEST")])} '
              'local equity windows. The dates move from the first close after a milestone to a price-matched month-end. ')
        if max(info["prior_5"],info["prior_20"])<0:
            note+=(f'{milestones.prior_both_down.sum()} of {len(milestones)} milestones and '
                   f'{pricing.prior_both_down.sum()} of {len(pricing)} price dates had declines at both lengths. '
                   f'The respective numbers matching the size in volatility units were {milestones.meets_scaled.sum()} '
                   f'and {pricing.meets_scaled.sum()}. ')
        L+=['- **Two clocks for the same booms.** '+note+'These comparisons describe investment timing. '
            'They offer little direct evidence on how a loss of today’s size resolves.' if max(info["prior_5"],info["prior_20"])<0
            and not (milestones.meets_scaled.any() or pricing.meets_scaled.any())
            else '- **Two clocks for the same booms.** '+note.strip()]
    events=read('event_summary.csv',4)
    e=events[events.asset.eq('USH_DOW_D')&events.basis.eq('interrupted_days')]
    tar=events[events.asset.eq('SPX')&events.event.eq('tariff')&events.basis.eq('elapsed_days')]
    political=''
    if len(e):
        t=e.iloc[0]
        political+=f'Only [{t.n} interrupted return](../phase4/{t.url}) has a railway-era Dow comparison. '
    if len(tar):
        t=tar.iloc[0]
        years=read('scenarios.csv')
        periods=years.loc[years.lens.eq('TARIFF'),'session'].sort_values()
        end=-1
        disjoint=0
        for i in periods:
            if i>=end:
                disjoint+=1
                end=i+h
        political+=(f'The {t.n} tariff matches include {t.n_nonoverlap} non-overlapping 60-session continuations. '
                    f'On the {h}-session SPX clock, {disjoint} of {len(periods)} fit without overlap. ')
    L+=[f'- **Event clocks.** The Fed and ECB rows count the original instrument changes. Read the '
        '[restart and corridor sensitivity](../phase4/event_cautions.md) before attributing the moves to policy. '
        'Repeat inaugural addresses include consecutive terms. '+political+'Treat the political comparisons as narrative.','']
    return L


def signposts(read,main,info):
    q=read('early_conditions.csv')
    d=highlights(q,main)
    w=highlights(q,'EXTENDED')
    p=highlights(q,main,5,'Positive')
    u=highlights(q,'EXTENDED',5,'Positive')
    t=d.loc['reclaim']
    one=highlights(q,main,1).loc['up']
    a,b=d.loc['cp'],w.loc['cp']
    c=d.loc['carry']
    def med(z):
        return f'{pct(z.median_yes)} ({z.yes}) vs {pct(z.median_no)} ({z.no})'
    prompt='Does the bounce hold?' if main=='BOTH' else 'Does price finish above the short mean?'
    warning='a continuing decline' if main=='BOTH' else 'a negative ending'
    return ['## What would change the reading','',
       f'1. **{prompt}** The first close was higher in {ratio(one.yes_r,one.n_r)} rebounds and '
       f'{ratio(one.yes_fall,one.n_fall)} negative endings. By {date(info["first_five"])}, look for a close above the running '
       f'five-session mean. That happened in {ratio(t.yes_r,t.n_r)} rebounds versus {ratio(t.yes_fall,t.n_fall)} losses. '
       f'From session five onward, median change **above vs otherwise** was {med(t)}. Repeated closes below it and a fresh low '
       f'would shift the balance toward {warning}.',
       f'2. **Does funding ease?** Where the AA financial paper–bill gap narrowed by the fifth close, '
       f'the rest of the SPX move versus a flat or wider gap was {med(a)}. The wider date set gives {med(b)}. '
       'The gap also moves with bill scarcity. I would give greater weight to simultaneous cash-credit deterioration, '
       'a rising front end of the volatility curve and new equity lows.',
       f'3. **Does dollar pressure lift?** DXY lower with AUDJPY higher by day five coincided with remaining changes of '
       f'{med(c)}. The first count is small. A lone change in yields is ambiguous. The Treasury response in severe losses '
       'depends on the comparison set.',
       '',f'**A check against circular reasoning.** Even the five-day mean can repeat what SPX has just done. '
       f'Keeping only positive first weeks gives {med(p.loc["reclaim"])} for the original comparison and '
       f'{med(u.loc["reclaim"])} for the wider one. The ordering can reverse. [All first observations and denominators](early.md).','']


def daily_desk(read,main,info):
    now=read('diagnostic_now.csv').set_index('metric')
    c=read('diagnostic_summary.csv').set_index(['sample','metric'])
    state=read('technical_states.csv')
    active=state[state['sample'].eq(main)&state.current]
    tff=now.loc['tffSPX']
    L=['## The public desk cross-check','']
    if len(active):
        t=active.iloc[0]
        L.append(f'- **Tape.** SPX is {t.trend} {t.state} on the A58 reconstruction. '
           f'{disp(now.at["breadthshort","value"],0)} of nine equity indexes are above SMA5. '
           f'Among the {t.n} matching technical states in this sample, {t.rebound} ended flat or higher, '
           f'{t.continued} lower and {t.worse} much lower. The public TL1 momentum turns are [separate](desk_state.md).')
    def valid(tag):
        return pd.notna(now.at[tag,'value']) and pd.notna(now.at[tag,'reference'])
    ndx=now.loc['tffNDX']
    rank=[]
    for k,v in [('SPX',tff),('NDX',ndx)]:
        if valid('tff'+k):
            rank.append(f'{k} p{v.value:.1f} on {v.reference}')
    crowd=('Weekly leveraged net positions were '+', '.join(rank)+'. ' if rank else
           'No contemporaneous leveraged positioning observation. ')
    if len(rank)==2 and tff.reference==ndx.reference and min(tff.value,ndx.value)>=90:
        crowd+='High historical ranks weaken a crowded-short reading. Basis trades and hedges are included. '
    if valid('usd21'):
        crowd+=f'DXY moved {pct(now.at["usd21","value"])} over its own 21 sessions to {now.at["usd21","reference"]}. '
    if valid('usdres'):
        crowd+=(f'Over 21 shared observations to {now.at["usdres","reference"]}, the dollar residual against '
                f'earlier US two-year sensitivity was {num(now.at["usdres","value"])} pp.')
    L.append('- **Crowd and currency.** '+crowd.strip())
    stress=[]
    for k,text,unit,digits in [('term','VIX less VIX3M','points',2),('EBP3','The three-month change in the excess bond premium','bp',1),
                               ('SOFR_IORB','SOFR less IORB','bp',1)]:
        if valid(k):
            stress.append(f'{text} was {num(now.at[k,"value"],digits)} {unit} on {now.at[k,"reference"]}.')
        else:
            stress.append(f'{text} has no current reading.')
    L.append('- **Stress.** '+' '.join(stress)+' Separate a wider corporate risk premium from a breakdown in overnight funding.')
    def belongs(place):
        out=[]
        for k,labelled in [('usd21','the dollar’s 21-session move'),('rvpct','realised vol rank'),('tffSPX','SPX positioning'),
                           ('EBP3','the excess premium change'),('credit20','20-day HYG/LQD'),('ROW_US_EQ','foreign US equity transactions'),
                           ('JP_EQ_FLOW','weekly Japan equity flows'),('cpi_yoy','the earlier CPI vintage'),('rhondx252','SPX–NDX correlation')]:
            v=c.loc[main,k]
            if v.inside_iqr==place and min(v.n_r,v.n_fall)>=3:
                out.append(labelled)
        name='rebound' if place=='Rebound' else 'loss'
        if not out:
            return f'No selected reading sat exclusively in the {name} group’s middle half.'
        series=(', '.join(out[:-1])+' and ' if len(out)>1 else '')+out[-1]
        return f'Only the {name} group’s middle half contained today’s readings for '+series+'.'
    L+=['- **Current resemblance.** '+belongs('Rebound')+' '+belongs('Falling')+
        ' These comparisons share dates and cannot be added up. '
        '[See flows, country releases, seasonals, correlations, positioning, drivers and funding with sample counts](desk_balance.md).','']
    x=read('divergence_episodes.csv',1)
    v=x[x.latest&x.clock.eq('futures')]
    if len(v):
        r=v.iloc[0]
        is_hit=r.equity_sd<=-1.5 and min(r.gbpusd_sd,r.eurusd_sd)>=-.25
        L += [f'**Overnight premise.** For the {r.date} New York overnight window the aligned change was '
             f'{pct(r.equity_pct)} in ES, {pct(r.gbpusd_pct)} in GBPUSD and {pct(r.eurusd_pct)} in EURUSD. '
             +('This met' if is_hit else 'This did not meet')+
             ' the joint threshold. [Contract roll, US hours and all near misses](../phase1/divergence_now.md).','']
    return L


def calendar_note(read,info):
    s=read('seasonal_summary.csv')
    a=s[(s.asset=='SPX')&s.group.eq('both')].set_index('slice')
    yrs=read('seasonal_years.csv')
    n=yrs.loc[yrs.asset.eq('SPX'),'at_or_below_current_both'].sum()
    if a.empty or not info['to_first_month_end'] or max(info['prior_5'],info['prior_20'])>=0:
        return []
    r=a.loc['to_month_end']
    t=a.loc['to_next_month_end']
    u=a.loc['next_month']
    return [f'**Through {date(info["first_month_end"])} vs {month(info["through"])} itself.** '
        f'On [actual calendar anniversaries]({r.chart}) with both trailing declines, '
        f'{r.up}/{r.n} rose to the first month-end (median {pct(r.median_pct)}). In {month(info["through"])} alone '
        f'{u.up}/{u.n} rose (median {pct(u.median_pct)}). The full span gave {t.up}/{t.n} and {pct(t.median_pct)}. '
        f'Both raw loss sizes were matched on {n} anniversaries. The first and second periods can differ. '
        '[Seasonal detail](seasonal.md).','']


def distributions(sets,counts,main,ledger,clock,era):
    h=clock['sessions']
    pivot=counts.set_index(['sample','scenario'])
    first=pd.Timestamp(clock['first_month_end']).strftime('%d %b')
    days=clock['to_first_month_end']
    columns=[(n,'+'+str(n),'next_'+str(n)) for n in (1,5,10,20) if n<h and n!=days]
    if days:
        columns.append((days,first,'first_end'))
    columns.append((h,'+'+str(h),'final'))
    columns.sort()
    L=['## Three ways the path could develop','',
       'Medians in percent from the comparison close. The last column is the median lowest close relative to the start. '
       'These are separate point-in-time medians. No one line has to follow them.','',
       '|SPX outcome|n|'+'|'.join(c[1] for c in columns)+'|Low|','|---|'+'---:|'*(len(columns)+2)]
    for k in CASES:
        v=pivot.loc[main,k]
        title=f'[{TITLES[k]}](cases/{k}.png)' if v.n else TITLES[k]
        L.append(f'|{title}|{v.n}|'+
              '|'.join(pct(v[col]) for col in [c[2] for c in columns]+['min_pct'])+'|')
    z=pivot.loc[main,'All']
    L+=['',f'“Much worse” means down at least one horizon SD at the end, scaled using each episode’s preceding 60 daily changes. '
       f'Today that distance is **{clock["one_horizon_sd_pct"]:.2f}%**. A fixed 5% loss instead puts {z.severe_5pct} '
       f'of {z.n} in the severe group. Along the way {z.trough_severe} crossed the local threshold and '
       f'{z.dipped_then_recovered} of those finished flat or higher. '
       'Flat endings count with rebounds. The historical counts are neither odds nor performance estimates.','']
    for k in CASES:
        v=pivot.loc[main,k]
        example=ledger[ledger.scenario.eq(k)]
        if not len(example):
            continue
        ex=example.iloc[0]
        L.append(f'- **{TITLES[k]}.** The closest 20-session lead in this group ended {linked(ex,"case_chart")} '
           f'and subsequently moved {pct(ex.final)}. The group’s middle half finished between {pct(v.q25)} and '
           f'{pct(v.q75)}. The median low came at session {disp(v.min_session,1).removesuffix(".0")}. '
           f'{v.green_first_week} of {v.n} were higher after a week.')
    selection=('The loss screens start from every qualifying daily SPX close and take the first date at least 60 sessions '
               'after the last retained date. The dual screen applies all four cutoffs before spacing.' if main=='BOTH'
               else 'There is no joint loss sample. The subset with both signs down refers only to past price changes.')
    L+=['','**Why the denominator matters.** The first two sets start from selected historical charts, states and clocks. '
        +selection+' Each row is separate.','',
        f'|Comparison|n|Flat/up|Down|Worse|Median +5|Median +{h}|Median low|',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for key in ('CORE','EXTENDED','EXTENDED_WEAK','DROP','SHOCK','BOTH','BOTH_VIX','BOTH_L20'):
        if key not in sets:
            continue
        v=pivot.loc[key,'All']
        name={'BOTH_VIX':f'Both from {date(era)}','BOTH_L20':'Both · last 20 years'}.get(key,label(key))
        if not key.endswith(('_VIX','_L20')):
            name=f'[{name}](scenarios.html#{key}-1)'
        L.append(f'|{name}|{v.n}|{v.rebound}|{v.keep_falling}|{v.much_worse}|{pct(v.next_5)}|{pct(v.final)}|{pct(v.min_pct)}|')
    core=sets['CORE']
    overlap=(f'Of {len(core)} reference dates, {int((core.meets_raw&core.meets_scaled).sum())} '
             'satisfied both the raw and volatility-adjusted loss requirements. ' if main=='BOTH' else '')
    span=f'The {first} column applies {days} historical sessions. ' if days else ''
    L+=['',overlap+span+f'The {clock["sessions"]}-session endpoint corresponds to {date(clock["through"])}. '
        '[All family counts, calendar sensitivity, exclusions and dated charts](daily_evidence.md).','']
    return L


def build(work,out,cutoff):
    read=file(out)
    info,y,sets,counts,ledger,z,monthly,era=evidence(work,out)
    if pd.Timestamp(info['as_of_utc'])!=cutoff:
        raise ValueError('Synthesis cutoff mismatch')
    compare_dates.build(out)
    sums=read('scenario_summary.csv')
    main=keyset(sets)
    base=counts[counts.scenario.eq('All')].set_index('sample')
    v=base.loc[main]
    modern=base.loc[main+'_VIX'] if main+'_VIX' in base.index else None
    dual=main=='BOTH'
    labelset=('earlier declines matching both the five- and 20-session losses, in raw percentages and in volatility units' if dual else
              'distinct comparison dates in '+label(main))
    L=[f'# Risk assets through {date(info["through"])}','',
       lead(v,modern,info,dual),'',
       f'- **Start with the size of the move.** Through the {date(info["spx_close"])} close, SPX changed '
       f'{pct(info["prior_5"])} in five sessions and {pct(info["prior_20"])} in 20. It stood {pct(info["from_252_high"])} '
        f'from its 252-session high. Of {v.n} {labelset}, {v.rebound} finished flat or higher after {info["sessions"]} sessions. '
       f'The overall median was {pct(v.final)}. The median low before then was {pct(v.min_pct)}.']
    if modern is not None:
        L+=[f'- **Give recent history its own weight.** From the first VIX observation on {date(era)}, '
           f'{modern.rebound} of {modern.n} finished flat or higher. The median was {pct(modern.final)}. '
           f'{modern.keep_falling} had smaller losses and {modern.much_worse} had severe losses. '
           'The VIX history defines the split, so the date is independent of the forward return.']
    if not dual:
        L+=['- **Reading the groups.** “Rebound” means a flat or positive ending and “keep falling” a smaller loss. '
            'They name the endings in the historical tables. The present lead-in need not have fallen.']
    if dual:
        L+=['- **What would change the view.** A failure to recover the five-session mean by '
            f'{date(info["first_five"])}, new closing lows and a widening paper–bill gap would make the loss paths more relevant. '
            'A durable recovery would be easier to credit if dollar pressure also eased. [First-week comparisons](early.md).']
    L+=['',f'Public snapshot at {cutoff:%d %b %Y, %H:%M UTC}. No backtest or forecast probabilities. '
        '[Offline phone edition](brief.html) · [All dated scenarios](scenarios.html) · [Monthly evidence](monthly_evidence.md) · '
        '[Desk indicators](desk_balance.md) · [Cross-market atlas](companions.md)','']
    L+=calendar_note(read,info)
    L+=distributions(sets,counts,main,ledger,info,era)
    L+=['![The first five by distance](cases/All.png)','',
        'The chart orders the last 20 sessions within this sample by volatility-adjusted distance. '
        'Colours identify past dates. [Every path in distance order](case_paths.html#All-1) · '
        '[Line numbers and outcomes](case_dates.csv).','']
    L+=case_pair(ledger,read,info)
    L+=signposts(read,main,info)
    L+=daily_desk(read,main,info)
    L+=lens_notes(read,out,info,sets,sums,z,monthly)
    L+=companions(read,main)
    L+=['## Scope','',
        'The directional judgment concerns the current comparison only. This exercise does not measure selection skill. '
        'Markets have changed, company cases include hindsight, and economic data can be revised. Session counts '
        'refer to observed closes. Missing or late inputs reduce the evidence. '
        'The [methods and source limits](../study.md) identify the remaining gaps.','']
    cross_balance(read,out,counts,main,info,sets)
    (out/'synthesis.md').write_text('\n'.join(L))
    print('Synthesis',out/'synthesis.md',label(main),fmt_n(v),len(z),'monthly references')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('--output',type=Path,default=Path(__file__).resolve().parents[1]/'phase5')
    a=p.parse_args()
    build(a.work,a.output,pd.Timestamp((a.work/'core/as_of.txt').read_text().strip()))
