"""Check 28 December price provenance separately from the frozen historical calculation.

The exchange publishes daily settlements before it refreshes the per-expiry histories.
These archived public observations cannot enter the 1990–2025 population or its grades.
"""
from hashlib import sha256
from io import BytesIO
import json

import numpy as np
import pandas as pd
import requests

from vix_sources import CACHE, CUTOFF, OUT

NY = 'America/New_York'
RAW = 'https://raw.githubusercontent.com/'
SOURCES = {
    'daily': ('kevincgith/volstrat/f3f9c1a23e045d4b23f91b23970f129701bdfc35/data/raw/vx_contracts.csv',
              'aecfeef55dcb17cde24e0343bdfe6d1140998eaddca17e499db5a378c4f2eea1'),
    'quotes': ('Emf2912147/GEX/1e000fc53b14aa14c601185e440f9d07286408ad/history/vix_state.csv',
               'af94c1589adbd88eb7bc135ce9cbbedb8fb3c9fdcb8d1d017c62c3f17b649399'),
    'index': ('markandrewjenkins/vix-swing-strategy/0e7392552ede35172fbb5474c5e8391af5031b6e/vix_intraday_log.csv',
              '6e291a22ea368585ff229356cdfd5bc2c6031f535993db345dedec01a3782264'),
}


def archive(key):
    url, digest = SOURCES[key]
    cache = CACHE / ('check_' + key + '.csv')
    if not cache.exists():
        r = requests.get(RAW + url, timeout=30, allow_redirects=False)
        r.raise_for_status()
        assert sha256(r.content).hexdigest() == digest
        cache.write_bytes(r.content)
    raw = cache.read_bytes()
    assert sha256(raw).hexdigest() == digest
    return pd.read_csv(BytesIO(raw))


def main():
    daily = archive('daily').set_index(['date','expiry'])
    assert daily.index.is_unique
    quotes = archive('quotes')
    quote = quotes[quotes.feed_date.eq(str(CUTOFF.date()))].sort_values('capture_ts').iloc[-1]
    stamp = pd.Timestamp(quote.capture_ts).tz_convert(NY)
    assert stamp.date() == CUTOFF.date() and quote.vix_source == 'tastytrade'
    index = archive('index').dropna(subset=['vix1m_time', 'vix1m']).sort_values('vix1m_time').iloc[-1]
    spot_time = pd.Timestamp(index.vix1m_time).tz_convert(NY)
    dates = pd.read_csv(OUT/'dec28.csv').set_index('date')
    today = str(CUTOFF.date())
    spot = dates.loc[today,'VIX']
    assert spot_time.date() == CUTOFF.date() and index.vix1m == spot
    # The original minute snapshot can age out of Yahoo's public trailing window.
    live = json.loads((CACHE/'VIX_live').read_bytes())['chart']['result'][0]['meta']
    if pd.Timestamp(live['regularMarketTime'], unit='s', tz='UTC').tz_convert(NY).date() == CUTOFF.date():
        assert live['regularMarketTime'] == spot_time.timestamp() and live['regularMarketPrice'] == spot
    rows = [dict(symbol='VIX', close_kind='index', close_ny=spot_time, close=spot,
                 latest_ny=spot_time, latest=spot, latest_kind='index',
                 close_source=RAW+SOURCES['index'][0], close_sha256=SOURCES['index'][1],
                 latest_source=RAW+SOURCES['index'][0], latest_sha256=SOURCES['index'][1])]
    paths = pd.read_csv(OUT/'paths.csv').dropna(subset=['net'])
    assert len(paths) == 44
    for p in paths.itertuples():
        assert np.isclose(daily.at[(p.start,p.expiry),'settle'], p.entry_settle, rtol=0, atol=1e-6)
        assert np.isclose(daily.at[(p.end,p.expiry),'settle'], p.entry_settle+p.gross, rtol=0, atol=1e-6)
    for i, (symbol,code) in enumerate([('VXF2027','Jan'), ('VXG2027','Feb')],1):
        exp = dates.loc[today,code+'_expiry']
        assert quote[f'vx{i}_expiry'] == exp and quote[f'vx{i}_symbol'] == '/'+symbol[:3]+'27'
        px = daily.at[(today,exp),'settle']
        assert daily.at[(today,exp),'src'] == 'settle_file' and px > 0
        # Match every available earlier exchange observation on the same delivery.
        direct = pd.read_csv(CACHE/('vx_'+exp)).set_index('Trade Date').Settle.sort_index()
        previous = direct[(direct.index < today) & direct.gt(0)]
        mirror = daily.xs(exp, level='expiry').settle.reindex(previous.index)
        np.testing.assert_allclose(previous, mirror, rtol=0, atol=1e-8)
        if today in direct:
            assert np.isclose(px, direct[today], rtol=0, atol=1e-8)
        basis = px - spot
        earlier = dates.loc[dates.index < today,code+'_premium'].dropna()
        rows.append(dict(symbol=symbol, expiry=exp, close_kind='CFE daily settlement via public mirror',
                         close_ny=(CUTOFF+pd.Timedelta(hours=16)).tz_localize(NY), close=px,
                         premium=basis, earlier_n=len(earlier), earlier_below=int(earlier.lt(basis).sum()),
                         earlier_median=earlier.median(), direct_prior_matches=len(previous),
                         latest_ny=stamp, latest=quote[f'vx{i}'], latest_kind='snapshot, mid where quoted',
                         close_source=RAW+SOURCES['daily'][0], close_sha256=SOURCES['daily'][1],
                         latest_source=RAW+SOURCES['quotes'][0], latest_sha256=SOURCES['quotes'][1]))
    results = pd.DataFrame(rows)
    results.to_csv(OUT/'close_28.csv', index=False, float_format='%.6f')
    print(results.drop(columns=['close_source','latest_source','close_sha256','latest_sha256']).to_string(index=False))


if __name__ == '__main__':
    main()
