"""KOSPI foreign selling. Run from research/d07 after sources.py and markets.py.

An episode first qualifies on sale ten. A separate look on sale eleven samples
the live age. Neither clock uses the eventual run end or a future sale amount.
"""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

from common import (BRICK, GREY, TEAL, chart, finish, fmt, nearest,
                    price, publish, record, states, table)
from markets import h10, yahoo
from sources import CACHE, CODE, END, NY, WORK, verify

ID = '03'
BASE = WORK / 't03'
H = (5, 20, 60)
OUT = [f'+{h}' for h in H]
K, F = 'KOSPI', 'USDKRW'
CLOCK = {K: 'Seoul cash close', F: 'Fed H.10 noon New York'}
NY_HASH = 'a9ca9238d89e34f075f11bd51950a69c51d146f96be7a78bc9aff835b655ae0c'


def save(name, df):
    df.to_csv(CODE / f't03_{name}.csv', index=False, date_format='%Y-%m-%d',
              float_format='%.10g', lineterminator='\n')


def load():
    verify()
    BASE.mkdir(parents=True, exist_ok=True)
    for r in pd.read_csv(CODE / 't03_sources.csv').itertuples():
        url = urlparse(r.url)
        assert url.scheme == 'https' and Path(r.file).name == r.file
        assert url.hostname in ('raw.githubusercontent.com', 'query1.finance.yahoo.com', 'www.federalreserve.gov')
        assert pd.to_datetime(r.as_of_utc, utc=True) <= pd.Timestamp('2026-12-18T22:00Z')
        dest = BASE / r.file
        if not dest.exists():
            res = requests.get(r.url, timeout=90, allow_redirects=False,
                               headers={'User-Agent': 'D07-public-research/1.0'})
            if res.status_code != 200:
                raise RuntimeError(f'{r.file} HTTP {res.status_code}. Restore the dated cache.')
            dest.write_bytes(res.content)
        if url.hostname == 'raw.githubusercontent.com':
            assert sha256(dest.read_bytes()).hexdigest() == r.sha256
    # Source-method files are documentation only. Never execute downloaded text.
    meta = (BASE / 'update.txt').read_text()
    assert all(s in meta for s in ['"foreign": ["9000", "9001"]', 'kr_investors_krx.csv',
                                   '("KRX", "NXT")', '거래대금(백만원)', '1e8, 2'])
    assert all(x in (BASE / 'collect.txt').read_text() for x in ('010195000', '0030000', '802Y001'))
    # Search the complete futures-only contract inventory, including the backfile.
    reports = [CACHE / 'back.zip', *sorted(CACHE.glob('tff*.zip'))]
    assert len(reports) == 18
    for p in reports:
        with ZipFile(p) as z:
            df = pd.read_csv(BytesIO(z.read(z.namelist()[0])), encoding='latin1', usecols=[0])
        check_contracts(' '.join(df.iloc[:, 0].unique()))
    check_contracts((CACHE / 'financial_lf121626.htm').read_text(encoding='latin1'))


def check_contracts(text):
    assert 'JAPANESE YEN' in text and not re.search(r'KOREA|KOSPI|KRW|KRX|\bWON\b', text, re.I)


def ny_closes():
    """Yahoo's response metadata can change. Pin every selected hour by date and close."""
    obj, = json.loads((BASE / 'usdkrwhour.json').read_bytes())['chart']['result']
    assert obj['meta']['symbol'] == 'KRW=X' and obj['meta']['dataGranularity'] == '1h'
    t = pd.to_datetime(obj['timestamp'], unit='s', utc=True).tz_convert(NY)
    bars = pd.DataFrame(obj['indicators']['quote'][0], index=t)
    q = bars[(t.hour == 16) & (t.minute == 0) & (t.weekday < 5)].dropna(subset=['close'])
    assert q.close.between(q.low, q.high).all()
    q.index = q.index.tz_localize(None).normalize()
    series = q.close.loc['2025-01-02':END]
    series = series[~series.index.strftime('%m-%d').isin(['12-25', '01-01'])]
    blob = series.to_csv(header=False, date_format='%Y-%m-%d', float_format='%.10g', lineterminator='\n')
    assert sha256(blob.encode()).hexdigest() == NY_HASH
    assert np.allclose(series.loc['2026-12':], price(F).loc['2026-12':], rtol=1e-9)
    return series


def read(file):
    return pd.read_csv(BASE / file, parse_dates=['date']).set_index('date')


