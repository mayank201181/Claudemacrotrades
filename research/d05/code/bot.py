"""BoT decisions. Run from research/d05 after inputs, prices and wire_inputs.

Public survey medians need explicit counts, unanimity or a stated majority. A poll
headline without that information supplies a direction only. Preserve the separate
C03 calendar series, including disputed values. Dates below are selective evidence
locators in the pinned sources. d0, d1 and d5 are simple percent moves from pre.
follow1 and follow5 reset the base at day0, the first close after the decision.
"""
from __future__ import annotations

import csv
from hashlib import sha256
from io import TextIOWrapper
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from zipfile import ZipFile

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests

from common import nearest, price, split, states
from inputs import C03, CACHE, END
from wire_inputs import read_early

WORK = Path('work/bot')
CODE = Path('code')
SRC = Path('work/research/c03')
ASSETS = ['USDTHB', 'SET']
HORIZONS = ['d1', 'd5']
EVENT = pd.Timestamp('2026-12-23')
NAVY, TEAL, RUST, GRID = '#16324f', '#007f79', '#b34727', '#dce5eb'


def save(df, file):
    df.to_csv(CODE / f'bot_{file}.csv', index=False, float_format='%.9g', date_format='%Y-%m-%d')


def sources():
    WORK.mkdir(exist_ok=True, parents=True)
    for row in pd.read_csv(CODE / 'bot_sources.csv').itertuples():
        path = WORK / row.name
        host = urlparse(row.url).hostname
        assert row.url.startswith('https://') and host in {
            'data.bis.org', 'raw.githubusercontent.com', 'query1.finance.yahoo.com'}
        if not path.is_file():
            r = requests.get(row.url, headers={'User-Agent': 'D05-markets-research/1.0'},
                             timeout=90, allow_redirects=False)
            if r.status_code != 200:
                raise RuntimeError(f'{row.name} HTTP {r.status_code}')
            path.write_bytes(r.content)
        # BIS extends over time and Yahoo updates header metadata. Check normalized
        # observations separately on these two rows. All GitHub sources are fixed.
        if host == 'raw.githubusercontent.com':
            assert sha256(path.read_bytes()).hexdigest() == row.sha256, row.name
    annual = sorted(CACHE.glob('tff20[12][0-9].zip'))
    assert len(annual) == 17
    for file in annual:
        with ZipFile(file) as z:
            first = [s.split(b',')[0] for s in z.read(z.namelist()[0]).splitlines()]
            assert not any(re.search(rb'(?i)Thai|\bTHB\b|\bSET\b|SET50|BAHT', x) for x in first)


def markets():
    # C12 broker daily opens are labelled 17 NY on the prior civil date.
    bars = pd.concat([pd.read_parquet(WORK / f'thb{year}.parquet', columns=['time', 'close'])
                      for year in (2000, 2010, 2020)])
    t = pd.to_datetime(bars.time, unit='s', utc=True).dt.tz_convert('America/New_York')
    assert t.dt.hour.eq(17).all() and t.dt.minute.eq(0).all()
    fx = pd.Series(bars.close.to_numpy(), index=t.dt.tz_localize(None).dt.normalize()
                   + pd.Timedelta(days=1))
    fx = fx[(fx.index.weekday < 5) & (~fx.index.strftime('%m%d').isin(['0101', '1225']))]
    obj, = json.loads((WORK / 'ythb_abs').read_text())['chart']['result']
    assert obj['meta']['symbol'] == 'THB=X' and obj['meta']['dataGranularity'] == '1h'
    stamp = pd.to_datetime(obj['timestamp'], unit='s', utc=True).tz_convert('America/New_York')
    tail = pd.Series(obj['indicators']['quote'][0]['close'], index=stamp).dropna()
    tail = tail[(tail.index.hour == 16) & (tail.index.minute == 0)]
    tail.index = tail.index.tz_localize(None).normalize()
    tail = tail.loc['2026-12-01':END]
    assert tail.index.equals(pd.bdate_range('2026-12-01', END))
    overlap = fx.index.intersection(tail.index)
    assert len(overlap) == 9 and abs(fx[overlap] / tail[overlap] - 1).max() < .0015
    fx = pd.concat([fx[fx.index < '2026-12-02'], tail.loc['2026-12-02':]])
    assert round(fx.iloc[-1], 2) == 34.19

    # C03 TradingView cash series. The second SET:SET archive extends it to 18 Dec.
    raw = json.loads((WORK / 'set_hist').read_text())
    assert raw['key'] == 'SET' and raw['sv'] == 1
    dates = pd.Timestamp(raw['d0']) + pd.to_timedelta(np.cumsum([0, *raw['dd']]), unit='D')
    old = pd.Series(raw['c'], index=dates).dropna().div(100).loc['2008':]
    recent = json.loads((WORK / 'th_set_ck').read_text())
    assert recent['source'] == 'SET:SET' and not recent['intraday']
    latest = recent['bars']
    extra = pd.Series(latest['c'], index=pd.to_datetime(latest['t'])).dropna().loc[:END].round(2)
    common = extra.index.intersection(old.index)
    assert len(common) == 986 and (old[common] - extra[common]).abs().max() < .005
    eq = pd.concat([old, extra[extra.index > old.index.max()]])
    check = pd.read_csv(WORK / 'cnbc_tail', parse_dates=['date']).query('economy == "TH"')
    assert check.ticker.eq('cnbc:.SETI').all()
    c = check.set_index('date').close.loc['2010':END]
    delta = (eq - c).abs().dropna()
    assert len(delta) > 4000 and (delta < .015).mean() > .99
    assert delta.loc['2026-11-26':].max() < .015
    assert pd.Timestamp('2026-12-16') not in eq and pd.Timestamp('2026-12-16') not in c
    assert eq.index[-1] == fx.index[-1] == END
    return {'USDTHB': fx, 'SET': eq}, c


