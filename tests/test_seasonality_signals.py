"""Attention signals, using only synthetic series and stored moves."""
from datetime import date, timedelta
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
        assert exact[0] and len(exact) == 25 and len(days) == 260
        assert days[:6] == [date(2027, 1, d) for d in (4, 5, 6, 7, 8, sixth)]
    assert date(2027, 1, 31) in signals.sessions("CNY", cut)[0]
    assert date(2027, 1, 31) not in signals.sessions("FX+CNY", cut)[0]
    for cal, year in [(None, 2026), ("FX+INR", 2017)]:
        days, exact = signals.sessions(cal, date(year, 12, 24))
        assert not any(exact) and days[0] > date(year, 12, 25)
        assert all(d.weekday() < 5 and (d.month, d.day) != (1, 1) for d in days)


def test_all_entries_exits_and_year_slots_against_scalar():
    days = np.arange("2010-01-01", "2024-02-29", dtype="datetime64[D]")
    days = days[np.is_busday(days) & (days.astype("datetime64[Y]") != np.datetime64("2021"))]
    meta = dict(id="TEST", asset_class="Rates", unit="bp", calendar="XJPX")
    s = core.Series(meta, days, np.arange(len(days)))
    cut = date(2024, 2, 28)
    docs, _, _ = signals.run([(meta, s)], cut)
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
                assert years[dates[k].year - 2021 - 1] is None and years[-1] is not None
                assert years + [None]*(20-len(years)) == [
                    s.q(s.window(core.shift_year(dates[k], y), h)) for y in range(1, 21)]
        assert doc["placebo"]["real"] == 0


def test_nonpositive_print_keeps_its_session_and_other_views():
    days = np.arange("2019-04-01", "2021-04-01", dtype="datetime64[D]")
    meta = dict(id="TEST", unit="price", asset_class="Commodities")
    values = np.arange(len(days)) + 1
    values[days == np.datetime64("2020-04-20")] = -1
    s = core.Series(meta, days, values)
    docs, _, _ = signals.run([(meta, s)], date(2021, 4, 15))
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
    docs, text, year = signals.run(items, date(2026, 5, 31))
    assert (docs, text, year) == signals.run(items, date(2026, 5, 31))
    for doc in docs[:2]:
        p = doc["placebo"]
        assert p["real"] == 1 and p["repeats"] == 20
        assert 0 <= p["lo"] <= p["mean"] <= p["hi"] <= 1 and p["mean"] < 1
    assert text.count("TEST | Rates | UP") == sum(d["placebo"]["real"] for d in docs)


def test_publication_and_optional_failure(tmp_path, monkeypatch):
    dates = np.arange("2004-01-01", "2026-12-31", dtype="datetime64[D]")
    dates = dates[np.is_busday(dates)]
    m = dict(id="FWD_TEST", name="Test", unit="pips", asset_class="FX", status="ok")
    rows = [(m, dates, np.arange(len(dates))*2)]
    index = dict(asof=str(dates[-1]))
    monkeypatch.setattr(build.screen, "run", lambda *_: dict(n_episodes=0, tests=0))
    meta = build.build(index, rows, tmp_path)
    assert len(meta["signal_blocks"]) == 25
    year = json.loads((tmp_path / "signals_year.json").read_bytes())
    for name in ("signals_year.json", "signals_summary.txt"):
        assert sha256((tmp_path / name).read_bytes()).hexdigest() == meta["sha256"][name]
    for part in range(1, 26):
        label = meta["signal_blocks"][part-1]
        assert year["parts"][part-1] == dict(label, placebo=dict(real=1, counts=[1]*20))
        name = f"signals_{part}.json"
        blob = (tmp_path / name).read_bytes()
        assert sha256(blob).hexdigest() == meta["sha256"][name]
        doc = json.loads(blob)
        assert doc["placebo"] == dict(real=1, mean=1, lo=1, hi=1, repeats=20)
        row, = doc["series"]
        assert label == {"part": part, "from": row["entries"][0], "to": row["entries"][-1]}
        assert all(row[key] == meta["series"][0][key] for key in ("id", "name", "group", "last", "unit", "scale"))
    text = (tmp_path / "signals_summary.txt").read_text()
    assert text.count("FWD_TEST | FX forwards | UP") == text.count("20/20") == 25
    assert text.splitlines()[::2] == [f"Part {p} | as of {dates[-1]} | 1 matches" for p in range(1, 26)]

    def fail(*args):
        raise ValueError

    monkeypatch.setattr(signals, "run", fail)
    refreshed = build.build(index, rows, tmp_path)
    assert refreshed["coverage"]["built"] == 1
    assert "signal_blocks" not in refreshed
    assert not any(k.startswith("signals_") for k in refreshed["sha256"])


