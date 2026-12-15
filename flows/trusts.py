"""Japan issuer exports. No transport, retention or publication in this module."""
import csv
from io import BytesIO, StringIO
import json
import re
import unicodedata

import numpy as np
import pandas as pd

# Match by the title in the CSV itself. Multiple share classes can use the same benchmark.
AMOVA = {
    '642320': 'インデックスファンドNYダウ30（アメリカ株式）',
    '645013': 'インデックスファンドNASDAQ100（アメリカ株式）',
    '645067': 'インデックスファンドS&P500（アメリカ株式）',
    '645073': 'Tracers S&P500配当貴族インデックス（米国株式）',
    '645115': 'Tracers S&P500トップ10インデックス（米国株式）',
    '645127': 'Tracers S&P1000インデックス（米国中小型株式）',
    '645143': 'Tracers DJ USディビデンド100（米国高配当株式）年４回分配型',
    '645150': 'ＤＣ米国株式（高配当）インデックスファンド',
    '645184': 'Tracers NASDAQ100インデックス（毎月決算・予想分配金提示型）',
    '654353': '日興ＵＳグローイング・ベンチャーファンド',
    '940259': 'インデックスファンド海外株式ヘッジなし（ＤＣ専用）',
    '945083': 'インデックスファンドMSCIオール・カントリー（全世界株式）',
    '945084': 'Tracers MSCIオール・カントリー・インデックス（全世界株式）',
    '958387': 'インデックスファンド海外株式（ヘッジなし）',
}


def _name(title):
    return ''.join(unicodedata.normalize('NFKC', title).split())


def _validate(q):
    if len(q) < 2 or q.index.has_duplicates or q.index.hasnans or (q.index.weekday > 4).any():
        raise ValueError('Invalid Japan valuation dates')
    q = q.astype(float).sort_index()
    if not np.isfinite(q).all().all() or (q < 0).any().any() or (q.nav <= 0).any():
        raise ValueError('Invalid Japan valuation')
    if 'shares' in q:
        if ((q.shares % 1 != 0) |
                ((q.nav*q.shares-q.assets).abs() > np.maximum(10., q.assets*.0002))).any():
            raise ValueError('ETF unit reconciliation')
    else:
        if (q.tr <= 0).any():
            raise ValueError('Nonpositive reinvested NAV')
        check = q.tr.pct_change(fill_method=None) - ((q.nav + q.cash) / q.nav.shift() - 1)
        if (check.abs() > .003).any():
            raise ValueError('Distribution and total-return series disagree')
    return q


def amova(raw, code):
    rows = csv.reader(StringIO(raw.decode('utf-8-sig')))
    title = next(rows)
    if len(title) != 1 or _name(title[0]) != _name(AMOVA[code]):
        raise ValueError('Unexpected Amova fund')
    if next(rows) != ['基準日','基準価額（円）','前日比（円）','分配金（税引前）（円）',
                      '純資産総額（億円）','基準価額（税引前分配金再投資ベース）（円）']:
        raise ValueError('Unexpected Amova units or fields')
    q = pd.DataFrame([row for row in rows if row], columns=['day','nav','change','cash','assets','tr'])
    q.index = pd.to_datetime(q.pop('day'), format='%Y-%m-%d')
    q.pop('change')
    q.cash = q.cash.replace('', '0')
    q.assets = q.assets.astype(float)*100_000_000
    return _validate(q)


def smdam(raw, code):
    page = raw.decode('utf-8-sig')
    if (not code.isdigit() or f'rel="canonical" href="https://www.smd-am.co.jp/fund/{code}/"' not in page
            or '純資産総額' not in page or '百万円' not in page or '再投資基準価額' not in page):
        raise ValueError('Unexpected SMDS class or currency units')
    matches = re.findall(r"window\.chart\s*=\s*JSON\.parse\('([^']+)'\)", page)
    if len(matches) != 1:
        raise ValueError('Expected a single SMDS chart')
    data = json.loads(matches[0])
    if not isinstance(data, list) or len(data) != 4:
        raise ValueError('SMDS series contract changed')
    series = {}
    for name, pairs in zip(('nav','tr','assets','cash'), data):
        if not isinstance(pairs, list):
            raise ValueError('SMDS daily rows missing')
        q = pd.DataFrame(pairs, columns=['date','value'])
        q.index = pd.to_datetime(q.date, format='%Y-%m-%d')
        if q.index.has_duplicates or q.value.isna().any() or q.index.hasnans:
            raise ValueError('Duplicate or missing SMDS entries')
        series[name] = q.value
    q = pd.DataFrame(series)
    q.cash = q.cash.astype(float).fillna(0)
    q.assets = q.assets.astype(float)*1_000_000
    return _validate(q)


def ssga_jp(raw, code):
    x = pd.read_excel(BytesIO(raw), sheet_name='navhist', header=None, engine='openpyxl')
    if (str(x.iat[1,1]) != code.upper() or x.iat[2,1] != 'JPY' or
            list(x.iloc[4, :4]) != ['基準日','基準価額','発行済受益権口数','純資産総額']):
        raise ValueError('Unexpected SPDR Japan class or fields')
    q = x.iloc[5:, :4].copy()
    q.columns = ['day','nav','shares','assets']
    q = q[q.iloc[:,1:].notna().any(axis=1)].copy()
    q.index = pd.to_datetime(q.pop('day'), format='%Y年%m月%d日')
    return _validate(q)


def parse(raw, fund):
    if fund['currency'] != 'JPY':
        raise ValueError('Only JPY data fields supported')
    return {'amova_trust': amova, 'smdam': smdam, 'ssga_jp': ssga_jp}[fund['issuer']](raw, fund['code'])
