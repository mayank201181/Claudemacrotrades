"""WTI transfer test. Run from this repository after the protocol and code commit.

Use the first actual positive-volume Sunday trade minute. Identify the delivery
throughout using CME instrument IDs. Reject a switch anywhere in the window.
Only summaries, event calculations and hashes are exported.
"""
from __future__ import annotations

import io
import json
import subprocess
from collections import Counter

import numpy as np
import pandas as pd

from wti_sources import BASE, HERE, MINUTES, IDS, acquire

NY = 'America/New_York'
SCAN = '5205a4d9ca2bd47aacc48511af12c3b03ad902cf'
DAY = pd.Timedelta(days=1)


def load_sources():
    pd.DataFrame(acquire()).to_csv(HERE / 'wti_sources.csv', index=False)
    events = subprocess.check_output(['git', 'show', SCAN + ':research/d13/data/oil_events.csv'], cwd=HERE)
    events = pd.read_csv(io.BytesIO(events), parse_dates=['monday']).set_index('monday')
    ids = pd.read_csv(BASE / 'contracts.csv', parse_dates=['first_date', 'last_date', 'last_trade_date'])
    ids = ids.sort_values('last_trade_date').reset_index(drop=True)
    assert ids.last_trade_date.is_unique and ids.contract_id.is_unique
    official = {}
    for k in (1, 2):
        x = pd.read_excel(BASE / f'RCLC{k}.xls', sheet_name=1, header=2, index_col=0).iloc[:, 0]
        official[k] = x.round(2)
    raw = json.loads((BASE / 'CL.json').read_text())['chart']['result'][0]
    idx = pd.to_datetime(raw['timestamp'], unit='s', utc=True)
    y = pd.DataFrame(raw['indicators']['quote'][0],
                     index=idx.tz_convert(raw['meta']['exchangeTimezoneName']).tz_localize(None).normalize())
    y = y.loc[:'2026-12-24'].round(2)
    assert y.index.is_unique
    y['adr20'] = (y.high - y.low).where(y.high > y.low).rolling(20).mean()
    return events, ids, official, y


def minute_tape():
    blocks = []
    for year in range(2010, 2027):
        data = pd.read_csv(BASE / f'CL_{year}.csv.zst',
                           usecols=['ts_event', 'instrument_id', 'open', 'low', 'high', 'close', 'volume'])
        data.index = pd.to_datetime(data.pop('ts_event'), utc=True, format='ISO8601').dt.tz_convert(NY)
        data = data.loc[data.volume.gt(0)]
        assert data.index.is_monotonic_increasing and data.index.is_unique
        assert (data.low <= data.high).all() and data.open.between(data.low, data.high).all()
        # Keep the entire Friday settlement through Tuesday settlement bridge,
        # including hours outside the settlement window. Include Wednesdays at
        # year end only if the weekend actually requires one (none do).
        blocks.append(data.loc[np.isin(data.index.weekday, [4, 5, 6, 0, 1])])
    tape = pd.concat(blocks, verify_integrity=True)
    assert tape.index.is_monotonic_increasing
    return tape


def stamp(day, hhmm):
    return pd.Timestamp(f'{day.date()} {hhmm}', tz=NY)


