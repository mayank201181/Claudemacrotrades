"""Futures positioning available at the 16 Dec 2026 New York close.

Use CFTC's dated annual futures-only public ZIPs, not the combined report.
Monday 14 Dec positions were released Wednesday 16 Dec at 15:30 New York.
Schedule https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm
Usage: python positioning.py [--cache PATH]. No database or API key.
"""
import argparse
from pathlib import Path
from io import BytesIO
import requests

import pandas as pd

BASE = 'https://www.cftc.gov/files/dea/history/'
REPORTS = [
    ('fut_fin_txt_2026.zip', 'Lev_Money', {
        '096742': 'GBP', '097741': 'JPY', '098662': 'DXY', '099741': 'EUR',
        '232741': 'AUD', '042601': 'TU', '13874+': 'SPX', '1170E1': 'VIX',
    }),
    ('fut_disagg_txt_2026.zip', 'M_Money', {'06765T': 'NYMEX Brent Last Day'}),
]
DATE = 'Report_Date_as_YYYY-MM-DD'
CODE = 'CFTC_Contract_Market_Code'
ASOF = '2026-12-14'


def read_zip(name, cache):
    path = cache / name if cache else None
    if path and path.exists():
        return path.read_bytes()
    resp = requests.get(BASE + name, timeout=60, allow_redirects=False)
    resp.raise_for_status()
    data = resp.content
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return data


def positioning(cache=None):
    """One report per publication week through 14 Dec. Lowest ratio gets rank 1."""
    rows = []
    for name, group, markets in REPORTS:
        frame = pd.read_csv(BytesIO(read_zip(name, cache)), compression='zip',
                            dtype={CODE: str}, low_memory=False)
        frame = frame.loc[frame[DATE].between('2026-01-01', ASOF)]
        for code, asset in markets.items():
            hist = frame[frame[CODE] == code].sort_values(DATE).set_index(DATE)
            if hist.index.duplicated().any() or list(hist.index[-2:]) != ['2026-12-08', ASOF]:
                raise ValueError(f'Check {asset} report coverage')
            long = hist[group + '_Positions_Long_All']
            short = hist[group + '_Positions_Short_All']
            net = long - short
            oi = hist.Open_Interest_All
            if (oi <= 0).any() or net.isna().any():
                raise ValueError(f'Missing {asset} positions')
            pct_oi = 100 * net / oi
            rows.append([asset, code, int(net.iloc[-1]), int(net.diff().iloc[-1]),
                         int(oi.iloc[-1]), round(pct_oi.iloc[-1], 3),
                         int(pct_oi.rank(method='min').iloc[-1]), len(net)])
    return pd.DataFrame(rows, columns=['contract', 'code', 'net_14_dec', 'change_vs_8_dec',
                                      'open_interest', 'net_pct_oi', 'rank_low_first', 'n_ytd'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path)
    print(positioning(parser.parse_args().cache).to_string(index=False))
