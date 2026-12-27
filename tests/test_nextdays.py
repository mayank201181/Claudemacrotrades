"""Watch > Next 2 days: calendars, facts, the season window and the edition. Offline."""
import base64
import gzip
import json
import math
import re
from datetime import UTC, date, datetime, timedelta

import pytest

from nextdays import build as B
from nextdays import calendar as C
from nextdays import markets as M

NOW = datetime(2026, 12, 26, 14, 0, tzinfo=UTC)
TYPES = C.study()
END = NOW + timedelta(days=12)


def row(kind, day, trust, **x):
    return dict(type=kind, t=C.usual(TYPES, kind, day), trust=trust, **x)


def imf_doc(desc, month, day):
    months = [None] * 13
    months[month] = {"Day": day}
    return [{"CategoryDesc": desc, "MonthValues": months}]


def test_the_study_is_complete_and_carries_no_level():
    assert len(TYPES) == 92
    assert [sum(v["tier"] == t for v in TYPES.values()) for t in ("clear", "some", "none")] == [19, 35, 38]
    for v in TYPES.values():
        assert len(v["markets"]) <= 3 and re.fullmatch(r"\d\d:\d\d", v["time"])
        assert all(m["est"] >= 1.05 and set(m) <= {"m", "est", "r24", "n24", "ab24", "r4", "n4", "rL", "nL"} for m in v["markets"])
    hand = [r for r in C.hand(TYPES) if r["type"] == "US_ISM_M"]
    assert hand[0]["t"] == datetime(2027, 1, 5, 15, 0, tzinfo=UTC)


def test_the_most_trusted_day_wins_and_the_other_is_kept():
    five, four = date(2027, 1, 5), date(2027, 1, 4)
    got = C.merge([row("US_ISM_M", four, "consensus", cons="48.1", prev="48.0"), row("US_ISM_M", five, "hand"),
                   row("US_ISM_M", date(2027, 2, 1), "official")], NOW, END)
    assert len(got) == 1
    assert (got[0]["t"].date(), got[0]["cons"], got[0]["trust"]) == (five, "48.1", "hand")
    assert {t.date() for t in got[0]["also"]} == {four}
    # An estimate gives way to any calendar and is never listed as a second opinion.
    got = C.merge([row("ES_CPI", date(2026, 12, 30), "estimate"), row("ES_CPI", date(2026, 12, 29), "calendar")], NOW, END)
    assert (got[0]["t"].date(), got[0]["also"]) == (date(2026, 12, 29), set())


def test_the_consensus_calendar_keeps_units_and_leaves_parts_out():
    def ev(country, title, at="2026-12-30T14:45:00.000Z", importance=0, **x):
        return dict(country=country, title=title, date=at, importance=importance, **x)
    key = TYPES["US_CHICAGO"]["tv"][0]
    doc = dict(events=[ev(*key, forecast=55.9, previous=57.4), ev("US", "3-Month Bill Auction"), ev("BR", "GDP"),
                       ev("US", "7-Year Note Auction Allotted at High"), ev("GB", "Mortgage Approvals", forecast=54, scale="K", unit=""),
                       ev("US", "Minor", importance=-1), ev("US", "Too late", at="2027-03-01T00:00:00Z")])
    rows, small = C.tradingview(TYPES, NOW, END, doc)
    assert [(r["type"], r["cons"], r["prev"], r["trust"]) for r in rows] == [("US_CHICAGO", "55.9", "57.4", "consensus")]
    assert [(r["name"], r["cons"]) for r in small] == [("7-Year Note Auction", None), ("Mortgage Approvals", "54K")]


