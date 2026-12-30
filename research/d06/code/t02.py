"""T02 · political threats. Run from research/d06 after markets.py.

The two small input sheets are hand-coded research decisions. A reproducible
candidate screen, source checks, event clocks, returns and reports follow here.
No story text, licensed price histories or remote article URLs are redistributed.
"""
from collections import Counter
from functools import lru_cache
import re

import numpy as np
import pandas as pd

from common import (CODE, END, chart, finish, fmt, nearest, price, publish,
                    record, split, states, table, TEAL, NAVY, GREY, BRICK)
import t02_sources as src

HORIZONS = (0, 1, 9, 10)
OUTCOMES = ['D1', 'D10']
KIND = {'T': 'Tariff', 'S': 'Sanctions', 'W': 'Troops'}
TIERS = {'exact_string_from_attributed_metadata': 'A',
         'exact_string_from_first_party_metadata': 'V',
         'exact_string_from_quarantined_metadata': 'Q'}
CLOCK = {'P': 'Post', 'F': 'Feed', 'A': 'Wire day', 'Q': 'Weak wire day'}
STATUSES = ['Y', 'M', 'N', '?', 'C']
FAMILY = re.compile(r'tariff|sanction|troop|withdraw|duties|duty|levy|levies|pull[ -]?(?:out|back)', re.I)
SIXTY = pd.Timedelta(days=60)


def pct(n, total):
    return f'{int(n)}/{total} ({100*n/total:.0f}%)' if total else '—'


def short(date):
    return str(pd.Timestamp(date).date())


def candidates(posts, wire):
    """Lexical first pass. References may also include follow-up and context rows."""
    results = []
    for n, name in ((18, 'Presidential account'), (7, 'FinancialJuice')):
        records = [(ts, txt) for key, (ts, txt) in posts.items() if len(key) == n]
        days = [v[0] for v in records]
        hits = sum(bool(FAMILY.search(txt)) for _, txt in records)
        results.append([name, short(min(days)), short(max(days)), len(records), hits,
                        sum(not txt.strip() for _, txt in records)])
    for name, d in wire.groupby('provider'):
        mask = d.headline.str.contains(FAMILY, na=False)
        results.append([name.title() + ' metadata', short(d.date.min()), short(d.date.max()),
                        len(d), int(mask.sum()), int(d.headline.fillna('').eq('').sum())])
    handover = wire.loc[wire.date.le('2025-01-20')]
    assert len(handover) == 6015
    return table(['Public archive', 'First', 'Last', 'Rows', 'Word hits', 'Empty text'], results)


def references(calls, scope, posts, wire, yale):
    refs = set()
    for tokens in (calls.post, calls.wire, calls.proof, scope.proof):
        for row in tokens:
            refs.update(row.split())
    evidence = []
    for ref in sorted(refs):
        tag, key = ref[:1], ref[1:]
        stamp, flag = '', ''
        if tag in ('P', 'F'):
            name = 'Presidential account' if tag == 'P' else 'FinancialJuice'
            ts, txt = posts[key]
            assert txt.strip() and len(key) == (18 if tag == 'P' else 7)
            stamp = ts.isoformat()
            day = short(ts)
        elif tag == 'W':
            rec = wire.loc[key]
            name, flag, day = rec.provider, TIERS[rec.headline_semantics], short(rec.date)
            assert rec.headline.strip() and len(key) == 16
        elif tag == 'R':
            row = yale.loc[key]
            name = 'Yale Budget Lab'
            date = row.policy_effective_date
            day = row.effective_date if pd.isna(date) else date
        elif tag == 'T':
            html = src.asset_file(key + '.html').read_text()
            day = re.search(r'data-news-date=["\']?([0-9-]{10})', html).group(1)
            name = 'US Treasury'
        else:
            raise ValueError(ref)
        assert pd.Timestamp(day) <= END
        evidence.append([ref, name, day, stamp, flag])
    result = pd.DataFrame(evidence, columns=['ref', 'archive', 'source_date',
                                            'public_time_NY', 'metadata_tier'])
    result.to_csv(CODE / 't02_references.csv', index=False)
    return result.set_index('ref', verify_integrity=True)


