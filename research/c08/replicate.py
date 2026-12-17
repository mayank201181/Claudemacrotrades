"""C08 DESCRIPTIVE independent checks from definitions.md, no study code imports.

Use select, measure and compare in that order, or run without arguments for all.
Sample selection projects only identifiers and counts. The separate measure stage
uses no estimates from the production grids. Its results are saved before the
comparison stage reads any non-key metrics. The raw grids and normalized panels
are generated locally under .cache; the two audit outputs contain no raw levels.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from functools import cache
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import special

ROOT = Path(__file__).resolve().parent
RAW = ROOT / '.cache'
SCRATCH = RAW / 'replication'
MANIFEST = json.loads((ROOT / 'manifest.json').read_text())
SEED = 20261217
DRAWS = 1000
CUT = pd.Timestamp(MANIFEST['asof'])
FILES = dict(fx='fx_regime_corr.csv', tail='tail_corr.csv', turn='turning_point_table.csv')
KEYS = dict(fx='pair freq driver instrument regime basis'.split(),
            tail='series economy kind target freq window'.split(),
            turn='series economy family instrument event period'.split())
LOCK = SCRATCH / 'sample.json'
MEASURED = SCRATCH / 'measured.json'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def generator(*fields):
    message = '|'.join(map(str, (SEED, *fields))).encode()
    seed = int.from_bytes(hashlib.sha256(message).digest()[:8], 'little')
    return np.random.Generator(np.random.PCG64(seed))


def freeze_file(path, value):
    """A replay must never silently overwrite a changed sample or estimate."""
    packed = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    if path.exists() and path.read_bytes() != packed:
        raise ValueError(f'Changed {path.name}, inspect before rerunning')
    if not path.exists():
        path.write_bytes(packed)
    print(path.name, digest(packed), flush=True)


def verify():
    receipt = json.loads((ROOT / 'analysis_start.json').read_text())
    assert digest((ROOT / 'manifest.json').read_bytes()) == receipt['manifest_sha256']
    assert (MANIFEST['seed'], MANIFEST['draws']) == (SEED, DRAWS)
    for group in ('sha256', 'public_inputs', 'cache_sha256'):
        folder = RAW if group == 'cache_sha256' else ROOT
        for filename, expected in MANIFEST[group].items():
            if digest((folder / filename).read_bytes()) != expected:
                raise ValueError(f'Fingerprint mismatch for {filename}')


def select():
    sample = []
    for grid, filename in FILES.items():
        ids = KEYS[grid]
        count = 'n_events' if grid == 'turn' else 'n'
        data = pd.read_csv(RAW / filename, usecols=ids + [count], keep_default_na=False)
        data = data.loc[data[count] >= dict(fx=40, tail=10, turn=5)[grid]]

        def draw(stratum, mask, k=1):
            choices = data.loc[mask, ids].sort_values(ids)
            assert not choices.duplicated().any()
            idx = generator('replicate', stratum).choice(len(choices), size=k, replace=False)
            for keys in choices.iloc[idx].to_dict('records'):
                sample.append(dict(grid=grid, stratum=stratum, pool=len(choices), keys=keys))
                print(stratum, *keys.values(), flush=True)

        if grid == 'fx':
            real = data.driver.isin(['US2Y', 'spread', 'SPX', 'local_equity'])
            other = data.driver.isin(['VIX', 'BRENT', 'GOLD'])
            for freq in ['D', 'W']:
                valid = data.freq.eq(freq)
                draw(freq + '_currency', valid & ~(real | other), 3)
                draw(freq + '_rates_equity', valid & real)
                draw(freq + '_commodity_vix', valid & other)
        elif grid == 'tail':
            for side in ['hi', 'lo']:
                draw('tail_' + side, data.window.str.startswith(side))
            for radius in ['3', '6']:
                window = data.window.str.endswith('_' + radius)
                official = data.kind.eq('official')
                draw('official_' + radius, window & official)
                draw('market_' + radius, window & ~official)
        else:
            policy = data.family.eq('policy')
            draw('policy_open', policy & data.event.str.startswith(('first_', 'second_')))
            draw('policy_last', policy & data.event.str.startswith('last_'))
            draw('policy_penultimate', policy & data.event.str.startswith('penultimate_'))
            for family in ['equity10', 'equity15', 'fx', 'macro']:
                draw('turn_' + family, data.family.eq(family), 3 if family == 'macro' else 1)
        freeze_file(SCRATCH / f'{grid}-sample.json', [r for r in sample if r['grid'] == grid])
    assert len(sample) == 25
    freeze_file(LOCK, sample)


@cache
def levels(name):
    return pd.read_csv(RAW / (name + '.csv'), parse_dates=['date'], index_col='date')


@cache
def calendar(family, economy):
    stem = 'equity' if family.startswith('equity') else family
    data = pd.read_csv(ROOT / 'events' / (stem + '.csv'), parse_dates=['date'])
    here = data.economy.eq(economy)
    if economy in ('DEU', 'ESP', 'FRA', 'IRL', 'ITA', 'NLD'):
        here |= data.instrument.isin(['ECB', 'EURUSD'])
    return data.loc[here & data.family.eq(family)].sort_values('date')


def price(name):
    for source in ['markets', 'fx', 'fx_other']:
        if name in levels(source):
            return levels(source)[name].dropna()
    raise KeyError(name)


def fx_data(pair, freq, driver, instrument, regime, basis):
    # Daily and Friday returns require a preceding endpoint on this exact grid.
    grid = pd.date_range(levels('fx').index.min(), CUT, freq={'D': 'B', 'W': 'W-FRI'}[freq])
    x = np.log(price(pair).reindex(grid)).diff()
    if driver == 'spread':
        local, us = instrument.split('-')
        y = (price(local) - price(us)).reindex(grid).diff() * 100
    else:
        y = price(instrument).reindex(grid)
        if driver == 'US2Y':
            y = y.diff() * 100
        elif driver == 'VIX':
            y = y.diff()
        else:
            y = np.log(y).diff()
    paired = pd.concat([x.rename('x'), y.rename('y')], axis=1).dropna()
    state = levels(f'states/{pair}_{freq}')[regime].dropna()
    labeled = paired.join(state, how='inner')
    mask = labeled[regime].eq(1)
    complete = levels('fx_strict')
    legs = [pair] + ([instrument] if instrument in complete else [])
    endpoints = complete[legs].reindex(grid).notna().all(axis=1)
    strict = endpoints & endpoints.shift(1, fill_value=False)
    selected = labeled.loc[mask, ['x', 'y']]
    r_all = paired.x.corr(paired.y)
    r = selected.x.corr(selected.y)
    extra = dict(n_all=len(paired), r_all=r_all, n_strict=strict.loc[selected.index].sum(),
                 diff_all=r - r_all, fr_diff_all=adjust(r, selected.x.var()/paired.x.var()) - r_all)
    return labeled[['x', 'y']].to_numpy(), mask.to_numpy(), extra, None


@cache
def lead_panel():
    return pd.read_csv(RAW / 'lead_panel.csv', parse_dates=['month', 'clock', 'available'])


@cache
def transformed(series):
    panel = lead_panel()
    return panel.loc[panel.series.eq(series)].set_index('month').sort_index()


def tail_data(series, economy, kind, target, freq, window):
    lead = transformed(series)
    valid = lead.live & lead.clock.le(lead.index + pd.offsets.MonthEnd(0) + pd.Timedelta(days=125))
    x = lead.loc[valid, 'value'].to_period('M')
    if kind == 'official':
        for filename in ['official.csv', 'macro.csv']:
            table = pd.read_csv(RAW / filename, parse_dates=['date', 'available'])
            rows = table.loc[table.series.eq(target) & table.available.le(CUT)]
            if not rows.empty:
                break
        y = rows.set_index('date').value.to_period('M')
        if target.endswith(('_UNE', '_UNRATE')):
            y = -y
        if freq == 'Q':
            rolls = x.groupby(x.index.asfreq('Q'))
            x = rolls.mean()[rolls.count().eq(3)]
            x.index = x.index.asfreq('M', how='end')
            y.index = y.index.asfreq('Q').asfreq('M', how='end')
    else:
        quotes = price(target)
        near = (quotes.index + pd.offsets.MonthEnd(0) - quotes.index).days <= 7
        month = quotes.loc[near].resample('ME').last().to_period('M')
        y = month.diff()*100 if kind == 'yield' else np.log(month).diff()
    paired = pd.concat([x.rename('x'), y.rename('y')], axis=1).dropna().sort_index()
    mass = None
    if window.startswith(('hi', 'lo')):
        pct = int(window[2:])/100
        boundary = paired.quantile(pct, interpolation='linear')
        high = window.startswith('hi')
        mask = ((paired > boundary) if high else (paired < boundary)).all(axis=1)
        mass = round(min(pct, 1-pct), 2)
    else:
        family, half_width = window.split('_')
        dates = calendar(family, economy)
        centers = dates.loc[dates.instrument.ne(series), 'date'].dt.to_period('M')
        radius = int(half_width)
        months = {m+j for m in centers for j in range(-radius, radius+1)}
        mask = paired.index.isin(months)
    return paired.to_numpy(), np.asarray(mask), {}, mass


def adjust(r, ratio):
    return r / np.sqrt(r*r + ratio*(1-r*r))


def stats(pairs):
    """Direct centred cross-products, returning correlation and sample x variance."""
    n = len(pairs)
    if n < 3:
        return np.nan, np.nan
    x, y = (pairs - pairs.mean(axis=0)).T
    xx, yy = x @ x, y @ y
    if min(xx, yy) <= n*1e-11:
        return np.nan, np.nan
    return (x @ y) / np.sqrt(xx * yy), xx / (n - 1)


def gaussian(rho, mass):
    # Finite bivariate-normal moments conditional on the joint selection.
    z = special.ndtri(1-mass)
    k = np.sqrt((1-rho)/(1+rho))
    prob = mass - 2*special.owens_t(z, k)
    density = np.exp(-0.5*z**2) / np.sqrt(2*np.pi)
    left = density * special.ndtr(-k*z)
    cross = density*np.sqrt(1-rho*rho) * np.exp(-0.5*(k*z)**2) / np.sqrt(2*np.pi)
    squared = ((1+rho)*left/prob)**2
    variance = 1 + (z*(1+rho*rho)*left + rho*cross)/prob - squared
    covariance = rho + (2*rho*z*left + cross)/prob - squared
    r = np.where((prob > 1e-10) & (variance > 1e-8), covariance / variance, np.nan)
    return prob, r, adjust(r, variance)


def exceed(reference, observed):
    values = reference[np.isfinite(reference)]
    return (1 + np.count_nonzero(np.abs(values) >= abs(observed) - 1e-10)) / (1 + len(values))


def correlations(cell):
    args = cell['keys']
    is_fx = cell['grid'] == 'fx'
    data, mask, out, mass = (fx_data if is_fx else tail_data)(**args)
    n = len(data)
    selected = np.flatnonzero(mask)
    scaled = (data - data.mean(axis=0)) / data.std(axis=0, ddof=1)
    base, variance = stats(scaled)
    r, conditional = stats(scaled[mask])
    ratio = conditional / variance
    fr = adjust(r, ratio)
    delta = fr - base
    out.update(n=len(selected), n_full=n, r_full=base, r=r, fr=fr, var_ratio=ratio,
               diff=r-base, fr_diff=delta)
    length = {'D': 20, 'W': 4, 'M': 6, 'Q': 2}[args['freq']]
    blocks = (n + length - 1)//length
    out['n_blocks'] = len(np.unique(selected//length))
    draws = generator('blocks', blocks).integers(blocks, size=(DRAWS, blocks))
    draws_stats = []
    for picks in draws:
        # Explicit row replay also preserves the short final block when sampled.
        ix = (length*picks[:, None] + np.arange(length)).ravel()
        ix = ix[ix < n]
        br, bv = stats(scaled[ix])
        cr, cv = stats(scaled[ix[mask[ix]]])
        draws_stats.append([br, cr, adjust(cr, cv/bv)])
    replay = np.asarray(draws_stats)
    br, cr, cf = replay[np.isfinite(replay).all(axis=1)].T
    out['n_boot'] = len(br)
    if len(br) >= 800 and out['n_blocks'] >= 2:
        for prefix, values in [('', cr), ('fr_', cf), ('diff_', cr-br), ('fr_diff_', cf-br)]:
            out[prefix + 'lo'], out[prefix + 'hi'] = np.quantile(values, [.05, .95])
        out['p_boot'] = exceed(cf - br - delta, delta)

    shifts = generator('shift', n).integers(1, n, DRAWS)
    null = []
    for step in shifts:
        sr, sv = stats(scaled[(selected + step) % n])
        null.append([sr, adjust(sr, sv/variance)])
    null = np.asarray(null)
    nr, nf = null[np.isfinite(null).all(axis=1)].T
    dist = np.abs(nf - base) - abs(delta)
    out.update(n_null=len(nr), null_r=nr.mean(), null_fr=nf.mean(),
               null_pct=np.mean(dist < -1e-10) + .5*np.mean(np.abs(dist) <= 1e-10),
               p_shift=exceed(nf - base, delta))
    candidate = out.get('p_shift' if is_fx else 'p_boot')
    if mass is not None:
        prob, gr, gf = gaussian(base, mass)
        contrast = fr - gf
        gp = exceed(cf - gaussian(br, mass)[2] - contrast, contrast)
        out.update(gauss_n=n*prob, gauss_r=gr, gauss_fr=gf, p_gauss=gp)
        out.update(likelihood(data, args['window'], mass, base))
        candidate = max(gp, out.get('ls_p', 0))
    supported = (len(selected) >= 10 and out['n_blocks'] >= 5 and min(len(br), len(nr)) >= 800)
    out['p'] = (1 if len(selected) == n else candidate) if supported else None
    return out


def likelihood(data, window, mass, rho):
    """Censored two-margin logistic likelihood, fitted independently with SLSQP."""
    from scipy.optimize import minimize, minimize_scalar
    if len(data) < 250 or not 0 < rho <= .995:
        return {}
    sample = -data if window.startswith('lo') else data
    excess = np.maximum(sample - np.quantile(sample, 1 - mass, axis=0), 0)
    above = excess > 0
    if np.sum(above.all(axis=1)) < 25 or min(above.sum(axis=0)) < 50:
        return {}
    if min(np.unique(col[col > 0]).size for col in excess.T) < 30:
        return {}

    def logistic(alpha, log_t, exceeds):
        # Mixed derivative of exp(-L) differs from the product of the two
        # first-derivative factors by 1 + (1/alpha - 1)/L on joint exceedances.
        u, v = log_t.T / alpha
        log_l = alpha * np.logaddexp(u, v)
        ell = np.exp(log_l)
        fac = 1/alpha - 1
        return (-ell.sum() + fac*((log_t - log_l[:, None])*exceeds).sum()
                + np.log1p(fac / ell[exceeds.all(axis=1)]).sum())

    a, b = generator('longin', 'finite').standard_normal((2, 65536))
    normals = np.column_stack([a, rho*a + np.sqrt(1-rho*rho)*b])
    z = special.ndtri(1-mass)
    sim_log_t = np.log(-special.log_ndtr(np.maximum(normals, z)))
    null_fit = minimize_scalar(lambda alpha: -logistic(alpha, sim_log_t, normals > z),
                               bounds=(.02, 1.), method='bounded', options={'xatol': 1e-10})
    null = null_fit.x
    if not null_fit.success or not .021 < null < .999:
        return {}
    # A change of scale adds a constant across the constrained and free fits.
    excess /= excess.sum(axis=0) / above.sum(axis=0)
    limits = [(.005, .55)]*2 + [(-4, 4)]*2 + [(-.48999999, 1.49999999)]*2

    def support(theta):
        return 1 + theta[4:6]*excess.max(axis=0)*np.exp(-theta[2:4]) - 1e-9

    def nll(theta):
        if np.min(support(theta)) <= 0:
            return 1e12
        prob, scale, shape = theta[:2], theta[2:4], theta[4:6]
        alpha = theta[6] if len(theta) == 7 else null
        y = excess*np.exp(-scale)
        h = np.divide(np.log1p(y*shape), shape, out=y.copy(), where=shape != 0)
        t = -np.log1p(-prob*np.exp(-h))
        density = np.log(prob) - scale - (1+shape)*h
        return -logistic(alpha, np.log(t), above) - ((density+t)*above).sum()

    def fit(start, bounds):
        return minimize(nll, start, method='SLSQP', bounds=bounds,
                        constraints={'type': 'ineq', 'fun': support},
                        options={'maxiter': 500, 'ftol': 1e-11})

    restricted = fit(np.r_[above.mean(axis=0), 0, 0, .1, .1], limits)
    free = fit(np.r_[restricted.x, null], limits + [(.02, 1.)])
    if not (free.success and restricted.success):
        raise ArithmeticError(f'Likelihood convergence: {free.message} / {restricted.message}')
    if free.x[-1] <= .021:
        return {}
    lr = max(0., 2*(restricted.fun-free.fun))
    return dict(ls_rho=1-free.x[-1]**2, ls_null=1-null**2, ls_lr=lr, ls_p=special.chdtrc(1, lr))


DAY = pd.Timedelta(days=1)


def intervals(dates, gap):
    """Represent complete follow-up by contiguous runs of observable days."""
    dates = pd.DatetimeIndex(dates).sort_values().unique()
    splits = 1 + np.flatnonzero(np.diff(dates.values)/np.timedelta64(1, 'D') > gap)
    return [(run[0], run[-1]) for run in np.split(dates, splits) if len(run)]


def fx_candidates(quotes):
    grid = pd.bdate_range(quotes.index.min(), quotes.index.max())
    prices = quotes.reindex(grid)
    log_r = np.log(prices).diff()
    volatility = log_r.rolling('365D', min_periods=126).std()
    warm = (volatility > 0) & (grid >= grid[0]+365*DAY) & prices.notna()
    breaks = quotes.index.to_series().diff().gt(7*DAY).cumsum().reindex(grid)
    valid = np.zeros(len(grid), dtype=bool)
    for h in (21, 42, 63):
        dense = prices.notna().rolling(h+1).sum().ge(.8*(h+1))
        valid |= warm.shift(h, fill_value=False) & dense & breaks.eq(breaks.shift(h))
    return grid[valid]


def equity_runs(quotes, event, threshold):
    for start, end in intervals(quotes.index, 30):
        path = quotes.loc[start:end]
        high = low = None
        recovery = path > path.rolling(20).max().shift()
        for date, value in path.items():
            if low is not None:
                if recovery.loc[date]:
                    high, low = date, None
                elif value <= path.loc[low]:
                    low = date
            elif high is None or value >= path.loc[high]:
                high = date
            elif value <= path.loc[high]*(1-threshold):
                low = date
        if event == 'peak' and low is None:
            end = high - DAY
        if event == 'trough' and low is not None:
            end = low - DAY
        yield start, end


def target_support(family, instrument, event, strict):
    if family == 'policy':
        raw = pd.read_csv(RAW / 'policy.csv', parse_dates=['date'])
        data = raw.loc[raw.instrument.eq(instrument)]
        if strict:
            data = data.loc[data.eligible.eq(1)]
        candidates = []
        runs = []
        for _, rows in data.groupby('segment'):
            dates = pd.DatetimeIndex(rows.date)
            recognition = dates
            for _ in range({'last': 1, 'penultimate': 2}.get(event.split('_')[0], 0)):
                recognition = recognition + pd.DateOffset(months=6)
            dates = dates[recognition <= dates.max()]
            candidates.extend(dates[dates.weekday < 5])
            runs.extend(intervals(dates, 1))
        return pd.DatetimeIndex(candidates), runs
    if family == 'macro':
        if instrument in ('NBER', 'EABCN'):
            committee = pd.read_csv(ROOT / 'events/macro.csv', parse_dates=['date'])
            rows = committee.loc[committee.instrument.eq(instrument)]
            if strict:
                rows = rows.loc[rows.eligible.eq(1)]
            start = rows.date.min()
            freq = 'ME' if instrument == 'NBER' else 'QE'
            return pd.date_range(start, CUT, freq=freq), [(start, CUT)]
        raw = pd.read_csv(RAW / 'macro_support.csv', parse_dates=['date'])
        rows = raw.loc[raw.series.eq(instrument)]
        if strict:
            rows = rows.loc[rows.eligible.eq(1)]
        dates = pd.DatetimeIndex(rows.date)
        gap = 150 if instrument in ('IP_AUS', 'IP_CHE', 'IP_HKG', 'IP_NZL') else 75
        return dates, intervals(dates, 125 if instrument == 'IP_CHN' else gap)
    quotes = price(instrument)
    if family == 'fx':
        candidates = fx_candidates(quotes)
        last = quotes.index.max()-pd.offsets.BDay(21)
        return candidates, intervals(candidates[candidates <= last], 7)
    return quotes.index, list(equity_runs(quotes, event, int(family[-2:])/100))


def clean_numbers(values):
    return {k: None if pd.isna(v) else int(v) if isinstance(v, (np.integer, int)) else float(v)
            for k, v in values.items()}


def measure_grid(grid):
    cells = json.loads((SCRATCH / f'{grid}-sample.json').read_text())
    results = []
    for cell in cells:
        values = turning(**cell['keys']) if grid == 'turn' else correlations(cell)
        result = clean_numbers(values)
        results.append(dict(cell=cell, values=result))
        print(grid, cell['stratum'], len(result), flush=True)
    freeze_file(SCRATCH / f'{grid}-measured.json', results)
    return results


def measure():
    results = [row for grid in FILES for row in measure_grid(grid)]
    assert [r['cell'] for r in results] == json.loads(LOCK.read_text())
    freeze_file(MEASURED, results)


def assessments(series, strict):
    # Use the published ledger for admitted releases, checking dates and
    # rebuilding the seven-month extremum from the signed monthly input.
    panel = transformed(series).asfreq('MS')
    means = panel.value.rolling(3).mean().round(10)
    center = means.shift(2)
    others = pd.concat([means.shift(i) for i in [0, 1, 3, 4]], axis=1)
    signs = (others.gt(center, axis=0).all(axis=1).astype(int)
             - others.lt(center, axis=0).all(axis=1).astype(int))
    ledger = pd.read_csv(ROOT / 'lead_calendar.csv.gz', parse_dates=['month', 'available'])
    rows = ledger.loc[ledger.series.eq(series)].set_index('month')
    if strict:
        rows = rows.loc[rows.eligible.eq(1)]
    clocks = pd.concat([panel.clock.shift(i) for i in range(7)], axis=1)
    assert clocks.loc[rows.index].notna().all().all()
    assert (clocks.loc[rows.index].max(axis=1) == rows.available).all()
    assert (signs.loc[rows.index] == rows.direction).all()
    assert rows.available.is_unique
    return pd.Series(signs.loc[rows.index].values, index=rows.available).sort_index()


def day_number(dates):
    return pd.DatetimeIndex(dates).to_numpy(dtype='datetime64[D]').astype(int)


def matched_dates(candidates, events, economy, stream):
    """Uniform date samples in exact phase × month strata by partial shuffle."""
    tape = pd.read_csv(ROOT / 'phase_changes.csv.gz', parse_dates=['date'])
    phase = tape.loc[tape.economy.eq(economy)].set_index('date').phase
    labels = phase.reindex(candidates-DAY, method='ffill').values
    pool = pd.DataFrame(dict(phase=labels, month=candidates.month, date=candidates,
                             case=candidates.isin(events))).dropna()
    case = pd.DatetimeIndex(pool.loc[pool.case, 'date'])
    selected = []
    n_controls = n_free = n_years = 0
    draw = np.arange(DRAWS)
    for _, group in pool.groupby(['phase', 'month'], sort=True):
        k, size = int(group.case.sum()), len(group)
        if k == 0:
            continue
        n_controls += size - k
        dates = day_number(group.date)
        if k == size:
            selected.extend(np.full(DRAWS, day) for day in dates)
        else:
            n_free += k
            if group.date.dt.year.nunique() > 1:
                n_years += k
            choices = np.tile(dates, (DRAWS, 1))
            for j in range(k):
                slot = stream.integers(size-j, size=DRAWS)
                selected.append(choices[draw, slot])
                choices[draw, slot] = choices[:, size-j-1]
    return (case, np.column_stack(selected),
            dict(n_controls=n_controls, n_free=n_free, n_years=n_years))


def days_ahead(dates, turns):
    # Most recent turn at least 30 calendar days earlier, or missing.
    position = np.searchsorted(turns, dates-30, side='right')
    lead = dates - np.r_[-10**8, turns][position]
    return np.where(lead <= 270, lead, np.nan)


def false_alarms(alarms, selected_dates):
    if len(alarms) == 0:
        return np.nan
    false = np.zeros(selected_dates.shape[0], dtype=int)
    for alarm in alarms:
        false += ~((alarm+30 <= selected_dates) & (selected_dates <= alarm+270)).any(axis=1)
    return false.mean()/len(alarms)


def turning(series, economy, family, instrument, event, period):
    strict = period == 'strict'
    first, last = pd.Timestamp.min + pd.Timedelta(days=400), CUT
    if period.startswith('2000'):
        first, last = pd.Timestamp('2000-01-01'), pd.Timestamp('2017-12-31')
    elif period.startswith('2018'):
        first = pd.Timestamp('2018-01-01')
    assert period in ('strict', 'all') or period.startswith(('2000', '2018'))
    down = event in ('peak', 'last_hike', 'penultimate_hike', 'first_cut', 'second_cut')
    direction = -1 if down else 1
    if family == 'fx' and instrument.startswith('USD'):
        direction = -direction
    releases = assessments(series, strict)
    turns = releases.index[releases.eq(direction)]
    tape = calendar(family, economy)
    records = tape.loc[tape.instrument.eq(instrument) & tape.event.eq(event)
                       & tape.date.between(first, last)]
    out = dict(n_calendar=len(records))
    if strict and 'eligible' in records:
        records = records.loc[records.eligible.eq(1)]
    dates = pd.DatetimeIndex(records.date)
    assert dates.is_unique
    base, runs = target_support(family, instrument, event, strict)
    valid = base[(base >= first) & (base <= last)].union(dates)
    available = np.searchsorted(day_number(releases.index), day_number(valid)-30, side='right')
    before = np.searchsorted(day_number(releases.index), day_number(valid)-270)
    valid = valid[available-before >= 7].sort_values()
    out['n_released'] = len(dates.intersection(valid))
    stream = generator('turn', economy, family, instrument, event, series, period)
    matched, draws, counts = matched_dates(valid, dates, economy, stream)
    out.update(counts)
    # Fixed cases remain on the alarm clock even if the event cannot enter the
    # matched hit-rate comparison. Alarms may vindicate more than one event.
    fixed = day_number(dates.difference(matched))
    alarm_dates = [t for t in turns if t >= first and t + 270*DAY <= last and
                   any(t + 30*DAY >= a and t + 270*DAY <= b for a, b in runs)]
    alarms = day_number(alarm_dates)
    actual_fa = false_alarms(alarms, day_number(dates)[None, :])
    null_fa = false_alarms(alarms, np.column_stack([draws, np.tile(fixed, (DRAWS, 1))]))
    real = days_ahead(day_number(matched), day_number(turns))
    null = days_ahead(draws, day_number(turns))
    hits = np.isfinite(real).sum()
    counts = np.isfinite(null).sum(axis=1)
    out.update(n_events=len(matched), n_turns=len(alarms), n_hit=hits,
               direction=direction, n_false=round(len(alarms)*actual_fa) if len(alarms) else 0,
               n_null=DRAWS, n_null_hits=np.count_nonzero(counts),
               hit_rate=hits/len(matched), false_alarm=actual_fa, null_false=null_fa,
               null_hit=counts.mean()/len(matched),
               null_pct=(np.sum(counts < hits) + .5*np.sum(counts == hits))/DRAWS,
               p=(1+np.sum(counts >= hits))/(1+DRAWS))
    for name, func in [('median', np.nanmedian), ('min', np.nanmin), ('max', np.nanmax)]:
        out['lead_'+name] = func(real) if hits else None
        out['null_lead_'+name] = func(null[counts > 0], axis=1).mean() if np.any(counts) else None
    return out


def originals(records):
    """Fetch the selected production rows only after independent measurement."""
    outputs = {}
    for grid, filename in FILES.items():
        cols = KEYS[grid]
        wanted = {tuple(r['cell']['keys'][c] for c in cols): i
                  for i, r in enumerate(records) if r['cell']['grid'] == grid}
        with (RAW / filename).open() as stream:
            for row in csv.DictReader(stream):
                key = tuple(row[c] for c in cols)
                if key in wanted:
                    i = wanted[key]
                    assert i not in outputs
                    outputs[i] = row
    assert len(outputs) == len(records) == 25
    return outputs


def compare():
    records = json.loads(MEASURED.read_text())
    assert [row['cell'] for row in records] == json.loads(LOCK.read_text())
    source = originals(records)
    details, report = [], []
    for index, record in enumerate(records):
        cell, replay, original = record['cell'], record['values'], source[index]
        grid = cell['grid']
        count = 'n_events' if grid == 'turn' else 'n'
        estimate = 'hit_rate' if grid == 'turn' else 'r'
        placebo = 'null_hit' if grid == 'turn' else 'null_r'
        measures = set(original) - set(KEYS[grid]) - {'reason', 'method'}
        # Assert that no nonblank numeric field in the raw grid escapes the audit.
        omitted = [k for k in measures if k not in replay and original[k] != '']
        if omitted:
            raise ValueError(f'Unverified figures {omitted} in cell {index+1}')
        errors, ordinary, optimum = [], [], []
        for key, value in replay.items():
            production = float(original[key]) if original[key] else None
            fit = key.startswith('ls_')
            tol = 2e-4 if fit else 0 if isinstance(value, int) else 1e-10
            if value is None or production is None:
                delta = None
                passed = value == production
            else:
                delta = abs(value-production)
                (optimum if fit else ordinary).append(delta)
                passed = delta <= tol
            if not passed:
                errors.append(key)
            details.append(dict(id=index+1, field=key, original=production, replay=value,
                                abs_difference=delta, tolerance=tol, passed=passed))
        report.append(dict(study='DESCRIPTIVE', id=index+1, grid=grid, stratum=cell['stratum'],
                           pool=cell['pool'], **cell['keys'], metric=estimate,
                           n_original=original[count], n_replay=replay[count],
                           original=original[estimate], replay=replay[estimate],
                           placebo_original=original[placebo], placebo_replay=replay[placebo],
                           fr_original=original.get('fr'), fr_replay=replay.get('fr'),
                           p_original=original['p'], p_replay=replay['p'],
                           fields=len(replay), max_abs_error=max(ordinary),
                           max_fit_error=max(optimum, default=None),
                           discrepancies='|'.join(errors), status='FAIL' if errors else 'PASS'))
    identifiers = ['series', 'economy', 'family', 'instrument', 'event', 'period',
                   'pair', 'freq', 'driver', 'regime', 'basis', 'kind', 'target', 'window']
    head = ['study', 'id', 'grid', 'stratum', 'pool'] + identifiers
    summary = pd.DataFrame(report)
    summary = summary[head + [k for k in summary.columns if k not in head]]
    summary.to_csv(ROOT / 'replication.csv', index=False)
    audit = pd.DataFrame(details)
    audit.to_csv(SCRATCH / 'differences.csv', index=False)
    write_report(summary, audit)
    if not audit.passed.all():
        raise ValueError('Replication mismatch, see replication.csv and .cache/replication/differences.csv')


def write_report(summary, audit):
    ok = int(summary.status.eq('PASS').sum())
    total = len(summary)
    passed = 'PASS' if ok == total else 'FAIL'
    ordinary = audit.loc[~audit.field.str.startswith('ls_')]
    fits = audit.loc[audit.field.str.startswith('ls_')]
    rows = []
    for item in fits.itertuples():
        rows.append(f'| {item.id} | `{item.field}` | {item.original:.11g} | {item.replay:.11g} | '
                    f'{item.abs_difference:.4g} |')
    fitted = '\n'.join(rows)
    counts = summary.groupby('grid').size()
    text = f"""# Independent replication

