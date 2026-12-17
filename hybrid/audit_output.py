"""Verify the contents of the derived-only data branch before publishing to it."""
from __future__ import annotations

import argparse
import base64
import gzip
import io
import itertools
import json
from datetime import date
import math
from pathlib import Path
import re

INDEX_LIMIT = 2_000_000
BRIEF_LIMIT = 40_000  # 30k until 15 Dec 2026; the attention shortlist adds ~2.5 KB
ANCHOR_LIMIT = 400_000
PAIR_LIMIT = 50_000
SYMBOL = re.compile(r'[A-Z][A-Z0-9_]{0,29}\Z')
ANCHOR_COLUMNS = ('ci ti ki hi side move target n a c j n1 a1 c1 j1 nr jr neffJ neffC '
                  'jlo jhi clo chi q25 q50 q75 last side1 move1 target1 cF1 jF1 cR1 jR1').split()
PARTNER = ('anchor anchor_direction rank partner partner_direction n_full hits_full joint_full_pct '
           'independent_full_pct gain_full_pp n_3y hits_3y joint_3y_pct independent_3y_pct gain_3y_pp '
           'anchor_full_pct partner_full_pct anchor_3y_pct partner_3y_pct full_first_end full_last_end '
           'recent_first_end recent_last_end pair_end age_days shared_fx_currency n_eff stale reading')
UNUSUAL = 'a b months end age_days n rarity_pct move_a move_b z_a z_b reading rank'
PATTERN = ('anchor anchor_direction partner partner_state months end n frequency_pct conditional_pct '
           'rarity_pct matches reading stale')
ASSET = ('symbol name asset_class unit provider fixing first_date last_date stale status error aliases '
         'history_sufficient rows bridge_dates bridge_sources bridge_status source fx_history fx_coverage')
ERROR_TEXT = {'timeout','rate limited (HTTP 429)','source returned no observations','source unavailable',
              'invalid provider response','incomplete history','source request failed','missing upstream input',
              'provider refresh failed'}
RAW_KEY = re.compile(rb'"(?:open|high|low|close|price|prices|returns|daily_returns|daily_prices|bars|ohlc|ohlcv|adjclose|timestamps|raw|time_series)"\s*:', re.I)


def public_error(value):
    """Translate provider exceptions into stable public diagnostics without copying their payload."""
    if not value:
        return None
    message = str(value).lower()
    if message in ERROR_TEXT or re.fullmatch(r'http [1-5]\d\d',message):
        return str(value)
    codes = re.search(r'(?:\bhttp(?:error| error)?[\s:\-]*)?\b(403|404|408|410|425|429|5\d\d)\b',message)
    if codes:
        return 'rate limited (HTTP 429)' if codes[1]=='429' else f'HTTP {codes[1]}'
    for prefix, category in ((('timeout','timed out','deadline'),'timeout'),
                            (('incomplete','partial'),'incomplete history'),
                            (('missing leg','upstream','no parents'),'missing upstream input'),
                            (('no valid','no data','empty','no observations'),'source returned no observations'),
                            (('parse','valueerror','decode','invalid','format'),'invalid provider response')):
        if any(word in message for word in prefix):
            return category
    return 'source request failed'


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def bounded_list(value, maximum):
    require(isinstance(value,list) and len(value)<=maximum, 'unexpected array length or type')
    return value


def check_string(value):
    require(len(value)<=800 and not re.search(r'[\r\n\x00]',value), 'unexpected text payload')
    # A prose reading may contain statistics and one observation date, never a dated observation tape.
    require(not re.search(r'\b\d{4}-\d\d-\d\d\s*[,|]\s*[-+]?\d',value), 'dated observation in text')
    require(not re.search(r'(?:[-+]?\d+(?:\.\d+)?\s*[,|]\s*){4}[-+]?\d',value), 'numeric series in text')


def numeric(x):
    return type(x) in (float,int) and math.isfinite(x)


