"""Five-currency year-end windows, two different carry rankings and a spread audit.

Run from research/d08 after rebuilding the shared market panels. All ranked
comparisons use the latest joint date strictly before the common entry day.
"""
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
import numpy as np
import pandas as pd
import requests

from common import fmt, price, record, states
from markets import h10, ohlc
from sources import CODE, END, NY, WORK, verify
from t18_note import write

DIR = WORK / 't18'
AREAS = {'USDMXN': 'MX', 'USDBRL': 'BR', 'USDZAR': 'ZA', 'USDINR': 'IN', 'USDIDR': 'ID'}
FX = list(AREAS)
MONTHS = pd.date_range('2005-12', '2026-11', freq='MS')
TURNS = MONTHS[MONTHS.month == 12]
DAY = pd.Timedelta(days=1)
CLOCK = ('Dec 2005–Jan 2026. Last date with all five marks on or before 24 Dec → last such date '
         'on or before 8 / 15 Jan. Pre ends strictly before entry. Rates use the prior joint date. ')


def save(d, name):
    d.to_csv(CODE / f't18_{name}.csv', index=False, float_format='%.10g', date_format='%Y-%m-%d')


def read_inputs():
    verify()
    DIR.mkdir(parents=True, exist_ok=True)
    refs = pd.read_csv(CODE / 't18_sources.csv')
    for r in refs.itertuples():
        u = urlsplit(r.url)
        assert u.scheme == 'https' and u.hostname in {'stats.bis.org', 'www.bis.org', 'raw.githubusercontent.com'}
        assert r.file == Path(r.file).name
        path = DIR / r.file
        if not path.exists():
            res = requests.get(r.url, timeout=150, allow_redirects=False,
                               headers={'User-Agent': 'D08-public-research/1.0'})
            assert res.status_code == 200, (r.file, res.status_code)
            assert sha256(res.content).hexdigest() == r.sha256, r.file
            path.write_bytes(res.content)
        assert sha256(path.read_bytes()).hexdigest() == r.sha256, r.file

    # Only these policy observations are used. Keep the panel sparse for age checks.
    x = pd.read_csv(DIR / 'emcarry_bis.csv', parse_dates=['TIME_PERIOD'])
    assert x.FREQ.eq('D').all() and not x.duplicated(['TIME_PERIOD', 'REF_AREA']).any()
    policy = x.pivot(index='TIME_PERIOD', columns='REF_AREA', values='OBS_VALUE').sort_index()
    assert sorted(policy) == sorted([*AREAS.values(), 'US'])
    assert policy.index.max() <= END
    checks = {'ID': (15, 6), 'IN': (None, 5.5), 'MX': (15, 6.25), 'BR': (15, 13.75),
              'ZA': (11, 7.25), 'US': (15, 4.125)}
    for k, (day, level) in checks.items():
        cur = policy[k].dropna()
        last = pd.Timestamp(2026, 12, day) if day else pd.Timestamp('2026-10-19')
        assert cur.index[-1] == last and cur.iloc[-1] == level

    # Confirm BIS observations and incorporate the two subsequent hikes.
    def item(key, identifier):
        doc = json.loads((DIR / (key + '.json')).read_text())
        hit, = [r for r in doc['items'] if r['id'] == 'jin10:' + identifier]
        assert pd.Timestamp(hit['published_at']) <= pd.Timestamp(doc['generated_at']) <= (
            END.tz_localize(NY) + pd.Timedelta(hours=17))
        return hit['title']

    assert 'holds benchmark rate at 6.25%' in item('mx', '20261218030848490800')
    assert 'Selic利率 13.75%' in item('br', '20261210055327261800')
    assert 'by 25 bps to 6.25%' in item('bi', '20261216152022331800')
    rbi = (DIR / 'rbi64116.md').read_text()
    assert 'Press-Releases_2026_64116' in rbi and 'by 50 bps to 6.00 per cent' in rbi
    bis = BeautifulSoup((DIR / 'bis.html').read_bytes(), 'html.parser').get_text(' ', strip=True)
    assert all(t in bis for t in ['05 March 2019', 'US dollar against the euro and yen at year-end',
                                  'balance sheets due to regulatory reporting'])
    policy.loc['2026-12-04', 'IN'] = 6.00
    policy.loc['2026-12-16', 'ID'] = 6.25
    policy.loc['2026-12-17', 'MX'] = 6.25
    return policy.sort_index()


