"""December German funding headlines. Run after sources.py and markets.py.

An explicit record in the announcement-day report is observable. Whether that
record was against the highest *initial* gross programme cannot be inferred from
an outturn, a quarterly revision or the annual net borrowing requirement.
"""
from io import BytesIO
import json
import re

import numpy as np
import pandas as pd
import pyreadr

from common import BRICK, GREY, NAVY, TEAL, chart, finish, fmt, price, publish, record, states, table
from news import headlines
from sources import CACHE, CODE, END, OUTPUT, PINS, fetch, read_git, verify

ID = '09'
LIVE = pd.Timestamp('2026-12-17')
CUT = pd.Timestamp('2026-12-21T22:00Z')
BUND, SPREAD, FX = 'Bund10Y', 'EUR10YMinusBund', 'EURUSD'
# One date per forward-looking December announcement. Further evidence on the
# same day, and a later 2021 update, are recorded separately in t09_calendar.csv.
ANNOUNCEMENTS = {
    '2017-12-19': ('Borrowing increase', '3deb273dbeff2907', 'capital markets in 2018'),
    '2019-12-19': ('Green bond plans', '12de107452857350', 'second half of 2020'),
    '2020-12-17': ('Up to €471bn', '310646ec34189741', '471 billion euros in 2021'),
    '2021-12-16': ('About €410bn', '17f4291a36c1a795', '410 bln euros in 2022'),
    '2022-12-14': ('Record', '2ac6f02b5daa377c', 'record debt issuance in 2023'),
    '2023-12-19': ('Smaller programme', '2eef4aae7ceae4d0', 'Trim Federal Debt Sales Next Year'),
    '2025-12-18': ('Record', 'edc5c7a6d52dbba4', 'Debt Sales to Record'),
}
DETAILS = [
    ('2020-12-17', 'Outlook reported', 'cfc61c492aaf55b1', 'after issuance outlook'),
    ('2021-09-21', 'Later update excluded', '0eb67ed2f3580490', 'record debt issuance in 2021'),
    ('2022-12-14', 'Second record report', 'e5498a39af26ce68', 'Record Federal Debt'),
    ('2025-12-18', '20y launch plans', '021be23fc2302819', 'Launch Niche 20-Year Bonds'),
]
DAILY = {9: '8pxb5q', 10: '1hvxfbf', 11: '1fkse41', 14: 'x2th1k', 15: '1c89220',
         16: 'fee8ei', 17: '1s7lqkk', 18: '1neu7e5', 21: '1fjezq7'}


def acquire():
    verify()
    receipts = pd.read_csv(CODE / 't09_sources.csv')
    for r in receipts.itertuples():
        fetch((r.file, r.url, r.sha256))
    assert CUT.tz_convert('America/New_York').tz_localize(None).normalize() == END
    assert 'EUR.EURIBOR.6M' in (CACHE / 't09_curves.py').read_text()
    assert 'issuance-calendar' in (CACHE / 't09_auctions.py').read_text()


