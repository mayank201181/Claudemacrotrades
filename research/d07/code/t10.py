"""Reconstruct November Asian releases. Run python code/t10.py after shared market files.

All past model errors describe one fit per economy through October. The old calendar's
forecast fields have no guaranteed timestamp. Separate prior-weekday snapshots provide
a dated comparison. Only price input SOX uses daily marks. No market response study.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import requests

from common import (BRICK, CODE, END, NAVY, TEAL, WORK, chart, finish, fmt,
                    price, publish, table)
from sources import NY, verify

TOPIC = '10'
HOME = WORK / 't10'
REF = pd.Period('2026-11', freq='M')
CUT = pd.Timestamp('2026-12-18 22:00Z')
BEFORE_MY = pd.Timestamp('2026-12-17 22:00Z')
SOURCES = CODE / 't10_sources.csv'


def load():
    """Use only pinned public objects and the shared, normalized SOX history."""
    verify()
    assert END == CUT.tz_convert(NY).tz_localize(None).normalize()
    HOME.mkdir(exist_ok=True, parents=True)
    manifest = pd.read_csv(SOURCES).set_index('file', verify_integrity=True)
    assert manifest.url.is_unique
    stamps = pd.to_datetime(manifest.as_of_utc, utc=True, format='mixed')
    assert (stamps <= CUT).all()
    markets = pd.read_csv(CODE / 'market_sources.csv').set_index('file')

    def fetch(name):
        assert Path(name).name == name
        row = manifest.loc[name]
        if name == 'SOX.json':
            for key in ('url', 'sha256'):
                assert row[key] == markets.at[name, key]
            return
        url = urlsplit(row.url)
        assert url.scheme == 'https' and url.hostname == 'raw.githubusercontent.com'
        assert re.fullmatch('[a-f0-9]{40}', url.path.split('/')[3])
        dest = HOME / name
        if not dest.exists():
            r = requests.get(row.url, timeout=90, allow_redirects=False,
                             headers={'User-Agent': 'D07-public-research/1.0'})
            if r.status_code != 200:
                raise RuntimeError(f'{name} HTTP {r.status_code}')
            assert sha256(r.content).hexdigest() == row.sha256
            dest.write_bytes(r.content)
        assert sha256(dest.read_bytes()).hexdigest() == row.sha256, name

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(fetch, manifest.index))
    return stamps


def obj(name):
    return json.loads((HOME / name).read_bytes())


def save(d, name):
    monthly = d.set_axis(d.index.astype(str)).rename_axis('reference_month').reset_index()
    monthly.to_csv(CODE / f't10_{name}.csv', index=False, float_format='%.10g', date_format='%Y-%m-%d',
                   lineterminator='\n')


def xau(name):
    """Resolve reference months from labels. The January 2026 orders release was in March."""
    d = pd.read_csv(HOME / name, parse_dates=['Date'])
    d = d.loc[d['Cur.'].isin(['TWD', 'MYR'])].copy()
    keys = [('TW', 'TWD', 'Export Orders (YoY)'), ('EX', 'TWD', 'Exports (YoY)'),
            ('MY', 'MYR', 'CPI (YoY)')]
    d['kind'] = np.select([d['Cur.'].eq(cc) & d.Event.str.contains(label, regex=False)
                           for key, cc, label in keys], [key for key, cc, label in keys], '')
    d = d.loc[d.kind.ne('')].copy()
    month = d.Event.str.extract(r'\(([A-Z][a-z]+)\)', expand=False)
    index = pd.to_datetime(d.Date.dt.year.astype(str) + '-' + month, format='%Y-%b').dt.to_period('M')
    d['ref'] = index.where(index < d.Date.dt.to_period('M'), index - 12)
    d['source'] = name
    for k in ['Actual', 'Forecast']:
        d[k] = d[k].str.strip(' %').astype(float)
    return d[['kind', 'ref', 'Date', 'Time', 'Actual', 'Forecast', 'source']]


def capital(name, title):
    d = obj(name)
    assert d['timezone'] == 'Asia/Taipei'
    row, = [a for a in d['items'] if a['country'] == '臺灣' and a['title'].endswith(title)]
    assert row['time'] == '16:00'
    return row


def cap_history(name, title):
    r = capital(name, title)
    rows = []
    for a in [r, *r['history']]:
        day = a['date'] if a is r else '2026-' + a['date'].replace('/', '-')
        t = pd.Timestamp(day)
        actual, forecast = [a[x].strip(' %') for x in ('actual', 'forecast')]
        rows.append([t.to_period('M') - 1, t, '16:00', actual, forecast, name])
    d = pd.DataFrame(rows, columns=['ref', 'Date', 'Time', 'Actual', 'Forecast', 'source'])
    return d.replace('--', np.nan).astype({'Actual': float, 'Forecast': float}).set_index('ref').sort_index()


def history():
    assert 'GMT+08:00 (Singapore/Kuala Lumpur)' in (HOME / 'xau_method.py').read_text()
    data = pd.concat([xau(f'xau{y}.csv') for y in [*range(2017, 2026), '']], ignore_index=True)
    out = {key: g.set_index('ref', verify_integrity=True).sort_index().drop(columns='kind')
           for key, g in data.groupby('kind')}
    for key, capfile, title, start in [
            ('TW', 'finnews-cal.json', '外銷訂單年率', '2026-05'),
            ('EX', 'trad12.json', '月出口年率', '2026-07')]:
        cap = cap_history(capfile, title)
        prev = out[key]
        overlap = prev.dropna(subset=['Actual']).index.intersection(cap.index)
        assert len(overlap) and prev.loc[overlap, 'Actual'].eq(cap.loc[overlap, 'Actual']).all()
        assert prev.loc[overlap, 'Date'].eq(cap.loc[overlap, 'Date']).all()
        series = pd.concat([prev.loc[prev.index < start], cap.loc[start:]]).sort_index()
        assert series.index.equals(pd.period_range('2016-12', REF, freq='M'))
        out[key] = series
    assert out['TW'].Time.eq('16:00').all()
    assert out['TW'].loc[REF, ['Actual', 'Forecast']].isna().all()
    assert out['EX'].Date.lt(out['TW'].Date).all()
    assert out['TW'].Date.lt(CUT.tz_localize(None)).sum() == len(out['TW']) - 1
    assert out['MY'].loc['2022-02':, 'Time'].eq('12:00').all()
    return out


def prior(d, key, stamps):
    """Audit all available 2026 scheduled releases through the last vintage for each feed."""
    d['prior_forecast'] = np.nan
    for month, r in d.loc[(d.release_date.dt.year == 2026) & (d.index < REF)].iterrows():
        event = r.release_date
        last = (event - pd.offsets.BDay() + pd.Timedelta(hours=17)).tz_localize(NY).tz_convert('UTC')
        if key == 'TW' and month >= pd.Period('2026-05', freq='M'):
            name = f'cap_{event:%Y%m%d}_prior.json'
            item = capital(name, '外銷訂單年率')
            assert item['date'] == str(event.date()) and item['actual'].strip(' %') == '--'
            assert item['actual_released']  # Set even for future dates with blank actuals.
            fc = item['forecast'].strip(' %')
            quote = np.nan if fc == '--' else float(fc)
            late = f'cap_{event:%Y%m%d}_last.json'
            check = capital(late, '外銷訂單年率')
            assert check['date'] == item['date'] and check['actual'].strip(' %') == '--'
            assert check['actual_released']
            bound = (event + pd.Timedelta(hours=15, minutes=59)).tz_localize('Asia/Taipei')
            assert bound - pd.Timedelta(hours=16) < stamps[late] <= bound
            posted = pd.Timestamp(obj(late)['updated'], tz='Asia/Taipei')
            assert posted <= stamps[late]
            d.loc[month, ['late_file', 'late_saved_utc']] = [late, stamps[late].isoformat()]
            value = check['forecast'].strip(' %')
            d.at[month, 'late_forecast'] = np.nan if value == '--' else float(value)
        else:
            name = 'xau.csv' if event == pd.Timestamp('2026-07-17') else f'xau_{event:%Y%m%d}_prior.csv'
            z = xau(name)
            z = z[(z.kind == key) & (z.ref == month) & (z.Date == event)]
            if z.empty:
                assert key == 'MY' and event == pd.Timestamp('2026-04-17')
                quote = np.nan
            else:
                assert len(z) == 1 and z.Actual.isna().all()
                quote = z.Forecast.item()
        assert stamps[name] <= last
        d.loc[month, ['prior_file', 'prior_saved_utc', 'prior_cut_utc']] = [
            name, stamps[name].isoformat(), last.isoformat()]
        d.at[month, 'prior_forecast'] = quote


def ols(d, inputs, target):
    """One descriptive monthly fit through October, excluding November from estimation."""
    design = np.column_stack([np.ones(len(d)), d[inputs].to_numpy(dtype=float)])
    y = d[target].to_numpy()
    assert d.index[-1] == REF and d.index[-2] == REF - 1
    assert np.isfinite(design).all() and np.isfinite(y[:-1]).all() and np.isnan(y[-1])
    beta, _, rank, _ = np.linalg.lstsq(design[:-1], y[:-1], rcond=None)
    assert rank == len(inputs) + 1
    return design @ beta, dict(zip(['intercept', *inputs], beta))


def guides(d):
    """Ministry ranges reported by CNA. Each source predates its target report."""
    for period, file in [('2026-09', 'cna20260922-0.html'), ('2026-10', 'cna20261020-0.html'),
                         ('2026-11', 'cna20261120-1.html')]:
        text = re.sub('<[^>]+>', '', (HOME / file).read_text())
        stamp = pd.Timestamp(re.search(r'^date: (.*)$', text, re.M)[1])
        p = pd.Period(period, freq='M')
        assert stamp.tz_convert('Asia/Taipei').date() < d.at[p, 'release_date'].date()
        hit = re.search(fr'{p.month}月外銷訂單.{{0,24}}?(\d{{4}})億至(\d{{4}})億美元，年增'
                        r'([\d.]+)%至([\d.]+)%', text)
        assert hit, period
        lo, hi, a, b = map(float, hit.groups())
        d.loc[p, ['guidance_date', 'low_usd_bn', 'high_usd_bn', 'low_yoy', 'high_yoy']] = [
            str(stamp.date()), lo / 10, hi / 10, a, b]
    assert d.at[REF, 'low_yoy'] == 57.6 and d.at[REF, 'high_yoy'] == 62.7


def taiwan(data, stamps):
    tw, ex = data['TW'], data['EX']
    # Parse archived content only. No execution of the brief or linked resources.
    brief = (HOME / 'ising2026-12-17.js').read_text().strip()
    b = json.loads(brief.removeprefix('window.BRIEF=').rstrip(';'))
    release, = [a for a in b['events'] if a['title'] == '外銷訂單（11月）']
    assert release['region'] == 'TW' and 'MetaI_D=207' in release['url']
    assert release['time'] == '16:00' and release['date'] == str(tw.at[REF, 'Date'].date()) == '2026-12-22'
    assert obj('finnews-cal.json')['updated'] == '2026-12-19 03:53:42'
    slot = capital('finnews-cal.json', '外銷訂單年率')
    assert slot['actual_released'] and slot['previous'].strip(' %') == '78.3'
    assert slot['history_checked_at'].startswith('2026-12-13')
    d = pd.DataFrame({'release_date': tw.Date, 'release_sgt': tw.Time, 'actual': tw.Actual,
                      'calendar_forecast': tw.Forecast, 'calendar_file': tw.source,
                      'lag_orders': tw.Actual.shift(1), 'exports_date': ex.Date,
                      'exports': ex.Actual, 'exports_file': ex.source})
    ko = pd.read_csv(HOME / 'tenday.csv', dtype={'yymm': str})
    ko = ko[(ko.cnty == 'TOTAL') & (ko.period == 'D20')].copy()
    ko.index = pd.to_datetime(ko.yymm, format='%Y%m').dt.to_period('M')
    assert ko.index.equals(pd.period_range('2016-01', REF, freq='M'))
    d['korea_20d'] = 100 * ko.exp.pct_change(12, fill_method=None)
    headline, = [x for x in obj('cn2026-11-23.json')['items'] if x['id'] == 'qqdnpo']
    assert headline['time'].startswith('2026-11-23T08:00') and headline['source'] == '华尔街见闻'
    first = float(re.search(r'韩国11月出口20天同比\s*([\d.]+)%', headline['title'])[1])
    assert first == round(d.at[REF, 'korea_20d'], 1) == 101.5
    assert ko.at[REF, 'exp_first'] != ko.at[REF, 'exp']
    s = price('SOX').rename('close').to_frame()
    s['day'] = s.index
    last = s.groupby(s.index.to_period('M')).last()
    d['sox_start'], d['sox_end'] = last.day.shift(12), last.day
    d['sox_yoy'] = 100 * last.close.pct_change(12, fill_method=None)
    assert d.sox_end.lt(d.release_date).all() and d.sox_end.dt.to_period('M').eq(d.index).all()
    # Use the calendar observations for model and scoring. Later official data can differ.
    series = obj('between.json')['series']
    def official(key):
        v = pd.DataFrame(series[key]['points'], columns=['date', 'value'])
        v.index = pd.to_datetime(v.date).dt.to_period('M')
        return v.value
    d['moea_later'] = official('tw_orders_yoy')
    d['mof_later'] = official('tw_exports').pct_change(12, fill_method=None) * 100
    assert d.at[REF, 'exports'] == round(d.at[REF, 'mof_later'], 1) == 44.8
    assert d.at[REF, 'lag_orders'] == round(d.at[REF - 1, 'moea_later'], 1) == 78.3
    d = d.loc['2017-01':].copy()
    prior(d, 'TW', stamps)
    guides(d)
    drivers = ['exports', 'korea_20d', 'sox_yoy']
    d['model'], beta = ols(d, ['lag_orders', *drivers], 'actual')
    d['without_lag'], _ = ols(d, drivers, 'actual')
    assert d.index[-1] == REF and len(d) == 119
    return d, beta


def malaysia(data, stamps):
    """Fit monthly CPI through Oct on the Dec 17 vintage, then compound to a y/y rate."""
    inputs = ['fuelprice.csv', 'basket17.parquet', 'cpi_headline.csv', 'cpi_headline_inflation.csv']
    assert stamps.loc[inputs].le(BEFORE_MY).all()
    assert obj('rel_mypre.json')['latest_month'] == '2026-10-01'
    assert obj('rel_mypre.json')['dosm_next_update'].startswith('2026-12-18')

    def overall(file):
        z = pd.read_csv(HOME / file, parse_dates=['date'])
        z = z[z.division.eq('overall')].set_index('date')
        z.index = z.index.to_period('M')
        assert z.index[-1] == REF - 1 and z.index.is_unique
        return z

    cpi = overall('cpi_headline.csv')['index']
    rate = overall('cpi_headline_inflation.csv').inflation_yoy
    fuel = pd.read_csv(HOME / 'fuelprice.csv', parse_dates=['date'])
    pump = fuel[fuel.series_type.eq('level')].set_index('date').sort_index()
    daily = pump[['ron97', 'ron95_budi95']].asfreq('D', method='ffill')
    daily = daily.loc[:REF.end_time]
    assert daily.index[-1].day == 30 and daily.ron97.notna().all()
    avg = daily.groupby(daily.index.to_period('M')).mean()
    p = pd.read_parquet(HOME / 'basket17.parquet')
    p = p[p.level.eq('state') & p.area.eq('Selangor')].copy()
    p['month'] = pd.to_datetime(p.month).dt.to_period('M')
    p = p[p.month <= REF]
    medians = p.pivot(index='month', columns='item_code', values='price').astype(float)
    assert medians.shape == (59, 15) and medians.gt(0).all().all() and p.shops.min() >= 3
    grocery = medians.sum(axis=1)
    d = pd.DataFrame(index=pd.period_range('2022-02', REF, freq='M'))
    d['previous_index'] = cpi.reindex(d.index - 1).to_numpy()
    d['year_ago_index'] = cpi.reindex(d.index - 12).to_numpy()
    d['basket_rm'] = grocery
    d['basket_mom'] = 100 * grocery.pct_change(fill_method=None)
    d['ron97_rm'] = avg.ron97
    d['ron97_mom'] = 100 * avg.ron97.pct_change(fill_method=None)
    d['budi95_rm'] = avg.ron95_budi95
    d['index_mom'] = 100 * cpi.pct_change(fill_method=None)
    d['actual'] = rate
    my = data['MY']
    d['release_date'] = my.Date
    d['release_sgt'] = my.Time
    d['calendar_file'] = my.source
    d['calendar_forecast'] = my.Forecast
    check = my.loc['2022-02':, 'Actual'].dropna()
    assert d.actual.reindex(check.index).eq(check).all()
    prior(d, 'MY', stamps)
    d['model_mom'], beta = ols(d, ['basket_mom', 'ron97_mom'], 'index_mom')
    d['model'] = (100 + d.model_mom) * d.previous_index / d.year_ago_index - 100
    assert d.actual.isna().sum() == 1 and len(d) == 58
    return d, beta


def check_release(d):
    """Separately read Friday's actual. Keep the November row outside all past errors."""
    doc = obj('rel_my.json')
    assert doc['latest_month'] == '2026-11-01' and doc['dosm_last_updated'] == '2026-12-18 12:20'
    assert pd.Timestamp(doc['processed_at']) == pd.Timestamp('2026-12-18 04:41:08Z') < CUT
    event, = [r for r in obj('ecamy.json')['events'] if r['name'] == 'Consumer Price Index (Nov 2026)']
    assert event['date'] == '2026-12-18' and event['concept'] == 'cpi'
    assert any(x['date'] == event['date'] and 'Nov inflation holds at 1.9pc' in x['headline']
               for x in obj('amn.json')['stories'])
    post = pd.read_csv(HOME / 'my_cpi.csv')
    current = post[post.date == '2026-11-01'].set_index('series', verify_integrity=True)
    headline = current.loc['overall']
    assert (headline.yoy, headline.mom, headline['index']) == (1.9, -0.1, 137.6)
    d.loc[REF, ['release_date', 'actual']] = [pd.Timestamp(event['date']), headline.yoy]
    d.loc[REF, 'index_mom'] = 100 * (headline['index'] / d.at[REF, 'previous_index'] - 1)
    return current


