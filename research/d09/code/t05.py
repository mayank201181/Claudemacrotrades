"""Malaysia federal shocks, observed-session paths and first-move reversals."""
import json
import pickletools
import tarfile

import numpy as np
import pandas as pd

from common import NAVY, chart, finish, fmt, price, publish, record, states, table
from news import headlines, wires
from sources import CACHE, CODE, HOSTS, fetch, verify

START = pd.Timestamp('2008-01-01')
CURRENT = pd.Timestamp('2026-12-21')
H = (1, 5, 20, 60)
KEYS = [f'+{h}' for h in H]

# Include distinct changes in the governing pact, claims backed by a public
# assertion of numbers, and surprise federal votes. Keep the audit trail of
# follow-ups, lesser threats and opposition-only changes outside the sample.
# Dates are source days. Extra references can precede or follow the anchor.
REPORTS = [
    ('2008-02-13', 'out', 'Poll called, surprise timing unverified', '847044'),
    ('2008-03-08', 'upset', 'Ruling bloc loses two thirds, holds simple majority', '16298 17467 19496'),
    ('2008-09-16', 'claim', 'Anwar claims the numbers to govern', '787710'),
    ('2008-09-17', 'exit', 'Party quits ruling coalition', '657299'),
    ('2008-09-18', 'out', 'Request for emergency sitting follows the same claim', '624234'),
    ('2013-04-03', 'out', 'Election campaign announced, surprise timing unverified', '716495'),
    ('2013-05-05', 'out', 'Incumbent retains power in tight vote, fraud allegations alone insufficient',
     '22995 11919 58114'),
    ('2015-06-17', 'out', 'Opposition splits', '476733'),
    ('2016-03-01', 'out', 'Mahathir leaves his party, no party exit', '7fa87c27e08'),
    ('2018-04-06', 'out', 'Election call anticipated', 'ea05c4f31f9 6dece072717'),
    ('2018-05-10', 'upset', 'Mahathir wins shock transfer of power', '5ae3aab0abb 340c2ca9e2c 56e91d9806d'),
    ('2018-06-12', 'out', 'Sarawak leaves BN after federal defeat', 'aab700bce6e'),
    ('2020-02-24', 'loss', 'Mahathir resigns amid coalition rupture', '0ae941be529 070e6a82289 1327ea1fb51'),
    ('2020-02-28', 'loss', 'Palace identifies no majority candidate', 'c2f8e2e9acb'),
    ('2020-02-29', 'claim', 'Mahathir bloc claims majority as Muhyiddin named', 'be411764243 43a4053e8f2'),
    ('2020-07-30', 'exit', 'Ally quits political pact, cabinet loss unproven', '164e41c7f54'),
    ('2020-09-23', 'claim', 'Anwar claims majority against Muhyiddin', '57f9df17745'),
    ('2020-10-13', 'claim', 'Anwar submits claimed backing of over 120 MPs to king', '862ee87afeb'),
    ('2020-10-14', 'out', 'UMNO considers exit then backs premier', '00e9692a3ac 65a7dacbd6f'),
    ('2021-01-12', 'out', 'Emergency declaration alone leaves parliamentary count unverified', '523df70846c'),
    ('2021-03-29', 'out', 'UMNO breaks for future polls only', '7eca1044c1f'),
    ('2021-07-08', 'exit', 'UMNO pulls support for Muhyiddin', 'cd3846dc717'),
    ('2021-08-03', 'exit', 'Key party exits ruling bloc', '58d2440753c'),
    ('2021-08-05', 'claim', 'Opposition and ally dispute PM majority', 'f1f1209dcdc 9ffe5608a70'),
    ('2021-08-16', 'loss', 'Muhyiddin resigns', '3556fbb6460 e31cf33bf21'),
    ('2022-10-10', 'snap', 'Early federal election called after public hints', '5a88b020c88 23eb22f0ea3'),
    ('2022-11-19', 'upset', 'Federal vote leaves hung parliament', 'b656845374b 18c947a69ef 0ea4bae33d8'),
    ('2023-08-12', 'out', 'State elections', '375550795ce'),
    ('2023-09-11', 'exit', 'Youth party leaves governing coalition', '707ef55d913'),
    ('2024-01-28', 'out', 'Warning over manoeuvring, no count', 'ebec601eae5'),
    ('2026-03-03', 'out', 'Alleged plot, no count', '52088e4bfef'),
    ('2026-05-18', 'out', 'Early election floated only', '3c3524761a7 e1055519906'),
    ('2026-05-29', 'out', 'Party defections, no majority claim in report', '7f7def6c075'),
    ('2026-12-21', 'exit', 'BN withdraws, Anwar still reported to hold majority on 22 Dec',
     'n56dzx kxl00f fjh5y3'),
]


