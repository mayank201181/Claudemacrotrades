"""Which side of its past year each desk row's market is on. Generated inputs only, no network."""
from datetime import UTC, date, datetime, timedelta
import io
import json
import sys
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit

import pytest

from attention import desk, place
from attention.score import write_report

NOW = datetime(2026, 12, 17, 6, 23, tzinfo=desk.SGT)
DAY = "2026-12-16"


def row(tab, instrument, **x):
    label = f"{instrument.replace('__', ' up / ')} · sample"
    return dict(tab=tab, id=instrument, label=label, reason="p99 vs 400 earlier readings", signal="EXTREME HIGH",
                score=90., obs_date=DAY, stale=False, age=0, pctl=99, z=3.1, chg_1w_sd=None, chg_1m_sd=-.3,
                x=dict(instrument=instrument, n=400, stale_after=(NOW + timedelta(days=1)).isoformat(), **x))


def edition(*rows, **kw):
    return dict(rows=list(rows), count=len(rows), built_at=NOW.isoformat(), as_of="2026-12-17", **kw)


def marks(tmp_path, rows, places, fetch=None):
    write_report(tmp_path / "desk_attention.json", edition(*rows))
    place.mark(tmp_path, {"technicals": edition(places=places)}, NOW, fetch=fetch)
    saved = json.loads((tmp_path / "desk_attention.json").read_text())["rows"]
    return [[(p.get("name"), p["pct"], p["date"]) for p in r.get("places", [])] for r in saved]


def test_each_row_names_the_market_that_its_label_leaves_open(tmp_path):
    rows = [
        row("technicals", "EURJPY", frame="W"),
        row("hybrid", "BRENT_FUT__US10Y", a="BRENT_FUT", b="US10Y"),
        row("vol", "USDJPY"), row("vol", "NDX"),
        row("cftc", "BOND"), row("cftc", "ULTRA10"), row("cftc", "EURUSD"),
        row("scanner", "UST10 fut"), row("scanner", "US10Y"),
        row("moves", "NATGAS__USDINR"),
        row("trend", "KOSPI_SPX", place=88.),  # Only its own tab carries a ratio.
        row("analogs", "AU2Y"),                # Nobody has it.
    ]
    places = {k: [DAY, v] for k, v in dict(EURJPY=3.9, BRENT=50., UST10Y=60., UST30Y=70., USDJPY=80.5, NDX=55,
                                           EURUSD=2.5, NATGAS=20.5, USDINR=44.8).items()}
    # Technicals writes the yields as US10Y. A row can write them as UST10Y, and the other way round.
    places["US10Y"] = places.pop("UST10Y")
    assert marks(tmp_path, rows, places) == [
        [(None, 3.9, DAY)],
        [("BRENT", 50., DAY), ("US10Y", 60., DAY)],
        [("USDJPY spot", 80.5, DAY)], [("NDX level", 55, DAY)],
        [("UST30Y yield", 70., DAY)], [("UST10Y yield", 60., DAY)], [(None, 2.5, DAY)],
        [("UST10Y yield", 60., DAY)], [(None, 60., DAY)],
        [("NATGAS", 20.5, DAY), ("USDINR", 44.8, DAY)],
        [(None, 88., DAY)],
        [],
    ]


def test_first_source_with_the_market_wins_and_bad_places_are_dropped(tmp_path):
    rows = [row("trend", "AUDUSD", place=11.), row("analogs", "XLE"), row("analogs", "LQD"), row("vol", "EEM"),
            row("cftc", "MSEM"), row("analogs", "GBPCNH")]
    asked = []

    def fetch(symbols, now):
        asked.append((symbols, now))
        return {"XLE": (DAY, 71.), "LQD": ("2026-12-01", 9.), "EEM": (DAY, 33.)}

    assert marks(tmp_path, rows, {"AUDUSD": [DAY, 14.1]}, fetch) == [
        [(None, 14.1, DAY)], [(None, 71., DAY)],
        [],  # More than two weeks old.
        [("EEM level", 33., DAY)], [("EEM", 33., DAY)],
        []]  # Yahoo's daily FX close is no 17:00 New York close.
    assert asked == [(["EEM", "LQD", "XLE"], NOW)]  # One name each, nothing that is already known.
    one = [row("technicals", "EURJPY")]
    for bad in (["2026-12-18", 5], [DAY, 101], [DAY, -1], [DAY, None], [DAY, True], [DAY, "5"], [DAY], "x", None, ["x", 5]):
        assert marks(tmp_path, one, {"EURJPY": bad}) == [[]]
    for bad in (None, [], "x", 3):
        assert marks(tmp_path, one, bad) == [[]]


def test_a_close_that_misses_a_session_is_marked_late():
    for day, close, late in (("2026-12-17", "2026-12-16", False), ("2026-12-17", "2026-12-15", True),
                             ("2026-12-21", "2026-12-18", False), ("2026-12-21", "2026-12-17", True),
                             ("2026-12-17", "2026-12-17", False)):  # Asia has closed when the list is refreshed at night.
        mark, = place.enrich(dict(as_of=day, rows=[row("technicals", "EURJPY")]), {"EURJPY": [close, 5.]})["rows"][0]["places"]
        assert mark.get("late", False) is late and mark["date"] == close


