"""D08 T07. Run python code/t07.py after shared sources and markets.

Only dates, policy rates and provenance come from the earlier public D05 ledger.
Rebuild both outcome series. Separate majority-implied Reuters medians, Reuters
poll titles and calendar-based surprises. All downloads stay outside the checkout.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pyreadr
import requests

import common as c
import markets
import news
from sources import CACHE, CODE, END, NY, PINS, WORK, read_git, verify

DIR = WORK / 't07'
D05 = '5c360926425611cf7117ed200e3d19459bcc9025'
TOPIC = '07'
TITLE = 'Bank of Thailand · Wed 23 Dec, 15:00 SGT'
FX, Y = 'USDTHB', 'TH2Y'
OUT = ['D0', '+5']
EMERGENCY = pd.Timestamp('2020-03-20')
TREND = ['AA', 'AB', 'BA', 'BB']


def acquire():
    verify()
    DIR.mkdir(exist_ok=True)
    local = {'bot_events.csv': (D05, 'research/d05/code/bot_events.csv'),
             'published_polls.csv': (PINS['c03'], 'research/c03/code/published_polls.csv')}
    for r in pd.read_csv(CODE / 't07_sources.csv').itertuples():
        assert Path(r.file).name == r.file
        p = DIR / r.file
        if r.file in local:
            rev, path = local[r.file]
            assert r.url == f'https://github.com/mayank201181/Claudemacrotrades/blob/{rev}/{path}'
            blob = read_git(rev, path)
        else:
            assert re.match(r'https://raw\.githubusercontent\.com/[^/]+/[^/]+/[0-9a-f]{40}/', r.url)
            if p.exists():
                blob = p.read_bytes()
            else:
                req = requests.get(r.url, timeout=120, allow_redirects=False)
                assert req.status_code == 200, (r.file, req.status_code)
                blob = req.content
        assert sha256(blob).hexdigest() == r.sha256, r.file
        if not p.exists() or r.file in local:
            p.write_bytes(blob)

    # Scan contract names only. Missing THB/Thai government debt is not zero net.
    files = sorted(CACHE.glob('tff20[12][0-9].zip'))
    assert len(files) == 17
    for f in files:
        with ZipFile(f) as z:
            assert not any(re.search(rb'(?i)Thai|\bTHB\b|BAHT', s.split(b',')[0])
                           for s in z.read(z.namelist()[0]).splitlines())


def poll_and_clock():
    data = json.loads((DIR / 'survey_20261221.json').read_text())
    row, = [x for x in data['items'] if x['id'] == 'jin10:20261221080606839800']
    assert (row['source'] == 'jin10' and row['published_at'] == '2026-12-21T08:06:06+08:00'
            and pd.Timestamp(data['generated_at']) < pd.Timestamp('2026-12-21T22:00Z'))
    assert '路透调查：21位经济学家中有19位预计，泰国央行将在12月23日的利率决议中维持基准利率在1%不变' in row['summary']
    ev = json.loads((DIR / 'calendar.json').read_text())['events']
    nxt, = [r for r in ev if r['id'] == '1001654286001']
    assert (nxt['country'] == 'TH' and nxt['ticker'] == 'ECONOMICS:THINTR'
            and nxt['date'] == '2026-12-23T07:00:00.000Z' and nxt['forecast'] == 1
            and nxt['actual'] is None)


def decisions():
    # Read only D05 metadata. Carry no D05 event outcomes or prices into this scan.
    cols = ['date', 'prior', 'actual', 'unscheduled', 'release_utc', 'decision_bp',
            'c03_expect', 'c03_gap_bp', 'c03_vintage', 'expect', 'gap_bp', 'basis',
            'calendar_file', 'quote_source', 'quote_locator']
    d = pd.read_csv(DIR / 'bot_events.csv', usecols=cols, parse_dates=['date']).set_index('date')
    assert d.index.is_unique and d.index.is_monotonic_increasing
    assert len(d) == 126 and d.index[d.unscheduled == 1].tolist() == [EMERGENCY]
    assert d.actual.iloc[-1] == 1 and d.prior[1:].eq(d.actual.shift()[1:]).all()
    assert d.decision_bp.eq(((d.actual - d.prior) * 100).round()).all()
    assert d.gap_bp.equals(((d.actual - d.expect) * 100).round())
    assert d.gap_bp.value_counts().to_dict() == {-25: 10, 0: 103, 25: 4}
    assert d.loc[d.c03_expect.notna(), 'c03_vintage'].value_counts().to_dict() == {
        'retrospective': 114, 'pre_release': 3}
    assert d.index[d.c03_expect.notna() & d.c03_expect.ne(d.expect)].strftime('%Y-%m-%d').tolist() == [
        '2011-03-09', '2011-08-24', '2014-12-17']
    assert d.c03_gap_bp.lt(0).equals(d.gap_bp.lt(0)) and d.c03_expect.count() == 117
    lower = d[d.gap_bp.lt(0)]
    assert lower.decision_bp.eq(-25).all() and lower.prior.eq(lower.expect).all()
    assert d.loc[EMERGENCY, 'release_utc'] == '2020-03-20T14:20:00Z'

    # Require a specific meeting, panel and a strict majority at a single level.
    stories = json.loads((DIR / 'survey_20220926.json').read_text())
    sep, = (t for k, t in stories.items() if k.startswith('Thai central bank to go for another modest'))
    assert '22 of 25 economists expect rates to rise to 1.00% on Sept. 28' in sep
    assert 'BENGALURU, Sept 26 (Reuters)' in sep
    for day, phrase in [
        ('20251215', '据路透调查：27位经济学家中有26位表示，预计泰国央行将在12月17日将其关键利率下调至1.25%'),
        ('20260223', '路透调查：27位经济学家中有21位表示，泰国央行将于2月25日维持其基准利率在1.25%不变'),
        ('20260622', '据路透调查：所有28位经济学家均表示，泰国央行将在6月24日会议上维持利率在1.00%不变')]:
        assert phrase in (DIR / f'survey_{day}.txt').read_text()
    p = pd.read_csv(DIR / 'published_polls.csv').query("event == 'TH_BOT'").iloc[0]
    assert p.provider == 'Reuters' and p.local_date == '2026-10-28' and p.consensus == 1
    assert '26 of 26' in p.locator and p.published_day == '2026-10-26'
    d['poll_type'], d['poll_at'], d['locator'], d['count'] = '', '', '', ''
    d['reuters'] = np.nan
    for date, at, n, level, loc in [
        ('2022-09-28', '2022-09-26', '22/25', 1., 'Reuters Sept 26, survey_20220926.json'),
        ('2025-12-17', '2025-12-15', '26/27', 1.25, 'FastBull 3821532_100_1'),
        ('2026-02-25', '2026-02-23', '21/27', 1.25, 'Jin10 20260223090623154800'),
        ('2026-06-24', '2026-06-22', '28/28', 1., 'Jin10 20260622132637109800'),
        (p.local_date, p.published_day, '26/26', p.consensus, 'C03 published_polls.csv TH_BOT')]:
        d.loc[date, ['poll_type', 'poll_at', 'locator', 'count', 'reuters']] = [
            'Panel', at, loc, n, level]
    # These explicit Reuters poll headlines call for no change but give no counts.
    # Read early Reuters archive bytes as plain text only. Never unpickle them.
    titles = []
    for at, ref in [('2013-08-20', 'USBRE97J07C20130820'), ('2015-03-10', 'USKBN0M509G20150309')]:
        day = at.replace('-', '')
        text = (DIR / f'wire{day}.txt').read_text(encoding='ascii', errors='replace')
        pos = text.index('-id' + ref)
        assert day in text[pos:pos+110] and re.search(
            r'Thai central bank seen holding .+? on Wednesday: Reuters poll', text[pos:pos+190])
        titles.append((pd.Timestamp(at), ref, 1))
    h = news.headlines(r'Thai central bank seen .*: Reuters poll', '2017-01-01', '2021-12-31')
    h = h[h.provider.eq('reuters') & h.headline_semantics.str.startswith('exact_string')]
    assert len(h) == 6 and h.headline.str.contains('keeping key rate steady|holding').all()
    for r in h.itertuples():
        titles.append((pd.Timestamp(r.publication_day), 'wires.zip ' + r.article_id, 2))
    d['headline_call'] = np.nan
    for at, loc, lag in titles:
        date = at + pd.Timedelta(days=lag)
        assert date in d.index and d.at[date, 'poll_type'] == ''
        d.loc[date, ['poll_type', 'poll_at', 'locator', 'headline_call']] = [
            'Title', str(at.date()), loc, d.at[date, 'prior']]
    d['poll_gap_bp'] = (100 * (d.actual - d.reuters)).round()
    d['title_gap_bp'] = (100 * (d.actual - d.headline_call)).round()
    assert d.poll_gap_bp.count() == 5 and d.title_gap_bp.count() == 8
    assert d.poll_gap_bp.dropna().eq(d.loc[d.reuters.notna(), 'gap_bp']).all()
    assert d.title_gap_bp.dropna().eq(d.loc[d.headline_call.notna(), 'gap_bp']).all()
    return d


def spot():
    # OANDA's daily timestamp is the preceding 17 NY open, not its close date.
    bars = pd.concat([pd.read_parquet(DIR / f'thb{y}.parquet', columns=['time', 'close'])
                      for y in (2000, 2010, 2020)])
    t = pd.to_datetime(bars.time, unit='s', utc=True).dt.tz_convert(NY)
    assert t.dt.hour.eq(17).all() and t.dt.minute.eq(0).all()
    x = pd.Series(bars.close.to_numpy(), index=t.dt.tz_localize(None).dt.normalize()
                  + pd.Timedelta(days=1))
    x = x[(x.index.weekday < 5) & ~x.index.strftime('%m%d').isin(['0101', '1225'])]
    tail = markets.yahoo(FX)
    ix = x.index.intersection(tail.index)
    assert len(ix) == 16 and (x[ix] / tail[ix] - 1).abs().max() < .0016
    x = pd.concat([x.loc[:'2026-12-01'], tail.loc['2026-12-02':]])
    assert x.loc['2026-12':].index.equals(pd.bdate_range('2026-12-01', END))
    assert markets.final_minute(FX)[1] == '16:59' and round(x.iloc[-1], 2) == 34.15
    return x


def local_yields():
    def panel(years):
        data = pyreadr.read_r(str(DIR / f'bonds_{years}y.rds'))[None]
        sel = data.Name.str.lower().eq(f'thailand_{years}yr')
        y = data.loc[sel].set_index('date')[f'Bond_{years}Yr']
        y.index = pd.to_datetime(y.index)
        assert y.index.is_unique and y.index.is_monotonic_increasing and y.notna().all()
        return y

    # Country weekdays can include carried holiday values. Retain SET sessions.
    obj = json.loads((DIR / 'set_hist').read_text())
    assert obj['key'] == 'SET' and obj['sv'] == 1
    day = pd.Timestamp(obj['d0']) + pd.to_timedelta(np.cumsum([0, *obj['dd']]), unit='D')
    sessions = pd.Series(obj['c'], index=day).dropna().index
    all_days = panel(2)
    clean = all_days.reindex(sessions.intersection(all_days.index))
    assert clean.index[-1] == pd.Timestamp('2021-10-29')
    assert len(sessions[(sessions >= '2010-01-01') & (sessions <= clean.index[-1])]
               .difference(clean.index)) == 0
    # Timing audit only. Do not use 10y returns or levels to fill 2y gaps.
    other = pd.read_csv(DIR / 'th10.csv')
    independent = pd.Series(other.iloc[:, 1].values,
                            index=pd.to_datetime(other.iloc[:, 0], format='%m/%d/%Y'))
    long = panel(10)
    ix = long.index.intersection(independent.index).intersection(sessions)
    a, b = long[ix].diff(), independent[ix].diff()
    same, lag, lead = [a.corr(b.shift(k)) for k in (0, 1, -1)]
    assert same > max(lag, lead) and len(ix) == 1413
    check = (f'{len(ix)-1:,} common changes in the accompanying Thai 10y and a separate '
             f'Investing.com archive from {ix.min().date()} to {ix.max().date()} correlate '
             f'{same:.2f} on the same date and {lag:.2f} / {lead:.2f} against the preceding / '
             'following move. This checks the file dates only. The 2y fixing time and precise '
             'benchmark remain unverified.')
    # 2010 has long stale stretches. Discard it both for outcomes and warm-up.
    early = clean.loc['2010']
    unchanged = early.diff().dropna().eq(0)
    longest = early.groupby(early.ne(early.shift()).cumsum()).size().max()
    assert unchanged.sum() == 147 and longest == 32
    check += (f' We drop 2010 from rates and their lookbacks. {unchanged.sum()} of '
              f'{len(unchanged)} moves were zero, including a run of {longest} identical marks.')
    return clean.loc['2011':], all_days.loc['2011':], check


def reactions(d, x, asset):
    """Common base is the last close strictly before the release.

    The exceptional Friday evening local decision came after Thai trading ended.
    Never silently roll a missing decision day to a later quote.
    """
    post = pd.Series(d.index, index=d.index)
    if asset == Y:
        post.at[EMERGENCY] = pd.Timestamp('2020-03-23')
    post = post[post.isin(x.index)]
    i = x.index.get_indexer(post)
    assert (i > 0).all() and (i+5 < len(x)).all()
    vals = x.to_numpy()
    start, day, one, end = vals[i-1], vals[i], vals[i+1], vals[i+5]

    def move(after, before):
        return 100 * (after - before if asset == Y else after / before - 1)

    return pd.DataFrame({'pre': x.index[i-1], 'day0': x.index[i], 'day1': x.index[i+1],
                         'end5': x.index[i+5],
                         'D0': move(day, start), '+5': move(end, start),
                         '+1': move(one, start), 'after_D0': move(end, day),
                         'after_D1': move(end, one)}, index=post.index).round(9)


def setup(d, x, y, asset):
    local = asset == Y
    s = c.states(asset, px=x, kind='yield' if local else 'price',
                 y2=y if local else None, local=local)
    if not local:
        # Preserve domestic 2y splits over the historical overlap as well.
        domestic = c.states(asset, px=x, y2=y, local=False)
        for col in ('y5', 'y21', 'ydate'):
            s['thai_' + col] = domestic[col]
        s.loc[s.index > y.index[-1], ['thai_y5', 'thai_y21']] = np.nan
        s.loc[s.index > y.index[-1], 'thai_ydate'] = pd.NaT
    r = reactions(d, x, asset).join(d).join(s.drop(columns='pre'), on='pre')
    state = r[['w', 'm', 'ma50', 'ma200', 'y5', 'y21', 'rv', 'zw', 'zm']]
    assert state.loc['2012-03':].notna().all().all()
    if not local:
        assert state.notna().all().all()
    assert pd.to_datetime(r.loc[r.poll_type.ne(''), 'poll_at']).le(
        r.loc[r.poll_type.ne(''), 'pre']).all()
    assert r[['net', 'pctile', 'change']].isna().all().all()
    r['trend'] = np.where(r.ma50.eq(1), 'A', 'B') + np.where(r.ma200.eq(1), 'A', 'B')
    r.loc[r.ma200.isna() | r.ma50.isna(), 'trend'] = 'Short history'
    r['context'] = [f'{basis} {c.fmt(bp, 0)} bp' if pd.notna(bp) else 'No forecast'
                    for basis, bp in zip(r.poll_type.replace('', 'Proxy'), r.gap_bp)]
    r = r.rename_axis('event').reset_index().set_index('event', drop=False)
    return r.drop(index=EMERGENCY), s.iloc[-1]


def groups(frame):
    # These are separate views. The broad calendar overlaps the Reuters samples.
    for basis, field in [('Reuters panel', 'poll_gap_bp'), ('Reuters hold title', 'title_gap_bp'),
                         ('Adjusted calendar', 'gap_bp')]:
        val = frame[field]
        for call, mask in [('Lower', val < 0), ('Inline', val == 0), ('Higher', val > 0)]:
            yield basis, call, frame.loc[mask]


def cells(df, digits=2):
    return f"{c.fmt(df.D0.median(), digits)} / {c.fmt(df['+5'].median(), digits)} ({len(df)})"


def register(frames, targets):
    views = []
    for asset, label, window in [
        (FX, FX + ' · 17 NY',
         'USDTHB % from the preceding 17 NY close to the decision date and fifth subsequent FX '
         'close, 13 Jan 2010 through 28 Oct 2026. US 2y control. Reference 21 Dec 2026.'),
        (Y, 'Thai 2y · historical reference only',
         'Yield bp from the previous SET session to the decision date and fifth subsequent SET '
         'session, 12 Jan 2011 to 29 Sep 2021. Thai 2y control. Lookbacks start in Jan 2011. '
         'The last available state is 29 Oct 2021. The ranking describes '
         'that old reference only. No current yield comparison is available.')]:
        z = frames[asset]
        c.record(TOPIC, asset, z, targets[asset], OUT, window, label=label)
        for source, surprise, rows in groups(z):
            tab = c.split(rows, OUT)
            views.append(tab.assign(asset=asset, source=source, surprise=surprise))
    pd.concat(views).to_csv(CODE / 't07_conditioned.csv', index=False, float_format='%.8g')
    # Supplement the unavailable current Thai reference with the live FX setup.
    f = frames[FX].join(frames[Y][OUT].rename(columns={'D0': 'th0', '+5': 'th5'}), how='inner')
    return c.nearest(f, targets[FX], OUT + ['th0', 'th5'])


def plot(frames):
    from matplotlib.lines import Line2D

    a = frames[FX].query('gap_bp < 0')
    b = frames[Y].query('gap_bp < 0')
    assert (len(a), len(b)) == (10, 7)
    fig, left = c.chart(
        'The Thai 2y move after a surprise cut came early',
        f'Median change to +5 from D0 was {c.fmt(b.after_D0.median(), 1)} bp, shrinking to '
        f'{c.fmt(b.after_D1.median(), 1)} bp from +1. The last of seven yield cases was in 2020.',
        height=5.25)
    left.set_position([.18, .19, .345, .55])
    left.grid(False)
    right = fig.add_axes([.594, .19, .37, .55])
    for axis, z, title, limits, ticks, color in [
        (left, a, 'USDTHB  ·  %   (n=10)', (-.7, 2.15), [-.5, 0, .5, 1, 1.5, 2], c.BRICK),
        (right, b, 'Thai 2y  ·  bp   (n=7)', (-30.5, 1.5), [-30, -25, -20, -15, -10, -5, 0], c.TEAL)]:
        axis.set(title=title, xlim=limits, ylim=(len(a)-.5, -.5), xticks=ticks, yticks=[])
        axis.title.set_fontsize(10.5)
        axis.tick_params(axis='x', labelsize=9)
        axis.grid(axis='x')
        axis.axvline(0, color=c.GREY, lw=.9)
        for i, (date, row) in enumerate(a.iterrows()):
            if i % 2 == 0:
                axis.axhspan(i-.5, i+.5, color='#f2f6f6', zorder=-2, lw=0)
            if axis is left:
                mark = {'Title': '  T', 'Panel': '  P'}.get(row.poll_type, '')
                axis.text(-.04, i, date.strftime('%d %b %Y') + mark,
                          transform=axis.get_yaxis_transform(), ha='right', va='center',
                          fontsize=9.1, color=c.INK, weight='bold' if mark else 'normal')
            if date not in z.index:
                continue
            x, y, w = z.loc[date, ['D0', '+1', '+5']].astype(float)
            axis.hlines(i, min(x, y, w), max(x, y, w), color=color, lw=1.5, alpha=.58)
            axis.plot(x, i, marker='o', markerfacecolor='white', color=c.NAVY, ms=6.6, mew=1.25)
            axis.plot(w, i, marker='o', color=color, ms=5.6)
            axis.plot(y, i, marker='|', color=c.NAVY, ms=11, mew=1.6)
    right.axhspan(6.5, 9.5, color='#eef2f6', lw=0)
    right.text(-14.5, 8, 'No Thai 2y marks after Oct 2021', ha='center', va='center',
               color=c.GREY, fontsize=9.4)
    fig.legend(handles=[Line2D([], [], linewidth=0, marker=m, markerfacecolor=fill, ms=size,
                               mew=1.4, color=c.NAVY, label=lab)
                        for m, fill, size, lab in [('o', 'white', 6.5, 'D0'), ('|', c.NAVY, 11, '+1'),
                                                   ('o', c.NAVY, 5.5, '+5')]],
               loc='center', bbox_to_anchor=(.5, .835), ncol=3, handletextpad=.2, columnspacing=1.6)
    c.finish(fig, TOPIC, '25 bp below adjusted calendar. Moves from prior close to decision day, '
             'next and fifth later session. FX at 17 NY. Thai 2y on SET dates, fixing time unclear. '
             'T marks a Reuters hold-poll title and P a counted Reuters majority.')


def split_block(z, asset):
    digits = 2 if asset == FX else 1
    levels = TREND if asset == FX else [*TREND, 'Short history']

    def line(label, subset):
        return [label, cells(subset, digits),
                *[cells(subset[subset.trend.eq(t)], digits) for t in levels]]
    rows = [line('All scheduled', z)]
    for source, surprise, rowsub in groups(z):
        rows.append(line(f'{source} · {surprise.lower()}', rowsub))
    rows.append(line('Forecast and actual hold · adjusted', z[z.gap_bp.eq(0) & z.decision_bp.eq(0)]))
    return c.table(['Decision vs call', 'All', *levels], rows)


def checks(d, x, y, raw_y, frames, quality):
    f, b = frames[FX], frames[Y]
    unfiltered = reactions(d, raw_y, Y)
    cuts = b[b.gap_bp.lt(0)]
    alt = unfiltered.loc[cuts.index]
    noon = reactions(d, markets.h10('TH'), FX)
    earlier = noon.loc[f.index[f.gap_bp.lt(0)]]
    # Independently check the local endpoints with CNBC's SETI calendar.
    other = pd.read_csv(DIR / 'set_check.csv', parse_dates=['date']).query("economy == 'TH'")
    assert other.ticker.eq('cnbc:.SETI').all()
    dates = other.set_index('date').sort_index().close.loc['2011':y.index[-1]].dropna().index
    diff = len(dates.symmetric_difference(y.index))
    assert diff == 6 and dates.is_unique
    recheck = reactions(d, raw_y.loc[dates], Y).drop(index=EMERGENCY)
    pd.testing.assert_frame_equal(recheck, b[recheck.columns], check_names=False)
    excluded = raw_y.index.difference(y.index)
    flat = y.diff().dropna().eq(0)
    fx_em = reactions(d, x, FX).loc[EMERGENCY]
    bond_em = reactions(d, y, Y).loc[EMERGENCY]
    domestic = []
    for n in (5, 21):
        col = f[f'thai_y{n}']
        domestic.append([f'{n} SET observations', cells(f[col > 0]), cells(f[col <= 0]),
                         str(col.isna().sum())])

    return f"""## Data checks and clocks

