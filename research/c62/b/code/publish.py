"""Build the two reader documents from the published numeric tables."""
from state_B import *
from pathlib import Path
import re
verify()
def read_table(name): return pd.read_csv(OUT/(name+'.csv'))
def pick(df,**labels):
    s=df
    for k,v in labels.items():s=s[s[k]==v]
    assert len(s)==1,labels
    return s.iloc[0]
def pct(x):return f'{x:.1%}'
def pp(x):return f'{100*x:+.2f}'
def u(x):return f'{x:+.3f}'
ALL,E,L=PERIODS
test=read_table('tests_B')
ctl=read_table('controls_B')
lag=read_table('lag')
thin=read_table('thin')
paths=read_table('touch').query("frame=='W_last' and judge=='trend' and period=='2019_2026' and sample=='observed' and k==2")
model=read_table('features')
sensitivity=read_table('matched_sensitivity')
h4=read_table('h4')
family=read_table('family')
def result(k,period=ALL):return pick(test,test='P'+str(k),period=period)
def stress(k,label,period=ALL):return pick(thin,test='P'+str(k),period=period,stress=label)
def control(k,method,period=ALL):return pick(ctl,test='P'+str(k),method=method,period=period)
def lrow(h=20,field='mom',group='all',clock='sign',period=L,cohort='both_opposed',frame='W_last'):
    return pick(lag,h=h,target=field,period=period,cohort=cohort,frame=frame,clock=clock,**{'class':group})
def path(state,group='all',h=20,period=L,k=2,sample='observed'):
    return pick(paths,period=period,h=h,frame='W_last',judge='trend',group=group,state=state,sample=sample,k=k)
def residual(label,measure,period=ALL):return pick(sensitivity,sample=label,period=period,measure=measure)
def intraday(h,period=ALL,scope='all',sample='outside_roll'):
    return pick(h4,h=h,scope=scope,period=period,sample=sample)
def estimate(k,x):return u(x) if k==11 else pp(x)
a,b,c=[result(k) for k in (10,11,12)]
d,e=stress(11,'fresh'),stress(12,'fresh')
f,g=lrow(),lrow(field='trend')
full=pick(model,model='full',period=L)
single=pick(model,model='best_single',period=L)
md=pick(read_table('model_difference'),period=L)
matches=control(12,'match')
random=pick(read_table('random_dates'),frame='W_last',target='mom',measure='paired_follow',period=ALL,h=20)
v=[]
def add(*xs):v.extend(xs)
def table(headers,rows):
    add('| '+' | '.join(headers)+' |','|---'+'|---:'*(len(headers)-1)+'|')
    for r in rows:add('| '+' | '.join(map(str,r))+' |')
    add('')
add('**No weekly comparison cleared both controls. Restricting the sample to fresh daily turns reversed the options results.**  ',
    f'Across all dates, 20-session touches in the weekly direction were {abs(100*c.gap):.2f} percentage points less frequent in conflict than in agreement. On fresh turns they were {100*e.gap:.2f} points more frequent.  ',
    f'Matching on volatility and distance from the daily mean reproduced the all-date gap to within {abs(100*matches.increment):.2f} percentage points.  ',
    f'Weekly momentum followed {a.left:.2%} of contrary turns within 20 sessions, against {a.right:.2%} on similar non-turn dates.  ',
    f'In 2019–2026, weekly momentum confirmed {pct(single.top_hit)} of turns in the top fifth by signed daily vote and {pct(single.bottom_hit)} in the bottom fifth.  ','',
    '# C62 B | When a daily turn challenges the weekly chart','',
    '## Three registered comparisons','',
    'A conflict means daily desk momentum points against the latest completed weekly 5/35 trend. P10 also requires a fresh daily momentum turn and weekly momentum still opposed. P11 and P12 compare conflict with agreement, including continuing states. P12 counts a touch 2√20 U from the next close in the weekly trend direction. All three use 20 sessions. Probability gaps are in percentage points (pp). Range is in prior daily move units (U).','')
table(['Test','Through 2018','2019–26','Pooled','95% interval','Shift p','BH q','Grade'],[
    [label,estimate(k,result(k,E).gap),estimate(k,result(k,L).gap),estimate(k,x.gap),
     f'{estimate(k,x.lo95)} to {estimate(k,x.hi95)}',f'{x.shift_p:.4f}',f'{x.q12:.4f}',x.grade]
    for k,label,x in [(10,'P10 follow less matched, pp',a),(11,'P11 range gap, U',b),(12,'P12 weekly touch gap, pp',c)]])
