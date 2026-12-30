"""C24 public inputs. Prices and download bodies must stay outside Git."""
from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import quote

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1]
REPO = OUT.parents[1]
WORK = Path(os.environ.get('C24_WORK', '/workspace/scratch/c24')).resolve()
if WORK == REPO or REPO in WORK.parents:
    raise ValueError('The market cache must be outside the repository')
sys.path.insert(0, str(REPO))
START, END = pd.Timestamp('2000-01-01'), pd.Timestamp('2026-12-24')
NY = 'America/New_York'
BERLIN = 'Europe/Berlin'
PRICES = ['open', 'high', 'low', 'close']
C18 = '5ebdd803ee0c5f39d6aea6764f5180e471320acc'
C23 = 'b4c4555ac7683de6496729f564091696234231bc'
DRAFT = WORK / 'mdloader/research/c23/code'
CHECKS, COVERAGE, SEGMENTS = [], [], []


def prior(sha, path):
    return subprocess.check_output(['git', 'show', f'{sha}:research/{path}'], cwd=REPO)


@lru_cache(maxsize=1)
def pinned_loaders():
    """Use C23's public-only API readers, price checks and planned expiry clocks.

    Both branches are immutable object IDs. Never call C23's inventory reader
    or performance study. Never write extracted sources into this checkout.
    """
    DRAFT.mkdir(parents=True, exist_ok=True)
    for name in ('source_fetch', 'source_segments', 'sources'):
        data = prior(C23, f'c23/code/{name}.py')
        dest = DRAFT / f'{name}.py'
        if not dest.exists() or dest.read_bytes() != data:
            dest.write_bytes(data)
    sys.path.insert(0, str(DRAFT))
    os.environ['C23_WORK'] = str(WORK / 'md')
    import source_fetch
    import sources
    if Path(source_fetch.__file__).parent != DRAFT or Path(sources.__file__).parent != DRAFT:
        raise RuntimeError('Load C24 from a fresh interpreter')
    return source_fetch, sources


class _PinnedModule:
    """Synthetic tests and local integrity checks need no network or draft."""
    def __init__(self, pos):
        self.pos = pos

    def __getattr__(self, name):
        return getattr(pinned_loaders()[self.pos], name)


fetch, c23 = _PinnedModule(0), _PinnedModule(1)


@lru_cache
def c18_manifest():
    """Reuse C18's hash-pinned public OANDA, early minute and Brent archives."""
    data = prior(C18, 'c18/tables/sources.csv')
    return pd.read_csv(BytesIO(data)).set_index('file', verify_integrity=True)


def c18(name):
    row = c18_manifest().loc[name]
    if not row.url.startswith('https://raw.githubusercontent.com/') or row.status != 200:
        raise ValueError(name)
    return github(row.url, row.sha256)


def github(url, digest=None):
    data = fetch.get(quote(url, safe=':/%'), timeout=150)
    if digest and sha256(data).hexdigest() != digest:
        raise ValueError('Published archive has changed')
    return data


def public_csv():
    rows = sorted(fetch.RECEIPTS.values(), key=lambda d: d['url'])
    write('market_receipts', pd.DataFrame(rows, columns=['utc', 'sha256', 'url']))
    write('market_checks', pd.DataFrame(CHECKS).drop_duplicates())
    write('coverage', pd.DataFrame(COVERAGE))
    write('market_segments', pd.DataFrame(SEGMENTS))


def write(name, table):
    temp = OUT / f'.{name}.tmp'
    table.to_csv(temp, index=False, float_format='%.6g')
    temp.replace(OUT / (name + '.csv'))


def check(symbol, source, reference, a, b, *, bp=False, min_n=1, limit=None):
    """Same-session unit/identity audit only. No movement or event conditioning."""
    comp = pd.concat([a.rename('a'), b.rename('b')], axis=1, join='inner').dropna().sort_index().loc[START:END]
    diff = (comp.a - comp.b).abs()
    if not bp:
        diff = 1e4 * diff / comp.b.abs()
    if len(comp) < min_n or (limit is not None and diff.median() > limit):
        raise ValueError(f'Check {symbol} {source} against {reference} ({len(comp)}, {diff.median()})')
    CHECKS.append(dict(market=symbol, source=source, reference=reference, n=len(comp),
                       first=comp.index.min().date(), last=comp.index.max().date(),
                       median_absolute_bp=diff.median(), p95_absolute_bp=diff.quantile(.95),
                       unit='yield bp' if bp else 'relative bp'))


def candle_valid(frame):
    return (frame.high.gt(frame.low) & frame.close.between(frame.low, frame.high)
            & frame.open.between(frame.low, frame.high))


