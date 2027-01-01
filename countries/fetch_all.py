#!/usr/bin/env python3
"""Refresh map PASS rows. python3 fetch_all.py --out latest_snapshot.json.
The snapshot is replaced atomically. A failed update preserves the full prior observation.
"""
import argparse
import calendar
import csv
import hashlib
import importlib
import json
import math
import os
import re
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from time import monotonic, sleep
from threading import Lock
from urllib.parse import urlsplit, urlunsplit
from zoneinfo import ZoneInfo
import requests
from http.cookiejar import DefaultCookiePolicy
class NoCookies(DefaultCookiePolicy):
    def set_ok(self, cookie, request):
        return False
    def return_ok(self, cookie, request):
        return False

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'mod'))
sys.path.insert(0, str(ROOT))
import bis_bulk
import derive
import comparisons
# FRED times out when sixteen of its CSVs are asked for at once (28 Nov 2026, 39 rows lost): at most two at a time.
from threading import BoundedSemaphore
HOST_LIMIT = {host: BoundedSemaphore(limit) for host, limit in {
    'fred.stlouisfed.org': 2, 'alfred.stlouisfed.org': 2, 'stats.bis.org': 4, 'api.imf.org': 5,
    'comtradeapi.un.org': 1, 'sdmx.oecd.org': 1, 'eng.stat.gov.tw': 2,
    'wits.worldbank.org': 4, 'ec.europa.eu': 5, 'api.worldbank.org': 4,
}.items()}
# OECD answers 429 from GitHub's runners above about 20 calls a minute (29 Nov 2026, 211 lines lost): one at a time,
# 3.2 s apart; a 429 anywhere is retried once after a minute.
MIN_GAP = {'sdmx.oecd.org': 3.2}
_last_call = {}
_gap_lock = Lock()
def _space(host):
    gap = MIN_GAP.get(host)
    if not gap: return
    with _gap_lock:
        wait = _last_call.get(host, 0) + gap - monotonic()
        if wait > 0: sleep(wait)
        _last_call[host] = monotonic()
# FRED's CSV endpoint stalls any custom or browser User-Agent but answers the requests default in 0.3 s (28 Nov 2026).
PLAIN_UA = {'fred.stlouisfed.org', 'alfred.stlouisfed.org', 'data.bnm.gov.my'}
class _Free:
    def __enter__(self): pass
    def __exit__(self, *a): pass
def shift_months(d, amount):
    y, m = divmod(d.year * 12 + d.month - 1 + amount, 12)
    last = calendar.monthrange(y, m + 1)[1]
    day = last if d.day == calendar.monthrange(d.year, d.month)[1] else min(d.day,last)
    return date(y, m + 1, day)
def quincena(d):
    # INEGI dates primera quincena on the 15th and segunda at month-end.
    return d.year, d.month, d.day <= 15
def metrics(points, row):
    dates = [date.fromisoformat(d) for d, v in points]
    latest, value = dates[-1], points[-1][1]
    out = dict(value=value, observation_date=latest.isoformat(), three_month_direction=None,
               three_month_change=None, comparison_date=None, percentile_10y=None, n_10y=0,
               history_observed_from=dates[0].isoformat())
    if not isinstance(value,(float,int)) or row.get('percentile_eligible')=='false' or (row.get('parser_indicator') or row['indicator']) in ('next_meeting','last_rate_change','budget_forecast_gdp','nowcast','nyfed_nowcast','advance_monthly_gdp'):
        return out
    target = shift_months(latest,-3)
    f = row['frequency'].lower()
    if 'semimonthly' in f:
        opts = [i for i, d in enumerate(dates) if quincena(d) == quincena(target)]
    elif 'quarter' in f or 'month' in f:
        opts = [i for i, d in enumerate(dates) if d.year==target.year and d.month==target.month]
    else:
        opts = [i for i,d in enumerate(dates) if timedelta() <= target-d <= timedelta(days=7)]
    if opts:
        i = opts[-1]; delta=value-points[i][1]
        out.update(three_month_direction='up' if delta>0 else 'down' if delta<0 else 'flat',
                   three_month_change=delta,comparison_date=dates[i].isoformat())
    elif (row.get('country') != 'India' and len(points) >= 2 and dates[-2] < latest
          and isinstance(points[-2][1], (float, int)) and row['indicator'] in {
              'fx_turnover', 'policy_rate', 'loan_to_deposit', 'npl_ratio',
              'consumer_confidence', 'exports_to_china_share', 'monthly_fiscal'}):
        # These public levels include surveys and change-only policy series.
        # Keep the dated prior separate from the existing three-month fields.
        out['previous_observation'] = dict(date=dates[-2].isoformat(), change=value-points[-2][1])
    # Percentile of the latest value in its own last 1, 2, 5 and 10 years (owner's ask 28 Nov 2026: a window switch on
    # the page). Each window needs the history to reach back to its start and about 90% of the points its frequency
    # gives (the 10-year rule Astra set, scaled by years); annual series get 5 and 10 years only.
    if any(t in f for t in ('daily','business day','trading day')): per_year,gap=175,10
    elif 'week' in f: per_year,gap=42,15
    elif 'month' in f: per_year,gap=10.8,35
    elif 'quarter' in f: per_year,gap=3.6,95
    elif 'annual' in f or 'yearly' in f: per_year,gap=1,32
    else: return out
    pct={}
    for years in (1,2,5,10,20):
        start=shift_months(latest,-12*years)
        values=[v for (s,v),d in zip(points,dates) if d>start]
        if years==10: out['n_10y']=len(values)
        min_n=max(3,int(per_year*years)) if per_year>1 else (years if years>=5 else 10**9)
        if dates[0]<=start+timedelta(days=gap) and len(values)>=min_n:
            pct[str(years)]=round(100*(sum(v<value for v in values)+.5*sum(v==value for v in values))/len(values),2)
    out['percentile']=pct
    out['percentile_10y']=pct.get('10')
    return out
