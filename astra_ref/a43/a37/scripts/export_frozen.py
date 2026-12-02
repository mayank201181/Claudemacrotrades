"""Export the frozen panel in the desk input format. Run outside the source directory."""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from hps.data import REVERSED_CROSSES, load_prices
from hps.sources import DirectorySource, load_source


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('--format', choices=['csv','parquet'],default='csv')
    p.add_argument('--derive', action='store_true', help='calculate synthetic closing prices from their source legs')
    args = p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    if any(args.output.iterdir()):
        p.error('output directory must be empty to avoid mixing old and new feeds')
    prices = load_prices(ROOT/'data'/'prices.csv')
    info = pd.read_csv(ROOT/'data_map.csv',keep_default_na=False).set_index('id')
    rows = []
    for asset in prices:
        source = info.loc[asset]
        derived = args.derive and bool(source.compute_method)
        clock = ''
        if 'H.10 New York noon' in source.observation_reference:
            clock = 'NY_NOON_H10'
        elif source.provider == 'ECB EXR':
            clock = 'ECB_REFERENCE'
        elif asset in {'SPX','NASDAQ','RTY','STI','EWZ','TLT','GLD','USO','BRENT','WTI','COPPER','NATGAS'}:
            clock = 'US_REGULAR_CLOSE'
        elif asset in {'US2Y','US5Y','US10Y','US30Y','US2Y10Y','US5Y30Y','US2Y30Y'}:
            clock = 'US_TREASURY'
        elif asset in {'EU2Y','EU10Y'}:
            clock = 'ECB_AAA_CURVE'
        if source.compute_method and source.asset_class=='fx' and asset!='EURHUF':
            clock = 'NY_NOON_H10'
        left, right = source.leg1, source.leg2
        if asset in REVERSED_CROSSES:
            left, right = right, left
        rows.append({'asset':asset,'asset_class':source.asset_class,'fixing':clock,
                     'provider':source.provider,'unit':'percent' if source.asset_class=='rates' else 'price',
                     'operation':source.compute_method if derived else '',
                     'left':left if derived else '', 'right':right if derived else ''})
        if not derived:
            out = prices[asset].dropna().rename('close').reset_index()
            path = args.output/(asset+'.'+args.format)
            if args.format == 'csv':
                out.to_csv(path,index=False,float_format='%.15g')
            else:
                out.to_parquet(path,index=False)
    pd.DataFrame(rows).to_csv(args.output/'metadata.csv',index=False)
    loaded = load_source(DirectorySource(args.output)).prices.reindex_like(prices)
    np.testing.assert_allclose(loaded,prices,rtol=1e-11,atol=1e-12,equal_nan=True)
    print(f'Round trip matched {len(prices.columns)} assets on {len(prices)} observation dates.')


if __name__ == '__main__':
    main()
