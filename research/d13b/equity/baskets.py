"""Annual baskets. Use session counts, fixed sides, and no forward survivorship filter."""
import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist
from scipy.stats import binomtest

from sources import read, CACHE
from panel import export


def dec(x, year):
    cutoff = pd.Timestamp(year, 12, 31)
    i = x.index.searchsorted(cutoff, side='right') - 1
    if i < 0 or (cutoff - x.index[i]).days > 7:
        return None
    return i


def last(x, year):
    i = dec(x, year)
    return x.iloc[i] if i is not None else np.nan


def signals(dxy, old, broad):
    reg = read('regime').set_index('turn')
    data = []
    for y in range(1970, 2027):
        rec = {'year': y + 1}
        for n in (20, 50, 100, 200):
            i = dec(dxy, y)
            if i is None:
                continue
            x = dxy.iloc[i-n+1:i+1]
            rec['dxy_date'] = x.index[-1] if len(x) else pd.NaT
            rec['dxy'] = dxy.iloc[i]
            rec['ma' + str(n)] = np.mean(x.to_numpy()) if len(x) == n else np.nan
            rec['gap' + str(n)] = rec['dxy'] - rec['ma' + str(n)]
        if y >= 1994:
            base = reg.loc[f'{y}-12', 'dxy50']
            assert np.isclose(base, rec['gap50'], atol=1e-5, equal_nan=True), (y, base, rec)
            # D13's published sign is controlling for the replay.
            rec['gap50'] = base
        b = old if y < 2006 else broad
        rec['broad'] = last(b, y)
        rec['broad_ma50'] = last(b.rolling(50).mean(), y)
        rec['broad_gap'] = rec['broad'] - rec['broad_ma50']
        rec['fed_method'] = 'legacy' if y < 2006 else 'current'
        data.append(rec)
    frame = pd.DataFrame(data).set_index('year')
    export(frame.reset_index(), 'dollar')
    return frame


def one(x, y):
    """January y is the outcome. Require both dated December closes at formation."""
    start, at = dec(x, y - 2), dec(x, y - 1)
    if start is None or at is None:
        return None
    p0, p = x.close.iloc[start], x.close.iloc[at]
    if not (p0 > 0 and p > 0):
        return None
    window = x.iloc[at:at + 33]
    z = dict(start=x.index[start], last_dec=x.index[at], formation=100 * (p / p0 - 1))
    j = np.flatnonzero((window.index.year == y) & (window.index.month == 1))
    month = j[-1] if len(j) >= 10 and (pd.Timestamp(y, 1, 31) - window.index[j[-1]]).days <= 7 else 0
    for label, days, limit in [('5', 5, 18), ('10', 10, 45), ('15', 15, 45), ('20', 20, 45),
                               ('jan', month, 45)]:
        z['ret' + label] = np.nan
        z['end' + label] = pd.NaT
        if days and days < len(window):
            segment = window.iloc[:days+1]
            if (segment.close.notna().all() and segment.index.to_series().diff().dt.days.max() <= 14
                    and (segment.index[-1] - x.index[at]).days <= limit):
                z['ret' + label] = 100 * (segment.close.iloc[-1] / p - 1)
                z['end' + label] = segment.index[-1]
    return z


def make(prices, years, name):
    result = []
    for y in years:
        group = []
        for asset, x in sorted(prices.items()):
            rec = one(x, y)
            if rec:
                group.append(dict(test=name, year=y, asset=asset, **rec))
        group.sort(key=lambda r: -r['formation'])
        for rank, rec in enumerate(group, 1):
            k = len(group) // 3
            rec.update(universe=len(group), rank=rank,
                       side='best' if rank <= k else 'worst' if rank > len(group) - k else 'middle')
        result.extend(group)
    return pd.DataFrame(result)


