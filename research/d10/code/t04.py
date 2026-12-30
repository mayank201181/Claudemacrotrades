"""Topic 4. Run from research/d10 after markets.py. Source pins in t04_sources.csv."""
from hashlib import sha256
import json
import pickletools
import re

import numpy as np
import pandas as pd
import requests

from common import price, states, record, report_states, fmt, table, chart, finish, NAVY, TEAL, BRICK, GREY
from news import headlines
from sources import CACHE, WORK, CODE, END, NY, verify

D = WORK / 't04'
D.mkdir(exist_ok=True)
SOURCES = pd.read_csv(CODE / 't04_sources.csv').set_index('file')
FIELDS = ['D0', '+1', '+2', '+5']


def source(name):
    pin = SOURCES.loc[name]
    path = D / name
    assert path.parent == D and pin.url.startswith('https://raw.githubusercontent.com/')
    if not path.exists():
        response = requests.get(pin.url, timeout=90, allow_redirects=False)
        if response.status_code != 200:
            raise ValueError((name, response.status_code))
        path.write_bytes(response.content)
    assert sha256(path.read_bytes()).hexdigest() == pin.sha256
    return path


def linked():
    """Chain within-delivery ratios at identified switches, including post-event days."""
    p = price('Brent').round(2)
    factor = p / p.shift()
    links = []

    def roll(t, before, after, delivery, name):
        j = p.index.get_loc(t)
        assert j and before > 0 and after > 0 and t not in {x['date'] for x in links}
        factor.at[t] = after / before
        links.append(dict(date=t, prev=p.index[j-1], generic_prev=p.iloc[j-1], generic_new=p.iloc[j],
                          delivery=delivery, matched_prev=before, matched_new=after, source=name))

    archive = pd.read_csv(CACHE / 'BRENT_W.csv', parse_dates=[0], index_col=0)
    d = archive[(archive.index.hour == 23) & (archive.index.weekday < 5)].loc['1989':'2012'].copy()
    d.index = d.index.normalize()
    for a, b in [('2002-12-17', '2002-12-27'), ('2003-08-15', '2003-08-18')]:
        d.loc[a:b, ['CARRY', 'CARRY_CONTRACT']] = d.loc[a:b, ['PRICE', 'PRICE_CONTRACT']].values
    d = d.reindex(p.index)
    check = d.CARRY.round(2).eq(p)
    swap = d.CARRY_CONTRACT.ne(d.CARRY_CONTRACT.shift()) & d.CARRY_CONTRACT.eq(d.PRICE_CONTRACT.shift())
    for t in p.index[check & check.shift(fill_value=False) & swap & d.PRICE.shift().notna()]:
        roll(t, d.PRICE.shift().at[t], p.at[t], str(int(d.at[t, 'CARRY_CONTRACT']))[:6], 'BRENT_W.csv')

    # At later first-of-month changes, require independent confirmation of both
    # nearby marks. Use the old/new spread when both delivery codes are observed.
    generic = pd.read_csv(source('oil_futures.csv'), index_col=0, parse_dates=[0], date_format='%d.%m.%Y')
    daily = archive[archive.index.hour == 23].copy()
    daily.index = daily.index.normalize()
    paired = archive[archive.index.hour == 18].dropna(subset=['CARRY', 'PRICE'])
    months = p.index.to_series().dt.month
    for t in p.index[months.ne(months.shift()) & (p.index >= '2016-03-01') & (p.index <= '2024-03-01')]:
        prior = p.index[p.index.get_loc(t)-1]
        if not all(p.at[u] == generic.at[u, 'Brent_1m'] for u in (prior, t)):
            continue
        old, new = [int((t+pd.DateOffset(months=k)).strftime('%Y%m00')) for k in [1, 2]]
        pair = paired.loc[paired.index.normalize() == prior]
        pair = pair[(pair.CARRY_CONTRACT == old) & (pair.PRICE_CONTRACT == new)]
        if len(pair) and daily.at[t, 'PRICE_CONTRACT'] == new:
            v = pair.iloc[-1]
            old_spread = round(v.PRICE - v.CARRY, 2)
            roll(t, round(p.at[prior]+old_spread, 2), p.at[t], str(new)[:6], 'BRENT_W.csv')
            links[-1].update(method='estimated prior from calendar spread', spread_time=v.name,
                             old_quote=v.CARRY, new_quote=v.PRICE)
        elif (daily.at[prior, 'CARRY_CONTRACT'] == daily.at[t, 'CARRY_CONTRACT']
              and daily.at[prior, 'CARRY'] == generic.at[prior, 'Brent_3m']
              and daily.at[t, 'PRICE'] == generic.at[t, 'Brent_3m']):
            # In late 2023 the archive moves further out the curve.
            delivery = str(int(daily.at[t, 'CARRY_CONTRACT']))[:6]
            roll(t, daily.at[prior, 'CARRY'], daily.at[t, 'CARRY'], delivery, 'BRENT_W.csv')
            links[-1].update(method='same deferred delivery')

    s = pd.read_csv(source('brent_futures.csv'), parse_dates=['query_date', 'fut_last_trade_dt()'])
    strip = s.pivot(index='query_date', columns='fut_last_trade_dt()', values='px_last(dates=#dt)').round(2)
    dates = p.index.intersection(strip.index)
    front = pd.Series(strip.columns[strip.columns.searchsorted(dates)], index=dates)
    for t in dates[front.ne(front.shift())][1:]:
        prior = p.index[p.index.get_loc(t)-1]
        assert p.at[prior] == strip.at[prior, front.at[prior]] and p.at[t] == strip.at[t, front.at[t]]
        month = s.loc[(s.query_date == t) & (s['fut_last_trade_dt()'] == front.at[t]), 'FUT_MONTH_YR'].item()
        roll(t, strip.at[prior, front.at[t]], p.at[t], month, 'brent_futures.csv')

    # Frozen 1d closes (USD/bbl). Yahoo chart responses are mutable. July–November
    # use February 2027 as an explicitly deferred one-return proxy at the month change.
    for name, days, levels in [
        ('BZG27_early.json', ['06-30', '07-01', '07-31', '08-03', '08-31', '09-01', '09-30', '10-01'],
         [72.18, 71.89, 79.35, 77.10, 84.22, 86.25, 92.85, 95.38]),
        ('BZG27.NYM.json', ['10-30', '11-02', '11-30', '12-01'], [109.56, 101.70, 90.44, 94.79]),
    ]:
        feb = pd.Series(levels, index=pd.to_datetime(['2026-'+day for day in days]))
        if (D / name).exists():
            blob = (D / name).read_bytes()
            assert sha256(blob).hexdigest() == SOURCES.at[name, 'sha256']
            result = json.loads(blob)['chart']['result'][0]
            dates = pd.to_datetime(result['timestamp'], unit='s', utc=True).tz_convert(NY)
            close = pd.Series(result['indicators']['quote'][0]['close'], index=dates.normalize().tz_localize(None))
            assert close.round(2).loc[feb.index].equals(feb)
        for i in range(1, len(levels), 2):
            t = feb.index[i]
            assert p.index[p.index.get_loc(t)-1] == feb.index[i-1]
            roll(t, feb.iloc[i-1], feb.iloc[i], 'FEB 27', name)
    audit = pd.DataFrame(links).sort_values('date')
    audit.loc[(audit.date.dt.year == 2026) & (audit.date.dt.month.between(7,11)), 'method'] = 'same deferred delivery'
    audit['method'] = audit.method.fillna('incoming delivery')
    audit.to_csv(CODE / 't04_rolls.csv', index=False)
    assert factor.isna().sum() == 1 and p.index[-1] == END
    index = factor.fillna(1).cumprod()
    return index * p.iloc[0], p



