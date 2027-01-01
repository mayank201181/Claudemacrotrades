"""Reject unknown fields, time series and unbounded arrays before publishing derived Vol JSON."""
from __future__ import annotations

import base64
from collections import Counter
from datetime import date, datetime, timedelta
import gzip
import io
import json
from pathlib import Path
import re

from hybrid.audit_output import (ANCHOR_LIMIT, BRIEF_LIMIT, INDEX_LIMIT, RAW_KEY, SYMBOL, bounded_list,
                                 check_string, fields, numeric, read_json, require, validate_bridge_dates, validate_fx_coverage)
from . import views
from .cboe import HISTORY, INDICES
from .engine import CHART_COLS, E_METRICS, HITS, PERCENT_FIELDS, TENORS
from .publish import META, TRAVEL
from .dtcc import BUCKETS
from .print_mix import coverage_counts

DAY=re.compile(r"\d{4}-\d{2}-\d{2}\Z")
HEADER="v as_of build_id"
DATES={'date','first','last','start','end','first_entry','last_entry','last_expiry','iv_first','iv_last',
       'first_date','last_date','iv_date','entry_iv_date','history_start','history_end','available_date'}
BOOLS={'stale','significant','sig','provisional','provisional_available'}
NONNEG={'n','hits','neff','positive_hits','positive_neff','history_n','rows','hl_rows','range_rows','iv_n','fixed',
        'iv','rv','range','parkinson','classic_rv','iv_rv','ratio','ratio_now','entry_iv','entry_iv_rv','terminal_abs',
        'sigma_move','breakeven','last_iv','age_days','n_forward','n_ndo','pool_sessions'}
INTS={'n','hits','positive_hits','history_n','rows','hl_rows','range_rows','iv_n','n_forward','n_ndo','pool_sessions'}
PERCENT={'p','last_percentile'}
SCURRENT=("start end terminal_abs range rv classic_rv parkinson iv iv_date iv_n iv_source fixed entry_iv entry_iv_date "
          "ratio ratio_now iv_rv entry_iv_rv provisional_available pct provisional observed_at source")
SWAPS="n mean_variance_pnl positive_rate positive_hits positive_neff first_entry last_entry last_expiry iv_first iv_last"
IVINFO="date n history_start history_end history_n provider available_date status n_forward n_ndo pool_sessions"
COVER="universe series_tenors with_outcome with_range with_iv with_both with_neither provisional provisional_ranges entry_priced_ranges variance_pnl first_date last_date"
CBOE="index symbol name calendar_days session_tenor first_date last_date last_iv n status age_days refresh_status last_percentile percentiles source methodology"
BRIEFS="iv_high iv_low iv_rv_high iv_rv_low travelling_more travelling_less".split()
DTCC='rows source_days expected_days first_report last_report remaining_backfill complete quote_pairs pooled_rows first_iv_date last_iv_date long_forward_prints long_prints empty_reports errors'
VIEW_PATHS={'snap':'snap/{tenor}.json','term':'term/{group}.json','swap':'swap/{tenor}.json','evolving':'ranks/{tenor}_{cohort}.json','asset':'assets/{symbol}.json'}


def valid_date(value):
    if value is None:return
    require(type(value) is str and DAY.fullmatch(value),"invalid observation date")
    date.fromisoformat(value)


def number(value, low=None, high=None, integer=False):
    if value is None:return
    require((type(value) is int if integer else numeric(value)) and
            (low is None or value>=low) and (high is None or value<=high),"unbounded or invalid numeric statistic")


def record(obj, allowed, need=(), nested=()):
    fields(obj,allowed,need,nested)
    for key,val in obj.items():
        if key in nested or val is None:continue
        if key in DATES or key.endswith('_date'):valid_date(val)
        elif key in BOOLS:require(type(val) is bool,"invalid boolean")
        elif key in PERCENT:number(val,0,100)
        elif key=='positive_rate':number(val,0,1)
        elif key in NONNEG:number(val,0,integer=key in INTS)


def exact_keys(mapping, keys):
    require(isinstance(mapping,dict) and set(mapping)==set(keys),"invalid set of aggregate labels")


def vector(obj, n, check):
    require(type(obj) is list and len(obj)==n,"invalid aggregate vector width")
    for v in obj:check(v)


def ranks(obj):
    exact_keys(obj,views.HIST)
    for row in obj.values():
        record(row,"p n first last",("p","n","first","last"))


def percentile_fields(obj):
    require(isinstance(obj,dict) and set(obj) in (set(PERCENT_FIELDS),set(PERCENT_FIELDS)-{'ratio_now'}),
            'invalid percentile statistic labels')


