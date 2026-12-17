"""Offline G4 second pass. Pass the fixes checkout and optionally a git revision.
Uses snapshot.py and g4/rollforward.py public inputs. No downloads or raw levels in output.
"""
from contextlib import redirect_stdout
from functools import lru_cache
import csv, hashlib, io, json, os, random, subprocess, sys
from datetime import date, datetime, timedelta
from pathlib import Path
from types import ModuleType
from unittest.mock import patch
from zoneinfo import ZoneInfo

random.seed(20261216)
HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]).resolve()
REV = sys.argv[2] if len(sys.argv)>2 else None
BASE = '9a73870'
CACHE = Path(os.environ['C06_CACHE'])/'countries'
PIN = json.loads((CACHE/'countries.json').read_bytes())
LATER = json.loads((HERE.parents[1]/'g4/rollforward.json').read_bytes())['new_build']
POST = json.loads((CACHE/f'rollforward-{LATER}.json').read_bytes())
DAY = date.fromisoformat(PIN['as_of'])
UTC = datetime.fromisoformat(POST['fetch_utc'])
SG = ZoneInfo('Asia/Singapore')
NY = ZoneInfo('America/New_York')
sys.path[:0] = [str(ROOT),str(ROOT/'countries'),str(ROOT/'countries/mod')]

def git(*args):
    return subprocess.check_output(['git','-C',ROOT,*args],text=True).strip()

@lru_cache(None)
def src(path,rev=REV):
    return git('show',f'{rev}:{path}')+'\n' if rev else (ROOT/path).read_text()

def load(name,rev):
    module=ModuleType(name)
    module.__file__=str(ROOT/'countries'/f'{name}.py')
    exec(compile(src(f'countries/{name}.py',rev),module.__file__,'exec'),module.__dict__)
    return module

def versions(rev):
    sys.modules['derive']=load('derive',rev)
    sys.modules['official_rates']=load('mod/official_rates',rev) if rev!=BASE else ModuleType('unneeded')
    return load('fetch_all',rev)

def slim(build,rev=REV):
    """Exercise slim.py in RAM. No snapshot or temporary source is written."""
    seen=[]
    reader=Path.read_text
    def read(self,*a,**kw):
        return json.dumps(build) if self.name=='incoming.json' else reader(self,*a,**kw)
    with patch.object(Path,'read_text',read),patch.object(Path,'write_text',lambda p,v:seen.append(json.loads(v))), \
         patch.object(sys,'argv',['slim.py','incoming.json','result.json']),redirect_stdout(io.StringIO()):
        exec(src('countries/slim.py',rev),{'__file__':str(ROOT/'countries/slim.py')})
    return seen[0]

def iso(d):
    return d.isoformat()

def india(rev):
    f=versions(rev)
    rows=[r for r in f.read_map() if r['country']=='India' and r['indicator'] in (
        'policy_rate','policy_rate__rbi','rates_curve_policy_rate','rates_curve_policy_rate__rbi',
        'last_rate_change','fx_usd','fx_fix','overnight_treps','overnight_fix')]
    stamp=iso(UTC)
    dates=[iso(DAY-timedelta(days=n)) for n in (14,13,12,7,1,0)]
    def fake(_,r):
        i=r['indicator']
        if i.endswith('__rbi'):return [(dates[3],3),(dates[5],3)]
        if i=='policy_rate':return list(zip(dates,[1,2,2]))
        if i=='last_rate_change':return [(dates[1],dates[1])]
        return list(zip(dates,[1,1,1,2,3]))
    def batch(keys,*_):
        return {k:(b'',dict(http=200,fetch_utc=stamp)) for k in keys}
    from contextlib import ExitStack
    with ExitStack() as stack:
        for mod in {r['module'] for r in rows}:
            stack.enter_context(patch.object(f.importlib.import_module(mod),'parse',fake))
        f.get_batches=batch
        built=f.refresh(rows,{},POST['as_of'],1,None,stamp)[0]
        kept=f.refresh(rows,built,POST['as_of'],1,None,stamp)[0]
        f.get_batches=lambda ks,*_:{k:(b'',dict(http=503,fetch_utc=stamp,error='fixture')) for k in ks}
        failed=f.refresh(rows,built,POST['as_of'],1,None,stamp)[0]
    return {k:(x['series'],slim(x,rev)['rows']) for k,x in [('success',built),('repeat',kept),('failure',failed)]}

def check_india():
    def names(rev):
        return [r for r in csv.DictReader(io.StringIO(src('countries/source_map.csv',rev))) if r['country']=='India']
    a,b=india(BASE),india(REV)
    delta={}
    for test in a:
        ar,ad=a[test]
        br,bd=b[test]
        before,after=[{x['i']:x for x in v} for v in (ad,bd)]
        different=lambda u,v:sorted(k for k in set(u)|set(v) if u.get(k)!=v.get(k))
        changed={i:different(before.get(i,{}),after.get(i,{})) for i in different(before,after)}
        delta[test]=dict(series=len(ar),snapshot_fields_changed=different(ar,br),compact_fields_changed=changed)
    return dict(source_map_identical=names(BASE)==names(REV),source_rows=len(names(BASE)),fixtures=delta)