passed=', '.join(family.loc[family.passes_cut,'test'])
add(f'Each active week counts once per arm. Intervals use 12 weekly lags. The joint 10% false-discovery cut across 2,000 synchronized shifts retains {passed}. None of the twelve tests beats both controls. The completed [family table](family.csv) replaces Part A’s provisional bounds.','',
    f'**P10 · C.** The {a.left_n:,} matched turns across {a.weeks:,} weeks beat random dates in the same weekly state ({random.null_mean:.2%} followed). Requiring the same daily trend and similar distance from the daily mean raised the benchmark to {a.right:.2%}. The early lift was negative. The later {pp(result(10,L).gap)} pp shrank to {pp(stress(10,"drop_best_two",L).gap)} pp without {stress(10,"drop_best_two",L).omitted_years.replace(","," and ")}. Verified-clock FX alone gave {pp(stress(10,"verified_fx_only",L).gap)} pp later.','',
    f'**P11 · D.** The wider-range hypothesis works descriptively on fresh turns ({u(d.gap)} U). Across all dates it reverses in both eras. Conflict averaged {b.left:.3f} U versus {b.right:.3f} U. Even with complete intraday highs and lows the gap was {u(stress(11,"full_high_low").gap)} U. Removing 2008 and 2020 left {u(stress(11,"drop_2008_2020").gap)} U. The small two-sided q supports a difference in the opposite direction.','',
    f'**P12 · B.** The barrier in the weekly direction was reached on {c.left:.2%} versus {c.right:.2%} of dates. The slower daily filter agreed on {control(12,"slow").judge_same:.1%} of labels. Its gap was {pp(control(12,"slow").gap)} pp on common dates. The {pp(control(12,"slow").increment)} pp weekly increment narrowly passed the slow-average comparison. The historical-date test below broke the case for a weekly advantage. Full high-low paths alone gave {pp(stress(12,"full_high_low").gap)} pp, closes alone {pp(stress(12,"closes").gap)} pp.','',
    f'The daily 25/175 judge produced a P10 lift of {pp(control(10,"slow").gap)} pp and a P11 gap of {u(control(11,"slow").gap)} U. Using the running weekly chart instead gave {pp(control(10,"now").gap)} pp, {u(control(11,"now").alternative_all)} U and {pp(control(12,"now").alternative_all)} pp for P10–P12. Neither change rescues a distinctive weekly effect.','',
    '## Two kinds of confirmation · secondary','',
    f'In 2019–2026, {f.events:,} turns had both weekly signs opposed and a complete 20-session window, including events without matches. Weekly momentum followed on {pct(f.follows_rate)}, but the weekly trend did so on only {pct(g.follows_rate)}. Requiring a fresh weekly reversal with the same three-bar absence rule reduced the rates to {pct(lrow(clock="strict").follows_rate)} and {pct(lrow(field="trend",clock="strict").follows_rate)}.','')
run=lrow(clock='running_same_dates')
def persist(label):
    return pick(read_table('persistence'),period=L,group='all',measure=label)
fade=persist('interim_only_missing_at_week_close')
stay=persist('aligned_at20')
add(f'On the same dates the running week raised momentum alignment to {pct(run.follows_rate)}. It already agreed at inception on {pct(run.lag_zero_rate)}. Median delay among confirmations fell from {f.sessions_q50:.0f} to {run.sessions_q50:.0f} sessions. A provisional signal can disappear by Friday. Counting every contrary-to-trend turn also mixes in the {pct(lrow(cohort="all_against").lag_zero_rate)} where completed momentum was already aligned.','',
    f'**How often did Friday undo the signal?** Among {fade.events:,} initial intraweek alignments with a subsequent completed print, {pct(fade.rate)} were gone when that week closed. Across the original risk set, only {pct(stay.rate)} showed completed-week agreement at session 20. This [follow-up](persistence.csv) distinguishes a first touch of the new state from staying there.','',
    f'On confirmed paths, the mean signed move from the next close was {u(f.confirm_U)} U by confirmation and {u(f.final_U)} U at session 20. The round trip cost {f.cost_U:.3f} U, leaving {u(f.confirm_net_U)} and {u(f.final_net_U)} U respectively. These are hindsight-selected paths. Among those that finished positive ({pct(f.positive_final_rate)}), the median fraction already travelled was {pct(f.covered_median)}.','',
    'The table shows the share still unconfirmed by each deadline in the later period. Lag quartiles use only confirmations within 20 sessions. Each horizon requires its own complete window.','')
