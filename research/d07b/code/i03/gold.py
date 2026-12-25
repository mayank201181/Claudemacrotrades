"""D07b item 3. Freeze the seasonal calendar and recompute the six registered series.

Run from research/d07b/ with the common D07 panels already rebuilt.
"""
from io import BytesIO

import numpy as np
import pandas as pd

from inputs_d07 import d07
from common import price, states
from i03.exact_gold import matched_counts
from i03.market_gold import OUT, checked_inputs, contracts, london_pm, proxy_yield, round_trip
from t11 import DAY, april, marks, prior, reference, returns


def save(x, name):
    x.to_csv(OUT / (name + '.csv'), index=False, float_format='%.12g')


def delivery_marks(chain, entry, middle, exit_):
    """Vectorized D07 April rule for random windows. Each row uses one contract and one label."""
    # Map Dec to following April. Other month pairs keep the same 3–4 month tenor.
    month = entry.to_period('M') + 4 - (entry.month % 2)
    contract = month.year * 10000 + month.month * 100
    legs = pd.concat([pd.DataFrame({'timestamp': chain.index, 'contract': chain[k + '_CONTRACT'],
                                   'mark': chain[k]}) for k in ('CARRY', 'PRICE', 'FORWARD')])
    clean = legs.dropna().drop_duplicates().set_index(['timestamp', 'contract'], verify_integrity=True)
    levels = np.full((len(entry), 3), np.nan)
    for hour in (23, 21):
        def lookup(t):
            stamps = t + pd.Timedelta(hours=hour)
            pairs = pd.MultiIndex.from_arrays([stamps, contract])
            return clean.mark.reindex(pairs).to_numpy()

        trial = np.column_stack([lookup(d) for d in (entry, middle, exit_)])
        good = np.isnan(levels[:, 0]) & np.isfinite(trial).all(axis=1) & (trial > 0).all(axis=1)
        levels[good] = trial[good]
    return levels


def season(px, history, rates, chain, era, first, last, trip):
    """One annual calendar independent of signal and of the availability of a second price."""
    rows = []
    for year in range(first, last + 1):
        entry, dec, exit_ = marks(px, year, 12)
        info = history.loc[entry]
        y = prior(rates, entry - DAY)
        positions = px.loc[entry:exit_]
        sessions = len(positions) - 1
        assert y['real_date'] < entry and 1 <= (entry - y['real_date']).days <= 6
        path = 100 * (positions / positions.iloc[0] - 1)
        cost = 100 * trip * (2 if era == 'main' else 1) / px.at[entry]
        row = dict(
            date=entry, entry=entry, exit=exit_, era=era, stratum=f'{sessions}d',
            gross=returns(px.loc[[entry, dec, exit_]].to_numpy())[1], cost=cost,
            w=info.w, ma50=info.ma50, ma200=info.ma200, m=info.m, z21=info.zm,
            rate_date=y['real_date'], base_date=y['real63_date'], bp63=y['real63_bp'],
            bp21=y['real21_bp'], sessions=sessions, year_end=dec,
            low_pct=path.min(), low_date=path.idxmin(), high_pct=path.max(),
            high_date=path.idxmax(), fixed_hour=np.nan, fixed_gross=np.nan, fixed_cost=np.nan,
        )
        try:
            quotes, hour, delivery = april(chain, year, (entry, dec, exit_))
        except ValueError as exc:
            if not str(exc).startswith('No complete April triplet'):
                raise
        else:
            assert delivery == (year + 1) * 10000 + 400
            row.update(fixed_hour=hour, fixed_gross=returns(quotes)[1],
                       fixed_cost=100 * trip / quotes[0])
        rows.append(row)
    annual = pd.DataFrame(rows)
    assert annual.loc[annual.bp63 > 0, 'z21'].notna().all()
    # Compare the null pricing implementation to t11.april on every real window.
    quotes = delivery_marks(chain, *(pd.DatetimeIndex(annual[x]) for x in ('entry', 'year_end', 'exit')))
    np.testing.assert_allclose(100 * (quotes[:, 2] / quotes[:, 0] - 1), annual.fixed_gross)
    np.testing.assert_allclose(100 * trip / quotes[:, 0], annual.fixed_cost)
    return annual