def scalar(x):
    if isinstance(x,str):
        check_string(x)
    else:
        require(x is None or type(x) is bool or numeric(x), 'nested/untyped value in scalar field')


def fields(value, allowed, required=(), nested=()):
    allowed=set(allowed.split()) if isinstance(allowed,str) else set(allowed)
    require(type(value) is dict and not (value.keys()-allowed), 'unknown fields in public schema')
    require(set(required)<=value.keys(), 'missing required public fields')
    for key,v in value.items():
        if key not in nested:
            scalar(v)


def rows(items, keys, limit):
    for row in bounded_list(items,limit):
        fields(row,keys)


def public_bridge_sources(raw):
    """Encode dated non-price provenance once per provisional session."""
    days = set(raw.get('bridge_dates') or ())
    yahoo = set(raw.get('bridge_yahoo_dates') or ())
    require(yahoo <= days, 'Yahoo dates outside provisional observations')
    groups = {source: sorted(dates) for source, dates in (
        ('bridge-dukascopy', days - yahoo), ('bridge-yahoo', yahoo)) if dates}
    return {'bridge_sources': groups} if groups else {}


def validate_bridge_dates(row):
    if 'bridge_status' in row:
        require(row['bridge_status'] in ('not_enabled', 'no_quote', 'source_error'), 'invalid FX bridge status')
    groups = row.get('bridge_sources', {})
    require(type(groups) is dict and not (groups.keys() - {'bridge-dukascopy', 'bridge-yahoo'}),
            'unknown FX bridge source')
    require('bridge_dates' not in row or not groups, 'conflicting FX bridge formats')
    lists = [row['bridge_dates']] if 'bridge_dates' in row else list(groups.values())
    seen = set()
    for dates in lists:
        days = bounded_list(dates, 90)
        for day in days:
            require(isinstance(day, str) and date.fromisoformat(day).isoformat() == day,
                    'invalid FX bridge observation date')
            require(isinstance(row.get('last_date'), str) and day <= row['last_date'],
                    'FX bridge date exceeds latest observation')
        require(days == sorted(set(days)) and seen.isdisjoint(days), 'repeated or unordered FX bridge dates')
        seen.update(days)
    require(len(seen) <= 90, 'too many FX bridge dates')


FX_CLOSE_SOURCES = frozenset(('ny17-dukascopy', 'ny17-yahoo', 'ny17-cross', 'ny17-technicals', 'h10-noon'))


def _iso_day(value):
    require(isinstance(value, str) and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value),
            'invalid FX coverage date')
    return date.fromisoformat(value)


def validate_fx_coverage(row):
    """Dates and aggregate counts only. No market observations may occur in this structure."""
    if 'fx_history' not in row and 'fx_coverage' not in row:
        return
    require(row.get('fx_history') == 'ny17-v1' and row.get('asset_class') == 'fx',
            'unexpected FX history version or asset class')
    require(not {'bridge_dates', 'bridge_sources', 'bridge_status'}.intersection(row),
            'NY close history cannot include legacy noon bridge metadata')
    coverage = row.get('fx_coverage')
    names = 'rows ny17_rows h10_rows ny17_pct source_counts first_date last_date latest_source h10_ranges'
    fields(coverage, names, names.split(), ('source_counts', 'h10_ranges'))
    n, ny, h10 = (coverage[k] for k in ('rows', 'ny17_rows', 'h10_rows'))
    counts = coverage['source_counts']
    require(type(counts) is dict and set(counts) <= FX_CLOSE_SOURCES,
            'unexpected FX close source counts')
    require(all(type(v) is int and 0 <= v <= 100_000 for v in (n, ny, h10, *counts.values())),
            'invalid FX coverage counts')
    require(n == ny + h10 == sum(counts.values()) and h10 == counts.get('h10-noon', 0),
            'inconsistent FX coverage counts')
    require('rows' not in row or (type(row['rows']) is int and row['rows'] == n),
            'inconsistent published observation count')
    pct = coverage['ny17_pct']
    require((numeric(pct) and 0 <= pct <= 100 and abs(pct - 100 * ny / n) < 0.01) if n else pct is None,
            'inconsistent NY close percentage')
    first, last, src = (coverage[k] for k in ('first_date', 'last_date', 'latest_source'))
    require((row.get('first_date'), row.get('last_date'), row.get('source')) == (first, last, src),
            'inconsistent latest FX observation')
    spans = bounded_list(coverage['h10_ranges'], h10)
    if not n:
        require(first is None and last is None and src is None and not spans, 'unexpected empty FX history metadata')
        return
    require(_iso_day(first) <= _iso_day(last) and counts.get(src, 0) > 0, 'invalid FX observation endpoints')
    previous, observed = None, 0
    for span in spans:
        require(type(span) is list and len(span) == 2, 'invalid H.10 fill span')
        start, end = map(_iso_day, span)
        require(start.weekday() < 5 and end.weekday() < 5 and first <= span[0] <= span[1] <= last
                and (previous is None or start > previous), 'unordered or out-of-bounds H.10 fill span')
        weeks, extra = divmod((end - start).days + 1, 7)
        observed += weeks * 5 + sum((start.weekday() + i) % 7 < 5 for i in range(extra))
        previous = end
    require(observed == h10 and (bool(spans) and spans[-1][1] == last) == (src == 'h10-noon'),
            'H.10 fill dates disagree with coverage')


