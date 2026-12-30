"""Separately identified Asian local cuts, domestic observations and proxies.

No New York rolls or 08 Singapore claims. 'onshore' contains the publisher's
domestic observations. 'regional' and 'kl' are third-country snapshots for
separate sensitivity work only. All prices in local units per USD.
"""
from __future__ import annotations

import base64
from hashlib import sha256
from io import BytesIO
import json
import re
import tarfile
from urllib.parse import quote

import exchange_calendars as xc
import numpy as np
import pandas as pd

from public import AS_OF, ROOT, get, save

RAW = 'https://raw.githubusercontent.com/'
KOREA = (RAW + 'Jayden-Jaehoon/bayesian/3504b2b3608491a4385c727ed3298bbc5f22dd00/'
         + quote('강규호교수님책/2장 깁스샘플링/data/usd_krw_raw.csv', safe='/'))
RECENT = RAW + 'lloydknam/econ-dashboard/d0b12db5d9997b0a94538864486d3cc7f53df9b6/'
KOREA_TAIL = RECENT + 'data/hist/731Y003-d2cdca86.json'
KOREA_CONFIG = RECENT + 'config/ecos-series.json'
KOREA_LABEL = (RAW + 'alphaeveryday/edge/4a952f0854444e2285220c6c8c7b9cc4bc413022/'
               'apps/engine/data-pipeline/tests/fixtures/source_observations/live/ecos_usd_krw_ecos_731Y003.json')
KOREA_NEWS = RAW + 'CSID-DGU/2020-1-CECD02-Muruk-3/0fb55237c48846ea4106eb1936c47f27b1c7e398/crawling_data/'
KOREA_HOURS = KOREA_NEWS + quote('2016년/8월/2016-08-01.csv', safe='/')
KOREA_CSAT = KOREA_NEWS + quote('2016년/11월/2016-11-17.csv', safe='/')
KOREA_FIRST = KOREA_NEWS + quote('2018년/1월/2018-01-02.csv', safe='/')
INDIA = (RAW + 'analyticsazimuth-ux/Project-1-USD-INR-Currency-Exchange-Rate/'
         'bf768389471b241db14f2dd473defd495fc45c2e/')
INDIA_CHECK = (RAW + 'interestandprinciples/India-Macro/'
               '4406927c178de116d0e38fb196eb141cdc8955ce/data/reference_rates.json')
CBC = (RAW + 'lineofflight/frankfurter/6edb70041f8cace8ce7be4b1fdba3dde6c78c2ce/'
       'spec/vcr_cassettes/cbc.yml')
TAIWAN = RAW + 'black-knight-research/Dashboard/5c1fd9b514a588ff552b30c13cef984b96cf12c6/taiwan/'
TAIWAN_TAIL = TAIWAN + 'data/raw/usdntd_ref.csv'
TAIWAN_LABEL = TAIWAN + 'scripts/fetch.py'
TWD_NEWS = ('https://codeload.github.com/CountChu/InvDatabase-0-raw-news/tar.gz/'
            'ad33129b3ea0f2f50f6e7d71d56a9819cbeac7f7')
BNM = RAW + 'sasateguh/vintaj-my/417a28953a650fa1739590051f46aac81651f7c1/bnm/'
KL_META = BNM + 'meta/exchangerates_daily_{}.json'
KL_DATA = BNM + 'sejarah/exchangerates_daily_{}.parquet'
CALENDAR = {'KRW': 'XKRX', 'TWD': 'XTAI', 'MYR': 'XKLS', 'IDR': 'XIDX', 'PHP': 'XPHS'}
# RBI release IDs behind the OTC session changes. Exclude exchange-traded
# hours. The pre-2020 archive has labelled opens and closes but no exact
# timestamp, so do not impose modern clocks on the earliest years.
RBI_ARCHIVE = (RAW + 'imsovikde/rbi-regulatory-archive-1991-2026/'
               '689afedd821624316adec9a47562d81ef0db8176/data/Press-Releases/')
