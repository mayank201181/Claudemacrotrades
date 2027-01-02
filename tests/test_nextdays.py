"""Watch > Next 2 days: calendars, facts, the season window and the edition. Offline."""
import base64
import gzip
import io
import json
import math
import re
import zipfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from nextdays import build as B
from nextdays import calendar as C
from nextdays import history as H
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
    assert "σ move" in hot["facts"][2] and hot["score"] >= 6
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
    # The same bases as Movers, of real moves over the same number of sessions, none of them inside the move itself.
    rng = np.random.default_rng(4)
    v = list(np.cumsum(rng.normal(size=260)))
    for h, n in ((1, 21), (2, 21), (5, 63), (10, 63), (20, 126)):
        start = len(v) - 1 - h
        usual = np.mean([abs(v[i] - v[i - h]) for i in range(start - n + 1, start + 1)])
        assert M.pace(v, h)[1] == pytest.approx((v[-1] - v[start]) / (1.2533141373155 * usual))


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
    path = H._HERE / "US_CPI.json"
    sheet = json.loads(path.read_bytes())
    rows = H.unpack(sheet)
    assert [m["id"] for m in sheet["markets"]] == H.candidates("US_CPI")
    assert 0 < path.stat().st_size <= 100_000
    assert len(rows) >= 200
    assert all(a[0] > b[0] for a, b in zip(rows, rows[1:]))
    assert all(len(row) == 8 and len(row[6]) == 14 for row in rows)
    assert all(x is None or len(x) == 22 for row in rows for x in row[6])
    stats = json.loads(H._inflate(sheet["summary"], 200_000))
    assert H.summary(rows, 0) == stats[0][0]
    assert H.summary(rows, 0, True) == stats[0][1]
    assert not re.search(r'"(level|price|yield|close|ohlc|bars|series)"\s*:', json.dumps(sheet))


# Release histories. Use conspicuous synthetic levels and assert only their differences survive.
def history_doc(kind):
    return json.loads((H._HERE / (kind+".json")).read_bytes())


def daily_tape(key, clocks, values=None, **kwargs):
    times = pd.to_datetime(clocks, utc=True)
    values = np.arange(len(times)) + 98765.4321 if values is None else values
    return H.Tape(key, pd.Series(values, index=times), H._empty(), **kwargs)


def measured(tape, event):
    return tape.measure([dict(t=datetime.fromisoformat(event))], lambda *_: None)[0]


@pytest.mark.parametrize("kind,day,utc", [
    ("US_NFP", "2024-07-05", "12:30"), ("US_NFP", "2024-01-05", "13:30"),
    ("US_CPI", "2024-03-12", "12:30"), ("US_FOMC", "2024-03-20", "18:00"),
    ("US_FOMC", "2024-01-31", "19:00"),
])
def test_new_york_release_clocks_and_the_same_day_fixing(kind, day, utc):
    when = C.usual(TYPES, kind, date.fromisoformat(day))
    assert when == datetime.fromisoformat(day+"T"+utc+"Z")
    dates = pd.bdate_range(end=day, periods=65, tz="UTC")
    dates = dates.append(pd.bdate_range(dates[-1]+pd.Timedelta(days=1), periods=2))
    fixes = measured(daily_tape("USDJPY", dates + pd.Timedelta(hours=16.5)), when.isoformat())
    yields = measured(daily_tape("US2Y", dates + pd.Timedelta(hours=21)), when.isoformat())
    assert yields[20:] == [str(dates[-4].date()), day]
    assert fixes[20:] == ([day, str(dates[-2].date())] if kind == "US_FOMC" else yields[20:])
    for x in (fixes, yields):
        assert x[:6] == [1, 5, None, None, 1, 2]
        assert x[6:12] == [1, 1, None, None, 1, 1]
        assert x[12:18] == [100, 100, None, None, 100, 100]