- USDTHB uses OANDA through 1 Dec 2026 and Yahoo THB=X thereafter. OANDA timestamps the opening at 17 NY on the preceding calendar date. Drop weekends, 1 Jan and 25 Dec. Use Yahoo’s 16–17 NY hourly close, then the 16:59 minute on 21 Dec. The 16 overlapping marks differ by less than 0.16%. At the alternative Fed H.10 noon NY mark, the ten calendar cut misses give {cells(earlier)} in % from the prior fix to D0 / +5.
- The Thai 2y series is the academic file’s Thailand_2yr field in yield %. Of {len(raw_y):,} weekdays, {len(excluded)} fall outside the SET calendar and {raw_y.diff().loc[excluded].ne(0).sum()} of those move. Among retained dates in 2011–21, {flat.sum()} of {len(flat):,} changes are flat. Retaining every weekday gives {cells(alt, 1)} bp for the same seven misses and {c.fmt(alt.after_D0.median(), 1)} bp from D0 to +5. No holiday values are interpolated.
- The two independent SET calendars differ on {diff} dates in 2011–21. Substituting CNBC SETI leaves the pre, D0, +1 and +5 marks unchanged for all {len(b)} scheduled decisions with yield coverage.
- {quality}
- The 20 Mar 2020 emergency came at 14:20 UTC, after Thai trading. It has no survey and overlaps the next meeting. Separately, USDTHB from 19 Mar to 20 / 27 Mar moved {c.fmt(fx_em.D0)} / {c.fmt(fx_em['+5'])}% and Thai 2y from 20 Mar to 23 / 30 Mar moved {c.fmt(bond_em.D0,1)} / {c.fmt(bond_em['+5'],1)} bp, n=1 each. Eight 2010 scheduled meetings have wire dates without precise times.
- USDTHB uses US 2y in the full state comparison. As a cross-check, below are the same FX outcomes in % by domestic 2y move through the last available Thai mark on or before the prior NY close. The Thai 2y analysis uses its own changes. The 17 annual CFTC financial futures files covering 2010–26 list no matching contract.

