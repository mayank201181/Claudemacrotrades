"""Join browser controls to source templates. Write CSV on stdout and counts in C53_OUT."""
import collections as c, csv, functools, hashlib, html, json, os, pathlib, re, sys
from urllib.parse import urldefrag, urlsplit

root = pathlib.Path(os.environ.get('C53_OUT', 'button-run'))
@functools.cache
def load(name):
    return json.loads((root/name).read_text())
def read(name,default=None):
    return load(name) if (root/name).exists() else default
widths = (390, 1280)
modes = ('offline', 'timeout', '401', '403', '503', 'empty', 'bad', 'hold')
defs, links = read('definitions.json'), read('links.json', {})
entries, navigation, retry, faults, gates, states, interactions, hotkeys = {}, {}, {}, {}, {}, {}, {}, {}
reads={}
details={}
wire_samples={}
def families(names):
    # Match only within a tab. Per-asset and per-study files share one route family.
    return frozenset(re.sub(r'(/[^/]+)/[^/]+\.json$',r'\1/*',n) for n in names)
for width in widths:
    for mode in modes:
        for event in (*read(f'details-{width}-{mode}.json',[]), *read(f'targeted-{width}-{mode}.json',[])):
            if event.get('injected'):
                details[event['source'],event['area'],event['choice'],width,mode]=event
                family=families(event['injected'])
                wire_samples[event['area'],family,width,mode]=dict(event,representative=True,byWire=True)
        for name in ('reads','reads-extra','reads-more'):
            for event in read(f'{name}-{width}-{mode}.json',[]):
                if event.get('injected'):
                    reads[event['ref'],width,mode]=event
                    family=families(event['injected'])
                    wire_samples[event['tab'],family,width,mode]=dict(event,representative=True,byWire=True)
                    for sample in event.get('similar',[]):
                        reads.setdefault((sample,width,mode),dict(event,representative=True))
for f in ('realgates', 'gate-extra', 'view-content', 'gate-check'):
    for g in read(f+'.json', []):
        key=g['what'],g['mode'],g['width']
        if (g['what']=='session' and g.get('failure','').startswith('page.waitForFunction: Timeout 45000ms') and
                gates.get(key,{}).get('requests')):
            # The supplemental wait expired after a completed, routed refresh attempt.
            gates[key]['pendingRestore']=True
        else:
            gates[key]=g
for f in ('states', 'states-extra'):
    for s in read(f+'.json', []):
        states[s['step'],s['width']] = s
focus_tests={}
for f in ('keys','keys-extra','keys-check'):
    for k in read(f+'.json', []):
        if 'key' in k:
            hotkeys[k['key'],k['width']] = k
            if k['key'].startswith('focus/'):
                area=k['key'].split('/')[1].split('~')[0]
                focus_tests[area,k['selector'],k['width']]=k
def source(x):
    for ref in x['origin'].split(','):
        if ref in defs:
            return ref
        if (d:=defs.get(ref+':1')) and d['tag']==x['tag']:
            return ref+':1'
    if dict(x.get('data',[])).get('gtGo')=='attention' and not x['origin']:
        # Historical capture before the DOM fallback. The first edition has a numbered page item.
        return 'gemini-themes.js:225:1' if x['step']=='open' else 'gemini-themes.js:158:1'
    if x.get('id')=='tv-attr-logo':
        return next(k for k in defs if k.startswith('vendor/'))
    raise ValueError(x['origin'])

def item(ref, area, variant='', w=None, sample=None):
    key = ref,area,variant
    row = entries.setdefault(key, {'seen':set(), 'examples':[], 'actions':[], 'links':set(), 'proof':c.defaultdict(list)})
    if w:
        row['seen'].add(w)
    if sample:
        row['examples'].append(sample)
        row['links'].update(sample.get('addresses',[]))
        acted=interactions.get((w,sample['branch']),[])
        if ref=='technicals.js:164:1':
            # The same chart button is also rendered inside Trend.
            acted=[event for event in acted if event.get('tab')==area]
        row['actions'].extend(acted)
        row['proof'][w].extend(acted)
        for mode in modes:
            if event:=reads.get((sample['branch'],w,mode)):
                if ref=='technicals.js:164:1' and event.get('tab')!=area:
                    event=dict(event,representative=True)
                events=row.setdefault('reads',{})
                if not event.get('representative') or (w,mode) not in events:
                    events[w,mode]=event
    return row

# Stable choices expand independently. Repetitions of a row, period, feed item or chart use
# one handler per context. Addresses are checked separately even inside one link template.
def fields(x):
    return {a:b for a,b in x['data'] if b!='*' and a not in ('label','s0','s1','position','num','band','rank','row','acc')}
def identify(x):
    ref = source(x)
    d = fields(x)
    area = x['tab'] if x['tab']!='boot' else 'health'
    # On a restricted walk, opening a group first lands on its default child.
    # Attribute that transient screen to the actual child, not the next requested one.
    if x['step'].startswith('group '):
        area={'sources':'youtube','analytics':'positioning','research':'research'}[x['step'].split()[1]]
    if ref.startswith('index.html'):
        area = d.get('tab') or ('navigation' if d.get('group') or x['id'] in ['signout','themeToggle'] else area)
    if ref.startswith('search.js:') or x['id']=='searchBtn' or ref.startswith('index.html:118:'):
        area = 'search'
    if ref.startswith('asiaflows-history.js:46:'):
        frame = x['origin'].split(',')[2]
        sig = 'Event date' if frame.endswith(':299') else x['text']
    elif ref.startswith(('attention-strip.js:185:', 'moves-history.js:265:', 'moves.js:117:', 'attention.js:214:',
                         'close-health.js:124:', 'moves.js:163:', 'nextdays.js:208:', 'nextdays.js:86:', 'nextdays-history.js:430:')):
        sig = x['hint'] + ' ' + re.sub(r'\s+(?:\d+|↓)$|\s+\(\d+\).*$', '', x['text'])
        if ref.startswith('moves-history'):
            sig = 'Band '+sig.strip()
    elif ref.startswith('seasonality.js:91:'):
        sig = x['hint']+' '+str(d.get('v',''))
    elif x['tag'] in ('tr','div','td','summary','b','svg'):
        sig = ''
    else:
        sig = ' '.join(k+'='+v for k,v in d.items())
    return ref, area, sig.strip()

retry_sources = dict(history='history.js:748:1',hybrid='hybrid.js:85:1',vol='vol.js:35:1',
                     analogs='analogs.js:332:1',technicals='technicals.js:778:1',seasonality='seasonality.js:745:1')
