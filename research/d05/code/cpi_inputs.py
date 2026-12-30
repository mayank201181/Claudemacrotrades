"""Public Korean data, as of 2026-12-18 New York close. Run from research/d05."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import requests

WORK = Path('work/cpi')
END = pd.Timestamp('2026-12-18')
LEDGER = pd.read_csv(Path(__file__).with_name('cpi_sources.csv'))
SOURCES = {r.file: (r.url, r.sha256) for r in LEDGER.itertuples()}


def data(name):
    """Refuse redirects and changed public inputs. Never run external code."""
    url, signature = SOURCES[name]
    assert urlparse(url).hostname in {'raw.githubusercontent.com', 'sdmx.oecd.org'}
    assert url.startswith('https://')
    path = WORK / name
    if path.exists():
        raw = path.read_bytes()
    else:
        r = requests.get(url, timeout=60, allow_redirects=False)
        if r.status_code != 200:
            raise ValueError(f'{name}: HTTP {r.status_code}')
        raw = r.content
    if sha256(raw).hexdigest() != signature:
        raise ValueError(f'{name}: check for revisions before refreshing')
    if not path.exists():
        WORK.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    return raw


def read(name, **kwargs):
    return pd.read_csv(BytesIO(data(name)), **kwargs)


def ktb2():
    """ECOS 817Y002 item 010195000, Korean Treasury two-year yield in percent."""
    daily = read('rates.csv', parse_dates=['date']).set_index('date').ktb2.dropna()
    check = read('ktb2.csv')
    check.index = pd.to_datetime(check.TIME, format='%Y%m%d')
    assert len(check) == 1415 and daily.loc[check.index].eq(check.DATA_VALUE).all()
    assert daily.index.is_unique and daily.index.is_monotonic_increasing
    assert daily.index.min() == pd.Timestamp('2021-03-10') and daily.index.max() == END
    return daily


# National KAMIS product | variety | national CPI item. -1 averages seasonal
# varieties with the same units. 04 is the high grade in the second archive.
PRODUCTS = {
    '양파': (245, 0, 'A01722'), '대파': (246, 0, 'A01721'), '마늘': (258, 1, 'A01723'),
    '오이': (223, 1, 'A01716'), '토마토': (225, 0, 'A01720'), '상추': (214, 1, 'A01702'),
    '시금치': (213, 0, 'A01703'), '당근': (232, 1, 'A01710'), '호박': (224, 1, 'A01718'),
    '양배추': (212, 0, 'A01704'), '브로콜리': (280, 0, 'A01724'), '사과': (411, 5, 'A01601'),
    '배': (412, 1, 'A01602'), '배추': (211, -1, 'A01701'), '무': (231, -1, 'A01708'),
}


def produce():
    """Return monthly through-18th fresh proxy, sample coverage and live basket."""
    old = pd.read_parquet(BytesIO(data('ag.parquet')))
    old = old[old.sgg_code.eq('00') & ~old.is_imputed & old.n_survey.eq(1)
              & old.item.isin(PRODUCTS) & old.cls.eq('소매')]
    assert old.price_avg.eq(old.price_min).all() and old.price_avg.eq(old.price_max).all()
    old = old.pivot(index='date', columns='item', values='price_avg')
    mapping = pd.DataFrame.from_dict(
        PRODUCTS, orient='index', columns=['item_code', 'kind_code', 'code']).rename_axis('item').reset_index()
    fresh = read('fruit.csv', parse_dates=['date'])
    fresh = fresh[fresh.cls_code.eq(1) & fresh['rank_code'].eq(4)].copy()
    fresh.loc[fresh.item_code.isin([211, 231]), 'kind_code'] = -1
    fresh = fresh.merge(mapping, validate='many_to_one')
    new = fresh.pivot_table(index='date', columns='item', values='price', aggfunc='mean')
    overlap = (old - new).stack()
    assert len(overlap) == 3284 and overlap.eq(0).sum() == 3220
    prices = pd.concat([old.loc[:'2025-10-31'], new.loc['2025-11-01':]])
    assert prices.index.max() == END and prices.index.is_unique
    items = read('kr_items.csv')
    basket = mapping.merge(items[items.date.eq('2026-11-01')], validate='one_to_one').set_index('item')
    assert len(basket) == 15
    full = prices.groupby(prices.index.to_period('M')).mean()
    partial = prices[prices.index.day <= 18]
    partial = partial.groupby(partial.index.to_period('M'))
    change = (partial.mean() / full.shift() - 1) * 100
    weights = change.notna().mul(basket.weight)
    weighted = change.mul(weights).sum(axis=1) / weights.sum(axis=1)
    out = basket[['code', 'name', 'weight', 'item_code', 'kind_code']].copy()
    out['nov_days'] = prices.loc['2026-11'].count()
    out['dec_days'] = partial.count().iloc[-1]
    out['nov_mean_krw'] = full.iloc[-2]
    out['dec_1_18_mean_krw'] = partial.mean().iloc[-1]
    out['move_pct'] = change.iloc[-1]
    out['proxy_pp'] = out.weight * out.move_pct / out.weight.sum()
    assert abs(out.proxy_pp.sum() - weighted.iloc[-1]) < 1e-9
    return weighted, weights.sum(axis=1), change.count(axis=1), out.reset_index()


def check_context():
    """Check the dated release, tariff inputs, exchange schedule and survey gaps."""
    meta = json.loads(data('release.json'))
    assert meta['latest_month'] == '2026-11-01' and '2022 weights' in meta['table']
    cal = json.loads(data('kr_cal.json'))['groups']['kr_cpi']
    dec, = [d for d in cal['dates'] if d['ref'] == '2026-12']
    assert dec['date'] == '2026-12-31' and cal['time_sgt'] == '07:00'
    assert '2025 base' in dec['note']
    tariff = json.loads(data('tariff.json'))
    assert tariff['updatedAt'] == '2026-12-01'
    assert tariff['electricity']['fuelAdjustmentRate'] == 5
    assert tariff['gas']['regions']['seoul']['heatRate'] == 22.5268
    assert '5.0원/kWh' in data('read-thinkcow86-tech_salim-power-calc.md').decode()
    trading = [r for r in json.loads(data('chartlive.json'))['events'] if r['country'] == 'KR']
    assert any(r['date'] == '2026-12-31' and 'closed' in r['title']['en'] for r in trading)
    assert any(r['date'] == '2027-01-04' and 'opening' in r['title']['en'] for r in trading)
    assert not any(r['date'] == dec['date'] and 'CPI' in r['title']['en'] for r in trading)
    korea = [e for e in json.loads(data('dailycalendar.json'))['events']
             if e['country'] == 'south-korea' and 'inflation' in e['event']]
    assert max(e['kst'][:10] for e in korea) == '2026-12-02'
    for name in ('calendar_quotes', 'forward_polls'):
        assert not pd.read_csv(f'work/research/c03/code/{name}.csv').event.eq('KR_CPI').any()
