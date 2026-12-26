"""Build C33 public news inputs 3–6 and a separate policy action calendar.

Python 3.11+, pyarrow, openpyxl. No return, market, or positioning input is
used. Only the listed date, announcement and change fields are read from C12.
To replay from a clean folder use macro_news.py, receipts.csv and --fetch.
All dates below refer to the sources' releases, never the reference month.
"""
import argparse
import csv
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal as D, ROUND_HALF_UP
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import openpyxl
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent
END = '2026-12-24'
NY = ZoneInfo('America/New_York')
FIELDS = ('date,time_utc,precision,kind,entity,polarity,description,scheduled,expectedness,'
          'actual,consensus,unit,surprise,source,source_date,evidence').split(',')
PFIELDS = 'date,time_utc,entity,change_bp,source,evidence'.split(',')
NAMES = {'US_FED':'Fed','EA_ECB':'ECB','GB_BOE':'BoE','JP_BOJ':'BoJ'}
KEYS = {v:k for k,v in NAMES.items()}
FF = {('USD','Federal Funds Rate'):'Fed', ('EUR','Main Refinancing Rate'):'ECB',
      ('GBP','Official Bank Rate'):'BoE', ('JPY','Overnight Call Rate'):'BoJ',
      ('JPY','BOJ Policy Rate'):'BoJ'}
TV = {('US','Interest Rate'):'Fed', ('EU','ECB Interest Rate Decision'):'ECB',
      ('GB','Interest Rate'):'BoE', ('JP','Interest Rate'):'BoJ'}
TEXT = {'Fed':'Fed funds target', 'ECB':'ECB main refinancing rate',
        'BoE':'BoE Bank Rate', 'BoJ':'BoJ short rate'}
RAW = 'https://raw.githubusercontent.com/'
DESK = RAW + 'mayank201181/Claudemacrotrades/'
C03 = DESK + '9d8052a742960f610468e3fbab950ae261984177/research/c03/'
C12 = DESK + 'ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/'
C21 = DESK + '7c2d526b037382f7bd6031206dfe3449eb6b4f6c/research/c21/'
C22 = DESK + 'b32e0f9553681425e390b85c2cd81a9651061b64/research/c22/'
INPUT = DESK + '7347b50e9ea982b251341c058608c93cbc1b2d0a/us_surveys/'
URL = {
    'c03.csv': C03+'events.csv',
    'c12.csv': C12+'events.csv',
    'c21.csv': C21+'data/events.csv',
    'c22.csv': C22+'tables/calendar_selected.csv',
    'jobs_vintage.csv': C21+'tables/payroll_vintages.csv',
    'cpi_vintage.csv': C22+'tables/vintage_cells.csv',
    'tv_us.csv': INPUT+'us_calendar_tradingview_20261226.csv',
    'tv_nonus.csv': INPUT+'nonus_calendar_tradingview_20261226.csv',
    'ff.csv': RAW+'amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv',
    'ukmpd.xlsx': 'https://www.bankofengland.co.uk/-/media/boe/files/working-paper/2023/measuring-monetary-policy-in-the-uk-the-ukmpesd.xlsx?la=en',
    'fedmonetary.parquet': RAW+'michaeltkiley/monetary_policy_surprises/2ca88e7c3650d603e76a22031970b28e72692412/replication_data/monetary_events.parquet',
    'irdrates.csv': RAW+'Interest-Rate-Decision/central-bank-interest-rates/de549a3c5aaaf9f5611b1cd0d31aa8a09550f68a/data/decisions.csv',
    'invest2016.csv': RAW+'yiyousiow000814/XAUUSD-Calendar-Agent/ae0ec72cdc79430b0e806a719496c33c7fded4a3/data/Economic_Calendar/2016/2016_calendar.csv',
    'japan.csv': RAW+'tsenga2/boj-meeting-analysis/21a7c3103054fc9256b038fb3a02d32abb942559/boj_combined_analysis.csv',
}


def table(name):
    with (ROOT/name).open(encoding='utf-8-sig', newline='') as f:
        for i, row in enumerate(csv.DictReader(f), 2):
            yield dict(row, record=i)


