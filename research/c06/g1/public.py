"""Independent cross-file checks of the changed G1 outputs. No chart-history requests."""
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from snapshot import download, get, REFS, REPO

NY = ZoneInfo('America/New_York')

def overview(studies, shards, key, tf):
    # Count studies, never families. An earlier directional flag survives unless
    # there is current-bar opposition. A neutral event carries in the same way.
    votes = Counter()
    distinct = {n:set() for n in (1,2,3,5)}
    coverage = 0
    for sd in studies:
        sid = sd['id']
        val,state,flags,ages,*_ = shards[sid]['rows'][key][tf]
        coverage += int(val is not None or state is not None or bool(flags))
        votes[state]+=1
        definitions = sd['flags']
        now={definitions[k]['side'] for k in flags} | {state}
        for n, ids in distinct.items():
            if flags:
                ids.add(sid)
                continue
            for flag,age in zip(definitions.values(),ages):
                if age is None or age>=n:
                    continue
                if (flag['side']=='bull' and 'bear' in now) or (flag['side']=='bear' and 'bull' in now):
                    continue
                ids.add(sid)
                break
    u,d=votes['bull'],votes['bear']
    return dict(available=coverage,bull_raw=u,bear_raw=d,strength=round(100*(u-d)/(u+d),1) if u+d else 0,
                **{f'fresh_s{n}':len(ids) for n,ids in distinct.items()})

def technicals():
    idx=get('technicals','indicators.json')
    comp=get('technicals','ta_comparisons.json')
    assert idx['build_id']==comp['build_id']
    studies=idx['studies']
    with ThreadPoolExecutor(3) as pool:
        shards={s['id']:pool.submit(get,'technicals',f"indicator-studies/{s['id']}.json") for s in studies}
        shards={k:f.result() for k,f in shards.items()}
    assert all(v['build_id']==idx['build_id'] for v in shards.values())
    rows=idx['assets']
    clocks=('last_bar_date','sessions_behind','as_of')
    mismatches,n_checks=Counter(),0
    at=idx['snapshot_utc']
    for row in rows:
        key=row['id']
        for doc in shards.values():
            mismatches['shard_clock']+=any(doc['clocks'][key][k]!=row[k] for k in clocks)
        for tf in ['D','W']:
            exp=overview(studies,shards,key,tf)
            v=idx['confluence'][tf][key]
            n_checks+=len(exp)
            for k, val in exp.items(): mismatches[k]+=v[k]!=val
    return dict(generated=at,counts=Counter(x['status'] for x in rows),rows=len(rows),retained=sum(bool(x.get('retained')) for x in rows),
                shard_clock_comparisons=len(rows)*len(shards),study_count=len(shards),n_overview_checks=n_checks,
                mismatches={k:v for k,v in mismatches.items() if v},
                stale={r['id']:[r['daily'],r['sessions_behind']] for r in rows if r['status']!='fresh'})

def intraday():
    h4=get('technicals-h4','h4.json')
    assets=h4['assets']
    cut=datetime.fromisoformat(h4['generated_utc'])
    off_grid=wrong_strength=future_ends=bad_windows=current_fallback=0
    for key,row in assets.items():
        t=datetime.fromisoformat(row['last_bar_end_utc'])
        off_grid+=t.astimezone(NY).hour%4!=1
        future_ends+=t>cut
        c=row['confluence']
        u,d=c['bull_raw'],c['bear_raw']
        wrong_strength+=c['strength']!=(round(100*(u-d)/(u+d),1) if u+d else 0)
        n=[c[f'fresh_s{w}'] for w in (1,2,3,5)]
        bad_windows+=n!=sorted(n)
        current_fallback+=row['current'] and not row.get('trend')
    digest=download('technicals-h4','h4_digest.txt').read_text()
    lines=digest.split('B TREND STATISTICS')[0].splitlines()[2:]
    shown={s.split()[0] for s in lines if s.split() and s.split()[0] in assets}
    current={s for s,r in assets.items() if r['current']}
    proxy_agreements=sum(assets[a]['confluence']==assets[b]['confluence'] and assets[a]['source']==assets[b]['source']
                         for a,b in [('GOLD_FUT','XAUUSD'),('SILVER_FUT','XAGUSD')])
    lagged=[k for k,v in assets.items() if v['current'] and v['last_bar_end_utc'][:10]<cut.date().isoformat()]
    return dict(generated=cut.isoformat(),eligible=h4['n_assets'],published=len(assets),current=len(current),
                no_data=sorted(h4['errors']),off_grid=off_grid,future_bar_ends=future_ends,
                current_missing_trend=current_fallback,wrong_strength=wrong_strength,bad_windows=bad_windows,
                same_future_proxy_pairs=proxy_agreements, prior_date_current=lagged,
                digest_bytes=len(digest.encode()),missing_or_extra_digest_ids=sorted(shown^current),
                digest_dated_rows=sum(assets[s]['last_bar_end_utc'][:16].replace('T',' ') in digest for s in shown))