def test_asian_morning_and_the_first_open_market_after_a_local_holiday():
    # 08:30 Tokyo. The local equity market did not open on Monday 23 September.
    t = "2024-09-22T23:30:00Z"
    x = measured(daily_tape("N225", ["2024-09-19 06:36", "2024-09-20 06:36",
                                     "2024-09-24 06:36", "2024-09-25 06:36"], [9, 10, 7, 12]), t)
    assert x[20:] == ["2024-09-20", "2024-09-24"]
    assert x[:6] == [1, None, None, None, -3, 2] and x[10] is None
    assert datetime.fromisoformat(t).astimezone(H._SGT).date() == date(2024, 9, 23)


def test_neither_an_embargoed_fix_nor_a_later_fix_can_enter_before():
    closes = pd.bdate_range("2024-01-01", periods=90, tz="UTC") + pd.Timedelta(hours=16.5)
    t = (closes[-3] - pd.Timedelta(minutes=3)).isoformat()
    values = np.arange(len(closes), dtype=float)
    values[-3:] = [10000, 80, 90]
    x = measured(daily_tape("USDJPY", closes, values), t)
    assert x[20:] == [str(closes[-4].date()), str(closes[-2].date())]
    assert x[:6] == [1, 5, None, None, -6, 4]
    assert x[10] == 6 and x[11] == 2
    # At +4 minutes, the study's extra 5-minute yield guard still excludes this fixing.
    y = measured(daily_tape("UK2Y", closes, values), (closes[-3]+pd.Timedelta(minutes=4)).isoformat())
    assert y[20:] == x[20:]
    assert y[:6] == x[:6]


def test_exact_preceding_42_and_local_250_without_the_release():
    series = np.ones(320)
    series[57], series[58], series[99], series[100] = 1000, 2, 3, 10
    exclude = np.zeros(320, bool)
    exclude[[57, 100]] = True
    assert H._ordinary(100, series, exclude, 10) == (10 / (45 / 42), 0)
    assert H._ordinary(41, series, exclude, -10)[0] is None
    assert H._ordinary(42, series, exclude, 0) == (0, 100)
    series[-25:] = 11
    assert H._ordinary(300, series, exclude, 10)[1] == 10


def test_hour_bars_use_completed_ends_and_friday_payrolls_skip_the_weekend():
    # Friday 08:30 EDT. Base is the 12:00 ending bar. Four hours end at
    # 16:30, and 24 trading hours run through Monday at 12:30.
    t = "2024-07-05T12:30:00Z"
    stamps = pd.to_datetime(["2024-07-05 12:00", "2024-07-05 13:00", "2024-07-05 16:00",
                             "2024-07-05 17:00", "2024-07-08 12:00", "2024-07-08 13:00"], utc=True)
    hourly = pd.Series([20, 23, 19, 35, 25, 88], index=stamps)
    tape = H.Tape("AUDUSD", H._empty(), hourly)
    assert measured(tape, t)[2:4] == [-1, 5]
    assert measured(tape, "2024-07-05T12:00:00Z")[2:4] == [-1, 5]
    assert measured(H.Tape("AUDUSD", H._empty(), hourly.iloc[:4]), t)[2:4] == [-1, None]
    row = dict(t=datetime.fromisoformat(t), note="Day only. Usual time.")
    assert tape.measure([row], lambda *_: None) == [None]


def test_strict_scale_and_precision_and_no_revised_previous_as_poll():
    assert H.parse_number(" −1,007.5K ") == (-1007.5, "K")
    assert H.parse_number("–0.5%") == (-.5, "%")
    assert H.parse_number("+.3%") == (.3, "%")
    for value in ("", None, "—", "1.3 | 2.1", "3.8% revised", "3.2x", "1,23M", "NaN"):
        assert H.parse_number(value) == (None, "")
    assert H.release_row(None, "K", "-20.5M", "−20,500K", "-500K")["surprise"] == 0
    assert H.release_row(None, "M", "1.5B", "550K")["surprise"] == 1499.45
    assert H.release_row(None, "B", "1.55T", "1,400B")["surprise"] == 150
    assert H.release_row(None, "%", "0.3%", "0.2%", ".3%")["surprise"] == .1
    assert H.release_row(None, "%", "0.3%", "0.30%", ".2%")["surprise"] == 0
    assert H.release_row(None, "%", "0.3%", None, ".2%")["surprise"] is None
    assert H.release_row(None, "M", "0.3%", "3M")["actual"] is None


