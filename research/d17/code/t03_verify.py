"""Checks independent of the signal and randomisation functions."""
import json

import numpy as np
import pandas as pd

from common import D, END, daily

C = D / 'cases'


def table(name):
    return pd.read_csv(C / f't03_{name}.csv')


def check():
    source = table('inputs')
    assert len(source) == 359 and source.h6_status.eq('verified').sum() == 335
    p = table('monthly')
    primary = p[p.mode_id.eq('archive_eom')].reset_index(drop=True)
    # Rebuild all 335 real-time peaks from the release's own 12 observations.
    peaks = []
    for i,r in source.iterrows():
        if r.h6_status != 'verified':
            continue
        history = [r.m2_archived_usd_bn]+[r[f'm2_lag{k}_usd_bn'] for k in range(1,12)]
        debt = source.debit_usd_mn.iloc[i-11:i+1].to_numpy()[::-1]
        peaks.append(max(debt/np.array(history)/10))
    dd = 100*(1-primary.ratio_pct / np.array(peaks))
    assert np.allclose(dd,primary.ratio_dd_pct,atol=3e-6)
    for k in (5,10,15):
        flags = [i for i in range(1,len(dd)) if dd[i]>=k>dd[i-1]]
        assert flags == primary.index[primary[f'ratio_{k}'].eq(True)].tolist()
    assert primary.iloc[-1].month == '2026-11'
    assert primary.iloc[-1].h6_release == '2026-12-22'
    assert pd.isna(primary.iloc[-1].entry) and primary.iloc[-1].ratio_10
    assert round(dd.iloc[-1],2)==11.50
    assert p.loc[p.mode_id.eq('archive_21d') & p.month.eq('2026-11'),'entry'].item()=='2026-12-22'
    assert primary.extreme_start.eq(True).sum()==4 and primary.extreme.eq(True).sum()==29
    assert (primary.entry.dropna() >= primary.h6_release.iloc[:-1]).all()
    # Early observations used only after the initial vintage was released.
    assert primary.entry.dropna().min() == '1999-02-26'
    s = daily('^GSPC').close
    assert s.index[-1]==END
    windows = table('windows')
    done = windows[windows.status.eq('complete')]
    idx = s.index.get_indexer(pd.to_datetime(done.entry))
    term = s.index.get_indexer(pd.to_datetime(done.exit))
    assert (idx>=0).all() and np.array_equal(term-idx, done.horizon)
    marks = s.to_numpy()
    lows = np.array([marks[i:j+1].min() for i,j in zip(idx,term)])
    np.testing.assert_allclose(100*(lows/marks[idx]-1),done.worst_from_entry_pct,atol=1e-5)
    np.testing.assert_allclose(100*(marks[term]/marks[idx]-1)-.05,done.long_net_pct,atol=1e-5)
    legs = table('legs')
    left = s.index.get_indexer(pd.to_datetime(legs.start_date))
    right = s.index.get_indexer(pd.to_datetime(legs.end_date))
    assert np.array_equal(right-left,legs.sessions)
    np.testing.assert_allclose(100*(marks[right]/marks[left]-1),legs.gross_pct,atol=1e-5)
    boundary = right[legs.leg < legs.legs]
    assert np.all(s.index[boundary].year+1 == s.index[boundary+1].year)
    # Validate all grouped counts, means, adjusted tails and horizon coverage.
    cases = table('cases')
    events = cases[cases.status.eq('complete') & ~cases.rule.eq('expost_peak')]
    group = ['mode_id','rule','horizon']
    by = events.groupby(group)
    tests = table('tests').set_index(group)
    assert len(tests)==168 and tests.tests.eq(1008).all()
    assert tests.index.is_unique and tests.index.difference(by.size().index).empty
    np.testing.assert_array_equal(tests.n,by.size().reindex(tests.index))
    np.testing.assert_allclose(tests.mean_net_pct,by.long_net_pct.mean().reindex(tests.index),atol=1e-5)
    for name in [c for c in tests if c.endswith('_adjusted')]:
        assert tests[name[:-9]].between(0,1).all()
        np.testing.assert_allclose(tests[name],np.minimum(tests[name[:-9]]*1008,1))
    # Recreate the matched 10% comparator separately from the monthly bucket labels.
    z = primary.merge(done[done.mode_id.eq('archive_eom') & done.horizon.eq(63)],on='month')
    z = z[z.ratio_10.notna()].copy()
    z['band'] = np.searchsorted([5,10,15],z.spx_now_dd_pct.to_numpy(),side='right')
    z['up'] = z.prior_21s_pct > 0
    matched = z.groupby(['band','up']).long_net_pct.transform('mean')
    event = z.ratio_10.eq(True)
    assert len(z)==331 and event.sum()==10
    assert np.isclose(matched[event].mean(), tests.at[('archive_eom','ratio_10',63),'matched_mean_net_pct'])
    split = table('splits')
    for (rule,h,field), rows in split.groupby(['rule','horizon','split']):
        k = ('archive_eom',rule,h)
        assert rows.n.sum() == tests.at[k,'n'] and rows.base_n.sum()==tests.at[k,'base_n']
    arm = events[events.rule.eq('ratio_10') & events.horizon.eq(21)]
    a = arm[(arm.mode_id=='archive_eom') & (arm.month=='2020-01')].iloc[0]
    b = arm[(arm.mode_id=='revised_eom') & (arm.month=='2020-02')].iloc[0]
    assert (a.entry,a.exit,b.entry,b.exit)==('2020-02-28','2020-03-30','2020-03-31','2020-04-30')
    assert round(a.long_net_pct,2)==-11.14 and round(b.long_net_pct,2)==12.63
    result = json.loads((D/'notes/t03_result.json').read_text())
    assert result['n']==10 and result['grade']=='D' and result['as_of']==str(END.date())
    print(f'T03 verified {len(peaks)} releases, {len(done)} complete paths, {len(legs)} legs, '
          f'{len(tests)} test rows, {len(split)} splits')


if __name__=='__main__':
    check()
