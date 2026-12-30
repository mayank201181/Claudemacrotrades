"""USDINR after rupee rallies and reported RBI liquidity deficits. Run after markets.py."""
from hashlib import sha1, sha256
from io import BytesIO
import json
import re
from urllib.parse import unquote
from zipfile import ZipFile

import numpy as np
import pandas as pd

from common import BRICK, GREY, NAVY, TEAL, chart, finish, fmt, price, publish, record, states, table
from sources import CACHE, CODE, END, fetch, read_git, verify

TOPIC = '06'
TITLE = 'India · Reserve rebuilding after rupee rallies'
D08 = '590753c4ef3c796014085b8ae2d3c936c4069d47'
WEEK = pd.Timedelta(days=7)
LIMIT = 200_000
FIELDS = ['+20 %', '+60 %', 'RV20 %', 'RV60 %']
RBI = ('https://raw.githubusercontent.com/imsovikde/rbi-regulatory-archive-1991-2026/'
       '6cbe73bc2837691c20b4d2bcf648e7839908bc26/data/Press-Releases/')


def cache(name):
    return CACHE / ('t06_' + name)


def load(name):
    return json.loads(cache(name).read_bytes())


def seed(name, path):
    row, = [r for r in load('manifest.json')['series'] if r['file'] == path]
    assert sha256(cache(name).read_bytes()).hexdigest() == row['sha256']
    s = pd.read_csv(cache(name), index_col='date', parse_dates=['date']).value
    assert s.index.is_unique and s.index.is_monotonic_increasing and len(s) == row['rows']
    assert s.index[-1] == pd.Timestamp(row['end'])
    return s


def archive():
    """Follow D08 topic 11's dated RBI tree and line-F extraction, with a WSS calendar."""
    verify()
    src = pd.read_csv(CODE / 't06_sources.csv').set_index('file', verify_integrity=True)
    for name, r in src.iterrows():
        fetch((name, r.url, r.sha256))
    for y in range(2013, END.year + 1):
        with ZipFile(CACHE / f'tff{y}.zip') as z:
            names = {s.split(',', 1)[0] for s in z.read(z.namelist()[0]).decode('latin1').splitlines()}
            assert not any(re.search(r'\bINR\b|RUPEE|\bINDIAN?\b', k, flags=re.I) for k in names)
    res = seed('res.csv', 'rbi/wss/reserves.csv')
    liq = seed('liq.csv', 'rbi/mmo/net_liquidity.csv')
    years = {y['name']: y['git_url'] for y in load('rbi_index.json')}
    weekly, daily = [], []
    used = set()
    for year in range(2013, END.year + 1):
        assert src.at[f't06_{year}.json', 'url'] == years[str(year)]
        tree = load(f'{year}.json')
        assert not tree['truncated']
        for obj in tree['tree']:
            f = obj['path']
            if '_Press-Release_' not in f:
                continue
            stamp, _, code, title = f[:-3].split('_', 3)
            release = pd.Timestamp(stamp)
            if release > END:
                continue
            file = f'rbi{code}.md'
            text = None
            if 't06_' + file in src.index:
                blob = cache(file).read_bytes()
                assert sha1(f'blob {len(blob)}\0'.encode() + blob).hexdigest() == obj['sha']
                assert unquote(src.at['t06_' + file, 'url']) == RBI + str(year) + '/' + f
                text = blob.decode().split('PAGE 1 -->', 1)[1]
                used.add('t06_' + file)
            if 'weekly statistical supplement' in title.lower() and 'extract' in title.lower():
                obs = release - WEEK
                assert obs.weekday() == 4
                if text:
                    # Column 2 is total USD millions. Column 1 is INR crore.
                    amount = float(re.search(r'1 Total Reserves\|\d+\|(\d+)\|', text)[1])
                    if obs in res:
                        assert amount == res.at[obs]
                    res.at[obs] = amount
                weekly.append((release, obs, code, res.at[obs]))
            elif 'money market oper' in title.lower() and release >= liq.index[0]:
                stamp = re.sub('.*?as (?:on|at) ', '', title.split(' (')[0], flags=re.I)
                obs = pd.to_datetime(stamp, format='%B %d, %Y')
                if obs < liq.index[0]:
                    continue
                assert obs < release <= obs + WEEK
                if text:
                    assert text.count('Net liquidity injected (outstanding including') == 1
                    section = text.split('outstanding including')[1].split('RESERVE POSITION')[0]
                    amount = float(re.findall(r'[-+]?\d[\d,]+[.]\d{1,2}', section)[-1].replace(',', ''))
                    if obs in liq:
                        assert amount == liq.at[obs]
                    liq.at[obs] = amount
                daily.append((release, obs, code, liq.at[obs]))
    assert used == {n for n in src.index if n.endswith('.md')}
    w = pd.DataFrame(weekly, columns=['event', 'week', 'wss_id', 'usd_m']).sort_values('week')
    assert pd.DatetimeIndex(w.week).equals(pd.date_range(res.index[0], res.index[-1], freq='W-FRI'))
    w['rises'] = w.usd_m.diff().gt(0).rolling(6).sum()
    w.loc[w.index[:6], 'rises'] = np.nan
    d = pd.DataFrame(daily, columns=['event', 'balance_day', 'mmo_id', 'crore']).sort_values('balance_day')
    assert pd.DatetimeIndex(d.balance_day).equals(liq.sort_index().index)
    # When weekend balances arrive together, only the latest balance is the new state.
    d = d.sort_values(['event', 'balance_day']).drop_duplicates('event', keep='last')
    assert d.balance_day.is_monotonic_increasing
    return w.set_index('event'), d.set_index('event')


