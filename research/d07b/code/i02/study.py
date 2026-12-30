"""D07b item 2. Run from research/d07b with the D07 panels and code on PYTHONPATH."""
from io import BytesIO
from itertools import product
import numpy as np
import pandas as pd

from inputs_d07 import d07, verify
from common import price, states
import t06
from i02.quotes import CUT, OUT, observations, costs

TAPES = {
    'dxy_daily': 'Short daily DXY',
    'dxy_ny17': 'Short DXY NY17, hourly index',
    'basket_ny17': 'Short DXY NY17, six-FX replica',
    'eurusd_ny17': 'Long EURUSD NY17, DXY dates',
    'eurusd_native': 'Long EURUSD NY17, FX exit calendar',
}
PRIMARY = 'dxy_daily_10'
OUTCOME = ['date', 'entry', 'exit', 'gross', 'cost']
STATES = ['pre', 'w', 'ma50', 'ma200']


def export(frame, name):
    frame.to_csv(OUT / f'{name}.csv', index=False, float_format='%.12g', date_format='%Y-%m-%d')


def signal(d, e):
    """Replay the pinned implementation. D07 CSVs are tests, never model inputs."""
    y, stamps, _ = t06.marks(d)
    candidates = t06.returns(d, e, t06.candidates(d))
    fit, start = t06.regress(d, y, candidates)
    assert start == pd.Timestamp('2004-03-02')
    watch = candidates.join(fit, how='inner')
    highs = watch[watch.high52]
    selected = t06.episodes(highs[(highs.gain_pct > 0) & (highs.share_pct < 25)])
    scan = pd.read_csv(BytesIO(d07('t06_highs.csv')), parse_dates=['event'], index_col='event')
    assert highs.index.equals(scan.index[scan.high52])
    assert selected.index.equals(scan.index[scan.qualified])
    for k in ['gain_pct', 'change_bp', 'fit_n', 'beta_pp_per_bp', 'share_pct', 'to2',
              'from2_to10', 'from2_to20']:
        np.testing.assert_allclose(highs[k], scan.loc[highs.index, k], atol=1e-8, rtol=0)
    assert selected.run_start.equals(pd.to_datetime(scan.loc[selected.index, 'run_start']))
    assert selected.hit.equals(scan.loc[selected.index, 'hit'].astype(int))

    # Every candidate placebo is eligible for the same +2 confirmation.
    valid_leg = y.notna().all(axis=1)
    valid = valid_leg & valid_leg.shift(21, fill_value=False)
    assert valid.reindex(selected.index).all()
    dates = d.index[(d.index >= start) & valid & d.shift(-2).lt(d)]
    z = pd.DataFrame({'date': dates, 'entry': d.index.to_series().shift(-2).reindex(dates),
                      'dxy_t': d.loc[dates], 'dxy_2': d.shift(-2).loc[dates],
                      'signal': dates.isin(selected.index)}, index=dates)
    z = z.join(selected[['run_start', 'hit', 'share_pct']].rename(columns={'hit': 'run_hit'}))
    assert z.index[z.signal].equals(selected.index[selected.to2.lt(0)])
    assert z.dxy_2.lt(z.dxy_t).all()
    return z, selected, watch, stamps


def previous(asset, dates):
    """Use the asset's own most recent observation strictly before T."""
    state = states(asset, local=(asset == 'DXY'))[STATES]
    out = state.reindex(dates - pd.Timedelta(days=1), method='ffill').set_axis(dates)
    assert out.pre.lt(dates).all()
    return out


def timing(z, d, calendar, horizon):
    """The first daily close strictly above T can be later than the signal by at least 3 marks."""
    scheduled = calendar.to_series().shift(-horizon).reindex(z.index)
    # A non-DXY scheduled FX day may have no DXY print. Never look beyond that date.
    i = d.index.searchsorted(z.entry, side='right')
    j = d.index.searchsorted(scheduled, side='right')
    values = d.to_numpy()
    breaches = []
    for left, right, high, end in zip(i, j, z.dxy_t, scheduled):
        hits = np.flatnonzero(values[left:right] > high) if pd.notna(end) else []
        breaches.append(d.index[left + hits[0]] if len(hits) else pd.NaT)
    times = pd.DataFrame({'scheduled': scheduled, 'breach': pd.to_datetime(breaches)}, index=z.index)
    times['overshoot_bp'] = (times.breach.map(d) / z.dxy_t - 1) * 1e4
    b = times.breach.notna()
    assert times.loc[b, 'overshoot_bp'].gt(0).all()
    assert times.loc[b, 'breach'].gt(z.loc[b, 'entry']).all()
    assert times.loc[b, 'breach'].le(times.loc[b, 'scheduled']).all()
    return times


def windows(z, state, times, px, spread, stopped):
    """Price both events and controls. Filter on the scheduled window before stop fills."""
    x = z.join(state).join(times)
    x['exit'] = x.breach.fillna(x.scheduled) if stopped else x.scheduled
    x['entry_px'] = x.entry.map(px)
    x['exit_px'] = x.exit.map(px)
    x['cost'] = spread
    x['gross'] = (x.exit_px / x.entry_px - 1) * 100
    x['status'] = np.select(
        [x.scheduled.isna(), x.entry_px.isna(), x.scheduled.map(px).isna(), x.exit_px.isna()],
        ['no scheduled date', 'no entry price', 'no scheduled price', 'no stop price'],
        default='complete')
    complete = x.status.eq('complete')
    e = x[complete & x.signal].drop(columns=['signal', 'status']).reset_index(drop=True)
    c = x.loc[complete & ~x.signal, OUTCOME].reset_index(drop=True)
    assert not e.date.isin(c.date).any()
    for part in [e, c]:
        assert part.exit.gt(part.entry).all()
        assert part.exit.le(CUT).all() and part.gross.notna().all()
    lost = x.loc[~complete & x.signal, ['date', 'entry', 'scheduled', 'exit', 'status']]
    return e, c, lost.reset_index(drop=True)


