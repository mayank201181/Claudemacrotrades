"""D07. Dollar highs and the two-year spread.

Run python code/t06.py from research/d07 after sources.py, markets.py and
curves.py. Only the DX-Y.NYB hourly check is incremental to the shared inputs.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json

import numpy as np
import pandas as pd
import requests

from common import (price, states, nearest, record, publish, chart, finish, fmt,
                    table, BRICK, GREY, NAVY, TEAL)
from sources import WORK, CACHE, OUTPUT, CODE, END, NY, verify

ID = '06'
STEP = 21
G4 = ('EU2Y', 'JP2Y', 'UK2Y', 'CA2Y')
ALL = ('US2Y', *G4)
WEEK = pd.bdate_range('2026-12-14', END)
MON, TUE, WED, THU, FRI = WEEK
HOURLY = ('https://query1.finance.yahoo.com/v8/finance/chart/DX-Y.NYB'
          '?period1=1759276800&period2=1797638400&interval=1h')
HOUR_PIN = '889445d33078a5ae926a48b5684deaea777812604d117f71363daeb043f6ebf8'
OUTCOMES = ['DXY +10', 'DXY +20', 'EURUSD +10', 'EURUSD +20']


def save(frame, tag):
    frame.to_csv(CODE / f't06_{tag}.csv', index=False, float_format='%.12g', date_format='%Y-%m-%d')


def acquire():
    """Freeze the first retrieval. Compare normalized OHLC when Yahoo metadata changes."""
    verify()
    coverage = pd.concat([pd.read_csv(CODE / f'{k}_coverage.csv') for k in ('market', 'reference')])
    pins = coverage.set_index('asset').sha256.to_dict()
    pins['positions'] = (CODE / 'positions.sha256').read_text().split()[0]
    for name in ('DXY', 'EURUSD', *ALL, 'positions'):
        assert sha256((OUTPUT / f'{name}.csv').read_bytes()).hexdigest() == pins[name]
    root = WORK / 't06'
    root.mkdir(exist_ok=True)
    payload, receipt = root / 'DX-hour.json', root / 'DX-hour.json.meta'
    if not payload.is_file():
        req = requests.get(HOURLY, timeout=55, allow_redirects=False,
                           headers={'User-Agent': 'D07-public-research/1.0'})
        if req.status_code != 200:
            raise RuntimeError(f'DX-Y.NYB hourly unavailable, HTTP {req.status_code}')
        payload.write_bytes(req.content)
        receipt.write_text(json.dumps(dict(file=payload.name, url=HOURLY,
                                          sha256=sha256(req.content).hexdigest(),
                                          fetched_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))))
    meta = json.loads(receipt.read_text())
    assert meta['url'] == HOURLY and meta['sha256'] == sha256(payload.read_bytes()).hexdigest()
    src = pd.read_csv(CODE / 'market_sources.csv')
    common = ['DXY.json', 'EURUSD.json', 'h10.zip', 'h15.zip', 'tsy2026.csv', 'ca2latest.csv',
              'eu2.csv', 'wt3401.csv', 'ukglc.zip', 'uknew.zip', 'jgb.csv', 'jgbcur.csv',
              'back.zip', 'financial_lf121626.htm']
    keep = src.file.isin(common) | src.file.str.startswith(('tff20', 'OANDA_EURUSD_', 'EURUSD_PS_M1_'))
    assert set(common) <= set(src.file) and keep.sum() == len(common) + 17 + 3 + 6
    frozen = CODE / 't06_sources.csv'
    rows = pd.concat([src[keep], pd.DataFrame([meta])], ignore_index=True)
    if frozen.is_file():
        old = pd.read_csv(frozen)
        assert old[['file', 'url']].equals(rows[['file', 'url']])
        assert old.iloc[:-1].equals(rows.iloc[:-1])
    else:
        rows.to_csv(frozen, index=False)
    return payload


def vendor_bars(path):
    data, = json.loads(path.read_bytes())['chart']['result']
    assert data['meta']['symbol'] == 'DX-Y.NYB' and data['meta']['exchangeTimezoneName'] == NY
    time = pd.to_datetime(data['timestamp'], unit='s', utc=True).tz_convert(NY)
    return pd.DataFrame(data['indicators']['quote'][0], index=time)


def clocks(path, d):
    """Disambiguate the daily index mark and the 17 NY indication on identical dates."""
    raw = vendor_bars(path)
    mask = (raw.index.minute == 0) & raw.index.hour.isin([13, 14, 15, 16]) & (raw.index.weekday < 5)
    q = raw[mask].loc['2025-10-01':'2026-12-18', ['open', 'high', 'low', 'close']].dropna()
    assert sha256(q.to_csv(float_format='%.9f', date_format='%Y-%m-%d %H:%M%z').encode()).hexdigest() == HOUR_PIN
    last_hour = pd.Timestamp('2026-12-18 16:00', tz=NY)
    assert q.index[-1] == last_hour and raw.loc[last_hour + pd.Timedelta(hours=1):].close.isna().all()
    np.testing.assert_allclose(q.loc[last_hour], [106.474, 106.474, 106.409, 106.441], atol=.00001, rtol=0)
    time = q.index.tz_localize(None)
    closes = q.close.groupby([time.normalize(), time.hour]).first().unstack()
    closes.columns = [f'NY{hour+1}' for hour in closes.columns]
    matched = closes.join(d, how='inner').dropna()
    gaps = matched[closes.columns].div(matched.DXY, axis=0).sub(1).abs().mul(1e4)
    assert len(matched) == 300 and gaps.median().idxmin() == 'NY15'
    # Missing 16–17 bars have daily highs below the current week's peaks.
    daily = vendor_bars(CACHE / 'DXY.json')
    daily.index = daily.index.tz_localize(None).normalize()
    no_bar = d.loc['2025-10-01':].index.difference(closes.NY17.dropna().index)
    annual = no_bar[no_bar >= WED - pd.Timedelta(weeks=52)]
    assert len(annual) == 6 and daily.loc[annual].high.max() < closes.at[MON, 'NY17']
    out = closes.reindex(WEEK).join(d)
    out['NY17_gap_bp'] = (out.NY17 / out.DXY - 1) * 1e4
    out['NY17_prior_52w_high'] = closes.NY17.rolling('364D', closed='left').max()
    out['NY17_prior_52w_n'] = closes.NY17.rolling('364D', closed='left').count().reindex(WEEK).astype(int)
    out['NY17_high'] = out.NY17 >= out.NY17_prior_52w_high
    assert out.index[out.NY17_high].equals(WEEK[[0, 2]])
    out['month_start'] = d.index.to_series().shift(STEP)
    out['NY17_start'] = closes.NY17.reindex(out.month_start).values
    out['NY17_move_pct'] = 100 * (out.NY17 / out.NY17_start - 1)
    out['daily_start'] = d.reindex(out.month_start).values
    out['daily_move_pct'] = 100 * (out.DXY / out.daily_start - 1)
    return out, gaps.median(), daily.loc[annual].high.max()


def marks(d):
    # As-of valuation dates, independent clocks. Never synthesize a missing constituent.
    values, dates = {}, {}
    for a in ALL:
        x = price(a)
        values[a] = x.reindex(d.index, method='ffill', tolerance=pd.Timedelta(days=5))
        dates[a] = x.index.to_series().reindex(d.index, method='ffill', tolerance=pd.Timedelta(days=5))
    y, stamp = pd.DataFrame(values), pd.DataFrame(dates)
    age = stamp.apply(lambda x: (x.index.to_series() - x).dt.days)
    assert age.min().min() == 0 and age.max().max() <= 5
    return y, stamp, age


def candidates(d):
    bound = d.index - pd.Timedelta(weeks=52)
    z = pd.DataFrame({'event': d.index, 'DXY': d, 'prior_52w_from': bound})
    z['prior_52w_high'] = d.rolling('364D', closed='left').max().where(bound >= d.index[0])
    z['prior_52w_closes'] = d.rolling('364D', closed='left').count()
    z['prior_252_high'] = d.shift().rolling(252).max()
    z['high52'] = d >= z.prior_52w_high
    z['high252'] = d >= z.prior_252_high
    z['strict'] = d > z.prior_52w_high
    z['seq'] = np.arange(len(d))
    return z[z.high52 | z.high252 | d.index.isin(WEEK)]


def regress(d, y, watch, *, legs=G4, years=3, lag=0, length=STEP, stride=1, prior=False):
    """OLS on observed daily endpoints in (anchor − years, anchor].

    Baseline anchor = start close of the measured month. A shared level is
    permitted. No daily increment from the measured move enters this fit.
    """
    date = d.index
    seq = np.arange(len(d))
    if length == 'month':
        start = date.searchsorted(date - pd.DateOffset(months=1), side='right') - 1
    else:
        start = seq - length
    safe = np.maximum(start, 0)
    us = y.US2Y.shift(lag).to_numpy()
    ex = y[list(legs)].mean(axis=1, skipna=False).shift(lag).to_numpy()
    spread = 100 * (us - ex)
    move = 100 * (d.to_numpy() / d.to_numpy()[safe] - 1)
    ds = spread - spread[safe]
    valid = (start >= 0) & np.isfinite(ds) & (move > -100)
    anchor = seq - 1 if prior else start
    cutoff = date[np.maximum(anchor, 0)] - pd.DateOffset(years=years)
    left = date.searchsorted(cutoff, side='right')
    full = cutoff >= date[valid][0]
    coverage = date[full & valid][0]
    fields = []
    for i in watch.seq:
        if not full[i]:
            continue
        j = start[i]
        fit = np.arange(anchor[i], left[i]-1, -stride)[::-1]
        fit = fit[valid[fit]]
        assert len(fit) and fit[-1] < i and (prior or fit[-1] <= j)
        x, r = ds[fit], move[fit]
        xc, rc = x - x.mean(), r - r.mean()
        beta = (xc @ rc) / (xc @ xc)
        intercept = r.mean() - beta * x.mean()
        r2 = (xc @ rc)**2 / ((xc @ xc) * (rc @ rc))
        rate_pp = beta * ds[i]
        entry = dict(event=date[i], month_start=date[j], dxy_start=d.iat[j], gain_pct=move[i],
                     spread_start_bp=spread[j], spread_bp=spread[i], change_bp=ds[i],
                     us_change_bp=(us[i]-us[j])*100, ex_change_bp=(ex[i]-ex[j])*100,
                     fit_after=cutoff[i], fit_through=date[anchor[i]], first_fit=date[fit[0]],
                     last_fit=date[fit[-1]], fit_n=len(fit), alpha_pp=intercept,
                     beta_pp_per_bp=beta, r2=r2, rate_pp=rate_pp,
                     share_pct=100*rate_pp/move[i] if move[i] > 0 else np.nan,
                     with_constant_pct=100*(intercept+rate_pp)/move[i] if move[i] > 0 else np.nan)
        fields.append(entry)
    data = pd.DataFrame(fields).set_index('event')
    return data, coverage


def episodes(f):
    """Join qualifying closes separated by at most 20 DXY observations, transitively."""
    g = f.copy()
    origin = g.seq.diff().fillna(21) > 20
    g['run_start'] = g.event.where(origin).ffill()
    g['hit'] = g.groupby('run_start').cumcount()+1
    return g


def returns(d, e, watch):
    z = watch.copy()
    for a, x in [('DXY', d), ('EURUSD', e)]:
        z[a] = x
        for k in (10, 20):
            z[f'{a}_end{k}'] = x.index.to_series().shift(-k)
            z[f'{a}_close{k}'] = x.shift(-k)
            z[f'{a} +{k}'] = 100*(x.shift(-k)/x-1)
            if a == 'EURUSD':
                endpoints = e.reindex(z[f'DXY_end{k}']).set_axis(z.index)
                z[f'eur_on_dx_{k}'] = 100*(endpoints/z[a]-1)
    z['day2'] = d.index.to_series().shift(-2)
    z['day2_close'] = d.shift(-2)
    z['to2'] = 100*(d.shift(-2)/d-1)
    for k in (10, 20):
        z[f'from2_to{k}'] = 100*(d.shift(-k)/d.shift(-2)-1)
        z[f'peak3_to{k}'] = d.shift(-k).rolling(k-2).max()
    return z


def annotate(base, y, stamp, age, dx, ny, eur):
    z = base.copy()
    for a in ALL:
        z[a + '_start_date'] = stamp[a].shift(STEP)
        z[a + '_start'] = y[a].shift(STEP)
        z[a + '_date'] = stamp[a]
        z[a] = y[a]
    z['max_age'] = pd.concat([age, age.shift(STEP)], axis=1).max(axis=1)
    # Signal-day TFF is used only for clock comparisons.
    for label, tape in [('dx_pre', dx.shift()), ('dx_pre17', ny.shift()),
                        ('dx_day17', ny), ('eur_pre', eur.shift()), ('eur_day17', eur)]:
        for field in ('pre', 'report', 'released', 'net', 'pctile'):
            if field == 'pre' and 'day' in label:
                continue
            z[label + ('_date' if field == 'pre' else '_'+field)] = tape[field]
    assert (z.dx_pre_date < z.event).all() and (z.eur_pre_date < z.event).all()
    assert (z.dx_pre_released.isna() | (z.dx_pre_released < z.dx_pre_date)).all()
    for a in ALL:
        assert z[a+'_date'].le(z.event).all() and z[a+'_start_date'].le(z.month_start).all()
    return z


def aggregate(z, label):
    row = dict(group=label, first=z.event.min(), last=z.event.max(), highs=len(z),
               runs=z.run_start.nunique())
    for k in (10, 20):
        h = z.dropna(subset=[f'DXY +{k}'])
        assert z[f'DXY +{k}'].notna().equals(z[f'EURUSD +{k}'].notna())
        row.update({f'n{k}': len(h), f'runs{k}': h.run_start.nunique()})
        for a in ('DXY', 'EURUSD'):
            x = h[f'{a} +{k}']
            for metric, val in [('up', (x>0).sum()), ('down', (x<0).sum()),
                                ('q25_', x.quantile(.25)), ('median', x.median()),
                                ('q75_', x.quantile(.75)), ('mean', x.mean())]:
                row[f'{a}_{metric}{k}'] = val
    return row


def variants(d, rates, watch, base, high, events, start):
    """Change one assumption at a time. Date bounds absorb the different warm-ups."""
    rows = []
    for key, options in [
        ('Main', {}), ('EA, JP, UK', dict(legs=G4[:3])), ('EA alone', dict(legs=G4[:1])),
        ('1-year fit', dict(years=1)), ('5-year fit', dict(years=5)),
        ('Every 21st return', dict(stride=STEP)), ('Fit to T−1', dict(prior=True)),
        ('Rates lag 1', dict(lag=1)), ('Rates lag 2', dict(lag=2)),
        ('20 sessions', dict(length=20)), ('Calendar month', dict(length='month'))]:
        model, eligible = regress(d, rates, watch, **options)
        # Keep the common start, except where a long warmup requires more data.
        z = watch.join(model, how='inner').loc[start:]
        z = z[z.high52 & (z.gain_pct > 0)]
        chosen = z[z.share_pct < 25]
        assert z.index.is_unique
        r = aggregate(episodes(chosen), key)
        r.update(dict(eligible_from=max(eligible, start), supported=z.share_pct.notna().sum()))
        for c, t in [('mon', MON), ('wed', WED), ('fri', FRI)]:
            q = model.loc[t]
            for field in ('month_start', 'gain_pct', 'change_bp', 'fit_through', 'first_fit',
                          'fit_n', 'beta_pp_per_bp', 'rate_pp', 'share_pct'):
                r[c + '_' + field] = q[field]
        rows.append(r)
    for key, other, rule in [
        ('Strict new high', base[base.strict], 'share_pct'),
        ('Prior 252 closes', base[base.high252], 'share_pct'),
        ('Exact rate dates', high[high.max_age.eq(0)], 'share_pct'),
        ('Positive slope', high[high.beta_pp_per_bp.gt(0)], 'share_pct'),
        ('Absolute share', high.assign(abs_share=high.share_pct.abs()), 'abs_share'),
        ('Include intercept', high, 'with_constant_pct')]:
        chosen = other[(other.gain_pct > 0) & (other[rule] < 25)]
        r = aggregate(episodes(chosen), key)
        r.update(dict(eligible_from=start, supported=other[rule].notna().sum()))
        for c, t in [('mon', MON), ('wed', WED), ('fri', FRI)]:
            q = base.loc[t]
            share = abs(q.share_pct) if rule == 'abs_share' else q[rule]
            r[c+'_share_pct'] = np.nan if key == 'Exact rate dates' and q.max_age > 0 else share
        rows.append(r)
    result = pd.DataFrame(rows)
    assert result.highs.iat[0] == len(events)
    return result


def profiles(h, g):
    no_net = g.dx_pre_net.isna()
    assert not g.dx_pre_net.eq(0).any()
    groups = {
        'All qualifying highs': g,
        'First per run': g[g.hit.eq(1)],
        'Later in run': g[g.hit.gt(1)],
        'DX net short': g[g.dx_pre_net.lt(0)],
        'DX net long': g[g.dx_pre_net.gt(0)],
        'DX unavailable': g[no_net],
        'DX rank ≤50': g[g.dx_pre_pctile.le(50)],
        'DX rank >50': g[g.dx_pre_pctile.gt(50)],
        'DX short by prior NY 17': g[g.dx_pre17_net.lt(0)],
        'DX long by prior NY 17': g[g.dx_pre17_net.gt(0)],
        'EUR rank ≤5': g[g.eur_pre_pctile.le(5)],
        'EUR rank >5': g[g.eur_pre_pctile.gt(5)],
        'DX short and EUR rank ≤5': g[g.dx_pre_net.lt(0) & g.eur_pre_pctile.le(5)],
        'DX long and EUR rank ≤5': g[g.dx_pre_net.gt(0) & g.eur_pre_pctile.le(5)],
        'Other highs, share ≥25%': episodes(h[h.share_pct.ge(25)]),
        'All 52-week highs': episodes(h),
        'Tenth hit': g[g.hit.eq(10)],
        'Tenth and later': g[g.hit.ge(10)],
        'Run from 11 Nov 2026': g[g.run_start.eq(g.run_start.iloc[-1])],
        'DX signal day net short by NY 17': g[g.dx_day17_net.lt(0)],
        'DX signal day net long by NY 17': g[g.dx_day17_net.gt(0)]
    }
    return pd.DataFrame([aggregate(f, label) for label, f in groups.items()]).set_index('group', drop=False)


def delayed(g):
    """Separate, later entry if T+2 is below T. Keep the original +10/+20 exits."""
    later = g[g.to2.lt(0)]
    records = []
    for k in (10, 20):
        for label, group in [('All', later), ('First per run', later[later.hit.eq(1)])]:
            z = group.dropna(subset=[f'from2_to{k}'])
            y = z[f'from2_to{k}']
            records.append(dict(group=label, entry=2, exit=k, n=len(z), runs=z.run_start.nunique(),
                                first=z.day2.min(), last=z.day2.max(), last_exit=z[f'DXY_end{k}'].max(),
                                mean=y.mean(), median=y.median(), q25=y.quantile(.25), q75=y.quantile(.75),
                                down=(y<0).sum(), up=(y>0).sum(), flat=(y==0).sum(),
                                closed_above_T=z[f'peak3_to{k}'].gt(z.DXY).sum()))
    return pd.DataFrame(records)


def condition(g, dx, eur):
    """Report both returns against both assets' pre-close states."""
    k = ['event', 'month_start', 'share_pct', 'run_start', 'hit', 'DXY', 'EURUSD',
         'dx_pre_net', 'dx_pre_pctile', 'dx_pre_date', 'dx_pre_released',
         'dx_pre_report', 'eur_pre_net', 'eur_pre_pctile']
    for a in ('DXY', 'EURUSD'):
        for horizon in (10, 20):
            k.extend([f'{a}_end{horizon}', f'{a}_close{horizon}'])
    extra, ranked = [], {}
    for name, state, clock in [
        ('DXY', dx, 'ICE dollar index net. US 2y and CFTC data cut off before the prior daily close date.'),
        ('EURUSD', eur, 'CME euro net. US controls run through that prior close.')]:
        frame = state.shift().reindex(g.index).join(g[k+OUTCOMES])
        assert frame.pre.lt(frame.event).all() and frame.pre.iat[-1] == TUE
        frame['context'] = 'hit ' + frame.hit.astype(str)
        window = ('4 Jul 2005–16 Dec 2026. From each qualifying DXY high date’s close to +10 and +20 '
                  'observed closes per asset, %. DXY daily proxy and EURUSD 17:00 NY. '
                  'Each state ends at its own preceding close. Reference 15 Dec 2026. ' + clock)
        target = state.loc[TUE]
        ranked[name] = record(ID, name, frame, target, OUTCOMES, window, label=name + ' prior state')
        # Prior to the current run, take at most one setup from each run.
        prior = frame[frame.run_start.lt(g.run_start.iat[-1])]
        for ref in (TUE, FRI):
            matches = nearest(prior, state.loc[ref], OUTCOMES, k=len(prior))
            keep = matches.drop_duplicates('run_start').head(7)
            assert len(keep) == 7
            extra.append(keep.assign(reference=ref, state_asset=name, rank=range(1, 8)))
    fields = ['reference', 'state_asset', 'rank', 'pre', 'event', 'run_start', 'hit', 'distance',
              'w', 'm', 'ma50', 'ma200', 'rv', 'y5', 'y21', 'report', 'net', 'pctile', *OUTCOMES]
    by_run = pd.concat(extra, ignore_index=True)[fields]
    save(by_run, 'distinct')
    unique = by_run[by_run.reference.eq(TUE) & by_run.state_asset.eq('DXY')]
    rank = ranked['DXY']
    assert rank['DXY +10'].lt(0).sum() == 7 and rank.run_start.nunique() == 6
    assert unique['DXY +10'].lt(0).sum() == 6
    return rank