RBI_HOURS = {
    '2020/2020-04-03_Press-Release_49627_RBI Notifies Changes in Market Hours.md':
        '354ba8f94c2fcab31e5583129dfa86751c2e35003c5f5f11279ec3b5a9f6de4f',
    '2020/2020-04-16_Press-Release_49680_RBI reviews the Market Hours.md':
        'cc96b8a543ac630a21dddce8b00c5649d73e9a5817de74eb1c935216a5ab2f55',
    '2020/2020-04-30_Press-Release_49749_RBI Extends Truncated Market Hours.md':
        '55d3e7501a37f0ded9ef6458feabb28cabe452c9ecd4f5bc7895cf7614f2c6cc',
    '2020/2020-10-08_Press-Release_50475_Trading hours on October 09, 2020.md':
        'd4432a19ac250ea2e2789bd33dce7621cc6da00da50ccb5fa394d8b4ef2b5902',
    '2020/2020-11-02_Press-Release_50604_RBI Increases Market Trading Hours.md':
        'a392814eec31f08f41449dc313eccd5bf5cd55051acd9b650f65a3942d0f538c',
    '2022/2022-04-11_Press-Release_53553_RBI Increases Market Trading Hours.md':
        '0840ac142042752306c3c3d7031f7fc9289c6c4da4e6eb5da2aafb0e83ba9023',
    '2022/2022-12-07_Press-Release_54822_RBI Extends Market Trading Hours.md':
        '328f247e8a521b98ecb7fe54a8b34fe3c194e7b8c36ce1688bdb4bf464fe2109',
    '2025/2025-06-25_Press-Release_60701_Recommendations of the Working Group on Comprehensive Review of Trading and Settlement Timings of Various Markets Regulated by the Reserve Bank.md':
        '88cfb8660d8bc387820b777f1e12dcf3193735d1322e9e8891c451a0a124db96',
    '2023/2023-02-08_Press-Release_55180_RBI Extends Market Trading Hours.md':
        'd1eec77248ab89626dcfa1d8fdfb9e4e4c2151ff42df2cfe9b5da761d3af6c36',
}
PINS = {
    **{RBI_ARCHIVE + quote(path, safe='/'): digest for path, digest in RBI_HOURS.items()},
    KOREA: 'f42f25fb205e417e687f9d7909081264e71eb0674ea537ea798e2bd6e3ca3d51',
    KOREA_TAIL: '07fa89c98147bba8c6e065448e8bdfca9d8b7f6bd645817b4d49e3d7bb5ced22',
    KOREA_CONFIG: '506bed0afd1dad49d79e15347d8941c2621a6ca8d9bddfafd6ec8da03c1bee36',
    KOREA_LABEL: '7e1dc9334ffcfaf95534682625c7e833ffad386a10477c239c3e5282657ac9cb',
    KOREA_HOURS: 'e42a422794e09e6e04d5efd6b540a1a864057f52d1fde4392cebb5f5df9bc1fd',
    KOREA_CSAT: '83fcc085809fd4a51dc03f93f0a5f01cc2b8d0476f6d9b07417c40ccf9f46568',
    KOREA_FIRST: '6df357a04de5c3507ba79e28640a48a85338e2f65f231dbc92c97abfbb5c6510',
    INDIA + 'data/data.xlsx': 'e848edfd6e476cb73137fd0adc0d0b015ff933501599860ac64c3be62e49e504',
    INDIA + 'README.md': 'f6ffb0b0b28008662183df303707a892ce6873586dfdd1e3fe4b4324085934b9',
    INDIA_CHECK: 'acb2a7112623acadb6d7ecef37dcf5cddbf4f7eb7f4823abfdda4df949ebd0fc',
    CBC: '41313f99f6364740662673ce207a89fca2b924e321379dcafcdfd0f884f154a8',
    TAIWAN_TAIL: '7fb653c8bc050b7d316e13a1f6bf5f5782268575dfbaa46358a3ccf2dc46cdb0',
    TAIWAN_LABEL: 'adfdb693d1c7a84f853b2fb704550d41208619195ed24f23bf3cf49e5f9b7e5e',
    TWD_NEWS: 'fca90adfb517beccb7c0bdaa056ccd1878e4efcb93adfe23195b65e7e820b95d',
    KL_META.format('0900'): '1afa54e3440b481d53c746cb3d5ecc2e97a01185cfa95103675668f000229fe0',
    KL_META.format('1700'): 'e128ade0f1ac9f37cd345fa150c36b66c15668146b1919ab6d87a48e67f00e0d',
    KL_DATA.format('0900'): '88087472ee13cedb2184de82f713ecca2bc18625259aef8a55bbc21c67abdba2',
    KL_DATA.format('1700'): '47c7aae29d5c9dc26f49bb937cd277d9caff88cd3e01056456f28163f2324299',
}
FIELDS = ['open', 'high', 'low', 'close']
KRW_FIELDS = ['원/달러(시가)', '원/달러(고가)', '원/달러(저가)', '원/달러(종가 15:30)']