def uk_recovery(f):
    c='United Kingdom'
    rows=[r for r in f.read_map() if r['country']==c and r['indicator'] in ('policy_rate','policy_rate__pub','last_rate_change')]
    dates=[date.fromisoformat(x[0]) for x in json.loads((CACHE/'hist/united_kingdom.json').read_bytes())['policy_rate']['p'][-6:]]
    def build(curve,previous=None):
        daily='TIME_PERIOD,OBS_VALUE\n'+''.join(f'{d},{x}\n' for d,x in zip(dates,[1,2,2]))
        official='DATE,IUDBEDR\n'+''.join(f'{dates[i]:%d %b %Y},{x}\n' for i,x in enumerate(curve) if x)
        f.get_batches=lambda ks,*_:{k:((official if 'bankofengland' in k[1] else daily).encode(),
                                           dict(http=200,fetch_utc=PIN['fetch_utc'])) for k in ks}
        return f.refresh(rows,previous or {},PIN['as_of'],1,None,PIN['fetch_utc'])[0]
    old=build([1,2,2,2,2])
    failed=build([1,2,2,2,None,4],old)['series']
    prior=old['series'][c+'/last_rate_change']
    rate,change=[failed[c+'/'+i] for i in ['policy_rate','last_rate_change']]
    fresh=build([1,2,2,2,3,3])
    repeat=build([1,2,2,2,3,3],fresh)['series'][c+'/last_rate_change']
    return dict(confirmed_again=repeat['state'],prior_change=prior['observation_date'],rate_date=rate['observation_date'],rate_state=rate['state'],
                change_date=change['observation_date'],change_state=change['state'],
                orphan_change=change['observation_date']>rate['observation_date'])

def brazil(f):
    # A publication may already have accepted the following SGT date.
    # Test a failure at both the current SGT ceiling and an explicit earlier --as-of.
    c='Brazil'
    local=UTC.astimezone(ZoneInfo('America/Sao_Paulo')).date()
    rows=[r for r in f.read_map() if r['country']==c and r['indicator'] in ('policy_rate','last_rate_change','rates_curve_policy_rate')]
    def rejected(cutoff,old_day):
        prior={'series':{c+'/'+r['indicator']:dict(country=c,indicator=r['indicator'],state='ok',
            observation_date=iso(old_day),module=r['module'],value=1) for r in rows}}
        f.get_batches=lambda ks,*_:{k:(b'',dict(http=404,error='fixture',fetch_utc=iso(UTC))) for k in ks}
        result=f.refresh(rows,prior,iso(cutoff),1,None,iso(UTC))[0]['series']
        return sum((r.get('observation_date') or '')>iso(min(local,cutoff)) for r in result.values())
    return dict(local=iso(local),published=POST['as_of'],
                future_rows_default=rejected(UTC.astimezone(SG).date(),local+timedelta(days=1)),
                future_rows_earlier_ceiling=rejected(local-timedelta(days=1),local))

def january(f):
    from scripts.freshness import is_session
    c='United States'
    first=date(DAY.year+1,1,1)
    days=[first+timedelta(days=i) for i in range(-10,11) if is_session('XSIF',first+timedelta(days=i))]
    pre=[d for d in days if d.year<first.year][-4:]
    new=[d for d in days if d.year==first.year][:4]
    rows=[r for r in f.read_map() if r['country']==c and r['indicator'] in ('yield_10y','yield_10y__pub')]
    for r in rows:
        if r['module']=='official_rates':
            r['url']=r['url'][:-8]+str(first.year)+'.csv'
    def calc(n, mode='nominal'):
        dt=datetime.combine(new[n-1],datetime.min.time(),tzinfo=NY).replace(hour=16 if mode=='before' else 17)
        header='Date,2 Yr,5 Yr,10 Yr,30 Yr\n'
        vintages={year:header+''.join(f'{d:%m/%d/%Y},1,2,3,4\n' for d in days)
                  for year,days in [(first.year-1,pre),(first.year,new[:n])]}
        if mode=='mismatch':vintages[first.year-1]=vintages[first.year-1].replace(',3,4',',3.01,4')
        hist='observation_date,DGS10\n'+''.join(f'{d},3\n' for d in pre+new[:n-1])
        def supply(ks,*_):
            vals={}
            for k in ks:
                content=hist if 'fred' in k[1] else vintages[int(k[1][-8:-4])]
                vals[k]=(content.encode(),dict(http=200,fetch_utc=iso(dt),sha256='fixture'))
                if mode=='missing' and k[1].endswith(str(first.year-1)+'.csv'):
                    vals[k]=(b'',dict(http=404,fetch_utc=iso(dt),error='fixture'))
            return vals
        f.get_batches=supply
        out=f.refresh(rows,{},iso(dt.astimezone(SG).date()),1,None,iso(dt))[0]['series'][c+'/yield_10y']
        return out['observation_date']==iso(new[n-1])
    return dict(sessions=[iso(d) for d in new], accepted_after_close=[calc(n) for n in range(1,5)],
                accepted_before_close=calc(1,'before'),mismatched_overlap_accepted=calc(1,'mismatch'),
                absent_overlap_accepted=calc(1,'missing'))

