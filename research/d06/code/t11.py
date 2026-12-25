"""India MIBOR OIS + RBI system liquidity. Run after sources.py and markets.py.

Read text and numeric files only. Source code receipts identify conventions, and
nothing from the third-party repositories is executed.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd
import requests

from common import (BRICK, CODE, END, GREY, NAVY, TEAL, WORK, chart, finish, fmt,
                    price, publish, record, states, table)
from sources import verify

CACHE = WORK / 't11' / 'cache'
ASSETS = ('USDINR', 'IN10Y', 'NIFTY')
HORIZONS = (20, 60)
CR_PER_TN = 100_000
JOINT = 'Both conditions'
SIZES = (0, 1, 2, 3)


def acquire():
    verify()
    receipts = pd.read_csv(CODE / 't11_sources.csv', parse_dates=['as_of', 'published'])
    assert receipts.file.is_unique
    for col in ('as_of', 'published'):
        assert receipts[col].dropna().le(END).all()
    CACHE.mkdir(parents=True, exist_ok=True)

    def get(r):
        assert re.fullmatch(r'https://raw\.githubusercontent\.com/[\w.-]+/[\w.-]+/[0-9a-f]{40}/.+', r.url)
        assert Path(r.file).name == r.file
        target = CACHE / r.file
        if not target.exists():
            response = requests.get(r.url, allow_redirects=False, timeout=90)
            assert response.status_code == 200, (r.file, response.status_code)
            assert sha256(response.content).hexdigest() == r.sha256, r.file
            target.write_bytes(response.content)
        assert sha256(target.read_bytes()).hexdigest() == r.sha256, r.file

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(get, receipts.itertuples()))
    return receipts


def read_ois():
    data = (CACHE / 'ois.js').read_text().split('=', 1)[1].strip().rstrip(';')
    doc = json.loads(data)
    assert doc['generated'] == '2026-12-18 21:59 IST'
    records = {}
    for day, report in doc['reports'].items():
        curve = report['ois_curve']
        if {r.get('bucket') for r in curve} != {'1Y', '5Y', '6M'}:
            continue
        assert report['_provenance']['ois_curve'] == 'FBIL MIBOR-OIS benchmark'
        assert len(curve) == 3 and all(r['security_name'].startswith('MIBOR-OIS') for r in curve)
        records[pd.Timestamp(day)] = {
            (t, r['bucket']): r['rate_' + t] for r in curve for t in ('today', 'prev')}
    quotes = pd.DataFrame.from_dict(records, orient='index').sort_index()
    assert len(quotes) == 73 and not quotes.isna().any().any()
    # The report generator reuses the last complete curve and its own prior
    # whenever a fresh one is absent. All six fields repeat on these dates.
    assert 'Check latest OIS date' in (CACHE / 'ois_method.txt').read_text()
    copied = quotes.diff().eq(0).all(axis=1)
    assert quotes.index[copied].equals(pd.bdate_range('2026-12-11', END))
    fresh = quotes.loc[~copied, 'today']
    check = pd.DataFrame(json.loads((CACHE / 'ois_check.json').read_bytes()))
    check['date'] = pd.to_datetime(check.processRunDate)
    check = check.pivot(index='date', columns='tenorName', values='rate')[fresh.columns]
    assert len(check) == 10
    np.testing.assert_allclose(check, fresh.loc[check.index], atol=1e-9, rtol=0)
    return (100 * (fresh['1Y'] - fresh['5Y'])).round(6).rename('spread_bp')


def read_seed(name):
    path = CACHE / name
    manifest = json.loads((CACHE / 'manifest.json').read_bytes())
    row, = [r for r in manifest['series'] if r['file'].endswith('/' + name)
            and r['file'].startswith(('fbil/gsec/par/', 'rbi/mmo/'))]
    x = pd.read_csv(path, parse_dates=['date'], index_col='date').value
    assert row['sha256'] == sha256(path.read_bytes()).hexdigest()
    assert len(x) == row['rows'] and x.index[-1] == pd.Timestamp(row['end'])
    assert x.index.is_unique and x.index.is_monotonic_increasing
    return x


def read_par(receipts):
    # Discard isolated dates around MPCs in 2022 before daily coverage.
    assert 'semi-annual column' in (CACHE / 'par_method.txt').read_text()
    old = pd.DataFrame({n: read_seed(n + '.csv') for n in ('2Y', '10Y')}).loc['2023-02-07':]
    rows = {}
    for r in receipts.loc[receipts.role.eq('FBIL par snapshot')].itertuples():
        data = json.loads((CACHE / r.file).read_bytes())
        country, = [item for item in data['countries'] if item['code'] == 'IN']
        assert country['source'] == 'Financial Benchmarks India G-Sec par yield curve'
        assert country['method'] == 'Par yield, semi-annual YTM, percent per annum'
        assert pd.Timestamp(country['asOf']) == r.as_of
        if r.as_of == END:
            assert data['fetchedAt'] == '2026-12-19T00:58:37Z'
        rows[r.as_of] = {n: country['yields'][n] for n in old.columns}
    new = pd.DataFrame.from_dict(rows, orient='index').sort_index()
    assert new.index[0] == old.index[-1] and new.index[-1] == END
    np.testing.assert_allclose(old.iloc[-1], new.iloc[0])
    return pd.concat([old, new.iloc[1:]], verify_integrity=True)


def mmo_amount(doc):
    """RBI Money Market Operations row F, outstanding *including* today, ₹ crore."""
    assert 'ocr_pages: 0' in doc
    line, = [s for s in doc.splitlines() if 'including today' in s.lower()]
    assert 'Net liquidity injected' in line
    # Several rows may share a table cell. The amount immediately before
    # the final (rate) cell belongs to F. One release wraps across lines.
    if '|' in line:
        amount = line.split('|')[-3]
    else:
        assert line.startswith('## F.')
        amount = doc.split(line)[1].strip().split()[0]
    values = re.findall(r'[-−–]?[0-9][0-9,]*\.[0-9]+', amount)
    return float(values[-1].replace(',', '').replace('−', '-').replace('–', '-'))


def read_stock(receipts):
    old = read_seed('net_liquidity.csv')
    rows = {}
    releases = receipts.loc[receipts.role.eq('RBI MMO release')]
    for r in releases.itertuples():
        doc = (CACHE / r.file).read_text()
        assert r.as_of.strftime('%B %d, %Y') in doc[:180]
        assert r.as_of < r.published <= END
        rows[r.as_of] = mmo_amount(doc)
    # The final day is from a dated secondary release summary.
    last, = receipts.loc[receipts.role.eq('RBI MMO summary')].itertuples()
    summary = (CACHE / last.file).read_text()
    assert "published_date: '2026-12-18T09:00:00+05:30'" in summary
    assert "date: '2026-12-17'" in summary and 'prid=64215' in summary
    amount, = re.findall(r'Net liquidity injected \(outstanding including today.s operations\)'
                         r' stood at ₹ ([\d,.]+) crore', summary)
    rows[last.as_of] = float(amount.replace(',', ''))
    new = pd.Series(rows).sort_index()
    overlap = new.index.intersection(old.index)
    assert len(overlap) == 15
    np.testing.assert_allclose(old.loc[overlap], new.loc[overlap], atol=.001, rtol=0)
    tail = new.loc[new.index > old.index[-1]]
    assert tail.index.equals(pd.date_range('2026-10-26', '2026-12-17'))
    return (pd.concat([old, tail], verify_integrity=True) / CR_PER_TN).rename('deficit_tn')


def reaction(asset, start, end):
    if asset == 'IN10Y':
        return (100 * (end - start)).round(8)
    return 100 * (end / start - 1)


def observations(asset, x, history, dates, stock, spread, publication, delayed=False):
    """Condition at t−1, measure from t, and keep unobserved outcomes empty."""
    previous = x.index.searchsorted(dates) - 1
    assert (previous >= 0).all()
    rows = history.iloc[previous].copy()
    rows.index = dates
    rows['event'] = dates
    rows['deficit_tn'] = stock.loc[dates]
    rows['spread_bp'] = spread.reindex(dates)
    rows['mmo_publication'] = publication.reindex(dates)
    if delayed:
        # A separate timing check. Keep t−1 conditioning at the original
        # observation. The first par mark strictly AFTER the release is the base.
        assert rows.mmo_publication.notna().all()
        base = x.index[x.index.searchsorted(rows.mmo_publication, side='right')]
    else:
        base = dates
    as_dates = x.index.to_series()
    rows['entry'] = as_dates.reindex(base).values
    rows['context'] = rows.deficit_tn.map(lambda n: f'₹{n:.2f}tn')
    for h in HORIZONS:
        rows[f'end{h}'] = as_dates.shift(-h).reindex(base).values
        gain = reaction(asset, x, x.shift(-h))
        rows[f'plus{h}'] = gain.reindex(base).values
        assert rows[f'plus{h}'].isna().equals(rows[f'end{h}'].isna())
    if (rows.spread_bp > 0).all() and not delayed:
        rows['marks_to_cut'] = len(x) - x.index.searchsorted(base, side='right')
        rows['to_cut'] = reaction(asset, x.reindex(base), x.iloc[-1]).values
    assert (rows.pre < rows.event).all()
    return rows


def gather(receipts, stock, spread, par):
    prices = {'USDINR': price('USDINR'), 'IN10Y': par['10Y'], 'NIFTY': price('NIFTY')}
    history = {a: states(a, px=x, y2=par['2Y'], kind='yield' if a == 'IN10Y' else 'price',
                         local=True if a in ('NIFTY', 'IN10Y') else None)
               for a, x in prices.items()}
    assert all(st.index[-1] == END for st in history.values())
    published = receipts[receipts.role.isin(['RBI MMO release', 'RBI MMO summary'])]
    publication = published.set_index('as_of').published
    pair = pd.concat([spread, stock], axis=1).dropna()
    joint = pair.spread_bp.gt(0) & pair.deficit_tn.gt(0)
    first = joint & ~joint.shift(1, fill_value=False)
    pair['run'] = first.cumsum().where(joint)
    starts = {JOINT: pair.index[first]}
    # Requiring an H.10 quote here would change the local event calendar.
    common_dates = par.index.intersection(stock.index).intersection(prices['NIFTY'].index)
    for size in SIZES:
        hit = stock.loc[common_dates].gt(size)
        starts[size] = common_dates[hit & hit.shift().rolling(5).sum().eq(0)]

    assert len(pair) == 67 and joint.sum() == 6 and len(starts[JOINT]) == 2
    assert pair.loc[joint, 'deficit_tn'].max() < 1
    assert len(common_dates) == 929
    assert len(starts[2]) == 9 and starts[2].isin(publication.index).all()
    samples = {}
    for cut, dates in starts.items():
        samples[cut] = {}
        for asset in ASSETS:
            rows = observations(asset, prices[asset], history[asset], dates, stock, spread, publication)
            samples[cut][asset] = rows
            assert rows['plus20'].count() == rows['plus60'].count()
            if cut == JOINT:
                assert rows.plus20.isna().all() and rows.marks_to_cut.max() < 20
                rule = ('First observed day with 1y MIBOR OIS above 5y and positive RBI net injection '
                        'after a non-qualifying observation, 24 Aug–10 Dec 2026. Both starts are immature.')
            else:
                rule = (f'Liquidity only. First stock above ₹{cut}tn after five common par/Nifty marks '
                        f'at or below ₹{cut}tn, 7 Feb 2023–17 Dec 2026. No OIS filter.')
            label = JOINT if cut == JOINT else f'Liquidity only above ₹{cut}tn'
            window = (rule + ' From the stock date to +20 / +60 observed '
                      + {'USDINR': 'USDINR fixes in % (positive = INR weaker). H.10 noon NY through 11 Dec 2026.',
                         'IN10Y': 'FBIL 10y par marks in bp.',
                         'NIFTY': 'Nifty 50 cash closes in %.'}[asset]
                      + ' Pre-state uses the last prior mark and Indian 2y par. Stock is reported with a lag.')
            record('11', asset, rows, history[asset].iloc[-1], ['plus20', 'plus60'], window,
                   label=f'{label} · {asset}')

    delayed = observations('IN10Y', prices['IN10Y'], history['IN10Y'], starts[2],
                           stock, spread, publication, delayed=True)
    window = ('Liquidity only. First stock above ₹2tn after five common par/Nifty marks at or below ₹2tn, '
              '7 Feb 2023–17 Dec 2026. First FBIL 10y par mark strictly after the report publication date '
              'to +20 / +60 subsequent marks in bp. State remains fixed at the last mark before the stock date.')
    record('11', 'IN10Y', delayed, history['IN10Y'].iloc[-1], ['plus20', 'plus60'], window,
           label='Liquidity only above ₹2tn · IN10Y after release')
    return pair, samples, delayed, publication


def no_overlap(rows):
    selected = []
    until = pd.Timestamp.min
    for date, row in rows.dropna(subset=['plus60']).iterrows():
        if date > until:
            selected.append(date)
            until = row.end60
    return rows.loc[selected]


def day(date):
    return '—' if pd.isna(date) else date.strftime('%Y-%m-%d')


def paired(row, digits=2):
    return ' / '.join(fmt(row[f'plus{h}'], digits) for h in HORIZONS)


def compact_table(samples):
    rows = []
    for cut, asset_rows in samples.items():
        label = JOINT if cut == JOINT else (f'Deficit > ₹{cut}tn alone' if cut else 'Any deficit alone')
        row = [label, len(asset_rows['IN10Y'])]
        for asset in ASSETS:
            data = asset_rows[asset][['plus20', 'plus60']]
            n = data.plus60.count()
            row.append(f'{paired(data.median(), 1 if asset == "IN10Y" else 2)} ({n})')
        rows.append(row)
    return table(['Filter', 'Starts', 'USDINR %', 'India 10y bp', 'Nifty %'], rows)


def draw(pair, stock, rows):
    fig, ax = chart('Six dates paired inverted swaps with an Indian cash deficit',
                    'Two runs in 2026. Neither reached +20 sessions by 18 Dec. The right panel drops the OIS condition.',
                    height=4.7)
    ax.set_position([.084, .59, .419, .175])
    cash = fig.add_axes([.084, .217, .419, .214])
    side = fig.add_axes([.658, .217, .312, .547])
    start = pd.Timestamp('2026-11-10')
    dates = pd.to_datetime(['2026-11-12', '2026-11-23', '2026-12-02', '2026-12-10', '2026-12-18'])
    focus = pair.loc[start:]
    subset = focus.dropna(subset=['run'])
    for panel in (ax, cash):
        panel.grid(axis='y')
        panel.set_xticks(dates, [d.strftime('%d %b') for d in dates])
        panel.tick_params(labelsize=8.5)
        panel.set_xlim(start, END + pd.Timedelta(hours=18))
        panel.axhline(0, color=GREY, lw=.7)
    ax.set_title('1y less 5y MIBOR OIS · bp', size=10, pad=8)
    ax.tick_params(labelbottom=False)
    ax.plot(focus.index, focus.spread_bp, color=NAVY, lw=1.6, marker='o', ms=3)
    ax.scatter(subset.index, subset.spread_bp, color=TEAL, edgecolor='white', s=41, lw=.7, zorder=3)
    ax.axvspan(focus.index[-1] + pd.Timedelta(hours=12), END + pd.Timedelta(hours=18),
               color='#eef2f4', zorder=0)
    ax.set_ylim(-13, 18)
    ax.set_yticks([-10, 0, 10])
    ax.text(pd.Timestamp('2026-12-14 12:00'), 8, 'No fresh\nOIS', color=GREY,
            ha='center', va='center', fontsize=8.2)
    cash.set_title('RBI net injection · ₹tn, deficit above zero', size=10, pad=7)
    daily = stock.loc[start:]
    cash.bar(daily.index, daily, width=.8,
             color=[TEAL if d in subset.index else BRICK if v > 0 else '#9aadb8'
                    for d, v in daily.items()])
    cash.set_ylim(-1.9, 3.9)
    cash.set_yticks([-1, 0, 1, 2, 3])
    cash.text(daily.index[-1], daily.iloc[-1] + .15, f'17 Dec  ·  {daily.iloc[-1]:.2f}',
              ha='right', va='bottom', fontsize=8, color=BRICK, weight='bold')
    cash.text(.02, .87, '●  Both conditions', transform=cash.transAxes, color=TEAL, size=8.5)
    side.set_title('10y par change · bp, deficit > ₹2tn only', size=10, pad=8)
    done = rows.dropna(subset=['plus20', 'plus60'])
    order = np.arange(len(done))
    side.grid(axis='x')
    side.axvline(0, color=GREY, lw=.8)
    side.hlines(order, done.plus20, done.plus60, color='#b9cbd2', lw=1.4)
    side.scatter(done.plus20, order, marker='s', color=BRICK, s=26, zorder=3, label='+20 marks')
    side.scatter(done.plus60, order, color=NAVY, s=35, zorder=3, label='+60 marks')
    side.set_yticks(order, [d.strftime('%d %b %y') for d in done.index])
    side.set_ylim(len(done)-.45, -1.58)
    side.tick_params(labelsize=8.5)
    side.set_xlim(-55, 3)
    side.legend(loc='upper left', ncol=2, fontsize=8.5, handlelength=.9, columnspacing=1.2)
    finish(fig, '11', 'FBIL and RBI public copies. OIS stale by 8 days, RBI by 1 day. Right starts at the first stock '
           'above ₹2tn after five clear local closes, then counts 20 and 60 par marks. Some of the eight windows '
           'overlap. RBI figures are published with a lag.')


def prior_table(samples):
    rows = []
    for start in samples['IN10Y'].index:
        for asset, numbers in samples.items():
            r = numbers.loc[start]
            ma = ''.join('A' if r[k] else 'B' for k in ('ma50', 'ma200'))
            dp = 0 if asset == 'IN10Y' else 2
            rows.append([day(start), asset, day(r.pre), f'{fmt(r.w, dp)} / {fmt(r.m, dp)}', ma,
                         f'{fmt(r.y5, 0)} / {fmt(r.y21, 0)}', fmt(r.rv, 2, False),
                         int(r.marks_to_cut), fmt(r.to_cut, dp)])
    return table(['Start', 'Asset', 'Prior', '5 / 21', 'MA', '2y 5 / 21 bp', 'RV×', 'Marks', 'To 18 Dec'], rows)


def audit(pair, samples, delayed, publication, stock, par):
    joint_days = pair.dropna(subset=['run'])
    starts = samples[JOINT]['IN10Y'].index
    short_change = 100 * (par.loc['2026-12-15', '2Y'] - par.loc['2026-12-11', '2Y'])
    runs = [[day(d), int(r.run), fmt(r.spread_bp, 0), f'{r.deficit_tn:.3f}', day(publication.loc[d])]
            for d, r in joint_days.iterrows()]
    completed = samples[2]['IN10Y'].dropna(subset=['plus60'])
    separate = no_overlap(completed)
    matrix = []
    for d, r in samples[2]['IN10Y'].iterrows():
        alt = delayed.loc[d]
        matrix.append([day(d), f'{r.deficit_tn:.3f}', paired(samples[2]['USDINR'].loc[d]),
                       paired(r, 0), paired(samples[2]['NIFTY'].loc[d]), day(r.mmo_publication),
                       day(alt.entry), paired(alt, 0)])
    last = pair.iloc[-1]
    text = f"""# India · rates and liquidity on the same date

