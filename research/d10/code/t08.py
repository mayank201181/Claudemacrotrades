"""Japan 10y yield jumps and December Cabinet budgets. Run after the shared price build."""
from pathlib import Path
import hashlib
import json
import re
import requests

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.work' / 't08'
CODE = ROOT / 'code'
END = pd.Timestamp('2026-12-23')
MOF = 'https://www.mof.go.jp/'
RATES = MOF + 'english/policy/jgbs/reference/interest_rate/'
YAHOO = 'https://query1.finance.yahoo.com/v8/finance/chart/1615.T?'
RECEIPTS = {}


def fetched(key, url):
    CACHE.mkdir(exist_ok=True, parents=True)
    path = CACHE / key
    if not path.exists():
        response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'},
                                allow_redirects=False, timeout=45)
        response.raise_for_status()
        assert response.status_code == 200
        path.write_bytes(response.content)
    RECEIPTS[key] = {'file': key, 'url': url, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
    return path


def jgbs():
    """Actual Tokyo session grid, constant-maturity yields in %, including pre-sample warmup."""
    pieces = []
    for key, suffix in [('jgb.csv', 'historical/jgbcme_all.csv'), ('day23.csv', 'jgbcme.csv?date=20261223')]:
        src = fetched(key, RATES + suffix)
        frame = pd.read_csv(src, encoding='cp932', skiprows=1, na_values='-')
        frame.index = pd.to_datetime(frame.Date, format='%Y/%m/%d', errors='coerce')
        pieces.append(frame.loc[frame.index.notna(), ['2Y', '10Y', '20Y']])
    out = pd.concat(pieces).sort_index(kind='stable')
    out = out.loc[~out.index.duplicated(keep='last')].loc['1997':END]
    assert out.index[-1] == END and out.notna().all().all()
    return out


def banks():
    """Use the daily closing price, with no replacement of a missing auction by a 15:24 bar."""
    p = fetched('1615.T.json', YAHOO + 'period1=883612800&period2=1798070400&interval=1d')
    q, = json.loads(p.read_text())['chart']['result']
    assert q['meta']['symbol'] == '1615.T'
    idx = pd.to_datetime(q['timestamp'], unit='s', utc=True).tz_convert('Asia/Tokyo')
    x = pd.Series(q['indicators']['quote'][0]['close'], index=idx.tz_localize(None).normalize())
    assert x.index.is_unique and x.index.is_monotonic_increasing
    x = x.loc[:END]
    # Keep the coverage observed at the cut even if Yahoo subsequently fills its holes.
    x.loc[['2025-10-24', '2026-12-21']] = np.nan
    return x.sort_index()


def announcements():
    """Manually verified MoF announcements. Do not infer historical decisions from an annual slot."""
    from news import headlines, URL, PIN
    import subprocess

    events = []

    def add(date, kind, fn, section):
        events.append({'date': pd.Timestamp(date), 'type': kind, 'source': fn, 'locator': section})

    def pdf(key, url):
        path = fetched(key, MOF + url)
        raw = subprocess.check_output(['pdftotext', '-layout', str(path), '-'],
                                      stderr=subprocess.DEVNULL).decode()
        return re.sub(r'\s+', ' ', raw)

    # Ministry's fiscal history for FY2000. Later volumes' public contents pages
    # identify chapters but do not date the decisions.
    old = pdf('old99.pdf', 'pri/publication/policy_history/series/h1-12/2_3_12.pdf')
    assert '平成11年12月24日、予算政府案の概算が閣議決定された' in old.replace(' ', '')
    add('1999-12-24', 'Cabinet', 'old99.pdf', 'FY2000, ch.12, section 4(2)')
    # A publication-day Reuters record explicitly saying the cabinet approved.
    article = '8abcbcc4037722f6cd53624b50af8c25c691418d58e0e6d9798c90e1526aae8d'
    match = headlines('Japan cabinet approves', '2019-12-20', '2019-12-20')
    assert ((match.article_id == article) & (match.provider == 'reuters')).any()
    RECEIPTS['wires.zip'] = dict(file='wires.zip', url=URL, sha256=PIN)
    add('2019-12-20', 'Cabinet', 'wires.zip', 'Reuters ' + article)

    # The official Debt Management Reports identify the announcement dates,
    # including supplemental and revised plans. Store first announcements once.
    revisions = {2021: ['2020-04-20', '2020-05-27', '2020-12-15'],
                 2022: ['2021-11-26', '2022-05-17'], 2023: ['2022-11-08']}
    for fy, day in [(2021, '2020-12-21'), (2022, '2021-12-24'), (2023, '2022-12-23')]:
        fn = f'i{fy}.pdf'
        doc = pdf(fn, f'english/policy/jgbs/publication/debt_management_report/{fy}/esaimu{fy}-1-2.pdf')
        assert pd.Timestamp(day).strftime('%B %-d, %Y') in doc
        assert f'Cabinet decision on the draft FY{fy} government budget' in doc
        add(day, 'Cabinet', fn, 'Part I, ch.2, annual issuance plan')
        for date in revisions[fy]:
            stamp = pd.Timestamp(date).strftime('%B %-d, %Y')
            assert stamp in doc or (date == '2020-04-20' and 'April 20 and May 27, 2020' in doc)
            add(date, 'Revision', fn, 'Part I, ch.2, supplementary changes')

    for yr in range(2023, 2026):
        for tag, section in [('b', 'budget'), ('', 'jgbs')]:
            fn = f'new{yr}{tag}.html'
            source = fetched(fn, MOF + f'public_relations/whats_new/{yr}{section}.html')
            rows = re.findall(r'<tr\b[^>]*>(.*?)</tr>', source.read_text(), flags=re.S | re.I)
            for row in rows:
                plain = re.sub(r'<[^>]*>|\s+', '', row)
                rule = r'年度(?:政府予算案|予算政府案)が閣議決定' if tag else '国債発行計画'
                if not re.search(rule, plain):
                    continue
                m = re.search(r'令和(\d+)年(\d+)月(\d+)日', plain)
                assert m and int(m[1]) + 2018 == yr
                date = f'{yr}-{int(m[2]):02}-{int(m[3]):02}'
                if tag:
                    add(date, 'Cabinet', fn, 'Cabinet approval of initial budget')
                elif int(m[2]) != 12:
                    add(date, 'Revision', fn, 'JGB issuance plan revision')
    plan = fetched('plan.html', MOF + 'english/policy/jgbs/debt_management/plan/index.htm')
    assert 'issuanceplan260603.pdf' in plan.read_text()
    add('2026-06-03', 'Revision', 'plan.html', 'FY2026 supplementary issuanceplan260603.pdf')
    cal = pd.DataFrame(events).sort_values('date').set_index('date')
    assert cal.index.is_unique and (cal.index <= END).all()
    cal['url'] = cal.source.map(lambda x: RECEIPTS[x]['url'])
    return cal


def grid_state(asset, mark, y2, kind):
    """Never compress missing Japanese share closes when constructing their lookbacks."""
    from common import states, fx
    z = states(asset, px=mark.dropna(), y2=y2, kind=kind, local=asset != 'USDJPY')
    if asset in ('Nikkei', 'Banks'):
        raw = fx.state(mark)
        z = z.reindex(mark.index)
        for src, dest in [('fx_5d_pct', 'w'), ('fx_21d_pct', 'm'), ('z_5d', 'zw'),
                          ('z_21d', 'zm'), ('above_50', 'ma50'), ('above_200', 'ma200'),
                          ('rv_ratio', 'rv')]:
            z[dest] = raw[src]
        for n in (5, 21):
            z['w_start' if n == 5 else 'm_start'] = mark.index.to_series().shift(n)
        for n in (50, 200):
            z[f'mean{n}'] = mark.rolling(n).mean()
    return z


def screen(j, cal):
    # A 20-session window includes the signal close. Round only to the source precision.
    run = (100 * j['10Y'].diff(5)).round(1)
    mask = run.ge(15) & run.shift().rolling(19).max().lt(15)
    jumps = run[mask & (run.index.year >= 1999)]
    assert cal.index.isin(j.index).all()
    around = pd.Series('outside', index=jumps.index, name='context')
    around.loc[around.index.year < 2020] = 'early / incomplete calendar'
    offsets = j.index.get_indexer(jumps.index)[:, None] - j.index.get_indexer(cal.index)
    for i, offset in enumerate(offsets):
        closest = abs(offset).argmin()
        if abs(offset[closest]) <= 5:
            around.iloc[i] = f'{int(offset[closest]):+} vs {cal.index[closest]:%Y-%m-%d}'
        elif j.index.get_loc(around.index[i]) + 5 >= len(j):
            around.iloc[i] = 'open window'
    assert jumps.index[-1] == pd.Timestamp('2026-12-21')
    return jumps, around


def moves(x, kind, calendar, horizons, budget=False):
    """Exact Tokyo endpoints. No shifting along shortened per-asset calendars."""
    values = x.reindex(calendar)
    start = values.shift(1) if budget else values
    out = pd.DataFrame(index=calendar)
    out['start_date'] = calendar.to_series().shift(1 if budget else 0)
    out['start_mark'] = start
    for h in horizons:
        end = values.shift(-h)
        move = (end / start - 1) * 100 if kind == 'price' else (end - start) * 100
        out['D0' if h == 0 else f'+{h}'] = move.round(8)
        out[f'end_{h}'] = calendar.to_series().shift(-h)
    return out.loc['1999':]


def build():
    from common import record, price, report_states
    j = jgbs()
    cal = announcements()
    y = j['10Y']
    jumps, around = screen(j, cal)
    cal.to_csv(CODE / 't08_announcements.csv')
    equity = banks()
    refs = {'JGB10': (y, 'yield', '10y JGB, bp'),
            'JGB20-10': (j['20Y'] - y, 'yield', '20y less 10y, bp'),
            'USDJPY': (price('USDJPY'), 'price', 'USDJPY, %'),
            'Nikkei': (price('Nikkei').reindex(j.index), 'price', 'Nikkei 225, %'),
            'Banks': (equity.reindex(j.index).loc[equity.index[0]:], 'price', 'TOPIX Banks ETF, %')}
    assert refs['Nikkei'][0].loc['2026-12-21':].notna().all()
    frames, bases, nearest = {}, {}, {}
    fields = ['+1', '+5', '+20']
    for asset, (x, kind, label) in refs.items():
        base = moves(x, kind, j.index, (1, 5, 20))
        z = grid_state(asset, x, j['2Y'], kind)
        events = jumps.index[jumps.index >= x.index.min()]
        prior = z.reindex(events - pd.Timedelta(days=1), method='ffill', tolerance=pd.Timedelta(days=8))
        prior.index = events
        assert (prior.pre < events).all(), asset
        d = prior.join(base).join(around).join(jumps.rename('five_bp'))
        d['event'] = events
        detail = ('New York marks on the same dates, net long = long JPY.' if asset == 'USDJPY'
                  else 'Tokyo marks.' if asset != 'Banks'
                  else 'Tokyo prices from Jan 2008. Missing 21 Dec 2026 auction stays unknown.')
        window = ('First ≥15 bp in five sessions after 19 clear sessions, 1999–23 Dec 2026. '
                  'Pre = last close before signal. From signal close to +1 / +5 / +20 MoF sessions. '
                  'Longer horizons are background, not caused by the event. ' + detail)
        nearest[asset] = record('08', asset, d, prior.iloc[-1], fields, window, label, base=base)
        frames[asset], bases[asset] = d, base

    # Budget D0 is the first local session of the announcement. No later session
    # is pulled forward, including the turn from 2024 to 2025.
    days = cal.index[cal.type == 'Cabinet']
    pre = grid_state('JGB10', y, j['2Y'], 'yield')
    outcomes = moves(y, 'yield', j.index, (0, 1, 2), True)
    budget = pre.shift().loc[days].join(outcomes)
    budget['event'] = days
    nearest['Cabinet'] = record('08', 'JGB10', budget, pre.iloc[-1], ['D0', '+1', '+2'],
        'Dated December decisions, prior MoF close to D0 / +1 / +2 Tokyo closes, cumulative bp. '
        '1999–23 Dec 2026. Reference 23 Dec 2026. Base = all MoF sessions with those endpoints.',
        'December Cabinet · 10y JGB, bp', base=outcomes)
    frames['Cabinet'], bases['Cabinet'] = budget, outcomes
    report_states('08', 'Japan · yield jumps and Cabinet budgets')
    pd.DataFrame(RECEIPTS.values()).to_csv(CODE / 't08_sources.csv', index=False)
    return frames, bases, nearest, refs


def month_groups(jumps, ordinary, yield10):
    """At end of prior session, as for C12. All signs use the same endpoints."""
    move = 100 * yield10.diff(21).shift(1)
    groups = []
    for sign in [-1, 1]:
        hist = jumps.loc[jumps.m * sign > 0, '+5'].dropna()
        comp = ordinary.loc[move.reindex(ordinary.index) * sign > 0, '+5'].dropna()
        groups.append((hist, comp))
    return groups


def fall_count(x):
    return f'{(x < 0).sum():,}/{x.count():,}'


def plot(groups):
    """A dot per mature episode, with the distribution shown at its actual scale."""
    from common import plt, fmt, NAVY, TEAL, BRICK, GREY, finish
    fig, ax = plt.subplots(figsize=(9.6, 4.2))
    fig.subplots_adjust(left=.20, right=.964, top=.745, bottom=.26)
    fig.text(.035, .958, 'JGB 10y after a 15 bp weekly rise', size=15, weight='bold', va='top')
    fig.text(.035, .865, 'Change from the first qualifying close to the fifth Tokyo close after it (bp)   •   1999–23 Dec 2026',
             color=GREY, va='top', size=10)
    ax.set_xlim(-17, 26)
    ax.set_ylim(-.68, 1.46)
    ax.set_xticks(range(-15, 26, 5))
    ax.tick_params(axis='x', pad=7)
    ax.set_yticks([])
    ax.grid(axis='x')
    ax.axvline(0, color=NAVY, lw=1.05)
    for i, (hist, comp) in enumerate(groups):
        y = 1 - i
        color = (TEAL, BRICK)[i]
        ax.text(-.22, y + .09, ('Prior 21d down', 'Prior 21d up')[i], color=color,
                transform=ax.get_yaxis_transform(), fontsize=10.5, weight='bold', va='center')
        ax.text(-.22, y - .16, f'{fall_count(hist)} fell', color=NAVY,
                transform=ax.get_yaxis_transform(), fontsize=9.5, va='center')
        stack = []
        for value in hist.sort_values():
            # Minimal vertical offsets show close and overlapping changes without distorting x.
            for k in [0, .16, -.16, .32]:
                if all(abs(value - a) > .77 or k != b for a, b in stack):
                    break
            stack.append((value, k))
            ax.scatter(value, y + k, s=76, color=color, edgecolors='white', lw=.8, zorder=3)
        ax.text(-16.6, y - .41,
                f'Median {fmt(hist.median(),1)} bp    /    All same-state starts {fmt(comp.median(),1)} bp, {fall_count(comp)} fell',
                color=GREY, fontsize=9.0, va='center', zorder=4,
                bbox=dict(facecolor='white', edgecolor='none', pad=.4))
    finish(fig, '08', 'MoF constant maturities. Each dot is a ≥15 bp five-session increase after 19 clear sessions. '
           'Prior month ends one close earlier. The 21 Dec signal is unfinished. Background only, not caused by the event.')


def fiscal_detail(frames, bases, refs):
    from common import fmt, table
    lines = ['# 8. Japan · budget and issuance timing',
             '[Scan](../stands_out.md) · [Dated announcements](t08_announcements.csv) · '
             '[Event ledger](t08_events.csv) · [Source receipts](t08_sources.csv)',
             'A jump is the first 10y yield rise of at least 15 bp over five MoF sessions in 20 sessions. '
             'Near means within five MoF sessions on either side of an initial budget or issuance revision. '
             'The join uses future dates for historical labels only. Exclude early years lacking a revision '
             'calendar from this comparison. The 21 Dec 2026 timing window remains open.',
             '## Two dated overlaps and the other seven classified jumps',
             'From signal close through the +1 / +5 / +20 MoF closes. The dates in the two middle case columns '
             'are the jump dates, one observation per column. Remaining columns show medians with n. '
             'Controls comprise all 2020–23 Dec 2026 starts with those endpoints. '
             'USDJPY uses New York marks on the same dates. Longer horizons are background, not caused by the event.']
    names = ['+1', '+5', '+20']
    rows = []
    days = frames['JGB10'].index[frames['JGB10'].context.str.contains('vs')]
    assert days.strftime('%F').tolist() == ['2022-12-20', '2025-03-10']
    for key, (_, _, label) in refs.items():
        d = frames[key]
        other = d[d.context.eq('outside')]
        base = bases[key].loc['2020':]
        by_date = [' / '.join(fmt(d.at[day, h]) for h in names) for day in days]
        med = [' / '.join(f'{fmt(group[h].median())} ({group[h].count():,})' for h in names)
               for group in (other, base)]
        rows.append([label, *by_date, *med])
    lines.append(table(['Close to +1 / +5 / +20', '20 Dec 2022, 3 before 23 Dec budget',
                        '10 Mar 2025, 3 after 5 Mar revision', 'Outside ±5', 'All starts'], rows))
    lines += ['## December Cabinet decisions',
              'Cumulative 10y yield change in bp from previous MoF close. D0 is the dated local decision session. '
              'The next two MoF closes can cross the year-end break. No assumption on the intraday announcement time. '
              'December 1999 and 2019–25 are date-verified. The intervening budget calendar is incomplete.',
              'One observation per row. The final rows show all dated decisions and all eligible 1999–23 Dec 2026 '
              'starts on the same prior-close basis.']
    budget = frames['Cabinet']
    rows = [[f'{r.start_date:%Y-%m-%d}', f'{r.event:%Y-%m-%d}', f'{r.end_1:%Y-%m-%d}',
             f'{r.end_2:%Y-%m-%d}', *[fmt(r[f], 1) for f in ['D0', '+1', '+2']]] for _, r in budget.iterrows()]
    for label, group in [('Decisions', budget), ('All starts', bases['Cabinet'])]:
        rows.append([label, 'Median (n)', '', '',
                     *[f'{fmt(group[f].median())} ({group[f].count():,})' for f in ['D0', '+1', '+2']]])
    lines.append(table(['Start', 'D0', '+1', '+2', 'D0 bp', '+1 bp', '+2 bp'], rows))
    (CODE / 't08_fiscal.md').write_text('\n\n'.join(lines) + '\n')


def main():
    from common import fmt, table
    frames, bases, near, refs = build()
    fiscal_detail(frames, bases, refs)
    d, b, y = frames['JGB10'], bases['JGB10'], refs['JGB10'][0]
    splits = month_groups(d, b, y)
    down, downbase = splits[0]
    assert (d.m.lt(0) == d.ma50.eq(0)).all()
    plot(splits)

    def pair(v, a):
        return f'{fmt(v.median())} ({v.count():,}) / {fmt(a.median())} ({a.count():,})'

    def bp(v):
        return f'{fmt(v.median(), 1)} bp'

    rows = [[label, *[pair(frames[key][h], bases[key][h]) for h in ('+1', '+5', '+20')]]
            for key, (_, _, label) in refs.items()]
    rows += [[f'10y · prior 21d {tag}, bp', *[pair(sub[h], b.loc[mask.reindex(b.index), h])
                                              for h in ('+1', '+5', '+20')]]
             for tag, sub, mask in [('down', d[d.m < 0], y.diff(21).shift() < 0),
                                    ('up', d[d.m > 0], y.diff(21).shift() > 0)]]
    screen_table = table(['Median (n) / all comparable starts (n)', '+1', '+5', '+20'], rows)
    n_early = sum(down.index.year < 2005)
    now = d.iloc[-1]
    after = (y.iloc[-1] - now.start_mark) * 100
    ref_day = now.event.strftime('%d %b')
    signal = f'{ref_day} 2026'
    headline = (f'JGB 10y rose ≥15 bp in five sessions on {signal}, first in 20. '
                f'When the prior 21-session move through the preceding close was negative, the yield fell '
                f'in {fall_count(down)} cases from signal close to +5 Tokyo closes, median {bp(down)}.')
    benchmark = (f'All prior-down starts over the same +5 window, 1999–23 Dec 2026, '
                 f'{fall_count(downbase)} fell, median {bp(downbase)}. '
                 f'All starts {fall_count(b["+5"])}, {bp(b["+5"])}.')
    caveat = (f'{n_early}/{len(down)} cases predate 2005. This window is already two sessions old, '
              f'{fmt(after, 1)} bp from {ref_day} through 23 Dec. Background, not caused by the event.')
    obj = dict(topic='Japan · 10y JGB yield jumps and December budgets', headline=headline, n=len(down),
               base_rate=benchmark, caveat=caveat, assets=['JGB 10y','JGB 20y minus 10y','USDJPY',
               'Nikkei 225','TOPIX Banks ETF'], as_of='2026-12-23', why_rejected='')
    bullet = (f'- **JGB 10y, {ref_day} signal close → +5 Tokyo closes.** After ≥15 bp in five sessions '
              f'(first in 20) with the prior 21 sessions down, yields fell {fall_count(down)} '
              f'(median {bp(down)}) vs {fall_count(downbase)} ({bp(downbase)}) on all prior-down starts. '
              f'{n_early}/{len(down)} predate 2005. Already {fmt(after,1)} bp by +2. Background, not caused by the event.')
    neighbours = ', '.join(f'{r.event:%Y-%m-%d} {fmt(r["+5"],1)}' for _, r in near['JGB10'].iterrows())
    budget = frames['Cabinet']
    budget_table = table(['December Cabinet day','D0','+1','+2'],
        [[f'{r.event:%Y-%m-%d}', *[fmt(r[f], 1) for f in ['D0', '+1', '+2']]] for _, r in budget.iterrows()] +
        [['Median (n) / all starts (n)', *[pair(budget[h], bases['Cabinet'][h]) for h in ('D0', '+1', '+2')]]])
    fiscal_cases = d[d.context.str.contains('vs')]['+5']
    body = [
        '## 8. Japan · 10y JGB yield jumps and December budgets',
        f'**{ref_day} was the first ≥15 bp rise over five sessions in 20 closes** '
        f'({fmt(now.five_bp,1)} bp, after 19 clear sessions). The 10y reached {y.iloc[-1]:.3f}% '
        f'on 23 Dec, {fmt(after,1)} bp since the signal. The prior 21 sessions through 18 Dec were '
        f'{fmt(now.m,1)} bp. After a down month, yields ended lower five Tokyo closes later in {fall_count(down)} vs '
        f'{fall_count(downbase)} for all prior-down starts. {n_early} of the {len(down)} predate 2005. '
        'The 50-session mean split picks the same cases.',
        '1999–23 Dec 2026, signal close to +1 / +5 / +20 MoF sessions. Use Tokyo marks and same-date NY '
        'USDJPY. Longer horizons are background, not caused by the event. All starts include signals. '
        'Bottom rows match the prior 21-session sign on both sides.',
        screen_table,
        f'**Five nearest to 18 Dec** by prior 10y state, in order, bp from signal close to +5 Tokyo closes — {neighbours}. '
        '[All pre-event splits and five nearest](code/t08_states.md) include local 2y changes and published '
        'JPY and Nikkei leveraged funds where available.',
        f'**The two jumps within ±5 MoF sessions of a budget or issuance plan diverged.** '
        f'From signal close to +5 the 10y moved {fmt(fiscal_cases.iloc[0],1)} bp after 20 Dec 2022 and '
        f'{fmt(fiscal_cases.iloc[1],1)} bp after 10 Mar 2025. [Two near, seven outside](code/t08_fiscal.md) '
        'since 2020. Earlier coverage is incomplete and the 21 Dec window is open.',
        '<details>\n<summary>December Cabinet days · 10y bp from prior MoF close to decision close, +1 and +2</summary>\n\n'
        + budget_table + '\n\n[Actual start and end dates](code/t08_fiscal.md) · [Announcement sources](code/t08_announcements.csv). '
        'One observation per date. Announcement times are unknown.\n\n</details>',
        '![JGB 10y yield change over five Tokyo closes, by prior 21-session direction](charts/t08.png)',
        '[MoF yields and Yahoo 1615.T](code/t08_sources.csv) · [Shared prices](code/README.md). '
        'Bank ETF prices start in 2008. Its 21 Dec 2026 close is missing, so that return stays unknown. '
        '**Sources wanted** — 1615.T closing auction on 21 Dec and National Diet Library budget archives for 2000–18 plus earlier issuance revisions, '
        'outside the allowlist.']
    for ext, payload in [('md', '\n\n'.join(body)), ('bullet', bullet),
                         ('json', json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False))]:
        (CACHE.parent / f't08.{ext}').write_text(payload + '\n')


if __name__ == '__main__':
    main()
