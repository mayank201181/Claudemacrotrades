"""One-year right-censoring measured on actual observed pair calendars.

Counterfactual expiry cohorts may contain pre-lookback entries. These dates are
already observable at the cutoff. They answer a different, explicitly named
question from the start-date cohort used in the app.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np
import pandas as pd


TENORS = (21, 42, 63, 84, 105, 126, 252, 504, 756)
ANCHORS = ('EURUSD', 'USDJPY', 'AUDUSD', 'USDCNH', 'USDMXN', 'USDKRW', 'SPX',
           'GOLD', 'BRENT', 'US10Y', 'US2Y10Y', 'NIKKEI', 'USDINR')


def run(root: Path, asof: pd.Timestamp) -> None:
    prices = pd.read_csv(root / 'data/prices.csv', index_col=0, parse_dates=True)
    prices = prices.loc[:asof].sort_index()
    cutoff = asof - pd.DateOffset(years=1)
    rows = []
    for anchor in ANCHORS:
        if anchor not in prices:
            continue
        anchor_dates = prices[anchor].dropna().index
        for candidate in prices:
            if anchor == candidate:
                continue
            index = anchor_dates.intersection(prices[candidate].dropna().index)
            if index.empty:
                continue
            recent = index[index >= cutoff]
            for tenor in TENORS:
                if len(index) < tenor + 1:
                    continue
                s, e = index[:-tenor], index[tenor:]
                start_cohort = s >= cutoff
                expiry_cohort = e >= cutoff
                n = int(start_cohort.sum())
                m = int(expiry_cohort.sum())
                rows.append((anchor, candidate, tenor, str(asof.date()), len(recent),
                             n, m, max(0, (len(recent)-1)//tenor),
                             str(s[-1].date()) if n else '', str(e[-1].date()),
                             len(recent)-n, m-n))
    columns = ['anchor','candidate','tenor','as_of','observed_closes_1y',
               'matured_starts_1y','matured_expiries_1y','max_disjoint_1y',
               'last_eligible_start_1y','last_observed_expiry','unmatured_starts_1y',
               'prior_year_starts_in_expiry_cohort']
    frame = pd.DataFrame(rows, columns=columns)
    frame.to_csv(root / 'truncation_cells.csv.gz', index=False,
                 compression={'method':'gzip','mtime':0})
    frame['matured_share'] = frame.matured_starts_1y / frame.observed_closes_1y.replace(0,np.nan)
    frame['has_any'] = frame.matured_starts_1y > 0
    frame['meets_20_windows'] = frame.matured_starts_1y >= 20
    # Exclude stale/short source histories from the median, retain them in detail.
    current = frame.loc[frame.observed_closes_1y >= 180]
    summary = current.groupby('tenor',as_index=False).agg(
        pair_calendars=('candidate','size'), median_closes=('observed_closes_1y','median'),
        median_matured_starts=('matured_starts_1y','median'),
        median_matured_expiries=('matured_expiries_1y','median'),
        median_matured_share=('matured_share','median'),
        median_disjoint=('max_disjoint_1y','median'), has_any=('has_any','sum'),
        meets_20_windows=('meets_20_windows','sum'))
    summary.to_csv(root / 'truncation_summary.csv', index=False, float_format='%.10g')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--asof',required=True,help='Inclusive end of the study observation period.')
    p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    args = p.parse_args()
    run(args.root,pd.Timestamp(args.asof))