def evidence():
    """Store dated article IDs and scope, not the third-party text."""
    df = headlines(r'(?i)Finanzagentur|German|\bBunds?\b', '2016-01-01', '2025-12-31')
    rows = []
    for date, desc, key, text in [(k, *v) for k, v in ANNOUNCEMENTS.items()] + DETAILS:
        match = df.loc[df.article_id.str.startswith(key)]
        assert len(match) == 1
        a = match.iloc[0]
        assert str(a.publication_day)[:10] == date and text in a.headline
        rows.append(dict(day=date, provider=a.provider, article_id=a.article_id,
                         role=desc, source='wires.zip', published_utc=None))
    live_prices = {}
    for day, key in DAILY.items():
        file = f't09_2026-12-{day:02d}.json'
        data = json.loads((CACHE / file).read_text())
        obj = {j['id']: j for j in data['items']}
        date = data['day']
        assert date == f'2026-12-{day:02d}'

        def check(item, provider, role):
            j = obj[item]
            t = pd.Timestamp(j['time']).tz_convert('UTC')
            assert str(t.date()) == date and t <= CUT
            assert j['source'] == ('新浪财经' if provider == 'Sina Finance' else '华尔街见闻')
            rows.append(dict(day=date, provider=provider, article_id=item, role=role,
                             source=file, published_utc=t.isoformat()))
            return j['title'] + ' ' + j['content']

        q = check(key, 'Wallstreetcn', 'Late European yields')
        match = re.search(r'欧市尾盘，德国10年期国债收益率.+?报([0-9.]+)%.*?'
                          r'(?:两|2)年期德债收益率.+?报([0-9.]+)%', q, re.S)
        assert match
        live_prices[pd.Timestamp(date)] = tuple(map(float, match.groups()))
        if pd.Timestamp(date) == LIVE:
            a = check('1pouo0b', 'Sina Finance', 'Agency 2027 outlook')
            b = check('er39v8', 'Sina Finance', 'Record on 2027 plan')
            c = check('1rscb6k', 'Wallstreetcn', 'ECB hike and consensus')
            assert 'German Federal Finance Agency' in a and '2027' in a and '5960亿欧元' in a
            assert '历史新高' in b and '5，960亿欧元' in b
            assert '加息25个基点' in c and '预期 2.75%' in c
    pd.DataFrame(rows).sort_values(['day', 'role']).to_csv(CODE / 't09_calendar.csv', index=False)
    cal = json.loads((CACHE / 't09_2026-12-17_auctions.json').read_text())
    assert cal['built'] == str(LIVE.date())
    deals = {d['date']: d for d in cal['markets']['DE']['deals']}
    bond = deals['2027-01-06']
    assert bond['id'] == 'DE000BU2Z080' and not bond['reopening']
    assert bond['size'] == '5.5 €bn' and bond['maturity'] == '2037-02-15'
    assert deals['2027-01-05']['name'] == 'Schatz' and deals['2027-01-05']['size'] == '6.0 €bn'
    ecb = pd.read_csv(BytesIO(read_git(PINS['c12'], 'research/c12/events.csv')), low_memory=False)
    dec = ecb.loc[(ecb.kind == 'decision') & (ecb.bank == 'ECB')].set_index('date')
    assert dec.loc['2022-12-15', 'delivered_bp'] == 50 and dec.loc['2025-12-18', 'delivered_bp'] == 0
    return pd.DataFrame.from_dict(live_prices, orient='index', columns=['DE_10Y', 'DE_2Y'])


def instruments(recent):
    # Remove weekend / holiday marks using only the dates on the Bundesbank
    # observation grid. A missing benchmark or swap fails, never forward-fills.
    data = pd.read_csv(CACHE / 't09_DE_10Y_PAR_DAILY.csv', parse_dates=['Date'])
    assert data.Source.eq('BBSIS.R10XX.ZAR').all()
    grid = pd.DatetimeIndex(data.Date[data.Date.between('2016-01-01', END)])
    assert grid.max() == END and grid.dayofweek.max() < 5 and grid.is_unique
    values = pd.DataFrame(index=grid)
    for name in ['DE_10Y', 'DE_2Y', 'EUR_10Y']:
        q = pd.read_csv(CACHE / f'search_{name}.csv')
        q.index = pd.to_datetime(q.Date, format='%m/%d/%Y')
        values[name] = q.Price
    old = grid[grid < '2018-02-01']
    for y, series in [(2, 'Germany_2yr'), (10, 'Germany_10Yr')]:
        q = pyreadr.read_r(str(CACHE / f'search_jessicavdberg_bonds_{y}y.rds'))[None]
        q = q.loc[q.Name == series].copy()
        q.index = pd.to_datetime(q.date)
        values.loc[old, f'DE_{y}Y'] = q[f'Bond_{y}Yr'].reindex(old)
    q = pd.read_excel(CACHE / 't09_EUSA10.xlsx', header=1).set_index('Date')
    values.loc[old, 'EUR_10Y'] = 100 * q.Taux.reindex(old)
    swap = pd.read_csv(CACHE / 't09_swaps.csv', parse_dates=['date']).set_index('date')['EUR 6M 10Y']
    last = grid[grid >= '2026-11-06']
    overlap = ((swap.reindex(last) - values.loc[last, 'EUR_10Y']) * 100).dropna()
    values.loc[last, 'EUR_10Y'] = swap.reindex(last)
    assert recent.index.equals(grid[grid >= '2026-12-09'])
    values.loc[recent.index, recent.columns] = recent
    assert np.isfinite(values).all().all()
    spread = (100 * (values.EUR_10Y - values.DE_10Y)).round(8)
    return {BUND: values.DE_10Y, SPREAD: spread, FX: price(FX)}, values, overlap