def score(d, proxy):
    """Compare full precision, always against the same reported annual rates in a pair."""
    z = d.loc[d.index < REF].dropna(subset=['model', proxy, 'actual'])
    a = z.model - z.actual
    b = z[proxy] - z.actual
    return dict(n=len(z), start=z.index[0].strftime('%b %Y'), end=z.index[-1].strftime('%b %Y'),
                model=a.abs().mean(), calendar=b.abs().mean(), signed_model=a.mean(),
                rounded_model=(z.model.round(1) - z.actual).abs().mean(),
                signed_calendar=b.mean(), model_under=int((a < 0).sum()),
                calendar_under=int((b < 0).sum()), model_closer=int((a.abs() < b.abs()).sum()))


def errors(d, label):
    cols = ['calendar_forecast', 'prior_forecast']
    if 'late_forecast' in d:
        cols.append('late_forecast')
    for x in ['model', *cols]:
        d[f'{x}_error_pp'] = (d[x] - d.actual).where(d.index < REF)
    save(d, label)
    return [score(d, key) for key in cols]


def timing(d):
    rows = []
    for p, v in d[d.prior_file.notna()].iterrows():
        snapshot = pd.Timestamp(v.prior_saved_utc).strftime('%d %b %H:%M')
        name = 'Capital' if v.prior_file.startswith('cap_') else 'XAU'
        line = [str(p), v.release_date.strftime('%d %b') + ' ' + v.release_sgt,
                name + ' · ' + snapshot, fmt(v.prior_forecast, 1)]
        if 'late_forecast' in d:
            when = v.late_saved_utc
            line.append('—' if pd.isna(when) else pd.Timestamp(when).strftime('%H:%M') +
                        ' · ' + fmt(v.late_forecast, 1))
        rows.append(line + [fmt(v.calendar_forecast, 1), fmt(v.model), fmt(v.actual, 1)])
    extra = ['Same day UTC · quote'] if 'late_forecast' in d else []
    return table(['Ref month', 'Release SGT', 'Snapshot UTC', 'Prior', *extra, 'Archive', 'Fit', 'Actual'], rows)


