"""Korea exports. From research/d05, after the shared inputs, run python code/exports.py."""
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile
from urllib.parse import urlparse

import numpy as np
import pandas as pd
import requests

CACHE = Path('work/exports')
CODE = Path('code')
C03 = Path('work/research/c03')
CUT = pd.Timestamp('2026-12-18')
DASH = ('https://raw.githubusercontent.com/jejukairos/ai-credit-risk-dashboard/'
        'ac2f4c60f61f40f410d75dc7066c9c74aaad37a0/data/')
KOSPI = DASH + 'kospi_long.csv'
KOSPI_HASH = 'f8f298f36707116bc3a1c919a1dd98d2ac023a9fd16e3efe26a4e69dfd109d0a'


def cached(name, url, checksum=None):
    assert urlparse(url).hostname == 'raw.githubusercontent.com'
    assert url.startswith('https://')
    CACHE.mkdir(parents=True, exist_ok=True)
    dst = CACHE / name
    if not dst.exists():
        r = requests.get(url, timeout=60, allow_redirects=False,
                         headers={'User-Agent': 'D05-markets-research/1.0'})
        if r.status_code != 200:
            raise ValueError(f'{url} returned HTTP {r.status_code}')
        dst.write_bytes(r.content)
    if checksum:
        assert sha256(dst.read_bytes()).hexdigest() == checksum, name
    return dst


def kospi():
    """Naver daily unadjusted KOSPI closes, Seoul dates. Includes 3 Jan 2022."""
    raw = cached('kospi_long.csv', KOSPI, KOSPI_HASH)
    out = pd.read_csv(raw, parse_dates=['date']).set_index('date').kospi.loc['2009-01-01':CUT]
    assert out.index.is_unique and out.index.is_monotonic_increasing
    assert len(out) == 4429 and out.index[-1] == CUT and out.gt(0).all()
    assert out.loc['2022-01-03'] == 2988.77
    return out.rename('KOSPI')


def save(frame, suffix):
    frame.to_csv(CODE / f'exports_{suffix}.csv', index=False, date_format='%Y-%m-%d',
                 float_format='%.10g', lineterminator='\n')


def inputs():
    # TFF futures-only. Do not substitute a broad equity or USD contract.
    tff = sorted(Path('work/markets').glob('tff*.zip'))
    assert len(tff) == 17
    for src in tff:
        with ZipFile(src) as f:
            raw = f.read(f.namelist()[0])
        assert not any(re.search(rb'KOREA|KOSPI|\bKRW\b|\bWON\b', r[:120], re.I)
                       for r in raw.splitlines())
    for pin in pd.read_csv(CODE / 'exports_sources.csv').itertuples():
        assert pd.Timestamp(pin.commit_utc) <= pd.Timestamp('2026-12-18T22:00:00Z')
        if pin.source == 'C03':
            assert sha256((C03 / pin.file).read_bytes()).hexdigest() == pin.sha256
        else:
            cached(pin.file, pin.url, pin.sha256)
    schedule = pd.read_csv(C03 / 'code/calendar_schedule.csv').query(
        "event == 'KR_EXPORTS' and release_date == '2027-01-01'")
    assert len(schedule) == 1 and schedule.status.item() == 'provisional'
    assert schedule.release_utc.item() == '2027-01-01T00:00:00Z'
    quotes = pd.read_csv(C03 / 'code/calendar_quotes.csv')
    assert not quotes.event.eq('KR_EXPORTS').any()
    # A limited search in a dated news archive. No inference about other providers.
    wire = [r for day in (15, 16, 17, 18)
            for r in json.loads((CACHE / f'fj{day}.json').read_bytes())
            if 'korea' in r['headline'].lower() and 'export' in r['headline'].lower()]
    assert all('december' not in r['headline'].lower() for r in wire)
    rev, = [r['headline'] for r in wire if str(r['guid']) == '9893903']
    assert 'Actual 100.3%' in rev and 'Previous 100.2%' in rev
    market = json.loads((CACHE / 'krx.json').read_bytes())
    kr = {r['date']: r['time'] for r in market['events'] if r.get('tag') == 'KRX'}
    assert kr['2026-12-30'] == '15:30' and kr['2026-12-31'] == '' and kr['2027-01-04'] == '10:00'
    e = pd.read_csv(C03 / 'events.csv').query("event == 'KR_EXPORTS'").copy()
    assert len(e) == 180 and e.release_utc.is_unique
    assert np.allclose(e.actual - e.consensus, e.surprise)
    e['month'] = (pd.to_datetime(e.release_local_date).dt.to_period('M') - 1).astype(str)
    assert e.month.tolist() == pd.period_range('2011-12', '2026-11', freq='M').astype(str).tolist()
    assert pd.to_datetime(e.release_utc, utc=True).dt.hour.max() < 5
    e['sign'] = np.select([e.surprise.gt(0), e.surprise.lt(0)], ['beat', 'miss'], 'flat')
    return e[['month', 'release_utc', 'actual', 'consensus', 'surprise', 'sign',
              'timing', 'archive_status', 'clock_basis']].reset_index(drop=True)