def test_first_print_and_policy_regimes_are_kept_separate():
    def event(kind, day):
        return next(r for r in H.unpack(history_doc(kind)) if r[0].startswith(day))
    assert event("US_NFP", "2020-05-08")[1] == -20500
    assert event("US_CPI", "2025-01-15")[1:3] == [.2, .3]
    assert event("US_CPI", "2025-12-18")[1:3] == [None, None]
    assert event("KR_CPI", "2025-03-05")[2] == 1.95
    assert event("JP_BOJ", "2013-04-04")[1:5] == [None]*4
    assert event("ID_BI", "2016-08-19")[3] is None
    assert event("IN_RBI", "2022-05-04")[1:4] == [4.4, None, 4]
    assert event("PH_BSP", "2020-04-16")[1:4] == [2.75, None, 3.25]
    assert event("TH_BOT", "2020-03-25")[1:4] == [.75, .5, .75]
    assert "Slope" in event("SG_MAS", "2026-07-27")[7]
    assert event("TW_CBC", "2026-12-17")[1:3] == [2.125, 2.125]
    assert event("US_CLAIMS", "2026-12-23")[5] == "K"
    assert event("US_EMPIRE", "2019-10-15")[0].endswith("T12:30:00Z")


def test_ff_auction_drops_yield_and_unlike_measures_are_never_mixed():
    seen = []
    feed = "\n".join([
        "2024-01-10T18:00Z,USD,Low,10-y Bond Auction,9.876|2.5,,9.876|2.42",
        "2024-01-10T19:00Z,AUD,High,Trimmed Mean CPI q/q,0.6%,0.8%,0.9%",
        "2024-01-10T19:00Z,CNY,High,Trade Balance,999B,888B,777B",
    ])
    H._factory({"Forex Factory": feed}, TYPES, lambda *r, **_: seen.append(r))
    assert len(seen) == 1 and seen[0][3:] == ("2.5", "", "2.42")
    assert "9.876" not in str(seen)


def test_cluster_flags_use_the_correct_market_close_and_clean_statistics():
    when = datetime.fromisoformat("2026-12-10T13:30Z")
    book = {
        "US_CPI": {"events": [dict(t=when)]}, "US_CLAIMS": {"events": [dict(t=when)]},
        "US_NFP": {"events": [dict(t=when + timedelta(hours=4))]},
    }
    other = H.release_index(book)("US_CLAIMS")
    start = when.timestamp() - 20*3600
    assert other(start, when.timestamp()) == "US CPI"
    assert other(start, when.timestamp()+5*3600) == "US CPI, US payrolls"
    assert other(when.timestamp(), when.timestamp()+60) is None
    rows = []
    for i in range(8):
        row = H.dated([H.release_row(when+timedelta(days=i), "%", .2, .1, .3)])[0]
        cell = [None]*18 + [0, "US CPI" if not i else None, None, None]
        cell[H.DAY], cell[H.DAY+6], cell[H.FOUR] = i-3, i, 4-i
        row[6].append(cell)
        rows.append(row)
    assert H.summary(rows, 0)[:3] == [8, 3.5, 6]
    assert H.summary(rows, 0)[4] == [8, .5, 50, 8, .5, 50]
    assert H.summary(rows, 0, True)[4] == [7, 1, 57.14, 7, 0, 42.86]
    assert H.summary(rows, 0, True)[6] == [0, None, None, 0, None, None]


