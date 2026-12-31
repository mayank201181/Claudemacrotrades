"""Supplemental topic 7. Classify only the remaining +21 leg using PMI at month-end.

Re-use case definitions and prices. A release after the original close cannot
describe that close, and a release after the month cut cannot describe the cut.
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import hypergeom

C = Path(__file__).resolve().parents[1]/'cases'


def main():
    events = pd.read_csv(C/'t07_events.csv')
    events = events[(events.k==12)&events.late&events['first']&events.panel.isin(['main','serial'])]
    paths = pd.read_csv(C/'t07_paths.csv')
    paths = paths[(paths.asset=='own')&(paths.h=='21')]
    data = events.merge(paths,on='path_id',validate='one_to_one')
    release = pd.read_csv(C/'t07_pmi.csv')
    release = release[release.calendar=='FF'].copy()
    release['date'] = pd.to_datetime(release.t,utc=True)
    assert release.date.is_monotonic_increasing and release.date.is_unique
    release = release.set_index('date').act
    out = []
    for r in data.itertuples():
        row = dict(panel=r.panel,event=r.event,metal=r.metal,dec=r.dec,signal=r.signal,
                   trigger_time_utc=r.utc,initial_pmi_date=r.pmi_at,initial_pmi=r.pmi,
                   initial_level=r.pmi_level,month_end=r.month_cut,exit=r.end,
                   to_month_pct=r.month_first_pct,from_month_pct=r.month_last_pct,status=r.status,
                   trend=r.trend,w5=r.w5,w21=r.w21,vix=r.vix,fed=r.fed,era=r.era)
        if r.status=='complete':
            assert r.month_cut>=r.signal and r.end>r.month_cut
            assert np.isclose((1+r.month_first_pct/100)*(1+r.month_last_pct/100),1+r.ret_pct/100,atol=1e-6)
            if r.dec:
                assert r.month_cut==r.year_cut and np.isclose(r.month_last_pct,r.year_last_pct)
            cut = pd.Timestamp(r.month_cut+' 15:00',tz='Asia/Shanghai').tz_convert('UTC')
            h = release[(release.index<=cut)&(release.index>=cut-pd.Timedelta(days=36))]
            row.update(month_cut_utc=cut.isoformat(),pmi_on_cut='unknown',update='unknown')
            if len(h):
                val = h.iloc[-1]
                change = h.index[-1]>pd.Timestamp(r.utc)
                row.update(month_pmi_date=h.index[-1].isoformat(),month_level=val,
                           pmi_on_cut='above' if val>50 else 'below' if val<50 else 'at',
                           update='new' if change else 'unchanged')
                if not change:
                    assert val==r.pmi_level
        out.append(row)
    table = pd.DataFrame(out)
    table.to_csv(C/'pmi_turn_cases.csv',index=False)
    result = []
    for panel,g in table[table.status=='complete'].groupby('panel'):
        for update in ['all','new','unchanged','unknown']:
            for state in ['all','below','at','above','unknown']:
                sub = g[((g['update']==update)|(update=='all')) & ((g.pmi_on_cut==state)|(state=='all'))]
                if sub.empty:
                    continue
                a,b = sub[sub.dec],sub[~sub.dec]
                k,c = (a.from_month_pct>0).sum(),(b.from_month_pct>0).sum()
                result.append(dict(panel=panel,update=update,cut_pmi=state,n=len(a),up=k,
                     median_pct=a.from_month_pct.median(),base_n=len(b),base_up=c,
                     base_median_pct=b.from_month_pct.median(),thin=len(a)<10,
                     p_up_one_sided=hypergeom.sf(k-1,len(sub),k+c,len(a)) if len(a) and len(b) else np.nan))
    q = pd.DataFrame(result)
    q['cells']=len(q)
    q['p_adj']=(q.p_up_one_sided*len(q)).clip(upper=1)
    q.to_csv(C/'pmi_turn_summary.csv',index=False,float_format='%.9g')
    print(q[(q.panel=='serial')&(q['update'].isin(['all','new']))].to_string(index=False))
    print(table[(table.panel=='serial')&table.dec][['event','initial_pmi','pmi_on_cut','update','from_month_pct']].to_string(index=False))


if __name__=='__main__':
    main()
