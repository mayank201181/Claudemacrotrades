"""Unfilled hourly FX bars through to Movers. Synthetic inputs only."""
import json
from unittest.mock import Mock

import numpy as np
import pandas as pd
import pytest

from history import catalog, fx_quotes as fx, run, sources, store
from scripts import desk_health
from seasonality import moves, moves_late

DAY = "2026-12-24"
STOP = pd.Timestamp(DAY + " 22:00Z")


def hours(stop, values):
    """Keys are hours before the cut, including zero for the final hourly bar."""
    stamps = [stop - pd.Timedelta(hours=k+1) for k in values]
    rows = [v if isinstance(v, tuple) else (v,)*4 for v in values.values()]
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=stamps).sort_index()


@pytest.mark.parametrize("stop", [STOP, pd.Timestamp("2026-07-13 21:00Z")])
@pytest.mark.parametrize("bars, expected", [
    ({0: 9}, ("17:00", False)),                         # lone completed hour
    ({3: 9, 0: (9, 10, 8, 9)}, ("17:00", False)),      # fresh range, unchanged close
    ({3: 8, 0: 9}, ("17:00", False)),                   # flat but changed
    ({1: 9, 0: None}, ("16:00", True)),
    ({2: 9, 1: 9, 0: 9}, ("15:00", False)),             # inclusive two-hour boundary
    ({3: 9, 0: 9, -1: 8}, ("14:00", False)),            # omitted hours, repeat, future data
    ({5: 9, 2: None, 0: None}, ("12:00", True)),
    ({8: 9, 5: 9, 0: None}, ("09:00", True)),           # repeated, then carried
    ({19: 9, 8: 9, 0: 9}, ("22:00", False)),            # prior evening
    ({24: 9, 0: None}, None),                           # no quote in this session
    ({18: 9, 0: None}, None),                           # beyond the fill limit
    ({2: 9, 0: 8}, None),                               # stored close differs
    ({2: 9, 0: (9, 9, 9, None)}, None),               # incomplete final bar, no carry
    ({2: 9}, None),                                     # tape ended early
])
def test_raw_ny_hours(stop, bars, expected):
    day = str(stop.date())
    frame = hours(stop, bars)
    frame.loc[stop - pd.Timedelta(minutes=91)] = 7  # off-grid tick
    result = fx.quote_times(frame, {day: 9}, stop)
    assert result == ({} if expected is None else {day: expected})
    assert not fx.quote_times(frame, {day: 9}, stop - pd.Timedelta(seconds=1))


@pytest.fixture
def runner(tmp_path, monkeypatch):
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    monkeypatch.setenv("GITHUB_RUN_ID", "4242")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "1")
    return tmp_path


def test_history_through_the_real_hourly_reader(runner, monkeypatch):
    spec = next(s for s in catalog.universe() if s["id"] == "USDCNY")
    spec.update(second_feed="", prefix="")
    ctx = sources.Context([spec], run.FIRST, DAY, True)
    ctx.now = STOP + pd.Timedelta(minutes=45)
    frame = pd.concat([hours(STOP - pd.Timedelta(days=2), {0: 81}),
                       hours(STOP - pd.Timedelta(days=1), {5: 83, 0: None}),
                       hours(STOP, {3: 87, 0: 87})])
    original = frame.copy()
    fetch = Mock(return_value='{"chart":{"result":[{"meta":{"dataGranularity":"60m"}}]}}')
    monkeypatch.setattr(sources, "prepare", lambda *_: ctx)
    monkeypatch.setattr(sources.feeds, "fetch", fetch)
    monkeypatch.setattr(sources.feeds, "yahoo_frame", lambda *a, **kw: (frame, "UTC"))
    memory = Mock()
    memory.transfer.return_value = None
    run.refresh(memory, [spec], sources, "full", "4242-1", ctx.now.to_pydatetime(), health=True)
    fetch.assert_called_once()
    pd.testing.assert_frame_equal(frame, original)
    shard, index = [store.unpack(call.args[0]) for call in memory.transfer.call_args_list
                    if "id" in call.kwargs or "previous" in call.kwargs]
    assert shard["c"] == [81, 83, 87] and "oldQuote" not in shard
    times = fx.matched(ctx, "USDCNY", run.FIRST, DAY, shard)
    assert times == {"2026-12-22": ("17:00", False), "2026-12-23": ("12:00", True), DAY: ("14:00", False)}
    assert fx.old_hours(index) == {"USDCNY": {"2026-12-23": "12:00", DAY: "14:00"}}
    assert DAY not in fx.matched(ctx, "USDCNY", run.FIRST, DAY, dict(shard, c=[81, 83, 99]))
    # A secondary or another window cannot overwrite the primary evidence.
    alternate = hours(STOP, {5: 87, 0: None})
    fx.capture(ctx, "USDCNY", "duka", run.FIRST, DAY, alternate, STOP)
    fx.capture(ctx, "USDCNY", "nyhour", DAY, DAY, alternate, STOP)
    assert fx.matched(ctx, "USDCNY", run.FIRST, DAY, shard) == times
    # No borrowing a carry from a feed that never fills the terminal hour.
    ctx.specs["USDCNY"]["feed"] = "duka"
    assert "2026-12-23" not in fx.matched(ctx, "USDCNY", run.FIRST, DAY, shard)
    assert fx.old_hours(dict(index, run="4242-2")) == {}
    assert fx.old_hours(dict(index, generated="different")) == {}
    index["series"][0]["sha256"] = "different"
    assert fx.old_hours(index) == {}
    fx._path(index).write_text("{")
    assert fx.old_hours(index) == {}


