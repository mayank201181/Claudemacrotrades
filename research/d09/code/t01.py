"""SOX first breaks. Run from research/d09 after markets.py."""
import json
import pickletools
import numpy as np
import pandas as pd

from common import BRICK, GREY, NAVY, TEAL, chart, finish, fmt, price, publish, record, states, table
from news import headlines, wires
from sources import CACHE, CODE, END, NY, fetch, verify

ID = '01'
TITLE = 'Semiconductors after a first 4% fall'
ASSETS = ('SOX', 'NDX', 'KOSPI', 'TAIEX', 'Nikkei', 'HSCEI', 'USDKRW', 'USDTWD')
H = [1, 5, 20]
KEYS = [f'+{h}' for h in H]
WINDOW = ('Jan 1995–22 Dec 2026. D is a SOX US session. US starts at the D close. '
          'Asian indices and FX start at the first observed mark strictly after that close. '
          'Measure simple % to the 1st, 5th and 20th subsequent marks in that series. '
          'Base uses all US starts with matching endpoints, including overlapping windows.')
FX = ('FX uses H.10 noon New York through November 2026, then 17:00 NY indications. '
      'These proxy local closes. A positive USD cross means local depreciation.')

# The broad market story is not necessarily the chip-specific driver. Reserve the
# named groups for a link to equity weakness in contemporaneous reports. Mixed
# drivers stay separate. No subsequent returns are used for these assignments.
# Early archive offsets locate text fields only. Never load executable objects.
EARLY = {
    '2007-10-19': ('20071019', 38361, 'anniversary', 'Broad equity decline'),
    '2008-01-04': ('20080104', 10781, 'downgrade', 'Intel downgrade'),
    '2008-03-19': ('20080319', 273542, 'Oil', 'Oil and profit taking'),
    '2008-06-26': ('20080626', 373208, 'banking', 'Bank concerns and tech outlook'),
    '2008-09-03': ('20080903', 201849, 'growth', 'Global growth concerns'),
    '2009-10-01': ('20091001', 106838, 'worst day', 'Broad decline'),
    '2010-01-22': ('20100122', 46381, 'Bank curbs', 'Bank restrictions'),
    '2010-04-30': ('20100430', 45012, 'glut', 'Samsung inventory concern'),
    '2010-06-04': ('20100604', 47484, 'jobs', 'Jobs and Europe'),
    '2010-08-11': ('20100811', 313114, 'semis', 'Broad tech selloff'),
    '2011-08-04': ('20110804', 102817, 'selloff', 'Broad decline'),
    '2011-11-09': ('20111109', 117005, 'debt', 'European debt stress'),
    '2012-06-01': ('20120601', 58687, 'jobs', 'US jobs'),
    '2014-10-10': ('20141011', 116684, 'Microchip warning', 'Microchip warning'),
    '2015-03-25': ('20150325', 101662, 'biotechs', 'Biotech and chips'),
    '2016-01-15': ('20160116', 29966, 'oil', 'Oil and China'),
    '2016-06-24': ('20160625', 23635, 'Brexit', 'UK vote'),
}
# Article ID prefixes in the pinned wire metadata. The first source has the
# event date. The 1 August tariff announcement supplies context for 5 August.
WIRE = {
    '2016-12-01': ('Other', 'Tech rotation', '456abab606'),
    '2017-05-17': ('Other', 'US political risk', 'f4450c480a'),
    '2017-11-29': ('Other', 'Banks over tech', '14a9414d65'),
    '2018-02-05': ('Other', 'Broad liquidation as yields retreated', '89aa9f1a17'),
    '2018-04-19': ('Earnings', 'TSMC results and handset warning', '4a807b06c7 a1d212c1e5 41f6190343'),
    '2018-10-10': ('Rates', 'Higher US rates and technology selloff', '171164c5a0'),
    '2019-05-13': ('Policy', 'Chinese tariff retaliation', '66d1db1b6d'),
    '2019-08-05': ('Policy', 'Tariff escalation via weaker yuan', 'de654319d0 e4e4e6440e'),
    '2020-02-24': ('Other', 'Pandemic', '267bd810ac'),
    '2020-06-11': ('Other', 'Virus and growth fears', '70cb110f5a'),
    '2020-09-03': ('Other', 'Megacap selling', '8c0ecc88a6'),
    '2021-01-27': ('Other', 'Short squeeze spillover', 'a3fa2c5593'),
    '2021-05-10': ('Other', 'Rotation to cyclicals', 'a1f1853a29'),
    '2021-12-16': ('Other', 'Growth to value', '230634b968'),
    '2022-01-18': ('Rates', 'Treasury yield jump', '10f6e83724'),
    '2022-04-05': ('Rates', 'Hawkish Brainard remarks', '6c4a87f463'),
    '2022-08-09': ('Earnings', 'Micron warning', 'abc9b06a94'),
    '2022-11-16': ('Earnings', 'Micron supply guidance and Target outlook', '10941148e3'),
    '2023-10-25': ('Other', 'US equities follow Alphabet lower, no direct chip attribution', '3d682d1876'),
    '2024-03-08': ('Other', 'No clear catalyst in coverage of the data', '4591050443'),
    '2024-04-19': ('Mixed', 'TSMC outlook, Netflix and geopolitics', '04ef1f3221 1609047c48 85fc940a2e'),
    '2024-07-17': ('Policy', 'Potential US export curbs and Taiwan comments', 'cd6f4a7de0 023b0e5c93'),
    '2024-09-03': ('Other', 'Nvidia selloff', '6617bd3f21'),
    '2024-10-15': ('Mixed', 'ASML guidance and possible US export caps', '4d96d72339'),
    '2025-01-27': ('Other', 'DeepSeek', '2b935e4963'),
    '2025-02-27': ('Mixed', 'Nvidia forecast and tariffs', '2afff1ba0a f080221c09'),
    '2025-10-10': ('Policy', 'Threat of higher China tariffs', '2aea8b80d0'),
    '2026-02-04': ('Mixed', 'AI concerns and US review of Nvidia exports', '2ee9edd0fb dacf322ccb'),
    '2026-05-15': ('Rates', 'Rising yields hit chip shares', '1ae665e947'),
}