# Manually reviewed reports. The two late dispatches are retained as explicit exclusions.
# Benzinga locators are CSV record numbers including the header, not physical line counts.
BENZINGA = [
    ('2015-04-02', 14, 'Rouhani', 'Rouhani said key Iran nuclear terms were agreed.'),
    ('2019-09-17', 197, 'Diplomacy', 'Trump kept diplomacy with Iran open. Saudi output news overlapped.'),
    ('2020-04-09', 170, 'Yemen', 'Saudi-led coalition announced a two-week Yemen ceasefire.'),
    ('2022-08-03', 60, 'Vienna', 'Iran sent its chief negotiator to Vienna to revive nuclear talks.'),
    ('2024-02-01', 24, 'Qatar', 'Qatari official reported a positive initial Hamas reception to Gaza proposal, no deal.'),
    ('2025-06-23', 287, 'Ceasefire', 'Trump announced an Israel–Iran ceasefire after the oil close.'),
    ('2025-10-10', 134, 'Gaza', 'Gaza ceasefire in effect. US tariff headlines overlapped.'),
    ('2026-01-15', 202, 'executions', 'Trump said he was told killings in Iran were stopping.'),
    ('2026-03-10', 211, 'Iran', 'Trump described the Iran war as nearly over.'),
    ('2026-03-23', 563, 'pause', 'Trump reported Iran talks and paused strikes on energy infrastructure.'),
    ('2026-04-08', 144, 'Hegseth', 'Hegseth said Hormuz was open and expected the ceasefire to hold.'),
    ('2026-04-17', 356, 'Lebanon', 'Iran’s foreign minister announced passage through Hormuz during the Lebanon truce.'),
    ('2026-05-06', 107, 'progress', 'Trump reported progress toward an agreement with Iran.'),
    ('2026-05-20', 312, 'negotiations', 'White House press pool reported negotiations with Iran in final stages.'),
    ('2026-07-24', 381, 'Houthis', 'Houthis said they did not seek to close Bab al-Mandeb.'),
    ('2026-07-27', 395, 'Iran', 'Iran offered to halt strikes if the US bombing pause held.'),
    ('2026-08-25', 283, 'Pakistan', 'Source close to Iran’s negotiating team reported Hormuz terms via Pakistan.'),
    ('2026-11-02', 33, 'mediators', 'Iran’s foreign minister offered conditional reopening and talks through mediators.'),
]