def percentile_map(obj):
    percentile_fields(obj)
    for v in obj.values():ranks(v)


def decode(doc, columns, limit):
    require(doc.get('columns')==list(columns) and doc.get('codec')=='gzip+base64+json',"unexpected compressed table schema")
    require(isinstance(doc.get('data'),str),"invalid encoded data")
    try:
        compressed=base64.b64decode(doc['data'],validate=True)
        with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as file:
            raw=file.read(5_000_001)
        require(len(raw)<=5_000_000 and not RAW_KEY.search(raw),"decoded tape or oversized data")
        items=json.loads(raw,parse_constant=lambda unused: (_ for _ in ()).throw(ValueError("unbounded number")))
    except (OSError,EOFError,UnicodeError) as error:
        raise ValueError("invalid compressed table") from error
    items=bounded_list(items,limit)
    for row in items:require(type(row) is list and len(row)==len(columns),"row width mismatch")
    return items


def monthly(chart,as_of):
    record(chart,"columns codec data",nested=("columns","data"))
    rows=decode(chart,CHART_COLS,7*12*150)
    latest=int(as_of[:7].replace('-','')); last={}
    for t,month,nt,terminal,nr,range_,iv,quoteday in rows:
        require(type(t) is int and t in TENORS and type(month) is int,"invalid chart key")
        require(190001<=month<=latest and 1<=month%100<=12 and month>last.get(t,0),"chart must be strictly monthly per tenor")
        last[t]=month
        for n,x in ((nt,terminal),(nr,range_)):
            number(n,0,370,True);number(x,0)
            require((x is None)==(n==0),"monthly support inconsistent with estimate")
        number(iv,0)
        require((iv is None)==(quoteday is None),"missing IV provenance")
        if quoteday is not None:
            number(quoteday,-25567,100000,True)
            d=date(1970,1,1)+timedelta(days=quoteday)
            require(d.year*100+d.month<=month,"IV date after chart month")
    return len(rows)


def asset(doc):
    record(doc,HEADER+" statistics_as_of symbol name unit date stale status source fixing tenors slopes chart",
           ('tenors','slopes','chart','symbol'),('tenors','slopes','chart'))
    exact_keys(doc['tenors'],map(str,TENORS))
    for ts,d in doc['tenors'].items():
        t=int(ts)
        nested=('current','provisional','percentiles','provisional_percentiles','iv_info','hits','evolving','swap')
        record(d,['tenor','fixed',*nested],nested,nested);require(d['tenor']==t,"asset tenor mismatch")
        for k in ('current','provisional'):
            obj=d[k]
            if obj is None and k=='provisional':continue
            record(obj,SCURRENT,('pct','start','end'),('pct',))
            percentile_fields(obj['pct'])
            for p in obj['pct'].values():number(p,0,100)
        percentile_map(d['percentiles'])
        if d['provisional_percentiles'] is not None:percentile_map(d['provisional_percentiles'])
        record(d['iv_info'],IVINFO)
        hit=d['hits'];record(hit,'basis iv_date breakeven sigma_move cohorts',('cohorts',),('cohorts',))
        require(hit['basis'] in ('FIXED','IV'),"invalid hit basis")
        exact_keys(hit['cohorts'],('full','2Y','1Y'))
        for cohort in hit['cohorts'].values():
            exact_keys(cohort,HITS)
            for one in cohort.values():
                record(one,'p hits n neff',('p','hits','n','neff'));number(one['p'],0,1)
                require(one['hits']<=one['n'],"more hits than windows")
                if one['neff'] is not None:number(one['neff'],0,one['n']+1e-5)
        exact_keys(d['evolving'],('full','2Y','1Y','6M','3M') if t<=21 else ('full','2Y','1Y'))
        for cohort in d['evolving'].values():
            exact_keys(cohort,E_METRICS)
            for metric,x in cohort.items():
                record(x,'value n neff delta lo hi significant end')
                if 'end' in x:
                    require(bool(x['end'])==bool(x['n']) and
                            (not x['end'] or bool(doc.get('date')) and x['end']<=doc['date']),
                            'invalid last usable expiry')
                number(x.get('value'),0,1 if metric not in ('range','terminal_abs') else None)
                for k in ('delta','lo','hi'):number(x.get(k))
        record(d['swap'],SWAPS)
    slopes=bounded_list(doc['slopes'],20); seen=set()
    for s in slopes:
        record(s,'group short long metric date value pct',('pct',),('pct',));ranks(s['pct']);number(s.get('value'))
        key=(s['group'],s['short'],s['long'],s['metric'])
        require(s['short'] in views.GROUPS[s['group']] and s['long'] in views.GROUPS[s['group']] and
                s['short']<s['long'] and s['metric'] in ('iv','rv') and key not in seen,"invalid slope coordinate")
        seen.add(key)
    # An exchange that closed before the New York cut can be one day ahead of the page (India on 1 January 2027),
    # so its last chart month follows its own date, never more than that one day.
    local=doc.get('statistics_as_of') or doc['as_of'];valid_date(local)
    require(date.fromisoformat(local)<=date.fromisoformat(doc['as_of'])+timedelta(days=1),"statistics date after the next day")
    return monthly(doc['chart'],max(local,doc['as_of']))


