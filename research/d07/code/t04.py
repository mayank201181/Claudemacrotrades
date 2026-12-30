"""D07 #04. Descriptive CFTC tails by prior price direction. Run after markets.py.

Three clocks are kept separate. The event is the actual position date, the C12
features stop at the preceding observed close, and the public-date check waits
until the first session strictly after the release. No signal is assumed known
at the position-date close. All raw reports are stored outside the repository.
"""
from datetime import datetime, timezone
from hashlib import sha256
import html
import json
from pathlib import Path
import re

import matplotlib.pyplot as plt
from matplotlib.colors import to_rgb
from matplotlib.patches import Rectangle
import numpy as np
import pandas as pd
import requests

from common import (NAVY, TEAL, BRICK, GREY, finish, fmt, price, publish, record,
                    states, table)
from sources import CACHE, CODE, END, OUTPUT, WORK

FOLDER = WORK / 't04'
ROOT = 'https://www.cftc.gov/'
SCHEDULE = ROOT + 'MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm'
ARCHIVE = ROOT + 'sites/default/files/files/dea/cotarchives/2026/futures/'
SNAPS = pd.to_datetime(['2026-12-08', '2026-12-14', '2026-12-16'])
PREVIOUS = pd.to_datetime(['2026-12-01', '2026-12-08', '2026-12-14'])
RELEASES = pd.to_datetime(['2026-12-11', '2026-12-16', '2026-12-18'])
NAMES = dict(NDX='Nasdaq-100', DXY='DXY', EURUSD='EUR', USDJPY='JPY',
             GBPUSD='GBP', USDMXN='MXN', WTI='WTI', Brent='Brent', Gold='Gold')
CONTRACTS = dict(zip(NAMES, ('209742', '098662', '099741', '097741', '096742',
                             '095741', '067651', '06765T', '088691'), strict=True))
CATEGORIES = {'financial': tuple(NAMES)[:6], 'petroleum': ('WTI', 'Brent'), 'other': ('Gold',)}
FIRST = pd.Timestamp('2011-01-04')  # first full calendar year after the TFF backfill
WEEKS = (1, 2, 4)
OUTCOMES = [f'+{w}w %' for w in WEEKS]
TAILS = {'Low': '≤5', 'High': '≥95'}
DAY = pd.Timedelta(days=1)


