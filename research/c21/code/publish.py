"""C20-compatible machine-readable snapshot and compact reference tables."""
from __future__ import annotations
import json
import math
import numpy as np
import pandas as pd
from design import ROOT,ASOF,LIVE,RULES
from sources import D,T,save
from run_lean import LABELS,iso,tidy

DATE='2026-12-26'
REF={k:v[0].name for k,v in RULES.items()}
NAMES={'NFP':'Nonfarm payrolls','ADP':'ADP private payrolls','JOLTS':'JOLTS openings',
       'U3':'Unemployment rate','AHE':'Hourly earnings m/m'}
CHANGE={
    'NFP':'Claims, November openings and December ADP enter as misses against their own polls. '
          'On the final scale, the broad upside and downside scenarios cross the gate. A new input cannot confer grade A.',
    'U3':'Prior rate is fixed. A later continuing-claims miss above +60.5k or below -80.9k only turns the secondary slack rule.',
    'AHE':'The calendar is fixed. A different survey changes the hurdle for the print but leaves the calendar correction unchanged.',
    'JOLTS':'December ISM is simultaneous and measures a different month. No scheduled earlier update to the hiring rule.',
    'ADP':'With continuing claims on poll, 31 December initial claims below 171.53k or above 211.84k would trigger '
          'mechanical upside or downside on the final scale. 7 January is too late.'}


def read(name):
    return pd.read_csv(T/(name+'.csv'))


def dump(x,file):
    def clean(val):
        if isinstance(val,dict):
            return {k:clean(v) for k,v in val.items()}
        if isinstance(val,list):
            return [clean(z) for z in val]
        if isinstance(val,np.generic):
            return clean(val.item())
        if isinstance(val,float) and not math.isfinite(val):
            return None
        return val
    (ROOT/file).write_text(json.dumps(clean(x),indent=2,ensure_ascii=False,allow_nan=False)+'\n')


def market(code):
    asset='USDJPY' if code=='ADP' else 'TY'
    def sub(t):
        return t[(t.release==code)&t.model.eq(REF[code])&t.asset.eq(asset)&t.point.eq('day26')]
    x=sub(read('market_calls'))
    f=x[x.horizon=='m60'].set_index('outcome')
    p=sub(read('pricing_reference'))
    p=p[p.window=='pre60'].iloc[0]
    b=read('market_baseline')
    q=b[(b.release==code)&(b.asset==asset)&b.case.eq('ordinary')&b.window.eq('m60')].iloc[0]
    y=dict(asset=asset,horizon='60m',unit='price bp',polarity=(-1 if asset=='TY' else 1)*(-1 if code=='U3' else 1),
           basis='Median return signed by the numerical call and asset polarity. Positive follows the call.',
           right_n=f.at['right','n'],right_med=f.at['right','signed_med'],wrong_n=f.at['wrong','n'],
           wrong_med=f.at['wrong','signed_med'],tie_n=f.at['exact','n'] if 'exact' in f.index else 0,
           ordinary_abs_med=q.event_med,matched_abs_med=q.matched_med,matched_n=q.n,
           pre_window='prior 60 minutes',pre_n=p.n,pre_aligned=p.aligned/p.n,
           priced_med=p.priced_med,unpriced_med=p.contrary_med,
           last_input_drift='tables/pricing_reference.csv')
    return y


