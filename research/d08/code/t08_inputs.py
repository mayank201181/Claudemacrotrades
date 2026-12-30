"""Reconcile the Tokyo release calendar, prior forecasts and BoJ announcement dates.

Selected event metadata from C03 and C12, raw releases from dated public sources.
All output is in Tokyo calendar days, except explicit UTC times and NY FX marks.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import tarfile
from urllib.parse import urlsplit

from lxml import etree, html
import numpy as np
import openpyxl
import pandas as pd
import requests

from sources import CODE, WORK, END, NY, PINS, read_git, verify

ROOT = WORK / 't08'
DUE = pd.Timestamp('2026-12-24T23:30Z')
CUT = END.tz_localize(NY) + pd.Timedelta(hours=17)
REPOS = {'c12.csv': 'c12', 'events.csv': 'c03', 'calendar_schedule.csv': 'c03',
         'event_sources.csv': 'c03'}


def inputs():
    verify()
    ROOT.mkdir(exist_ok=True, parents=True)
    pins = pd.read_csv(CODE / 't08_sources.csv').set_index('file', verify_integrity=True)
    for key, r in pins.iterrows():
        path = ROOT / key
        u = urlsplit(r.url)
        assert path.name == key and u.scheme == 'https'
        assert u.hostname in {'raw.githubusercontent.com', 'codeload.github.com', 'stats.bis.org', 'www.mof.go.jp'}
        if key in REPOS:
            pin = PINS[REPOS[key]]
            assert u.path.startswith(f'/mayank201181/Claudemacrotrades/{pin}/research/{REPOS[key]}/')
            blob = read_git(pin, u.path.split(f'/{pin}/')[1])
            if not path.exists():
                path.write_bytes(blob)
            assert path.read_bytes() == blob
        elif not path.exists():
            req = requests.get(r.url, timeout=180, allow_redirects=False,
                               headers={'User-Agent': 'D08-public-research/1.0'})
            assert req.status_code == 200, (key, req.status_code)
            path.write_bytes(req.content)
        if sha256(path.read_bytes()).hexdigest() != r.sha256:
            # A new workbook can contain later auctions. Verify the historical date vector separately.
            assert key == 'jgb_auctions.xls', key
    # C03 and D08 used the same historical FF and supporting calendars.
    mapping = pd.read_csv(ROOT / 'event_sources.csv').set_index('file')
    for key in ['economic_events.csv', *[f'calendar-{y}.csv' for y in (2019, 2020, 2022, 2026)]]:
        alias = 'gb_events.csv' if key == 'economic_events.csv' else key
        assert pins.at[key, 'sha256'] == mapping.at[alias, 'sha256']
    return pins


def auctions():
    """Dates only. The latest monthly result and upcoming auction have separate MoF records."""
    sheet = pd.read_excel(ROOT / 'jgb_auctions.xls', sheet_name='2年債', header=None)
    assert sheet.iat[3, 1] == 'Auction Date'
    dates = pd.to_datetime(sheet.iloc[5:, 1]).loc[lambda d: d.between('2006-12-01', '2026-10-31')]
    assert dates.is_unique and dates.is_monotonic_increasing and len(dates) == 239
    assert sha256(chr(10).join(dates.dt.strftime('%Y-%m-%d')).encode()).hexdigest() == (
        '797941bebf82d13f4bfbdc540b38ed2727315e5ea6a3e6ca784960be297d4df2')
    november = html.fromstring((ROOT / 'mof_november.html').read_bytes())
    row, = [r for r in november.xpath('//tr') if '2-year(491)' in r.text_content()]
    assert 'Nov. 30, 2026' in row.text_content()
    notice = html.fromstring((ROOT / 'mof_20261217.html').read_bytes()).text_content()
    assert all(x in notice for x in ('2-Year JGBs', 'December 17, 2026', 'December 24, 2026',
                                     'January 4, 2027', 'About 2,800 billion yen'))
    return pd.DatetimeIndex(dates).union([pd.Timestamp('2026-11-30')])


def wire():
    """Identify only the relevant release records in the pinned FinancialJuice archive."""
    latest = {}
    dates = ['2026-07-31', '2026-10-02', '2026-11-27', '2026-12-18']
    paths = [f'/data/archive/2026/{d[5:7]}/{d}.json' for d in dates]
    with tarfile.open(ROOT / 'tape.tar.gz') as archive:
        for member in archive.getmembers():
            if not any(member.name.endswith(tail) for tail in paths):
                continue
            assert member.isfile()
            for row in json.load(archive.extractfile(member)):
                stamp = pd.Timestamp(row['published_at']).tz_convert('UTC')
                assert stamp <= CUT
                latest[str(row['guid'])] = (stamp, row['headline'])
    return latest


def upcoming(news):
    sched = pd.read_csv(ROOT / 'calendar_schedule.csv')
    q = sched[(sched.event == 'JP_TOKYO_CPI') & (sched.local_date == '2026-12-25')]
    assert len(q) == 1 and q.status.iat[0] == 'scheduled' and pd.Timestamp(q.release_utc.iat[0]) == DUE
    assert DUE.tz_convert('Asia/Singapore').strftime('%a %d %b %H:%M') == 'Fri 25 Dec 07:30'
    tv = json.loads((ROOT / 'global.json').read_text())
    tvtime = pd.Timestamp(tv['fetched'], unit='s', tz='UTC')
    assert tvtime <= CUT
    t = {r['id']: r for r in tv['events']}
    event = t['1001663600103']
    assert event['indicator'] == 'CPI Tokyo Ex fresh food YY'
    assert event['actual'] is None and pd.Timestamp(event['date']) == DUE
    survey, prior = event['forecast'], event['previous']
    assert (survey, prior) == (3.2, 2.9)
    te = json.loads((ROOT / 'te_until.json').read_text())
    assert te['timezone'] == 'UTC' and pd.Timestamp(te['generatedAt']) <= CUT
    row, = [v for v in te['sheets']['This Week'] if v['CountryCode'] == 'JP'
            and v['Event'] == 'Tokyo Core CPI YoY' and not v['Actual']]
    assert pd.to_datetime(row['Date']+' '+row['Time'], format='%Y-%m-%d %I:%M %p', utc=True) == DUE
    assert (row['Previous'], row['Consensus'], row['Forecast']) == ('2.9%', '3.2%', '3.0%')
    for src, key in [('forexfactory', 'ff_149933'), ('myfxbook', 'mfb_319417')]:
        cal = json.loads((ROOT / f'live_{src}_21days.json').read_text())
        assert pd.Timestamp(cal['updated_at']) <= CUT
        jp = {r['id']: r for r in cal['events'] if r['country'] == 'JPY' and not r['actual']}
        assert 'Tokyo Core CPI' in jp[key]['title'] and pd.Timestamp(jp[key]['datetime']) == DUE
        assert jp[key]['consensus'] == '3.2%' and jp[key]['previous'] == '2.9%'
        if src == 'forexfactory':
            assert jp['ff_148835']['consensus'] == '2.4%' and pd.Timestamp(jp['ff_148835']['datetime']) == DUE
            assert jp['ff_158544']['title'] == 'BOJ Gov Ueda Speaks'
            assert jp['ff_158544']['datetime'][:10] == '2026-12-24'
        else:
            assert jp['mfb_319319']['title'] == '2-Year JGB Auction'
            assert jp['mfb_319319']['datetime'] == '2026-12-24T03:35:00Z'
            for code, value in [('319413', '2.4%'), ('319414', '1.19'), ('319416', '2.5%')]:
                event = jp['mfb_' + code]
                assert event['consensus'] == value and pd.Timestamp(event['datetime']) == DUE
    boj = t['1001645337901']
    assert boj['referenceDate'][:10] == '2026-12-18'
    assert (boj['actual'], boj['forecast'], boj['previous']) == (1.5, 1.5, 1.25)
    stamp, h = news['9900024']
    assert 'Actual 1.5% (Forecast 1.5%, Previous 1.25%)' in h
    assert news['9900011'][0] == stamp == pd.Timestamp('2026-12-18T02:53:06Z')
    assert 'to 1.50% from 1.25%' in news['9900011'][1]
    return stamp


def boj_panel(stamp):
    """Use announcement dates, not the later effective changes in BIS WS_CBPOL."""
    cols = ['event', 'date', 'action', 'delivered_bp', 'release_utc', 'source']
    b = pd.read_csv(ROOT / 'c12.csv', usecols=cols, parse_dates=['date'])
    b = b[b.event.eq('JP_BOJ')].copy()
    assert b.date.is_unique and b.date.max() == pd.Timestamp('2026-10-30')
    b = b[b.date.ge('2006-01-01')]
    hikes = b[b.delivered_bp.gt(0)].copy()
    assert len(hikes) == 8 and set(hikes.date) == set(b.loc[b.action == 'hike', 'date'])
    bis = pd.read_csv(ROOT / 'boj.csv', index_col='TIME_PERIOD', parse_dates=['TIME_PERIOD'])
    assert bis.index.max() == pd.Timestamp('2026-12-15') and bis.REF_AREA.eq('JP').all()
    eff = bis.OBS_VALUE[bis.OBS_VALUE.diff() > 0].loc['2006':]
    assert len(eff) == len(hikes)
    hikes['effective'] = eff.index
    hikes['bis_rate_pct'] = eff.values
    assert (hikes.effective-hikes.date).dt.days.between(0, 6).all()
    # March 2024 changes policy regime. Use the BoJ call-rate upper bound convention in C12.
    assert hikes.loc[hikes.date.eq('2024-03-19'), 'delivered_bp'].iat[0] == 20
    new = dict(event='JP_BOJ', date=stamp.tz_convert('Asia/Tokyo').tz_localize(None).normalize(),
               delivered_bp=25, source='FinancialJuice 9900024 and 9900011', action='hike',
               release_utc=stamp.strftime('%Y-%m-%dT%H:%M:%SZ'))
    hikes = pd.concat([hikes, pd.DataFrame([new])], ignore_index=True)
    hikes.to_csv(CODE / 't08_hikes.csv', index=False)
    return hikes, pd.DatetimeIndex(b.date).union([new['date']])


def captured(row, file):
    """Use the C03 forecast field locator. Ignore any subsequent survey revisions."""
    assert sha256(file.read_bytes()).hexdigest() == row.quote_sha256
    key = row.quote_locator
    if file.suffix == '.xml':
        xml = etree.fromstring(file.read_bytes(), parser=etree.XMLParser(no_network=True, resolve_entities=False))
        event = xml.findall('event')[int(key.rsplit(' ', 1)[-1])-1]
        assert event.findtext('title') == row.quote_title and not event.findtext('actual')
        value = event.findtext('forecast')
    elif file.suffix == '.ics':
        text = re.sub(r'\r?\n[ \t]', '', file.read_text())
        uid = 'UID:' + key.split('/')[0] + '\n'
        event, = [entry for entry in text.split('BEGIN:VEVENT') if uid in entry]
        if key.startswith('fx678-'):
            line, = [s for s in event.split(r'\n') if '东京核心CPI年率' in s]
            assert '公布: -' in line
            value = re.search(r'预测: ([.\d]+)', line)[1]
        else:
            assert ('Tokyo Core CPI' in event or '东京CPI(除生鲜食品)' in event)
            assert ('Actual: ' in event or '今值: --' in event)
            value = re.search(r'(?:Forecast|预期): ([.\d]+)%', event)[1]
    elif file.suffix == '.xlsx':
        book = openpyxl.load_workbook(file, read_only=True, data_only=True)
        sheet, number = key.split('!F')
        line = book[sheet][int(number)]
        assert line[2].value == row.quote_title and line[3].value is None
        value = line[5].value
        book.close()
    else:
        assert file.suffix == '.json'
        doc = json.loads(file.read_text())
        if isinstance(doc, list):
            item = doc[int(key[1:-1])]
            assert item['title'] == row.quote_title and not item.get('actual')
            value = item['forecast']
        else:
            item, = [v for v in doc['events'] if v['id'] == key]
            assert not item['actual'] and item['title'] == row.quote_title
            value = item['consensus']
    return float(str(value).rstrip('%'))


def verify_captures(t, pins):
    assert t.timing.isin(['pre_release', 'retrospective']).all()
    dated = t[t.timing.eq('pre_release')]
    assert len(dated) == 31
    for row in dated.itertuples():
        release = pd.Timestamp(row.release_utc)
        assert release - pd.Timedelta(days=7) <= pd.Timestamp(row.capture_utc) < release
        assert pd.Timestamp(row.commit_utc) < release
        source, = [name for name in pins.index if name.startswith('quote-' + row.release_local_date + '.')]
        assert pins.at[source, 'url'] == row.quote_source
        assert captured(row, ROOT / source) == row.consensus
        t.at[row.Index, 'capture_file'] = source


def _num(s):
    return float(s.rstrip('%'))


def calendar(pins, news):
    """239 distinct prints. FF extends the C03 monthly record by two calendar years."""
    cols = ['event', 'release_local_date', 'release_utc', 'actual', 'consensus', 'surprise',
            'capture_utc', 'commit_utc', 'quote_source', 'quote_title', 'quote_sha256', 'quote_locator',
            'archive_source', 'archive_locator', 'actual_basis', 'archive_consensus', 'timing',
            'qualifying_quotes', 'distinct_pre_values']
    records = pd.read_csv(ROOT / 'events.csv', usecols=cols)
    t = records[records.event.eq('JP_TOKYO_CPI')].copy()
    verify_captures(t, pins)
    t.index = pd.to_datetime(t.release_utc, utc=True)
    assert t.index.is_unique and t.index.is_monotonic_increasing
    ff = pd.read_csv(ROOT / 'economic_events.csv', low_memory=False,
                     names=['time', 'ccy', 'impact', 'title', 'actual', 'forecast', 'previous'])
    ff = ff[ff.ccy.eq('JPY')].copy()
    ff['utc'] = pd.to_datetime(ff.time, utc=True)
    q = ff[ff.title.eq('Tokyo Core CPI y/y')].set_index('utc', verify_integrity=True)
    common = t.index.intersection(q.index)
    assert len(q) == 231 and len(t) == 215 and len(common) == 207
    assert q.loc[common].actual.map(_num).eq(t.loc[common].actual).all()
    assert q.loc[common].forecast.map(_num).eq(t.loc[common].consensus).all()
    assert t.loc[common].archive_source.eq('gb_events.csv').all()
    pre = q[q.index.year < 2009]
    add = pd.DataFrame(index=pre.index)
    add['actual'] = pre.actual.map(_num)
    add['consensus'] = add['archive_consensus'] = pre.forecast.map(_num)
    add['timing'], add['actual_basis'] = 'retrospective', 'calendar_first_proxy'
    add['surprise'] = (add.actual-add.consensus).round(2)
    add['archive_locator'] = pre.time
    add['archive_source'] = 'gb_events.csv'
    t = pd.concat([add, t])
    t.index.name = 'release_utc'
    assert len(t) == 239 and t.index.strftime('%H:%M:%S').unique().tolist() == ['23:30:00']
    t['event'] = t.index.tz_convert('Asia/Tokyo').normalize().tz_localize(None)
    local = t.release_local_date.dropna()
    assert (local == t.loc[local.index].event.dt.strftime('%Y-%m-%d')).all()
    t['ref_month'] = t.event.dt.to_period('M') - t.event.dt.day.le(10).astype(int)
    assert list(t.ref_month) == list(pd.period_range('2007-01', '2026-11', freq='M'))
    t['ref_month'] = t.ref_month.astype(str)
    for item, label in [('Unemployment Rate', 'jobs'), ('National Core CPI y/y', 'national'),
                        ('Household Spending y/y', 'spending')]:
        aux = ff[ff.title.eq(item)].set_index('utc', verify_integrity=True)
        t[label] = aux.actual.reindex(t.index)
        t[label + '_consensus'] = aux.forecast.reindex(t.index)
    for row in t[~t.index.isin(q.index)].itertuples():
        date = row.event.strftime('%Y-%m-%d')
        if row.archive_source.startswith('calendar-'):
            table = pd.read_csv(ROOT / row.archive_source)
            table = table[(table['Cur.'] == 'JPY') & (table.Date == date) & (table.Time == '07:30')]
            meta = table[table.Event.str.startswith('Tokyo Core CPI (YoY)')]
            assert len(meta) == 1 and _num(meta.Actual.iat[0]) == row.actual
            assert _num(meta.Forecast.iat[0]) == row.consensus
            jobs = table[table.Event.str.startswith('Unemployment Rate')]
            if len(jobs):
                t.loc[row.Index, ['jobs', 'jobs_consensus']] = jobs.iloc[0][['Actual', 'Forecast']].values
        else:
            assert row.actual_basis == 'wire_print'
            timestamp, h = news[row.archive_locator.split()[-1]]
            assert 0 <= (timestamp - row.Index).total_seconds() < 60
            values = re.search(r'Tokyo Core CPI YoY Actual ([.\d]+)% \(Forecast ([.\d]+)%', h)
            assert float(values[1]) == row.actual and float(values[2]) == row.archive_consensus
            if date in ('2026-07-31', '2026-10-02'):
                uid = '9701442' if date == '2026-07-31' else '9788456'
                jobtime, h = news[uid]
                assert 0 <= (jobtime-row.Index).total_seconds() < 60
                job = re.search(r'Unemployment Rate Actual ([.\d]+%) \(Forecast ([.\d]+%)', h)
                t.loc[row.Index, ['jobs', 'jobs_consensus']] = job[1], job[2]
    t['archive_source'] = t.archive_source.replace('gb_events.csv', 'economic_events.csv')
    t.loc[t.actual_basis.eq('wire_print'), 'archive_source'] = 'tape.tar.gz'
    assert (t.actual - t.consensus).round(3).eq(t.surprise).all()
    t['sign'] = np.select([t.surprise.gt(0), t.surprise.lt(0)], ['Hot', 'Soft'], default='In line')
    t['quote_to_release_minutes'] = (t.index - pd.to_datetime(t.capture_utc, utc=True)).dt.total_seconds()/60
    return t.drop(columns=['quote_source', 'quote_sha256', 'release_local_date', 'release_utc'])


def build():
    pins = inputs()
    news = wire()
    stamp = upcoming(news)
    hikes, decisions = boj_panel(stamp)
    t = calendar(pins, news)
    dates = pd.DatetimeIndex(hikes.date)
    idx = dates.searchsorted(t.event, side='left') - 1
    assert (idx >= 0).all()
    t['prior_hike'] = dates[idx]
    t['elapsed_days'] = (t.event - t.prior_hike).dt.days
    t['hike28'] = t.elapsed_days.between(1, 28)
    t['same_day_boj'] = t.event.isin(decisions)
    t['christmas'] = t.event.dt.strftime('%m-%d').eq('12-25')
    assert (t.prior_hike < t.event).all() and t.hike28.sum() == 6
    assert t.christmas.sum() == 3 and not t[t.christmas].hike28.any()
    assert t.loc[t.hike28, 'prior_hike'].nunique() == 6
    assert (DUE.tz_convert('Asia/Tokyo').tz_localize(None).normalize() - dates[-1]).days == 7
    t.index = t.index.strftime('%Y-%m-%dT%H:%M:%SZ')
    t.index.name = 'release_utc'
    t = t.reset_index().set_index('event', drop=False)
    t.to_csv(CODE / 't08_releases.csv', index=False, float_format='%.10g', date_format='%Y-%m-%d')
    return t


if __name__ == '__main__':
    print(build().groupby(['hike28', 'sign']).size())