def test_calendar_flag_includes_exits_only_in_the_affected_blocks():
    days, flags = signals.sessions("FX+SGD", date(2026, 12, 31))
    assert days[249].year == 2027 and days[259].year == 2028
    assert flags == [1]*24 + [0]


def test_shifted_targets_wrap_only_beyond_the_cutoff():
    cut = date(2026, 12, 31)
    entries = [date(2027, 11, 11), date(2027, 11, 12), date(2027, 12, 31)]
    offsets = np.zeros((2, 21), dtype=int)
    offsets[1] = 30
    targets = signals._targets(entries, offsets, cut)
    assert targets[0, :, 0].tolist() == [d.replace(year=2026) for d in entries]
    assert targets[1, :, 0].tolist() == [cut - timedelta(days=d) for d in (20, 384, 335)]
    assert targets[1, -1, 1] == np.datetime64("2026-01-30")


def test_three_strict_votes_cannot_be_vetoed_by_a_new_loose_vote():
    # Relaxing thresholds preserves every strict vote. With three strict
    # votes, a new opposite vote would have to oppose an adjacent lookback.
    # In nested samples, those two sides would require more than n years
    # even at 80%. Missing years and flat moves cannot help either side.
    n = np.array(core.LOOKBACKS)
    needed = (80*n + 99) // 100
    assert np.all(needed[:-1] + needed[1:] > n[1:])
    # Opposite votes ARE possible across nonadjacent lookbacks. With only
    # two strict votes this would break the superset, hence the floor of 3.
    moves = [40]*4 + [-1]*16
    loose = signals.evaluate(moves, "%", 100, hit=80, minimum=0)
    assert loose["qualifies"].tolist() == [True, True, False, True]
    assert loose["sign"] == 0 and not loose["passed"]
    assert signals.evaluate(moves, "%", 100, hit=80, agree=2)["passed"]
    assert not signals.evaluate(moves, "%", 100, hit=80)["passed"]


def test_grouped_rows_and_nearby_match_every_grid():
    cut = date(2026, 12, 31)
    days = np.arange("2002-01-01", "2027-01-01", dtype="datetime64[D]")
    days = days[np.is_busday(days)]
    rng = np.random.default_rng(76)
    items = []
    for sid, cal, steps in [("RANDOM", "FX+SGD", rng.integers(-5, 6, days.size)),
                            ("DOWN", "FX", -np.ones(days.size)*2)]:
        m = dict(id=sid, calendar=cal, unit="bp", asset_class="Rates")
        items.append((m, core.Series(m, days, steps.cumsum())))
    docs, _, year = signals.run(items, cut)
    assert (year["hit"], year["agree"], len(year["parts"]), len(docs)) == (80, 3, 25, 25)
    assert year["parts"][0]["from"] == "2027-01-04"
    assert year["parts"][-1]["to"] == "2027-12-17"
    for index, market in enumerate(year["series"]):
        assert len(market["days"]) == 260
        # Reconstruct only the compact candidates in their original positions.
        compact = np.full((250, 8, 20), np.nan)
        for k, j, _, _, v in market["rows"]:
            compact[k, j, :len(v)] = v
        expected = []
        for p, doc in enumerate(docs):
            row = doc["series"][index]
            assert row["cal"] == market["cal"][p]
            assert row["entries"] == market["days"][10*p:10*p+10]
            placebo = year["parts"][p]["placebo"]
            counts = placebo["counts"]
            assert len(counts) == 20
            assert doc["placebo"] == dict(real=placebo["real"], mean=sum(counts)/20,
                                           lo=min(counts), hi=max(counts), repeats=20)
            moves = row["moves"]
            padded = np.array([[v + [None]*(20-len(v)) for v in day] for day in moves], dtype=float)
            loose = signals.evaluate(padded, "bp", 10, hit=80, minimum=0)
            kept = compact[10*p:10*p+10]
            for filters in (dict(hit=80, minimum=0), {}):
                full = signals.evaluate(padded, "bp", 10, **filters)
                subset = signals.evaluate(kept, "bp", 10, **filters)
                np.testing.assert_array_equal(full["passed"], subset["passed"])
                assert signals.best(full) == signals.best(subset)
            for i, j in np.argwhere(loose["passed"]).tolist():
                neighbours = [moves[a][b][:10] for a in range(10) for b in range(8)
                              if max(abs(i-a), abs(j-b)) == 1]
                sign = loose["sign"][i, j]
                same = sum(1 for v in neighbours if len(v) == 10 and None not in v
                           and sum(x*sign > 0 for x in v) >= 8)
                expected.append([10*p+i, j, same, len(neighbours), moves[i][j]])
        assert market["rows"] == expected
        if market["id"] == "DOWN":
            # Adjacent global entries 9 and 10 each have only three neighbours
            # at the shortest hold. Neighbours never cross the block boundary.
            assert [r[:4] for r in expected if r[0] in (9, 10) and r[1] == 0] == [
                [9, 0, 3, 3], [10, 0, 3, 3]]


