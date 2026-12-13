"""Check all 102 migrations and both sides of the empty-shard exception offline."""
from collections import Counter
from datetime import UTC, datetime
from urllib.parse import urlsplit

import pytest

from history import catalog, check_investing, diagnostics, engine, extensions, replacements, run, sources
from history.store import pack, unpack

SUNDAY = datetime(2026, 12, 13, 15, tzinfo=UTC)


@pytest.fixture
def cohort(monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("A64_LOCAL_INVESTING_COMPARISON", "1")
    old = {r["id"]: r for r in catalog.universe() if r["feed"] == "investing"}
    current = extensions.universe()
    assert not any("investing" in (r["feed"], r["second_feed"]) or
                   "Investing.com" in (r["source"], r["prefix"], r["second"]) for r in current)
    targets = {r.get("retired_id", r["id"]): r for r in current if r.get("legacy_symbol")}
    assert len(old) == len(targets) == 102 and old.keys() == targets.keys()
    return old, targets


def test_one_active_target_or_explicit_block_per_former_id(cohort):
    old, targets = cohort
    assert len({r["id"] for r in targets.values()}) == len(old)
    assert Counter(s["asset_class"] for s in targets.values()) == {
        "Rates": 92, "Equities": 7, "Commodities": 2, "Vol": 1}
    for key, s in targets.items():
        before = old[key]
        assert {key, before["symbol"]} <= set(s["aliases"].split())
        assert before["symbol"] == s["legacy_symbol"] and "Investing.com" in s["source_note"]
        assert s["asset_class"] == before["asset_class"]
        if key in replacements.ALIASES:
            assert s["id"] == f"CRV_{key[:2]}_GOV_{key[2:]}"
            assert s["unit"] == "%" and s["sub_class"] == "Government curve"
            assert key[:2] not in {"UK", "CH", "DE", "MY"}
        else:
            assert s["id"] == key and s["unit"] == before["unit"]
        if s["feed"] == "source_blocked":
            assert s["convention"] and s["source_note"].startswith(replacements.BLOCKED)
            assert not s["second"] and s["source_url"] == before["source_url"]
        else:
            assert s["source_url"].startswith("https://")
            assert not urlsplit(s["source_url"]).hostname.endswith("investing.com")
            assert bool(s["second_source_url"]) == bool(s["second"])
    assert check_investing.inventory()["total"] == 98
    assert check_investing.inventory(True)["aliases"] == 39
    assert all(targets[k]["feed"] == "source_blocked" for k in ("SOFR3", "MOVE", "AU30Y", "NO2Y"))
    assert targets["HK10Y"]["prefix"] == targets["HK5Y"]["source"]
    assert targets["HK10Y"]["second"] == targets["HK10Y"]["prefix"]


def test_investing_rejected_as_primary_and_ci_comparator(cohort, monkeypatch):
    old, targets = cohort
    ctx = sources.Context([], "1800-01-01", SUNDAY.date().isoformat(), False)
    monkeypatch.setattr(sources, "_investing", lambda *a: pytest.fail("restricted request"))
    with pytest.raises(ValueError, match="No active primary"):
        sources.fetch(ctx, old["DE2Y"], ctx.start, ctx.end)
    with pytest.raises(ValueError, match="local comparison"):
        sources._load(ctx, dict(targets["DE2Y"], second_feed="investing"), "investing",
                      old["DE2Y"]["symbol"], SUNDAY.date(), SUNDAY.date())
    for field in ("GITHUB_ACTIONS", "CI", "RUNNER_ENVIRONMENT"):
        monkeypatch.delenv(field, raising=False)
    assert replacements.local_comparisons()
    local = {spec["id"]: spec for spec in extensions.universe()}
    assert local["DE2Y"]["second_feed"] == "investing"
    assert not any(s["feed"] == "investing" or s["prefix"] == "Investing.com" for s in local.values())
    assert local["CSI300"]["second"] == "Yahoo Finance"
    monkeypatch.delenv("A64_LOCAL_INVESTING_COMPARISON")
    assert not replacements.local_comparisons()


@pytest.mark.parametrize("edit", [
    {"source":"Other"}, {"unit":"%"}, {"rows":1}, {"bytes":1}, {"sha256":"a"*64},
    {"first":"1999-01-01"}, {"last":"1999-01-01"}, {"symbol":"unknown"}, {"prefix_last":"1999-01-01"},
])
def test_empty_retirement_does_not_allow_removing_an_unrelated_or_populated_feed(cohort, edit):
    old, targets = cohort
    prior = engine.blank(old["AU10Y"])
    spec = targets["AU10Y"]
    replacements.reconcile([spec], {"AU10Y":prior})
    with pytest.raises(ValueError):
        replacements.reconcile([spec], {"AU10Y":dict(prior, **edit)})
    with pytest.raises(ValueError):
        replacements.reconcile([dict(spec, aliases="AU10Y")], {"AU10Y":prior})
    with pytest.raises(ValueError):
        replacements.reconcile([targets["MOVE"]], {"MOVE":dict(engine.blank(old["MOVE"]), rows=1)})
    with pytest.raises(ValueError):
        replacements.reconcile([targets["DE5Y"]], {"DE5Y":dict(engine.blank(old["DE5Y"]), rows=1)})


class Memory:
    def __init__(self, records):
        self.index = pack(dict(series=records))
        self.files = {}

    def transfer(self, payload=None, **query):
        if payload is None:
            return self.index
        if "previous" in query:
            self.index = payload
        elif "receipt" in query:
            self.audit = unpack(payload)["series"]
        else:
            self.files[query["id"]] = payload

    def load(self, item):
        return unpack(self.files[item["id"]])


class Synthetic:
    def __init__(self):
        self.requests = []
        self.down = set()

    def prepare(self, *args):
        return self

    def fetch(self, ctx, spec, start, end):
        assert spec["feed"] not in {"investing", "source_blocked"}
        self.requests.append(spec["id"])
        if spec["id"] in self.down:
            raise TimeoutError
        return dict(primary=[[end, None, None, None, len(spec)]])


def test_full_migration_and_append_never_retry_blocked_or_double_count(cohort):
    old, targets = cohort
    initial = [engine.blank(s) for s in old.values()]
    store, provider = Memory(initial), Synthetic()
    specs = list(targets.values())
    result = run.refresh(store, specs, provider, "full", "1-1", SUNDAY, health=True)
    assert result["failed"] == result["stale"] == 0 and result["issues"] == "0"
    excluded = {s["id"] for s in specs if s["feed"] == "source_blocked"}
    assert Counter(provider.requests) == Counter(s["id"] for s in specs if s["id"] not in excluded)
    before = unpack(store.index)["series"]
    assert {s["id"] for s in before if s["status"] == "source_blocked"} == excluded
    assert all(not s["sha256"] and not s["rows"] for s in before if s["id"] in excluded)
    frozen = store.files.copy()
    provider.down = {targets["AU10Y"]["id"], "DE2Y"}
    result = run.refresh(store, specs, provider, "append", "2-1", SUNDAY, health=True)
    assert result["failed"] == 2 and result["issues"] == "2 bundesbank=1 rba=1"
    assert store.files == frozen and excluded.isdisjoint(provider.requests)
    current = unpack(store.index)["series"]
    summary = diagnostics.render_summary(specs, current, store.audit)
    assert "Former Investing series" in summary and "source_blocked" in summary
    assert "2026-" not in summary and "AU10Y" not in summary and "http" not in summary
    assert all(s["status"] == "failed" and s["rows"] for s in current if s["id"] in provider.down)


def test_btp_monthly_deadline_and_swedish_publication_lag(cohort):
    _, targets = cohort
    def grade(key, day, now=SUNDAY):
        spec = targets[key]
        return engine.freshness(dict(engine.blank(spec), last=day), *engine.observation(spec, now))
    assert grade("IT10Y", "2026-10-30")["stale"] == 0
    assert grade("IT10Y", "2026-10-29")["stale"] == 1
    deadline = datetime(2026, 12, 15, 19, tzinfo=UTC)
    assert grade("IT10Y", "2026-10-30", deadline)["stale"] > 0
    assert grade("IT10Y", "2026-11-30", deadline)["stale"] == 0
    assert grade("DE2Y", "2026-12-10")["stale"] == 1
    assert grade("TW5Y", "2026-01-05")["stale"] == 0
    assert grade("FR10Y", "2026-12-10")["stale"] == 0
    assert grade("UK5Y", "2026-12-09")["stale"] == 1


def test_secondary_for_norway_uses_same_tenor_and_percent_units(cohort, monkeypatch):
    from history import country_feed, curves
    _, targets = cohort
    spec = targets["NO10Y"]
    monkeypatch.setattr(curves, "_domestic", lambda *args: {"2026-12-10":len(spec)})
    calls = []
    def points(symbol, start, end):
        calls.append(symbol)
        return [("2026-12-10",len(spec))]
    monkeypatch.setattr(country_feed, "_points", points)
    batch = curves.fetch(None, spec, "2026-12-01", "2026-12-10")
    assert calls == ["NOGVB10Y"] and batch["secondary"] == batch["primary"]
    assert batch["prefix"] == []