def check_mix(mix, tenor, stamp):
    exact_keys(mix, 'date n dte expiry_min expiry_max dates forward_share mad'.split())
    require(mix['date'] == stamp and stamp, 'wrong mark date')
    lo, hi = BUCKETS[tenor]
    dates = bounded_list(mix['dates'], 5)
    for d in dates:
        valid_date(d)
        require(d and date.fromisoformat(d).weekday() < 5, 'invalid report day')
    require(dates and dates == sorted(set(dates)) and dates[-1] == stamp and
            (date.fromisoformat(stamp)-date.fromisoformat(dates[0])).days <= 6, 'invalid DTCC pool')
    require(type(mix['n']) is int and mix['n'] >= max(3, len(dates)), 'short DTCC pool')
    for k, low, high in [('dte', lo, hi), ('forward_share', 0, 1), ('mad', 0, 150)]:
        require(numeric(mix[k]) and low <= mix[k] <= high, 'invalid DTCC sample statistic')
    for k in ('expiry_min','expiry_max'): valid_date(mix[k])
    first, last = date.fromisoformat(mix['expiry_min']), date.fromisoformat(mix['expiry_max'])
    require(date.fromisoformat(dates[0])+timedelta(days=lo) <= first <= last <=
            date.fromisoformat(stamp)+timedelta(days=hi), 'invalid expiry span')


def check_samples(row, compare):
    require(row.get('asset_class') == 'fx' and compare, 'missing DTCC report context')
    exact_keys(row['dtcc_samples'], map(str, TENORS))
    for tenor, x in row['dtcc_samples'].items():
        stamp = row.get('dtcc_last_print', {}).get(tenor)
        if x.get('state') == 'unsupported':
            exact_keys(x, ['state'])
            require(not stamp, 'unsupported mark')
            continue
        exact_keys(x, 'state stale n prior_n sample reference matched move'.split())
        require(x['state'] in ('unverified','none','thin','pooled','observed') and
                type(x['stale']) is bool, 'invalid print state')
        for k in ('n','prior_n','matched'): number(x[k], 0, integer=True)
        number(x['move'], -150, 150)
        if x['state'] != 'unverified':
            require(compare.get('report_date') and x['n'] is not None, 'missing checked report')
            n = x['n']
            require((n == 0 and x['state'] == 'none') or
                    (0 < n < 3 and x['state'] in ('thin','pooled')) or
                    (n >= 3 and x['state'] == 'observed'), 'incorrect activity')
            if x['state'] in ('observed','pooled'):
                require(x['sample'] and stamp == compare['report_date'], 'missing current mark')
        if x['sample'] is not None:
            check_mix(x['sample'], int(tenor), stamp)
        if x['reference'] is not None:
            require(x['sample'], 'orphan reference mark')
            check_mix(x['reference'], int(tenor), (date.fromisoformat(stamp)-timedelta(days=7)).isoformat())
        require((x['move'] is not None) == ((x['matched'] or 0) >= 3), 'bad comparable support')
        if x['matched'] is not None:
            require(not row['stale'] and not x['stale'] and x['state']=='observed' and x['sample'] and x['reference'] and
                    stamp == compare['report_date'] and x['sample']['dates'] == [stamp] and
                    x['reference']['dates'] == [compare['prior_date']] and
                    x['n'] == x['sample']['n'] and x['prior_n'] == x['reference']['n'] and
                    x['matched'] <= min(x['n'], x['prior_n']), 'invalid weekly match')