@pytest.mark.parametrize("market,root", [("GOLD", "GC"), ("WTI", "CL"), ("BRENT", "BZ"), ("COPPER", "HG")])
def test_roll_crossing_is_removed_from_daily_and_hourly_changes(market, root):
    from seasonality.moves_rolls import switches
    clocks = pd.bdate_range("2026-05-01", "2026-08-28", tz="UTC") + pd.Timedelta(hours=18.4)
    switch = sorted(switches(root, clocks.date))[1]
    i = list(clocks.strftime("%Y-%m-%d")).index(switch)
    daily = pd.Series(np.arange(len(clocks), dtype=float), index=clocks)
    daily.iloc[i:] += 500
    before = pd.Timestamp(switch, tz="America/New_York") - pd.Timedelta(hours=7)
    hourly = pd.Series([5., 500., 501., 502.], index=pd.date_range(before, periods=4, freq="h").tz_convert("UTC"))
    clean, intraday, dates, cut = H.without_switches(market, daily, hourly)
    assert switch in dates and clean.diff().iloc[i] == 0
    assert intraday.diff().iloc[1:].tolist() == [0, 1, 1]
    assert list(cut) == [hourly.index[1]]
    x = measured(H.Tape(market, clean, intraday, (), dates, cut), (clocks[i]-pd.Timedelta(hours=2)).isoformat())
    assert x[H.DAY] is None and x[H.TWO] == 1
    assert x[H.DAY+6] is None
    hour = H._seconds(hourly.index)
    assert np.isnan(H._hour_moves(hour, intraday.to_numpy(), hour[:1], 1, H._seconds(cut))[0])


def test_bad_hourly_print_removed_and_isolated_daily_jump_flagged():
    index = pd.date_range("2024-07-01 10:00", periods=8, freq="h", tz="UTC")
    series = pd.Series([1., 1.001, 1.002, 1.04, 1.001, 1.002, 1.003, 1.004], index=index)
    clean, bad = H.clean_bars(series, True)
    assert bad == {index[3]} and index[3] not in clean
    x = measured(H.Tape("EURUSD", H._empty(), clean, bad), "2024-07-01T11:30Z")
    assert x[H.FOUR] == pytest.approx(.001) and x[18] == 1
    days = pd.bdate_range("2024-01-01", periods=100, tz="UTC")
    values = np.arange(len(days), dtype=float)
    values[-2] += 90
    flagged = measured(daily_tape("SPX", days, values), (days[-2]-pd.Timedelta(hours=1)).isoformat())
    assert flagged[H.DAY] == 91 and flagged[18] == 1


def test_yahoo_rejects_daily_fx_and_converts_exchange_dates_and_bar_ends(monkeypatch):
    calls = []
    def download(url, *_):
        calls.append(url)
        t = datetime.fromisoformat("2026-06-02T23:30:00Z")
        result = dict(timestamp=[int(t.timestamp())], meta=dict(exchangeTimezoneName="Asia/Tokyo"),
                      indicators=dict(quote=[dict(close=[999.123456])]))
        return H._json({"chart": {"result": [result]}})
    monkeypatch.setattr(C, "get", download)
    for key in ("AUDUSD", "USDJPY", "KRWJPY"):
        with pytest.raises(ValueError):
            H.yahoo(key, False, NOW.date(), NOW)
    assert not calls
    start = date(2026, 1, 1)
    assert H.yahoo("N225", False, start, NOW).index[0] == pd.Timestamp("2026-06-03T06:36Z")
    assert H.yahoo("USDJPY", True, start, NOW).index[0] == pd.Timestamp("2026-06-03T00:30Z")
    with pytest.raises(ValueError):
        H.yahoo("USDJPY", True, start, datetime.fromisoformat("2026-06-03T00:29Z"))