def display(rows, keys):
    def pair(r, a):
        return ' / '.join(fmt(r[f'{a}_median{k}']) for k in (10, 20))

    return table(['From high · median %', 'n +10 / +20', 'DXY +10 / +20', 'EURUSD +10 / +20'],
                 [[key, f'{r.n10} / {r.n20}', pair(r, 'DXY'), pair(r, 'EURUSD')]
                  for key, r in rows.loc[keys].iterrows()])


def ratios(q, field):
    return (q.at[FRI, field] - q.at[MON, field]) / (q.at[WED, field] - q.at[FRI, field])


def plot(q, rows):
    fig, left = chart('DXY ended Friday just 0.14% below Wednesday’s 17:00 NY close',
                      'The daily index showed a 0.31% gap. Both clocks flagged 14 and 16 December. Historical returns use daily DXY.',
                      height=4.36)
    left.set_position([.083, .227, .347, .478])
    left.set_title('DXY  ·  14–18 Dec 2026', fontsize=10.4, pad=23)
    for col, color, name, shape in [('DXY', NAVY, 'Daily index', 'o'), ('NY17', BRICK, '17:00 NY', 'D')]:
        left.plot(range(5), q[col], color=color, marker=shape, markersize=5, lw=1.8,
                  label=name, markeredgecolor='white', markeredgewidth=.7)
        left.text(4.12, q.at[FRI, col], f'{q.at[FRI, col]:.3f}' if col=='NY17' else f'{q.at[FRI, col]:.2f}', weight='bold', color=color,
                  fontsize=8.6, ha='left', va='center')
    left.set_ylim(105.60, 106.75)
    left.set_xlim(-.18, 5.21)
    left.set_xticks(range(5), ['14', '15', '16', '17', '18'])
    left.tick_params(labelsize=8.8)
    left.legend(loc='lower left', bbox_to_anchor=(-.01, 1.001), ncols=2, fontsize=8.4,
                borderaxespad=0, handlelength=1.5, columnspacing=1.2)
    right = fig.add_axes([.626, .227, .34, .478])
    right.set_title('Median % change from the high', fontsize=10.4, pad=23)
    right.set_xlim(-.84, 1.09)
    right.set_xticks([-.5, 0, .5, 1], ['−0.5', '0', '+0.5', '+1'])
    right.set_ylim(-.65, 3.76)
    right.axvline(0, lw=.95, color=GREY)
    right.axhline(1.51, lw=.8, color='#dce5e9')
    right.grid(axis='x')
    labels = []
    for i, (group, short, k) in enumerate([('All qualifying highs', 'All', 10),
                                            ('All qualifying highs', 'All', 20),
                                            ('First per run', 'First', 10),
                                            ('First per run', 'First', 20)]):
        y = 3-i
        a = rows.loc[group]
        n = a[f'n{k}']
        labels.append(f'{short}  +{k}   (n={n})')
        for asset, c, shift in [('DXY', NAVY, .14), ('EURUSD', TEAL, -.14)]:
            x = a[f'{asset}_median{k}']
            right.plot([min(0, x), max(0, x)], [y+shift]*2, color=c, lw=2.3)
            right.plot(x, y+shift, marker='o', ms=5.5, color=c, label=asset if i == 0 else None)
            right.text(x + (.045 if x >= 0 else -.045), y+shift, fmt(x), va='center',
                       ha='left' if x >= 0 else 'right', fontsize=8.4, weight='bold', color=c)
    right.set_yticks([3, 2, 1, 0], labels)
    right.tick_params(labelsize=8.6)
    right.legend(loc='lower left', bbox_to_anchor=(-.01, 1.001), ncols=2, fontsize=8.4, borderaxespad=0,
                 handlelength=1.05, columnspacing=1.2)
    finish(fig, ID, '4 Jul 2005–16 Dec 2026. Qualifying 52-week closing highs have a 2y spread contribution below 25% of the 21-session gain. '
           'First = first hit after 20 clear DXY sessions. Each asset uses its next 10 or 20 closes through 18 Dec. Sources include Yahoo and OANDA.')