{c.table(['Domestic yield lookback', 'Rose', 'Flat or fell', 'Unavailable n'], domestic)}"""


def evidence(frames, peers, audit):
    f, b = frames[FX], frames[Y]
    poll_rows = []
    for t, r in f[f.poll_type.ne('')].iterrows():
        call = r.reuters if r.poll_type == 'Panel' else r.headline_call
        poll_rows.append([str(t.date()), r.poll_at, r['count'] or 'Hold headline',
                          f'{call:.2f} / {r.actual:.2f}', c.fmt(r.gap_bp, 0),
                          r.trend, c.fmt(r.D0) + ' / ' + c.fmt(r['+5']),
                          f"{b.at[t, 'trend']} · {c.fmt(b.at[t, 'D0'], 1)} / "
                          f"{c.fmt(b.at[t, '+5'], 1)}" if t in b.index else '—'])
    rows = []
    for t, r in peers.iterrows():
        rows.append([str(t.date()), c.fmt(r.distance, 2, False), r.trend,
                     c.fmt(r.D0) + ' / ' + c.fmt(r['+5']),
                     b.at[t, 'trend'], c.fmt(r.th0, 1) + ' / ' + c.fmt(r.th5, 1)])
    cuts = b[b.gap_bp.lt(0)]
    delays = []
    for name, mask in [('Reuters hold headline, cut', b.title_gap_bp.lt(0)),
                       ('Adjusted calendar, cut miss', b.gap_bp.lt(0)),
                       ('Adjusted calendar, expected hold', b.gap_bp.eq(0) & b.decision_bp.eq(0))]:
        q = b[mask]
        delays.append([name, len(q), c.fmt(q.D0.median(), 1), c.fmt(q['+1'].median(), 1),
                       c.fmt(q['+5'].median(), 1),
                       f"{c.fmt(q.after_D0.median(), 1)} ({q.after_D0.lt(0).sum()}/{len(q)})",
                       f"{c.fmt(q.after_D1.median(), 1)} ({q.after_D1.lt(0).sum()}/{len(q)})"])
    msg = f"""# Bank of Thailand · survey evidence and entry timing