def test_all_control_windows_containing_this_kind_are_excluded():
    index = pd.bdate_range("2024-01-01", periods=220, tz="UTC")
    # Only the two releases ever jump by 9. The other two-day and five-day
    # controls overlapping those jumps must not raise the ordinary-day share.
    changes = np.ones(len(index))
    changes[[60, 165]] = 9
    tape = daily_tape("USDJPY", index, changes.cumsum())
    events = [dict(t=(index[i]-pd.Timedelta(hours=1)).to_pydatetime()) for i in (60, 165)]
    a, b = tape.measure(events, lambda *_: None)
    assert a[H.DAY+12] == b[H.DAY+12] == a[H.TWO+12] == b[H.TWO+12] == 0
    assert a[H.BEFORE+12] == b[H.FIVE+12] == 100


def test_dense_public_windows_cannot_join_into_one_daily_path():
    # Even across releases and FX crosses, no published interval bridges a block boundary.
    days = pd.bdate_range("2024-01-01", periods=370, tz="UTC") + pd.Timedelta(hours=16.5)
    hourly = pd.Series(np.arange(24*520), index=pd.date_range("2024-01-01", periods=24*520, freq="h", tz="UTC"))
    daily = pd.Series(np.arange(len(days), dtype=float), index=days)
    tapes = {m: H.Tape(m, daily, hourly) for m in ("AUDUSD", "USDJPY", "AUDJPY")}
    sheets = {k: dict(events=[dict(t=d.to_pydatetime()-timedelta(hours=2)) for d in days[i::2]])
              for i, k in enumerate(("US_CPI", "AU_JOBS"))}
    H._separate(tapes, sheets)
    assert all(np.array_equal(t.cuts, tapes["USDJPY"].cuts) for t in tapes.values())
    tape = tapes["AUDUSD"]
    assert max(np.bincount(tape.blocks)) <= 120
    for sheet in sheets.values():
        out = tape.measure(sheet["events"], lambda *_: None)
        for e, x in zip(sheet["events"], out, strict=True):
            if x is None:
                continue
            t = int(e["t"].timestamp())
            i, j = tape.daily_ends(t)
            for w, a, b in ((0, i-1, i), (1, i-5, i), (4, i, j), (5, i, j+1)):
                if x[w] is not None:
                    assert tape.blocks[a] == tape.blocks[b]
            for w, hours in ((2, 4), (3, 24)):
                if x[w] is not None:
                    assert not np.any((tape.cuts > t) & (tape.cuts <= H.trading_end(t, hours)))


def test_pack_roundtrip_preserves_near_zero_directions_and_exact_ordinary_ties():
    for kind in ("US_CPI", "US_CLAIMS"):
        sheet = history_doc(kind)
        meta = [dict(m) for m in sheet["markets"][:2]]
        r = H.dated([H.release_row(NOW, "%", .1, .2)])[0]
        cell = [-.0001, 1., .0001, 2., -50., None, 1., 1.00002, .99999, 3., 1., None]
        cell += [0, 0, 100, 61, 42, None, 1, "US payrolls", "2026-12-24", "2026-12-28"]
        r[6] = [cell, None]
        packed = H.pack(kind, sheet, meta, [r])
        assert H.unpack(packed) == [r]
        assert H.summary([r], 0)[2] == 0


