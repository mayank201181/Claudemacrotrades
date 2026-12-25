"""Nearby Brent jumps and dated Gulf / Red Sea disruption reports.
Run from research/d09 after the shared prices. The hand-coded tags never use outcomes.
"""
import json
import pickletools
import re
import tarfile

import numpy as np
import pandas as pd

from common import BRICK, GREY, NAVY, TEAL, chart, finish, fmt, price, publish, record, states, table
from news import headlines, wires
from sources import CACHE, CODE, END, HOSTS, NY, fetch, verify

ID = '02'
TITLE = 'Brent jumps on Gulf and Red Sea disruption reports'
MARKETS = {'Brent': 'Brent %', 'US10Y': 'US 10y bp', 'USBE10': 'US 10y breakeven bp',
           'USDINR': 'USDINR %', 'USDKRW': 'USDKRW %'}
H = (1, 5, 20)
KEYS = [f'+{h}' for h in H]
CLOCK = ('1990–22 Dec 2026. D is a ≥3.5% close-to-close rise in nearby Brent. '
         'Each asset runs from its mark on D to the 1st, 5th and 20th subsequent observed marks. '
         'No same-date mark means no observation for that asset. USDINR and USDKRW generally use '
         'H.10 noon NY, before settlement. Breakevens begin in 2003. The base is every eligible jump. '
         'State ends at the last mark before D. The reference precedes 22 Dec.')
RETENTION = ('Retained at +5 is 100 × (Brent at +5 − prior close) / (D close − prior close). '
             'It may exceed 100% or fall below zero.')
TURN = '15 Dec–15 Jan inclusive, by D in each year'


def incidents():
    """Keep the dated judgment calls open for review. Check IDs against the downloaded files."""
    verify()
    HOSTS.add('codeload.github.com')
    for r in pd.read_csv(CODE / 't02_sources.csv').itertuples():
        if r.file == 'wires.zip':
            wires()
            m = json.loads((CACHE / 'wires.zip.meta').read_text())
            assert m['url'] == r.url and m['sha256'] == r.sha256
        else:
            fetch((r.file, r.url, r.sha256))
    tags = pd.read_csv(CODE / 't02_incidents.csv', parse_dates=['event', 'report_date'])
    assert tags.event.is_unique and tags.event.is_monotonic_increasing
    assert set(tags.area) == {'Gulf', 'Red Sea'}
    assert (tags.report_date <= END).all()
    assert 'of 6 August 1990' in (CACHE / 't02_UN661.txt').read_text()
    assert 'Kuwaiti oil facilities are destroyed' in (CACHE / 't02_chron_README.md').read_text()
    # Only literal string metadata is needed. Never deserialize third-party archives.
    strings = {p: s for _, s, p in pickletools.genops((CACHE / 't02_20150326.pkl').read_bytes())
               if isinstance(s, str)}
    assert 'warn ships not to approach Yemen ports' in strings[8909]
    ids = tags[tags.file == 'wires.zip']
    news = headlines(r'(?i)hormuz|iran|iraq|gulf|kuwait|saudi|qatar|houthi|tanker|suez|red sea|fujairah',
                     start='2019-07-10', end='2026-07-23')
    for row in ids.itertuples():
        item, = news[news.article_id == row.locator].itertuples()
        assert item.provider == row.source and item.publication_day == row.report_date.date()
        assert item.headline_semantics == 'exact_string_from_attributed_metadata'
    latest = tags[tags.file == 't10_asia.tar.gz'].set_index('locator')
    found = set()
    with tarfile.open(CACHE / 't10_asia.tar.gz') as bundle:
        for f in bundle:
            if not re.search(r'/data/archive/2026-..-..\.json$', f.name):
                continue
            if pd.Timestamp(f.name[-15:-5]) not in latest.event.values:
                continue
            for item in json.load(bundle.extractfile(f))['items']:
                if item['id'] not in latest.index:
                    continue
                key = item['id']
                stamp = pd.Timestamp(item['time']).tz_convert(NY)
                assert stamp.date() == latest.at[key, 'event'].date()
                assert stamp.strftime('%H:%M') == latest.at[key, 'time_ny'] < '14:30'
                assert '油轮' in item['title']
                found.add(key)
    assert found == set(latest.index)
    return tags.set_index('event')


def exposures(tags):
    p = price('Brent')
    change = p.pct_change() * 100
    idx = change[(change.index.year >= 1990) & (change >= 3.5)].index
    assert tags.index.isin(idx).all() and idx[-1] == END
    d = pd.DataFrame(index=idx).rename_axis('event')
    d['jump_pct'] = change
    d['incident'] = idx.isin(tags.index)
    d['area'] = tags.area
    d['turn'] = (idx.strftime('%m%d') >= '1215') | (idx.strftime('%m%d') <= '0115')
    d['retained5'] = 100 * (p.shift(-5) - p.shift()).reindex(idx) / p.diff().reindex(idx)
    d['prior_Brent'] = p.shift()
    d['D_Brent'] = p
    d['Brent_plus5'] = p.shift(-5)
    st = states('Brent').shift().reindex(idx)
    for k in ['net', 'pctile', 'report', 'released']:
        d['mm_' + k] = st[k]
    d['context'] = d.area.fillna('Other or unverified')
    assert d.mm_released.dropna().lt(d.mm_released.dropna().index).all()
    return d


