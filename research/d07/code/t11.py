"""D07 11 · Gold, prior US real yields and the timing of the year-end move.

Run from research/d07 after the shared public inputs, markets and curves.
The December entry determines every primary group, including January alone.
Later marks are sensitivities or outcomes. They never enter the C12 distance.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urlsplit

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests

from common import BRICK, GREY, NAVY, TEAL, finish, fmt, price, publish, record, states, table
from news import headlines
from sources import CACHE, CODE, END, NY, OUTPUT, WORK, verify

RAW = WORK / 't11'
FIELDS = ['Dec', 'ThroughJan', 'Jan']
TITLE = 'Gold into year-end and January by US real yields'
CLOCK = ('GC=F simple returns in %, 2000–25 entries. Dec and ThroughJan start at the last close '
         'strictly before 22 Dec and end at the final December or following January close. '
         'Jan runs from the final December close to the final January close. All states are fixed '
         'at the original entry. US yields, DXY and CFTC releases must predate that close by at '
         'least one calendar day. Event annotations show prior 21 / 63 mark changes in US 10y '
         'real yield, in bp. The 18 Dec 2026 reference is provisional.')
DAY = pd.Timedelta(days=1)


def acquire():
    """Only the pinned public spot and fixed-contract archives are topic-specific."""
    verify()
    RAW.mkdir(parents=True, exist_ok=True)
    manifest = pd.read_csv(CODE / 't11_sources.csv')
    local = manifest[manifest.scope == 'topic']
    assert len(local) == 4
    for row in local.itertuples():
        u = urlsplit(row.url)
        assert u.scheme == 'https' and u.hostname == 'raw.githubusercontent.com'
        assert Path(row.file).name == row.file
        path = RAW / row.file
        if not path.exists():
            reply = requests.get(row.url, timeout=120, allow_redirects=False,
                                 headers={'User-Agent': 'D07-public-research/1.0'})
            if reply.status_code != 200:
                raise ValueError(f'{row.file} HTTP {reply.status_code}')
            assert sha256(reply.content).hexdigest() == row.sha256
            path.write_bytes(reply.content)
            (RAW / (row.file + '.meta')).write_text(json.dumps(dict(
                file=row.file, url=row.url, sha256=row.sha256,
                fetched_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))))
        assert sha256(path.read_bytes()).hexdigest() == row.sha256, row.file

    articles = headlines(r'(?i)gold.*(year.end hedging|lunar new year)', '2019-12-27', '2022-01-21')
    for day, key, phrase in [('2019-12-27', 'dbd9d6bdd83d944e', 'year-end hedging'),
                             ('2022-01-21', '2df1bedb1de6f0f5', 'ramp up purchases for Lunar New Year')]:
        h = articles.loc[articles.article_id.str.startswith(key)]
        assert len(h) == 1 and str(h.iloc[0].publication_day) == day
        assert h.iloc[0].headline_semantics == 'exact_string_from_attributed_metadata'
        assert h.iloc[0].provider == 'reuters' and phrase in h.iloc[0].headline
    return [RAW / f for f in local.file if f.endswith('.parquet')]


def controls(files, gold):
    """Two independent price conventions on the same dates as the nearby series."""
    obj, = json.loads((CACHE / 'Gold.json').read_text())['chart']['result']
    assert obj['meta']['symbol'] == 'GC=F' and obj['meta']['currency'] == 'USD'
    day = pd.to_datetime(obj['timestamp'], unit='s', utc=True).tz_convert(NY)
    data = pd.DataFrame(obj['indicators']['quote'][0], index=day.tz_localize(None).normalize())
    data = data.loc[gold.index]
    np.testing.assert_allclose(data.close, gold, rtol=1e-10)
    data['outside'] = ~data.close.between(data.low, data.high)
    bars = pd.concat([pd.read_parquet(f) for f in files]).sort_values('time')
    t = pd.to_datetime(bars.time, unit='s', utc=True).dt.tz_convert(NY)
    assert t.dt.hour.eq(17).all() and t.dt.minute.eq(0).all()
    bars.index = t.dt.tz_localize(None).dt.normalize() + DAY
    bars = bars[bars.index.weekday < 5].loc[:END]
    spot = bars.close[~bars.index.strftime('%m-%d').isin(['12-25', '01-01'])].dropna()
    assert spot.index.is_unique and spot.gt(0).all()
    assert spot.index[0] == pd.Timestamp('2006-03-20') and spot.index[-1] == pd.Timestamp('2026-12-10')

    # Treat 23:00:00 strictly as the archive's daily label, excluding intraday and roll rows.
    chain = pd.read_csv(RAW / 'GOLD.csv', index_col='DATETIME', parse_dates=['DATETIME'])
    chain = chain[chain.index.strftime('%H:%M:%S').isin(['23:00:00', '21:00:00'])]
    assert chain.index.is_unique
    return data, spot, chain


def april(chain, year, dates):
    """One contract on all three marks. A missing daily label moves the entire set to 21:00."""
    contract = (year + 1) * 10000 + 400
    for hour in [23, 21]:
        stamps = pd.DatetimeIndex(dates) + pd.Timedelta(hours=hour)
        if not stamps.isin(chain.index).all():
            continue
        sample = chain.loc[stamps]
        matches = [sample[k].where(sample[k + '_CONTRACT'] == contract)
                   for k in ['PRICE', 'CARRY', 'FORWARD']]
        selects = pd.concat(matches, axis=1)
        assert selects.nunique(axis=1).eq(1).all()
        marks = selects.max(axis=1).to_numpy()
        assert (marks > 0).all()
        return marks, hour, contract
    raise ValueError(f'No complete April triplet for {year}')


def prior(r, cutoff):
    """Last valuation no later than cutoff. Preserve exact bases and exact yield flats."""
    i = r.index.searchsorted(cutoff, side='right') - 1
    t, y = r.index[i], r.iat[i]
    assert i >= 63 and 0 <= (cutoff - t).days <= 5
    out = {'real_date': t, 'real_pct': y}
    for n, max_gap in [(21, 40), (63, 105)]:
        base = r.index[i - n]
        assert (t - base).days <= max_gap
        out.update({f'real{n}_date': base, f'real{n}_base': r.iat[i - n],
                    f'real{n}_bp': round((y - r.iat[i - n]) * 100, 7)})
    return out


def snapshots(r, mark):
    a = prior(r, mark - DAY)
    assert a['real_date'] < mark
    # The same-date Treasury mark can be later than the GC mark.
    a.update({'same_' + k: v for k, v in prior(r, mark).items()})
    for m in (1, 3):
        t = r.index.asof(a['real_date'] - pd.DateOffset(months=m))
        a[f'cal{m}_date'] = t
        a[f'cal{m}_bp'] = round((a['real_pct'] - r.at[t]) * 100, 7)
    return a


def marks(p, year, month):
    day = pd.Timestamp(year, month, 22)
    pre = p.index[p.index.searchsorted(day) - 1]
    dec = p.index[p.index.searchsorted(day + pd.offsets.MonthBegin()) - 1]
    jan = p.index[p.index.searchsorted(day + pd.offsets.MonthBegin(2)) - 1]
    assert pre < day <= dec < jan and 1 <= (day - pre).days <= 5
    assert (day + pd.offsets.MonthEnd() - dec).days < 5
    assert (day + pd.offsets.MonthEnd(2) - jan).days < 5
    return pre, dec, jan


def returns(q):
    p, d, j = q
    answer = 100 * np.array([d / p - 1, j / p - 1, j / d - 1])
    assert np.isclose((1 + answer[0] / 100) * (1 + answer[2] / 100), 1 + answer[1] / 100)
    return answer


def events(gold, real, raw, spot, chain):
    history = states('Gold', local=True)
    positions = pd.read_csv(OUTPUT / 'positions.csv', parse_dates=['report'])
    available = positions[positions.asset.eq('Gold')].set_index('report').rank_n
    history['rank_n'] = history.report.map(available)
    history['rv20_pct'] = np.log(gold).diff().rolling(20).std() * np.sqrt(252) * 100
    rows = []
    for year in range(2000, 2026):
        pre, dec, jan = dates = marks(gold, year, 12)
        p, d, j = gold.loc[list(dates)]
        x = history.loc[pre].to_dict()
        x.update(year=year, event=pd.Timestamp(year, 12, 22), dec_end=dec, jan_end=jan,
                 dec_level=d, jan_level=j, **snapshots(real, pre))
        x.update(dict(zip(FIELDS, returns([p, d, j]), strict=True)))
        x['context'] = f"{fmt(x['real21_bp'], 1)} / {fmt(x['real63_bp'], 1)} bp"
        for when, dt in zip(['pre', 'dec', 'jan'], dates, strict=True):
            x[f'{when}_volume'] = int(raw.at[dt, 'volume'])
            x[f'{when}_outside'] = raw.at[dt, 'outside']
        for leg, start, stop in [('dec', pre, dec), ('jan', dec, jan), ('full', pre, jan)]:
            path = 100 * (gold.loc[start:stop] / gold.at[start] - 1)
            x.update({f'{leg}_sessions': len(path) - 1, f'{leg}_low': path.min(),
                      f'{leg}_low_date': path.idxmin(), f'{leg}_high': path.max(),
                      f'{leg}_high_date': path.idxmax()})
        for tag, start in [('later_dec', pre), ('first_jan', dec)]:
            date = gold.index[gold.index.get_loc(start) + 1]
            x.update({tag + '_date': date, tag + '_level': gold.at[date],
                      tag + '_to_jan': 100 * (j / gold.at[date] - 1)})
        x.update({'reset_' + k: v for k, v in prior(real, dec - DAY).items()})
        if year >= 2006:
            assert marks(spot, year, 12) == dates
            q = spot.loc[list(dates)].to_numpy()
            assert spot.loc[dec:jan].index[1] == x['first_jan_date']
            first = spot.at[x['first_jan_date']]
            x.update(spot_pre=q[0], spot_dec=q[1], spot_jan=q[2], spot_first_jan=first,
                     spot_first_jan_to_jan=100 * (q[2] / first - 1))
            x.update({'spot_' + k: v for k, v in zip(FIELDS, returns(q), strict=True)})
        if year <= 2023:
            q, hour, contract = april(chain, year, dates)
            x.update(april_contract=contract, april_file_hour=hour, april_pre=q[0],
                     april_dec=q[1], april_jan=q[2])
            x.update({'april_' + k: v for k, v in zip(FIELDS, returns(q), strict=True)})
        rows.append(x)
    ledger = pd.DataFrame(rows)
    assert (ledger.real_date < ledger.pre).all() and (ledger.ydate < ledger.pre).all()
    assert (ledger.released.isna() | (ledger.released < ledger.pre)).all()
    assert (ledger.reset_real_date < ledger.dec_end).all()
    assert ledger.loc[ledger.april_file_hour.eq(21), 'year'].tolist() == [2020, 2021]
    assert ledger.april_ThroughJan.count() == 24 and ledger.spot_ThroughJan.count() == 20
    assert ledger.pre.is_unique and ledger.jan_end.max() <= END
    assert ledger.loc[ledger.real63_bp.eq(0), 'year'].tolist() == [2021]
    assert ledger.real21_bp.ne(0).all()
    return ledger, history


def reference(history, gold, real):
    """Friday's gold state and, separately, Friday's later yield and managed-money report."""
    last = history.loc[END].to_dict()
    last.update(snapshots(real, END))
    p = pd.read_csv(OUTPUT / 'positions.csv', parse_dates=['report', 'released'])
    x = p[p.asset.eq('Gold') & p.released.le(END)].iloc[-1]
    assert last['released'] < x.released == END and x.report == pd.Timestamp('2026-12-16')
    last.update({'late_' + k: x[k] for k in ['report', 'released', 'net', 'pctile', 'rank_n', 'change']})
    y2, dollar = price('US2Y'), price('DXY')
    last.update(late_dxy5=100 * (dollar.at[END] / dollar.iloc[-6] - 1))
    for n in (5, 21):
        last[f'late_y{n}'] = round(100 * y2.diff(n).at[END], 7)
        last[f'next{n}_base'] = gold.iloc[-n]
        last[f'next{n}_date'] = gold.index[-n]
    trailing = gold.pct_change(21).iloc[-252:] * 100
    threshold = gold.iloc[-21] * (1 + (trailing.mean() + trailing.std()) / 100)
    last.update(z21_first=trailing.index[0], z21_mean=trailing.mean(), z21_sd=trailing.std(),
                next_z21_cross=threshold, next_z21_gain=100 * (threshold / gold.at[END] - 1))
    for n in (50, 200):
        last[f'next{n}_cross'] = gold.iloc[-n + 1:].mean()
    prices, yields = gold.loc['2026-12':], real.loc['2026-12':]
    last.update(dec_low_level=prices.min(), dec_low_date=prices.idxmin(),
                dec_high_real=yields.max(), dec_high_real_date=yields.idxmax())
    return pd.Series(last)


def ordinary_months(gold, real):
    """Calendar scale, balanced complete years using only indexed CMT for both lookbacks."""
    rows = []
    for year in range(2004, 2026):
        for m in range(1, 12):
            pre, d, j = dates = marks(gold, year, m)
            prices = gold.loc[list(dates)].to_numpy()
            late, total, month = returns(prices)
            rows.append(dict(pre=pre, month_end=d, next_end=j, level=prices[0],
                             month_level=prices[1], next_level=prices[2], late=late,
                             total=total, next_month=month, **prior(real, pre - DAY)))
    z = pd.DataFrame(rows)
    assert len(z) == 242 and (z.real63_date >= pd.Timestamp('2003-01-02')).all()
    z.to_csv(CODE / 't11_other_months.csv', float_format='%.10g', index=False)
    return z


def ratio(x):
    return f'{int((x > 0).sum())}/{x.count()}'


def cell(x):
    return f'{fmt(x.median())} ({ratio(x)})' if x.count() else '— (0/0)'


def matrix(d):
    """Retain every non-empty crossing, including 2021's zero change."""
    masks = {'All': d.year.notna(), '21 up': d.real21_bp > 0, '21 down': d.real21_bp < 0,
             '63 up': d.real63_bp > 0, '63 down': d.real63_bp < 0, '63 flat': d.real63_bp == 0}
    for first in ('21 up', '21 down'):
        for second in ('63 up', '63 down', '63 flat'):
            masks[first + ' / ' + second] = masks[first] & masks[second]
    rows = []
    for key, mask in masks.items():
        for field in FIELDS:
            x = d.loc[mask, field]
            rows.append(dict(prior_real=key, outcome=field, n=len(x), up=int(x.gt(0).sum()),
                             flat=int(x.eq(0).sum()), down=int(x.lt(0).sum()), mean=x.mean(),
                             median=x.median(), q25=x.quantile(.25), q75=x.quantile(.75),
                             min=x.min(), max=x.max(), entries=' '.join(d.loc[mask, 'year'].astype(str))))
    pd.DataFrame(rows).to_csv(CODE / 't11_rate_splits.csv', index=False, float_format='%.10g')
    return {k: d[m] for k, m in masks.items()}


