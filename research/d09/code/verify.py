"""Recompute pre-event states directly from the frozen common prices for an independent check.

Requires the normalized external cache. Each topic retains its own observation clock.
For the regional markets the checks reuse the original loaders and recalculate the outcomes.
"""
from functools import lru_cache
from hashlib import sha256

import numpy as np
import pandas as pd

from sources import CODE, END, OUTPUT, verify


@lru_cache(maxsize=None)
def load(asset):
    return pd.read_csv(OUTPUT / (asset + ".csv"), index_col=0, parse_dates=[0]).value


def same(a, b):
    np.testing.assert_allclose(a, b, rtol=2e-7, atol=2e-7, equal_nan=True)


def state(d, asset, x=None):
    if x is None:
        x = load(asset)
    i = x.index.get_indexer(pd.DatetimeIndex(d.pre))
    assert (i >= 0).all()
    same(d.level, x.iloc[i])
    rates = asset in {"US2Y", "US5Y", "US10Y", "USBE10"}
    for n, col, z in [(5, "w", "zw"), (21, "m", "zm")]:
        old = x.index.to_series().shift(n).iloc[i]
        assert old.fillna(pd.Timestamp(0)).tolist() == pd.to_datetime(d[col + "_start"]).fillna(pd.Timestamp(0)).tolist()
        r = (x.diff(n) * 100).round(9) if rates else x.pct_change(n, fill_method=None) * 100
        same(d[col], r.iloc[i])
        prev = r.rolling(252)
        same(d[z], ((r - prev.mean().shift()) / prev.std().shift()).iloc[i])
    for n in (50, 200):
        same(d["mean" + str(n)], x.rolling(n).mean().iloc[i])
    daily = x.diff() if rates else np.log(x).diff()
    vol = daily.rolling(20).std()
    same(d.rv, (vol / vol.rolling(252).median().shift()).iloc[i])
    return x, i


def returns(d, x, start, end, col, delta, bp=False):
    mask = d[end].notna() & d[col].notna()
    finish = x.index.get_indexer(pd.DatetimeIndex(d.loc[mask, end]))
    entry = start[mask.to_numpy()]
    assert (finish >= 0).all() and (finish - entry == delta).all()
    a, b = x.values[entry], x.values[finish]
    same(d.loc[mask, col], (b - a if bp else b / a - 1) * 100)
    return len(a)


def calendar_check():
    """Locate every seasonal and ballot endpoint directly on the market panels."""
    from sources import CACHE
    checked, exits = 0, 0
    turns = read(4, 'events')
    turns = turns[turns['sample'].str.endswith('All turns')]
    for symbol, group in turns.groupby('asset'):
        y, idx = state(group, symbol)
        for row, i in zip(group.to_dict('records'), idx, strict=True):
            assert y.index[i + 1] == pd.Timestamp(row['event'])
            year = row['year']
            entry = y.loc[:f'{year}-12-23'].iloc[-1]
            same(entry, row['entry_yield'])
            same(100 * (y.iloc[i] - y.loc[f'{year}-11'].iat[-1]), row['december_bp'])
            for endpoint, day, field in [(y.loc[f'{year}-12'], 'end_dec', 'Dec end'),
                                         (y.loc[f'{year+1}-01'].head(10), 'end_jan', 'Jan session 10')]:
                assert str(endpoint.index[-1].date()) == row[day]
                same(100 * (endpoint.iat[-1] - entry), row[field])
                exits += 1
            checked += 1
    # Sunday ballots have Saturday D−120s. The final mark must predate the ballot.
    spread = pd.read_csv(CACHE / 't08_mi_spread_oat_bund.csv', index_col='date', parse_dates=True).spread_pb
    px = pd.DataFrame({'EURUSD': load('EURUSD'), 'EURCHF': load('EURUSD') * load('USDCHF'),
                       'CAC/DAX': load('CAC') / load('DAX'), 'OAT−Bund 10y': spread}).dropna()
    for _, row in read(8, 'events').iterrows():
        day = pd.Timestamp(row.vote)
        assert day.weekday() == 6 and row.pre == row.entry
        last = px.loc[px.index < day].iloc[-1]
        assert last.name == pd.Timestamp(row.end)
        for lag, first in [(120, row.entry), (60, row.middle)]:
            start = px.loc[:day - pd.Timedelta(days=lag)].iloc[-1]
            assert start.name == pd.Timestamp(first)
            a, b = start[row.asset], last[row.asset]
            if lag == 120:
                same(row.level, a)
            same(row[f'{lag}d'], b - a if row.asset == 'OAT−Bund 10y' else (b / a - 1) * 100)
            exits += 1
        checked += 1
    return checked, exits