def decisions():
    raw = pd.read_csv(SRC / 'events.csv', low_memory=False, parse_dates=['release_local_date'])
    raw = raw[raw.event == 'TH_BOT'].set_index('release_local_date')
    cols = ['release_utc', 'actual', 'consensus', 'surprise', 'timing', 'unscheduled',
            'calendar_file', 'actual_basis', 'quote_source', 'quote_locator', 'capture_utc']
    c = raw[cols].rename(columns=dict(consensus='c03_expect', surprise='c03_gap_bp',
                                      timing='c03_vintage'))
    dates = pd.read_csv(WORK / 'meeting', parse_dates=['date']).set_index('date')
    earlier = dates[dates.bot_meeting_date_indicator == 1].loc['2010']
    with ZipFile(WORK / 'bis.zip') as z:
        rows = csv.DictReader(TextIOWrapper(z.open(z.namelist()[0])))
        bank, = [r for r in rows if r['FREQ'] == 'D' and r['REF_AREA'] == 'TH']
    policy = pd.Series({pd.Timestamp(k): float(v) for k, v in bank.items()
                        if re.fullmatch(r'\d{4}-\d{2}-\d{2}', k) and v}).dropna().loc[:END]
    # BIS is an effective-date control only. The 20 Mar 2020 emergency cut took
    # effect on 23 Mar. A 6 May 2020 blip reversed the next day. Keep C03 decisions.
    before = pd.DataFrame(index=earlier.index)
    before['actual'] = policy.reindex(before.index)
    before['actual_basis'] = 'BIS D.TH + wire date'
    before['calendar_file'] = 'meeting'
    before['unscheduled'] = 0
    assert len(before) == 8 and before.actual.notna().all()
    e = pd.concat([before, c]).rename_axis('date')
    e['prior'] = e.actual.shift().fillna(policy.loc[:e.index[0]].iloc[-2])
    e['decision_bp'] = (100 * (e.actual - e.prior)).round()
    assert len(e) == 126 and e.index.is_unique and e.index.is_monotonic_increasing
    assert e.decision_bp.value_counts().to_dict() == {-25: 19, 0: 89, 25: 18}
    assert e.c03_expect.count() == 117
    assert ((e.actual - e.c03_expect) * 100).round().equals(e.c03_gap_bp)
    e['wire_or_survey'] = ''
    e['poll_median'] = np.nan
    e['expect'] = e.c03_expect
    e['basis'] = np.where(e.expect.isna(), 'unavailable', 'calendar ' + e.c03_vintage.fillna(''))
    # Early Reuters archive timestamps are inconsistent. Use only the wire day and
    # action for the calendar check, without assigning invented release minutes.
    for d in before.index:
        name = 'r-' + d.strftime('%Y-%m-%d')
        stories = read_early((WORK / name).read_bytes(), d.strftime('%Y%m%d'))
        hold = e.loc[d, 'decision_bp'] == 0
        pattern = (r'(?:Bank of Thailand|Thai c.bank).*(?:unchanged|hold)' if hold
                   else r'Bank of Thailand.*(?:raises|lifts|rise)')
        item = next(s for s in stories if re.search(pattern, s['headline'], re.I))
        e.loc[d, 'wire_or_survey'] = name + ' ' + item['normalized_url'].split('/')[-1]
    # These Reuters titles describe expectations, without a panel count or median.
    e['qualitative_only'] = ''
    for day, label in [('2010-03-10', 'unchanged, as expected'),
                       ('2010-12-01', 'surprises with rate rise')]:
        rows = read_early((WORK / ('r-' + day)).read_bytes(), day.replace('-', ''))
        item = next(r for r in rows if label in r['headline'])
        e.loc[day, 'qualitative_only'] = item['headline']
    # Majority or unanimity implies the median without inventing a survey size.
    # March 2011 is a survey point with no reported majority, kept separate.
    calls = {
        '2011-01-12': (25, 'majority of market participants surveyed'),
        '2011-03-09': (25, 'survey of market participants which indicated expectations'),
        '2011-04-20': (25, 'all market participants expected a rate hike'),
        '2011-06-01': (25, 'all market participants forecasted a rate hike'),
        '2011-07-13': (25, 'all market participants forecast a rate hike'),
        '2011-08-24': (25, 'most market participants anticipated a rate hike'),
        '2014-11-05': (0, 'most market participants expected the MPC to maintain policy rate'),
        '2014-12-17': (0, 'most market participants still expected the MPC to maintain'),
    }
    for day, (bp, phrase) in calls.items():
        note = WORK / e.loc[day, 'calendar_file']
        txt = re.sub(r'\s+', ' ', note.read_text().replace('**', ''))
        assert phrase in txt and 'survey' in txt and (bp == 0 or '0.25 percentage point' in txt)
        e.loc[day, 'expect'] = e.loc[day, 'prior'] + bp / 100
        e.loc[day, 'wire_or_survey'] = phrase
        if day == '2011-03-09':
            e.loc[day, 'basis'] = 'BoT survey point, median unknown'
        else:
            e.loc[day, 'basis'] = 'BoT survey majority, minutes'
            e.loc[day, 'poll_median'] = e.loc[day, 'expect']

    feb = (WORK / 'poll_feb').read_text()
    assert 'Only three of 23 economists surveyed by Bloomberg' in feb
    assert 'rest expecting no change' in feb and '2026-02-25T08:41:26Z' in feb
    e.loc['2026-02-25', 'poll_median'] = e.loc['2026-02-25', 'prior']
    e.loc['2026-02-25', 'basis'] = 'Bloomberg majority, post-decision account'
    e.loc['2026-02-25', 'wire_or_survey'] = 'poll_feb 2026-02-25 08:41 UTC, hold 20/23'
    # Dated Reuters panels and a Bloomberg poll reported after the decision.
    # Keep C03's forecast and capture date intact as separate provenance.
    stories = json.loads((WORK / 'survey_20220926.json').read_text())
    sep, = (t for title, t in stories.items() if title.startswith('Thai central bank to go for another modest'))
    assert '22 of 25 economists expect rates to rise to 1.00% on Sept. 28' in sep
    assert 'BENGALURU, Sept 26 (Reuters)' in sep
    apr = (WORK / 'survey_20250430.txt').read_text(encoding='utf-8-sig').splitlines()
    assert apr[0] == '[2025-04-30]' and apr[2].startswith('23:17:21|')
    assert '将1天期回购利率下调25个基点至1.75%' in apr[2] and '彭博调查21位经济学家中17位的预期' in apr[2]
    dec = (WORK / 'survey_20251215.txt').read_text()
    assert '据路透调查：27位经济学家中有26位表示，预计泰国央行将在12月17日将其关键利率下调至1.25%' in dec
    feb = (WORK / 'survey_20260223.txt').read_text()
    assert '路透调查：27位经济学家中有21位表示，泰国央行将于2月25日维持其基准利率在1.25%不变' in feb
    jun = (WORK / 'survey_20260622.txt').read_text()
    assert '据路透调查：所有28位经济学家均表示，泰国央行将在6月24日会议上维持利率在1.00%不变' in jun
    assert '据路透调查：泰国央行将在2026年全年维持1.00%的关键利率不变' in jun
    for day, level, detail, source in [
        ('2022-09-28', 1., 'survey_20220926, 22/25 +25 bp', 'Reuters majority'),
        ('2025-04-30', 1.75, 'survey_20250430, 17/21 -25 bp', 'Bloomberg majority, post-decision account'),
        ('2025-12-17', 1.25, 'survey_20251215, 26/27 -25 bp', 'Reuters majority'),
        ('2026-02-25', 1.25, 'survey_20260223, 21/27 hold', 'Reuters and Bloomberg majority'),
        ('2026-06-24', 1., 'survey_20260622, 28/28 hold', 'Reuters unanimous')]:
        assert e.at[day, 'c03_expect'] == level
        if pd.notna(e.at[day, 'poll_median']):
            assert e.at[day, 'poll_median'] == level
            detail += ' / ' + e.at[day, 'wire_or_survey']
        e.loc[day, ['poll_median', 'expect']] = level
        e.at[day, 'wire_or_survey'] = detail
        e.at[day, 'basis'] = source
    published = pd.read_csv(SRC / 'code/published_polls.csv')
    octpoll = published[published.event.eq('TH_BOT')].iloc[0]
    assert octpoll.local_date == '2026-10-28' and '26 of 26' in octpoll.locator
    e.loc[octpoll.local_date, 'poll_median'] = octpoll.consensus
    e.loc[octpoll.local_date, 'basis'] = 'Reuters unanimous, C03 article record'
    e.loc[octpoll.local_date, 'wire_or_survey'] = 'C03 2026-10-26 06:09 UTC, hold 26/26'
    # Exact Reuters headlines confirm poll direction. They do not disclose the vote
    # split or median. Never promote a calendar level on this evidence.
    wire = pd.read_csv('work/sources/bot.csv', parse_dates=['publication_day'])
    use = (wire.provider.eq('reuters') & wire.headline_semantics.str.startswith('exact_string')
           & wire.headline.str.contains('Thai central bank seen .*: Reuters poll'))
    polls = wire[use]
    assert len(polls) == 6
    for row in polls.itertuples():
        d = row.publication_day + pd.Timedelta(days=2)
        assert re.search(r'keeping key rate steady|holding', row.headline)
        assert e.loc[d, 'prior'] == e.loc[d, 'expect']
        e.loc[d, 'wire_or_survey'] = (f'Reuters hold poll headline {row.publication_day.date()} '
                                     + row.normalized_url.split('-id')[-1])
    e['poll_gap_bp'] = (100 * (e.actual - e.poll_median)).round()
    e['gap_bp'] = (100 * (e.actual - e.expect)).round()
    assert e.poll_median.count() == 13 and e.gap_bp.value_counts().to_dict() == {-25: 10, 0: 103, 25: 4}
    assert e.loc[e.poll_median.notna(), 'gap_bp'].eq(e.poll_gap_bp.dropna()).all()
    return e