def pinned(url):
    raw = get(url, timeout=80)
    if sha256(raw).hexdigest() != PINS[url]:
        raise ValueError('Changed onshore source ' + url)
    return raw


def calendar(symbol):
    return xc.get_calendar(CALENDAR[symbol], start='2000-01-01', end=AS_OF).sessions


def validate_dates(x, saturdays=False):
    idx = x.index
    if (x.empty or idx.has_duplicates or not idx.is_monotonic_increasing
            or idx.hasnans or (idx.weekday >= (6 if saturdays else 5)).any()):
        raise ValueError('Invalid onshore dates')
    if not np.isfinite(x.stack()).all() or (x.stack() <= 0).any():
        raise ValueError('Invalid local FX quote')
    return x


def korea_candles(raw):
    table = pd.read_csv(BytesIO(raw), encoding='utf-8-sig', dtype=str)
    if (list(table.columns[:4]) != ['통계표', '계정항목', '단위', '변환']
            or not table.iloc[:4, 0].str.startswith('3.1.1.3.').all()
            or table.iloc[:4, 1].tolist() != KRW_FIELDS
            or not table.iloc[:4, 2].str.strip().eq('원').all() or not table.iloc[:4, 3].eq('원자료').all()):
        raise ValueError('Expected ECOS USD/KRW local OHLC and regular-close labels')
    # Ignore the distinct 02:00 next-morning close and non-USD currency rows.
    data = table.iloc[:4, 4:].T
    data.columns = FIELDS
    data.index = pd.to_datetime(data.index, format='%Y.%m.%d')
    data = data.apply(lambda x: pd.to_numeric(x.str.replace(',', '', regex=False))).astype(float)
    return validate_dates(data.dropna(how='all'))


def korea_closes(history, metadata, example):
    """The dashboard stores only an item code. Require a second ECOS
    source-observation fixture matching that code to the regular local cut.
    """
    spec = [d for d in metadata if d['series_id'] == '731Y003']
    labels = example['StatisticSearch']['row']
    if (len(spec) != 1 or spec[0]['cycle'] != 'D' or spec[0]['unit'] != '원'
            or spec[0]['stat_code'] != '731Y003' or spec[0]['item_code1'] != '0000003'
            or (history['s'], history['f']) != ('731Y003', 'D')
            or not labels or any((r['STAT_CODE'], r['ITEM_CODE1'], r['ITEM_NAME1'], r['UNIT_NAME'])
                                  != ('731Y003', '0000003', KRW_FIELDS[-1], '원') for r in labels)):
        raise ValueError('Unverified ECOS close identity')
    data = pd.DataFrame(history['h'], columns=['day', 'close'])
    data.index = pd.to_datetime(data.pop('day'), format='%Y%m%d')
    return validate_dates(data.astype(float))


def splice(candles, closes, overlap):
    """Only append dates beyond the first file after an exact overlap test."""
    both = pd.concat([candles.close, closes.close], axis=1, join='inner').dropna()
    if len(both) != overlap or not both.iloc[:, 0].eq(both.iloc[:, 1]).all():
        raise ValueError('Unconfirmed close splice')
    return pd.concat([candles, closes.loc[closes.index > candles.index[-1], ['close']]]).sort_index()