def audit(d, e, g, h, y, dx, q):
    """Reproduce all baseline coefficients and event dates independently."""
    raw = pd.concat({a: price(a) for a in ALL}, axis=1)
    direct = raw.reindex(raw.index.union(d.index)).sort_index()
    for a in ALL:
        date = direct.index.to_series().where(direct[a].notna()).ffill()
        direct[a] = direct[a].ffill().where((direct.index.to_series()-date).dt.days <= 5)
    np.testing.assert_allclose(direct.loc[d.index].values, y.values, equal_nan=True)
    ss = ((4 * direct.US2Y - direct[list(G4)].sum(axis=1, min_count=4))*25).reindex(d.index)
    training = pd.DataFrame({'x': ss.diff(STEP), 'y': d.pct_change(STEP, fill_method=None)*100}).dropna()
    assert len(h) == 215 and h.gain_pct.gt(0).all() and h.share_pct.notna().all()
    for r in h.itertuples():
        assert r.event - r.prior_52w_from == pd.Timedelta(weeks=52)
        assert r.prior_52w_high == d.loc[r.prior_52w_from:r.event].iloc[:-1].max()
        history = training.loc[r.fit_after:r.month_start]
        history = history[history.index > r.fit_after]
        x = np.column_stack([np.ones(len(history)), history.x])
        beta = np.linalg.lstsq(x, history.y.to_numpy(), rcond=None)[0]
        np.testing.assert_allclose(beta, [r.alpha_pp, r.beta_pp_per_bp], rtol=1e-7, atol=1e-11)
        assert len(history) == r.fit_n and training.at[r.event, 'y'] > 0
        share = beta[1] * training.at[r.event, 'x'] / training.at[r.event, 'y']
        assert (share < .25) == (r.event in g.index)
    assert g.shape[0] == 126 and g.hit.eq(1).sum() == 27 and g.at[WED, 'hit'] == 10
    assert g.dx_pre_net.notna().sum() == 91 and g.dx_pre_net.iat[-1] == -3780
    assert g.dx_day17_net.iat[-1] == 2465 and dx.loc[TUE, 'report'] == pd.Timestamp('2026-12-08')
    assert g['DXY +10'].count() == 123 and g['DXY +20'].count() == 122
    assert (g.dx_pre_date != g.eur_pre_date).sum() == 7
    for x, name in [(d, 'DXY'), (e, 'EURUSD')]:
        for k in [10, 20]:
            events = g[g[f'{name}_end{k}'].notna()]
            idx = x.index.get_indexer(events.index)
            end = x.index.get_indexer(events[f'{name}_end{k}'])
            assert (end-idx == k).all()
            np.testing.assert_allclose(100*(x.values[end]/x.values[idx]-1), events[f'{name} +{k}'])
    assert q.index.equals(WEEK)
    assert q.at[FRI,'NY17'] < q.at[WED,'NY17'] and g.at[WED,'day2'] == FRI
    assert g.index[-1] == WED and all(d.loc[MON:FRI].index==WEEK)