[Scan](../stands_out.md) · [Source receipts](t11_sources.csv) · [Prior states](t11_states.md) · [Event and exit dates](t11_events.csv)

## Inversion and positive net injection

Only {len(joint_days)} of {len(pair)} matched dates qualified from {day(pair.index[0])} to {day(pair.index[-1])}. Inversion alone occurred on {int(pair.spread_bp.gt(0).sum())}. Each run starts at the first qualifying observation after a break. The two starts were {day(starts[0])} and {day(starts[1])}. At a ₹1tn minimum deficit or higher the count falls to zero.

{table(['Observation', 'Run', '1y less 5y bp', 'Deficit ₹tn', 'RBI publication'], runs)}

The latest usable inversion was {fmt(last.spread_bp, 0)} bp on {day(pair.index[-1])} (stale by {(END - pair.index[-1]).days} days). That day the RBI absorbed ₹{abs(last.deficit_tn):.3f}tn. A release summary on 18 Dec puts the 17 Dec injection at ₹{stock.iloc[-1]:.3f}tn (stale by 1 day). Combining those dates would overstate the evidence.

### State before each run and elapsed moves

USDINR and Nifty are in %, India 10y par in bp. The 5 and 21 marks end on the last observation before each start. A/B means above / at or below the 50- then 200-mark averages. RV compares 20-mark volatility with its preceding 252 estimates' median. Domestic 2y par uses its last available observation through the prior date. The last column shows only the move from the run's first mark to 18 Dec 2026, over the stated number of later marks. No +20 or +60 observation has matured, so there are zero completed analogues.

