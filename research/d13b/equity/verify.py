"""Result checks using the exported ledgers and D13's frozen inputs."""
from pathlib import Path
import json
import pandas as pd
import numpy as np
from sources import read

ROOT = Path(__file__).resolve().parent


def get(name):
    return pd.read_csv(ROOT / f'{name}.csv')


def verify():
    stats = json.loads((ROOT / 'stats.json').read_text())
    assert stats['draws'] >= 10000 and 0 < stats['raw_p'] <= stats['search_p'] <= 1
    assert (stats['raw_exceedances']+1)/(stats['draws']+1) == stats['raw_p']
    assert (stats['adjusted_exceedances']+1)/(stats['draws']+1) == stats['search_p']
    search = get('search')
    assert len(search) == stats['cells'] and search.cell.is_unique
    events = get('events')
    assert not events.duplicated(['test','year']).any()
    local = events[events.test=='D13'].set_index('year')
    d13 = read('spreads')
    d13 = d13[(d13.group=='Equities') & d13.turn.str.endswith('-12')].copy()
    d13.index = d13.turn.str[:4].astype(int)+1
    assert np.allclose(local.spread, d13.spread20.reindex(local.index), equal_nan=True, rtol=1e-5)
    valid = local.dropna(subset=['spread','condition_gap'])
    case = valid[valid.condition_gap>0]
    assert (len(valid),valid.hit.sum(),len(case),case.hit.sum()) == (25,13,10,9)
    pairs = get('matched')
    assert set(pairs.year) == set(case.index) and pairs.control_year.is_unique
    assert (pairs.control_gap50<=0).all()
    assert np.allclose(pairs.spread, valid.loc[pairs.year].spread)
    assert np.allclose(pairs.control_spread, valid.loc[pairs.control_year].spread)
    for row in get('replications').itertuples():
        sample = events[events.test==row.test].dropna(subset=['spread','condition_gap'])
        high = sample[sample.condition_gap>0]
        assert (len(sample),sample.hit.sum(),len(high),high.hit.sum()) == (
            row.all_n,row.all_hits,row.high_n,row.high_hits)
    grid = get('fragility')
    assert len(grid) == 80 and not grid.duplicated(['horizon','ma','k']).any()
    assert set(get('leave_one_out').omitted) == set(valid.index)
    x = get('excursions').set_index(['test','year'])
    p = get('paths').pivot(index=['test','year'],columns='session',values='winners_less_losers_pp').reindex(x.index)
    assert not p.isna().any().any() and p.shape == (len(x),21)
    assert np.allclose(p[0],0) and np.allclose(p[20], x.spread20_pp)
    assert np.allclose(-p.max(axis=1),x.adverse_pp) and np.allclose(-p.min(axis=1),x.favourable_pp)
    assert np.allclose(p.loc['D13',20].sort_index(),valid.spread.sort_index())
    for field in ['adverse','favourable']:
        assert np.allclose(x[field+'_pp']/x.range20_pp,x[field+'_x'],equal_nan=True)
    for key in ['best','worst']:
        assert (get('current').side==key).sum()==6
    t = stats['today']
    threshold = t['cutoff_flat']
    assert np.isclose(threshold,(t['known46']+3*t['last']+threshold)/50)
    assert (ROOT / 'equity.png').read_bytes().startswith(b'\x89PNG')
    print('Verified D13 year-by-year, independent counts, paired cases, grid, paths, shuffles and switch.')


if __name__ == '__main__':
    verify()
