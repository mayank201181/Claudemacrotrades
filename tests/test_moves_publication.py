"""Offline end-to-end checks for the two public Movers artifacts. No live stores or feeds."""
import base64
from datetime import date, timedelta
from itertools import batched
import gzip
import json

import numpy as np
import pytest

from seasonality import build, core, moves, moves_history as history, moves_late


def synthetic(n=165):
    d = np.busday_offset(np.datetime64("1928-01-02"), np.arange(n))
    c = 874321.123456 + np.random.default_rng(n).standard_t(6, n).cumsum()
    return core.Series(dict(id="Q", asset_class="Rates", unit="bp", source="private text"), d, c)


def inventory():
    s = synthetic()
    ids = [*moves.USD_PAIRS, *moves.CROSSES, *moves.INDICES]
    days = s.d.astype(str).tolist()
    rng = np.random.default_rng(40)
    rows = [(dict(id=sid, asset_class="FX", unit="price"), days, (100 + rng.normal(size=s.n).cumsum()).tolist())
            for sid in ids]
    return dict(asof=days[-1]), rows


def decode(blob):
    doc = json.loads(blob)
    if "gzip" not in doc:
        return doc
    data = json.loads(gzip.decompress(base64.b64decode(doc["gzip"])))
    assert doc["id"] == data["id"] and doc["asof"] == data["asof"]
    scale = data.pop("scale")
    day = date(1970, 1, 1)
    for h in data["h"]:
        h["events"] = []
    for delta, a, b, c, check, *items in data.pop("packed"):
        day += timedelta(days=delta)
        assert len(items) % 4 == 0
        for code, age, change, z in batched(items, 4):
            k, band = divmod(code, 12)
            start = day - timedelta(days=age)
            data["h"][k]["events"].append([str(day), str(start), band, None if change is None else change / scale,
                                             None if z is None else z / 100,
                                             *(None if x is None else x / scale for x in (a, b, c)), check])
    return data


def test_rolls_reach_only_the_optional_consumer(monkeypatch):
    from history import store

    days = ["2026-12-21", "2026-12-22", "2026-12-23"]
    m = dict(id="WTI", rows=3, sha256="fixture", quarantine=[dict(date=days[2], action="quarantine")])
    index = dict(series=[m])
    data = dict(id="WTI", d=days, c=[1, 2, 3], rolls=["2026-11-31", days[1], "2026-12-00"])

    class Shards:
        def transfer(self):
            return store.pack(index)

        def load(self, meta):
            assert meta == m
            return data

    monkeypatch.setattr(store, "Store", Shards)
    rolls = {}
    new = build.load_history(rolls=rolls)
    assert new == build.load_history() == (index, [(m, days[:2], [1, 2])])
    assert rolls == {"WTI": (days[1],)} and "rolls" not in new[1][0][0]
    for malformed in (True, [None, 99, "bad date", "20260228", "2026-02-29", "2026-13-03"], "invalid"):
        data["rolls"] = malformed
        rolls = {}
        assert build.load_history(rolls=rolls) == new and not rolls


def test_edition_stays_identical_even_if_history_fails_after_save(tmp_path, monkeypatch, capsys):
    index, rows = inventory()
    options = dict(extra=lambda _: ([], [], dict(front={})), swaps=lambda *_: None)
    expected, kept = moves.build(index, rows, **options)
    called = []

    def failure(out, edition, captured, history, older):
        assert json.loads((out / "moves.json").read_text())["rows"] == expected["rows"]
        assert json.loads((out / "moves_kept.json").read_text()) == kept
        assert all(id(row) in captured for row in edition)
        assert history["USDJPY"][0]["_rolls"] == ("1928-02-01",)
        called.append(True)
        raise RuntimeError("private text 874321.123456")

    monkeypatch.setattr(history, "publish", failure)
    got = moves.write(index, rows, tmp_path, **options, rolls=dict(USDJPY=("1928-02-01",)))
    assert called and json.loads((tmp_path / "moves.json").read_text()) == got
    assert got == dict(expected, built_at=got["built_at"])
    assert all("_rolls" not in m for m, _, _ in rows)
    log = capsys.readouterr()
    assert "RuntimeError" in log.out and "private text" not in str(log) and "874321" not in str(log)


def test_late_edition_drops_changed_moves_dates_and_replaced_ids(tmp_path, monkeypatch):
    index, rows = inventory()
    doc, kept = moves.build(index, rows, lambda _: ([], [], {}), lambda *_: None)
    moves.save(tmp_path, doc, kept)
    path = tmp_path / "moves_rank.json"
    ranks = {r["id"]: dict(move=r["move"], last=r["last"], p=[[70] * 6] * 5) for r in doc["rows"]}
    a, b, c, same = doc["rows"][:4]
    ranks[b["id"]]["last"] = "1928-01-01"
    path.write_text(json.dumps(dict(version=1, rows=ranks)))
    updates = [dict(a, move=[1 + a["move"][0], *a["move"][1:]]), dict(c, id="replacement")]
    monkeypatch.setattr(moves_late, "japan", lambda *_: (updates, False))
    monkeypatch.setattr(moves_late, "euro", lambda *_: ([], False))
    assert moves_late.main(tmp_path) == 0
    saved = json.loads((tmp_path / "moves.json").read_text())
    assert all(x in saved["rows"] for x in updates)
    left = json.loads(path.read_text())["rows"]
    assert set(left) == ranks.keys() - {x["id"] for x in (a, b, c)}
    assert left[same["id"]] == ranks[same["id"]]
    path.write_text("{broken")
    assert moves_late.main(tmp_path) == 0  # the optional file cannot block the late data