def stack(values):
    """Small deterministic vertical offsets keep dots distinct at neighbouring returns."""
    slots = []
    for x in values:
        y = next(v for v in [0, .29, -.29, .58, -.58]
                 if all(abs(x - a) > .49 or v != b for a, b in slots))
        slots.append((x, y))
    return np.array([y for _, y in slots])


def plot(groups):
    fig = plt.figure(figsize=(9.6, 5.0))
    ax = fig.add_axes([.236, .183, .56, .59])
    fig.text(.033, .944, 'Gold’s real-yield split opens up in January', fontsize=14, weight='bold')
    fig.text(.033, .875, 'Nearby gold returns (%)   ·   Entry at the last close before 22 Dec, 2000–25'
             '   ·   Each dot is one year', fontsize=9.5, color=GREY)
    ax.set_xlim(-7.4, 16.7)
    ax.set_ylim(0, 7.6)
    ax.set_xticks([-5, 0, 5, 10, 15], ['−5%', '0%', '+5%', '+10%', '+15%'])
    ax.set_yticks([])
    ax.grid(axis='x')
    ax.axvline(0, color='#94a7b0', lw=1)
    ax.spines['bottom'].set_visible(False)
    transform = ax.get_yaxis_transform()
    def put(x, y, text, colour=NAVY, size=9.5, align='left', weight='normal'):
        ax.text(x, y, text, ha=align, va='center', transform=transform,
                fontsize=size, color=colour, weight=weight, clip_on=False)
    for x, label, align in [(-.361, 'Window', 'left'), (-.142, '10y real¹', 'left'),
                            (1.036, 'Median', 'left'), (1.266, 'Up / n', 'right')]:
        put(x, 8.04, label, GREY, 8.5, align, 'bold')
    put(.03, 8.04, 'Ring = 21 down and 63 up (4 years)', GREY, 8.5)
    put(.74, 8.04, 'Bar = median', GREY, 8.5)
    for line in [7.56, 5.05, 2.55, .04]:
        ax.plot([-.362, 1.265], [line] * 2, transform=transform, clip_on=False,
                lw=.8, color='#dbe5e9', zorder=0)
    for base, field, label in [(6.3, 'Dec', 'Late Dec'), (3.8, 'Jan', 'Jan only'),
                                (1.3, 'ThroughJan', 'Through Jan')]:
        put(-.361, base, label, weight='bold')
        for dy, group, colour in [(.54, '63 up', TEAL), (-.54, '63 down', BRICK)]:
            sample = groups[group].sort_values(field)
            vals = sample[field]
            y = base + dy
            offsets = stack(vals)
            med = vals.median()
            put(-.142, y, group, colour, 9)
            put(1.036, y, fmt(med) + '%', colour, 9.5, weight='bold')
            put(1.266, y, ratio(vals), NAVY, 9.5, 'right')
            ax.plot([ax.get_xlim()[0], ax.get_xlim()[1]], [y, y], color='#e7edf0', lw=.65)
            ax.plot([med] * 2, [y - .39, y + .39], color=NAVY, lw=1.9, zorder=3)
            ax.scatter(vals, y + offsets, s=27, color=colour, edgecolor='white',
                       linewidth=.6, alpha=.96, zorder=4)
            if group == '63 up':
                both = sample.real21_bp.lt(0)
                ax.scatter(vals[both], y + offsets[both], s=58, facecolor='none',
                           edgecolor=NAVY, linewidth=.92, zorder=5)
    finish(fig, 11, '¹ US 10y real yield change over 63 marks to the last yield before entry. '
           'The flat year (2021) is omitted. Late Dec and Through Jan end at the last Dec and Jan closes. '
           'Jan only runs from the last Dec close to the last Jan close. GC=F can include rolls.')