def test_a_failed_fetch_keeps_the_other_marks_and_every_row(tmp_path, capsys):
    def fetch(*args):
        raise URLError("sensitive address")

    rows = [row("technicals", "EURJPY"), row("analogs", "XLE")]
    assert marks(tmp_path, rows, {"EURJPY": [DAY, 3.9]}, fetch) == [[(None, 3.9, DAY)], []]
    out = capsys.readouterr().out
    assert "URLError" in out and "sensitive" not in out
    saved = json.loads((tmp_path / "desk_attention.json").read_text())
    assert [{k: v for k, v in r.items() if k != "places"} for r in saved["rows"]] == rows


def run(monkeypatch, mirror, out):
    monkeypatch.setattr(sys, "argv", ["desk", "--root", str(mirror), "--out", str(out), "--now", NOW.isoformat()])
    desk.main()
    return {p.name: p.read_text() for p in out.iterdir()}


def test_the_job_marks_both_lists_and_changes_nothing_else(tmp_path, monkeypatch, capsys):
    mirror = tmp_path / "in"
    technicals = [row("technicals", "EURJPY", frame="W", study="rsi", n_low=10, n_high=0),
                  row("technicals", "USDJPY", frame="D")]
    write_report(mirror / "technicals/attention.json", edition(*technicals, places={"EURJPY": [DAY, 3.9]}))
    write_report(mirror / "trend/attention.json", edition(row("trend", "KOSPI_SPX", place=88.)))
    monkeypatch.setattr(place, "urlopen", lambda *a, **kw: pytest.fail("offline only"))
    files = run(monkeypatch, mirror, tmp_path / "out")
    rows = {r["id"]: r for r in json.loads(files["desk_attention.json"])["rows"]}
    assert rows["EURJPY"]["places"] == [dict(date=DAY, pct=3.9)] and rows["EURJPY"]["x"]["n_low"] == 10
    assert rows["KOSPI_SPX"]["places"] == [dict(date=DAY, pct=88.)] and "places" not in rows["USDJPY"]
    for r in json.loads(files["potential_trades.json"])["rows"]:
        assert r.get("places") == rows[r["id"]].get("places")

    def fault(*args, **kwargs):
        raise RuntimeError("sensitive")

    capsys.readouterr()
    monkeypatch.setattr(place, "mark", fault)
    plain = run(monkeypatch, mirror, tmp_path / "plain")
    assert "Places in the yearly range skipped: RuntimeError" in (out := capsys.readouterr().out) and "sensitive" not in out
    assert set(plain) == set(files)
    for name, text in plain.items():
        if name.endswith(".txt"):
            assert text == files[name]  # The Takeaways read these.
            continue
        marked = json.loads(files[name])
        for r in marked["rows"]:
            r.pop("places", None)
        assert marked == json.loads(text)


def test_yahoo_uses_completed_daily_closes_in_small_batches(monkeypatch):
    days = [date(2026, 12, 16) - timedelta(days=i) for i in range(370)][::-1]
    stamps = [int(datetime(d.year, d.month, d.day, 14, 30, tzinfo=UTC).timestamp()) for d in days]
    rising = [float(i) for i in range(370)]
    tomorrow = stamps[-1] + 86400
    good = dict(timestamp=stamps + [tomorrow], close=rising + [-50.])  # The session under way is not a close.
    urls = []

    def reply(request, timeout):
        assert request.get_header("User-agent") == "Mozilla/5.0" and timeout == 10
        query = parse_qs(urlsplit(request.full_url).query)
        urls.append(names := query["symbols"][0].split(","))
        evening = int(datetime(2026, 12, 16, 23, 5, tzinfo=UTC).timestamp())  # 18:05 New York.
        special = {"^NZ50": dict(timestamp=[t - 57600 for t in stamps], close=rising),
                   "PL=F": dict(timestamp=[t - 34200 for t in stamps] + [evening], close=rising + [-50.]),
                   "BLANK": dict(timestamp=stamps, close=rising[:-1] + [None]),
                   "NEW": dict(timestamp=stamps[-60:], close=rising[-60:]), "ODD": dict(timestamp=stamps),
                   "NONE": None}
        return io.BytesIO(json.dumps({s: special.get(s, good) for s in names if s != "GONE"}).encode())

    monkeypatch.setattr(place, "urlopen", reply)
    found = place.yahoo(["XLE", "^NZ50", "BLANK", "NEW", "ODD", "NONE", "GONE"], NOW)
    assert found == {"XLE": (DAY, 100.), "^NZ50": (DAY, 100.), "BLANK": ("2026-12-15", 100.)}
    assert place.yahoo(["PL=F"], NOW + timedelta(hours=1)) == {"PL=F": (DAY, 100.)}
    # 22:23 UTC: New York has closed, Bitcoin's UTC day has not.
    assert place.yahoo(["BTC-USD", "XLE"], NOW) == {"BTC-USD": ("2026-12-15", 100.), "XLE": (DAY, 100.)}
    urls.clear()
    assert len(place.yahoo([f"S{i}" for i in range(130)], NOW)) == 100
    assert [len(names) for names in urls] == [20] * 5


def test_every_analogs_market_has_a_source_for_its_side():
    from analogs.markets import MARKETS
    from technicals import feeds

    def key(name):
        return place._key(name)

    published = {key(k) for k in feeds.assets()}
    for name, (ticker, _, kind, _) in MARKETS.items():
        if key(name) not in published and not place._fx(key(name)):
            assert place.YAHOO.get(key(name)) == ticker, name