def evidence(dates):
    items = []

    def add(day, name, locator, when, note, provider):
        t = pd.Timestamp(day)
        at = pd.Timestamp(when)
        # A dated report without a clock establishes association only.
        if at.tz is None:
            assert at == t
            stamp = day
            in_window = True
        else:
            stamp = at.tz_convert('UTC').isoformat()
            pre = dates[dates.get_loc(t)-1]
            cutoff = pd.Timedelta(hours=14, minutes=30)
            in_window = (pre+cutoff).tz_localize(NY) < at <= (t+cutoff).tz_localize(NY)
        items.append(dict(event=t, published_utc_or_day=stamp, within_cut=in_window,
                          note=note, via=provider, source=name, locator=locator))

    chron = source('chron.txt').read_text().split('id="1990"')[1].split('id="1991"')[0]
    for day, phrase, note in [
        ('1990-10-01', 'willing to negotiate the occupation', 'Hussein signalled willingness to negotiate on Kuwait.'),
        ('1990-11-30', 'offers to send Secretary of State', 'Bush offered to send Baker to Baghdad for talks.')]:
        locator = pd.Timestamp(day).strftime('%B %-d')
        assert any(phrase in line and locator in line for line in chron.splitlines())
        add(day, 'chron.txt', locator, day, note, 'Chronology of world oil market events')

    for day, offset, phrase, note in [
        ('2009-01-07', 678681, 'Solana', 'EU’s Solana said a Gaza ceasefire was possible soon.'),
        ('2009-01-19', 116018, 'Gaza', 'Reuters reported the Gaza ceasefire in place.'),
        ('2016-02-23', 86813, 'truce', 'Syrian opposition reportedly agreed a provisional truce.')]:
        stem = day.replace('-', '')
        name = stem + '.pkl'
        # Parse literal strings as data, never load or execute a pickle.
        text = {i: a for _, a, i in pickletools.genops(source(name).read_bytes())
                if isinstance(a, str) and i <= offset}
        assert phrase in text[offset]
        clock = text[sorted(text)[-2]]
        assert clock.startswith(stem)
        tm = re.search(r'(\d+:\d+)\s*([AP]M) (EST|UTC)', clock)
        tz = NY if tm[3] == 'EST' else 'UTC'
        stamp = pd.to_datetime(stem+tm[1]+tm[2], format='%Y%m%d%I:%M%p').tz_localize(tz)
        add(day, name, 'byte '+str(offset), stamp, note, 'Reuters')

    day = '2020-03-26'
    wire = headlines('(?i)yemen', day, day)
    article = '4976e8a17be4c5c2bc2702fce7b992b01cad96dbcf9f25070c698f6024fc8b6a'
    r = wire[wire.article_id.eq(article)].iloc[0]
    assert r.provider == 'reuters' and r.headline_semantics == 'exact_string_from_attributed_metadata'
    assert 'truce' in r.headline
    add(day, 'wires.zip', article, day, 'Yemen’s warring parties backed the UN truce call.', 'Reuters metadata')

    for day, row, phrase, note in BENZINGA:
        name = 'ben' + day[:7] + '.csv'
        r = pd.read_csv(source(name)).iloc[row-2]
        assert phrase.lower() in r.headline.lower()
        add(day, name, 'record '+str(row), r.time, note, 'Benzinga')

    for day, published, note in [
        ('2024-10-08', '2024-10-09', 'Report of Hezbollah willingness to discuss a truce came after the oil close.'),
        ('2024-10-28', '2024-10-27', 'Iran’s military prioritised Gaza and Lebanon ceasefires after Israel’s strike.'),
        ('2026-02-02', '2026-02-02', 'Iran expected a US negotiating framework within days.'),
        ('2026-05-05', '2026-05-05', 'Hegseth said the US–Iran ceasefire still held.')]:
        name = 'article'+published+'.txt'
        stamp = re.search('^date: (.*)$', source(name).read_text(), re.M)[1]
        add(day, name, 'dateline', stamp, note, 'RTHK' if day == '2024-10-08' else 'CNA')

    name = '2026-12.csv'
    feed = pd.read_csv(source(name))
    r = feed.loc[feed.time.eq('2026-12-23T05:38:00Z') & feed.headline.str.contains('No Immediate Strikes')].iloc[0]
    add('2026-12-23', name, r.time, r.time, 'Trump signalled no immediate strikes against Iran.', r.source)
    out = pd.DataFrame(items).set_index('event').sort_index()
    assert set(out.index[~out.within_cut]) == set(pd.to_datetime(['2024-10-08', '2025-06-23']))
    return out