def test_the_imf_gives_the_missing_asian_countries_and_one_failure_costs_one_country():
    asked = []

    def read(url):
        code = re.search(r"CountryCode=(\w+)", url)[1]
        asked.append(code)
        if code == "MYS":
            raise OSError("refused")
        if code == "IDN":
            return json.dumps(imf_doc("Price indices: Consumer prices", 1, "04"))
        return json.dumps(imf_doc("Price indices: Producer prices", 12, "29") if code == "SGP" else [])
    rows, small, failed = C.imf(TYPES, NOW, END, read, pause=0)
    assert set(asked) >= {"IDN", "PHL", "MYS", "SGP", "KOR", "THA", "IND"} and failed == ["Malaysia"] and asked.count("MYS") == 2
    assert [(r["type"], r["t"]) for r in rows] == [("ID_CPI", datetime(2027, 1, 4, 4, 0, tzinfo=UTC))]
    assert [(r["country"], r["name"], r["allday"]) for r in small] == [("Singapore", "producer prices", "2026-12-29")]


def test_estimated_days_step_over_weekends_and_holidays():
    got = {r["type"]: r["t"].date() for r in C.estimates(TYPES, datetime(2027, 1, 2, tzinfo=UTC), datetime(2027, 1, 12, tzinfo=UTC))}
    assert got["TW_EXPORTS"] == date(2027, 1, 8)
    got = {r["type"]: r["t"].date() for r in C.estimates(TYPES, NOW, END)}
    assert got["ES_CPI"] == date(2026, 12, 30) and got["KR_EXPORTS"] == date(2027, 1, 1)
    # 8 May 2027 is a Saturday, so the nearest working day is Friday the 7th.
    got = {r["type"]: r["t"].date() for r in C.estimates(TYPES, datetime(2027, 5, 4, tzinfo=UTC), datetime(2027, 5, 14, tzinfo=UTC))}
    assert got["TW_EXPORTS"] == date(2027, 5, 7)


def test_lines_of_a_covered_release_do_not_stand_beside_it():
    t = C.usual(TYPES, "AU_CPI", date(2027, 1, 6))
    small = [dict(t=t, country="Australia", name=n) for n in ("Inflation Rate MoM", "Building Permits")]
    small.append(dict(t=t, country="Japan", name="Inflation Rate MoM"))
    left = C.parts(small, [dict(type="AU_CPI", t=t)], TYPES)
    assert [(r["country"], r["name"]) for r in left] == [("Australia", "Building Permits"), ("Japan", "Inflation Rate MoM")]


def bars(values, last=date(2026, 12, 24)):
    days, day = [], last
    while len(days) < len(values):
        if day.weekday() < 5:
            days.append(day)
        day -= timedelta(days=1)
    return days[::-1], list(values)


def test_facts_name_the_extreme_the_pace_and_the_rare_stay():
    calm = [100 + math.sin(i / 3) for i in range(300)]
    quiet = M.describe("USDCAD", *bars(calm), NOW)
    assert quiet["score"] <= 1.5 and "late" not in quiet and quiet["last"] == "2026-12-24"
    days, up = bars(calm + [101 + .5 * i for i in range(1, 11)])
    hot = M.describe("USDCAD", days, up, NOW)
    assert hot["facts"][0].startswith("At a new 52-week high, and ") and "overbought" in hot["facts"][1]
    assert "times its usual pace" in hot["facts"][2] and hot["score"] >= 6
    rare = M.describe("USDCAD", days, up, NOW, [dict(plain="USDCAD has spent 10 sessions there.")])
    assert "sessions in that end" not in " ".join(rare["facts"]) and rare["facts"][-1] == "On the Attention list. USDCAD has spent 10 sessions there."
    assert str(round(up[-1], 2)) not in json.dumps(hot)


def test_every_missed_close_is_marked_and_christmas_does_not_count():
    calm = [100 + math.sin(i / 3) for i in range(300)]
    assert "late" not in M.describe("X", *bars(calm, date(2026, 12, 24)), NOW)
    assert M.describe("UK2Y", *bars(calm, date(2026, 12, 17)), NOW)["late"] == 5
    assert M.describe("USDCAD", *bars(calm, date(2026, 12, 23)), NOW)["late"] == 1


def test_a_local_holiday_is_not_a_missed_close():
    pytest.importorskip("exchange_calendars")
    zurich, tokyo, dollar = B.trading("SMI"), B.trading("JP10Y"), B.trading("USDCAD")
    eve = date(2026, 12, 24)
    assert (zurich(eve), tokyo(eve), dollar(eve)) == (False, True, True)
    assert not dollar(date(2026, 12, 25)) and B.trading("SG2Y")(date(2028, 1, 5))     # beyond the library: counts