def at(policy, d):
    """Last effective observation by the rate cutoff. Do not backfill gaps."""
    observed = policy.loc[:d]
    dates = observed.apply(lambda x: x.last_valid_index())
    assert dates.notna().all() and dates.le(d).all()
    valid = (d - dates).dt.days.le(12)
    # India uses the 19 Oct BIS mark until RBI's 4 Dec decision.
    if not valid.all():
        assert d >= pd.Timestamp('2026-10-20') and list(valid.index[~valid]) == ['IN']
    vals = observed.ffill().iloc[-1]
    us = vals['US']
    rates = pd.Series({a: vals[c] for a, c in AREAS.items()})
    return rates, us, dates


def side(x, k):
    """Allocate k full slots. A tie at a boundary shares the remaining slots."""
    rank = x.rank(method='min', ascending=False)
    tied = rank.groupby(rank).transform('size')
    w = ((k - rank + 1) / tied).clip(0, 1) / k
    assert abs(w.sum() - 1) < 1e-10
    return w


def weights(r, k=2):
    return side(r, k) - side(-r, k)


def label(w):
    return ' '.join(f'{a[3:]} {fmt(v * 100, 0)}' for a, v in w.items() if abs(v) > 1e-9)


def elapsed(r, u, days):
    """Carry only, in %, at static simple ACT/365 policy rates. No basis or fees."""
    return ((1 + r * days / 36500) / (1 + u * days / 36500) - 1) * 100


def timing(p, month):
    ix = p.index
    following = month + pd.offsets.MonthBegin()
    planned = month + 23 * DAY
    start = ix.asof(planned)
    pre = ix.asof(start - DAY)
    stub = ix.asof(following - DAY)
    early, end = (ix.asof(following + t * DAY) for t in (7, 14))
    assert pre < start <= planned and start < stub < early <= end <= END
    assert (planned - start).days <= 4 and (following + 14 * DAY - end).days <= 4
    return dict(planned=planned, pre=pre, event=start, year_end=stub, exit8=early, exit15=end)


def observation(p, rates, m, now):
    """No rebalancing. All basket P&L is per USD 100 on EACH side."""
    clock = timing(p, m)
    pre, entry, stub, e8, end = [clock[k] for k in ('pre', 'event', 'year_end', 'exit8', 'exit15')]
    r, u, dates = at(rates, pre)
    buy, sell = side(r, 2), side(-r, 2)
    w = buy - sell
    # The price convention is units of local currency per USD. Invert for the local holder.
    path = (p.loc[entry] / p.loc[entry:end] - 1) * 100
    gains = path.dot(w)
    spot = path.iloc[-1]
    carry = elapsed(r, u, (end - entry).days)
    total = (1 + spot / 100) * (1 + carry / 100) * 100 - 100
    contributions = w * spot
    y = dict(**clock, policy_oldest=dates.min(), usd_rate=u,
             slots=label(w), gross_abs=w.abs().sum(), days=(end - entry).days,
             spot8=gains.loc[e8], spot15=gains.loc[end], proxy15=w.dot(total),
             carry15=w.dot(carry), long15=buy.dot(spot), short15=-sell.dot(spot),
             contributors=(contributions > 0).sum(), month_end=gains.loc[stub],
             after_month_end=w.dot((p.loc[stub] / p.loc[end] - 1) * 100),
             worst=gains.min(), worst_date=gains.idxmin(), best=gains.max(), best_date=gains.idxmax(),
             fixed15=now.dot(spot), fixed8=now.dot(path.loc[e8]))
    # Save all legs on each window so the comparison months can be checked offline.
    for a in FX:
        key = a[-3:]
        y['rate_' + key] = r[a]
        y['weight_' + key] = w[a]
        y['local_' + key] = spot[a]
        y['pnl_' + key] = contributions[a]
    assert np.isclose(y['spot15'], y['long15'] + y['short15'])
    assert np.isclose(y['spot15'], contributions.sum())
    if m.month == 12:
        assert np.isclose(y['gross_abs'], 2)
        y['first_last'] = weights(r, 1).dot(spot)
        for a in FX:
            y['ex_' + a[3:]] = weights(r.drop(a)).dot(spot.drop(a))
        early_r = at(rates, p.index[p.index.get_loc(pre) - 5])[0]
        y['lagged'] = weights(early_r).dot(spot)
        y['prior_close'] = w.dot((p.loc[pre] / p.loc[end] - 1) * 100)
        next_date = p.index[p.index.searchsorted(clock['planned'])]
        y['later_entry'] = next_date
        y['later'] = w.dot((p.loc[next_date] / p.loc[end] - 1) * 100)
    return y