def panel(groups, names):
    return table(['Prior US 10y real', 'To Dec-end', 'Through Jan', 'Jan alone'], [
        [name, *(cell(groups[key][k]) for k in FIELDS)] for name, key in names])


def pct(x):
    return fmt(x.median()) + '%'


def dated(x):
    return pd.Timestamp(x).strftime('%d %b %Y').lstrip('0')


def price_table(d):
    rows = []
    for label, prefix in [('2000–23 · April', 'april_'), ('2006–25 · XAUUSD', 'spot_')]:
        matched = d.loc[d[prefix + 'ThroughJan'].notna()]
        for name, sample in [('Up', matched[matched.real63_bp > 0]), ('Down', matched[matched.real63_bp < 0]),
                             ('Flat', matched[matched.real63_bp == 0])]:
            if len(sample):
                rows.append([label, name, cell(sample.ThroughJan), cell(sample[prefix + 'ThroughJan']),
                             cell(sample.Jan), cell(sample[prefix + 'Jan'])])
    return table(['Mark', '63 marks', 'GC to Jan', 'Check to Jan', 'GC Jan only', 'Check Jan only'], rows)


def sensitivity(d):
    good = (d.dec_volume > 0) & ~d.dec_outside
    rows = []
    for label, frame, name in [('Prior 21 marks', d, 'real21_bp'),
                               ('Prior calendar month', d, 'cal1_bp'),
                               ('Prior 63 marks', d, 'real63_bp'),
                               ('Prior three calendar months', d, 'cal3_bp'),
                               ('63 marks to GC date', d, 'same_real63_bp'),
                               ('Prior 63 · CMT only, 2003–25', d[d.year >= 2003], 'real63_bp'),
                               ('Prior 63 · Dec bar checks', d[good], 'real63_bp')]:
        rows.append([label] + [cell(frame.loc[np.sign(frame[name]) == v, 'ThroughJan']) for v in [1, -1, 0]])
    return table(['Real yield change', 'Up', 'Down', 'Flat'], rows)


