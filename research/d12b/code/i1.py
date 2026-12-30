"""D12b · Frozen Brent/Nifty comparison and the requested diagnostics.

The event is dated by the equity outcome month, e.g. January 2002 uses
November/December 2001 Brent. All quantities use the unrounded data.
"""
from decimal import Decimal, ROUND_FLOOR
from functools import lru_cache

import numpy as np
import pandas as pd

from shared import TABLES
from i1_inputs import PEERS, full_curve, nifty, oil, peer_data, read, scan, yahoo

JAN = range(2002, 2027)
HORIZONS = (1, 3, 5, 8, 10)
CUTOFFS = (3, 4, 5, 6, 8, 10)


def write(frame, stem):
    frame.to_csv(TABLES / f'i1_{stem}.csv', index=False, date_format='%Y-%m-%d',
                 float_format='%.8f')
    return frame


def change(x, y):
    return (y / x - 1) * 100


def qualify(start, finish, threshold):
    # The oil data are quoted to cents. Avoid classifying exactly -5.00%
    # differently because of a binary floating-point ulp.
    return (finish * 100).round() * 100 <= (start * 100).round() * (100 - threshold)


@lru_cache(None)
def strips():
    return oil()


def oil_month(target, second=False):
    """Pick a source by coverage alone, before observing either return."""
    m = target - 1
    if second:
        key = 'CO2'
    elif m < pd.Period('2005-02', 'M'):
        key = 'early'
    elif m <= pd.Period('2026-08', 'M'):
        key = 'CO1'
    else:
        key = 'BZ'
    s = strips()[key]
    out = {'nearby': key}
    for label, period in [('oil_start', m - 1), ('oil_end', m)]:
        part = s.loc[period.start_time:period.end_time]
        if len(part) < 10 or pd.isna(part.iloc[-1]):
            return {}
        out[label], out[label + '_usd'] = part.index[-1], part.iloc[-1]
        assert 0 <= (period.end_time - part.index[-1]).days <= 5
    out['oil_pct'] = change(out['oil_start_usd'], out['oil_end_usd'])
    return out


def event(asset, series, period, dates=None):
    """One oil month, one local month-end base, first five new sessions."""
    pre = series.loc[(period - 1).start_time:(period - 1).end_time]
    start = pre.index[-1]
    rows = series.loc[period.start_time:period.end_time]
    if dates is None:
        dates = rows.index[:5]
    assert len(dates) == 5 and (dates.month == period.month).all()
    path = rows.reindex(dates)
    assert path.notna().all() and pd.notna(pre.iloc[-1]), (asset, period)
    r = dict(asset=asset, year=period.year, month=period.month, **oil_month(period),
             equity_base=start, base_px=pre.iloc[-1])
    for h, (d, px) in enumerate(path.items(), 1):
        r[f's{h}'] = d
        r[f's{h}_px'] = px
    r['return_pct'] = change(pre.iloc[-1], path.iloc[-1])
    r['down'] = int(path.iloc[-1] < pre.iloc[-1])
    return r


def panel(records):
    out = pd.DataFrame(records)
    out['signal'] = qualify(out.oil_start_usd, out.oil_end_usd, 5)
    assert out[['oil_start_usd', 'oil_end_usd', 'base_px', 's5_px']].notna().all().all()
    # In either year-crossing comparison, the base is the last actual December
    # close. Make the two legs explicit. No placeholder 31 December bar.
    for prefix, start, end, move in [('equity', 'equity_base', 's5', 'return_pct'),
                                     ('oil', 'oil_start', 'oil_end', 'oil_pct')]:
        spans = out[start].dt.year != out[end].dt.year
        assert out.loc[spans, start].dt.month.eq(12).all()
        out[prefix + '_pivot'] = out[start].where(spans)
        out[prefix + '_to_turn_pct'] = np.where(spans, 0., np.nan)
        out[prefix + '_from_turn_pct'] = out[move].where(spans)
    return out