def inputs():
    k, fix, ny = price(K), h10('KO'), ny_closes()
    assert k.index[-1] == ny.index[-1] == END and fix.index[-1] == pd.Timestamp('2026-12-11')
    # Validate the selected text and table against the Fed. Site navigation can change.
    assert 'noon buying rates in New York' in (BASE / 'h10_method.html').read_text()
    report = (BASE / 'h10_14dec.html').read_text()
    assert 'December 14, 2026' in report
    kr = report.split('SOUTH KOREA', 1)[1].split('</tr>')[0]
    rates_week = [float(v) for v in re.findall(r'>(?: +)([0-9]+[.][0-9]+)</td>', kr)]
    assert rates_week == fix.loc['2026-12-07':'2026-12-11'].tolist() and len(rates_week) == 5
    rates, tv = read('rates.csv'), read('trading_value.csv')
    ktb = rates.ktb2.dropna()
    assert ktb.index[0] == pd.Timestamp('2021-03-10') and ktb.index[-1] == END
    flow = {venue: read(file).query("market == 'kospi'").foreign / 1e4 for venue, file in
            [('KRX', 'kr_investors_krx.csv'), ('KRX + NXT', 'kr_investors.csv')]}
    flow['ECOS'] = rates.foreign_kospi.dropna() / 1e4
    # Count sessions using the cash index calendar independently of the flow file.
    for s in [*flow.values(), tv.kospi]:
        assert s.index.equals(k.loc[s.index[0]:].index) and s.notna().all()
    assert all(len(s) == length for s, length in zip(flow.values(), [5419, 634, 1710]))
    assert tv.kospi_idx.equals(k.loc[tv.index]) and (tv.kospi > 0).all()
    assert (flow['KRX + NXT'].loc[:'2025-02'] - flow['KRX']).dropna().eq(0).all()
    assert (flow['KRX'] * flow['ECOS'] < 0).sum() == 9
    other = yahoo(K).loc['2005':]
    gaps = flow['KRX'].index.difference(other.index)
    assert len(gaps) == 6 and other.index.isin(flow['KRX'].index).all()
    return k, fix, ny, ktb, flow, tv.kospi / 1e6, gaps


def episodes(venue, flow, tv):
    """Store the ex-post length only for audit. Qualify once at each age."""
    negative = flow.lt(0)
    groups = (~negative).cumsum()
    count = negative.astype(int).groupby(groups).cumsum()
    first = count.index[count.eq(10)]
    rows = []
    for event in first:
        i = flow.index.get_loc(event)
        run = flow[negative & groups.eq(groups.at[event])]
        assert len(run) >= 10 and run.index[9] == event and i >= 10
        assert flow.iloc[i-10] >= 0 and run.index.equals(flow.index[i-9:i-9+len(run)])
        after = i - 9 + len(run)
        next_day = flow.index[after] if after < len(flow) else pd.NaT
        assert pd.isna(next_day) or flow.at[next_day] >= 0
        row = dict(venue=venue, start=run.index[0], observed_through=run.index[-1],
                   first_non_sale=next_day, open_at_cut=pd.isna(next_day),
                   observed_days=len(run), observed_sale_tn=-run.sum())
        for age in (10, 11):
            if len(run) < age:
                continue
            signal = run.iloc[:age]
            row[f'day{age}'] = signal.index[-1]
            row[f'sale{age}_tn'] = -signal.sum()
            if venue == 'KRX':
                total = tv.reindex(signal.index).sum(min_count=age)
                row[f'turnover{age}_tn'] = total
                row[f'share{age}_pct'] = -100 * signal.sum() / total
        rows.append(row)
    assert count.iloc[-1] == 11 and len(first) == len(rows)
    return pd.DataFrame(rows)


def flow_rows(runs, age, ks):
    """Allow only the amount through the named signal to enter a comparison."""
    obs = runs.loc[runs.venue.eq('KRX')].dropna(subset=[f'day{age}'])
    e = pd.DatetimeIndex(obs[f'day{age}'], name='event')
    z = pd.DataFrame(index=e)
    z['day'] = age
    z['start'] = obs.start.values
    z['sale_tn'] = obs[f'sale{age}_tn'].values
    z['turnover_tn'] = obs[f'turnover{age}_tn'].values
    z['share_pct'] = obs[f'share{age}_pct'].values
    z['before'] = ks.index[ks.index.searchsorted(e)-1]
    for field in ('w', 'm', 'ma50', 'ma200', 'mean200', 'level'):
        z['k_' + field] = ks.loc[z.before, field].values
    z['k_gap200_pct'] = 100 * (z.k_level / z.k_mean200 - 1)
    z['both_low'] = z.k_ma50.eq(0) & z.k_ma200.eq(0)
    z['context'] = z.sale_tn.map(lambda v: f'KRW {v:.2f}tn')
    z['event'] = e
    assert (z.before < z.event).all() and e.is_unique and e.is_monotonic_increasing
    assert len(e) == {10: 38, 11: 30}[age] and e[-1] == END - pd.Timedelta(days=11-age)
    return z


def outcomes(px, dates):
    """Use the same-date mark as the origin."""
    df = pd.DataFrame(index=dates)
    df['entry'] = px.reindex(dates)
    df['entry_date'] = dates.where(df.entry.notna())
    for h in H:
        df[f'+{h}'] = 100 * (px.shift(-h).reindex(dates) / df.entry - 1)
        ok = df[f'+{h}'].notna()
        df[f'end{h}'] = px.index.to_series().shift(-h).reindex(dates).where(ok)
        assert (px.index.get_indexer(df.loc[ok, f'end{h}']) - px.index.get_indexer(dates[ok]) == h).all()
    return df


