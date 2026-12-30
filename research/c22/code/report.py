"""Render human-readable tables, release watchlist and the C20-style research feed."""
from pathlib import Path

import pandas as pd
import numpy as np

from design import RULES, NAMES, ROOT, CUTOFF, audit
from replay import read
from run_lean import ORDER, dumps, write_snapshot

LABEL={'cleveland':'Cleveland','atlanta':'Atlanta GDPNow','new_york':'NY Fed','pressure':'Price pressures',
       'carry':'Prior unrounded core','joint':'CPI and PPI news','cpi':'CPI news','food':'Prior food',
       'gas':'Seasonally adjusted gasoline','gas_unadjusted':'Raw gasoline','repeat':'Repeat prior surprise',
       'unbiased':'No adjustment','cleveland_day26':'Cleveland on day 26','atlanta_day26':'Atlanta on day 26',
       'pressure_revised':'Pressures, later vintage','carry_revised':'Prior core, later vintage',
       'food_revised':'Food, later vintage'}
SHORT={'headline_m':'Headline m/m','headline_y':'Headline y/y','core_m':'Core CPI m/m','core_y':'Core CPI y/y',
       'pce_m':'Core PCE m/m','pce_y':'Core PCE y/y','gdp':'Advance GDP'}
ASSETS=['US 2y','US 10y','DXY','USDJPY','S&P 500']


def ratio(s):
    return f'{s.hits}/{s.n}' if s.n else '—'


def fmt(x,n=4):
    return '—' if pd.isna(x) else f'{x:.{n}f}'


def delta(x,n=4):
    if pd.isna(x):
        return '—'
    return f'{x:+.{n}f}'.replace('-', '−') if abs(x)>=.5*10**(-n) else '0'


def line(*x):
    return '| '+' | '.join(map(str,x))+' |'


def table(*header):
    return [line(*header),line(*['---']*len(header))]


def why(model,g,a,b):
    messages=[]
    if model.endswith('_revised'):
        messages.append('Later data only.')
    if model.endswith('_day26'):
        messages.append('Final poll proxy.')
    if model=='gas_unadjusted':
        messages.append('Fuel audit only.')
    if g.grade=='D':
        messages.append('More wrong signs than hits.')
    if min(a.n,b.n)<5 or a.n+b.n<20:
        messages.append('Too few calls for promotion.')
    parts=[k for k,r in [('2010–18',a),('2019–26',b)] if r.n and not r.gain>0]
    if parts:
        messages.append('No MAE gain in '+('either half' if len(parts)==2 else parts[0])+'.')
    if g.q>.10:
        messages.append('Fails pooled placebo.')
    return ' '.join(messages)