def evidence(events):
    verify()
    for r in pd.read_csv(CODE / 't01_sources.csv').itertuples():
        if r.file == 'wires.zip':
            wires()
            data = json.loads((CACHE / 'wires.zip.meta').read_text())
            assert data['sha256'] == r.sha256 and data['url'] == r.url
        else:
            fetch((r.file, r.url, r.sha256))
    rows = []
    for day, (ref, pos, term, reason) in EARLY.items():
        file = f't01_{ref}.pkl'
        fields = {k: v for _, v, k in pickletools.genops((CACHE / file).read_bytes())
                  if isinstance(v, str) and pos - 250 < k <= pos}
        assert term in fields[pos]
        if day == '2014-10-10':
            # The archive date is the next day. Two article IDs carry 10 October.
            assert any('20141010' in s for s in fields.values())
            more = {k: v for _, v, k in pickletools.genops((CACHE / file).read_bytes())
                    if isinstance(v, str) and 58800 <= k <= 59001}
            assert 'chipmakers' in more[59001] and any('20141010' in s for s in more.values())
        rows.append((day, 'Earnings' if day == '2014-10-10' else 'Other', reason,
                     file, 'Reuters', pd.Timestamp(ref).date(), f'byte {pos}' +
                     (' and 59001' if day == '2014-10-10' else '')))
    names = headlines(r'(?i)stock|nasdaq|wall st|chip|tsmc|nvidia|tariff|rate|yield|hawkish|micron|trade war|Alphabet',
                      start='2016-12-01')
    for day, (group, reason, refs) in WIRE.items():
        for prefix in refs.split():
            r, = names[names.article_id.str.startswith(prefix)].itertuples()
            expected = '2019-08-01' if prefix == 'e4e4e6440e' else day
            assert str(r.publication_day) == expected, prefix
            rows.append((day, group, reason, 'wires.zip', r.provider, r.publication_day, r.article_id))
    file = 't01_2026-10-14.json'
    row, = [r for r in json.loads((CACHE / file).read_text())['items'] if r['id'] == '1agoodp']
    stamp = pd.Timestamp(row['time']).tz_convert(NY)
    assert str(stamp.date()) == '2026-10-14' and '加息押注' in row['title'] and '芯片股' in row['title']
    rows.append(('2026-10-14', 'Rates', 'CPI boosted hike pricing as chip shares fell',
                 file, row['source'], stamp.date(), row['id']))
    sources = pd.DataFrame(rows, columns=['us_day', 'driver', 'reason', 'file', 'provider',
                                          'report_date', 'locator'])
    sources.us_day = pd.to_datetime(sources.us_day)
    semantics = names.set_index('article_id').headline_semantics
    sources['archive_label'] = sources.locator.map(semantics)
    assert sources.loc[sources.file.eq('wires.zip'), 'archive_label'].notna().all()
    assert sources.us_day.isin(events.index).all()
    assert sources.groupby('us_day').driver.nunique().eq(1).all()
    ledger = events.rename('sox_pct').rename_axis('us_day').reset_index().merge(
        sources, how='left', on='us_day', validate='one_to_many')
    ledger['driver'] = ledger.driver.fillna('Unknown')
    ledger['reason'] = ledger.reason.fillna('No sufficiently specific dated report')
    assert ledger.loc[ledger.driver.eq('Unknown'), 'us_day'].dt.year.lt(2007).all()
    ledger.to_csv(CODE / 't01_drivers.csv', index=False, float_format='%.8g')
    return ledger.drop_duplicates('us_day').set_index('us_day').driver


