"""Attention signals, using only synthetic series and stored moves."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pytest

from seasonality import build, core, signals


CASES = json.loads(Path(__file__).with_name("seasonality_signals.json").read_text())


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["case"])
def test_shared_rule(case):
    unit = case["unit"]
    result = signals.evaluate(case["moves"], unit, 10 if unit == "bp" else 100,
                              case.get("hit", 90), case.get("need", 3), case.get("minimum"))
    assert (result["passed"], result["agree"], result["sign"]) == (case["pass"], case["agree"], case["sign"])
    if case["ten"] is None:
        assert np.isnan(result["med"][2]) and result["hit"][2] == -1
    else:
        assert [result["hit"][2], result["med"][2]] == case["ten"]


def test_best_priorities():
    moves = np.full((10, 8, 20), np.nan)

    def winner():
        return signals.best(signals.evaluate(moves, "%", 100))

    assert winner() is None
    moves[0, 0, :10] = 90
    moves[1, 0] = [40]*9 + [0] + [40]*10
    assert winner() == (1, 0)  # agreement before 10Y hits
    moves[3, 1] = [35]*18 + [0]*2
    assert winner() == (3, 1)  # 10Y before 20Y
    moves[4, 1] = 30
    assert winner() == (4, 1)
    moves[5, 3] = -50
    assert winner() == (5, 3)
    moves[2, 6:] = 50
    assert winner() == (2, 6)
    moves[:] = np.nan
    moves[0, 0, :10] = 90
    moves[1, 0] = [30]*10 + [-30]*10
    assert winner() == (1, 0)  # even a flat 20Y median outranks missing


def test_local_sessions_and_fallback():
    cut = date(2026, 12, 31)
    for calendar, sixth in [("XJPX", 12), ("SGD", 11), ("FX+SGD", 11)]:
        days, exact = signals.sessions(calendar, cut)
        assert exact and len(days) == 30
        assert days[:6] == [date(2027, 1, d) for d in (4, 5, 6, 7, 8, sixth)]
    assert date(2027, 1, 31) in signals.sessions("CNY", cut)[0]
    assert date(2027, 1, 31) not in signals.sessions("FX+CNY", cut)[0]
    for cal, year in [(None, 2026), ("FX+INR", 2017)]:
        days, exact = signals.sessions(cal, date(year, 12, 24))
        assert not exact and days[0] > date(year, 12, 25)
        assert all(d.weekday() < 5 and (d.month, d.day) != (1, 1) for d in days)


def test_all_entries_exits_and_year_slots_against_scalar():
    days = np.arange("2010-01-01", "2024-02-29", dtype="datetime64[D]")
    days = days[np.is_busday(days) & (days.astype("datetime64[Y]") != np.datetime64("2021"))]
    meta = dict(id="TEST", asset_class="Rates", unit="bp", calendar="XJPX")
    s = core.Series(meta, days, np.arange(len(days)))
    cut = date(2024, 2, 28)
    docs, summary = signals.run([(meta, s)], cut)
    dates, _ = signals.sessions("XJPX", cut)
    assert dates[0] == date(2024, 2, 29)
    assert core.shift_year(dates[0], 1) == date(2023, 2, 28)
    for part, doc in enumerate(docs):
        row, = doc["series"]
        assert row["cal"] == 1 and doc["part"] == part + 1
        assert len(row["entries"]) == len(row["moves"]) == len(row["exits"]) == 10
        for i in range(10):
            k = part * 10 + i
            assert row["entries"][i] == str(dates[k])
            for j, h in enumerate(range(3, 11)):
                assert row["exits"][i][j] == str(dates[k+h])
                years = row["moves"][i][j]
                assert years[2] is None and years[-1] is not None
                assert years + [None]*(20-len(years)) == [
                    s.q(s.window(core.shift_year(dates[k], y), h)) for y in range(1, 21)]
        assert doc["placebo"]["real"] == 0


def test_nonpositive_print_keeps_its_session_and_other_views():
    days = np.arange("2019-04-01", "2021-04-01", dtype="datetime64[D]")
    meta = dict(id="TEST", unit="price", asset_class="Commodities")
    values = np.arange(len(days)) + 1
    values[days == np.datetime64("2020-04-20")] = -1
    s = core.Series(meta, days, values)
    docs, _ = signals.run([(meta, s)], date(2021, 4, 15))
    row = docs[0]["series"][0]
    assert s.label == "pts" and row["unit"] == "%"
    assert row["moves"][0][1][0] is None  # exit on the 20th
    assert row["moves"][2][0][0] is None  # entry on the 20th
    i = s.at_or_before(date(2020, 4, 16))
    assert row["moves"][0][2][0] == round(10000 * (values[i+5]/values[i]-1))


def test_cross_orientation_intersection_and_existing_history():
    days = np.arange("2025-01-01", "2025-02-01", dtype="datetime64[D]")
    items = []
    for i, sid in enumerate(["USDCNH", "USDCHF", "USDCAD", "EURUSD", "GBPUSD", "USDSGD"]):
        meta = dict(id=sid, status="mismatch" if i else "ok", stale=int(i > 0))
        d = days[1:-1] if i else np.delete(days, 3)
        items.append((meta, core.Series(meta, d, np.arange(len(d))+i+1)))
    made = list(signals.crosses(items))
    assert [m["id"] for m, _ in made] == ["CHFCNH", "CADCNH", "EURCNH", "GBPCNH", "SGDCNH"]
    for (m, s), (leg, other) in zip(made, items[1:]):
        assert m["derived"] == 1 and m["calendar"] == "FX"
        assert (m["last"], m["status"], m["stale"]) == (str(days[-2]), "mismatch", 1)
        np.testing.assert_array_equal(s.d, np.delete(days[1:-1], 2))
        base = items[0][1].c[1:-1]
        quote = np.delete(other.c, 2)
        np.testing.assert_allclose(s.c, base * quote if leg["id"].endswith("USD") else base / quote)
    assert len(list(signals.crosses(items + made[:1], {"CADCNH"}))) == 3


def test_placebo_breaks_a_calendar_pattern_and_counts_each_market_once():
    days = np.arange("2000-01-01", "2026-06-01", dtype="datetime64[D]")
    days = days[np.is_busday(days)]
    # Every June session moves up. A shift of 30–330 days misses the pattern
    # for nearly every entry, even though dozens of real windows pass.
    changes = (days.astype("datetime64[M]").astype(int) % 12 == 5).astype(float)
    m = dict(id="TEST", unit="bp", asset_class="Rates")
    items = [(m, core.Series(m, days, changes.cumsum()))]
    docs, text = signals.run(items, date(2026, 5, 31))
    assert (docs, text) == signals.run(items, date(2026, 5, 31))
    for doc in docs:
        p = doc["placebo"]
        assert p["real"] == 1 and p["repeats"] == 20
        assert 0 <= p["lo"] <= p["mean"] <= p["hi"] <= 1 and p["mean"] < 1
    assert text.count("TEST | Rates | UP") == 2


def test_publication_and_optional_failure(tmp_path, monkeypatch):
    dates = np.arange("2004-01-01", "2026-12-31", dtype="datetime64[D]")
    dates = dates[np.is_busday(dates)]
    m = dict(id="FWD_TEST", name="Test", unit="pips", asset_class="FX", status="ok")
    rows = [(m, dates, np.arange(len(dates))*2)]
    index = dict(asof=str(dates[-1]))
    monkeypatch.setattr(build.screen, "run", lambda *_: dict(n_episodes=0, tests=0))
    meta = build.build(index, rows, tmp_path)
    for part in (1, 2):
        name = f"signals_{part}.json"
        blob = (tmp_path / name).read_bytes()
        assert sha256(blob).hexdigest() == meta["sha256"][name]
        doc = json.loads(blob)
        assert doc["placebo"] == dict(real=1, mean=1, lo=1, hi=1, repeats=20)
        row, = doc["series"]
        assert all(row[key] == meta["series"][0][key] for key in ("id", "name", "group", "last", "unit", "scale"))
    text = (tmp_path / "signals_summary.txt").read_text()
    assert text.count("FWD_TEST | FX forwards | UP") == text.count("20/20") == 2

    def fail(*args):
        raise ValueError

    monkeypatch.setattr(signals, "run", fail)
    refreshed = build.build(index, rows, tmp_path)
    assert refreshed["coverage"]["built"] == 1
    assert not any(k.startswith("signals_") for k in refreshed["sha256"])