def december_days(year, end):
    """Assume 25 Dec the only December public holiday. Saturdays count half."""
    return sum((1, 1, 1, 1, 1, .5, 0)[d.weekday()] for d in
               pd.date_range(f'{year}-12-01', periods=end) if d.day != 25)


def bridge(events):
    """Day-adjust partial YoY, then restore the full month's workday differential.

    Multiplying each partial YoY factor by last year's days / this year's days
    estimates year-over-year growth in the daily run rate. Apply the full/LY
    day-count ratio to that factor. Errors are estimate less actual in pp.
    """
    obj = json.loads((CACHE / 'trade-metrics.json').read_bytes())
    assert obj['latest'] == {'ym': '202612', 'period': 'D10'}
    series = obj['tenday']['TOTAL']
    customs = pd.read_csv(CACHE / 'tenday.csv', dtype={'yymm': str}).query("cnty == 'TOTAL'")
    actual = customs.pivot(index='yymm', columns='period', values='exp')
    first = customs.pivot(index='yymm', columns='period', values='exp_first')
    d = pd.DataFrame(index=pd.period_range('2016-01', '2026-12', freq='M').astype(str))
    for key, end in [('D10', 10), ('D20', 20), ('M', 31)]:
        s = pd.DataFrame(series[key]).set_index('ym')
        assert s.index.is_unique and (s.v == actual.loc[s.index, key]).all()
        assert len(s) == (132 if key == 'D10' else 131)
        assert s.loc['202512', 'wd'] == december_days(2025, end)
        s.index = pd.to_datetime(s.index, format='%Y%m').strftime('%Y-%m')
        d[key + '_bn'] = s.v / 1e6  # Original units USD thousand
        d[key + '_days'] = s.wd
        d.loc['2026-12', key + '_days'] = december_days(2026, end)
        d[key + '_yoy'] = d[key + '_bn'].pct_change(12, fill_method=None) * 100
        assert np.allclose(d.loc[s.index, key + '_yoy'].round(1), s.yoy, equal_nan=True)
    assert first.loc['202612', 'D10'] == actual.loc['202612', 'D10']
    assert first.loc['202611', 'D20'] != actual.loc['202611', 'D20']  # revised series
    d['first_proxy_yoy'] = events.set_index('month').actual
    for key in ['D10', 'D20']:
        days = d[key + '_days']
        d[key + '_daily_yoy'] = (d[key + '_yoy'] + 100) * days.shift(12) / days - 100
        d[key + '_bridge'] = (d[key + '_daily_yoy'] + 100) * d.M_days / d.M_days.shift(12) - 100
        for rule in ['yoy', 'bridge']:
            pred = d[f'{key}_{rule}']
            d[f'{key}_{rule}_err_pp'] = pred - d.M_yoy
            d[f'{key}_{rule}_err_first_pp'] = pred - d.first_proxy_yoy
    assert d.D20_bridge.count() == 119 and np.isnan(d.iloc[-1].D20_bridge)
    save(d.loc['2017-01':].rename_axis('month').reset_index(), 'bridge')
    return d