def test_an_expired_attention_row_is_left_out(tmp_path):
    def read(url, *_):
        if "desk_attention.json" not in url:
            return feeds()(url)
        return json.dumps(dict(built_at="2026-12-26T06:20:00+08:00", rows=[
            dict(id="EURUSD", tab="technicals", signal="EXTREME LOW", label=f"EURUSD · {n}", stale=False, x=dict(stale_after=end))
            for n, end in (("Old bar", "2026-12-26T14:00:00Z"), ("Live bar", "2026-12-26T18:00:00Z"))]))
    text = json.dumps(B.build(NOW, read, closes, lambda now, days: [], tmp_path, 0)["markets"]["EURUSD"])
    assert "Live bar" in text and "Old bar" not in text


def test_closes_that_are_mostly_behind_are_named(tmp_path):
    def old(markets, now):
        return {m: bars([100 + math.sin(i / 3) for i in range(300)], date(2026, 12, 22)) for m in markets}
    assert B.build(NOW, feeds(), old, lambda now, days: [], tmp_path, 0)["sources"]["closes"].startswith("behind for ")


def test_pace_matches_a_plain_count():
    v = [0.0]
    for i in range(80):
        v.append(v[-1] + (1 if i % 2 else -1))
    v.append(v[-1] + 3)
    move, sd = M.pace(v, 1)
    assert move == 3 and sd == pytest.approx(3 / math.sqrt(math.pi / 2))


def test_the_season_counts_from_the_event_and_not_from_today():
    entries = [str(date(2026, 12, 24) + timedelta(days=i)) for i in range(15) if (date(2026, 12, 24) + timedelta(days=i)).weekday() < 5]
    meta = dict(entries=entries, horizons=[1, 5, 10], series=[dict(id="USDCNH", unit="%", scale=100)])
    cells = [[None, [1000 + i] * 10, None] for i in range(len(entries))]
    cells[entries.index("2027-01-01")][1] = [-57] * 8 + [40] * 2
    got = M.season("USDCNH", date(2027, 1, 4), dict(USDCNH=cells), meta)     # a Monday: the close before it is Friday's
    assert got == dict(up=2, n=10, median=-.57, unit="%", start="2027-01-04", end="2027-01-08", strong=True)
    got = M.season("USDCNH", date(2026, 12, 31), dict(USDCNH=cells), meta)
    assert (got["start"], got["end"]) == ("2026-12-31", "2027-01-07")
    assert M.season("USDCNH", date(2027, 3, 1), dict(USDCNH=cells), meta) is None
    assert M.season("KR3Y", date(2027, 1, 4), {}, meta) is None


def test_a_release_late_on_a_new_york_afternoon_belongs_to_the_next_session():
    assert B.session(datetime(2026, 12, 30, 19, 0, tzinfo=UTC)) == date(2026, 12, 30)
    assert B.session(datetime(2026, 12, 30, 23, 0, tzinfo=UTC)) == date(2026, 12, 31)


def feeds(broken=()):
    snap = base64.b64encode(gzip.compress(json.dumps([["EURUSD", 0, 0, 0, 0, "2026-12-23", 0, 0, 0, 0, 0, 0, [0, 0, 6.3]]]).encode())).decode()
    key = TYPES["US_CHICAGO"]["tv"][0]
    docs = {
        "economic-calendar": dict(fetched=NOW.timestamp() - 3600, events=[
            dict(country=key[0], title=key[1], date="2026-12-30T14:45:00.000Z", importance=0, forecast=55.9, previous=57.4)]),
        "faireconomy": [], "countries.json": dict(cal=[]),
        "desk_attention.json": dict(built_at="2026-12-26T06:20:00+08:00", rows=[
            dict(id="EURUSD:W", tab="technicals", signal="EXTREME LOW", label="EURUSD · Weekly RSI", stale=False)]),
        "snap/21.json": dict(data=snap), "upcoming.json": {}, "meta.json": dict(entries=[], horizons=[5], series=[]), "dsbb.imf.org": [],
    }

    def read(url, *_):
        name = next(k for k in docs if k in url)
        if name in broken:
            raise OSError("down")
        return json.dumps(docs[name])
    return read