def write(name, keys, rows):
    with (ROOT/name).open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def verify(fetch):
    with (ROOT/'receipts.csv').open(encoding='utf-8') as f:
        pins = {r['file']:r for r in csv.DictReader(f)}
    for name, r in pins.items():
        assert name == Path(name).name and name not in ('news.csv','policy.csv','macro_news.py')
        assert r['url'].startswith((RAW, 'https://www.bankofengland.co.uk/'))
        if name in URL:
            assert URL[name] == r['url']
        else:
            assert name.startswith('pre_')
        path = ROOT/name
        if fetch and not path.exists():
            request = Request(r['url'], headers={'User-Agent':'C33 public macro research'})
            with urlopen(request, timeout=70) as resp:
                body = resp.read()
            if sha256(body).hexdigest() != r['sha256']:
                raise ValueError(f'{name} publisher changed. Restore exact snapshot.')
            path.write_bytes(body)
        if sha256(path.read_bytes()).hexdigest() != r['sha256']:
            raise ValueError(f'{name} hash mismatch')
    assert URL.keys() <= pins.keys()
    return pins


def number(x):
    return format(x, 'f').rstrip('0').rstrip('.') if '.' in format(x,'f') else str(x)


def num(x):
    return D(x.strip('<%K').replace(',','')) if x else None


def vote(s):
    up, down, held = map(int, s.split('-'))
    assert min(up,down,held) >= 0 and 7 <= sum((up,down,held)) <= 9
    return D(up-down)


def clocks():
    us = pq.read_table(ROOT/'fedmonetary.parquet', columns=['Date','date_time','Unscheduled'])
    fed = {r['Date'].date().isoformat():r['date_time'].replace(tzinfo=NY)
           .astimezone(timezone.utc).strftime('%H:%M')
           for r in us.to_pylist() if not r['Unscheduled']}
    book = openpyxl.load_workbook(ROOT/'ukmpd.xlsx', read_only=True, data_only=True)
    uk = book['surprises'].iter_rows(values_only=True, max_col=2)
    assert next(uk) == ('Datetime','isMPC')
    boe = {t.date().isoformat():t.strftime('%H:%M') for t, mpc in uk if t and mpc}
    book.close()
    jp = {}
    csv.field_size_limit(2000000)
    for r in table('japan.csv'):
        if r['date'][:4] in ('2007','2008'):
            section = r['text'].partition('開催日時')[2].partition('２．場')[0]
            times = re.findall(r'～(\d{1,2}:\d\d)', section[:140])
            if times:
                hh, mm = times[-1].split(':')
                jp[r['date']] = f'{int(hh)-9:02d}:{mm}'
    assert [jp[d] for d in ('2007-01-18','2007-02-21','2008-10-31','2008-12-19')]==['04:01','05:15','04:53','05:00']
    return fed, boe, jp


def crosscheck_quote(event, day, poll, c03, pins):
    r = c03.get((event,day))
    if not r or r['timing']!='pre_release':
        return ''
    assert r['capture_utc'] <= r['commit_utc'] < r['release_utc']
    assert r['quote_actual_field'] in ('blank','absent')
    assert urlsplit(r['quote_source']).hostname=='raw.githubusercontent.com'
    path = 'pre_'+day+'.'+r['quote_source'].rsplit('.',1)[-1]
    assert pins[path]['sha256']==r['quote_sha256'] and pins[path]['url']==r['quote_source']
    v = D(r['consensus'])
    check = 'same' if v == poll else 'alternate '+number(v)
    return f" C03 L{r['record']} pre-release poll {check} at {r['capture_utc']}."


