"""Indonesia commodity export rules. Run after markets.py, with the shared cache."""
import json

import numpy as np
import pandas as pd

import common as c
from sources import CACHE, CODE, END
from t09_rules import calendar

PEERS = ['USDMYR', 'USDPHP', 'USDSGD']
NAMES = {'USDIDR': 'USDIDR less peers, pp', 'JCI': 'JCI, %', 'Nickel': 'Nickel ETC, %',
         'Coal': 'Newcastle coal, %', 'Palm': 'Malaysia CPO, %'}
H = [5, 20, 60]
KEYS = [f'+{h}' for h in H]
CLOCKS = ['announcement', 'start']
WINDOW = ('First observed mark on or after each dated report or start to 5, 20 and 60 '
          'subsequent marks on that market’s calendar.')


def markets():
    fx = pd.concat([c.price(k) for k in ['USDIDR', *PEERS]], axis=1, join='inner').dropna()
    raw = json.loads((CACHE / 't09_NICK.L.json').read_text())['chart']['result'][0]
    assert raw['meta']['longName'] == 'WisdomTree Nickel' and raw['meta']['currency'] == 'USD'
    idx = pd.to_datetime(raw['timestamp'], unit='s', utc=True).tz_convert('Europe/London')
    metal = pd.Series(raw['indicators']['quote'][0]['close'], index=idx.tz_localize(None).normalize())
    coal = pd.read_csv(CACHE / 't09_coal.csv', index_col='Date', parse_dates=['Date'],
                       date_format='%m/%d/%Y').Price.sort_index()
    oil = pd.read_csv(CACHE / 't09_fcpo.csv', index_col='datetime', parse_dates=['datetime'])
    assert oil.symbol.eq('MYX:FCPO1!').all() and set(oil.index.hour) == {10, 21}
    # A night-session open belongs to the next trade date.
    oil.index = (oil.index + pd.to_timedelta((oil.index.hour == 21).astype(int), unit='D')).normalize()
    assert oil.index.is_unique and oil.index.weekday.max() < 5
    out = {'USDIDR': fx, 'JCI': c.price('JCI').to_frame(), 'Nickel': metal.to_frame('Nickel'),
           'Coal': coal.to_frame('Coal'), 'Palm': oil.close.to_frame('Palm')}
    return {k: v.dropna().loc[:END] for k, v in out.items()}


def sample(asset, price, rules):
    name = NAMES[asset]
    states = c.states(asset, px=price[asset], local=True)
    base = pd.DataFrame(index=price.index)
    for h in H:
        returns = 100 * (price.shift(-h) / price - 1)
        base[f'+{h}'] = returns[asset]
        if asset == 'USDIDR':
            base[f'+{h}'] -= returns[PEERS].mean(axis=1, skipna=False)
    base = base.loc['2014':]
    span = f'{base.index[0].date()} to {base.index[-1].date()}'
    subset = rules if asset in ('USDIDR', 'JCI') else rules[rules.commodity.map(lambda x: asset in x)]
    pairs = {}
    for clock in CLOCKS:
        events = subset[['context', 'announcement', 'start']].copy().reset_index(drop=True)
        events['event'] = events[clock]
        pos = price.index.searchsorted(events.event)
        assert pos.min() > 0 and pos.max() < len(price)
        events['entry'] = price.index[pos]
        assert events.entry.ge(events.event).all() and events.entry.is_unique
        events = events.join(states.iloc[pos - 1].reset_index(drop=True))
        assert events.pre.lt(events.event).all()
        events = events.join(base, on='entry')
        for h in H:
            events[f'exit{h}'] = price.index.to_series().shift(-h).reindex(events.entry).values
            assert events[f'+{h}'].isna().equals(events[f'exit{h}'].isna())
        window = (f'{name}. {WINDOW} All eligible marks over {span}, through the last '
                  'complete outcome at each horizon. Prior state uses the preceding mark.')
        if asset == 'USDIDR':
            window += ' Match on outright USDIDR. Subtract equal-weight USD returns against MYR, PHP and SGD.'
        c.record('09', asset, events, states.iloc[-1], KEYS, window,
                 label=f'{name} · {clock}', base=base)
        pairs[clock] = events
    return {'base': base, **pairs}


def med(x):
    return f'{c.fmt(x.median())} ({x.count()})'


