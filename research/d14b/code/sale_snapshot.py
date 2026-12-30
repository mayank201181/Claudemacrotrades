"""Retrieve the Treasury record update and, on the run date only, the delayed TU mark.

Preserve the analytical cutoff. On later dates sale.py must use the published
quote CSV instead of replacing it with an unrelated futures observation.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
import urllib.request
import xml.etree.ElementTree as ET

import pandas as pd

from sale_inputs import C, keys
from sale_tu import latest

BASE = 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/'
XML = BASE + 'pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value_month=202612'
RUN = dt.date(2026, 12, 28)
TICKERS = ('ZT=F', 'ZTH27.CBT')


def fetch(url):
    q = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'})
    with urllib.request.urlopen(q,timeout=25) as resp:
        return resp.read()


def stamp(file):
    return dt.datetime.fromtimestamp(file.stat().st_mtime,dt.timezone.utc).isoformat()


def update_time():
    xml = C/'quote_monthly'
    if not xml.exists():
        xml.write_bytes(fetch(XML))
    tree = ET.parse(xml)
    entries = {r.findtext('.//{*}NEW_DATE')[:10]:r for r in tree.findall('{*}entry')}
    dates = sorted(d for d in entries if d<str(RUN))
    day = dates[-1]
    r = entries[day]
    when = pd.Timestamp(r.findtext('{*}updated'))
    curve = pd.read_csv(C/'par-yield-curve-rates-2026.csv')
    curve.index = pd.to_datetime(curve.Date,format='%m/%d/%Y')
    y = curve['2 Yr'].sort_index().loc[:day]
    value = float(r.findtext('.//{*}BC_2YEAR'))
    assert str(y.index[-1].date())==day and value==y.iloc[-1] and day=='2026-12-24'
    row = dict(series='BC_2YEAR',date=day,par_yield_pct=value,change_21_bp=round(100*y.diff(21).iloc[-1],6),
               record_updated_utc=when,record_updated_ny=when.tz_convert('America/New_York'),
               record_updated_sgt=when.tz_convert('Asia/Singapore'),entry_id=r.findtext('{*}id'),
               retrieved_utc=stamp(xml),url=XML,sha256=hashlib.sha256(xml.read_bytes()).hexdigest())
    pd.DataFrame([row]).to_csv('tables/1_cash_quote.csv',index=False)
    print('Treasury',day,value,'record updated',row['record_updated_ny'])


def meta(body):
    return json.loads(body)['chart']['result'][0]['meta']


def refresh():
    now = pd.Timestamp.now(tz='Asia/Singapore')
    if now.date()!=RUN:
        raise ValueError('The December 28 quote is a dated snapshot. Use the archived CSV.')
    path = Path('tables/1_receipts.csv')
    with path.open() as f:
        receipts = list(csv.DictReader(f))
    for ticker in TICKERS:
        row = next(r for r in receipts if r['key']==ticker)
        url = keys[ticker]
        raw = fetch(url)
        m = meta(raw)
        stored = C/ticker
        q = pd.Timestamp(m['regularMarketTime'],unit='s',tz='UTC').tz_convert('Asia/Singapore')
        assert q.date()==RUN and 'Mar-2027' in m['shortName'] and q<=pd.Timestamp.now(tz='Asia/Singapore')
        if stored.exists() and m['regularMarketTime']<meta(stored.read_bytes())['regularMarketTime']:
            print('Kept fresher cached quote',ticker)
            continue
        stored.write_bytes(raw)
        row.update(url=url,download_utc=stamp(stored),sha256=hashlib.sha256(raw).hexdigest(),status='ok')
        print(ticker,q,m['regularMarketPrice'],row['download_utc'])
    with path.open('w') as f:
        w = csv.DictWriter(f,fieldnames=list(receipts[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(receipts)
    latest()


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--refresh',action='store_true',help='Only on the run date. Refresh the two futures snapshots.')
    args=parser.parse_args()
    update_time()
    if args.refresh:
        refresh()