def macro(c03, ff, pins):
    vintage = defaultdict(dict)
    for r in table('cpi_vintage.csv'):
        if r['series']=='CPILFESL' and r['query'].startswith('CPILFESL_'):
            vintage[r['vintage']][r['period']] = D(r['value'])
    payroll = {r['time_utc'][:10]:r for r in table('jobs_vintage.csv') if r['time_utc']}
    for file, series, title, event, kind, unit in (
       ('c22.csv','core_m','Core CPI m/m','US_CORE_CPI',3,'pp m/m'),
       ('c21.csv','NFP','Non-Farm Employment Change','US_NFP',4,'thousand jobs')):
        for r in table(file):
            if r['release']!=series or not r['actual'] or not r['consensus']:
                continue
            day = r['time_utc'][:10]
            if not '2005-01-01' <= day <= END:
                continue
            a, b = D(r['actual']), D(r['consensus'])
            gap = a-b
            if (kind==3 and gap < D('0.1')) or (kind==4 and gap > -50):
                continue
            stamp = datetime.fromisoformat(r['time_utc'])
            assert stamp.astimezone(NY).strftime('%H:%M')=='08:30' and stamp.utcoffset().total_seconds()==0
            i, t, act, poll = ff[day,title]
            assert r['source']=='FF' and (act,poll,t)==(a,b,r['time_utc'])
            if kind==3:
                year, month = map(int,r['period'].split('-'))
                prior = f'{year-1}-12' if month==1 else f'{year}-{month-1:02d}'
                change = (vintage[day][r['period']]/vintage[day][prior]-1)*100
                assert change.quantize(D('0.1'),rounding=ROUND_HALF_UP)==a
                desc = f"US core CPI rose {a}% m/m in {r['period']}, above the {b}% poll."
                check = 'C22 ALFRED CPILFESL day vintage rounded to one decimal.'
                expected = f'Archived consensus {b}% m/m, beat by {gap} pp.'
            else:
                v = payroll[day]
                assert D(v['alfred_first'])==a
                if v['philly_first']:
                    assert D(v['philly_first'])==a
                change = f'rose {a}k' if a>0 else f'fell {-a}k' if a<0 else 'were flat'
                desc = f"US nonfarm payrolls {change} in {r['period']}, against {b:+}k expected."
                check = 'C21 ALFRED PAYEMS day vintage'+(' and Philadelphia first vintage.' if v['philly_first'] else '.')
                expected = f'Archived consensus {b:+}k, missed by {-gap}k.'
            evidence = f"{file[:3].upper()} L{r['record']}, FF row {i}, 08:30 NY. {check}"
            evidence += crosscheck_quote(event, day, b, c03, pins)
            yield dict(zip(FIELDS,(day,r['time_utc'][11:16],'minute',kind,'US',1,desc,'yes',expected,
                                   number(a),number(b),unit,number(gap),URL[file],day,evidence),strict=True))


