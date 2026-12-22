"""Korea USD exports, January release. Run from research/d08 after markets.py.

Public source locators informed by D05 exports, D06 t03 and C03 pre-captures.
Use original public files. Fit the monthly ratio in-sample on completed months.
No market observation, release actual or December survey enters that fit.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

from common import BRICK, NAVY, TEAL, chart, finish, fmt, price, publish, record, states, table
from markets import h10
from sources import CACHE, CODE, END, NY, WORK, verify

ID, HOME = '13', WORK / 't13'
CUT = pd.Timestamp('2026-12-21T22:00Z')
LIVE = pd.Period('2026-12', 'M')
SLOT = pd.Timestamp('2027-01-01T00:00Z')
SOURCES = CODE / 't13_sources.csv'


def inputs():
    verify()
    assert CUT.tz_convert(NY).tz_localize(None).normalize() == END
    HOME.mkdir(parents=True, exist_ok=True)
    src = pd.read_csv(SOURCES).set_index('file', verify_integrity=True)
    stamps = pd.to_datetime(src.as_of_utc, utc=True)
    assert stamps.le(CUT).all()

    def fetch(pair):
        name, r = pair
        u = urlsplit(r.url)
        assert (u.scheme, u.hostname) == ('https', 'raw.githubusercontent.com')
        assert re.fullmatch('[a-f0-9]{40}', u.path.split('/')[3])
        assert Path(name).name == name
        path = HOME / name
        if not path.exists():
            response = requests.get(r.url, timeout=90, allow_redirects=False,
                                    headers={'User-Agent': 'D08-public-research/1.0'})
            if response.status_code != 200:
                raise RuntimeError(f'{name} HTTP {response.status_code}')
            assert sha256(response.content).hexdigest() == r.sha256
            path.write_bytes(response.content)
        assert sha256(path.read_bytes()).hexdigest() == r.sha256, name

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(fetch, src.iterrows()))
    return stamps


def obj(name):
    return json.loads((HOME / name).read_bytes())


def save(d, name):
    d.set_axis(d.index.astype(str)).rename_axis('reference_month').reset_index().to_csv(
        CODE / f't13_{name}.csv', index=False, float_format='%.10g', date_format='%Y-%m-%d')


def customs():
    """KCS USD values in thousands. Convert to billions before applying ratios."""
    assert 'TOTAL: itemUsdAmt00' in (HOME / 'settings.yaml').read_text()
    assert 'return 0.5' in (HOME / 'workdays.txt').read_text()
    assert (HOME / 'workdays_override.yaml').read_text().strip().endswith('{}')
    q = pd.read_csv(HOME / 'tenday.csv', dtype={'yymm': str}).query("cnty == 'TOTAL'")
    v = q.pivot(index='yymm', columns='period', values='exp')
    first = q.pivot(index='yymm', columns='period', values='exp_first')
    assert first.at['202612', 'D20'] == v.at['202612', 'D20']
    assert first.at['202611', 'D20'] != v.at['202611', 'D20']
    assert first.D20.dropna().index[0] == '202611'
    metrics = obj('metrics.json')
    assert metrics['latest'] == {'ym': '202612', 'period': 'D20'}
    d = pd.DataFrame(index=pd.period_range('2016-01', LIVE, freq='M'))
    for key, alias in [('D10', 'ten'), ('D20', 'flash'), ('M', 'full')]:
        x = pd.DataFrame(metrics['tenday']['TOTAL'][key]).set_index('ym', verify_integrity=True)
        assert v[key].dropna().eq(x.v).all() and x.wd.gt(0).all()
        x.index = pd.to_datetime(x.index, format='%Y%m').to_period('M')
        d[alias + '_bn'] = x.v / 1e6
        d[alias + '_days'] = x.wd
    assert d.iloc[:-1].notna().all().all() and pd.isna(d.at[LIVE, 'full_bn'])
    # Half Saturdays, no Sundays, Christmas closed. Verify the same calendar last December.
    for month in (LIVE - 12, LIVE):
        days = pd.date_range(month.start_time, month.end_time, freq='D')
        wd = [(1, 1, 1, 1, 1, .5, 0)[day.weekday()] if day.day != 25 else 0 for day in days]
        assert sum(wd[:20]) == d.at[month, 'flash_days']
        if month == LIVE:
            d.at[month, 'full_days'] = sum(wd)
        assert sum(wd) == d.at[month, 'full_days'] == 24

    # Independent KCS archive supplies the December 2015 denominator.
    world = pd.read_csv(HOME / 'trade_kr.csv', parse_dates=['date']).query(
        "partner == 'WLD' and flow == 'exports' and product == 'TOTAL' and unit == 'USD thousand'")
    total = world.set_index('date', verify_integrity=True).value / 1e6
    total.index = total.index.to_period('M')
    dec = d.index[(d.index.month == 12) & (d.index < LIVE)]
    assert np.array_equal(total.loc[dec].values, d.loc[dec].full_bn.values)
    d['base_bn'] = d.full_bn.shift(12)
    d.loc['2016-12', 'base_bn'] = total.at[pd.Period('2015-12', 'M')]
    d['flash_yoy'] = 100 * d.flash_bn.pct_change(12, fill_method=None)
    d['full_yoy'] = 100 * (d.full_bn / d.base_bn - 1)
    d['late_to_early'] = ((d.full_bn - d.flash_bn) / (d.full_days - d.flash_days)
                          / (d.flash_bn / d.flash_days))
    d['raw_ratio'] = d.full_bn / d.flash_bn
    d['daily_ratio'] = d.raw_ratio * d.flash_days / d.full_days
    daily = d.flash_bn * d.full_days / d.flash_days
    # Same-month medians on the entire, completed panel. Fitted historical discrepancies only.
    d['ratio_n'] = d.daily_ratio.groupby(d.index.month).transform('count')
    d['ratio_fit'] = d.daily_ratio.groupby(d.index.month).transform('median')
    d['estimate_bn'] = daily * d.ratio_fit
    d['estimate'] = 100 * (d.estimate_bn / d.base_bn - 1)
    raw = d.raw_ratio.groupby(d.index.month).transform('median')
    d['unadjusted'] = 100 * (d.flash_bn * raw / d.base_bn - 1)
    d['last_year_shape'] = 100 * (daily / daily.shift(12) - 1)
    d['if_current_dec'] = 100 * (daily.at[LIVE] * d.daily_ratio / d.at[LIVE, 'base_bn'] - 1)
    assert d.at[LIVE, 'ratio_n'] == 10
    return d


def calendar(name, period, stamps):
    blob = obj(name)
    assert blob['timezone'] == 'Asia/Taipei'
    assert pd.Timestamp(blob['updated'], tz='Asia/Taipei') <= stamps[name]
    event = (period + 1).start_time
    rows = [r for r in blob['items'] if r['country'] == '韓國'
            and r['title'] == f'韓國{period.month}月出口年率' and r['date'] == str(event.date())]
    if not rows:
        assert max(r['date'] for r in blob['items']) < str(event.date())
        return 'outside calendar', np.nan
    r, = rows
    assert r['time'] == '08:00' and r['actual'].strip(' %') == '--'
    assert stamps[name] < event.tz_localize('UTC')
    q = r['forecast'].strip(' %')
    return r['id'], np.nan if q == '--' else float(q)


def current(d, stamps):
    """Two independent files contain an explicit release row and no current number."""
    code, q = calendar('cal.json', LIVE, stamps)
    assert code == 'capital:1193440' and np.isnan(q)
    joint = obj('global.json')
    assert pd.Timestamp(joint['fetched'], unit='s', tz='UTC') <= stamps['global.json']
    assert 'economic-calendar.tradingview.com' in (HOME / 'tv_server.txt').read_text()
    row, = [a for a in joint['events'] if a['id'] == '1001689719501']
    assert row['ticker'] == 'ECONOMICS:KREXPYY' and row['referencePeriod'] == 'Dec 2026'
    assert row['actual'] is row['forecast'] is None and pd.Timestamp(row['date']) == SLOT
    k = {r['date']: r['time'] for r in obj('krx.json')['events'] if r.get('tag') == 'KRX'}
    assert k['2026-12-30'] == '15:30' and k['2026-12-31'] == '' and k['2027-01-04'] == '10:00'
    latest = d.loc[LIVE]
    kcs, = [r for r in obj('fj21.json') if str(r['guid']) == '9902478']
    blob = {r['id']: r for r in obj('cn21.json')['items']}
    cn, chips = blob['1l0fbuz'], blob['1um8w6l']
    assert pd.Timestamp(cn['time']) == pd.Timestamp('2026-12-21T00:00Z')
    assert pd.Timestamp(kcs['published_at']) <= CUT and pd.Timestamp(chips['time']) <= CUT
    print_rate = float(re.search(r'exports rise ([\d.]+)% y/y from Dec 1-20', kcs['headline'])[1])
    assert print_rate == float(re.search(r'韩国12月出口20天同比增长([\d.]+)%', cn['title'])[1])
    assert round(latest.flash_yoy, 1) == print_rate
    share = float(re.search(r'芯片占比([\d.]+)%', chips['title'])[1])
    return share


def timed_quotes(d, stamps):
    """Blank actual, dated capture and commit before release. Prefer later eligible quote."""
    clock = pd.DataFrame(index=pd.period_range('2025-01', LIVE, freq='M'))
    clock['release'] = (clock.index + 1).to_timestamp()
    for name, stamp in stamps.items():
        if not name.startswith('pre'):
            continue
        when = pd.Timestamp(name[3:10] + '-01')
        p = when.to_period('M') - 1
        assert stamp < when.tz_localize('UTC') <= stamp + pd.Timedelta(days=1)
        if name.endswith('.xlsx'):
            x = pd.read_excel(HOME / name)
            rows = x.loc[x.COUNTRY.eq('KR') & x.EVENTS.eq('Exports YoY' + p.strftime('%b').upper())]
            r = rows.iloc[-1]
            assert pd.isna(r.ACTUAL)
            anchor = x.loc[:r.name].loc[x.COUNTRY.isna(), 'DATE'].iloc[-1]
            assert (when - pd.Timestamp(anchor)).days in (0, 1)
            quote = float(r.CONSENSUS.strip('%'))
            locator = f'Sheet1!F{r.name + 2}'
        elif name.endswith('.ics'):
            text = (HOME / name).read_text().replace('\n ', '')
            body, = [b for b in text.split('BEGIN:VEVENT') if f'韩国{p.month}月出口同比' in b
                     and f'DTSTART:{when:%Y%m%d}T080000' in b]
            assert '今值: --' in body and pd.Timestamp(re.search(r'DTSTAMP:(\S+)', body)[1]) <= stamp
            quote = float(re.search(r'预期: ([-\d.]+)%', body)[1])
            locator = re.search(r'UID:(\d+)', body)[1]
        else:
            r = obj(name)[176]
            assert r['iso'] == 'KR' and r['event'] == 'exports yoy aug'
            assert r['date'] == str(when.date()) and r['actual'] == ''
            quote, locator = float(r['consensus'].strip('%')), 'index 176'
        clock.loc[p, ['quote', 'source', 'locator', 'saved_utc']] = [quote, name, locator, stamp.isoformat()]
    for p in pd.period_range('2026-06', LIVE, freq='M'):
        early = 'cal.json' if p == LIVE else f'c21{p.start_time:%Y%m}.json'
        code, q = calendar(early, p, stamps)
        assert pd.isna(q) and stamps[early] <= pd.Timestamp(f'{p}-21T22:00Z')
        clock.loc[p, ['day21_file', 'day21_status']] = [early, 'blank' if code.startswith('capital:') else code]
        if p == LIVE:
            continue
        name = f'cal{p.start_time:%Y%m}.json'
        locator, quote = calendar(name, p, stamps)
        stamp = stamps[name]
        assert (p + 1).start_time.tz_localize('UTC') - pd.Timedelta(days=1) < stamp
        if pd.isna(quote):
            assert p == pd.Period('2026-07', 'M')
            clock.loc[p, ['source', 'locator']] = [name, locator + ' blank']
            continue
        if pd.notna(clock.at[p, 'quote']):
            assert pd.Timestamp(clock.at[p, 'saved_utc']) < stamp
            clock.loc[p, ['earlier', 'earlier_source']] = [clock.at[p, 'quote'], clock.at[p, 'source']]
        clock.loc[p, ['quote', 'source', 'locator', 'saved_utc']] = [
            quote, name, locator, stamp.isoformat()]
    assert clock.quote.count() == 22 and clock.loc['2026'].quote.count() == 10
    assert clock.day21_status.eq('blank').sum() == 5
    save(clock, 'quotes')
    return d.join(clock.drop(columns=['release']))


def outcomes(d):
    """First calendar line only. Wire reports for the recent months, including alternate polls."""
    assert 'GMT+08:00 (Singapore/Kuala Lumpur)' in (HOME / 'xau_method.txt').read_text()
    d['release'] = (d.index + 1).to_timestamp()
    x = pd.concat([pd.read_csv(HOME / f'xau{year}.csv', parse_dates=['Date']) for year in range(2017, 2027)])
    x = x.loc[x['Cur.'].eq('KRW') & x.Event.str.startswith('Exports (YoY)', na=False) & x.Date.dt.day.eq(1)]
    assert x.Date.is_unique and x.Time.eq('08:00').all()
    for r in x.itertuples():
        p = r.Date.to_period('M') - 1
        if p.month != 12 and p.year < 2025:
            continue
        assert r.Event.endswith(f'({p.start_time:%b})') and d.at[p, 'release'] == r.Date
        d.loc[p, ['actual', 'actual_file']] = [float(r.Actual.strip('%')), f'xau{r.Date.year}.csv']
        if pd.notna(r.Forecast):
            d.loc[p, 'calendar_archive'] = float(r.Forecast.strip('%'))
    for m, guid in enumerate(['9703344', '9743773', '9786523', '9831067', '9873591'], start=7):
        name = f'fx2026-{m+1:02d}.json' if m < 11 else 'fj01.json'
        p = pd.Period(f'2026-{m:02d}', 'M')
        news = obj(name)
        row, = [r for r in news if str(r['guid']) == guid]
        stamp = pd.Timestamp(row['published_at']).tz_convert('UTC')
        assert (stamp - (p + 1).start_time.tz_localize('UTC')).total_seconds() in range(60)
        assert 'exports' in row['headline'] and 'poll' in row['headline']
        value, poll = [float(s) for s in re.findall(r'([\d.]+)%', row['headline'])]
        d.loc[p, ['actual', 'actual_file', 'actual_id', 'wire_poll']] = [value, name, guid, poll]
        other = [r for r in news if 'Korean Exports Prelim Actual' in r['headline']]
        if other:
            r, = other
            check, alt = map(float, re.search(r'Actual ([\d.]+)% \(Forecast ([\d.]+)%', r['headline']).groups())
            assert check == value
            d.loc[p, ['alternate_wire', 'alternate_id']] = [alt, str(r['guid'])]
    # Report-day percentages can differ from the reconstructed subtotals.
    for m, guid in enumerate(['9686221', '9730338', '9771040', '9814038', 'qqdnpo'], start=7):
        if m < 11:
            r, = [x for x in obj(f'fd{m:02d}.json') if str(x['guid']) == guid]
            assert '1-20' in r['headline'] and 'exports' in r['headline']
            rate = float(re.search(r'([\d.]+)%', r['headline'])[1])
            pub = r['published_at']
        else:
            r, = [x for x in obj('nov23.json')['items'] if x['id'] == guid]
            rate = float(re.search(r'韩国11月出口20天同比\s*([\d.]+)%', r['title'])[1])
            pub = r['time']
        p = pd.Period(f'2026-{m:02d}', 'M')
        assert pd.Timestamp(pub).date() < d.at[p, 'release'].date()
        d.loc[p, ['flash_reported', 'flash_id', 'flash_time']] = [rate, guid, pub]
    # Reconstruct a subtotal from that rounded headline and last year's revised base.
    d['headline_fit'] = ((100 + d.flash_reported) * d.flash_bn.shift(12) * d.ratio_fit
                         * d.full_days / d.flash_days / d.base_bn - 100)
    d['benchmark'] = d.quote.combine_first(d.wire_poll).combine_first(d.calendar_archive)
    d['type'] = np.select([d.quote.notna(), d.wire_poll.notna(), d.calendar_archive.notna()],
                          ['pre-release', 'poll on release', 'calendar archive'], '')
    for name in ['estimate', 'benchmark', 'quote', 'unadjusted', 'last_year_shape', 'headline_fit']:
        d[name + '_err'] = d[name] - d.actual
    assert d.actual.count() == d.benchmark.count() == 32
    assert d.loc[LIVE, ['actual', 'benchmark']].isna().all()
    save(d.drop(columns=['ten_bn', 'flash_bn', 'full_bn', 'base_bn']), 'ratios')
    return d


def reactions(d):
    """Measure full-month releases, never the day-20 prints or their revisions."""
    text = (HOME / 'kr_curve.txt').read_text()
    assert '817Y002' in text and '010195000' in text
    ktb = pd.read_csv(HOME / 'rates.csv', index_col='date', parse_dates=['date']).ktb2.dropna()
    assert ktb.index[0] == pd.Timestamp('2021-03-10') and ktb.index[-1] == END
    # Direct leveraged-fund series only. Do not infer KRW from a dollar basket.
    tff = sorted(CACHE.glob('tff*.zip'))
    assert len(tff) == 17
    for file in tff:
        with ZipFile(file) as z:
            rows = z.read(z.namelist()[0]).splitlines()
        assert any(b'JAPANESE YEN' in r[:110] for r in rows)
        assert not any(re.search(rb'KOREA|KOSPI|\bWON\b|KRW|KRX', r[:110], re.I) for r in rows)
    dec = d.loc[(d.index.month == 12) & (d.index < LIVE)]
    pre = d[d.quote.notna()]
    assert len(dec) == 10 and len(pre) == 22
    results = {}
    for asset, name, px in [('USDKRW', 'H.10 noon NY', h10('KO')),
                            ('KOSPI', 'Seoul cash close', price('KOSPI'))]:
        hist = states(asset, px=px, y2=ktb, local=True)
        target = states(asset, y2=ktb).loc[END]
        if asset == 'USDKRW':
            assert np.allclose(price(asset).loc[:'2026-11-30'], px.loc[:'2026-11-30'])
        for group, sample, label in [('December', dec, '1 Jan releases, 2017–26'),
                                     ('Dated', pre, 'pre-release quotes, Feb 2025–Dec 2026')]:
            fields = ['release', 'actual', 'benchmark', 'type', 'estimate']
            x = sample[fields].rename(columns={'release': 'event'}).copy()
            x['month'] = x.index.astype(str)
            x = x.reset_index(drop=True)
            x['surprise_pp'] = (x.actual - x.benchmark).round(4)
            x['context'] = x.surprise_pp.map(lambda v: fmt(v, 1) + ' pp')
            # All releases occur at 00:00 UTC (08:00 Singapore), before either mark.
            times = pd.DatetimeIndex(x.event).tz_localize('UTC')
            hour, zone = (12, NY) if asset == 'USDKRW' else (15, 'Asia/Seoul')
            marks = (px.index + pd.Timedelta(hours=hour)).tz_localize(zone).tz_convert('UTC')
            i = marks.searchsorted(times)
            assert (i > 0).all() and (i + 5 < len(px)).all()
            assert ((marks[i-1] < times) & (marks[i] > times)).all()
            x = x.join(hist.iloc[i-1].reset_index(drop=True))
            x['entry'] = x.pre
            for h, key in [(0, 'D0'), (5, '+5')]:
                x[f'exit{h}'] = px.index[i+h]
                x[key] = 100 * (px.to_numpy()[i+h] / x.level - 1)
            assert (x.event - x.pre).dt.days.max() <= 8
            assert x.net.isna().all() and x.pctile.isna().all()
            long = (x.exit5 - x.exit0).dt.days.gt(13)
            assert x.loc[long, 'month'].tolist() == (
                ['2025-09'] if asset == 'KOSPI' and group == 'Dated' else [])
            x.loc[long, '+5'] = np.nan
            window = (f'{label}. Full-month USD exports at 08:00 Singapore. {name}, % from last observation '
                      'strictly before the release to first strictly after (D0) and five more observed sessions (+5). '
                      'Omit +5 when more than 13 calendar days past D0. Event labels give actual less calendar in pp. '
                      'The 2y control is KTB from Mar 2021. The provisional 21 Dec 2026 reference uses '
                      + ('the NY 17:00 indication.' if asset == 'USDKRW' else 'the Seoul cash close.'))
            record(ID, asset, x, target, ['D0', '+5'], window, label=f'{asset} · {label}')
            results[asset, group] = x
    return results


def scenarios(d):
    """Reprice 21–31 December at alternative per-day shipment rates."""
    now = d.loc[LIVE]
    dec = d[(d.index.month == 12) & (d.index < LIVE)]
    recent = d.loc[LIVE-12:LIVE-1]
    assert len(recent) == 12
    factor = now.flash_bn / now.flash_days * now.full_days
    rem = now.full_days - now.flash_days
    second = (now.flash_bn - now.ten_bn) / (now.flash_days - now.ten_days)
    cases = [
        ('Dec 2016–25 median, raw', dec.raw_ratio.median() * now.flash_bn, len(dec)),
        ('Dec 2016–25 median, per workday', now.estimate_bn, len(dec)),
        ('11–20 Dec 2026 pace through 31 Dec', now.flash_bn + rem * second, 1),
        ('Dec 2025–Nov 2026 median, per workday', recent.daily_ratio.median() * factor, len(recent)),
        ('Dec 2025 alone, per workday', dec.daily_ratio.iloc[-1] * factor, 1),
        ('Double Dec 2025', now.base_bn * 2, None)]
    z = pd.DataFrame(cases, columns=['case', 'bn', 'n']).set_index('case')
    z['growth'] = 100 * (z.bn / now.base_bn - 1)
    z['remaining'] = z.bn - now.flash_bn
    z['speed'] = z.remaining / rem
    z['pickup'] = 100 * (z.speed / (now.flash_bn / now.flash_days) - 1)
    assert np.isclose(z.growth.iloc[4], now.last_year_shape)
    assert np.isclose(dec.if_current_dec.median(), now.estimate)
    assert np.isclose(z.growth.iloc[0], now.unadjusted)
    assert z.pickup.iloc[-1] > (dec.late_to_early.max() - 1) * 100
    return z


def figure(dec, timed, s):
    """Left panel translates past December shipment profiles. Right panel shows actual errors."""
    fig, a = chart('Korea exports  /  How much needs to ship after 20 December?',
                   '1–20 Dec 2026 through month-end. Each dot applies one past December’s workday ratio to this year.',
                   height=4.9)
    a.set_position([.080, .245, .355, .475])
    b = fig.add_axes([.545, .245, .428, .475])
    a.set_title('Implied Dec 2026 growth, % y/y', pad=12, fontsize=10.2)
    a.grid(False)
    a.grid(axis='x')
    values = dec.if_current_dec.to_numpy()
    labels = dec.index.year
    y = np.arange(len(dec))
    a.scatter(values, y, s=36, color=TEAL, zorder=3)
    a.set_yticks(y, labels)
    a.set_ylim(-.7, len(y) - .3)
    a.set_xlim(78.7, 101.5)
    a.set_xticks([80, 85, 90, 95, 100])
    med = s.growth.iloc[1]
    a.axvline(med, ls='--', lw=1.15, color=NAVY)
    for x, k in zip(values, y):
        align = 'right' if x < med else 'left'
        a.annotate(f'{x:.1f}', xy=(x, k), xytext=((-6 if align == 'right' else 6), 0),
                   textcoords='offset points', ha=align, va='center', fontsize=8.3, color=TEAL)
    a.set_xlabel(f'Dashed line · median {med:.1f}% (n={len(dec)})', labelpad=8)
    b.set_title('Jan–Nov 2026 · estimate less print, pp', pad=12, fontsize=10.2)
    b.grid(axis='y')
    x = np.arange(len(timed))
    b.bar(x - .18, timed.estimate_err, width=.36, color=TEAL, label='Fitted ratio')
    b.bar(x + .18, timed.benchmark_err, width=.36, color=BRICK, label='Dated forecast')
    b.axhline(0, color=NAVY, lw=.85)
    b.set_xticks(x, timed.index.strftime('%b'), fontsize=8)
    b.set_yticks(np.arange(-20, 6, 5))
    b.set_ylim(-25, 7)
    b.legend(loc='lower left', fontsize=8.2)
    b.set_xlabel(f'Pre-release quotes (n={len(timed)}) · July unavailable', labelpad=8)
    finish(fig, ID, 'Korea Customs via trade-stat, XAU, FinancialJuice and archived calendars. Historical ratios use revised dollars and include the month being fitted. The December 2026 forecast field was blank on 21 Dec NY.')


def summary(g):
    n = len(g)
    assert g[['estimate_err', 'benchmark_err']].notna().all().all()
    return [n, fmt(g.estimate_err.abs().mean(), 2, False), fmt(g.benchmark_err.abs().mean(), 2, False),
            f'{g.estimate_err.lt(0).sum()} / {g.benchmark_err.lt(0).sum()}']


def cell(g):
    return ' / '.join(f'{fmt(g[k].median())}% ({g[k].count()})' if g[k].count() else '— (0)'
                      for k in ['D0', '+5'])


def note(d, s, panels, share):
    now = d.loc[LIVE]
    dec = d.loc[(d.index.month == 12) & (d.index < LIVE)]
    matched = d[d.quote.notna()]
    year = matched.loc['2026']
    recent = d[d.flash_reported.notna()]
    archive = dec.loc[:'2024-12']
    bands = dec.if_current_dec.quantile([.25, .75])
    screen = table(['Rule applied to 1–20 Dec', 'n', 'Full USD bn', 'y/y %', '21–31 Dec USD bn',
                    'USD bn per day left', 'vs 1–20 daily %'],
                   [[label, '—' if pd.isna(x.n) else int(x.n), f'{x.bn:.2f}', fmt(x.growth, 1),
                     f'{x.remaining:.2f}', f'{x.speed:.3f}', fmt(x.pickup, 1)] for label, x in s.iterrows()])
    rows = []
    for label, sample in [('Dec 2016–25 · nine late archives', dec),
                          ('Dec 2016–24 · archive only', archive),
                          ('Jan 2025–Nov 2026 · pre-release only', matched),
                          ('Jan–Nov 2026 · pre-release only', year),
                          ('Jul–Nov 2026 · incl. July report-day poll', recent)]:
        rows.append([label, *summary(sample), fmt(sample.estimate_err.mean(), 2), fmt(sample.benchmark_err.mean(), 2)])
    errors = table(['Reference months', 'n', 'Ratio MAE', 'Forecast MAE', 'Below print, ratio / forecast',
                    'Ratio bias', 'Forecast bias'], rows)
    events = []
    for (asset, key), g in panels.items():
        for split, mask in [('All', g.pre.notna()), ('Beat', g.surprise_pp.gt(0)),
                            ('Miss', g.surprise_pp.lt(0)), ('In line', g.surprise_pp.eq(0)),
                            ('Above 50d', g.ma50.eq(1)), ('At/below 50d', g.ma50.eq(0))]:
            events.append([asset, key, split, cell(g[mask])])
    paths = table(['Asset', 'Sample', 'Condition', 'Median D0 / +5 % (n)'], events)
    decrows = table(['Dec', 'Days 1–20 / full', 'Raw ratio', 'Daily ratio', 'Implied 2026 y/y %',
                     'Fitted y/y %', 'Forecast %', 'Print %', 'Miss, ratio / forecast pp'],
                    [[m.year, f'{r.flash_days:g} / {r.full_days:g}', f'{r.raw_ratio:.4f}', f'{r.daily_ratio:.4f}',
                      fmt(r.if_current_dec, 1), fmt(r.estimate, 1), fmt(r.benchmark, 1), fmt(r.actual, 1),
                      f'{fmt(r.estimate_err, 1)} / {fmt(r.benchmark_err, 1)}'] for m, r in dec.iterrows()])
    spot = table(['2026 month', 'Ratio %', 'Pre-release %', 'Wire poll %', 'Other wire %',
                  'Print %', 'Miss, ratio / pre pp'],
                 [[p.strftime('%b'), fmt(r.estimate, 1), fmt(r.quote, 1), fmt(r.wire_poll, 1),
                   fmt(r.alternate_wire, 1), fmt(r.actual, 1),
                   f'{fmt(r.estimate_err, 1)} / {fmt(r.quote_err, 1)}']
                  for p, r in d.loc['2026-01':'2026-11'].iterrows()])
    original = table(['2026 month', 'Flash on day %', 'Revised %', 'Fitted from flash %', 'Full print %'],
                     [[p.strftime('%b'), fmt(r.flash_reported, 1), fmt(r.flash_yoy, 1), fmt(r.headline_fit, 1),
                       fmt(r.actual, 1)] for p, r in recent.iterrows()])
    text = f"""# Korea · Converting the first 20 days into a December estimate

