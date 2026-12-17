"""Market paths, state trajectories and desk-facing tables for phase three."""
from __future__ import annotations
import argparse
from pathlib import Path
import shutil
import numpy as np
import pandas as pd

from archives import serial,stamp
from atlas import table
import chartbook
from macro_state import PRE,POST,SPACING,DESIGNS,compute
from monthly_paths import markets,fmt,Monthly

H=(1,3,6)
CHART='macro_paths.html'
STATE='macro_signatures.html'
UNITS={'%':'Move from match (%)','bp':'Change from match (bp)','turns':'Change in multiple','vol pts':'Change in volatility points'}


def getpaths(picked,markets,output):
    records=[]
    missing=[]
    book=[]
    primary={}
    for name,group in picked.groupby('panel',sort=False):
        title=DESIGNS[name][0]
        shown=[]
        for code,source in markets.items():
            now=source.path(pre=PRE)
            if now is None:
                missing.append(dict(panel=name,asset=code,rank='all',reason='no complete current path'))
                continue
            past=[]
            key=name+'-'+code
            for r in group.itertuples():
                j=serial(r.month)
                reason=''
                episode=None
                if j+POST>=source.last-PRE:
                    reason='touches the current chart'
                else:
                    episode=source.path(j,pre=PRE,post=POST,label='#'+str(r.rank),note=r.backdrop)
                    if episode is None:
                        reason='incomplete historical path'
                if reason:
                    missing.append(dict(panel=name,asset=code,rank=r.rank,month=r.month,reason=reason))
                    continue
                past.append(episode.line)
                records.append(dict(panel=name,rank=r.rank,month=r.month,distance=r.distance,**episode.summary(H),
                    chart=key,slot=len(past),figure=CHART+'#'+key,backdrop=r.backdrop))
            if not past:
                continue
            p=chartbook.page(key,f'{source.label} · {name}',
                f'{len(past)} of {len(group)} months have a complete path. {title}.',UNITS[source.unit],
                now.line,past,clock='Months from the state match',category='Macro · '+name,
                description=title+' · '+source.convention+'. Slots keep the original state rank.',
                foot=f'{source.convention}. Each history continues six months. '
                     'The curves show outcomes in the named market. The comparison uses only the state at the match.')
            book.append(p)
            if code in ('SPX','SHILLER'):
                shown.append((len(past),code,p))
            if name=='FULL' and code in ('NDX','SOX','N225','HSI','US10Y','GZ_SPREAD','DXY','WTI','EEM'):
                chartbook.png(p,output/'charts'/(key+'.png'))
        # Use one US equity basis throughout a panel. Prefer complete
        # coverage, then SPX for ties. Preserve the original state ranks.
        if shown:
            _,primary[name],p=max(shown,key=lambda item:(item[0],item[1]=='SPX'))
            chartbook.png(p,output/'charts'/(p['key']+'.png'))
        else:
            primary[name]=''
    if not records:
        raise ValueError('No usable market history for the selected macro states')
    chartbook.save_book(output/CHART,'Macro state · market paths',pages=book)
    chartbook.write_index(output/'chart_map.csv',book,CHART)
    y=pd.DataFrame(records)
    table(y,output/'outcomes.csv','%.12g')
    table(pd.DataFrame(missing),output/'unavailable.csv')
    groups=[]
    for (panel,asset),s in y.groupby(['panel','asset'],sort=False):
        for h in H:
            z=s[f'next_{h}m']
            groups.append(dict(panel=panel,asset=asset,horizon_months=h,unit=s.unit.iloc[0],
                n=len(z),up=(z>0).sum(),down=(z<0).sum(),flat=(z==0).sum(),median=z.median(),
                low=z.min(),high=z.max(),lower_quartile=z.quantile(.25),upper_quartile=z.quantile(.75),
                median_trough=s[f'min_{h}m'].median(),median_peak=s[f'max_{h}m'].median(),figure=s.figure.iloc[0]))
    table(pd.DataFrame(groups),output/'distributions.csv','%.12g')
    return y,primary,len(book)


