"""Reproduce the dated evidence master. This file never opens a market path.

A reporter's manual reading of the oil and trade archives is encoded directly
in events.csv. For the other series, see news/replay.py and the source notes.
"""
from __future__ import annotations
import argparse
from collections import Counter
import csv
from pathlib import Path
from datetime import datetime
from decimal import Decimal
import re

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
HEAD = ('date time_utc precision kind entity polarity description scheduled expectedness '
        'actual consensus unit surprise source source_date evidence').split()
POLICY = 'date time_utc entity change_bp source evidence'.split()
YEN = {
    # The file ending is on US time. The dated Reuters story ID and the MOF
    # operation date agree in Japan. The mirror's nominal "UTC" is unsafe.
    '2010-09-15':('2010-09-14.pkl',56,'idUSTKX00699420100915',461),
    '2011-08-04':('2011-08-03.pkl',109,'idUST9E7IP02120110804',467),
    '2011-10-31':('2011-10-30.pkl',102,'idUSTRE79U08L20111031',469),
}


def read(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def save(path, fields, rows):
    with path.open('w',encoding='utf-8',newline='') as f:
        w = csv.DictWriter(f,fieldnames=fields,lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def sources():
    result = {}
    for area in ('asia','macro','fx','trade','yen'):
        for info in read(HERE/area/'receipts.csv'):
            key = (area,info['file'])
            if key in result or Path(info['file']).name != info['file']:
                raise ValueError('Duplicate or malformed input name')
            assert re.fullmatch('[0-9a-f]{64}',info['sha256']) and info['url'].startswith('https://')
            datetime.fromisoformat(info['retrieved_utc'])
            result[key] = info
    return result


def check(news,policy):
    urls = {r['url'] for r in sources().values()}
    urls.update(r['url'] for r in read(OUT/'sources/asia_policy_source.csv'))
    assert len({(r['date'],r['kind']) for r in news}) == len(news)
    assert len({(r['date'],r['entity']) for r in policy}) == len(policy)
    for row in [*news,*policy]:
        assert row['source'].split('#')[0] in urls, row['source']
        assert '2005-01-01' <= row['date'] <= '2026-12-24' and row['evidence']
        datetime.strptime(row['date']+' '+row['time_utc'],'%Y-%m-%d %H:%M')
    for r in news:
        k=int(r['kind'])
        assert set(r)==set(HEAD)
        assert r['description'] and r['entity'] and r['expectedness'] and r['scheduled'] in ('yes','no')
        assert r['polarity'] in ('1','-1') and (k in (11,12) or r['polarity']=='1')
        assert r['precision'] in ('date','hour','minute','retrospective')
        if r['precision']=='hour':
            assert r['time_utc'].endswith(':59')
        if r['source_date']:
            datetime.strptime(r['source_date'],'%Y-%m-%d')
        if not r['actual']:
            assert not r['consensus'] and not r['surprise'] and k not in (3,4,5,6)
            continue
        actual, poll, delta = [Decimal(r[field]) for field in ('actual','consensus','surprise')]
        assert actual-poll == delta and r['unit'], r
        if k==3:
            assert delta>=Decimal('.1')
        elif k==4:
            assert delta<=-50
        elif k in (5,6):
            assert r['entity'] in ('Fed','ECB','BoJ','BoE')
            assert delta*(1 if k==5 else -1)>0
            assert r['unit']=='bp' or (r['entity']=='BoE' and r['unit']=='net hike votes' and abs(delta)>=1)
        elif k==8:
            assert delta<0
        elif k==11:
            assert (poll>0 and abs(delta)*4>=poll and int(r['polarity'])*delta>0
                    if r['unit']=='CNY bn' else delta<0)
    count = Counter(int(r['kind']) for r in news if r['precision']!='retrospective')
    assert set(count)==set(range(1,13)) and min(count.values())>=15
    assert {r['entity'] for r in news if r['kind']=='12'}==set('KRW INR IDR TWD MYR CNH JPY'.split())
    print(len(news),'records,',len({r['date'] for r in news}),'distinct UTC dates,',sum(count.values()),
          'public,',len(policy),'response-calendar entries')


def combine(macro,asia,fx,trade):
    dates = read(asia/'news.csv')
    receipts = sources()
    for row in dates:
        if row['kind']=='12' and row['date'] in YEN:
            f,ix,wire,mof = YEN[row['date']]
            assert row['entity']=='JPY' and row['precision']=='retrospective' and row['polarity']=='-1'
            row.update(precision='date',source_date=row['date'],source=receipts['yen',f]['url'],
                       description='Japan’s finance minister confirmed intervention to sell yen and buy dollars.',
                       expectedness='Unscheduled confirmation. No dated poll.',
                       evidence=f'Reuters mirror #{ix}, {wire}. Dated story and MOF daily row {mof} agree. '
                                'US archive day differs, discard its clock. Tokyo day end.')
    fx_days = {}
    for r in sorted(read(fx/'news.csv')+read(HERE/'fx/rules.csv'),key=lambda r:(r['date'],r['time_utc'])):
        if r['date'] in fx_days:
            assert r['date']=='2020-03-12' and r['entity']=='INR' and fx_days[r['date']]['entity']=='CNH'
            continue
        fx_days[r['date']]=r
    dates += read(macro/'news.csv')+list(fx_days.values())
    dates += [r for r in read(trade) if r['kind'] in ('1','2','9','10')]
    dates.sort(key=lambda r:(r['date'],r['time_utc'],int(r['kind'])))
    policy = read(macro/'policy.csv')+read(asia/'china_policy.csv')+read(OUT/'sources/asia_policy.csv')
    policy.sort(key=lambda r:(r['date'],r['time_utc'],r['entity']))
    check(dates,policy)
    return dates,policy


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input-root',type=Path,help='External source workspace with group subdirectories')
    p.add_argument('--write',action='store_true')
    a=p.parse_args()
    root=a.input_root
    if root is None:
        if a.write:
            p.error('A full set of inputs is required.')
        check(read(OUT/'events.csv'),read(OUT/'policy.csv'))
    else:
        rows,answers=combine(root/'macro_events',root/'asia_fiscal',root/'fx_evidence',root/'supply_trade/news.csv')
        for name,fields,records in [('events',HEAD,rows),('policy',POLICY,answers)]:
            dest=OUT/(name+'.csv')
            if a.write:
                save(dest,fields,records)
            assert read(dest)==records
