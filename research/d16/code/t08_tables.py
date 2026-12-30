"""Side-by-side turn statistics. Every rate and median retains its own n."""
import numpy as np
import pandas as pd
from t08_inputs import O
from t08_turns import HORIZONS,NAMES

CUT={'w5':0,'w21':0,'ma50':0,'ma200':0,'rv':1,'y5':0,'y21':0,'pos':0,'pctile':50}


def describe(v,level=0):
    v=v.dropna().astype(float)
    return dict(n=len(v),above=int((v>level).sum()),median=v.median() if len(v) else np.nan)


def versus(z,b,cut=0):
    return {**describe(z,cut),**{'base_'+k:v for k,v in describe(b,cut).items()}}


def populations(x):
    yield 'all',x
    for label,g in x.groupby('group'):
        yield label,g
    yield 'quarter incl Dec',x[x.group!='month']
    yield 'pre IORB',x[x.day<'2021-07-29']
    yield 'IORB',x[x.day>='2021-07-29']


def comparisons(x):
    measures=['anchor_bp','week_eff_bp','week_known_bp','minus5_bp','minus5_known_bp','minus3_bp',
              'last_bp','above5','final5_high','repo_any','repo_gt_1bn','reserves_move_bn',
              'above_any_week','credit_move_bn','treasuries_move_bn','fed_bills_move_bn',
              'tga_move_bn','other_rrp_move_bn','higher_after_month','outstanding_bn']
    for name in NAMES:
        measures.extend(name+'_'+key for key in HORIZONS+['end','after1','after2'])
    waits=['back_sessions','back_by_1','back_by_2','back_by_5','back_by_10','back_by_21',
           'censored','band_sessions','exact_sessions']
    rows=[]
    for label,g in populations(x):
        groups=[('all',g)]
        if label in ['all','year','quarter incl Dec']:
            for key in ['week_eff_high','week_known_high','minus5_high','minus5_known_high','minus3_high']:
                groups.extend([(key,g[g[key]]),('other_'+key,g[~g[key]])])
        for cond,h in groups:
            for item in measures+waits:
                for scope,sub,base in [('within',h,g)]+([('all_turns',h,x)] if cond=='all' and label!='all' else []):
                    rows.append(dict(group=label,condition=cond,benchmark=scope,measure=item,
                                **versus(sub[item],base[item])))
                if item in waits:
                    for scope,sub,base in [('within_above',h,g)]+([('all_above',h,x)] if cond=='all' and label!='all' else []):
                        rows.append(dict(group=label,condition=cond,benchmark=scope,measure=item,
                                    **versus(sub.loc[sub.above==True,item],base.loc[base.above==True,item])))
    pd.DataFrame(rows).to_csv(O/'t08_compare.csv',index=False,float_format='%.8g')


def by_state(st):
    rows=[]
    for a,q in st.groupby('asset'):
        current=q[q.period=='2026-12'].iloc[0]
        for tag,g in [('all',q[q.period<'2026-12']),('years',q[(q.period<'2026-12')&q.group.eq('year')])]:
            for key,cut in CUT.items():
                if g[key].count()==0:continue
                for label,mask in [('above',g[key]>cut),('at_or_below',g[key]<=cut),('unknown',g[key].isna())]:
                    h=g[mask]
                    if not len(h) and label=='unknown': continue
                    for m in HORIZONS+['level','last_bp','reserves_move_bn']:
                        rows.append(dict(sample=tag,asset=a,field=key,cut=cut,bucket=label,current=current[key],
                                         setups=len(h),measure=m,**versus(h[m],g[m],5 if m=='last_bp' else 0)))
    z=pd.DataFrame(rows)
    z.to_csv(O/'t08_splits.csv',index=False,float_format='%.7g')
    return z


def plain(v,prec=1,signed=True):
    if pd.isna(v): return '—'
    s=f'{v:+.{prec}f}' if signed and abs(v)>1e-9 else f'{v:.{prec}f}'
    return s.replace('-','−')