def sample(x, p):
    evidence_log = evidence(x.index)
    move = (100 * (x / x.shift() - 1)).round(9)
    z = states('Brent', px=x)
    # Restore each row to its own contemporaneous quote scale for display.
    for k in ('level', 'mean50', 'mean200'):
        z[k] = z[k] * (p / x)
    y = z.shift().loc['1990':].copy()
    y['event'] = y.index
    y['observed_close'] = p.shift()
    y['D0'] = move
    y['w'] = y.w.round(9)
    y['m'] = y.m.round(9)
    y['tagged'] = (y.w > 0) & y.index.isin(evidence_log.index[evidence_log.within_cut]) & y.D0.le(-3.5)
    e = y.loc[y.D0.le(-3.5)].copy()
    evidence_log = evidence_log.join(y[['pre', 'w', 'D0', 'tagged']])
    evidence_log.to_csv(CODE / 't04_remarks.csv', float_format='%.8g')
    assert e.tagged.sum() == 24 and e.index.is_unique
    assert e.loc[e.tagged, 'w'].gt(0).all() and e.D0.le(-3.5).all()
    future = pd.DataFrame({h: x.shift(-h) for h in range(1, 6)}).loc[e.index]
    assert future.notna().all().all()
    for h in (1, 2, 5):
        e[f'+{h}'] = (100 * (future[h] / x.loc[e.index] - 1)).round(9)
        e[f'end_{h}'] = x.index.to_series().shift(-h)
    hits = future.div(x.shift().loc[e.index], axis=0).round(11).ge(1)
    e['retraced'] = hits.any(axis=1)
    e['first_hit'] = pd.NaT
    for h in range(1, 6):
        mask = e.first_hit.isna() & hits[h]
        e.loc[mask, 'first_hit'] = x.index.to_series().shift(-h).loc[e.index[mask]]
    assert e.first_hit.notna().equals(e.retraced)
    e['context'] = np.where(e.retraced, 'recovered by +5', 'below prior close through +5')
    e['note'] = evidence_log.note
    e['note'] = e.note.fillna('No verified easing tag.')
    e.loc[e.w.le(0), 'note'] = 'No prior five-session rise.'
    target = z.iloc[-2].copy()
    assert target.pre == pd.Timestamp('2026-12-22') and move.iloc[-1] > -3.5
    return e, target


