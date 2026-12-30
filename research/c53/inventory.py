"""Static C53 ledger. Run from repository root. Writes CSV to stdout only."""
from collections import Counter, defaultdict
import csv, gzip, re, subprocess, sys, warnings
from pathlib import PurePosixPath as Path
from symbols import symbols
from pathlib import Path as Local
from bisect import bisect_right
import json


REV = '42c10620dbe162e5213399573bf5bfed21ea9dc8'
def git(*args, data=None):
    return subprocess.check_output(['git',*args],input=data)

def objects():
    ids = {}
    for item in git('ls-tree','-rz',REV).split(b'\0')[:-1]:
        header,p = item.split(b'\t',1)
        ids[p.decode()] = header.split()[2]
    payload = git('cat-file','--batch',data=b'\n'.join(ids.values()) + b'\n')
    pos = 0
    for p,sha in ids.items():
        end = payload.index(b'\n',pos)
        info = payload[pos:end].split()
        assert info[0]==sha
        size = int(info[2])
        raw = payload[end+1:end+1+size]
        pos = end+2+size
        if p.endswith('.gz'):
            raw = gzip.decompress(raw)
        yield p,size,raw.decode('utf8','ignore') if b'\0' not in raw else ''

def last_edits():
    dates = {}
    for line in git('log',REV,'--format=%cs','--name-only','--no-renames').decode().splitlines():
        if re.fullmatch(r'\d{4}-\d\d-\d\d',line):
            current = line
        elif line:
            dates.setdefault(line,current)
    return dates

def test(p):
    return p.startswith('tests/') or '/test' in p or '.test.' in p or p.endswith('_test.py')
def record(p):
    return p.startswith(('docs/','astra_','supabase/migrations/','supabase/rules/')) or p.endswith('.md')
def external(p):
    if p.startswith('scripts/apps_script/'):
        return 'Hand-pasted Apps Script or a manual trigger'
    if p.startswith('scripts/'):
        return 'Private scheduled copy or raw-path pull'
    if p.startswith('supabase/functions/'):
        return 'Deployed import may pin an earlier commit'
    if p.startswith('site/'):
        return 'Browser, worker, direct URL or lazy import'
    if p.startswith('.github/'):
        return 'GitHub dispatch, event or external marker'
    if p.startswith('research/'):
        return 'Standalone research run or unpublished notebook'
    return 'External runner or dynamic lookup'