def checked_open(candles):
    valid = (candles.high.gt(candles.low) & candles.open.between(candles.low, candles.high)
             & candles.close.between(candles.low, candles.high))
    result = candles.copy()
    # A malformed range cannot validate an open. Preserve the independently
    # labelled regular close, exactly as for an opening failure in cash indices.
    result.loc[~valid, ['open', 'high', 'low']] = np.nan
    return result


def sessions_frame(data, sessions, domestic=True):
    """Include FX-only days for direct domestic releases. Restrict foreign
    snapshots to local scheduled trading days. Keep holes in the series.
    """
    dates = sessions[(sessions >= data.index[0]) & (sessions <= data.index[-1])]
    if domestic:
        dates = dates.union(data.index)
    result = data.reindex(index=dates, columns=FIELDS)
    result['missing'] = result[FIELDS].isna().all(axis=1).astype(int)
    result['usable'] = (result.open.notna() & result.close.notna()).astype(int)
    return result


def local_tape(candles, closes, sessions, overlap):
    return sessions_frame(splice(checked_open(candles), closes, overlap), sessions)


def korea():
    for url, key, phrase in (
            (KOREA_HOURS, 'oid=001&aid=0008579176', '30분 연장된 서울 외환시장'),
            (KOREA_CSAT, 'oid=001&aid=0008828537', '외환시장은 개장 시간만'),
            (KOREA_FIRST, 'oid=214&aid=0000794589', '서울외환시장도 한 시간 늦은')):
        news = pd.read_csv(BytesIO(pinned(url)))
        row = news.loc[news['기사 링크'].str.endswith(key, na=False)]
        if len(row) != 1 or row['날짜'].iloc[0] != url[-14:-4] or phrase not in row['기사 내용'].iloc[0]:
            raise ValueError('Unverified Seoul session change')
    candles = korea_candles(pinned(KOREA))
    closes = korea_closes(*[json.loads(pinned(url)) for url in (KOREA_TAIL, KOREA_CONFIG, KOREA_LABEL)])
    tape = local_tape(candles, closes, calendar('KRW'), 680)
    notes = ('BOK ECOS 731Y003. FX-only dates retained. XKRX checks for holes. '
             'Regular domestic close item 0000003, no 02:00 extension. '
             'Yonhap 2016-08-01 records the 30-minute extension from 15:00 to 15:30 KST. '
             'Actual opens allow late starts, e.g. 10:00 KST on 2016-11-17 and 2018-01-02. '
             'High/low for inventory. '
             f'Opens through {candles.index[-1].date()}, {int(candles.open.count() - tape.open.count())} '
             'failed OHLC checks. Close-only extension matches all 680 overlapping dates. '
             'Daily local observations, no Singapore or New York intraday marks.')
    return save('KRW', tape, 'Bank of Korea ECOS via ' + KOREA + ' | ' + KOREA_TAIL,
                'Seoul opening print to regular close (modern 15:30 KST)', notes, 'onshore')


def india_candles(raw, verification, overlap):
    """Verify dates independently on the reference column, then discard it.
    RBI high/low headers are reversed on much of this extract. Sorting the
    two printed endpoints does not change any opening or closing observation.
    """
    cols = ['Interbank ' + name.title() + ' Rate' for name in FIELDS]
    candles = raw[cols + ['RBI Reference Rate']]
    candles = candles.mask(candles.isin([' -', '-']))
    candles = candles.apply(pd.to_numeric).astype(float)
    candles = validate_dates(candles.loc[candles.index.weekday < 5])
    reference = candles.pop('RBI Reference Rate')
    matched = pd.concat([reference, verification], axis=1, join='inner').dropna()
    if len(matched) != overlap or not matched.iloc[:, 0].eq(matched.iloc[:, 1]).all():
        raise ValueError('RBI reference date check failed')
    candles.columns = FIELDS
    limits = candles[['high', 'low']]
    candles['high'] = limits.max(axis=1, skipna=False)
    candles['low'] = limits.min(axis=1, skipna=False)
    # Quarantine the internally contradictory 2010-01-11 record (range
    # exceeds 30%, published close >20% away from same-file reference).
    # On 2 Aug 2024 all four prints disagree with both the RBI reference
    # and the independent Fed H.10 print by a full rupee. No imputation.
    candles.loc[candles.index.isin(pd.to_datetime(['2010-01-11','2024-08-02'])), :] = np.nan
    return checked_open(candles)


