"""Offline acceptance checks for the D13b deliverable. Python 3.12 standard library.

Run with --ledgers during assembly or without flags to also check the complete
package. Does not read the download caches or request any data.
"""
import argparse
import csv
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_CEILING
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import mean
from zoneinfo import ZoneInfo

from assemble import HERE, TOPICS, FIELDS, WARNING, bh, decisions, documents, grade

TASK = HERE.parents[1] / 'astra_tasks' / 'D13b_confirm_2026-12-27.md'
DIGEST = '7622176c2b69beac6b9be599091dfcd01d18604f861566352dfc526ccd5f1de1'


def read(name):
    with (HERE / (name+'.csv')).open(encoding='utf-8', newline='') as source:
        return list(csv.DictReader(source))


def obj(name):
    return json.loads((HERE / (name+'.json')).read_text())


def yes(value):
    assert value in ('1','True','0','False'), value
    return value in ('1','True')


def close(a, b, tol=2e-6):
    assert math.isclose(float(a), float(b), abs_tol=tol, rel_tol=tol), (a,b)


def check_protocol():
    raw = TASK.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == DIGEST
    rules = raw.decode().split('## The frozen rules')[1].split('## Tests for each item')[0].strip()
    assert rules in (HERE/'protocol.md').read_text()
    assert all(
        math.isclose(x,y) for x,y in zip(bh([.10,.01,.04]), [.10,.03,.06]))
    assert bh([.03,.03,1.]) == [.045,.045,1.]
    assert grade('agree', True, .04999, .1) == 'A'
    assert grade('agree', True, .05, .1) == 'B'
    assert grade('agree', False, .05, .1) == 'C'
    assert grade('unresolved', True, .01, .02) == 'C'
    assert grade('reverse', True, .01, .02) == 'D'
    scores = list(decisions())
    assert [r['grade'] for r in scores] == ['C','D','C']
    # Compute BH again directly from the number of tests at or below each threshold.
    ps = [r['search_p'] for r in scores]
    for row in scores:
        q = min(1., min(len(ps)*p/sum(x<=p for x in ps) for p in ps if p>=row['search_p']))
        close(row['bh_q'], q)
        assert row['fdr_pass'] == (q<=.1)


def exact_successes(population, positives, draws, h):
    return sum(math.comb(positives, k)*math.comb(population-positives,draws-k)
               for k in range(h,draws+1))/math.comb(population,draws)


def check_wti():
    ny = ZoneInfo('America/New_York')
    all_rows, stats = read('wti_named'), obj('wti_stats')
    assert len(set(x['monday'] for x in all_rows))==len(all_rows)
    eligible = [r for r in all_rows if yes(r['eligible'])]
    for row in eligible:
        m = date.fromisoformat(row['monday'])
        assert m.weekday()==0 and row['friday']==str(m-timedelta(days=3))
        assert row['tuesday']==str(m+timedelta(days=1))<=row['expiry']
        assert re.fullmatch('CL[FGHJKMNQUVXZ][0-9]{4}',row['contract'])
        t = datetime.fromisoformat(row['first_utc']).astimezone(ny)
        assert t.date()==m-timedelta(days=1) and t.hour==18 and t.minute==float(row['minute_lag'])
        assert float(row['roll_usd'])==0
        for prefix in ('fri_','mon_','tue_'):
            low, value, high = (Decimal(row[prefix+k]) for k in ('low1428','usd','high1428'))
            assert 0<low<=value<=high
        f,o,c = (Decimal(row[k+'_usd']) for k in ('fri','opening','tue'))
        assert yes(row['qualifies']) == (100*o>=101*f)
        assert yes(row['kept_half']) == (2*c>=o+f)
        close(row['gap_pct'],100*(o/f-1))
        if row['friday'][:4]!=row['tuesday'][:4]:
            close(Decimal(row['pre_turn_usd'])+Decimal(row['post_turn_usd']),c-f)
        assert float(row['adverse_usd'])<=min(0,float(c-o))
        assert float(row['favourable_usd'])>=max(0,float(c-o))
        if row['adr20_usd']:
            for key in ('adverse','favourable'):
                close(row[key+'_usd'],float(row['adr20_usd'])*float(row[key+'_adr']))
    sample = [r for r in eligible if yes(r['qualifies']) and not yes(r['linked'])]
    for report, key in ((True,''),(False,'base_')):
        x = [r for r in sample if yes(r['report'])==report]
        assert len(x)==stats[key+'n'] and sum(yes(r['kept_half']) for r in x)==stats[key+'hits']
        first = [r for r in x if not float(r['minute_lag'])]
        assert (sum(yes(r['kept_half']) for r in first),len(first))==((4,7) if report else (15,29))
    direct = {x['monday']:x for x in read('wti_crosscheck')}
    assert len(direct)==len(sample)==38
    assert sum(bool(x['minute_usd']) for x in direct.values())==27
    for row in sample:
        x = direct[row['monday']]
        assert yes(x['daily_named_id']) and row['contract']==x['contract']
        if x['minute_usd']:
            assert yes(x['same_minute_price'])
            assert datetime.fromisoformat(x['minute_at_ny'])==datetime.fromisoformat(row['first_utc'])
            close(x['minute_usd'],row['opening_usd'])
        if x['adr20_named_usd']:
            for key in ('adverse','favourable'):
                close(row[key+'_usd'],float(x['adr20_named_usd'])*float(x[key+'_named_adr']))