{prior_table(samples[JOINT])}

## Separate comparison using only the deficit

From 7 Feb 2023 through 17 Dec 2026 the stock and local par and equity calendars share 929 marks. Take the first observation above each threshold after five shared dates at or below it. The four samples can overlap. The published stock describes the observation date and arrives later. These are retrospective moves from that date, without a requirement on OIS. The event ledger includes the exact start, prior state and two exit dates by asset.

{compact_table(samples)}

Each cell shows the median from the observation mark to the +20 / +60 marks on that instrument's own calendar (n at each horizon). A USDINR rise is INR weakness. The 15 Jan 2024 H.10 observation is missing and is left empty. The remaining missing outcomes have fewer than 20 later observations through 18 Dec 2026.

### Each observation above ₹2tn after five clear local marks

Pairs are +20 / +60 moves from the stock date. The last column starts the 10y clock at the first par mark **strictly after** the dated release and counts forward from there. The reference state remains the close before the stock date. The later start gives a median of {fmt(delayed.plus20.median(), 1)} / {fmt(delayed.plus60.median(), 1)} bp (n={delayed.plus60.count()}).

{table(['Stock date', '₹tn', 'USDINR %', '10y bp', 'Nifty %', 'Released', 'Later start', 'Later 10y bp'], matrix)}