def scorecard():
    scores=read('scores').query('benchmark=="consensus"').set_index(['release','model','run','part'])
    grades=read('grades').query('benchmark=="consensus"').set_index(['release','model'])
    dirs=read('directions').query('benchmark=="consensus" and run=="all" and part=="full"').set_index(['release','model','side'])
    cards=[]
    lines=['# C22 · Survey scorecard','',
     '**No reference clears both tests.** This appendix accounts for every frozen rule, including those that failed. [Return to verdict](verdict.md).','',
     'All fractions are correct calls over calls, retaining exact prints in the denominator. Big shows right and wrong counts for errors of at least one past survey SD. MAE is the poll error followed by the adjusted error over every eligible release, in percentage points. Δ is poll MAE less adjusted MAE. Positive values favour the rule. Exclusion reruns training and scoring. Bold marks the designated reference. The second table gives the split results and reasons for withholding each signal.','',
     'A needs positive Δ in both halves and q ≤ 0.10. B clears one. C is descriptive, including sparse evidence. D has more wrong calls than hits. See [full scores](tables/scores.csv), [direction and matched controls](tables/directions.csv), [annual results](tables/by_year.csv), [probability calibration](tables/calibration.csv) and [joint placebo family](tables/placebo.csv).']
    baselines=[]
    for k in ORDER:
        rules=RULES[k]
        c=scores.loc[k,'unbiased','all','full']
        lines+=['','## '+NAMES[k],'',
            f'With the past-error scale available, {c.above} prints were above, {c.below} below and {c.exact} on the survey. Leaving the survey unchanged gives MAE {c.mae_base:.4f} across {c.eligible} dates. Each row below uses its own matched dates.','']
        lines+=table('Rule','Grade · q','Eligible','Above','Below','Right / calls','Wrong · exact','Big R · W','MAE poll → rule')
        models=[r.name for r in rules]+['repeat',rules[0].name+'_day26']+[audit(r).name for r in rules if audit(r)]
        sub=table('Rule','2010–18','Δ early','2019–26','Δ late','Ex 2020–21','Δ ex','Reason to withhold')
        for m in models:
            full,a,b=(scores.loc[k,m,'all',part] for part in ('full','first','second'))
            e=scores.loc[k,m,'ex2020_21','full']
            g=grades.loc[k,m]
            both,up,down=(dirs.loc[k,m,j] for j in (0,1,-1))
            tag=LABEL[m]
            if m==rules[0].name:
                tag=f'**{tag}**'
            reason=why(m,g,a,b)
            lines.append(line(tag,g.grade+' · '+fmt(g.q,3),full.eligible,ratio(up),ratio(down),ratio(full),
                              f'{full.wrong} · {full.ties}',f'{full.big_right} · {full.big_wrong}',
                              f'{fmt(full.mae_base)} → {fmt(full.mae_adjusted)}'))
            sub.append(line(tag,ratio(a),delta(a.gain),ratio(b),delta(b.gain),ratio(e),delta(e.gain),reason))
            if m in [r.name for r in rules]:
                baselines.append(line(SHORT[k],LABEL[m],full.n,full.hits,both.always_above,both.always_below,both.exact,
                            f'{both.repeat_hits}/{both.repeat_n}',f'{both.model_hits_both_active}/{both.repeat_n}',
                            f'{fmt(both.mae_poll)} / {fmt(both.mae_rule)} / {fmt(both.repeat_mae_on_rule_dates)}'))
                cards.append(dict(topic=NAMES[k]+' · '+LABEL[m],
                   headline=f'{LABEL[m]} got {ratio(full)} right, {ratio(up)} above and {ratio(down)} below. MAE moved from {fmt(full.mae_base)} to {fmt(full.mae_adjusted)} on {full.eligible} eligible dates.',
                   n=int(full.n),base_rate=f'On the same calls, {both.always_above} above, {both.always_below} below and {both.exact} on the poll.',
                   caveat=f'Right counts were {ratio(a)} through 2018 and {ratio(b)} later. Excluding 2020–21 gives {ratio(e)}. No current poll in the checked feeds.',
                   assets=ASSETS,as_of=CUTOFF,grade=g.grade,why_rejected=reason+' Pooled q '+fmt(g.q,4)+'.'))
        lines+=['']+sub
    lines+=['','## Controls on identical dates','',
        'Always above, always below and exact are counts on the rule’s active dates. The repeat and paired-rule fractions use just those dates when both issued a call. MAEs in the last column use all dates when the candidate called. Repeat falls back to the survey when silent. Constant directions have no invented magnitude.','']
    lines+=table('Target','Rule','Calls','Right','Always above','Always below','Exact','Repeat','Paired rule','MAE poll / rule / repeat')+baselines
    lines+=['','## Every lost edge','',
        'Listed when an early advantage in hits over wrong signs disappeared, a positive MAE saving disappeared or calls ceased. For both sides together Δ is on all eligible dates, by side it is on calls. Separate halves use release year. Each range is the first and last call. [Every call date by outcome](tables/break_dates.csv) and [all comparisons including smaller deteriorations](tables/breaks.csv) retain the full record.','']
    lines+=table('Target','Rule','Side','Early range','R / N · W','Δ','Late range','R / N · W','Δ','Lost')
    br=read('breaks')
    br=br[(br.benchmark=='consensus')&(br.run=='all')&(br.lost_positive_gain|br.lost_sign_edge|br.lost_coverage)]
    for r in br.itertuples():
        lost=', '.join(n for n,v in [('sign',r.lost_sign_edge),('MAE',r.lost_positive_gain),('coverage',r.lost_coverage)] if v)
        def ran(x,y):
            return '—' if pd.isna(x) else x+' to '+y
        lines.append(line(SHORT[r.release],LABEL[r.model],{0:'Both',1:'Above',-1:'Below'}[r.side],
                 ran(r.first_date_early,r.last_date_early),f'{r.hits_early}/{r.n_early} · {r.wrong_early}',delta(r.gain_early),
                 ran(r.first_date_late,r.last_date_late),f'{r.hits_late}/{r.n_late} · {r.wrong_late}',delta(r.gain_late),lost))
    lines+=['','## Small samples with one outcome throughout','',
        'Survey slices with 3–10 calls, all right or all opposite. Dates use New York release days. The chance column is the exact within-year probability of that particular one-sided pattern, without replacement. The frozen shuffle tests only success, so all-opposite cases have p and q of 1. No reversal was tested. Repeated dates across screens are dependent. [All small slices](tables/thin_summary.csv) also include ties, mixed results and the seasonal comparison. [Individual observations](tables/thin_cases.csv).','']
    lines+=table('Target','Rule','Slice','Right','Chance','Shuffle p','q','Dates')
    thin=read('thin_summary')
    for r in thin[(thin.benchmark=='consensus')&((thin.hits==thin.n)|(thin.wrong==thin.n))].itertuples():
        chance=r.chance_all_hit if r.hits else r.chance_all_opposite
        dates=', '.join(w[:10] for w in r.path.split())
        lines.append(line(SHORT[r.release],LABEL.get(r.model,r.model),r.case.replace('_',' '),ratio(r),f'{chance:.2%}',
                          fmt(r.p_shuffle),fmt(r.q),dates))
    (ROOT/'scorecard.md').write_text('\n'.join(lines)+'\n')
    return cards