def check_oil():
    s = obj('oil/stats')
    x = read('oil/eligible_gaps')
    for key, numbers in s['tests'].items():
        subset = [r for r in x if r['test']==key and not yes(r['linked'])]
        if key in ('Named WTI','Weekday'):
            continue
        assert len(subset)==numbers['all_n'], key
        cases = [r for r in subset if yes(r['report'])]
        assert len(cases)==numbers['n'] and sum(yes(r['hit']) for r in cases)==numbers['hits']
        assert sum(yes(r['hit']) for r in subset)==numbers['all_hit']
    assert s['votes']['Named WTI']==obj('wti_stats')['vote']==1
    assert sum(v==1 for v in s['votes'].values())==3
    assert s['fresh']=='agree'
    close(s['exact_p'],exact_successes(54,25,9,8),1e-12)
    assert len(read('oil/search_family'))==s['conditional_cells']
    for key, draws in [('raw_p',100000),('repeat_p',100000),('conditional_search_p',20000)]:
        assert abs(s[key]*(draws+1)-round(s[key]*(draws+1)))<1e-7
    assert s['search_p']==min(1.,s['repeat_p']*s['all_tests'])
    for name in ('matched','matched_dated'):
        matches = read('oil/'+name)
        for era, tally in s[name.replace('matched','matching')].items():
            rows = [r for r in matches if r['era']==era and yes(r['accepted'])]
            assert len(rows)==tally['n'] and len(set(r['control'] for r in rows))==tally['controls_unique']
            assert sum(yes(r['hit']) for r in rows)==tally['hits']
            assert sum(yes(r['control_hit']) for r in rows)==tally['controls_hit']
    assert s['matched']==all(x['hits']>x['controls_hit'] for x in s['matching'].values())
    replay, manifest = obj('oil/search_replay'), read('oil/search_replay')
    assert replay['draws']>=10000 and (replay['extreme']+1)/(replay['draws']+1)==replay['search_p']
    assert replay['rows']==len(manifest)==2425 and replay['testable']*2==s['all_tests']
    assert sum(yes(r['variable']) for r in manifest)==replay['variable']
    close(replay['raw_reference'],s['exact_p'],1e-12)
    for r in manifest:
        assert int(r['n'])+int(r['linked'])==int(r['d13_n'])
        assert int(r['base_n'])+int(r['linked'])==int(r['d13_base_n'])
        assert int(r['d13_above'])-int(r['above'])==int(r['d13_base_above'])-int(r['base_above'])
    alternative = bh([replay['search_p'],obj('gas/stats')['search_p'],obj('equity/stats')['search_p']])
    assert all(q>.10 for q in alternative)
    marks = read('oil/christmas')
    assert len(marks)==6 and all(x['session']=='2026-12-24' for x in marks)
    for x in marks:
        if x['symbol'].startswith('BZ'):
            exact = Decimal(x['close'])*Decimal('1.01')
            assert Decimal(x['one_percent'])==exact
            assert Decimal(x['first_cent'])==exact.quantize(Decimal('0.01'), rounding=ROUND_CEILING)
    for r in read('oil/roll_checks'):
        if r['roll_usd_bbl']:
            close(r['gross_usd_bbl'],float(r['roll_usd_bbl'])+float(r['move_ex_roll_usd_bbl']))
    grid = read('oil/fragility')
    assert len(set((r['clock'],r['cut'],r['end'],r['retention']) for r in grid))==len(grid)==96