def regional_check(k):
    """Reprice peer legs and local yields independently on their respective calendars."""
    checked, exits = 0, 0
    if k == 5:
        from t05 import bonds
        markets = {'MGS10Y': bonds().to_frame('MGS10Y')}
        for name, peers in [('KLCI', ['JCI', 'STI']), ('USDMYR', ['USDIDR', 'USDPHP', 'USDSGD'])]:
            markets[name] = load(name).to_frame(name)
            for peer in peers:
                quotes = load(peer)
                # Holiday carry only for the peer leg at Malaysian equity closes.
                i = quotes.index.get_indexer(markets[name].index, method='pad', tolerance='7D')
                markets[name][peer] = np.where(i < 0, np.nan, quotes.values[i])
    elif k == 7:
        from t07 import PEERS, quotes, yields
        fx, rates = quotes(), yields()
    elif k == 9:
        from t09 import markets as indo_markets
        markets = indo_markets()
    else:
        raise ValueError(k)
    for sample, d in read(k, 'events').groupby('sample'):
        for _, row in d.iterrows():
            if k == 7:
                symbol = row.ccy
                m = (rates[symbol].to_frame(symbol) if row.asset == 'Local 10y'
                     else fx[[symbol, *PEERS[symbol]]].dropna())
                is_rate = row.asset == 'Local 10y'
            else:
                symbol = row.asset
                m = markets[symbol]
                is_rate = symbol == 'MGS10Y'
                if k == 5 and not sample.endswith('vs peers'):
                    m = m[[symbol]]
            when = pd.Timestamp(row.event)
            i = m.index.searchsorted(when) - 1
            assert i >= 0 and str(m.index[i].date()) == row.pre
            same(m.iloc[i, 0], row.level)
            if k == 9:
                assert str(m.index[i + 1].date()) == row.entry
                assert row.event == (row.announcement if sample.endswith('announcement') else row.start)
            checked += 1
            start = i + (k == 9)
            for h in ((1, 5, 20, 60) if k == 5 else (5, 20, 60)):
                outcome = row[f'+{h}']
                end_date = row[{5: 'end', 7: 'end_', 9: 'exit'}[k] + str(h)]
                if start + h >= len(m):
                    assert pd.isna(outcome) and pd.isna(end_date)
                    continue
                assert str(m.index[start + h].date()) == end_date
                a, b = m.iloc[[start, start + h]].to_numpy()
                change = (b - a if is_rate else (b - a) / a) * 100
                measured = change[0] - (change[1:].mean() if len(change) > 1 else 0)
                same(outcome, measured)
                exits += 1
    return checked, exits