def annual():
    a=read('cleveland_winners')
    b=a[(a.stage=='final')&(a.clock=='as_available')&(a.side==0)]
    keys=ORDER[:-1]
    lines=['# C22 · Nowcasts by release year','',
        '## Cleveland versus the poll','',
        'Cells show **Cleveland wins / poll wins** on gaps of at least 0.05 percentage point, using the smaller absolute miss against the printed number. A missing year has no comparable reading. A 0/0 cell has coverage but no gap that large. Ties, if any, are shown after a second slash. The [daily selections](tables/dated_nowcasts.csv), [disagreements](tables/cleveland_events.csv) and [annual sensitivity table](tables/cleveland_winners.csv) separate the literal previous calendar day, day 26, rounded forecasts, unrounded outcomes and signed gaps.','']
    lines+=table('Year',*[SHORT[k] for k in keys])
    years=sorted(set(y for y in b.part if y.isdigit()))
    for yr in years+['through_2021','since_2022','full']:
        row=[yr.replace('_',' ')]
        for k in keys:
            v=b[(b.release==k)&(b.part==yr)]
            if v.empty:
                row.append('—')
            else:
                s=v.iloc[0]
                row.append(f'{s.model}/{s.poll}'+(f'/{s.tie}' if s.tie else ''))
        lines.append(line(*row))
    lines+=['','## Advance GDP','',
        'Annualised percentage points. Bias is forecast less first release. The sign column counts any raw gap with the correct sign over all matched prints, including ties. This is separate from the six-observation warm-up and half-SD threshold in the [scorecard](scorecard.md). Closer counts absolute-error wins for model and poll. [Quarterly rows](tables/gdp_events.csv) and [matched and own-history bias](tables/gdp_bias.csv).','']
    lines+=table('Release year','Model','n','Bias','Poll bias','MAE','Poll MAE','Right sign','Closer model / poll')
    df=read('gdp_bias').query('stage=="final" and sample=="own"')
    for year in sorted(set(i for i in df.part if i.isdigit()))+['full','ex2020_21','since_2022']:
        for r in df[df.part==year].itertuples():
            lines.append(line(year.replace('_',' '),LABEL[r.series],r.n,delta(r.bias,3),delta(r.poll_bias,3),
                              fmt(r.mae,3),fmt(r.poll_mae,3),f'{r.right}/{r.n}',f'{r.model}/{r.poll}'))
    lines+=['','## Day 26 through release eve','',
          'Both snapshots use the same **final** survey. Counts measure model changes with the poll held fixed. No vintage of an early survey is inferred. [Early, late and pandemic-excluded samples](tables/day26_transition.csv).','']
    lines+=table('Target','Pairs','Early right','Retained','Went quiet','Reversed','Final right','Median absolute change, pp')
    for r in read('day26_transition').query('part=="full"').itertuples():
        lines.append(line(SHORT[r.release],r.matched,f'{r.early_right}/{r.early_calls}',r.survived,r.faded,r.flipped,
                          f'{r.final_right}/{r.final_n}',fmt(r.gap_move_median_abs,4)))
    (ROOT/'annual.md').write_text('\n'.join(lines)+'\n')