def test_exchange_holidays_of_2027():
    # SSE notice of 31 Dec 2026 and NSE/CMTR/78111. Shanghai has no weekend sessions.
    shanghai = [str(d) for d in signals.sessions("XSHG", date(2026, 12, 31))[0]]
    assert not {"2027-02-11", "2027-02-12", "2027-05-05", "2027-05-08", "2027-10-06", "2027-10-07"} & set(shanghai)
    assert {"2027-02-15", "2027-05-06", "2027-10-08"} <= set(shanghai)
    mumbai = [str(d) for d in signals.sessions("XNSE", date(2026, 12, 31))[0]]
    assert "2027-04-19" not in mumbai and {"2027-04-16", "2027-04-20"} <= set(mumbai)


def test_close_after_the_edition_date_changes_nothing():
    cut = date(2026, 12, 30)
    days = [d for d in np.arange("2006-01-02", "2027-01-01", dtype="datetime64[D]") if np.is_busday(d)]
    meta = dict(id="A", asset_class="Equities", unit="price", calendar="XHKG", status="ok", last="2026-12-31")
    s = core.Series(meta, days, np.exp(np.arange(len(days)) * 0.002))
    early = core.Series(meta, s.d[:-1], s.c[:-1])
    late = core.Series(dict(meta, id="NEW"), ["2026-12-31"], [1.0])
    assert signals.run([(meta, s), (late.meta, late)], cut) == signals.run([(meta, early)], cut)


def test_a_shifted_trade_counts_once():
    days = [d for d in np.arange("2005-01-03", "2027-01-01", dtype="datetime64[D]") if np.is_busday(d)]
    s = core.Series(dict(id="A", asset_class="Rates", unit="bp"), days, np.zeros(len(days)))
    # Friday 12 Dec and Sunday 14 Dec 2025 both enter at Friday's close.
    same = np.array(["2025-12-12", "2025-12-14", "2024-12-13"], dtype="datetime64[D]")
    targets = np.stack([same, same])[:, None, :]
    assert signals._repeated(s, targets)[:, 0].tolist() == [[False]*3, [False, True, False]]


def test_last_five_years_keeps_every_5_of_5_window_of_main_markets():
    cut = date(2026, 12, 31)
    days = np.arange("2016-01-04", "2027-01-01", dtype="datetime64[D]")
    days = days[np.is_busday(days)]
    rng = np.random.default_rng(3)
    closes = np.exp(np.cumsum(rng.normal(0, 0.006, len(days))))
    meta = dict(id="EURUSD", name="EUR/USD", unit="price", asset_class="FX", status="ok")
    s = core.Series(meta, days, closes)
    doc, text = signals.recent([(meta, s), (dict(meta, id="AUDHUF"), s)], cut)
    row, = doc["series"]
    assert doc["holds"] == list(range(1, 11)) and row["id"] == "EURUSD"
    seen = {(i, j): (same, total, moves) for i, j, same, total, moves in row["rows"]}
    way = {}
    for i, day in enumerate(row["days"][:250]):
        for j, h in enumerate(doc["holds"]):
            moves = [s.q(s.window(core.shift_year(date.fromisoformat(day), y), h)) for y in range(1, 21)]
            first = moves[:5]
            way[i, j] = 0 if None in first else int(all(x > 0 for x in first)) - int(all(x < 0 for x in first))
            assert bool(way[i, j]) == ((i, j) in seen)
            if way[i, j]:
                assert seen[i, j][2] == signals._trim([np.nan if x is None else x for x in moves])
    for (i, j), (same, total, _) in seen.items():
        near = [way[a, b] for a in range(i-1, i+2) for b in range(j-1, j+2)
                if (a, b) != (i, j) and a//10 == i//10 and 0 <= a < 250 and 0 <= b < 10]
        assert (same, total) == (near.count(way[i, j]), len(near))
    lines = text.splitlines()[1:]
    assert lines and all(line.startswith("EURUSD | ") and " | 5Y 5/5 " in line for line in lines)
    assert all(abs(float(line.split(" | ")[7].split()[2].rstrip("%"))) >= 0.3 for line in lines)