def checks_table(v):
    def interval(r, asset):
        return ' / '.join(fmt(r[f'{asset}_median{k}']) for k in (10, 20))

    return table(['One change', '16 Dec share', 'Hits / highs', 'n +10 / +20',
                  'DXY +10 / +20', 'EURUSD +10 / +20'],
                 [[r.group, fmt(r.wed_share_pct, 1, False)+'%', f'{r.highs} / {r.supported}',
                   f'{r.n10} / {r.n20}', interval(r, 'DXY'), interval(r, 'EURUSD')]
                  for _, r in v.iterrows()])


def evidence(q, gap, missing, h, g, v, p, late, rank):
    a = g.loc[WED]
    raw = p.loc['All qualifying highs']
    recent = p.loc['Run from 11 Nov 2026']
    cutoff = a.gain_pct*.25/a.beta_pp_per_bp
    time_table = table(
        ['Dec 2026', 'Start', 'Daily', '17 NY', 'Move % daily / 17 NY', 'Spread bp', 'Share % daily / 17 NY'],
        [[f'{t.day}'+(' • high' if r.NY17_high else ''), r.month_start.strftime('%d %b'),
          f'{r.DXY:.2f}', f'{r.NY17:.3f}', f'{fmt(r.daily_move_pct)} / {fmt(r.NY17_move_pct)}',
          fmt(r.change_bp), f'{fmt(r.share_pct, 1, False)} / {fmt(r.NY17_share_pct, 1, False)}']
         for t, r in q.iterrows()])
    pos = table(['Available by 17 NY', 'Position date', 'Published', 'DX net', 'Rank %', 'EUR net', 'Rank %'],
                [[r.name.strftime('%d %b'), r.dx_day17_report.strftime('%d %b'), r.dx_day17_released.strftime('%d %b'),
                  f'{int(r.dx_day17_net):+,}', f'{r.dx_day17_pctile:.2f}',
                  f'{int(r.eur_day17_net):+,}', f'{r.eur_day17_pctile:.2f}'] for _,r in q.loc[[TUE,WED,FRI]].iterrows()])
    subset = ['DX net short', 'DX net long', 'DX unavailable', 'DX rank ≤50', 'DX rank >50',
              'DX short by prior NY 17', 'DX long by prior NY 17', 'EUR rank ≤5', 'EUR rank >5',
              'DX short and EUR rank ≤5', 'DX long and EUR rank ≤5']
    later = table(['Lower at +2', 'DXY window', 'n / runs', 'Down', 'Median %', 'Middle 50%','Reclaimed T'],
                  [[r.group, f'+2 → +{r.exit}', f'{r.n} / {r.runs}', f'{r.down}/{r.n}', fmt(r.median),
                    f'{fmt(r.q25)} to {fmt(r.q75)}', f'{r.closed_above_T}/{r.n}'] for r in late.itertuples()])
    details = f"""# Dollar highs and two-year spreads

[All 52-week highs](t06_highs.csv) · [Week of 14 Dec](t06_clock.csv) · [Fit checks](t06_variants.csv) · [Conditional returns](t06_profiles.csv) · [Pre-event states](t06_states.md) · [Sources](t06_sources.csv)

**A short dollar position depends on where it starts.** Friday was the second close after the 16 Dec high. From the 17:00 NY indication, the 14 Dec high was 0.525 points below and the 16 Dec high just 0.151 above. The daily series put those distances at 0.37 and 0.33. A close-based exit can overshoot these index levels.

## New York clocks

Both 14 and 16 Dec qualify using the daily close or the last price in the 16:00–17:00 NY bar. Friday 18 Dec closed below Wednesday on both. Compare the same endpoints, 21 daily DXY observations apart. Hold the daily slope fixed and change only the two price marks in the denominator. Friday’s rates combine 18 Dec US, 17 Dec EA, Japan and UK **stale by 1 day**, and 16 Dec Canada **stale by 2 days**. All five 16 Nov and 16 Dec valuations are exact.

{time_table}

- The [daily and hourly Yahoo receipts](t06_sources.csv) cover DX-Y.NYB. Across 300 dates with all four hours and a daily close from 1 Oct 2025 through 18 Dec 2026, median absolute differences to bars ending at 14:00, 15:00, 16:00 and 17:00 NY were **{gap.NY14:.2f}, {gap.NY15:.2f}, {gap.NY16:.2f} and {gap.NY17:.2f}bp**. The daily series looks closest to 15:00. Its timestamp alone cannot establish a settlement rule.
- Friday's completed 16:00–17:00 bar opened at 106.474, ranged from 106.409 to 106.474 and closed at 106.441, **{q.at[FRI,'NY17_gap_bp']:.1f}bp** above the daily mark. The next bar was empty. The prior 52 weeks to 16 Dec include 244 exact 17:00 indications and six missing on daily index dates. The highest daily high on those six dates was {missing:.2f}. Missing hours stay missing. The 27 Nov gap inside this month is why the endpoint check uses the daily calendar.
- Selling the 18 Dec mark toward 14 Dec with invalidation at 16 Dec gives **{ratios(q,'NY17'):.1f}×** gross reward/risk at 17:00 NY and **{ratios(q,'DXY'):.1f}×** on the daily proxy. The distance to a fresh high at 17:00 NY was only {10000*(q.at[WED,'NY17']/q.at[FRI,'NY17']-1):.1f}bp. No intraday execution or stop sequence is inferred.

## What rates explain

Canadian 2y history starts 2 Jan 2001. The first full fit permits a screen on 2 Mar 2004. A high T equals or exceeds the maximum close from T minus 364 calendar days through T minus one day. There were **{len(h)} highs** through 18 Dec 2026, all up over 21 DXY marks. The first was 1 Jul 2005. One tied its prior peak, on 3 Nov 2005. The spread is US 2y less the equal-weight mean of EA, Japan, UK and Canada 2y rates. The [reference series](reference_coverage.csv) mix sovereign par, zero and reference yields. The euro proxy changes from German WT3401 to ECB AAA in 2005.

For each T, fit **21-mark DXY return in % = α + β × change in spread in bp** by OLS. Use all valid daily endpoints in the trailing three calendar years ending at T−21, excluding the left boundary. The fitted changes overlap one another but share no increments with T−21 to T. On each date take the latest valuation on or before the date, within five calendar days, independently for each series. Keep all five legs. Official files can appear later. This is a valuation-date comparison.

- Require **100 × β × spread change / positive DXY return < 25**. The intercept absorbs drift. A negative contribution counts as rates working against the dollar, observed at {int(g.share_pct.lt(0).sum())}/{len(g)} qualifying highs. Absolute contributions and full fitted values appear below.
- **16 Nov → 16 Dec 2026**. DXY {a.dxy_start:.2f} → {a.DXY:.2f} ({fmt(a.gain_pct, 3)}%). US {fmt(a.us_change_bp,1)}bp, EA {fmt(100*(a.EU2Y-a.EU2Y_start),1)}bp, Japan {fmt(100*(a.JP2Y-a.JP2Y_start),1)}bp, UK {fmt(100*(a.UK2Y-a.UK2Y_start),1)}bp and Canada {fmt(100*(a.CA2Y-a.CA2Y_start),1)}bp. The foreign average fell {abs(a.ex_change_bp):.2f}bp and the spread rose from {a.spread_start_bp:.2f} to {a.spread_bp:.2f}bp.
- **Fit endpoints 17 Nov 2023 through 16 Nov 2026**. n={int(a.fit_n)}, α={fmt(a.alpha_pp,3)}pp, β={fmt(a.beta_pp_per_bp,5)}pp per bp and R²={a.r2:.3f}. Rates account for {fmt(a.rate_pp,3)}pp, or {a.share_pct:.2f}% of the gain. Another {cutoff-a.change_bp:.2f}bp of widening at the same slope and dollar gain would reach the 25% cutoff. R² describes historical co-movement, a separate quantity.

## Overlap and the Friday entry

The **{len(g)} qualifying highs** from 4 Jul 2005 through 16 Dec 2026 form **{g.run_start.nunique()} runs**. A new run starts after at least 20 DXY sessions without a qualifying high. Returns start at each high date's daily DXY close or 17:00 NY EURUSD close and end at that asset's own +10 or +20 observed close through 18 Dec. The [ledger](t06_highs.csv) includes every high from 1 Jul 2005, its rates and fitted share, plus the three other dates in the latest week. Return blanks mean the horizon is incomplete.

{display(p, ['All qualifying highs', 'First per run', 'Later in run', 'Other highs, share ≥25%', 'Run from 11 Nov 2026', 'Tenth hit', 'Tenth and later'])}

- After the first high in a run the median DXY move was {fmt(p.loc['First per run','DXY_median10'])}% by +10 and {fmt(p.loc['First per run','DXY_median20'])}% by +20 (n=27). **The current run went the other way.** DXY rose in {int(recent.DXY_up10)}/{recent.n10} complete +10 windows and {int(recent.DXY_up20)}/{recent.n20} complete +20 windows. The 16 Dec signal is the tenth since 11 Nov. Its predecessors at exactly ten were 27 Oct 2008 and 28 Apr 2022. All 11 completed +20 returns from hits ten onward were negative. They come from those two runs.
- The +10 and +20 exit dates differ across instruments on 37/{raw.n10} and 72/{raw.n20} completed hits. Using DXY exit dates for EURUSD gives {fmt(g.eur_on_dx_10.median())}% (n={raw.n10}) and {fmt(g.eur_on_dx_20.median())}% (n={raw.n20}). The daily index can also precede the FX close on the same date.

**Separate delayed-entry check.** Keep highs with DXY lower two daily closes later, as on 18 Dec. Enter at +2 and retain the original +10 and +20 exits. The first-hit rows require T itself to be first in the run. Reclaimed T counts any daily close strictly above T from +3 through that exit. [Dates and counts](t06_delayed.csv)

{later}

## What was public

[The dated CFTC schedule and bulletins](t04_sources.csv) show when leveraged-fund nets became available. DX is ICE dollar index futures, EUR is CME euro futures. Each rank compares the net with the last three years, 157 observations for each row. The Wednesday report replaced Monday within the week for the latest rank.

{pos}

For both assets the primary USD split uses the last DX report available **before the date** of the preceding DXY close, guarding against the 15:30 release falling after the daily mark. The DXY state uses the same cutoff for US 2y. The prior NY 17 check admits releases on that prior date, changing {int((g.dx_pre_net*g.dx_pre17_net<0).sum())} net signs across {int(g.dx_pre_net.notna().sum())} covered highs. The EURUSD state uses the latest EUR release and US 2y mark by its preceding 17:00 NY close. The two pre-close dates differ on seven highs. All returns are median % from T to each asset's +10 and +20 close.

{display(p, subset)}

EURUSD rose in {int(p.loc['EUR rank ≤5', 'EURUSD_up10'])}/{int(p.loc['EUR rank ≤5','n10'])} +10 windows with EUR in its bottom 5%. The crowded short gave little directional guidance. The profile file separates same-day 17:00 NY releases from all pre-event splits.

**Nearest states point to a short-term fade.** DXY fell in 7/7 of the [closest setups](t06_states.md) to its 15 Dec state, median {fmt(rank["DXY +10"].median())}% from the high to +10. Those observations span six runs. Keeping only the [closest setup per older run](t06_distinct.csv) and excluding the current run gives 6/7 declines. The second ranking also shows 18 Dec reference states for comparison.

## Alternative definitions

Hold the main window fixed except for the five-year fit, which can start on 2 Mar 2006. Entries and exits are as above. Each row changes one rule. The 16 Dec column covers rates’ share of the monthly gain ending at that high. The [calculations](t06_variants.csv) also give the 14 and 18 Dec shares, exact month and fit dates, slopes, mean returns, quartiles and run counts.

{checks_table(v)}

- **Calendar**. The prior 252 closes exclude the 5 May 2010 hit. The calendar-month variant starts at the last DXY close on or before the same day one month earlier. The 20-session variant starts on 17 Nov for 16 Dec. The sample sizes for each fit appear in the file.
- **Fit**. The EA, JP, UK variant drops Canada. Adding the US to that three-country average rescales spread changes and the slope inversely, leaving the attribution unchanged. The 21st-return check steps back by 21 DXY sessions from T−21, giving 36 observations for 16 Dec. Fitting through T−1 admits part of the run-up. The absolute-share version compares the magnitude of the contribution with the gain. The intercept version includes drift in the explained share.
- **Clocks**. Rates lagged by one or two DXY observations move both spread endpoints back in every fit and screen. Exact rate dates retain only highs with all five valuation dates matching each price endpoint. Local observation hours still differ. No historical first-release timestamps were established for all five curves.
"""
    (CODE / 't06_spreads.md').write_text(details)