def india():
    for path in RBI_HOURS:
        if b'Press-Releases_' not in pinned(RBI_ARCHIVE + quote(path, safe='/')):
            raise ValueError('RBI session release missing')
    if b'financial_markets.r691_daily_interbank_forex_rates_usd_vis_a_vis_inr' not in pinned(INDIA + 'README.md'):
        raise ValueError('Expected RBI DBIE interbank table')
    raw = pd.read_excel(BytesIO(pinned(INDIA + 'data/data.xlsx')), sheet_name='data', index_col='Date')
    check = pd.DataFrame(json.loads(pinned(INDIA_CHECK))['rates']['USD']).set_index('date').rate
    check.index = pd.to_datetime(check.index)
    data = india_candles(raw, check, 235)
    tape = sessions_frame(data, data.index)
    notes = ('RBI DBIE r691. All weekday release rows including reference-only holes. '
             'RBI reference used only for the independent date check (235 exact matches). '
             'Printed bounds sorted, malformed opens withheld, 2010-01-11 and 2024-08-02 quarantined. '
             'RBI OTC hours were 09–17 IST just before 2020-04-07, then 10–14 '
             '(10–16 on 2020-10-09), 10–15:30 from 2020-11-09, 09–15:30 from 2022-04-18. '
             'Earlier hours vary. Session labels only, no quote/trade or auction claim.')
    return save('INR', tape, 'RBI DBIE via ' + INDIA + 'data/data.xlsx | ' + INDIA_CHECK,
                'Mumbai interbank opening and closing rates (IST)', notes, 'onshore')


def cbc_rates(raw):
    """Decode only the pinned HTTP response body, without deserializing YAML."""
    body = raw.split(b'string: !binary |-')[1].split(b'\n  recorded_at:')[0]
    doc = json.loads(base64.b64decode(b''.join(body.split()), validate=True))
    meta = doc['meta']
    if (meta['filename'] != 'BP01D01.px' or meta['sender'] != '中央銀行'
            or '台灣當日時間16:00各通貨銀行間即期交易的即時匯率' not in meta['note']):
        raise ValueError('Expected CBC 16 Taipei interbank observation')
    names = [c['data'] for c in doc['data']['structure']['Table1']]
    raw_data = pd.DataFrame(doc['data']['dataSets'])
    data = pd.DataFrame(index=pd.to_datetime(raw_data[0], format='%Y%m%d'))
    for symbol in ('TWD', 'IDR', 'MYR', 'PHP'):
        suffix = ('NTD' if symbol == 'TWD' else symbol) + '/USD'
        column, = [i for i, name in enumerate(names, start=1) if name.endswith(suffix)]
        values = raw_data[column]
        data[symbol] = pd.to_numeric(values.mask(values.eq('-'))).to_numpy()
    # One anomalous Sunday (2016-05-01). Never move it onto a weekday.
    data = data.loc[data.index.weekday != 6]
    return validate_dates(data.loc['2000':].astype(float), saturdays=True)