def options(doc, compare, symbols, *, compact=False):
    """Allow only current derived cells with internally consistent support."""
    from .fx_options import CURRENCY, MIN_HISTORY, MIN_N, schedule, weekdays_back
    keys = 'due_date report_date history_days week_days calendar events smile moves'.split()
    exact_keys(doc, keys)
    for k in ('report_date', 'due_date'):
        require(compare and doc[k] == compare.get(k), 'mismatched option report')
    stamp = doc['report_date']
    end = date.fromisoformat(stamp) if stamp else None
    number(doc['history_days'], 0, 524, True)
    number(doc['week_days'], 0, 5, True)
    require(doc['history_days'] is not None and doc['week_days'] is not None and
            doc['week_days'] <= doc['history_days'] and (end or not doc['history_days']), 'invalid option history')
    state, events, tail = schedule(end) if end else ('unverified', [], [])
    require(doc['calendar'] == state and doc['events'] == events, 'wrong event calendar')
    common = 'symbol date ndo basis value p prior_n change state'.split()
    smile = 'metric tenor start n n_call n_put n_atm'.split()
    moves = 'events week_n week_min week_max month_n month_min month_max'.split()
    seen = set()
    for key in ('smile', 'moves'):
        move = key == 'moves'
        limit = 3 if compact else len(symbols)*(4 if move else len(TENORS)*8)
        for r in bounded_list(doc[key], limit):
            exact_keys(r, common + (moves if move else smile))
            sym = r['symbol']
            require(end and stamp == doc['due_date'] and doc['week_days'] and sym in symbols and re.fullmatch('[A-Z]{6}', sym)
                    and r['date'] == stamp and type(r['ndo']) is bool and r['basis'] in ('spot', 'forward'),
                    'invalid option sample')
            ident = (sym, r['ndo'], r['basis'], r.get('tenor'), r.get('metric'))
            require(ident not in seen, 'duplicate option sample')
            seen.add(ident)
            for k in (('week_n', 'month_n') if move else ('n', 'n_call', 'n_put')):
                number(r[k], 0 if move else 1, 1_000_000, True)
                require(r[k] is not None, 'missing option count')
            if move:
                targets = [e for e in events if CURRENCY[e['name']] in (sym[:3], sym[3:])]
                require(targets and r['events'] == [e['name'] for e in targets], 'incorrect event set')
                after = max((date.fromisoformat(e['date'])-end).days for e in targets)
                before = min(((date.fromisoformat(e['date'])-end).days for e in tail
                              if CURRENCY[e['name']] in (sym[:3], sym[3:])), default=11)
                for name, tenor in (('week', 5), ('month', 21)):
                    low, high = r[name+'_min'], r[name+'_max']
                    if not r[name+'_n']:
                        require(low is None and high is None, 'unsupported expiry')
                    else:
                        require(type(low) is int and type(high) is int and
                                BUCKETS[tenor][0] <= low <= high <= BUCKETS[tenor][1] and
                                (tenor != 5 or after < low <= high < before), 'wrong event exposure')
                support = min(r['week_n'], r['month_n'])
                require(max(r['week_n'], r['month_n']) > 0, 'no expiry evidence')
            else:
                require(r['metric'] in ('rr', 'bf') and type(r['tenor']) is int and r['tenor'] in TENORS
                        and r['start'] in weekdays_back(end, 5), 'invalid smile label')
                support = r['n']
                require(support <= min(r['n_call'], r['n_put']), 'unmatched wings')
                if r['metric'] == 'bf':
                    number(r['n_atm'], support, 1_000_000, True)
                    require(r['n_atm'] is not None, 'butterfly lacks centre')
                else:
                    require(r['n_atm'] is None, 'unexpected RR centre')
            n = r['prior_n']
            number(n, 0, min(doc['history_days'] - 1, 523 if move else 104), True)
            require(n is not None, 'missing comparison count')
            if r['state'] == 'ok':
                number(r['value'], 0 if move else -150, 150)
                number(r['p'], 0, 100)
                number(r['change'], -300, 300)
                require(support >= MIN_N and r['value'] is not None and (r['p'] is not None) == (n >= MIN_HISTORY)
                        and (r['p'] is not None or r['change'] is not None and n > 0), 'unsupported option statistic')
            else:
                require(not compact and all(r[k] is None for k in ('value','p','change')) and
                        (r['state'] == 'thin' and support < MIN_N or
                         r['state'] == 'history' and support >= MIN_N and n < MIN_HISTORY or
                         move and (r['state'] == 'elapsed' or
                                   r['state'] in ('inverted','negative') and support >= MIN_N)),
                        'inconsistent missing option estimate')


