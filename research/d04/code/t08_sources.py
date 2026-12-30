"""Build D04's Malaysian release and bridge evidence from pinned public sources.

Pass --fetch to t08_bridge.py after the shared C12 source is ready.
Only derived changes, dates and estimates enter the two research CSVs.
"""
import json
import re
import tarfile
from datetime import UTC, datetime
from hashlib import sha256
from urllib.parse import quote

import numpy as np
import pandas as pd
import requests

from common import state
from public_us import CUT, ROOT, WORK

OUT = WORK / 't08'
TARGET = pd.Timestamp('2026-11-01')
RELEASE = pd.Timestamp('2026-12-18')
MONTHS = pd.date_range('2022-02-01', TARGET, freq='MS')
DOSM = '345d8d8211fc2e683c330758b78b5a65eebb5a45'
BASE = '29a6ad36a4d18062c464f732fc7bb07f4362bf94'
FOOD = 'Faryaan-Khan/nasi-lemak-index/9820915c2042946219d7340f55b880d36f554279/data/marts/'
TREND = 'joyce677/TrendRadar/84ac4c6cb9a63e1d125810a4661e35cbfc48b56d/output/'
PINS = {
    'cpi.csv': ('AsiaDecoded/Asia-vitals/dac8e5feb4356a529476150590002650864d48be/data/my/cpi/my_cpi.csv',
                '8443ceff5d287b304f4192785e1891cf191a893c6132bf39db4c2fa028961a0d'),
    'fuel.csv': ('szal31/Malaysia-Cost-of-Living-Data-Pipeline/19fa08a008b20597cb3f519e248df1f6ddf3ccc6/data/raw/fuel.csv',
                 '78bb63c39999ebf3042087ccdb975bd55c73a32626172dbfd18621393fb2e880'),
    'items.csv': (FOOD + 'dim_item.csv', '7f88388fbe6f24a4d96fb37e80445fbd7d8e81ff7cecf2b22aaee5a7691aad06'),
    'coverage.csv': (FOOD + 'coverage_monthly.csv', 'd6fcae112ae8e8c0857f824892b70d66189da97f0c0682fcb559ebc1effade26'),
    'grocery.csv': (FOOD + 'item_national_week.csv', '2006f40cec0cf6084bb522a469f33bac76f86b5e73801c4129b8d6cf1b9f8153'),
    'fx.csv': ('CL272/strategist-dashboard/9ed44d523be5133253f46f7313ffa8ed6c117045/archive/usdmyr_bnm.csv',
               '4fd57c8a4d94ea3b663c62e79d761037c9cf7341371d7d7380cab11ed6bd76a5'),
    'policy.md': ('negaraku-md/NegaraKu.md/66dd600fd31cc3c27fe8a35c61ac6457f973dd2a/knowledge/economy/fuel-subsidies.en.md',
                  '630f1f05055a604309396bd930a5506a7f2ecffcfa5992cab0d998541b110aa0'),
    'quota.md': ('duncanondunk/southeast-asia-observer/bf7b95b43dd8b8763b69bf61cc98c5f987d66aef/'
                 'articles/malaysia-anwar-cost-of-living-measures-2026.md',
                 '3e643897343acd32eccefc4be73a8b402bd715fadd231229cd34e0b21b91629f'),
    'poll.json': ('black-knight-research/Dashboard/c57e1202100134aba1cf4ebfb3b90e83061b437c/malaysia/data/recap.json',
                  '27681234a73eba1d512a7eda3a52e4d844f850654d1be4755c56ce95c507603d'),
    'mgs.json': ('black-knight-research/Dashboard/70b79db22898aab4bde0af139e3887b24df277be/malaysia/data/curves.json',
                 '63aed713dc19ad245bb5914ed72bb5c93b753e3e29d2b43d4a1097c8d0a99821'),
    'clock.txt': ('CL272/strategist-dashboard/9ed44d523be5133253f46f7313ffa8ed6c117045/pipeline/bnm_fx.py',
                  '1c81cddf3db67a5dc1cfacbdd38a4ce0ee83a21f4527df336444a7de125651b4'),
    '2025-03': ('peter678007/json01/c5aba578bb0f5bfcb30ad4ed9e6113037384b717/sina_news_txt/daily/2025-04-23.txt',
                '5557bcc46ad27cf50981ee02ae9709c804f9052e2eb5c2507e38ed70ee37d7ff'),
    '2025-11': (TREND + '2025年12月22日/txt/13时31分.txt',
                '4c9f137c0664ce1eb3f101ff4c2c6b4bf78f0b9618e674d2f99e9c6e70b88ae2'),
    '2025-12': ('bhygg/TrendRadar2/ed010aab608be5c78808ee89bf89cf08d3a13c99/output/2026年01月20日/txt/12时41分.txt',
                '2cad601a783bdc53dba331c7d54124893f9515a462d5bf144e1e40b15764de92'),
    '2026-01': ('peter678007/json01/c5aba578bb0f5bfcb30ad4ed9e6113037384b717/sina_news_txt/daily/2026-02-16.txt',
                'ea9366a5ee8dbd4f121c6dcfa8de66c38766f2123b0ea303a0956e05f15da038'),
    '2026-05': ('bhygg/TrendRadar2/ed010aab608be5c78808ee89bf89cf08d3a13c99/output/2026年06月19日/txt/14时12分.txt',
                'd1d4f6859ed19dc05b4494e4f307a856e424f68958c9154ec64cd5c106f2eef4'),
    '2026-06': ('sunl611/newTread/010792ae78949dc0d3c86ac66557ae9d7a294dd8/output/2026年07月17日/txt/12时50分.txt',
                'babbc9822047451b25122cea9d91adce4ce0b6db49d55a99fe0b2fae08cede29'),
    'calendar.csv': (f'mayank201181/Claudemacrotrades/{BASE}/countries/calendar.csv',
                     'c6e43b625fb046e5590be13119da758e443311bd49b1898c1baf204e495d0c97'),
}
# Published numerical comparisons. Do not infer expectations from an
# "in line" release, or infer the pollster, statistic or panel size.
EXPECTATIONS = {
    '2025-03': ('Sina', '23 Apr 2025', 'Median, recap', r'马来西亚消费者通胀率.*?预测中值为上涨([0-9.]+)%'),
    '2025-11': ('Jin10', '22 Dec 2025', 'Recap', r'马来西亚11月CPI.*?预期为上涨([0-9.]+)%'),
    '2025-12': ('FastBull', '20 Jan 2026', 'Reuters poll, recap', r'马来西亚12月份CPI.*?路透调查预估的([0-9.]+)%'),
    '2026-01': ('Sina', '16 Feb 2026', 'Pre-release survey', r'1 月份马来西亚通胀率可能维持在 ([0-9.]+)%'),
    '2026-05': ('CLS', '19 Jun 2026', 'Recap', r'马来西亚5月CPI.*?预估为([0-9.]+)%'),
    '2026-06': ('Jin10', '17 Jul 2026', 'Recap', r'马来西亚6月消费者价格指数.*?市场预期上升([0-9.]+)%'),
}