def panels(d):
    frames = {}
    for asset, label in MARKETS.items():
        x = price(asset)
        is_rate = asset in ('US10Y', 'USBE10')
        state = states(asset, kind='yield' if is_rate else 'price')
        panel = state.shift().join(d, how='inner').sort_index()
        panel = panel.dropna(subset=['pre'])
        panel['event'] = panel.index
        panel['entry'] = x
        assert (panel.pre < panel.event).all() and panel.index.max() == END
        for h in H:
            move = x.shift(-h) - x if is_rate else x.shift(-h) / x - 1
            panel[f'+{h}'] = (move * 100).round(9)
            panel[f'end{h}'] = x.index.to_series().shift(-h)
        assert panel.loc[END, KEYS].isna().all()
        target = panel.loc[END, state.columns]
        outcomes = KEYS + (['retained5'] if asset == 'Brent' else [])
        text = f'{label}. {CLOCK}' + (f' {RETENTION}' if asset == 'Brent' else '')
        for use, name in [(True, 'Incident'), (False, 'Other jumps')]:
            record(ID, asset, panel[panel.incident.eq(use)], target, outcomes, text,
                   label=label + ' · ' + name, base=panel)
        frames[asset] = panel
    return frames


def cell(x, digits=2):
    return f'{fmt(x.median(), digits)} ({x.count():,})' if x.count() else '— (0)'


def triple(df, key, digits=2):
    return ' / '.join(cell(x[key], digits) for x in (df[df.incident], df[~df.incident], df))


def splits(panel):
    yield 'All jumps', panel
    yield 'Rank ≤50', panel[panel.mm_pctile <= 50]
    yield 'Rank >50', panel[panel.mm_pctile > 50]
    yield 'No prior rank', panel[panel.mm_pctile.isna()]
    yield '15 Dec–15 Jan', panel[panel.turn]


def annex(frames):
    path = [f'# {TITLE}', '[Scan](../stands_out.md) · [Incident register](t02_incidents.csv) · '
            '[Pre-event states](t02_states.md) · [Price and report dates](t02_events.csv) · '
            '[Source receipts](t02_sources.csv)', CLOCK, RETENTION,
            '## Which days count',
            'Report-day association only. Include a dated Gulf production or export interruption, '
            'a physical threat to an oil installation or commercial ship, or a shipping restriction '
            'or diversion on the Gulf, Hormuz or Red Sea route including Suez. Claims and foiled '
            'attacks can qualify. Generic hostilities, forecasts and diplomatic threats alone do not. '
            'Use D or intervening non-trading days. Separate reports about a continuing disruption '
            'can count more than once. Reports without intraday stamps can follow the settlement.',
            'The early sample is thin. The Fed dates the Kuwait invasion, Resolution 661 dates the '
            'embargo, a retrospective chronology dates the January 1991 destruction and a Reuters '
            'archive dates the 2015 shipping warning. The May 2002 Fed Greenbook mentions an Iraqi '
            'export suspension without the day, so the April jumps remain in Other. '
            'The headline archive runs to 22 Aug 2026. The later archive begins 25 Sep. '
            'Coverage varies by provider and year. The residual includes unverified incidents, '
            'other regions, policy changes and non-supply shocks. Generic contracts roll and may '
            'add spread changes to the returns. The final two closes use the same February contract.',
            '## Managed money and year-end',
            'Median (n) in each cell, **incident / other / all jumps** within each row. '
            'Use the last public CFTC NYMEX Brent Last Day managed-money net at the Brent pre-close. '
            'Rank is its trailing three-year percentile with at least 52 observations. '
            'Contract 06765T is a proxy for positioning in the larger Brent market. '
            'Unranked dates enter the full sample. The turn is ' + TURN + '. Story unknown.']
    for asset, z in frames.items():
        rows = [[name, *[triple(group, key) for key in KEYS]] +
                ([triple(group, 'retained5', 1)] if asset == 'Brent' else [])
                for name, group in splits(z)]
        path.extend([f'### {MARKETS[asset]}', table(['Split', *KEYS] +
                     (['Retained +5 %'] if asset == 'Brent' else []), rows)])
    path += ['## Individual year-end jumps',
             'Each event from ' + TURN + '. D to +1 / +5 / +20 marks in each asset. '
             'A blank dash denotes a missing same-day mark or an unfinished horizon. '
             'Each retained figure compares +5 with the Brent close before D.']
    turn = frames['Brent'].loc[lambda z: z.turn]
    rows = []
    for date, r in turn.iterrows():
        cells = [' / '.join(fmt(z.at[date, k]) if date in z.index else '—' for k in KEYS)
                 for z in frames.values()]
        rows.append([str(date.date()), r.context, fmt(r.jump_pct), *cells, fmt(r.retained5, 1)])
    path.append(table(['D', 'Group', 'D %', *MARKETS.values(), 'Retained %'], rows))
    (CODE / 't02_detail.md').write_text('\n\n'.join(x.rstrip() for x in path) + '\n')