def screened():
    c = pd.read_csv(CODE / 't02_calls.csv', dtype=str, keep_default_na=False)
    scope = pd.read_csv(CODE / 't02_scope.csv', dtype=str, keep_default_na=False)
    posts = src.public_text()
    wire = src.headline_index()
    yale = src.treasury()
    refs = references(c, scope, posts, wire, yale)
    universe = candidates(posts, wire)
    c['date'] = pd.to_datetime(c.date)
    c['deadline'] = c.date + SIXTY
    c['by_date'] = pd.to_datetime(c.by_date)
    assert c.id.is_unique and c.date.is_monotonic_increasing
    assert c.family.isin(KIND).all() and c.status.isin(STATUSES).all()
    assert c.date.le(END).all() and c.date.min() >= pd.Timestamp('2025-01-20')
    assert c.deadline.gt(END).equals(c.status.eq('C'))
    assert c.by_date[c.status.isin(['Y', 'M'])].notna().all()
    assert (c.by_date.isna() | c.by_date.between(c.date, c.deadline)).all()
    assert (c.loc[c.status.isin(['Y', 'M']), 'proof'].str.len() > 0).all()
    c['clock'] = ''
    c['timestamp'] = ''
    for i, row in c.iterrows():
        event_wire = refs.loc[row.wire.split()]
        if len(event_wire):
            distance = (pd.to_datetime(event_wire.source_date) - row.date).dt.days
            assert distance.abs().max() <= 2, (row.id, distance)
        if row.post:
            stamp = refs.loc[row.post, 'public_time_NY']
            assert short(stamp) == short(row.date)
            assert FAMILY.search(posts[row.post[1:]][1]), row.id
            c.at[i, 'timestamp'] = stamp
            c.at[i, 'clock'] = row.post[0]
        else:
            assert len(event_wire) and event_wire.source_date.min() == short(row.date)
            c.at[i, 'clock'] = 'A' if event_wire.metadata_tier.isin(['A', 'V']).any() else 'Q'
    for row in scope.itertuples():
        first = refs.loc[row.proof.split()[0], 'source_date']
        assert row.date == first, (row, first)
    # Statement-level codes are preserved before any price data are loaded.
    c['cluster'] = c.chain.where(c.chain.ne(''), c.id)
    return c, scope, universe


def verify_tiers(calls):
    h = src.tariff_history()
    rows = []
    for r in calls.itertuples():
        for measure in r.tiers.split():
            iso, channel = measure.split('.')
            series = h.loc[iso, channel].dropna()
            assert r.deadline <= series.index[-1] and r.date > series.index[0]
            start = series.loc[series.index < r.date].iloc[-1]
            changes = series.loc[(series.index >= r.date) & (series.index <= r.deadline)]
            steps = changes.loc[changes != changes.shift().fillna(start)]
            path = ' / '.join(f'{short(t)} {v:g}' for t, v in steps.items())
            end = series.loc[:r.deadline].iloc[-1]
            rows.append([r.id, short(r.date), short(r.deadline), measure, start,
                         path or 'unchanged', end])
    a = pd.DataFrame(rows, columns=['id', 'anchor', 'through', 'country_channel',
                                    'before_pct', 'dated_changes_pct', 'end_pct'])
    checks = a.set_index(['id', 'country_channel'])
    for key, expected in [(('09', 'MX.fent'), 25), (('10', 'CN.fent'), 20),
                          (('15', 'CA.steel'), 25), (('27', 'JP.recip'), 15),
                          (('28', 'KR.recip'), 15), (('29', 'BR.recip'), 50),
                          (('30', 'CA.fent'), 35), (('32', 'MX.fent'), 25),
                          (('33', 'IN.recip'), 50), (('42', 'CN.recip'), 10),
                          (('51', 'KR.recip'), 0)]:
        assert checks.loc[key, 'end_pct'] == expected, (key, expected)
    assert '2025-04-09 84' in checks.loc[('19', 'CN.recip'), 'dated_changes_pct']
    a.to_csv(CODE / 't02_tariffs.csv', index=False)


def pair(ccy):
    return ccy + 'USD' if ccy in ('EUR', 'GBP') else 'USD' + ccy


@lru_cache(maxsize=None)
def marks(ccy):
    asset = pair(ccy)
    if asset in src.HOUR:
        raw, hours = src.thin_fx(asset)
    else:
        raw = price(asset)
        hours = pd.Series(17, index=raw.index)
    usd_value = 1. / raw if asset.startswith('USD') else raw
    z = states(asset, px=usd_value, local=hours.fillna(0).lt(17))
    z['hour'] = hours
    z = z.loc[z.index >= '2025-01-01'].copy()
    z['at'] = z.index + pd.to_timedelta(z.hour, unit='h')
    assert z.index[-1] == END and z['at'].is_monotonic_increasing
    assert z.hour.notna().all() and z.hour.le(17).all()
    assert z[['w', 'm', 'zw', 'zm', 'ma50', 'ma200', 'rv']].notna().all().all()
    return z


def fate(first, last):
    if first == 0:
        return 'flat'
    if first * last <= 0:
        return 'full'
    return 'partial' if abs(last) < abs(first) else 'kept'