def link(name):
    return 'https://raw.githubusercontent.com/' + quote(PINS[name][0])


def source(name):
    """Cache and verify each immutable object. Never follow a redirect."""
    url = (f'https://codeload.github.com/data-gov-my/datagovmy-meta/tar.gz/{DOSM}'
           if name == 'publications.tgz' else link(name))
    path = OUT / 'cache' / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        r = requests.get(url, allow_redirects=False, timeout=60)
        if r.status_code != 200:
            raise ValueError(f'{name} HTTP {r.status_code}. Use dated CSV replay without --fetch.')
        stamp = datetime.now(UTC).isoformat(timespec='seconds')
        path.write_bytes(r.content)
        path.with_suffix(path.suffix + '.meta').write_text(json.dumps(
            dict(input=name, url=url, fetched_utc=stamp, sha256=sha256(r.content).hexdigest())))
    if name in PINS and sha256(path.read_bytes()).hexdigest() != PINS[name][1]:
        raise ValueError(f'{name} differs from the 18 Dec source')
    return path


def dates():
    """Hash the selected publication dates, irrespective of tar compression."""
    releases = {}
    with tarfile.open(source('publications.tgz'), 'r:gz') as archive:
        for member in archive:
            if member.isfile() and re.search(r'/pub-dosm/publications/(cpi|trade_headline)_\d{4}-\d{2}\.json$', member.name):
                info = json.load(archive.extractfile(member))
                releases[info['publication']] = info['release_date']
    digest = sha256(json.dumps(releases, sort_keys=True).encode()).hexdigest()
    if digest != 'c1fba9c8e4691e8260e78af8694acb491a804c23cac71e4c9fb0b932aecf388a':
        raise ValueError('DOSM publication dates changed')
    panel = pd.DataFrame(index=MONTHS)
    for field in ['cpi', 'trade_headline']:
        panel[field] = pd.to_datetime([releases.get(f'{field}_{d:%Y-%m}') for d in MONTHS])
    schedule = pd.read_csv(source('calendar.csv'))
    for field, key in [('cpi', 'cpi_yoy'), ('trade_headline', 'trade_balance')]:
        event = schedule[(schedule.country == 'Malaysia') & (schedule.indicator == key)
                         & (schedule.period_covered == 'Nov 2026')]
        assert len(event) == 1
        rec = event.iloc[0]
        evidence = json.loads(rec.evidence)
        assert rec.source_url == 'https://storage.dosm.gov.my/meta/arc.csv'
        assert evidence['publication_id'] == f'{field}_2026-11'
        when = pd.Timestamp(f'{rec.release_date} {rec.release_time_local}', tz=rec.tz)
        assert when == pd.Timestamp(evidence['release_date'], tz=rec.tz)
        assert when.tz_convert('Asia/Singapore') == pd.Timestamp('2026-12-18 12:00', tz='Asia/Singapore')
        panel.at[TARGET, field] = RELEASE
    for period, (_, date, timing, _) in EXPECTATIONS.items():
        observed = panel.at[pd.Timestamp(period + '-01'), 'cpi']
        stamp = pd.to_datetime(date, format='%d %b %Y')
        if timing.startswith('Pre-release'):
            assert stamp < observed
        else:
            assert stamp == observed
    return panel.dropna(subset=['cpi'])


