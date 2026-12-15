"""MUFG AM inception files. No network access, cache, logging or embedded balances.

Issuer FAQ on the public CSV
https://faq1.am.mufg.jp/answer/69521516510d55dd129adf63/
Published CP932 field layout
https://web-dev.hatenablog.com/entry/python/csv/clean/ts/mb
"""
import csv
import io
import re
import unicodedata

import numpy as np
import pandas as pd


def _text(value):
    return ''.join(unicodedata.normalize('NFKC', value).split()).casefold()


def _number(x, cash=False):
    s = _text(x)
    if cash and s in {'', '-', '--', '―', '−'}:
        return 0.0
    if not re.fullmatch(r'(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?', s):
        raise ValueError('Invalid MUFG numerical field')
    return float(s.replace(',', ''))


def parse(raw, fund):
    """Return the issuer's own reinvested NAV. Amounts are converted into yen."""
    if not isinstance(raw, bytes) or len(raw) > 8_000_000:
        raise ValueError('Unexpected MUFG payload')
    enc = 'utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'cp932'
    reader = csv.reader(io.StringIO(raw.decode(enc)), strict=True)
    title = next(reader, [])
    header = next(reader, [])
    if len([x for x in title if x.strip()]) != 1 or not title or not fund.get('name'):
        raise ValueError('Missing MUFG identity')
    # Some old distributable labels omit the suffix added when the Japan-inclusive
    # developed-market class was introduced. Never coalesce different hedge classes.
    wanted = _text(fund['name'])
    allowed = {wanted}
    if str(fund.get('id')) in {'250910', '252653'}:
        allowed.add(wanted.removesuffix('(除く日本)'))
    if _text(title[0]) not in allowed:
        raise ValueError('Unexpected MUFG class')
    expected = ['基準日', '基準価額(円)', '基準価額(分配金再投資)(円)', '分配金(税引前)(円)', '純資産総額(億円)']
    if [_text(h) for h in header] != expected:
        raise ValueError('Unexpected MUFG units or schema')
    records = []
    for row in reader:
        if not row:
            continue
        if len(row) != 5 or not re.fullmatch(r'[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}', row[0].strip()):
            raise ValueError('Unexpected MUFG date row')
        records.append([row[0].strip(), _number(row[1]), _number(row[2]),
                        _number(row[3], cash=True), _number(row[4]) * 100_000_000])
    if len(records) < 2:
        raise ValueError('Insufficient MUFG history')
    q = pd.DataFrame(records, columns=['date', 'nav', 'tr', 'cash', 'assets'])
    q.index = pd.to_datetime(q.pop('date'), format='%Y/%m/%d')
    if (not q.index.is_unique or not (q.index.is_monotonic_increasing or q.index.is_monotonic_decreasing)
            or not np.isfinite(q.to_numpy()).all() or (q[['nav', 'tr']] <= 0).any().any()):
        raise ValueError('Invalid MUFG observations')
    return q.sort_index()