def publish():
    now=read('today').query("run=='all'")
    ledger=read('input_clocks')
    cal=read('calendar').set_index('release')
    c=read('conditional_frequencies')
    f=read('grades')
    short=[]
    panels=[]
    for code in ['JOLTS','ADP','NFP','U3','AHE']:
        model=REF[code]
        row=cal.loc[code]
        live=now[now.release==code]
        r=live[(live.model==model)&live.point.eq('day26')].iloc[0]
        side=int(r.lean)
        g=f[(f.release==code)&f.model.eq(model)&f.point.eq('day26')&f.run.eq('all')].iloc[0]
        active=(r.grade=='A' and side!=0)
        a=c[(c.release==code)&(c.model==model)&(c.point=='day26')&c.call.eq(side)].iloc[0]
        m=market(code)
        inputs=ledger[(ledger.release==code)&ledger.period.eq(LIVE[code])&ledger.by_26th].copy()
        inputs['time_utc']=inputs.time_utc.map(iso)
        l=live[live.model.isin([k.name for k in RULES[code]])].copy()
        l['mechanical']=l.lean.map(LABELS)
        basis=['point','model','grade','q','ready','mechanical','raw','gate','p','hits','n',
              'hits_above','n_above','hits_below','n_below']
        card=dict(release=code,name=NAMES[code],period=LIVE[code],time_utc=iso(row.utc),
           time_sgt=pd.Timestamp(row.sgt).isoformat(),unit=row.unit,consensus=row.poll,
           source='TradingView via codex-inputs 7347b50, row '+str(row.TV_row),snapshot_utc=ASOF,
           snapshot_precision='approximate, per source README',consensus_type='calendar poll snapshot',
           checks=[dict(source=row.other,value=row.other_poll,snapshot_utc=row.other_snapshot)],
           last_calendar=row.previous,prior_first_archive=row.prior_archive,
           lean=LABELS[side] if active else 'none',p=r.p if active else None,n=int(r.n),hits=int(r.hits),
           grade=r.grade,reference=model,information_point='day26',as_of=DATE,market=m,
           mechanical=LABELS[side],mechanical_p=r.p,mechanical_same_state=dict(
                n=a.n,above=a.above,exact=a.exact,below=a.below,probability_above=a.above/a.n,
                probability_exact=a.exact/a.n,probability_below=a.below/a.n),
           why_rejected=r.why,threshold=float(r.gate),raw=float(r.raw),what_changes=CHANGE[code],
           rules=tidy(l[basis]),inputs=tidy(inputs[['model','series','reference','time_utc','actual','source','clock']]),
           input_convention='Signed features as entered in the frozen walk. See frozen.md and tables/current_inputs.csv.')
        panels.append(card)
        short.append(dict(release=code,period=LIVE[code],sgt=row.sgt,poll=row.poll,last=row.previous,unit=row.unit,
                 decision=card['lean'],grade=r.grade,model=model,raw=r.raw,gate=r.gate,mechanical=LABELS[side],
                 mechanical_p=r.p,state_above=a.above,state_exact=a.exact,state_below=a.below,
                 above_hits=r.hits_above,above_n=r.n_above,below_hits=r.hits_below,below_n=r.n_below,
                 early_hits=g.early_hits,early_n=g.early_n,late_hits=g.late_hits,late_n=g.late_n,
                 early_gain=g.early_gain,late_gain=g.late_gain,q=r.q,
                 asset=m['asset'],m60_right_med=m['right_med'],m60_wrong_med=m['wrong_med']))
    save(pd.DataFrame(short),'front_page')
    dump(panels,'leans.json')