def fetch(name, url):
    """Keep immutable retrieval receipts. On replay validate selected fields as well."""
    assert url.startswith(ROOT) and Path(name).name == name
    path, receipt = FOLDER / name, FOLDER / (name + '.meta')
    if not path.exists():
        response = requests.get(url, timeout=90, allow_redirects=False,
                                headers={'User-Agent': 'D07-public-research/1.0'})
        if response.status_code != 200:
            raise ValueError(f'{url} returned {response.status_code}')
        path.write_bytes(response.content)
        receipt.write_text(json.dumps({
            'file': name, 'url': url, 'sha256': sha256(response.content).hexdigest(),
            'fetched_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'last_modified_utc': response.headers.get('Last-Modified', '')}))
    pin = json.loads(receipt.read_text())
    assert pin['url'] == url and pin['sha256'] == sha256(path.read_bytes()).hexdigest()
    return path.read_text(encoding='latin1'), pin


def dated_fields(report, cat, d, prev, publish_date):
    """Cross-check the CFTC's as-of, prior observation and posted date in each issue."""
    day = r'(December \d{1,2}, 2026)'
    label = ('Futures Only Positions as of ' if cat == 'financial' else 'Futures Only, ')
    def find_dates(pattern):
        return {pd.Timestamp(v) for v in re.findall(pattern + day, report)}
    assert find_dates(label) == {d}
    assert find_dates(r'Changes(?: in Commitments)? from:\s+') == {prev}
    assert find_dates('Updated ') == {publish_date}


def contracts(report, cat, code):
    """Return long, short and both changes. Spreads are not counted."""
    if cat == 'financial':
        s = report.split(f'CFTC Code #{code}')
        assert len(s) == 2
        body = s[1].split('Percent of Open Interest', 1)[0]
        level = body.split('Positions', 1)[1].strip().splitlines()[0]
        delta = body.strip().splitlines()[-1]
    else:
        s = report.split('Code-' + code)
        assert len(s) == 2
        body = s[1].split('Changes in Commitments from:')
        level = re.search(r'All\s+:(.+)', body[0])[1]
        delta = body[1].splitlines()[1]
    def pair(line):
        # Both layouts put netting legs at offset 6 when including disaggregated OI.
        fields = line.replace(',', '').replace(':', ' ').split()
        assert len(fields) == 14
        return int(fields[6]), int(fields[7])
    return *pair(level), *pair(delta)


def audit(p):
    """Check current contracts directly against weekly tables, including the new clock."""
    FOLDER.mkdir(parents=True, exist_ok=True)
    page, pin = fetch('schedule.htm', SCHEDULE)
    plain = ' '.join(re.sub('<[^>]+>', ' ', html.unescape(page)).split())
    assert '3:30 p.m. Eastern time' in plain
    assert 'Wednesday report will include data from the previous Monday' in plain
    assert 'Friday report will include data from the previous Wednesday' in plain
    assert '2026 Release Schedule Month Dates December 04 11 16 18 23 30' in plain
    history, special = fetch('special.htm', ROOT + 'MarketReports/CommitmentsofTraders/'
                             'HistoricalSpecialAnnouncements/index.htm')
    txt = ' '.join(re.sub('<[^>]+>', ' ', html.unescape(history)).split())
    assert 'December 3, 2010: The CFTC is publishing the historical Traders in Financial Futures' in txt
    assert 'May 5, 2023: The respective Consolidated Reports combine their associated e-micro' in txt
    assert 'Nasdaq100 (20974+)' in txt
    receipts, snapshots = [pin, special], []
    for d, prev, posted in zip(SNAPS, PREVIOUS, RELEASES, strict=True):
        for cat, assets in CATEGORIES.items():
            name = f'{cat}_lf{d:%m%d%y}.htm'
            report, pin = fetch(name, ARCHIVE + name)
            dated_fields(report, cat, d, prev, posted)
            receipts.append(dict(pin, position=d, previous=prev, posted=posted))
            for asset in assets:
                code = CONTRACTS[asset]
                long, short, dl, ds = contracts(report, cat, code)
                series = p.loc[p.asset.eq(asset)].set_index('report')
                row = series.loc[d]
                assert row.contract == code and row.released == posted and row.net == long - short
                assert series.at[prev, 'net'] == row.net - dl + ds
                snapshots.append(dict(market=NAMES[asset], code=code, position=d, previous=prev,
                                      posted=posted, long=long, short=short, net=row.net,
                                      long_change=dl, short_change=ds, percentile=row.pctile,
                                      rank_n=row.rank_n, issue=name))
            if cat == 'financial' and d == SNAPS[-1]:
                total = contracts(report, cat, '20974+')
    assert len(snapshots) == 27
    # Alternate Nasdaq universe. Compare the current reading against its own history.
    # The annual ZIPs and their URLs are pinned in market_sources.csv by sources.py.
    rows = []
    for year in range(2023, 2027):
        data = pd.read_csv(CACHE / f'tff{year}.zip', encoding='latin1', dtype=str,
                           usecols=['CFTC_Contract_Market_Code', 'As_of_Date_In_Form_YYMMDD',
                                    'Lev_Money_Positions_Long_All', 'Lev_Money_Positions_Short_All',
                                    'FutOnly_or_Combined'])
        data = data[data.CFTC_Contract_Market_Code.str.strip().eq('20974+')]
        assert data.FutOnly_or_Combined.str.strip().eq('FutOnly').all()
        data.index = pd.to_datetime(data.As_of_Date_In_Form_YYMMDD.str.strip(), format='%y%m%d')
        rows.append(data.Lev_Money_Positions_Long_All.astype(float) -
                    data.Lev_Money_Positions_Short_All.astype(float))
    x = pd.concat(rows).sort_index().loc[:SNAPS[-1]]
    assert x.index.is_unique and x.at[SNAPS[-1]] == total[0] - total[1]
    # The consolidated table changes by one more contract than its displayed
    # net levels imply. Only the outright levels enter this ancillary rank.
    assert total[2] - total[3] - (x.at[SNAPS[-1]] - x.at[SNAPS[1]]) == 1
    x = x.loc[(x.index > SNAPS[-1] - pd.DateOffset(years=3)) & (x.index != SNAPS[1])]
    assert len(x) == 157
    rank = 100 * (x.lt(x.iloc[-1]).sum() + .5*x.eq(x.iloc[-1]).sum()) / len(x)
    snapshots.append(dict(market='Nasdaq-100 consolidated', code='20974+', position=SNAPS[-1],
                          previous=SNAPS[1], posted=RELEASES[-1], long=total[0], short=total[1],
                          net=int(x.iloc[-1]), long_change=total[2], short_change=total[3],
                          percentile=rank, rank_n=len(x), issue='financial_lf121626.htm'))
    receipt = CODE / 't04_sources.csv'
    sheet = pd.DataFrame(receipts)
    if receipt.exists():
        old = pd.read_csv(receipt)
        assert old.url.tolist() == sheet.url.tolist()
        if old.sha256.tolist() != sheet.sha256.tolist():
            print('CFTC files changed. See the parsed field checks and frozen snapshot.')
    else:
        sheet.to_csv(receipt, index=False, date_format='%Y-%m-%d')
    result = pd.DataFrame(snapshots).to_csv(index=False, float_format='%.6f', date_format='%Y-%m-%d')
    pin = CODE / 't04_reports.csv'
    if pin.exists():
        assert pin.read_text() == result, 'December CFTC values changed'
    else:
        pin.write_text(result)
    return rank


def tail(q):
    return 'Low' if q <= 5 else 'High' if q >= 95 else 'Inside'


def direction(change):
    if pd.isna(change):
        return 'Unavailable'
    return 'Rose' if change > 0 else 'Fell' if change < 0 else 'Flat'


def panel(asset, p):
    """Weekly selection and independent rank check over a full 3-year observation window."""
    g = p[p.asset.eq(asset)].sort_values('report').set_index('report')
    assert g.index.is_unique and g.released.is_monotonic_increasing
    assert g.index[-3:].equals(SNAPS) and not g.index.isin([pd.Timestamp('2026-12-15')]).any()
    assert (g.released > g.index).all() and g.released.max() == END
    # Exactly 157 weekly observations in each complete three-calendar-year interval here.
    # The Brent contract started late and was missing several early observations.
    full = g.loc[(g.index >= FIRST) & g.rank_n.eq(157)].copy()
    assert full.index.min() == (pd.Timestamp('2015-02-10') if asset == 'Brent' else FIRST)
    assert (full.index.to_series().diff().dropna().dt.days <= 10).all()
    assert full.pctile.between(0, 100).all()
    assert full.index[:-1].to_period('W').is_unique
    assert (full.index[-2:].to_period('W')[0] == full.index[-2:].to_period('W')[1])
    # Validate on the published panel wherever the (pre-backfill) start is observable.
    # The supplementary 2009–10 Gold clock is incomplete. Require three
    # uninterrupted years of C12 weekly observations for this cross-check.
    start = max(g.index[0], pd.Timestamp("2010-07-20"))
    usable = g.index >= start + pd.DateOffset(years=3)
    for d in g.index[usable].intersection(full.index):
        left = g.index.searchsorted(d - pd.DateOffset(years=3), side='right')
        values = g.net.iloc[left:g.index.get_loc(d) + 1].to_numpy()
        if d == SNAPS[-1]:
            values = np.delete(values, -2)  # Wednesday supersedes Monday within the week
        rank = (np.sum(values < values[-1]) + .5*np.sum(values == values[-1])) * 100 / len(values)
        assert len(values) == 157 and abs(rank - full.at[d, 'pctile']) < 1e-6
    full['tail'] = full.pctile.map(tail)
    # Number of consecutive weeks at this tail, even if price trend changes mid-run.
    # Compare each of the replacement-week reports to 8 December, not to each other.
    prior, length, periods = 'Inside', 0, []
    for d, label in full['tail'].items():
        count = (length + 1 if prior == label else 1) if label != 'Inside' else 0
        periods.append(count)
        if d != SNAPS[1]:
            prior, length = label, count
    full['run_week'] = periods
    return full


def marks(asset, positions):
    """No filled origin. Calendar endpoints roll back at most four days, never past END."""
    x = price(asset)
    if asset in ('USDJPY', 'USDMXN'):
        x = 1 / x
    state = states(asset, px=x)
    assert x.index[-1] == END
    def close(day):
        if pd.isna(day) or day > END:
            return pd.NaT
        i = x.index.searchsorted(day, side='right') - 1
        if i < 0 or (day - x.index[i]).days > 4:
            return pd.NaT
        return x.index[i]
    def move(a, b):
        if pd.isna(a) or pd.isna(b) or x.at[a] <= 0 or x.at[b] <= 0:
            return np.nan
        assert a < b <= END
        return (x.at[b] / x.at[a] - 1) * 100
    results = []
    # For each active tail also retain a trend-matched middle-rank comparison.
    active = positions['tail'].iloc[-1] != 'Inside'
    interest = positions[active | positions['tail'].ne('Inside') | positions.index.isin(SNAPS)]
    for d, r in interest.iterrows():
        if d not in x.index:
            assert d == pd.Timestamp('2012-10-30') and r['tail'] == 'Inside'
            continue
        assert x.at[d] > 0
        pre = close(d - DAY)
        v = state.loc[pre].to_dict()
        assert pd.notna(pre) and v['released'] <= pre < d < r.released
        assert v['report'] < v['released'] and v['ydate'] <= pre
        start, start_at = close(pre - 28*DAY), close(d - 28*DAY)
        trend, through = move(start, pre), move(start_at, d)
        # Keep the ex-post event label separate from the latest public CFTC state.
        v.update(event=d, event_weekday=d.day_name(), origin=x.at[d], event_net=r.net,
                 event_rank=r.pctile, rank_n=r.rank_n, posted=r.released, code=r.contract,
                 tail=r['tail'], run_week=r.run_week, pos_age_days=(pre - v['report']).days,
                 pre4_start=start, pre4_pct=trend, prior=direction(trend),
                 at4_start=start_at, at4_pct=through, through=direction(through),
                 context=f"{direction(trend).lower()} · p{r.pctile:.2f} · week {r.run_week}")
        i = x.index.searchsorted(r.released, side='right')
        entry = x.index[i] if i < len(x) else pd.NaT
        assert pd.isna(entry) or r.released < entry <= r.released + 5*DAY
        v['post_entry'] = entry
        v['to_post_pct'] = move(d, entry)
        for w, name in zip(WEEKS, OUTCOMES, strict=True):
            endpoint = close(d + 7*w*DAY)
            post_end = close(entry + 7*w*DAY)
            v[f'end_{w}w'] = endpoint
            v[name] = move(d, endpoint)
            v[f'post_end_{w}w'] = post_end
            v[f'post_{w}w_pct'] = move(entry, post_end)
        results.append(v)
    output = pd.DataFrame(results)
    target = output.loc[output.event.eq(SNAPS[-1])].iloc[0]
    assert target.pre == pd.Timestamp('2026-12-15') and target.report == SNAPS[0]
    assert target.pre4_start == pd.Timestamp('2026-11-17')
    assert target[OUTCOMES].isna().all()
    observed = output[output[OUTCOMES].notna().any(axis=1)].copy()
    history = observed[observed['tail'].ne('Inside')].copy()
    history['episode'] = history.event.dt.to_period('W').dt.start_time - 7*(history.run_week-1)*DAY
    assert history.event.max() <= END - DAY*7
    assert (history[OUTCOMES].notna().all(axis=1) | (history.event > END - DAY*28)).all()
    assert history[['w', 'm', 'ma50', 'ma200', 'rv', 'net', 'pctile', 'change',
                    'y5', 'y21']].notna().all().all()
    assert history.prior.isin(['Rose', 'Fell']).all()
    assert history.through.isin(['Rose', 'Fell']).all()
    middle = observed[observed['tail'].eq('Inside') & observed.prior.eq(target.prior)]
    return history, target, middle


def med(data, col):
    values = data[col].dropna()
    return f'{fmt(values.median())} ({len(values)})'


def path(data, keys=OUTCOMES):
    counts = data[list(keys)].count()
    if counts.nunique() == 1:
        return ' / '.join(fmt(data[key].median()) for key in keys) + f' ({counts.iloc[0]})'
    return ' / '.join(med(data, k) for k in keys)


def bucket(data, side, trend, key='prior'):
    return data[data['tail'].eq(side) & data[key].eq(trend)]


def intervals(data, key):
    v = data[key].dropna()
    return ' to '.join(fmt(v.quantile(q)) for q in (.25, .75)) + f' ({len(v)})'


def plot(data, targets):
    """Show all requested horizons and denominators without pooling the two tails."""
    fig = plt.figure(figsize=(11.25, 6.55))
    ax = fig.add_axes([.031, .129, .95, .735])
    ax.set_xlim(-1.47, 12.60)
    ax.set_ylim(-.03, 9.93)
    ax.axis('off')
    eur = bucket(data['EURUSD'], 'Low', 'Fell')[OUTCOMES[-1]].dropna()
    fig.text(.034, .964, f'EUR fell in {eur.lt(0).sum()} of {len(eur)} four-week windows '
             'after a decline and a low positioning rank', fontsize=14.0, weight='bold', va='top')
    fig.text(.035, .905, 'Median moves in % from the CFTC position date. '
             'Counts below each move include repeat observations. '
             'Outlines mark the two 16 Dec setups.', fontsize=9.55, color=GREY, va='top')
    groups = [('Low', 'Fell'), ('Low', 'Rose'), ('High', 'Fell'), ('High', 'Rose')]
    for group, (side, trend) in enumerate(groups):
        left = group * 3.185
        ax.text(left + 1.5, 9.62, f'Rank {TAILS[side]}   ·   price {trend.lower()}',
                weight='bold', size=10.5, va='center', ha='center', color=NAVY)
        for j, weeks in enumerate(WEEKS):
            ax.text(left + j + .50, 9.14, f'+{weeks}w', size=9.2, color=GREY,
                    va='center', ha='center')
        for i, (asset, name) in enumerate(NAMES.items()):
            bottom = 8 - i
            if group == 0:
                ax.text(-.14, bottom+.5, name, va='center', ha='right', size=10, weight='bold')
            sample = bucket(data[asset], side, trend)
            current = targets[asset]
            match = side == current['tail'] and trend == current.prior
            for j, col in enumerate(OUTCOMES):
                values = sample[col].dropna()
                assert len(values)
                value = values.median()
                intensity = min(abs(value) / 3.25, 1)
                base = np.array(to_rgb(TEAL if value >= 0 else BRICK))
                light = np.array(to_rgb('#f1f4f6'))
                bg = light + intensity * (base - light)
                fg = 'white' if intensity >= .68 else NAVY
                x = left + j
                ax.add_patch(Rectangle((x+.013, bottom+.024), .974, .952,
                                       facecolor=bg, edgecolor='none'))
                ax.text(x+.50, bottom+.65, fmt(value), color=fg, size=9.7,
                        va='center', ha='center', weight='bold' if match else 'normal')
                ax.text(x+.50, bottom+.274, f'n={len(values)}', color=fg, size=7.8,
                        va='center', ha='center')
            if match:
                ax.add_patch(Rectangle((left+.01, bottom+.022), 2.98, .956,
                                       facecolor='none', edgecolor=NAVY, linewidth=1.7))
    fig.text(.035, .100, 'Price trend covers 28 calendar days to the preceding close. '
             'Returns run 7, 14 or 28 days from the actual Tuesday or holiday Monday close.',
             color=GREY, fontsize=8.55, va='center')
    finish(fig, 4, '4 Jan 2011 through 18 Dec 2026, Brent from 10 Feb 2015. '
           'Closed endpoints roll back up to four days. Ranks became public later. '
           'FX rises mean a stronger named currency. Nearby commodities include roll gaps.')


def details(data, targets, middle, broad):
    """Compact tables for direction, repeat weeks, date sensitivity and the release lag."""
    all_events = pd.concat(data.values(), ignore_index=True)
    tue = all_events.event_weekday.eq('Tuesday')
    assert all_events.event_weekday[~tue].eq('Monday').all()
    rolled = [int((all_events[f'end_{w}w'] - all_events.event).dt.days.lt(7*w).sum()) for w in WEEKS]
    live = []
    for a, target in targets.items():
        side, event_trend = target['tail'], target.prior
        if side == 'Inside':
            continue
        group = bucket(data[a], side, event_trend)
        assert group.event_weekday.eq('Tuesday').all()
        for label, g in [(f'Rank {TAILS[side]}', group),
                         (f'Rank {TAILS[side]}, week {target.run_week}', group[group.run_week.eq(target.run_week)]),
                         ('5 < rank < 95', middle[a])]:
            v = g[OUTCOMES[-1]].dropna()
            live.append([NAMES[a], label, path(g), f'{(v < 0).sum()}/{len(v)}', intervals(g, OUTCOMES[-1]),
                         path(g, ['post_1w_pct', 'post_2w_pct', 'post_4w_pct'])])
    intro = f"""# 04 · CFTC crowding, trend and publication lag

[Scan](../stands_out.md) · [State splits and nearest observations](t04_states.md) · [Event ledger](t04_events.csv) · [December reports](t04_reports.csv) · [Report sources](t04_sources.csv) · [Market sources](market_sources.csv)

## The two extremes as of the 18 December 2026 New York close

Both underlyings fell from 17 November to 15 December, the close before the 16 December positions. Each row conditions on a four-week decline ending at the **preceding** close. Median % changes run 7, 14 and 28 calendar days from the indicated entry. Counts in parentheses apply to every horizon unless printed separately. The last column waits for the first observed session **strictly after** the public release date. All tail rows here start from Tuesday observations. The middle-rank comparison uses all available observation dates with the same prior price direction.

{table(['Market', 'Weekly rank or run', 'Position close +1 / 2 / 4w', 'Down at 4w', '4w middle 50%', 'After release +1 / 2 / 4w'], live)}

The CFTC posted the 8, 14 and 16 December 2026 snapshots on 11, 16 and 18 December, respectively. Its [schedule]({SCHEDULE}) now pairs Monday positions with Wednesday releases and Wednesday positions with Friday releases at 15:30 New York. The three dated futures-only reports for 16 December all show changes from 14 December. There was no 15 December observation. The latest data available that Tuesday covered 8 December. With one reading per week, the 16 December snapshot replaces 14 December in the rank and run length.

## What followed every extreme by prior price direction

The first column of outcomes starts at the **actual position-date close**. Each price trend runs from 28 calendar days before the preceding close to that close. The last three columns show the number of distinct runs represented among completed four-week returns, what happened four weeks after a first extreme in a run, and the four-week move starting one session after release across all such reports. A run lasts while the same contract remains in the same tail in successive weeks, even if the price trend changes. A new run can still overlap an earlier return window.

"""
    summary, alternative = [], []
    for asset, hist in data.items():
        for side in TAILS:
            for direction_name in ('Fell', 'Rose'):
                g = bucket(hist, side, direction_name)
                h = bucket(hist, side, direction_name, 'through')
                v = g[OUTCOMES[-1]].dropna()
                episodes = g.loc[g[OUTCOMES[-1]].notna(), 'episode'].nunique()
                exact = g[g.event_weekday.eq('Tuesday')].copy()
                for w, col in zip(WEEKS, OUTCOMES, strict=True):
                    exact.loc[exact[f'end_{w}w'] != exact.event + 7*w*DAY, col] = np.nan
                identity = [NAMES[asset], TAILS[side], direction_name]
                summary.append(identity + [path(g), f'{(v > 0).sum()}/{len(v)}', episodes,
                                           med(g[g.run_week.eq(1)], OUTCOMES[-1]), med(g, 'post_4w_pct')])
                alternative.append(identity + [path(exact), path(h)])
    main = table(['Market', 'Rank', 'Prior 4w', 'Position +1 / 2 / 4w', 'Up at 4w',
                  'Runs at 4w', 'First week +4w', 'After release +4w'], summary)
    variants = table(['Market', 'Rank', 'Price', 'Exact Tuesdays +1 / 2 / 4w',
                      'Trend through position close +1 / 2 / 4w'], alternative)
    notes = f"""

## Check the date convention

The first set below takes Tuesday origins with exact Tuesday endpoints 7, 14 or 28 days later and preserves the preceding-close trend. The second keeps the full sample and instead measures price direction over the 28 calendar days **through** the position close. Both show median % moves from the position close with n.

{variants}

## Reading the ledger

- The sample begins 4 January 2011, the first full year after the [CFTC released the historical TFF files](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm). Brent first has a full three years on 10 February 2015. Data stop 18 December 2026. The last mature weekly origins are 8 December for one week, 1 December for two and 17 November for four.
- Among {len(all_events):,} market observations with a one-week return, {tue.sum():,} were Tuesdays and {(~tue).sum()} were holiday Mondays. No extreme lacks an origin. The Nasdaq-100 middle group omits 30 October 2012, which has no cash close. If a lookback start or forward endpoint falls on a closed day, the last close up to four days earlier applies. The forward rule affected {rolled[0]}, {rolled[1]} and {rolled[2]} market observations at one, two and four weeks. No endpoint after the cutoff is used.
- The first six markets use TFF leveraged funds. The last three use disaggregated managed money. Net is futures-only longs less shorts. The rank is 100 × (count below + half the ties) / 157 over (position date minus three calendar years, position date]. CFTC release dates follow the reconstructed C12 publication calendar, also used as a proxy for managed money. Historical revisions and delays limit first-print precision.
- The DXY series uses the venue daily mark. The [hourly comparison](t06_spreads.md#new-york-clocks) supports treating it as earlier than the 15:30 NY CFTC release. Standard states therefore use only reports and US 2y controls through the prior day.
- Nasdaq uses CME Mini 209742 against the cash index for consistency. The CFTC [announced on 5 May 2023](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm) that the broader 20974+ report includes e-micros. Its 16 December 2026 rank also clears the threshold at p{broad:.2f} of 157. Its printed net change exceeds the change between displayed levels by one contract. Only levels enter the rank. DXY is the ICE dollar contract against its cash index. FX returns are dollars per unit of currency, including reciprocal USDJPY and USDMXN. Commodities use nearby unadjusted futures with roll gaps. Brent refers to NYMEX Last Day 06765T. ICE Brent positioning can differ.
- In [the ledger](t04_events.csv), `event_rank` is the eventual print for `event`, released on `posted`. `report`, `released`, `net` and `pctile` describe the earlier print available by `pre`. Its age is `pos_age_days`, including stale observations through reporting gaps. `episode` is the Monday of the run's opening week. `pre4_pct` and `at4_pct` refer to the preceding-close and position-close trends. `post_entry` is the first trading date after publication.
- The [state tables](t04_states.md) rank seven earlier cases per contract and tail against the 15 December close. They use only the prior C12 state. A reference under an inactive tail is a comparison for the same price setup.
"""
    (CODE / 't04_trend.md').write_text(intro + main + notes)


def main():
    positions = pd.read_csv(OUTPUT / 'positions.csv', parse_dates=['report', 'released'],
                            dtype={'contract': str})
    broad = audit(positions)
    data, targets, middle, rows = {}, {}, {}, []
    for asset, name in NAMES.items():
        weekly = panel(asset, positions)
        hist, current, benchmark = marks(asset, weekly)
        data[asset], targets[asset], middle[asset] = hist, current, benchmark
        ranks = []
        for d in SNAPS:
            q = weekly.at[d, 'pctile']
            ranks.append(f'{q:.2f}' if tail(q) == 'Inside' else f'**{q:.2f}**')
        comparisons = []
        for side, cutoff in TAILS.items():
            sample = hist[hist['tail'].eq(side)]
            subset = sample[sample.prior.eq(current.prior)]
            comparisons.append(med(subset, OUTCOMES[-1]))
            window = ('Position close to +7/14/28 calendar days, prior close on holidays. '
                      'Price direction covers 28 days to the close before the position date. '
                      'Event p is the later print. Net and rank use the last public report.')
            near = record(4, asset, sample, current, OUTCOMES, window, label=f'{name} · rank {cutoff}')
            assert len(near) == 7
        rows.append([name, *ranks, fmt(current.event_net/1000, 2), fmt(current.pre4_pct), *comparisons])
    assert {k: v['tail'] for k, v in targets.items() if v['tail'] != 'Inside'} == {
        'EURUSD': 'Low', 'NDX': 'High'}
    details(data, targets, middle, broad)
    plot(data, targets)
    eur = bucket(data['EURUSD'], 'Low', 'Fell')
    eq = bucket(data['NDX'], 'High', 'Fell')[OUTCOMES[-1]].dropna()
    move = eur[OUTCOMES[-1]].dropna()
    n, down = len(move), move.lt(0).sum()
    runs = eur.loc[move.index, 'episode'].nunique()
    third = eur.loc[eur.run_week.eq(3), OUTCOMES[-1]].dropna()
    third_after = eur.loc[eur.run_week.eq(3), 'post_4w_pct'].dropna()
    assert targets['EURUSD'].run_week == 3
    base = middle['EURUSD'][OUTCOMES[-1]].dropna()
    after = eur.post_4w_pct.dropna()
    title = 'CFTC crowding extremes'
    summary = table(['Market', '8 Dec', '14 Dec', '16 Dec', 'Net k', 'Prior %', '≤5 → 4w', '≥95 → 4w'], rows)
    body = f"""
**Week three is sensitive to entry.** After a four-week fall and a bottom-5% EUR net, EURUSD fell in {down}/{n} Tuesday-to-Tuesday four-week windows across {runs} runs. The median was {fmt(move.median())}% versus {fmt(base.median())}% for middle ranks ({len(base)}). On the third consecutive low rank, as now, the median was {fmt(third.median())}% ({len(third)}) versus {fmt(third_after.median())}% from the next session’s close after publication to 28 days later ({len(third_after)}). After a decline and a top-5% Nasdaq Mini net, the index rose in {eq.gt(0).sum()}/{len(eq)} four-week windows.

**No 15 Dec report.** The latest public snapshot that Tuesday was 8 Dec. The [CFTC]({SCHEDULE}) released 14 and 16 Dec positions on 16 and 18 Dec respectively. Bold percentiles flag extremes among 157 weekly nets over three years. Wednesday replaces Monday in that week’s rank.

{summary}

Net k is 16 Dec in thousands of contracts. Prior % runs 17 Nov to 15 Dec. Positive FX means a stronger named currency. Final columns show median 28-day moves in % (n) from the position close, usually Tuesday, matching the row’s four-week trend to the preceding close. From the first session after publication, the EUR median over 28 days was {fmt(after.median())}% ({len(after)}). [Timing and splits](code/t04_trend.md) · [Reports](code/t04_sources.csv)
"""
    headline = (f'EURUSD fell in {down}/{n} four-week windows from the Tuesday position close after '
                f'a bottom-5% EUR net and prior four-week decline, median {fmt(move.median())}%.')
    caveat = (f'{runs} runs. Week three, as now, had a {fmt(third.median())}% median ({len(third)}). '
              f'After publication, {fmt(third_after.median())}% ({len(third_after)}). No 15 December report.')
    publish(4, title, body, headline, n, caveat, list(NAMES),
            wanted=['CFTC first-print timestamps for historical corrections and delays. '
                    'The Brent contract is NYMEX Last Day, with no direct ICE Brent book in these reports.'])


if __name__ == '__main__':
    main()