def reaction(event, ccy):
    z = marks(ccy)
    # No intraday hour imputed to a date-only headline. Bound using the
    # first mark on or after the archive publication date, purely indicative.
    stamp = pd.Timestamp(event.timestamp).tz_localize(None) if event.timestamp else event.date
    i = z['at'].searchsorted(stamp, side='left')
    assert 0 < i and i + 10 < len(z)
    pre = z.iloc[i - 1]
    assert pre['at'] < stamp < z['at'].iloc[i] and (stamp - pre['at']).days <= 5
    row = pre.drop('at').to_dict()
    row.update(id=event.id, ccy=ccy, event=event.date, clock=event.clock,
               timestamp_NY=event.timestamp, family=event.family, policy=event.status,
               context=f'{event.id} · {CLOCK[event.clock]} · {event.status}',
               cluster=event.cluster)
    for j in HORIZONS:
        terminal = z.iloc[i + j]
        col = f'D{j}'
        row[col] = 100 * (terminal.level / pre.level - 1)
        row[col + '_date'] = terminal.pre
        row[col + '_hour'] = int(terminal.hour)
    row['NY17'] = all(v == 17 for v in [pre.hour, *(row[f'D{j}_hour'] for j in HORIZONS)])
    row['core'] = row['NY17'] and event.clock == 'P' and ccy not in {'RUB', 'UAH'}
    row['D1_to_D10'] = fate(row['D1'], row['D10'])
    row['D0_to_D10'] = fate(row['D0'], row['D10'])
    row['D0_to_D9'] = fate(row['D0'], row['D9'])
    return row


def observations(c):
    rows = [reaction(e, ccy) for e in c.itertuples() for ccy in e.fx.split()]
    fx = pd.DataFrame(rows)
    assert not fx.duplicated(['id', 'ccy']).any()
    assert fx.pre.lt(fx.D0_date).all() and fx.D0_date.lt(fx.D1_date).all()
    assert fx.D1_date.lt(fx.D9_date).all() and fx.D9_date.lt(fx.D10_date).all()
    assert fx.D10_date.le(END).all()
    fx['retained'] = False
    unique = fx[fx.core].drop_duplicates(['ccy', 'pre', 'D0_date'])
    fx.loc[unique.index, 'retained'] = True
    return fx


def register(fx):
    for ccy, sub in fx.groupby('ccy', sort=True):
        asset = pair(ccy)
        note = (f'USD value of {ccy}, positive = {ccy} stronger. Percent from the last observed close '
                'strictly before the timestamp to D0+1 / D0+10 sessions. D0 is the next close. '
                'Wire day rows use the preceding close and D0 on or after publication day. '
                'These splits include all clocks for this currency. ')
        if asset in src.HOUR:
            note += ('Last observed hourly bar ending by 17:00 NY. Early marks and possible stale prices '
                     'limit timing precision. ')
        else:
            note += '17:00 NY marks. '
        note += 'See the [statement ledger](t02_ledger.md) for IDs, clock flags and policy codes.'
        record('02', asset, sub, marks(ccy).iloc[-1].drop('at'), OUTCOMES,
               note, label=f'{ccy} in USD · {asset}')


def baskets(core):
    """One equally weighted basket per first-close date, no repeat currency."""
    assert not core.duplicated(['ccy', 'D0_date']).any()
    assert core.groupby('D0_date').pre.nunique().eq(1).all()
    dates = (core.groupby(['pre', 'D0_date', 'D1_date', 'D9_date', 'D10_date'])
             .agg(ccy=('ccy', ' '.join), D0=('D0', 'mean'), D1=('D1', 'mean'),
                  D9=('D9', 'mean'), D10=('D10', 'mean')).reset_index())
    assert dates.D0_date.is_unique
    dates.to_csv(CODE / 't02_baskets.csv', index=False, float_format='%.8g')
    return dates


def counts(g, first='D1', end='D10'):
    return Counter(fate(x, y) for x, y in zip(g[first], g[end]))


def reversal(g, first='D1', end='D10'):
    n = counts(g, first, end)
    return pct(n['full'], len(g)-n['flat'])


def resolution(g):
    return pct(g.status.eq('Y').sum(), g.status.isin(['Y', 'M', 'N']).sum())