def check_distinct():
    """Independently enumerate feasible small match sets using the saved inputs."""
    from statistics import stdev

    pairs = read('oil/distinct_matches')
    inputs = read('oil/eligible_gaps')
    for test in ('D13 Brent','Dated Brent'):
        group = [r for r in inputs if r['test']==test and not yes(r['linked'])]
        def vector(r):
            return [math.log(float(r['gap_pct'])),float(r['week']) if r['week'] else math.nan,
                    math.log(float(r['ovx'])) if r['ovx'] else math.nan]
        sd = [stdev(v for v in col if math.isfinite(v)) for col in zip(*map(vector,group))]
        for era in ('pre-2026','2026'):
            for clean in (False,True):
                data = {r['session']:r for r in group if r['session'].startswith('2026')==(era=='2026')}
                rows = [r for r in pairs if r['test']==test and r['era']==era and yes(r['exclude_prior_rolls'])==clean]
                assert sorted(r['case'] for r in rows)==sorted(d for d,r in data.items() if yes(r['report']))
                best = {frozenset():0.}
                assigned = []
                total = 0.
                for row in rows:
                    case = data[row['case']]
                    neighbors = {}
                    for d,ctrl in data.items():
                        if yes(ctrl['report']) or (clean and (yes(case['week_switch']) or yes(ctrl['week_switch']))):
                            continue
                        dx = [(a-b)/s for a,b,s in zip(vector(case),vector(ctrl),sd)]
                        if all(abs(x)<=1.5 for x in dx):
                            neighbors[d]=math.hypot(*dx)
                    assert len(neighbors)==int(row['options'])
                    if yes(row['accepted']):
                        key = row['control']
                        assigned.append(key)
                        assert yes(row['hit'])==yes(case['hit']) and yes(row['control_hit'])==yes(data[key]['hit'])
                        close(neighbors[key],row['distance'])
                        total+=neighbors[key]
                    for previous,cost in list(best.items()):
                        for control,distance in neighbors.items():
                            if control not in previous:
                                nxt = previous | {control}
                                best[nxt]=min(best.get(nxt,math.inf),cost+distance)
                n = max(len(used) for used in best)
                assert len(assigned)==len(set(assigned))==n
                close(total,min(cost for used,cost in best.items() if len(used)==n))


def check_wire_history():
    news = read('oil/wire_selection')
    obs, controls = read('oil/wire_paths'), read('oil/wire_controls')
    assert len(news) == 23 and len(obs) == 46
    ids = {r['story_id'] for r in news}
    assert all({r['story_id'] for r in obs if r['clock'] == c} == ids for c in ('minute', 'hour'))
    matched = defaultdict(list)
    for r in controls:
        matched[r['clock'], r['matched_session']].append(r)
        assert r['session'] not in {x['session'] for x in obs}
    for r in obs + controls:
        if not r['entry_quote']:
            assert not r['hit']
            continue
        gap = float(r['entry_quote']) - float(r['prior_quote'])
        close(r['gap_usd'], gap)
        close(r['gap_pct'], 100*gap/float(r['prior']))
        assert r['scheduled_roll'] == '0' and 0 <= int(r['delay_min']) <= 5
        if 'adverse' in r:
            assert float(r['adverse']) <= 0 <= float(r['favourable'])
            for name in ('adverse', 'favourable'):
                close(r[name], float(r[name+'_adr'])*float(r['adr']))
        if r['status'] == 'below 1%':
            assert float(r['gap_pct']) < 1
            continue
        assert r['status'] == 'ok' and float(r['gap_pct']) >= 1
        for d, name in [('d1','hit1'), ('d2','hit')]:
            assert yes(r[name]) == (float(r[d])-float(r['prior']) >= gap/2-1e-8)
        assert yes(r['quote_hit']) == (float(r['d2_quote'])-float(r['prior_quote']) >= gap/2-1e-8)
        if 'control_n' in r:
            pool = matched[r['clock'],r['session']]
            assert len(pool) == int(r['control_n'])
            assert sum(yes(v['hit']) for v in pool) == int(r['control_hits'])
            assert all(v['target_ny'][11:] == r['target_ny'][11:] for v in pool)
    for clock, counts in [('minute',(1,1,1)), ('hour',(3,1,2))]:
        cohort = [r for r in obs if r['clock']==clock and r['status']=='ok']
        assert (len(cohort),sum(yes(r['hit']) for r in cohort),
                sum(yes(r['quote_hit']) for r in cohort)) == counts