def fresh(nse):
    """Other months, historical Sensex and five other importers. No pooling of correlated legs."""
    india = panel([event('Nifty', nse.Close, m) for m in pd.period_range('2002-01', '2026-12', freq='M')])
    sensex = read('sensex.csv').Close
    prior = panel([event('Sensex', sensex, pd.Period(f'{y}-01', 'M')) for y in range(1989, 2002)])
    others, audit = [], []
    for name in PEERS:
        px, check, sessions = peer_data(name)
        primary = px
        px = primary.combine_first(check)
        for y in JAN:
            last = sessions[(sessions.year == y - 1) & (sessions.month == 12)][-1]
            dates = sessions[(sessions.year == y) & (sessions.month == 1)][:5]
            # XBKK omits two Bangkok sessions. Each has two cash-index prints.
            if name == 'SET' and y in (2023, 2024):
                d = pd.Timestamp({2023: '2023-01-03', 2024: '2024-01-02'}[y])
                assert px.loc[d] == check.loc[d]
                dates = dates.union([d])[:5]
            expect = pd.DatetimeIndex([last, *dates])
            assert px.loc[last:dates[-1]].dropna().index.equals(expect), (name, y)
            # A closed 31 December can be an explicit blank vendor row. Slice to
            # the independently verified six cash dates *after* checking every one.
            row = event(name, px.loc[expect], pd.Period(f'{y}-01', 'M'), dates)
            assert row['equity_base'] == last
            others.append(row)
            for d in expect:
                audit.append(dict(asset=name, january=y, date=d, close=px[d],
                                  crosscheck=check.get(d, np.nan),
                                  source='second tape' if pd.isna(primary.get(d, np.nan)) else 'primary'))
    write(pd.DataFrame(audit), 'peer_sessions')
    peers = panel(others)
    assert peers.groupby('year').size().eq(5).all()
    pooled = peers.groupby('year', as_index=False).agg(
        signal=('signal', 'first'), declines=('down', 'sum'), n=('down', 'size'),
        down=('down', 'mean'), mean_return_pct=('return_pct', 'mean'))
    assert peers.groupby('year').signal.nunique().eq(1).all()
    write(pooled, 'importers_by_year')
    write(pd.concat([prior, india, peers], ignore_index=True), 'events')
    summary = []
    for label, data in [('Sensex before 2002', prior),
                        ('Nifty excluding January', india[india.month != 1]),
                        *[(f'Nifty {m:02}', india[india.month == m]) for m in range(2, 13)],
                        *[(name, peers[peers.asset == name]) for name in PEERS],
                        ('Five importers, year-weighted', pooled)]:
        sub = data[data.signal]
        summary.append(dict(sample=label, n_signal=len(sub), declines_signal=sub.down.sum(),
                            rate_signal=100 * sub.down.mean(), n_all=len(data), declines_all=data.down.sum(),
                            rate_all=100 * data.down.mean(), excess_pp=100 * (sub.down.mean() - data.down.mean())))
    write(pd.DataFrame(summary), 'fresh')
    return india[india.month == 1].copy().set_index('year')