def policy_summary(c):
    post = c[c.clock.eq('P')]
    def outcome(title, sample):
        hits = Counter(sample.status)
        total = hits['Y'] + hits['M'] + hits['N']
        return [title, len(sample), *(hits[k] for k in STATUSES),
                resolution(sample), pct(hits['Y'] + hits['M'], total)]
    rows = [outcome('Timestamped posts', post),
            outcome('First post per issue', post.drop_duplicates('cluster')),
            outcome('Timestamped feed only', c[c.clock.eq('F')]),
            outcome('Wire day A', c[c.clock.eq('A')]),
            outcome('Wire day Q', c[c.clock.eq('Q')]),
            outcome('All except Q-only', c[c.clock.ne('Q')]),
            outcome('All clocks', c),
            outcome('First per issue, all clocks', c.drop_duplicates('cluster'))]
    for code, label in KIND.items():
        rows.extend([outcome(label + ' · posts', post[post.family.eq(code)]),
                     outcome(label + ' · all clocks', c[c.family.eq(code)])])
    return table(['Demand sample', 'n', *STATUSES, 'Y / resolved', 'Y or M / resolved'], rows)


def fx_summary(fx, core, dates):
    def row(label, sample, first='D1', end='D10'):
        result = counts(sample, first, end)
        return [label, first + ' → ' + end, len(sample), reversal(sample, first, end),
                *(result[k] for k in ('partial', 'kept', 'flat'))]
    rows = [row('Distinct currency windows', core),
            row('Initial fall', core[core.D1 < 0]),
            row('Initial rise', core[core.D1 > 0]),
            row('At least 0.10% either way at D1', core[core.D1.abs() >= .1]),
            row('Tariff posts only', core[core.family.eq('T')]),
            row('One basket per D0', dates),
            row('Basket fell', dates[dates.D1 < 0]),
            row('Basket rose', dates[dates.D1 > 0]),
            row('Distinct windows, first close', core, 'D0'),
            row('First to tenth observed close', core, 'D0', 'D9'),
            row('Before removing duplicate windows', fx[fx.core]),
            row('All post rows incl. early and restricted marks', fx[fx.clock.eq('P')]),
            row('Wire day A, indicative', fx[fx.clock.eq('A')]),
            row('Wire day Q, indicative', fx[fx.clock.eq('Q')]),
            row('All clocks and currencies, indicative', fx)]
    return table(['Currency sample', 'Comparison', 'n', 'Full / nonflat',
                  'Partial', 'Kept', 'Flat start'], rows)


def pooled_conditions(core):
    all_splits = split(core, OUTCOMES).set_index(['feature', 'bucket', 'outcome'])
    def cell(key, bucket):
        rows = [all_splits.loc[key, bucket, outcome] for outcome in OUTCOMES]
        assert rows[0].n == rows[1].n
        text = ' / '.join(fmt(row['median']) for row in rows)
        return f'{text} ({int(rows[0].n)})'
    body = []
    for key, name in [('w', '5 sessions'), ('m', '21 sessions')]:
        body.append([name, cell(key, '>'), cell(key, '<'), cell(key, '=')])
    body.append(['Size', 'z < −1', '−1 to +1', 'z > 1'])
    for key, name in [('zw', '5 sessions'), ('zm', '21 sessions')]:
        body.append([name, cell(key, '<-1'), cell(key, '-1..+1'), cell(key, '>+1')])
    body.append(['Other controls', 'Above', 'At or below', 'Cutoff'])
    for key, name, cutoff in [('ma50', 'MA 50', 'Mean'), ('ma200', 'MA 200', 'Mean'),
                              ('y5', 'US 2y over 5 marks', '0 bp'),
                              ('y21', 'US 2y over 21 marks', '0 bp'),
                              ('rv', '20-day RV', '1×'),
                              ('net', 'Leveraged net', '0'),
                              ('pctile', 'Net percentile', '50th'),
                              ('change', 'Weekly net change', '0')]:
        body.append([name, cell(key, '>'), cell(key, '<='), cutoff])
    return table(['Pre-event state', 'Rose', 'Fell', 'Flat'], body)


def krw_context(core):
    now = marks('KRW').iloc[-1]
    # No KRW TFF proxy. Never match absolute contract counts across assets.
    assert now['hour'] == 17 and now['pre'] == END
    assert now[['net', 'change', 'pctile']].isna().all()
    match = nearest(core, now, OUTCOMES, k=len(core)).drop_duplicates('D0_date').head(7)
    summary = (f'**KRW reference at {short(now.pre)}, 17:00 NY.** In USD it moved '
               f'{fmt(now.w)}% from {short(now.w_start)} and {fmt(now.m)}% from '
               f'{short(now.m_start)}. It was below its 50-session and above its 200-session '
               f'mean. RV was {fmt(now.rv, 2, False)}× its trailing median. US 2y moved '
               f'{fmt(now.y5, 1)} / {fmt(now.y21, 1)} bp over 5 / 21 observations. '
               'There is no matched KRW leveraged-funds series.')
    assert now.ma50 == 0 and now.ma200 == 1
    rows = []
    for r in match.itertuples():
        rows.append([f'{r.id} · {r.ccy}', short(r.event), short(r.pre),
                     f'{fmt(r.w)} / {fmt(r.m)}',
                     ''.join('A' if x else 'B' for x in [r.ma50, r.ma200]),
                     fmt(r.rv, 2, False), fmt(r.distance, 3, False),
                     f'{fmt(r.D1, 3)} / {fmt(r.D10, 3)}', r.policy])
    return '\n\n'.join([
        summary,
        f'**Closest distinct first-close dates across currencies (n={len(rows)}).** '
        'C12 distances use the prior USD value of each currency, US yields, RV and DXY. '
        'Take the nearest currency on each D0 date. The search omits positioning because KRW '
        'has no matched series. A/B means above / at or below the 50- and 200-session means. '
        'These compare price states across different economies and policy instruments. '
        'The same-currency histories are in the [state tables](t02_states.md).',
        table(['ID · FX', 'Post', 'Pre', '5 / 21 %', 'MA', 'RV×',
               'Distance', 'D1 / D10 %', 'Policy'], rows)])