def detail(d, groups, nearest, t, others):
    up, down, exact = (groups[k] for k in ['63 up', '63 down', '21 down / 63 up'])
    signal = ['21 up / 63 up', '21 up / 63 down', '21 up / 63 flat',
              '21 down / 63 up', '21 down / 63 down']
    nearest_weak = nearest[nearest.rv > 1]
    weak = d[d.ma50.eq(0) & d.ma200.eq(0)]
    assert set(nearest.year) == set(weak.year) == {*range(2011, 2017), 2021}
    assert exact.year.tolist() == [2002, 2008, 2018, 2022]
    assert (exact.w.gt(0) & exact.m.gt(0) & exact.ma50.eq(1)).all()
    assert set(d.loc[d.zm.gt(1), 'year']) == set(exact.year)
    assert d.zm.count() == 25 and 1 > t.zm
    assert t.next_z21_cross > t.next50_cross
    assert t.ma50 == t.ma200 == 0 and t.w < 0 and t.m < 0 and t.rv > 1
    assert t.same_real21_bp < 0 < t.same_real63_bp
    check = d[d.year.eq(2009)].iloc[0]
    assert check.rank_n == 14 and pd.isna(check.pctile)
    assert d.dec_volume.eq(0).sum() == 2 and d.dec_outside.sum() == 4
    loss = up[up.Dec < 0]
    matched = up[up.spot_ThroughJan.notna()]
    updated = [('Original 63 up', up), ('Original 63 down', down),
               ('Original up, late Dec loss', loss),
               ('Original up, late Dec gain', up[up.Dec > 0]),
               ('Updated 63 up', d[d.reset_real63_bp > 0]),
               ('Updated 63 down', d[d.reset_real63_bp < 0])]
    entry_rows = [[label, cell(x.Jan), cell(x.first_jan_to_jan)] for label, x in updated]
    dates = table(['Entry', '21 / 63 bp', 'GC 5 / 21 %', '21 z', 'Late Dec %', 'To Jan %', 'Jan only %'], [
        [str(x.pre.date()), f'{fmt(x.real21_bp, 1)} / {fmt(x.real63_bp, 1)}',
         f'{fmt(x.w)} / {fmt(x.m)}', fmt(x.zm), *(fmt(getattr(x, k)) for k in FIELDS)]
        for x in exact.itertuples()])
    controls_rows = []
    for label, sign in [('Up', 1), ('Down', -1), ('Flat', 0)]:
        season = d[(d.year >= 2004) & (np.sign(d.real63_bp) == sign)]
        benchmark = others[np.sign(others.real63_bp) == sign]
        controls_rows.append([label, cell(season.ThroughJan), cell(benchmark.total),
                              cell(season.Jan), cell(benchmark.next_month)])
    bars = d.set_index('year')
    low = up.loc[up.full_low.idxmin()]
    jan_low = up.loc[up.jan_low.idxmin()]
    lines = [
        '# Gold · Timing, position and contract checks',
        '[Scan](../stands_out.md) · [Entry ledger](t11_events.csv) · [Current marks](t11_targets.csv) · '
        '[Real-yield splits](t11_rate_splits.csv) · [C12 and nearest](t11_states.md) · '
        '[Receipts](t11_sources.csv) · [CFTC release archives](market_sources.csv)',
        '## The entry is still ahead',
        f'- **18 Dec 2026.** GC=F closed at {t.level:,.1f}, below its 50- and 200-mark means '
        f'of {t.mean50:,.1f} and {t.mean200:,.1f}. Five and 21 closes returned '
        f'{fmt(t.w)}% and {fmt(t.m)}%. Annualized 20-day RV was {t.rv20_pct:.1f}%, '
        f'{t.rv:.2f}× its prior-year median. On Monday the 5- and 21-close comparisons turn positive '
        f'above {t.next5_base:,.1f} ({dated(t.next5_date)}) and {t.next21_base:,.1f} '
        f'({dated(t.next21_date)}). Crossing the rolling 50-day mean requires about '
        f'{t.next50_cross:,.1f}. To exceed +1 on the 21-session z-score needs a close above '
        f'roughly {t.next_z21_cross:,.1f} ({fmt(t.next_z21_gain)}% from Friday). The prior 252 '
        f'21-session returns ending {dated(t.z21_first)} through {dated(t.pre)} averaged '
        f'{fmt(t.z21_mean)}%, SD {t.z21_sd:.2f}%.\n'
        f'- **Available for Monday 21 Dec.** Friday’s 10y real yield was {t.same_real_pct:.2f}%, '
        f'{fmt(t.same_real21_bp, 0)} bp from {t.same_real21_base:.2f}% on {dated(t.same_real21_date)} '
        f'and {fmt(t.same_real63_bp, 0)} bp from {t.same_real63_base:.2f}% on {dated(t.same_real63_date)}. '
        f'The US 2y moved {fmt(t.late_y5, 0)} / {fmt(t.late_y21, 0)} bp over 5 / 21 marks. '
        f'DXY rose {t.late_dxy5:.2f}% over five. The 16 Dec CFTC managed-money net released '
        f'18 Dec was +{t.late_net:,.0f} contracts, at percentile {t.late_pctile:.1f} over '
        f'{t.late_rank_n} observations in three years. That leaves room for funds to add to a '
        'moderate net long.\n'
        f'- **At Friday’s gold mark.** Use the previous US date for all controls. The 17 Dec '
        f'10y real move was {fmt(t.real21_bp, 0)} / {fmt(t.real63_bp, 0)} bp. The 14 Dec position '
        f'published 16 Dec was +{t.net:,.0f}, at percentile {t.pctile:.1f}. Only these earlier inputs '
        'enter Friday’s C12 comparison. The 10y real change is a separate split outside that distance.',
        '## Four rate matches, no joint price match',
        'Entry years 2000–25. Use the last observed GC=F close before 22 Dec through the last '
        f'December ({d.dec_sessions.min()}–{d.dec_sessions.max()} sessions) and last following January '
        f'close ({d.full_sessions.min()}–{d.full_sessions.max()}). January alone starts at the last '
        f'December close ({d.jan_sessions.min()}–{d.jan_sessions.max()} sessions). '
        'Returns are simple percentages. Summary cells show the median (higher / n). '
        'Freeze the US 10y real yield trend at the last yield strictly before entry.',
        panel(groups, [(name, name) for name in signal]),
        'No 21-mark change was flat. The only 63-mark flat was 2021. In all four cases matching '
        'the latest rate directions, gold had risen over five and 21 sessions and stood above '
        'its 50-day mean. They were also the only four 21-session z-scores above +1 among '
        f'{d.zm.count()} available readings. Friday’s score was {fmt(t.zm)}. The history offers '
        'no direct comparison for today’s combination of real yields and gold momentum.',
        dates,
        'The seven nearest observations are exactly the entries below both moving averages. '
        f'Six came from 2011–16 and the other from 2021. Their late December median was '
        f'{pct(nearest.Dec)} ({ratio(nearest.Dec)} higher), versus {pct(nearest.ThroughJan)} '
        f'({ratio(nearest.ThroughJan)}) through January. Among those with RV above median, '
        f'{ratio(nearest_weak.Dec)} rose in late December and {ratio(nearest_weak.Jan)} in January alone. '
        'These four came from 2011–15.',
        '## What waiting costs',
        'Both columns end at the final January close. Original groups keep the real-yield trend '
        'from the pre-22 Dec entry. Updated groups recompute over 63 yield marks ending strictly '
        'before the last December gold close. Only the second column of returns allows the full '
        'late-December gain or loss to be observed before entry.',
        table(['US 10y real', 'From final Dec close', 'From first Jan close'], entry_rows),
        f'The contrast narrows after the rate update. On matched 2006–25 dates with the original '
        f'63-mark increase, the first-to-last January return was {pct(matched.first_jan_to_jan)} '
        f'for GC=F ({ratio(matched.first_jan_to_jan)} higher) and {pct(matched.spot_first_jan_to_jan)} '
        f'for NY spot ({ratio(matched.spot_first_jan_to_jan)}). Of the {len(loss)} GC=F late-December '
        f'declines in the rising group, {int(loss.spot_Dec.lt(0).sum())} also fell on spot.',
        f'From the pre-22 Dec close through January, {int((up.full_low <= -2).sum())}/{len(up)} '
        f'of the 63-up windows closed at least 2% below entry at some point, worst '
        f'{fmt(low.full_low)}% on {dated(low.full_low_date)}. Resetting the price base to the last '
        f'December close, the worst interim January loss was {fmt(jan_low.jan_low)}% on '
        f'{dated(jan_low.jan_low_date)}. Close-only data miss intraday extremes.',
        '## Clock and sample sensitivity',
        'GC=F from the last pre-22 Dec close to January’s final close, same 2000–25 entries unless '
        'stated. Calendar changes use the last available yield on or before the one- or three-month '
        'anniversary counted back from the prior yield date. The GC-date row can use a later yield '
        'than was known at the gold mark. Use it only to judge timing sensitivity.',
        sensitivity(d),
        f'With a 63-mark decline, the through-January mean was {fmt(down.ThroughJan.mean())}% despite '
        f'a {pct(down.ThroughJan)} median ({ratio(down.ThroughJan)} higher). The 2007 entry returned '
        f'{fmt(bars.at[2007, "ThroughJan"])}%. In the shorter 2006–25 sample, even the declining '
        'group has a positive median. The frequency of gains separates the groups more consistently '
        'across those samples than the median gap.',
        'For a calendar comparison, take the last GC=F close before the 22nd in each month of 2004–25. '
        'These are complete calendar years with the 63-mark lookback entirely in indexed CMT. '
        '“Total” ends at the next month’s last close. “Next only” starts at the entry month’s last '
        'close. [January–November entries](t11_other_months.csv) overlap at the longer horizon.',
        table(['Prior 63', 'Dec total', 'Other total', 'Jan only', 'Other next only'], controls_rows),
        'The Fed staff’s fitted TIPSPY10 supplies 2000–02 entry states. It is a revisable research '
        'series with no vintage guarantee. Indexed 10y CMT begins in January 2003. '
        'The 2000 gold entry lacks a 200-day mean, annual RV reference and standardized moves. '
        f'Managed-money nets cover {d.net.count()}/{len(d)} entries from 2009. The 15 Dec 2009 '
        f'report, released 18 Dec, had {int(check.rank_n)} confirmed observations, below the '
        f'52-report minimum. Percentiles cover {d.pctile.count()}/{len(d)} entries from 2010.',
        '## Contract and spot checks',
        'GC=F uses unadjusted nearby quotes, so a return may include a roll. The December bar check '
        'excludes zero reported volume at the December endpoint in 2000 and 2002 and closes outside '
        'the vendor high–low in 2003–05 and 2007. These flags concern the leg boundary. They leave '
        'the raw entry and January endpoint unchanged.',
        'Compare identical dates and original real-yield groups. “To Jan” starts at the last close '
        'before 22 Dec. “Jan only” starts at the last December close. Both end at January’s last close.',
        price_table(d),
        f'- **April.** Hold the same following April contract across all three marks in the '
        'pysystemtrade GOLD archive. Use the file’s 23:00 rows, or 21:00 throughout the 2020 and '
        '2021 windows where daily rows are incomplete. These are archive labels with uncertain '
        f'cutoffs. The 2012 entry changes sign from {fmt(bars.at[2012, "ThroughJan"])}% nearby to '
        f'{fmt(bars.at[2012, "april_ThroughJan"])}% in April.\n'
        '- **Spot.** Map OANDA XAUUSD daily bars from the 17:00 NY open to the following NY weekday. '
        'Remove 25 Dec and 1 Jan. Prices run 20 Mar 2006 to 10 Dec 2026. Differences from GC=F include '
        'clock and basis. Spot and nearby January directions agree in '
        f'{int((np.sign(d.Jan) == np.sign(d.spot_Jan)).sum())}/{d.spot_Jan.count()} comparable years.',
        '## Exposure and mechanism',
        f'- I would price a 29 Jan 2027 XAUUSD 100% / 104% call spread after year-end weakness, '
        'struck off spot near the first January close. Limit the debit to one third of the width. '
        'At that price, risk is 1.33% of spot notional for 2.67% maximum net profit before costs. '
        f'No premium observed. Friday’s {t.rv20_pct:.1f}% annualized RV scales to '
        f'{t.rv20_pct * np.sqrt(20 / 252):.1f}% over 20 sessions. The spread could price too rich. '
        f'I would pass if the latest real yield breaks the 1–18 Dec high of {t.dec_high_real:.2f}% '
        f'({dated(t.dec_high_real_date)}) while GC=F closes below {t.dec_low_level:,.1f}, '
        f'the {dated(t.dec_low_date)} closing low.\n'
        '- Reuters attributed a 27 Dec 2019 gain partly to year-end hedging and reported Asian buying '
        'ahead of Lunar New Year on 21 Jan 2022. Public v7 attributed headline IDs start '
        'dbd9d6bdd83d944e and 2df1bedb1de6f0f5. These are plausible flows. The link to the prior '
        'real-yield direction remains unexplained.',
    ]
    (CODE / 't11_gold.md').write_text('\n\n'.join(lines) + '\n')