def symbols(arr):
    require(all(isinstance(x,str) and SYMBOL.fullmatch(x) for x in bounded_list(arr,500)), 'invalid asset symbols')
    require(len(set(arr))==len(arr),'repeated asset symbols')


def index_document(doc):
    keys='schema build_id as_of universe monitor_universe today best_partners unusual_now patterns settings'
    nested='universe monitor_universe today best_partners unusual_now patterns settings'.split()
    if doc.get('schema')==2:
        extra=['related','evolving','implied','best_partners_related','unusual_now_related']
        keys+=' '+' '.join(extra);nested+=extra
    fields(doc,keys,keys.split(),nested)
    universe=[]
    for asset in bounded_list(doc['universe'],500):
        fields(asset,ASSET,['symbol'],['aliases','bridge_dates','bridge_sources','fx_coverage'])
        validate_bridge_dates(asset)
        validate_fx_coverage(asset)
        universe.append(asset['symbol'])
        for text in bounded_list(asset.get('aliases',[]),12):
            require(isinstance(text,str),'invalid alias'); check_string(text)
        if asset.get('error'):
            require(public_error(asset['error'])==asset['error'], 'unfiltered provider error')
    symbols(universe)
    symbols(doc['monitor_universe'])
    require(set(doc['monitor_universe'])<=set(universe),'unknown monitor asset')
    fields(doc['today'],'headline reading coverage')
    rows(doc['best_partners'],PARTNER,120)
    rows(doc['unusual_now'],UNUSUAL,30)
    rows(doc['patterns'],PATTERN,8)
    settings=doc['settings']
    fields(settings,'flat_z pattern_months state_order fx_history',nested=['pattern_months','state_order'])
    if 'fx_history' in settings:
        require(settings['fx_history'] == 'ny17-v1', 'unknown Hybrid FX history contract')
        require(all(a.get('fx_history') == settings['fx_history'] for a in doc['universe']
                    if a.get('asset_class') == 'fx' and a.get('symbol') != 'DXY'), 'mixed FX conventions in Hybrid universe')
    require(settings['pattern_months']==[1,3] and settings['state_order']==['down','flat','up'],'invalid pattern grid')
    if doc['schema']==2:
        from . import audit_dependence as dep
        dep.related(doc['related'],set(universe))
        rows(doc['best_partners_related'],PARTNER,120)
        rows(doc['unusual_now_related'],UNUSUAL,30)
        ev=doc['evolving']
        fields(ev,'path coverage defaults strengthening breaking_down',['path','coverage','defaults','strengthening','breaking_down'],['coverage','defaults','strengthening','breaking_down'])
        require(ev['path']=='evolving.json','invalid evolving endpoint')
        dep.aggregate_coverage(ev['coverage']);fields(ev['defaults'],'tenor cohort metric related')
        for k in ('strengthening','breaking_down'):dep.ranks(ev[k],50,set(universe))
        opt=doc['implied'];fields(opt,'path coverage',['path','coverage'],['coverage'])
        require(opt['path']=='implied.json','invalid implied endpoint');dep.aggregate_coverage(opt['coverage'])
    return set(universe),set(doc['monitor_universe'])