def calendar():
    x = price('SOX')
    ret = x.pct_change(fill_method=None) * 100
    fall = ret.le(-4)
    first = fall & fall.shift(1).rolling(20).sum().eq(0)
    z = states('SOX')[['ma50', 'ma200']].shift(1).add_prefix('sox_').loc['1995':]
    z['sox_pct'] = ret
    z['signal'] = first
    z['driver'] = evidence(z.loc[z.signal, 'sox_pct'])
    assert z.signal.sum() == 83 and not z.signal.iat[-1] and fall.at[END]
    assert z.index[-1] == END and z.iloc[-1].sox_ma50 == 1 and z.iloc[-1].sox_ma200 == 0
    return z, ret.iloc[-21:-1][fall.iloc[-21:-1]]


def sample(name, cal):
    x = price(name)
    st = states(name)
    us = cal.index
    # A first local cash mark after the US close falls on a later date. H.10
    # is before US close. The December 17:00 NY bar on D is after US close.
    later = np.full(len(us), name not in ('SOX', 'NDX'))
    if name in ('USDKRW', 'USDTWD'):
        later &= us < pd.Timestamp('2026-12-01')
    event = us + pd.to_timedelta(later.astype(int), unit='D')
    idx = x.index.searchsorted(event)
    assert idx[-1] > 0
    ref = st.iloc[idx[-1] - 1]
    valid = (idx > 0) & (idx < len(x))
    k = idx[valid]
    frame = st.iloc[k - 1].copy().set_axis(us[valid])
    frame['us_day'] = us[valid]
    frame['event'] = event[valid]
    frame['entry'] = x.index[k]
    frame['open_mark'] = x.iloc[k].values
    assert (frame.pre < frame.event).all() and (frame.event <= frame.entry).all()
    assert (frame.entry - frame.us_day).dt.days.max() <= 14
    if name in ('SOX', 'NDX'):
        assert frame.entry.eq(frame.us_day).all()
    for h in H:
        frame[f'exit{h}'] = x.index.to_series().shift(-h).iloc[k].values
        frame[f'mark{h}'] = x.shift(-h).iloc[k].values
        frame[f'+{h}'] = ((frame[f'mark{h}'] / frame.open_mark - 1) * 100).round(10)
    frame = frame.join(cal)
    selected = frame[frame.signal].copy()
    selected['context'] = selected.us_day.dt.strftime('US %d %b %Y') + ' · ' + selected.driver
    assert selected.exit20.le(ref.pre).all()
    if name not in ('SOX', 'NDX'):
        assert selected.entry.gt(selected.us_day).all()
    note = ' Reference precedes the 22 Dec US repeat. For Asian rows event is D+1 local calendar date. See us_day for D.'
    if name in ('USDKRW', 'USDTWD'):
        note += ' ' + FX
    record(ID, name, selected, ref, KEYS, WINDOW + note, base=frame)
    return frame