def sensitivity(d):
    """Reprice only day 21 to month-end, holding volumes and composition fixed.

    Zero or one-for-one DDR5 spot pass-through to HS 8542321010 is a stress
    assumption. The weight is November's DRAM chip export share, excluding
    modules and multi-chip packages. There is no estimated spot-to-export beta.
    """
    hs = pd.read_csv(CACHE / 'hs_exports.csv')
    chip = hs.loc[hs.month.eq('2026-11') & hs.item.eq('디램 칩'), 'usd_m'].item()
    share = chip / 1000 / d.loc['2026-11', 'M_bn']
    captures = pd.read_csv(CACHE / 'dram.csv', parse_dates=['Timestamp'])
    marks = captures.loc[captures['項目'].eq('DDR5 16Gb (2Gx8) 4800/5600')].sort_values('Timestamp')
    spot = marks.groupby(marks.Timestamp.dt.normalize())['盤平均'].last().loc['2026-12-01':CUT]
    assert spot.index.equals(pd.bdate_range('2026-12-01', CUT)) and spot.gt(0).all()
    early = spot.loc[:'2026-12-10']
    shock = spot.iloc[-1] / early.mean() - 1
    a, b = d.loc['2025-12'], d.loc['2026-12']
    scale = a.D20_days / b.D20_days * b.M_days / a.M_days
    hold = (b.D10_bridge + 100) / scale - 100
    nov = (d.loc['2026-11', 'M_yoy'] + 100) / scale - 100
    remaining_bn = a.M_bn * (1 + b.D10_bridge / 100) - a.D20_bn * (1 + hold / 100)
    drag_pp = 100 * remaining_bn * share * shock / a.M_bn
    assert share > 0 and share < 1 and remaining_bn > 0
    return dict(share=share, early_n=len(early), spot0=early.mean(), spot1=spot.iloc[-1],
                shock=shock, scale=scale, hold=hold, nov=nov, remaining=remaining_bn,
                drag=drag_pp, stressed=b.D10_bridge + drag_pp)


def h10():
    """Consistent noon NY observation for all event windows, including 1 Dec."""
    from common import price
    rows = re.findall(r'<th [^>]*>\s*(\d+-[A-Z]+-\d{2})\s*</th>\s*<td [^>]*>\s*([0-9.]+)',
                      Path('work/markets/ko.htm').read_text())
    days, values = zip(*rows)
    x = pd.Series(np.asarray(values, float), index=pd.to_datetime(days, format='%d-%b-%y'))
    x = x.sort_index().loc['2000-01-01':'2026-12-11']
    assert x.index[-1] == pd.Timestamp('2026-12-11')
    shared = price('USDKRW').loc[:'2026-11-30']
    assert x.loc[:'2026-11-30'].index.equals(shared.index)
    assert np.allclose(x.loc[shared.index], shared)
    return x.rename('USDKRW')


def reactions(events):
    """Compare releases in UTC to observed market marks. No holiday fills."""
    from common import price, states, split, nearest
    from cpi_inputs import ktb2

    y2 = ktb2()
    ledgers, splits, neighbours = [], [], []
    t = pd.DatetimeIndex(pd.to_datetime(events.release_utc, utc=True))
    for name, px in [('USDKRW', h10()), ('KOSPI', kospi())]:
        if name == 'USDKRW':
            marks = (px.index + pd.Timedelta(hours=12)).tz_localize('America/New_York')
            current = price(name)
            target = states(name, current, y2=y2, local=current.index < '2026-12-01').loc[CUT]
        else:
            # Every observed release precedes the cash close. A 14:00 KST
            # sorting boundary avoids inferring an exact historical close time.
            assert t.tz_convert('Asia/Seoul').hour.max() < 14
            marks = (px.index + pd.Timedelta(hours=14)).tz_localize('Asia/Seoul')
        marks = marks.tz_convert('UTC')
        i = marks.searchsorted(t, side='right')
        pre = marks.searchsorted(t, side='left') - 1
        assert (pre >= 0).all() and (i + 5 < len(marks)).all()
        assert ((marks[pre] < t) & (t < marks[i])).all()
        assert max(t - marks[pre]) < pd.Timedelta(days=8)
        panel = states(name, px=px, y2=y2, local=True)
        if name == 'KOSPI':
            target = panel.loc[CUT]
        z = pd.concat([events, panel.iloc[pre].reset_index(drop=True)], axis=1)
        z.insert(0, 'asset', name)
        z.insert(1, 'mark', 'NY noon H10' if name == 'USDKRW' else 'Seoul close')
        outcomes = ['d0', 'd1', 'd5']
        for h in [0, 1, 5]:
            z[f'date{h}'] = px.index[i + h]
            z[f'd{h}'] = 100 * (px.iloc[i + h].to_numpy() / z.level - 1)
            assert (z.pre < z[f'date{h}']).all()
        # C12's 13-day endpoint limit excludes one Chuseok +5. Retain the
        # observed window and raw outcome in the audit, never a shorter horizon.
        long_gap = (z.date5 - z.date0).dt.days > 13
        assert z.loc[long_gap, 'month'].tolist() == (['2025-09'] if name == 'KOSPI' else [])
        z['d5_excluded_over_13_days'] = z.d5.where(long_gap)
        z.loc[long_gap, 'd5'] = np.nan
        assert z[['d0', 'd1']].notna().all().all()
        assert z.d5.notna().sum() == len(z) - sum(long_gap)
        assert z.net.isna().all() and z.pctile.isna().all()
        ledgers.append(z)
        for side in ('all', 'beat', 'miss'):
            group = z if side == 'all' else z.loc[z.sign.eq(side)]
            s = split(group, outcomes)
            s.insert(0, 'asset', name)
            s.insert(1, 'surprise', side)
            splits.append(s)
        # Surprise is unknown on the target date. Rank all signs jointly.
        xs = nearest(z, target, outcomes, k=7)
        assert len(xs) == 7
        xs.insert(1, 'rank', range(1, len(xs) + 1))
        row = dict(target)
        row.update(asset=name, rank=0, month='2026-12', release_utc='2027-01-01T00:00:00Z',
                   mark='NY 17h Yahoo tail' if name == 'USDKRW' else 'Seoul close',
                   timing='provisional')
        neighbours += [row, *xs.to_dict('records')]
    results = pd.concat(ledgers, ignore_index=True)
    save(results, 'reactions')
    save(pd.concat(splits, ignore_index=True), 'splits')
    save(pd.DataFrame(neighbours).reindex(columns=xs.columns), 'nearest')
    return results