def session_frame(frame):
    """Retain genuine repeated fixings. Reject duplicate and malformed sessions."""
    x = frame.copy().sort_index().loc[START:END]
    if not x.index.equals(x.index.normalize()) or x.index.tz or x.index.hasnans or x.index.has_duplicates:
        raise ValueError('Invalid session dates')
    x = x.loc[x.close.notna() & (x.index.weekday < 5)].copy()
    for col in PRICES[:-1]:
        if col not in x:
            x[col] = np.nan
    x.loc[~candle_valid(x), ['high', 'low']] = np.nan
    return x


def daily_yahoo(ticker, kind='INDEX', *, negative_ok=False):
    data = fetch.yahoo(ticker)
    meta = data['meta']
    if meta['dataGranularity'] != '1d' or meta['instrumentType'] != kind:
        raise ValueError(f'Unexpected symbol family {ticker}')
    dates = pd.to_datetime(data['timestamp'], unit='s', utc=True)
    dates = dates.tz_convert(meta['exchangeTimezoneName']).tz_localize(None).normalize()
    x = pd.DataFrame(data['indicators']['quote'][0], index=dates).astype(float)
    x = x[~x.index.duplicated(keep='last')].sort_index().dropna(subset=['close'])
    if not negative_ok:
        x = x.loc[x.close.gt(0)]
    stale = x.close.eq(x.close.shift()) & x.high.eq(x.low) & x.volume.fillna(0).eq(0)
    return session_frame(x.loc[~stale])


def stamp(x, source, zone, cut, lag=0, availability=None, ny=False):
    return x.assign(source=source, zone=zone, cut=cut, lag=lag, pub_cut=cut if availability is None else availability,
                    fx_ny=int(ny))


def finish(symbol, asset, country, frame, basis, *, alt=False):
    """One private tape per market. Changes may never straddle a source break."""
    x = session_frame(frame)
    if x.empty or not np.isfinite(x.close).all():
        raise ValueError(symbol + ' missing prices')
    if asset != 'rates' and symbol != 'WTI' and not x.close.gt(0).all():
        raise ValueError(symbol + ' nonpositive price')
    for k, default in [('roll', 0), ('prev_adjust', 0.), ('age_hours', 0)]:
        if k not in x:
            x[k] = default
        x[k] = x[k].fillna(default)
    gap = x.index.to_series().diff().dt.days.gt(20)
    if 'break' in x:
        gap |= x['break'].fillna(False)
    x['segment'] = (x.source.ne(x.source.shift()) | gap).cumsum()
    fields = PRICES + ['roll', 'segment', 'prev_adjust', 'zone', 'cut', 'lag', 'pub_cut', 'fx_ny', 'source', 'age_hours']
    tape = x[fields].copy()
    integer = ['roll', 'lag', 'fx_ny', 'age_hours']
    tape[integer] = tape[integer].astype(int)
    if not tape.age_hours.between(0, 16).all() or (tape.fx_ny.eq(1) & tape.age_hours.ne(0)).any():
        raise ValueError('Invalid FX staleness')
    if tape[fields[3:]].isna().any().any() or (tape.lag < 0).any():
        raise ValueError(symbol + ' incomplete clock or source')
    if (tape.prev_adjust.ne(0) & tape.roll.ne(1)).any():
        raise ValueError(symbol + ' adjustment away from roll')
    if ((tape.fx_ny == 1) & ((tape.zone != NY) | (tape.cut != '17:00'))).any():
        raise ValueError(symbol + ' invalid New York cut')
    path = WORK / ('bars_ny' if alt else 'bars') / (symbol + '.csv')
    path.parent.mkdir(parents=True, exist_ok=True)
    tape.to_csv(path, index_label='date', date_format='%Y-%m-%d')
    if alt:
        return sha256(path.read_bytes()).hexdigest()
    row = {'market': symbol, 'class': asset, 'country': country}
    for k in ['zone', 'cut', 'lag', 'pub_cut']:
        row[k] = tape.tail(300)[k].mode().iat[0]
    row.update(basis=basis, first=tape.index.min().date(), last=tape.index.max().date(),
               n=len(tape), n_ohlc=tape.high.count(), n_ny17=tape.fx_ny.sum(), rolls=tape.roll.sum(),
               last_age_hours=tape.age_hours.iat[-1],
               segments=tape.segment.nunique(), stale_calendar_days=(END-tape.index.max()).days,
               tape_sha256=sha256(path.read_bytes()).hexdigest())
    COVERAGE.append(row)
    for seg, part in tape.groupby('segment'):
        SEGMENTS.append(dict(market=symbol, segment=seg, source=part.source.iat[0],
                             first=part.index.min().date(), last=part.index.max().date(),
                             n=len(part), n_ohlc=part.high.count(), n_ny17=part.fx_ny.sum(),
                             zone=part.zone.iat[-1], usual_cut=part.cut.mode().iat[0],
                             min_lag=part.lag.min(), max_lag=part.lag.max(),
                             usual_pub_cut=part.pub_cut.mode().iat[0]))
    print(symbol, row['first'], row['last'], row['n'], row['n_ohlc'], flush=True)