def reason(p,kind,name,role,ref,hits):
    """First matching rule supplies the independent reason and consequence."""
    def keep(why,risk,confidence='high'):
        return why,risk,'KEEP',confidence
    def outside(why,risk,confidence='medium'):
        return why,risk,'CHECK OUTSIDE',confidence
    if kind=='file' and p.endswith('.tsbuildinfo') and not hits:
        if '--verified' in sys.argv:
            return 'Generated TS incremental state. No matches. See paired omission trial','Local incremental rebuild loses its cache','SAFE','high'
        return outside('Generated TS incremental state. Trial required','Incremental rebuild loses cache')
    if role=='sql' and not p.startswith('supabase/migrations/'):
        return keep('Isolated test definition, outside the migration chain','Database test loses its controlled fixture')
    if role=='sql' and kind!='file':
        return outside('SQL version in a historical migration. Check active signature and grants',
                       'Scheduler, reader, share gate or stored calculation','high')
    if kind=='file' and p.startswith(('asiaflows/history_seed/', 'nextdays/history/')):
        return keep('Directory-based lookup by the history reader','Lose seed coverage in future builds')
    if kind=='file' and p=='.github/actions/restore-technical-fx/action.yml':
        return keep('Composite action by directory name','Technical FX cache restore fails')
    if kind=='file' and p in ('site/package-lock.json','tests/package-lock.json','site/package.json','tests/package.json'):
        return keep('Resolved by npm from its working directory','Fresh install loses the dependency contract')
    if p.startswith('hybrid/reference_a37/'):
        return keep('Frozen reference implementation. One part still feeds the monitor','Study reproduction or HAC error calculation')
    if kind=='file' and p.startswith('flowcal/sample/'):
        return keep('Sample publication or visual evidence of light and dark layouts','Lose UI examples or test input')
    if kind=='file' and p.startswith('countries/mod/'):
        return outside('Reader can be resolved by registry string, see countries/fetch_all.py line 417','A release stops updating or disappears')
    if kind=='file' and record(p):
        return keep('Historical record, migration, instructions or linked documentation','Lose replay, audit trail or operating instructions')
    if kind=='workflow':
        return outside('Can run without code references. Inspect event keys','Scheduled dispatch, checks or publication stop','high')
    if p.startswith('node_modules/'):
        return outside('Tracked install from #721. Package resolution or transitive lookup',
                       'Clean tests or consumers using root resolution may fail')
    if kind=='dependency':
        providers={'et-xmlfile':'openpyxl','korean-lunar-calendar':'exchange-calendars',
                   'pyluach':'exchange-calendars','pytz':'pandas','toolz':'exchange-calendars'}
        if name in providers:
            return keep('Transitive requirement of '+providers[name]+' per installed metadata','Clean installation or calendar calculations fail')
        if name=='pycryptodome':
            return outside('Optional pypdf provider in a no-deps install','Encrypted public PDFs may stop opening')
        if name=='tsx':
            return outside('CLI in historical test instructions. Node 24 also runs the tests directly','Older developer environments may lose the documented runner')
        if role.endswith(('import','bundled','CDN')):
            return keep('Package imported or loaded from markup. Some imports are optional','Feature or its reference checker loses its implementation')
        if 'packages' in role:
            return keep('Locked installation closure, including transitive dependencies','Reproducible install or dependency integrity')
        if ref:
            return keep('Declared package with a matching reference','Import, install or test setup','medium')
        return outside('Declared but no separate name match. Check transitive, CLI and platform use','Install or import breaks')
    if p.startswith('site/vendor/'):
        return keep('Bundled third-party distribution. Check the whole import','Chart or attribution would break')
    if kind=='file' and p=='site/style.css.append':
        return keep('Layout test explicitly reads this suffix','Technicals layout fixture stops')
    if kind=='CSS' and p.startswith('site/'):
        return outside('CSS can match template output, state or generated class names','Layout, interaction, theme or print styling fails')
    if test(p) and (kind=='file' or name.startswith(('test','setUp','tearDown','pytest_'))):
        return keep('Discovered test, explicit harness or fixture','Regression coverage disappears','high' if kind!='file' or ref else 'medium')
    if p.startswith(('site/','supabase/functions/','scripts/','.github/')) and not test(p):
        return outside(('Name match. ' if hits else 'Review by entry point. ')+external(p),
                       {'site':'View, access or navigation fails','scripts':'Scheduled input or offline tool fails',
                        'supabase':'Pinned deployment or parsed data changes','.github':'Publication or CI breaks'}[p.split('/')[0]])
    if p.startswith(('hybrid/','technicals/','flows/','vol/','history/','countries/','altdata/','nextdays/',
                     'drivers_live/','attention/','analogs/','asiaflows/','flowcal/','cftc_live/','seasonality/','miltonberg/')) and not ref and not hits:
        return outside('No separate name. Scheduled publisher or historical entry point','Input coverage, validation or replay changes')
    if kind=='function' and name.startswith('<'):
        return keep('Inline callback, closure, operator or anonymous definition','Enclosing expression loses behaviour','medium')
    if kind=='function' and name.startswith('__') and name.endswith('__'):
        return keep('Python protocol hook may be invoked implicitly','Protocol or object lifecycle changes')
    if kind=='CSS':
        if not hits or name.startswith('@') or p.startswith('site/'):
            return outside('Selector or at-rule can be constructed or conditional','Responsive, interactive or print styling changes')
        return keep('Selector token found outside stylesheet','Rendered layout or state changes','medium')
    if ref:
        return keep('Separate reference. Inspect for name collisions before relying on it',
                    'Caller, report or reproducible test loses input','medium')
    if kind=='file' and p.startswith('research/') and p.endswith(('.csv','.json','.txt','.png','.tsv')):
        return keep('Study evidence or baseline, even when not imported','Cannot reproduce or compare the study')
    return outside(('Only local name matches. ' if hits else 'No independent name match. ')+external(p),
                   'Manual rerun, import or runtime lookup fails','low' if hits else 'medium')

def keys(p,kind,name):
    if kind in ('file','workflow'):
        f = Path(p)
        yield f.name
        if f.suffix in ('.py','.ts','.js','.mjs','.cjs','.gs','.cpp','.hpp','.sh') and f.stem!='__init__':
            yield f.stem
    elif kind=='CSS':
        yield from re.findall(r'[.#]([A-Za-z_][\w-]*)',name)
    elif not name.startswith('<'):
        yield name.rsplit('.',1)[-1]
        if kind=='dependency':
            yield {'python-dateutil':'dateutil','korean-lunar-calendar':'korean_lunar_calendar',
                   'exchange-calendars':'exchange_calendars','QuantLib':'QuantLib'}.get(name,name.replace('-','_'))