def diagnostics(sets):
    rows = []
    for label, values in sets:
        for tag, v in zip(['Archive', 'Prior weekday', 'Release day'], values):
            rows.append([label + ' · ' + tag, v['start'] + '–' + v['end'], v['n'],
                         f"{v['calendar']:.3f}", f"{v['model']:.3f}",
                         fmt(v['signed_calendar'], 3), fmt(v['signed_model'], 3),
                         f"{v['calendar_under']} / {v['model_under']}"])
    return table(['Calendar proxy', 'Matched reference months', 'n', 'Calendar MAE', 'Fit MAE',
                  'Calendar bias', 'Fit bias', 'Below actual, calendar / fit'], rows)


def evidence(t, m, b, c, post, ts, ms):
    x, y = t.iloc[-1], m.iloc[-1]
    guide = t.dropna(subset=['high_yoy'])
    guide_rows = [[str(p), v.guidance_date, f'{v.low_yoy:.1f}–{v.high_yoy:.1f}',
                   v.release_date.strftime('%d %b'), fmt(v.actual, 1), fmt(v.actual - v.high_yoy, 1)]
                  for p, v in guide.iterrows()]
    guide_table = table(['Ref month', 'CNA report', 'MOEA range', 'Release', 'Actual',
                         'Actual minus ceiling, pp'], guide_rows)
    older = guide.iloc[:-1]
    mid = (older.high_yoy + older.low_yoy) / 2
    mid_mae = (older.actual - mid).abs().mean()
    pair = t.loc[t.calendar_forecast.notna() & t.actual.notna()]
    bare_mae = (pair.actual - pair.without_lag).abs().mean()
    price_base = 100 * (y.previous_index / y.year_ago_index - 1)
    assert len(older) == 2 and int(older.actual.gt(older.high_yoy).sum()) == 2
    assert x.low_yoy < x.high_yoy < x.model and x.model - x.high_yoy < ts[0]['model']
    assert (m.budi95_rm.iloc[-2:] == 1.99).all()
    assert post.at['01', 'mom'] == .1 and post.at['07', 'mom'] == -1.2
    tw_n = len(t) - 1
    my_n = len(m) - 1
    txt = f"""# Taiwan orders and Malaysia CPI · November 2026

[Scan](../stands_out.md) · [Source receipts](t10_sources.csv) · [Taiwan observations](t10_taiwan.csv) · [Malaysia observations](t10_malaysia.csv) · [SOX daily source](market_sources.csv)

**Calendar forecasts had lower average absolute error for Taiwan in each matched comparison.** The Malaysia fit cut average absolute error by just {abs(ms[0]['calendar']-ms[0]['model']):.3f} pp across {ms[0]['n']} monthly observations. There is no verified November poll for either economy. All errors below are descriptive. Each model has the advantage of coefficients fitted on its own history.

## Release clocks and current assumptions

- **Taiwan, Tue 22 Dec at 16:00 SGT.** The 17 Dec Taiwan statistics calendar entry for MOEA table 207 in `ising2026-12-17.js` and Capital Futures event 1179770 both specify Tuesday. The task listed Monday. The latter file was updated **18 Dec 19:53 UTC** and committed at 21:07 UTC, before the 22:00 UTC cutoff. The event's numeric forecast and actual fields are blank. The previous value is October's 78.3%. The mirror flags even this future event as `actual_released`, as it did in all 12 earlier Capital pre-release snapshots. We checked the date and numeric fields directly.
- **Malaysia already released, Fri 18 Dec.** On 17 Dec, DOSM's metadata still showed October as latest and 18 Dec as the next update. The new file shows a 12:20 MYT update and capture at 12:41 MYT. The DOSM calendar mirror and a Malay Mail headline archived by 12:57 MYT agree on the day. The update clock is only an upper bound on publication. The pre-release reconstruction uses source files committed by **17 Dec 22:00 UTC**. It was calculated after the release.

## Monthly forecast errors in percentage points

One annual growth rate per reference month. Each comparison scores the identical set of reports where the calendar has a number. Bias is estimate less actual. MAE uses the unrounded fitted estimate against the published one-decimal rate. The rows overlap.

{diagnostics([('Taiwan', ts), ('Malaysia', ms)])}

- The fitted estimate was closer to the print in {ts[0]['model_closer']}/{ts[0]['n']} Taiwan months and {ms[0]['model_closer']}/{ms[0]['n']} Malaysia months on the archive rows. Rounding the model to the same one decimal as the forecasts changes fitted MAE to {ts[0]['rounded_model']:.3f} pp and {ms[0]['rounded_model']:.3f} pp respectively. The MAE ranking is unchanged.
- **Archive** takes the Forecast field from the XAUUSD-Calendar-Agent calendar (16 Jul 2026 snapshot) through April 2026 orders and June 2026 CPI. The June CPI forecast was already visible on 16 Jul before the 17 Jul release. The Capital Futures file dated 18 Dec supplies May–October orders from its 13 Dec history check. These archived fields are proxies for expectations. The contributing institutions, poll size and original survey timestamps are unavailable. The archive misses {tw_n - ts[0]['n']} of {tw_n} Taiwan and {my_n - ms[0]['n']} of {my_n} Malaysia quotes. No missing expectation is imputed.
- **Prior weekday** checks 2026 releases against dated snapshots. Use only the latest file committed by 17:00 New York on the weekday before release, with an empty actual. See exact capture times below. Calendar updates can change the number. The short Taiwan set undershot actual in {ts[1]['calendar_under']}/{ts[1]['n']}. Its mean absolute error was {ts[1]['calendar']:.2f} pp, so that direction alone offers little precision.
- **Release day** uses the last available Capital Futures file saved by 15:59 SGT before the 16:00 Taiwan release, June–November 2026. Only {ts[2]['n']} of six had a number. These quotes undershot {ts[2]['calendar_under']}/{ts[2]['n']}, with the May reading changing sides as the forecast moved from 46.1% to 48.7% against a 47.2% print. This is a short, overlapping sample.
- Input vintages matter for the comparison. Input archives can include later revisions and the fitted errors use the whole historical estimation period. These are retrospective fits. The November outputs are kept separate from every historical error comparison.

## Taiwan · What would justify an upside view

The ministry's 20 Nov range of **US${x.low_usd_bn:.1f}–{x.high_usd_bn:.1f}bn**, or **{x.low_yoy:.1f}–{x.high_yoy:.1f}% y/y**, came with the October report. The **{x.model:.1f}% y/y model** is {x.model-x.high_yoy:.1f} pp above that ceiling. Removing the lagged order figure takes the estimate to **{x.without_lag:.1f}%**, below the range. A firm directional call would rely heavily on persistence after October's unusually high print. Ministry guidance and private expectations are separate.

{guide_table}

CNA reports dated 22 Sep, 20 Oct and 20 Nov, in the receipts as `cna*.html`. Rates are % y/y, all releases at 16:00 SGT. The range midpoint missed by {mid_mae:.2f} pp on average in September and October, the only two prior ranges verified here (n=2). Two consecutive overshoots do not establish a persistent bias.

**Model.** Monthly OLS with a constant, Jan 2017–Oct 2026 ({tw_n} reference months). Predict the same month's USD order growth versus a year earlier using the preceding published orders figure, same-month Taiwan exports, Korean days 1–20 USD exports, and month-end SOX. The last three inputs are all y/y changes. Rates use percentage units.

- Orders = {b['intercept']:.4f} + {b['lag_orders']:.4f} × prior orders + {b['exports']:.4f} × exports + {b['korea_20d']:.4f} × Korea + {b['sox_yoy']:.4f} × SOX.
- October orders were {x.lag_orders:.1f}% (20 Nov release). Taiwan November exports grew {x.exports:.1f}% (9 Dec). Korea's 1–20 Nov subtotal grew {x.korea_20d:.1f}% (23 Nov 08:00 SGT, Wallstreetcn ID qqdnpo). SOX rose {x.sox_yoy:.1f}% from the 28 Nov 2025 US close to the 30 Nov 2026 US close. Use the last observed US cash close of each reference month versus the last close twelve months earlier. No December return enters.
- The three-input fit without lagged orders has {bare_mae:.2f} pp in-sample MAE on the same {len(pair)} calendar matches, Jan 2017–Oct 2026. The main fit uses the preceding reference month’s published order growth. Calendar export and order figures are used throughout. Separate MOEA and MOF series in the monthly file show subsequent revisions. The Korean archive uses Dec 18 vintage totals. November's revised level differs from the first estimate, though the y/y figures agree at one decimal.

### Taiwan quotes captured before release

All releases below occurred in 2026. Times are the calendar slot in Singapore and the repository commit time in UTC. Dashes mean unavailable. Prior and archive refer to the same target, % y/y. The April 2026 release has the only numerical prior XAU quote in this set. The most recent observed pre-release quote, 64.6% on 20 Nov, covered October orders. The later 64.3% archive entry is a different vintage.

{timing(t)}

## Malaysia · What the headline match hides

The reconstruction gives **{y.model:.2f}% y/y** and **{fmt(y.model_mom, 2)}% m/m**. DOSM reported **{y.actual:.1f}% y/y** and **{fmt(post.at['overall', 'mom'], 1)}% m/m**. Transport fell {abs(post.at['07', 'mom']):.1f}% m/m while national food and beverages rose {post.at['01', 'mom']:.1f}%. The Selangor grocery basket moved in the opposite direction to national food.

**Model.** Regress monthly growth in the national CPI level on monthly changes in Selangor groceries and RON97 with a constant. Fit Feb 2022–Oct 2026 ({my_n} reference months) using only files dated 17 Dec. Compound to annual growth using October 2026's {y.previous_index:.1f} index and November 2025's {y.year_ago_index:.1f}. Flat monthly CPI would produce {price_base:.2f}% y/y.

- CPI m/m (%) = {c['intercept']:.5f} + {c['basket_mom']:.5f} × grocery change (%) + {c['ron97_mom']:.5f} × RON97 change (%).
- Oct→Nov, full calendar months. The sum of 15 Selangor state item medians moved from RM{m.basket_rm.iloc[-2]:.2f} to RM{y.basket_rm:.2f} ({fmt(y.basket_mom)}%). KPDN PriceCatcher via Jejak Harga uses one monthly median per shop, then a median across shops. The basket uses one unit of each selected item and excludes other states.
- Carry each MOF pump quote from its effective day until the next change. RON97's daily-weighted mean moved from RM{m.ron97_rm.iloc[-2]:.3f} to RM{y.ron97_rm:.3f} per litre ({fmt(y.ron97_mom)}%). Subsidised BUDI95 stayed at RM{y.budi95_rm:.2f}, limiting the interpretation of RON97 as household fuel exposure.

### Malaysia quotes captured before release

The XAU history stops in mid-July. The July–October 2026 reference months have published CPI data but no archive quotes and drop out of the matched error calculation. The snapshot available ahead of 17 April is dated 30 March and lacks the event. The last dated 2.0% forecast from 16 Jul was for June CPI. No later CPI consensus was recoverable. Release times and growth rates follow the same conventions as Taiwan above.

{timing(m)}

Malaysian source data from DOSM, MOF and KPDN via the pinned public archives, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Monthly aggregation, transformations, regressions and chart are this scan's calculations. The receipt as-of is the repository commit time except for the shared SOX observation cutoff. Files are downloaded after the cutoff from these immutable commits."""
    (CODE / 't10_evidence.md').write_text(txt + '\n')