def brief_document(doc,idx):
    keys='as_of build_id stale_series anchors unusual_now patterns'
    extra=['strengthening','breaking_down','implied_gaps'] if idx.get('schema')==2 else []
    keys+=' '+' '.join(extra)
    # attention is optional: the Hybrid job publishes without it when the scanner fails (Codex P1, PR #545).
    fields(doc,keys+(' attention' if extra else ''),keys.split(),['anchors','stale_series','unusual_now','patterns','attention',*extra])
    if extra:
        from . import audit_dependence as dep
        assets={a['symbol'] for a in idx['universe']}
        for key in ('strengthening','breaking_down'):dep.ranks(doc[key],10,assets,compact=True)
        dep.implied_items(doc['implied_gaps'],10,assets,compact=True)
        for row in bounded_list(doc.get('attention',[]),10):
            fields(row,'a adir b bdir tenor cohort signal score why end',['a','b','signal','why'])
            require(row['a'] in assets and row['b'] in assets,'unknown attention symbols in brief')
    require(doc['build_id']==idx['build_id'] and doc['as_of']==idx['as_of'], 'brief and index come from different runs')
    for asset in bounded_list(doc['stale_series'],500):
        if type(asset) is str:
            require(SYMBOL.fullmatch(asset),'illegal symbol')
        else:
            fields(asset,'symbol last_date status error')
            if asset.get('error'):
                require(public_error(asset['error'])==asset['error'], 'unfiltered provider error')
    for anchor in bounded_list(doc['anchors'],8):
        fields(anchor,'anchor direction partners',nested=['partners'])
        rows(anchor['partners'],PARTNER,5)
    rows(doc['unusual_now'],UNUSUAL,15)
    rows(doc['patterns'],PATTERN,8)


def pair_document(doc,expected):
    fields(doc,'a b windows status candidates build_id',('a','b','windows'),['windows','candidates'])
    require((doc['a'],doc['b'])==expected,'pair filename differs from content')
    windows=doc['windows']
    require(isinstance(windows,dict) and set(windows)<= {'1','3'}, 'unknown window')
    for w in windows.values():
        fields(w,'start end age_days stale n n_3y counts counts_3y rarity_pct move_a move_b z_a z_b',
               ['counts','counts_3y','n','n_3y'],['counts','counts_3y'])
        for key,n in [('counts','n'),('counts_3y','n_3y')]:
            counts=bounded_list(w[key],9)
            require(len(counts)==9 and all(type(k) is int and k>=0 for k in counts) and sum(counts)==w[n], 'invalid state-count table')
    rows(doc.get('candidates',[]),PARTNER,4)