def check_heating():
    tape = read('oil/heating_tape')
    assert len(tape)==9
    reports = {r['session'] for r in read('oil/attacks')}
    for r in tape:
        assert yes(r['attack']) == (r['session'] in reports)
        assert r['contract']=='HOK26' and float(r['scheduled_roll'])==0
        ny = datetime.fromisoformat(r['first_ny'])
        assert ny.hour==18 and ny.weekday()==6 and ny.date()+timedelta(days=1)==date.fromisoformat(r['session'])
        assert int(r['first_bar_volume'])>0
        if r['fine_open']:
            close(r['fine_open'], r['open'])
        if r['status']=='missing settlement window':
            assert not r['friday_mark']
            continue
        op = float(r['open'])
        f,t = (float(r[k+'_mark']) for k in ('friday','tuesday'))
        close(100*(op/f-1), r['gap_pct'])
        for k in ('adverse','favourable'):
            close(r[k], float(r[k+'_adr'])*float(r['range20']))
        if r['status']=='below 1%':
            assert op < 1.01*f
            continue
        assert op >= 1.01*f and r['status']=='eligible'
        close((t-f)/(op-f),r['kept'])
        assert yes(r['hit'])==(t>=(op+f)/2)
        bounds = [(float(r['tuesday_'+x])-float(r['friday_'+y]))/(op-float(r['friday_'+y]))
                  for x in ('low','high') for y in ('low','high')]
        close(min(bounds),r['kept_min'])
        close(max(bounds),r['kept_max'])
    elig = [r for r in tape if r['status']=='eligible']
    assert len(elig)==5 and sum(yes(r['attack']) for r in elig)==1
    assert all(yes(r['attack'])==yes(r['hit']) for r in elig)
    assert sum(bool(r['fine_open']) for r in tape)==6


def check_gas():
    s, a = obj('gas/stats'),obj('gas/audit')
    assert s['shuffles']>=10000
    for t in ('raw','search'):
        assert (s[t+'_extreme']+1)/(s['shuffles']+1)==s[t+'_p']
    assert len(read('gas/search'))==s['family']==940
    assert abs(s['raw_p']-a['annual']['exact_raw_p'])<5*a['annual']['mc_standard_error']
    cases = read('gas/ledger')
    scored = [r for r in cases if yes(r['counted'])]
    assert len(scored)==s['n'] and sum(yes(r['hit']) for r in scored)==s['hits']
    for r in scored:
        assert r['report']<r['effective']<=r['d0'] and r['pre']<r['d0']<r['end']
        assert yes(r['hit']) == (float(r['D1_units'])<0)
        close(r['D1_units'],float(r['fixed_change'])+float(r['roll']))
    fresh = [r for r in cases if yes(r['fresh']) and r['hit']]
    assert len(fresh)==len(set(r['effective'] for r in fresh))==s['fresh_n']
    assert sum(yes(r['hit']) for r in fresh)==s['fresh_hits']
    close(mean(int(r['base_hits'])/int(r['base_n']) for r in fresh),s['fresh_base'])
    assert s['fresh_hits']/s['fresh_n']<s['fresh_base'] and s['fresh']=='reverse'
    cross = read('cutoff_evidence')
    assert len(cross)==18
    assert {(r['effective'],r['market'],r['name'],r['notice_date_in_ledger']) for r in cross}=={
        (r['effective'],r['market'],r['name'],r['report']) for r in read('gas/cutoffs')
        if not r['name'].startswith('Freeport')}
    assert s['matched']==(s['event_hits']*s['controls']>s['control_hits']*s['match_n'])
    grid = read('gas/fragility')
    assert len(set((r['sample'], r['start'],r['end']) for r in grid))==len(grid)==126
    paths = defaultdict(set)
    for r in read('gas/paths'):
        paths[r['asset'],r['event'],r['effective']].add(int(r['offset']))
    assert all(k==set(range(-10,11)) for k in paths.values())
    storage = read('gas/storage')
    assert storage[0]['period']=='2026-12-24'
    close(storage[0]['prior5_fill'],mean(float(r['fill_pct']) for r in storage[1:6]))
    strips = read('gas/seasonal')
    prices = {}
    for name in ('winter','summer'):
        months = [r for r in strips if r['leg']==name]
        assert len(months)==6
        prices[name] = sum(float(r['price'])*int(r['hours']) for r in months)/sum(int(r['hours']) for r in months)
    assert round(prices['winter']-prices['summer'],3)==-3.310
    cur = obj('gas/today')
    for start in ('2026-11-30','2026-12-01'):
        close(cur[start]['pct'],100*(cur['january']/cur[start]['start_jan']-1))