def test_append_waits_for_a_close_then_fills_day_two_once_and_carries_cleanly():
    k = "US_CPI"
    fixed = {k: history_doc(k)}
    stamp = "2027-01-13T13:30:00Z"
    release = datetime.fromisoformat(stamp)
    event = H.release_row(release, "%", None, ".3%", ".2%")
    def calendar(*_, **kwargs):
        assert kwargs == {"recent": True}
        return {k: dict(events=[event.copy()] if event else [], sources=["TradingView"])}
    daily = pd.bdate_range(end="2027-01-14", periods=280, tz="UTC") + pd.Timedelta(hours=21)
    prices = pd.Series(98765.4321+np.arange(len(daily)), index=daily)
    calls = []
    def market(keys, when, *, recent):
        calls.append(when)
        assert recent and set(keys) <= set(H.candidates(k))
        return {m: (prices[prices.index <= when], H._empty()) for m in keys}
    def run(docs, hours, edition=None):
        return H.refresh(docs, release+timedelta(hours=hours), edition, load=calendar, prices=market)

    initial = run(fixed, 1)
    assert H.unpack(initial[k]) == H.unpack(fixed[k])
    assert initial[k]["awaiting"] == {stamp: [None, .3, .2]}
    assert H._checked(k, fixed[k], H._json(initial[k]), release+timedelta(hours=1)) == initial[k]
    event = None    # the calendar can drop this date before the New York close
    first = run(initial, 9)
    row = H.unpack(first[k])[0]
    assert row[0] == stamp and row[1:5] == [None, .3, .2, None]
    assert row[6][0][4:6] == [1, None] and "awaiting" not in first[k]
    assert first[k]["pending"][stamp] == list(range(len(H.candidates(k))))
    assert run(first, 10) == first
    event = H.release_row(release, "%", ".4%", ".9%", ".6%")
    prices.iloc[-2] += 20   # a revision may not overwrite completed moves
    prices.iloc[-1] += 3
    second = run(first, 34)
    rows = H.unpack(second[k])
    assert rows[0][1:5] == [.4, .3, .2, .1] and rows[0][6][0][4:6] == [1, 5]
    assert "pending" not in second[k] and rows[1:] == H.unpack(fixed[k])
    assert b"98765" not in H._inflate(second[k]["data"], 2_000_000)
    event = H.release_row(release, "%", ".8%", ".9%", ".7%")
    calls.clear()
    assert run(second, 35) == second and not calls
    carried = H.carry(fixed, {k: H._json(second[k])}, release+timedelta(days=2))
    assert carried == second and run(carried, 36) == second
    assert H.unpack(fixed[k])[0][0] != stamp


def test_only_confirmed_previous_dates_are_remembered_without_importing_unmatched_surveys():
    k = "US_10Y"
    recent = {k: dict(events=[], sources=[])}
    edition = dict(events=[
        dict(id=k, utc="2027-01-13T18:00:00Z", cons="98765.4321%", prev="98765.4321%"),
        dict(id=k, utc="2027-01-07T18:00:00Z", estimated=True),
        dict(id=k, utc="2027-01-22T18:00:00Z"),
        dict(id=k, utc="2027-01-02T18:00:00Z", also=["2027-01-03T18:00:00Z"]),
    ])
    H._publication_dates(recent, edition, datetime.fromisoformat("2027-01-14T23:00Z"))
    assert recent[k]["events"] == [H.release_row(datetime.fromisoformat("2027-01-13T18:00Z"), "x")]


def test_read_branch_once_bad_carry_is_visible_and_isolated(monkeypatch, capsys):
    fixed = {k: history_doc(k) for k in ("US_NFP", "KR_CPI")}
    b = io.BytesIO()
    edition = dict(version=1, events=[])
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("root/nextdays.json", H._json(edition))
        z.writestr("root/events_history/KR_CPI.json", H._json(fixed["KR_CPI"]))
        z.writestr("root/events_history/US_NFP.json", b'{"corrupt":')
        z.writestr("root/events_history/UNKNOWN.json", b"invalid")
    monkeypatch.setattr(C, "get", lambda *args: b.getvalue())
    previous = H.previous_files()
    assert set(previous) == {"edition", *fixed}
    found = H.carry(fixed, previous)
    assert found["KR_CPI"] == fixed["KR_CPI"]
    assert found["US_NFP"] == dict(fixed["US_NFP"], warning=H._LOST)
    assert H._LOST in capsys.readouterr().out
    assert H.carry(fixed, {"edition": edition}) == fixed
    assert all(d["warning"] == H._LOST for d in H.carry(fixed, {}).values())
    assert H.refresh({"KR_CPI": dict(fixed["KR_CPI"], warning=H._TIMEOUT)}, NOW,
                     load=lambda *a, **kw: {"KR_CPI": {"events": []}}) == {"KR_CPI": fixed["KR_CPI"]}
    for changes in (dict(price=12345), dict(data="bad"), dict(summary=H._compress(b"[]")),
                    dict(pending={"2020-01-01T00:00:00Z": [0]}), dict(kind="US_NFP"),
                    dict(awaiting={"2026-10-01T00:00:00Z": [10, 12, 14]})):
        cpi = fixed["KR_CPI"]
        result = H.carry({"KR_CPI": cpi}, {"KR_CPI": H._json(dict(cpi, **changes))})
        assert result["KR_CPI"] == dict(cpi, warning=H._LOST)