def print_table(x):
    out=['# Dollar turn · complete month-end record','',
        'One row per completed funding turn. [All inputs and exact dates](t08_turns.csv) · [Published vs effective](t08_daily.csv) · [Sources](t08_notes.md).',
        '','## Turn and normalization','',
        'Spread in bp over the same-day reserve rate. Anchor is ten funding sessions earlier. Week is the last effective fixing at or before D−7 calendar days. Known is the last published by then. +1 and +2 are **levels** after the final funding close. Recovery counts sessions until at or below anchor, with zero when already there. A greater-than sign marks the last observable wait. SRF uses overnight awards from launch. Δ reserves and Δ Fed credit use Wednesday stocks on or before D0 and one calendar month later. All money in USD bn. A dash means unavailable.','',
        '| D0 | Group | Anchor | Week | Known | D0 | +1 | +2 | Sessions | SRF | Δ reserves | Δ credit |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in x.itertuples():
        wait=f'>{int(r.observed_after)}' if r.censored else str(int(r.back_sessions))
        out.append('| '+' | '.join([r.day,r.group]+[plain(v,0) for v in [r.anchor_bp,r.week_eff_bp,r.week_known_bp,
                   r.last_bp,r.gap_after1,r.gap_after2]]+[wait,plain(r.standing_end,3,False),plain(r.reserves_move_bn),plain(r.credit_move_bn)])+' |')
    out+=['','## Market comparisons','','Each cell gives positive moves / n and median, then the all-turn pair on the same clock. US 4- and 13-week coupon-equivalent bills in bp. Spot moves in %, 17:00 New York or ECB reference. First leg covers the prior ten sessions to D0, D0 itself runs from the prior close. Then D0 to +1 and D0 to +2, including from the last December mark to the January mark. Longer context is **not caused by the event**.','',
        '| Cohort | Asset | D−10 → D0 | D−1 → D0 | D0 → +1 | D0 → +2 |',
        '|---|---|---|---|---|---|']
    for group,g in list(populations(x))[1:5]+[('Week >5bp',x[x.week_eff_high])]:
        for a in NAMES:
            def pair(q):
                h=describe(q)
                return f"{h['above']}/{h['n']} · "+plain(h['median'],2)
            vs=[pair(g[a+'_'+h])+' vs '+pair(x[a+'_'+h]) for h in HORIZONS[:4]]
            out.append('| '+' | '.join([group,a]+vs)+' |')
    out+=['','## Basis evidence','','DTCC Public Price Dissemination, CFTC cumulative rates reports via [published monthly statistics](t08_sources.csv). 3m OIS spread on non-USD leg vs flat SOFR, bp. These medians describe the entire UTC trade month. They cannot measure D0 or the first two sessions. For comparison, the last column is the median and n of all released monthly medians for the same pair. Fewer than ten transactions suppresses a month.','',
          '| Trade month | Pair | Trades | Active days | Published median | All released months |',
          '|---|---|---:|---:|---:|---:|']
    basis=pd.read_csv(O/'t08_basis.csv')
    for r in basis.itertuples():
        b=basis.loc[basis.series==r.series,'median']
        out.append('| '+' | '.join([r.month,r.series[5:].upper(),str(r.n),str(r.n_days_with_trades),plain(r.median,3),
                                    f'{plain(b.median(),3)} ({b.count()})'])+' |')
    (O/'t08_tables.md').write_text('\n'.join(out)+'\n')


if __name__=='__main__':
    x=pd.read_csv(O/'t08_turns.csv')
    x=x[x.complete]
    comparisons(x)
    s=by_state(pd.read_csv(O/'t08_state.csv'))
    print_table(x)
    print(s.query('sample=="years" and asset=="gap" and measure=="last_bp" and bucket!="unknown"')[
        ['field','bucket','current','n','above','median','base_n','base_above','base_median']].round(2).to_string(index=False))