def inventory():
    dates = last_edits()
    folder=Local(sys.argv[sys.argv.index('--dates')+1]) if '--dates' in sys.argv else None
    def stamps(p,src):
        f=folder/(p+'.json') if folder else None
        if not f or not f.exists():
            return lambda *args:dates[p]
        starts,days=[0],[]
        for line in src.splitlines(keepends=True):
            starts.append(starts[-1]+len(line.encode()))
        for line,length,day in json.loads(f.read_bytes()):
            assert len(days)==line
            days.extend([day]*length)
        def day(l,c,size):
            first_byte=starts[l]+c
            end=bisect_right(starts,first_byte+max(size-1,0))
            return max(days[l:end],default=dates[p])
        return day

    files = {p:(size,src) for p,size,src in objects()}
    assert len(files)==3697 and not (files.keys()-dates.keys())
    rows = []
    wanted = set()
    for p,(size,src) in files.items():
        rows.append((p,'file','',0,0,size,'path'))
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore',SyntaxWarning)
                rows.extend((p,*r) for r in symbols(p,src))
        except Exception as e:
            print(p,str(e)[:140],file=sys.stderr)
            raise
    for p,k,n,*_ in rows:
        wanted.update(keys(p,k,n))
    # Two indexes. Basenames with extensions, identifiers and package names are
    # distinct. Keep a per-file occurrence count and the first matching line.
    idx = defaultdict(dict)
    tok = re.compile(r'[\w$]+',re.ASCII)
    compound = re.compile(r'@[\w.-]+/[\w.-]+|[\w$-]+(?:[.-][\w$-]+)+',re.ASCII)
    for p,(_,src) in files.items():
        for i,line in enumerate(src.splitlines(),1):
            for rex in (tok,compound):
                for sym in rex.findall(line):
                    if sym in wanted:
                        first = idx[sym].setdefault(p,[i,0])
                        first[1]+=1
    # Do not count a file as a reference to its own path. Include directory names
    # in the path search. References in file contents take precedence.
    paths = defaultdict(set)
    for p in files:
        for name in tok.findall(p)+compound.findall(p):
            if name in wanted:paths[name].add(p)
    order = lambda q:(q.startswith('node_modules/'),record(q),test(q))
    closest = {name: sorted(uses,key=order)[:2] for name,uses in idx.items()}
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['path','kind','symbol','line','column','size','last commit date','why it looks dead',
                     'every place searched','what would break if wrong','verdict','confidence','evidence','source'])
    counts=Counter()
    for p,k,n,l,c,size,src in rows:
        if k=='file':
            stamps_for=stamps(p,files[p][1])
        date=dates[p] if k in ('file','workflow') else stamps_for(l,c,size)

        names = list(dict.fromkeys(keys(p,k,n)))
        best = None
        for key in names:
            uses = idx.get(key,{})
            own = uses.get(p,[0,0])[1] - (1 if k!='file' else 0)
            other = len(uses)-int(p in uses)
            if other:
                q = next(q for q in closest[key] if q!=p)
                best = (other,q+':'+str(uses[q][0]),key)
                break
            if own>0 and best is None:
                best = (0,'same file ×'+str(own),key)
        hits,ref,key = best or (0,'',names[0] if names else '')
        if k=='file':
            if p.startswith('asiaflows/history_seed/'):
                hits,ref,key=1,'asiaflows/history.py:35,103','history_seed'
            if p.startswith('nextdays/history/'):
                hits,ref,key=1,'nextdays/history.py:600,1788','history directory'
            if p=='.github/actions/restore-technical-fx/action.yml':
                hits,ref,key=4,'.github/workflows/flows.yml:46','restore-technical-fx'
        if p=='site/style.css' and k=='CSS' and not ref:
            if '.fc-' in n:
                hits,ref,key=1,'site/flowcal.js:36 (class factory)','fc- prefix'
            if '.nd-clear' in n:
                hits,ref,key=1,'site/nextdays.js:13,161 (tier class)','nd- prefix'
        why,risk,verdict,confidence=reason(p,k,n,src,ref if hits else '',bool(ref))
        if p.endswith('.tsbuildinfo') and (ref or any('tsbuildinfo' in f.lower() for f,(_,t) in files.items()
                   if not f.endswith('.tsbuildinfo')) or any('tsbuildinfo' in t.lower() for f,(_,t) in files.items()
                   if not f.endswith('.tsbuildinfo'))):
            raise ValueError((p,ref))
        search='3697 paths + text, gzip, tests, docs, workflows, SQL, vendor'
        if key:
            search+=' via '+key
        else:
            search+=' via enclosing definition'
        evidence=(ref+(' + '+str(hits-1)+' files' if hits>1 else '')) or ('no name match' if key else 'no standalone name')
        if key and key in paths:
            pc=len(paths[key])-int(p in paths[key])
            if pc>0:
                evidence+=' / '+str(pc)+' path tokens'
        # Protect spreadsheet readers. Descriptive strings are never formulas.
        if n and n[0] in '=+-@':
            n="'"+n
        writer.writerow([p,k,n,l+1,c+1,size,date,why,search,risk,verdict,confidence,evidence,src])
        counts[k]+=1
    print(counts,file=sys.stderr)

if __name__=='__main__':
    inventory()