def twd_opens(blob, closes):
    """Only contemporaneous, explicitly stated Taipei opening prices.

    Validate against the previous observed domestic close using the change
    reported in the bulletin. Never derive a missing open from that change.
    The dispatch timestamp is later than the opening print.
    """
    prior = closes.dropna().sort_index().shift()
    daily = re.compile(r'新台幣開盤(?:(升|貶)([0-9.]+)(分|角)|持平)\s*為([1-5]\d(?:\.\d{1,3})?)元')
    wire = re.compile(r'台北外匯市場新台幣兌美元(?:匯率)?今天以([1-5]\d(?:\.\d{1,3})?)元開盤，([升貶])([0-9.]+)(分|角)')
    rows = []
    with tarfile.open(fileobj=BytesIO(blob), mode='r:gz') as archive:
        for member in archive:
            match = re.search(r'/news-(udn|yf)/(20\d\d-\d\d-\d\d)#\1\.json$', member.name)
            if not match or not member.isfile() or member.size > 5_000_000:
                continue
            source, date = match.groups()
            day = pd.Timestamp(date)
            for item in json.load(archive.extractfile(member)):
                stamp = str(item.get('time', ''))
                if not re.fullmatch(date + r' 09:[0-5]\d(?::[0-5]\d)?', stamp):
                    continue
                if source == 'udn' and item.get('media') == '經濟日報':
                    text = daily.fullmatch((item.get('title') or '').strip())
                    if not text:
                        continue
                    sign, amount, unit, level = text.groups()
                elif source == 'yf' and item.get('media') == '中央社':
                    text = wire.search(item.get('content') or '')
                    if not text:
                        continue
                    level, sign, amount, unit = text.groups()
                else:
                    continue
                # An appreciation means fewer TWD per USD. 分 = 0.01, 角 = 0.1.
                change = float(amount or 0) * (.01 if unit == '分' else .1)
                implied = float(level) + (change if sign == '升' else -change)
                if day not in prior or not abs(prior[day] - implied) < 1e-7:
                    raise ValueError('TWD prior-close or publication date mismatch ' + date)
                rows.append((day, float(level), source, stamp[11:16]))
    if not rows:
        raise ValueError('No verified TWD opening observations')
    quotes = pd.DataFrame(rows, columns=['date', 'open', 'source', 'stamp']).groupby('date')
    if quotes.open.nunique().gt(1).any():
        raise ValueError('Conflicting TWD opening bulletins')
    receipt = quotes.stamp.agg(first_taipei='min', last_taipei='max')
    receipt['economic_daily'] = quotes.source.apply(lambda x: int(x.eq('udn').sum()))
    receipt['central_news_agency'] = quotes.source.apply(lambda x: int(x.eq('yf').sum()))
    receipt['prior_close_match'] = 1
    return quotes.open.first(), receipt


def taiwan():
    data = cbc_rates(pinned(CBC))
    label = pinned(TAIWAN_LABEL)
    if b'taifex.com.tw/enl/eng5/ccpDailyFXRate' not in label or b'usdntd_ref.csv' not in label:
        raise ValueError('Unverified TAIFEX reference provenance')
    tail = pd.read_csv(BytesIO(pinned(TAIWAN_TAIL)), index_col='date', parse_dates=['date'])
    closes = validate_dates(tail.usdntd.to_frame('close'), saturdays=True)
    twd = splice(data.TWD.to_frame('close'), closes, 569)
    opens, checks = twd_opens(pinned(TWD_NEWS), twd.close)
    twd['open'] = opens
    both = ((checks.economic_daily > 0) & (checks.central_news_agency > 0)).sum()
    reports = checks.economic_daily.sum() + checks.central_news_agency.sum()
    if (len(opens), reports, both) != (267, 353, 67):
        raise ValueError('Unexpected Economic Daily or CNA opening coverage')
    (ROOT / 'fx').mkdir(parents=True, exist_ok=True)
    checks.to_csv(ROOT / 'fx' / 'twd_open_checks.csv')
    tape = sessions_frame(twd, calendar('TWD'))
    notes = ('CBC BP01D01 interbank spot. Working Saturdays retained, Sunday 2016-05-01 excluded. '
             'XTAI checks for holes. '
             'TAIFEX USD/NTD reference extension after CBC ends, 569 exact matches on overlap. '
             f'{len(opens)} stated opens {opens.index.min().date()} to {opens.index.max().date()}. '
             f'All {reports} Economic Daily and CNA dispatches match the prior close, {both} dual-source dates. '
             '09:xx Taipei publication after the print. No contemporaneous fill assumed.')
    yield save('TWD', tape, 'Taiwan CBC via ' + CBC + ' | ' + TAIWAN_TAIL + ' | ' + TWD_NEWS,
               'Taipei opening print and CBC 16:00 / matching TAIFEX reference', notes, 'onshore')
    for symbol in ('IDR', 'MYR', 'PHP'):
        tape = sessions_frame(data[symbol].to_frame('close'), calendar(symbol), domestic=False)
        notes = ('Sensitivity only. Taipei publication days intersected with ' + CALENDAR[symbol]
                 + ' regular days. No authenticated domestic venue, opening mark or local closing claim.')
        yield save(symbol, tape, 'Taiwan CBC BP01D01 via ' + CBC,
                   '16:00 Taipei interbank snapshot', notes, 'regional')