def fuel():
    quotes = pd.read_csv(source('fuel.csv'), parse_dates=['date'], index_col='date').sort_index()
    assert quotes.index.is_unique and quotes.loc['2022':].index.to_series().diff().dt.days.max() <= 9
    # A posted weekly tariff remains effective until the next change.
    days = quotes.asfreq('D', method='ffill').loc['2022-01-01':'2026-11-30'].copy()
    assert days.ron95_budi95.first_valid_index() == pd.Timestamp('2025-09-30')
    days['eligible'] = days.ron95_budi95.fillna(days.ron95)
    assert days.loc['2025-09-30':, 'eligible'].eq(1.99).all()
    policy = source('policy.md').read_text()
    assert '200 litres a month on 1 April 2026' in policy
    assert '300 litres from 1 September 2026' in policy
    assert '200 litres to 300 litres' in source('quota.md').read_text()
    columns = ['ron95', 'ron97', 'diesel', 'eligible']
    assert days[columns].notna().all().all()
    changes = days[columns].resample('MS').mean().pct_change(fill_method=None) * 100
    changes['market'] = changes[columns[:3]].mean(axis=1)
    return changes


def groceries():
    coverage = pd.read_csv(source('coverage.csv'), index_col='month')
    assert coverage.at['2026-10', 'first_date'] == '2026-10-10'
    assert coverage.at['2026-11', 'last_date'] == '2026-11-30'
    items = pd.read_csv(source('items.csv')).set_index('item_code')
    w = pd.read_csv(source('grocery.csv'), parse_dates=['week_start'])
    assert not w.duplicated(['item_code', 'week_start']).any() and w.week_start.dt.weekday.eq(0).all()
    # Keep Monday–Sunday windows inside a single reference month. Some weeks
    # contain fewer surveyed days. No December prices enter November.
    monday = w.week_start.dt.to_period('M')
    sunday = (w.week_start + pd.Timedelta(days=6)).dt.to_period('M')
    use = (monday == sunday) & (monday <= TARGET.to_period('M')) & (w.n_shops >= 100)
    filtered = w.loc[use].assign(month=monday[use].dt.to_timestamp())
    panel = filtered.groupby(['month', 'item_code']).median_price.mean().unstack()
    assert panel.index.equals(pd.date_range('2022-01-01', TARGET, freq='MS'))
    ret = np.log(panel).diff().mul(100)
    result = {}
    for field, group in [('fresh_dry', ['BARANGAN SEGAR', 'BARANGAN KERING']), ('packed', ['BARANGAN BERBUNGKUS'])]:
        codes = items.index[items.item_group.isin(group)]
        matched = ret.loc[:, ret.columns.isin(codes)]
        result[field], result[field + '_n'] = matched.mean(axis=1), matched.count(axis=1)
    return pd.DataFrame(result)