def anchor_document(doc,expected,assets):
    keys=('v build_id as_of anchor direction history_start lookback_years unit tenors thresholds targets candidates '
          'columns regime_date observation_date anchor_status candidate_status bootstrap_draws codec data')
    fields(doc,keys,['anchor','direction','data','columns','codec'],
           'data columns candidates tenors thresholds targets anchor_status candidate_status'.split())
    require((doc['anchor'],doc['direction'])==expected and doc['columns']==ANCHOR_COLUMNS and doc['codec']=='gzip+base64+json', 'invalid scanner schema')
    require(doc['tenors']==[21,42,63,126,252] and doc['targets']==['match',0.25] and doc['thresholds'] in ([2,5],[25,50]),'unknown scanner grid')
    candidates=doc['candidates']; symbols(candidates)
    require(set(candidates)<=assets and expected[0] not in candidates,'unknown/self candidate')
    fields(doc['anchor_status'],'status last_date stale error')
    error=doc['anchor_status'].get('error')
    require(not error or public_error(error)==error,'unfiltered anchor error')
    statuses=bounded_list(doc['candidate_status'],len(candidates))
    require(len(statuses)==len(candidates),'invalid status count')
    for state in statuses:
        fields(state,'status statistics_as_of last_expiry regime_date stale reason')
        reason=state.get('reason')
        require(not reason or reason=='insufficient common observations' or public_error(reason)==reason,'unfiltered candidate reason')
    data=base64.b64decode(doc['data'],validate=True)
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as gz:
        raw=gz.read(8_000_001)
    require(len(raw)<=8_000_000 and not RAW_KEY.search(raw),'invalid decoded scanner payload')
    decoded=json.loads(raw)
    grid=(len(candidates),len(doc['tenors']),len(doc['thresholds']),len(doc['targets']))
    observed=set()
    for row in bounded_list(decoded,math.prod(grid)):
        require(type(row) is list and len(row)==len(ANCHOR_COLUMNS),'scanner record width differs')
        require(all(x is None or numeric(x) for x in row), 'non-numeric scanner records')
        head=tuple(row[:4]); require(all(type(v) is int and 0<=v<n for v,n in zip(head,grid)),'invalid scanner coordinates')
        require(head not in observed,'duplicate scanner coordinates'); observed.add(head)
    return len(decoded)


def read_json(path,limit):
    require(path.stat().st_size < limit,'file exceeds its publication budget')
    raw=path.read_bytes()
    require(not RAW_KEY.search(raw),'raw-series key found')
    def unique(pairs):
        mapping=dict(pairs); require(len(mapping)==len(pairs),'duplicate JSON key'); return mapping
    return json.loads(raw,object_pairs_hook=unique)