def plot(t, m):
    now = t.iloc[-1]
    fig, ax = chart(
        f'Taiwan’s {now.model:.1f}% estimate is {now.model-now.high_yoy:.1f} pp above the ministry’s high end',
        'Reference months from November 2025 to November 2026, % y/y. No November poll was verified for either release.',
        height=4.75)
    ax.remove()
    gold = '#9e670e'
    span = pd.period_range('2025-11', REF, freq='M')
    x = np.arange(len(span))
    for j, (frame, title) in enumerate([(t, 'Taiwan orders · due 22 Dec'), (m, 'Malaysia CPI · published 18 Dec')]):
        panel = fig.add_axes([.074 + j * .475, .171, .386, .487])
        series = frame.loc[span]
        panel.set_title(title, fontsize=11, pad=10)
        panel.set_xlim(-.3, 14.9)
        panel.set_xticks([0, 3, 6, 9, 12], ['Nov 25', 'Feb', 'May', 'Aug', 'Nov 26'])
        panel.tick_params(axis='x', labelsize=8.5, pad=5)
        panel.tick_params(axis='y', labelsize=8.5, pad=4)
        panel.set_ylim((15, 85) if j == 0 else (1.15, 2.25))
        panel.set_yticks([20, 40, 60, 80] if j == 0 else [1.2, 1.4, 1.6, 1.8, 2.0, 2.2])
        panel.grid(axis='y', zorder=0)
        act, = panel.plot(x, series.actual, color=NAVY, lw=2, marker='o', markersize=3.3,
                          zorder=3, label='Reported')
        pred, = panel.plot(x, series.model, color=TEAL, lw=1.8, linestyle='--', marker='o',
                           markersize=3.5, zorder=2, label='Model')
        dots = panel.scatter(x, series.calendar_forecast, color=BRICK, marker='D', s=30,
                             edgecolors='white', linewidths=.65, zorder=4, label='Archived forecast')
        if j == 0:
            guide = panel.vlines([10, 11, 12], series.low_yoy.iloc[-3:], series.high_yoy.iloc[-3:],
                                 colors=gold, linewidth=5.5, zorder=1, alpha=.76, label='Ministry range')
            levels = [(now.model, 71, f'{now.model:.1f}', TEAL),
                      ((now.low_yoy + now.high_yoy) / 2, 52, f'{now.low_yoy:.1f}–{now.high_yoy:.1f}', gold)]
        else:
            z = frame.iloc[-1]
            levels = [(z.model, 2.04, f'{z.model:.2f}', TEAL),
                      (z.actual, 1.78, f'{z.actual:.1f}', NAVY)]
        for y, where, txt, colour in levels:
            panel.annotate(txt, (12, y), (12.54, where), ha='left', va='center',
                           arrowprops=dict(arrowstyle='-', color=colour, lw=.8, shrinkB=2),
                           color=colour, fontsize=8.8, weight='bold', annotation_clip=False)
    fig.legend(handles=[act, pred, dots, guide], loc='upper left', ncol=4, borderaxespad=0,
               bbox_to_anchor=(.032, .8), fontsize=9.3, handlelength=2.4, columnspacing=2.15)
    finish(fig, TOPIC, 'Model fits through October 2026 use 118 Taiwan and 57 Malaysia observations. '
           'XAU and Capital Futures forecasts appear where available. MOEA ranges via CNA. '
           'Malaysia’s November estimate uses 17 Dec inputs and was reconstructed after the release.')