def forward(e):
    # Archive capture is distinct from announcement time or a live market price.
    cal = json.loads((WORK / 'cal_dec').read_text())
    assert pd.Timestamp(cal['updated'], tz=cal['timezone']) < pd.Timestamp('2026-12-18T22:00Z')
    check, = [v for v in cal['items'] if v['id'] == 'capital:1179780']
    assert check['date'] == str(EVENT.date()) and check['forecast'] == '-- %'
    assert check['time'] == '15:00' and check['previous'] == '1 %'
    for row, (d, ob) in zip(check['history'], e.tail(6).iloc[::-1].iterrows(), strict=True):
        assert row['date'] == d.strftime('%m/%d') and float(row['actual']) == ob.actual
        assert float(row['forecast']) == ob.expect
    cal = pd.read_csv(SRC / 'code/forward_polls.csv')
    quote = cal[cal.event.eq('TH_BOT')].iloc[0]
    assert quote.release_date == check['date'] and quote.provider == 'FXEmpire'
    assert quote.basis == 'calendar_forecast' and float(quote.rate_pct) == e.actual.iloc[-1] == 1
    return quote


def panels(e, series, independent_set):
    all_states, cuts, neighbours = [], [], []
    for asset in ASSETS:
        x = series[asset]
        panel = states(asset, x, local=asset == 'SET')
        assert panel.net.isna().all()
        idx = x.index.get_indexer(e.index)
        assert (idx >= 1).all()
        # All documented ordinary announcements precede both same-day closes.
        utc = pd.to_datetime(e.release_utc, utc=True)
        if asset == 'SET':
            late = utc.dt.tz_convert('Asia/Bangkok').dt.hour.ge(16)
            assert e.index[late].tolist() == [pd.Timestamp('2020-03-20')]
            idx = idx + late.astype(int).to_numpy()
        assert (utc.dropna().dt.tz_convert('America/New_York').dt.hour < 17).all()
        sample = panel.iloc[idx - 1].copy()
        sample.index = e.index
        sample = sample.join(e[['actual', 'decision_bp', 'poll_gap_bp', 'gap_bp', 'unscheduled']])
        sample.insert(0, 'asset', asset)
        sample['prior5'], sample['prior21'] = x.index[idx - 6], x.index[idx - 22]
        sample['day0'] = x.index[idx]
        assert ((sample.day0 - sample.pre).dt.days <= 8).all()
        sample['d0'] = 100 * (x.values[idx] / x.values[idx - 1] - 1)
        for h in [1, 5]:
            sample[f'follow{h}'] = 100 * (x.values[idx + h] / x.values[idx] - 1)
            sample[f'end{h}'] = x.index[idx + h]
            sample[f'd{h}'] = 100 * (x.values[idx + h] / x.values[idx - 1] - 1)
            assert ((sample[f'end{h}'] - sample.day0).dt.days <= 13).all()
            assert sample[f'd{h}'].notna().sum() == len(e)
            assert np.allclose(1 + sample[f'd{h}'] / 100,
                               (1 + sample.d0 / 100) * (1 + sample[f'follow{h}'] / 100))
        if asset == 'SET':
            # An independent dated index series must cover every SET endpoint
            # with the same session count, including the after-hours emergency.
            cmp_idx = independent_set.index.searchsorted(e.index) + late.astype(int).to_numpy()
            for shift in [-1, 0, 1, 5]:
                marks, other = x.iloc[idx + shift], independent_set.iloc[cmp_idx + shift]
                assert marks.index.equals(other.index) and abs(marks - other).max() < .015
        if asset == 'USDTHB':
            dxy = price('DXY')
            for h in [1, 5]:
                sample[f'dxy{h}_return'] = 100 * (dxy.reindex(sample[f'end{h}']).values /
                                                   dxy.reindex(sample.pre).values - 1)
                sample[f'ex_dxy{h}_pp'] = sample[f'd{h}'] - sample[f'dxy{h}_return']
        assert (sample.pre < sample.day0).all()
        assert (sample.ydate <= sample.pre).all()
        if asset == 'SET':
            assert (sample.ydate < sample.pre).all()
        target = panel.loc[END]
        target_frame = panel.loc[[END]].assign(asset=asset)
        target_frame.index = pd.DatetimeIndex([EVENT], name='date')
        target_frame['prior5'], target_frame['prior21'] = x.index[-6], x.index[-22]
        all_states.extend([sample, target_frame])
        eligible = sample[sample.unscheduled == 0]
        picked = nearest(eligible, target, HORIZONS)
        assert len(picked) == 7
        picked.insert(1, 'rank', np.arange(1, 8))
        neighbours.append(picked)
        for name, group in [('all', sample), ('below expectation', sample[sample.gap_bp < 0]),
                            ('in-line cut', sample[sample.gap_bp.eq(0) & sample.decision_bp.lt(0)])]:
            cuts.append(split(group, [*HORIZONS, 'follow5']).assign(asset=asset, sample=name))
    current = pd.concat(all_states).reset_index()
    actual = current[current.date < EVENT].copy()
    save(current, 'states')
    save(pd.concat(cuts), 'splits')
    save(pd.concat(neighbours).reset_index(), 'nearest')
    for key, p in actual.groupby('asset'):
        cols = ['pre', 'day0', 'd0', 'end1', 'd1', 'end5', 'd5', 'follow1', 'follow5']
        e = e.join(p.set_index('date')[cols].add_prefix(key + '_'))
    save(e.reset_index(), 'events')
    return e, current, actual