def calendar():
    verify()
    HOSTS.add('codeload.github.com')
    for r in pd.read_csv(CODE / 't05_sources.csv').itertuples():
        if r.file == 'wires.zip':
            wires()
            actual = json.loads((CACHE / 'wires.zip.meta').read_text())
        else:
            actual = fetch((r.file, r.url, r.sha256))
        assert r.url == actual['url'] and r.sha256 == actual['sha256']

    w = headlines(r'(?i)malaysia|umno|muhyiddin|anwar|mahathir|perikatan|bersatu|pakatan|barisan|sabah|sarawak',
                  start=START)
    asian = {}
    with tarfile.open(CACHE / 't10_asia.tar.gz', 'r:gz') as z:
        for m in z:
            if m.name.endswith(('/data/archive/2026-12-21.json', '/data/archive/2026-12-22.json')):
                for item in json.loads(z.extractfile(m).read())['items']:
                    if item['id'] in ('n56dzx', 'kxl00f', 'fjh5y3'):
                        asian[item['id']] = item

    rows = []
    for day, kind, text, refs in REPORTS:
        for i, ref in enumerate(refs.split()):
            if day < '2016':
                file = f"t05_{day.replace('-', '')}.pkl"
                # Parse literal metadata only. Never unpickle remote objects.
                strings = [(p, v) for _, v, p in pickletools.genops((CACHE / file).read_bytes())
                           if isinstance(v, str)]
                j, = [j for j, (pos, _) in enumerate(strings) if pos == int(ref)]
                assert 'malays' in strings[j][1].lower()
                stamp = strings[j-1][1].replace('Â', '').replace('\xa0', ' ')
                date = pd.Timestamp(stamp[:8]).strftime('%Y-%m-%d')
                source, where, evidence = 'Reuters', f'byte {ref}', stamp
            elif ref in asian:
                r = asian[ref]
                assert '马来西亚' in r['title'] or '马来西亚' in r['summary']
                file, date, where = 't10_asia.tar.gz', r['time'][:10], ref
                source = {'新浪财经': 'Sina', '华尔街见闻': 'Wallstreetcn'}[r['source']]
                evidence = r['time']
            else:
                r, = w[w.article_id.str.startswith(ref)].itertuples()
                file, date, where = 'wires.zip', str(r.publication_day), r.article_id
                source, evidence = r.provider, r.headline_semantics
            if i == 0:
                assert day == date, (ref, day, date)
            rows.append(dict(event=day, decision=kind, context=text, role='context' if i else 'anchor',
                             published=date, source=source, file=file, locator=where, evidence=evidence))
    ledger = pd.DataFrame(rows)
    ledger.to_csv(CODE / 't05_calendar.csv', index=False)
    used = ledger.loc[ledger.decision.ne('out') & ledger.role.eq('anchor'), ['event', 'context']]
    return used.set_index(pd.to_datetime(used.event)).context


def bonds():
    raw = pd.read_excel(CACHE / 't05_mgs.xlsx', sheet_name='RAW DATA', engine='openpyxl')
    selected = raw.instrument.eq('mgs') & raw.tenure.eq('10y') & raw.volume.gt(0)
    y = raw.loc[selected].set_index('date').close.sort_index().astype(float)
    assert y.index.is_unique and y.index.max() == pd.Timestamp('2026-12-16') and y.gt(0).all()
    return y