def diagnostics(d, z):
    """Keep revised and calendar first-print comparisons separate."""
    errors, stats = [], []
    for label, block in [('2017-01 to 2026-11', d.loc['2017-01':'2026-11']),
                         ('Dec 2017 to Dec 2025', d.loc['2017-01':'2025-12'].iloc[11::12]),
                         ('Jan to Nov 2026', d.loc['2026-01':'2026-11'])]:
        for window in ('D10', 'D20'):
            for method in ('yoy', 'bridge'):
                for endpoint in ('KCS revised', 'C03 first proxy'):
                    key = 'err_pp' if endpoint == 'KCS revised' else 'err_first_pp'
                    v = block[f'{window}_{method}_{key}']
                    assert v.notna().all()
                    errors.append(dict(months=label, days=window, method=method, endpoint=endpoint,
                                       n=len(v), bias_pp=v.mean(), mae_pp=v.abs().mean(),
                                       rmse_pp=np.sqrt((v**2).mean()), sd_pp=v.std(),
                                       median_pp=v.median()))
    e = pd.DataFrame(errors)
    save(e, 'tracking')
    for label, block in [('Jan 2012 to Dec 2026 releases', z),
                         ('Pre-release quotes', z.loc[z.timing.eq('pre_release')]),
                         ('Dec reference months', z.loc[z.month.str.endswith('-12')]),
                         ('Jan to Nov 2026 reference months', z.loc[z.month.ge('2026-01')])]:
        for (asset, sign), g in block.groupby(['asset', 'sign']):
            for h in ('d0', 'd1', 'd5'):
                r = g[h].dropna()
                stats.append(dict(sample=label, asset=asset, surprise=sign, horizon=h, n=len(r),
                                  median_pct=r.median(), mean_pct=r.mean(), up=r.gt(0).sum(),
                                  down=r.lt(0).sum(), flat=r.eq(0).sum()))
    save(pd.DataFrame(stats), 'responses')
    return e