missing_files,loaded_files=set(),set(read('picker-check.json',[]))
for w in widths:
    for label in ('walk','revisit','press','follow'):
        p = read(f'{label}-{w}-ok.json',{})
        absent=set(p.get('miss',[]))
        missing_files.update(absent)
        for event in (*p.get('results',[]),*p.get('presses',[])):
            urls=set(event.get('effects',event.get('calls',[])))
            loaded_files.update(urls-absent)
            event['missing']=urls & absent
        for r in p.get('results',[]):
            if r.get('key'):
                interactions.setdefault((w,r['key']),[]).append(r)
            if r['step']=='open':
                navigation[r['tab'],w] = r
        for r in p.get('presses',[]):
            interactions.setdefault((w,r['ref']),[]).append(r)
    # The focused repeat adds actions only. It must not replace initial
    # navigation or change the set of distinct templates and addresses.
    for name in ('focus','local'):
        focused=read(f'{name}-{w}-ok.json',{})
        for event in focused.get('presses',[]):
            addresses=set(event.get('effects',[]))
            event['missing']=addresses & set(focused.get('miss',[]))
            interactions.setdefault((w,event['ref']),[]).append(event)
    for label in ('walk','revisit','press','follow'):
        for x in read(f'{label}-{w}-ok.json',{}).get('controls',[]):
            source_ref,area,sig=identify(x)
            addresses = [a for a in x.get('addresses',[]) if not (urlsplit(a).hostname or '').endswith('.invalid')]
            if not addresses:
                item(source_ref,area,sig,w,x)
            for a in addresses:
                host=urlsplit(a).hostname or 'local'
                destination_id=hashlib.sha256(urldefrag(a).url.encode()).hexdigest()[:10]
                item(source_ref,area,(sig+' '+host+' #'+destination_id).strip(),w,dict(x,addresses=[a]))
    for mode in modes:
        again=read(f'recovery-{w}-{mode}.json',{}).get('results',[])
        replay={(r['tab'],r['step']):r['replay'] for r in again if 'replay' in r}
        primary=read(f'network-{w}-{mode}.json')['results']
        missed={(r['tab'],r['step']) for r in primary if not r['calls']}
        replacements=[r for r in again if (r['tab'],r['step']) in missed and r['calls']]
        for r in primary+replacements+read(f'network-extra-{w}-{mode}.json',{}).get('results',[]):
            t,step = r['tab'],r['step']
            if t=='health' and step=='.ch-top button':
                step='.close-health button'
            faults[t,step,mode,w] = r
            if not r['retry'] or step.startswith('group '):
                continue
            ref = 'grok.js:89:1' if t=='grok' and step=='open' else retry_sources.get(t,'app.js:511:1')
            extra = 'Morning report' if t=='grok' and step!='open' else 'Opus' if step=='[data-model=opus]' else ''
            row=item(ref,t,extra,w)
            row['retry'] = step
            if (action:=replay.get((t,step))):
                row['actions'].append(action)
                row['proof'][w].append(action)
                row.setdefault('retried',{})[w,mode]=action

gate_refs = {'21':'login','24':'login','25':'login','27':'login','28':'create','35':'name','38':'name','39':'name',
             '44':'code','47':'code','49':'code'}
for line,what in gate_refs.items():
    for w in widths:
        direct = gates.get((what,'ok',w),{})
        item('index.html:'+line+':1','access',what,w if direct.get('requests') else None)['gate'] = what
        if what=='name':
            visitor = states.get(('spaces',w),{})
            item('index.html:'+line+':1','access','public name',w if visitor.get('screens') else None)['gate'] = 'visitor'

for ref,d in defs.items():
    if d['tag']=='key':
        for w in widths:
            observed = bool(hotkeys.get((ref,w),{}).get('focused'))
            if ref.startswith('search.js:'):
                names={'Control+K':'shortcut Control+k','Meta+K':'shortcut Meta+k','/':'shortcut /','Escape':'shortcut Escape','Enter':'search demo'}
                observed |= any(r['step']==names[d['name']] for r in read(f'walk-{w}-ok.json')['results'])
            item(ref,'shortcuts',d['name'],w if observed else None)
    if d['tag']=='view':
        for w in widths:
            name=d['name']
            g = (states.get(('share-bare' if name.startswith('analogs') else 'history-bare',w),{})
                 if 'signed in' in name else gates.get(('share',name,w),{}))
            ok = '#app' in g.get('screen',g.get('screens',[]))
            item(ref,'share links' if 'signed in' not in name else 'signed-in links',name,w if ok else None)
    if d['tag']=='gate':
        for w in widths:
            checked=bool(gates.get((d['name'],'ok',w),{}).get('requests'))
            item(ref,'access',d['name'],w if checked else None)['gate']=d['name']

def section(ref):
    name,line = ref.split(':')[:2]
    if name=='app.js':
        n=int(line)
        return ('navigation' if n<510 else 'history' if n<674 else 'feeds' if n<1100 else 'themes' if n<1400 else
                'cftc and seasonality' if n<1500 else 'trades' if n<2500 else 'questions')
    aliases={'technical':'technicals','moves':'movers','studies':'research','posts':'feeds','compare':'comparison',
             'source':'feeds','analogs':'analogs','theme':'themes','gemini':'olderpages','flowcal':'attention',
             'nextdays':'attention','flows':'drivers','close':'health'}
    f=name.split('.')[0].split('-')[0]
    return aliases.get(f,f)

# A few helpers give different meanings to the very same template. Count the static
# choices even when the snapshot contains no bond leg, viable book or Other market.
conditional_names={
    'ma=mode v=eqvol':'Equal-vol sizing', 'ma=mode v=custom':'Custom sizing',
    'ma=scale v=raw':'Historical %', 'ma=scale v=rescaled':'Rescaled to reference vol',
    'ma=discard v=':'Discard incomplete edits', 'field=weight':'Signed weight',
    'field=duration':'Duration in years','field=target':'Annual volatility target',
    'v=other':'Other markets','v= date reset':'Any entry or close date'}
for choice in conditional_names:
    ref='analogs-multi.js:333:1' if choice.startswith('field') else (
        'analogs-multi.js:148:1' if choice.startswith('ma=') else 'app.js:2145:1')
    item(ref,'trades' if ref.startswith('app.js') else 'analogs',choice)
covered={k[0] for k in entries}
for ref in defs.keys()-covered:
    item(ref,section(ref))
for (ref,area,v),row in entries.items():
    if ref=='index.html:72:1':
        row['gate']='logout'
    if ref.startswith('app.js:644:'):
        row['gate']='revoke' if 'revoked' in v else 'allow'
    if ref=='app.js:631:1':
        row['gate']='visitors'
    if ref=='app.js:645:1':
        row['gate']='access-list'

def combined(fn):
    values=[fn(w) for w in widths]
    return values[0] if values[0]==values[1] else ' / '.join(f'{w} {v}' for w,v in zip(widths,values))
gate_names={'allow':'dash_trade_access_set','revoke':'dash_trade_access_set','access-list':'dash_trade_access_list',
            'visitors':'dash_country_visitors','login':'token','create':'signup','access':'dash_trades_access',
            'name':'dash_trades_access','visitor':'dash_country_visit','code':'dash_trades_unlock',
            'logout':'logout','index':'dash_index','session':'token'}