def verify_prices():
    verify()
    coverage = pd.read_csv(CODE / "market_coverage.csv")
    for row in coverage.itertuples():
        f = OUTPUT / (row.asset + ".csv")
        assert sha256(f.read_bytes()).hexdigest() == row.sha256
        x = load(row.asset)
        assert (x.index.min().date().isoformat(), x.index.max().date().isoformat(), len(x)) == (row.start, row.end, row.n)
        assert x.index.max() <= END and x.index.is_unique and x.index.is_monotonic_increasing
        same(x.iat[-1], row.last)
    assert sha256((OUTPUT / "positions.csv").read_bytes()).hexdigest() == (CODE / "positions.sha256").read_text().split()[0]
    checked, exits = 0, 0
    # First falls use the previous 20 sessions whether or not those earlier
    # falls qualified for inclusion. The Asian clock starts one local close later.
    sox = load('SOX')
    raw = np.flatnonzero(sox.values[1:] <= .96 * sox.values[:-1]) + 1
    first = sox.index[raw[np.diff(raw, prepend=-21) > 20]]
    first = first[first.year >= 1995]
    assert len(first) == 83 and END not in first
    for asset, rows in read(1, 'events').groupby('asset'):
        x, i = state(rows, asset)
        assert first.equals(pd.DatetimeIndex(rows.us_day))
        side = 'left' if asset in {'SOX', 'NDX'} else 'right'
        expected = x.index.searchsorted(first, side=side)
        assert np.array_equal(i + 1, expected)
        assert x.index[expected].equals(pd.DatetimeIndex(rows.entry))
        checked += len(rows)
        for h in (1, 5, 20):
            exits += returns(rows, x, expected, f'exit{h}', f'+{h}', h)

    # Use integer cents for a separate threshold check.
    crude = load('Brent')
    cents = (crude * 100).round().astype(int)
    jumps = cents.index[(cents.index.year >= 1990) & (cents * 1000 >= cents.shift() * 1035)]
    positions = pd.read_csv(OUTPUT / 'positions.csv').query("asset == 'Brent'").sort_values('released')
    for asset, frame in read(2, 'events').groupby('asset'):
        rows = frame.sort_values('event')
        x, i = state(rows, asset)
        assert pd.DatetimeIndex(rows.event).equals(jumps.intersection(x.index[1:]))
        same(x.iloc[i + 1], rows.entry)
        checked += len(rows)
        for h in (1, 5, 20):
            exits += returns(rows, x, i + 1, f'end{h}', f'+{h}', h, bp=asset in {'US10Y', 'USBE10'})
        if asset == 'Brent':
            for row in rows.itertuples():
                eligible = positions[positions.released < row.pre]
                if eligible.empty:
                    assert pd.isna(row.mm_net)
                else:
                    assert row.mm_net == eligible.net.iat[-1] and row.mm_released == eligible.released.iat[-1]
            share = 100 + (crude.shift(-5) - crude) * 100 / crude.diff()
            same(share.loc[jumps], rows.retained5)

    for k in (3, 6):
        for asset, rows in read(k, 'events').groupby('asset'):
            x, i = state(rows, asset)
            checked += len(rows)
            if k == 3:
                assert x.index[i + 1].equals(pd.DatetimeIndex(rows.event))
                for h in (0, 5, 20, 60):
                    key = f'+{h}' if h else 'D0'
                    exits += returns(rows, x, i + int(h > 0), 'end_' + key, key,
                                     h or 1, bp=asset.startswith('US'))
            elif k == 6:
                i = x.index.get_indexer(pd.DatetimeIndex(rows.entry))
                for h in (20, 60):
                    exits += returns(rows, x, i, f'exit{h}', f'+{h} %', h)
                    for start, reported in zip(i, rows[f'RV{h} %']):
                        realised = np.std(np.diff(np.log(x.values[start:start + h + 1])), ddof=1)
                        same(realised * np.sqrt(252) * 100, reported)
    extra, values = calendar_check()
    checked += extra
    exits += values
    for k in (5, 7, 9):
        extra, values = regional_check(k)
        checked += extra
        exits += values
    for _, row in read(10, 'events').query("asset == 'Home FX'").iterrows():
        def home(ticker):
            return load(ticker + 'USD') if ticker in {'AUD', 'NZD'} else 1 / load('USD' + ticker)
        pair = pd.concat([home(row.fx), home(row.counter)], axis=1).dropna()
        p = pair.iloc[:, 0]
        entry = p.index.searchsorted(pd.Timestamp(row.event))
        assert p.index[entry] == pd.Timestamp(row.entry)
        assert p.index[entry - 1] == pd.Timestamp(row.pre)
        same(row.low, p.iloc[entry - 504:entry].min())
        assert row.level <= row.low * 1.020000001
        checked += 1
        for h in [5, 20, 60]:
            if entry + h >= len(pair):
                assert pd.isna(row[f'peer+{h}']) and pd.isna(row[f'USD+{h}'])
                continue
            a, b = (pair.iloc[entry + h] / pair.iloc[entry]).to_numpy()
            same((a - 1) * 100, row[f'USD+{h}'])
            same((a / b - 1) * 100, row[f'peer+{h}'])
            exits += 2
    print(f'{len(coverage)} market hashes, {checked} pre-event observations, {exits} outcomes checked')


def read(topic, suffix):
    return pd.read_csv(CODE / f't{topic:02d}_{suffix}.csv', low_memory=False)


