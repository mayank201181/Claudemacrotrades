"""Rebuild D08b item 2. Usage and pinning are in README.md."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd

from inputs import ASOF, CCY, CORE, HERE, calendars, download, live_snapshot, panels, save
from nulls import clean_support, simulate
from study import PRIMARY, PRE, Study, cuts, joint, timing
from weights import elapsed, weights

SCAN = '590753c4ef3c796014085b8ae2d3c936c4069d47'
PIN = '077239881880a78c529107ec12a842ec85d9c1c12995abe1ca745217e7d19d01'


def compare_scan(study):
    raw = subprocess.check_output(['git', 'show', f'{SCAN}:research/d08/code/t18_turns.csv'], cwd=HERE)
    assert sha256(raw).hexdigest() == PIN
    old = pd.read_csv(BytesIO(raw), parse_dates=['event', 'exit15', 'exit8', 'pre'])
    x = study.full[study.full.turn].reset_index(drop=True)
    assert x.entry.dt.year.equals(old.event.dt.year)
    z = pd.DataFrame({'year':x.entry.dt.year})
    for new, prior in [('signal','pre'), ('entry','event'), ('mark8','exit8'), ('exit','exit15')]:
        z['d08_' + new] = old[prior]
        z['changed_' + new] = old[prior] != x[new]
    z['same_allocation'] = np.all([x['w_' + CCY[c]] == old['weight_' + CCY[c]] for c in CORE], axis=0)
    for new, prior in [(PRIMARY,'spot15'), ('ex_BRL','ex_BRL'), ('fixed_15','fixed15')]:
        z['d08_' + new] = old[prior]
        z['delta_' + new] = x[new]-old[prior]
    save(z, 'scan_comparison')
    return z


def audit(studies, rates, prices, fixed):
    """Independent scalar recomputation for every turn, both calendars and all omissions."""
    for study in studies:
        key = study.keys[0]
        z = study.full
        turns = z[z.turn & z[key].notna()].copy()
        if key == PRE:
            skipped = z[z.turn & z[key].isna()]
            assert len(turns) == 6 and list(skipped.entry.dt.year) == [2001]
            assert prices.reindex([pd.Timestamp('2001-12-31')])[study.cols].isna().all().all()
        else:
            assert len(turns) == 21 and len(turns[turns.set == 'holdout']) == 7
        assert (turns.signal > turns.exit.shift()).iloc[1:].all()
        for row in turns.itertuples():
            assert study.ix[study.ix.get_loc(row.entry)-1] == row.signal
            daily = rates.loc[:row.signal, study.cols].ffill().iloc[-1]
            assert daily.notna().all()
            ix = study.ix[(study.ix >= row.entry) & (study.ix <= row.exit)]
            p = prices.loc[ix, study.cols]
            assert p.notna().all().all()
            alt = {key: weights(daily)}
            if key == PRIMARY:
                for c in CORE:
                    alt['ex_'+CCY[c]] = weights(daily.drop(c)).reindex(CORE,fill_value=0.)
                earlier = study.ix[study.ix.get_loc(row.signal)-5]
                alt.update(fixed_15=fixed, rank_08=alt[key], fixed_08=fixed,
                           lag5_15=weights(rates.loc[:earlier, CORE].ffill().iloc[-1]),
                           top1_15=weights(daily, 1))
            for k,w in alt.items():
                pnl = (p.iloc[0]/p-1).dot(w)*100
                stop = row.mark8 if k.endswith('_08') else row.exit
                assert np.isclose(getattr(row,k), pnl.loc[stop])
                if k == key:
                    assert np.isclose(row.trough, pnl.min())
                    assert np.isclose(row.worst_step, pnl.diff().min())
                    if key == PRIMARY:
                        usd = rates.US.loc[:row.signal].dropna().iloc[-1]
                        scenario = elapsed(daily, usd, row.days)
                        assert np.isclose(row.policy_15, pnl.iloc[-1] + (p.iloc[0]/p.iloc[-1]*scenario).dot(w))
    assert np.allclose(weights(pd.Series([4.,3.,3.,3.,2.])), [.5, 0, 0, 0, -.5])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--verify-live', action='store_true', help='Also verify the short-lived dated snapshot.')
    args = parser.parse_args()
    cache = args.cache.resolve()
    download(cache, args.verify_live)
    p, rates = panels(cache)
    flags = calendars()
    clock = timing(joint(flags, CORE), pd.Timestamp('2026-12-01'))
    live = pd.read_csv(HERE/'live.csv', dtype={'tff_code':str},
                       parse_dates=['spot_date','policy_date','usd_date'])
    assert (live.spot_date == ASOF).all()
    assert (live.policy_date <= ASOF).all() and (live.usd_date <= ASOF).all()
    days = (clock['exit']-clock['entry']).days
    assert np.allclose(live.static_carry, elapsed(live.policy, live.usd, days))
    if args.verify_live:
        fresh = live_snapshot(cache, rates, days)
        pd.testing.assert_frame_equal(fresh, live, check_dtype=False, check_exact=False, rtol=1e-9)
    fixed = live.set_index('area').weight
    assert np.allclose(fixed, weights(live.policy - live.usd))
    core, wide = [Study(flags, p, rates, fixed, wide=k) for k in (False, True)]
    pre = Study(flags, p, rates, fixed, pre=True)
    studies = [core, wide, pre]
    audit(studies, rates, p, fixed)
    comparison = compare_scan(core)
    stats = cuts(studies)
    nulls = simulate(studies)
    support = clean_support(core)
    save(support, 'support')
    save(core.full,'events')
    save(wide.full,'transfer')
    save(pre.full,'prior_ex_IDR')
    save(stats,'stats')
    save(nulls,'variants')
    from publish import publish
    publish(core.full,pre.full,live,clock,stats,nulls,comparison,support)
    print('EM audit complete, 21 turns × 2 calendars. 13 variants, full and holdout tests plus pre-sample transfer.')


if __name__ == '__main__':
    main()