def event_tables(c, fx):
    parts = []
    for year, g in c.groupby(c.date.dt.year):
        rows = []
        for r in g.itertuples():
            stamp = r.timestamp[:19].replace('T', ' ') if r.timestamp else short(r.date)
            by = '' if pd.isna(r.by_date) else f' · {short(r.by_date)}'
            dates = f'{stamp} {r.clock}'
            rows.append([r.id, dates, r.target, KIND[r.family] + ' · ' + r.threat,
                         short(r.deadline), r.status + by, r.result])
        parts.extend([f'### {year} · demands and dispositions',
                      table(['ID', 'NY timestamp or wire day', 'Target', 'Demand',
                             '60d through', 'Code · evidence by', 'Finding'], rows)])
        results = []
        for r in fx[fx.id.isin(g.id)].itertuples():
            def mark(date, hour):
                suffix = '' if hour == 17 else f' {int(hour):02d}h'
                return short(date)[2:] + suffix
            def ret(x):
                return fmt(x, 3 if 0 < abs(x) < .01 else 2)
            flag = '✓' if r.retained else 'dup' if r.core else '·'
            results.append([r.id + ' ' + r.clock, r.ccy, flag, mark(r.pre, r.hour),
                            mark(r.D1_date, r.D1_hour), mark(r.D10_date, r.D10_hour),
                            ret(r.D1), ret(r.D10), r.D1_to_D10,
                            ret(r.D0), ret(r.D9), r.D0_to_D9])
        parts.extend([f'### {year} · target currency returns in USD',
                      table(['ID', 'FX', 'Use', 'Pre', 'D1', 'D10', 'D1 %', 'D10 %',
                             'D1→10', '1st %', '10th %', '1st→10th'], results)])
    return '\n\n'.join(parts)