def chart(d, stress, errors):
    import os
    os.environ.setdefault('MPLCONFIGDIR', str(CACHE.resolve() / 'mpl'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    ink, green, grid = '#16324f', '#007f79', '#dce5eb'
    plt.rcParams.update({'font.size': 10, 'text.color': ink, 'axes.labelcolor': ink,
                         'xtick.color': ink, 'ytick.color': ink, 'axes.edgecolor': grid,
                         'axes.spines.top': False, 'axes.spines.right': False})
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.2, 4.7), dpi=175)
    fig.subplots_adjust(left=.08, right=.97, top=.77, bottom=.25, wspace=.53)
    fig.text(.036, .918, 'Korea exports   /   One fewer workday through 20 December',
             fontsize=15, weight='bold')
    fig.text(.036, .854, 'Cumulative USD exports, year over year. December 2026 scenarios at the 18 Dec close.',
             fontsize=10)
    x = np.linspace(60, 100, 41)
    a.set_title('Implied full December growth', loc='left', fontsize=11, weight='bold', pad=9)
    a.set_axisbelow(True)
    a.grid(axis='y', color=grid, linewidth=.7)
    a.plot(x, x, color=ink, ls='--', linewidth=1.25, alpha=.56)
    a.plot(x, (100 + x) * stress['scale'] - 100, color=green, linewidth=2.2)
    for raw, full, name, offset, align in [
            (stress['hold'], d.loc['2026-12', 'D10_bridge'], 'First 10-day pace', (-21, 19), 'center'),
            (stress['nov'], d.loc['2026-11', 'M_yoy'], 'November pace', (-23, 19), 'center')]:
        a.scatter(raw, full, s=57, color=green, zorder=3, edgecolors='white')
        a.annotate(f'{name}\n{raw:.1f}% → {full:.1f}%', (raw, full), xytext=offset,
                   textcoords='offset points', color=ink, ha=align, fontsize=9, weight='bold')
    a.annotate('Unadjusted', xy=(85, 85), xytext=(4, -11),
               textcoords='offset points', color=ink, fontsize=8.5, alpha=.9)
    a.set_ylim(60, 116)
    a.set_xlim(60, 100)
    for axis in [a.xaxis, a.yaxis]:
        axis.set_major_formatter(PercentFormatter(100, decimals=0))
    a.set_xticks([60, 70, 80, 90, 100])
    a.set_xlabel('1–20 Dec headline y/y, before adjustment', labelpad=7, fontsize=9)
    b.set_title('Mean absolute miss vs full month', loc='left', fontsize=11, weight='bold', pad=9)
    b.set_axisbelow(True)
    b.grid(axis='x', color=grid, linewidth=.7)
    sub = errors.loc[errors.days.eq('D20') & errors.endpoint.eq('KCS revised')]
    for method, color, dy, label in [('yoy', ink, .16, 'Raw'), ('bridge', green, -.16, 'Day-adjusted')]:
        s = sub.loc[sub.method.eq(method)]
        bars = b.barh(np.arange(2, -1, -1) + dy, s.mae_pp, height=.28, color=color, label=label)
        b.bar_label(bars, fmt='%.2f', padding=4, fontsize=9, color=color)
    b.set_xlim(0, 10)
    b.set_ylim(-.56, 2.86)
    b.set_yticks([2, 1, 0], [f'{t}\nn={n}' for t, n in
                  zip(['Jan ’17–Nov ’26', 'Dec ’17–’25', 'Jan–Nov ’26'], s.n)], fontsize=9)
    b.set_xlabel('Percentage points', labelpad=7, fontsize=9)
    b.legend(loc='upper center', ncol=2, frameon=False, fontsize=8.5, handlelength=1.2)
    fig.text(.036, .074, 'Projection holds growth per workday constant. Both Decembers have 24 workdays under the calendar rule.',
             fontsize=9)
    fig.text(.036, .027, 'Korea Customs Service via trade-stat, 18 Dec 2026 archive. Historical subtotals and full months include revisions.',
             fontsize=8.5, color='#4c647d')
    fig.savefig('charts/exports.png', facecolor='white')
    plt.close(fig)


