"""BIS bulk files as the stand-in when the BIS data API (stats.bis.org) is down.

BIS publishes each dataset twice: through the API and as one zipped CSV on data.bis.org. The API answered HTTP 503
from 23 Dec 2026 on (189 Countries lines kept their old value) while the bulk files were being updated as usual.
The bulk file lists the key's dimensions in key order before TIME_PERIOD, with labels ("US: United States").
extract() returns the rows an API key asks for, in the API's CSV layout, so every parser reads them unchanged.
"""
import csv
import io
import re
import zipfile
from urllib.parse import parse_qs, urlsplit

HOST = 'stats.bis.org'
KEEP = ('TIME_PERIOD', 'OBS_VALUE', 'UNIT_MULT', 'OBS_STATUS')


def request(url):
    """(dataset, key, first year) of an API address, or None when the bulk file cannot answer it."""
    u = urlsplit(url)
    if u.netloc != HOST:
        return None
    parts = [p for p in u.path.split('/') if p]
    query = parse_qs(u.query)
    if parts[:5] == ['api', 'v2', 'data', 'dataflow', 'BIS'] and len(parts) == 8:
        flow, key = parts[5], parts[7]
    elif parts[:3] == ['api', 'v1', 'data'] and len(parts) == 5:
        flow, key = parts[3], parts[4]
    else:
        return None
    if set(query) - {'startPeriod', 'format', 'detail'} or query.get('format') != ['csv']:
        return None
    start = query.get('startPeriod', [''])[0]
    if not re.fullmatch(r'WS_[A-Z_]+', flow) or not re.fullmatch(r'(\d{4})?', start):
        return None
    return flow, key, start


def bulk_url(flow):
    return f'https://data.bis.org/static/bulk/{flow}_csv_flat.zip'


def code(text):
    return text.split(':', 1)[0].strip()


def extract(blob, wanted):
    """{(key, start): CSV bytes} for every wanted pair with at least one observation, in one pass over the file."""
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        names = z.namelist()
        if len(names) != 1:
            raise ValueError('BIS bulk file changed its contents')
        with z.open(names[0]) as raw:
            rows = csv.reader(io.TextIOWrapper(raw, encoding='utf-8-sig', newline=''))
            head = [code(h) for h in next(rows)]
            if head[:3] != ['STRUCTURE', 'STRUCTURE_ID', 'ACTION'] or len(set(head)) != len(head):
                raise ValueError('BIS bulk file changed its columns')
            when = head.index('TIME_PERIOD')
            dims = range(3, when)
            keep = [head.index(k) for k in KEEP if k in head]
            value = head.index('OBS_VALUE')
            tests = {}
            for key, start in wanted:
                fields = key.split('.')
                if len(fields) != len(dims):
                    raise ValueError('BIS key does not fit the bulk file')
                tests[key, start] = [set(f.split('+')) if f else None for f in fields]
            out = {}
            hits = {}  # labelled dimensions -> (codes, the requests they answer): each series is matched once
            for r in rows:
                if not r[when] or not r[value]:
                    continue
                series = tuple(r[3:when])
                if series not in hits:
                    codes = [code(v) for v in series]
                    hits[series] = codes, [k for k, t in tests.items()
                                           if all(a is None or c in a for a, c in zip(t, codes))]
                codes, keys = hits[series]
                for k in keys:
                    if r[when][:4] >= k[1]:
                        out.setdefault(k, []).append(codes + [r[when], r[value]] + [code(r[i]) for i in keep[2:]])
    names = [head[i] for i in dims] + [head[i] for i in keep]
    result = {}
    for k, found in out.items():
        found.sort(key=lambda r: r[:len(dims) + 1])
        text = io.StringIO()
        w = csv.writer(text, lineterminator='\n')
        w.writerow(names)
        w.writerows(found)
        result[k] = text.getvalue().encode()
    return result


def fill(out, get):
    """Answer failed API requests from the bulk files. get(url) -> (body, info). Anything not found stays failed."""
    todo = {}
    for k, (_, meta) in out.items():
        if meta.get('http') is None or meta['http'] >= 500:
            want = request(k[1])
            if want and k[0] == 'GET':
                todo.setdefault(want[0], {}).setdefault(want[1:], []).append(k)
    for flow, wanted in todo.items():
        blob, info = get(bulk_url(flow))
        if info.get('http') != 200:
            continue
        try:
            found = extract(blob, wanted)
        except (ValueError, KeyError, IndexError, csv.Error, zipfile.BadZipFile, UnicodeDecodeError):
            continue
        for want, body in found.items():
            for k in wanted[want]:
                out[k] = body, {**info, 'previous_attempts': [out[k][1]]}
    return out
