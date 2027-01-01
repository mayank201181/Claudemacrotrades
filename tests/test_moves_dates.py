"""Offline checks of the date files, including the union with published event/next columns."""
from datetime import date
import json
import math

import numpy as np
import pytest

from seasonality import core, moves, moves_dates as dates, moves_history as history, moves_late, moves_sources as sources


def days(n, end="2026-12-24"):
    return np.busday_offset(np.datetime64(end), np.arange(1-n, 1))


def market(sid, d, c, *, calendar="", unit="bp", contract="", doubt=(), books=None):
    group = "Rates" if unit == "bp" else "Commodities"
    meta = dict(id=sid, unit=unit, asset_class=group, source="never echo", _books=books or {})
    s, cap = core.Series(meta, d, c), {}
    row = moves.row(sid, group, sid, s, calendar, s.d[-1].astype(object),
                    captured=cap, contract=contract, doubt=doubt)
    return row, cap[id(row)]


def snapshots(tmp_path, *examples, inputs=None):
    """Use the real public ranks and privacy decisions, never the network."""
    rows = [row for row, _ in examples]
    cap = {id(row): tape for row, tape in examples}
    doc = dict(asof="2026-12-24", built_at="2026-12-24T23:00:00Z", rows=rows)
    inputs = inputs or {}
    lines = sources.prepare(rows, cap, inputs, moves.long_histories(inputs), seconds=0)
    details, ranks, avg = {}, {}, {}
    for row in rows:
        key = row["id"]
        avg[key] = {}
        details[key], ranks[key] = history.detail(row, lines[key], cap[id(row)], averages=avg[key])
    history.save_averages(tmp_path, doc, avg)
    (tmp_path / "moves_rank.json").write_bytes(history._json(dict(rows=ranks)))
    dates.publish(tmp_path, doc, lines, cap)
    return doc, details, read(tmp_path, doc)


def read(folder, doc):
    index = json.loads((folder / "moves_dates.json").read_text())
    assert index["built_at"] == doc["built_at"] and index["asof"] == doc["asof"]
    rows = {}
    for item in index["dates"]:
        d = item["date"]
        data = json.loads((folder / f"moves_dates/{d}.json").read_text())
        assert data["date"] == d and data["built_at"] == doc["built_at"] and data["asof"] == doc["asof"]
        rows[d] = {r["id"]: r for r in data["rows"]}
        assert len(rows[d]) == item["count"] == len(data["rows"])
    assert list(rows) == sorted(rows, reverse=True)
    return rows


def slow(d, c, excluded):
    """Independent regular-session calculation, on the supplied prefix only."""
    end = len(c) - 1
    values, sigmas, ranks = [], [], []
    for h, n in [(1, 21), (2, 21), (5, 63), (10, 63), (20, 126)]:
        move = c[end] - c[end-h]
        values.append(round(float(move), 3))
        past = [(j, abs(c[j] - c[j-h])) for j in range(h, end)
                if str(d[j]) not in excluded and str(d[j-h]) not in excluded]
        base = [v for j, v in past if end-h-n < j <= end-h]
        sigmas.append(round(float(move / (math.sqrt(math.pi / 2) * sum(base) / len(base))), 2))
        percentiles = []
        for y in (1, 2, 5, 10, 20, None):
            day = d[end].astype(object)
            cutoff = day.replace(year=day.year-y) if y else date.min
            sample = [v for j, v in past if d[j].astype(object) >= cutoff]
            score = sum(0.5 if abs(v - abs(move)) <= 1e-12 else int(v < abs(move)) for v in sample)
            percentiles.append(None if len(sample) < 120 or {str(d[end]), str(d[end-h])} & excluded
                               else math.floor(100 * score / len(sample)))
        ranks.append(percentiles)
    return values, sigmas, ranks