def exclusions():
    def prior(name):
        raw = read_git(D08, f'research/d08/code/t11_{name}.csv')
        return pd.read_csv(BytesIO(raw), parse_dates=['event'])
    auctions, ledger = prior('auctions'), prior('events')
    q = auctions.loc[auctions.qualifies]
    dates = pd.DatetimeIndex(q.event)
    assert set(ledger.event).issubset(dates) and dates.is_unique
    assert len(dates) == 41 and ledger.event.nunique() == 39
    return dates, set(q.prior_id.astype(int))


def reactions(x, calendar, state):
    """Use one observed start for each release and every comparable date."""
    i = x.index.searchsorted(calendar.index)
    assert (i > 0).all() and (i < len(x)).all()
    pre = state.iloc[i - 1].reset_index(drop=True)
    out = pd.concat([calendar.reset_index(), pre], axis=1)
    out['entry'] = x.index[i]
    out['spot'] = x.to_numpy()[i]
    assert (out.pre < out.event).all() and (out.event <= out.entry).all()
    assert (out.entry - out.event).dt.days.max() <= 4
    changes = np.log(x).diff()
    for h in (20, 60):
        out[f'exit{h}'] = x.index.to_series().shift(-h).iloc[i].to_numpy()
        out[f'+{h} %'] = (100 * (x.shift(-h) / x - 1)).iloc[i].to_numpy()
        vol = changes.rolling(h).std().shift(-h) * np.sqrt(252) * 100
        out[f'RV{h} %'] = vol.iloc[i].to_numpy()
    return out


def scan():
    w, d = archive()
    old, prior_ids = exclusions()
    x = price('USDINR')
    s = states('USDINR', local=True)
    high = x.rolling(63).max()
    fall = x.div(high).sub(1).mul(100)
    crosses = fall[(fall <= -2) & (fall.shift() > -2)].loc['2013':]
    # First Friday on/after the crossing establishes the base. Count six full
    # changes AFTER it. Do not re-use its six reserve weeks for another test.
    candidates = []
    last_week = pd.Timestamp('1900-01-01')
    for day, change in crosses.items():
        if day <= last_week:
            continue
        base = day + pd.Timedelta(days=(4 - day.weekday()) % 7)
        last_week = base + 6 * WEEK
        through = last_week + WEEK
        if through > END:
            break
        mark = w.loc[through]
        assert mark.week == base + 6 * WEEK
        candidates.append(dict(cross=day, drawdown=change, high63=high.at[day], cross_spot=x.at[day],
                               first_friday=base, event=through, rises=int(mark.rises),
                               wss_id=mark.wss_id, meets_rule=mark.rises >= 4))
    candidates = pd.DataFrame(candidates)
    candidates['repeat'] = candidates.event.isin(old) | candidates.cross.isin(old)
    candidates.to_csv(CODE / 't06_crossings.csv', index=False, float_format='%.8g')
    w = w.loc['2013-02-22':].copy()
    w = w.join(candidates.set_index('event').drop(columns=['rises', 'wss_id', 'repeat']))
    w = w.join(d.reindex(w.index, method='ffill', tolerance=pd.Timedelta(days=6)))
    a = reactions(x, w, s)
    a = a[~(a.event.isin(old) | a.entry.isin(old) | a.cross.isin(old))]
    rally = a[a.meets_rule.eq(True)].copy()
    rally['context'] = rally.rises.astype(int).astype(str) + '/6 rises'
    d['opening'] = d.crore.gt(LIMIT) & d.crore.shift().le(LIMIT)
    b = reactions(x, d, s)
    b['repeat'] = b.event.isin(old) | b.entry.isin(old) | b.mmo_id.astype(int).isin(prior_ids)
    b.loc[b.opening, ['event', 'balance_day', 'mmo_id', 'crore', 'entry', 'repeat']].to_csv(
        CODE / 't06_deficits.csv', index=False)
    liquid = b[~b.repeat].copy()
    # Some NY holidays send two releases to one fix. Count that fix once in the base.
    liquid = liquid.drop_duplicates('entry', keep='last')
    funding = b[b.opening & ~b.repeat].copy()
    assert funding.entry.is_unique and set(funding.entry).issubset(set(liquid.entry))
    funding['context'] = funding.crore.map(lambda v: f'₹{v / 1e5:.2f}tn deficit')
    return x, s, candidates, rally, a, funding, liquid, d