def signatures(picked,X,dates,features,output):
    """The second book plots the actual conditioning series, in differences."""
    pages=[]
    missing=[]
    for name,group in picked.groupby('panel',sort=False):
        for f in features.loc[features.panel==name].itertuples():
            unit={'%':'pp','x':'turns','pctile':'percentile pts'}.get(f.unit,f.unit)
            src=Monthly(f.feature,f.field,unit,X[f.feature],{j:d.date().isoformat() for j,d in dates.items()},
                        'State on calendar date · '+f.method)
            now=src.path(int(X.index[-1]),pre=PRE,min_pre=1,allow_gaps=True)
            if now is None:
                continue
            old=[]
            for r in group.itertuples():
                j=serial(r.month)
                # Missing reference observations stay missing. Shorten the
                # displayed range only to reach a known first/last value.
                for h in range(POST,0,-1):
                    seg=src.path(j,pre=PRE,post=h,min_pre=1,label='#'+str(r.rank),allow_gaps=True)
                    if seg is not None:
                        old.append(seg.line)
                        break
                if seg is None:
                    missing.append(dict(panel=name,feature=f.feature,rank=r.rank,month=r.month,
                                        reason='No preceding or following measurement'))
            if not old:
                continue
            key=name+'-'+f.feature
            title=f.field
            p=chartbook.page(key,title,f'{DESIGNS[name][0]}. Current reading {fmt(f.observation,f.unit,False)}.',
                'Change from match ('+unit+')',now.line,old,clock='Months from the state match',
                category='State · '+name,description=f.method,
                foot='Month-end information set. Gaps remain open. Dates identify the state comparison, '
                     'not the reference period of each individual statistic.')
            pages.append(p)
            if (name=='FULL' and f.feature in ('cape','eps','tips','delta_fed','cpi','oil')) or (
                    name=='CORPORATE' and f.feature=='ebp'):
                chartbook.png(p,output/'charts'/('state-'+key+'.png'))
    chartbook.save_book(output/STATE,'Macro state · what matched',pages=pages)
    chartbook.write_index(output/'signature_map.csv',pages,STATE)
    table(pd.DataFrame(missing,columns=['panel','feature','rank','month','reason']),output/'signature_gaps.csv')
    return len(pages)


def summary(outcomes,panel,key,h=3):
    g=outcomes[(outcomes.panel==panel)&(outcomes.asset==key)]
    if g.empty:
        return '—'
    x=g[f'next_{h}m']
    u=g.unit.iloc[0]
    return f'{(x>0).sum()}/{len(g)} up, median {fmt(x.median(),u)} ({fmt(x.min(),u)} to {fmt(x.max(),u)})'