[Scan](../stands_out.md) · [Inputs and checksums](t07_sources.csv) · [Event ledger](t07_events.csv) · [All pre-event splits](t07_states.md) · [Splits by surprise](t07_conditioned.csv)

**23 Dec 2026 at 15:00 SGT.** On 21 Dec at 08:06:06 SGT, Jin10 reported that 19 of 21 economists polled by Reuters expected the BoT to keep its policy rate at 1.00%. See item 20261221080606839800 in the dated news file. Calendar item 1001654286001 gives 07:00 UTC and a 1.00% forecast. This is an economist survey. Meeting-specific swap pricing is missing.

## Reuters evidence

The table separates five reported panel majorities, which pin down a median, from eight additional explicit Reuters hold-poll headlines without counts. Only the latter overlap the yield archive. No median is assigned to an ambiguous headline or inferred from the separate calendar. Poll date means the archived dispatch day. Early wire times are uncertain. Full item identifiers are in the event ledger.

D0 / +5 run from the last pre-decision close to the meeting-day mark / fifth subsequent session, separately by asset. USDTHB uses the simple percentage change between 17 NY closes. Thai 2y uses the difference in bp on SET sessions, with fixing time unconfirmed. A/B means above / at or below each asset’s own 50- then 200-session average at the starting mark.