def closes(markets, now):
    return {m: bars([100 + math.sin(i / 3) for i in range(300)]) for m in markets}


def test_an_edition_holds_dates_moves_and_ratios_only(tmp_path):
    doc = B.build(NOW, feeds(), closes, lambda now, days: [], tmp_path, 0)
    chicago = next(e for e in doc["events"] if e["id"] == "US_CHICAGO")
    assert (chicago["utc"], chicago["cons"], chicago["tier"]) == ("2026-12-30T14:45:00Z", "55.9", "some")
    eur = doc["markets"]["EURUSD"]
    assert eur["implied"] == dict(day=.32, date="2026-12-23", late=1)
    assert eur["facts"][-1] != "" and any("extreme low in technicals (Weekly RSI)" in f for f in eur["facts"])
    assert set(eur) <= {"name", "unit", "day", "last", "facts", "score", "implied", "late"}
    assert set(doc["sources"].values()) == {"ok"}
    assert [e["utc"] for e in doc["events"]] == sorted(e["utc"] for e in doc["events"])


def test_a_lost_source_is_named_and_two_lost_calendars_stop_the_edition(tmp_path):
    doc = B.build(NOW, feeds({"desk_attention.json", "snap/21.json", "economic-calendar"}), closes, lambda now, days: 1 / 0, tmp_path, 0)
    assert [k for k, v in doc["sources"].items() if v == "missing"] == [
        "consensus calendar", "Attention list", "implied volatility", "exchange holidays"]
    with pytest.raises(SystemExit):
        B.build(NOW, feeds({"faireconomy", "economic-calendar"}), closes, lambda now, days: [], tmp_path, 0)
    with pytest.raises(SystemExit):
        B.build(NOW, feeds(), lambda markets, now: {}, lambda now, days: [], tmp_path, 0)


def test_holidays_name_the_exchanges_and_the_unknown_ones():
    pytest.importorskip("exchange_calendars")
    got = {r["d"]: r for r in B.shut(NOW, 12)}
    assert got["2026-12-28"]["closed"] == ["Toronto", "London", "Sydney", "Wellington"]
    assert "New York" in got["2027-01-01"]["closed"] and "Singapore" in got["2027-01-01"]["closed"]


def test_health_reads_the_edition():
    from scripts import desk_health as h
    doc = dict(built_at="2026-12-26T10:00:00Z", markets=dict(X={}), events=[1], sources=dict(closes="ok", seasonality="missing"))
    t = h.nextdays_tab(doc, NOW)
    assert (t["status"], t["repair"], t["stale"]) == ("warn", None, ["seasonality missing"])
    t = h.nextdays_tab(doc, NOW + timedelta(hours=11))
    assert (t["status"], t["repair"]) == ("fail", "nextdays.yml")
    with pytest.raises(ValueError):
        h.nextdays_tab(doc, NOW - timedelta(hours=11))


def test_cpi_sheet_contains_all_markets_and_no_market_levels():
    from nextdays import history as H
    path = H._HERE / "US_CPI.json"
    sheet = json.loads(path.read_bytes())
    rows = H.unpack(sheet)
    assert [m["id"] for m in sheet["markets"]] == H.candidates("US_CPI")
    assert 0 < path.stat().st_size <= 100_000
    assert len(rows) >= 200
    assert all(a[0] > b[0] for a, b in zip(rows, rows[1:]))
    assert all(len(row) == 8 and len(row[6]) == 14 for row in rows)
    assert all(x is None or len(x) == 22 for row in rows for x in row[6])
    assert H.summary(rows, 0) == sheet["summary"][0][0]
    assert H.summary(rows, 0, True) == sheet["summary"][0][1]
    assert not re.search(r'"(level|price|yield|close|ohlc|bars|series)"\s*:', json.dumps(sheet))