def main():
    files = acquire()
    gold, real = price('Gold'), price('US10R')
    d, h = events(gold, real, *controls(files, gold))
    target = reference(h, gold, real)
    nearest = record(11, 'Gold', d, target, FIELDS, CLOCK, label='Gold · pre-22 December')
    groups = matrix(d)
    plot(groups)
    detail(d, groups, nearest, target, ordinary_months(gold, real))
    up = groups['63 up']
    assert len(up) == 15 and ratio(up.ThroughJan) == '14/15' and ratio(up.Jan) == '13/15'
    rows = [('All', 'All'), ('21 up', '21 up'), ('21 down', '21 down'),
            ('63 up', '63 up'), ('63 down', '63 down'), ('63 flat · 2021', '63 flat'),
            ('21 down / 63 up', '21 down / 63 up')]
    headline = (f'With US 10y real yields up over the preceding 63 marks, nearby gold gained '
                f'{ratio(up.ThroughJan)} from the last close before 22 Dec to the final January close '
                f'in 2000–25, median {pct(up.ThroughJan)}.')
    caveat = ('All four 21-down / 63-up yield matches had 21-session gold z above +1. '
              f'Friday’s was {fmt(target.zm)}. Nearby quotes can include roll gaps.')
    body = (
        '**Prefer January upside on year-end weakness.** After a 63-mark rise in real yields, '
        f'gold rose {ratio(up.first_jan_to_jan)} from January’s first close to its last, '
        f'median {pct(up.first_jan_to_jan)}.\n\n'
        f'For Monday’s entry the 18 Dec 2026 US 10y real yield was {target.same_real_pct:.2f}%, '
        f'{fmt(target.same_real21_bp, 0)} / {fmt(target.same_real63_bp, 0)} bp over one / three months '
        '(21 / 63 marks). All four rate matches had a 21-session gold z-score above +1. '
        f'Friday’s was {fmt(target.zm)}. Monday would need a {target.next_z21_gain:.1f}% rally '
        f'to match. Gold sat below both moving averages. In the seven nearest setups, gold rose '
        f'{ratio(nearest.Dec)} by December-end and {ratio(nearest.ThroughJan)} through January. '
        'Six came from 2011–16.\n\n'
        'GC=F medians in % (higher / n), 2000–25. Start at the last close before 22 Dec and end '
        'at the final December or following January close. January alone starts at December-end. '
        'Freeze yields at the last mark strictly before entry.\n\n'
        f'{panel(groups, rows)}\n\n'
        'Reuters reported year-end hedging on 27 Dec 2019 and Asian buying ahead of Lunar New Year '
        'on 21 Jan 2022. The yield link is unclear. '
        '[Positioning, entry timing and roll checks](code/t11_gold.md) · [Sources](code/t11_sources.csv)')
    publish(11, TITLE, body, headline, len(up), caveat, ['Gold', 'US10R'],
            wanted=['A uniform spot close before March 2006, real-time 10y TIPS vintages for '
                    '2000–02 and a live January option spread quote.'])


if __name__ == '__main__':
    main()
