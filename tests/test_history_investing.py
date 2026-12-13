"""Cold history reads, shared-host outage containment and count-only checks."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from io import BytesIO
import json
import threading
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import pytest

from history import catalog, engine, investing, sources
from hybrid import transport

NOW = datetime(2026, 12, 13, tzinfo=UTC)


class Clock:
    def __init__(self):
        self.value = 0
        self.lock = threading.Lock()

    def now(self):
        with self.lock:
            return self.value

    def sleep(self, seconds):
        with self.lock:
            self.value += seconds


def fake_http(monkeypatch, statuses=(), empty=False):
    clock = Clock()
    attempts = []
    guard = threading.Lock()

    def opener(req, timeout):
        parsed = urlsplit(req.full_url)
        assert parsed.hostname == investing.HOST
        q = parse_qs(parsed.query)
        with guard:
            n = len(attempts)
            attempts.append((clock.now(), q["end-date"][0]))
        if n < len(statuses):
            raise HTTPError(req.full_url, statuses[n], "private diagnostics", {}, None)
        # Older windows are deliberately empty, not synthetic carry-forward.
        current = q["end-date"][0] == "2026-12-11"
        point = dict(rowDateTimestamp=q["end-date"][0], last_closeRaw=1.25)
        return BytesIO(json.dumps({"data": [point] if current and not empty else [],
                                   "summary": {}}).encode())

    monkeypatch.setattr(transport, "SHARED", transport.Transport(opener, clock.now, clock.sleep))
    return attempts


def cohort(include_other=False):
    groups = {("Rates", "Government"), ("Equities", "Index")}
    return [s for s in catalog.universe() if s["feed"] == "investing"
            and (include_other or (s["asset_class"], s["sub_class"]) in groups)]


def check(specs, now, full):
    cutoffs = [engine.observation(s, now)[0] for s in specs]
    start = "1800-01-01" if full else (date.fromisoformat(max(cutoffs)) - timedelta(days=35)).isoformat()
    ctx = sources.prepare(specs, start, max(cutoffs), full)

    def run(pair):
        spec, end = pair
        try:
            # Test the optional comparator in isolation with fake_http.
            observations = sources._investing(spec, spec["symbol"], date.fromisoformat(start),
                                               date.fromisoformat(end), ctx.investing)
            if not observations:
                return "empty"
            _, data, _ = engine.merge(spec, None, dict(primary=observations), end, full)
            return "fetched" if data["d"] else "empty"
        except investing.InvestingBlocked:
            return "refused"
        except investing.InvestingCooldown:
            return "cooldown"
        except HTTPError as e:
            return f"http_{e.code}"
        except OSError:
            return "network"
        except (ValueError, TypeError, KeyError):
            return "invalid"
        except Exception:
            return "other"

    with ThreadPoolExecutor(max_workers=8) as workers:
        result = Counter(workers.map(run, zip(specs, cutoffs)))
    return {"total": len(specs), "failed": len(specs) - result["fetched"], "fetched": 0, **result}


def test_full_after_a_host_outage_recovers_all_primaries(monkeypatch, capsys):
    specs = cohort()
    assert len(specs) == 98 and len(cohort(True)) == 102
    assert sum(s["sub_class"] == "Government" for s in specs) == 91
    attempts = fake_http(monkeypatch, [503, 503, 503])
    result = check(specs, NOW, True)
    assert result == dict(total=98, failed=0, fetched=98)
    assert len(attempts) == 2 * len(specs) + 3
    assert capsys.readouterr().out == ""


def test_backoff_is_honoured_across_workers(monkeypatch):
    attempts = fake_http(monkeypatch, [429, 429, 429])
    spec = cohort()[:1]
    assert check(spec, NOW, False)["fetched"] == 1
    assert attempts[3][0] - attempts[2][0] >= 60


def test_host_outage_budget_does_not_override_long_retry_after(monkeypatch):
    attempts = fake_http(monkeypatch)
    transport.SHARED.unavailable[investing.HOST] = 3600
    result = check(cohort()[:4], NOW, False)
    assert result["cooldown"] == result["failed"] == 4
    assert not attempts


def test_refusal_stops_new_requests_and_discloses_only_counts(monkeypatch, capsys):
    attempts = fake_http(monkeypatch, [401]*4)
    s = cohort()[:1]
    queue = investing.WindowQueue()
    with pytest.raises(HTTPError):
        sources._investing(s[0], s[0]["symbol"], NOW.date(), NOW.date(), queue)
    with pytest.raises(investing.InvestingBlocked):
        sources._investing(s[0], s[0]["symbol"], NOW.date(), NOW.date(), queue)
    assert len(attempts) == 1
    assert check(s, NOW, False)["http_401"] == 1
    assert capsys.readouterr().out == ""


def test_empty_is_not_a_fetch_or_an_instrument_substitution(monkeypatch):
    fake_http(monkeypatch, empty=True)
    result = check(cohort()[:1], NOW, True)
    assert result == {"total": 1, "failed": 1, "empty": 1, "fetched": 0}


def test_isolated_403_does_not_poison_unrelated_instruments(monkeypatch, tmp_path):
    attempts = fake_http(monkeypatch, [403]*3)
    queue = investing.WindowQueue()
    def window(code):
        return queue.load(tmp_path, "test", code, NOW.date(), NOW.date())
    with pytest.raises(HTTPError) as denial:
        window("1")
    assert denial.value.code == 403
    with pytest.raises(investing.InvestingBlocked):
        window(1)
    assert len(attempts) == 3
    window("2")
    assert len(attempts) == 4 and not queue.consecutive


def test_multiple_403s_stop_provider_after_bounded_distinct_ids(monkeypatch, tmp_path):
    attempts = fake_http(monkeypatch, [403]*30)
    queue = investing.WindowQueue()
    for code in ("1", "2", "3"):
        with pytest.raises(HTTPError):
            queue.load(tmp_path, "test", code, NOW.date(), NOW.date())
    with pytest.raises(investing.InvestingBlocked):
        queue.load(tmp_path, "test", "4", NOW.date(), NOW.date())
    assert len(attempts) == 9


def test_long_retry_after_on_first_request_leaves_other_threads_free(monkeypatch, tmp_path):
    fake_http(monkeypatch)
    calls = []
    def fail(req, timeout):
        calls.append(1)
        raise HTTPError(req.full_url, 429, "private", {"Retry-After": "3600"}, None)
    transport.SHARED.opener = fail
    queue = investing.WindowQueue()
    with pytest.raises(HTTPError) as refusal:
        queue.load(tmp_path, "test", 1, NOW.date(), NOW.date())
    assert refusal.value.code == 429
    with pytest.raises(investing.InvestingCooldown):
        queue.load(tmp_path, "test", 2, NOW.date(), NOW.date())
    assert len(calls) == 1 and transport.SHARED.clock() == 0
    assert transport.SHARED.next[investing.HOST] == 3600
    # Leaving the Investing context must remove its budget from this worker.
    transport.SHARED.pause(301)
    assert transport.SHARED.clock() == 301