TITLE = 'Brent after Middle East de-escalation reports'
WINDOW = ('1 Jan 1990–23 Dec 2026. D0 is a Brent loss ≥3.5% from the preceding close. '
          'The prior rally is D−6 to D−1. Returns in % run from D−1 to D0, then separately '
          'from D0 to +1, +2 and +5 Brent closes. A full retracement requires any +1 to +5 '
          'close at or above D−1. Five-session results are background, not caused by the event.')
LIMITS = ('News coverage is uneven, especially before 2009. The reports overlap other market news. '
          'The 2026 cases cluster, and some contract changes use proxies.')


def pct(v):
    return fmt(v)+'%'


def recovered(g):
    return f'{int(g.retraced.sum())}/{len(g)}'


def med(g, h):
    return pct(g[h].median())


def groups(g):
    return [g.loc[g.tagged], g.loc[~g.tagged], g]


def when(t):
    return t.strftime('%Y-%m-%d')


def individual(g):
    rows = []
    for t, row in g.iterrows():
        recovery = when(row.first_hit) if pd.notna(row.first_hit) else '—'
        rows.append([when(t), 'Yes' if row.tagged else 'No', fmt(row.w),
                     *(fmt(row[k]) for k in FIELDS), recovery, row.note])
    return table(['Date', 'Tagged', 'Prior 5', 'D0', '+1', '+2', '+5', 'First recovery', 'Dated evidence or exclusion'], rows)


def ledger(e):
    blocks = [
        '# 04 · Brent dates and roll treatment',
        '[Scan](../stands_out.md) · [Pre-event states](t04_states.md) · [All falls and window ends](t04_events.csv) · '
        '[Report times and record locators](t04_remarks.csv) · [Source pins](t04_sources.csv) · '
        '[Market pins](market_sources.csv) · [Matched prices](t04_rolls.csv)',
        WINDOW + ' Each row below is one session. The dash means no closing recovery by +5.',
        '### How the dates were tagged',
        f'Of the {len(e)} falls, {int(e.w.gt(0).sum())} followed a rise. '
        'The manual review covered a dated oil chronology, Reuters metadata, Benzinga reports and CNA dispatches '
        'for named parties or mediators signalling contact, restraint, a ceasefire or safer passage. '
        'Proposals count, including conditional ones. A supply increase alone does not qualify. '
        'These are manually identified associations. Other falls include unverified dates and all failures of the rally test.',
        'Timed reports use the first Brent close after publication, with 14:30 New York as the settlement proxy. '
        'The two 1990 chronology entries and the Reuters Yemen item on 26 Mar 2020 have only a date, '
        'so sequence within those days is unknown. The RTHK item on the Hezbollah truce stance and '
        'the formal Israel–Iran ceasefire announcement were published after the 8 Oct 2024 and 23 Jun 2025 '
        'closes respectively. Neither was backdated. The 19 Jan 2009 Gaza report failed the prior-rise condition.',
        '### Tagged dates through 2025', individual(e.loc[:'2025'].query('tagged')),
        '### All 2026 falls', individual(e.loc['2026':]),
        '### Measuring the same contract through a switch',
        'Start with the shared [nearby chain](markets.py). Multiply daily price ratios on one continuous index, '
        'rebased to the first quote. Use it for the drawdown, state, subsequent returns and full recovery. '
        'Where both adjacent nearby marks agree to a cent with BRENT_W through Oct 2012, use the incoming '
        'contract’s prior quote at a switch. The [switch ledger](t04_rolls.csv) records both legs. '
        'State levels and moving averages are expressed on each row’s own pre-event price scale.',
        'At 56 month changes from Apr 2017 to Jul 2023, both adjacent nearby prices match the separate '
        'oil_futures.csv series. The incoming settlement for the prior session is **estimated** by adding '
        'the new-minus-old contract spread at the prior date’s 18:00 archive stamp to the old settlement. '
        'This assumes no subsequent spread move. On 1 Apr 2020 this removes a price jump inside the '
        '26 Mar recovery window. On 1 Aug 2022 it changes the prior five-session move for 3 Aug.',
        'Four later switches use a common deferred delivery where the archive matches the independent third-month '
        'prices across the change. This excludes 1 Feb 2024, when May fell 2.32% against a generic 3.68% fall. '
        'Unmatched switches retain the generic series and can distort thresholds, states or returns. '
        'These include the five-session windows after 23 Feb 2016 and 28 Oct 2024.',
        'February–June 2026 switches use the incoming delivery from the dated ICE contract sheet. '
        'The first sessions of July–November each use a one-day February 2027 proxy, which can move less than '
        'the front. December uses February as the incoming contract. On 2 Nov the proxy fell from $109.56 '
        'to $101.70 (−7.17%). On 23 Dec Yahoo’s blank generic row is replaced by February’s $90.65 '
        'previous-close field checked against that delivery’s hourly quote. The preceding Brent close on 22 Dec was $93.90.',
    ]
    switches = pd.read_csv(CODE / 't04_rolls.csv').set_index('date')
    assert switches.method.str.startswith('estimated').sum() == 56
    assert switches.loc[:'2025'].method.eq('same deferred delivery').sum() == 4
    rows = []
    for t, row in switches.loc['2026':].iterrows():
        raw = (row.generic_new/row.generic_prev-1)*100
        matched = (row.matched_new/row.matched_prev-1)*100
        rows.append([row.prev, t, row.delivery, fmt(raw), fmt(matched), 'Yes' if matched <= -3.5 else 'No'])
    blocks += ['Each row runs from the prior observed Brent close to the switch close. Percent changes.',
               table(['Start', 'End', 'Matched month', 'Generic', 'Used', 'Fall ≥3.5%'], rows)]
    (CODE / 't04_ledger.md').write_text('\n\n'.join(blocks)+'\n')