**DESCRIPTIVE · {passed} · {ok}/{total} sampled cells.** The [audit table](replication.csv) compares
{counts['fx']} FX regime cells, {counts['tail']} tail or event-window cells and {counts['turn']} turning-point
cells. The check covers {audit.original.notna().sum()} numerical entries and {audit.original.isna().sum()}
blank entries. The largest absolute discrepancy outside the likelihood fit was
{ordinary.abs_difference.max():.3g}. Counts require exact agreement. The absolute tolerance
for other estimates was 1e−10, with 0.0002 for independently optimized likelihood statistics.

## Selection before comparison

The sampler reads identifiers and observation counts only. It sorts each eligible pool by
the key fields in [replicate.py](replicate.py) and uses NumPy PCG64 to draw without
replacement. Each stream uses the [frozen](definitions.md) SHA-256 convention with fields
`{SEED}|replicate|stratum`, substituting the stratum name in the audit table.
The draws are stratified and deliberately exclude low counts. There were no redraws.

- Each FX frequency contributes three currency drivers, one rate or equity driver and
  one commodity or VIX driver. Each row needs at least 40 selected observations.
- Tails require at least ten selected observations. Draw one upper and one lower joint
  tail, then one official and one market comparison for each of the ±3 and ±6 month windows.
- Turning points require at least five matched events. Draw three macro cells, one
  each for FX and both equity thresholds, and one each for first or second, last and
  penultimate policy decisions. All period variants enter the eligible pools.

