"""History-specific admission to the shared Investing.com transport.

A failed backfill page used to put the host in cooldown, then exhaust most
of the registry without another HTTP request. Preserve the shared transport's
cooldown and bound how long History can wait for the host to recover.
"""
import threading
from urllib.error import HTTPError

from hybrid import transport
from technicals import yield_feed

HOST = "api.investing.com"


class NoObservations(ValueError):
    """The Investing response contained no eligible observation in this window."""
    code = "empty"


class InvestingCooldown(RuntimeError):
    """Host still unavailable after the per-run wait budget."""
    code = "cooldown"


class InvestingBlocked(RuntimeError):
    """Access refused for this instrument or provider on this run."""
    code = "blocked"


class WindowQueue:
    # Two requests in flight at most, including the transport's own retries.
    # Count a cooldown once for all waiting series, not once per worker.
    def __init__(self):
        self.http = transport.SHARED
        self.lock = threading.Lock()
        self.capacity = threading.BoundedSemaphore(2)
        self.next_slot = self.waited_through = 0
        self.remaining = 300
        self.blocked = False
        self.denied = set()
        self.consecutive = set()

    def _cooldown_end(self):
        # Read the A41 schedule under its own lock. Do not clear a cooldown
        # or change how other jobs handle this or any other host.
        with self.http.lock:
            return max(self.http.unavailable.get(HOST, 0), self.http.next.get(HOST, 0))

    def _reserve(self, now, until):
        extra = max(0, until - max(self.waited_through, now))
        if extra > self.remaining:
            raise InvestingCooldown()
        self.remaining -= extra
        self.waited_through = max(until, self.waited_through)

    def _backoff(self, seconds, reason):
        # A long Retry-After can arrive during the transport's *own* retries.
        # Respect the published time without tying up a worker for hours.
        with self.lock:
            now = self.http.clock()
            try:
                self._reserve(now, now + seconds)
            except InvestingCooldown:
                if isinstance(reason, HTTPError):
                    raise reason from None
                raise

    def _admit(self, instrument):
        with self.lock:
            if self.blocked or instrument in self.denied:
                raise InvestingBlocked()
            while True:
                now = self.http.clock()
                until = self._cooldown_end()
                if until > now:
                    self._reserve(now, until)
                pause = max(until, self.next_slot) - now
                if pause <= 0:
                    self.next_slot = now + 1
                    return
                self.http.pause(pause)

    def load(self, root, symbol, code, first, stop):
        instrument = str(code)
        with self.capacity:
            for attempt in range(2):
                self._admit(instrument)
                try:
                    with self.http.on_backoff(self._backoff):
                        rows = yield_feed._load_window(root, symbol, code, first, stop,
                                                       "refresh", refresh=True)
                    with self.lock:
                        self.consecutive.clear()
                    return rows
                except InvestingCooldown:
                    raise
                except (OSError, RuntimeError) as exc:
                    if isinstance(exc, HTTPError) and exc.code in (401, 403):
                        with self.lock:
                            # Refusals can be instrument-specific. Never replay
                            # the ID, even as a comparator. Stop the provider
                            # on authentication failure or three distinct
                            # consecutive refusals after transport retries.
                            self.denied.add(instrument)
                            self.consecutive.add(instrument)
                            self.blocked |= exc.code == 401 or len(self.consecutive) >= 3
                        raise
                    # A normal transport request has already exhausted its own
                    # retries. Replay only a transient host outage, at most once.
                    now = self.http.clock()
                    until = self._cooldown_end()
                    if isinstance(exc, HTTPError) and until - now > self.remaining:
                        raise
                    cooling = until > now
                    if isinstance(exc, RuntimeError) and cooling and attempt:
                        raise InvestingCooldown() from exc
                    if attempt or not cooling:
                        raise