def figure(brent):
    fig, ax = chart('How much of the Brent jump was left five sessions later?',
                    'Median retained (%) by prior managed-money rank   ·   Nearby Brent, 1990–22 Dec 2026', 4.25)
    subset = list(splits(brent))[:3]
    x = np.arange(len(subset))
    for j, (name, colour, select) in enumerate([
        ('Gulf / Red Sea', TEAL, lambda v: v[v.incident]),
        ('Other jumps', BRICK, lambda v: v[~v.incident]),
        ('All jumps', NAVY, lambda v: v)]):
        rows = [select(df).retained5.dropna() for _, df in subset]
        med = [r.median() for r in rows]
        pos = x + (j-1)*.239
        ax.barh(pos, med, height=.193, color=colour, label=name)
        for y, r in zip(pos, rows):
            ax.text(r.median()+2, y, f'{r.median():.1f}%  (n={len(r)})', color=colour, va='center', fontsize=9,
                    bbox={'facecolor': 'white', 'edgecolor': 'none', 'pad': .25})
    ax.set_xlim(0, 156)
    ax.set_xticks(np.arange(0, 151, 25))
    ax.set_yticks(x, ['All ranks\n+ missing', 'Rank ≤50', 'Rank >50'])
    ax.invert_yaxis()
    ax.grid(axis='y', visible=False)
    ax.grid(axis='x')
    ax.axvline(100, color=GREY, lw=.85, ls='--', alpha=.9, zorder=1)
    ax.legend(loc='lower left', bbox_to_anchor=(-.11, .975), ncol=3, fontsize=9)
    ax.set_position([.17, .223, .757, .498])
    finish(fig, ID, 'D ≥ +3.5% close to close. Retained = 100 × (price five closes after D − D−1 close) / '
           '(D close − D−1 close). Rank uses the last public NYMEX managed-money net before D. '
           'Missing ranks enter the first group. Incident days can overlap.')


def write_report(frames):
    b = frames['Brent']
    reports = b[b.incident]
    observed = reports.retained5.dropna()
    other = b[~b.incident].retained5.dropna()
    all_days = b.retained5.dropna()
    latest = b.loc[END]
    assert latest.incident and latest.turn and latest.mm_pctile <= 50
    turn = b[b.turn]
    assert not turn.loc[turn.incident, 'retained5'].notna().any()
    recent = reports[reports.index.year == 2026]
    high = b[b.mm_pctile > 50]
    low = b[b.mm_pctile <= 50]
    body_rows = [[MARKETS[a], *(triple(z, k) for k in KEYS)] for a, z in frames.items()]
    headline = (f'Five closes after ≥3.5% Brent jumps with incident reports, the median share of '
                f'the initial close-to-close gain remaining was {observed.median():.1f}%.')
    base = (f'At +5 the median was {all_days.median():.1f}% across all jumps (n={len(all_days)}) '
            f'and {other.median():.1f}% for other jumps (n={len(other)}).')
    caveat = (f'{len(recent)} of {len(reports)} incident days are in 2026. Reports overlap, '
              'older coverage is sparse and Other includes unverified cases.')
    why = (f'Gulf and Red Sea incidents did not make the jump last longer. The median share retained at +5 was '
           f'{observed.median():.1f}% (n={len(observed)}) vs {all_days.median():.1f}% '
           f'across all jumps (n={len(all_days)}).')
    body = f"""**22 Dec qualified.** A tanker strike in Iraqi waters was reported by 09:12 NY. February Brent rose {latest.jump_pct:.2f}% from 21 to 22 Dec. The live generic had rolled to March. Incident days retained a median {observed.median():.1f}% of the initial dollar gain at +5 (n={len(observed)}). {base}

**Medians (n), incident / other / all jumps.** {CLOCK}

{table(['Asset', *KEYS], body_rows)}

**Managed money.** NYMEX Brent net ranked at the {latest.mm_pctile:.0f}th percentile before 22 Dec. From D to +5, Brent % in the same column order was {triple(low, '+5')} at ranks ≤50 and {triple(high, '+5')} above 50.

**15 Dec–15 Jan.** All {int(turn.incident.sum())} tagged days fell this December. None has reached +5. The other {len(turn[~turn.incident])} seasonal jumps retained {turn.retained5.median():.1f}% at +5, identical to all completed seasonal cases (n={turn.retained5.count()}). Story unknown. {caveat}

[Dated reports](code/t02_incidents.csv) · [All turn dates, formula and positioning splits](code/t02_detail.md)"""
    figure(b)
    publish(ID, TITLE, body, headline, len(observed), caveat, list(MARKETS),
            wanted=['Complete incident timestamps before 2016 and from 23 Aug to 24 Sep 2026. '
                    'NBER working paper 16790 returned HTTP 403. The EIA chronology link redirected '
                    'and the Iraq country PDF was unavailable.'],
            base_rate=base, why_rejected=why)


if __name__ == '__main__':
    tags = incidents()
    frames = panels(exposures(tags))
    annex(frames)
    write_report(frames)
