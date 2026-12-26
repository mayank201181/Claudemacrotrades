"""Ordinary completion clocks and stated scenario charges in the response unit."""
from __future__ import annotations

import pandas as pd

from .cash import EXTRA, RATES
from .readers import NY

# C24 / C25 venue times, with the later C31 auction buffers. No inference
# of intra-day priority in a tied window, or of the publication timestamp.
BELLS = {
    'SPX NDX RTY SPXEW DJI': (NY, '16:00'),
    'SOX': (NY, '16:30'),
    'VIX': (NY, '16:15'),
    'US2 US5 US10 US30 BE5 BE10': (NY, '15:30'),
    'SX5E DAX': ('Europe/Berlin', '17:35'),
    'DE2 DE10': ('Europe/Berlin', '12:00'),
    'UK10': ('Europe/London', '16:30'),
    'FTSE': ('Europe/London', '16:35'),
    'MIB': ('Europe/Rome', '17:35'),
    'CAC': ('Europe/Paris', '17:35'),
    'IBEX': ('Europe/Madrid', '17:35'),
    'AEX': ('Europe/Amsterdam', '17:35'),
    'SMI': ('Europe/Zurich', '17:30'),
    'NKY TOPIX': ('Asia/Tokyo', '15:30'),
    'JP10': ('Asia/Tokyo', '15:00'),
    'KOSPI KOSDAQ': ('Asia/Seoul', '15:30'),
    'TAIEX': ('Asia/Taipei', '13:30'),
    'HSI HSCEI': ('Asia/Hong_Kong', '16:10'),
    'CSI300 SHCOMP': ('Asia/Shanghai', '15:00'),
    'NIFTY SENSEX': ('Asia/Kolkata', '15:30'),
    'JCI': ('Asia/Jakarta', '16:15'),
    'STI': ('Asia/Singapore', '17:16'),
    'ASX200': ('Australia/Sydney', '16:15'),
    'AU10': ('Australia/Sydney', '17:00'),
    'BOVESPA': ('America/Sao_Paulo', '18:00'),
    'MXX': ('America/Mexico_City', '15:00'),
    'TSX': ('America/Toronto', '16:00'),
    'GOLD': (NY, '13:30'),
    'SILVER': (NY, '13:25'),
    'COPPER': (NY, '13:00'),
}
SCHEDULE = {k: bell for keys, bell in BELLS.items() for k in keys.split()}
DELAY = {'US': 'by evening', 'JP': 'T+1', 'DE': 'T+1', 'AU': 'weekly F2',
         'UK': 'T+1 with year-end pause', 'BE': 'by evening'}
MAIN = {'NKY': 'N225', 'RTY': 'RUT', 'GOLD': 'XAUUSD', **{k: k + 'Y' for k in RATES}}


def close_time(zone, local, month):
    s = pd.Timestamp(f'2026-{month:02}-15 {local}', tz=zone)
    return s.tz_convert('UTC').strftime('%H:%M')


def describe(key, frame, r):
    audit = key.endswith(('_CBOE', '_RANGE'))
    underlying = key.split('_')[0]
    if key in EXTRA:
        asset, unit, floor, cost, source = 'equity', '%', .10, .15, 'Yahoo ' + EXTRA[key]
        if key in {'MXX', 'SENSEX', 'SHCOMP'}:
            cost = .20
    elif key in {'BE5', 'BE10'}:
        asset, unit, floor, cost, source = 'rates', 'bp', .50, 2., 'US Treasury nominal less same-tenor real par'
    else:
        spec = r.instruments.spec(underlying)
        asset, unit, floor, cost, source = spec.group, spec.unit, spec.floor, spec.cost, spec.source
    label = MAIN.get(underlying, underlying)
    if label in r.costs.index and r.costs.at[label, 'unit'] == unit:
        cost = max(float(cost), float(r.costs.at[label, 'cost']))
    if asset == 'FX':
        zone, local = NY, '17:00'
        source = ' + '.join(frame.segment.unique())
        if frame['cross'].any():
            source += ' + simultaneous H1 crosses'
    elif audit:
        zone, local = '', ''
        source = r.instruments.spec(key).source
    else:
        zone, local = SCHEDULE[key]
    if key in {'CSI300', 'NIFTY'}:
        source = {'NIFTY': 'NSE archive + Yahoo ^NSEI', 'CSI300': 'CSI archive + 000300 cash'}[key]
    lag = ('separate vendor candle only' if audit else DELAY[key[:2]] if asset == 'rates'
           else 'settlement, allow completed day' if asset == 'metals' else 'completed day')
    expected = ('2026-12-25' if underlying in {'NKY', 'TOPIX', 'CSI300', 'SHCOMP'}
                else '2026-12-23' if underlying in {'DAX', 'MIB', 'SMI', 'JCI', 'BOVESPA', 'DE10', 'DE2'}
                else '2026-12-24')
    return dict(market=key, requested=key in r.instruments.REQUESTED,
                role='range audit only' if audit else 'official close' if key in RATES else 'panel',
                asset=asset, unit=unit, cost=round(cost, 6), floor=floor,
                cost_basis=('Treasury plus real leg' if key in {'BE5', 'BE10'} else
                            'C32 index hurdle' if key == 'VIX' else 'C31/C32 conservative scenario'),
                source=source, clock=f'{local} {zone}' if zone else 'vendor EOD, order unknown',
                availability=lag, jan_utc=close_time(zone, local, 1) if zone else '',
                jul_utc=close_time(zone, local, 7) if zone else '',
                expected=expected, stale_days=max(0, (pd.Timestamp(expected) - frame.index.max()).days))
