"""Generated indexes and a full offline run of both publishers and the watchdog."""
import json
import runpy
from datetime import UTC, datetime, timedelta

import numpy as np

from history import coverage as c
from history.engine import freshness, observation
from history.release_clock import BOE_LAST
from history.run import refresh
from history.store import unpack
from scripts import desk_health as h
from seasonality import build

SEED = 20261217
T = datetime.strptime(str(SEED), "%Y%m%d").replace(hour=23, tzinfo=UTC) - timedelta(weeks=156)
DAY = T.date().isoformat()


def stamp(minutes):
    return (T + timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")


def row(i, stale=0, failed=False, **custom):
    data = dict(id=f"generate-{i}", symbol="fixture", unit="bp", calendar="FX", cadence="daily",
                source="US Treasury", expected=DAY, normal_lag=0, stale=stale)
    if failed:
        data["failure_code"] = "empty"
    return dict(data, **custom)


def index(*rows, m=0):
    return dict(series=list(rows), generated=stamp(m), asof=DAY, failed_count=sum("failure_code" in r for r in rows),
                stale_count=sum(r["stale"] > 0 for r in rows))


def test_equal_counts_hidden_churn_prints_and_overlapping_failures():
    tape = dict(source="DTCC SDR 5Y median", cadence="print", raw_lag=300)
    a = index(row(1, 1), row(2), row(3, 1, True), row(4, **tape))
    b = index(row(4, failed=True, **tape), row(3, 1), row(2, 1), row(1), m=1)
    doc = c.compare(a, b)
    assert doc["sources"] == {"treasury": [2, 2, 1], "dtcc_swaps": [0, 1, 0]}
    assert (doc["affected"], doc["before"]) == (3, 2)
    assert c.valid(doc, T + timedelta(minutes=2))
    assert c.compare(a, dict(b, asof=""))["state"] == "window"
    assert c.compare(a, dict(b, series=b["series"][:-1] + [row(5)]))["state"] == "universe"
    for bad in [dict(doc, extra="identifier"), dict(doc, n=2), dict(doc, prior=doc["at"]),
                dict(doc, before=True), dict(doc, sources={"secret": [2, 3, 1]}),
                dict(doc, sources={"treasury": [2, 3, 5]})]:
        assert not c.valid(bad, T + timedelta(minutes=2))
    assert not c.valid(doc, T)


def test_announced_pause_and_intraday_deadline():
    # Both raw sessions advance but the next BoE delivery is on hold.
    def curve(days):
        now = datetime.combine(BOE_LAST + timedelta(days=days), T.time(), tzinfo=UTC)
        spec = row(1, source="Bank of England", asset_class="Rates", calendar="GBP",
                   last=(BOE_LAST - timedelta(days=1)).isoformat())
        return freshness(spec, *observation(spec, now), now=now)
    a, b = curve(3), curve(4)
    assert a["expected"] != b["expected"] and a["raw_lag"] < b["raw_lag"]
    assert a["stale"] == b["stale"] == 0 and c._due(a) == c._due(b)
    prev = index(a, row(2, 1))
    assert c.compare(prev, index(b, row(2), m=1))["sources"] == {"treasury": [1, 0, 0]}
    b["release"]["due"] = b["expected"]
    now = c.compare(prev, index(b, row(2), m=1))
    assert now["sources"] == {"treasury": [1, 0, 0], "boe": [0, 0, None]}


def test_scan_cannot_claim_the_next_ny_close():
    doc = c.compare(index(row(1)), index(row(1), m=1))
    for weeks, hour in [(0, 22), (26, 21)]:
        close = (T - timedelta(weeks=weeks)).replace(hour=hour)
        def at(m):
            return (close + timedelta(minutes=m)).isoformat().replace("+00:00", "Z")
        pair = dict(doc, asof=close.date().isoformat(), prior=at(0), at=at(1))
        assert c.valid(pair, T)
        assert not c.valid(dict(pair, prior=at(-1)), T)
        assert not c.valid(dict(pair, prior=at(-2), at=at(-1)), T)


def test_short_history_deduplicates_and_excludes_untrusted_documents():
    prev = {}
    for i in range(1, 9):
        current = c.compare(index(row(1, 1), m=i-1), index(row(1), m=i))
        tab = dict(branch="history", coverage=current)
        c.remember(tab, prev, T + timedelta(minutes=i))
        prev = dict(checked_utc=stamp(i), tabs=[tab])
    assert [x["at"] for x in tab["previous_windows"]] == [stamp(i) for i in [7, 6, 5]]
    retry = dict(branch="history", coverage=current)
    c.remember(retry, prev, T + timedelta(minutes=9))
    assert tab == retry
    current["private"] = "fixture"
    missing = {}
    c.remember(missing, prev, T + timedelta(minutes=9))
    assert "coverage" not in missing and "private" not in json.dumps(missing)


def test_acceptance_to_watchdog_exact_attempt_and_optional_failure(monkeypatch, tmp_path):
    fixtures = runpy.run_path("tests/test_history_engine.py")
    store = fixtures["Memory"]()
    specs = [dict(fixtures["spec"](i), source="US Treasury") for i in range(3)]
    rng = np.random.default_rng(SEED)
    days = np.arange(np.datetime64(DAY) - 1500, np.datetime64(DAY) + 1)
    bars = [[str(d), x, x, x, x] for d, x in zip(days[np.is_busday(days)], rng.uniform(80, 90, days.size))]

    class Provider:
        def prepare(self, *args):
            return self

        def fetch(self, _, entry, start, end):
            if entry["symbol"] in self.down:
                raise TimeoutError("never copy me")
            return dict(primary=bars, secondary=[], prefix=[], rolls=[])

    class Clock(datetime):
        @classmethod
        def now(cls, tz):
            return (T + timedelta(minutes=16)).astimezone(tz)

    monkeypatch.setattr(build, "datetime", Clock)
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "1")
    provider = Provider()
    for i, outage in enumerate([[], ["0", "2"], ["1", "2"]]):
        monkeypatch.setenv("GITHUB_RUN_ID", str(i+1))
        provider.down = outage
        summary = refresh(store, specs, provider, "append", f"{i+1}-1", T + timedelta(minutes=i*5), health=True)
    assert summary["issues"] == "2 treasury=2"
    latest = unpack(store.index)
    source = latest["series"][0]
    data = store.load(source)
    out = tmp_path / "seasonality"
    build.build(latest, [(source, data["d"], data["c"])], out)
    meta = json.loads((out / "meta.json").read_text())
    receipt = meta["history_coverage"]
    assert receipt["sources"] == {"treasury": [2, 2, 1]}
    assert "LAB" not in json.dumps(receipt) and "never" not in json.dumps(receipt)
    run = dict(id=3, run_attempt=1, run_started_at=stamp(8), updated_at=stamp(17), status="completed",
               head_branch="main", event="workflow_dispatch", conclusion="success")
    labels = [f"History {DAY} total=3 stale=0 failed=2", "History issues=" + summary["issues"]]
    job = dict(run_id=3, run_attempt=1, conclusion="success", steps=[
        dict(name=label, conclusion="success", completed_at=stamp(15)) for label in labels])

    def read(url, *args):
        if url.endswith("/seasonality-data/meta.json"):
            return meta
        if "workflows/history.yml/runs?" in url:
            return {"workflow_runs": [run]}
        if url.endswith("/runs/3/jobs?filter=latest"):
            return {"jobs": [job]}
        raise OSError

    monkeypatch.setattr(h, "remote", lambda *args: None)
    monkeypatch.setattr(h, "get", read)
    now = T + timedelta(minutes=20)
    report = h.check(now)
    tab = next(r for r in report["tabs"] if r["branch"] == "history")
    assert tab["coverage"] == receipt and tab["accepted_utc"] == stamp(15)
    assert tab["status"] == "warn" and tab["repair"] is None
    outage = dict(as_of=None)
    c.remember(outage, report, now)
    assert outage["last_accepted"] == dict(as_of=DAY, accepted_utc=stamp(15))
    assert outage["as_of"] is None and "coverage" not in outage
    for wrong in [dict(meta, history_run="3-2"), dict(meta, generated=stamp(11)),
                  dict(meta, history_coverage=dict(receipt, sources={"ecb": [2, 2, 1]})),
                  dict(meta, history_coverage=dict(receipt, affected=1)), None]:
        result = h.history_tab(None, h.expected_session(now), now, wrong)
        assert "coverage" not in result and result["affected"] == 2
    del meta["history_coverage"]
    path = tmp_path / "history-coverage-3-1.json"
    path.write_text(json.dumps(dict(receipt, symbol="identifier")))
    c.attach(meta, latest)
    assert "history_coverage" not in meta
