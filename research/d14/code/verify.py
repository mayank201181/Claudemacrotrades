"""Offline checks on the published D14 tables, independent of the data cache.

Use python3 -B code/verify.py from research/d14. --data skips the Markdown
and digest checks, --write records the deterministic coverage counts.
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from datetime import date,datetime
from zoneinfo import ZoneInfo
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
D = ROOT/'tables'
TASK = ROOT.parents[1]/'astra_tasks/D14_daily_2026-12-28.md'
SHA = '6fd5e9eac69ae4982c932917b284a8f89c008686aa07c5a766bdb9bcaa7e94be'
END = '2026-12-25'
H = {1:[0,1],4:[5,20],5:[5,10],6:[5,20],7:[0,1,2,4,19],8:[0,1],9:[0,1],12:[5,20]}


def read(key):
    with (D/(key+'.csv')).open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))


def close(x,y,tolerance=0.0001):
    return math.isclose(float(x),float(y),rel_tol=1.e-6,abs_tol=tolerance)


def pos(rows,field,negative=False):
    values=[float(r[field]) for r in rows if r[field]!='']
    return sum(x < 0 if negative else x > 0 for x in values),len(values)


def require(condition,*args):
    if not condition:
        raise ValueError(str(args))


def verify_files():
    require(hashlib.sha256(TASK.read_bytes()).hexdigest()==SHA,'task revision')
    for p in sorted(D.glob('*.csv')):
        with p.open(encoding='utf-8-sig',newline='') as f:
            reader=csv.reader(f,strict=True)
            header=next(reader)
            require(len(header)==len(set(header)) and len(header)>1,p.name,header)
            for line_no,row in enumerate(reader,2):
                require(len(row)==len(header),p.name,line_no,len(row))
    for r in read('source_receipts'):
        require(re.fullmatch('[a-f0-9]{64}',r['sha256']) and int(r['size'])>0,r['key'])
        require(r['url'].startswith(('https://','http://','git ','git:','origin/')),r['url'])
    for r in read('market_dates'):
        require(all(r['2026-12-'+str(j)] for j in (22,23,24,25)),r['key'],'missing audit')
        require(not r['last'] or r['last']<=END,r['key'],r['last'])


def paths(i):
    key='%02d_'%i
    s=read(key+'state_paths')
    split=read(key+'splits')
    dated=read(key+'targets')
    horizons=H.get(i,[0,1,2])
    valid=turns=0
    for r in s:
        loc=(i,r['asset'],r['anchor'],r['group'])
        require(r['state_date'] and r['state_date']<r['anchor']<=END,*loc,'state')
        require(r['yield_date']<=r['state_date'] and
                r.get('position','')<=r.get('published','')<=r['state_date'],*loc,'availability')
        require(r['pre']<=r['anchor'] and r['unit'] in ('bp','pct'),*loc,'pre')
        require({int(k[1:]) for k in r if re.fullmatch('d[0-9]+',k)}==set(horizons),*loc,'horizons')
        for h in horizons:
            k='d'+str(h)
            if not r[k]:
                require(not r[k+'_dec'] and not r[k+'_jan'],*loc,k,'unpriced leg')
                continue
            valid+=1
            start=r['pre']
            end=r[k+'_date']
            require(start and start<end<=END,*loc,k,'clock')
            if i in (1,8):
                require((date.fromisoformat(end)-date.fromisoformat(r['anchor'])).days<=2,*loc,k,'release')
            a,b=float(r['pre_px']),float(r[k+'_px'])
            calc=100*(b-a if r['unit']=='bp' else b/a-1)
            require(close(calc,r[k]),*loc,k,calc,r[k])
            if start[:4]!=end[:4]:
                turns+=1
                require(start<=r[k+'_turn']<end and r[k+'_turn'][:4]==start[:4],*loc,k,'turn date')
                x,y=float(r[k+'_dec']),float(r[k+'_jan'])
                require(close(x+y+(x*y/100 if r['unit']=='pct' else 0),calc),*loc,k,'turn return')
            else:
                require(not r[k+'_dec'] and not r[k+'_jan'],*loc,k,'spurious turn')
    for r in dated:
        require(r['as_of']<=END and r['yield_date']<=r['as_of'] and r.get('published','')<=r['as_of'],i,'target')
    formation=read(key+'formation_turns')
    for x in formation:
        require(x['start']<=x['dec_close']<x['end']<x['anchor']<=END,i,'formation turn',x)
        require(x['start'][:4]==x['dec_close'][:4]!=x['end'][:4],i,'lookback',x)
    for a in split:
        for prefix in ('','base_','matched_'):
            n,k=int(a[prefix+'n']),int(a[prefix+'above'])
            require(0<=k<=n and bool(a[prefix+'median'])==bool(n),i,'count',a)
        require(int(a['matched_n'])<=int(a['base_n']),i,'same state',a)
        if a['thin']:
            require(len(a['dates'].split())==int(a['n'])<=10,i,'thin',a)
        if a['split']=='all':
            require(a['base_n']==a['matched_n'] and a['base_median']==a['matched_median'],i,'base',a)
    for suffix in ['nearest','prior_nearest']:
        group=defaultdict(list)
        for r in read(key+suffix):
            require(r['anchor']<r['as_of']<=END and int(r['blocks'])>=3,i,suffix,r['asset'],r['anchor'])
            group[r['asset'],r['comparison'],r['as_of']].append(r)
        for g,rows in group.items():
            ranks=[int(a['rank']) for a in rows]
            dist=[float(a['distance']) for a in rows]
            require(len(rows)<=5 and ranks==list(range(1,len(rows)+1)) and dist==sorted(dist),i,suffix,g,ranks)
            require(len({a['anchor'] for a in rows})==len(rows),i,suffix,g,'duplicate')
            if suffix=='nearest':
                require(all(r['d'+str(h)] for r in rows for h in horizons),i,suffix,g,'missing outcome')
    return dict(topic=i,asset_labels=len(dated),labelled_anchors=len(s),priced_horizons=valid,
                crossing_horizons=turns,crossing_lookbacks=len(formation),comparisons=len(split),
                nearest_sets_before_outcome_filter=len(group),sets_with_five=sum(len(v)==5 for v in group.values()),
                nearest_rows=sum(len(v) for v in group.values()))


def headlines():
    # Recalculate each headline from the underlying dated rows.
    releases=read('01_releases')
    for r in releases:
        for prefix in ('','cc_'):
            k=prefix+'surprise'
            if r[k]:
                require(close(r[k],float(r[prefix+'actual'])-float(r[prefix+'cons'])),r['date'],k)
                if r[prefix+'z']:
                    require(close(r[prefix+'z'],float(r[k])/float(r[prefix+'sd'])),r['date'],'z')
    require(pos(releases,'surprise',True)==(553,1036),1)
    require(pos([r for r in releases if r['season']=='last Dec'],'surprise',True)==(11,19),1)
    for r in read('01_intake_paths'):
        require(close(float(r['cleared_dec_k'])+float(r['cleared_jan_k']),r['cleared_all_k']),1,r)
    paired=[r for r in read('02_paired_size') if r['asset']=='SOX' and r['group']=='shut']
    require(pos(paired,'difference_pp',True)==(6,8),2)
    beans=[r for r in read('03_windows') if r['asset']=='ZS=F' and r['group']=='pledge'
           and date.fromisoformat(r['d0_date']).weekday()==0]
    require(pos(beans,'first_gap')==(7,7) and pos(beans,'first_to_same')==(3,7),3)
    fixed=[r for r in read('04_paths') if r['group']=='fixed' and r['complete']=='True']
    five=[r for r in fixed if r['h']=='5']
    require(pos(five,'narrower')==(19,25) and pos(five,'closed')==(3,25),4)
    require(pos([r for r in fixed if r['h']=='20'],'closed')==(12,25),4)
    require([r['date'] for r in read('05_signals') if r['ABC']=='True']==['2026-12-23'],5)
    collapse=[r for r in read('05_paths') if r['h']=='10' and r['A']=='True' and r['dd']]
    require(len(collapse)==48 and close(median(float(r['dd']) for r in collapse),-.87009),5)
    b=[r for r in read('06_baskets') if r['selected']=='True']
    for h,n in [('5',11),('20',12)]:
        require(pos([r for r in b if r['h']==h],'closure')==(n,25),6,h)
    c=[r for r in read('07_paths') if r['asset']=='CNH=X']
    require(pos([r for r in c if r['group']=='episode'],'d19')==(1,13),7)
    require(pos([r for r in c if r['group']=='repeat'],'d19')==(26,55),7)
    keep=next(r for r in read('08_retention') if r['asset']=='TU' and r['sample']=='December hike'
              and r['metric']=='keep_m30_release_next')
    a=[r for r in read('08_marks') if r['asset']=='TU' and r['date'] in keep['dates'].split()]
    require(len(a)==6 and all(float(r['m30'])*float(r['release_next'])>0 for r in a),8)
    two=[r for r in read('09_marks') if r['asset']=='2y']
    dec=[r for r in two if r['group']=='festive']
    require(pos(dec,'stop_minus_prior_bp')==(13,13) and pos(two,'stop_minus_prior_bp')==(160,287),9)
    require(pos(dec,'proxy_tail_bp')==(8,12) and pos(two,'proxy_tail_bp')==(161,274),9)
    require([(r['date'],r['announced_usd_bn'],r['cut_et']) for r in read('09_schedule') if r['date'].startswith('2026-')]==
            [('2026-12-28','69','11:30'),('2026-12-28','70','13:00'),('2026-12-29','44','13:00')],9)
    yields=[r for r in read('10_responses') if r['type']=='hold' and r['leg']=='yield']
    require(pos([r for r in yields if r['group']=='hold'],'d0',True)==(11,12)
            and pos(yields,'d0',True)==(149,249),10)
    fx=[r for r in read('11_peer_paths') if r['group']=='announcement' and r['window']=='+1']
    require(pos(fx,'target_bp')==(24,36) and pos(fx,'buyer_bp',True)==(17,36),11)
    lows=[r for r in read('12_paths') if r['low']=='True']
    require(pos([r for r in lows if r['dec']=='True'],'d20')==(117,236),12)
    require(pos([r for r in lows if r['dec']=='False'],'d20')==(1267,2556),12)
    live=[r for r in read('12_current') if r['low']=='True']
    require(len(live)==19 and sum(r['class']=='FX' for r in live)==14,12)
    print('Dated-row checks passed for all twelve topics.')



def context_checks():
    clocks=read('window_clocks')
    for x in clocks:
        ny=datetime.fromisoformat(x['ny']).replace(tzinfo=ZoneInfo('America/New_York'))
        require(ny.astimezone(ZoneInfo('Asia/Singapore')).strftime('%Y-%m-%d %H:%M')==x['sgt'],'clock',x)
    for row in read('window_us_closes'):
        require(int(row['dec_sessions'])+int(row['jan_or_later_sessions'])==int(row['us_sessions']),row)
        require((row['end']<='2027-01-29')==(row['through_jan29']=='True'),row)
    require(sum(x['event']=='Initial Jobless Claims' for x in clocks)==4,'release calendar')
    reports={r['cftc_code']:r for r in read('tff_snapshot')}
    current=[r for r in reports.values() if r['current']=='True']
    require(len(current)==22,'TFF coverage')
    for r in current:
        require(r['last_position']=='2026-12-21' and r['published']=='2026-12-23',r['contract'])
        require(int(r['longs'])-int(r['shorts'])==int(r['net']) and 0<=float(r['rank_3y'])<=100,r['contract'])
    refs={r['asset']:r for r in read('01_targets')}
    for ticker,code in [('ZT=F','042601'),('ZN=F','043602'),('EURUSD=X','099741')]:
        require(close(refs[ticker]['net'],reports[code]['net']) and
                close(refs[ticker]['pctile'],reports[code]['rank_3y']),ticker)
    for k,all_dates,ordinary in [('01','all surveyed','unflagged'),('08','all','ordinary')]:
        panel=read(k+'_intraday_splits')
        by_cell={(z['asset'],z['sample'],z['split'],z['metric']):z for z in panel}
        require(len(panel)==len(by_cell),'duplicate cell',k)
        for r in panel:
            for label,split,prefix in [(ordinary,'all','ordinary_'),(all_dates,r['split'],'matched_'),
                                       (ordinary,r['split'],'matched_ordinary_')]:
                a=by_cell.get((r['asset'],label,split,r['metric']))
                if not a:
                    require(r[prefix+'n']=='0',k,label,split)
                    continue
                for col in ('n','above','median','abs_median'):
                    require(r[prefix+col]==a[col],k,label,split,col)
    print('Publication times, TFF positions and same-state intraday bases verified.')


def documents():
    scan=(ROOT/'stands_out.md').read_text()
    d=json.loads((ROOT/'codex_research.json').read_text())
    require([r['topic'] for r in d]==list(range(1,13)),'topics')
    require(len(re.findall(r'^- ',scan.split('## 1 ·')[0],re.M))<=8,'too many bullets')
    expected={'topic','headline','n','base_rate','caveat','assets','as_of','why_rejected'}
    for i,t in enumerate(d,1):
        require(set(t)==expected and isinstance(t['n'],int) and t['n']>0 and t['assets'] and
                all(isinstance(v,str) and v for v in t['assets']) and bool(t['headline']) and
                t['caveat'] and t['base_rate'] and isinstance(t['why_rejected'],str),i,'digest schema')
        require(date.fromisoformat(t['as_of']).isoformat()<=END,i,'price cutoff')
        chart=f'charts/t{i:02}.png'
        require(scan.count(']('+chart+')')==1 and '## '+str(i)+' ·' in scan,i,'chart or topic')
        raw=(ROOT/chart).read_bytes()
        require(raw[:8]==b'\x89PNG\r\n\x1a\n' and int.from_bytes(raw[16:20],'big')>=1500 and
                int.from_bytes(raw[20:24],'big')>=800 and raw[-8:-4]==b'IEND',i,'encoded chart')
    require(len(list((ROOT/'charts').glob('*.png')))==12,'chart count')
    require(len(re.findall(r'^## [0-9]',(ROOT/'confirm_candidates.md').read_text(),re.M))<=3,'candidates')
    coverage=(ROOT/'completeness.md').read_text()
    require('## Sources wanted' in coverage,'sources')
    statuses=Counter(re.findall(r'^\| [^|]+ \| (done|partial|not done) \| ',coverage,re.M))
    require(str(sum(statuses.values()))+' checks' in coverage,'coverage total',statuses)
    for state in ('done','partial','not done'):
        require(f"{statuses[state]} {state}" in coverage,'coverage',state)
    examples=(ROOT/'nearest.md').read_text()
    for i in range(1,13):
        require(f'## {i:02} ·' in examples,'nearest section',i)
    for panel in examples.split('\n## ')[1:]:
        if not panel[0].isdigit():
            continue
        expected_n=4 if panel.startswith('12 · Gold') else 5
        ranks=list(map(int,re.findall(r'^\| (\d+) \| ',panel,re.M)))
        require(ranks==list(range(1,expected_n+1)),'displayed ranks',panel[:22])
    checks=0
    for p in [*ROOT.glob('*.md'),*ROOT.glob('topics/*.md'),*ROOT.glob('code/*.md')]:
        previous=0
        for j,line in enumerate(p.read_text().splitlines(),1):
            n=line.replace(r'\|','').count('|') if line.startswith('|') else 0
            require(not n or not previous or n==previous,'table width',p.name,j)
            previous=n
        for path in re.findall(r'\]\(([^)\n]+)\)',p.read_text()):
            if path.startswith(('https://','http://','#')):
                continue
            target=(p.parent/path.split('#')[0]).resolve()
            require(target.is_relative_to(ROOT) and target.is_file(),p.name,'link',path)
            checks+=1
    print('Validated',checks,'local links, digest, coverage and all 12 charts.')


def verify():
    parser=argparse.ArgumentParser()
    parser.add_argument('--data',action='store_true')
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    verify_files()
    totals=[paths(i) for i in range(1,13)]
    print('Priced horizons',sum(t['priced_horizons'] for t in totals),'crossing year-end',
          sum(t['crossing_horizons'] for t in totals))
    headlines()
    context_checks()
    if args.write:
        with (D/'validation.csv').open('w',newline='') as f:
            out=csv.DictWriter(f,fieldnames=list(totals[0]),lineterminator='\n')
            out.writeheader()
            out.writerows(totals)
    else:
        require(read('validation')==[{k:str(v) for k,v in r.items()} for r in totals],'stale row counts')
    if not args.data:
        documents()


if __name__=='__main__':
    verify()
