"""Check scanner, evolving and both independent verifiers against exact rate increments."""
from datetime import datetime
from decimal import Decimal
from pathlib import Path
import csv
import os

import numpy as np
import pandas as pd
import pytest

from hybrid import scanner, verify_statistics, verify_a44


def test_yields_spreads_and_subtick_quotes():
    a = np.array([1.99, 1.83 - 1.54, 2.251, 2., 5., -1.125])
    b = np.array([2.24, 2.98 - 2.44, 2.352, 2.25 - 1e-13, 4.75 + 1e-13, -.625])
    actual = scanner._changes(np.r_[a,b], len(a), True)
    assert actual.tolist()[:3] == [.25, .25, 10.1/100]
    assert actual[3] < .25 and actual[4] > -.25
    assert actual[5] == .5
    assert verify_statistics.changes(np.r_[a,b], len(a), True) == actual.tolist()
    check = verify_a44.change(a,b,"bp")
    assert check[:3].tolist() == [25,25,10.1] and check[3] < 25 and check[4] > -25
    assert np.array_equal(scanner._changes(np.r_[a,b], len(a), False), (b-a)/abs(a)*100)


def test_regime_includes_fifty_on_both_date_grids():
    year = 20261216 // 10000
    dates = pd.bdate_range(str(year), periods=54)
    series = {k:pd.Series(np.ones(len(dates)),index=dates) for k in ('DXY','SPX')}
    series['US2Y'] = pd.Series(1.6,index=dates)
    series['US10Y'] = pd.Series(2.1,index=dates)
    series['US2Y'].iloc[-3] = 1.64
    series['US10Y'].iloc[-3] = 2.14
    series['US10Y'].iloc[-2] += 1e-10
    series['US2Y'] = series['US2Y'].drop(dates[-4])
    mask, _ = scanner._regimes(series,{})
    assert list(mask.iloc[-4:]) == [False,True,False,True]
    ref = verify_statistics.regimes(pd.DataFrame(series))
    assert [ref[d] for d in dates[-4:]] == mask.iloc[-4:].tolist()


@pytest.mark.skipif(not os.getenv('C06_CACHE'), reason="requires pinned public Treasury CSVs")
def test_public_treasury_thresholds():
    path = Path(os.environ['C06_CACHE']) / 'public_treasury'
    cutoff = datetime.strptime(str(20261216), '%Y%m%d')
    days = {}
    for f in sorted(path.glob('*.csv')):
        with f.open(encoding="utf-8-sig") as src:
            for row in csv.DictReader(src):
                date = datetime.strptime(row['Date'],'%m/%d/%Y')
                cols = [row.get(f'{t} Yr') for t in (5, 10, 30)]
                if date < cutoff and all(v and v!='N/A' for v in cols):
                    days[date] = [int(Decimal(v)*100) for v in cols]
    assert len(days)>5000
    five, ten, thirty=np.asarray([days[d] for d in sorted(days)]).T
    for levels, truth in [(ten/100,ten),(thirty/100,thirty),(thirty/100-five/100,thirty-five)]:
        for tenor in (21,63,126):
            actual = scanner._changes(levels, tenor, True)
            exact = truth[tenor:]-truth[:-tenor]
            for sign in (1,-1):
                for strike in (25,50):
                    assert np.array_equal(sign*actual >= strike/100, sign*exact >= strike)
