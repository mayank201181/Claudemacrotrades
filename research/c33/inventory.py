"""Publish only market audit counts, provenance, time conventions and costs."""
from pathlib import Path
import shutil

import pandas as pd

from acquire import C24, stage
from rules import ASSET, DATA, LAST, MARKETS, ROOT, WORK, write_csv


def publish():
    stage()
    import design
    source = ROOT/'sources'
    source.mkdir(exist_ok=True)
    for name in ('fx_clock','fx_scope','market_clocks','market_receipts','market_segments',
                 'market_checks','intraday_sources','intraday_coverage','options_receipts',
                 'cot_releases','cot_coverage','partial_ranges','range_sources','yield_ranges',
                 'roll_checks','fx_asof','fx_ny_coverage'):
        x = pd.read_csv(DATA/(name+'.csv'), dtype=str, keep_default_na=False)
        if 'bytes' in x:
            x['bytes'] = pd.to_numeric(x['bytes']).astype('Int64')
        if 'market' in x.columns:
            x = x.loc[~x.market.eq('SOX')]
        write_csv(x, 'sources/'+name+'.csv')
    shutil.copyfile(DATA/'roll_days.csv', ROOT/'roll_days.csv')
    fees = design.costs().rename(columns={'basis':'cost_basis'}).drop(columns=['asset_class','option_extra_fraction_of_premium'])
    table = pd.read_csv(DATA/'coverage.csv')
    table = table.loc[table.market.isin(MARKETS)].merge(fees, on='market', validate='one_to_one')
    table['class'] = table.market.map(ASSET)
    assert set(table.market) == set(ASSET)
    table['cost_grid'] = 'https://github.com/mayank201181/Claudemacrotrades/blob/'+C24+'/research/c24/code/design.py'
    table['aux_ohlc_dates'] = [len(set().union(*[set(pd.read_parquet(p).index)
                                for p in (WORK/'auxiliary').glob(m+'*.parquet')])) for m in table.market]
    table['n_any_ohlc'] = table.n_ohlc + table.aux_ohlc_dates
    assert table.n_any_ohlc.le(table.n).all()
    table['stale_calendar_days'] = (pd.Timestamp(LAST)-pd.to_datetime(table['last'])).dt.days
    write_csv(table, 'markets.csv')


if __name__ == '__main__':
    publish()