classes={'all':'All markets','dollar_pairs':'Dollar pairs','crosses':'Crosses','asian_fx':'Asian FX','indices':'Indices','yields':'Yields','energy':'Energy','metals':'Metals'}
rows=[]
for key,title in classes.items():
    z=lrow(group=key)
    rows.append([title,f'{z.events:,}',f'{z.sessions_q50:.0f} ({z.sessions_q25:.0f}–{z.sessions_q75:.0f})',
      ' / '.join(pct(lrow(h,'mom',key).never_rate) for h in (20,40,60)),
      ' / '.join(pct(lrow(h,'trend',key).never_rate) for h in (20,40,60)),pct(z.covered_median)])
table(['Class','Turns at 20','Momentum lag, median (IQR)','Momentum misses 20 / 40 / 60','Trend misses 20 / 40 / 60','Move covered¹'],rows)
add('¹ Median fraction on confirmed, positive finishes. The chart holds the sample fixed through 60 sessions.','',
    '![Cumulative alignment of running and closed weekly signals](confirmation.png)','',
    '## What separates the turns · secondary','',
    f'The model trained through 2018 and scored {full.events:,} later turns in {full.weeks:,} weeks. The benchmark always predicts the training incidence. Lower Brier loss is better. The top and bottom fifths split ties and give each week equal total weight before ranking.','')
table(['Forecast','Training Brier','Later Brier','Bottom fifth','Top fifth','Later spread, pp'],[
    [label,f'{pick(model,period=E,model=k).brier:.5f}',f'{z.brier:.5f}',pct(z.bottom_hit),pct(z.top_hit),pp(z.top_minus_bottom)]
    for k,label,z in [('base','Training rate',pick(model,period=L,model='base')),('full','Seven features',full),('best_single','Signed daily vote',single)]])
co=pick(read_table('coefficients'),model='full',term='signed_vote')
dc=pick(read_table('feature_classes'),period=L,group='dollar_pairs',model='full')
add(f'The best single feature by training loss was the daily net vote times the turn sign. Its training mean was {co.train_mean:.2f}. A higher reading can simply mean fewer studies still leaning against the turn. The full model improved on the constant by {full.brier_gain:.5f} (95% interval {full.gain_lo95:.5f} to {full.gain_hi95:.5f}). Its gain over the vote alone was {md.full_gain_over_single:.5f} ({md.lo95:.5f} to {md.hi95:.5f}). The other six features add little demonstrable accuracy.','',
    f'In a descriptive class check the full model did worse than the pooled constant on dollar pairs by {abs(dc.brier_gain):.5f} Brier. These forecasts concern a later sign change. They do not measure its persistence or the payoff available after it.','')
add('## Options | Separate a new turn from a standing conflict','',
    f'On dates with five earlier matches, the observed weekly touch gap was {pp(matches.primary_comparable)} pp and the historical benchmark gave {pp(matches.gap)} pp. Matching uses the same instrument, prior 21-session volatility rank and signed distance from the 20-day mean. Each match keeps the original direction but uses its own entry and U. The residual 95% interval spans {pp(residual("all","weekly").lo95_residual)} to {pp(residual("all","weekly").hi95_residual)} pp.','')
fresh=residual('fresh','range_u')
rf=residual('fresh','range_u',L)
add(f'**Fresh turns reverse the sign.** Conflict less agreement in range was {u(stress(11,"fresh",E).gap)} U early and {u(stress(11,"fresh",L).gap)} U later. The corresponding weekly touch differences were {pp(stress(12,"fresh",E).gap)} and {pp(stress(12,"fresh",L).gap)} pp. The fresh range gap less its matched benchmark was {u(fresh.residual)} U pooled. Its later interval of {u(rf.lo95_residual)} to {u(rf.hi95_residual)} U includes zero. This secondary comparison does not justify a barrier adjustment.','',
    '![Observed and matched path differences by era](paths.png)','',
    'Each pair below is conflict / agreement in 2019–2026. Volatility is the ratio of future daily RMS change to that of the prior 21 sessions. Both barriers are 2√h U from the next close. Each side can hit once. The finish band is ±1 U.','')