def prior_state(frame, dates):
    ix = frame.index.searchsorted(dates)
    assert min(ix) > 0
    before = frame.iloc[ix-1].copy().set_axis(dates)
    assert (before.pre < dates).all() and (dates - before.pre).dt.days.max() <= 11
    return before


def main_panel(z, asset, px, hist_state, live_state, us_state, aux, k):
    """At the signal, the standard state is through the previous close or fix."""
    sample = z.iloc[:-1].copy()
    hist = prior_state(hist_state, sample.index)
    target = prior_state(live_state, z.index[-1:]).iloc[0].copy()
    target['event'] = z.index[-1]
    target['day'] = int(z.day.iloc[-1])
    target['clock'] = CLOCK[K] if asset == K else '17:00 New York'
    d = sample.join(hist).join(outcomes(px, sample.index))
    d['clock'] = CLOCK[asset]
    assert d.net.isna().all() and d.pctile.isna().all()
    # Secondary Treasury split on a consistent US close, never spliced to KTB rates.
    for field in ('ydate', 'y5', 'y21'):
        d['us_' + field] = us_state.loc[d.pre, field].values
    assert (d.us_ydate.dropna() < d.loc[d.us_ydate.notna(), 'pre']).all()
    if asset == K:
        assert d.pre.equals(d.before) and d.entry.notna().all()
        endpoints(d, px)
        delay = px.index[px.index.get_indexer(d.index) + 1]
        late = outcomes(px, delay).set_axis(d.index)
        for col in late:
            d['next_' + col] = late[col]
        lows = px.shift(-1).rolling(60).min().shift(-59)
        d['worst_close_1_to_60'] = 100 * (lows.reindex(d.index) / d.entry - 1)
    else:
        # Different clocks stay in different columns, including holidays.
        krx = outcomes(k, d.index)
        for h in H:
            final = px.reindex(krx[f'end{h}']).set_axis(d.index)
            d[f'krx_end{h}'] = krx[f'end{h}'].where(final.notna() & d.entry.notna())
            d[f'krx_+{h}'] = 100 * (final / d.entry - 1)
        ny = outcomes(aux, d.index)
        for col in ny:
            d['ny17_' + col] = ny[col]
    for h in H:
        d[f'from_prior_to_{h}'] = 100 * (px.shift(-h).reindex(d.index) / d.level - 1)
        assert d[f'from_prior_to_{h}'].isna().equals(d[f'+{h}'].isna())
    j = int(d.day.iloc[0])
    label = f'{asset} · sale {j}'
    origin = 'Seoul cash close' if asset == K else 'New York noon H.10 fix'
    w = (f'KRX, 3 Jan 2005–18 Dec 2026. State through the last {origin} before sale {j}. '
         f'Percent from the {origin} on day {j} to 5 / 20 / 60 later '
         f'{"KRX closes" if asset == K else "H.10 observations"}. '
         f'The reference predates the {17 if j == 10 else 18} Dec trigger by one session. '
         'KTB 2y starts in March 2021. No TFF series. Amounts show sales through the trigger, '
         'excluded from the distance.')
    if asset == F:
        w += ' The reference uses 17:00 NY marks. Missing same-day noon fixes have no outcomes.'
    ranking = record(ID, asset, d, target, OUT, w, label=label, k=10)
    assert len(ranking) == 10 and ranking.end60.le(target.pre).all()
    return d


def closing_matches(z, panel, asset, hist_state, live_state):
    """Separate Friday comparison at the actual age-eleven mark."""
    p = panel[asset]
    z = z.iloc[:-1].copy().join(hist_state)
    # Each ranking uses only that instrument's state. Attach both paths by signal date.
    for name, d in panel.items():
        for field in ('entry', 'end5', 'end20', 'end60', *OUT):
            z[f'{name}_{field}'] = d[field]
    z = z[z.pre.notna()]
    ref = live_state.loc[END]
    eligible = [f'{asset}_{field}' for field in OUT]
    top = nearest(z, ref, eligible, k=10)
    assert len(top) == 10 and top.pre.eq(top.event).all() and (p.loc[top.index, 'end60'] <= END).all()
    top.insert(0, 'rank', range(1, 11))
    top.insert(0, 'matched_on', asset)
    return top


