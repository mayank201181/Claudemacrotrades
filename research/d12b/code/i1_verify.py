"""Optional independent checks of public cash prices and expiry dates.

Run after i1.py. This QA never changes a source, a label or a sample.
The TWSE check requests 50 months on a cold cache.
"""
from io import BytesIO
import json

import numpy as np
import pandas as pd

from i1_inputs import raw, read, yahoo
from shared import TABLES


def verify():
    # A second public Sensex export fills no date in the first one.
    primary = read('sensex.csv').Close.loc['1990':'2001']
    check = read('sensex_check.csv', '%d-%B-%Y').Close.loc['1990':'2001']
    assert primary.equals(check) and len(primary) == 2744

    # Exact check on matched dates, including the narrowest hit among other months.
    nse = pd.read_csv(BytesIO(raw('t5_nse_official.csv')), index_col='Date', parse_dates=['Date'])
    yf = yahoo('^NSEI').dropna().loc[:'2026-10']
    dates = nse.index.intersection(yf.index)
    assert len(dates) == 4691 and nse.Close.loc[dates].equals(yf.loc[dates])

    # Last December close and first five January observations, checked by local date.
    rows = pd.read_csv(TABLES / 'i1_peer_sessions.csv')
    expect = rows[rows.asset == 'TAIEX'].set_index('date').close
    official = {}
    for y in range(2002, 2027):
        for stamp, span in [(f'{y-1}1201', slice(-1, None)), (f'{y}0101', slice(5))]:
            doc = json.loads(raw(f'tw{stamp}.json'))
            assert doc['stat'] == 'OK' and doc['date'] == stamp
            assert doc['fields'][-1] == 'Closing Index'
            for row in doc['data'][span]:
                official[row[0].replace('/', '-')] = float(row[-1].replace(',', ''))
    assert len(official) == 150 and expect.equals(pd.Series(official))

    # Validate all Bangkok reads spanning the two calendar discrepancies and
    # the 30 December 2024 conflict in the separate comparison file.
    third = pd.read_csv(BytesIO(raw('setA.csv')), index_col='时间')['收盘']
    chosen = rows[(rows.asset == 'SET') & rows.january.isin([2023, 2024, 2025])].set_index('date')
    assert chosen.close.equals(third.loc[chosen.index])

    # The expiry archive and the named-contract mapping were collected separately.
    for name in ('nov30.md', 'dec01.md'):
        note = raw(name).decode()
        assert '95.66' in note and '90.44' in note
    expiries = {r['contract_month']: r['last_trade_date'] for r in json.loads(raw('expire.json'))['cases']}
    terms = pd.read_csv(BytesIO(raw('bzm.csv')), index_col='yahoo').last_trade
    assert terms['BZG27.NYM'] == expiries['2027-02-01'] == '2026-12-30'
    assert terms['BZH27.NYM'] == expiries['2027-03-01'] == '2027-01-29'

    events = pd.read_csv(TABLES / 'i1_events.csv')
    for key, start, end, outcome in [('equity', 'equity_base', 's5', 'return_pct'),
                                      ('oil', 'oil_start', 'oil_end', 'oil_pct')]:
        spans = events[start].str[:4].ne(events[end].str[:4])
        legs = events[spans]
        assert legs[key + '_pivot'].equals(legs[start])
        assert legs[key + '_to_turn_pct'].eq(0).all()
        np.testing.assert_array_equal(legs[key + '_from_turn_pct'], legs[outcome])

    print('Item 1 public checks passed: Nifty, Sensex, TAIEX, SET, contract dates and year turns.')


if __name__ == '__main__':
    verify()