## What the check covers

The replicator verified the [manifest](manifest.json), reused the frozen events, phase
history, state masks and normalized panels, and imported no study code. It rebuilt
daily and Friday returns, monthly target changes, joint thresholds and event windows.
It replayed the variance correction, paired block intervals and circular placebos from
the paired observations. On the activity side it checked the release clock and rebuilt
the turn direction from the signed monthly inputs on admitted dates. It reconstructed
target support, scoring, matched draws and false alarms. Each of the {DRAWS:,} random
draws per comparison uses the original seed convention.

The table's `original` and `replay` columns compare the raw correlation or hit rate.
The placebo columns compare the mean shifted correlation or the mean matched hit rate.
The `fr` columns give the variance-adjusted correlation. The `p` columns refer to the
raw screening comparison. Maximum errors cover all tested numbers, including interval
endpoints and counts. This checks computation conditional on the common inputs.
It does not independently source the data, rebuild all calendars or regime classifications,
audit the other grids or validate the grid-wide multiple-testing adjustment.

## Independently fitted Longin–Solnik diagnostics

The fit uses a scalar search for the Gaussian benchmark and constrained SLSQP for
the two observed generalized Pareto margins. These numerical differences are reported
separately from the correlation estimates and their placebos.

| Cell | Field | Original | Replay | Absolute difference |
| ---: | --- | ---: | ---: | ---: |
{fitted}

## Reproduction

Run `OPENBLAS_NUM_THREADS=1 python research/c08/replicate.py` after rebuilding the
normalized panels and three raw grids with the pinned packages. The stages
`select`, `measure` and `compare` may also be run separately in that order. The script
saves the sample, independent measurements and field-by-field differences in the
ignored `.cache/replication/` directory. Saved locks cannot be silently replaced.

- Selection SHA-256 `{digest(LOCK.read_bytes())}`
- Independent measurements SHA-256 `{digest(MEASURED.read_bytes())}`
"""
    (ROOT / 'replication.md').write_text(text)
    print(f'{passed} {ok}/{total} cells, {len(audit)} comparisons', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', nargs='?', default='all', choices=['all', 'select', 'measure', 'compare'])
    args = parser.parse_args()
    SCRATCH.mkdir(exist_ok=True)
    verify()
    for step in [select, measure, compare]:
        if args.stage in ('all', step.__name__):
            step()