def market_tables():
    raw=read('market_calls')
    raw=raw[(raw.side==0)&(raw['size']=='all')]
    m=read('market_magnitude').query('group=="ordinary"').set_index(['release','asset'])
    pre=read('pricing').query('anchor=="prior close proxy" and result=="all" and span=="short"').set_index(['release','model','asset','aligned'])
    main=['# C22 · Market response','',
        'Positive means the asset moved **with the call**. Higher inflation maps to lower Treasury futures, a stronger dollar and lower S&P. Higher growth maps to lower Treasury futures, a stronger dollar and higher S&P. Below calls reverse the signs. Each table reports median price bp for futures, indices, spot and CFDs, and yield bp for cash rates. The number in parentheses counts usable quotes. These are historical reactions, with no costs or position sizing.','',
        'The first column uses the close preceding the release as a drift proxy. The final nowcast file supplies a date, so that close can precede publication. Alignment counts strictly positive pre-moves. Compare the conditional +30 medians after aligned versus flat or contrary drift. Right and wrong exclude exact prints, which appear separately in [all calls](tables/market_calls.csv). Ordinary equals an error smaller than one trailing SD, including exact prints. Its column reports a median **absolute** move for scale. It can overlap the calls. [Raw direction](tables/market_releases.csv) and [absolute scale](tables/market_magnitude.csv) include low-news controls.','',
        'TU and TY are two- and ten-year futures. DX is a dollar-index future, DXY the quoted index, SP500 a continuous S&P CFD and ES the E-mini future. Cash SPX, daily DXY and Treasury par yields are reported separately. Instrument dates differ. Clocks and sources are in the [method notes](README.md).']
    def v(d,w,absolute=False):
        if d is None or not d[w+'_count']:
            return '—'
        n=int(d[w+'_count'])
        md=d[w+'_median']
        return f'{fmt(md,1) if absolute else delta(md,1)} ({n})'
    for k in ORDER:
        r=RULES[k][0].name
        main+=['','## '+NAMES[k]+' · '+LABEL[r],'']
        a=raw[(raw.release==k)&(raw.model==r)]
        main+=table('Asset','Aligned','+30 aligned / other','Right +30 / +60 / close','Wrong +30 / +60 / close','Ordinary abs. +30')
        def get(asset,result):
            x=a[(a.asset==asset)&(a.result==result)]
            return x.iloc[0] if len(x) else None
        for asset in ['TU','TY','DX','DXY','USDJPY','SP500','ES','DollarCFD','TNX']:
            sub=(k,r,asset)
            if sub+('all',) in pre.index:
                p=pre.loc[sub+('all',)]
                share=f'{round(p.move_count*p.aligned_share_mean)}/{int(p.move_count)}'
            else:
                share='—'
            ratio_30=' / '.join(v(pre.loc[sub+(z,)] if sub+(z,) in pre.index else None,'m30') for z in ('aligned','other'))
            rtn=[' / '.join(v(get(asset,z),w) for w in ['m30','m60','eod']) for z in ['right','wrong']]
            main.append(line(asset,share,ratio_30,*rtn,v(m.loc[k,asset],'m30',True)))
        main+=['']+table('Daily only','Right close to close','Wrong close to close','Ordinary absolute')
        for asset in ['UST2','UST10','DXY_cash','SPX']:
            main.append(line(asset,v(get(asset,'right'),'cc'),v(get(asset,'wrong'),'cc'),v(m.loc[k,asset],'cc',True)))
    main+=['','[Time-stamped pre-moves](tables/input_drift.csv) · [Input anchors and alignment](tables/pricing.csv) · [Instrument windows](tables/market_events.csv) · [Daily observations](tables/daily_events.csv) · [Simultaneous releases](tables/event_calendar.csv) · [Return to verdict](verdict.md)']
    (ROOT/'markets.md').write_text('\n'.join(main)+'\n')


