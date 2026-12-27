"""Turn local browser JSONL trials into the four tables and three paired comparisons."""
import collections, json, pathlib, re, sys
from statistics import median

w = pathlib.Path(sys.argv[1])
def load(name):
    for row in (w/(name+'.jsonl')).read_text().splitlines():
        yield json.loads(row)

def fmt(nums,unit=1,digits=0):
    vals=list(nums)
    def pretty(x):
        return f'{x/unit:,.{digits}f}'.replace('-', '−')
    return f'{pretty(median(vals))} [{pretty(min(vals))}–{pretty(max(vals))}]'

tabs={'load':'First load (News)'}
for tab,label in re.findall(r'<button data-tab="([^"]+)"[^>]*>([^<]+)</button>',
                            (w/'before/site/index.html').read_text()):
    tabs[tab]=label
assert len(tabs)==32
tabs['themes']=tabs.pop('themes')+' (return)'

def matrix():
    data=collections.defaultdict(list)
    for name,width in [('phone',390),('desktop',1280)]:
        for row in load('matrix-'+name):
            assert row['width']==width and row['tab'] in tabs and row['protocol']=='h2'
            assert not (row['errors'] or row['flagged'] or row['pending']), (name,row['tab'],row['run'])
            assert all(row[k]>0 for k in ['first','task','events','longest']), (name,row['tab'],row['run'])
            assert row['wire']>=row['bodyBytes']>=0
            data[width,row['warm'],row['tab']].append(row)
        for warm in False,True:
            print(f'### {name.title()} • {"warm" if warm else "cold"}\n')
            print('| Entry | Requests | Wire bytes | Decoded bytes | Content ms | Main ms | Longest ms |')
            print('|---|---:|---:|---:|---:|---:|---:|')
            times={}
            for t in tabs:
                samples=data[width,warm,t]
                assert len(samples)==5, (width,warm,t,len(samples))
                assert {r['run'] for r in samples}==set(range(1,6))
                times[t]=median(r['first'] for r in samples)
                metrics=['requests','wire','decoded','first','task','longest']
                print('| '+tabs[t]+' | '+' | '.join(fmt(r[k] for r in samples) for k in metrics)+' |')
            print('\nBrowser first contentful paint on navigation was '+fmt(r['fcp'] for r in data[width,warm,'load'])+' ms.\n')
            print(name,warm,sorted(times.items(),key=lambda x:-x[1])[:5],file=sys.stderr)
    assert sum(map(len,data.values()))==640
    print('640 complete samples', file=sys.stderr)

def paired():
    raw=list(load('pairs'))
    assert len(raw)==55
    r={(m['key'],m['run'],m['tab'],m['warm']):m for m in raw}
    assert len(r)==55
    print('| Trial | Original ms | Changed ms | Paired saving ms | Each saving, ms in run order |')
    print('|---|---:|---:|---:|---|')
    for i,(tag,tab,warm,desc) in enumerate([
        ('v1','seasonality',False,'Seasonality cold'),
        ('v2','seasonality',True,'Seasonality warm'),
        ('v3b','load',False,'News cold')],1):
        def sel(key):
            return [r[key,j,tab,warm] for j in range(1,6)]
        for a,b in zip(sel('before'),sel(tag)):
            assert a['rows']==b['rows']>0
        original=[m['ms'] for m in sel('before')]
        changed=[m['ms'] for m in sel(tag)]
        delta=[a-b for a,b in zip(original,changed)]
        print(f'| {i}. {desc} | {fmt(original)} | {fmt(changed)} | {fmt(delta)} | '+
              ', '.join(str(round(d)) for d in delta)+' |')
        print(tag, 'paired median',median(delta),'difference of medians', median(original)-median(changed),
              'before/after HTTP counts',[[len(m['requests']) for m in sel(k)] for k in ['before',tag]],file=sys.stderr)
    print()


def omission():
    # Post-omission runs are functional, unthrottled sweeps. Match the requests
    # and decoded sizes, avoiding timing comparisons across different loads.
    def calls(row):
        return sorted(row['paths']),row['requests'],row['decoded']
    for name,width in [('phone',390),('desktop',1280)]:
        before={(r['warm'],r['tab']):r for r in load('matrix-'+name) if r['run']==1}
        smoke=list(load('smoke-'+str(width)))
        observed={(r['warm'],r['tab']):r for r in smoke}
        assert len(smoke)==len(observed)==len(before)==64
        assert set(before)==set(observed)
        for k,r in observed.items():
            assert r['width']==width and r['tab'] in tabs and r['protocol']=='h2'
            assert not (r['errors'] or r['flagged'] or r['pending']), (name,k)
            assert r['first']>0
            assert calls(before[k])==calls(r), (width,k)
        for warm in (False, True):
            rows=[r for r in smoke if r['warm']==warm]
            print(width,'warm' if warm else 'cold',len(rows),'pairs,',
                  sum(r['requests'] for r in rows),'requests,',
                  sum(r['decoded'] for r in rows),'decoded bytes')

if __name__=='__main__':
    if sys.argv[2]=='matrix':
        matrix()
    elif sys.argv[2]=='omission':
        omission()
    elif sys.argv[2]=='paired':
        paired()
    else:
        raise SystemExit('Use matrix, paired or omission')
