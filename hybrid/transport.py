"""Shared keyless HTTP scheduler. Limits apply across all feed adapters in the job."""
from __future__ import annotations
import email.utils
import http.client
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timezone

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/130.0.0.0 Safari/537.36"
# FRED's CSV endpoint stalls or drops any browser User-Agent but answers the plain requests default at once
# (countries/fetch_all.py, 28 Nov 2026; first Hybrid run 2 Dec 2026 lost all 64 FX series to it).
PLAIN_UA_HOSTS = {"fred.stlouisfed.org": "python-requests/2.32.3", "alfred.stlouisfed.org": "python-requests/2.32.3",
                  # EIA answers 403 to browser User-Agents and serves the plain default (23 Dec 2026).
                  "www.eia.gov": "python-requests/2.32.3",
                  # Yahoo answers 429 to full browser UAs from cloud IPs but serves a bare one (2 Dec 2026).
                  "query1.finance.yahoo.com": "Mozilla/5.0", "query2.finance.yahoo.com": "Mozilla/5.0"}


class Transport:
    def __init__(self, opener=None, monotonic=None, sleep=None):
        self.opener = opener or urllib.request.urlopen
        self.clock = monotonic or time.monotonic
        self.sleep = sleep or time.sleep
        self.lock = threading.Lock()
        self.hosts = {}
        self.next = {}
        self.unavailable = {}
        self.deadline = None
        self._local = threading.local()

    @contextmanager
    def on_backoff(self, check):
        """Permit a caller to bound internal waits in this thread only."""
        previous = getattr(self._local, "check", None)
        self._local.check = check
        try:
            yield
        finally:
            self._local.check = previous

    def remaining(self):
        return float("inf") if self.deadline is None else self.deadline - self.clock()

    def pause(self, seconds, reason=None):
        if seconds >= self.remaining():
            raise TimeoutError("HTTP retry exceeds refresh deadline")
        if seconds > 0:
            check = getattr(self._local, "check", None)
            if check:
                check(seconds, reason)
            self.sleep(seconds)

    def slot(self, group):
        while True:
            with self.lock:
                now = self.clock()
                wait = self.next.get(group, now) - now
                if wait <= 0:
                    if group == "yahoo-finance":
                        self.next[group] = now + 2
                    return
            self.pause(wait)

    def fetch(self, url, *, headers=None, timeout=60):
        host = urllib.parse.urlsplit(url).hostname
        group = "yahoo-finance" if host and host.endswith(".finance.yahoo.com") else host
        with self.lock:
            seats = self.hosts.setdefault(host, threading.BoundedSemaphore(2))
        request = urllib.request.Request(url, headers={"User-Agent": PLAIN_UA_HOSTS.get(host, UA), **(headers or {})})
        for attempt in range(3):
            reason = None
            budget = self.remaining()
            if budget <= 0 or not seats.acquire(timeout=min(budget, threading.TIMEOUT_MAX)):
                raise TimeoutError("HTTP refresh deadline")
            try:
                with self.lock:
                    cooldown=self.unavailable.get(group,0)-self.clock()
                if cooldown>0:
                    raise RuntimeError(f"{host} cooling down after repeated source failures ({cooldown:.0f}s)")
                self.slot(group)
                budget = self.remaining()
                if budget <= 0:
                    raise TimeoutError("HTTP refresh deadline")
                with self.opener(request, timeout=min(timeout, budget)) as response:
                    return response.read()
            except urllib.error.HTTPError as exc:
                reason = exc
                retry = exc.code in (403,408,425,429,500,502,503,504)
                after = exc.headers and exc.headers.get("Retry-After")
                delay = max(2**attempt, retry_seconds(after))
                if after or exc.code == 429:
                    with self.lock:
                        self.next[group] = max(self.next.get(group,0), self.clock()+delay)
                if not retry or attempt == 2:
                    if exc.code in (429,503,504):
                        with self.lock:self.unavailable[group]=self.clock()+max(60,delay)
                    raise
            except (OSError, http.client.HTTPException) as exc:
                if attempt == 2:
                    with self.lock:self.unavailable[group]=self.clock()+90
                    if isinstance(exc, http.client.HTTPException):
                        # IncompleteRead and malformed HTTP responses do not
                        # necessarily inherit OSError. All feed adapters need
                        # the same failure signal before choosing a backup.
                        raise OSError(f"{host} returned an incomplete or invalid HTTP response "
                                      f"after 3 attempts ({type(exc).__name__})") from exc
                    raise
                delay = 2**attempt
            finally:
                seats.release()
            self.pause(delay, reason)


def retry_seconds(value):
    if not value:
        return 0
    try:
        return max(0,float(value))
    except ValueError:
        try:
            timestamp = email.utils.parsedate_to_datetime(value)
            return max(0,(timestamp - datetime.now(timezone.utc)).total_seconds())
        except (ValueError, TypeError, OverflowError):
            return 0


SHARED = Transport()


# FRED's graph CSV answers HTTP 403 to GitHub's runners and often to cloud addresses since 18-19 Dec 2026 (21:16-00:52
# UTC); ALFRED, the St. Louis Fed's own vintage service, serves the same series' current vintage from the same address.
# A single-series fredgraph URL is asked again there; the header "observation_date,ID_YYYYMMDD" becomes
# "observation_date,ID" so the parsers see FRED's layout. Anything else in the answer is refused.
def alfred_url(url):
    from urllib.parse import urlsplit, parse_qs, urlunsplit
    p = urlsplit(url)
    ids = parse_qs(p.query).get("id") or [""]
    if p.netloc != "fred.stlouisfed.org" or p.path != "/graph/fredgraph.csv" or not re.fullmatch(r"[A-Za-z0-9_]+", ids[0]):
        return None
    return urlunsplit((p.scheme, "alfred.stlouisfed.org", "/graph/alfredgraph.csv", p.query, ""))


def alfred_body(body, url):
    from urllib.parse import urlsplit, parse_qs
    sid = parse_qs(urlsplit(url).query)["id"][0]
    head, _, rest = body.removeprefix(b"\xef\xbb\xbf").partition(b"\n")
    if not re.fullmatch(b"observation_date," + re.escape(sid.encode()) + rb"_\d{8}\r?", head):
        return None
    return b"observation_date," + sid.encode() + b"\n" + rest


def get_bytes(url, *, headers=None, timeout=60):
    try:
        return SHARED.fetch(url, headers=headers, timeout=timeout)
    except urllib.error.HTTPError as exc:
        backup = alfred_url(url) if exc.code == 403 else None
        if not backup:
            raise
        body = alfred_body(SHARED.fetch(backup, headers=headers, timeout=timeout), url)
        if body is None:
            raise
        return body