def evaluate(tape, ids, official, yf, events, monday):
    friday, sunday, tuesday = monday - 3*DAY, monday - DAY, monday + DAY
    event = monday in events.index
    row = dict(monday=monday, friday=friday, tuesday=tuesday, report=event,
               event=events.at[monday, 'event'] if event else '', eligible=False,
               qualifies=False, linked=False, roll_usd=np.nan)

    def reject(reason):
        row['reason'] = reason
        return row

    start = stamp(sunday, '18:00')
    opening = tape.loc[start:stamp(sunday, '18:59')]
    if opening.empty:
        return reject('no trade in Sunday 18h NY')
    first = opening.iloc[0]
    end = stamp(tuesday, '14:29')
    day_id = int(first.instrument_id)
    row.update(instrument_id=day_id, first_utc=opening.index[0].tz_convert('UTC').isoformat(),
               minute_lag=int((opening.index[0]-start).total_seconds() / 60), opening_usd=first.open)
    # Identity is time-bounded in case an exchange recycles an instrument id.
    names = ids.loc[ids.instrument_id.eq(day_id) & ids.first_date.le(monday) & ids.last_date.ge(monday)]
    if len(names) != 1:
        return reject('no unique dated instrument mapping')
    name = names.iloc[0]
    row.update(contract=name.contract_id, expiry=name.last_trade_date)
    bridge = tape.loc[stamp(friday, '14:28'):end]
    if not bridge.instrument_id.eq(day_id).all():
        return reject('contract switch inside Friday–Tuesday')
    if ids.loc[ids.last_trade_date.ge(tuesday)].iloc[0].contract_id != name.contract_id:
        return reject('not nearest delivery live through Tuesday')
    row['roll_usd'] = 0.
    if name.first_date > friday or name.last_date < tuesday:
        return reject('outside contract reference period')
    for day, side in [(friday, 'fri'), (monday, 'mon'), (tuesday, 'tue')]:
        window = bridge.loc[stamp(day,'14:28'):stamp(day,'14:29')]
        if len(window) != 2:
            return reject(f'{side} absent/incomplete settlement window')
        # Use the derivative's scheduled expiry to choose EIA 1 or 2.
        # The Yahoo close after EIA publication ceased is a proxy. In
        # both cases, require the price to be feasible on this delivery.
        k = 1 + int(((ids.last_trade_date >= day) & (ids.last_trade_date < name.last_trade_date)).sum())
        if k > 2:
            return reject('outside EIA first two deliveries')
        if day <= official[k].index.max():
            value, source = official[k].get(day, np.nan), f'EIA CL{k}'
        else:
            if k != 1:
                return reject(f'{side} no verified second delivery')
            value, source = yf.close.get(day, np.nan), 'Yahoo CL1 proxy'
        if not np.isfinite(value) or value <= 0:
            return reject(f'{side} missing or nonpositive close')
        lo, hi = window.low.min(), window.high.max()
        row.update({side+'_usd': value, side+'_source': source, side+'_low1428': lo, side+'_high1428': hi})
        if value < lo - 1e-8 or value > hi + 1e-8:
            return reject(f'{side} close outside the named delivery settlement range')
    f, o, t = row['fri_usd'], row['opening_usd'], row['tue_usd']
    path = bridge.loc[opening.index[0]:end]
    # Require the complete Monday and Tuesday sessions, omitting daily halts.
    if not path.index.is_unique or path.open.isna().any() or path.low.isna().any() or path.high.isna().any():
        return reject('invalid minute path')
    adverse, favourable = min(0., path.low.min()-o, t-o), max(0., path.high.max()-o, t-o)
    scale = yf.adr20.get(friday, np.nan)
    proxy = yf.open.get(monday, np.nan)
    row.update(eligible=True, qualifies=bool(o >= 1.01*f-1e-8),
               reason='eligible', gap_pct=100*(o/f-1), kept_half=bool(2*(t-f) >= o-f-1e-8),
               open_vs_daily_usd=o-proxy, provider_open=proxy, tue_minus_fri_usd=t-f,
               adverse_usd=adverse, favourable_usd=favourable, adr20_usd=scale,
               adverse_adr=adverse / scale, favourable_adr=favourable / scale,
               minutes=len(path))
    if friday.year != tuesday.year:
        # No weekday between Friday and Tuesday except Monday. Each has a verified mark.
        mid = monday if monday.year == friday.year else friday
        pivot = row['mon_usd'] if mid == monday else f
        row.update(turn=mid, pre_turn_usd=pivot-f, post_turn_usd=t-pivot)
    return row


def vote(rows):
    x = rows[rows.qualifies & ~rows.linked]
    reports, other = x[x.report], x[~x.report]
    hits, base_hits = int(reports.kept_half.sum()), int(other.kept_half.sum())
    n, base_n = len(reports), len(other)
    sign = int(np.sign(hits*base_n - base_hits*n)) if n >= 2 and base_n else None
    return dict(hits=hits, n=n, base_hits=base_hits, base_n=base_n, vote=sign)


def generate():
    events, ids, official, yf = load_sources()
    tape = minute_tape()
    first = tape.index[0].tz_localize(None).normalize()
    last = tape.index[-1].tz_localize(None).normalize()
    periods = pd.date_range(first+3*DAY, last-DAY, freq='W-MON')
    df = pd.DataFrame([evaluate(tape, ids, official, yf, events, mon) for mon in periods])
    group = df.loc[df.qualifies & df.report & df.monday.dt.year.eq(2026), 'monday']
    df.loc[group.index, 'linked'] = group.diff().eq(7*DAY)
    export = df.loc[df.report | df.qualifies].copy()
    export.to_csv(HERE / 'wti_named.csv', index=False, date_format='%Y-%m-%d', float_format='%.8f')
    result = vote(df)
    (HERE / 'wti_stats.json').write_text(json.dumps(result, indent=2)+'\n')
    print(result)
    print('Coverage', first, last, 'Mondays', len(df), 'all eligible', int(df.eligible.sum()))
    print('Reasons', Counter(df.reason))
    print('Report ledger', Counter(df.loc[df.report, 'reason']))
    tested = df[df.report & df.qualifies]
    print(tested[['monday','contract','minute_lag','gap_pct','kept_half','linked',
                  'adverse_usd','favourable_usd','adverse_adr','favourable_adr']].to_string(index=False))
    print('EIA-only', vote(df[df.tuesday.le(official[1].index.max())]))
    print('Dated to the minute', vote(df[df.minute_lag.eq(0)]))


if __name__ == '__main__':
    generate()
