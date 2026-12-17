"""Check early broker labels without changing any C12 horizon or event selection."""
from pathlib import Path

import numpy as np
import pandas as pd

from panel import save
from scan import read


def compare():
    ref = read('work/early_reference.csv').set_index(['bank', 'date']).home_value
    assert ref.index.is_unique
    ev = read('events.csv')
    x = ev[(ev.kind == 'decision') & ev.fx_mark.str.startswith('D03 single')].copy()
    report = x[['id', 'bank', 'date', 'fx_5d_start', 'fx_pre_date', 'fx_0_date',
                'fx_1_date', 'fx_5_date', 'd03_passes']].copy()
    # Compare the same calendar marks. Never switch to the next available day in a different feed.
    def level(field):
        idx = pd.MultiIndex.from_arrays([x.bank, x[field]])
        return ref.reindex(idx).to_numpy()

    pre = level('fx_pre_date')
    for suffix, (a, b) in {
        '5d': (level('fx_5d_start'), pre), '0': (pre, level('fx_0_date')),
        '1': (pre, level('fx_1_date')), '5': (pre, level('fx_5_date')),
    }.items():
        v = 100 * (b / a - 1)
        orig = x[f'fx_{suffix}_pct'].to_numpy()
        report[f'fx_{suffix}_pct'] = orig
        report[f'ref_{suffix}_pct'] = v
        flip = (v > 0) != (orig > 0) if suffix == '5d' else (v < 0) != (orig < 0)
        ok = np.isfinite(v) & np.isfinite(orig)
        report[f'changed_{suffix}'] = np.where(ok, flip.astype(float), np.nan)
        print(suffix, 'changes / paired', flip[ok].sum(), '/', ok.sum(),
              'D03 passes', flip[ok & x.d03_passes.eq(1)].sum(), '/', (ok & x.d03_passes.eq(1)).sum())
    save(report, Path('code/clock_audit.csv'))


if __name__ == '__main__':
    compare()