# Series as shown on the page (after transforms), kept for the history files (owner's ask 29 Nov 2026: tap a line for
# its last 20 years as a table, chart and CSV).
HIST = {}
def write_history(snapshot, hist_dir, prev_dir=None, years=20):
    """One file per economy: {indicator: {u, f, p: [[date, value], ...]}} for the last `years` years. A line that failed
    today keeps the history from the previous file, so a bad fetch never blanks a chart."""
    hist_dir.mkdir(parents=True, exist_ok=True)
    by = defaultdict(dict)
    for (c, i), pts in HIST.items():
        s = snapshot['series'].get(c + '/' + i)
        if not s or not pts or s.get('state') != 'ok':
            continue
        last = date.fromisoformat(pts[-1][0]); start = shift_months(last, -12 * years)
        p = [[d, v] for d, v in pts if isinstance(v, (int, float)) and date.fromisoformat(d) > start]
        if p:
            by[c][i] = {'u': s.get('unit') or '', 'f': s.get('frequency') or '', 'p': p}
    for c in sorted({s['country'] for s in snapshot['series'].values()}):
        slug = re.sub(r'[^a-z]+', '_', c.lower()).strip('_')
        old = {}
        if prev_dir and (prev_dir / f'{slug}.json').exists():
            try: old = json.loads((prev_dir / f'{slug}.json').read_text())
            except Exception: old = {}
        cur = by.get(c, {})
        for i, h in old.items():
            if i.startswith(derive.money.PREFIX):
                continue
            if i not in cur and (c + '/' + i) in snapshot['series']:
                cur[i] = h
        (hist_dir / f'{slug}.json').write_text(json.dumps(cur, separators=(',', ':')))
def _close(a, b, unit):
    """Do two prints of the same period agree? Rates and % changes within 0.15 pt, levels within 0.5%."""
    if not all(isinstance(x, (int, float)) for x in (a, b)): return a == b
    if any(t in (unit or '').lower() for t in ('%', 'percent', 'pp', 'bp', 'y/y', 'balance')): return abs(a - b) <= 0.15
    return abs(a - b) <= 0.005 * max(abs(a), abs(b), 1e-9)