def build(pins):
    c03 = {(r['event'],r['release_local_date']):r for r in table('c03.csv')}
    c12 = {(r['bank'],r['date']):(r['record'],r['release_utc'][11:16],num(r['delivered_bp']))
           for r in table('c12.csv') if r['kind']=='decision' and r['event'] in NAMES}
    fed, boe, jp = clocks()
    ird = {(r['bank'],r['date']):r['time_utc'][11:16] for r in table('irdrates.csv')}
    ff, rates, votes, press = {}, {}, {}, {}
    with (ROOT/'ff.csv').open(newline='') as f:
        for i, (t, c, _, title, a, b, p) in enumerate(csv.reader(f),1):
            d, hhmm = t[:10], t[11:16]
            if not '2005-01-01' <= d <= END: continue
            if c=='USD' and title in ('Core CPI m/m','Non-Farm Employment Change'):
                ff[d,title] = i,t,num(a),num(b)
            if (c,title) in FF:
                bank = FF[c,title]
                assert (bank,d) not in rates
                rates[bank,d] = hhmm,num(a),num(b),num(p),'ff.csv',f'FF row {i}'
            if c=='GBP' and title=='MPC Official Bank Rate Votes' and a and b:
                votes[d,hhmm] = a,b,i
            if c=='JPY' and title=='BOJ Press Conference':
                press[d] = hhmm,i
    for fname in ('tv_us.csv','tv_nonus.csv'):
        for r in table(fname):
            c, title, d = r.get('country','US'), r['title'], r['date'][:10]
            if (c,title) not in TV or d>END or not r['actual']:continue
            bank = TV[c,title]
            if (bank,d) not in rates:
                rates[bank,d] = (r['date'][11:16],num(r['actual']),num(r['forecast']),num(r['previous']),
                                  fname,'TradingView id '+r['id'])
    news = list(macro(c03,ff,pins))
    actions = []
    for (bank,d), (i,t,move) in c12.items():
        if '2005-01-01' <= d < '2007-01-01' and move:
            note = f'C12 L{i}, scheduled. '
            if bank=='BoJ':
                note += f'Meeting end {t}Z only. Bound at 23:59 Tokyo.'
                t='14:59'
            elif bank=='ECB': note += 'MRO, 13:45 Frankfurt proxy.'
            else: note += 'USMPD' if bank=='Fed' else 'UKMPD'
            actions.append(dict(zip(PFIELDS,(d,t,bank,number(move),URL['c12.csv'],note),strict=True)))
    supplement = {r['Date']:r for r in table('invest2016.csv')
                  if r['Cur.']=='JPY' and r['Event']=='BoJ Interest Rate Decision'}
    for (bank,d), (t,a,b,p,file,loc) in sorted(rates.items()):
        evt = KEYS[bank]
        record = c03.get((evt,d))
        if record and record['archive_status']=='target_switch':
            continue
        if a is None: continue
        if bank=='BoJ' and b is None and d in supplement and record and record['consensus']:
            alt = supplement[d]
            assert a==num(alt['Actual']) and record['quote_source']=='calendar-2016.csv'
            b = num(alt['Forecast'])
            assert b==D(record['consensus'])
            loc += f", Investing 2016 L{alt['record']} poll"
            file = 'c03.csv'
        precision = 'minute'
        if bank=='Fed' and d in fed:
            loc += f', USMPD statement minute (FF {t}Z)' if fed[d]!=t else ', USMPD'
            t = fed[d]
        if bank=='BoE' and d in boe:
            if d=='2025-05-08':
                assert ird['boe',d]==t
                loc += f', FF and IRD {t}Z vs UKMPD {boe[d]}Z'
            else:
                loc += ', UKMPD'
                t=boe[d]
        if bank=='BoJ' and d in jp:
            if t < jp[d]:
                bound,idx = press[d]
                assert jp[d] < bound
                loc += f', FF {t}Z before {jp[d]}Z meeting end. Bound at end of presser hour (FF {idx})'
                t,precision = bound[:2]+':59','hour'
            else:
                loc += f', after {jp[d]}Z meeting end'
        if bank=='BoJ' and d=='2026-12-18':
            loc += f', {t}Z calendar placeholder. Bound at 23:59 Tokyo'
            t,precision='14:59','date'
        if record and record['release_utc'][11:16]==t:
            loc += f", C03 L{record['record']}"
        if p is not None and a!=p:
            move=(a-p)*100
            if (bank,d) in c12 and not (bank=='ECB' and d>='2014-06-01'):
                assert c12[bank,d][2]==move,(bank,d,move,c12[bank,d][2])
            elif (bank,d) not in c12 and d<='2026-12-16':
                loc += ', intermeeting'
            actions.append(dict(zip(PFIELDS,(d,t,bank,number(move),URL[file],loc+'.'),strict=True)))
        if b is None:continue
        if a!=b:
            label = TEXT[bank]
            if bank=='Fed' and d>='2008-12-16':label += ' upper bound'
            if bank=='BoJ' and d>='2024-03-19':label += ' upper end'
            desc = f'The {label} came in at {number(a)}% against a {number(b)}% forecast.'
            expected = f'Archived poll {number(b)}%, {number(abs(a-b)*100)} bp '+('above' if a>b else 'below')+' poll.'
            if bank=='Fed' and record and record['timing']=='pre_release':
                loc = loc.split(', C03 L')[0]+'.'+crosscheck_quote(evt,d,b,c03,pins)
            actual,cons,unit = a*100,b*100,'bp'
        elif bank=='BoE' and (d,t) in votes:
            s,f,j = votes[d,t]
            actual,cons,unit = vote(s),vote(f),'net hike votes'
            if actual==cons:continue
            desc = f'BoE Bank Rate matched the {number(a)}% poll but the MPC split {s} against {f} expected (hike-cut-hold).'
            expected = f'Archived vote poll {f}, net hike votes {actual-cons:+} vs poll.'
            loc += f', simultaneous FF vote row {j}'
            if d=='2026-06-18':
                tv=next(r for r in table('tv_nonus.csv') if r['date'][:10]==d and r['title']=='BoE MPC Vote Hike')
                loc += f", TV id {tv['id']} polled {tv['forecast']} hikes"
        else:continue
        kind = 5 if actual>cons else 6
        news.append(dict(zip(FIELDS,(d,t,precision,kind,bank,1,desc,'yes',expected,number(actual),
                        number(cons),unit,number(actual-cons),URL[file],d,loc.strip().rstrip('.')+'.'),strict=True)))
    news.sort(key=lambda r:(r['date'],r['time_utc'],r['kind']))
    actions.sort(key=lambda r:(r['date'],r['time_utc'],r['entity']))
    assert len(news)==len({(r['date'],r['kind']) for r in news})
    assert len(actions)==len({(r['date'],r['entity']) for r in actions})
    assert all(D(r['actual'])-D(r['consensus'])==D(r['surprise']) for r in news)
    write('news.csv',FIELDS,news)
    write('policy.csv',PFIELDS,actions)
    print('Inputs by kind and period',Counter((r['kind'],r['date'][:4]<'2019') for r in news))
    print('Inputs by bank and unit',Counter((r['entity'],r['unit']) for r in news))
    print('Policy action calendar',Counter(r['entity'] for r in actions))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fetch', action='store_true')
    build(verify(p.parse_args().fetch))