def edge(what,w):
    def text(mode):
        return gates.get((what,mode,w),{}).get('text','')
    if what=='login' and 'Invalid login credentials' in text('wrong'):
        return 'wrong password rejected'
    if what=='code' and 'did not match' in text('pending'):
        results=['wrong code rejected']
        if '8 characters' in text('short') and gates[what,'short',w]['requests']==0:
            results.append('short stopped locally')
        for mode,match in [('locked','wrong codes'),('revoked','no longer active'),('busy','Too many requests')]:
            if match in text(mode):
                results.append(mode+' explained')
        return ', '.join(results)
    if what=='index' and 'allow-list' in text('expired'):
        return 'expired token blamed on allow-list'
    if what=='session' and gates.get((what,'expired',w),{}).get('screen')=='#login':
        return 'rejected refresh opens bare sign-in'
    if what in ('name','visitor'):
        result=states.get(('spaces-keyed' if what=='name' else 'spaces',w),{})
        if '#nameGate' in result.get('screens',[]) and not result.get('name'):
            return 'spaces ignored with no explanation'
    if what in ('allow','revoke'):
        return 'write can leave old access with no warning'
    return ''

def view_id(name):
    return 'content-'+name.replace(' (signed in)','-bare')

def view_effect(name,mode,w):
    result=gates.get((view_id(name),mode,w),{})
    if not result.get('requests'):
        return 'not run'
    content=result.get('main','')
    if result.get('loading'):
        return 'still loading' if mode=='hold' else 'loading at quick sample'
    if 'link is not active' in content:
        return 'calls link inactive'
    if name=='trades':
        if mode=='hold':
            return 'blank stats, progress hidden'
        return 'blank stats, retry hidden' if not result.get('retry') else 'retry available'
    if not content:
        return 'blank'
    if name in ('themes','th','all'):
        if 'unreadable index' in content:
            return 'says unreadable index'
        if mode=='hold' and not content.strip('‹› '):
            return 'only navigation visible'
        return 'page visible, content unconfirmed'
    if name in raw:
        return ('raw parsing error' if mode in ('empty','bad') else 'technical error')+(' + Retry' if result.get('retry') else '')
    if result.get('retry'):
        return 'error + Retry'
    return 'unavailable'
def gate_effect(what,mode,w):
    if what in ('access-list','visitors','visitor'):
        event=states.get((what+'-'+mode,w),{})
        if event.get('failure') or not event:
            return 'not run'
        if gate_names[what] not in event.get('calls',[]):
            return 'not run'
        if what=='visitor':
            return 'opens despite log failure' if '#app' in event.get('screens',[]) else 'not open'
        if event['errors']:
            return 'control missing + script error'
        return ('missing without warning' if mode!='hold' else 'missing at checkpoint') if not event.get('alert') else 'error visible'
    g=gates.get((what,mode,w),{})
    if not g or g.get('failure'):
        return 'not run'
    text=g.get('text','')
    if what in ('allow','revoke'):
        if mode=='hold':
            return 'disabled, no progress'
        current=g.get('ownerAction' if what=='revoke' else 'otherAction')
        return 'unchanged, no warning' if (current or '').strip().lower()==what else 'readback unverified'
    if what=='logout':
        return 'login screen' if g['screen']=='#login' else 'desk still visible' if g['screen']=='#app' else 'pending'
    if what=='session':
        if g.get('pendingRestore'):
            return 'no login or feed by 45 s'
        return 'login without reason' if g['screen']=='#login' else 'blank at checkpoint' if not g['screen'] else 'desk visible'
    if mode=='hold':
        return {'login':'Signing in…','create':'no progress','name':'name form waits','code':'code form waits',
                'access':'shell exposed','index':'empty shell'}.get(what,'pending')
    if 'allow-list' in text:
        return 'blames allow-list'
    if what=='index':
        return 'proceeds with no index'
    if 'link is not active' in text:
        return 'calls link inactive'
    if what in ('create','login'):
        return {'bad':'raw JSON error','empty':'raw JSON error','offline':'Failed to fetch',
                'timeout':'Failed to fetch','503':'empty error object'}.get(mode,'raw refusal')
    return 'inspect manually'

def tab_effect(t,step,mode,w):
    r=faults.get((t,step,mode,w))
    if not r or not r.get('calls'):
        return 'no sample'
    if r['loading']:
        return 'still loading' if mode=='hold' else 'loading at quick sample'
    if t=='health' and 'checked ' in r['main'].lower():
        return 'previous check visible'
    if t=='trades' and step=='open':
        return 'blank stats, progress hidden' if mode=='hold' else 'blank stats, retry hidden'
    if t=='countries' and r['errors']:
        return 'raw error + script error'
    if t in ('debates','research') and mode=='empty':
        return 'says nothing stored'
    if t=='olderpages' and mode=='empty':
        return 'Not found'
    if t in raw:
        return ('technical error' if mode not in ('empty','bad') else 'raw parsing error')+(' + Retry' if r['retry'] else '')
    if r['retry']:
        return 'error + Retry'
    if t in ('attention','movers'):
        return 'select again'
    return 'unavailable + Refresh' if t in ('trend','health','positioning') else 'unavailable'

def read_effect(event,mode):
    if event.get('loading'):
        return 'still loading' if mode=='hold' else 'loading at quick sample'
    if event.get('blank'):
        return 'blank'
    if event.get('technical'):
        return 'technical error'
    if event.get('retry'):
        return 'warning + Retry'
    if event.get('errors'):
        return 'script error'
    if event.get('message'):
        return 'screen message'
    return 'no warning detected'
raw={'countries','miltonberg','debates','research','vol','hybrid','seasonality','asiaflows','altdata','drivers','cftc'}