Keeping the earliest completed 10y start and skipping all starts through its +60 mark, then repeating, leaves only {len(separate)} windows. Their starts were {', '.join(map(day, separate.index))}, with +60 moves of {', '.join(fmt(v, 0) for v in separate.plus60)} bp respectively. Large declines late in the cluster should receive less weight than a simple count implies.

## Sources and measurement

- The dated [receipts](t11_sources.csv) pin each public GitHub object and SHA-256. The common market files supply USDINR and Nifty. USDINR uses Fed H.10 at noon New York through 11 Dec 2026, then the last active hourly mark through 17:00 New York on 14–18 Dec. The 18 Dec mark is 17:00. Nifty uses local cash closes. These clocks differ.
- The debt-market dashboard reports FBIL MIBOR OIS. Require identified 6m, 1y and 5y buckets and compare 1y with 5y. Three incomplete or differently specified dates are excluded. All 30 values on 10 overlapping dates match the separate option-pricing archive. The dashboard's fallback reuses the last full curve and its previous quotes. All six fields repeated on 11 and 14–18 Dec, including mismatched previous quotes. These six rows are excluded.
- SovereignDesk supplies the RBI Money Market Operations history and FBIL G-sec semiannual par yields. The 10y is a par yield, distinct from the yield of a specific on-the-run issue. The isolated 2022 par marks are excluded. WhiteChair's FBIL snapshots match both tenors at the 19 Oct 2026 join and extend to 18 Dec. The archive captured the 18 Dec valuation on 19 Dec at 00:58 UTC. The source gives the local valuation date without an intraday quote time. No par observation was available for 1 or 14 Dec. The 2y changed by {fmt(short_change, 0)} bp between the observed marks on 11 and 15 Dec, which affects the short-window state. Earlier missing vol and trend inputs reflect warm-up. No matching CFTC leveraged-funds series was available for these assets.
- Positive RBI net injection measures a funding deficit. Use item F, the stock outstanding **including** that day's operations, divided by 100,000 to convert crore to ₹tn. The RBI transcript archive confirms all eight mature ₹2tn starts and seven overlapping dates in October, then extends through 16 Dec. The 17 Dec observation is from a secondary release summary in exchange-circulars, dated 18 Dec 09:00 IST (RBI 64215). Direct source confirmation remains outstanding.
"""
    (CODE / 't11_audit.md').write_text(text)


def main():
    receipts = acquire()
    stock = read_stock(receipts)
    spread = read_ois()
    par = read_par(receipts)
    pair, samples, delayed, publication = gather(receipts, stock, spread, par)
    audit(pair, samples, delayed, publication, stock, par)
    rates = samples[2]['IN10Y']
    draw(pair, stock, rates)
    eligible = rates.dropna(subset=['plus60'])
    above = eligible.loc[eligible.ma200.eq(1), 'plus60']
    below = eligible.loc[eligible.ma200.eq(0), 'plus60']
    assert par['10Y'].iloc[-1] > par['10Y'].iloc[-200:].mean()
    joint = samples[JOINT]['IN10Y']
    n = int(joint.plus60.count())
    peak = pair.loc[pair.run.notna(), 'deficit_tn'].max()
    body = f"""**No completed joint episode.** Across {len(pair)} matched dates from 24 Aug to 10 Dec 2026, two runs of 1y MIBOR OIS above 5y alongside a deficit began on 23 Nov and 2 Dec. The largest joint deficit was ₹{peak:.3f}tn. The last reliable spread was {fmt(spread.iloc[-1], 0)} bp on 10 Dec (stale by 8 days). The ₹{stock.iloc[-1]:.2f}tn deficit on 17 Dec (stale by 1 day) lacks a fresh swap pair.