def cohorts(d, ref):
    """Fixed descriptive medians of prior signals at the same age, excluding the open run."""
    lo = d.both_low
    group = {'All': d.sale_tn.gt(0), 'Both below': lo, 'Other trends': ~lo}
    for key, label in [('k_ma50', '50d'), ('k_ma200', '200d'), ('k_w', '5d'), ('k_m', '21d'),
                       ('us_y5', 'US 2y over 5 marks'), ('us_y21', 'US 2y over 21 marks')]:
        pos, neg = (' above', ' at or below') if key.startswith('k_ma') else (' up', ' down or flat')
        group[label + pos] = d[key] > 0
        group[label + neg] = d[key] <= 0
    group['Same pre-trend and 5d / 21d signs'] = (
        d.k_ma50.eq(ref.k_ma50) & d.k_ma200.eq(ref.k_ma200) &
        np.sign(d.k_w).eq(np.sign(ref.k_w)) & np.sign(d.k_m).eq(np.sign(ref.k_m)))
    for field, label in [('sale_tn', 'KRW tn'), ('share_pct', 'Turnover %')]:
        cut = d[field].median()
        for side, mask in [('large', d[field] > cut), ('small', d[field] <= cut)]:
            group[f'{label} {side}'] = mask
            group[f'Both below · {label} {side}'] = lo & mask
            group[f'Other trends · {label} {side}'] = ~lo & mask
        group[f'{label} at least current'] = d[field] >= ref[field]
        group[f'Both below · {label} at least current'] = lo & (d[field] >= ref[field])
    return group


def stats(values):
    x = values.dropna()
    return dict(n=len(x), up=(x > 0).sum(), down=(x < 0).sum(), flat=x.eq(0).sum(),
                median=x.median(), mean=x.mean(), q25=x.quantile(.25), q75=x.quantile(.75),
                low=x.min(), high=x.max())


def slice_rows(allpanels, refs):
    rows = []
    for age, panel in allpanels.items():
        for asset, d in panel.items():
            for tag, mask in cohorts(d, refs[age]).items():
                for h in H:
                    rows.append(dict(day=age, asset=asset, clock=CLOCK[asset], horizon=h, bucket=tag,
                                     nominal_median_tn=d.sale_tn.median(), tv_median_pct=d.share_pct.median(),
                                     nominal_today_tn=refs[age].sale_tn, tv_today_pct=refs[age].share_pct,
                                     **stats(d.loc[mask, f'+{h}'])))
    result = pd.DataFrame(rows)
    assert (result.n == result.up + result.down + result.flat).all()
    return result


def cell(numbers):
    agg = [stats(x) for x in numbers]
    ns = [r['n'] for r in agg]
    line = [fmt(r['median']) for r in agg]
    if len(set(ns)) == 1:
        return ' / '.join(line) + f' ({ns[0]})'
    return ' / '.join(f'{v} ({n})' for v, n in zip(line, ns))


def panel_table(choices, allpanels, refs):
    rows = []
    for j, label, group in choices:
        cells = [label]
        for asset in (K, F):
            d = allpanels[j][asset]
            take = cohorts(d, refs[j])[group]
            cells.append(cell([d.loc[take, o] for o in OUT]))
        rows.append(cells)
    return table(['Prior KOSPI and sale size', 'KOSPI +5 / +20 / +60', 'USDKRW +5 / +20 / +60'], rows)


def path(px, dates):
    i = px.index.get_indexer(dates)
    assert i.min() >= 0 and i.max() + 60 < len(px)
    return 100 * (px.to_numpy()[i[:, None] + np.arange(61)] / px.to_numpy()[i, None] - 1)


def chart_paths(weak, px):
    """Show paired paths, using own clocks and an identical set of trigger dates."""
    p = {a: path(series, weak.index) for a, series in px.items()}
    assert p[K].shape == p[F].shape == (16, 61)
    assert np.allclose(p[K][:, 1:].min(axis=1), weak.worst_close_1_to_60)
    ku, wd = (p[K][:, -1] > 0).sum(), (p[F][:, -1] < 0).sum()
    fig, left = chart(f'After sale 11, KOSPI rose in {ku}/16 cases by +60 and the won in {wd}/16',
                      'KOSPI below 50- and 200-day means on day 10    ·    Median change from day 11    ·    Middle 50% shaded',
                      height=4.25)
    left.set_position([.064, .236, .404, .478])
    right = fig.add_axes([.554, .236, .404, .478])
    for name, ax, color, title, xlab in [
        (K, left, TEAL, 'KOSPI  ·  Seoul close', 'KRX sessions'),
        (F, right, BRICK, 'USDKRW  ·  New York noon', 'H.10 observations'),
    ]:
        q1, med, q3 = np.quantile(p[name], [.25, .5, .75], axis=0)
        days = np.arange(61)
        ax.grid(True, axis='y')
        ax.set_title(title, fontsize=10.5, pad=7)
        ax.axhline(0, lw=.9, color=GREY)
        ax.fill_between(days, q1, q3, color=color, alpha=.15, linewidth=0)
        ax.plot(days, med, lw=2.1, color=color)
        ax.scatter(H, med[list(H)], s=21, color=color, zorder=3)
        ax.set_xticks([0, 5, 20, 40, 60], ['0', '+5', '+20', '+40', '+60'])
        ax.set_xlabel(xlab + ' from sale 11', fontsize=9)
        ax.set_xlim(0, 63)
        ax.yaxis.set_major_formatter(lambda v, _: f'{v:g}%')
        ax.text(1, 1.046, f'+60   {fmt(med[60])}%', transform=ax.transAxes, va='bottom',
                ha='right', fontsize=9.5, color=color, weight='bold')
    finish(fig, ID, 'Naver KRX foreign sales and Fed H.10, Jan 2005–18 Dec 2026. Same 16 cases in each panel. Higher USDKRW means a weaker won.')