def triple(frame):
    data = frame[KEYS]
    n = data.count()
    if n.nunique() == 1:
        return ' / '.join(c.fmt(v) for v in data.median()) + f' ({n.iloc[0]})'
    return ' / '.join(med(data[k]) for k in KEYS)


def ledger(rules, citations, samples):
    items = [['Rule', 'Announcement', 'Start', 'Proxy set', 'Dating evidence']]
    for r in rules.itertuples():
        items.append([r.context, r.announcement.date(), r.start.date(), ', '.join(r.commodity), r.evidence])
    parts = ['# Indonesia · rule dates and market reactions',
             '[Scan](../stands_out.md) · [Pre-event splits](t09_states.md) · [Every entry and exit](t09_events.csv) · '
             '[Receipts and hashes](t09_sources.csv) · [Shared markets](market_sources.csv)',
             'Selected introductions and changes since 2014 with both dates available or explicitly proxied. '
             'Count each rule once per clock in FX and stocks. Broad rules enter all three commodity series separately. '
             'No separate event for subsequent lifting, repeated press reports or simultaneous decrees. '
             'Overlapping clocks and overlapping policy windows make the observations dependent.',
             c.table(items[0], items[1:]),
             'The Jan 1, 2027 DSI verification fee is a forward report in a Nov 4 COFCO market note, '
             'outside the completed starts. The Dec 21, 2022 bauxite announcement (3082e10b16) gives June 2023 '
             'without a verified start day or a matched ore series here. Both are excluded.',
             '## Each rule’s path',
             f'{WINDOW} Each row is one rule. The date in each column is the entry. The adjacent numbers '
             'are individual outcomes in horizon order. A dash means the exit was unavailable. '
             'Calendar-day reports can follow a local fixing, and moves before entry are missed. '
             'See the event file for all exit dates and the split tables for all-date comparisons.',
             'FX uses the percent move in USDIDR less the equal-weight percent moves in USDMYR, USDPHP and '
             'USDSGD on common ECB fixing dates. Positive means rupiah underperformance. JCI is local price return. '
             'The commodity series are USD WisdomTree Nickel (NICK.L), Newcastle coal futures and MYX:FCPO1! '
             'palm futures. Nickel is refined metal exposure. Indonesian ore can diverge. Grades, carry, contract rolls '
             'and policy spillovers into Malaysian prices and FX can all matter. FCPO bars stamped 21:00 roll to '
             'the next calendar date and 10:00 bars retain their date, giving unique weekdays. '
             'No missing marks are filled. US controls stop before the local mark date. '
             'No matching CFTC leveraged-funds contracts for these instruments.']
    for asset, frames in samples.items():
        date = frames['base'].index[-1]
        rows = []
        for left, right in zip(frames['announcement'].itertuples(), frames['start'].itertuples(), strict=True):
            assert left.context == right.context
            vals = [' / '.join(c.fmt(v) for v in frames[k].loc[left.Index, KEYS]) for k in CLOCKS]
            rows.append([left.context, left.entry.date(), vals[0], right.entry.date(), vals[1]])
        parts += [f'### {NAMES[asset]}',
                  f'Last observation and comparison state {date.date()} ({(END - date).days} days before cutoff).',
                  c.table(['Rule', 'Announcement mark', '+5 / +20 / +60', 'Start mark', '+5 / +20 / +60'], rows)]
    parts += ['## Dated locators',
              'Short identifiers are unique article ID prefixes in the shared wires.zip archive. '
              'Headline-only evidence and records flagged as quarantined metadata carry less weight than legal text. '
              'Legal texts and registers here are public GitHub snapshots, including OCR.',
              c.table(['Date', 'ID or instrument', 'Receipt file and locator'], citations)]
    (CODE / 't09_ledger.md').write_text('\n\n'.join(parts) + '\n')