pairs=[]
for group,h,name in [('all',5,'All'),('all',20,'All'),('all',60,'All'),('g10_fx',20,'G10 FX'),('asian_fx',20,'Asian FX'),('asian_indices',20,'Asian indices'),('yields',20,'Yields'),('energy',20,'Energy'),('metals',20,'Metals')]:
    pair=[path(side,group,h) for side in ('conflict','agreement')]
    pairs.append([name,h,*[' / '.join(format(t[k],fmt) for t in pair) for k,fmt in [('range_u','.2f'),('rv_ratio','.3f'),('weekly','.1%'),('other','.1%'),('end_1u','.1%')]]])
table(['Market','Days','Range U','Vol ratio','Weekly hit','Other hit','End inside'],pairs)
cf=path('conflict')
ag=path('agreement')
add(f'At 20 sessions the weekly barrier was strictly first on {cf.first_weekly:.2%} versus {ag.first_weekly:.2%} of paths. Same-bar order is unresolved. Neither barrier was observed to be hit on {pct(cf.neither)} versus {pct(ag.neither)} of observed paths. The [full grid](touch.csv) includes 1 and 1.5 multiples and a separately scaled finish band.','',
    'Some FX closes have an uncertain cut. Curves and physical assessments can be published late. Close-only observations miss intraday crossings. These historical frequencies mix monitoring conventions and cannot establish the price of a continuously monitored option.','',
    '## Four hours | Description only','',
    'H4 desk turns agree with both available daily and completed-week trends or oppose both. Enter at the next H4 close and exit in the same slot. The full sample is dominated by FX and gold. Gross, cost and net columns use the entire sample. The recent slice also contains the four futures once weekly history is available. All gaps are WITH less AGAINST in U.','')
table(['Days','WITH gross / cost / net','AGAINST gross / cost / net','Net gap','Through 2018','2019–26','2025–26'],[
    [h,' / '.join(f'{z["with_"+k]:.3f}' for k in ['gross','cost','net']),
       ' / '.join(f'{z["against_"+k]:.3f}' for k in ['gross','cost','net']),u(z.net_gap),
       *[u(intraday(h,y).net_gap) for y in [E,L,'2025_2026']]]
       for h in range(1,6) for z in [intraday(h)]])
fu=intraday(5,ALL,'futures')
add(f'Agreement lagged at one through four sessions across the full history. At five sessions, later FX alone gave {u(intraday(5,L,"FX").net_gap)} U. Futures gave {u(fu.net_gap)} U across only {fu.weeks} weeks ({fu.with_events} WITH and {fu.against_events} AGAINST). Restoring possible roll periods on the adjusted history reduced that to {u(intraday(5,ALL,"futures","adjusted_all").net_gap)} U. The contracts are continuous vendor series. Individual historical switches could not be verified.','',
    'One U is 1.2533 times mean absolute daily change over the preceding 21 sessions. Yields use bp. Costs are stressed round trips without carry, financing or basis. Statistics describe this snapshot. No trading recommendation.','',
    '[Definitions](frozen_B.md) · [Results](tests_B.csv) · [Controls](controls_B.csv) · [Lag](lag.csv) · [Forecasts](features.csv) · [Stress tests](thin.csv) · [Four hours](h4.csv) · [Sources and checks](completeness_B.md)')
