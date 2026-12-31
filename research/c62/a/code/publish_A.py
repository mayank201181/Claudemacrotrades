"""Render the memo from saved tables. No price inputs or new hypothesis testing."""
from tables_A import *
from completeness import completeness
from figures import charts

def verdict():
    first='through_2018';recent='2019_2026'
    t=read('tests_A').set_index(['period','test'])
    def row(test,period='all'):return t.loc[period,test]
    c=read('controls').set_index(['period','test','control'])
    def ctrl(test,k):return c.loc['all',test,k]
    g=read('thin').set_index(['period','test','stress'])
    def thin(name,p=recent):return g.loc[p,'P2',name]
    a=read('by_class').set_index(['period','test','group','measure'])
    def asset(m,p=recent,kind='raw'):return a.loc[p,'P2',m,kind]
    reg=read('regimes').set_index(['period','test','regime'])
    def regime(m,p=recent):return reg.loc[p,'P2',m].gross_gap
    path=read('path').set_index(['period','turn','judge','group','alignment'])
    def adverse(group,side):return path.loc[recent,'mom','trend',group,side]
    cases=read('cases')
    def cc(name,p=recent,t=1,m=-1,d=1):
        v=cases[(cases.period==p)&(cases.h==20)&(cases.case==name)]
        if name=='weekly_cross':v=v[(v.turn=='mom')&(v.trend==t)&(v.mom==m)&(v.direction==d)]
        assert len(v)==1
        return v.iloc[0]
    metric=row('P2'); hold=row('P2',recent); slow=ctrl('P2','C1'); longer=ctrl('P3','C1')
    quick=row('P4'); matched=ctrl('P4','C2'); proxy=ctrl('P4','C1')
    assert (t.loc['all'].grade.isin(['C','D'])).all()
    assert t.loc['all'].beats_C1_C2.eq(False).all() and t.loc['all'].bh12_upper.min()>.1
    lines=[
        '**No weekly signal cleared the bar.** None beat both the slow daily average and the matched-day comparison.',
        f'At {metric.h} sessions, momentum turns WITH the weekly trend beat AGAINST by {metric.gross_gap:.3f} daily move units. After costs, WITH earned {metric.with_net:+.3f} and AGAINST {metric.against_net:+.3f}.',
        f'The daily 25/175 average gave the same label {slow.judge_agreement:.1%} of the time. At {row("P3").h} sessions the weekly version lost {abs(longer.increment):.3f} units of separation on common dates.',
        f'In 2019–2026 the {hold.h}-session gap fell from {hold.gross_gap:.3f} to {thin("drop_yields").gross_gap:.3f} without yields and to {thin("drop_best_two").gross_gap:.3f} without the two strongest years.',
        f'Among FX pairs with at least 1,000 consecutive verified New York sessions, the later gap reversed to {thin("NY_FX_subset").gross_gap:+.3f}.',
    ]
    lines=[s+'  ' for s in lines]+['','# Daily turns against the weekly chart | C62 A','',
        f'The strongest short-horizon evidence came from **weekly momentum**. At {quick.h} sessions its gap was {quick.gross_gap:+.3f}. It beat matched dates by {matched.increment:+.3f}, but the improvement over the long daily average ranged from {proxy.increment_lo90:+.3f} to {proxy.increment_hi90:+.3f} in the paired 90% interval. Even the WITH side lost {abs(quick.with_net):.3f} after costs.',
        '',
        f'The raw shift p-value for that test was {quick.placebo_p:.4f}. The full-family adjusted value lies between {quick.bh12_lower:.4f} and {quick.bh12_upper:.4f} pending Part B. Grades use the conservative end. The exact false-discovery decision can change. The failure to beat both controls cannot.',
        '',
        '![Gross spreads by period](direction.png)','']
    lines+=primary_table()
    lines+=[
        f'**Weekly trend mostly duplicates the slower daily average.** At {metric.h} sessions its paired increment was {slow.increment:+.3f} with a 90% interval of {slow.increment_lo90:+.3f} to {slow.increment_hi90:+.3f}. At {row("P3").h} sessions the interval was entirely negative ({longer.increment_lo90:+.3f} to {longer.increment_hi90:+.3f}). The weekly trend contributed no detectable improvement. The longest horizon also rules out treating the two filters as exactly interchangeable.',
        '',
        f'The running week did not explain the pooled trend gap. Including the signal day in the weekly bar moved it from {metric.gross_gap:+.3f} to {ctrl("P2","C4").gross_gap:+.3f}. The completed-week momentum comparison weakened later at the longest horizon, from {row("P6",first).gross_gap:+.3f} to {row("P6",recent).gross_gap:+.3f}.',
        '',
        '## Where the pooled result hides differences',
        '',
        f'All findings below are secondary. For P2, the later period contains {hold.with_events:,} WITH and {hold.against_events:,} AGAINST turns across {hold.weeks:,} distinct weeks. Each arm gives equal weight to its active weeks.',
        '',
        '| Asset class | Early gap | Later gap | Later WITH net | Later AGAINST net | Later USD residual gap |',
        '|---|---:|---:|---:|---:|---:|']
    for key,label in [('dollar_pairs','Dollar pairs'),('crosses','Crosses'),('asian_fx','Asian FX'),('indices','Equity indices'),('yields','Yields'),('energy','Energy'),('metals','Metals')]:
        v=asset(key)
        res=f'{asset(key,kind="USD_residual").gross_gap:+.3f}' if key in ('dollar_pairs','crosses','asian_fx') else '—'
        lines.append(f'| {label} | {asset(key,first).gross_gap:+.3f} | {v.gross_gap:+.3f} | {v.with_net:+.3f} | {v.against_net:+.3f} | {res} |')
    lines+=['',
        f'**Composition matters.** The later gap above the 200-day mean was {regime("above_200"):+.3f} versus {regime("below_200"):+.3f} below it. Both were positive earlier ({regime("above_200",first):+.3f} and {regime("below_200",first):+.3f}). High versus low volatility went from {regime("vol_high",first):+.3f} versus {regime("vol_low",first):+.3f} to {regime("vol_high"):+.3f} versus {regime("vol_low"):+.3f}. Dollar-up versus dollar-down moved from {regime("USD_up",first):+.3f} versus {regime("USD_down",first):+.3f} to {regime("USD_up"):+.3f} versus {regime("USD_down"):+.3f}. No stable regime rule follows.',
        '',
        f'**Stress tests.** Dropping 2008 and 2020 left the pooled P2 gap at {thin("drop_2008_2020","all").gross_gap:+.3f}. Dropping {thin("drop_best_two").omitted_years.replace(","," and ")} from the later period took WITH net to {thin("drop_best_two").with_net:+.3f}. Excluding energy, copper and yields together left a later gap of {thin("no_lagged_benchmarks").gross_gap:+.3f}. Restricting FX to verified clocks but retaining other markets gave {thin("NY_verified_FX_only").gross_gap:+.3f}.',
        '',
        f'**Resumption was asymmetric.** With weekly trend up and weekly momentum down, an upward daily turn earned {cc("weekly_cross",first).net:+.3f} early and {cc("weekly_cross").net:+.3f} later after costs. The later net win rate was {cc("weekly_cross").win_net:.1%}. The mirror case in a downtrend earned {cc("weekly_cross",recent,-1,1,-1).net:+.3f}. A positive daily turn earned {cc("weekly_cross",recent,-1,-1,1).net:+.3f} when both weekly signs were negative. Upward drift can mimic confirmation.',
        '',
        f'**Unanimity did not mark a consistently better entry.** First-day net versus continuing agreement was {cc("full_first",first).net:+.3f} against {cc("full_later",first).net:+.3f} early, then {cc("full_first").net:+.3f} against {cc("full_later").net:+.3f} later. Adding the running week gave {cc("nine_first").net:+.3f} versus {cc("nine_later").net:+.3f} later.',
        '',
        '## The adverse path',
        '',
        f'For P2 in the later period the median worst excursion barely changed ({adverse("all","WITH").mae50:.2f} WITH, {adverse("all","AGAINST").mae50:.2f} AGAINST). The 90th percentiles were {adverse("all","WITH").mae90:.2f} and {adverse("all","AGAINST").mae90:.2f}. Restricting the comparison to paths with every daily high and low narrowed that pair to {adverse("all_intraday","WITH").mae90:.2f} and {adverse("all_intraday","AGAINST").mae90:.2f}. That restriction also changes the market mix.',
        '',
        f'Yields showed a larger tail difference at {adverse("yields","WITH").mae90:.2f} versus {adverse("yields","AGAINST").mae90:.2f}. Those are fixing extremes. Intraday breaches are unobserved, so this is insufficient for pricing a continuously monitored barrier.',
        '',
        '![Worst excursion by class](adverse_path.png)','']
    lines+=grades()
    lines+=['## Reading the numbers','',
        'One move unit is 1.2533 times the mean absolute daily change over the preceding 21 sessions. Payoffs start at the next close. Yields are signed as changes in bp, so a rise is positive. Costs stress the desk map with market-specific floors. The results exclude carry, financing and basis.',
        '',
        'The panel includes labelled FX close proxies, physical assessments and official yield curves with publication lags. The snapshot date varies by market. See [coverage and limitations](completeness_A.md), [registered methods](frozen.md), [primary results](tests_A.csv), [controls](controls.csv), [cases](cases.csv) and [paths](path.csv).']
    assert len(lines)<=150
    (ROOT/'verdict_A.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':
    completeness()
    verdict()
    charts()