def risk(events, side, variant):
    """Descriptive diagnostics on exactly the rows submitted to inference."""
    n = len(events)
    split = n - (3 * n + 9) // 10
    for sample, e in [('is', events.iloc[:split]), ('holdout', events.iloc[split:]), ('main', events)]:
        net = side * e.gross - e.cost
        gain, loss = net[net > 0].mean(), -net[net < 0].mean()
        hit = e.breach.notna()
        yield dict(variant=variant, sample=sample, n=len(e), runs=e.run_start.nunique(),
                   first=e.date.min(), last=e.date.max(), gross_signed_mean=(side * e.gross).mean(),
                   net_mean=net.mean(), net_median=net.median(), net_hits=(net > 0).sum(),
                   avg_win=gain, avg_loss_size=loss, reward_risk=gain / loss,
                   gross_breakeven_cost_bp=100 * (side * e.gross).mean(),
                   breakeven_hit_pct=100 * loss / (loss + gain),
                   breaches=hit.sum(), breach_pct=100 * hit.mean(),
                   last_day_breaches=e.breach.eq(e.scheduled).sum(), net_if_breached=net[hit].mean(),
                   median_breach_bp=e.overshoot_bp.median() if hit.any() else np.nan,
                   worst_breach_bp=e.overshoot_bp.max(),
                   worst_net=net.min(), best_net=net.max())


def current(d, e, dx17, basket, selected, watch, stamps):
    frame = watch.loc[t06.MON:, ['event', 'high52', 'month_start', 'gain_pct', 'change_bp',
                                 'beta_pp_per_bp', 'fit_n', 'rate_pp', 'share_pct']].copy()
    frame['qualifies_t'] = frame.index.isin(selected.index)
    frame['dxy_daily'], frame['dxy_ny17'], frame['basket_ny17'] = d, dx17, basket
    frame['eurusd_ny17'] = e
    price_state = states('DXY')[['w', 'mean50', 'mean200']]
    frame = frame.join(price_state.add_prefix('dxy_through_close_'))
    frame['confirmed_t_minus_2'] = d.shift(2).gt(d) & d.index.to_series().shift(2).isin(selected.index)
    assert frame.index[frame.confirmed_t_minus_2].equals(pd.DatetimeIndex([CUT]))
    for asset, tag in [('DXY', 'dx'), ('EURUSD', 'eur')]:
        pos = states(asset, local=False)[['report', 'released', 'net', 'pctile']]
        frame = frame.join(pos.add_prefix(tag + '_'))
    frame = frame.join(stamps.add_suffix('_valuation'))
    for asset in stamps:
        frame[asset + '_stale_days'] = (frame.index - frame[asset + '_valuation']).dt.days
    frame = frame.rename(columns={'event': 'date'})
    export(frame, 'current')


def datasets():
    verify()
    d, e = price('DXY'), price('EURUSD')
    z, selected, watch, stamps = signal(d, e)
    dx17, basket = observations()
    allowance = costs()
    current(d, e, dx17, basket, selected, watch, stamps)
    quotes = dict(dxy_daily=d, dxy_ny17=dx17, basket_ny17=basket, eurusd_ny17=e, eurusd_native=e)
    state = {a: previous(a, z.index) for a in ['DXY', 'EURUSD']}
    times = {(native, h): timing(z, d, e.index if native else d.index, h)
             for native, h in product([False, True], [10, 20])}
    rows, exclusions, coverage = [], [], []
    for tape, h, stopped in product(TAPES, (10, 20), (False, True)):
        v = f'{tape}_{h}' + ('_stop' if stopped else '')
        side = 1 if tape.startswith('eurusd') else -1
        when = times[tape == 'eurusd_native', h]
        pre = state['EURUSD' if side > 0 else 'DXY']
        events, controls, lost = windows(z, pre, when, quotes[tape], allowance[tape], stopped)
        exclusions.append(lost.assign(variant=v))
        coverage.append(dict(variant=v, n_signals=int(z.signal.sum()), n_completed=len(events),
                             n_missing=len(lost), n_controls=len(controls)))
        if tape == 'dxy_daily':
            ref = selected.loc[events.date]
            assert events.breach.notna().sum() == (ref[f'peak3_to{h}'] > ref.DXY).sum()
            if not stopped:
                np.testing.assert_allclose(events.gross, ref[f'from2_to{h}'], atol=1e-9)
        rows.extend(risk(events, side, v))
        description = f'{TAPES[tape]}, +2 to +{h}' + (' or first daily DXY close > T' if stopped else '')
        yield v, events, controls, side, description
    export(pd.DataFrame(rows), 'risk')
    export(pd.DataFrame(coverage), 'counts')
    # Collapse repeated dates for the short hourly archive without concealing which cells lost them.
    lost = pd.concat(exclusions, ignore_index=True)
    ledger = lost.groupby(['date', 'entry', 'scheduled', 'exit', 'status'], dropna=False).variant.agg(
        lambda names: ' '.join(names)).reset_index()
    export(ledger, 'exclusions')


def main():
    from inference import evaluate, publish
    results = [evaluate(v, e, c, direction=sign, unit='%', lag_days=35, description=desc)
               for v, e, c, sign, desc in datasets()]
    assert len(results) == 20
    summary = publish('i02', results)
    print(summary[summary['sample'] == 'holdout'].to_string(index=False))


if __name__ == '__main__':
    main()