def main():
    source = acquire()
    d, e = price('DXY'), price('EURUSD')
    q, gap, missing = clocks(source, d)
    y, stamp, age = marks(d)
    watch = returns(d, e, candidates(d))
    model, eligible = regress(d, y, watch)
    assert eligible == pd.Timestamp('2004-03-02')
    dx, ny = states('DXY', local=True), states('DXY', local=False)
    eur = states('EURUSD', local=False)
    base = annotate(watch.join(model, how='inner'), y, stamp, age, dx, ny, eur)
    h = base[base.high52]
    g = episodes(h[h.share_pct < 25])
    q = q.join(base[['change_bp','rate_pp','share_pct','dx_day17_report','dx_day17_released',
                     'dx_day17_net','dx_day17_pctile','eur_day17_net','eur_day17_pctile']])
    q['NY17_share_pct'] = 100*q.rate_pp/q.NY17_move_pct
    audit(d, e, g, h, y, dx, q)
    v = variants(d, y, watch, base, h, g, eligible)
    p = profiles(h, g)
    late = delayed(g)
    ledger = base.join(g[['run_start', 'hit']])
    ledger['qualified'] = ledger.hit.notna()
    save(ledger.drop(columns=['seq']), 'highs')
    save(q.rename_axis('date').reset_index(), 'clock')
    save(p, 'profiles')
    save(v, 'variants')
    save(late, 'delayed')
    rank = condition(g, dx, eur)
    plot(q, p)
    evidence(q, gap, missing, h, g, v, p, late, rank)

    focus = ['All qualifying highs', 'First per run', 'DX net short', 'DX net long', 'DX unavailable',
             'EUR rank ≤5', 'Other highs, share ≥25%']
    a = g.loc[WED]
    l10, l20 = late.iloc[0], late.iloc[2]
    assert l10.n == 64 and l10.down == 37 and l10.runs == 26 and l20.n == 63
    body = f"""**Fade only near the 17:00 NY mark.** A short from Friday 18 Dec’s {q.at[FRI,'NY17']:.3f} toward 14 Dec’s {q.at[MON,'NY17']:.3f}, invalidated above 16 Dec’s {q.at[WED,'NY17']:.3f}, offered {ratios(q,'NY17'):.1f}× gross reward/risk. Daily marks ({q.at[FRI,'DXY']:.2f} / {q.at[MON,'DXY']:.2f} / {q.at[WED,'DXY']:.2f}) gave {ratios(q,'DXY'):.1f}×. Both 14 and 16 Dec qualified. Friday stayed below the peak.

DXY gained {a.gain_pct:.2f}% from 16 Nov to 16 Dec. US 2y less equal-weight EA, Japan, UK and Canada widened {a.change_bp:.1f}bp, contributing {a.rate_pp:.2f}pp ({a.share_pct:.1f}%). Fit overlapping 21-session changes by OLS with intercept over three years through T−21. Require β × spread change below 25% of the gain and a close at or above the prior 364-day high.

{display(p, focus)}

1 Jul 2005–16 Dec 2026 highs to each asset’s next 10 / 20 closes, cut 18 Dec. Runs restart after 20 sessions without a hit. The public pre-high DX net was −{abs(int(a.dx_pre_net)):,} (8 Dec). Friday’s release showed +{int(q.at[FRI,'dx_day17_net']):,}, EUR at p{q.at[FRI,'eur_day17_pctile']:.2f}.

DXY fell in **7/7 nearest setups** by +10 and rose in all seven completed windows since 11 Nov. When lower at +2, as on Friday, median DXY from +2 to +10 was {fmt(l10['median'])}% (n={l10.n}, {l10.runs} runs) and +2 to +20 was flat (n={l20.n}). {l10.closed_above_T}/{l10.n} closed above the high during +3 to +10. [Clocks, overlap and fit checks](code/t06_spreads.md)"""
    publish(ID, 'Dollar highs with limited support from two-year spreads', body,
            f'16 Dec spread contribution {a.share_pct:.1f}%. After qualifying 52-week highs with a lower +2 close, '
            f'median DXY from +2 to +10 sessions was {fmt(l10["median"])}% (n={l10.n}).',
            l10.n, f'{l10.runs} runs. The daily index differs from 17:00 NY. '
            f'{l10.closed_above_T}/{l10.n} closed above the high between +3 and +10.',
            ['DXY', 'EURUSD', *ALL],
            wanted=['Synchronized historical 17:00 NY DXY and two-year yields with publication times. '
                    'EA, UK and Japan end 17 Dec, stale by 1 day, and Canada 16 Dec, stale by 2 days.'])
    print(f'T06 · {len(h)} highs · {len(g)} qualifying · {g.run_start.nunique()} runs · '
          f'+10 n={g["DXY +10"].count()} · +20 n={g["DXY +20"].count()}')


if __name__ == '__main__':
    main()