def change(asset, x, base):
    return (100 * (x / base - 1) if asset == FX else (x - base) * (100 if asset == BUND else 1))


def panel(instruments, values):
    frames, profiles = {}, {}
    for asset, x in instruments.items():
        kind = {BUND: 'yield', SPREAD: 'spread', FX: 'price'}[asset]
        z = states(asset, px=x, kind=kind, y2=values.DE_2Y, local=asset != FX)
        units = '%' if asset == FX else 'bp'
        rows = []
        announcements = [(pd.Timestamp(t), v[0]) for t, v in ANNOUNCEMENTS.items()]
        for d, label in announcements + [(LIVE, 'Record')]:
            loc = x.index.get_loc(d)
            r = z.iloc[loc-1].copy()
            assert r.pre < d and r.ydate == r.pre
            horizon = 2 if d == LIVE else 20
            path = x.iloc[loc-1:loc+horizon+1]
            assert len(path) == horizon + 2 and (d != LIVE or path.index[-1] == END)
            r['event'], r['context'], r['start'] = d, label, r.pre
            for i in (0, 2, 5, 20):
                if i > horizon:
                    continue
                r[f'exit_{i}'] = x.index[loc+i]
                r[f'level_{i}'] = x.iloc[loc+i]
                r[f'D+{i} {units}'] = change(asset, x.iloc[loc+i], r.level)
                if i >= 5:
                    r[f'from_D0_to_{i}'] = change(asset, x.iloc[loc+i], x.iloc[loc])
                    r[f'from_D2_to_{i}'] = change(asset, x.iloc[loc+i], x.iloc[loc+2])
            rows.append(r)
            if asset == SPREAD:
                profiles[d] = change(asset, path.to_numpy(), r.level)
        frame = pd.DataFrame(rows).set_index('event', drop=False)
        frames[asset] = frame
        hist = frame.loc[frame.event < LIVE]
        target = z.loc[frame.at[LIVE, 'pre']].copy()
        target['event'] = LIVE
        spec = ['D+5 ' + units, 'D+20 ' + units]
        name = {BUND: 'Bund 10y yield', SPREAD: '10y EUR swap minus Bund', FX: 'EURUSD'}[asset]
        clock = 'German trading days' if asset != FX else 'EURUSD sessions'
        for strict in (True, False):
            keep = hist.context.eq('Record') if strict else hist.event.notna()
            group = 'Reported records' if strict else 'Broader supply news including records'
            window = (f'{name} in {units}. Last close before the report to the fifth and twentieth '
                      f'{clock} after D0. German 2y control. Reference precedes 17 Dec 2026. '
                      'Only December 2016–25 news. See [scope and dates](t09_evidence.md).')
            nearest = record(ID, asset, hist[keep], target, spec, window, label=f'{name} · {group}')
            assert len(nearest) == (2 if strict else 7)
    return frames, profiles


def figure(profiles, records):
    fig, ax = chart('The 10y spread narrowed after day five in both earlier cases',
                    '10y EUR swap rate minus Bund yield, bp change from D−1  ·  D0 is the announcement date',
                    height=4.4)
    ax.axhline(0, lw=1, color='#92a3b0')
    ax.axvspan(5, 20, color='#edf4f5', alpha=.58, zorder=0)
    peers = np.median([v for d, v in profiles.items() if d not in records], axis=0)
    for date, label, color in [(None, 'Other news median (5)', GREY),
                               (records[0], '14 Dec 2022', BRICK), (records[1], '18 Dec 2025', TEAL),
                               (LIVE, '17 Dec 2026', NAVY)]:
        y = peers if date is None else profiles[date]
        x = np.arange(len(y)) - 1
        ax.plot(x, y, lw=1.7 if date is None else 2.2,
                ls='--' if date is None else '-', color=color)
        ax.scatter(x[-1], y[-1], color=color, s=27, zorder=5)
        offset = 13 if date == LIVE else -7 if date is None else 5 if date == records[1] else 0
        ax.annotate(f'{label}   {fmt(y[-1], 1)}', (x[-1], y[-1]), xytext=(8, offset),
                    textcoords='offset points', color=color, va='center',
                    weight='normal' if date is None else 'bold', fontsize=9)
    ax.set_xticks([-1, 0, 2, 5, 10, 15, 20], ['−1', 'D0', '+2', '+5', '+10', '+15', '+20'])
    ax.set_xlim(-1.3, 28.9)
    ax.set_ylim(-17.4, 5.3)
    ax.set_yticks([-15, -10, -5, 0, 5])
    ax.set_ylabel('Change (bp)')
    ax.set_xlabel('German trading sessions after the report')
    finish(fig, ID, 'The live path ends on 21 Dec (+2). Other news covers five December supply headlines. Negative means Bunds cheapened versus swaps.')