def checks(allpanels, k, fix, flow, ks):
    """Baseline uses all valid closes with the same prior KOSPI state, including streak days."""
    weak = allpanels[11][K].query('both_low')
    fx = allpanels[11][F].query('both_low')
    assert weak.index.equals(fx.index) and fx[OUT].notna().all().all()
    selected = []
    for row in weak.itertuples():
        if not selected or row.event > weak.at[selected[-1], 'end60']:
            selected.append(row.event)
    before = prior_state(ks, flow.index)
    matching = flow.index[before.ma50.eq(0) & before.ma200.eq(0)]
    grid = []
    for name, panel, px in [(K, weak, k), (F, fx, fix)]:
        baseline = outcomes(px, matching)
        for group, d in [('All same-trend sessions', baseline), ('Sale 11', panel)]:
            for h in H:
                grid.append(dict(asset=name, horizon=h, origin=CLOCK[name], comparison=group,
                                 **stats(d[f'+{h}'])))
        for h in H:
            grid.append(dict(asset=name, horizon=h, origin='Last prior mark', comparison='Through sale 11 plus h',
                             **stats(panel[f'from_prior_to_{h}'])))
            if name == K:
                grid.append(dict(asset=name, horizon=h, origin='Following Seoul close',
                                 comparison='Start one session later and hold h', **stats(panel[f'next_+{h}'])))
    grid.append(dict(asset=K, horizon=60, origin=CLOCK[K], comparison='Space entries past prior +60',
                     **stats(weak.loc[selected, '+60'])))
    grid.append(dict(asset=K, horizon=60, origin=CLOCK[K], comparison='Worst relative close through +60',
                     **stats(weak.worst_close_1_to_60)))
    result = pd.DataFrame(grid)
    assert len(selected) == 12 and len(weak) == 16 and (weak['+60'] > 0).sum() == 14
    assert weak.worst_close_1_to_60.le(-5).sum() == 5
    assert result.iloc[2].n == 1382
    save('checks', result)
    return weak, result


def live_marks(live, runs, references):
    rows = []
    start = references[11].start
    for j in (9, 10, 11):
        day = live[K].index[-(12-j)]
        assert day == END - pd.Timedelta(days=11-j)
        for asset in (K, F):
            mark = live[asset].loc[day].to_dict()
            mark.update(asset=asset, day=j, start=start, clock='Seoul' if asset == K else '17:00 New York')
            if j in references:
                for col in ('sale_tn', 'turnover_tn', 'share_pct'):
                    mark[col] = references[j][col]
                for venue, col in [('KRX + NXT', 'all_venue_tn'), ('ECOS', 'ecos_tn')]:
                    mark[col] = runs.loc[runs.venue.eq(venue) & runs.open_at_cut, f'sale{j}_tn'].item()
            rows.append(mark)
    result = pd.DataFrame(rows)
    save('live', result)
    return result


def endpoints(d, k):
    y = yahoo(K)
    for key in ('pre', 'event', 'end5', 'end20', 'end60'):
        dates = d[key].dropna()
        gap_bp = ((k.loc[dates] / y.reindex(dates) - 1) * 1e4).abs()
        assert gap_bp.lt(.1).all()


def show_match(top):
    def triplet(r, asset):
        return ' / '.join(fmt(r[f'{asset}_{h}']) for h in OUT)
    return table(['Day 11', 'Distance', 'KRW tn', '5d / 21d %', '50 / 200',
                  'KOSPI +5 / +20 / +60', 'USDKRW +5 / +20 / +60'],
                 [[str(r.event.date()), fmt(r.distance, signed=False), fmt(r.sale_tn, signed=False),
                   f'{fmt(r.w)} / {fmt(r.m)}', ' / '.join('A' if r[m] else 'B' for m in ['ma50', 'ma200']),
                   triplet(r, K), triplet(r, F)] for _, r in top.iterrows()])