def figure(e):
    fig, ax = chart('Brent’s median next-day move was negative after easing reports',
                    'Median return from the close of a ≥3.5% fall to +1 and +2 Brent closes   ·   1 Jan 1990–23 Dec 2026', 4.5)
    data = groups(e)
    positions = np.array([0, 1.15])
    for g, name, color, step in zip(data, ['Easing after rally', 'Other falls', 'All falls'],
                                    [BRICK, NAVY, TEAL], [-1, 0, 1]):
        v = g[['+1', '+2']].median().to_numpy()
        bars = ax.bar(positions+.26*step, v, width=.23, color=color, label=f'{name}  (n={len(g)})')
        ax.bar_label(bars, labels=[pct(x) for x in v], padding=5, color=color, weight='bold')
    ax.axhline(0, color=GREY, lw=.85)
    ax.set_yticks([-.6, -.3, 0, .3, .6], ['−0.6%', '−0.3%', '0%', '+0.3%', '+0.6%'])
    ax.set_ylim(-.85, .86)
    ax.set_xticks(positions, ['+1 session', '+2 sessions'])
    ax.legend(ncol=3, loc='upper center')
    finish(fig, '04', 'D09 nearby Brent, matched rolls and dated reports. Some roll prices are estimates. News coverage varies and windows overlap.')