def test_whole_history_archive_sizes_public_schema_dates_and_candidate_order():
    from history.extensions import universe
    available = {row["id"] for row in universe()}
    files = sorted(H._HERE.glob("*.json"))
    assert {p.stem for p in files} == set(TYPES) and len(files) == 92
    assert sum(f.stat().st_size for f in files) <= 5_000_000
    pairs = 0
    for path in files:
        kind = path.stem
        blob = path.read_bytes()
        assert 0 < len(blob) <= 100_000
        doc = json.loads(blob)
        assert set(doc) - {"pending"} == {"v", "kind", "name", "measure", "policy", "sources", "gaps", "markets",
                                         "data", "tape", "compact", "summary"}
        assert doc["kind"] == kind and doc["measure"] and doc["sources"]
        meta = doc["markets"]
        pairs += len(meta)
        assert [m["id"] for m in meta] == H.candidates(kind)
        assert [m["id"] for m in meta[:len(TYPES[kind]["markets"])]] == [m["m"] for m in TYPES[kind]["markets"]]
        rows = H.unpack(doc)
        assert len(rows) == 260 if kind in H._WEEKLY else len(rows) >= 3
        dates = [H._issuer_day(kind, r[0]) for r in rows]
        assert dates == sorted(set(dates), reverse=True)
        assert set(doc.get("pending", {})) <= {r[0] for r in rows}
        for stamp, a, c, p, surprise, unit, cells, note in rows:
            assert datetime.fromisoformat(stamp) < H._FREEZE
            assert unit == H._UNITS.get(kind, "%")
            assert surprise == H.release_row(None, unit, a, c, p)["surprise"]
            if not unit:
                assert a is c is p is None
            if kind in H._AUCTIONS:
                assert c is None and (a is None or 1 < a < 5)
            if kind in ("US_NFP", "US_CPI"):
                assert datetime.fromisoformat(stamp) == C.at(H._issuer_day(kind, stamp), "08:30", "America/New_York")
            assert len(cells) == len(meta)
            for x in cells:
                if x is None:
                    continue
                assert len(x) == 22 and all(v is None or math.isfinite(v) for v in x[:18])
                assert all(v is None or v >= 0 for v in x[6:12])
                assert all(v is None or 0 <= v <= 100 for v in x[12:18])
                assert x[18] in (0, 1) and (not x[19] or H._valid_overlap(x[19]))
                assert not x[21] or x[20] < x[21]
                assert x[4] is None or x[20] and x[21]
                if (note or "").startswith("Day only"):
                    assert x[2:4] == [None, None]
        for i, m in enumerate(meta):
            assert set(m) == {"id", "name", "unit", "source", "chart", "first", "hourly"}
            assert m["chart"] in available if m["chart"] else m["id"] in {"SGDMYR", "NZ50"}
            assert m["unit"] == ("bp" if M.is_yield(m["id"]) else "%")
            if m["unit"] == "bp":
                assert all(x is None or x[2:4] == [None, None] for x in (r[6][i] for r in rows))
            for slot, key in ((H.DAY, "first"), (H.FOUR, "hourly")):
                first = next((r[0] for r in reversed(rows) if r[6][i] and r[6][i][slot] is not None), None)
                assert m[key] == (str(datetime.fromisoformat(first).astimezone(H._SGT).date()) if first else None)
        assert json.loads(H._inflate(doc["summary"], 200_000)) == [
            [H.summary(rows, i), H.summary(rows, i, True)] for i in range(len(meta))]
    assert pairs == 769