def headlines():
    """Reconcile the report to the event ledgers without using the report generators."""
    semis = read(1, 'events')
    assert semis.groupby('asset').size().eq(83).all() and semis.asset.nunique() == 8
    sox = semis.query("asset == 'SOX' and sox_ma200 == 0")
    assert len(sox) == 26 and round(sox['+5'].median(), 2) == -1.28
    oil = read(2, 'events').query("asset == 'Brent'")
    tags = oil[oil.incident]
    assert [s.retained5.count() for s in (tags, oil)] == [35, 457]
    assert [round(s.retained5.median(), 1) for s in (tags, oil)] == [91.5, 96.3]
    assert tags.turn.sum() == 3 and tags.loc[tags.turn, 'retained5'].isna().all()
    reports = read(3, 'releases')
    assert reports.event.iat[-1] == str(END.date())
    assert reports.change_pts.iat[-1] == -10.2
    assert reports.SPX_D0.iat[-1].round(2) == -.42 and reports.DXY_D0.iat[-1].round(2) == -.05
    releases = reports.iloc[:-1]
    selects = releases.change_pts <= -8
    assert selects.sum() == 21 and releases.real_pce_3.count() == 235
    assert (selects & (releases.next_prior_change > -8)).sum() == 7
    assert (~selects & (releases.next_prior_change <= -8)).sum() == 2
    assert [round(s.real_pce_3.median(), 2) for s in (releases[selects], releases)] == [.60, .59]
    conf = read(3, 'events').query("asset == 'US10Y' and ma50 == 1")
    assert len(conf) == 9 and conf['+20'].median() == -12
    turns = read(4, 'events')
    for sym, n, m, all_n, all_m in [('US2Y', 8, 3.5, 23, -7), ('US5Y', 7, -18, 22, -2),
                                      ('US10Y', 5, 1, 19, -1)]:
        all_years = turns[(turns.asset == sym) & turns['sample'].str.endswith('All turns')]
        assert len(all_years) == 40 and all_years.hike.sum() == 11
        up = all_years[all_years.december_bp > 0]
        assert len(up) == all_n and up['Jan session 10'].median() == all_m
        assert up.hike.sum() == n and up.loc[up.hike, 'Jan session 10'].median() == m
    my = read(5, 'events')
    for label, flips, total, base in [('USDMYR vs peers', 12, 2030, 4840), ('USDMYR', 7, 1995, 4839)]:
        part = my[my['sample'] == label].dropna(subset=['+20'])
        assert len(part) == 17 and (part['+1'] * part['+20'] < 0).sum() == flips
        tab = read(5, 'reversals').set_index(['sample', 'horizon'])
        assert tuple(tab.loc[(label, 20), ['flips', 'n', 'base_flips', 'base_n']]) == (flips, 17, total, base)
    india = read(6, 'events')
    rebuilt = india[india.rises.notna()]
    assert len(rebuilt) == 23 and rebuilt.rises.ge(4).all()
    assert (pd.to_datetime(rebuilt.week) - pd.to_datetime(rebuilt.first_friday)).dt.days.eq(42).all()
    assert rebuilt['+20 %'].median().round(2) == .58 and rebuilt['+60 %'].median().round(2) == .42
    assert set(india.event).isdisjoint(read(6, 'deficits').query('repeat').event)
    disputes = read(7, 'events').query("asset == 'USD crosses'")
    assert len(disputes) == 11 and (disputes['+5'] > 0).sum() == 8 and (disputes['+20'] > 0).sum() == 4
    ballots = read(8, 'votes')
    france = ballots[ballots.country == 'FR']
    assert len(france) == 4 and len(ballots) == 6
    assert france['OAT−Bund 10y_120d'].median() == 21.8 and france['OAT−Bund 10y_60d'].median() == 19
    assert len(ballots.lag_days.dropna()) == 3 and ballots.lag_days.dropna().gt(0).all()
    idr = read(9, 'events').query("asset == 'USDIDR'")
    for key, median in [('announcement', .46), ('start', -.61)]:
        sample = idr[idr['sample'].str.endswith(key)]
        assert len(sample) == 10 and sample['+20'].median().round(2) == median
    remarks = read(10, 'events').query("asset == 'Home FX'")
    for label, selected in [('All', remarks), ('Hiking', remarks[remarks.hiking]), ('Other', remarks[~remarks.hiking])]:
        summary = read(10, 'summary')
        s = summary.loc[summary['sample'] == label].set_index('outcome')
        for column in s.index:
            assert selected[column].count() == s.at[column, 'n']
            same(selected[column].median(), s.at[column, 'median'])


if __name__ == '__main__':
    verify_prices()
    headlines()
