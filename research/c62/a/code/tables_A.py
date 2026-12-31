from completeness import read,ROOT
import pandas as pd, numpy as np

def primary_table():
    t=read('tests_A')
    def frame(p):return t[t.period==p].set_index('test')
    early,late,all_=map(frame,['through_2018','2019_2026','all'])
    lines=['## What survived the controls',
           '',
           'Each gap is the mean signed move WITH less AGAINST, in prior daily move units. Costs are round trips per arm. The grade concerns the contrast. A positive contrast can coexist with a negative net payoff.',
           '',
           '| Test | Days | Early gap | Later gap | Pooled gap | 95% band | Shift p | BH upper | Net WITH | Net AGAINST | Grade |',
           '|---|---:|---:|---:|---:|---|---:|---:|---:|---:|:---:|']
    for k,r in all_.iterrows():
        lines.append(f'| {k} | {r.h} | {early.at[k,"gross_gap"]:+.3f} | {late.at[k,"gross_gap"]:+.3f} | {r.gross_gap:+.3f} | {r.lo95:+.3f} to {r.hi95:+.3f} | {r.placebo_p:.4f} | {r.bh12_upper:.4f} | {r.with_net:+.3f} | {r.against_net:+.3f} | {r.grade} |')
    lines+=['','P1–P3 use momentum turns and weekly trend. P4–P6 change the judge to weekly momentum. P7–P9 use vote turns and weekly vote. Early ends in 2018 and later starts in 2019. The intervals allow for overlapping outcomes. The family cut uses the pooled shifts, reserving three slots for Part B.','']
    c=read('controls')
    s=c[c.period=='all'].set_index(['test','control'])
    lines+=['| Test | Daily 25/175 gap | Signs match | Weekly increment | Matched gap | Weekly alone | Running gap |',
            '|---|---:|---:|---:|---:|---:|---:|']
    for k in all_.index:
        a,b,d,e=[s.loc[k,cc] for cc in ('C1','C2','C3','C4')]
        lines.append(f'| {k} | {a.gross_gap:+.3f} | {a.judge_agreement:.1%} | {a.increment:+.3f} | {b.gross_gap:+.3f} | {d.weekly_gross:+.3f} | {e.gross_gap:+.3f} |')
    lines+=['','The increment pairs completed-week and slow daily judges on common events. Matching uses five earlier dates without a weekly screen. Weekly alone is a signed gross return on non-turn days. Running includes the current day.','']
    return lines

def grades():
    t=read('tests_A'); c=read('controls');th=read('thin')
    s=c[c.period=='all'].set_index(['test','control'])
    out=['## Evidence for the lower grades','','| Test | What looked promising | What broke | Remaining evidence |','|---|---|---|---|']
    def f(p):return t[t.period==p].set_index('test')
    for k,r in f('all').iterrows():
        if r.grade not in ['C','D']:continue
        a=f('through_2018').loc[k];b=f('2019_2026').loc[k]
        d=s.loc[k,'C1'];m=s.loc[k,'C2']
        o=th[(th.test==k)&(th.period=='all')].set_index('stress')
        best=max([(a.gross_gap,'Early gap'),(b.gross_gap,'Later gap'),(r.with_gross,'WITH gross'),(r.against_gross,'AGAINST gross')])
        perceived=f'{best[1]} {best[0]:+.3f}' if best[0]>0 else f'AGAINST leads by {-r.gross_gap:.3f}'
        if r.gross_gap<=0:broken=f'Pooled gap {r.gross_gap:+.3f}'
        elif b.gross_gap<=0:broken=f'Later gap {b.gross_gap:+.3f}'
        elif a.gross_gap<=0:broken=f'Early gap {a.gross_gap:+.3f}'
        elif r.bh12_upper>.1:broken=f'BH upper {r.bh12_upper:.3f}'
        elif d.increment_lo90<=0:broken=f'Daily increment lower bound {d.increment_lo90:+.3f}'
        else:broken=f'Match increment lower bound {m.increment_lo90:+.3f}'
        x=o.loc['drop_2008_2020','gross_gap']
        rest=f'Without 2008 and 2020 {x:+.3f}'
        if x<=0 and r.gross_gap<0:rest+=', still reversed'
        if x<=0 and r.gross_gap>=0:rest+=', no support'
        out.append(f'| {k} · {r.grade} | {perceived} | {broken} | {rest} |')
    return out+['','The remaining evidence column reports the pooled gap after the stated exclusions. A reversal gives no independent evidence for taking the other side.','']