def report():
    write_snapshot()
    cards=scorecard()
    annual()
    market_tables()
    cards.extend([
       dict(topic='January core CPI y/y',headline='January beat 10 of 14 polls. December beat 3 of 14.',n=14,
            base_rate='40 beats in the 160 non-January releases with a survey.',
            caveat='February publication. The January release covers December. All 14 January surveys are supplemental.',
            grade='C',why_rejected='Outside the preselected rule. The month test cleared the pooled cut but has no independent holdout.'),
       dict(topic='Core PCE m/m disagreements',headline='Since 2022 the poll beat Cleveland on 29 of 31 gaps of at least 0.05 pp.',n=31,
            base_rate='Through 2021 the poll won 15 of 23.',
            caveat='Absolute forecast error against the first print. The poll still won 26 of 31 using unrounded outcomes.',
            grade='C',why_rejected='This favours keeping the survey. It provides no evidence for reversing Cleveland.'),
       dict(topic='CPI to PCE handoff',headline='After both inputs, a core CPI m/m beat was followed by eight core PCE beats and 18 misses in 55 cases.',n=55,
            base_rate='Core PCE beat 28 of 201 own polls with both CPI and PPI out.',
            caveat='29 landed on the survey after a CPI beat.',
            grade='C',why_rejected='The frozen CPI and PPI combination did not lower error in either half.'),
       dict(topic='Core CPI m/m rounding',headline='Of 40 small boundary surprises, TY moved with the print in 20 at +30. Eight of those faded by the close.',n=40,
            base_rate='40 of 127 misses or beats fell just beyond the half-tenth boundary.',
            caveat='The gap is relative to a displayed tenth. Futures measure yield direction, with other releases at the same time.',
            grade='C',why_rejected='No consistent close reversal and the category uses the realised release.'),
       dict(topic='Atlanta GDPNow and rates',headline='Only four of 16 correct GDP calls with TY prices saw the usual growth response at +30.',n=16,
            base_rate='Atlanta got 17 of 26 thresholded calls right including one without matched TY.',
            caveat='The deflator pointed the other way on 11 of 16. This is descriptive attribution.',
            grade='C',why_rejected='The GDP news and price news were simultaneous. The growth sign alone did not identify the rates response.')])
    for c in cards:
        c.setdefault('assets',ASSETS)
        c.setdefault('as_of',CUTOFF)
    (ROOT/'codex_research.json').write_text(dumps(cards))


if __name__=='__main__':
    report()