def render():
    js = """
const fs=require('fs'),vm=require('vm'),x=JSON.parse(fs.readFileSync(0,'utf8'));
const r=x.data.rows;
const ctx={window:{},now:x.data.fetch_utc,document:{getElementById:()=>true},localStorage:{getItem:()=>null},
  fetch:async()=>({ok:true,json:async()=>x.data})};
vm.createContext(ctx);vm.runInContext('Date.now=()=>Date.parse(now)',ctx);
vm.runInContext(x.source.replace('{ render };','{ render, rowHtml, moreHtml };'),ctx);
(async()=>{
  const api=ctx.window.MacroDeskCountries;
  await api.render({querySelectorAll:()=>[],querySelector:()=>null},{esc:String,active:()=>true});
  const expiries=r.filter(a=>a.i==='auction_calendar'&&a.v)
    .map(a=>[a.c,a.v,api.rowHtml(a,String).includes('>'+a.v+'<')]);
  const india=r.filter(a=>a.c==='India'&&x.keys.includes(a.i)).map(a=>[a.i,api.moreHtml(a,String)]);
  console.log(JSON.stringify({expiries,india}));
})();"""
    def read(rev):
        return json.loads(subprocess.check_output(['node','-e',js],text=True,input=json.dumps(dict(
            keys=[r['i'] for r in POST['rows'] if r['c']=='India' and ('policy' in r['i'] or 'overnight' in r['i']
                                        or r['i'] in ('last_rate_change','fx_fix','fx_usd'))],
            data=POST,source=src('site/countries.js',rev)))))
    result=read(REV)
    zones={'Japan':'Asia/Tokyo','Taiwan':'Asia/Taipei','New Zealand':'Pacific/Auckland','United States':'America/New_York',
           'Canada':'America/Toronto','Germany':'Europe/Berlin','Spain':'Europe/Madrid','France':'Europe/Paris'}
    changes=[]
    for country,stamp,visible in result['expiries']:
        today=iso(UTC.astimezone(ZoneInfo(zones[country])).date())
        if (stamp>=today)!=visible:changes.append(dict(country=country,local=today,schedule=stamp,visible=visible))
    prev=dict(read(BASE)['india'])
    return dict(auction_rows=len(result['expiries']),auction_exceptions=changes,
                india_source_panels=len(prev),changed_source_panels=[k for k,v in result['india'] if prev[k].split()!=v.split()])

def decisions(f):
    entries=list(csv.DictReader(io.StringIO(src('countries/cb_meetings.csv'))))
    base={r['c']:r['d'] for r in POST['rows'] if r['i']=='policy_rate'}
    check={}
    for country in ['Indonesia','New Zealand','Brazil','Canada']:
        row=next(e for e in entries if e['country']==country and e['event_type']=='policy decision')
        day=date.fromisoformat(row['decision_date'])
        zone=ZoneInfo(row['tz'])
        stamp=datetime.fromisoformat(iso(day)+'T'+(row['decision_time_local'] or '00:00')).replace(tzinfo=zone)
        probes={}
        for k,instant in [('prior',stamp-timedelta(minutes=1)),('local_due',stamp),
                          ('local_late',stamp.replace(hour=16,minute=30)),('next',stamp+timedelta(days=1))]:
            sg=instant.astimezone(SG)
            series={country+'/'+i:dict(country=country,indicator=i,state='ok',value=1,unit='%',
                        observation_date=iso(day-timedelta(days=1)),frequency='daily observations; weekly publication')
                    for i in ('policy_rate','last_rate_change','overnight_less_policy','y2_less_policy')}
            crop=slim(dict(as_of=iso(sg.date()),fetch_utc=iso(sg),series=series))['rows']
            probes[k]={'pending':sum(r.get('pending')==iso(day) for r in crop),
                       'verify':sum(r.get('policy_check')==iso(day) for r in crop)}
        check[country]=probes
    return check

if __name__=='__main__':
    import requests
    def offline(*a,**kw):
        raise RuntimeError('offline only')
    requests.sessions.Session.send=offline
    india_result=check_india()
    f=versions(REV)
    findings=dict(commit=git('rev-parse','--short',REV or 'HEAD'),observed=POST['fetch_utc'],india=india_result,
                  uk=uk_recovery(f),brazil=brazil(f),january=january(f),screens=render(),decisions=decisions(f))
    print(json.dumps(findings,indent=2))