def labels():
    labs=get('trend','labels.json')
    summary=get('trend','ta_summary.json')
    idx=get('technicals','indicators.json')
    assert labs['generated_utc']==summary['as_of'] and summary['technical_build']==idx['build_id']
    merged={r['asset']:r for r in summary['rows']}
    inconsistent=[]
    flags=[]
    attention=0
    null_stats=0
    for x in labs['rows']:
        k=x['asset']
        r=merged[k]
        if any(r[a]!=x[a] for a in ('primary','short','momentum','read','last_bar_date','sessions_behind')):
            inconsistent.append(k)
        st=x.get('stats')
        if not st:
            null_stats+=1
            continue
        last,prev=x['history'][-1],x['history'][-2]
        if st['unit']!=('bp' if x['cls']=='rates' or 'in bp' in x['up_means'] else '%'):
            flags.append(k)
        if st['kind']=='counter' and (st['realigned']+st['flipped']!=st['episodes'] or
                st['held_n']+st['held_pending']!=st['realigned'] or st['held']>st['held_n']):
            flags.append(k)
        rank=st['pct'] or 0
        bonus=0
        if st['kind']=='counter':
            rank=max(rank,100-rank)
            bonus=2*int(st['episodes']>=10 and st['realigned']>=.6*st['episodes'])
        count=6*(last['s']!=prev['s']) + 4*(last['p']!=prev['p']) + 5*(last['s']*last['m']==-2 and last['m']!=prev['m'])
        bonus+=3 if rank>=95 else 2 if rank>=90 else 0
        if x['spread_atr'] is not None:
            predicted=round(count+bonus+min(3,abs(x['spread_atr'])),1)
            attention+=predicted!=st['attention']
    c=0
    for r in summary['rows']:
        v=r.get('confluence')
        if v and v['matched']:
            c+=1
            if v['last_bar_date']!=r['last_bar_date'] or idx['confluence']['D'][r['technical_id']]['net']!=v['net']:
                inconsistent.append(r['asset'])
    return dict(generated=labs['generated_utc'],rows=len(labs['rows']),tl1_stale=[r['asset'] for r in labs['rows'] if r['stale']],
                summary_rows=len(merged),summary_status=Counter(r['status'] for r in merged.values()),
                matched_confluence=c,link_mismatches=inconsistent,unit_or_outcome_errors=flags,
                recomputed_attention_diffs=attention,unavailable_stats=null_stats,attention_inputs_missing=sum(
                    x['spread_atr'] is None for x in labs['rows']),ratio_references=len(summary.get('ratios',{})))

def head(branch,filename):
    url=f'https://raw.githubusercontent.com/{REPO}/{branch}-data/{filename}'
    result={'url':url,'utc':datetime.now(timezone.utc).isoformat(timespec='seconds')}
    try:
        with urlopen(Request(url,headers={'User-Agent':'MacroDesk/C06 release check'}),timeout=30) as r:
            data=json.load(r)
            result['current_build_utc']=data.get('generated_utc') or data.get('snapshot_utc')
            if branch=='technicals-h4':
                result['current']=data['n_current']
                result['set']=data['assets'].get('SET',{}).get('last_bar_end_utc')
    except HTTPError as e:
        result['reason']='source_blocked' if e.code in (401,403,429,451) else 'http_error'
    return result

if __name__=='__main__':
    report={'refs':{k:REFS[k] for k in ('technicals','technicals-h4','trend')},
            'technicals':technicals(), 'h4':intraday(), 'trend':labels()}
    if '--live' in sys.argv:
        report['last_release']={k:head(k,v) for k,v in [('technicals','indicators.json'),('technicals-h4','h4.json'),('trend','labels.json')]}
    print(json.dumps(report,indent=2))
