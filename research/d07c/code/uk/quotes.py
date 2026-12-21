"""Direct OANDA marks with D07b event ledger, reserve order, clock and execution budget."""
from functools import lru_cache
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from i01 import releases, spot, study
from inference import evaluate
import t12

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'uk'
WORK = Path(os.environ['D07_WORK']).resolve()
CROSS = WORK / 'primary'
NY, LDN = 'America/New_York', 'Europe/London'
ENTRIES = (5, 10, 15, 20, 25, 30, 35, 40, 45, 60, 90, 120)
EXITS = ('plus60', 'plus120', 'plus240', 'plus360', 'ldn1600',
         'ny1000', 'ny1200', 'ny1500', 'ny1600', 'ny1630', 'ny1700')
SCENARIOS = ('up', 'up1', 'up2', 'up4', 'flat', 'down')
SCREENS = ('all', 'beat', 'no_beat', 'qe', 'off_qe', 'dec', 'prior_up',
           'prior_other', 'above', 'below')
SPREAD = spot.SPREAD
PRIMARY = 'eurgbp_up'
KEYS = ['date', 'quarter', 'prior_qoq', 'final_qoq', 'revision_pp', 'surprise_pp',
        'archived_fc', 'current_account_row', 'vintage', 'clock_sgt', 'pre', 'w', 'ma50', 'ma200']


def save(table, name):
    file = OUT / name
    compression = dict(method='gzip', mtime=0) if name.endswith('.gz') else None
    table.to_csv(file, index=False, compression=compression, date_format='%Y-%m-%d',
                 float_format='%.13g', lineterminator='\n')


def time_hm(timestamp):
    return timestamp.tz_convert('UTC').strftime('%H:%M')


def exit_clock(day, entry, label):
    if label.startswith('plus'):
        return entry + pd.Timedelta(minutes=int(label[4:]))
    return pd.Timestamp(f'{day:%F} {label[-4:-2]}:{label[-2:]}',
                        tz=NY if label.startswith('ny') else LDN)


@lru_cache(maxsize=6)
def minute(month):
    frame = pd.read_parquet(CROSS / f'EURGBP-{month}.parquet')
    assert not frame.time.duplicated().any() and frame.time.is_monotonic_increasing
    assert (frame.time % 60 == 0).all()
    assert (0 < frame.low).all() and (frame.high >= frame.close).all() and (frame.low <= frame.close).all()
    return frame.set_index('time')[['high', 'low', 'close']]


def marks(day, delay=30, label='ny1700'):
    london, release, _, ny_close = spot.clocks(day)
    start = release + pd.Timedelta(minutes=delay)
    finish = exit_clock(day, start, label)
    assert release < start < finish <= ny_close
    return mark_detail(day, london, start, finish)