def ledger(c, scope, universe, fx, core, dates):
    post = c[c.clock.eq('P')]
    korea = fx.loc[(fx.ccy == 'KRW') & fx.id.eq('51')].iloc[0]
    assert korea.timestamp_NY.startswith('2026-01-26T16:57:')
    assert (short(korea.pre), short(korea.D0_date), korea.D0_hour) == ('2026-01-23', '2026-01-26', 17)
    evidence = table(['Date', 'Issue', 'Why separate', 'References'],
                     [[r.date, r.issue, r.disposition, r.proof] for r in scope.itertuples()])
    sections = [
        '# 02 · From presidential threats to policy and FX',
        '[Scan](../stands_out.md) · [Per-currency states](t02_states.md) · '
        '[Dated calls and citations](t02_calls.csv) · [Reference dates](t02_references.csv) · '
        '[Statutory rate checks](t02_tariffs.csv) · [FX windows](t02_events.csv) · '
        '[Date baskets](t02_baskets.csv) · [Source receipts](t02_sources.csv)',
        '**Korea as of 18 Dec 2026, 17:00 New York.** FinancialJuice items 9901304, 9901309, '
        '9901310 and 9901339 at 16:23–16:46 NY describe negotiations on terms for US troops '
        'to stay. They supply no explicit withdrawal deadline. A dated order would change the '
        'reading. The January tariff warning (51) is a different instrument. Its 16:57 post '
        f'left under three minutes before D0. KRW returned {fmt(korea.D1)}% / {fmt(korea.D10)}% '
        f'in USD from {short(korea.pre)} to {short(korea.D1_date)} / {short(korea.D10_date)}. '
        'Treat that single reversal cautiously.',
        '## What became policy within 60 days',
        f'Each row is a separately scorable demand. {len(post)} timed demands come from '
        f'{post.post.nunique()} posts. A single demand covering several countries counts once. '
        'Separate rates or conditions count separately. The same measure can recur on different '
        'dates. The first-per-issue sensitivity keeps the first row in each manually marked '
        'chain, including unresolved first rows. The grouping is in the calls file.',
        'Use the anchor day through day +60 inclusive, in calendar days. **Y** requires the '
        'specified rate or matching instrument by the deadline, allowing implementation delays '
        'and product carve-outs. **M** means a smaller version. **N** means withdrawn or no '
        'corresponding new measure identified in dated checks. **?** means attribution or '
        'implementation is unclear. **C** means the 60 days are incomplete. Only Y, M and N '
        'enter the resolved denominator. A date after a code indicates evidence available by '
        'then, which can differ from the legal start. Blank dates for N reflect a window search.',
        policy_summary(c),
        'The first two rows use presidential-account timestamps. **F** uses an attributed '
        'FinancialJuice dispatch time. **A** uses a wire publication day with attributed or '
        'first-party metadata. **Q** has only quarantined headline metadata for the initial '
        'claim. Keep Q as an unverified lead even when a later US measure is certain. '
        'Date-only rows can support a broad policy count. Statement-day drift can matter at '
        'the boundary, especially for the 22 Aug Russia item (38).',
        'An action already in force earns no new credit. Prospective renewals, including the '
        '4 Mar border duties after the pause and the 30 Jul Korea fallback, remain in scope. '
        'Asking for implementation is distinct from recording a previously signed order. '
        'For a mixed warning the named family is the scored leg. Tariffs require a new '
        'charge in the schedule, sanctions a relevant designation and troops a reported '
        'withdrawal decision. The Germany decision did not establish completed redeployment. '
        'Russia sanctions in October meet the instrument test twice, without proving the NATO '
        'condition was satisfied. Policy following speech is chronology, with no causal claim.',
        '## Which initial FX moves faded',
        '**All moves are cumulative percentage returns on one unit of target FX in USD. '
        'Positive means the target strengthened.** Invert USD/target pairs before computing '
        'returns and pre-event states. CNH represents China, EUR the euro area. Start at the '
        'last observed close strictly before the public timestamp. D0 is the first subsequent '
        'close, then D1 and D10 are one and ten more observed trading sessions. Counting from '
        'the pre-close instead, the first and tenth new closes are D0 and D9.',
        '**Full** means the later cumulative move reached or crossed zero. **Partial** means '
        'same sign but smaller magnitude. **Kept** means same sign and at least the same '
        'magnitude. Flat starts are separate. Compare endpoints using unrounded prices. '
        'A crossing between endpoints alone does not qualify.',
        fx_summary(fx, core, dates),
        f'The primary comparison uses {len(core)} distinct currency windows on {len(dates)} D0 dates. '
        'It requires a post timestamp and 17:00 NY marks for pre, D0, D1, D9 and D10. '
        'RUB and UAH are indicative only. IDs 14 and 15 share the same CAD window. Count it once. '
        'The basket sensitivity equally weights the USD returns of distinct currencies on each '
        'first-close date. Five Greenland currencies share one catalyst. The Colombia dispute '
        'was already paused on Sunday before its first weekday mark. News overlaps, other USD '
        'drivers and stale prices can all change the apparent response.',
        '## State before the timestamped, matched windows',
        'Cells show median D1 / D10 % (n) from the same pre-close. Size uses the C12 trailing '
        'standardisation. Positioning uses the target currency contract when available, with '
        'no imputation. The [per-currency tables](t02_states.md) also show date-only and '
        'early-mark observations so every FX row has a prior-state record.',
        pooled_conditions(core),
        krw_context(core),
        '## Event ledger',
        'P and F are New York times. A and Q are publication dates only. For A/Q the pre-close '
        'precedes that date and D0 is the first close on or after it. Publication can lag '
        'the true statement, notably the tariff letters. Those returns are indicative. '
        'FX dates below use YY-MM-DD, at 17:00 NY unless the ending hour is shown. '
        '✓ marks the primary sample. The [full windows](t02_events.csv) include D0 and D9 '
        'dates, mark hours and the D0-to-D10 classification.',
        event_tables(c, fx),
        '## Related reports outside the direct count',
        'A threat to unnamed oil buyers or arms suppliers leaves the country facing the new '
        'charge unknown. No IRR or CUP return is inferred. The Yahoo hourly feed gives one '
        'unchanged CUP quote on all 510 observed weekdays in the scan. Its USDIRR series '
        'jumps by a factor of over 20 from 31 Dec 2025 to 6 Jan 2026. These indicative prices cannot '
        'establish a response in the traded market. The table includes illustrative exclusions '
        'and recent context.',
        evidence,
        '## Coverage and reproduction',
        universe,
        'The screen starts with public wire metadata on 1 Jan 2025. Among 6,015 records '
        'from 1–20 Jan, I found no attributable prospective warning by President Biden '
        'meeting the rule. The Russian designation and Cuba easing reports are above. '
        'President-elect remarks are outside the presidential sample. The Trump account '
        'screen starts at noon NY on 20 Jan. Publication times are the source fields. '
        'Archive ingestion and revisions can be later. The 18 Dec feed capture was archived '
        'after the close. The latest included publication is before the cut.',
        'Word hits use tariff, sanction, troop, withdraw, duties, duty, levy, levies, pull out '
        'and pull back. I reviewed candidate warnings and follow-up evidence by hand. I kept '
        'prospective public demands attributed to the US president against a named country '
        'or customs area, grouped same-demand same-day repeats and omitted unspecific global '
        'measures, company targets, domestic deployments, retrospective comments, relief and '
        'standalone implementation announcements. This is a selected list. Text-free images, '
        'translation, paraphrase, missing days and incomplete coverage limit recall. The '
        'later period depends especially heavily on posts and the feed.',
        'Use the ID in [calls](t02_calls.csv) to find the statement, wire and proof references. '
        'The [reference index](t02_references.csv) gives dates, source and timestamp where '
        'available. P is the public post ID. F is the feed GUID. W is the first 16 hex '
        'characters of the v7 article ID, unique in these years. The metadata codes A, V and Q '
        'mean attributed, first-party and quarantined. Only publication metadata is used. '
        'T identifies US Treasury releases. R identifies the Yale Budget Lab tariff-tracker '
        'revision, using policy_effective_date where supplied.',
        'The [tariff checks](t02_tariffs.csv) report maximum statutory lines in Yale’s actual '
        'snapshots through 24 Jul 2026, in percentage points, before the anchor and at each '
        'change to the deadline. recip covers IEEPA reciprocal and related country rates, '
        'fent covers border and China duties and s122 covers the replacement surcharge. '
        'Steel, aircraft, wine and autos check CA 7208, CA 8802, FR 2204 and DE 8703 '
        'respectively. DE is an EU proxy. These maxima can miss exemptions, brief changes or '
        'new measures under other authorities. A scheduled tier may appear before legal '
        'commencement, including China’s 34% April baseline. The later revision log through '
        '4 Dec and dated reports supplement the snapshots. N is a research classification '
        'and cannot rule out every legal action.',
        'For KRW, INR, BRL, COP, RUB and UAH take the last available Yahoo hourly close '
        'ending by 17:00 NY on observed weekdays, excluding 1 Jan and 25 Dec. A bar stamped '
        '16:00 NY ends at 17:00. Earlier closes use prior-date US controls. BIS daily marks before 2025 warm up C12 features. '
        'The source switch can affect early states and a recorded hour does not guarantee '
        'fresh liquidity. Other pairs use [shared market clocks](README.md). '
        'Run `python code/t02.py` after shared markets. The [input receipts](t02_sources.csv) '
        'pin archive URLs and checksums. [Clock checks](t02_clocks.csv) pin dated hourly '
        'and warm-up series. No external article links or images are followed.'
    ]
    (CODE / 't02_ledger.md').write_text('\n\n'.join(sections) + '\n')


