"""Freeze D16.3 release list from C45, without accessing any reaction data."""
from pathlib import Path
from io import BytesIO
from hashlib import sha256
import subprocess
import pandas as pd
import numpy as np

D = Path(__file__).resolve().parents[1]
OUT = D / 'details'
C45 = 'c5eb9eb991690498ea564976d4d2f9cb5cb62b54'
C58 = 'c3ae427be5ee379b78ad69f7af66540829126ee5'
HEAD = '2012-12'  # December HICP published in January
LAST = '2026-11'
MONTHS = pd.period_range(HEAD, LAST, freq='M').astype(str)
SIGNS = ['--', '-+', '+-', '++', '-0', '+0', '0-', '0+', '00']
COUNTRIES = ('es', 'fr', 'de')


def table(path, ref=C45):
    name = 'c45' if ref == C45 else 'c58'
    raw = subprocess.check_output(['git', 'show', f'{ref}:research/{name}/{path}'], cwd=D)
    return pd.read_csv(BytesIO(raw), compression='gzip' if path.endswith('.gz') else None)


def scaled(events, key):
    sel = events.loc[(events.release == key) & (events.period <= LAST)].sort_values('time_utc')
    assert sel.period.is_unique
    cols = ['actual', 'consensus', 'source', 'time_utc']
    x = sel.set_index('period')[cols].copy()
    x['gap'] = (x.actual - x.consensus).round(5)
    # Preserve the sign of a poll miss. Each release gets its own prior scale.
    x['prior_n'] = x.gap.notna().cumsum().shift(fill_value=0)
    x['sigma'] = x.gap.shift().expanding(min_periods=12).std()
    x['z'] = x.gap / x.sigma.replace(0, np.nan)
    return x.reindex(MONTHS).add_prefix(key + '_')


def events():
    event = table('inputs/events.csv')
    fr_m = table('inputs/indicators.csv').query("series=='frm'").rename(columns={'series': 'release'})
    event = pd.concat([event, fr_m], ignore_index=True)
    event['time_utc'] = pd.to_datetime(event.time_utc, utc=True)
    e = pd.concat([scaled(event,key) for key in ('ea', 'ec', *COUNTRIES, 'frm')], axis=1)
    e.index.name = 'period'
    assert len(e) == 168 and e.ea_time_utc.is_unique and e.ea_time_utc.dt.year.between(2013,2026).all()
    assert e.ea_gap.notna().all() and e.ec_time_utc.isna().sum() == 4
    assert e.index[e.ec_gap.isna()].tolist() == MONTHS[:8].tolist()
    assert e.ec_time_utc.dropna().eq(e.ea_time_utc.loc[e.ec_time_utc.notna()]).all()
    audit = table('tables/euro_residuals.csv').query("release=='ea'").set_index('period').loc[MONTHS]
    for name in COUNTRIES:
        key = name + '_gap'
        news = e[key].where(e[name + '_time_utc'] < e.ea_time_utc)
        score = e[name + '_z']
        if name == 'fr':
            m = e.frm_gap.where(e.frm_time_utc < e.ea_time_utc)
            e['fr_monthly'] = news.isna() & m.notna()
            news = news.fillna(m)
            score = score.where(~e.fr_monthly, e.frm_z)
        e[name + '_before'] = news
        e[name + '_before_z'] = score.where(news.notna())
        np.testing.assert_allclose(news, audit[name + '_news'], equal_nan=True)
    before = e[[name+'_before' for name in COUNTRIES]]
    e['country'] = np.select([before.isna().any(axis=1),before.gt(0).all(axis=1),before.lt(0).all(axis=1)],
                             ['unknown','three beats','three misses'], default='mixed or flat')
    assert e.country.ne('unknown').equals(audit.has3)
    assert (e.country.ne('unknown') & ~e.fr_monthly).equals(audit.annual3)
    sign = lambda x: np.sign(x).map({1:'+', -1:'-', 0:'0'}).fillna('?')
    e['packet'] = sign(e.ea_gap) + sign(e.ec_gap)
    e['date'] = e.ea_time_utc.dt.strftime('%Y-%m-%d')
    assert e.date.is_unique
    e['prior_triple'] = np.select([e.country.eq('unknown'), e.country.eq('mixed or flat'),
        e.country.eq('three beats') & e.ea_gap.gt(0) | e.country.eq('three misses') & e.ea_gap.lt(0)],
        ['unknown','mixed or flat','same as headline'], default='other unanimous')
    return e.reset_index()


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    f = events()
    p = OUT / 't03_events.csv'
    f.to_csv(p, index=False, float_format='%.8g')
    print(sha256(p.read_bytes()).hexdigest())
    print(pd.crosstab(f.packet, f.country, margins=True))
    print(f.loc[f.packet.isin(['-+','+-']), ['date','packet','ea_gap','ec_gap','country']])
    print(f.loc[f.country!='unknown'].groupby('fr_monthly').size())