def check_equity():
    s = obj('equity/stats')
    assert s['draws']>=10000 and len(read('equity/search'))==s['cells']
    for t, k in [('raw','raw'),('adjusted','search')]:
        assert (s[t+'_exceedances']+1)/(s['draws']+1)==s[k+'_p']
    close(s['exact_p'],exact_successes(25,13,10,9),1e-12)
    replications = {x['test']:x for x in read('equity/replications')}
    assert int(replications['Early']['other_n'])<2 and s['primary']=='ETFs'
    etf = replications[s['primary']]
    assert int(etf['high_hits'])*int(etf['all_n'])>int(etf['all_hits'])*int(etf['high_n'])
    assert s['fresh']=='agree'
    pairs = read('equity/matched')
    assert len(pairs)==len({x['control_year'] for x in pairs})==s['pairs']
    assert sum(float(x['spread'])<0 for x in pairs)==s['high_hits']
    assert sum(float(x['control_spread'])<0 for x in pairs)==s['control_hits']
    assert s['matched']==(s['high_hits']>s['control_hits'])
    by_year = defaultdict(dict)
    for r in read('equity/paths'):
        by_year[r['test'],r['year']][int(r['session'])] = -float(r['winners_less_losers_pp'])
    for r in read('equity/excursions'):
        path = by_year[r['test'],r['year']]
        assert set(path)==set(range(21))
        close(min(path.values()),r['adverse_pp'])
        close(max(path.values()),r['favourable_pp'])
        close(-path[20],r['spread20_pp'])
    grid = read('equity/fragility')
    assert len({(r['k'],r['horizon'],r['ma']) for r in grid})==len(grid)==80
    assert len(read('equity/leave_one_out'))==int(replications['D13']['all_n'])
    current = read('equity/current')
    assert len(current)==20 and Counter(x['side'] for x in current)=={'best':6,'worst':6,'middle':8}
    assert [int(r['rank']) for r in current]==list(range(1,21))
    assert all(float(a['formation'])>=float(b['formation']) for a,b in zip(current,current[1:]))
    d = s['today']
    close(d['last']-d['mean50'],d['above'],1e-5)
    close((d['known46']+3*d['last'])/49,d['cutoff_flat'],1e-12)
    assert 103.97<=d['cutoff_flat']<103.98