[Scan](../stands_out.md) · [Monthly calculations](t13_ratios.csv) · [Forecast timing](t13_quotes.csv) · [Sources](t13_sources.csv) · [Pre-release markets](t13_states.md)

## What has to ship in the last 11 calendar days?

Korea Customs via trade-stat reported USD {now.flash_bn:.3f}bn for 1–20 Dec 2026, {fmt(now.flash_yoy, 1)}% y/y. Wallstreetcn ID 1l0fbuz and FinancialJuice ID 9902478 agree on 21 Dec at 08:00 Singapore. Sina Finance ID 1um8w6l puts chips at {share:.1f}% of the subtotal, a reason the mix could overwhelm an old seasonal pattern. The USD series measures nominal shipments. It cannot separate prices from units or time FX conversions.

- Divide each 2016–25 December total by its days 1–20 subtotal, then multiply by early workdays divided by full workdays. The median ratio of full-month to early daily shipments is **{now.ratio_fit:.4f}**. Apply it to USD {now.flash_bn:.3f}bn × {now.full_days:g} / {now.flash_days:g}. Use USD {now.base_bn:.3f}bn in Dec 2025 as the y/y base. The unadjusted alternative uses the median gross ratio of {dec.raw_ratio.median():.4f}.
- The archive counts half Saturdays and excludes Sundays and Korean holidays. Assume 25 Dec is the only public holiday this December. There are {now.flash_days:g} vs {dec.flash_days.iloc[-1]:g} workdays in the first 20 days and {now.full_days:g} vs {dec.full_days.iloc[-1]:g} in the full month. For {now.full_days-now.flash_days:g} remaining workdays, merely repeating the 11–20 Dec pace gives {fmt(s.growth.iloc[2], 1)}%.
- The ten historical profiles imply {fmt(dec.if_current_dec.min(), 1)}% to {fmt(dec.if_current_dec.max(), 1)}%, middle half {fmt(bands.iloc[0], 1)}% to {fmt(bands.iloc[1], 1)}%. These are scenarios. Repeating last December’s unusually strong finish gives the **top** of that range. Late daily shipments then ran {fmt(100*(dec.late_to_early.iloc[-1]-1), 1)}% above the first 20 days. Doubling y/y would take {fmt(s.pickup.iloc[-1], 1)}% this year. The recent export mix creates upside risk to the December median.