def test_rehearse_350_rows_with_long_history_and_one_failed_load(tmp_path, capsys):
    captured, rows = {}, []
    short, long = synthetic(), synthetic(25_000)
    for i in range(350):
        s = short if i else long
        rows.append(moves.row(f"X {i}", "Rates", f"Market {i}", s, "", s.d[-1].astype(object), captured=captured))
    del captured[id(rows[-1])]
    history.publish(tmp_path, rows, captured, {}, {})
    rank = tmp_path / "moves_rank.json"
    files = list((tmp_path / "moves_history").glob("*.json"))
    assert len(files) == 350 and rank.stat().st_size < 150_000
    assert max(f.stat().st_size for f in files) <= 60_000
    assert sum(f.stat().st_size for f in files) + rank.stat().st_size <= 12_000_000
    index = json.loads(rank.read_text())["rows"]
    assert len(index) == 350 and set(index) == {r["id"] for r in rows}
    for i, r in enumerate(rows):
        entry = index[r["id"]]
        path = tmp_path / "moves_history" / (entry["slug"] + ".json")
        blob = path.read_bytes()
        doc = decode(blob)
        assert doc["id"] == r["id"] and doc["asof"] == entry["last"] == r["last"]
        assert doc["move"] == entry["move"] == r["move"] and doc["first"] == entry["first"]
        assert set(entry) == {"first", "last", "move", "p", "slug"}
        assert len(entry["p"]) == len(doc["h"]) == 5
        assert all(len(p) == len(h["tables"]) == 6 for p, h in zip(entry["p"], doc["h"]))
        assert "private text" not in str(doc) and "874321." not in str(doc)
        if i == 349:
            assert doc["unavailable"] and entry["p"] == [[None] * 6] * 5
        else:
            assert not doc.get("unavailable") and entry["p"][0][-1] is not None
            assert ("gzip" in json.loads(blob)) == (i == 0)
    assert "1 unavailable" in capsys.readouterr().out


def test_dense_tenth_bp_curve_keeps_every_event_and_forward_move():
    """Long low-volatility curves can exceed the file budget even in hundredths of a bp."""
    from seasonality.moves_sources import prepare

    s = synthetic(13_000)
    steps = np.random.default_rng(40).standard_t(5, s.n)
    for i in range(1, s.n):
        steps[i] += .57 * steps[i - 1]
    s.c[:] = np.rint(steps * 5).cumsum() / 10
    captured = {}
    row = moves.row("Q", "Bonds", "Example 2Y", s, "", s.d[-1].astype(object), captured=captured)
    line = prepare([row], captured, {}, {})["Q"]
    doc, _ = history.detail(row, line, captured[id(row)])
    assert sum(len(h["events"]) for h in doc["h"]) > 5_000
    blob = history.encode(doc)
    assert len(blob) <= 60_000 and decode(blob) == doc
    # A finer move in a forward column must not be rounded away to fit.
    doc["h"][0]["events"][0][7] = .01
    with pytest.raises(ValueError, match="budget"):
        history.encode(doc)


@pytest.mark.parametrize("length", [165, 1500])
def test_no_level_leaks_or_chain_across_horizons_even_on_a_sustained_trend(length):
    from seasonality.moves_sources import prepare

    s = synthetic(length)
    s.c[:] = 874321.123456 + np.arange(s.n)  # a 20-day tail on every eligible day
    captured = {}
    row = moves.row("Q", "Rates", "Market Q", s, "", s.d[-1].astype(object), captured=captured)
    line = prepare([row], captured, {}, {})["Q"]
    doc, rank = history.detail(row, line, captured[id(row)])
    blob = history.encode(doc)
    assert decode(blob) == doc
    assert ("gzip" in json.loads(blob)) == (length > 1000)
    assert set(doc) == {"version", "id", "name", "group", "unit", "asof", "first", "source",
                        "left", "chart", "move", "sigma", "band", "h"}
    for text in (str(doc), str(rank)):
        assert "private text" not in text and "874321" not in text
    assert "private" in doc["source"][-1]
    positions = {str(d): i for i, d in enumerate(s.d)}
    links = [set() for _ in s.d]

    def connect(a, b):
        links[a].add(b)
        links[b].add(a)

    for h, block in zip(moves.HORIZONS, doc["h"]):
        assert set(block) == {"tables", "events"}
        connect(s.n - 1 - h, s.n - 1)  # already in moves.json
        for table in block["tables"]:
            assert set(table) == {"a", "b", "q", "u"} and len(table["b"]) == 12
            assert table["u"] + sum(r[0] for r in table["b"] if r) == table["a"][0]
            assert len(table["q"]) in (0, len(history.GRID))
            assert all(len(c) in (0, 11) for c in [*table["b"], table["a"]])
        for end, start, b, change, z, *tail in block["events"]:
            assert b <= 2 or b >= 9
            assert (change is None) == (z is None)
            j = positions[end]
            if change is not None:
                connect(positions[start], j)
            for k, x in zip(history.NEXT, tail[:3]):
                if x is not None:
                    connect(j, j + k)
    events = doc["h"][-1]["events"]
    assert len(events) == doc["h"][-1]["tables"][-1]["b"][9][0] == s.n - 1 - 20 - 45
    assert any(e[3] is None for e in events) and any(e[3] is not None for e in events)
    # Even the union of all disclosed moves, including every next column, cannot span the series.
    seen = set()
    for i in range(length):
        if i in seen:
            continue
        pending, component = [i], set()
        while pending:
            j = pending.pop()
            component.add(j)
            pending.extend(links[j] - component)
        seen.update(component)
        assert len(component) < history.MIN_RANK