def paths(x, funding, liquid):
    """Only the deficit path. Recalculate the available base n at every horizon."""
    series = []
    for frame in (funding, liquid):
        i = x.index.get_indexer(frame.entry)
        assert (i >= 0).all()
        steps = i[:, None] + np.arange(61)
        series.append(100 * (np.r_[x, np.nan][np.minimum(steps, len(x))] / x.to_numpy()[i, None] - 1))
    a, b = series
    stats = pd.DataFrame({'mark': np.arange(61), 'n': np.isfinite(a).sum(0), 'median': np.nanmedian(a, axis=0),
                          'base_n': np.isfinite(b).sum(0), 'base_median': np.nanmedian(b, axis=0)})
    stats.to_csv(CODE / 't06_path.csv', index=False, float_format='%.9g')
    for n in [20, 60]:
        for y, z in zip((a, b), (funding, liquid), strict=True):
            np.testing.assert_allclose(y[:, n], z[f'+{n} %'], equal_nan=True)
    fig, ax = chart('USDINR after a fresh liquidity deficit above ₹2 lakh crore',
                    'First NY mark on or after RBI release → next 60 observed marks  ·  Change in %  ·  Higher = weaker rupee',
                    height=4.35)
    ax.axhline(0, lw=.8, color=GREY)
    ax.axvline(20, lw=.7, color=GREY, ls=':')
    ax.plot(stats.mark, a.T, color=TEAL, alpha=.16, lw=.9)
    ax.plot(stats.mark, stats.base_median, color=BRICK, lw=2, label='All release dates')
    ax.plot(stats.mark, stats['median'], color=TEAL, lw=2.5, label=f'Deficit openings (n={len(funding)})')
    ax.set_xlim(0, 60)
    ax.set_xticks(list(range(0, 61, 10)), ['Start', '+10', '+20', '+30', '+40', '+50', '+60'])
    ax.set_ylabel('USDINR change (%)')
    ax.legend(loc='upper left', fontsize=9)
    finish(fig, TOPIC, f'Medians. RBI daily reports from Apr 2022 to 21 Dec 2026, excluding D08 repeats. '
           f'Base n={stats.base_n[20]} at +20 and {stats.base_n[60]} at +60. '
           'Faint lines show individual episodes. All six start in Dec 2023–Feb 2024 and their returns overlap.')