def controls(px, annual, chain, trip):
    """Each null candidate has an actual event's hold length, measured on the same market calendar."""
    era, = annual.era.unique()
    cal = px.index
    mask = ((cal.year >= annual.date.dt.year.min()) & (cal.year <= annual.date.dt.year.max()) &
            ~cal.isin(annual.date))
    frames = []
    for n in sorted(annual.sessions.unique()):
        at, = np.where(mask[:-n])
        entry, exit_ = cal[at], cal[at + n]
        middle = cal[cal.searchsorted(entry + pd.offsets.MonthBegin(1)) - 1]
        assert (entry <= middle).all() and (middle <= exit_).all()
        ledger = pd.DataFrame({
            'era': era, 'date': entry, 'entry': entry, 'exit': exit_, 'stratum': f'{n}d',
            'gross': 100 * (px.to_numpy()[at + n] / px.to_numpy()[at] - 1),
            'cost': 100 * trip * (2 if era == 'main' else 1) / px.to_numpy()[at],
        })
        fixed = delivery_marks(chain, entry, middle, exit_)
        ledger['fixed_gross'] = 100 * (fixed[:, 2] / fixed[:, 0] - 1)
        ledger['fixed_cost'] = 100 * trip / fixed[:, 0]
        frames.append(ledger)
    result = pd.concat(frames, ignore_index=True)
    assert not result.date.isin(annual.date).any()
    assert not result.duplicated(['date', 'stratum']).any()
    return result


def proxy_audit(annual, truth, proxy):
    """Audit classification only. No parameters estimated or returns reassigned."""
    rows = []
    for dt in annual.date[annual.date.dt.year.between(1999, 2022)]:
        a, b = prior(truth, dt - DAY), prior(proxy, dt - DAY)
        true, alt = a['real63_bp'], b['real63_bp']
        rows.append(dict(entry=dt, tips_start=a['real63_date'], tips_end=a['real_date'],
                         tips_bp63=true, proxy_start=b['real63_date'], proxy_end=b['real_date'],
                         proxy_bp63=alt, sign_match=int(np.sign(true) == np.sign(alt)),
                         up_match=int((true > 0) == (alt > 0))))
    return pd.DataFrame(rows)


def current(history, gold, real):
    """Friday's completed close and the last available controls applicable to Monday."""
    q = reference(history, gold, real)
    cols = ['pre', 'level', 'w', 'm', 'zm', 'mean50', 'mean200', 'next_z21_cross',
            'next_z21_gain', 'next50_cross', 'next200_cross', 'rv20_pct', 'rv', 'same_real_date',
            'same_real_pct', 'same_real63_date', 'same_real63_base', 'same_real63_bp',
            'same_real21_date', 'same_real21_base', 'same_real21_bp', 'late_report',
            'late_released', 'late_net', 'late_pctile', 'late_rank_n', 'late_change',
            'dec_low_level', 'dec_low_date', 'dec_high_real', 'dec_high_real_date']
    # Confirm the same D07 target was reconstructed. Never use Monday intraday data.
    original = pd.read_csv(BytesIO(d07('t11_targets.csv'))).iloc[0]
    snapshot = {}
    for k in cols:
        if isinstance(q[k], pd.Timestamp):
            assert q[k] == pd.Timestamp(original[k])
        else:
            np.testing.assert_allclose(float(q[k]), float(original[k]), rtol=1e-7, atol=1e-8)
        snapshot[k] = q[k]
    return pd.DataFrame([snapshot])