assert len(v)<=150,len(v)
(OUT/'verdict_B.md').write_text('\n'.join(v)+'\n')
print('verdict lines',len(v))
# Scope and caveats. Recompute the counts in the narrative on every replay.
coverage=pd.read_csv(A/'panel/coverage.csv')
hour=read_table('h4_coverage')
hc=read_table('h4_checks')
ld=read_table('lead_checks')
pc=read_table('path_checks')
raw=states.read()
fx=raw['class'].isin(states.FX)
verified=raw.clock.str.startswith('17:00')
unverified=', '.join(sorted(set(raw.market[fx])-set(raw.market[verified])))
daily=read_table('validation_B')
bal=pick(read_table('balance'),sample='options',period=L)
r=read_table('random_dates')
check=pick(r,measure='paired_lift',period=ALL,target='mom',h=20,frame='W_last')
adjusted=read_table('matched_sensitivity')
p11_adj=residual('all','range_u')
passed=family[family.passes_cut]
intro=f"""# C62 B | Delivery, scope and checks

**All requested deliverables are present, including the descriptive H4 extension.** No defect requiring a change to the supplied panel or state engine was found. The daily snapshot and its known clock limitations are inherited. Exact expired futures contract switches remain unverified. The hourly analysis handles them with conservative exclusions.

## What ran

* [Definitions](frozen_B.md) and [detached SHA-256](freeze_B.sha256) precede Part B outcomes. The [H4 supplement](frozen_H4.md) and [its digest](freeze_H4.sha256) precede H4 outcomes. The digests identify the designs and inherited inputs. They do not imply the subsequent implementation was complete at registration.
* Six papers and direct links appear in [prior research](prior_research.csv). The closest analogue, [Goulding, Harvey and Mazzoleni](https://people.duke.edu/~charvey/Research/Published_Papers/P158_Momentum_turning_points.pdf), separates fast and slow signals on different horizons. [Broadie, Glasserman and Kou](https://business.columbia.edu/faculty/research/continuity-correction-discrete-barrier-options) explain why monitoring frequency matters for barriers.
* The A panel contains {len(coverage)} markets, {raw.segment.nunique()} segments and {len(raw):,} observations. The earliest price date is {raw.index.min().date()}. Final dates range from {coverage['last'].min()} to {coverage['last'].max()}. Per-market URLs, clocks, publication gaps and the US 30-year hiatus are in [the supplied coverage file](../pack/a_out/panel/coverage.csv). Spot or assessment prices avoid rolls in the daily analysis.
* Of {fx.sum():,} FX observations, {(fx&verified).sum():,} have a New York 17:00 label, including synthetic synchronous indicative crosses. The other {(fx&~verified).sum():,} use the inherited proxies. Entire histories without that label are {unverified}. No Yahoo daily FX prices enter. Verified FX sensitivity requires 1,000 consecutive labelled sessions through the event, without additionally imposing that on donors.
* {raw.basis.eq('high_low').sum():,} daily rows have intraday extrema. {raw.basis.eq('close').sum():,} repeat the close. Fixed-income changes are in yield bp. Some curves, copper and energy assessments become public later. The exclusion in [thin.csv](thin.csv) removes these markets jointly. Cross-market model inputs stop strictly before the event date and exclude those delayed sources as peers.

## Interpreting the files

| Question | Output and scope |
|---|---|
| Primary estimates | [tests_B.csv](tests_B.csv) contains P10–P12 by period, [family.csv](family.csv) gives the final correction for all twelve. [controls_B.csv](controls_B.csv) covers four controls. [groups_B.csv](groups_B.csv), [years_B.csv](years_B.csv) and [thin.csv](thin.csv) give class, regime and deletion checks. |
| Calendar luck | [placebos_B.csv](placebos_B.csv) uses {len(SHIFTS):,} common shifts including repeats, {len(np.unique(SHIFTS)):,} distinct offsets. A supplies the other nine pooled probabilities. The two-sided cut retains {len(passed)} tests. P11 is D because the registered sign was reversed. |
| Random dates | [random_dates.csv](random_dates.csv) keeps the instrument, era and both weekly signs fixed. Each turn is reassigned to an eligible date with replacement. This addresses timing within a given weekly state. Only synchronized shifts enter the family adjustment. |
| Timing | [lag.csv](lag.csv), [lag events](lag_events.csv.gz), [lag curve](lag_curve.csv) and [chart](confirmation.png) cover both targets and clocks. [Persistence](persistence.csv) is an added diagnostic. See the [lag and model guide](code/lead.md). |
| Prediction | [features.csv](features.csv), [coefficients](coefficients.csv), [scored events](feature_events.csv.gz), [class splits](feature_classes.csv) and [paired Brier difference](model_difference.csv). The full fit excludes {int(pick(model,period=E,model='full').excluded_incomplete):,} early and {int(full.excluded_incomplete):,} later turns for missing feature histories. There is one pooled fit per specification. |
| Options | [touch.csv](touch.csv) gives the full path grid, [field guide](code/touch.md), [comparison chart](paths.png), [paired diagnostics](matched_sensitivity.csv) and [matching distances](balance.csv). Empty complete-intraday subsets are omitted. |
| Audit trail | [Daily observation IDs](events_B.csv.gz) cover the whole panel. The six matches files use these zero-based IDs for the signal and five donors. The underlying price panel stays in the pack. [Replay guide](code/README.md). |
| H4 | [h4.csv](h4.csv), [event records](h4_events.csv.gz), [market coverage](h4_coverage.csv), [download inventory](hour_sources.csv), [hourly source panel](panel/hourly.csv.gz) and [roll-window removals](rolls.csv). |

### Boundaries of the evidence

1. P10 counts first alignment, even if short-lived. The model and lag risk set includes turns with no historical match. P10 itself requires five prior non-turn donors. Its paired statistic was {pp(a.gap)} pp. The same-state randomized lift averaged {pp(check.null_mean)} pp, with upper-tail probability {check.p_upper:.4f} for the observed lift. Random timing within a state and a positive improvement over matched days are different questions. A shifted P10 label must find an opposed weekly state and eligible donors at destination. The shifted distribution need not be centered at zero.
2. The P10 slow judge reselects events. A turn common to both judges necessarily has the same direction. A daily-only non-turn match drops weekly restrictions and counts an actual weekly switch into the direction. It can start aligned. Compare that diagnostic with care. P11 and P12 compare common dates for control increments. The P12 paired gap differs from the unrestricted gap because the paired sample needs rank history and five donors.
3. Later options matches were a median {bal.median_age_days:,.0f} calendar days old. {int(bal.cross_era_links):,} of {int(bal.links):,} links reached into the training era. Each donor outcome ends by the original event date, though donors can recur. Windows for each outcome remain within one era. Market mix and monitoring quality can change across time. On paths with full intraday coverage for signal and all donors, the P12 residual is {pp(residual('full_set','weekly').residual)} pp. The all-path P11 residual is {u(p11_adj.residual)} U, with 95% interval {u(p11_adj.lo95_residual)} to {u(p11_adj.hi95_residual)}.
4. The seven feature choices and single-feature ranking use no holdout outcomes. The added class-level prediction checks, full-versus-single contrast, persistence and additional matched sensitivities are exploratory. No extra primary test or selection on those diagnostics. Uncertainty bands omit repeated-donor dependence beyond the event-week calculation. A high confirmation forecast is not a directional payoff.
5. In the lag study, session 20 is measured from the signal. Options use 20 full sessions after the next close. This explains small differences in counts. Payoffs use the larger of twice the mapped round trip and A’s stress floor where applicable, or one bp of yield. See [A’s cost schedule](../pack/a_out/costs.csv). Round trips exclude financing, basis, carry and hedging costs.

## Hourly coverage and verification

* {int(hour.hourly.sum()):,} eligible public hours across {len(hour)} markets. The nine FX pairs and spot gold use Dukascopy hourly bids back to {hour['first'].min()}. Starts and gaps differ. The [Yahoo hourly endpoint](https://query1.finance.yahoo.com/v8/finance/chart/NIY=F?interval=60m&range=730d) returned futures from {hour.loc[hour.source=='Yahoo 60m','first'].min()}. Hours stop with the last full New York session, {hour['last'].max()}. The provider returned more than 730 calendar days. No claim of synchronous pricing across markets.
* {int(hour.ny_fx_checks.sum()):,} New York close comparisons against A have zero median and 99th percentile absolute deviation in bp for every pair. The source is shared. This is a clock and assembly check. H4 uses the next complete four-hour slot. The first slot after maintenance contains three trading hours for gold and futures.
* The [CME equity calendar](https://www.cmegroup.com/trading/equity-index/rolldates.html) and [WTI contract specifications](https://www.cmegroup.com/markets/energy/crude-oil/light-sweet-crude/specs.html) guide the exclusion windows. Yahoo’s expired individual contracts were unavailable in the probes. The log records {int(hour.candidate_roll_hours.sum()):,} possible transition hours, of which {int(hour.nonzero_removed.sum()):,} had nonzero gaps. They include ordinary price moves. Signals use forward adjustments. The main sample omits every holding window touching these dates. This limits splice risk without proving the vendor’s switch dates or removing all data errors.
* The A state snapshot matched byte for byte. [Validation](validation_B.csv) independently checked all paired follow indicators, sampled nearest-five lists, the three contrasts by era, calendar joins for zero and five other shifts and BH probabilities. [Lead checks](lead_checks.csv) report {int(ld.tests.sum()):,} comparisons and {int(ld.failures.sum()):,} failures. [Path checks](path_checks.csv) include {int(pc.comparisons.sum()):,} comparisons. [H4 checks](h4_checks.csv) include {int(hc.prefixes.sum())} truncated histories, {int(hc.arm_means.sum())} arm estimates and {int(hc.roll_filters.sum()):,} roll exclusions or inclusions. Failures would stop the replay.
"""
(OUT/'completeness_B.md').write_text(intro)
for name in ('verdict_B.md','completeness_B.md'):
    for path in re.findall(r'\]\(([^)]+)\)',(OUT/name).read_text()):
        assert path.startswith('https://') or (OUT/path).is_file(),path