def lock_scan(local):
    """Check the rebuilt data against first-pass members, clocks and endpoints."""
    hist = read('windows')
    hist = hist.loc[(hist.group == 'Equities') & hist.turn.str.endswith('-12') & hist.formation.notna()].copy()
    hist['year'] = hist.turn.str[:4].astype(int) + 1
    test = local[local.year >= 1995].merge(hist, on=['year', 'asset'], suffixes=('', '_d13'),
                                          validate='1:1', how='outer', indicator=True)
    assert (test._merge == 'both').all(), test.loc[test._merge != 'both', ['year','asset','_merge']]
    for col in ['rank', 'formation', 'ret5', 'ret20']:
        bad = ~np.isclose(test[col], test[col + '_d13'], equal_nan=True, rtol=1e-5, atol=1e-5)
        assert not bad.any(), test.loc[bad, ['year','asset', col, col + '_d13']].head(12)
    assert (test.side == test.side_d13).all()
    for k in ('end5','end20'):
        actual = pd.to_datetime(test[k])
        original = pd.to_datetime(test[k+'_d13'])
        assert (actual.eq(original) | (actual.isna() & original.isna())).all()



def basket(names, h='20', k=None, minimum=6):
    items = []
    for year, g in names.groupby('year'):
        size = len(g) // 3 if k is None else k
        if len(g) < max(minimum, size * 2):
            continue
        best, worst = g[g['rank'] <= size], g[g['rank'] > len(g) - size]
        field = 'ret' + str(h)
        a, b = best[field].mean(skipna=False), worst[field].mean(skipna=False)
        selected = pd.concat([best, worst])
        missing = selected[selected[field].isna()]
        items.append(dict(year=year, universe=len(g), per_leg=size, best=' / '.join(best.asset),
                          worst=' / '.join(worst.asset), formation_pp=best.formation.mean()-worst.formation.mean(),
                          winners_pct=a, losers_pct=b, spread=a-b,
                          last_exit=selected['end' + str(h)].max() if not len(missing) else pd.NaT,
                          missing=' / '.join(missing.asset)))
    return pd.DataFrame(items).set_index('year')


def counts(sample, flag='gap50'):
    sample = sample.dropna(subset=['spread', flag])
    high = sample.loc[sample[flag] > 0, 'spread']
    rest = sample.loc[sample[flag] <= 0, 'spread']
    base = sample.spread
    out = {}
    for label, x in [('high', high), ('other', rest), ('all', base)]:
        out[label+'_hits'] = int((x < 0).sum())
        out[label+'_n'] = len(x)
        out[label+'_rate'] = (x < 0).mean()
        if len(x):
            bounds = binomtest(out[label+'_hits'], len(x)).proportion_ci(confidence_level=.95)
            out[label+'_lo95'], out[label+'_hi95'] = bounds.low, bounds.high
        out[label+'_median'] = x.median() if len(x) else np.nan
        out[label+'_mean'] = x.mean() if len(x) else np.nan
    out['excess_pp'] = (out['high_rate'] - out['all_rate']) * 100
    out['first'] = sample.index.min()
    out['last'] = sample.index.max()
    return out


def published():
    """Monthly AQR portfolios & factors are distinct external cross-checks."""
    portfolios = pd.read_excel(CACHE / 'vam_portfolio.xlsx', header=20, index_col=0)
    factors = pd.read_excel(CACHE / 'vam.xlsx', header=21, index_col=0)
    time = pd.read_excel(CACHE / 'tsmom.xlsx', header=17, index_col=0)
    out = {}
    for name, x in [('AQR thirds', portfolios.MOM3_VME_EQ - portfolios.MOM1_VME_EQ),
                    ('AQR ranks', factors.MOMLS_VME_EQ), ('AQR trend', time['TSMOM^EQ'])]:
        x.index = pd.to_datetime(x.index)
        x = x.loc[(x.index.month == 1) & (x.index.year <= 2026)]
        out[name] = pd.DataFrame(dict(year=x.index.year, spread=x.values * 100,
                                      last_exit=x.index)).set_index('year')
    return out


def fresh(local, usd, etf, dollar):
    jobs = {'D13': basket(local[local.year >= 1995]), 'Early': basket(local[local.year < 1995]),
            'Early 3+': basket(local[local.year < 1995], minimum=3),
            'USD': basket(usd), 'ETFs': basket(etf), 'Fed broad': basket(local[local.year >= 1995]),
            **published()}
    res, ledger = {}, []
    for label, series in jobs.items():
        s = series.join(dollar[['gap50','broad_gap']], how='left')
        which = 'broad_gap' if label == 'Fed broad' else 'gap50'
        s['test'] = label
        s['condition_gap'] = s[which]
        s['hit'] = (s.spread < 0).astype(float).where(s.spread.notna())
        ledger.append(s.reset_index())
        res[label] = counts(s, which)
    table = pd.DataFrame(res).T.rename_axis('test').reset_index()
    export(table, 'replications')
    events = pd.concat(ledger, ignore_index=True)
    export(events[['test'] + [c for c in events if c != 'test']], 'events')
    primary = 'none'
    direction = 'unresolved'
    for label in ['Early','ETFs']:
        r = res[label]
        if min(r['high_n'], r['other_n']) >= 2:
            primary = label
            direction = 'agree' if r['excess_pp'] > 0 else 'reverse' if r['excess_pp'] < 0 else 'unresolved'
            break
    return jobs['D13'].join(dollar), primary, direction, table, events