def test_weekly_rolloff_and_publish_size_guards(tmp_path):
    doc = history_doc("US_EIA")
    rows = H.unpack(doc)
    fresh = H.dated([H.release_row(datetime.fromisoformat("2026-12-30T15:30Z"), "M", "1M", "2M")])[0]
    fresh[6] = [None] * len(doc["markets"])
    updated = H.pack("US_EIA", doc, [dict(m) for m in doc["markets"]], [*rows, fresh])
    assert H.unpack(updated) == [fresh, *rows[:-1]]
    assert H._checked("US_EIA", doc, H._json(updated), datetime.fromisoformat("2026-12-31T23:00Z")) == updated
    with pytest.raises(ValueError, match="limit"):
        H.save(tmp_path, {"US_EIA": {"data": "a"*100_000}})
    with pytest.raises(ValueError, match="limit"):
        H.save(tmp_path, {k: {"data": "a"*60_000} for k in TYPES})
    assert not list(tmp_path.iterdir())


def test_claims_with_hourly_windows_for_all_260_weeks_still_fits():
    doc = history_doc("US_CLAIMS")
    sample, rows = H.unpack(doc), H.unpack(doc)
    rng = np.random.default_rng(20261227)
    for r in rows:
        for i, cell in enumerate(r[6]):
            newer = sample[rng.integers(100)][6][i]
            if cell and newer:
                for j in (2, 3, 8, 9, 14, 15):
                    cell[j] = newer[j]
    full = H.pack("US_CLAIMS", doc, [dict(m) for m in doc["markets"]], rows)
    assert H.unpack(full) == rows
    assert len(H._json(full)) < 100_000


def test_release_job_keeps_the_edition_whatever_the_histories_do():
    workflow = (H._HERE.parents[1]/".github/workflows/nextdays.yml").read_text()
    assert workflow.index("nextdays.build --out out") < workflow.index("nextdays.history --out out")
    # A failed or stuck history step must still leave files to publish beside the calendar.
    assert "timeout -k 5 150 python -m nextdays.history --out out || {" in workflow
    assert "cp nextdays/history/*.json out/events_history/" in workflow
    assert "git add nextdays.json events_history/*.json site/vercel.json" in workflow


def test_the_page_drops_only_dates_shared_with_a_clear_mover():
    root = Path(__file__).resolve().parents[1]
    page = (root / "site/nextdays-history.js").read_text()
    listed = re.findall(r"'([^']+)'", page.split("export const BIG = [")[1].split("];")[0])
    types = json.loads((root / "nextdays/study.json").read_text())["types"]
    assert sorted(listed) == sorted(t["name"] for t in types.values() if t["tier"] == "clear")


def test_a_history_refresh_that_fails_is_named_in_the_edition(tmp_path, monkeypatch):
    import multiprocessing

    def broken(_):
        raise ModuleNotFoundError("holidays")
    monkeypatch.setattr(multiprocessing, "Pool", broken)
    (tmp_path / "nextdays.json").write_text('{"sources":{"closes":"ok"}}')
    H.publish(tmp_path, NOW)
    assert json.loads((tmp_path / "nextdays.json").read_text())["sources"] == {
        "closes": "ok", "release histories": "not refreshed"}
    workflow = (H._HERE.parents[1]/".github/workflows/nextdays.yml").read_text()
    assert "holidays==0.110" in workflow