def current(p, policy):
    r, u, dates = at(policy, END)
    w = weights(r)
    same = pd.Series([-.25, .5, .5, -.5, -.25], index=FX)
    assert w.equals(same)
    result = []
    for a in FX:
        c = AREAS[a]
        result.append(dict(asset=a, as_of=END, local_stamp=dates[c], local_rate=r[a], usd_stamp=dates['US'],
                           usd_rate=u, diff=r[a] - u, weight=w[a], static_accrual22=elapsed(r[a], u, 22),
                           latest=p[a].iloc[-1]))
    return pd.DataFrame(result).set_index('asset'), w


def pre_basket(p, w, d):
    """Synthetic price for trend and risk only. Arithmetic post-entry leg returns are kept separately."""
    h = p.loc[:d].tail(300)
    assert len(h) == 300 and h.index[-1] == d
    scale = np.exp(-np.log(h / h.iloc[0]).dot(w)) * 100
    return states('High minus low', px=scale, local=True).iloc[-1]


def note_basket(turns, p, now):
    rows = []
    for row in turns.itertuples():
        w = pd.Series({a: getattr(row, 'weight_' + a[3:]) for a in FX})
        z = pre_basket(p, w, row.pre).to_dict()
        z.update(event=row.event, context=row.slots, exit8=row.exit8, exit15=row.exit15,
                 spot8=row.spot8, spot15=row.spot15, proxy15=row.proxy15)
        rows.append(z)
    window = (CLOCK + 'Top two minus bottom two policy rates. Each side USD 100. Spot local-currency '
              'spread to 8 / 15 Jan in pp, then 15 Jan including static policy accrual. Pre-moves '
              'use the same turn’s weights on a geometric spot index. Weights below are in % of one side.')
    hist = pd.DataFrame(rows)
    target = pre_basket(p, now, END)
    record('18', 'High minus low', hist, target, ['spot8', 'spot15', 'proxy15'], window)
    return hist, target


def thirds(x):
    lo, hi = x.quantile([1 / 3, 2 / 3])
    return lambda v: 'L' if v <= lo else 'M' if v <= hi else 'H', lo, hi


def trend(z):
    return 'Above' if z.ma50 and z.ma200 else 'Below' if not (z.ma50 or z.ma200) else 'Mixed'