def readout(d, stress, z, errors):
    """Create text fragments for the coordinating report from the same data."""
    all_err = errors.loc[errors.months.str.startswith('2017') & errors.days.eq('D20')]
    all_kcs = all_err.loc[all_err.endpoint.eq('KCS revised')].set_index('method')
    latest = errors.loc[errors.months.eq('Jan to Nov 2026') & errors.endpoint.eq('KCS revised')
                        & errors.days.eq('D20') & errors.method.eq('bridge')].iloc[0]
    first = all_err.loc[all_err.endpoint.eq('C03 first proxy') & all_err.method.eq('bridge')].iloc[0]
    count = int(all_kcs.loc['bridge', 'n'])
    pace = d.loc['2026-12', 'D10_bridge']
    last = d.loc['2026-11', 'M_yoy']
    headline = (f"Korea’s 1–20 Dec exports need +{stress['hold']:.1f}% y/y to hold the "
                f"+{pace:.1f}% daily growth rate of 1–10 Dec. Calendar adjustment cut the "
                f"mean absolute miss vs the full month from {all_kcs.loc['yoy','mae_pp']:.2f} "
                f"to {all_kcs.loc['bridge','mae_pp']:.2f} pp over Jan 2017–Nov 2026.")
    caveat = (f"Revised subtotals. The adjusted 1–20 estimate averaged {latest.bias_pp:+.2f} pp "
              f"vs the full month in Jan–Nov 2026 (n={latest.n}). December flash pending.")
    digest = dict(topic='Korea December exports', headline=headline, n=count, caveat=caveat,
                  assets=['USDKRW', 'KOSPI'], as_of=str(CUT.date()))
    (CACHE / 'digest.json').write_text(json.dumps(digest, ensure_ascii=False, indent=2) + '\n')

    def med(g, h='d5'):
        return f"{g[h].median():+.2f}% ({g[h].count()})"

    lines = []
    for asset in ('USDKRW', 'KOSPI'):
        for sign in ('beat', 'miss', 'flat'):
            g = z.loc[z.asset.eq(asset) & z.sign.eq(sign)]
            lines.append('| ' + asset + ' ' + sign + ' | ' +
                         ' | '.join(med(g, h) for h in ('d0', 'd1', 'd5')) + ' |')
    table = '\n'.join(lines)
    fx = z.loc[z.asset.eq('USDKRW')]
    beats = fx.loc[fx.sign.eq('beat')]
    ky = z.loc[z.asset.eq('KOSPI') & z.month.ge('2026-01')]
    assert ky.sign.eq('beat').all()
    section = f"""## 5. Korea exports · 21 Dec flash and 1 Jan full month at 08:00 Singapore, dates provisional

**+{stress['hold']:.1f}% y/y through 20 Dec would maintain the +{pace:.1f}% pace of 1–10 Dec.** Both first-ten-day periods had 8½ workdays. The 20-day print is pending. The 1 Jan time is provisional. With 15½ vs 16½ workdays through the 20th and 24 vs 24 for all December (half Saturdays), full-month y/y is estimated as `(100 + flash %) × 16.5 / 15.5 − 100`. A +{stress['nov']:.1f}% flash matches November’s revised +{last:.1f}%. No December poll verified by 18 Dec.

- **Price risk.** DDR5 16Gb spot on 18 Dec was {abs(stress['shock']) * 100:.1f}% below its 1–10 Dec mean (n={stress['early_n']} daily marks). Repricing all DRAM chips at that discount for 21–31 Dec alone, at November’s {stress['share'] * 100:.1f}% export weight, cuts the unchanged-pace scenario to +{stress['stressed']:.1f}% y/y. Contract pricing and mix limit read-through.
- **[Tracking error](code/exports_tracking.csv).** For days 1–20 vs the revised full month, raw and adjusted growth had {all_kcs.loc['yoy','mae_pp']:.2f} vs {all_kcs.loc['bridge','mae_pp']:.2f} pp MAE across Jan 2017–Nov 2026 (n={count}). Adjusted MAE was {first.mae_pp:.2f} pp vs C03 first-print proxies. The adjusted estimate averaged {abs(latest.bias_pp):.2f} pp below revised full months in Jan–Nov 2026 (n={latest.n}).

| Full print vs C03 forecast · Jan 2012–Dec 2026 releases | D0 | +1 | +5 |
|---|---:|---:|---:|
{table}

Median % (n) from last pre-release H.10 NY noon or KOSPI close to first observed mark after release, then one or five sessions beyond. One KOSPI +5 exceeded 13 calendar days and is listed separately. Only {fx.timing.eq('pre_release').sum()}/{len(fx)} forecasts were captured pre-release. On beats, median USDKRW to +5 was {med(beats.loc[beats.w.gt(0)])} after a five-session rise and {med(beats.loc[beats.w.lt(0)])} after a fall. All {len(ky)} Jan–Nov 2026 prints beat, yet KOSPI fell {ky.d5.lt(0).sum()} times to +5. Avoid chasing equities at the 4 Jan reopening, which also absorbs Korea CPI.

[Monthly bridge](code/exports_bridge.csv) · [Events](code/exports_reactions.csv) · [Quote quality](code/exports_responses.csv) · [Pre-event splits](code/exports_splits.csv) · [Seven nearest per asset at 18 Dec](code/exports_nearest.csv) · [Sources](code/exports_sources.csv)

![Korean export growth implied by the first 20 days and historical mean absolute errors](charts/exports.png)
"""
    (CACHE / 'section.md').write_text(section)
    (CACHE / 'wanted.md').write_text(
        '- **Korea exports** — Direct KCS and MOTIR flash vintages and official 21 Dec / 1 Jan timings, '
        'a dated December survey and DRAM contract realizations. FRED PCU334413334413 returned HTTP 503 '
        'and was unused. No corresponding CFTC TFF series for KRW or KOSPI.\n')


if __name__ == '__main__':
    events = inputs()
    months = bridge(events)
    stress = sensitivity(months)
    returns = reactions(events)
    errors = diagnostics(months, returns)
    chart(months, stress, errors)
    readout(months, stress, returns, errors)