def evidence():
    rows=[]
    def item(topic,headline,n,base,caveat,assets,grade,reason):
        rows.append(dict(topic=topic,headline=headline,n=n,base_rate=base,caveat=caveat,assets=assets,
                         as_of=DATE,grade=grade,why_rejected=reason))
    item('December payrolls against 70k',
         'Both survey-week claims series undershot their polls. Payrolls beat in 31 of 55 such months. The frozen news rule is silent.',
         55,'Payrolls beat in 111 of 203 releases overall. In this subset 31 beat and 24 missed.',
         'The final news rule fell from 33/59 through 2018 to 22/46 thereafter. The historical early walk still uses the final payroll poll.',
         ['NFP','TU','TY','USDJPY'],'C','No gate crossing. The later error is higher and the sign test fails.')
    item('Negative payroll first releases',
         'Outside recession months the next payroll print beat only 8/17 times. The negative print itself was revised up 10/17 times.',
         17,'Median next error −17k. Median first revision +15k. All 37 forward pairs gave 16 beats and 15 upward revisions.',
         'NBER classification is retrospective. October 2025 was first released alongside November. November 2026 is pending.',
         ['NFP','TU','TY'],'C','The two outcomes differ. Neither direction survives the joint shuffle test.')
    item('Unemployment rounding and the poll',
         'When the prior exact rate was above the displayed tenth and the poll was up 0.1 point, unemployment missed low 10 times and matched six. No upside miss.',
         16,'Among all 27 polls up a tenth, 17 missed low, seven matched and three missed high.',
         'The upper-half subset has the same low-miss frequency as the broader group. The prior was 4.0280%, just 0.0220 point below 4.05%.',
         ['U3','TU','TY'],'C','The independent rounding rule got 58/132 and raises absolute error in both halves. The cell was inspected after the freeze.')
    item('Hourly earnings calendar',
         'With 20 weekdays and the 15th outside the reference week, 53/88 wage prints missed low. At a 0.3% poll it was 16/30.',
         88,'All 203 reports gave 88 below, 53 exact and 62 above. Among matching December calendars, four missed low out of eight.',
         'Full calendar signs survive the pooled test. The hit count fell from 44/80 to 32/72 and later MAE rose.',
         ['AHE','TU','TY'],'B','The two calendar inputs partially offset this month. No gate crossing or later error improvement.')
    item('ADP at 40k',
         'The early claims model got 41/84, with 42 wrong and one exact. Current weekly data point the other way from the final-window claims calculation.',
         84,'On early upside calls 26/54 were correct. On downside calls 15/30 were correct.',
         'The weekly bridge has no prior early calls. Claims on 7 January arrive after ADP.',
         ['ADP','USDJPY'],'D','The early claims rule raises absolute error in both halves.')
    item('ADP as a payroll input after August 2022',
         'Only 22/51 surprises agreed. After 30 ADP misses, payrolls still beat 21 times.',
         51,'Payrolls beat on 34/51 dates. The gated single-input rule got 1/7 in the new regime.',
         'The old Pearson correlation was dominated by 2020. The new rank correlation is −0.016.',
         ['NFP','ADP'],'D','The full gated rule got 45/93 and raised absolute error in both halves.')
    item('November job openings at 7.75m',
         'The hiring rule gives a mechanical downside indication. Below calls got 21/38, or 55% with smoothing.',
         76,'All calls 45/76 versus 40 always above and 35 always below, with one exact print.',
         'ISM manufacturing and JOLTS coincide. Neither the opening count nor the market move can be inferred from the manufacturing release.',
         ['JOLTS','TY','USDJPY'],'B','Small improvements in both halves, no pooled rejection. January reference-month streaks do not apply to November.')
    item('Two-year reaction when payrolls and unemployment conflict',
         'Since 2019 the first-hour two-year direction followed unemployment in all eight conflicts where the two revisions erased or reversed the headline miss.',
         8,'On 28 other complete conflicts the split was 15 for payrolls and 13 for unemployment. One further event lacked a comparable revision.',
         'Price response, not a forecast. Revisions arrive with the print. Same-clock news and annual benchmarks can confound the result.',
         ['TU','TY','US 2y','US 10y'],'C','Eight observations. Within-year shuffle p 0.0046, pooled q 0.223. No pre-release information in this cell.')
    dump(rows,'codex_research.json')


def thin():
    x=read('thin_cases')
    kept=x[(x.n<=10)&(x.hits==x.n)]
    keys=['release','point','run','model','case','n','hits','p_shuffle','q']
    tab=kept.groupby(keys).agg(dates=('time_utc',lambda t:'|'.join(t.str[:10]))).reset_index()
    save(tab,'perfect_cells')


if __name__=='__main__':
    publish()
    evidence()
    thin()
