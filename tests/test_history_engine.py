"""Offline, seeded History checks. Generate observations only in memory."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
import random
import runpy
from types import SimpleNamespace

import pandas as pd
import pytest

from history import run
from history.engine import as_rows, compare, freshness, merge, schedule
from history.run import refresh
from history.store import digest, pack, unpack
from technicals.chart_archive import private_dir

NOW = datetime(2026, 12, 13, 11, tzinfo=UTC)
SEED = 20261213
CLASSES = ("FX", "Rates", "Commodities", "Equities", "Vol")


def spec(i):
    return dict(id="LAB" + str(i), name="Lab", aliases="generated", asset_class=CLASSES[i % 5],
                sub_class="test", region="Lab", unit="bp" if i % 5 == 1 else "price",
                bar_type="ohlc", source="generated", symbol=str(i), second="generated check",
                convention="independent offset", calendar="FX", roll_note="", licence="fixture", prefix="archive")


def bar(i, day, revision=0):
    x = 100 + random.Random(f"{SEED}/{i}/{day}").randrange(-200, 200) / 32 + revision
    return [day, x-1, x+1, x-2, x]


def feeds(i, dates, revision=0):
    rows = [bar(i, d, revision) for d in dates]
    check = [[r[0], None, None, None, r[-1] + .005] for r in rows]
    return dict(primary=rows, secondary=check, prefix=[], rolls=[])


def test_seeded_five_classes_six_decades_and_ten_boundaries():
    randomizer = random.Random(SEED)
    for i in range(30):
        stamp = date(1974 + 10 * (i // 5), 2, randomizer.randrange(5, 22))
        days = [(stamp + timedelta(days=k)).isoformat() for k in range(-4, 5)]
        batch = feeds(i, days)
        if i < 10:
            batch["prefix"] = batch["primary"]
            batch["primary"] = batch["primary"][4:]
        batch["rolls"] = [days[-2]]
        meta, shard, audit = merge(spec(i), None, batch, days[-1], True)
        stored = unpack(pack(shard))
        assert stored["rolls"] == [days[-2]] and audit["mismatches"] == 0
        day = randomizer.choice(days[4:])
        rows = as_rows(stored)
        assert list(rows[day]) == bar(i, day)
        assert compare(spec(i), {day: rows[day]}, {day: feeds(i, [day])["secondary"][0]})["mismatches"] == 0
        if i < 10:
            assert meta["splice"] == days[4] and rows[days[3]][1:4] == (None,) * 3
            for k in (3, 4, 5):
                key = days[k]
                assert rows[key][-1] == bar(i, key)[-1]
                assert compare(spec(i), {key: rows[key]}, {key: batch["secondary"][k]})["mismatches"] == 0


@pytest.mark.parametrize("i,limit", [(0,.1), (1,2), (2,.25), (3,.25), (4,.25)])
def test_tolerances_and_no_replacement(i, limit):
    k = "2026-12-11"
    b = feeds(i, [k])
    b["primary"][0][1:] = [None, None, None, 100]
    for offset, expected in ((limit, "ok"), (limit+.001, "mismatch")):
        b["secondary"][0][-1] = 100 + offset
        m, s, a = merge(spec(i), None, b, k)
        assert m["status"] == expected and s["c"][0] == 100
        assert a["dates"] == ([k] if expected == "mismatch" else [])


class Memory:
    def __init__(self):
        self.index = None
        self.files = {}
        self.audit = {}

    def transfer(self, data=None, **params):
        if data is None:
            return self.index
        if "id" in params:
            assert digest(data) == params["sha"]
            self.files[params["sha"]] = data
        elif "receipt" in params:
            self.audit[params["receipt"]] = unpack(data)
        else:
            assert params["previous"] == (digest(self.index) if self.index else "empty")
            assert unpack(data)["run"] in self.audit
            self.index = data

    def load(self, item):
        return unpack(self.files[item["sha256"]])


class Lab:
    changed = False

    def prepare(self, *args):
        return self

    def fetch(self, ctx, entry, start, end):
        i = int(entry["symbol"])
        if self.changed and i == 1:
            raise TimeoutError
        days = [(date.fromisoformat(end) - timedelta(days=k)).isoformat() for k in range(40, -1, -1)]
        return feeds(i, [k for k in days if date.fromisoformat(k).weekday() < 5], int(self.changed))


def test_futures_are_read_last_and_stay_in_their_place(monkeypatch):
    asked = []

    class Provider(Lab):
        def fetch(self, ctx, entry, start, end):
            asked.append(entry["id"])
            return super().fetch(ctx, dict(entry, symbol="0"), start, end)

    monkeypatch.setattr(run, "ThreadPoolExecutor", lambda max_workers: ThreadPoolExecutor(1))
    specs = [dict(spec(0), symbol="ES=F"), spec(1), dict(spec(2), symbol="CL=F"), spec(3)]
    store = Memory()
    refresh(store, specs, Provider(), "full", "1-1", NOW)
    assert asked == ["LAB1", "LAB3", "LAB0", "LAB2"]
    assert [row["id"] for row in unpack(store.index)["series"]] == [s["id"] for s in specs]


def test_ten_revisions_outage_and_active_index():
    store, provider = Memory(), Lab()
    specs = [spec(0), spec(1)]
    refresh(store, specs, provider, "full", "1-1", NOW)
    previous = unpack(store.index)["series"]
    provider.changed = True
    summary = refresh(store, specs, provider, "append", "2-1", NOW)
    current = unpack(store.index)["series"]
    assert summary["failed"] == 1 and current[1]["status"] == "failed" and not current[1]["checked"]
    assert previous[1]["sha256"] == current[1]["sha256"]
    assert store.audit["2-1"]["rows_revised"] == 10 and store.audit["2-1"]["rows_added"] == 0
    d1, d2 = (as_rows(store.load(row)) for row in (previous[0], current[0]))
    assert [d for d in d2 if d2[d] != d1[d]] == sorted(d2)[-10:]
    assert not any(set("dohlc") & set(r) for r in current)
    assert all("primary" not in row and "candles" not in row for row in current)


def test_calendar_cut_and_missed_run():
    def stale(when, last):
        now = datetime.fromisoformat(when + "+00:00")
        expected, future = schedule("XNYS", False, now)
        assert len(future) == 15 and all(datetime.fromisoformat(t) > now for t in future)
        return freshness(dict(last=last, calendar="XNYS"), expected, future)["stale"]
    assert stale("2026-07-05T10:00", "2026-07-02") == 0  # Friday holiday, Sunday
    assert stale("2026-07-06T19:59", "2026-07-02") == 0
    assert stale("2026-07-06T20:01", "2026-07-02") == 1
    assert stale("2026-07-07T21:00", "2026-07-02") == 2
    assert schedule("FX", True, datetime(2026, 12, 11, 21, 59, tzinfo=UTC))[0] == "2026-12-10"


def test_topix_session_waits_for_yahoo_japan_publication():
    # 15:30 JST close is 06:30Z; the daily page lists it minutes later.
    just_after = schedule("XJPX", False, datetime(2026, 12, 14, 6, 35, tzinfo=UTC))
    assert just_after[0] == "2026-12-11"
    assert just_after[1][0] == "2026-12-14T07:15:00Z"
    assert schedule("XJPX", False, datetime(2026, 12, 14, 7, 16, tzinfo=UTC))[0] == "2026-12-14"
    # Other venues and the FX desk cut are unchanged.
    assert schedule("XKRX", False, datetime(2026, 12, 14, 6, 35, tzinfo=UTC))[0] == "2026-12-14"


def test_prior_archive_extends_only_left_and_latest_ten():
    days = [str(date(2026, 10, 1)+timedelta(days=n)) for n in range(30)]
    old_meta, old, _ = merge(spec(0), None, feeds(0, days[3:-2]), days[-1])
    extra = feeds(0, days, 1)
    extra["primary"].pop(-5)
    meta, new, _ = merge(spec(0), old, extra, days[-1], full=True, prior_meta=old_meta)
    assert meta["rows"] == len(days) and new["d"] == days
    assert as_rows(new)[days[-5]] == as_rows(old)[days[-5]]
    assert all(as_rows(new)[k] == as_rows(old)[k] for k in old["d"][:-10])


def test_close_only_prefix_persists_and_no_proxy_append():
    days = [str(date(2026, 10, 1)+timedelta(days=n)) for n in range(16)]
    batch = feeds(0, days)
    batch["prefix"] = batch["primary"]
    batch["primary"] = [r[:1]+[None]*3+r[-1:] for r in batch["primary"][4:]]
    m, old, _ = merge(spec(0), None, batch, days[-1])
    assert m["splice"] == days[4] and m["bar_type"] == "close"
    batch["primary"] = batch["primary"][-10:]
    m2, _, _ = merge(spec(0), old, batch, days[-1], prior_meta=m)
    assert m2["splice"] == m["splice"]
    batch["primary"] = []
    with pytest.raises(ValueError):
        merge(spec(0), old, batch, days[-1])


def test_real_a52_guard_rejects_commit_and_no_repo_output(tmp_path):
    script = Path(__file__).parent / "technicals/a52_publish_guard.py"
    proof = runpy.run_path(str(script))["check"]()
    assert proof["hook_commit_exit"] and proof["head_unchanged"] and not proof["git_remotes"]
    (tmp_path / ".git").write_text("gitdir: fixture")
    with pytest.raises(ValueError):
        private_dir(tmp_path / "archive")


def test_history_source_boundary_and_candle_start_are_distinct():
    days = [str(date(2026, 1, 1)+timedelta(days=n)) for n in range(20)]
    batch = feeds(0, days)
    batch["prefix"] = batch["secondary"]
    batch["primary"] = batch["primary"][2:]
    batch["primary"][0][1:4] = [None]*3
    m, shard, _ = merge(spec(0), None, batch, days[-1])
    assert m["prefix"] == "archive" and m["prefix_last"] == days[1]
    assert m["primary_first"] == days[2]
    assert m["splice"] == days[3]
    item, _, _ = merge(spec(0), shard, feeds(0, days[-10:]), days[-1], prior_meta=m)
    assert item["prefix"] == m["prefix"] and item["splice"] == m["splice"]
    assert item["prefix_last"] == days[1] and item["primary_first"] == days[2]
    assert not merge(spec(0), None, feeds(0, days), days[-1])[0]["prefix"]


def test_primary_url_and_historical_boundaries_survive_append():
    sample = dict(spec(0), source_url="https://example.org/primary", source_note="Daily",
                  prefix_url="https://example.org/archive", prefix_note="Earlier close",
                  second_source_url="https://example.org/comparison", second_source_note="Compare")
    days = [str(date(2020, 1, 1)+timedelta(days=n)) for n in range(28)]
    batch = feeds(0, days)
    batch["prefix"] = batch["secondary"]
    batch["primary"] = batch["primary"][5:]
    m, old, _ = merge(sample, None, batch, days[-1])
    m2, _, _ = merge(sample, old, feeds(0, days[-11:]), days[-1], prior_meta=m)
    assert m2["prefix_last"] == days[4] and m2["primary_first"] == days[5]
    assert all(m2[k] == sample[k] for k in sample if k.endswith(("_note", "_url")))
    m, _, _ = merge(sample, None, feeds(0, days), days[-1])
    assert not m["prefix_last"] and not m["prefix_url"] and not m["prefix_note"]
    assert m["primary_first"] == days[0]


def test_spot_and_points_revise_together_and_discontinued_stops():
    from history.engine import observation
    s = dict(spec(0), id="FWD_EURUSD_1W_T")
    days = [str(date(2020, 1, 1)+timedelta(days=n)) for n in range(20)]
    batch = feeds(0, days)
    batch["spot"] = {day: row[-1] for day,row in zip(days,batch["primary"])}
    m, old, _ = merge(s, None, batch, days[-1])
    batch["spot"] = {day: x+1 for day, x in batch["spot"].items()}
    _, new, a = merge(s, old, batch, days[-1], prior_meta=m)
    assert a["revised"] == 10 and old["spot"][:-10] == new["spot"][:-10]
    assert observation(dict(s, discontinued=days[-1]), NOW) == (days[-1], [])


def test_publish_conflicts_name_ids_and_codes_only():
    from history.run import publish_conflicts
    old = [dict(id="A", last="2026-12-11", first="2000-01-03", rows=5, quarantine=[dict(date="2026-01-02")]),
           dict(id="B", last="2026-12-14", first="2000-01-03", rows=5),
           dict(id="C", last="2026-12-11", first="2000-01-03", rows=5)]
    new = [dict(id="A", last="2026-12-14", first="2000-01-03", rows=6, quarantine=[]),
           dict(id="B", last="2026-12-11", first="2001-01-02", rows=4)]
    assert sorted(publish_conflicts(old, new)) == ["A:quarantine", "B:first", "B:last", "B:rows", "C:missing"]
    assert publish_conflicts(old[:1], [dict(old[0], rows=6, last="2026-12-14")]) == []
    swap = dict(id="S", last="2026-12-14", first="2025-01-02", rows=400, convention="whole day", source="DTCC SDR 5Y median")
    assert publish_conflicts([swap], [dict(swap, rows=380, convention="late trades")]) == []
    assert publish_conflicts([swap], [dict(swap, rows=379, convention="late trades")]) == ["S:rows"]
    assert publish_conflicts([swap], [dict(swap, rows=399)]) == ["S:rows"]
    assert publish_conflicts([dict(swap, source="RBA")], [dict(swap, rows=399, convention="other")]) == ["S:rows"]


def test_a_changed_rule_restates_the_stored_swap_closes_once():
    from history.swap_curves import universe
    spec = dict(next(s for s in universe() if s["id"] == "CRV_US_SWAP_2Y"), feed="swap_curve")
    days = [d for d in pd.bdate_range(end="2026-12-11", periods=40).strftime("%Y-%m-%d") if d != "2026-11-26"]
    cache = Memory()

    def update(convention, closes, mode="append"):
        api = SimpleNamespace(prepare=lambda *a: None, fetch=lambda ctx, s, start, end: dict(
            primary=[[d, None, None, None, c] for d, c in closes.items() if start <= d <= end]))
        refresh(cache, [dict(spec, convention=convention)], api, mode, f"9-{len(cache.audit) + 1}",
                datetime(2026, 12, 12, 12, tzinfo=UTC))
        return {d: r[4] for d, r in as_rows(cache.load(unpack(cache.index)["series"][0])).items()}

    old = dict.fromkeys(days, 4.0)
    assert update("whole day", old, "full") == old
    late = {d: 4.5 for d in days[2:] if d != days[6]}       # two days before the tape, one without a late rate
    soon = update("late trades", late)
    assert [d for d, c in soon.items() if c == 4.5] == days[-10:]
    assert unpack(cache.index)["series"][0]["convention"] == "whole day"
    assert update("late trades", late, "full") == {**dict.fromkeys(days[:2], 4.0), **late}
    later = update("late trades", dict.fromkeys(late, 5.0), "full")
    assert [d for d, c in later.items() if c == 5] == days[-10:]


@pytest.mark.skipif(not __import__("shutil").which("node"), reason="needs node")
def test_invalid_accuracy_block_is_reset_not_fatal():
    from history.run import reset_invalid_accuracy
    good = dict(scope="recent", **{"from": "", "through": ""}, checks={}, prior={}, gaps=0)
    bad = dict(good, verdicts=dict(since="", groups=[dict(
        check="jumps", verdict="EXPLAINED", reason="fx_roll", dates=["2026-12-09"])]))
    latest = dict(series=[dict(id="AAA", accuracy=dict(good)), dict(id="USDCHF", accuracy=bad)])
    reset = reset_invalid_accuracy(latest)
    assert reset == [("USDCHF", ["group:jumps/EXPLAINED/fx_roll"])]
    assert latest["series"][1]["accuracy"] == good and latest["series"][0]["accuracy"] == good
