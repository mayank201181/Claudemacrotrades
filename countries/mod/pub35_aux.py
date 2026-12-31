"""Anonymous secondary national HTTP legs for a release containing multiple files or a form.
A35_AUX_CAPTURE optionally journals response bytes and metadata. An explicit replay raises on a cache miss.
"""
import hashlib
import json
import os
import threading
import time
from datetime import datetime, timezone
from http.cookiejar import DefaultCookiePolicy
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests

class RejectCookies(DefaultCookiePolicy):
    def set_ok(self, cookie, request):
        return False
    def return_ok(self, cookie, request):
        return False

_location = None
_replay = False
_lock = threading.Lock()
_locks = {}
_recent = {}
_silent={}  # hosts that let every attempt of a request time out in this run

def configure(directory=None, replay=False):
    global _location, _replay
    _location = Path(directory) if directory is not None else None
    _replay = replay
    with _lock:
        _recent.clear()

def request(method,url,*,headers=None,data=None,json_body=None,use_requests_default_ua=False,form=None):
    """form reads a posted form's page into (address, fields), so that a refused post can be filled in again."""
    method=method.upper()
    if method not in ('GET','POST') or urlsplit(url).scheme not in ('http','https'):
        raise ValueError('Expected an HTTP GET or a public data form POST')
    hdr={k:v for k,v in (headers or {}).items() if k.lower() not in ('user-agent','cookie','authorization','referer')}
    spec=dict(method=method,url=url,headers=hdr,form=data,json_body=json_body)
    if use_requests_default_ua:
        spec["user_agent"]=requests.utils.default_user_agent()
    key=hashlib.sha256(json.dumps(spec,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    directory=_location if _location is not None else (Path(os.environ['A35_AUX_CAPTURE']) if os.environ.get('A35_AUX_CAPTURE') else None)
    context=(str(directory),key)
    with _lock:
        gate=_locks.setdefault(context,threading.Lock())
    with gate:
        if directory is not None:
            receipt=directory/(key+'.json')
            if receipt.exists():
                meta=json.loads(receipt.read_text())
                if meta.get('error'):raise RuntimeError(meta['error'])
                b=(directory/(meta['sha256']+'.body')).read_bytes()
                if hashlib.sha256(b).hexdigest()!=meta['sha256']:raise ValueError('Damaged national response')
                return b
            if _replay:raise FileNotFoundError('Uncaptured auxiliary request '+key+' '+url)
            directory.mkdir(parents=True,exist_ok=True)
        elif context in _recent:
            t,b=_recent[context]
            if time.monotonic()-t<60:return b
        host=urlsplit(url).netloc
        # Lines are parsed one after another: a host that stopped answering would otherwise use up the job's time limit.
        if _silent.get(host,0)>=2:raise requests.Timeout(host+' did not answer earlier in this run')
        meta=dict(request=spec,started_utc=datetime.now(timezone.utc).isoformat(),redirects=[])
        try:
            with requests.Session() as sess:
                sess.cookies.set_policy(RejectCookies());sess.headers.update({'User-Agent':spec.get('user_agent','country-dashboard/2.0')})
                dest=url;verb=method;error_pages=0
                for _ in range(8):
                    # India's statistics gateway refuses most valid requests at random (HTTP 400, 3 in 4 on 31 Dec 2026).
                    random_400=urlsplit(dest).netloc=='api.mospi.gov.in'
                    attempt=refused=0
                    while True:
                        started=datetime.now(timezone.utc).isoformat()
                        try:
                            res=sess.request(verb,dest,headers=hdr,data=data if verb==method else None,json=json_body if verb==method else None,timeout=(8,30),allow_redirects=False)
                            refusal=random_400 and res.status_code==400 and refused<15
                            if not refusal and (res.status_code not in (408,429,500,502,503,504) or attempt==2):break
                            digest=hashlib.sha256(res.content).hexdigest()
                            if directory is not None:(directory/(digest+'.body')).write_bytes(res.content)
                            meta.setdefault('previous_attempts',[]).append(dict(url=dest,status=res.status_code,sha256=digest,started_utc=started))
                            if refusal:
                                refused+=1;time.sleep(1);continue
                        except (requests.Timeout, requests.ConnectionError) as exc:
                            if attempt==2:
                                if isinstance(exc,requests.Timeout) or 'timed out' in str(exc):_silent[urlsplit(dest).netloc]=_silent.get(urlsplit(dest).netloc,0)+1
                                raise
                            meta.setdefault('previous_attempts',[]).append(dict(url=dest,error=str(exc),started_utc=started))
                        time.sleep(2**attempt);attempt+=1
                    if not res.is_redirect:break
                    dest=urljoin(res.url,res.headers['Location'])
                    if 'aspxerrorpath=' in dest:
                        # ASP.NET answers a failed form with a 302 to its error page. The Bank of Thailand has several
                        # servers, and one refuses a form that another handed out: read the form again and post it on
                        # the same connection.
                        error_pages+=1
                        if error_pages>3:raise ValueError('Publisher returned its error page')
                        meta.setdefault('previous_attempts',[]).append(dict(url=dest,status=res.status_code,started_utc=started))
                        time.sleep(1);dest=url;verb=method
                        if form and method=='POST':
                            page=sess.get(url,headers=hdr,timeout=(8,30));page.raise_for_status()
                            dest,data=form(page.content)
                            if urlsplit(dest).netloc!=urlsplit(url).netloc:raise ValueError('Unexpected form destination')
                        continue
                    if urlsplit(dest).scheme not in ('http','https'):raise ValueError('Invalid release redirect')
                    meta['redirects'].append((res.status_code,dest))
                    if res.status_code==303 or (res.status_code in (301,302) and verb=='POST'):verb='GET'
                else:raise ValueError('Too many redirects')
                b=res.content;digest=hashlib.sha256(b).hexdigest();meta.update(status=res.status_code,final_url=res.url,sha256=digest)
                if directory is not None:(directory/(digest+'.body')).write_bytes(b)
                res.raise_for_status()
            _recent[context]=(time.monotonic(),b)
            return b
        except Exception as err:
            meta['error']=str(err);raise
        finally:
            if directory is not None:
                meta['completed_utc']=datetime.now(timezone.utc).isoformat()
                tmp=receipt.with_suffix('.tmp');tmp.write_text(json.dumps(meta,ensure_ascii=False));tmp.replace(receipt)