def main():
    stamps = load()
    data = history()
    t, tb = taiwan(data, stamps)
    m, mb = malaysia(data, stamps)
    post = check_release(m)
    ts, ms = errors(t, 'taiwan'), errors(m, 'malaysia')
    assert [x['n'] for x in ts] == [102, 6, 5] and [x['n'] for x in ms] == [53, 6]
    assert all(x['model'] > x['calendar'] for x in ts)
    assert ms[0]['model'] < ms[0]['calendar'] < ms[0]['model'] + .005
    assert ts[1]['calendar_under'] == ts[1]['n'] and ts[2]['calendar_under'] == 4
    evidence(t, m, tb, mb, post, ts, ms)
    plot(t, m)
    tw, my = t.iloc[-1], m.iloc[-1]
    summary = table(
        ['November y/y', 'Model', 'Poll', 'Other reference', 'Calendar / fit MAE, pp (n)'],
        [['Taiwan orders', f'{tw.model:.1f}%', 'Unverified',
          f'MOEA {tw.low_yoy:.1f}–{tw.high_yoy:.1f}%',
          f"{ts[0]['calendar']:.2f} / {ts[0]['model']:.2f} ({ts[0]['n']})"],
         ['Malaysia CPI', f'{my.model:.2f}%', 'Unverified', f"Actual {my.actual:.1f}%",
          f"{ms[0]['calendar']:.3f} / {ms[0]['model']:.3f} ({ms[0]['n']})"]])
    body = f"""**Calendar forecasts beat the Taiwan fit.** Wait for a poll before taking TWD risk. Both published calendars put orders on **Tue 22 Dec, 16:00 SGT**, a day later than the brief. Malaysia already printed **Fri 18 Dec**.

{summary}

Matched in-sample errors cover Jan 2017–Oct 2026 for Taiwan and Feb 2022–Jun 2026 for Malaysia. The calendar is a consensus proxy. Survey sizes and most timestamps are unknown. Taiwan quotes undershot actual in {ts[1]['calendar_under']}/{ts[1]['n']} snapshots by 17:00 NY on the preceding weekday (Mar–Oct 2026) and {ts[2]['calendar_under']}/{ts[2]['n']} by 15:59 SGT on release day (May–Oct 2026).

Taiwan’s {tw.model-tw.high_yoy:.1f} pp gap over ministry guidance depends on October’s {tw.lag_orders:.1f}% growth. Using only November exports, Korea days 1–20 and month-end SOX gives {tw.without_lag:.1f}%. Malaysia’s reconstruction uses 17 Dec fuel and food files. Flat monthly CPI alone implied {100 * (my.previous_index / my.year_ago_index - 1):.2f}% y/y. [Inputs, clocks and errors](code/t10_evidence.md)"""
    publish(TOPIC, title='Taiwan export orders and Malaysia CPI', body=body,
            headline=f"The calendar proxy beat the Taiwan orders fit on MAE, {ts[0]['calendar']:.2f} vs "
                     f"{ts[0]['model']:.2f} pp, Jan 2017–Oct 2026. November model {tw.model:.1f}% y/y vs "
                     f"MOEA {tw.low_yoy:.1f}–{tw.high_yoy:.1f}%. Due 22 Dec at 16:00 SGT.",
            n=ts[0]['n'], caveat='No verified November survey. Historical calendar forecasts can change. '
                                 'Malaysia November CPI was released 18 Dec.',
            assets=['USDTWD', 'USDMYR'],
            wanted=['November survey medians and respondent counts for Taiwan orders and Malaysia CPI, '
                    'historical pre-release polls, Korea first estimates and nationwide daily grocery prices. '
                    'Direct Bloomberg, Reuters, MOEA, Korea Customs, DOSM and KPDN access falls outside the allowlist. '
                    'A further GitHub commit search for calendar data hit an HTTP 403 rate limit.'])


if __name__ == '__main__':
    main()