def test_latest_dates_crosses_unchanged_outputs_and_late_settlements(runner, monkeypatch):
    now = STOP.to_pydatetime()
    monkeypatch.setattr(moves, "datetime", Mock(now=lambda *_: now))
    days = np.busday_offset(np.datetime64(DAY), np.arange(-259, 1)).astype(str).tolist()
    rng = np.random.default_rng(57)
    inputs = [(dict(id=k, asset_class="FX", unit="price", sha256=k), days,
               (100 + rng.normal(size=len(days)).cumsum()).tolist()) for k in [*moves.USD_PAIRS, *moves.INDICES]]
    index = dict(asof=DAY, generated=now.isoformat(), run="4242-1", series=[m for m, *_ in inputs])
    earlier, today = runner / "earlier", runner / "today"

    def build(path):
        return moves.write(index, inputs, path, extra=lambda *_: ([], [], {}), swaps=lambda *_: None)

    def read(path):
        return {r["id"]: r for r in json.loads(path.read_bytes())["rows"]}

    plain = build(earlier)
    fx.stage(index, {
        "USDCNY": {DAY: ("14:00", False)},
        "USDINR": {days[-2]: ("12:00", True), DAY: ("17:00", False)},
        "USDKRW": {DAY: ("16:00", True)},
        "USDJPY": {DAY: ("15:00", False)},
        "USDMYR": {DAY: ("05:00", True), days[-2]: ("09:00", False)},
    })
    marked = build(today)
    assert desk_health.publication_tab("moves", plain, now) == desk_health.publication_tab("moves", marked, now)
    current = read(today / "moves.json")
    assert current["USDCNY"]["oldQuote"] == {"USDCNY": "14:00"}
    assert "oldQuote" not in current["USDKRW"]
    assert current["USDMYR"]["oldQuote"] == {"USDMYR": "05:00"} and "oldStart" not in current["USDMYR"]
    assert current["USDINR"]["oldStart"] == current["EURINR"]["oldStart"] == {"USDINR": "12:00"}
    assert current["INRJPY"]["oldStart"] == {"USDINR": "12:00"}
    assert current["INRJPY"]["oldQuote"] == current["DXY"]["oldQuote"] == {"USDJPY": "15:00"}
    assert "oldQuote" not in current["EURINR"]
    yesterday = read(today / f"moves_dates/{days[-2]}.json")
    assert yesterday["EURINR"]["oldQuote"] == {"USDINR": "12:00"}
    assert "oldQuote" not in yesterday["USDCNY"]
    end = read(today / f"moves_dates/{DAY}.json")
    assert end["USDCNY"]["oldQuote"] == current["USDCNY"]["oldQuote"]
    assert end["EURINR"]["oldStart"] == current["EURINR"]["oldStart"]

    # Compare the complete publications, including all ranks, scanner, sort order and counts.
    files = {p.relative_to(today) for p in today.rglob("*.json")}
    assert files == {p.relative_to(earlier) for p in earlier.rglob("*.json")}
    assert {"moves_rank.json", "moves_scan.json", "moves_dates.json"} <= {p.name for p in files}
    for path in files:
        a, b = (root / path for root in (earlier, today))
        if path.name == "moves.json" or path.parent.name == "moves_dates":
            doc = json.loads(b.read_bytes())
            for row in doc["rows"]:
                for field in ("oldQuote", "oldStart"):
                    for pair, value in row.pop(field, {}).items():
                        assert pair in moves.USD_PAIRS and value in ("05:00", "09:00", "12:00", "14:00", "15:00")
            assert doc == json.loads(a.read_bytes())
        else:
            assert a.read_bytes() == b.read_bytes()

    # A new bond close causes a real late-edition rewrite of the date files.
    late = dict(current["USDCNH"], id="TEST", name="Japan test yield", group="Bonds")
    monkeypatch.setattr(moves_late, "japan", lambda *_: ([late], False))
    monkeypatch.setattr(moves_late, "euro", lambda *_: ([], False))
    assert moves_late.main(today) == 0
    assert read(today / "moves.json")["USDCNY"] == current["USDCNY"]
    after = read(today / f"moves_dates/{DAY}.json")
    assert "TEST" in after and after["EURINR"] == end["EURINR"]
    assert read(today / f"moves_dates/{days[-2]}.json") == yesterday