def mark_detail(day, london, start, finish):
    data = minute(day.strftime('%Y-%m'))
    idx = data.index
    a, b = int(start.timestamp())-60, int(finish.timestamp())-60
    opening = data.close.get(a, np.nan)
    j = idx.searchsorted(b, side='right') - 1
    last = data.close.iat[j] if j >= 0 else np.nan
    lag = (b+60-idx[j]) // 60 if j >= 0 else np.nan
    result = dict(date=day, entry=day, exit=day, era='main' if day.year >= 2008 else 'pre',
                  stratum=london, entry_utc=time_hm(start), exit_utc=time_hm(finish),
                  span_minutes=(b-a)//60, exit_bar_age=lag)
    if not np.isfinite(opening):
        return result | dict(failure='no exact entry')
    if not np.isfinite(last) or not 1 <= lag <= 5:
        return result | dict(failure='stale or absent exit')
    return result | dict(spot=opening, end_mark=last, gross=100*(last/opening-1),
                         gross_pips=1e4*(last-opening), cost=100*SPREAD/opening, failure='')


def daily_audit():
    coverage = []
    for m in pd.period_range('2002-05', '2026-12', freq='M'):
        frame = minute(str(m))
        stamps = pd.to_datetime(frame.index, unit='s', utc=True)
        coverage.append(dict(month=str(m), bars=len(frame),
                             first_utc=stamps.min().isoformat(), last_utc=stamps.max().isoformat(),
                             one_min_gaps=int((np.diff(frame.index)==60).sum())))
    save(pd.DataFrame(coverage), 'coverage.csv')


def calendar():
    """Validate original public forecasts, then recheck the newest third-party snapshot."""
    releases.OUT = OUT
    panel = releases.releases()
    releases.calendar_now()
    new = json.loads((CROSS/'myfx_new.json').read_text())
    next_gdp, = [a for a in new['events'] if a['id']=='mfb_319152']
    assert not next_gdp['actual'] and next_gdp['datetime']=='2026-12-22T07:00:00Z'
    assert t12.num(next_gdp['consensus'])==.7 and t12.num(next_gdp['previous'])==.5
    now = pd.read_csv(OUT / 'calendar.csv')
    now['mfb_recheck_utc'] = new['updated_at']
    now['mfb_recheck_qoq'] = t12.num(next_gdp['consensus'])
    # A second 21 December Trading Economics bulletin was published after the UK push.
    latest = json.loads((CROSS/'te_updated.json').read_text())
    assert latest['timezone'] == 'UTC' and latest['generatedAt'] == '2026-12-21T06:13:49+0000'
    rows = {v['Event']: v for v in latest['sheets']['Recent']
            if v['CountryCode']=='GB' and v['Date']=='2026-12-22'}
    for name, expected in [('GDP Growth Rate QoQ Final','0.7%'), ('Current Account','£-20.1B'),
                           ('Business Investment QoQ Final','0.4%'),
                           ('Public Sector Net Borrowing Ex Banks','£-10.9B')]:
        row = rows[name]
        assert row['Consensus'] == expected and row['Time'] == '07:00 AM' and not row['Actual']
    assert rows['GDP Growth Rate QoQ Final']['Previous'] == '0.5%'
    checks = pd.read_csv(ROOT/'sources/checks.csv').set_index('file')
    for feed in ['myfx','fxstreet']:
        assert checks.at[feed+'_now.json','sha256'] == checks.at[feed+'_final.json','sha256']
    now['te_recheck_utc'] = latest['generatedAt']
    now['te_recheck_commit'] = checks.at['te_updated.json','url'].split('/')[5]
    now['last_check_utc'] = checks.at['te_updated.json','fetched_utc']
    save(now, 'calendar.csv')
    daily = (t12.price('EURUSD')/t12.price('GBPUSD')).dropna()
    vol = np.log(daily).diff().rolling(20).std(ddof=1) * np.sqrt(252)
    hist, current = t12.history('EURGBP', panel)
    past = hist[['event', 'pre', 'w', 'ma50', 'ma200']].copy()
    past['rv20'] = past.pre.map(vol)
    assert past.pre.lt(past.event).all() and past.rv20.gt(0).all()
    register = panel.merge(past, on='event', validate='one_to_one').rename(columns={'event':'date'})
    register = register[['era', *KEYS, 'rv20']].copy()
    register['weekday_end'] = register.date.eq(register.date + pd.offsets.BQuarterEnd(0))
    save(register, 'calendar_history.csv')
    # D07b keeps the state on the same 17 NY two-leg mark throughout. No stale M1 in today's price.
    study.OUT = OUT
    study.snapshot({'EURGBP': current, 'GBPUSD': t12.history('GBPUSD', panel)[1]})
    state = pd.read_csv(OUT/'state.csv')
    state['rv20_pct'] = [100*vol.iloc[-1], 100*np.log(t12.price('GBPUSD')).diff().tail(20).std()*np.sqrt(252)]
    save(state, 'state.csv')
    return register


def replicate(register):
    """Original seeded reserve dates. A failure in the cross does not borrow a price from its legs."""
    queue = spot.calendar(register.date)
    tried = []
    for role, group in queue:
        for k, d in enumerate(group):
            pair = marks(d)
            tried.append(dict(role=role, reserve=k, **pair))
            if not pair['failure']:
                break
    audit = pd.DataFrame(tried)
    save(audit[['date','era','role','reserve','stratum','entry_utc','exit_utc','exit_bar_age','failure']],
         'marks.csv.gz')
    good = audit.loc[audit.failure.eq('')]
    pool = good.loc[good.role.eq('control')].copy()
    assert not pool.date.isin(register.date).any()
    assert not pool.duplicated(['date']).any()
    raw = good.loc[good.role.eq('event')].drop(columns=['failure','reserve','role'])
    trade = raw.merge(register, on=['era','date'], validate='one_to_one')
    assert len(trade) == 78 and set(register.date)-set(trade.date)=={pd.Timestamp('2010-07-12')}
    assert trade.date.is_monotonic_increasing
    trade['net'] = -trade.gross-trade.cost
    trade['net_pips'] = -trade.gross_pips-1e4*SPREAD
    syn = []
    for d in trade.date:
        proxy = spot.reaction('EURGBP',d)
        assert 'failure' not in proxy
        syn.append(dict(date=d, proxy_gross=proxy['gross'], proxy_net=-proxy['gross']-proxy['cost'],
                        lag_eur=proxy['eur_bar_lag'], lag_gbp=proxy['gbp_bar_lag']))
    trade = trade.merge(pd.DataFrame(syn), on='date', validate='one_to_one')
    trade['gross_gap_bp'] = (trade.gross-trade.proxy_gross)*100
    save(trade, 'finals.csv')
    updates = trade[trade.revision_pp.gt(0)].copy()
    ref = pd.read_csv(Path(study.__file__).resolve().parents[2]/'i01/events.csv', parse_dates=['date'])
    ref = ref[ref.variant.eq(PRIMARY)]
    assert updates.date.tolist()==ref.date.tolist()
    for col, benchmark in [('proxy_net','net'),('proxy_gross','gross'),('w','w'),('ma50','ma50'),('ma200','ma200')]:
        np.testing.assert_allclose(updates[col], ref[benchmark], atol=5e-10)
    assert (updates.net.gt(0)==updates.proxy_net.gt(0)).all()
    run = evaluate(PRIMARY, updates, pool, direction=-1, unit='%', lag_days=7,
                   description='EURGBP outright M1, short +30 to 17 NY on UK q/q upgrades')
    for label in ['events','summary','robustness','cells']:
        save(getattr(run,label), label+'.csv')
    # Keep the reusable actual/alternative outcomes under the same cutoff for an independent null audit.
    hold = run.events[run.events['sample'].eq('holdout')].copy()
    boundary = run.summary.control_boundary.iloc[0]
    controls = pool[pool.date.ge(boundary)].copy()
    controls['net'] = -controls.gross-controls.cost
    sets = pd.concat([hold.assign(actual=True),controls.assign(actual=False)], ignore_index=True)
    save(sets[['date','stratum','actual','net']], 'held_pool.csv.gz')
    print(run.summary[['sample','n','hits','mean','median','t','matched_p','shuffle_p']].to_string(index=False))
    return run.events, trade


def sweep_prices(register):
    """All event timings, including exclusions, prior to any outcome filters."""
    rows = []
    for d in register.loc[register.era.eq('main'),'date']:
        clock, release, _, close = spot.clocks(d)
        for delay in ENTRIES:
            entry = release + pd.Timedelta(minutes=delay)
            for label in EXITS:
                end = exit_clock(d, entry, label)
                assert release < entry < end <= close
                record = mark_detail(d,clock,entry,end)
                rows.append(dict(delay=delay, cut=label, **record))
    raw = pd.DataFrame(rows).drop(columns=['entry','exit','era','stratum'])
    # An exact 1.2-pip decline is a miss. Avoid binary noise around zero.
    raw['net'] = -raw.gross-raw.cost
    raw.loc[raw.net.abs() < 1e-10, 'net'] = 0.
    save(raw, 'windows.csv.gz')
    return raw


if __name__ == '__main__':
    book = calendar()
    replicate(book)
    daily_audit()
    sweep_prices(book)