# Descriptions deliberately omit the data inside a row, post, digest or chart.
names={
 'app.js:396:1':'Show newer edition','app.js:511:1':'Retry failed read','app.js:631:1':'Share visitors',
 'app.js:645:1':'Code link access','app.js:1029:1':'Expand feed section','app.js:1060:1':'Call log',
 'app.js:1120:1':'Expand digest section','app.js:1199:1':'Edition source','app.js:1201:1':'Full theme',
 'app.js:1271:1':'Expand section','app.js:1427:1':'Scanner commentary','app.js:1453:1':'Commentary date',
 'app.js:1554:1':'Annual bridge','app.js:1935:1':'Valuation coverage','app.js:2182:1':'Clear column filters',
 'app.js:2209:1':'Open entered item','app.js:2264:1':'Open alternate card','app.js:2304:1':'Open reason row',
 'app.js:2411:1':'Open tested item','app.js:2579:1':'Open question','app.js:2618:1':'Question link',
 'app.js:2803:1':'Open voice','asiaflows.js:52:1':'Similar flows by window','attention-strip.js:111:1':'Outcome market',
 'attention-strip.js:202:1':'After similar readings','attention-strip.js:340:1':'Go to signal',
 'attention-strip.js:368:1':'Show all signals','attention.js:297:1':'Show all rows','analogs.js:927:1':'Inspect analogue chart',
 'analogs-multi.js:333:1':'Edit leg weight','compare.js:76:1':'Expand comparison','countries.js:525:1':'Calendar country',
 'countries.js:579:1':'Indicator','countries.js:496:1':'CSV download helper','countries.js:360:1':'Open qualitative release',
 'countries.js:363:1':'Open quantitative release','flows.js:281:1':'Inspect weekly chart','flowcal.js:45:1':'Calendar source',
 'gemini-themes.js:158:1':'Open source note','gemini-themes.js:225:1':'Open source reference',
 'history.js:235:1':'CSV download helper','history-curves.js:425:1':'Curve range','history-curves.js:451:1':'Curve download helper',
 'history-chart.js:220:1':'Chart coverage','history-export.js:265:1':'History download helper',
 'hybrid.js:594:1':'Scenario forward level','moves-scan.js:104:1':'Open noteworthy move',
 'moves.js:194:1':'Open move history','moves.js:236:1':'Show all moves','moves-history.js:217:1':'Chart event date',
 'nextdays.js:109:1':'View past releases','nextdays-history.js:380:1':'Chart release date',
 'nextdays-history.js:401:1':'Similar release sizes','posts.js:24:1':'Open post','posts.js:87:1':'Expand post',
 'search.js:218:1':'Open search result','source-lists.js:11:1':'Open source',
 'technical-chart-studies.js:58:1':'Toggle chart study','technical-charts.js:131:1':'Chart toolbar option',
 'technical-charts.js:744:1':'Open signed-in dashboard','technicals.js:164:1':'Open market chart',
 'trend.js:270:1':'Expand ticker name','vol.js:62:1':'Scrollable table','index.html:118:1':'Search form',
 'index.html:132:1':'Previous edition','index.html:133:1':'Edition date','index.html:134:1':'Next edition',
 'index.html:143:1':'Previous feed','index.html:144:1':'Feed date','index.html:145:1':'Next feed',
 'index.html:168:1':'Book as of','index.html:21:1':'Sign-in form','index.html:24:1':'Email','index.html:25:1':'Password',
 'index.html:35:1':'Name form','index.html:38:1':'Visitor name','index.html:44:1':'Code form','index.html:47:1':'Access code',
}
names.update({
 'analogs.js:378:1':'Open historical match',
 'analogs.js:476:1':'Match components','analogs.js:482:1':'Results with one component omitted',
 'index.html:72:1':'Sign out','index.html:64:1':'Search',
 'history.js:964:1':'Open history chart','history.js:971:1':'Open history table',
 'history.js:1003:1':'Remove from basket','compare.js:44:1':'Newer items',
 'debates.js:78:1':'Open discussion','search.js:217:1':'Open search result',
 'index.html:118:2':'Search the dashboard','index.html:118:3':'Close search',
 'rate-context.js:87:1':'Open rate series','rmb.js:60:1':'Open currency series',
 'altdata.js:328:1':'Inspect heatmap cell','altdata.js:423:1':'Economy','analogs.js:188:1':'Select episode',
 'analogs-multi.js:247:1':'Match details','analogs.js:179:1':'Dates and overlaps','analogs.js:362:1':'Fifth close',
 'analogs.js:733:1':'Levels or changes','analogs.js:877:1':'Match breakdown','asiaflows.js:86:1':'Select flow line',
 'asiaflows-history.js:365:1':'Dates and sources','attention.js:183:1':'How to read',
 'flowcal.js:174:1':'Event details','flowcal.js:227:1':'Milestone details','flowcal.js:236:1':'More entries',
 'flowcal.js:269:1':'Sources read','flowcal.js:338:1':'Previous three days','nextdays-history.js:304:1':'Market',
 'nextdays.js:172:1':'Event group','nextdays.js:275:1':'Show edition','cftc.js:340:1':'Report details',
 'countries.js:596:1':'Indicator group','debates.js:52:1':'Reason and speakers','app.js:1070:1':'Call log section',
 'app.js:1072:1':'Dated edition','drivers.js:238:1':'Driver series','grok.js:24:1':'Message details',
 'history.js:919:1':'Add to basket','history.js:1058:1':'Truncated history','history.js:1171:1':'Finding dates',
 'history.js:1175:1':'Check details','history.js:1185:1':'Check details','hybrid.js:180:1':'Conditional comparison',
 'hybrid.js:494:1':'Time range','hybrid.js:499:1':'Pair comparison','hybrid.js:561:1':'Ranked pair',
 'hybrid.js:648:1':'Historical example','moves-history.js:229:1':'More dates','moves-scan.js:154:1':'Other markets',
 'moves-scan.js:167:1':'More candidates','moves-scan.js:184:1':'Thin sample list','moves.js:244:1':'Method and gaps',
 'gemini-themes.js:235:1':'Edition group','gemini-themes.js:274:1':'Digest group',
 'gemini-themes.js:236:1':'Jump to group','gemini-themes.js:279:1':'Jump to section','source-lists.js:17:1':'More on this',
 'source-lists.js:21:1':'Additional sources','source-lists.js:26:1':'More in group','trend.js:83:1':'Open trend market',
 'seasonality.js:141:1':'Coverage below threshold','seasonality.js:261:1':'Annual coverage',
 'technicals.js:389:1':'Open detail','technicals.js:395:1':'Open detail','technicals.js:425:1':'Lag reasons',
 'technicals.js:446:1':'Signal family counts','technicals.js:478:1':'New signal window','technicals.js:480:1':'Sort new signals',
 'technicals.js:502:1':'More ranked signals','technicals.js:532:1':'Vote distribution','technicals.js:576:1':'Coverage',
 'technicals.js:597:1':'Four-hour gaps','technicals.js:717:1':'Signal explanation','theme-pages.js:35:1':'More and sources',
 'theme-pages.js:61:1':'Edition section','trend.js:511:1':'Market expansion','trend.js:965:1':'Model events',
 'trend.js:966:1':'Model fetch notes','vol.js:231:1':'Report counts'
})
def label(ref,d,x,v):
    if ref=='analogs.js:912:1':
        return 'Toggle comparison path'
    if ref in ('analogs-multi.js:148:1','analogs-multi.js:333:1','app.js:2145:1') and v in conditional_names:
        return conditional_names[v]
    if ref=='app.js:2145:1':
        return {'v=b2':'Last 2 business days','v=b5':'Last 5 business days','v=today':'Today','v=d30':'Last 30 days',
                'v=fx':'FX','v=rates':'Rates','v=commod':'Commodities','v=equity':'Equities','v=':'All markets'}.get(v,v)
    if ref.startswith('app.js:2151:'):
        return {'r=from':'From date','r=to':'To date','v=custom':'Apply date range'}.get(v,v)
    if ref=='hybrid.js:64:1':
        return 'Selector '+v
    tag=d['tag']
    if ref in names:
        return names[ref]
    if tag=='key':
        return 'Key '+v
    if tag=='view':
        return '?view='+v
    if tag=='gate':
        return dict(index='Load signed-in dashboard',session='Restore saved session',access='Check shared device')[v]
    if tag=='th':
        return 'Sort '+v
    if tag=='tr':
        return d.get('name','Expand row')
    if tag=='span':
        return 'Open deep dive' if 'data-sid' in d['fragment'] else 'Expand candidate'
    if tag=='a':
        return d.get('name','Source link')
    if ref=='history.js:1250:1':
        return 'From date' if v=='from=' else 'To date'
    if v and (tag in ('button','select','input') and not ref.startswith('index.html') or ref.startswith('index.html:7') and 'model=' in v):
        if 'sort=' in v.lower():
            return 'Sort '+v
        if 'flt=' in v:
            return 'Filter '+v.removeprefix('flt=')
        if ref.startswith('app.js:644:') and v.startswith('to='):
            return 'Revoke' if 'revoked' in v else 'Allow'
        if 'study=' in v:
            return 'Study '+(v.removeprefix('study=') or 'Confluence')
        if ref=='app.js:2145:1' and v=='v=':
            return 'All markets'
        return v
    fragment=d.get('fragment','')
    m=re.search(r'aria-label="([^"$<]+)"',fragment)
    if m:
        return m[1]
    if tag=='summary':
        text = re.sub(r'<[^>]*>','',fragment).split('${')[0].strip(' .·:—')
        return text[:44] if text and not text.startswith(('node(','el(','\'')) else 'Expand details'
    if d.get('name'):
        return d['name']
    if x.get('id'):
        return x['id']
    if x.get('title') and tag=='input':
        return x['title'][:42]
    if x.get('text') and tag=='button':
        return re.sub(r'\s+\d+$','',x['text'].split(' ⚠')[0])[:42]
    text=re.sub(r'<[^>]*>','',fragment).split('${')[0].strip()
    return (text[:45] if text and not text.startswith(('node(', 'document.', 'el(')) else tag+' on demand')

