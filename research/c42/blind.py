"""Independent audit of six C42 quantities, using only the lock and public inputs.

From the checkout, in a fresh Python process with the C33 dependencies installed
    python research/c42/blind.py --cache /path/to/md/source/raw --work /tmp/audit

The cache holds HTTP bodies and their receipts. Decoding uses only the public
C33 acquisition routine and earlier readers. No C42 modules or results are used.
Local audit ledgers and the raw bodies stay outside Git.

The first pass permits controls released strictly before the current SPX evening.
The timing sensitivity requires release by the preceding SPX evening. Both runs
keep the original match links for their own delayed-entry comparisons.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd

C33 = 'b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba'
C24 = '9565b1ed99593c02856414964d0bfcf63778697b'
NY = 'America/New_York'
END = pd.Timestamp('2026-12-24 18:30')
EVENING = pd.Timedelta(hours=18, minutes=30)
BREAK = pd.Timestamp('2019-01-01')
G10 = 'EURUSD USDJPY GBPUSD USDCHF AUDUSD NZDUSD USDCAD USDSEK USDNOK'.split()
ASIA = 'USDCNH USDKRW USDINR USDIDR USDTHB USDSGD USDTWD USDMYR USDPHP'.split()
EM = ASIA + ['USDBRL', 'USDMXN', 'USDZAR']
FX = G10 + EM
US = 'US2Y US5Y US10Y US30Y'.split()
DELAYED = 'DE2Y DE10Y GB10Y JP10Y AU10Y'.split()
OTHER = ('SPX NDX RUT SX5E DAX FTSE N225 TOPIX KOSPI TAIEX HSI HSCEI CSI300 '
         'NIFTY STI ASX200 JCI IBOV BRENT WTI NATGAS TTF GOLD SILVER COPPER VIX').split()
TICKERS = FX + US + DELAYED + OTHER
DE_FEE = .6  # yield bp, C24 code/design.py at the above commit


def read_at(repo, sha, file):
    return subprocess.check_output(['git', 'show', sha + ':' + file], cwd=repo)


def decode(repo, cache, work):
    """Run C33 against an isolated copy of the raw response cache, offline."""
    folder = work / 'prior/research/c33'
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'acquire.py').write_bytes(read_at(repo, C33, 'research/c33/acquire.py'))
    raw = work / 'raw'
    dest = raw / 'md/source/raw'
    if cache != dest:
        shutil.copytree(cache, dest, dirs_exist_ok=True)
    os.environ['C33_WORK'] = str(raw)
    sys.path[:0] = [str(folder), str(repo)]
    sys.dont_write_bytecode = True
    import acquire
    acquire.ROOT = repo
    with (raw / 'build.log').open('w') as log, contextlib.redirect_stdout(log):
        acquire.daily(offline=True)


def native(path, symbol):
    """One row per local session. Clocks hereafter are New York wall time."""
    bar = pd.read_csv(path / (symbol + '.csv'), index_col='date', parse_dates=True)
    assert bar.index.is_unique and bar.index.is_monotonic_increasing
    assert bar.zone.nunique() == 1 and bar.index[-1] < END
    local = bar.index + pd.to_timedelta(bar.lag, unit='D') + pd.to_timedelta(bar.pub_cut + ':00')
    release = local.dt.tz_localize(bar.zone.iloc[0]).dt.tz_convert(NY).dt.tz_localize(None).cummax()

    if symbol in FX:
        assert bar.zone.eq(NY).all() and bar.cut.eq('17:00').all()
        # A missing scheduled quote invalidates both adjacent returns.
        expected = pd.bdate_range(bar.index[0], bar.index[-1])
        expected = expected[~expected.strftime('%m-%d').isin(['01-01', '12-25'])]
        bar = bar[bar.fx_ny.eq(1) & bar.age_hours.eq(0)].reindex(expected)
        release = release.reindex(expected)
    basis = bar.close.shift() + bar.prev_adjust
    movement = bar.close - basis
    is_rate = symbol in US + DELAYED
    if not is_rate:
        movement *= 10000 / basis.abs().replace(0, np.nan)
    usable = bar.segment.eq(bar.segment.shift()) & bar.index.to_series().diff().dt.days.le(10)
    movement = movement.where(usable)
    floor = .5 if is_rate else 5 if symbol in ASIA else 1 if symbol in FX else 2

    # A return enters the history only after publication AND after its own date.
    good = movement.dropna()
    observable = pd.concat([release.loc[good.index], good.index.to_series() + pd.Timedelta(days=1)], axis=1)
    history = pd.DataFrame({'start': good.index.to_series().shift(20),
                            'mad': good.abs().rolling(21).mean(),
                            'asof': observable.max(axis=1)}).dropna()
    assert history['asof'].is_monotonic_increasing
    order = pd.DataFrame({'asof': bar.index + EVENING})
    past = pd.merge_asof(order, history, on='asof').set_axis(bar.index)
    normal = (1.2533 * past.mad).clip(lower=floor).where((bar.index-past.start).dt.days <= 93)
    z = movement / normal
    return pd.DataFrame(dict(dx=movement, normal=normal, z=z, release=release,
                             now=z.where(release <= bar.index + EVENING)))


PATTERN = {
    'growth':         'US10Y SPX RUT COPPER USD',
    'inflation':      'US10Y OIL -SPX GOLD US5Y',
    'central_bank':   'US2Y -NDX USD -GOLD -SLOPE',
    'term_premium':   'US30Y SLOPE US10Y -SPX GOLD',
    'risk_aversion':  '-SPX VIX -US10Y -USDJPY -AUDUSD',
    'dollar_funding': 'USD EM -SPX -GOLD USDJPY',
    'energy_supply':  'OIL -SPX -USDNOK -USDCAD NATGAS',
    'china':          'CHINA AUDUSD -USDCNH COPPER -USDSGD',
    'ai_chips':       'NDX TECH TAIEX KOSPI N225',
}


def classify(tapes):
    """Use both directions of each template. Only the risk row needs a leader."""
    sessions = tapes['SPX'].index
    z = pd.DataFrame({k: t.now for k, t in tapes.items()}, index=sessions).dropna(thresh=12)
    assert z[DELAYED].isna().all().all() and len(z.columns) == 56
    x = z.copy()
    usd = x[G10].mul([1 if t.startswith('USD') else -1 for t in G10])
    x['USD'] = usd.median(axis=1).where(usd.count(axis=1) >= 5)
    x['EM'] = x[EM].median(axis=1).where(x[EM].count(axis=1) >= 2)
    x['OIL'] = x[['BRENT','WTI']].median(axis=1)
    x['CHINA'] = x[['HSI','HSCEI','CSI300']].median(axis=1)
    x['SLOPE'] = x.US10Y - x.US2Y
    x['TECH'] = x.NDX - x.RUT
    choice = pd.DataFrame({'name': 'unnamed', 'polarity': 0, 'score': -np.inf}, index=z.index)
    for label, factors in PATTERN.items():
        v = pd.concat([(-x[k[1:]] if k.startswith('-') else x[k]) for k in factors.split()], axis=1)
        for side in (1, -1):
            signed = v * side
            anchors = signed.iloc[:, :2]
            ok = anchors.ge(.35).all(axis=1) & anchors.ge(1).any(axis=1)
            ok &= signed.iloc[:, 2:].ge(.10).sum(axis=1).ge(2)
            score = signed.clip(-3, 3).mul([9, 9, 4, 4, 4]).sum(axis=1) / 30
            wins = ok & score.gt(choice.score)
            choice.loc[wins, 'name'] = label
            choice.loc[wins, 'polarity'] = side
            choice.loc[wins, 'score'] = score[wins]
    risk = choice.name.eq('risk_aversion')
    response = z.loc[risk, ['USDJPY','AUDUSD','US10Y','SPX','VIX']].mul([-1,-1,-1,-1,1])
    choice.loc[risk, 'leader'] = response.mul(choice.polarity[risk], axis=0).idxmax(axis=1)
    return z, choice.drop(columns='score')


def forward(tape, dates, horizon, skip=0):
    """Full subsequent native path, with the availability of its final point."""
    terms = [tape.dx.shift(-i) for i in range(1 + skip, 1 + skip + horizon)]
    total = pd.concat(terms, axis=1).sum(axis=1, min_count=horizon)
    end = tape.release.shift(-horizon-skip)
    valid = end.le(END) & ((tape.index < BREAK) == end.lt(BREAK)) & tape.normal.notna()
    return pd.DataFrame({'dx': total.where(valid), 'end': end, 'normal': tape.normal}).reindex(dates)


def pair(signal, select, pool, available, lag=None, *, previous=False):
    """Nearest prior control in the era with observed outcome. Reuse allowed."""
    dates = signal.index
    post = np.asarray(dates >= BREAK)
    q = signal.to_numpy()
    source = np.flatnonzero(pool & signal.notna() & available.notna())
    result = {}
    for i in np.flatnonzero(select & signal.notna()):
        valid = source[(source < i) & (post[source] == post[i]) & (q[source]*q[i] > 0)]
        if previous:
            valid = valid[available.iloc[valid] <= dates[max(0, i-1)] + EVENING]
        else:
            valid = valid[available.iloc[valid] < dates[i] + EVENING]
        if lag is not None:
            valid = valid[(lag.iloc[valid]-lag.iloc[i]).abs() <= .5]
        if len(valid):
            # Source is sorted oldest first. Reverse before argmin to break ties.
            distance = np.abs(q[valid[::-1]]-q[i])
            best = int(distance.argmin())
            if distance[best] <= max(.30, abs(q[i])/10):
                result[dates[i]] = dates[valid[::-1][best]]
    return pd.Series(result, dtype='datetime64[ns]', name='control')


def fed(repo, spx, z, choice, previous=False):
    data = pd.read_csv(io.BytesIO(read_at(repo, C24, 'research/c24/schedule_archive.csv')))
    calendar = data[data.event.eq('fed')]
    assert calendar.zone.eq(NY).all()
    when = pd.to_datetime(calendar.date + ' ' + calendar.time)
    trading = spx.release.searchsorted(when, side='right')
    meetings = spx.index[trading[trading < len(spx)]]
    event = z.index.isin(meetings)
    hit = choice.name.eq('central_bank')
    match = pair(z.abs().max(axis=1), event, ~event, z.index.to_series() + EVENING, previous=previous)
    frame = pd.DataFrame({'hit': hit.loc[event], 'control': match})
    frame['control_hit'] = match.map(hit)
    return frame


def runs(labels):
    group = labels.name.ne(labels.name.shift()).cumsum()
    age = labels.groupby(group).cumcount() + 1
    valid = labels.name.ne('unnamed') & age.eq(3)
    fourth = labels.name.shift(-1)
    observable = fourth.notna() & ((labels.index < BREAK) == (labels.index.to_series().shift(-1) < BREAK))
    same = labels.name.eq(fourth)
    keeps_pol = same & labels.polarity.eq(labels.polarity.shift(-1))
    return labels.assign(observable=observable, same=same & observable,
                         same_polarity=keeps_pol & observable).loc[valid]


def bund(tape, z, labels, previous=False):
    """Compare the next German move, and then one session later, under both legs."""
    # Current native date is the base. Its price is never used to select direction.
    public = tape.groupby('release').z.last()
    now = public.reindex(z.index + EVENING, method='ffill', tolerance=pd.Timedelta(days=7))
    now.index = z.index
    first, delayed = (forward(tape, z.index, 1, skip) for skip in (0, 1))
    lagging = now.abs().lt(1) & first.dx.notna()
    other = lagging & ~labels.name.isin(['risk_aversion','unnamed'])
    eligible = lagging & labels.name.eq('risk_aversion')
    legs = [pair(z[t], eligible & labels.leader.eq(t), other, first.end, now, previous=previous)
            for t in labels.leader.dropna().unique()]
    match = pd.concat(legs).sort_index()
    signed = -labels.loc[eligible, 'polarity']
    frame = pd.DataFrame({'sign': signed, 'leader': labels.loc[eligible, 'leader'], 'control': match})
    for key, path in [('net', first), ('late_net', delayed)]:
        frame[key] = (signed * path.dx - DE_FEE) / first.normal
        frame['control_' + key] = (signed * match.map(path.dx) - DE_FEE) / match.map(first.normal)
    return frame


def reversals(tapes, z, labels, previous=False):
    named = labels.name.ne('unnamed')
    events = []
    for ticker, market in tapes.items():
        size = z[ticker]
        if not size.notna().any():
            continue
        path = forward(market, z.index, 5)
        big = size.abs().ge(2) & path.dx.notna()
        match = pair(size, big & ~named, big & named, path.end, previous=previous)
        if match.empty:
            continue
        reversed_ = (size * path.dx).lt(0)
        events.append(pd.DataFrame({'ticker': ticker, 'control': match,
                                    'reversal': reversed_.loc[match.index],
                                    'control_reversal': match.map(reversed_)}))
    return pd.concat(events).sort_index()


def splits(tapes, z):
    eq, rate = [forward(tapes[ticker], z.index, 5).dx for ticker in ('SPX','US10Y')]
    split = z.SPX.abs().ge(.75) & z.US10Y.abs().ge(.75) & (z.SPX*z.US10Y < 0)
    y = eq*z.US10Y > 0
    s = rate*z.SPX > 0
    return pd.DataFrame({'yield_only': y & ~s, 'spx_only': s & ~y,
                         'both': y & s, 'neither': ~y & ~s})[split & eq.notna() & rate.notna()]


def summary(labels, run, event, bond, leg, split):
    matched = event.dropna(subset=['control'])
    b = bond.dropna(subset=['control', 'net', 'control_net'])
    both = b.dropna(subset=['late_net', 'control_late_net'])
    rev = leg[['reversal','control_reversal']].groupby(level=0).mean()
    return {
        'spx': dict(active=len(labels), unnamed=int(labels.name.eq('unnamed').sum())),
        'day_three': dict(runs=len(run), known_day_four=int(run.observable.sum()),
                          same_family=int(run.same.sum()), same_polarity_too=int(run.same_polarity.sum())),
        'fed': dict(raw_n=len(event), raw_hits=int(event.hit.sum()), matched_n=len(matched),
                    hits=int(matched.hit.sum()), control_hits=int(matched.control_hit.sum())),
        'risk_aversion_DE10Y_1': dict(raw_n=len(bond), raw_net=bond.net.mean(),
                    matched_n=len(b), net=b.net.mean(), control_net=b.control_net.mean(),
                    excess=(b.net - b.control_net).mean(), common_n=len(both),
                    common_net=both.net.mean(), common_control_net=both.control_net.mean(),
                    delayed_net=both.late_net.mean(), delayed_control_net=both.control_late_net.mean()),
        'unnamed_reversal_5': dict(pairs=len(leg), matched_dates=len(rev),
                    unnamed=rev.reversal.mean(), named=rev.control_reversal.mean(),
                    excess=(rev.reversal - rev.control_reversal).mean()),
        'split_SPX_US10Y_5': dict(n=len(split), **split.sum().astype(int).to_dict()),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path, default=Path.cwd())
    p.add_argument('--work', type=Path, required=True)
    p.add_argument('--cache', type=Path, help='public md/source/raw directory')
    p.add_argument('--reuse', action='store_true', help='reuse this audit’s own decoded tapes')
    args = p.parse_args()
    repo, work = args.repo.resolve(), args.work.resolve()
    if work.is_relative_to(repo):
        p.error('Use a scratch directory outside the checkout.')
    if not args.reuse:
        if not args.cache:
            p.error('Supply the public response cache with --cache.')
        decode(repo, args.cache.resolve(), work)
    bars = work / 'raw/bars'
    tapes = {t: native(bars, t) for t in TICKERS}
    z, names = classify(tapes)
    receipts = pd.read_csv(work / 'raw/public/research/c24/market_receipts.csv')
    hashes = '\n'.join(sorted(receipts.sha256)).encode('ascii')
    out = dict(reader=C33, schedule=C24, receipts=len(receipts),
               sorted_body_hashes_sha256=hashlib.sha256(hashes).hexdigest(),
               start=str(z.index[0].date()), last=str(z.index[-1].date()))
    for previous in (False, True):
        tables = dict(names=names, runs=runs(names), fed=fed(repo, tapes['SPX'], z, names, previous),
                      bund=bund(tapes['DE10Y'], z, names, previous),
                      reversals=reversals(tapes, z, names, previous), splits=splits(tapes, z))
        prefix = 'previous_spx_evening_' if previous else ''
        for key, frame in tables.items():
            if not previous or key in ('fed', 'bund', 'reversals'):
                frame.to_csv(work / (prefix + key + '.csv'), index_label='date')
        dest = out.setdefault('previous_spx_evening', {}) if previous else out
        for era, mask in [('early', lambda d: d < BREAK), ('late', lambda d: d >= BREAK),
                          ('all', lambda d: d.notna())]:
            result = summary(*(x[mask(x.index)] for x in tables.values()))
            if previous:
                result = {k: result[k] for k in ('fed', 'risk_aversion_DE10Y_1', 'unnamed_reversal_5')}
            dest[era] = result
    report = json.dumps(out, indent=2, allow_nan=False)
    print(report)
    (work / 'blind.json').write_text(report + '\n')


if __name__ == '__main__':
    main()