def kl_rates(data, meta, stamp):
    """Daily reference at the named hour, ringgit per one foreign unit.
    Use published middle rates within quoted bounds, never infer missing mids.
    """
    if (stamp not in ('0900', '1700') or meta['cite']['author'] != 'Bank Negara Malaysia'
            or meta['cite']['title'] != f'Daily Exchange Rates ({stamp})'
            or 'Kuala Lumpur Interbank Foreign Exchange Market' not in meta['methodology']
            or 'ringgit per 1 unit of foreign currency' not in meta['methodology']
            or data.vintaj_hingga.notna().any() or len(data) != meta['download']['csv']['n_rows']):
        raise ValueError('Unverified BNM timestamp, vintage or units')
    rates = {}
    for symbol in ('USD', 'IDR', 'PHP', 'TWD'):
        panel = data.pivot(index='date', columns='rate_type', values=symbol)
        panel.index = pd.to_datetime(panel.index)
        validate_dates(panel)
        rates[symbol] = panel.middle.where(panel.middle.between(panel.buying, panel.selling))
    return pd.DataFrame(rates)


def kl_tape(marks, symbol, sessions):
    if symbol == 'MYR':
        # Market-determined observations only, immediately after the USD peg.
        quotes = {k: rates.USD for k, rates in marks.items()}
        first = '2005-07-22'
    else:
        # MYR/USD divided by MYR/XXX at the SAME hour. Do not use the 09:00
        # ancillary pairs before the coverage start in the BNM catalogue.
        quotes = {k: rates.USD / rates[symbol] for k, rates in marks.items()}
        first = '2007-03-26'
    raw = pd.DataFrame(quotes).loc[first:]
    return sessions_frame(raw, sessions, domestic=(symbol == 'MYR'))


def malaysia():
    marks = {}
    for field, stamp in [('open', '0900'), ('close', '1700')]:
        data = pd.read_parquet(BytesIO(pinned(KL_DATA.format(stamp))), engine='pyarrow')
        marks[field] = kl_rates(data, json.loads(pinned(KL_META.format(stamp))), stamp)
    source = 'BNM interbank middle via ' + KL_DATA.format('0900') + ' | ' + KL_DATA.format('1700')
    notes = ('Published start/end references after the USD peg, from 22 July 2005. '
             'No 08:00 opening or executable quote assumption. XKLS checks for holes.')
    yield save('MYR', kl_tape(marks, 'MYR', calendar('MYR')), source,
               '09:00 and 17:00 Kuala Lumpur references', notes, 'onshore')
    for symbol in ('IDR', 'PHP', 'TWD'):
        notes = ('Sensitivity only. Same-stamp MYR/USD divided by MYR/' + symbol
                 + ', limited to ' + CALENDAR[symbol] + ' sessions. No domestic venue claim. '
                 'Six decimals on the non-USD leg' + (' cause coarse IDR rounding.' if symbol == 'IDR' else '.'))
        yield save(symbol, kl_tape(marks, symbol, calendar(symbol)), source,
                   '09:00 and 17:00 Kuala Lumpur synthetic cross', notes, 'kl')


if __name__ == '__main__':
    for record in (korea(), india(), *taiwan(), *malaysia()):
        print(*(record[k] for k in ('market', 'kind', 'first', 'last', 'rows', 'opens', 'closes', 'ohlc')))