def main():
    x, s, candidates, rally, a, funding, b, d = scan()
    assert rally.entry.is_unique and rally.w.ne(0).all()
    assert rally.crore.notna().sum() == 2 and not rally.crore.gt(LIMIT).any()
    assert len(funding) == 6 and funding.event.min() == pd.Timestamp('2023-12-19')
    assert funding.event.max() == pd.Timestamp('2024-02-22')
    assert candidates.iloc[-1].event == pd.Timestamp('2026-12-11') and candidates.iloc[-1].rises == 1
    assert candidates.repeat.sum() == 1 and d.opening.sum() - len(funding) == 9
    assert d.index[-1] == pd.Timestamp('2026-12-21') and d.crore.iloc[-1] > LIMIT
    assert s.net.isna().all()
    paths(x, funding, b)
    common = (' First USDINR mark on or after publication → 20th / 60th subsequent mark. '
              'Simple returns and annualised sample SD of the intervening daily log changes × √252, both in %. '
              'Pre-state through the last mark strictly before release, using US 2y and no INR TFF contract. '
              'H.10 NY noon through 18 Dec 2026, then the last Yahoo minute before 17:00 NY. '
              'D08 qualifying auction repeats excluded throughout. Reference as of 22 Dec 2026.')
    record(TOPIC, 'USDINR', rally, s.iloc[-1], FIELDS,
           'First 2% decline from a rolling 63-mark high. From the first Friday on or after crossing, '
           'at least four increases in total USD reserves in six full weeks. No reuse of those six weeks. '
           'Event is the following Friday’s RBI publication. Base is every eligible weekly release '
           'from 22 Feb 2013 to 18 Dec 2026.' + common, label='Rupee rally and reserve rebuilding', base=a)
    record(TOPIC, 'USDINR', funding, s.iloc[-1], FIELDS,
           'First RBI Money Market Operations release with outstanding net injection above ₹200,000 crore '
           'after a reading at or below that threshold. Base is every distinct eligible entry from the '
           '11 Apr 2022–21 Dec 2026 reports. Keep the latest balance when several arrive together.' + common,
           label='New banking liquidity deficits', base=b)
    up, down = rally[rally.w > 0], rally[rally.w < 0]

    def med(df, key):
        return fmt(df[key].median(), signed=not key.startswith('RV'))

    def line(label, df):
        return [label, f"{df[FIELDS[0]].count()} / {df[FIELDS[1]].count()}", *[med(df, k) for k in FIELDS]]

    rows = [line('Rebuilding', rally), line('↳ Prior 5 marks up', up), line('↳ Prior 5 marks down', down),
            line('All weekly releases', a), line('New deficit', funding), line('All daily releases', b)]
    body = f"""**The October rally failed the reserve condition.** USDINR crossed 2% below its rolling 63-mark high on 21 Oct. Total USD reserves rose in only one of the next six full Friday weeks from 23 Oct to 4 Dec, published 11 Dec. Valuation can move reserves without intervention.

From the first NY mark on or after publication to the next 20 / 60 marks. Medians in %, RV annualised from log changes. Weekly releases from Feb 2013 and daily liquidity reports from Apr 2022 through 22 Dec 2026. Prices use H.10 noon then Yahoo on 21–22 Dec. Prior moves end before publication.

{table(['USDINR', 'n 20 / 60', *FIELDS], rows)}

[Rebuilding](code/t06_crossings.csv) requires ≥4 rises in six weeks from the first Friday on or after the crossing. No reuse of those six weeks. Only two qualifying releases have liquidity coverage and neither had a deficit above ₹2 lakh crore. The [separate deficit path](code/t06_path.csv) starts when RBI’s reported net injection first exceeds that threshold. [D08](https://github.com/mayank201181/Claudemacrotrades/blob/{D08}/research/d08/code/t11_auctions.csv) removes one crossing and [nine deficit openings](code/t06_deficits.csv), including 17 Dec. The six left all overlap in Dec 2023–Feb 2024."""
    headline = (f'After a ≥2% USDINR fall and reserves rising in ≥4 of 6 weeks, median USDINR from the '
                f'first NY mark on or after confirmation to +20 marks was {med(rally, FIELDS[0])}% '
                f'and to +60 was {med(rally, FIELDS[1])}%.')
    base_rate = (f'All eligible weekly RBI releases from Feb 2013 through Dec 2026, same start. '
                 f'+20 {med(a, FIELDS[0])}% (n={a[FIELDS[0]].count()}) and '
                 f'+60 {med(a, FIELDS[1])}% (n={a[FIELDS[1]].count()}).')
    publish(TOPIC, TITLE, body, headline, len(rally),
            'Reserves include valuation. Only two episodes have daily liquidity coverage, neither above ₹2 lakh crore.',
            ['USDINR', 'RBI total reserves', 'RBI net liquidity injection'], base_rate=base_rate,
            why_rejected=(f'The larger 20-mark USD rebound did not persist. At +60 the median was '
                          f'{med(rally, FIELDS[1])}% (n={len(rally)}) against '
                          f'{med(a, FIELDS[1])}% on all weekly releases (n={a[FIELDS[1]].count()}).'))


if __name__ == '__main__':
    main()