def brief(doc,universe,stamped):
    record(doc,'as_of build_id dtcc_compare fx_options '+' '.join(BRIEFS),BRIEFS,[*BRIEFS,'dtcc_compare','fx_options'])
    if 'fx_options' in doc:
        options(doc['fx_options'], doc.get('dtcc_compare'), universe, compact=True)
    if 'dtcc_compare' in doc:
        c = doc['dtcc_compare']
        counts = 'pairs unsupported checked prior_checked observed prior_observed matched unverified'.split()
        exact_keys(c, ['due_date','report_date','prior_date',*counts])
        for k in counts:
            require(type(c[k]) is int and 0 <= c[k] <= len(universe)*len(TENORS), 'invalid DTCC count')
        require(c['matched'] <= min(c['observed'], c['prior_observed']) and
                c['observed'] <= c['checked'] and c['prior_observed'] <= c['prior_checked'] and
                c['unsupported'] <= c['pairs'] <= len(universe), 'invalid coverage comparison')
        valid_date(c['due_date'])
        require(c['due_date'] <= doc['as_of'], 'future DTCC cutoff')
        if c['report_date']:
            valid_date(c['report_date'])
            require(c['report_date'] <= c['due_date'] and c['prior_date'] ==
                    (date.fromisoformat(c['report_date'])-timedelta(days=7)).isoformat(), 'invalid DTCC week')
        else:
            require(c['prior_date'] is None and not c['checked'] and not c['prior_checked'], 'missing report')
    if stamped:require('build_id' in doc,'unstamped brief')
    for key in BRIEFS:
        for row in bounded_list(doc[key],10):
            if key.startswith('travelling'):
                record(row,TRAVEL,('symbol','tenor','delta','reading'))
                for metric in ('full','recent','delta','change_pct','lo','hi'):number(row[metric])
                require(row['cohort'] in views.EPOCHS and row['unit'] in ('%','bp'),'invalid brief units or horizon')
            else:
                record(row,'symbol tenor metric value p n date iv_date reading',('symbol','tenor','metric','value','p','n'))
                require(row['metric'] in ('iv','iv_rv'),"invalid extreme metric");number(row['value'],0)
            require(row['symbol'] in universe and row['tenor'] in TENORS,"brief references unknown asset or tenor")


def catalog(index):
    nested=('universe','coverage','cboe','dtcc','brief','views')
    record(index,['schema','as_of','build_id','fx_history','fx_options',*nested],nested,(*nested,'fx_options'))
    require(index.get('fx_history') in (None, 'ny17-v1'), 'unknown FX history convention')
    require(index['schema']==1,'unknown index version')
    symbols=set()
    for row in bounded_list(index['universe'],2000):
        record(row,[*META,'dtcc_last_print','dtcc_samples'],('symbol','unit','stale','status'),('aliases','chips','groups','bridge_dates','bridge_sources','fx_coverage','dtcc_last_print','dtcc_samples'))
        if 'dtcc_samples' in row: check_samples(row, index['brief'].get('dtcc_compare'))
        if 'dtcc_last_print' in row:
            marks = row['dtcc_last_print']
            require(row.get('asset_class') == 'fx' and isinstance(marks, dict)
                    and set(marks) <= {str(t) for t in TENORS}, 'invalid DTCC tenor metadata')
            for stamp in marks.values():
                valid_date(stamp)
                require(stamp is not None and stamp <= index['as_of'], 'invalid DTCC print date')
        validate_bridge_dates(row)
        if row.get('asset_class') == 'fx':
            require(row.get('fx_history') == index.get('fx_history'), 'mixed FX history conventions')
        validate_fx_coverage(row)
        sym=row['symbol'];require(isinstance(sym,str) and SYMBOL.fullmatch(sym) and sym not in symbols,"duplicate or invalid symbol")
        symbols.add(sym)
        for k in ('chips','aliases','groups'):
            if k in row:
                for value in bounded_list(row[k],32):
                    require(isinstance(value,str) and len(value)<=80 and re.search('[a-zA-Z]',value),'invalid catalog label')
                    check_string(value)
    cov=index['coverage'];fields(cov,COVER,('universe','series_tenors'))
    for k,v in cov.items():
        if k not in DATES:number(v,0,integer=True)
        else:valid_date(v)
    require(cov['universe']==len(symbols) and cov['series_tenors']==len(symbols)*len(TENORS),"incomplete coverage inventory")
    seen=set(); cboe_refs={s.ticker:s for s in INDICES}
    for c in bounded_list(index['cboe'],len(INDICES)):
        record(c,CBOE,('index','symbol','calendar_days','session_tenor','percentiles'),('percentiles',))
        spec=cboe_refs.get(c['index'])
        require(spec and spec.ticker not in seen and spec.symbol==c['symbol'] and spec.days==c['calendar_days'] and
                spec.sessions==c['session_tenor'],"invalid Cboe underlier or native maturity")
        require(c.get('source')==HISTORY.format(spec.ticker),'unexpected Cboe source reference')
        require(c['status'] in ('missing','stale','current') and c['refresh_status'] in
                ('empty','cache','fetched','refresh_failed'),'invalid Cboe status')
        seen.add(spec.ticker)
        exact_keys(c['percentiles'],views.HIST)
        for x in c['percentiles'].values():number(x,0,100)
    require(seen == set(cboe_refs), "incomplete Cboe inventory")
    dtcc=index['dtcc']
    record(dtcc,DTCC)
    for name,v in dtcc.items():
        if name in ('first_report','last_report','first_iv_date','last_iv_date'):valid_date(v)
        elif name=='complete':require(type(v) is bool,'invalid DTCC completion status')
        else:number(v,0,integer=True)
    brief(index['brief'],symbols,False)
    if 'fx_options' in index or 'fx_options' in index['brief']:
        from .fx_options import digest
        fx = {a['symbol'] for a in index['universe'] if a.get('asset_class') == 'fx' and not a['stale']}
        options(index.get('fx_options'), index['brief'].get('dtcc_compare'), fx)
        require(index['brief'].get('fx_options') == digest(index['fx_options']), 'inconsistent option brief')
    if 'dtcc_compare' in index['brief']:
        actual = coverage_counts(index['universe'])
        require(all(index['brief']['dtcc_compare'][k] == v for k,v in actual.items()), 'wrong DTCC coverage')
    v=index['views'];exact_keys(v,('tenors','histories','snapshot_fields','evolving_metrics','paths'))
    for k,ref in [('tenors',TENORS),('histories',views.HIST),('snapshot_fields',views.FIELDS),('evolving_metrics',views.METRICS)]:
        require(v[k]==list(ref),'inconsistent public view metadata')
    require(v['paths']==VIEW_PATHS,'unrecognized shard path templates')
    return symbols