def january(nse, jan):
    """Exact D12 reconciliation, benchmark and state variables. No incomplete January 2027."""
    prev = scan()
    assert jan.index.equals(prev.index)
    for k, old in [('base_px', 'Nifty_pre'), ('s5_px', 'Nifty_S5'), ('return_pct', 'Nifty_S5_pct'),
                   ('oil_start_usd', 'brent_start_px'), ('oil_end_usd', 'brent_end_px')]:
        np.testing.assert_allclose(jan[k], prev[old], atol=1e-7, rtol=0)
    for k, old in [('equity_base', 'Nifty_date'), ('s5', 'S5'), ('oil_start', 'brent_start'),
                   ('oil_end', 'brent_end')]:
        assert jan[k].equals(pd.to_datetime(prev[old])), k
    market = yahoo('^GSPC').dropna()
    full = full_curve()
    verified = []
    for y, row in jan.iterrows():
        d = row.equity_base
        prices = nse.Close.loc[:d]
        jan.loc[y, 'ma200'] = prices.iloc[-200:].mean()
        jan.loc[y, 'pre21_start'] = prices.index[-22]
        jan.loc[y, 'pre21_pct'] = change(prices.iloc[-22], prices.iloc[-1])
        for h in HORIZONS:
            next_px = nse.Close.loc[d:].iloc[h]
            jan.loc[y, f's{h}_ret_pct'] = change(row.base_px, next_px)
            jan.loc[y, f's{h}'] = nse.Close.loc[d:].index[h]
            jan.loc[y, f's{h}_px'] = next_px
        # S&P 500 over the five NSE sessions, as-of on the same local dates.
        # A US close later than the Indian close is identifiable ex post only.
        sp0 = market.loc[:d].index[-1]
        pivot = market.loc[str(y - 1)].index[-1]
        sp5 = market.loc[:row.s5].index[-1]
        assert sp0 <= pivot < sp5
        for field, date in [('sp_start', sp0), ('sp_dec_end', pivot), ('sp_end', sp5)]:
            jan.loc[y, field] = date
            jan.loc[y, field + '_px'] = market[date]
        jan.loc[y, 'sp_pre_turn_pct'] = change(market[sp0], market[pivot])
        jan.loc[y, 'sp_post_turn_pct'] = change(market[pivot], market[sp5])
        jan.loc[y, 'sp_pct'] = change(market[sp0], market[sp5])
        jan.loc[y, 'sp_sessions'] = len(market.loc[sp0:sp5]) - 1
        # A second public archive provides both ranks from 1998. Require its
        # observed month-end quotes at D12's exact dates. Never carry a mark.
        comparison = oil_month(pd.Period(f'{y}-01', 'M'), second=True)
        for key in ['oil_start', 'oil_end']:
            t = row[key]
            monthly = full.loc[t.strftime('%Y-%m')]
            assert all(monthly[c].last_valid_index() == t for c in full.columns)
            co1, co2 = full.loc[t]
            assert co1 == row[key + '_usd'] and co2 > 0
            jan.loc[y, 'second_' + key + '_usd'] = co2
            if comparison:
                assert comparison[key] == t and comparison[key + '_usd'] == co2
            verified.append(dict(january=y, date=t, CO1=co1, CO2=co2, d12_source=row.nearby,
                                 d12_price=row[key + '_usd'], d12_curve_CO2=comparison.get(key + '_usd')))
        jan.loc[y, 'second_oil_pct'] = change(jan.loc[y, 'second_oil_start_usd'],
                                             jan.loc[y, 'second_oil_end_usd'])
    checks = pd.DataFrame(verified)
    assert len(checks) == 50 and checks.d12_curve_CO2.notna().sum() == 42
    write(checks, 'contracts')
    np.testing.assert_allclose(jan.ma200, prev.Nifty_ma200_level, atol=1e-7, rtol=0)
    np.testing.assert_allclose(jan.s10_ret_pct, prev.Nifty_S10_pct, atol=1e-7, rtol=0)
    assert jan.pre21_start.dt.year.equals(jan.equity_base.dt.year)
    jan['above'] = jan.base_px > jan.ma200
    assert jan.signal.sum() == jan.loc[jan.signal, 'down'].sum() == 7 and jan.down.sum() == 12
    write(jan.reset_index(), 'january')
    return jan


def matches(jan):
    # Equal weights in SD units, replacement permitted. Restrict comparison to
    # the same side of the arithmetic 200-session mean. Flag weak common support.
    keys = ['pre21_pct', 'sp_pct']
    sd = jan[keys].std()
    pairs = []
    for y, event_row in jan[jan.signal].iterrows():
        candidates = jan[~jan.signal & (jan.above == event_row.above)]
        delta = (candidates[keys] - jan.loc[y, keys].astype(float)) / sd
        distance = delta.pow(2).sum(axis=1).pow(.5)
        c = distance.idxmin()  # chronological order breaks a tie
        control = jan.loc[c]
        pair = dict(year=y, control=c, above=event_row.above, distance=distance[c],
                    max_gap_sd=delta.loc[c].abs().max(), within_one_sd=delta.loc[c].abs().max() <= 1)
        for k in [*keys, 'return_pct', 'down']:
            pair[k] = event_row[k]
            pair['control_' + k] = control[k]
        pair['relative_pp'] = event_row.return_pct - event_row.sp_pct
        pair['control_relative_pp'] = control.return_pct - control.sp_pct
        pair['excess_down_pp'] = 100 * (event_row.down - control.down)
        pairs.append(pair)
    return write(pd.DataFrame(pairs), 'matches')


def fragility(jan):
    rows = []
    for label, group, prefix in [('front', jan, ''), ('front CO1 only', jan[jan.nearby == 'CO1'], ''),
                                 ('second', jan.dropna(subset=['second_oil_pct']), 'second_')]:
        for cut in CUTOFFS:
            mask = qualify(group[prefix + 'oil_start_usd'], group[prefix + 'oil_end_usd'], cut)
            for h in HORIZONS:
                down = group[f's{h}_ret_pct'] < 0
                rows.append(dict(series=label, cutoff_pct=cut, sessions=h, n=mask.sum(),
                                 down=down[mask].sum(), all_n=len(group), all_down=down.sum()))
    for y in JAN:
        block = jan.drop(y)
        sub = block[block.signal]
        rows.append(dict(series='front', cutoff_pct=5, sessions=5, omitted_year=y,
                         n=len(sub), down=sub.down.sum(), all_n=len(block), all_down=block.down.sum()))
    out = pd.DataFrame(rows)
    out.omitted_year = out.omitted_year.astype('Int64')
    return write(out, 'fragility')