def groups(frames):
    """Use the same D-to-entry map for both legs, including holiday collisions."""
    rows = []
    for name, x in frames.items():
        scope = [('All', x.signal, x.index >= '1995-01-01', 'All US starts')]
        for n in (50, 200):
            for k, label in [(1, 'Above'), (0, 'At or below')]:
                mask = x[f'sox_ma{n}'].eq(k)
                scope.append((f'{label} {n}d', x.signal & mask, mask, 'Same prior SOX trend'))
        for driver in ('Policy', 'Earnings', 'Rates', 'Mixed', 'Other', 'Unknown'):
            # Dated narrative coverage starts in 2007. Include all earlier dates
            # in the price-only scan, with their cause explicitly unknown.
            recent = driver != 'Unknown'
            scope.append((driver, x.driver.eq(driver), x.index >= ('2007' if recent else '1995'),
                          'All US starts since 2007' if recent else 'All US starts'))
        for label, sel, base, match in scope:
            assert not (sel & ~base).any()
            for h in KEYS:
                ev, ref = x.loc[sel, h].dropna(), x.loc[base, h].dropna()
                rows.append(dict(asset=name, group=label, horizon=h, n=len(ev), median=ev.median(),
                                 base_n=len(ref), base_median=ref.median(), comparison=match, window=WINDOW))
    data = pd.DataFrame(rows)
    data.to_csv(CODE / 't01_groups.csv', index=False, float_format='%.10g')
    return data.set_index(['asset', 'group', 'horizon'])


def cell(r, places=2):
    return f'{fmt(r["median"], places)} ({int(r.n):,}) / {fmt(r.base_median, places)} ({int(r.base_n):,})'


def row(data, asset, label):
    return [cell(data.loc[(asset, label, h)]) for h in KEYS]


def details(data, repeats):
    blocks = ['# Semiconductor falls by driver and prior SOX trend',
              '[Scan](../stands_out.md) · [Driver ledger](t01_drivers.csv) · [Public receipts](t01_sources.csv) '
              '· [Outcomes and dates](t01_events.csv) · [Full table](t01_groups.csv)',
              WINDOW + ' ' + FX,
              'The 22 Dec reference fails the first-fall rule. Prior qualifying declines within the '
              'last 20 sessions, each from the preceding SOX close, were ' +
              ', '.join(f'{d:%d %b} {fmt(v)}%' for d, v in repeats.items()) + ' in 2026. '
              'No subsequent observations are assigned to this reference.',
              'Each cell gives the event median % (n) / corresponding base median % (n). '
              'The SOX move is measured close to close. Require a fall of at least 4% with no such fall '
              'in the previous 20 sessions. Each SOX date has one vote, so multiple base dates can lead '
              'to the same Asian entry over a holiday. All eight assets span the 83 first falls. KOSPI and TAIEX include exchange Saturdays.',
              'Trend uses the SOX close one US session before D against the simple mean through that close. '
              'Each trend row compares all SOX starts in that trend. The first dates without a full '
              '200-session history drop out of that comparison only.',
              'Drivers are manual labels from dated headline metadata. Policy covers tariff escalation, '
              'including the 5 Aug 2019 yuan move after the 1 Aug tariff threat, and export curbs. '
              'Earnings includes outlooks and company guidance. Rates covers yield pressure and a hawkish '
              'repricing. Reports pointing in several directions remain mixed. Other includes broader market '
              'stories. A date without specific evidence, including every pre-2007 event, stays unknown. '
              'Attribution describes the reported narrative. It cannot establish causation. '
              'The driver ledger preserves the archive’s metadata labels. A quarantined label means '
              'the provider attribution is less certain. The price screen does not depend on these labels.',
              'Driver groups use all starts from 2007, when the archive screen begins. Unknown and All '
              'use all available dates since 1995. Repeated ledger dates correspond to multiple citations, '
              'never extra observations. Archive dates can follow the US session. The 10 Oct 2014 Microchip '
              'and market reports appear in the 11 Oct file with 10 Oct article identifiers.']
    for name in ASSETS:
        labels = data.loc[name].index.get_level_values('group').unique()
        blocks.extend([f'## {name}', table(['Prior SOX trend or driver', *KEYS],
                                          [[label, *row(data, name, label)] for label in labels])])
    (CODE / 't01_groups.md').write_text('\n\n'.join(blocks) + '\n')