def notes(allpanels, refs, runs, live, matches, checks_df, gaps):
    d10, d11 = (allpanels[j][K] for j in (10, 11))
    large = d11.sale_tn.gt(d11.sale_tn.median())
    bigger = d11.sale_tn.ge(refs[11].sale_tn)
    assert (bigger.sum(), d11.loc[bigger, 'k_ma200'].sum()) == (4, 4)
    assert all(d11.index[bigger].year == 2026)
    loose = d11.both_low & large
    assert (loose.sum(), d11.loc[loose, '+20'].gt(0).sum()) == (6, 3)
    same_pre = cohorts(d11, refs[11])['Same pre-trend and 5d / 21d signs']
    assert not same_pre.any()
    target = live[live.day.eq(11)].set_index('asset').loc[K]
    exact = d11.index.intersection(matches.loc[matches.matched_on.eq(K) & matches.w.gt(0) &
                      matches.m.gt(0) & matches.ma50.eq(0) & matches.ma200.eq(0)].index)
    # Verify the same signs on the full universe, independently of the ranking.
    k = price(K)
    signature = (k > k.shift(5)) & (k > k.shift(21)) & (k <= k.rolling(50).mean()) & (k <= k.rolling(200).mean())
    assert signature.at[END] and signature.loc[d11.index].sum() == len(exact) == 2
    assert exact.strftime('%Y-%m-%d').tolist() == ['2006-07-25', '2015-12-16']
    base60 = checks_df.query("asset == 'KOSPI' and horizon == 60").set_index('comparison')
    duration = runs[runs.venue.eq('KRX') & ~runs.open_at_cut].observed_days
    assert len(duration) == 37 and duration.ge(11).sum() == 29
    assert runs.loc[runs.open_at_cut, 'start'].eq(pd.Timestamp('2026-12-04')).all()
    assert set(runs.query("venue == 'KRX + NXT'").day10) - set(runs.query("venue == 'KRX'").day10) == {
        pd.Timestamp('2026-06-11')}
    snapshot = table(['Date', 'Mark', 'Level', '5 / 21 %', 'Mean 50 / 200', 'RV ×', 'KTB 2y Δ bp 5 / 21'],
                     [[f'{r.pre.day} Dec · sale {r.day}', r.asset, fmt(r.level, signed=False),
                       f'{fmt(r.w)} / {fmt(r.m)}', f'{r.mean50:.2f} / {r.mean200:.2f}', f'{r.rv:.2f}',
                       f'{fmt(r.y5,1)} / {fmt(r.y21,1)}'] for r in live.itertuples()])
    by_size = []
    for j in (10, 11):
        by_size.extend((j, f'{j} · {label}', bucket) for label, bucket in [
            ('All', 'All'), ('Above 200d', '200d above'), ('Below both means', 'Both below'),
            ('Small', 'KRW tn small'), ('Large', 'KRW tn large'),
            ('Below both · small', 'Both below · KRW tn small'),
            ('Below both · large', 'Both below · KRW tn large'),
            ('Lower turnover share', 'Turnover % small'), ('Higher turnover share', 'Turnover % large')])
    thresholds = table(['Sale day', 'Prior KRW tn (n)', 'Current KRW tn', 'Prior share % (n)', 'Current share %'],
                       [[j, f'{d.sale_tn.median():.4f} ({len(d)})', f'{refs[j].sale_tn:.4f}',
                         f'{d.share_pct.median():.3f} ({d.share_pct.count()})', f'{refs[j].share_pct:.3f}']
                        for j, d in [(10, d10), (11, d11)]])
    def result(key):
        r = base60.loc[key]
        return f"{fmt(r['median'])}% ({int(r.up):,}/{int(r.n):,} up)"
    clocks = []
    for j, panel in allpanels.items():
        d = panel[F]
        clocks.append([f'{j} · H.10, own observations', cell([d[o] for o in OUT])])
        clocks.append([f'{j} · H.10, KRX dates', cell([d['krx_' + o] for o in OUT])])
        clocks.append([f'{j} · NY close, 2025 onward', cell([d['ny17_' + o] for o in OUT])])
    fx_table = table(['Sale day and FX window', 'USDKRW +5 / +20 / +60'], clocks)
    blocks = [
        '# KOSPI foreign sales through 18 December 2026',
        '[Scan](../stands_out.md) · [Pre-event states and ten closest](t03_states.md) · '
        '[Episodes](t03_episodes.csv) · [Signal dates and returns](t03_events.csv) · '
        '[Live marks](t03_live.csv) · [Source receipts](t03_sources.csv) · [Shared sources](market_sources.csv)',
        '## The current streak',
        f'Foreigners sold a net KRW {refs[10].sale_tn:.2f}tn on KRX from 4 through 17 Dec, then another '
        f'KRW {(refs[11].sale_tn-refs[10].sale_tn)*1000:.1f}bn on 18 Dec. '
        'Day 10 is the first signal in a run, with the state fixed on day 9. Day 11 is a separate comparison '
        f'for Friday, using the day-10 state. Of {len(duration)} prior runs, {duration.ge(11).sum()} continued '
        f'through day 11. The longest lasted {int(duration.max())} sessions. The current run is open. '
        'Only the episode log uses eventual run length and total sale.',
        'Seoul cash closes for KOSPI and indicative 17:00 New York closes for USDKRW. '
        'Price and KTB 2y changes use 5 and 21 earlier observations of each series. '
        'RV is annualised 20-mark realised volatility divided by the prior 252 estimates’ median.',
        snapshot,
        f'KOSPI was {abs(refs[11].k_gap200_pct):.2f}% below its 200-day mean on day 10. '
        'No prior day-11 case combined both averages overhead on day 10 with a negative week and a positive month '
        f'(0/{len(d11)}). By Friday the week had turned positive. '
        f'Only {len(exact)}/{len(d11)} earlier day-11 closes also rose over 5 and 21 sessions while below both means '
        f'({exact[0].date()} and {exact[1].date()}). Friday closed {100*(1-target.level/target.mean200):.2f}% below the 200-day mean.',
        '## Foreign sales by value and as a share of turnover',
        'Sale size is cumulative through the indicated trigger. A large sale exceeds the pooled prior median for '
        'that age. A small sale is at or below it. The turnover split separately divides the sale by total KOSPI '
        'turnover over the same sessions, available from Jan 2015. These are descriptive sample medians. '
        'All four earlier sales exceeding Friday’s nominal 11-day amount came in 2026 with KOSPI above the '
        '200-day mean on day 10.',
        thresholds,
        'Medians in percent (n) from the named sale day’s Seoul close or same-date New York noon fix to '
        '+5 / +20 / +60 further KRX sessions or observed H.10 fixes. The averages cover 50 and 200 KRX '
        'sessions through the prior close. The [full cross-tab](t03_conditioning.csv) gives each denominator, '
        'direction count and range. A shared n applies to all three horizons. Positive USDKRW means a weaker won.',
        panel_table(by_size, allpanels, refs),
        '## Timing, overlap and path risk',
        f'- With both means overhead on day 10, KOSPI from day 11 to +60 KRX sessions returned a median '
        f'{result("Sale 11")}. Taking every KRX session from 3 Jan 2005 with both means overhead at the prior '
        f'close gives {result("All same-trend sessions")} over 60 sessions. Those baseline windows overlap and include signals.\n'
        f'- Keeping the first qualifying day 11, then requiring each next entry strictly after the last retained '
        f'+60 close gives {result("Space entries past prior +60")} over 60 sessions. '
        'Five of the original 16 paths closed at least 5% below the day-11 mark at some point in sessions 1–60. '
        f'The median worst relative close was {fmt(base60.loc["Worst relative close through +60", "median"])}%.\n'
        '- The final daily flow may arrive after the cash close. Starting at the next Seoul close after day 11 '
        f'and holding 60 KRX sessions gave {result("Start one session later and hold h")}. '
        'See [clock and path checks](t03_checks.csv) for prior-close and later-entry comparisons.',
        '## Ten closest day-11 closes to Friday',
        'C12 distances use the instrument named above each list, through the day-11 close or fix. Amounts in '
        'KRW tn are context. Each list reports both instruments from that day to +5 / +20 / +60 own observations '
        'in percent. A and B denote above and at or below the 50- and 200-day means. Require all three outcomes '
        'for the ranking instrument. Compare the separate [pre-signal rankings](t03_states.md) through days 9 and 10. '
        '[Day-11 distances and controls](t03_friday.csv) show missing fields.',
    ]
    for asset in (K, F):
        candidates = matches[matches.matched_on.eq(asset)]
        own = candidates[f'{asset}_+60']
        blocks += [f'### Ranked on {asset}',
                   f'{asset} change from day 11 to +60 own observations, median {fmt(own.median())}% '
                   f'({own.gt(0).sum()}/{len(candidates)} up).',
                   show_match(candidates)]
    blocks += [
        '## FX clocks and coverage',
        'Median percentage changes (n) from the named sale date. The first row of each set uses the same-date '
        'Fed H.10 New York noon mark and subsequent observed fixes. The second uses that same noon origin and the '
        'exact dates of the later KRX closes. The third uses the 16–17 New York hour on the signal date and '
        '5, 20 or 60 later weekdays, omitting 25 Dec and 1 Jan. A missing endpoint leaves that return blank. '
        'Intervening missing hours do not move the target date.',
        fx_table,
        'The [Fed weekly release](https://www.federalreserve.gov/releases/h10/20261214/) ends on 11 Dec 2026. '
        'Its [methodology](https://www.federalreserve.gov/releases/h10/about.htm) specifies noon New York. '
        'No same-day H.10 observation exists on 1 Sep 2008 or 12 Oct 2026 '
        '(sale 10) or 3 Jul 2026 (sale 11). The October 2026 run has no +60 window yet. All historical FX '
        'state splits use the noon series. The live comparison uses the latest 17:00 NY series through '
        '18 Dec. The quotes differ in time and the hourly history contains gaps.',
        '## Sources and boundaries',
        f'- The Naver mirror combines foreign and other foreign codes 9000 and 9001 on KRX. Each negative net '
        'purchase counts once. Zero or buying resets the streak. Every one of 5,419 flow dates matches the '
        'Seoul price calendar from 3 Jan 2005. Yahoo ^KS11 misses six dates '
        f'({", ".join(gaps.strftime("%Y-%m-%d"))}). All prior trigger, pre-trigger and available +5, +20 and +60 '
        'cash close levels agree with Yahoo within 0.1 bp. Daum turnover has the same daily closes from 2015.\n'
        '- The alternative KRX plus NXT file spans 634 sessions from 14 May 2024. It adds a 10th sale on '
        '11 Jun 2026 and splits the May run. ECOS 802Y001 0030000 differs in sign on 9/1,710 sessions '
        'from 2 Jan 2020. Both alternatives still give 11 consecutive sales on 18 Dec. Totals across '
        '4–18 Dec are KRW ' + ' / '.join(f'{v:.2f}tn' for v in runs.loc[runs.open_at_cut, 'observed_sale_tn']) +
        ' for KRX, KRX plus NXT and ECOS respectively. Only the first feeds the returns.\n'
        '- KTB 2y starts on 10 Mar 2021 in ECOS 817Y002 010195000. The US 2y split in the cross-tab uses '
        'the most recent US close strictly before the prior Seoul or noon mark date. No KOSPI or won '
        'contract appears in the CFTC TFF futures-only files checked. Cash flows and positions are distinct.\n'
        '- The official KRX and ECOS sites are outside the allowlist. The dated mirrors give a revised snapshot '
        'without the original release times. The event ledger also gives exact initial and final dates for each '
        'window. All figures stop at 18 Dec 2026.'
    ]
    (CODE / 't03_korea.md').write_text('\n\n'.join(blocks) + '\n')


