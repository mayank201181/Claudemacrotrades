"""Offline end-to-end checks for the two public Movers artifacts. No live stores or feeds."""
import base64
from datetime import date, timedelta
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
    header, body = gzip.decompress(base64.b64decode(doc["gzip"])).split(b"\n", 1)
    data = json.loads(header)
    assert doc["id"] == data["id"] and doc["asof"] == data["asof"]
    assert doc["version"] == data["version"] == 2
    it = iter(body)

    def column(n, scale=None):
        values = []
        for _ in range(n):
            v, shift = 0, 0
            while True:
                part = next(it)
                v += (part & 127) << shift
                if part < 128:
                    break
                shift += 7
            if scale:
                v = None if not v else (v // 2 if v & 1 else -v // 2) / scale
            values.append(v)
        return values

    count, scale = data.pop("count"), data.pop("scale")
    deltas = column(count)
    masks = [next(it) for _ in range(count)]
    forward = [column(count, scale) for _ in range(3)]
    width = len(data["h"])
    events = sum((mask & ((1 << width) - 1)).bit_count() for mask in masks)
    codes = [next(it) for _ in range(events)]
    ages, changes, sigmas = column(events), column(events, scale), column(events, data.pop("zscale"))
    assert next(it, None) is None
    day = date.fromisoformat(data["first"])
    for h in data["h"]:
        h["events"] = []
    j = 0
    for i, mask in enumerate(masks):
        day += timedelta(days=deltas[i])
        for k, h in enumerate(data["h"]):
            if mask & (1 << k):
                band, size = divmod(codes[j], 12)
                h["events"].append([str(day), str(day - timedelta(days=ages[j])), band - 1, changes[j],
                                    sigmas[j], *(x[i] for x in forward), mask >> width, size])
                j += 1
    assert j == events
    return data


def test_rolls_reach_only_the_optional_consumer(monkeypatch):
    from history import store

    days = ["2026-12-21", "2026-12-22", "2026-12-23"]
    m = dict(id="WTI", rows=3, sha256="fixture", quarantine=[dict(date=days[2], action="quarantine")])
    index = dict(series=[m])
    data = dict(id="WTI", d=days, c=[1, 2, 3], rolls=[days[1]])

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
    for malformed in (True, [None, 99, "bad date"], "invalid"):
        data["rolls"] = malformed
        rolls = {}
        assert build.load_history(rolls=rolls) == new and not rolls


def test_edition_stays_identical_even_if_history_fails_after_save(tmp_path, monkeypatch, capsys):
    index, rows = inventory()
    options = dict(extra=lambda _: ([], [], dict(front={})), swaps=lambda *_: None)
    expected, kept = moves.build(index, rows, **options)
    called = []

    def failure(out, edition, captured, history, older, *, read, stamp):
        assert stamp["rows"] == edition
        assert read is None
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
    pinned = {a["id"]: [a["last"][:4], a["unit"], .2, .2, .5, .5, 1]}
    path.write_text(json.dumps(dict(version=1, rows=ranks, steps=pinned)))
    updates = [dict(a, move=[1 + a["move"][0], *a["move"][1:]]), dict(c, id="replacement")]
    monkeypatch.setattr(moves_late, "japan", lambda *_: (updates, False))
    monkeypatch.setattr(moves_late, "euro", lambda *_: ([], False))
    assert moves_late.main(tmp_path) == 0
    saved = json.loads((tmp_path / "moves.json").read_text())
    assert all(x in saved["rows"] for x in updates)
    left = json.loads(path.read_text())["rows"]
    assert json.loads(path.read_text())["steps"] == pinned
    assert set(left) == ranks.keys() - {x["id"] for x in (a, b, c)}
    assert left[same["id"]] == ranks[same["id"]]
    path.write_text("{broken")
    assert moves_late.main(tmp_path) == 0  # the optional file cannot block the late data


def test_steps_persist_for_a_year_on_a_sliding_feed_and_refresh_in_january(tmp_path):
    def edition(end, scale, previous=None):
        s = synthetic(196)
        s.d[:] = np.busday_offset(np.datetime64(end), np.arange(-195, 1))
        s.c[:] = scale * (s.c - s.c[0])
        captured = {}
        row = moves.row("Q", "Rates", "Market Q", s, "", s.d[-1].astype(object), captured=captured)

        def read(url, **kwargs):
            assert url.endswith("/moves_rank.json")
            return previous or b'{"version":1,"rows":{}}'

        history.publish(tmp_path, [row], captured, {}, {}, read=read)
        data = (tmp_path / "moves_rank.json").read_bytes()
        index = json.loads(data)
        detail = decode((tmp_path / "moves_history/q.json").read_bytes())
        keys = index["steps"]["Q"]
        assert keys[:2] == [end[:4], "bp"]
        assert keys[2:] == [h["step"] for h in detail["h"]]
        return data, keys[2:]

    first, steps = edition("2026-01-02", 1)
    # Losing the remote index during a rebuild must not discard an available local pin.
    assert edition("2026-06-30", 4, b'bad response')[1] == steps
    dec, same = edition("2026-12-31", 10, first)
    assert same == steps
    _, renewed = edition("2027-01-04", 10, dec)
    assert renewed == pytest.approx(np.array(steps) * 10)
    # An older index, damaged cache or a different unit cannot inject fields or a step.
    for old in (b'broken', b'{"version":1,"rows":{}}',
                b'{"version":1,"steps":{"Q":["2026","%",20,20,20,20,20]}}',
                b'{"version":1,"steps":{"Q":["2026","bp","private text",true,-1,3,0]}}'):
        assert edition("2026-01-02", 1, old)[1] == steps


def test_short_v2_sheets_are_plain_and_failures_do_not_echo_cache_fields(tmp_path):
    s = synthetic(22)
    s.c[:] = 0
    cap = {}
    r = moves.row("Q", "Rates", "Q", s, "", s.d[-1].astype(object), captured=cap)
    history.publish(tmp_path, [r], cap, {}, {})
    doc = json.loads((tmp_path / "moves_history/q.json").read_bytes())
    assert doc["version"] == 2 and "gzip" not in doc
    assert doc["h"][0]["tables"][0]["u"] == 20
    assert doc["h"][0]["tables"][0]["s"][6][0] == 20
    previous = b'{"version":1,"steps":{"Q":["1928","bp","private text",true,-1,3,0]}}'
    history.publish(tmp_path, [r], {}, {}, {}, read=lambda *a, **kw: previous)
    assert json.loads((tmp_path / "moves_rank.json").read_bytes())["steps"]["Q"][2:] == [None] * 5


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
    assert len(files) == 350 and rank.stat().st_size < 200_000
    assert max(f.stat().st_size for f in files) <= 180_000
    assert sum(f.stat().st_size for f in files) + rank.stat().st_size <= 25_000_000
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
            assert "gzip" in json.loads(blob) and doc["version"] == 2
    assert "1 unavailable" in capsys.readouterr().out


@pytest.mark.parametrize("length,size_only", [(165, False), (1500, False), (460, True)])
def test_no_level_leaks_or_chain_across_horizons_even_on_a_sustained_trend(length, size_only):
    from seasonality.moves_sources import prepare

    s = synthetic(length)
    # A sustained trend has no sigma tails but can put every day in a size tail.
    pattern = [1] if size_only else [100, 1, 1, 1]
    s.c[:] = 874321.123456 + np.cumsum(np.resize(pattern, length))
    captured = {}
    row = moves.row("Q", "Rates", "Market Q", s, "", s.d[-1].astype(object), captured=captured)
    line = prepare([row], captured, {}, {})["Q"]
    doc, rank = history.detail(row, line, captured[id(row)])
    blob = history.encode(doc)
    assert decode(blob) == doc
    assert doc["version"] == 2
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
        assert set(block) == {"tables", "events", "step", "sizeBand", "usual"}
        connect(s.n - 1 - h, s.n - 1)  # already in moves.json
        for table in block["tables"]:
            assert set(table) == {"a", "b", "s", "q", "u", "span"} and len(table["b"]) == len(table["s"]) == 12
            assert sum(r[0] for r in table["s"] if r) == table["a"][0]
            assert table["u"] + sum(r[0] for r in table["b"] if r) == table["a"][0]
            assert len(table["q"]) in (0, len(history.GRID))
            assert all(len(c) in (0, 17) for c in [*table["b"], *table["s"], table["a"]])
        for end, start, b, change, z, *tail in block["events"]:
            size = tail[-1]
            assert 0 <= b <= 2 or b >= 9 or size <= 2 or size >= 9
            assert (z is None) == (change is None or b == -1)
            j = positions[end]
            if change is not None:
                connect(positions[start], j)
            for k, x in zip(history.NEXT, tail[:3]):
                if x is not None:
                    connect(j, j + k)
    if size_only:
        events = doc["h"][-1]["events"]
        assert len(events) == length - 21
        assert all(e[2] in (-1, 6) and e[9] >= 9 for e in events)
    else:
        events = doc["h"][0]["events"]
        assert sum(e[2] >= 9 for e in events) == sum(r[0] for r in doc["h"][0]["tables"][-1]["b"][9:] if r)
        assert len(events) >= (length - 24) // 4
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


def scanner_edition():
    from seasonality import moves_sources
    from tests.test_moves_history import _spikes

    s = _spikes()
    s.c += 874321.123456
    s.meta["source_note"] = "private text"
    cap = {}
    row = moves.row("Q", "Rates", "Market Q", s, "", s.d[-1].astype(object), captured=cap)
    edition = dict(asof=row["last"], built_at=row["last"] + "T23:45:00Z", rows=[row])
    return edition, moves_sources.prepare([row], cap, {}, {}), cap


def test_scan_has_only_today_and_labelled_aggregates(tmp_path):
    edition, lines, cap = scanner_edition()
    history.publish_scan(tmp_path, edition, lines, cap)
    path = tmp_path / "moves_scan.json"
    assert list(tmp_path.iterdir()) == [path]
    assert path.stat().st_size < history.MAX_SCAN == 40_000
    scan = json.loads(path.read_bytes())
    assert set(scan) == {"version", "asof", "built_at", "main", "thin", "looks", "checked", "coverage", "chance", "record"}
    assert scan["version"] == 1 and all(scan[k] == edition[k] for k in ("asof", "built_at"))
    assert scan["checked"] == 5 and scan["looks"] == 10 and 0 < scan["chance"] < 1
    assert len(scan["main"]) == 8 and len(scan["thin"]) == 2
    for c in scan["main"] + scan["thin"]:
        assert set(c) == {"id", "h", "k", "move", "sigma", "direction", "floor", "fallback", "n", "hits", "normal",
                          "older", "recent", "median", "gain", "loss", "worst", "worstDate", "later", "laterN", "age", "p"}
        j = moves.HORIZONS.index(c["h"])
        assert c["move"] == edition["rows"][0]["move"][j] and c["sigma"] == edition["rows"][0]["sigma"][j]
        assert c["worstDate"] < edition["asof"] and c["age"] == 1
        assert c["hits"] == c["n"] == c["older"] + c["recent"] and c["direction"] == -1
        assert c["fallback"] == (c["floor"] == 2) == (c["n"] < 30)
        assert c["p"] == pytest.approx(c["normal"]**c["n"], rel=1e-4, abs=0)
    record = scan["record"]
    assert record["main"]["n"] == 0 and record["main"]["normal"] is None  # today's cards are open
    assert record["thin"]["n"] > 0 and record["tradable2010"]["thin"]["n"] == 0
    tables = json.loads(gzip.decompress(base64.b64decode(record["breakdownGzip"])))
    assert set(tables) == {"fields", "main", "thin"}
    assert tables["fields"] == ["n", "weeks", "perWeek", "hits", "normal", "scaled", "median", "mean", "gain", "loss",
                                 "worst", "hit95", "edge95", "mean95"]
    for group in ("next", "move", "group", "year", "continued"):
        values = tables["thin"][group].values()
        assert sum(v[0] for v in values) == record["thin"]["n"]
        assert all(len(v) == len(tables["fields"]) for v in values)
    # No underlying level, venue notes, raw cases, quote arrays or dates of a daily path, even when decoded.
    for text in (str(scan), str(tables)):
        assert all(k not in text for k in ("874321", "private text", "closes", "values", "events", "prices", "source"))
    assert all(len(k) == 4 for k in tables["thin"]["year"])


def test_scan_needs_current_unrounded_winning_reading():
    edition, lines, cap = scanner_edition()
    row = edition["rows"][0]
    raw = json.loads(history.scan_bytes(edition, lines, cap))
    # The longer tape would still trigger. A last reading that no longer matches the edition cannot issue.
    row["sigma"][0] = 2
    unmatched = json.loads(history.scan_bytes(edition, lines, cap))
    assert unmatched["looks"] == 8 and not any(c["h"] == 1 for c in unmatched["main"])
    assert unmatched["record"] == raw["record"]
    row["behind"] = 1
    stale = json.loads(history.scan_bytes(edition, lines, cap))
    assert not stale["looks"] and not stale["main"] and not stale["thin"]
    row["behind"] = 0
    edition["asof"] = str(lines["Q"].series.d[-2])
    early = json.loads(history.scan_bytes(edition, lines, cap))
    assert not early["checked"] and not early["main"] and not early["thin"]


def test_busy_edition_shares_fields_losslessly_and_can_still_drop_late_rows(tmp_path, monkeypatch):
    ed, lines, cap = scanner_edition()
    row = ed["rows"][0]
    for i in range(17):
        extra = dict(row, id=f"M{i}", name=f"Market {i}")
        ed["rows"].append(extra)
        lines[extra["id"]] = lines["Q"]
        cap[id(extra)] = cap[id(row)]
    path = tmp_path / "moves_scan.json"
    path.write_bytes(history.scan_bytes(ed, lines, cap))
    assert path.stat().st_size < 40_000
    dense = json.loads(path.read_bytes())
    fields = dense["cardFields"]
    with monkeypatch.context() as context:
        context.setattr(history, "MAX_SCAN", 200_000)
        plain = history.scan_bytes(ed, lines, cap)
        assert len(plain) > 40_000
        full = json.loads(plain)
    for tier in ("main", "thin"):
        assert [dict(zip(fields, r, strict=True)) for r in dense[tier]] == full[tier]
    assert full["record"] == dense["record"]
    after = dict(ed, rows=ed["rows"][1:], built_at=ed["asof"] + "T23:55:00Z")
    moves_late.drop_cards(tmp_path, ed, after)
    late = json.loads(path.read_bytes())
    assert late["built_at"] == after["built_at"] and late["looks"] == 170
    for key in ("main", "thin"):
        assert [dict(zip(fields, r, strict=True)) for r in late[key]] == [c for c in full[key] if c["id"] != "Q"]


def test_scan_publication_is_optional_even_on_oversize_or_timeout(tmp_path, monkeypatch, capfd):
    import time

    ed, lines, captured = scanner_edition()
    assert history.SCAN_SECONDS == 240
    for file in ("moves.json", "moves_kept.json", "moves_rank.json", "meta.json"):
        (tmp_path / file).write_bytes(b"unchanged")
    path = tmp_path / "moves_scan.json"

    def hang(*args):
        time.sleep(30)

    def broken(*args):
        raise RuntimeError("private text 874321.123456")

    for build, limit, seconds, exception in ((hang, 40_000, .15, TimeoutError),
                                               (broken, 40_000, 240, ValueError),
                                               (history.scan_bytes, 100, 240, ValueError)):
        path.write_bytes(b"yesterday")
        monkeypatch.setattr(history, "SCAN_SECONDS", seconds)
        monkeypatch.setattr(history, "MAX_SCAN", limit)
        monkeypatch.setattr(history, "scan_bytes", build)
        start = time.monotonic()
        with pytest.raises(exception):
            history.publish_scan(tmp_path, ed, lines, captured)
        assert time.monotonic() - start < 10
        assert not path.exists() and all(f.read_bytes() == b"unchanged" for f in tmp_path.iterdir())
    log = capfd.readouterr()
    assert "private text" not in str(log) and "874321" not in str(log)


def test_write_scanner_fails_after_sheet_and_edition_are_safe(tmp_path, monkeypatch, capsys):
    index, rows = inventory()
    options = dict(extra=lambda _: ([], [], {}), swaps=lambda *_: None)
    seen = []

    def failed(out, edition, lines, captured):
        assert len(lines) == len(edition["rows"]) == len(captured)
        assert json.loads((out / "moves.json").read_text()) == edition
        assert len(json.loads((out / "moves_rank.json").read_text())["rows"]) == len(lines)
        assert len(list((out / "moves_history").glob("*.json"))) == len(lines)
        seen.append(True)
        raise RuntimeError("private text 874321.123456")

    monkeypatch.setattr(history, "publish_scan", failed)
    (tmp_path / "moves_scan.json").write_bytes(b"previous edition")
    edition = moves.write(index, rows, tmp_path, **options)
    assert seen and json.loads((tmp_path / "moves.json").read_text()) == edition
    assert not (tmp_path / "moves_scan.json").exists()
    log = capsys.readouterr()
    assert "scan unavailable" in log.out and "private text" not in str(log)


def test_late_cards_drop_on_changed_sigma_contract_date_or_id(tmp_path):
    ed, lines, cap = scanner_edition()
    row = ed["rows"][0]
    scan = json.loads(history.scan_bytes(ed, lines, cap))
    scan["coverage"].update(keep=[2, .25])
    for tier in ("main", "thin"):
        scan[tier].append(dict(scan[tier][0], id="keep"))
    keep = dict(row, id="keep", name="Kept market")
    ed["rows"].append(keep)
    path = tmp_path / "moves_scan.json"
    for changed in (dict(row, sigma=[-3]*5), dict(row, id="other"), dict(row, contract="new contract"),
                    dict(row, last="1998-01-01"), dict(row, move=[0]*5)):
        path.write_bytes(history._json(scan))
        after = dict(ed, rows=[changed, keep], built_at=ed["asof"] + "T23:55:00Z")
        moves_late.drop_cards(tmp_path, ed, after)
        got = json.loads(path.read_bytes())
        assert got["built_at"] == after["built_at"] and got["record"] == scan["record"]
        assert got["coverage"] == {"keep": [2, .25]} and got["looks"] == 4 and got["chance"] == .25
        assert all([c["id"] for c in got[key]] == ["keep"] for key in ("main", "thin"))
    for broken in (b"not json", history._json(dict(scan, built_at="wrong")), history._json(dict(scan, version=2))):
        path.write_bytes(broken)
        moves_late.drop_cards(tmp_path, ed, after)
        assert not path.exists()


def test_weekly_resampling_preserves_cross_market_clusters_and_matched_normals():
    # Two weeks. One contains an identical pair of hits across New Year,
    # and the other a miss. Resampling single cards would allow 1/3 and
    # the wrong width. The weighted baseline differs in the two weeks.
    rows = [history.Result(day, sid, "FX", "main", 1, 2, True, False, hit, normal, z, False)
            for day, sid, hit, normal, z in [("2020-12-31", "A", True, .4, 1.),
                                              ("2021-01-01", "B", True, .5, 3.),
                                              ("2021-01-05", "C", False, .6, -2.)]]
    got = history.summary(rows, "2020-12-28", "2021-01-24")
    assert (got["weeks"], got["n"], got["hits"], got["perWeek"]) == (2, 3, 2, .75)
    assert got["rate"] == 2/3 and got["normal"] == .5
    assert got["hit95"] == [0, 1] and got["edge95"] == pytest.approx([-.6, .55])
    assert got["mean95"] == [-2, 2]
    assert (got["median"], got["mean"], got["gain"], got["loss"], got["worst"]) == (1, 2/3, 2, -2, -2)
    one = history.summary(rows[:2], "2020-12-31", "2021-01-01")
    assert one["weeks"] == 1 and one["loss"] is one["hit95"] is None


def test_record_first_days_tiers_2010_and_vol_are_separate():
    def scored(day, group="FX", tier="main", first=True, later=False):
        return history.Result(day, "A", group, tier, 5, 5, first, True, True, .4, 1, False, later)

    rows = [scored("2009-12-31"), scored("2010-01-01"), scored("2010-01-04", first=False),
            scored("2010-01-05", group="Vol", later=True), scored("2010-01-08", group="Rates", later=None), scored("2010-01-06", tier="thin")]
    got = history.scan_record(rows, {"main": "2009-12-28", "thin": "2010-01-01"}, "2010-01-15")
    assert got["main"]["n"] == 4 and got["allDays"]["main"]["n"] == 5
    assert got["since2010"]["main"]["n"] == got["tradable"]["main"]["n"] == 3
    assert got["tradable2010"]["main"]["n"] == 2 and got["tradable2010"]["thin"]["n"] == 1
    assert got["tradable2010"]["main"]["since"] == "2010-01-01"
    fx, vol, thin = (dict(n=1, hits=hits, normal=.4, weeks=1, since=day) for hits, day in
                     ((0, "2010-01-01"), (1, "2010-01-05"), (0, "2010-01-06")))
    assert got["nextClose"] == dict(main=dict(tradable2010=fx, kinds=dict(FX=fx, Vol=vol)),
                                    thin=dict(tradable2010=thin, kinds=dict(FX=thin)))


def test_next_close_count_starts_one_session_later_and_never_bridges_a_gap():
    values = 100 + np.cumsum(np.random.default_rng(4).normal(size=400))
    days = np.arange("2024-01-01", "2026-01-01", dtype="datetime64[D]")
    days = days[np.is_busday(days)][:400]
    tape = history.measurements(history.core.Series({"id": "X", "unit": "%", "asset_class": "rates"}, days, values),
                                unit="bp")
    tape.clock[200:] += 1  # a missing session
    got = history.Outcomes.at_close(tape, 2)
    assert np.isnan(got.later[199]) and np.isnan(got.later[-1])
    for i in (150, 198, 200, 390):
        assert got.later[i] == pytest.approx((values[i + 3] - values[i + 1]) * 100)


def test_bad_print_reporting_never_changes_headlines_and_ranks_after_filtering():
    rows = [history.Result("2020-02-03", sid, group, "main", 1, 2, True, False, True, .51, .5, undone)
            for sid, group, undone in (("Z", "FX", True), ("Z", "FX", True), ("A", "Equities", False),
                                       ("V", "Vol", False), ("B", "Rates", False))]
    got = history.scan_record(rows, {"main": "2020-01-01"}, "2020-03-01")
    assert got["main"]["n"] == 5 and got["tradable2010"]["main"]["n"] == 4
    detail = json.loads(gzip.decompress(base64.b64decode(got["breakdownGzip"])))["main"]
    assert detail["tradable2010"]["FX"][0] == 2 and "Vol" not in detail["tradable2010"]
    assert detail["withoutGivebacks"]["all"][0] == 3 and detail["withoutGivebacks"]["tradable2010"][0] == 2
    assert detail["top"]["tradable2010"] == dict(all=[["Z", 2], ["A", 1], ["B", 1]],
                                                   withoutGivebacks=[["A", 1], ["B", 1]])


@pytest.mark.parametrize("move,after,unit,undone", [
    (10, -8 / 1.1, "%", False), (10, -8.1 / 1.1, "%", True),
    (-10, 8 / .9, "%", False), (-10, 8.01 / .9, "%", True),
    (20, -16.01, "bp", True), (-20, 16, "bp", False), (10, 15, "pts", False), (10, np.nan, "%", False)])
def test_giveback_uses_the_full_event_and_original_base(move, after, unit, undone):
    assert bool(history.giveback(move, after, unit)) is undone


def test_added_horizons_lookbacks_and_late_delivery(tmp_path):
    from seasonality import moves_dates as dates

    s = synthetic(1500)
    # Same behavior if a second source disputes a close in both prior samples.
    bad = s.n - 27
    s.c[bad] += 300
    # A genuine jump at the end cannot change its own denominator.
    s.c[-1] += 40
    cap = {}
    day = str(s.d[-1])
    r = moves.row("FGBL", "Bonds", "Germany 10Y yield", s, "", s.d[-1].astype(object),
                  captured=cap, doubt=[str(s.d[bad])])
    stamp = dict(rows=[r], asof=day, built_at=day + "T20:00:00Z")
    lines = history.publish(tmp_path, [r], cap, {}, {}, stamp=stamp)
    dates.publish(tmp_path, stamp, lines, cap)
    entry = dates.averages(tmp_path, stamp)[r["id"]]
    assert entry["sheet34"] and entry["first"] == str(s.d[0])
    assert not dates.averages(tmp_path, dict(stamp, built_at=day + "T21:00:00Z"))
    detail = decode((tmp_path / "moves_history/fgbl.json").read_bytes())
    assert detail["move"] == r["move"] + r["m34"] and detail["sigma"] == r["sigma"] + r["s34"]
    assert len(r["move"]) == len(r["sigma"]) == 5 and len(detail["h"]) == len(r["avg"]) == 7

    def snapshot(day):
        data = json.loads((tmp_path / "moves_dates" / f"{day}.json").read_bytes())
        return dates.unpack(data)[0]

    assert snapshot(day)["long"] == entry["long"] and snapshot(day)["avg"] == r["avg"]
    for end in (s.n-1, s.n-4):
        current = snapshot(str(s.d[end]))
        for k, h in enumerate((1, 2, 5, 10, 20, 3, 4)):
            n = 21 if h <= 2 else 126 if h == 20 else 63
            sample = [(j, abs(s.c[j] - s.c[j-h])) for j in range(h, end) if bad not in (j, j-h)]
            base = np.mean([v for j, v in sample if end-h-n < j <= end-h])
            delta = s.c[end] - s.c[end-h]
            assert current["avg"][k] == round(float(base), 6)
            assert (current["move"] + current["m34"])[k] == round(float(delta), 3)
            assert (current["sigma"] + current["s34"])[k] == round(float(delta / (moves.TO_SD * base)), 2)
            for i, years in enumerate((1, 2, 5, 10, 20, None)):
                last = s.d[end].astype(object)
                cutoff = last.replace(year=last.year-years) if years else date.min
                past = [v for j, v in sample if s.d[j].astype(object) >= cutoff]
                assert current["long"][k][i] == round(float(np.mean(past)), 6)
                rank = int(100 * sum(v < abs(delta) for v in past) / len(past))
                assert (current["p"] + current["p34"])[k][i] == rank
    assert "private text" not in json.dumps([r, detail, entry, snapshot(day)])
    with pytest.raises(ValueError):
        dates._encode(stamp, day, [dict(r, close=None)])
    with pytest.raises(ValueError):
        history.save_averages(tmp_path, stamp, {"FGBL": dict(entry, prices=[])})

    s.c[-1] -= 40
    latest = moves.row("FGBL", "Bonds", r["name"], s, "", s.d[-1].astype(object), captured=cap)
    updated = dict(stamp, rows=[latest], built_at=day + "T21:00:00Z")
    moves_late.reissue_averages(tmp_path, stamp, updated, cap)
    dates.late(tmp_path, stamp, updated, cap)
    fresh = dates.averages(tmp_path, updated)[r["id"]]
    assert not fresh["sheet34"] and fresh["m34"] != entry["m34"]
    assert snapshot(day)["p34"] == fresh["p34"] and snapshot(day)["long"] == fresh["long"]
    assert snapshot(day)["s34"] == latest["s34"] and snapshot(day)["avg"] == latest["avg"]


@pytest.mark.parametrize("day,expected", [("2026-03-06", "22:00"), ("2026-03-09", "21:00")])
def test_fx_close_utc_moves_with_the_new_york_clock(day, expected):
    item = dict(id="EURUSD")
    moves.close_time(item, date.fromisoformat(day), "FX", "FX")
    assert item["end"] == f"{day}T{expected}:00Z"


def test_switch_average_uses_the_same_eligible_windows():
    s = synthetic(430)
    s.c[:] = np.arange(s.n)
    s.c[114:] += 300
    d, readings = history.measurements(s, rolls={str(s.d[114])}, raw_only=True, horizons=moves.DAILY)
    assert len(d) == s.n - 1
    for h, values in readings.items():
        assert history.comparison(values[:-1], h) == (50, h)
