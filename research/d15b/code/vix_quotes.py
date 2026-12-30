"""Keep the identified five-minute futures marks separate from CFE settlements."""
from datetime import UTC, datetime
from hashlib import sha256
import json

import pandas as pd
import requests

from vix_sources import CACHE, OUT

REV = '871e9494f1db72abb5c1a24809b407a3f70db087'
URL = 'https://raw.githubusercontent.com/manumartinb/vix-term-structure/' + REV + '/vivo.json'
PUBLISHED = pd.Timestamp('2026-12-28 21:15:15Z')
NY = 'America/New_York'


def snapshot():
    data = CACHE / 'vivo_28.json'
    if not data.exists():
        r = requests.get(URL, allow_redirects=False, timeout=25)
        r.raise_for_status()
        data.write_bytes(r.content)
    raw = data.read_bytes()
    info = json.loads(raw)
    # scripts/vivo.py uses a naive local clock. Check the implied UTC+1 conversion
    # against the pinned Git timestamp before converting the bar label.
    acquired = pd.Timestamp(info['momento'], tz='Europe/Madrid')
    assert 0 <= (PUBLISHED-acquired).total_seconds() < 60
    official = pd.read_csv(OUT / 'dec28.csv').set_index('date').loc['2026-12-28']
    rows = []
    for i, (ticker, exp, key) in enumerate([('VXF2027','2027-01-20','Jan'),
                                             ('VXG2027','2027-02-17','Feb')]):
        leg = info['patas'][i]
        assert (leg['contrato'], leg['vencimiento'], leg['origen']) == (ticker, exp, 'vivo')
        stamp = pd.Timestamp(leg['vela'], tz='Europe/Madrid')
        assert abs((acquired - stamp).total_seconds()/60 - leg['edad_min']) < .25
        assert leg['precio'] > 0 and leg['edad_min'] < 25
        rows.append(dict(contract=ticker, expiry=exp, bar_5m_ny=stamp.tz_convert(NY),
                         snapshot_published_utc=PUBLISHED, provisional_price=leg['precio'],
                         VIX_close=official.VIX, provisional_less_VIX_close=leg['precio']-official.VIX,
                         official_settle=official[key], source=URL, sha256=sha256(raw).hexdigest()))
    q = pd.DataFrame(rows)
    q.to_csv(OUT/'quotes_28.csv', index=False, float_format='%.6f')
    print(q.iloc[:, :8].to_string(index=False))


def refresh():
    """Retry both official files as a pair, without changing any historical input."""
    rows = []
    import io
    for contract, code, expiry in [('VXF2027', 'F', '2027-01-20'), ('VXG2027', 'G', '2027-02-17')]:
        url = ('https://cdn.cboe.com/data/us/futures/market_statistics/historical_data/'
               f'VX/VX_{expiry}.csv')
        response = requests.get(url, timeout=25, allow_redirects=False)
        response.raise_for_status()
        frame = pd.read_csv(io.BytesIO(response.content), parse_dates=['Trade Date'])
        assert frame.Futures.str.strip().str.startswith(code).all()
        frame = frame.set_index('Trade Date').sort_index().loc[:'2026-12-28'].dropna(subset=['Settle'])
        assert frame.index.is_unique
        rows.append(dict(contract=contract, expiry=expiry, last_date=frame.index[-1].date(),
                         last_settlement=frame.Settle.iloc[-1], checked_utc=datetime.now(UTC).isoformat(),
                         source=url, sha256=sha256(response.content).hexdigest()))
    q = pd.DataFrame(rows)
    print(q.iloc[:, :5].to_string(index=False))
    q.to_csv(OUT / 'settlement_check.csv', index=False)


if __name__ == '__main__':
    snapshot()
    refresh()