def pair(row, cols, digits=2):
    return ' / '.join(fmt(row[c], digits) for c in cols)


def swap_comparison(spread, cash):
    """Substitute only the swap quote on the two reported record dates."""
    other = pd.read_excel(CACHE / 't09_EUSA10.xlsx', header=1).set_index('Date').Taux * 100
    alt = (other - cash) * 100
    pairs = []
    for _, r in spread[spread.context.eq('Record') & (spread.event < LIVE)].iterrows():
        changes = [alt.loc[r[f'exit_{t}']] - alt.loc[r.pre] for t in (5, 20)]
        assert np.isfinite(changes).all()
        pairs.append(' / '.join(fmt(v) for v in changes))
    return pairs


def note(frames, values, overlap):
    b, s, f = [frames[k] for k in (BUND, SPREAD, FX)]
    rows = []
    for d, r in b.iterrows():
        dates = [0, 2] if d == LIVE else [5, 20]
        exits = [f'exit_{n}' for n in dates]
        bp = [f'D+{n} bp' for n in dates]
        pc = [f'D+{n} %' for n in dates]
        rows.append([str(d.date()), r.context, str(r.pre.date()),
                     ' / '.join(str(r[k].date()) for k in exits),
                     pair(r, bp), pair(s.loc[d], bp),
                     ' / '.join(str(f.at[d, k].date()) for k in exits), pair(f.loc[d], pc)])
    paths = table(['Report', 'Headline', 'Start', 'Rates exits', 'Bund bp', 'Spread bp',
                   'FX exits', 'EURUSD %'], rows)
    rows = []
    for d, r in s.iloc[:-1].iterrows():
        rec = r.context == 'Record'
        rows.append([str(d.date()), 'Yes' if rec else '—', str(r.exit_2.date()),
                     pair(r, ['from_D0_to_5', 'from_D0_to_20']),
                     pair(b.loc[d], ['from_D2_to_5', 'from_D2_to_20']),
                     pair(r, ['from_D2_to_5', 'from_D2_to_20']),
                     fmt(r['D+20 bp'] - r['D+5 bp'])])
    timing = table(['Report', 'Record label', '+2 close', 'Spread from D0', 'Bund from +2',
                    'Spread from +2', 'Spread +5 to +20'], rows)
    rows = []
    for d, r in values.loc['2026-12-16':].iterrows():
        rows.append([str(d.date()), f'{r.DE_2Y:.3f}', f'{r.DE_10Y:.3f}', f'{r.EUR_10Y:.4f}',
                     fmt((r.EUR_10Y-r.DE_10Y)*100), f'{price("EURUSD").loc[d]:.5f}'])
    current = table(['Close', 'Schatz %', 'Bund %', 'Swap %', 'Spread bp', 'EURUSD'], rows)
    alt22, alt25 = swap_comparison(s, values.DE_10Y)
    positions = pd.read_csv(OUTPUT / 'positions.csv', parse_dates=['report', 'released'])
    current_tff = positions[(positions.asset == FX) & (positions.released <= END)].sort_values('released').iloc[-1]
    assert current_tff.report == pd.Timestamp('2026-12-16')
    assert current_tff.released == pd.Timestamp('2026-12-18') and current_tff.net < 0
    sensitive = s.loc[s.context.isin(['Record', 'Up to €471bn']) & (s.event < LIVE), 'D+20 bp']
    assert len(sensitive) == 3

    text = f"""# 09 · German issuance plans and the 10y spread

[Scan](../stands_out.md) · [Source receipts](t09_sources.csv) · [News IDs](t09_calendar.csv) · [Events](t09_events.csv) · [Conditioning](t09_states.md)

## What qualifies

The narrow screen counts December reports explicitly describing the next year's federal issuance as a record. The wider comparison contains all seven dated December forward supply headlines identified in the 2016–25 Reuters and Bloomberg metadata, including those two records. The public archive has gaps. The reports can compare next year’s plan with actual sales this year. We cannot verify a running high across like-for-like original gross programmes or measure surprises against a dealer poll.

- **14 Dec 2022 and 18 Dec 2025** were explicitly described as records. Reuters and Bloomberg coincide in 2022. The 2025 Bloomberg report coincides with a separate 20y launch report. Extra issuance in bills or another tenor need not hit the 10y point.
- **17 Dec 2020** is a possible third case. Reuters reported up to €471bn for 2021, then described record issuance on 21 Sep 2021. The later update cannot establish how the original plan compared at announcement. See the 2020 row separately. Adding the 2020 candidate leaves 2/3 spreads narrower at +20 from D−1, median {fmt(sensitive.median())}bp. The 2019 item only establishes the green bond plan. Years without identified reports stay missing.
- **17 Dec 2026** is the live record. Sina Finance reported the Finanzagentur announcement at 09:38 UTC and the record description at 16:03 UTC. Its €596bn is the 2027 programme, distinct from duration supply. The 17 Dec calendar shows a €6bn Schatz reopening on 5 Jan and a new €5.5bn Bund on 6 Jan 2027, ISIN DE000BU2Z080 due 15 Feb 2037.
- **ECB overlap** matters on all three record dates. The 15 Dec 2022 hike of 50bp was the next session. The 18 Dec 2025 hold and the 17 Dec 2026 consensus 25bp hike were same-day. Historical decisions use C12 events at {PINS['c12'][:12]}, IDs mp_ECB_2022-12-15 and mp_ECB_2025-12-18. The live decision and forecast are in Wallstreetcn item 1rscb6k.

## Session dates and reactions

Each row is one observation. D0 is the report day. From the last prior close to the fifth and twentieth local sessions **after** D0. The final row only gives **D0 and +2** through 21 Dec 2026. Positive spread change means Bunds richened. Rates use yield changes, FX uses simple returns.

{paths}

## How timing changes the result

All rates in bp. Paired columns measure changes from the named starting close to +5 and +20 after D0, with the same exits as above. The final column isolates the change between those two exits. No live return enters these comparisons.

{timing}

## The live marks

{current}

At the 16 Dec close the latest published EUR leveraged-funds net ranked at {f.at[LIVE, 'pctile']:.1f}% of the trailing three-year distribution, versus {f.at[pd.Timestamp('2022-12-14'), 'pctile']:.1f}% and {f.at[pd.Timestamp('2025-12-18'), 'pctile']:.1f}% before the earlier records. By 21 Dec the 16 Dec report, released 18 Dec, showed a net short of {abs(current_tff.net):,.0f} EUR contracts, rank {current_tff.pctile:.2f}% over three years. That leaves more scope for a squeeze than in either precedent. No comparable TFF series covers these Bund or EUR swap exposures. The German 2y yield is the rates control for all three assets.

Fresh duration can make cash cheapen ahead of a sale if dealers hedge inventory. The 10y spread went the other way through 21 Dec. The dates alone cannot distinguish dealer flows from policy repricing or a normal year-end move.

## Measurement

- Session dates for both rates legs follow observed Bundesbank BBSIS.R10XX.ZAR dates. Weekend and holiday quotes are discarded. Every included date has both closes. Spread is the 10y EUR swap rate minus the 10y Bund benchmark yield, without repo, exact bond matching or package execution costs.
- The 2017 context uses Germany_10Yr and Germany_2yr plus EUSA10 from Jan 2016 through Jan 2018. From 1 Feb 2018, use Investing daily Price. All completed event windows use one source per leg. EURUSD and position inputs use [shared sources](market_sources.csv). Bloomberg and Reuters dates use the shared wires.zip metadata, one observation per announcement day, without intraday timing.
- Replacing only the swap leg with EUSA10 gives {alt22}bp for 2022 and {alt25}bp for 2025 from D−1 to +5 / +20, on the exact dates above. Both +20 moves retain their sign. EUSA10 comes from a separate public workbook with an unspecified closing clock.
- From 6 Nov 2026 the swap is the 6m Euribor par rate derived from Eurex closing curves. From 9 Dec the yields are late European marks in Wallstreetcn. The swap and cash clocks differ. Over {len(overlap)} common dates from {overlap.index.min().date()} to {overlap.index.max().date()}, Eurex-derived 10y minus Investing was a median {fmt(overlap.median(), 3)}bp, ranging from {fmt(overlap.min())} to {fmt(overlap.max())}bp. This matters for long-window state comparisons, particularly moving averages. The live D−1 through +2 comparison uses unchanged sources.
"""
    (CODE / 't09_evidence.md').write_text(text)