def view(doc,kind,stem,symbols):
    extra={'snap':'tenor histories fields','swap':'tenor','term':'group tenors histories rv_basis','ranks':'tenor cohort'}[kind]
    record(doc,HEADER+' columns codec data '+extra,('columns','codec','data'),('columns','data','histories','fields','tenors'))
    columns={'snap':views.SNAP_COLS,'swap':views.SWAP_COLS,'term':views.TERM_COLS,'ranks':views.RANK_COLS}[kind]
    if kind=='term':
        # Legacy shards lack the marker and remain readable during rollout.
        if 'rv_basis' in doc:require(doc['rv_basis']=='classic_rv','invalid term RV basis')
        require(doc.get('group')==stem and doc.get('tenors')==list(views.GROUPS[stem]),'invalid term bucket')
    else:
        require(doc.get('tenor')==int(stem.split('_')[0]) and doc['tenor'] in TENORS,'tenor mismatch')
    if kind in ('term','snap'):require(doc.get('histories')==list(views.HIST),'lookback mismatch')
    if kind=='snap':require(doc.get('fields')==list(views.FIELDS),'snapshot field mismatch')
    if kind=='ranks':require(stem.split('_')[1]==doc.get('cohort'),'rank cohort mismatch')
    rows=decode(doc,columns,60*len(views.METRICS) if kind=='ranks' else len(symbols)*(2 if kind=='snap' else 1))
    coords=set(); groups=Counter(); complete=set()
    for vals in rows:
        r=dict(zip(columns,vals,strict=True));s=r['symbol'];require(s in symbols,'unknown symbol in view')
        key=(s,)
        if kind=='snap':
            mark=r['mark'];require(mark in ('completed','provisional'),'invalid mark')
            key=(s,mark)
            if mark=='completed':complete.add(s)
            for name in ('start','end','iv_date','entry_iv_date','iv_first'):valid_date(r[name])
            if r['observed_at'] is not None:
                require(isinstance(r['observed_at'],str),'invalid provisional timestamp');check_string(r['observed_at'])
            if r['iv_status'] is not None:
                require(r['iv_status'] in ('current','stale','carried','missing'),'invalid IV status')
            for name in ('iv_n','iv_hist_n'):number(r[name],0,integer=True)
            number(r['ratio_now'],0)
            vector(r['values'],len(views.FIELDS),lambda v:number(v,0))
            for name,func in [('ranks',lambda x:number(x,0,100)),('counts',lambda x:number(x,0,integer=True)),('firsts',valid_date)]:
                vector(r[name],len(views.HIST),lambda a:vector(a,len(views.FIELDS),func))
        elif kind=='swap':
            record(r,['symbol',*SWAPS.split()])
            number(r['mean_variance_pnl']);complete.add(s)
        elif kind=='term':
            def level(seq):
                require(isinstance(seq,list) and len(seq)==6,'invalid term levels')
                for x in seq[:3]:number(x,0)
                for x in seq[3:5]:valid_date(x)
                vector(seq[5],len(views.HIST),lambda a:vector(a,3,lambda v:number(v,0,100)))
            vector(r['levels'],len(views.GROUPS[stem]),level);pairs=set()
            for entry in bounded_list(r['slopes'],12):
                require(isinstance(entry,list) and len(entry)==6,'invalid term slope')
                short,long,metric,v,stamp,pct=entry
                require(short in views.GROUPS[stem] and long in views.GROUPS[stem] and short<long and
                        metric in ('iv','rv') and (short,long,metric) not in pairs,'duplicate slope')
                pairs.add((short,long,metric));number(v);valid_date(stamp);vector(pct,len(views.HIST),lambda v:number(v,0,100))
            complete.add(s)
        else:
            record(r,views.RANK_COLS)
            require(r['metric'] in views.METRICS and type(r['sig']) is bool,'unexpected rank statistic')
            for c in ('full','recent','delta','change_pct','lo','hi'):number(r[c])
            key=(s,r['metric']);groups[r['metric'],r['delta']>0]+=1
        require(key not in coords,'duplicate public table coordinate')
        coords.add(key)
    if kind=='ranks':require(all(v<=30 for v in groups.values()),'oversized side of ranking list')
    else:require(complete==symbols,'view omits or duplicates a covered asset')
    return len(rows)