def audit_output(path,sample=False):
    path=Path(path)
    require(path.is_dir() and not path.is_symlink(),'expected ordinary publication directory')
    by_name={}
    for item in path.rglob('*'):
        rel=item.relative_to(path).as_posix()
        require(not item.is_symlink(),'symlink in branch output')
        if item.is_dir():
            require(rel in ('anchors','pairs','site','evolving','evolving/charts','evolving/ranks','evolving/attention','implied'),'unknown publication directory'); continue
        require(item.is_file() and (item.stat().st_mode & 0o111)==0,'unexpected non-data file')
        by_name[rel]=item
    require({'hybrid.json','brief.json'}<=by_name.keys(),'missing dashboard index/brief')
    idx=read_json(by_name['hybrid.json'],INDEX_LIMIT); assets,monitor=index_document(idx)
    brief_document(read_json(by_name['brief.json'],BRIEF_LIMIT),idx)
    from . import audit_dependence as dep
    seen_a=set(); seen_p=set(); rr=0; largest=0
    new=set();evolution_cells=0;rolling_months=0;largest_lazy=0
    generation=idx.get('schema')==2
    for rel,item in by_name.items():
        if rel in ('hybrid.json','brief.json'): continue
        if rel=='freshness.json':
            from scripts.freshness import validate_report
            validate_report(read_json(item, INDEX_LIMIT), 'hybrid')
            continue
        if rel=='site/vercel.json':
            require(read_json(item,1000)=={'git':{'deploymentEnabled':False}},'invalid Vercel branch configuration'); continue
        stem=item.stem
        if generation and (rel in ('evolving.json','implied.json') or rel.startswith(('evolving/','implied/'))):
            # The 1Y shortlist can embed three horizons for each leg and the joint outcome.
            record=read_json(item,INDEX_LIMIT if rel=='evolving/attention/1Y.json' else ANCHOR_LIMIT)
            require(item.suffix=='.json' and record.get('as_of')==idx['as_of'] and record.get('build_id')==idx['build_id'],'mismatched dependence generation')
            if rel=='evolving.json':dep.ev_index(record,assets)
            elif rel=='implied.json':dep.implied_index(record,assets)
            elif rel.startswith('evolving/charts/'):rolling_months+=dep.chart_doc(record,stem,assets)
            elif rel.startswith('evolving/ranks/'):dep.rank_doc(record,stem,assets)
            elif rel=='evolving/corr_shift.json':dep.corr_shift_doc(record,assets)
            elif rel.startswith('evolving/attention/'):dep.attention_doc(record,stem,assets)
            elif re.fullmatch(r'implied/rank_[1-9][0-9]*\.json',rel):
                fields(record,'v as_of build_id rows',['rows'],['rows']);dep.implied_items(record['rows'],100,assets)
            elif rel.startswith('implied/'):dep.implied_shard(record,stem,assets)
            else:evolution_cells+=dep.cell_doc(record,stem,assets)
            new.add(rel);largest_lazy=max(largest_lazy,item.stat().st_size)
            continue
        parent=item.parent.name;
        require(item.suffix=='.json' and parent in ('anchors','pairs'),'unknown data-branch file')
        if parent=='anchors':
            a,d=stem.rsplit('_',1); require(a in assets and d in ('up','down'),'unknown anchor path')
            record=read_json(item,ANCHOR_LIMIT)
            rr+=anchor_document(record,(a,d),assets)
            seen_a.add((a,d))
            largest=max(largest,item.stat().st_size)
        else:
            a,b=stem.split('__'); require(a in monitor and b in monitor and a<b,'unknown pair path')
            record=read_json(item,PAIR_LIMIT)
            pair_document(record,(a,b))
            seen_p.add((a,b))
        if not sample or 'build_id' in record:
            require(record.get('build_id')==idx['build_id'], 'shard comes from a different build')
    if not sample:
        require('site/vercel.json' in by_name,'missing data-branch Vercel control')
        require(seen_a==set(itertools.product(assets,('up','down'))),'incomplete anchor set')
        require(seen_p==set(itertools.combinations(sorted(monitor),2)),'incomplete pair set')
        if generation:
            all_new={'evolving.json','implied.json'}
            for a,d in seen_a:all_new.add(f'evolving/{a}_{d}.json')
            for a,b in seen_p:all_new.add(f'evolving/charts/{a}__{b}.json')
            for t in dep.TENORS:
                for cohort in (dep.COHORTS[1:] if t==21 else dep.COHORTS[1:3]):
                    for metric in dep.METRICS:all_new.add(f'evolving/ranks/{t}_{cohort}_{metric}.json')
            all_new.add('evolving/corr_shift.json')
            # The attention scanner is optional: a failed build publishes without it, never a partial set.
            attention={f'evolving/attention/{c}.json' for c in dep.COHORTS[1:]}
            require(not (new&attention) or attention<=new,'partial attention publication')
            all_new|=new&attention
            options=read_json(by_name['implied.json'],ANCHOR_LIMIT)
            all_new.update(options.get('eligible_pages',[]));usd=options['usd_symbols']
            for a in usd:
                for d in ('up','down'):all_new.add(f'implied/{a}_{d}.json')
            require(all_new==new,'incomplete or extra A44 publication paths')
    return {'evolving_cells':evolution_cells,'rolling_month_rows':rolling_months,
            'largest_lazy_bytes':max(largest,largest_lazy),'files':len(by_name),'anchor_files':len(seen_a),'pair_files':len(seen_p),'decoded_rows':rr,
            'index_bytes':by_name['hybrid.json'].stat().st_size,'largest_anchor_bytes':largest,'brief_bytes':by_name['brief.json'].stat().st_size}


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__); cli.add_argument('path',type=Path)
    cli.add_argument('--sample',action='store_true',help='Accept an intentionally partial fixture tree')
    args=cli.parse_args(); print(json.dumps(audit_output(args.path,args.sample),sort_keys=True))