def chart(e):
    cuts = e.loc[e.decision_bp.eq(-25)]
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 5.55), sharex=True)
    fig.subplots_adjust(left=.127, bottom=.187, top=.724, right=.97, wspace=.54)
    fig.text(.024, .93, 'SET lost ground after 9 of 10 cuts below expectations',
             fontsize=16, weight='bold', color=NAVY)
    fig.text(.024, .87, 'Bangkok cash index return from the first close after each decision to five sessions later',
             fontsize=10.2, color=NAVY)
    for ax, gap, title, colour in zip(axes, [-25, 0], ['25 bp below', 'In line'], [RUST, TEAL]):
        sub = cuts[cuts.gap_bp.eq(gap)]
        v = sub.SET_follow5
        dates = [d.strftime('%d %b %Y') + (' *' if pd.notna(r.poll_median) else '')
                 for d, r in sub.iterrows()]
        y = np.arange(len(sub))
        ax.set_axisbelow(True)
        ax.grid(axis='x', color=GRID, lw=.7)
        ax.axvline(0, color='#718295', lw=1.05, zorder=1)
        ax.hlines(y, 0, v, color=colour, lw=2.4, zorder=2, alpha=.7)
        ax.scatter(v, y, c=colour, s=46, marker='o', ec='white', linewidth=.65, zorder=3)
        ax.set_yticks(y, dates)
        ax.set_ylim(9.55, -.55)
        ax.tick_params(length=0, labelsize=9.4, colors=NAVY, pad=6)
        ax.spines[:].set_visible(False)
        ax.set_xlim(-7.15, 5.4)
        ax.set_xticks(np.arange(-6, 5, 2))
        ax.xaxis.set_major_formatter(lambda value, _: f'{value:g}%')
        subtitle = f'{title}   ·   {v.lt(0).sum()}/{len(v)} down   ·   median {v.median():+.2f}%'
        ax.set_title(subtitle.replace('-', '−'), color=colour, fontsize=10.6,
                     weight='bold', loc='center', pad=11)
    fig.text(.024, .071, '18 scheduled cuts since 2010. Sources comprise 15 retrospective calendar forecasts and three survey medians (*).',
             fontsize=9.2, color='#435d73')
    fig.text(.024, .028, 'The emergency decision on 20 March 2020 had no meeting forecast and is excluded.',
             fontsize=9.2, color='#435d73')
    fig.savefig('charts/bot.png', dpi=175, facecolor='white')
    plt.close(fig)