def matches(main, vix, world):
    design = main.dropna(subset=['spread', 'gap50']).copy()
    design['world_pct'] = [100 * (last(world, y-1)/last(world, y-2)-1) for y in design.index]
    design['vix'] = [last(vix, y-1) for y in design.index]
    cov = ['world_pct', 'formation_pp', 'vix']
    design = design.dropna(subset=cov)
    z = (design[cov] - design[cov].mean()) / design[cov].std()
    a, b = z.loc[design.gap50 > 0], z.loc[design.gap50 <= 0]
    dist = cdist(a.values, b.values)
    i, j = linear_sum_assignment(dist)
    assert len(i) == len(a)
    cols = cov + ['gap50','spread']
    left = design.loc[a.index[i],cols].reset_index()
    right = design.loc[b.index[j],cols].reset_index()
    pairs = pd.concat([left, right.add_prefix('control_')], axis=1)
    pairs['distance_z'] = dist[i, j]
    pairs['delta_pp'] = pairs.spread - pairs.control_spread
    export(pairs, 'matched')
    moments = []
    for c in cov:
        moments.append(dict(variable=c, high=left[c].mean(), control=right[c].mean(),
                            unmatched=design.loc[b.index,c].mean(),
                            before_sd=a[c].mean()-b[c].mean(), after_sd=a.iloc[i][c].mean()-b.iloc[j][c].mean()))
    export(pd.DataFrame(moments), 'balance')
    x, y = pairs.spread < 0, pairs.control_spread < 0
    diff = (x != y).sum()
    p = binomtest(int((x & ~y).sum()), int(diff), p=.5, alternative='greater').pvalue if diff else 1.
    return dict(matched=bool(x.mean() > y.mean()), high_hits=int(x.sum()), control_hits=int(y.sum()),
                pairs=len(x), discordant=int(diff), matched_p=float(p))


def fragile(local, dollar):
    names = local[local.year >= 1995]
    cells = []
    for k in ['third', 3, 5, 7]:
        for h in ['5', '10', '15', '20', 'jan']:
            series = basket(names, h, None if k == 'third' else k).join(dollar)
            for avg in [20, 50, 100, 200]:
                cells.append(dict(k=k, horizon=h, ma=avg, **counts(series, 'gap'+str(avg))))
    export(pd.DataFrame(cells), 'fragility')
    base = basket(names).join(dollar)
    leave = []
    for year in base.dropna(subset=['gap50', 'spread']).index:
        leave.append(dict(omitted=year, omitted_high=bool(base.loc[year,'gap50'] > 0),
                          **counts(base.drop(year))))
    export(pd.DataFrame(leave), 'leave_one_out')


def today(dxy, local):
    current = read('current')
    current = current.loc[current.group == 'Equities', ['asset','start','date','formation','rank','side']]
    current = current.sort_values('rank')
    check = []
    for r in current.itertuples():
        prices = local[r.asset].close
        assert pd.Timestamp(r.date) == prices.last_valid_index()
        ret = 100*(prices.loc[r.date]/prices.loc[r.start]-1)
        assert np.isclose(ret, r.formation, atol=1e-5)
        check.append(ret)
    assert len(check) == 20 and np.all(np.diff(check) <= 0)
    export(current, 'current')
    tape = dxy.loc[:'2026-12-24'].tail(50)
    assert tape.index[-1] == pd.Timestamp('2026-12-24') and tape.notna().all()
    # x <= (sum(last 46) + Mon + Tue + Wed + x) / 50.
    level = tape.iloc[-1]
    known = tape.tail(46).sum()
    return dict(last=float(level), mean50=float(tape.mean()), above=float(level-tape.mean()),
                pct_above=float(100*(level/tape.mean()-1)), known46=float(known),
                cutoff_flat=float((known+3*level)/49))