def check_equity_balance():
    rows = read('equity/control_balance')
    original = {r['year']:r for r in read('equity/events') if r['test']=='D13' and r['spread']}
    assert len(rows)==len(original)==25
    for r in rows:
        row = original[r['year']]
        assert yes(r['strong'])==(float(row['gap50'])>0)
        assert yes(r['reversed'])==(float(row['spread'])<0)
        close(r['formation_pp'],row['formation_pp'])
    high = [r for r in rows if yes(r['strong'])]
    others = [r for r in rows if not yes(r['strong'])]
    assert len(high)==10 and sum(yes(r['reversed']) for r in high)==9
    assert [r['year'] for r in high if yes(r['inside_control_hull'])]==['2011','2022','2025']
    for name,rate in [('balanced',.446570151),('min_rate',0.),('max_rate',1.)]:
        weights = [float(r[name]) for r in others]
        assert min(weights)>=0
        close(sum(weights),1.)
        for key in ('world_pct','formation_pp','vix'):
            close(sum(w*float(r[key]) for w,r in zip(weights,others)),mean(float(r[key]) for r in high))
        close(sum(w*yes(r['reversed']) for w,r in zip(weights,others)),rate)
        if name=='balanced':
            close(1/sum(w*w for w in weights),7.32492644)


def check_package():
    receipts = {r['receipt']:r['sha256'] for r in read('oil/report_sources')}
    receipts['gie'] = next(r['sha256'] for r in read('gas/sources')
                           if r['url'].endswith('gie_agsi.parquet'))
    latest = read('source_check')
    assert {r['source'] for r in latest} == {'aj_12.jsonl.gz','alerts.json','maritime','xmas_md','xmas_sh','gie'}
    for row in latest:
        assert row['sha256']==receipts[row['source']] and yes(row['matches_study'])
        assert datetime.fromisoformat(row['latest_file_commit_utc']) <= datetime.fromisoformat(row['checked_utc'])
    expected = documents(list(decisions()))
    for name, content in expected.items():
        assert (HERE/name).read_text()==content, name+' is stale'
    verdicts = expected['verdicts.md']
    assert verdicts.splitlines()[2]==WARNING
    assert re.findall(r'^### ([1-7])\.',verdicts,re.M)==list('1234567')*3
    assert len(re.findall(r'!\[.*?\]\(',verdicts))==3
    items = obj('codex_research')
    for item,n in zip(items,[9,9,10]):
        assert set(item)==set(FIELDS) and all(item.values())
        assert item['n']==n and type(item['n']) is int and isinstance(item['assets'],list)
        assert date.fromisoformat(item['as_of'])<=date(2026,12,27)
    statuses = Counter()
    for line in expected['completeness.md'].splitlines():
        if not line.startswith('| ') or line.startswith('| Item'):
            continue
        i,test,status,reason = (x.strip() for x in line.strip('|').split('|'))
        assert i in ('1','2','3','All') and test and reason
        assert status in ('done','partial','not done')
        statuses[status]+=1
    assert sum(statuses.values())>=42
    files = [p for base in [HERE,*(HERE/t for t in TOPICS)] for p in base.iterdir() if p.is_file()]
    assert len([p for p in files if p.suffix in ('.png','.jpg','.svg')])==3
    for path in files:
        if path.suffix=='.csv':
            with path.open(newline='') as stream:
                reader=csv.reader(stream,strict=True)
                header=next(reader)
                assert len(set(header))==len(header) and all(header),path
                assert all(len(row)==len(header) for row in reader),path
        if path.suffix=='.json':
            json.loads(path.read_text(),parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
        if path.suffix=='.md':
            md = path.read_text()
            for dest in re.findall(r'\]\(([^)\n]*)\)',md):
                if not dest.startswith(('https://','http://','#','mailto:')):
                    target=path.parent/dest.split('#')[0]
                    assert target.is_file(), (path,dest)
            width = None
            for line in md.splitlines():
                if not line.startswith('|'):
                    width = None
                    continue
                n = line.count('|')
                assert line.endswith('|') and (width is None or n==width), (path,line)
                width = n
    print(f'{len(files)} deliverable files, {dict(statuses)}. Assembly and internal links match.')


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--ledgers',action='store_true',help='Skip final document validation')
    if not __debug__:
        raise RuntimeError('Run without -O to keep assertions active')
    for test in (check_protocol,check_wti,check_oil,check_distinct,check_wire_history,check_heating,check_gas,check_equity,check_equity_balance):
        test()
        print(test.__name__, 'passed')
    if not args.parse_args().ledgers:
        check_package()