{c.table(['Meeting', 'Poll date', 'Panel', 'Call / actual %', 'Gap bp', 'FX trend', 'FX D0 / +5', '2y trend · D0 / +5'], poll_rows)}

## Surprise and prior trend

Medians with n in parentheses. Positive surprises are higher rates. The [D05 public ledger](https://github.com/mayank201181/Claudemacrotrades/blob/{D05}/research/d05/code/bot_events.csv) supplies meetings and the broader forecast comparison. It starts with 117 calendar estimates, 114 retrospectively collected and three captured before release. BoT survey records change three calls on 9 Mar and 24 Aug 2011 and 17 Dec 2014. The original calls and sources remain in the ledger. The adjustments leave every negative surprise unchanged. This comparison includes both Reuters samples alongside other sources.

**USDTHB %** · 13 Jan 2010 to 28 Oct 2026.

{split_block(f, FX)}

**Thai 2y bp** · 12 Jan 2011 to 29 Sep 2021. Seven early dates lack 200 prior observations. All yield lookbacks begin in Jan 2011 because of stale 2010 marks. The last daily mark is 29 Oct 2021. There is no December 2026 pre-meeting state for this asset.

{split_block(b, Y)}

## Yield response by entry day

Entries at D0 and +1 each reset the base to that day’s Thai 2y mark. Exit on the fifth SET session after D0. All columns are medians in bp. Parentheses report the count moving lower. Differences of medians need not equal median changes. D0 may miss some reaction if the series fixes early.

{c.table(['Decision vs call', 'n', 'Pre → D0', 'Pre → +1', 'Pre → +5', 'D0 → +5', '+1 → +5'], delays)}

From +1 to +5 the seven calendar misses ranged from {c.fmt(cuts.after_D1.min(), 1)} to {c.fmt(cuts.after_D1.max(), 1)} bp. All three Reuters hold headlines followed by cuts came with yields below both prior means. There is no equivalent observation above both means.

## Historical Thai moves matched on the 21 Dec FX state

These seven meetings use the 21 Dec 2026 USDTHB setup, including US 2y, restricted to dates with both outcomes. Selection uses no current Thai yield. The [standard ranking](t07_states.md) uses all 125 meetings for FX and a 2021 reference for historical yields.

{c.table(['Decision', 'Distance', 'FX trend', 'FX D0 / +5 %', '2y trend', '2y D0 / +5 bp'], rows)}

{audit}
"""
    (CODE / 't07_evidence.md').write_text(msg)


def summarize(frames, targets):
    f, b = frames[FX], frames[Y]
    t = targets[FX]
    nearest = c.nearest(f, t, OUT)
    assert len(nearest) == 7 and nearest.gap_bp.eq(0).all() and nearest.decision_bp.eq(0).all()
    assert t.ma50 == t.ma200 == 1
    cut = b[b.gap_bp.lt(0)]
    assert cut.after_D0.lt(0).all() and len(cut) == 7
    assert cut[cut.title_gap_bp.lt(0)].shape[0] == 3 and b.poll_gap_bp.notna().sum() == 0
    assert cut.loc[cut.title_gap_bp.lt(0), 'trend'].eq('BB').all()
    assert b.trend.eq('Short history').sum() == 7 and b.gap_bp.notna().all()
    rows = []
    for lab, select in [
        ('Reuters majority · lower', lambda z: z.poll_gap_bp < 0),
        ('Reuters majority · inline', lambda z: z.poll_gap_bp == 0),
        ('Reuters majority · higher', lambda z: z.poll_gap_bp > 0),
        ('Reuters hold headline · cut', lambda z: z.title_gap_bp < 0),
        ('Reuters hold headline · held', lambda z: z.title_gap_bp == 0),
        ('Calendar · cut surprise', lambda z: z.gap_bp < 0),
        ('Calendar · expected hold, above both means',
         lambda z: z.gap_bp.eq(0) & z.decision_bp.eq(0) & z.trend.eq('AA')),
        ('Calendar · expected hold, below both',
         lambda z: z.gap_bp.eq(0) & z.decision_bp.eq(0) & z.trend.eq('BB'))]:
        rows.append([lab, cells(f[select(f)]), cells(b[select(b)], 1)])
    body = f"""**Stay flat into the decision.** Reuters via Jin10 on 21 Dec at 08:06 SGT had 19/21 at 1.00% unchanged. USDTHB was {t.level:.2f} at 16:59 NY, above both means. Its seven nearest setups were all expected holds on the adjusted calendar. Median FX moves from the preceding close to D0 / +5 were {c.fmt(nearest.D0.median())}% / {c.fmt(nearest['+5'].median())}%.

Medians (n) from the preceding close to **D0 / fifth later session**. FX at 17 NY from Jan 2010 to Oct 2026. Thai 2y on SET dates from Jan 2011 to Sep 2021. Trends use each asset’s own 50/200-session means.

{c.table(['Decision vs call', 'USDTHB %', 'Thai 2y bp'], rows)}

**Buy Thai 2y only on a surprise cut.** Yields fell from D0 to +5 after all {len(cut)} cuts against calendar holds (median {c.fmt(cut.after_D0.median(),1)} bp). Three had Reuters hold headlines. Skip a late entry. From +1 to +5 the median was {c.fmt(cut.after_D1.median(),1)} bp ({cut.after_D1.lt(0).sum()}/{len(cut)} lower). The fixing time is unclear. Yield data miss the three latest calendar cut surprises and all five counted Reuters panels. [Poll records, calendar caveats and trend splits](code/t07_evidence.md)"""
    headline = (f'Thai 2y fell from D0 to +5 after all {len(cut)} cuts against calendar holds '
                f'({c.fmt(cut.after_D0.median(), 1)} bp median), narrowing to '
                f'{c.fmt(cut.after_D1.median(), 1)} bp from +1 to +5.')
    caveat = ('Last observed cut miss in Feb 2020. Only three Reuters hold headlines and no counted panels '
              'overlap the yield sample. Fixing time unclear.')
    wanted = [
        'Thailand · Remaining Reuters MPC poll medians and dated panel counts, direct BoT release '
        'archive and THOR meeting pricing. The available calendar mostly uses retrospective forecasts.',
        'Thailand · Official ThaiBMA 2y closing history, fixing times and local bond holidays, '
        'especially after 29 Oct 2021. GitHub commit search returned HTTP 403. No matching TFF leveraged contract.']
    c.publish(TOPIC, TITLE, body, headline, len(cut), caveat, [FX, Y], wanted=wanted)


def main():
    acquire()
    poll_and_clock()
    d, x = decisions(), spot()
    y, raw_y, quality = local_yields()
    frames, targets = {}, {}
    for asset, marks, n in [(FX, x, 125), (Y, y, 86)]:
        frames[asset], targets[asset] = setup(d, marks, y, asset)
        assert len(frames[asset]) == n
        assert frames[asset].day0.eq(frames[asset].event).all()
        assert frames[asset].pre.lt(frames[asset].event).all()
    peers = register(frames, targets)
    evidence(frames, peers, checks(d, x, y, raw_y, frames, quality))
    plot(frames)
    summarize(frames, targets)


if __name__ == '__main__':
    main()