def test_six_calendar_lookbacks_disputes_and_all_horizons_are_prefix_only(tmp_path):
    d = days(5500)
    c = 816423.25 + np.cumsum(np.resize([1, -3, 2, 0.25, 0.5, -0.5, -1], len(d)))
    c[-600:] += np.resize([.125, -.25, .5], 600)
    c[-13] += 50
    bad = {str(d[-13]), str(d[-29])}
    cut = len(d)-11
    day = str(d[cut])
    row, cap = market("Q", d, c, doubt=bad)
    _, _, files = snapshots(tmp_path, (row, cap))
    got = files[day]["Q"]
    assert len(files) == 60
    assert (got["move"], got["sigma"], got["p"]) == slow(d[:cut+1], c[:cut+1], bad)
    assert got["disputed"] == [str(d[-13])] and got["p"][1] == [None] * 6
    assert "disputed" not in files[str(d[-14])]["Q"]
    assert files[str(d[-13])]["Q"]["p"] == dates.EMPTY
    rank = json.loads((tmp_path / "moves_rank.json").read_text())["rows"]["Q"]
    today = files[row["last"]]["Q"]
    assert today["move"] == row["move"] and today["sigma"] == row["sigma"] and today["p"] == rank["p"]
    c[cut+1:] *= np.arange(2, len(c) - cut + 1)
    _, _, changed = snapshots(tmp_path, market("Q", d, c, doubt=bad | {str(d[-1])}))
    assert all(changed[key] == files[key] for key in files if key <= day)


def test_later_negative_price_cannot_change_units_or_ranks(tmp_path):
    d = days(300)
    c = 40 + .1 * np.arange(300)
    _, _, original = snapshots(tmp_path, market("Q", d, c, unit="price"))
    c[-1] = -1
    _, _, later = snapshots(tmp_path, market("Q", d, c, unit="price"))
    x = later[str(d[-2])]["Q"]
    assert x.pop("unit") == "%" and x == original[str(d[-2])]["Q"] and x["move"][0] == .143


def test_holiday_gap_weekend_threshold_missing_count_and_known_answer(tmp_path):
    d = days(300, "2026-12-28")
    a = market("A", np.delete(d, [-3, -2]), np.arange(298), calendar="PLN")
    b = market("B", d, np.arange(300))
    c = market("C", ["2026-12-23", "2026-12-24", "2026-12-27"], [1, 3, 5])
    _, _, files = snapshots(tmp_path, a, b, c)
    assert "2026-12-27" not in files
    assert set(files["2026-12-24"]) == {"B", "C"}
    assert set(files["2026-12-23"]) == {"A", "B", "C"}
    assert set(files["2026-12-28"]) == {"A", "B"}
    latest = files["2026-12-28"]["A"]
    assert latest["from"] == "2026-12-23" and latest["move"][0] == 1
    assert "from" not in files["2026-12-28"]["B"]
    past = files["2026-12-23"]["B"]
    assert past["move"] == [1, 2, 5, 10, 20] and past["sigma"] == [.8] * 5 and past["p"] == [[50] * 6] * 5
    assert dates._dates({"2026-12-26": 9, "2026-12-27": 10, "2026-12-25": 1}, 100) == ["2026-12-27", "2026-12-25"]


def test_delivery_choice_uses_only_past_volume_and_never_the_roll_jump(tmp_path):
    d = days(400)
    a, b = 100 + np.arange(len(d)) % 2, 200 + np.arange(len(d)) % 3
    va, vb = np.ones(400), np.zeros(400)
    vb[-3:] = 10
    books = {"CLG27.NYM": (d, a, va), "CLH27.NYM": (d, b, vb)}
    inputs = {"WTI": (dict(id="WTI", asset_class="Commodities", unit="price", _rolls=[str(d[-4])]),
                      d, np.where(d < d[-4], a, b))}
    def build():
        q = market("CL", d[-200:], b[-200:], unit="price", books=books, contract="CLH27, last trade")
        return snapshots(tmp_path, q, inputs=inputs)[2]
    files = build()
    assert files[str(d[-1])]["CL"]["contract"] == "CLH27, last trade"
    assert files[str(d[-3])]["CL"]["contract"] == "CLH27"
    assert files[str(d[-3])]["CL"]["move"][0] == round(100 * (b[-3] / b[-4] - 1), 3)
    old = files[str(d[-4])]["CL"]
    assert old["contract"] == "CLG27" and old["move"][0] == round(100 * (a[-4] / a[-5] - 1), 3)
    va[-3:] *= 2
    b[-3:] *= 10
    assert build()[str(d[-4])]["CL"] == old