def destination(ref,x,row):
    if x.get('dest'):
        return 'internal '+x['dest']
    if defs[ref]['tag']!='a':
        return ''
    urls=row['links']
    if not urls and 'tradingview.com' in defs[ref].get('fragment',''):
        urls={'https://www.tradingview.com/'}
    results=c.Counter()
    for u in urls:
        if urlsplit(u).hostname=='desk.invalid':
            results['local route exists']+=1
        elif urlsplit(u).hostname=='example.invalid':
            results['fictional, no external request']+=1
        else:
            digest=hashlib.sha256(urldefrag(u).url.encode()).hexdigest()
            result=links.get(digest,{})
            results['HEAD '+str(result.get('code',''))+' '+result.get('status','unverified')]+=1
    if results:
        return ', '.join(f'{n} × {value}' if n>1 else value for value,n in sorted(results.items()))
    if 'download helper' in names.get(ref,''):
        return 'local object URL'
    if ref=='technical-charts.js:744:1':
        return '/ exists'
    return 'runtime address unobserved'

route_first={'sources':'youtube','analytics':'positioning','research':'research'}
def route_for(t,d,x,row):
    if 'close-health.js:53' in x.get('origin',''):
        return 'health','.close-health button','refresh'
    if 'tab' in d and x.get('origin','').startswith('index.html:'):
        return d['tab'],'open','tab'
    if d.get('group') in route_first and x.get('origin','').startswith('index.html:'):
        return route_first[d['group']],'group '+d['group'],'group'
    if row.get('retry'):
        return t,row['retry'],'retry source'
    if x.get('origin')=='analogs.js:332:1' and d.get('action')=='retry':
        return t,'open','same read'
    if x.get('id')=='tradeDate' or t=='trades' and ('p' in d or d.get('v') in ('list','others') or 'sub' in d):
        return t,'[data-v=list]' if d.get('v') in ('list','others') or 'sub' in d else 'open','same read'
    if d.get('model') and t=='themes':
        return t,{'carbon':'[data-model=carbon]','opus':'[data-model=opus]'}.get(d['model'],'open'),'tab variant'
    if 'g' in d and t=='grok':
        return t,'[data-g=morning]' if d['g']=='morning' else 'open','tab variant'
    if d.get('view') and t=='attention':
        view=d['view']
        return t,'open' if view=='next_days' else f'[data-view={view}]','tab variant'
    return None

labels_fault={f'index.html:{n}:1' for n in [21,35,44,118,132,133,134,143,144,145]}|{'app.js:1453:1','countries.js:525:1','countries.js:579:1'}
mouse_equiv={'attention.js:279:1':'adjacent focusable row','attention-strip.js:241:1':'nested button',
             'nextdays.js:136:1':'nested button','moves-history.js:271:1':'nested button','app.js:2304:1':'paired card'}
for line in (506,627,655,671):
    mouse_equiv[f'technicals.js:{line}:1']='nested asset button'
    names[f'technicals.js:{line}:1']='Open asset via row'
local_source={
 'analogs.js:933:1':'chart shading','analogs-multi.js:493:1':'read-only fallback after clipboard refusal',
 'attention-strip.js:111:1':'outcome market','app.js:396:2':'dismiss edition offer',
 'app.js:2182:1':'reset column filters','app.js:2264:1':'alternate item details',
 'gemini-themes.js:236:1':'generated group ID','gemini-themes.js:279:1':'generated section ID',
 'history-curves.js:239:2':'close curve sheet','history-curves.js:243:1':'curve date',
 'history-curves.js:244:1':'reset curve','history-curves.js:244:3':'local CSV object',
 'history-curves.js:400:1':'point readout','history-curves.js:425:1':'curve range',
 'history.js:796:1':'forward origin','history.js:798:1':'forward tenor',
 'hybrid.js:594:1':'forward input','hybrid.js:595:1':'scenario calculation',
 'moves-history.js:229:1':'more dates','moves-scan.js:167:1':'additional candidates',
 'technicals.js:478:1':'signal window','technicals.js:480:1':'signal order',
 'technicals.js:502:1':'more signals','trend.js:83:1':'market details',
}
# Only code paths that operate on the currently loaded data. In particular, exclude
# workbook exports, series selection and filters that can trigger extra fetches.
local_when_visible={
    'countries.js:485:1':'change chart window', 'countries.js:486:1':'create local CSV',
    'app.js:2145:1':'filter trade rows', 'app.js:2151:1':'edit date range',
    'app.js:2151:2':'edit date range', 'app.js:2151:3':'apply date range',
    'app.js:2226:1':'sort trade rows', 'history-chart.js:324:1':'change horizon',
    'history-curves.js:243:1':'change curve date', 'history-curves.js:244:3':'create local CSV',
    'history-curves.js:425:1':'change curve range', 'history.js:1003:1':'remove from basket',
    'history.js:1088:1':'page through table', 'history.js:1248:1':'change history window',
    'history.js:1250:1':'change date range', 'history.js:821:1':'expand search',
    'history.js:919:1':'add to basket', 'attention.js:297:1':'expand results',
    'technicals.js:450:1':'jump to section',
    **{f'trend.js:{n}:1':'filter, sort or mark local rows' for n in (270,288,291,292,293,294,632,633,634,635)}
}
def fault_id(what):
    if what in ('visitor','code','name','access'):
        return 'B2'
    if what in ('allow','revoke','access-list','visitors'):
        return 'B1'
    return 'B3'
