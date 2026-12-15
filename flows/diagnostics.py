"""Only fixed labels, HTTP status codes and bounded counts may reach Actions."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit


HOSTS = {'www.am-one.co.jp':'amone', 'www.amova-am.com':'amova',
         'www.smd-am.co.jp':'smdam', 'www.ssga.com':'ssga', 'www.am.mufg.jp':'mufg'}
ISSUERS = frozenset(HOSTS.values())
CODES = frozenset("""
    ok startup fx_metadata fx_index_source fx_index_bars fx_calendar fx_source fx_bars
    fx_history_short register private_store previous_receipt source_policy source_transport
    source_parse source_required aggregate aggregate_coverage coverage_fx coverage_lost
    history_lost release_fetch audit_json audit_schema audit_coverage audit_http audit_origins
    audit_series audit_accounting output release unknown
""".split())


class Fault(ValueError):
    def __init__(self, code):
        self.code = safe_code(code)
        super().__init__(self.code)


def safe_code(code):
    if isinstance(code, str) and (code in CODES or re.fullmatch('source_http_[1-5][0-9]{2}', code)):
        return code
    return 'unknown'


@contextmanager
def stage(code):
    try:
        yield
    except Fault:
        raise
    except Exception:
        raise Fault(code) from None


def issuer(url):
    return HOSTS[urlsplit(url).netloc]


def empty():
    return {name: {'policy': {}, 'files': {}} for name in sorted(ISSUERS)}


def validate_counts(counts):
    """Validate again outside the collector before printing any diagnostic."""
    if type(counts) is not dict or set(counts) != ISSUERS:
        raise Fault('audit_http')
    for pair in counts.values():
        if type(pair) is not dict or set(pair) != {'policy','files'}:
            raise Fault('audit_http')
        for key, bucket in pair.items():
            if type(bucket) is not dict or any(
                    not isinstance(k, str) or not re.fullmatch('[1-5][0-9]{2}', k)
                    or type(v) is not int or not 1 <= v <= 500 for k,v in bucket.items()):
                raise Fault('audit_http')
            if sum(bucket.values()) > (1 if key == 'policy' else 500):
                raise Fault('audit_http')


# Process-local counters for a single, sequential collection.
counts = empty()


def record(host, kind, status):
    if host in HOSTS and type(status) is int and 100 <= status < 600:
        bucket = counts[HOSTS[host]][kind]
        key = str(status)
        bucket[key] = bucket.get(key, 0) + 1


def guarded(fn, fallback):
    """Run with stdout/stderr suppressed by the workflow, including import failures."""
    code = None
    try:
        fn()
    except Fault as exc:
        code = safe_code(exc.code)
        raise
    except Exception:
        code = fallback
        raise
    finally:
        if os.environ.get('FLOWS_SAFE'):
            Path(os.environ['FLOWS_SAFE']).write_text(json.dumps({'code':code, 'http':counts}))


def render(path, fallback):
    """No raw file content, exception text, source labels or request paths."""
    try:
        if path.stat().st_size > 8192:
            raise Fault('unknown')
        note = json.loads(path.read_bytes())
        validate_counts(note['http'])
        parts = [safe_code(note['code'] or fallback)]
        for name, pair in sorted(note['http'].items()):
            for kind, bucket in sorted(pair.items()):
                for status, count in sorted(bucket.items()):
                    parts.append(f'{name}_{kind}_{status}={count}')
        return ' '.join(parts)
    except Exception:
        return safe_code(fallback)


if __name__ == '__main__':
    print(render(Path(os.environ['FLOWS_SAFE']), sys.argv[1]))