Medians from the stock date to **+20 / +60** own-market marks (n at each horizon). Positive USDINR means weaker INR. The separate deficit-only rows take the first net injection above each cutoff after five common par/Nifty marks at or below it, 7 Feb 2023–17 Dec 2026. The RBI reports the stock with a lag.

{compact_table(samples)}

**Deficit alone above ₹2tn.** At +60 the 10y par yield was lower in {int(eligible.plus60.lt(0).sum())}/{len(eligible)} episodes. Removing overlaps leaves {len(no_overlap(eligible))} windows. The prior yield was above the 200-mark mean, as on 18 Dec, just once. Its +60 move was {fmt(above.median(), 0)} bp (n={len(above)}) versus {fmt(below.median(), 0)} bp median at or below (n={len(below)}). H.10 lacks the 15 Jan 2024 FX mark. [Joint dates, interim moves and reporting lag](code/t11_audit.md) · [Sources](code/t11_sources.csv)"""
    publish('11', title='India · inverted swaps and a cash deficit', body=body,
            headline='The two runs of inverted Indian 1y/5y OIS and a deficit began on 23 Nov and 2 Dec 2026. '
                     'Neither has 20 or 60 subsequent marks.',
            n=n, caveat='Only 67 paired dates. OIS stale by 8 days. The deficit-only history lacks a curve condition.',
            assets=list(ASSETS),
            wanted=['India · Direct FBIL or CCIL 1y and 5y MIBOR OIS history, current curve and original RBI MMO '
                    'release for 17 Dec. Direct sources are outside the allowlist. Public copies have gaps.'])


if __name__ == '__main__':
    main()