def plot(core, days):
    fig, ax = chart('Initial currency losses reversed more often than gains',
                    'Target FX in USD from the last close before the post to D0+1 and D0+10 sessions. '
                    'D0 is the first close after the post.', height=4.55)
    fig.subplots_adjust(left=.285, top=.73, bottom=.21)
    parts = [('All currencies', core), ('Weaker at +1', core[core.D1 < 0]),
             ('Stronger at +1', core[core.D1 > 0]),
             ('Basket weaker at +1', days[days.D1 < 0]),
             ('Basket stronger at +1', days[days.D1 > 0])]
    positions = [5, 4, 3, 1.6, .6]
    ax.grid(False)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 5.6)
    ax.set_yticks(positions, [f'{name}  (n={len(sample)})' for name, sample in parts])
    ax.set_xticks([0, 25, 50, 75, 100], ['0%', '25%', '50%', '75%', '100%'])
    ax.tick_params(axis='y', pad=8, labelsize=10)
    ax.axhline(2.3, color='#bdcfd3', lw=.7)
    categories = [('full', 'Fully reversed', TEAL, 'white'),
                  ('partial', 'Same sign, smaller', '#eaca8d', NAVY),
                  ('kept', 'Same sign, equal or larger', NAVY, 'white')]
    for j, ((_, frame), y) in enumerate(zip(parts, positions)):
        c = counts(frame)
        assert c['flat'] == 0
        left = 0
        for key, label, color, text in categories:
            width = 100 * c[key] / len(frame)
            ax.barh(y, width, height=.69, left=left, color=color, edgecolor='white',
                    lw=.75, label=label if j == 0 else None)
            if width:
                ax.text(left + .5 * width, y, str(c[key]), color=text, weight='bold',
                        va='center', ha='center', fontsize=10.5)
            left += width
    ax.legend(loc='lower center', bbox_to_anchor=(.5, 1.015), ncol=3,
              handlelength=1.15, handletextpad=.5, columnspacing=1.5, borderaxespad=0)
    footer = (f'Counts inside bars. {len(core)} distinct currency windows on {len(days)} D0 '
              'dates, 17:00 NY marks. Baskets weight each affected currency equally within a date.\n'
              'Presidential account archive, OANDA and Yahoo. Results overlap and include five '
              'currencies exposed to the same Greenland announcement.')
    finish(fig, '02', footer)