def main():
    load()
    k, fix, ny, ktb, flow, tv, gaps = inputs()
    runs = pd.concat([episodes(venue, x, tv) for venue, x in flow.items()], ignore_index=True)
    save('episodes', runs)
    prices = {K: k, F: fix}
    history = {a: states(a, px, y2=ktb, local=True) for a, px in prices.items()}
    us = {a: states(a, px, local=True) for a, px in prices.items()}
    live = {K: history[K], F: states(F, ny, y2=ktb, local=False)}
    cal = pd.bdate_range('2025-01-02', END).difference(pd.to_datetime(['2025-12-25', '2026-01-01']))
    grid = ny.reindex(cal)
    panels, refs = {}, {}
    for j in (10, 11):
        z = flow_rows(runs, j, history[K])
        refs[j] = z.iloc[-1]
        panels[j] = {a: main_panel(z, a, px, history[a], live[a], us[a], grid, k)
                     for a, px in prices.items()}
    matches = pd.concat([closing_matches(z, panels[11], a, history[a], live[a]) for a in prices])
    save('friday', matches)
    save('conditioning', slice_rows(panels, refs))
    marks = live_marks(live, runs, refs)
    weak, checks_df = checks(panels, k, fix, flow['KRX'], history[K])
    chart_paths(weak, prices)
    notes(panels, refs, runs, marks, matches, checks_df, gaps)
    short = panel_table([(10, 'Day 10 · all', 'All'), (11, 'Day 11 · above 200d', '200d above'),
                         (11, 'Day 11 · below both', 'Both below'),
                         (11, '↳ Smaller sales', 'Both below · KRW tn small'),
                         (11, '↳ Larger sales', 'Both below · KRW tn large')], panels, refs)
    opening = marks.query("day == 11 and asset == 'KOSPI'").iloc[0]
    d11 = panels[11][K]
    body = f"""
**Allow time for an equity rebound.** Foreigners sold KRW {opening.sale_tn:.2f}tn on KRX over 4–18 Dec, {opening.all_venue_tn:.2f}tn including NXT. KOSPI was {abs(refs[11].k_gap200_pct):.2f}% below its 200-day mean on day 10. In all four previous runs with a larger 11-day sale than Friday’s, KOSPI was above that mean on day 10.

Median % (n) from each sale day’s Seoul close or NY noon fix to +5 / +20 / +60 later closes or fixes. Trend uses the prior close versus 50- and 200-day means. The size split is at the prior 11-day median of KRW {d11.sale_tn.median():.2f}tn (n={len(d11)}).

{short}

Below both means, KOSPI rose in 14/16 cases from day 11 to +60. The won strengthened in 8/16. Only 3/6 above-median sales saw equity gains by +20. [Friday’s ten nearest, turnover and path risk](code/t03_korea.md) · [Sources](code/t03_sources.csv)
"""
    publish(ID, 'KOSPI after sustained foreign selling', body,
            f'With day 10 below the 50- and 200-day means, KOSPI rose 14/16 times from sale 11 '
            f'to +60 KRX sessions, median {fmt(weak["+60"].median())}%.',
            len(weak), 'Five fell at least 5% along the way. None matched Friday’s sale size and trend together.',
            [K, F], wanted=['Direct KRX classifications and timestamps (data.krx.co.kr) and BoK ECOS '
                            '(ecos.bok.or.kr) are outside the allowlist. The 17:00 NY USDKRW history is incomplete. '
                            'FRED DEXKOUS metadata returned HTTP 503. The Fed confirms the H.10 clock.'])


if __name__ == '__main__':
    main()