def chart(fx):
    a, b = [fx[k] for k in CLOCKS]
    y = np.arange(len(a))
    all_dates = fx['base']['+20'].dropna()
    fig, ax = c.chart('Rupiah performance depends on where the clock starts',
                      'USDIDR less equal-weight USDMYR, USDPHP and USDSGD, pp   ·   First fix on or after date to 20 fixes later',
                      height=5.3)
    fig.subplots_adjust(left=.257)
    ax.grid(False)
    ax.grid(axis='x')
    ax.axvline(all_dates.median(), ymax=.888, color=c.GREY, lw=1.2, ls='--',
               label=f'All-date median {c.fmt(all_dates.median())} pp (n={len(all_dates):,})')
    ax.hlines(y, a['+20'], b['+20'], lw=2, color='#bec8d0')
    ax.scatter(a['+20'], y, marker='o', s=76, edgecolor=c.TEAL, linewidths=1.8, facecolors='white',
               zorder=3, label='Announcement')
    ax.scatter(b['+20'], y, marker='D', s=19, color=c.BRICK, zorder=4, label='Start')
    ax.set_yticks(y, [f'{r.announcement.year}   {r.context}' for r in a.itertuples()])
    ax.set_ylim(len(a)-.4, -1.6)
    ax.legend(loc='upper left', ncol=3)
    ax.set_xlabel('←  IDR stronger than peers                                      IDR weaker than peers  →')
    c.finish(fig, '09', f"ECB fixes, {fx['base'].index[0].date()} to {END.date()}. Each row is one rule (n={len(a)}). "
             'Overlaid markers indicate coinciding outcomes. Policy windows overlap.')


def main():
    rules, citations = calendar()
    data = {k: sample(k, v, rules) for k, v in markets().items()}
    ledger(rules, citations, data)
    fx = data['USDIDR']
    chart(fx)
    rows = [[NAMES[asset], *[triple(s[key]) for key in (*CLOCKS, 'base')]] for asset, s in data.items()]
    a, b = fx['announcement'], fx['start']
    benchmark = med(fx['base']['+20'])
    headline = (f"Median USDIDR less peers over 20 fixes from the first ECB fix on or after each "
                f"announcement was {c.fmt(a['+20'].median())} pp and from each start "
                f"{c.fmt(b['+20'].median())} pp.")
    comparison = (f"All eligible ECB fixes from {fx['base'].index[0].date()} through {END.date()}, "
                  f"20 fixes forward, median {c.fmt(fx['base']['+20'].median())} pp "
                  f"(n={fx['base']['+20'].count()}).")
    caveat = ('Selected rules since 2014. Some dates are proxies, windows overlap and three pairs '
              'share the same first fix. June 2026 marked a transition.')
    split = (f"At +20 from start, the median FX gap was {med(b.loc[b.w > 0, '+20'])} pp "
             f"after USDIDR rose over the prior five fixes and {med(b.loc[b.w < 0, '+20'])} pp "
             f"after it fell, against {benchmark} pp across all dates.")
    retention = b.set_index('context')['+20']
    detail = (f"The two retention starts went opposite ways at +20, "
              f"{c.fmt(retention['Retention'])} pp in 2023 and "
              f"{c.fmt(retention['Longer retention'])} pp in 2025.")
    body = f"""**The rupiah lagged peers at +20 from announcement and beat them from the start date.** {detail}

{WINDOW} Medians in **+5 / +20 / +60 (n)** order. FX is USDIDR less equal-weight USDMYR, USDPHP and USDSGD returns on common ECB fixes. Positive means weaker IDR. Each market’s base uses every complete window since 2014 or the first available date.

{c.table(['Market', 'Announcement', 'Start', 'All dates'], rows)}

{split} {caveat}

[Rule dates, sources and individual paths](code/t09_ledger.md) cover broad rules across three proxies. FX and JCI run to 22 Dec 2026. Nickel ends 17 Dec, coal 19 Jun and palm 17 Jul, stale by 5, 186 and 158 days respectively. The Nov 4 report of a Jan 1, 2027 DSI verification fee remains unconfirmed and outside the sample."""
    wanted = [
        'Indonesian gazette or ministry notices for exact release times, the 2025 effective date, '
        'exclusive routing and the reported DSI fee. Archived reports give only some of these dates.',
        'Indonesian ore, coal and palm cash prices and current daily commodity closes. '
        'Yahoo ^SPGSNI and ^SPGSNITR were unavailable. No verified bauxite start day and matched series.',
    ]
    c.publish('09', 'Indonesian commodity export rules', body, headline, len(a), caveat,
              ['USDIDR', *PEERS, 'JCI', 'NICK.L', 'Newcastle coal', 'FCPO'], wanted,
              base_rate=comparison, why_rejected='Retention did not consistently support IDR. ' + detail)


if __name__ == '__main__':
    main()
