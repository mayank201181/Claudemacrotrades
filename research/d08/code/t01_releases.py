"""Reconcile C03 surprises with the archived surveys, vintage index levels and simultaneous data."""
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import json
import re

from lxml import etree
import numpy as np
import openpyxl
import pandas as pd

from sources import END, NY
from t01_pricing import DIR, DUE, price_meetings
from t01_crowd import exposure
from common import price


def first_values():
    """For each announcement take the latest new month and its then-available prior level."""
    v = pd.read_csv(DIR / 'PCEPILFE.csv', dtype={'value': str}, parse_dates=['realtime_start', 'date'])
    hist = {d: g.sort_values('realtime_start') for d, g in v.loc[v.date >= '2011-01-01'].groupby('date')}
    result = {}
    for month, vintages in hist.items():
        if month < pd.Timestamp('2011-12-01'):
            continue
        now = vintages.iloc[0]
        prev = hist[month - pd.DateOffset(months=1)]
        base = prev.loc[prev.realtime_start <= now.realtime_start].iloc[-1]
        change = 100 * (Decimal(now.value) / Decimal(base.value) - 1)
        result[now.realtime_start] = float(change.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
    return pd.Series(result).sort_index()


def strict_quote(row):
    """Follow the C03 locator to the forecast field in the dated calendar capture."""
    f, = [f for f in DIR.glob(f'survey-{row.release_local_date}.*') if f.suffix != '.meta']
    assert sha256(f.read_bytes()).hexdigest() == row.quote_sha256
    key = row.quote_locator
    if f.suffix == '.xml':
        xml = etree.fromstring(f.read_bytes(), parser=etree.XMLParser(no_network=True, resolve_entities=False))
        entry = xml.findall('event')[int(key.split()[-1])-1]
        assert entry.findtext('title') == row.quote_title
        value = entry.findtext('forecast')
    elif f.suffix == '.ics':
        text = re.sub(r'\r?\n[ \t]', '', f.read_text())
        entry, = [x for x in text.split('BEGIN:VEVENT') if 'UID:' + key.split('/')[0] + '\n' in x]
        if key.startswith('fx678-'):
            line, = [s for s in entry.split(r'\n') if '核心PCE物价指数月率' in s]
            value = re.search(r'预测: ([.\d]+)', line)[1]
            assert '公布: -' in line
        else:
            assert 'PCE' in entry and ('Actual: ' in entry or '今值: --' in entry)
            value = re.search(r'(?:Forecast|预期): ([.\d]+)%', entry)[1]
    elif f.suffix == '.xlsx':
        book = openpyxl.load_workbook(f, data_only=True, read_only=True)
        sheet, number = key.split('!F')
        line = book[sheet][int(number)]
        assert line[2].value == row.quote_title and line[3].value is None
        value = line[5].value
        book.close()
    else:
        assert f.suffix == '.json'
        j = json.loads(f.read_text())
        if isinstance(j, list):
            entry = j[int(key[1:-1])]
            assert entry['title'] == row.quote_title
            value = entry['forecast']
        else:
            entry, = [item for item in j['events'] if item['id'] == key]
            assert not entry['actual']
            value = entry['consensus']
    return float(str(value).rstrip('%'))


def validate_releases(p):
    first = first_values()
    confirmed = p.actual_basis.eq('archived_ALFRED_first')
    assert confirmed.sum() == 174 and first.reindex(p.index).notna().eq(confirmed).all()
    assert np.allclose(first.loc[p.index[confirmed]], p.loc[confirmed, 'actual'])
    prior = p.timing.eq('pre_release')
    assert (prior | p.timing.eq('retrospective')).all()
    max_lag = pd.Timedelta(days=7)
    for row in p[prior].itertuples():
        t = pd.Timestamp(row.release_utc)
        assert t - max_lag <= pd.Timestamp(row.capture_utc) < t and pd.Timestamp(row.commit_utc) < t
        assert np.isclose(strict_quote(row), row.consensus)
    labels = ['time', 'currency', 'impact', 'name', 'value', 'forecast', 'previous']
    cal = pd.read_csv(DIR / 'economic_events.csv', names=labels, low_memory=False)
    cal = cal.loc[cal.currency.eq('USD')].copy()
    cal['utc'] = pd.to_datetime(cal.time, utc=True)
    daily = cal.loc[cal.name.eq('Core PCE Price Index m/m')].copy()
    daily.index = daily.utc.dt.tz_localize(None).dt.normalize()
    assert daily.index.is_unique
    daily = daily.reindex(p.index)
    assert daily.utc.notna().all()
    gap = daily.utc - pd.to_datetime(p.release_utc, utc=True)
    # The C03 clock is the 08:30 BEA embargo even on the 08:32 archive entry.
    assert gap[gap.ne(pd.Timedelta(0))].to_dict() == {pd.Timestamp('2012-10-29'): pd.Timedelta(minutes=2)}
    assert daily.value.str.rstrip('%').astype(float).eq(p.actual).all()
    p['ff_consensus'] = daily.forecast.str.rstrip('%').astype(float)
    assert p.index[p.ff_consensus.ne(p.consensus)].tolist() == [pd.Timestamp('2026-02-20')]
    assert p.ff_consensus[~prior].eq(p.consensus[~prior]).all()
    # Match on the scheduled minute, not merely on the day. Keep units in quoted fields.
    for key, matches in [('payroll', cal.name.eq('Non-Farm Employment Change')),
                         ('gdp', cal.name.str.fullmatch('(Advance|Prelim|Final) GDP q/q')),
                         ('durables', cal.name.eq('Durable Goods Orders m/m'))]:
        a = cal[matches].set_index('utc')
        assert a.index.is_unique
        rows = a.reindex(pd.to_datetime(p.release_utc, utc=True))
        p[key] = rows.name.values
        p[key + '_print'] = rows.value.values
        p[key + '_expected'] = rows.forecast.values
    # The earlier December analogue had two major releases 90 minutes before PCE.
    t = pd.Timestamp(p.at[pd.Timestamp('2014-12-23'), 'release_utc'])
    assert t == pd.Timestamp('2014-12-23T15:00Z')
    morning = cal.loc[cal.utc.eq(t - pd.Timedelta(minutes=90))].set_index('name')
    for title, actual, expected in [('Final GDP q/q', '5.0%', '4.3%'),
                                    ('Durable Goods Orders m/m', '-0.7%', '3.0%')]:
        assert morning.at[title, 'value'] == actual and morning.at[title, 'forecast'] == expected
    p['other_data'] = p[['payroll', 'gdp', 'durables']].notna().any(axis=1)
    p['gdp_durables'] = p.gdp.notna() & p.durables.notna()
    return p


def panel():
    cols = ['event', 'release_utc', 'release_local_date', 'actual', 'actual_basis', 'consensus',
            'surprise', 'surprise_unit', 'timing', 'evidence_period', 'capture_utc', 'commit_utc',
            'quote_sha256', 'quote_title', 'quote_locator', 'unscheduled']
    events = pd.read_csv(DIR / 'events.csv', usecols=cols)
    p = events[events.event.eq('US_CORE_PCE') & (events.release_local_date >= '2012-01-01')].copy()
    p.index = pd.DatetimeIndex(p.release_local_date, name='event')
    clocks = pd.to_datetime(p.release_utc, utc=True).dt.tz_convert(NY)
    assert (p.index <= END).all() and p.index.is_unique and p.index.is_monotonic_increasing
    assert clocks.dt.strftime('%H:%M').isin(['08:30', '10:00']).all()
    assert clocks.dt.tz_localize(None).dt.normalize().eq(p.index).all()
    assert p.surprise_unit.eq('pp').all() and (p.actual-p.consensus).round(10).eq(p.surprise).all()
    p = validate_releases(p)
    p = p.drop(columns=['event', 'release_local_date', 'unscheduled', 'quote_sha256', 'quote_title', 'quote_locator'])
    p['sign'] = np.select([p.surprise.lt(0), p.surprise.gt(0)], ['Soft', 'Hot'], default='In line')
    strip = price_meetings(events, p.index)
    assert strip.index.equals(p.index) and strip.hike_pct.gt(70).eq(strip.over70).all()
    assert (strip.y5_end - strip.quote_date).dt.days.eq(strip.source.eq('ZQ.c').astype(int)).all()
    assert strip.quote_date.le(strip.y5_end).all() and strip.y5_end.lt(strip.index).all()
    px = price('EURUSD')
    days = p.index.union([DUE.tz_localize(None).normalize()])
    cuts = pd.Series(px.index[px.index.searchsorted(days) - 1], index=days)
    crowd, legs = exposure(cuts)
    assert cuts.iloc[-1] == END
    return p.join(strip).join(crowd), crowd.iloc[-1], legs