@pytest.mark.parametrize("n", [10, 21, 22, 42, 44, 100, 165, 650])
def test_privacy_across_every_file_and_horizon(tmp_path, n):
    d = days(n)
    c = 816423.25 + np.cumsum(np.resize([100, 1, 1, 1], n))
    doc, details, files = snapshots(tmp_path, market("Q", d, c))
    pos = {str(day): j for j, day in enumerate(d)}
    graph = [set() for _ in d]

    def link(i, j):
        graph[i].add(j)
        graph[j].add(i)

    for day, rows in files.items():
        assert set(rows["Q"]) <= {"id", "move", "sigma", "p", "first", "private"}
        r, = dates.unpack(json.loads((tmp_path / f"moves_dates/{day}.json").read_bytes()))
        assert set(r) <= set(rows["Q"]) | {"m34", "s34", "p34", "avg", "long"}
        for h, v, z, p in zip(moves.DAILY, r["move"] + r["m34"], r["sigma"] + r["s34"], r["p"] + r["p34"], strict=True):
            if v is not None:
                link(pos[day]-h, pos[day])
            else:
                assert z is None and p == [None] * 6
    current = doc["rows"][0]
    for h, col, value in zip(moves.DAILY, details["Q"]["h"], current["move"] + current["m34"], strict=True):
        if value is not None:
            link(n-1-h, n-1)
        for end, start, _, v, _, one, two, five, *_ in col["events"]:
            if v is not None:
                link(pos[start], pos[end])
            for delta, change in zip((1, 2, 5), (one, two, five)):
                if change is not None:
                    link(pos[end], pos[end]+delta)
    seen = set()
    for i in range(n):
        if i in seen:
            continue
        component, pending = set(), {i}
        while pending:
            k = pending.pop()
            component.add(k)
            pending.update(graph[k] - component)
        assert len(component) < min(n, 120, max(21, n // 2))
        seen.update(component)
    assert "816423" not in str(files) and "never echo" not in str(files)
    assert any(r["Q"].get("private") for r in files.values()) == (n < 165)


def test_late_settlements_replace_same_day_fixing_and_add_close_without_changing_other_rows(tmp_path, monkeypatch):
    d = days(185)
    c = 300 + np.arange(len(d)) % 3
    german, cap = market("DE10Y", d, c, contract="midday fixing")
    jp, jc = market("CRV_JP_GOV_10Y", d[:-1], c[:-1])
    rest = [market(f"R{i}", d, c) for i in range(100)]
    # Use the same 100 independent markets that moves.edition requires.
    doc, _, files = snapshots(tmp_path, (german, cap), (jp, jc), *rest)
    doc.update(late=[], short=[], missing=[])
    moves.save(tmp_path, doc, {})
    before = files[str(d[-1])]
    assert before["DE10Y"]["contract"] == "midday fixing" and jp["id"] not in before
    settled = dict(german, id="FGBL", contract="FGBLH27", move=[3, 1, 2, 3, 4])
    jgb = dict(jp, last=str(d[-1]), move=[-1, 1, 2, 3, 4])
    monkeypatch.setattr(moves_late, "japan", lambda *_: ([jgb], False))
    monkeypatch.setattr(moves_late, "euro", lambda *_: ([settled], False))
    assert moves_late.main(tmp_path) == 0
    after = json.loads((tmp_path / "moves.json").read_text())
    fresh = read(tmp_path, after)
    latest = fresh[str(d[-1])]
    assert len(latest) == 102 and "DE10Y" not in latest
    for r in (jgb, settled):
        got = latest[r["id"]]
        assert got["move"] == r["move"] and got["sigma"] == r["sigma"] and got["p"] == dates.EMPTY
    assert latest["R0"] == before["R0"] and latest["FGBL"]["contract"] == "FGBLH27"
    old = fresh[str(d[-2])]
    assert old["FGBL"]["late"] and old["FGBL"]["contract"] == "midday fixing"
    assert old[jp["id"]]["late"] and old["R0"] == files[str(d[-2])]["R0"]
    (tmp_path / "moves_dates.json").write_text("broken")
    assert moves_late.main(tmp_path) == 0 and not (tmp_path / "moves_dates.json").exists()
    assert json.loads((tmp_path / "moves.json").read_text())["rows"] == after["rows"]


def test_optional_failure_does_not_rewrite_saved_edition_ranks_or_histories(tmp_path, monkeypatch, capsys):
    d = days(185).astype(str).tolist()
    rows = [(dict(id=sid, unit="price", asset_class="FX"), d, (100 + np.arange(len(d)) % 5).tolist())
            for sid in [*moves.USD_PAIRS, *moves.CROSSES, *moves.INDICES]]
    saved = {}

    def capture(out, *args):
        saved.update({p: p.read_bytes() for p in out.rglob("*.json")})
        assert out / "moves.json" in saved and out / "moves_rank.json" in saved
        assert out / "moves_history/usdjpy.json" in saved

    def broken(*args):
        raise ValueError("never echo 816423.25")

    monkeypatch.setattr(history, "publish_scan", capture)
    monkeypatch.setattr(dates, "_write", broken)
    doc = moves.write(dict(asof=d[-1]), rows, tmp_path, lambda *_: ([], [], {}), lambda *_: None)
    assert saved and all(path.read_bytes() == data for path, data in saved.items())
    assert json.loads((tmp_path / "moves.json").read_text()) == doc and not (tmp_path / "moves_dates.json").exists()
    log = capsys.readouterr().out
    assert "dates unavailable" in log and "816423" not in log and "never echo" not in log


def test_edition_size_budget_and_timeout(tmp_path, monkeypatch):
    d = days(300)
    sample = market("Q", d, 816423.25 + np.arange(len(d)) % 7)
    r, captured = sample
    doc, _, files = snapshots(tmp_path, sample)
    assert len(files) == 60
    large = {day: [dict(rows["Q"], id=f"MARKET_{i}") for i in range(361)] for day, rows in files.items()}
    dates._write(tmp_path, dict(doc, rows=large[r["last"]]), large)
    sizes = [p.stat().st_size for p in (tmp_path / "moves_dates").glob("*.json")]
    assert max(sizes) < 180_000 and sum(sizes) < 9_000_000
    assert (tmp_path / "moves_dates.json").stat().st_size < 3000
    cap = {id(r): captured}
    line = sources.prepare([r], cap, {}, {})["Q"]
    history.detail(r, line, captured)
    for limit, error in [("MAX_DAY", ValueError), ("MAX_TOTAL", ValueError), ("MAX_SECONDS", TimeoutError)]:
        with monkeypatch.context() as patch:
            patch.setattr(dates, limit, 0)
            with pytest.raises(error):
                dates.publish(tmp_path, doc, {"Q": line}, cap)
            assert not (tmp_path / "moves_dates.json").exists()


def test_join_uses_only_overlap_through_the_chosen_close(tmp_path):
    d = days(450)
    cash = 125 + np.sin(np.arange(len(d)))
    # A change of basis in the last month makes the *latest* join fail.
    # Older cuts must still admit the earlier, matching cash prefix.
    old = {"CRV_DE_GOV_10Y": (dict(id="CRV_DE_GOV_10Y", unit="bp", asset_class="Rates"), d, cash)}
    def build(changes):
        row, captured = market("FGBL", d[-200:], changes)
        row["name"] = "Germany 10Y yield"
        return snapshots(tmp_path, (row, captured), inputs=old)[2]
    x = cash[-200:].copy()
    day = str(d[-24])
    normal = build(x)
    x[-20::2] += 100
    different = build(x)
    assert different[str(d[-1])]["FGBL"]["first"] == str(d[-200])
    assert different[day] == normal[day] and different[day]["FGBL"]["first"] == str(d[0])


def test_another_delivery_cannot_inherit_todays_contract_archive(tmp_path):
    d = days(400)
    p = 100 + np.arange(len(d)) % 3
    books = {"KEH27.CBT": (d[-89:], p[-89:], np.ones(89))}
    row, captured = market("KE", d[-150:], p[-150:], books=books, unit="price", contract="KEK27")
    line = sources.Line(captured[0], "", False, set(), set(), set(), [], None)
    assert sources._extend(line, (d, p), "%")
    _, rank = history.detail(row, line, captured)
    (tmp_path / "moves_rank.json").write_bytes(history._json(dict(rows={"KE": rank})))
    doc = dict(asof=str(d[-1]), built_at="2026-12-25T00:00:00Z", rows=[row])
    dates.publish(tmp_path, doc, {"KE": line}, {id(row): captured})
    files = read(tmp_path, doc)
    assert files[str(d[-1])]["KE"]["first"] == str(d[0])
    earlier = files[str(d[-2])]["KE"]
    assert earlier["contract"] == "KEH27" and earlier["first"] == str(d[-89]) and earlier["p"] == dates.EMPTY


def test_late_first_close_creates_new_file_and_retires_the_oldest_date(tmp_path):
    d = days(180)
    row, cap = market("FGBL", d[:-1], np.arange(179))
    before, _, files = snapshots(tmp_path, (row, cap))
    next_row, next_cap = market("FGBL", d, np.arange(180))
    after = dict(before, built_at="2026-12-25T02:00:00Z", rows=[next_row])
    dates.late(tmp_path, before, after, {id(next_row): next_cap})
    fresh = read(tmp_path, after)
    assert max(fresh) == str(d[-1]) and min(files) not in fresh and len(fresh) == 60
    assert {f.stem for f in (tmp_path / "moves_dates").glob("*.json")} == set(fresh)