def note_legs(turns, series, live):
    frames, stats = [], []
    for a, x in series.items():
        z = states(a)
        rows = []
        for r in turns.itertuples():
            pre = x.index.asof(r.event - DAY)
            assert r.pre <= pre < r.event
            d = z.loc[pre].to_dict()
            rate = getattr(r, 'rate_' + a[-3:])
            weight = getattr(r, 'weight_' + a[-3:])
            spread = rate - r.usd_rate
            earned = elapsed(rate, r.usd_rate, r.days)
            local = getattr(r, 'local_' + a[-3:])
            d.update(event=r.event, entry_px=x.loc[r.event], rate_cut=r.pre, rate=rate, usd_rate=r.usd_rate,
                     diff=spread, weight=weight, trend=trend(z.loc[pre]), exit8=r.exit8, exit15=r.exit15,
                     px8=x.loc[r.exit8], px15=x.loc[r.exit15], spot8=(x.loc[r.exit8]/x.loc[r.event]-1)*100,
                     spot15=(x.loc[r.exit15]/x.loc[r.event]-1)*100, local15=local, carry15=earned,
                     proxy15=(1+local/100)*(1+earned/100)*100-100)
            rows.append(d)
        d = pd.DataFrame(rows)
        tercile, lo, hi = thirds(d['diff'])
        d['third'] = d['diff'].map(tercile)
        d['context'] = [f'{q.third} {q.diff:.3f} pp · {q.trend}' for q in d.itertuples()]
        ref = z.loc[END]
        live.loc[a, ['lower_cut', 'upper_cut', 'third', 'trend', 'pctile', 'w', 'm', 'mean50', 'mean200']] = [
            lo, hi, tercile(live.loc[a, 'diff']), trend(ref), ref.pctile, ref.w, ref.m, ref.mean50, ref.mean200]
        w = (CLOCK + 'USD pair % through 8 and 15 Jan, then long local currency % through 15 Jan '
             'with frozen policy accrual. L/M/H rank the pair’s own policy differential across 21 turns. '
             'Above/Below means above both or at/below both 50- and 200-session means.')
        record('18', a, d, ref, ['spot8', 'spot15', 'proxy15'], w)
        d['asset'] = a
        frames.append(d)
        for bucket in ['All', 'L', 'M', 'H']:
            for tr in ['All', 'Above', 'Mixed', 'Below']:
                g = d[(d.third.eq(bucket) | (bucket == 'All')) & (d.trend.eq(tr) | (tr == 'All'))]
                stats.append(dict(asset=a, third=bucket, trend=tr, n=len(g), usd_down=sum(g.spot15 < 0),
                                  usd8=g.spot8.median(), usd15=g.spot15.median(), local15=g.local15.median(),
                                  carry15=g.carry15.median(), proxy15=g.proxy15.median(), proxy_up=sum(g.proxy15 > 0)))
    return pd.concat(frames, ignore_index=True), pd.DataFrame(stats)


def holiday_activity():
    hits = []
    for a in ['USDMXN', 'USDZAR']:
        x = ohlc(a).volume
        for m in TURNS:
            d = m + 23 * DAY
            if d not in x.index or x.loc[d] <= 0:
                continue
            last = x.loc[:d-DAY].tail(20)
            assert len(last) == 20 and last.min() > 0
            hits.append(dict(asset=a, date=d, start=last.index[0], pre=last.index[-1], updates=x.loc[d],
                             prior_median=last.median(), ratio=x.loc[d]/last.median()))
    return pd.DataFrame(hits)


def main():
    rates = read_inputs()
    series = {a: price(a) for a in FX}
    p = pd.DataFrame(series).dropna()
    assert p.index[-1] == END and all(q.index[-1] == END for q in series.values())
    live, now = current(p, rates)
    monthly = pd.DataFrame([observation(p, rates, m, now) for m in MONTHS])
    turns = monthly[monthly.planned.dt.month.eq(12)].copy()
    other = monthly[~monthly.planned.dt.month.eq(12)].copy()
    assert len(turns) == 21 and len(other) == 231
    assert np.allclose(turns.lagged, turns.spot15)
    assert list(other.loc[other.gross_abs.le(1.99), 'planned'].dt.strftime('%Y-%m')) == [
        '2018-08', '2018-09', '2018-10', '2018-11']
    # Same common dates. Cross-check against the Federal Reserve noon fixing for both 17 NY legs.
    alt = p.copy()
    for a, code in [('USDMXN', 'MX'), ('USDZAR', 'SF')]:
        alt[a] = h10(code)
    noon = []
    for row in turns.itertuples():
        w = pd.Series({a: getattr(row, 'weight_' + a[3:]) for a in FX})
        local = (alt.loc[row.event] / alt.loc[row.exit15] - 1) * 100
        assert local.notna().all()
        noon.append(w.dot(local))
    turns['noon'] = noon
    save(turns, 'turns')
    save(other.dropna(how='all', axis=1), 'other_months')
    hist, target = note_basket(turns, p, now)
    legs, stats = note_legs(turns, series, live)
    activity = holiday_activity()
    save(activity, 'activity')
    save(stats, 'thirds')
    save(live.reset_index(), 'live')
    write(turns, other, legs, stats, live, activity, hist, target)


if __name__ == '__main__':
    main()