def report(e, current, actual, quote):
    def percent(x):
        return f'{x:+.2f}%'.replace('-', '−')

    def pair(group, asset):
        return ' / '.join(percent(group[f'{asset}_{h}'].median()) for h in HORIZONS)

    rows = []
    for label, mask in [('−25 bp', e.gap_bp.eq(-25)), ('In line', e.gap_bp.eq(0)),
                        ('+25 bp', e.gap_bp.eq(25)), ('No estimate', e.gap_bp.isna())]:
        g = e[mask]
        rows.append(f'| {label} | {len(g)} | {g.poll_median.count()} | {pair(g, "USDTHB")} | {pair(g, "SET")} |')
    for label, gap in [('↳ Poll only, −25 bp', -25), ('↳ Poll only, in line', 0)]:
        g = e[e.poll_gap_bp.eq(gap)]
        rows.append(f'| {label} | {len(g)} | {len(g)} | {pair(g, "USDTHB")} | {pair(g, "SET")} |')
    rows = '\n'.join(rows)
    fx = actual[(actual.asset == 'USDTHB') & (actual.gap_bp == -25)]
    eq = actual[actual.asset == 'SET']
    unexpected = eq[eq.gap_bp.eq(-25)]
    expected = eq[eq.gap_bp.eq(0) & eq.decision_bp.eq(-25)]
    f, s = current[current.date == EVENT].set_index('asset').loc[ASSETS].itertuples()
    assert f.ma50 == f.ma200 == 1 and s.ma50 == s.ma200 == 0
    assert int((fx.d1 > 0).sum()) == 9 and fx.ex_dxy1_pp.count() == 9
    assert int(fx.w.gt(0).sum()) == 6 and int(fx.w.lt(0).sum()) == 4
    assert int((fx.poll_gap_bp == -25).sum()) == 1
    assert len(expected) == 8 and expected.poll_gap_bp.eq(0).sum() == 2
    cal_cuts = e.loc[e.decision_bp.eq(-25) & e.poll_median.isna() & e.unscheduled.eq(0)]
    assert len(cal_cuts) == 15 and cal_cuts.c03_vintage.eq('retrospective').all()
    rallied = unexpected[unexpected.d0 > 0]
    assert len(rallied) == 7 and rallied.follow5.lt(0).sum() == 6
    assert unexpected.decision_bp.eq(-25).all() and len(unexpected) == 10
    assert unexpected.follow5.lt(0).sum() == 9 and expected.follow5.lt(0).sum() == 2
    low, high = eq[eq.ma200 == 0], eq[eq.ma200 == 1]
    archive = f'https://github.com/mayank201181/Claudemacrotrades/blob/{C03}/research/c03/code'
    headline = (f'From the first post-BoT close to five sessions later, SET fell after 9/10 '
                f'cuts below expectations (median {percent(unexpected.follow5.median())}) versus '
                f'2/8 in-line cuts ({percent(expected.follow5.median())}).')
    caveat = ('Three of these 18 cuts have a recoverable survey median. The rest use retrospective calendar '
              'forecasts. No 23 Dec poll or meeting price verified.')
    digest = dict(topic='Bank of Thailand', headline=headline, n=len(unexpected) + len(expected),
                  caveat=caveat, assets=ASSETS, as_of=str(END.date()))
    (WORK / 'digest.json').write_text(json.dumps(digest, ensure_ascii=False, indent=2) + '\n')
    note = f"""## 3. Bank of Thailand · Wed 23 Dec, 15:00 SGT

**Fade a SET rally only on a genuinely unexpected cut.** {headline} Among the seven that rallied on D0, six subsequently fell (median {percent(rallied.follow5.median())}, sole gain {percent(rallied.follow5.max())}). Fifteen of 18 estimates are retrospective calendar proxies.

The [15 Dec FXEmpire calendar]({archive}/forward_polls.csv) points to a {quote.rate_pct:.2f}% hold. [Capital Futures at 19:53 UTC on 18 Dec](code/bot_sources.csv) showed no forecast. Reuters’ [22 Jun poll](code/bot_sources.csv) pointed to 1.00% at year-end, stale by 179 days. Neither a poll for 23 Dec nor a meeting-specific THOR price was available. Pass if a cut is priced.

| Decision minus expectation | n | With poll median | USDTHB +1 / +5 | SET +1 / +5 |
|---|---:|---:|---:|---:|
{rows}

Table medians run from the **last pre-decision close** through one / five observed sessions after the first post-decision close (17:00 NY FX, Bangkok cash SET). [All 126 decisions](code/bot_events.csv) since 2010 include the after-hours 20 Mar 2020 emergency. The last two rows isolate 13 survey medians implied by reported majorities. The sole verified miss was the 25 Feb 2026 cut, with 21/27 at Reuters and 20/23 at Bloomberg expecting a hold. Reuters also called the 1 Dec 2010 hike a surprise, but gave no median in the archived headline. One BoT survey point and 103 calendar proxies fill other estimates. Three BoT surveys supersede conflicting [C03]({archive}/asia_sources.md) calls.

- USDTHB rose in **{fx.d1.gt(0).sum()}/{len(fx)}** downside misses through +1. Its return exceeded DXY by a median **{fx.ex_dxy1_pp.median():+.2f} pp** on {fx.ex_dxy1_pp.count()} matched windows.
- At 18 Dec, USDTHB {f.level:.2f} was above its 50/200-day means and SET {s.level:,.2f} below both. The 5 / 21-close moves through Friday were {percent(f.w)} / {percent(f.m)} and {percent(s.w)} / {percent(s.m)} respectively. Both SET histories lack 16 Dec. SET’s +5 median across all meetings was {percent(low.d5.median())} at or below its 200-day mean (n={len(low)}) versus {percent(high.d5.median())} above (n={len(high)}).

[Pre-event states](code/bot_states.csv) · [Splits using US 2y](code/bot_splits.csv) · [Seven nearest per asset and outcomes](code/bot_nearest.csv) · [Sources](code/bot_sources.csv)

![SET from first post-decision close to five sessions later, by cut surprise](charts/bot.png)
"""
    (WORK / 'section.md').write_text(note)
    (WORK / 'wanted.md').write_text(
        '- **Thailand** — Missing poll medians for 113 decisions and 23 Dec, meeting-specific THOR OIS, '
        'ThaiBMA 2y, BoT original archives and SET official session records. '
        'Stooq returned a browser check. Both SET archives omit 16 Dec. '
        'The 2010 wire days lack precise release clocks. No THB or SET series in CFTC TFF.\n')


if __name__ == '__main__':
    sources()
    ledger = decisions()
    forecast = forward(ledger)
    events, current, actual = panels(ledger, *markets())
    chart(events)
    report(events, current, actual, forecast)