def main():
    acquire()
    instruments_by_name, values, overlap = instruments(evidence())
    frames, profiles = panel(instruments_by_name, values)
    b, s, f = [frames[k] for k in (BUND, SPREAD, FX)]
    records = s.index[s.context.eq('Record')]
    first, second, live = records
    assert live == LIVE and s.at[first, 'w'] < 0 < s.at[second, 'w'] and s.at[live, 'w'] < 0
    compare = s[~s.context.eq('Record')]
    assert compare['from_D2_to_20'].lt(0).sum() == len(compare) == 5
    assert (s.loc[[first, second], 'from_D2_to_5'] > 0).all()
    assert (b.loc[[first, second], 'from_D2_to_20'] < 0).all()
    assert (s.loc[[first, second], 'from_D2_to_20'] < 0).all()
    note(frames, values, overlap)
    figure(profiles, records)
    rows = []
    for d in records:
        keys = [2] if d == LIVE else [5, 20]
        bp = [f'D+{i} bp' for i in keys]
        pc = [f'D+{i} %' for i in keys]
        rows.append([d.strftime('%d %b %Y') + (' · +2 only' if d == LIVE else ''),
                     fmt(s.at[d, 'w']), pair(b.loc[d], bp, 1), pair(s.loc[d], bp), pair(f.loc[d], pc)])
    tab = table(['D0 · n=1 each', 'Pre spread 5d bp', 'Bund yield bp', 'Swap − Bund bp', 'EURUSD %'], rows)
    end = s.at[live, 'level_2']
    pre = s.at[live, 'level']
    rise = 100 * (values.at[END, 'DE_2Y'] - values.at[s.at[live, 'pre'], 'DE_2Y'])
    bund_moves = [abs(b.at[d, 'from_D2_to_20']) for d in (first, second)]
    compression = [abs(s.at[d, 'from_D2_to_20']) for d in (first, second)]
    body = f"""**Wait for Bunds to cheapen versus swaps.** Germany’s €596bn 2027 plan coincided with the expected ECB hike. From 16 to 21 Dec, Schatz yields rose {rise:.1f}bp and the 10y swap minus Bund spread widened to {fmt(end, 1)}bp.

News reports identify two prior records. Pre is the five-session spread change to D−1. Outcomes run from that close to **+5 / +20** local sessions after D0, except 2026 through 21 Dec (+2).

{tab}

From **+2 to +20**, Bund yields fell {bund_moves[0]:.1f} and {bund_moves[1]:.1f}bp. The spreads narrowed {compression[0]:.1f} and {compression[1]:.1f}bp, after widening from +2 to +5. All [five other December supply dates](code/t09_evidence.md) also saw +2 to +20 narrowing. Into the €5.5bn 10y sale on 6 Jan, consider short Bunds versus receiving swaps, DV01 matched, only below the 16 Dec spread of {fmt(pre, 1)}bp. A return to {fmt(end, 1)} bp risks {end-pre:.1f} bp from that trigger.

**Mechanism.** New issuance adds duration for dealers to absorb. Any separate year-turn effect is unclear."""
    publish(ID, 'German issuance records', body,
            'From the second to the twentieth session after both prior record announcements, 10y Bund yields fell and swap spreads narrowed.',
            2, 'The announcement windows overlap ECB meetings. Five other December funding headlines also saw spread compression over +2 to +20.',
            [BUND, SPREAD, FX],
            ['Finanzagentur original annual outlooks and revisions at deutsche-finanzagentur.de, dealer forecasts and synchronised 10y cash and swap marks. The public headlines cannot establish a full like-for-like gross issuance history. Auxiliary GitHub search reached its rate limit.'])


if __name__ == '__main__':
    main()