def monthly(fx):
    x = pd.read_csv(source('cpi.csv'), parse_dates=['date'])
    bridge = pd.concat([fuel(), groceries()], axis=1).loc[MONTHS].copy()
    monthly_mid = fx.loc[:'2026-11-30'].resample('MS').mean()
    for lag in [1, 3]:
        bridge[f'usdmyr_{lag}m'] = monthly_mid.pct_change(lag, fill_method=None) * 100
    for name, code in [('headline', 'overall'), ('core', 'core_overall')]:
        group = x.loc[x.series.eq(code)].set_index('date').sort_index().loc['2021-02':]
        assert group.index.equals(pd.date_range('2021-02', '2026-10', freq='MS'))
        level = group['index'].reindex(pd.date_range('2021-02', TARGET, freq='MS'))
        # Carry holds the previous month level flat through the forecast month.
        bridge[f'{name}_carry'] = (level.shift() / level.shift(12) - 1) * 100
        bridge[f'{name}_mom'] = level.pct_change(fill_method=None) * 100
        bridge[f'{name}_yoy'] = group.yoy
        assert (level.pct_change(12, fill_method=None) * 100).loc[MONTHS[:-1]].round(1).eq(
            bridge.loc[MONTHS[:-1], f'{name}_yoy']).all()
    bridge['reported_expectation'] = np.nan
    for period, (_, _, _, pattern) in EXPECTATIONS.items():
        values = set(re.findall(pattern, source(period).read_text()))
        assert len(values) == 1
        bridge.at[pd.Timestamp(period + '-01'), 'reported_expectation'] = float(values.pop())
    # This independent public recap quotes the WSJ panel size and median.
    # Keep it out of both model inputs and historical cross-source proxies.
    recap = json.loads(source('poll.json').read_bytes())
    assert '17 Dec 2026' in recap['updatedLabel']
    poll = re.search(r"WSJ poll's median of ([0-9]+) economists has November CPI at ([0-9.]+)% y/y",
                     ' '.join(recap['paras']))
    assert poll and poll.groups() == ('10', '2.0')
    bridge.loc[TARGET, ['wsj_n', 'wsj_median']] = [int(poll[1]), float(poll[2])]
    return bridge


def local_curve():
    raw = json.loads(source('mgs.json').read_bytes())
    hist = raw['curves']['mgs']['hist']
    rate = np.array(hist['v'], dtype=float)[:, raw['key'].index(2)]
    mgs = pd.Series(rate, index=pd.to_datetime(hist['d'])).dropna()
    assert mgs.index[0] == pd.Timestamp('2023-12-14')
    assert mgs.index[-1] == pd.Timestamp(raw['asOf']) == pd.Timestamp('2026-12-15')
    return mgs


def release_panel(fx):
    calendar = dates().copy()
    calendar['period'] = calendar.index.strftime('%Y-%m')
    calendar = calendar.set_index('cpi')
    observed = calendar.index[:-1]
    assert len(observed) == 52 and observed.isin(fx.index).all()
    features = state(fx, y2=local_curve())
    keys = ['pre_date', 'fx_5d_pct', 'fx_21d_pct', 'fx_63d_pct', 'z_5d', 'z_21d', 'z_63d',
            'above_50', 'above_200', 'mom_20_sign', 'from_high_pct', 'from_low_pct',
            'rv_ratio', 'y2_date', 'y2_5_bp', 'y2_21_bp']
    events = features[keys].reindex(calendar.index)
    events.loc[RELEASE] = pd.Series(features.attrs['last'])[keys]
    assert events[keys[:-3]].notna().all().all() and events.pre_date.lt(events.index).all()
    assert not events.y2_date.gt(events.pre_date).any()
    assert (events.pre_date - events.y2_date).dt.days.max() <= 3
    for n in [0, 1, 5]:
        events[f'end{n}'] = fx.index.to_series().shift(-n)
        events[f'fx{n}'] = (fx.shift(-n) / fx.shift(1) - 1) * 100
    return calendar.join(events)


def build():
    # Metadata only, never execute archive code.
    assert 'session=1700&quote=rm' in source('clock.txt').read_text()
    fx = pd.read_csv(source('fx.csv'), parse_dates=['date'], index_col='date').middle.sort_index().loc['2020':CUT]
    assert fx.index.is_unique and fx.gt(0).all() and fx.index[-1] == CUT
    for name, data, label in [('bridge', monthly(fx), 'month'), ('releases', release_panel(fx), 'release')]:
        data.to_csv(ROOT / 'code' / f't08_{name}.csv', index_label=label, float_format='%.10f')