def summary(c, core, days):
    posts = c[c.clock.eq('P')]
    down, up = core[core.D1.lt(0)], core[core.D1.gt(0)]
    bucket = days[days.D1.lt(0)]
    a, b = core[core.w > 0], core[core.w < 0]
    resolved = posts.status.isin(['Y', 'M', 'N'])
    tally = counts(core)
    by_category = []
    for name, group in [('All', core), ('Weaker at +1', down), ('Stronger at +1', up)]:
        outcome = counts(group)
        by_category.append([name, len(group), reversal(group), outcome['partial'], outcome['kept']])
    body = '\n\n'.join([
        '**Treat the Korea remarks as negotiations.** The 18 Dec feed through 17:00 NY '
        'described terms for troops to stay, with no explicit exit deadline. '
        f'Of {len(posts)} demands in timestamped posts, {int(resolved.sum())} had assessable outcomes. '
        f'US action within 60 calendar days matched {resolution(posts)} of those demands. '
        'One more saw a smaller measure. Six outcomes were unclear and one was still open. '
        f'Including less precisely timed wire and feed entries brings the total to {len(c)} demands. '
        f'US action matched {resolution(c)} of the assessable cases.',
        'Target currency in USD from the last NY close before each post. D0 is the next '
        'close. Compare +1 with +10 sessions after D0. Full means back to or through the '
        'pre-close, partial means same sign with less magnitude.',
        table(['Distinct FX windows', 'n', 'Full reversal', 'Partial', 'Kept'], by_category),
        f'Counting the first and tenth closes after each post instead (D0 → D9), '
        f'{reversal(core, "D0", "D9")} fully reversed. '
        f'After a rise over the five sessions into the pre-close, +1 fully reversed by +10 '
        f'in {reversal(a)} versus {reversal(b)} after a fall. '
        f'Five gains share one Greenland announcement. One basket per D0 leaves '
        f'{reversal(bucket)} reversals among initial losses. '
        '[Dated calls, policy outcomes, FX and sources](code/t02_ledger.md).'])
    headline = (f'{tally["full"]}/{len(core)} currency moves from the last NY close before the post to D0+1 '
                f'fully reversed by D0+10, including {counts(down)["full"]}/{len(down)} losses. '
                'D0 is the next close.')
    caveat = (f'{len(days)} first-close dates, selected posts and overlapping news. '
              'Five currencies share the Greenland shock. No Korea exit deadline in the 18 Dec feed.')
    assert Counter(posts.status)["M"] == 1 and Counter(posts.status)["?"] == 6
    assert Counter(posts.status)["C"] == 1
    return body, headline, caveat


def main():
    calls, scope, universe = screened()
    verify_tiers(calls)
    src.restricted_check()
    fx = observations(calls)
    core = fx[fx.retained]
    groups = baskets(core)
    register(fx)
    ledger(calls, scope, universe, fx, core, groups)
    plot(core, groups)
    body, headline, caveat = summary(calls, core, groups)
    wanted = [
        'T02 · GDELT, direct Reuters/Bloomberg article and timestamp archives, White House '
        'transcripts and image letters are outside this run’s allowlist. Public archived '
        'metadata and attributed posts give partial coverage.',
        'T02 · Full Federal Register, OFAC and Pentagon records for unconfirmed decisions, '
        'plus dependable 17:00 NY prices for restricted currencies and early marks. '
        'BIS daily exchange-rate requests for Cuba and Iran returned HTTP 404.'
    ]
    publish('02', title='Presidential threats, policy and FX reversals', body=body,
            headline=headline, n=len(core), caveat=caveat,
            assets=sorted(pair(ccy) for ccy in fx.ccy.unique()), wanted=wanted)


if __name__ == '__main__':
    main()