def _revised_from(hist, new, bad):
    """First date of a publisher's revised tail, or None when the mismatch is not a plain revision.

    Statistical offices revise the last quarters with each new print and the aggregator lags, so one revised period
    used to hold back every newer print (23 Dec 2026: Australia's November jobs, the US, UK and Australian Q3 current
    accounts). It is a revision only when at least 12 earlier shared periods agree, which proves the same concept and
    unit, and each gap in the tail is no larger than three typical period-to-period moves of the line itself."""
    shared = [d for d, _ in new if d in hist]
    first = min(bad)
    if sum(d < first for d in shared) < 12 or sum(d >= first for d in shared) > 12:
        return None
    recent = [v for _, v in sorted(hist.items())[-25:]]
    if not all(isinstance(v, (int, float)) for v in recent):
        return None
    moves = sorted(abs(b - a) for a, b in zip(recent, recent[1:]))
    if not moves or any(abs(v - hist[d]) > 3 * moves[len(moves) // 2] for d, v in new if d in bad):
        return None
    return first
def splice(rows, output, pts, cutoff):
    """Publisher feeds (owner's ask 29 Nov 2026: every line live from its publisher). A map row with `splice_into` = X
    reads the publisher's own release; line X keeps its aggregator history and takes the publisher's newer prints on
    top, and shows the publisher as its source. Where both have the same period they must agree (`_close`), or differ
    only in a revised recent tail (`_revised_from`), which the publisher's values then replace. Otherwise the splice is
    refused for the day and X stays as the aggregator gives it. The feed row itself is not shown."""
    for r in rows:
        tgt = r.get('splice_into')
        if not tgt: continue
        c = r['country']; fk = (c, r['indicator']); tk = (c, tgt)
        feed = output.pop(c + '/' + r['indicator'], None)
        base = output.get(c + '/' + tgt)
        if not base: continue
        info = {'feed_state': (feed or {}).get('state'), 'feed_url': (feed or {}).get('source_url'), 'feed_error': (feed or {}).get('error')}
        hist = pts.get(tk) or []; new = pts.get(fk) or []
        if not hist or base.get('state') != 'ok':
            base['publisher'] = {**info, 'used': False, 'why': 'aggregator line failed today'}; continue
        if not new or (feed or {}).get('state') != 'ok':
            base['publisher'] = {**info, 'used': False, 'why': 'publisher feed failed today'}; continue
        hd = dict(hist)
        if r['module'] == 'official_rates':
            # These series use identical units, maturities and instruments.
            # Never bridge a regime break, sparse overlap or even a 1 bp revision.
            overlap = [(d, v) for d, v in new if d in hd]
            if len(overlap) < 3 or (date.fromisoformat(hist[-1][0]) - date.fromisoformat(overlap[-1][0])).days > 7:
                base['publisher'] = {**info, 'used': False, 'why': 'no recent rate overlap'}
                continue
            bad = [d for d, v in overlap if abs(v - hd[d]) > 1e-6]
        else:
            bad = [d for d, v in new if d in hd and not _close(v, hd[d], base.get('unit'))]
        if r['module'] != 'official_rates' and tgt in ('policy_rate', 'rates_curve_policy_rate'):
            # Publisher and BIS can date a rate change a day or two apart (ECB: announcement vs effective day,
            # 17/18 Sep 2024); a mismatch within 3 days of a change in either series is not a disagreement.
            moves = {date.fromisoformat(d) for s in (hist, new) for (_, a), (d, b) in zip(s, s[1:]) if a != b}
            bad = [d for d in bad if not any(abs((date.fromisoformat(d) - m).days) <= 3 for m in moves)]
        revised = None
        if bad and r['module'] != 'official_rates' and tgt not in ('policy_rate', 'rates_curve_policy_rate'):
            revised = _revised_from(hd, new, bad)
        if bad and not revised:
            base['publisher'] = {**info, 'used': False, 'why': f'publisher and aggregator disagree on {bad[-1]}'}; continue
        last = hist[-1][0] if hist else ''
        add = [(d, v) for d, v in new if d > last]
        if not add:
            base['publisher'] = {**info, 'used': False, 'why': 'aggregator already as fresh'}; continue
        if revised:
            hd.update((d, v) for d, v in new if d in hd and d >= revised)
            hist = sorted(hd.items()); info['revised_from'] = revised
        merged = hist + add; pts[tk] = merged
        row = next(x for x in rows if x['country'] == c and x['indicator'] == tgt)
        m = metrics(merged, row)
        base.update(m); base.update(state='ok', source_url=feed.get('source_url'), last_success_utc=feed.get('last_success_utc'),
                    observation_age_days=(date.fromisoformat(cutoff) - date.fromisoformat(m['observation_date'])).days,
                    aggregator_date=last, splice_date=add[0][0], publisher={**info, 'used': True, 'added': len(add)})
        if r['module'] == 'official_rates' or (c != 'India' and tgt in ('policy_rate','rates_curve_policy_rate')):
            base['source_agency'] = r['agency']
            base['publisher']['feed_sha256'] = feed.get('evidence_sha256')
            if feed.get('prior_year_sha256'):
                base['publisher']['prior_year_sha256'] = feed['prior_year_sha256']
def follow_rate_changes(output, pts, cutoff):
    """A policy rate spliced from its publisher can be newer than the aggregator's last_rate_change (16 Dec 2026:
    India's 4 Dec and Canada's 9 Dec moves). Take the change date from the merged series when it is newer."""
    for code, base in output.items():
        c, i = code.split('/', 1)
        if i != 'policy_rate' or not (base.get('publisher') or {}).get('used'):
            continue
        series = [(d, v) for d, v in pts.get((c, 'policy_rate')) or [] if isinstance(v, (int, float))]
        moved = [d for (_, a), (d, b) in zip(series, series[1:]) if abs(a - b) > 1e-9]
        lr = output.get(c + '/last_rate_change')
        if not moved or not lr:
            continue
        previous = str(lr.get('value') or '')
        # An accepted tail may confirm the same change again while BIS
        # still stops earlier. This also clears a retained BIS fallback.
        confirmed = (lr.get('state') == 'retained'
                     and base.get('splice_date') and moved[-1] >= base['splice_date'])
        if previous > moved[-1] or (previous == moved[-1] and not confirmed):
            continue
        lr.update(value=moved[-1], observation_date=moved[-1], state='ok',
                  observation_age_days=(date.fromisoformat(cutoff) - date.fromisoformat(moved[-1])).days,
                  source_url=base.get('source_url'), publisher={'used': True, 'why': 'change date from the publisher policy rate'})
        lr.pop('error', None)
        if base.get('last_success_utc'):
            lr['last_success_utc'] = base['last_success_utc']
        if base.get('source_agency'):
            lr.update(source_agency=base['source_agency'], splice_date=moved[-1])
def read_map(path=None):
    with (path or ROOT/'source_map.csv').open(encoding='utf-8',newline='') as f:
        rows=[r for r in csv.DictReader(f) if r['status']=='PASS']
    for r in rows:
        if r['module'] == 'official_rates' and '{year}' in r['url']:
            r['url'] = r['url'].format(year=datetime.now(ZoneInfo('America/New_York')).year)
        for k,default in [('params',{}),('headers',{}),('payload',None),('discover',False),('discover_second',False),('detail_headers',{})]:
            if not r.get(k):r[k]=default
            else:
                try:r[k]=json.loads(r[k])
                except json.JSONDecodeError:
                    if k!='payload':raise
                    # INEGI and KRX accept ordinary form-encoded bodies.
                    r[k]=str(r[k])
    return rows
def spec(row, url=None):
    return (row.get('method') or 'GET',url or row['url'],json.dumps(row.get('headers') or {},sort_keys=True),json.dumps(row.get('payload'),sort_keys=True))
def accepted_date_correction(code,previous,updated,source):
    rule=DATE_CORRECTIONS.get(code)
    return bool(rule and previous.get('observation_date')==rule['old_date']
                and updated['observation_date']==rule['correct_date']
                and previous.get('value')==updated['value']==rule['value']
                and previous.get('source_url')==source==rule['source_url'])
DATE_CORRECTIONS=json.loads((ROOT/'mod/date_corrections.json').read_text())
def utc():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')
# CFETS (www.chinamoney.org.cn) still needs TLS legacy renegotiation, which OpenSSL 3 refuses by default; every
# CFETS line (CNY fix, 3m forward points) sat "kept" from 27 Nov 2026 until this adapter (13 Dec 2026).
LEGACY_TLS={'www.chinamoney.org.cn'}
def _legacy_ctx():
    import ssl,os
    ctx=ssl.create_default_context(cafile=os.environ.get('REQUESTS_CA_BUNDLE') or None)
    ctx.options|=getattr(ssl,'OP_LEGACY_SERVER_CONNECT',0x4)
    return ctx
class LegacyTLSAdapter(requests.adapters.HTTPAdapter):
    def init_poolmanager(self,*a,**k):
        k['ssl_context']=_legacy_ctx();return super().init_poolmanager(*a,**k)
    def proxy_manager_for(self,proxy,**k):
        k['ssl_context']=_legacy_ctx();return super().proxy_manager_for(proxy,**k)
# FRED's graph CSV answers HTTP 403 to GitHub's runners and often to cloud addresses since 18-19 Dec 2026 (21:16-00:52
# UTC); ALFRED, the St. Louis Fed's own vintage service, serves the same series' current vintage from the same address.
# A fredgraph URL is asked again there one series at a time (ALFRED answers several ids with a zip); each header
# "observation_date,ID_YYYYMMDD" must match and becomes "observation_date,ID", and several series are joined on the
# date into FRED's own multi-series layout (empty cell where a series has no observation). Anything else is refused.
def alfred_url(url):
    from urllib.parse import urlsplit, parse_qs, urlencode, urlunsplit
    p = urlsplit(url)
    q = parse_qs(p.query, keep_blank_values=True)
    ids = (q.get("id") or [""])[0].split(",")
    if p.netloc != "fred.stlouisfed.org" or p.path != "/graph/fredgraph.csv" or not all(re.fullmatch(r"[A-Za-z0-9_]+", i) for i in ids):
        return None
    rest = [(k, v) for k, vs in q.items() if k != "id" for v in vs]
    return [(i, urlunsplit((p.scheme, "alfred.stlouisfed.org", "/graph/alfredgraph.csv", urlencode([("id", i)] + rest), "")))
            for i in ids]
def alfred_body(body, sid):
    head, _, rest = body.removeprefix(b"\xef\xbb\xbf").partition(b"\n")
    if not re.fullmatch(b"observation_date," + re.escape(sid.encode()) + rb"_\d{8}\r?", head):
        return None
    return b"observation_date," + sid.encode() + b"\n" + rest
def alfred_join(parts):
    """parts: [(sid, body)] in FRED's column order -> one CSV in FRED's layout."""
    if len(parts) == 1:
        return parts[0][1]
    cols, dates = [], set()
    for sid, body in parts:
        rows = dict(ln.split(",", 1) for ln in body.decode().splitlines()[1:] if "," in ln)
        cols.append(rows); dates |= set(rows)
    lines = ["observation_date," + ",".join(s for s, _ in parts)]
    lines += [d + "," + ",".join(c.get(d, "") for c in cols) for d in sorted(dates)]
    return ("\n".join(lines) + "\n").encode()
def arcgis_status(host, status, body):
    """ArcGIS reports a refused query as HTTP 200 with an error body (IMF PortWatch's shared quota: code 429)."""
    if status == 200 and host.endswith('.arcgis.com') and body.lstrip()[:9] == b'{"error":':
        try:
            code = json.loads(body)['error'].get('code')
        except (ValueError, AttributeError):
            return status
        return code if isinstance(code, int) and 400 <= code <= 599 else status
    return status
def request_body(key, raw=None):
    method,url,header_string,payload_string=key
    headers=json.loads(header_string); payload=json.loads(payload_string)
    headers={k:v for k,v in headers.items() if k.lower() not in ('user-agent','cookie','authorization','referer')}
    try:
        with HOST_LIMIT.get(urlsplit(url).netloc) or _Free():
          _space(urlsplit(url).netloc)
          with requests.Session() as session:
            session.cookies.set_policy(NoCookies())
            if urlsplit(url).netloc in LEGACY_TLS: session.mount('https://'+urlsplit(url).netloc+'/',LegacyTLSAdapter())
            # Disable automatic cookie replay even if a redirect establishes one.
            target=url
            for hop in range(8):
                for ask in range(6):
                    resp=session.request(method,target,headers=headers if urlsplit(target).netloc in PLAIN_UA else {'User-Agent':'country-dashboard/2.0',**headers},json=payload if isinstance(payload,(dict,list)) else None,data=payload if isinstance(payload,str) else None,timeout=(8,30),allow_redirects=False)
                    # India's statistics gateway refuses most valid requests at random (3 in 4 on 31 Dec 2026): ask it again.
                    if resp.status_code!=400 or urlsplit(target).netloc!='api.mospi.gov.in' or ask==5:break
                    sleep(1)
                if resp.status_code not in (301,302,303,307,308) or not resp.headers.get('Location'):break
                from urllib.parse import urljoin
                target=urljoin(resp.url,resp.headers['Location'])
                if resp.status_code==303 or (resp.status_code in (301,302) and method=='POST'):
                    method,payload='GET',None
            response=resp
        body=response.content
        status=response.status_code
        if status==403 and method=='GET' and alfred_url(url):
            parts=[]
            for sid,alt_url in alfred_url(url):
                alt,alt_info=request_body((method,alt_url,header_string,payload_string))
                fixed=alfred_body(alt,sid) if alt_info.get('http')==200 else None
                if fixed is None: break
                parts.append((sid,fixed))
            else:
                body,status=alfred_join(parts),200
        status=arcgis_status(urlsplit(url).netloc,status,body)
        info=dict(http=status,url=response.url,sha256=hashlib.sha256(body).hexdigest(),fetch_utc=utc())
        if raw:
            raw.mkdir(parents=True,exist_ok=True)
            path=raw/(info['sha256']+'.body')
            if not path.exists():path.write_bytes(body)
        if status!=200: info['error']='HTTP '+str(status)
        if status==400 and urlsplit(url).netloc=='api.mospi.gov.in':
            # India's statistics gateway refuses valid requests at random (30 Dec 2026).
            info['retryable']=True
        if (urlsplit(url).netloc=='eng.stat.gov.tw' and urlsplit(url).path.lower()=='/point.aspx'
                and urlsplit(response.url).path.lower()=='/default.aspx'):
            info.update(error='DGBAS redirected its indicator to the home page',retryable=True)
        return body,info
    except requests.RequestException as e:
        return b'',dict(http=None,url=url,error=str(e),fetch_utc=utc())
def get_batches(keys, workers, raw):
    # Round-robin hosts before submitting to avoid a slow host monopolising the worker pool.
    groups=defaultdict(list)
    for key in sorted(set(keys)):groups[urlsplit(key[1]).netloc].append(key)
    unique=[group[i] for i in range(max(map(len,groups.values()),default=0)) for group in groups.values() if i<len(group)]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        out=dict(zip(unique,pool.map(lambda k:request_body(k,raw),unique)))
        for attempt in range(2):
            retry=[k for k,(_,meta) in out.items() if meta.get('retryable') or meta.get('http') in (None,403,408,429,500,502,503,504)]
            if not retry:break
            # A 403 from a publisher is often a short block on the runner's address (IMF, RBNZ, PSA on 30 Nov 2026): wait and ask again.
            sleep(61 if any(out[k][1].get('http')==429 for k in retry) else 20 if any(out[k][1].get('http')==403 for k in retry) else 1+attempt)
            def retry_one(k):
                u=urlsplit(k[1])
                if u.netloc=='customs.go.kr':
                    # KCS publishes identical bulletin IDs on both documented official hostnames.
                    alternate=(k[0],urlunsplit((u.scheme,'www.customs.go.kr',u.path,u.query,'')),*k[2:])
                    return request_body(alternate,raw)
                return request_body(k,raw)
            for k,(body,meta) in zip(retry,pool.map(retry_one,retry)):
                prior=out[k][1].copy()
                previous=prior.pop('previous_attempts',[])
                meta['previous_attempts']=previous+[prior]
                out[k]=(body,meta)
    # A BIS API outage is answered from the same datasets' bulk files (23 Dec 2026: HTTP 503 for days, 189 lines kept).
    return bis_bulk.fill(out,lambda url:request_body(('GET',url,'{}','null')))
def atomic_write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False,encoding='utf-8') as f:
        json.dump(obj,f,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False);f.write('\n')
    os.replace(f.name,path)
def refresh(rows,previous,cutoff,workers,raw,requested_on):
    # The January Treasury file may contain too few dates for the overlap
    # guard. Read the adjoining official vintage without relaxing that guard.
    prior_year = {}
    for r in rows:
        if r['module'] == 'official_rates' and r['params']['source'] == 'treasury':
            ny = datetime.fromisoformat(requested_on).astimezone(ZoneInfo('America/New_York'))
            if ny.month == 1 and r['url'].endswith(f'-{ny.year}.csv'):
                prior_year[spec(r)] = spec(r, r['url'].replace(f'-{ny.year}.csv', f'-{ny.year-1}.csv'))
    base=get_batches([spec(r) for r in rows] + list(set(prior_year.values())),workers,raw)
    modules={r['module']:importlib.import_module(r['module']) for r in rows}
    resolved={};errors={}
    for r in rows:
        k=(r['country'],r['indicator']);body,meta=base[spec(r)]
        if meta.get('error'):errors[k]=meta['error'];continue
        if r.get('discover'):
            try:
                dest=modules[r['module']].discover(body,r)
                if urlsplit(dest).scheme not in ('http','https'):raise ValueError('Invalid download link')
                resolved[k]=('GET',dest,json.dumps(r.get('detail_headers') or r.get('headers') or {},sort_keys=True), 'null')
            except Exception as e:errors[k]=str(e)
    details=get_batches(resolved.values(),workers,raw)
    finals={}
    for r in rows:
        k=(r['country'],r['indicator'])
        if not r.get('discover_second') or k not in resolved:continue
        body,meta=details[resolved[k]]
        if meta.get('error'):errors[k]=meta['error'];continue
        try:
            dest=modules[r['module']].discover_second(body,r)
            if urlsplit(dest).scheme not in ('http','https'):raise ValueError('Invalid final download link')
            finals[k]=('GET',dest,json.dumps(r.get('detail_headers') or r.get('headers') or {},sort_keys=True),'null')
        except Exception as e:errors[k]=str(e)
    known={**base,**details};last_batch=get_batches(set(finals.values())-set(known),workers,raw);known.update(last_batch)
    output={}; pts={}; prior=previous.get('series',{})
    targets = {(r['country'], r['splice_into']) for r in rows if r.get('splice_into')}
    pending = {}
    cf=ROOT/'source_changed.csv'
    changed={(w['country'],w['indicator']):w['since_utc'] for w in csv.DictReader(cf.open(encoding='utf-8'))} if cf.exists() else {}
    for r in sorted(rows,key=spec):
        k=(r['country'],r['indicator']); code='/'.join(k)
        request = finals.get(k) or resolved.get(k) or spec(r)
        body,meta=known[request]
        last=prior.get(code) or {}
        horizon = cutoff
        # SGS 432 can include the next local policy day after midnight SGT.
        # Keep the published desk date but cap observations in Brasilia time.
        if r['country'] == 'Brazil' and (r.get('splice_into') or r['indicator']) in (
                'policy_rate', 'rates_curve_policy_rate', 'last_rate_change'):
            local = datetime.fromisoformat(meta['fetch_utc']).astimezone(ZoneInfo('America/Sao_Paulo'))
            horizon = min(cutoff, local.date().isoformat())
            if (last.get('observation_date') or '') > horizon:
                last = {}
        # A line whose source was replaced starts clean: the old source's value is never carried under the new one,
        # and its date never blocks the new one (30 Nov 2026: five A36 lines showed the old aggregator value).
        if (last.get('module') and last['module']!=r['module']) or last.get('last_success_utc','')<changed.get(k,''): last={}
        try:
            # Only an unpublished January file may use December on its own.
            # A refused request or malformed curve must still fail closed.
            missing = request in prior_year and (
                meta['http'] == 404 or (not meta.get('error') and not body.removeprefix(b'\xef\xbb\xbf').strip()))
            if not missing and (k in errors or meta.get('error')):raise ValueError(errors.get(k) or meta['error'])
            parsed_row = {**r, 'indicator': r.get('parser_indicator') or r['indicator']}
            if (r['country'] != 'India' and r['indicator'] == 'interbank_3m'
                    and urlsplit(r['url']).netloc == 'sdmx.oecd.org'):
                # Ephemeral comparison metadata. Do not alter the existing level or history fields.
                parsed_row['_oecd'] = r['_oecd'] = {}
            if r['module'] == 'official_rates':
                parsed_row['_fetched_utc'] = meta['fetch_utc']
            if r['module'] == 'detail_boe_survey':
                local = datetime.fromisoformat(meta['fetch_utc']).astimezone(ZoneInfo('Europe/London'))
                if not modules[r['module']].released(r['_survey'], cutoff, local):
                    raise ValueError('Survey publication not yet due')
            data = [] if missing else modules[r['module']].parse(body, parsed_row)
            previous_hash = None
            if request in prior_year:
                prior_body, receipt = base[prior_year[request]]
                if not receipt.get('error'):
                    tail = modules[r['module']].parse(prior_body, dict(parsed_row, _fetched_utc=receipt['fetch_utc']))
                    if tail and all(d.startswith(str(ny.year - 1)) for d, _ in tail):
                        if not data:  # Includes a header-only CSV or a print before the NY close.
                            request, meta = prior_year[request], receipt
                        data = (tail + data)[-90:]
                        previous_hash = receipt.get('sha256')
            points={}
            for d,v in data:
                d=str(d); date.fromisoformat(d)
                if d>horizon:continue
                if isinstance(v,(float,int)) and not math.isfinite(v):continue
                if d in points and points[d]!=v:raise ValueError('Conflicting observations on '+d)
                points[d]=v
            if not points: raise ValueError('No valid observation at or before '+cutoff)
            series,unit=derive.apply(sorted(points.items()),{**r,'indicator':r.get('splice_into') or r['indicator']})
            out=metrics(series,r); out['unit']=unit
            if previous_hash:
                out['prior_year_sha256'] = previous_hash
            if last.get('observation_date','')>out['observation_date']:
                source=request[1]
                # Compare a previously spliced release with the *merged* series.
                # Never waive an independently observed aggregator reversal.
                if (k in targets and last.get('splice_date') and
                        out['observation_date'] >= last.get('aggregator_date', '')):
                    pending[k] = last
                elif not accepted_date_correction(code,last,out,source):
                    raise ValueError('Upstream observation date went backwards')
            pts[k]=series  # A57-017: only a series that passed its checks feeds the derived lines
            out.update(state='ok',last_success_utc=meta['fetch_utc'],module=r['module'])
            if r['country'] != 'India' and '_weo_year' in parsed_row:
                out['weo_year'] = parsed_row['_weo_year']
        except Exception as e:
            out=dict(last);out.update(state='retained' if last.get('observation_date') else 'unavailable',error=str(e))
            # A pre-fix snapshot can carry a cross-half comparison through an
            # outage. Retain the reading but suppress that unverifiable change.
            if 'semimonthly' in r['frequency'].lower() and out.get('observation_date'):
                target = shift_months(date.fromisoformat(out['observation_date']), -3)
                try:
                    base = date.fromisoformat(out.get('comparison_date') or '')
                except (TypeError, ValueError):
                    base = None
                if not base or quincena(base) != quincena(target):
                    out.update(three_month_change=None, three_month_direction=None, comparison_date=None)
        # A retained line keeps the unit it was computed in, so an old raw level is never shown under a new y/y unit.
        out.update(country=r['country'],indicator=r['indicator'],unit=out.get('unit') or r['unit'],frequency=r['frequency'],as_of=cutoff,
                   observation_age_days=(date.fromisoformat(cutoff)-date.fromisoformat(out['observation_date'])).days if out.get('observation_date') else None,
                   last_attempt_utc=meta['fetch_utc'],evidence_sha256=meta.get('sha256'),http=meta['http'],source_url=request[1])
        # A failed request for a new appendix must not move the old print's link.
        preserve_edition = r['module'] == 'fd_fm_pdf' and r['country'] != 'India'
        if out['state'] == 'retained' and last.get('source_url') and (last.get('source_agency') or preserve_edition):
            out['source_url'] = last['source_url']
        if r['module'] == 'detail_boe_survey':
            # The archive and release page can answer while the file itself fails.
            # A delivered but incompatible workbook is a transport success only.
            previous_check = last.get('survey', {})
            transport = previous_check.get('transport', last.get('last_success_utc'))
            if k in finals and meta['http'] == 200 and modules[r['module']].workbook(body):
                transport = meta['fetch_utc']
            receipt = r['_survey'] if out['state'] == 'ok' else previous_check
            warning = out.get('error') == modules[r['module']].CONCEPT
            if out['state'] != 'ok':
                warning = warning or previous_check.get('concept_warning', False)
            out['survey'] = dict(receipt, transport=transport, concept_warning=warning)
            if out['survey'].get('link'):
                out['source_url'] = out['survey']['link']
        output[code]=out
    splice(rows,output,pts,cutoff)
    # The separately managed India publisher path retains its existing order.
    follow_rate_changes({k:v for k,v in output.items() if k.startswith('India/')}, pts, cutoff)
    row_for = {(r['country'], r['indicator']): r for r in rows}
    for key, previous_row in pending.items():
        code = '/'.join(key)
        current = output[code]
        prev_d, prev_v = previous_row['observation_date'], previous_row.get('value')
        merged = dict(pts.get(key) or [])
        # A publisher reader that returns only its latest release (RBI home page, PIB trade release) drops
        # the print accepted on an earlier run once the next one lands (India Nov trade balance refused
        # 15-17 Dec 2026). When today's merged series is strictly newer, keep that accepted print in place.
        if (current.get('state') == 'ok' and (current.get('publisher') or {}).get('used')
                and current['observation_date'] > prev_d and prev_d not in merged
                and isinstance(prev_v, (int, float)) and not isinstance(prev_v, bool)):
            merged[prev_d] = prev_v
            series = sorted(merged.items())
            pts[key] = series
            m = metrics(series, row_for[key])
            current.update(m)
            current['observation_age_days'] = (date.fromisoformat(cutoff) - date.fromisoformat(m['observation_date'])).days
            continue
        # Older snapshots had no separate aggregator watermark. Require the
        # previously accepted publisher observation to still be present.
        if (current['observation_date'] < previous_row['observation_date']
                or previous_row['observation_date'] not in dict(pts[key])):
            pts.pop(key, None)
            output[code] = dict(previous_row, state='retained',
                                error='Merged publisher history would go backwards',
                                last_attempt_utc=current['last_attempt_utc'],
                                observation_age_days=(date.fromisoformat(cutoff) -
                                                      date.fromisoformat(previous_row['observation_date'])).days,
                                as_of=cutoff, http=current['http'],
                                publisher={**current.get('publisher', {}), 'used': False})
    # Only an accepted tail can move the last-change date. In particular a
    # partial publisher response may omit yesterday while adding today.
    follow_rate_changes({k:v for k,v in output.items() if not k.startswith('India/')}, pts, cutoff)
    # Desk lines computed from the lines above (29 Nov 2026 review); a line that cannot be computed today keeps its last value.
    adjustments={(r['country'],r['indicator']):r.get('adjustment','') for r in rows}
    # Withheld lines (withheld.csv: wrong or unverified series) feed no desk line and get no public history file.
    wf=ROOT/'withheld.csv'
    held={(w['country'],w['indicator']) for w in csv.DictReader(wf.open(encoding='utf-8'))} if wf.exists() else set()
    shown={k:v for k,v in pts.items() if k not in held}
    row_by_key={(r['country'],r['indicator']):r for r in rows}
    money_pts={k:v for k,v in shown.items() if output.get('/'.join(k),{}).get('state')=='ok'}
    spread_info = {}
    made=derive.derive(shown,sorted({r['country'] for r in rows}),adjustments,money_pts,row_by_key,spread_info)
    # A directly certified publisher calculation takes precedence over an equivalent derived name.
    direct_money={k for k,row in row_by_key.items() if k[1] in derive.money.DERIVED_NAMES and derive.money.verified(row)}
    for k in direct_money:
        made.pop(k,None)
    # Optional release allow-list: omit both members of a ratio pair unless both were approved.
    allow_file=ROOT/'a46_derived.csv'
    if allow_file.exists():
        with allow_file.open(encoding='utf-8-sig',newline='') as stream:
            approved={(w['country'],w['indicator']) for w in csv.DictReader(stream)}
        for c in {r['country'] for r in rows}:
            for ratio,change in derive.money.RATIO_PAIRS.items():
                if not {(c,ratio),(c,change)} <= approved:
                    approved.difference_update(((c,ratio),(c,change)))
            for ind in derive.money.DERIVED_NAMES:
                if (c,ind) not in approved:
                    held.add((c,ind))
                    made.pop((c,ind),None)
    if raw and any(derive.money.verified(r) for r in rows):
        # Recovery proof only. These raw inputs are never written to countries.json or hist-dir.
        import gzip
        raw.mkdir(parents=True,exist_ok=True)
        audit_inputs={'/'.join(k):{'points':v,'a46':derive.money.options(row_by_key[k]),'unit':row_by_key[k]['unit']} for k,v in money_pts.items()
                      if derive.money.verified(row_by_key[k]) or k[1]=='cpi_yoy'}
        audit_derived={'/'.join(k):v for k,v in made.items() if k[1] in derive.money.DERIVED_NAMES}
        with gzip.open(raw/'a46_calc_inputs.json.gz','wt',encoding='utf-8') as f:
            json.dump({'inputs':audit_inputs,'derived':audit_derived},f,separators=(',',':'),allow_nan=False)
    # Raw money, credit and GDP inputs never reach the published snapshot or chart archives.
    for k in row_by_key:
        if k[1].startswith(derive.money.PREFIX):
            output.pop('/'.join(k),None)
    HIST.clear(); HIST.update({k:v for k,v in shown.items() if not k[1].startswith(derive.money.PREFIX)}); HIST.update(made)
    for c in sorted({r['country'] for r in rows}):
        for ind,block,freq,unit,note in derive.DERIVED:
            if (c,ind) in direct_money:continue
            code=c+'/'+ind; last=prior.get(code) or {}
            # A disabled or newly substituted input cannot acquire a value from an old calculation.
            if ind == 'y2_less_policy' and not last.get('policy_join_checked'):
                # A previous unverified carry is not eligible for the new fallback.
                last = {}
            if ind in derive.money.DERIVED_NAMES:
                if (c,ind) in held or last.get('last_success_utc','')<changed.get((c,ind),''):last={}
                if (c,ind) not in made and not derive.money.configured(c,ind,row_by_key,held):continue
            unit=derive.UNITS.get((c,ind),unit)
            note=derive.NOTES.get((c,ind),last.get('meta',{}).get('notes',note) if (c,ind) not in made else note)
            info = spread_info.get((c, ind), {}) if (c, ind) in made else last
            if ind in ('spread_10y_ust', 'spread_10y_bund', 'curve_2s10s') and info.get('frequency') == 'monthly':
                freq = 'monthly'
                unit += ', monthly averages'
            if ind == 'curve_2s10s' and info.get('curve_basis'):
                unit += ', ' + info['curve_basis']
            row=dict(country=c,indicator=ind,frequency=freq,unit=unit)
            if (c,ind) in made:
                out=metrics(made[(c,ind)],row); out.update(state='ok',last_success_utc=requested_on)
                if info.get('benchmark_date'):
                    out['benchmark_date'] = info['benchmark_date']
                if info.get('curve_basis'):
                    out['curve_basis'] = info['curve_basis']
                if ind == 'y2_less_policy':
                    out['policy_join_checked'] = True
            elif last.get('observation_date'):
                out=dict(last); out.update(state='retained',error='inputs missing today')
            else:
                continue
            out.update(country=c,indicator=ind,unit=unit,frequency=freq,as_of=cutoff,
                       observation_age_days=(date.fromisoformat(cutoff)-date.fromisoformat(out['observation_date'])).days,
                       last_attempt_utc=requested_on,http=None,source_url='',meta=dict(block=block,agency='Desk calculation',notes=note))
            output[code]=out
    comparisons.capture(output, HIST, row_by_key, prior)
    if raw:
        atomic_write(raw/'requests.json',[{'method':k[0],'request_url':k[1],'headers':json.loads(k[2]),'payload':json.loads(k[3]),**m} for k,(_,m) in known.items()])
    return dict(as_of=cutoff,fetch_utc=requested_on,requests=len(known),series=output),len(known)+sum(len(m.get('previous_attempts',[])) for _,m in known.values())
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=ROOT/'latest_snapshot.json');p.add_argument('--workers',type=int,default=16)
    p.add_argument('--as-of',default=datetime.now(ZoneInfo('Asia/Singapore')).date().isoformat(),help='Observation ceiling on current vintage; does not reconstruct historical vintages')
    p.add_argument('--capture',type=Path,help='Save HTTP entities by hash and request metadata for reproducibility')
    p.add_argument('--previous',type=Path,help='Optional previous snapshot; defaults to existing --out')
    p.add_argument('--map',type=Path,default=ROOT/'source_map.csv')
    p.add_argument('--hist-dir',type=Path,help='Write per-economy 20-year history files here')
    p.add_argument('--prev-hist-dir',type=Path,help='Previous history files, kept for lines that fail today')
    a=p.parse_args();date.fromisoformat(a.as_of);prior_path=a.previous or a.out
    # Serialize writers sharing an output so a slower overlapping run cannot undo a newer one.
    import fcntl
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with (a.out.parent/(a.out.name+'.lock')).open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        old=json.loads(prior_path.read_text()) if prior_path.exists() else {}
        started=monotonic()
        snapshot,attempts=refresh(read_map(a.map),old,a.as_of,a.workers,a.capture,utc())
        if not any(r.get('state') == 'ok' for r in snapshot['series'].values()):
            raise SystemExit('Countries refresh: zero successful series. Keeping prior snapshot and history.')
        atomic_write(a.out,snapshot)
        if a.hist_dir: write_history(snapshot,a.hist_dir,a.prev_hist_dir)
        from collections import Counter
        print(json.dumps({'seconds':round(monotonic()-started,3),'requests':attempts,'unique_requests':snapshot['requests'],'states':dict(Counter(i['state'] for i in snapshot['series'].values()))}))
if __name__=='__main__': main()