{screen}

**Mechanism.** Working-day composition explains part of the gap between headline and daily growth. Late shipments could reflect year-end invoicing, but the seasonal story is unknown. See the workday source in [receipts](t13_sources.csv).

## How far off were the ratio and consensus?

Errors in percentage points are estimate minus first reported growth. MAE is the mean absolute error. Use each calendar month’s full-sample median ratio across completed observations from Jan 2016 to Nov 2026. Each historical month enters its own median. These are descriptive fits to revised subtotals. The consensus can include information that arrived after the subtotal. A direct accuracy contest would overstate comparability.

{errors}

{decrows}

Korea Customs via Asia-vitals supplies the December 2015 base. All ten later December totals agree with trade-stat. First releases use the archived Investing calendar via XAU at 08:00 Singapore on the next month’s first day through June 2026 reference months, then the first FinancialJuice poll reports. For 2016–24 Decembers use XAU’s retrospective forecast field. For Dec 2025 use the pre-release 8.0% calendar quote. XAU’s 8.3% forecast field for that month illustrates vendor differences.

{spot}

- Take the last eligible pre-release quote among the retrieved files. Each has a blank actual and a commit in the day before the scheduled release. Trading Economics workbooks, Obeya calendars and a Trading Economics snapshot were located using [C03](https://github.com/mayank201181/Claudemacrotrades/tree/9d8052a742960f610468e3fbab950ae261984177/research/c03). The workbook uses its consensus column. Capital Futures via finnews24hr supplies June–November 2026 except July. The Aug Capital reading of 62.9% follows an earlier 62.6% capture.
- July’s 59.0% poll comes from a headline **after** publication. Keep it out of all timed comparisons. On 1 Dec, FinancialJuice ID 9873591 reported a 96.8% poll, matching the preceding 07:57 Singapore Capital capture. ID 9873589 gave 99.4% in a separate series. Both refer to November exports. Neither is the January consensus.
- For **1 Jan 2027 at 08:00 Singapore**, Capital ID 1193440 and TradingView ID 1001689719501 have empty forecasts at the 21 Dec NY cutoff. Treat the time as a calendar indication. On the 21st of each June–November 2026 reference month at 22:00 UTC, four Capital slots were blank and two were beyond its coverage. Today's absence therefore carries little information.
- Trade-stat retains first subtotal dollars only from Nov 2026. For July–November, apply the reported day-20 growth to the prior year’s revised subtotal, then apply the same fitted daily ratios. Mean absolute error is {recent.headline_fit_err.abs().mean():.2f} pp vs {recent.estimate_err.abs().mean():.2f} pp with revised subtotals (n={len(recent)}). The reconstructed amounts inherit rounding and base revisions.

{original}

## What followed the monthly print?

Use the last H.10 noon New York fixing or KOSPI cash close before the first-day release to the next observed mark (D0), then five further observations (+5), both from the same entry. The series can span holidays and other news. December covers the 1 Jan 2017–26 releases. Dated covers pre-release quotes from Feb 2025 through Dec 2026, including the 1 Jan 2026 release. Samples overlap. The Sep 2025 KOSPI reference month has a 14-day D0 to +5 interval, so its +5 is omitted. The 2y control is the Korean Treasury benchmark from Mar 2021. No directly matching TFF series was found. The provisional FX reference uses December indicative NY closes after a noon-fix history.

{paths}

The [KRX calendar archive](t13_sources.csv) puts the last 2026 cash close on 30 Dec and reopening on 4 Jan at 10:00 Seoul. A position carried into the release also carries that gap. The [split and neighbour tables](t13_states.md) use the 21 Dec snapshot, which can change before the print.
"""
    (CODE / 't13_evidence.md').write_text(text)


def main():
    stamps = inputs()
    d = customs()
    chips = current(d, stamps)
    d = outcomes(timed_quotes(d, stamps))
    panels = reactions(d)
    scenarios_now = scenarios(d)
    note(d, scenarios_now, panels, chips)
    live = d.loc[LIVE]
    dec = d[(d.index.month == 12) & (d.index < LIVE)]
    timed = d.loc['2026'].dropna(subset=['quote'])
    dated = d[d.quote.notna()]
    figure(dec, timed, scenarios_now)
    fx = panels['USDKRW', 'Dated']
    beats = fx[fx.surprise_pp.gt(0)]
    below, above = fx[fx.ma50.eq(0)], fx[fx.ma50.eq(1)]
    assert len(timed) == 10 and timed.quote_err.lt(0).all()
    assert timed.estimate_err.lt(0).sum() == 8 and len(beats) == 18
    assert round(dec.estimate_err.abs().mean(), 2) == 1.88 and round(dec.benchmark_err.abs().mean(), 2) == 2.75
    t = table(['Full-month reference', 'n', 'Ratio MAE, pp', 'Forecast MAE, pp', 'Too low, ratio / forecast'],
              [['Dec 2016–25¹', *summary(dec)], ['Jan 2025–Nov 2026²', *summary(dated)],
               ['Jan–Nov 2026²', *summary(timed)]])
    body = f"""**{fmt(live.estimate, 1)}% y/y, USD {live.estimate_bn:.1f}bn for 1–31 Dec.** Capital and TradingView showed no December consensus by 21 Dec NY. Take 1–20 Dec’s USD {live.flash_bn:.2f}bn ({fmt(live.flash_yoy, 1)}% y/y) × 24 / 15.5 workdays × {live.ratio_fit:.4f}, the 2016–25 December median ratio of full-month to early daily shipments. Holding the 11–20 Dec pace gives {fmt(scenarios_now.growth.iloc[2], 1)}%. Using the Dec 2025–Nov 2026 median gives {fmt(scenarios_now.growth.iloc[3], 1)}%.

{t}

¹ Nine retrospective forecasts. ² Pre-release quotes only, July 2026 missing. All ten 2026 quotes undershot. Samples overlap. Errors use first reported growth and a ratio fitted to revised subtotals.

**Skip the outright KRW long.** Even on beats, USDKRW’s median move from the last pre-release H.10 noon NY fix to the first after was {fmt(beats.D0.median())}% (n={len(beats)}). Across dated quotes, below or at the 50-day mean it was {fmt(below.D0.median())}% (n={len(below)}) vs {fmt(above.D0.median())}% above (n={len(above)}). Reassess if the poll lands below {fmt(dec.if_current_dec.min(), 1)}%, the low of the ten profiles, and the 11–20 Dec pace holds.

**Mechanism.** Extra late-month workdays lift the implied total. The seasonal story beyond that is unknown. [Forecasts, workdays and holiday gap](code/t13_evidence.md)"""
    publish(ID, 'Korea exports · 1 Jan at 08:00 SGT', body,
            f'Korea’s 1–20 Dec flash of {fmt(live.flash_yoy, 1)}% y/y implies {fmt(live.estimate, 1)}% for 1–31 Dec on 2016–25 December workday ratios. All ten dated Jan–Nov 2026 forecasts undershot.',
            len(dec), 'No December poll located. July 2026 lacks a pre-release quote. Historical ratios use revised data.',
            ['USDKRW', 'KOSPI'],
            ['Korea · Direct KCS and MOTIR flash vintages, a dated poll for full December and its panel size. '
             'Agency portals and Reuters are outside the allowlist. Capital and TradingView show blank forecast fields.'])


if __name__ == '__main__':
    main()