def replicate(annual):
    """Match dates, states and outcomes to D07 after recomputing from daily inputs."""
    scan = pd.read_csv(BytesIO(d07('t11_events.csv')))
    main = annual.query("era == 'main'").reset_index(drop=True)
    for k, ref in [('date', 'pre'), ('exit', 'jan_end'), ('year_end', 'dec_end'),
                   ('rate_date', 'real_date'), ('base_date', 'real63_date'), ('low_date', 'full_low_date')]:
        assert main[k].equals(pd.to_datetime(scan[ref])), k
    for k, ref in [('gross', 'ThroughJan'), ('fixed_gross', 'april_ThroughJan'),
                   ('fixed_hour', 'april_file_hour'), ('z21', 'zm'), ('m', 'm'), ('w', 'w'),
                   ('ma50', 'ma50'), ('ma200', 'ma200'), ('bp63', 'real63_bp'),
                   ('sessions', 'full_sessions'), ('low_pct', 'full_low'), ('high_pct', 'full_high')]:
        np.testing.assert_allclose(main[k], scan[ref], rtol=1e-7, atol=1e-7, err_msg=k)


def data():
    checked_inputs()
    chain, trip = contracts(), round_trip()
    london, gold = london_pm(), price('Gold')
    proxy, real = proxy_yield(), price('US10R')
    gc_state = states('Gold', local=True)
    gc_state['rv20_pct'] = np.log(gold).diff().rolling(20).std() * np.sqrt(252) * 100
    pm_state = states('Gold', px=london, local=True)
    pre = season(london, pm_state, proxy, chain, 'pre', 1975, 1999, trip)
    main = season(gold, gc_state, real, chain, 'main', 2000, 2025, trip)
    annual = pd.concat([pre, main], ignore_index=True)
    replicate(annual)
    audit = proxy_audit(annual, real, proxy)
    spot = current(gc_state, gold, real)
    pools = pd.concat([controls(london, pre, chain, trip), controls(gold, main, chain, trip)],
                      ignore_index=True)
    return annual, pools, audit, spot


def series(frame, fixed=False):
    if not fixed:
        return frame.drop(columns=['fixed_gross', 'fixed_cost', 'fixed_hour'], errors='ignore')
    rows = frame.dropna(subset=['fixed_gross', 'fixed_cost'])
    return rows.drop(columns=['gross', 'cost', 'low_pct', 'low_date', 'high_pct', 'high_date'],
                     errors='ignore').rename(columns={'fixed_gross': 'gross', 'fixed_cost': 'cost'})


def run():
    from inference import evaluate, publish
    annual, pools, audit, spot = data()
    save(audit, 'proxy_audit')
    save(spot, 'current')
    coverage = pools.groupby(['era', 'stratum']).agg(
        anchors=('date', 'size'), fixed_available=('fixed_gross', 'count'),
        first=('date', 'min'), last=('date', 'max')).reset_index()
    save(coverage, 'control_coverage')
    save(annual[['entry', 'year_end', 'exit', 'era', 'sessions', 'bp63', 'fixed_hour']], 'calendar')
    up = annual.bp63 > 0
    tests = [
        ('gold_up63', up, False, 'Gold through January, 63-mark rise in US 10y real yield'),
        ('gold_up63_z_high', up & (annual.z21 > 1), False, 'Rising yield and 21-mark gold z > +1'),
        ('gold_up63_z_other', up & (annual.z21 <= 1), False, 'Rising yield and 21-mark gold z ≤ +1'),
        ('gold_calendar', annual.bp63.notna(), False, 'All pre-22 December gold windows'),
        ('gold_not_up63', annual.bp63 <= 0, False, 'Flat or falling US 10y real yield'),
        ('gold_up63_april', up, True, 'Rising yield, same April contract throughout'),
    ]
    results = []
    for key, keep, fixed, description in tests:
        event, pool = series(annual[keep], fixed), series(pools, fixed)
        results.append(evaluate(key, event, pool, direction=1, unit='%', lag_days=60,
                                description=description))
    exact, hist = matched_counts(annual, results[0])
    save(exact, 'matched_exact')
    save(hist, 'matched_histogram')
    return publish('i03', results)


if __name__ == '__main__':
    from i03.chart import plot
    run()
    plot()