def outcomes(asset, x, names, events):
    """Use the same domestic endpoints for every leg, including on peer holidays."""
    rate = asset == 'MGS10Y'
    state = states(asset, px=x, kind='yield' if rate else 'price', local=True)
    ref = state.loc[state.index < CURRENT].iloc[-1]
    idx = x.index.searchsorted(events.index) - 1
    assert min(idx) >= 0 and events.index[-1] == CURRENT and len(set(idx)) == len(events)
    peers = pd.DataFrame(index=x.index)
    for name in names:
        p = price(name)
        if asset == 'USDMYR':
            assert x.index.equals(p.index)
        peers[name] = p.reindex(x.index, method='ffill', tolerance=pd.Timedelta(days=7))

    for relative in ([False, True] if names else [False]):
        frame = state.copy()
        label = '10y MGS' if rate else asset + (' vs peers' if relative else '')
        units = 'bp' if rate else ('pp' if relative else '%')
        stop = x.index[-1].strftime('%d %b %Y')
        clock = 'positive-volume closes' if rate else ('ECB fixes' if asset == 'USDMYR' else 'local closes')
        note = (f'{units} from the last mark before the report to the 1st, 5th, 20th and 60th '
                f'{clock} on or after it. Base uses all first marks from 1 Jan 2008 with '
                f'complete endpoints through {stop}.')
        if relative:
            note += (f' Subtract the equally weighted return of {", ".join(names)} over the same dates. '
                     'States use the Malaysian leg.')
            if asset == 'KLCI':
                note += ' Peer holiday marks carry up to seven calendar days.'
        if rate:
            note += ' The 16 Dec 2026 reference predates the BN exit and is stale by six days.'
        for h in H:
            ret = (x.shift(-h) - x if rate else x.shift(-h) / x - 1) * 100
            if relative:
                basket = (peers.shift(-h) / peers - 1).mean(axis=1, skipna=False) * 100
                frame[f'peer{h}'] = basket
                ret = ret - basket
            frame[f'+{h}'] = ret.round(9)
            frame[f'end{h}'] = x.index.to_series().shift(-h)
        base = frame.loc[frame.end1.ge(START)]
        sample = frame.iloc[idx].copy()
        sample.insert(0, 'event', events.index)
        sample.insert(1, 'context', events.values)
        assert (sample.pre < sample.event).all()
        assert (sample.end1.isna() | (sample.end1 >= sample.event)).all()
        assert sample.iloc[:-1][KEYS].notna().all().all()
        assert sample.iloc[-1][KEYS].count() == (0 if rate else 1)
        record('05', asset, sample, ref, KEYS, note, label, base=base)
        yield label, (sample, base)


def panels(events):
    return dict([*outcomes('USDMYR', price('USDMYR'), ('USDIDR', 'USDPHP', 'USDSGD'), events),
                 *outcomes('KLCI', price('KLCI'), ('JCI', 'STI'), events),
                 *outcomes('MGS10Y', bonds(), (), events)])


def reversal(frame, key):
    y = frame[['+1', key]].dropna()
    y = y.loc[y['+1'].ne(0)]
    return int((y['+1'] * y[key] < 0).sum()), len(y)


def med(x, unit=''):
    return f'{fmt(x.median())}{unit} ({x.count():,})'


def reversal_chart(series):
    """Show both denominators, including the decline in usable bond observations."""
    fig, ax = chart('Malaysia  |  How often did the first move reverse?',
                    'Opposite sign to +1 from the same pre-report mark. Each cell gives reversals / eligible events vs all dates.',
                    height=4.65)
    fig.subplots_adjust(left=.222, bottom=.19, top=.74)
    grid = np.zeros((len(series), 3))
    rows = []
    for i, (label, (sample, base)) in enumerate(series.items()):
        for j, key in enumerate(KEYS[1:]):
            hit, n = reversal(sample, key)
            total, count = reversal(base, key)
            gap = 100 * (hit / n - total / count)
            grid[i, j] = gap / 60
            rows.append(dict(sample=label, horizon=key, flips=hit, n=n, base_flips=total,
                             base_n=count, difference_pp=gap))
            ax.text(j, i - .14, f'{hit}/{n}  vs  {total:,}/{count:,}', ha='center', va='center',
                    color=NAVY, fontsize=10, weight='bold')
            ax.text(j, i + .21, fmt(gap, 1) + ' pp', ha='center', va='center', fontsize=9, color=NAVY)
    pd.DataFrame(rows).to_csv(CODE / 't05_reversals.csv', index=False, float_format='%.6f')
    ax.grid(False)
    ax.imshow(grid, aspect='auto', cmap='BrBG', vmin=-1, vmax=1)
    ax.set_xticks(range(3), KEYS[1:], weight='bold')
    ax.xaxis.tick_top()
    ax.set_yticks(range(len(series)), list(series), weight='bold')
    for spine in ax.spines.values():
        spine.set_visible(False)
    for y in np.arange(.5, len(series) - .5):
        ax.axhline(y, color='white', lw=2)
    for x in [.5, 1.5]:
        ax.axvline(x, color='white', lw=2)
    finish(fig, '05', 'Last prior close to the numbered mark on or after each report. Non-flat +1 only. '
           '1 Jan 2008–22 Dec 2026, MGS through 16 Dec. ECB fixes and local closes. '
           'Teal shows higher reversal rates than base. FX peers are USDIDR, USDPHP and USDSGD. Equity peers are JCI and STI.')