def report(e, target, p):
    a, b, _ = groups(e)
    year = e.loc['2026':]
    first = record('04', 'Brent', a, target, FIELDS, WINDOW, 'Easing reports after a five-session rise', base=e)
    record('04', 'Brent', b, target, FIELDS, WINDOW, 'All other falls of at least 3.5%', base=e)
    report_states('04', TITLE)
    assert len(first) == 5 and len(a)+len(b) == len(e)
    rows = []
    for label, g in [('1990–2026', e), ('2026', year)]:
        for category, sample_ in zip(['Easing after rally', 'Other falls', '**All falls**'], groups(g)):
            rows.append([label, category, len(sample_), *(fmt(sample_[v].median()) for v in FIELDS),
                         recovered(sample_)])
    all_up, all_down = e[e.m > 0], e[e.m < 0]
    up = a[a.m > 0]
    down = a[a.m < 0]
    assert len(up)+len(down) == len(a)
    dated = ', '.join(f"{when(r.event)} {pct(r['+1'])}" for _, r in first.iterrows())
    near = (f"**23 Dec missed the cutoff.** February 2027 Brent gained {abs(target.w):.2f}% from 15 to 22 Dec, "
            f"then fell from ${p.iloc[-2]:.2f} to ${p.iloc[-1]:.2f} ({pct(100*(p.iloc[-1]/p.iloc[-2]-1))}). "
            'OilPrice reported at 05:38 UTC that Trump signalled no immediate Iran strikes.')
    headline = (f"Brent fell 3.46% on 23 Dec, short of 3.5%. After ≥3.5% falls with a prior five-session "
                f"rally and a Middle East easing report, the median move from D0 to +1 was {med(a,'+1')}, "
                f"and to +2 {med(a,'+2')}.")
    base = (f"All {len(e)} Brent falls ≥3.5% over 1 Jan 1990–23 Dec 2026 had median returns of "
            f"{med(e,'+1')} at +1 and {med(e,'+2')} at +2 from D0.")
    text = [
        '## 4. Brent · large falls after Middle East easing reports',
        near,
        WINDOW,
        table(['Period', 'Median Brent %', 'n', 'D0', '+1', '+2', '+5', 'Full recovery by +5'], rows),
        f"**Prior 21 sessions.** After a rise, the median D0 to +1 return was {med(up,'+1')} for easing reports "
        f"(n={len(up)}) vs {med(all_up,'+1')} for all falls after a rise (n={len(all_up)}). "
        f"After a decline it was {med(down,'+1')} (n={len(down)}) vs {med(all_down,'+1')} (n={len(all_down)}). "
        "[All pre-event splits and nearest five](code/t04_states.md) use US 2y and the CFTC’s NYMEX Brent "
        "managed-money category. Leveraged funds are unavailable.",
        f"**Five closest to 22 Dec** among the tagged dates, from D0 to +1 in rank order — {dated}.",
        '![Brent returns after sharp falls](charts/t04.png)',
        f"[Dated remarks and all 2026 cases](code/t04_ledger.md) · [Sources](code/t04_sources.csv). "
        f"{len(year.loc[year.tagged])} of {len(a)} tags are in 2026. Earlier coverage is patchy and windows overlap. "
        "Some rolls are estimated or unmatched. July–November 2026 switches use February 2027 for one session each.",
        '**Sources wanted** — January 2027 Brent history for the 2 Nov switch and early newspaper archives '
        '(Yahoo BZF27.NYM and selected historical front pages returned 404).',
    ]
    (WORK / 't04.md').write_text('\n\n'.join(text)+'\n')
    digest = dict(topic=TITLE, headline=headline, n=len(a), base_rate=base, caveat=LIMITS,
                  assets=['Brent'], as_of='2026-12-23',
                  why_rejected=(f"In 2026, {recovered(groups(year)[0])} regained the prior close by +5 vs "
                                f"{recovered(year)} across all falls. That gap largely disappeared over 1990–23 Dec 2026, "
                                f"with {recovered(a)} vs {recovered(e)}. Background, not caused by the event."))
    (WORK / 't04.json').write_text(json.dumps(digest, indent=2, ensure_ascii=False)+'\n')
    (WORK / 't04.bullet').write_text(
        f"**Brent missed −3.5% on 23 Dec** (−3.46%). From 1 Jan 1990 to 23 Dec 2026, the median D0 to +1 move after a "
        f"≥3.5% fall on easing news after a five-session rise was {med(a,'+1')} (n={len(a)}) vs {med(e,'+1')} on all ≥3.5% falls "
        f"(n={len(e)}). {len(year.loc[year.tagged])} reports cluster in 2026.\n")


if __name__ == '__main__':
    verify()
    x, p = linked()
    e, target = sample(x, p)
    ledger(e)
    figure(e)
    report(e, target, p)