def plot(data):
    fig, ax = chart('SOX followed its prior 200-day trend after the first fall',
                    'Median SOX return (%) from the US close on D to +1, +5 and +20 cash sessions   ·   1995–22 Dec 2026', 4.55)
    fig.subplots_adjust(left=.22, right=.74, top=.79, bottom=.21)
    ax.grid(False)
    ax.grid(axis='x')
    ax.axvline(0, lw=1, color=GREY)
    y = [5.4, 4.4, 3.4, 2, 1, 0]
    ax.axhline(2.7, color='#ccd8db', lw=.8)
    labels = []
    for i, level in enumerate(['Above 200d', 'At or below 200d']):
        for j, h in enumerate(KEYS):
            r = data.loc[('SOX', level, h)]
            marker = y[3*i+j]
            a, b = r['median'], r.base_median
            ax.plot([a, b], [marker]*2, color='#a4b7c2', lw=2.2)
            ax.scatter([a], [marker], color=TEAL, s=55, zorder=3)
            ax.scatter([b], [marker], color=BRICK, s=42, marker='D', zorder=4)
            labels.append(f'{level}     {h:>3}')
            for col, val, n, color in [(1.13, a, r.n, TEAL), (1.39, b, r.base_n, BRICK)]:
                ax.text(col, marker, f'{fmt(val)} ({int(n):,})', va='center', ha='center', color=color,
                        transform=ax.get_yaxis_transform(), fontsize=9)
    for xpos, text, color in [(1.13, 'First fall (n)', TEAL), (1.39, 'Same trend (n)', BRICK)]:
        ax.text(xpos, 1.025, text, ha='center', va='bottom', transform=ax.transAxes,
                fontsize=9, weight='bold', color=color)
    ax.set_yticks(y, labels)
    ax.set_ylim(-.45, 5.9)
    ax.set_xlim(-2.9, 3.9)
    ax.set_xticks(range(-2, 4))
    finish(fig, ID, 'D is a fall of at least 4% after 20 clear sessions (circles) or any comparable date (diamonds). '
           'Trend uses the close before D. 22 Dec was a repeat and is excluded from first falls.')


def main():
    cal, repeats = calendar()
    data = groups({name: sample(name, cal) for name in ASSETS})
    details(data, repeats)
    plot(data)
    med = lambda key: data.loc[('SOX', key, '+5')]
    weak, strong = med('At or below 200d'), med('Above 200d')
    now = cal.iloc[-1]
    table_body = [[asset, *row(data, asset, 'All')] for asset in ASSETS]
    total = int(cal.signal.sum())
    counts = cal.driver.value_counts()
    causes = ', '.join(f'{name.lower()} {fmt(med(name)["median"])}% ({counts[name]})'
                       for name in ('Policy', 'Earnings', 'Rates'))
    headline = (f'From a ≥4% SOX fall close after 20 clear sessions to the fifth subsequent close, '
                f'the median return was {fmt(weak["median"])}% '
                'when the prior close was at or below its 200-day mean.')
    base = (f'{fmt(weak.base_median)}% over the same five sessions on all {int(weak.base_n):,} '
            'SOX starts with the same prior trend.')
    caveat = (f'SOX fell {abs(now.sox_pct):.2f}% on 22 Dec after {len(repeats)} other ≥4% drops in the previous '
              '20 sessions, so it fails the first-fall rule.')
    body = f"""**22 Dec was a repeat.** SOX fell {abs(now.sox_pct):.2f}% after {len(repeats)} such drops in the prior 20 sessions. The prior close was above its 50-day mean and below its 200-day mean. Across {total} first falls, median SOX % from the fall close to +5 sessions (n) / all starts in the same prior trend was {cell(weak)} at or below the 200-day mean and {cell(strong)} above it.

**Median % (n) after a ≥4% fall with 20 clear sessions / all starts.** {WINDOW} {FX}

{table(['Asset', *KEYS], table_body)}

**SOX from D close to +5, by reported driver.** Median % (n) for {causes} vs {fmt(med('Policy').base_median)}% ({int(med('Policy').base_n):,}) for all starts since 2007. Earnings includes guidance. The remaining cases include {counts['Mixed']} mixed, {counts['Other']} broader reports and {counts['Unknown']} unknowns. [Drivers and SOX trend for all eight markets](code/t01_groups.md) · [Dated reports](code/t01_drivers.csv)"""
    publish(ID, TITLE, body, headline, weak.n, caveat, list(ASSETS), base_rate=base,
            why_rejected=(f'The five-session rebound after a first fall above trend looked broad, '
                          f'with a median {fmt(strong["median"])}% (n={int(strong.n)}) vs '
                          f'{fmt(strong.base_median)}% (n={int(strong.base_n):,}) normally. '
                          f'At or below the prior 200-day mean it was {fmt(weak["median"])}% '
                          f'(n={int(weak.n)}) vs {fmt(weak.base_median)}% (n={int(weak.base_n):,}).'),
            wanted=['Pre-2007 driver reports, independent confirmation of flagged archive metadata and '
                    'continuous Seoul and Taipei FX closing marks.'])


if __name__ == '__main__':
    main()