def paths(nse, jan):
    # Short-direction excursion, bounded by zero at the initial close. No fill assumptions.
    p = nse.Close.shift()
    tr = pd.concat([nse.High - nse.Low, (nse.High - p).abs(), (nse.Low - p).abs()], axis=1).max(axis=1)
    paths, extrema = [], []
    for y, row in jan[jan.signal & jan.down.eq(1)].iterrows():
        history = tr.loc[:row.equity_base].tail(20)
        assert len(history) == 20 and history.notna().all()
        atr = history.mean()
        bars = nse.loc[row.equity_base:row.s5].iloc[1:]
        assert len(bars) == 5 and bars.notna().all().all()
        assert (bars.Low <= bars.Close).all() and (bars.Close <= bars.High).all()
        for i, (day, bar) in enumerate(bars.iterrows(), 1):
            paths.append(dict(year=y, start=row.equity_base, start_px=row.base_px,
                              session=i, date=day, high=bar.High, low=bar.Low, close=bar.Close,
                              high_chg=bar.High - row.base_px, low_chg=bar.Low - row.base_px,
                              close_chg=bar.Close - row.base_px, atr20=atr))
        adverse = max(0, bars.High.max() - row.base_px)
        favourable = max(0, row.base_px - bars.Low.min())
        extrema.append(dict(year=y, start=row.equity_base, start_px=row.base_px, end=row.s5,
                            close_chg=row.s5_px - row.base_px, atr_from=history.index[0], atr20=atr,
                            adverse_date=bars.High.idxmax() if adverse else row.equity_base,
                            adverse_pts=adverse, adverse_atr=adverse / atr,
                            favourable_date=bars.Low.idxmin() if favourable else row.equity_base,
                            favourable_pts=favourable, favourable_atr=favourable / atr))
    write(pd.DataFrame(paths), 'path_sessions')
    return write(pd.DataFrame(extrema), 'paths')


def today():
    """Daily nearby plus named cash-settled Brent futures. Calendar by expiry, no roll adjustment."""
    strip = pd.DataFrame({name: yahoo(symbol) for name, symbol in
                          [('BZ', 'BZ=F'), ('Feb', 'BZG27.NYM'), ('Mar', 'BZH27.NYM'),
                           ('Apr', 'BZJ27.NYM')]})
    tape = strip.reindex(pd.to_datetime(['2026-11-30', '2026-12-22', '2026-12-23',
                                        '2026-12-24', '2026-12-25']))
    assert tape.iloc[:4].notna().all().all() and tape.iloc[4].isna().all()
    assert tape.iloc[1:4].BZ.equals(tape.iloc[1:4].Feb)
    # Independently reported expiry-day marks in n-socnet's dated 30 Nov posting.
    assert tape.BZ.iloc[0] == 95.66 and tape.Feb.iloc[0] == 90.44
    write(tape.rename_axis('date').reset_index(), 'named_marks')
    rows = []
    for rank, source, end, contract in [('front', 'BZ', 'Feb', 'Mar-27'), ('second', 'Feb', 'Mar', 'Apr-27')]:
        start, close = tape[source].iloc[0], tape[end].iloc[3]
        trigger = Decimal(str(start)) * Decimal('0.95')
        rows.append(dict(rank=rank, start=tape.index[0], start_series=source, start_px=start,
                         last=tape.index[3], last_series=end, last_px=close, mtd_pct=change(start, close),
                         boundary_usd=str(trigger), cent_max_usd=str(trigger.quantize(Decimal('.01'),
                                                                                     rounding=ROUND_FLOOR)),
                         dec31_contract=contract))
    return write(pd.DataFrame(rows), 'today')


def main():
    nse = nifty()
    jan = january(nse, fresh(nse))
    matches(jan)
    fragility(jan)
    paths(nse, jan)
    today()


if __name__ == '__main__':
    main()