def main():
    events = calendar()
    series = panels(events)
    reversal_chart(series)
    sample, base = series['USDMYR vs peers']
    hit, n = reversal(sample, '+20')
    total, count = reversal(base, '+20')
    fx, fx_all = series['USDMYR']
    direct, d = reversal(fx, '+20')
    regular, m = reversal(fx_all, '+20')
    eq, _ = series['KLCI']
    relative, _ = series['KLCI vs peers']
    headline = (f'USDMYR relative to peers reversed its first move in {hit}/{n} cases at the 20th ECB fix '
                'on or after the report, measured from the prior fix.')
    benchmark = (f'{total:,}/{count:,} non-flat first moves reversed at +20 across all complete windows '
                 'from 1 Jan 2008 to 22 Dec 2026.')
    cluster = sample.loc[sample['+20'].notna(), 'event'].dt.year.isin([2020, 2021]).sum()
    caveat = (f'{cluster}/{n} completed reports fall in 2020–21. Windows overlap, and coverage of '
              'earlier claims is incomplete.')
    rows = []
    for label, (a, b) in series.items():
        unit = 'bp' if label == '10y MGS' else 'pp' if 'peers' in label else '%'
        rows.append([f'{label} ({unit})', *(f'{med(a[key])} / {med(b[key])}' for key in KEYS)])
    paths = table(['Median (n), event / all', *KEYS], rows)
    body = f"""
**{headline}** For comparison, {benchmark} Outright USDMYR reversed in {direct}/{d} vs {regular:,}/{m:,}. A reversal means the +1 and later cumulative moves have opposite signs. Even tiny first moves count.

Barisan Nasional withdrew on 21 Dec 2026. A 22 Dec report said Anwar retained a majority. From 18 to 21 Dec, USDMYR moved {fmt(fx.iloc[-1]['+1'], 3)}% ({fmt(sample.iloc[-1]['+1'], 3)} pp versus peers) and KLCI {fmt(eq.iloc[-1]['+1'])}% ({fmt(relative.iloc[-1]['+1'])} pp).

Each window runs from the last prior mark to the numbered ECB fix or local close on or after the report. The base includes all complete windows with +1 from 1 Jan 2008 through 22 Dec 2026. Peers are equally weighted USDIDR, USDPHP and USDSGD for FX and JCI and STI for equities. Equity holiday marks carry up to seven days. MGS uses positive-volume benchmark closes through 16 Dec, stale by six days. The latest exit has no MGS reaction yet.

{paths}

After USDMYR rose over the five fixes to the prior close, as on 18 Dec, its +20 median was {med(fx.loc[fx.w.gt(0), '+20'], '%')} vs {med(fx.loc[fx.w.lt(0), '+20'], '%')} after a fall and {med(fx_all['+20'], '%')} across all dates.

{caveat} The [calendar](code/t05_calendar.csv) separates majority claims, governing pact exits, collapses, an early call and election upsets. Some reports may have followed the local close. [Reversal counts](code/t05_reversals.csv) · [Source receipts](code/t05_sources.csv)
"""
    publish('05', 'Malaysia government stability', body, headline, n, caveat,
            ['USDMYR', 'KLCI', '10y MGS', 'USDIDR', 'USDPHP', 'USDSGD', 'JCI', 'STI'],
            wanted=['Dated Malaysian party and palace statements for gap checks, especially 2008–15, '
                    'January 2021 and late August–September 2026. Benchmark MGS closes for 17–22 Dec 2026.'],
            base_rate=benchmark,
            why_rejected=(f'Outright USDMYR reversals were ordinary. The cumulative change from the last '
                          f'prior fix to +20 had the opposite sign to +1 in {direct}/{d} cases vs '
                          f'{regular:,}/{m:,} on all comparable dates.'))


if __name__ == '__main__':
    main()