def outcomes(ref,t,v,row):
    defn=defs[ref]
    tag=defn['tag']
    x=next((sample for sample in row['examples'] if not sample.get('disabled')),next(iter(row['examples']),{}))
    d=fields(x) if x else {}
    observed=row['seen']
    calls={name for a in row['actions'] for name in a.get('effects',a.get('calls',[]))}
    # Exclude unrelated feed completion, owner-list loads and periodic refreshes.
    if ref in ('index.html:71:1','countries.js:596:1','search.js:238:1'):
        calls.clear()
    if ref=='vol.js:63:1':
        calls={n for n in calls if n.startswith('vol-data/')}
    if ref=='countries.js:363:1':
        calls-={'dash_country_visitors','dash_trade_access_list'}
    for w in widths:
        for mode in modes:
            if event:=details.get((ref,t,v,w,mode)):
                row.setdefault('reads',{})[w,mode]=event
                calls.update(event['injected'])
    attempted=row['actions']
    doubles=[a for a in attempted if 'repeat' in a]
    gate=row.get('gate')
    target=destination(ref,x,row)
    name=html.unescape(label(ref,defn,x,v))
    faults_here=set()
    edge_case=''
    if ref in labels_fault:
        faults_here.add('B9')
    keyboard='not exercised'
    named='code only'
    if observed and x:
        keyboard=x['keyboard']
        if keyboard=='yes':
            keyboard='DOM tab stop'
        if any(a.get('focused') for a in attempted):
            keyboard='DOM focus reached' if x.get('keyboard')=='yes' else keyboard
        if ref in mouse_equiv:
            keyboard=mouse_equiv[ref]
        elif keyboard=='no':
            faults_here.add('B7')
        named='yes' if x['named'] else 'no'
    if ref in labels_fault:
        named='arrow only' if x.get('text') in ('‹','›') else 'no explicit name'
    if not observed and ref in mouse_equiv:
        keyboard=mouse_equiv[ref]+' in code'
    if not observed and tag in ('tr','th','span','b') and ref not in mouse_equiv:
        keyboard='mouse handler only in code'
        if ref=='seasonality.js:608:1':
            faults_here.add('B7')
    if not observed and tag in ('button','a','select','input','summary'):
        keyboard='native in source'
    if not observed:
        fragment=defn.get('fragment','')
        if 'aria-label=' in fragment:
            named='aria-label in source'
        elif re.search(r'>[^<$]{2,}',fragment):
            named='text in source'
    if not observed and ref=='analogs-multi.js:333:1':
        named='aria-label in source'
    if not observed and v in conditional_names and tag=='button':
        named='text in source'
    if observed and gate and not x:
        keyboard='focus reached' if tag=='button' else 'through fields' if tag=='form' else 'field filled'
        named='yes' if ref not in labels_fault else named
    if row.get('retry'):
        keyboard='DOM focus reached' if any(a.get('focused') for a in attempted) else 'native button'
        named='yes'
    if tag in ('view','key','gate'):
        named='n/a'
        keyboard='URL' if tag=='view' else 'automatic' if tag=='gate' else 'key exercised' if observed else 'handler in code'
    repeat='not exercised'
    if doubles:
        answers={'twice' if a['repeat']=='enabled' else a['repeat']+' after first' for a in doubles}
        if 'twice' in answers:
            answers.discard('available after first')
        repeat=', '.join(sorted(answers))
    elif any(a.get('again') for a in attempted):
        repeat='twice'
    elif tag=='a':
        repeat='one HEAD only' if 'HEAD' in target else 'not followed'
    elif observed and x.get('disabled') and not any(not sample['disabled'] for sample in row['examples']):
        repeat='disabled'
    elif tag in ('input','select','form') and observed:
        repeat='via form' if tag=='form' else 'editable'
    elif tag in ('gate','view'):
        repeat='new visit'
    elif tag=='summary':
        repeat='native toggle'
    if not observed:
        effect='source only'
    elif attempted:
        effect=('script error' if any(a.get('errors') for a in attempted) else
                'request issued' if calls else 'DOM changed' if any(a.get('changed') or a.get('redrawn') for a in attempted)
                else 'already selected' if any(a.get('selected') for a in attempted) else 'activated, effect unconfirmed')
    elif tag=='a':
        effect='destination check'
    elif row.get('retry'):
        effect='shown on error'
    elif repeat=='disabled':
        effect='disabled in fixture'
    else:
        effect='visible only'
    coverage=''
    matrix=None
    if gate:
        faults_here.add(fault_id(gate))
        edge_case=combined(lambda w:edge(gate,w))
        if gate_names[gate] in {n for s in (*gates.values(),*states.values()) for n in s.get('calls',[])}:
            calls.add(gate_names[gate])
        if gate in ['visitor','visitors','access-list']:
            effect={'visitor':'public name entry','visitors':'disclosure rendered','access-list':'access list rendered'}[gate]
        elif observed:
            effect={'login':'sign-in reached desk','create':'confirmation prompt','logout':'login screen',
                    'access':'name prompt','name':'code prompt','code':'desk visible','allow':'action submitted',
                    'revoke':'readback changes action','session':'refresh issued','index':'index read'}[gate]
        coverage=gate+(' read' if gate in ('visitors','access-list') else ' boundary')
        target={'allow':'access write','revoke':'access write','access-list':'owner access read','visitors':'owner visit read',
                'login':'password endpoint','create':'signup endpoint','access':'access check','name':'named access check',
                'visitor':'best-effort visit log','code':'unlock','logout':'logout','index':'dashboard index','session':'session refresh'}[gate]
        matrix=[combined(lambda w:gate_effect(gate,m,w)) for m in modes]
        if gate not in ('visitor','visitors','access-list','index','session','access'):
            def submitted(w):
                n=gates.get((gate,'double',w),{}).get('requests')
                return '1 call' if n==1 else f'{n} calls' if n is not None else 'not exercised'
            repeat=combined(submitted)
        elif gate=='visitor':
            repeat=combined(lambda w:states.get(('visitor-double',w),{}).get('repeat','not exercised'))
        if tag=='input':
            repeat='form '+repeat
    elif tag=='view':
        effect='route opened' if observed else effect
        def route(w):
            signed='signed in' in v
            result=(states.get(('share-bare' if v.startswith('analogs') else 'history-bare',w),{})
                    if signed else gates.get(('share',v,w),{}))
            active=result.get('active') or result.get('target')
            calls.update(result.get('calls',[]))
            return ('signed-in ' if signed else 'shared ')+(active or 'unverified')
        target=combined(route)
        what='index' if 'signed in' in v else 'access' if v in ('scan','th','trades','all','analogs') else 'visitor'
        after=[gates.get((view_id(v),mode,w),{}) for mode in modes for w in widths]
        if any(x.get('requests') for x in after):
            matrix=[combined(lambda w:view_effect(v,m,w)) for m in modes]
            coverage=('reselected after ' if any(x.get('reselected') for x in after) else 'after ')+what+' gate'
            calls.update(n for g in after for n in g.get('injected',[]))
            if 'still loading' in matrix[-1]:
                faults_here.add('B4')
            if v in raw:
                faults_here.add('B8')
            if v=='trades' and 'hidden' in matrix[0]:
                faults_here.add('B5')
        else:
            matrix=[combined(lambda w:gate_effect(what,m,w)) for m in modes]
            coverage='same gate, '+what+' sample'
        if any(gates.get(('missing',v,w),{}).get('screen')=='#codeGate' for w in widths):
            edge_case='missing key asks for original link'
        if v=='all':
            faults_here.add('B6')
        if what=='access' or v=='themes':
            faults_here.add('B2')
    elif tag=='key':
        target=ref.split('.')[0]+' key handler'
        effect='source only' if not observed else 'key exercised'
        if observed and not ref.startswith('search.js:'):
            def key_effect(w):
                event=hotkeys.get((ref,w),{})
                if event.get('focused'):
                    return 'DOM changed' if event.get('changed') else 'consumed' if event.get('consumed') else 'pressed, effect unconfirmed'
                return 'not exercised'
            effect=combined(key_effect)
        coverage='shortcut'
    elif tag=='a':
        coverage='destination'
    elif observed and ref=='search.js:238:1':
        coverage='local in source'
        target='expand matches already in memory'
        matrix=['local in source']*8
    elif observed and not attempted and (ref in local_when_visible or tag=='summary' and
            not ref.startswith(('hybrid.js:180:','hybrid.js:499:','trend.js:511:'))):
        coverage='local in source'
        target=local_when_visible.get(ref,'disclosure')
        matrix=['local in source']*8
    elif not observed and v in conditional_names and ref in ('analogs-multi.js:148:1','analogs-multi.js:333:1','app.js:2145:1'):
        coverage='local in source'
        target='allocation controls' if t=='analogs' else 'filtered rows'
        matrix=['local in source']*8
    elif not observed and (ref in local_source or tag=='summary' and not ref.startswith(('hybrid.js:180:','hybrid.js:499:','trend.js:511:'))):
        coverage='local in source'
        target=local_source.get(ref,'disclosure')
        matrix=['local in source']*8
    elif not observed and ref=='technicals.js:306:1':
        target='restart comparisons read'
        coverage='same handler sample'
        matrix=[combined(lambda w:'sample '+tab_effect('technicals','open',m,w)) for m in modes]
    elif not observed and ref=='posts.js:87:1':
        coverage='embed fallback in source'
        target='post frame or original link'
        matrix=['15 s frame fallback in code']*2+['not exercised']*5+['15 s frame fallback in code']
    elif not observed and ref in ('gemini-themes.js:158:1','gemini-themes.js:225:1'):
        coverage='target in source'
        target='Watch tab exists'
    elif ref in ('index.html:118:1','index.html:118:2') and observed:
        coverage='no request observed'
        target='search results'
        effect='query submitted'
        repeat='several queries'
    elif direct:=route_for(t,d,x,row):
        tab,step,coverage=direct
        if row.get('retried'):
            def retried(mode,w):
                event=row['retried'].get((w,mode))
                if event is None:
                    return 'parent '+tab_effect(tab,step,mode,w)
                if not event.get('calls'):
                    return 'no call on Retry'
                return 'retry still loading' if event.get('loading') else 'retry returns warning' if event.get('retry') else 'retry issued'
            matrix=[combined(lambda w:retried(m,w)) for m in modes]
            coverage='retry, parent where indicated'
        else:
            matrix=[combined(lambda w:tab_effect(tab,step,m,w)) for m in modes]
        if 'still loading' in matrix[-1]:
            faults_here.add('B4')
        if tab=='trades' and step=='open':
            faults_here.add('B5')
        if tab in raw:
            faults_here.add('B8')
        if coverage in ('tab','group'):
            target=combined(lambda w:'opens '+tab if navigation.get((tab,w),{}).get('active')==tab else 'unverified')
            if not calls:
                calls.update(n for m in modes for w in widths for n in faults.get((tab,step,m,w),{}).get('calls',[]))
            effect=target
        else:
            target=target or tab+' pane'
    elif calls:
        coverage='secondary read, no direct injection'
        target=target or 'request recorded'
    elif attempted and observed:
        coverage='no request observed'
    else:
        coverage='source only' if not observed else 'not activated'
    if not matrix and not observed and ref in {'technicals.js:389:1','technicals.js:506:1',
                                                'technicals.js:671:1','seasonality.js:608:1'}:
        # Same delegated openCard or data-sid click as the observed daily-card / story controls.
        template='technicals.js:395:1' if t=='technicals' else 'seasonality.js:586:1'
        samples={}
        for (source,area,_),r in entries.items():
            if source==template and area==t:
                samples.update(r.get('reads',{}))
        if samples:
            coverage='same handler sample'
            matrix=[combined(lambda w:'sample '+read_effect(e,m) if (e:=samples.get((w,m))) else 'not exercised')
                    for m in modes]
    if not gate and calls and not matrix:
        # Preserve the primary, direct tab injections. Only fill gaps with a marked
        # same-tab sample of the same family. Never generalize from a different tab.
        samples=row.get('reads',{}).copy()
        for w in widths:
            for mode in modes:
                match=wire_samples.get((t,families(calls),w,mode))
                if match:
                    samples.setdefault((w,mode),match)
        if samples:
            coverage='secondary injection'
            if any(e.get('representative') for e in samples.values()):
                by_wire=any(e.get('byWire') and e.get('representative') for e in samples.values())
                coverage='same request family sample' if by_wire else 'same handler sample'
            def response(mode,w):
                event=samples.get((w,mode))
                if not event:
                    origin=faults.get((t,'open',mode,w),{})
                    if calls and calls.issubset(set(origin.get('calls',[]))):
                        return 'parent '+tab_effect(t,'open',mode,w)
                    return 'not exercised'
                return ('sample ' if event.get('representative') else '')+read_effect(event,mode)
            matrix=[combined(lambda w:response(m,w)) for m in modes]
            if any('parent ' in value for value in matrix):
                coverage+=', parent where indicated'
            if 'still loading' in matrix[-1]:
                faults_here.add('B4')
            if t in raw and any(e.get('technical') for e in samples.values()):
                faults_here.add('B8')
    if not matrix and calls:
        by_mode = [set(faults.get((t,'open',mode,w),{}).get('calls',[])) for mode in modes for w in widths]
        if all(calls.issubset(fns) for fns in by_mode):
            coverage='parent sample, same calls'
            matrix=[combined(lambda w:tab_effect(t,'open',m,w)) for m in modes]
    if not matrix:
        local=(tag in ('key','summary') and observed or coverage=='no request observed') and not calls
        matrix=['local' if local and tag!='a' else 'see target' if tag=='a' else 'not exercised']*8
    if tag=='key' and observed:
        repeat='shortcut tested once'
    if not target:
        target='page control' if observed else {
            'app.js:396:1':'edition offered by freshness check', 'app.js:662:1':'reload History module',
            'nextdays.js:275:1':'render newly cached edition','moves-history.js:217:1':'open covered event chart',
            'technicals.js:306:1':'refetch comparison files', 'technicals.js:389:1':'daily card from H4',
            'technicals.js:592:1':'fetch H4 again','seasonality.js:608:1':'load selected deep dive'
        }.get(ref,'asset card via nested button' if ref in mouse_equiv else 'conditional in source')
    hint=('plain' if matrix[0] in ('error + Retry','retry returns warning','select again','unavailable + Refresh','unavailable')
          else 'check wording' if any(term in matrix[0] for term in ('warning + Retry','screen message'))
          else 'misleading cause' if matrix[0] in ('blames allow-list','calls link inactive')
          else 'no warning' if matrix[0] in ('unchanged, no warning','missing without warning','blank stats, retry hidden','desk still visible')
          else 'silent, nonblocking' if matrix[0]=='opens despite log failure'
          else 'technical' if 'technical error' in matrix[0] or matrix[0]=='Failed to fetch'
          else 'n/a' if matrix[0] in ('see target','local','local in source')
          else 'not checked' if matrix[0] in ('not exercised','not run','no sample')
          else 'unclear or missing')
    def proof(w):
        if w not in observed:
            return 'not reached'
        if gate:
            return 'owner list shown' if gate in ('visitors','access-list') else 'gate flow'
        if tag in ('view','key'):
            return 'route exercised' if tag=='view' else 'shortcut tested'
        if tag=='a':
            return 'href read'
        if ref in ('index.html:118:1','index.html:118:2'):
            return 'form submitted'
        if coverage in ('tab','group'):
            return 'opened twice' if any(a.get('again') for a in row['proof'][w]) else 'tab opened'
        evidence=row['proof'][w]
        if not evidence:
            if any((ref,t,v,w,m) in details for m in modes):
                return 'activated'
            return 'visible, disabled' if x.get('disabled') else 'visible only'
        if any(a.get('again') or a.get('repeat')=='enabled' for a in evidence):
            return 'pressed twice'
        if any(a.get('repeat') for a in evidence):
            return 'repeat checked'
        return 'activated'
    def keyboard_action(w):
        if w not in observed:
            return 'not reached'
        if tag in ('view','gate'):
            return 'n/a'
        if tag=='key':
            return 'shortcut exercised'
        if gate and tag=='input':
            return 'field filled, Enter on submit'
        if gate and tag=='button':
            return 'Enter sent request'
        if gate and tag=='form':
            return 'Enter on submit'
        if ref in ('index.html:118:1','index.html:118:2'):
            return 'Enter sent query'
        if tag=='a':
            return 'not followed'
        if ref.startswith('index.html:'):
            for kind in ('tab','group'):
                if d.get(kind):
                    navigation_key=hotkeys.get((kind+'/'+d[kind]+'~Enter',w),{})
                    if navigation_key.get('focused') and navigation_key.get('clicked'):
                        return 'Enter, tab active' if navigation_key.get('active')==d[kind] else 'Enter fired click'
        evidence=[e for e in row['proof'][w] if e.get('keyPressed')]
        if evidence:
            key=evidence[0]['keyPressed']
            if any(e.get('keyTotal') for e in evidence):
                return key+' fired click/change'
            return key+(' changed DOM' if any(e.get('changed') for e in evidence) else ' sent, no event seen')
        selector=('.history-curves tbody tr' if ref=='history-curves.js:400:1' else 'th[data-sort]' if t=='trades' and tag=='th'
                  else '[data-flt]' if t=='trades' and 'flt=' in v else 'th.tl-th' if t=='trend' and tag=='th'
                  else 'b.tl-name' if t=='trend' and tag=='b' else '.cty-row' if t=='countries' and tag=='div'
                  else '.ss-id' if t=='seasonality' and tag=='span' else 'tr.click' if tag=='tr' else '')
        tested=focus_tests.get((t,selector,w))
        if tested:
            if tested['focused'] and tested['clicked']:
                return 'Enter fired click on sample'
            if not tested['focused'] and tested['changed']:
                return 'sample refused focus, click changed DOM'
        return 'not tested'
    absent=set().union(*(e.get('missing',set()) for e in attempted)) & calls
    if absent:
        caveat='fixture 404, also served from cache' if absent<=loaded_files else 'fixture 404, exact file not re-observed'
        edge_case=(edge_case+', ' if edge_case else '')+caveat
    wire=sorted(set('public '+n.split('/')[0] if '-data/' in n else n for n in calls))
    return [t,name,tag,ref,name if tag=='key' else v,*map(proof,widths),effect,target,', '.join(wire),coverage,*matrix,
            hint,repeat,keyboard,combined(keyboard_action),named,edge_case,', '.join(sorted(faults_here))]