def report(cutoff,out,data,markets):
    picked,detail,design,current,X,dates=data
    y,primary,count=getpaths(picked,markets,out)
    count_state=signatures(picked,X,dates,current,out)
    def distribution(name,sym,h):
        a=y[(y.panel==name)&(y.asset==sym)]
        if not len(a):
            return '—'
        z=a[f'next_{h}m']
        return f'{fmt(z.median(),a.unit.iloc[0])} · {(z>0).sum()}/{len(z)}'
    def row(panel):
        return picked[picked.panel==panel]
    def first(panel):
        return row(panel).month.iloc[0] if len(row(panel)) else 'unavailable'
    def earliest(panel):
        return design.loc[design.panel==panel].iloc[0]
    f=current.loc[current.panel=='FULL'].set_index('feature')
    main=row('FULL')
    broad=primary.get('FULL','')
    us_name={'SPX':'SPX','SHILLER':'Shiller composite','':'US equities'}[broad]
    def links(items):
        return ' · '.join(f'[{text}](charts/{key}.png)' for key,text in items
                          if (out/'charts'/(key+'.png')).is_file())
    lines=['# Which months had a similar economy?', '']
    if len(main):
        r=main.iloc[0]
        d=detail[(detail.panel=='FULL')&(detail['rank']==1)].set_index('feature')
        z=d.sort_values('share_pct',ascending=False).iloc[:2]
        combo=' and '.join(z.field)
        n=int(((y.panel=='FULL')&(y.asset==broad)).sum())
        lead=f'**{r.month} is the closest full-state comparison.**'
        if broad:
            sample=(f'the {n} matched months' if n==len(main) else
                    f'the {n} of {len(main)} matches with a complete {us_name} path')
            lead+=(f' In {sample}, {us_name} at +1 month was {summary(y,"FULL",broad,1)}. '
                   f'By +3 months it was {summary(y,"FULL",broad,3)}.')
        else:
            lead+=' The matched dates lack a complete broad US equity path.'
        ndx=summary(y,'FULL','NDX',3)
        if ndx!='—':
            lead+=f' For the Nasdaq 100 over three months the result was {ndx}.'
        lines.extend([lead,'',
            f'**What does not fit** · {combo} account for {z.share_pct.sum():.0f}% of the squared distance to '
            f'{r.month}. The 10Y real yield and CAPE sit at percentiles {f.at["tips","percentile"]:.1f} and '
            f'{f.at["cape","percentile"]:.1f} of the {earliest("FULL").comparable} complete comparison months. '
            'A close rank can still leave a large economic difference.',''])
    else:
        missing=', '.join(f.loc[f.observation.isna(),'field'])
        lines+=[f'**The full comparison is unavailable.** Current inputs missing for {missing}. '
                'The other panels keep their original fields. See [panels.csv](panels.csv).','']
    a=set(main.month)
    if a and all(len(row(p)) for p in ('EX_VAL','RANK','RELEASE','INDUSTRY','LONG')):
        comparison=(f'**Changing the comparison** · Omitting earnings and CAPE retains {len(a&set(row("EX_VAL").month))} '
            f'of {len(a)} dates. Comparing percentile gaps retains {len(a&set(row("RANK").month))}. '
            f'Using first-edition activity, unemployment and prices puts {first("RELEASE")} first. '
            f'The longer industrial-cycle comparison starts with {first("INDUSTRY")}, and the longer '
            f'inflation and valuation comparison starts with {first("LONG")}.')
    else:
        available=[f'{g.label} · {first(g.panel)}' for g in design.itertuples() if g.selected and g.panel!='FULL']
        comparison='**Closest available comparisons**\n\n'+'\n'.join('- '+line for line in available) if available else ''
    lines += [comparison,'',
        f'[Market overlays]({CHART}) · [State variable overlays]({STATE}) · '
        '[The two nearest states in economic units](macro_contrast.md) · [Selected months and backdrops](months.csv) · [Each mismatch](differences.csv) · [Every forward move](outcomes.csv) · '
        '[Distributions](distributions.csv) · [Search all months](search.csv.gz)','',
        f'The cutoff is {cutoff:%d %B %Y, %H:%M UTC}. The last point on the current line is either the latest traded close '
        'or the last available reference month. The live month is partial. Earlier matches are calendar month-ends, '
        'independent of season. The historical prices continue for six months.','']
    # An early-month refresh can precede publication of the target reference.
    delays={'ip':2,'jobless':1,'long':1,'cape':1,'eps':3,'ey':3,'gz':1,'ebp':1,'cp_rank':1}
    delayed=[f'{b.field} ({b.reference[:7]})' for b in current.drop_duplicates('feature').itertuples()
             if b.feature in delays and pd.notna(b.reference) and b.reference
             and serial(cutoff)-serial(b.reference)>delays[b.feature]]
    if delayed:
        lines+=['The current comparison uses older observations for '+', '.join(delayed)+'. '
                'Only the current partial month may use an observation up to two months older than the usual reference. '
                'Gaps within the series remain missing.','']
    rate_refs=current.loc[current.feature.eq('effr'),'reference'].dropna()
    if len(rate_refs) and serial(cutoff)-serial(rate_refs.iloc[0])>2:
        lines+=[f'The latest eligible effective funds average is for {rate_refs.iloc[0][:7]}. '
                'The six-month change compares it with the average six reference months earlier.','']
    carried=[f'{b.field} ({b.reference})' for b in current.drop_duplicates('feature').itertuples()
             if b.feature in ('tips','slope','paper','usd','oil') and pd.notna(b.reference)
             and b.reference and serial(b.reference)<serial(cutoff)]
    if carried:
        lines+=['Before the first new monthly quote, the state retains recent closes for '+', '.join(carried)+'. '
                'The limit is seven calendar days, or ten for commercial paper. Market charts stop at the actual quote.','']
    if 'timing proxy' in f.at['cpi','method']:
        lines+=[f.at['cpi','method']+' The six-month change uses the same inflation series. '
                'The first-edition comparison instead uses OECD prices for both fields.','']
    if len(main):
        if broad:
            lines+=[f'![Full macro state and US stocks](charts/FULL-{broad}.png)','']
        convention=('US composite moves use monthly average prices. Other markets use their stated observation basis.'
                    if broad=='SHILLER' else 'Each column measures the change from the close in the matched month.')
        lines+=['## Same inputs, different outcomes','',
            f'{convention} A trough includes the starting close. '
            'The final column shows the two largest contributors to the mismatch at that date.','',
            f'|Month|Distance|{us_name} +1|+3|+6|6m trough|NDX +3|US 10Y +3|Largest gaps|',
            '|---|---:|---:|---:|---:|---:|---:|---:|---|']
        for r in main.itertuples():
            q=y[(y.panel=='FULL')&(y['rank']==r.rank)].set_index('asset')
            def display(sym,v):
                return fmt(q.at[sym,v],q.at[sym,'unit']) if sym in q.index else '—'
            date=f'[{r.month}]({CHART}#FULL-{broad})' if broad in q.index else r.month
            lines.append(f'|{date}|{r.distance:.3f}|'+
                '|'.join(display(broad,s) for s in ('next_1m','next_3m','next_6m','min_6m'))+
                '|'+display('NDX','next_3m')+'|'+display('US10Y','next_3m')+
                f'|{f.at[r.worst,"field"]}, {f.at[r.second,"field"]}|')
        comparison=y[(y.panel=='FULL')&(y.asset==broad)]
        extrema=''
        if len(comparison)>1:
            low=comparison.nsmallest(1,'next_3m').iloc[0]
            high=comparison.nlargest(1,'next_3m').iloc[0]
            extrema=(f'Across this set the largest three-month difference is between {low.month} '
                     f'({fmt(low.next_3m)}) and {high.month} ({fmt(high.next_3m)}). ')
        lines+=['',extrema+
            'The label on a match describes the policy and business cycle around it. Landmarks marked “later” are subsequent events, included only as retrospective context. '
            'It cannot establish what caused the move.','',
            '## What made the first month similar?','',
            'The reference column identifies the latest input. A percentile compares it with the eligible full-state months. '
            'The final column gives that field’s contribution to squared distance.','',
            f'|Input|Reference|Now|Percentile|{first("FULL")}|Gap share|','|---|---|---:|---:|---:|---:|']
        for k,b in f.iterrows():
            lines.append(f'|[{b.field}]({STATE}#FULL-{k})|{b.reference}|{fmt(b.observation,b.unit,False)}|'
                f'{b.percentile:.0f}|{fmt(d.at[k,"historical"],b.unit,False)}|{d.at[k,"share_pct"]:.1f}%|')
        lines+=['',links([('state-FULL-'+key,text) for key,text in (
            ('cape','CAPE'),('eps','Earnings'),('tips','Real rates'),('delta_fed','Fed direction'),
            ('cpi','Inflation'),('oil','Oil'))]),'',
            '## Other markets on the same dates','',
            'Medians in local market units. The second number counts positive changes. A higher yield or wider spread counts as up. '
            'No replacement month is inserted when coverage is shorter.','',
            '|Market|+1 month|+3 months|+6 months|Range at +3|','|---|---:|---:|---:|---|']
        for asset in ('NDX','SOX','SPXEW','RUT','BKX','N225','HSI','TAIEX','KOSPI','EEM','SX5E','DAX','DXY',
                      'USDJPY','AUDUSD','US10Y','US2Y10Y','GZ_SPREAD','EBP','CP_BILL','VIX','WTI','GOLD_FUT','COPPER'):
            g=y[(y.panel=='FULL')&(y.asset==asset)]
            if len(g):
                q=g.next_3m
                u=g.unit.iloc[0]
                lines.append(f'|[{g.series.iloc[0]}]({CHART}#FULL-{asset})|'+
                    '|'.join(distribution('FULL',asset,h) for h in H)+f'|{fmt(q.min(),u)} to {fmt(q.max(),u)}|')
        lines+=['',links([('FULL-'+key,text) for key,text in (
            ('NDX','Nasdaq'),('SOX','Semiconductors'),('N225','Japan'),('HSI','Hong Kong'),
            ('US10Y','10Y'),('GZ_SPREAD','Corporate spread')) if key in set(y.loc[y.panel.eq('FULL'),'asset'])]),'']
    lines+=['## How the dates change with the information set','',
        'All rows show price changes from the matched month in the named US stock series. The first date is the nearest, '
        'followed by the other four in distance order. Click a name for its dated chart. SPX uses the last close. SHILLER uses monthly averages.','',
        '|Comparison|First eligible state|Eligible|Ranked dates|Series|+1 median and up|+3|+6|',
        '|---|---|---:|---|---|---:|---:|---:|']
    for g in design.itertuples():
        if not g.selected:
            lines.append(f'|{g.label}|{g.first_complete}|{g.comparable}|Unavailable · {g.missing_today}|—|—|—|—|')
            continue
        k=primary[g.panel]
        if not k:
            lines.append(f'|{g.label}|{g.first_complete}|{g.comparable}|'+', '.join(row(g.panel).month)
                         +'|No US path|—|—|—|')
            continue
        lines.append(f'|[{g.label}](charts/{g.panel}-{k}.png)|{g.first_complete}|{g.comparable}|'
                     +', '.join(row(g.panel).month)+f'|{k}|'+
                     '|'.join(distribution(g.panel,k,h) for h in H)+'|')
    corporate=('[corporate comparison](charts/state-CORPORATE-ebp.png)'
               if len(row('CORPORATE')) and (out/'charts/state-CORPORATE-ebp.png').is_file()
               else 'corporate comparison')
    lines+=['',f'The {len(picked)} selections in these comparisons reduce to {picked.month.nunique()} distinct months. '
        'Adjacent months and reused episodes make even that count too large as a measure of independent evidence. '
        'The two oldest subsets deliberately explore earlier markets. Their distances use the full historical scales of their parent rows.','',
        '## Interpretation and construction','',
        f'- Compare each month since {stamp(X.index[0])[:7]}. A missing feature removes that month from the relevant comparison. '
        'The search table records every missing field, era exclusion and overlap. The shortest description uses only the long yield '
        'and earnings yield. Comparable full histories start much later.',
        f'- Standardize each historical-minus-current difference by its eligible interquartile range divided by 1.349. '
        'Use the population standard deviation if that range vanishes. Average squared gaps inside each economic block, average blocks equally, '
        'then take the square root. Fields, units, scales and weights appear in [the current state](state_now.csv). '
        'The percentile comparison uses empirical midranks between zero and one. Round 2s10s to nine decimal places in bp to preserve ties when subtracting yields. Distances across different inputs and metrics are not comparable.',
        f'- Rank ascending, favor the earlier month on a tie and keep endpoints at least {SPACING} months apart. '
        'The matched month plus the six-month continuation must precede the first point of the current twelve-month path, '
        'including the last completed Shiller reference month. Apply an additional exclusion to older reporting calendars. '
        'Spacing limits repetition. The paths themselves can share observations.',
        '- The partial month uses the most recent eligible close. For six-month market changes, compare with the last close on or before the same day '
        'six months earlier. Earlier month-ends compare with month-ends. Maturities, local holidays and the age of a release differ. '
        'The ordinary monthly path uses the last observed close, at least ten observations and at most seven days of staleness. '
        'H.15 daily quotes use observation dates. Their historical release times remain uncertain. The paper comparison allows five observations and ten days. The current partial month has no minimum count.',
        '- US and G7 leading indicators use the first OECD edition in the C01 or equivalent release ledger. The first-edition label applies to activity, prices and labour only. The panel uses OECD '
        'production, prices and the unemployment gap. The main panel uses the latest revised production with two months of lag, unemployment with one, '
        'and BLS non-seasonally-adjusted CPI with the C01 release clock where available. A missing comparison base stays missing. For corrected CPI releases, recover the first reading from the C01 six-month change plus the original six-month base until the correction. '
        'Shiller supplies an older price index before the official sample.',
        '- Policy is the effective Fed target or upper bound, and its six-month change. The long postwar panel uses monthly effective funds and 10Y less '
        '3M bill with a full intervening month. TIPS are observed real yields. Older real-rate comparisons subtract trailing inflation from the nominal long yield. '
        'CAPE has a one-month lag. Earnings and earnings yield have three months. Historical earnings include interpolation. The fiscal balance '
        'uses the [Treasury release proxy and GDP rule](fiscal_sources.md).',
        '- The short credit measure compares AA financial paper with bills. The industrial and postwar histories use the percentile of the historical '
        'paper premium versus the previous sixty months, at least 59 present, with a one-month lag. [Instrument changes](credit_segments.csv) can affect the rank. '
        f'The {corporate} adds a corporate spread and the excess bond premium within the credit block. '
        'These are monthly, revised staff estimates with a one-month lag, from the Board of Governors, '
        '[Favara, Gilchrist, Lewis and Zakrajšek](https://doi.org/10.17016/2380-7172.1836).',
        '- The history before production is the inflation and valuation panel restricted to dates before 12-month industrial growth first enters. '
        'The pre-funds comparison similarly restricts the industry panel. Both apply the same scaling as the unrestricted comparison. '
        'Revised inputs, approximate lags and retrospective backdrop labels make these descriptive comparisons.',
        '- Path moves are local percentages, yield or spread basis points, multiple turns or volatility points. No currency conversion. '
        'The SD columns divide each change by the sample standard deviation of the preceding twelve monthly changes at the match. '
        'A trough or high is relative to the anchor. Drawdown and run-up use ordered peak–trough pairs. '
        'A missing continuation removes only that market, preserving original rank.','',
        f'The books contain {count:,} market overlays and {count_state:,} state overlays. Download each HTML and open locally. '
        'Each line shows its starting date and date of comparison. The chart map rank is a display slot. The label and the rank in the outcomes table keep the original state rank even if a market is missing. The state book charts changes in the inputs available to the reconstruction, '
        'which may differ from the dates they describe. Blank intervals mark absent measurements.','',
        '[Independent audit](checks.csv) · [Search scope](panels.csv) · [Market chart map](chart_map.csv) · [State chart map](signature_map.csv) · '
        '[Gaps by market](unavailable.csv) · [State gaps](signature_gaps.csv) · [Published inputs](release_sources.csv) · '
        '[Release coverage](release_coverage.csv) · [Additional credit and CPI data](macro_inputs.csv) · '
        '[Input receipts](macro_sources.csv) · [Long history sources](../phase2/history.md) · [Money market sources](../phase5/funding.md)','']
    (out/'macro_state.md').write_text('\n'.join(lines))
    print('Phase 3',len(picked),'selections',len(y),'market legs',count,'market charts',count_state,'state charts')


def build(work,output,cutoff):
    output.mkdir(parents=True,exist_ok=True)
    mk=markets(work,cutoff)
    data=compute(work,output,cutoff,mk)
    for src,dst in [('cp_gov_segments','credit_segments'),('metadata','macro_inputs'),('sources','macro_sources')]:
        shutil.copyfile(work/'history/macro_extra'/(src+'.csv'),output/(dst+'.csv'))
    report(cutoff,output,data,mk)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('--output',type=Path,default=Path(__file__).resolve().parents[1]/'phase3')
    args=p.parse_args()
    stamp_now=pd.Timestamp((args.work/'core/as_of.txt').read_text().strip())
    build(args.work,args.output,stamp_now)