def expected_paths(symbols):
    paths={'vol.json','brief.json','site/vercel.json'}
    paths.update(f'assets/{s}.json' for s in symbols)
    paths.update(f'{folder}/{t}.json' for folder in ('snap','swap') for t in TENORS)
    paths.update(f'term/{g}.json' for g in views.GROUPS)
    paths.update(f'ranks/{t}_{c}.json' for t in TENORS for c in (views.EPOCHS if t<=21 else views.EPOCHS[:2]))
    return paths


def attention_report(path, index):
    """Bound all five rankings and reject any raw data or unrecognized nested value."""
    from attention.score import TOP
    from .attention import KIND, LINK
    doc = read_json(path, ANCHOR_LIMIT)
    symbols = {m['symbol'] for m in index['universe']}
    envelope = 'as_of count rows'.split()
    header = envelope + 'v build_id built_at lookbacks'.split()
    fields(doc, header, header, ('rows', 'lookbacks'))
    require(doc['v'] == 1 and doc['build_id'] == index['build_id']
            and datetime.fromisoformat(doc['built_at']).tzinfo, 'wrong Vol attention generation')
    exact_keys(doc['lookbacks'], views.HIST[1:])
    row_keys = ('tab id label signal score pctl z chg_1w_sd chg_1m_sd obs_date age stale reason link x').split()
    stats = ('instrument tenor metric kind unit value iv_date iv_status stale_after lookback first '
             'n z_plain depth rarity magnitude significance').split()
    for look, part in {'full': doc, **doc['lookbacks']}.items():
        if look != 'full':
            fields(part, envelope, envelope, ('rows',))
        rows = bounded_list(part['rows'], TOP)
        require(part['as_of'] == index['as_of'] and type(part['count']) is int and
                len(rows) == min(part['count'], TOP), 'inconsistent Vol attention ranking')
        seen = set()
        for row in rows:
            record(row, row_keys, row_keys, ('x',))
            x = row['x']
            keys = stats + (['straddle','range','range_start'] if x.get('metric') == 'ratio' else [])
            record(x, keys, keys)
            require(row['tab'] == 'vol' and row['link'] == LINK and row['id'] not in seen and
                    row['signal'] in ('EXTREME HIGH','EXTREME LOW','SURGE','DROP','FLIP','NEW') and
                    x['instrument'] in symbols and x['tenor'] in TENORS and x['lookback'] == look and
                    x['unit'] in ('%', 'bp') and x['kind'] == KIND[x['metric']], 'invalid Vol alert')
            seen.add(row['id'])
            require(x['first'] < row['obs_date'] <= part['as_of'] and x['iv_date'] <= part['as_of']
                    and datetime.fromisoformat(x['stale_after']).tzinfo and
                    x['iv_status'] in ('current', 'stale', 'carried') and
                    (row['stale'] or x['iv_status'] == 'current' and row['age'] == 0), 'invalid alert dates')
            require(all(numeric(v) and 0 <= v <= 100 for v in (row['pctl'], row['score']))
                    and numeric(x['value']) and x['value'] > 0 and x['n'] >= 20, 'invalid alert statistic')
            number(row['age'], 0, integer=True)
            if x['metric'] == 'ratio':
                valid_date(x['range_start'])
                require(x['tenor'] in (5, 21) and x['range_start'] < row['obs_date']
                        and x['straddle'] > 0 and x['range'] > 0, 'invalid delivered range')
            else:
                require(x['iv_date'] == row['obs_date'], 'wrong IV observation')
    return doc