header=['area','control','kind','source','choice','at_390','at_1280','activation','destination','observed_requests','failure_scope',
        'offline','timeout','401','403','503','empty_200','bad_json','held_31s','error_message','second_press','keyboard','keyboard_activation','label','other_checks','fault']
writer=csv.writer(sys.stdout,lineterminator='\n')
writer.writerow(header)
tally,scopes=c.Counter(),c.Counter()
partial,unexercised=0,0
for key,row in sorted(entries.items(),key=lambda kv:(kv[0][1],kv[0][0].split(':')[0],int(kv[0][0].split(':')[1].split('~')[0]),kv[0])):
    cells=outcomes(*key,row)
    assert len(cells)==len(header)
    if any(str(v).startswith(('=','@','+','-')) for v in cells):raise ValueError(cells[:5])
    writer.writerow(cells)
    tally[cells[7]]+=1
    scopes[cells[10]]+=1
    if any('not exercised' in v or 'not run' in v or 'no sample' in v for v in cells[11:19]):
        partial+=1
    if all(v in ('not exercised','not run','no sample') for v in cells[11:19]):
        unexercised+=1
observed_sites={k[0] for k,x in entries.items() if x['seen']}
stats={'source_sites':len(defs),'matched_sites':len(observed_sites),'source_only_sites':len(defs)-len(observed_sites),
       'visible_variants':sum(bool(x['seen']) for x in entries.values()),'total_rows':len(entries),'fault_scopes':scopes,'missing_any':partial,'missing_all':unexercised,
       'both_widths':sum(len(x['seen'])==2 for x in entries.values()),'activation':tally}
stats.update(fixture_misses=len(missing_files),also_served=len(missing_files & loaded_files))
stats.update({f'w{w}':sum(w in x['seen'] for x in entries.values()) for w in widths})
(root/'control-stats.json').write_text(json.dumps(stats,indent=2)+'\n')
