"""Verify the public source receipts and private tape identities. No outcomes."""
from hashlib import sha256
from urllib.parse import parse_qs, urlparse

import numpy as np
import pandas as pd

from markets_io import END, OUT, START, WORK, candle_valid, write

SNAPSHOT = pd.Timestamp('2026-12-24 22:00', tz='UTC')


def instant(day, clock, zone):
    local = day.strftime('%Y-%m-%d') + ' ' + clock
    return pd.Timestamp(local, tz=zone).tz_convert('UTC')


def validate_clocks(x):
    """The lag is a local calendar-day interval, before DST conversion."""
    if not x.lag.between(0, 14).all() or not x.lag.eq(x.lag.astype(int)).all():
        raise ValueError('Invalid calendar-day lag')
    observed = pd.Series(index=x.index, dtype='datetime64[ns, UTC]')
    known = observed.copy()
    for zone, d in x.groupby('zone'):
        close = d.index + pd.to_timedelta(d.cut + ':00')
        days = d.index + pd.to_timedelta(d.lag, unit='D')
        released = days + pd.to_timedelta(d.pub_cut + ':00')
        observed.loc[d.index] = pd.DatetimeIndex(close).tz_localize(zone).tz_convert('UTC')
        known.loc[d.index] = pd.DatetimeIndex(released).tz_localize(zone).tz_convert('UTC')
    reversal = known.diff().lt(pd.Timedelta(0)) & x.segment.eq(x.segment.shift())
    if (observed.isna().any() or known.isna().any() or not observed.is_monotonic_increasing
            or observed.duplicated().any() or (known < observed).any() or reversal.any()):
        raise ValueError('Invalid publication order')


def ordering(meta, x):
    """Ordinary current local clock in northern winter/summer and actual
    final observation and availability. DST transitions use the date's zone.
    """
    last = x.iloc[-1]
    published = instant(x.index[-1] + pd.Timedelta(days=int(last.lag)), last.pub_cut, last.zone)
    observed = instant(x.index[-1], last.cut, last.zone)
    if published < observed or observed > SNAPSHOT:
        raise ValueError('Invalid measurement clock')
    available = None
    for d, row in x.tail(30).iloc[::-1].iterrows():
        release = instant(d+pd.Timedelta(days=int(row.lag)), row.pub_cut, row.zone)
        if release <= SNAPSHOT:
            available = d.date()
            break
    if available is None:
        raise ValueError('No observation known by 24 Dec close')
    return dict(market=meta.market, zone=meta.zone, normal_local=meta.cut,
                january_utc=instant(pd.Timestamp('2026-01-15'), meta.cut, meta.zone).strftime('%H:%M'),
                july_utc=instant(pd.Timestamp('2026-07-15'), meta.cut, meta.zone).strftime('%H:%M'),
                final_measurement_utc=observed.isoformat(), final_available_utc=published.isoformat(),
                last_observation_by_snapshot=available, last_age_hours=last.age_hours)


def verify_receipts():
    receipts = pd.read_csv(OUT/'market_receipts.csv')
    if receipts.url.duplicated().any() or not receipts.url.str.startswith('https://').all():
        raise ValueError('Bad source manifest')
    for row in receipts.itertuples():
        source = urlparse(row.url)
        fields = {name.lower() for name in parse_qs(source.query)}
        if source.username or source.password or fields.intersection({
                'key', 'apikey', 'api_key', 'token', 'secret', 'password', 'authorization'}):
            raise ValueError('Unexpected private query parameter')
        path = WORK / 'md/source/raw' / source.hostname / sha256(row.url.encode()).hexdigest()
        if sha256(path.read_bytes()).hexdigest() != row.sha256:
            raise ValueError('Changed cache item ' + row.url)
    return len(receipts)


def verify(write_clocks=False):
    source_count = verify_receipts()
    aux = pd.read_csv(OUT/'fx_ny_coverage.csv')
    for row in aux.loc[aux.use.eq('sensitivity only')].itertuples():
        path = WORK / 'bars_ny' / (row.market+'.csv')
        if sha256(path.read_bytes()).hexdigest() != row.tape_sha256:
            raise ValueError('Changed NY sensitivity file ' + row.market)
    coverage = pd.read_csv(OUT/'coverage.csv')
    ledger = pd.read_csv(OUT/'roll_days.csv', parse_dates=['date', 'prior', 'paired_as_of'])
    if len(coverage) != 57 or coverage.market.nunique() != len(coverage):
        raise ValueError('Incorrect market count')
    scope = pd.read_csv(OUT/'fx_scope.csv').set_index('market')
    clocks = []
    for meta in coverage.itertuples():
        name = meta.market
        f = WORK / 'bars' / (name+'.csv')
        if sha256(f.read_bytes()).hexdigest() != meta.tape_sha256:
            raise ValueError('Changed market file ' + name)
        x = pd.read_csv(f, index_col='date', parse_dates=True)
        if (not x.index.is_monotonic_increasing or not x.index.is_unique or len(x) != meta.n
                or (x.index.weekday >= 5).any() or x.index[0] < START or x.index[-1] > END or x.close.isna().any()
                or not x.high.notna().equals(x.low.notna())
                or not x.high.notna().equals(candle_valid(x)) or x.high.count() != meta.n_ohlc):
            raise ValueError('Invalid coverage ' + name)
        validate_clocks(x)
        if name in scope.index:
            primary = x.zone.eq('America/New_York') & x.cut.eq('17:00')
            if (primary.sum() != scope.at[name, 'n_primary'] or (~primary).sum() != scope.at[name, 'n_auxiliary_fix']
                    or (~primary & ~x.source.isin(['ECB common reference', 'Fed H.10 noon'])).any()
                    or (primary & x.source.isin(['ECB common reference', 'Fed H.10 noon'])).any()):
                raise ValueError('Mismatched FX session scope ' + name)
        switches = ledger.loc[ledger.market == name].set_index('date')
        if (len(switches) != meta.rolls or not switches.index.equals(x.index[x.roll.eq(1)])
                or x.loc[x.roll.eq(0), 'prev_adjust'].ne(0).any()):
            raise ValueError('Switch ledger differs from tape ' + name)
        if len(switches):
            unknown = switches.method.eq('omitted bridge')
            broken = x.segment.ne(x.segment.shift()).loc[switches.index]
            if not np.array_equal(unknown, broken):
                raise ValueError('Incorrect bridge flags ' + name)
            paired = switches.loc[~unknown]
            if not (paired.paired_as_of.eq(paired.prior) & paired.paired_as_of.lt(paired.index)).all():
                raise ValueError('Future or stale switch leg ' + name)
            flat = switches.index[unknown]
            if not np.allclose((x.close.shift()+x.prev_adjust).loc[flat], x.close.loc[flat]):
                raise ValueError('Unlinked spread enters level path ' + name)
        clocks.append(ordering(meta, x))
    table = pd.DataFrame(clocks).sort_values(['january_utc', 'market']).reset_index(drop=True)
    if write_clocks:
        write('market_clocks', table)
    else:
        recorded = pd.read_csv(OUT/'market_clocks.csv')
        pd.testing.assert_frame_equal(recorded.astype(str), table.astype(str))
    print(f'Passed {len(coverage)} tapes, {len(ledger)} switches and {source_count} receipts.')


if __name__ == '__main__':
    verify()