def audit(out,sample=False):
    root=Path(out)
    require(root.is_dir() and not root.is_symlink(),'invalid publication root')
    for file in root.rglob('*'):
        require(not file.is_symlink(),'symlink in publication')
        if file.is_dir():require(file.relative_to(root).as_posix() in ('assets','site','snap','swap','ranks','term'),'unknown directory')
        else:require(file.is_file() and file.suffix=='.json','unexpected publication artifact')
    index=read_json(root/'vol.json',INDEX_LIMIT);syms=catalog(index)
    as_of=index['as_of'];valid_date(as_of);generation=index['build_id']
    require(type(generation) is str and re.fullmatch(r'[a-f0-9]{20}',generation),'invalid generation id')
    public=read_json(root/'brief.json',BRIEF_LIMIT);brief(public,syms,True)
    require(public['build_id']==generation and {k:v for k,v in public.items() if k!='build_id'}==index['brief'],'inconsistent brief')
    names={p.relative_to(root).as_posix() for p in root.rglob('*.json')}
    expected=expected_paths(syms)
    map_files = names & {'maps.json', 'maps5.json'}
    for name in map_files:
        from .maps_audit import report as maps_report
        maps_report(root/name, index)
        expected.add(name)
    if 'attention.json' in names:
        attention_report(root/'attention.json',index)
        expected.add('attention.json')
    if 'freshness.json' in names:
        from scripts.freshness import validate_report
        validate_report(read_json(root/'freshness.json', INDEX_LIMIT), 'vol')
        expected.add('freshness.json')
    require(names<=expected and (sample or names==expected),'missing or unexpected public files')
    nrows=0; month_rows=0;largest=0
    totals=Counter();audited_assets=set()
    for rel in sorted(names-{'vol.json','brief.json','freshness.json','attention.json'}-map_files):
        file=root/rel;largest=max(largest,file.stat().st_size)
        doc=read_json(file,ANCHOR_LIMIT)
        if rel=='site/vercel.json':
            require(doc=={'git':{'deploymentEnabled':False}},'unexpected deployment config');continue
        require(doc.get('as_of')==as_of and doc.get('build_id')==generation and doc.get('v')==1,'inconsistent public generation')
        try:
            kind=file.parent.name;stem=file.stem
            if kind=='assets':
                require(doc.get('symbol')==stem,'asset id does not match filename')
                month_rows+=asset(doc);audited_assets.add(stem)
                for detail in doc['tenors'].values():
                    current=detail['current'];partial=detail['provisional']
                    outcome=current['terminal_abs'] is not None;iv=current['iv'] is not None
                    totals.update(series_tenors=1,with_outcome=int(outcome),with_range=int(current['range'] is not None),
                                  with_iv=int(iv),with_both=int(outcome and iv),with_neither=int(not outcome and not iv),
                                  provisional=int(partial is not None),provisional_ranges=int((partial or {}).get('range') is not None),
                                  entry_priced_ranges=int(current['ratio'] is not None),variance_pnl=int(detail['swap']['n']>0))
            else:nrows+=view(doc,kind,stem,syms)
        except (KeyError,TypeError,ValueError) as error:
            raise ValueError(f'{rel}: {error}') from error
    if audited_assets==syms:
        require(all(index['coverage'].get(metric)==value for metric,value in totals.items()),
                'published coverage differs from inspected instrument-tenor records')
    return dict(index_bytes=(root/'vol.json').stat().st_size,brief_bytes=(root/'brief.json').stat().st_size,
                largest_lazy_bytes=largest,files=len(names),decoded_monthly_rows=month_rows,decoded_view_rows=nrows,
                assets_in_universe=len(syms),forbidden_keys=0)


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path);p.add_argument('--sample',action='store_true')
    args=p.parse_args();print(json.dumps(audit(args.out,args.sample)))
