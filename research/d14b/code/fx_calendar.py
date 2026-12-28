"""Pre-1990 H.10 source coverage. Run after fx.py, no change to any grade or D14 row.

Supplementary sensitivity only. The scan calendar removes federal holidays on
which three core pairs are absent. Before 1986 that leaves dates with no H.10
bilateral fix in any currency. Compare the exact D14 filter with treating just
those all-blank H.10 rows as non-fixing dates. Do not remove single-name gaps.
The H.15 1y/3y/5y/10y cross-check is context, not a selection criterion.
"""
from pathlib import Path
import re
from zipfile import ZipFile

import numpy as np
import pandas as pd
from fx import FX, LEGACY, T, baskets, chosen, dxy, home, paths, save, stat, t12_freeze
from references import fed_grid


def source_gaps():
    old = fed_grid().loc[:'1985-12-31']
    gaps = old.index[old.isna().all(axis=1)]
    raw = ZipFile('.cache/sale/h15.zip').read('H15_data.xml').decode()
    cross = {}
    for tenor in (1,3,5,10):
        part = raw.split(f'SERIES_NAME="RIFLGFCY{tenor:02d}_N.B"',1)[1].split('</kf:Series>',1)[0]
        cross[tenor] = set(re.findall(r'OBS_STATUS="A" OBS_VALUE="[^"]+" TIME_PERIOD="([0-9-]+)"',part))
    def calendar_note(d):
        if d.month==11 and d.weekday()==1 and 2<=d.day<=8:
            return 'Tuesday after first Monday in November (election calendar)'
        if d.month==2 and d.day in [12,13]:
            return 'Lincoln birthday or following Monday'
        if d.month==10 and d.weekday()==0 and 22<=d.day<=28:
            return 'Fourth Monday in October (former Veterans observance)'
        if d.month==5 and d.day==30:
            return 'Traditional Memorial date'
        if d==pd.Timestamp('1977-07-14'):
            return 'New York blackout, possible outage rather than closure'
        if d==pd.Timestamp('1985-01-21'):
            return 'Third Monday in January 1985, pre-federal MLK observance'
        return 'Unknown'
    rows = []
    for d in gaps:
        stamp = str(d.date())
        rows.append(dict(date=stamp,h10_prints=int(old.loc[d].notna().sum()),
                         h15_tenors_printed=' '.join(str(k) for k,v in cross.items() if stamp in v),
                         note=calendar_note(d)))
    save(pd.DataFrame(rows),'h10_blanks')
    return gaps


def rebuild(gaps):
    dx = dxy()
    d = pd.DataFrame({'dx_date':dx.index,'dx':dx,'dx_ma50':dx.rolling(50).mean()})
    monthgap = 100*(dx/dx.rolling(50).mean()-1)
    last = monthgap.groupby(monthgap.index.strftime('%Y-%m')).tail(1)
    last.index = last.index.strftime('%Y-%m')
    old_load = t12_freeze.load
    out = []
    try:
        for cc in FX:
            tape = home(cc)
            if tape.index.min()>=pd.Timestamp('1990-01-01'):
                continue
            for cal,series in [('D14',tape),('no H10 fixing',tape[~tape.index.isin(gaps)])]:
                t12_freeze.load = lambda asset: series
                f,_ = t12_freeze.formation(('HOME_'+cc,cc,'FX',pd.Period('1972-01','M'),
                                            pd.Period('1989-12','M')),d)
                f['calendar'] = cal
                f['gap50'] = f.month.map(last)
                f['lag_gap50'] = 100*(f.dx/f.dx_ma50-1)
                f['legacy'] = False
                p = paths(series,(4,)).shift(-1)
                for suffix in ('','_date','_dec','_jan'):
                    f['r5'+suffix] = p['d4'+suffix].reindex(f.date).values
                out.append(f)
    finally:
        t12_freeze.load = old_load
    return pd.concat(out,ignore_index=True)


def main():
    gaps = source_gaps()
    frame = rebuild(gaps)
    counts = frame[frame.dec].groupby(['calendar','month','status']).size().unstack(fill_value=0)
    counts['closing_dxy_gap_pct'] = frame[frame.dec].groupby(['calendar','month']).gap50.first()
    save(counts.reset_index(),'h10_coverage')
    valid = frame[frame.status.eq('ok')].copy()
    core = pd.read_csv(T/'2_panel.csv',parse_dates=['date','r5_date'])
    legacy = core[core.legacy & core.month.lt('1990-01')]
    detail,figures = [],[]
    fields = ['month','date','symbol','legacy','location','move','gap50','lag_gap50',
              'r5_date','r5','r5_dec','r5_jan']
    for cal,g in valid.groupby('calendar'):
        for universe in ('original','with legacy'):
            q = g[fields].copy()
            if universe=='with legacy':
                q = pd.concat([q,legacy[fields]],ignore_index=True)
            for spec,trend in [('closing','gap50'),('lagged','lag_gap50')]:
                selected = chosen(q,trend=trend)
                detail.append(selected.assign(calendar=cal,universe=universe,clock=spec))
                b = baskets(selected)
                for label,part in [('December',b[b.m==12]),('other',b[b.m!=12])]:
                    figures.append(dict(calendar=cal,universe=universe,clock=spec,
                                        months=' '.join(part.index),**stat(part,label)))
    audit = pd.DataFrame(figures)
    # Strict rows must reproduce the earlier analysis exactly.
    for spec,file in [('closing','2_fresh.csv'),('lagged','2_lag_fresh.csv')]:
        prior = pd.read_csv(T/file).set_index('test')
        for r in audit[(audit.calendar=='D14')&(audit.clock==spec)].itertuples():
            label = 'pre-1990 '+r.universe
            if r.test=='other':
                label = label.replace(' original','')+' other'
            row = prior.loc[label]
            assert (r.hits,r.n)==(row.hits,row.n)
            np.testing.assert_allclose(r.mean,row['mean'],atol=1e-8)
    save(audit,'h10_check')
    save(pd.concat(detail,ignore_index=True),'h10_members')
    print(audit.drop(columns='months').to_string(index=False))


if __name__=='__main__':
    main()
