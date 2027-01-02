"""Rare stays near a 52-week low or high: the counting rule, the two groups and what reaches the card. Offline."""
from datetime import UTC, date, datetime, timedelta
import json

import pytest

from attention import stays, stays_feed

DAY0 = date(2024, 1, 1)


def dates(n):
    out, d = [], DAY0
    while len(out) < n:
        if d.weekday() < 5:
            out.append(str(d))
        d += timedelta(days=1)
    return out


def series(tail):
    """A quiet year between 100 and 200, then the closes under test. The bottom tenth ends at 110."""
    closes = [200.0, 100.0] + [150.0 + (i % 2) for i in range(250)] + tail
    return stays_feed.Bars(dates(len(closes)), closes, None, None)


def run(tail, ratio):
    return stays.track(series(tail), ratio)["low"]


def test_two_clear_closes_stay_and_the_third_ends():
    # The change-based range is tiny with ratio 0, so any close above 110 is clear of the zone.
    two = run([105, 120, 120, 105, 105], 0)
    assert (two["now"]["day"], two["now"]["out"], two["now"]["away"], two["finished"][-1:]) == (5, 2, 0, two["finished"][-1:])
    three = run([105, 104, 120, 120, 120, 105], 0)
    done = three["finished"][-1]
    assert (done["day"], done["out"], three["now"]["day"]) == (2, 0, 1)
    assert done["ended"] == series([0] * 6).days[-2]


def test_a_close_inside_the_margin_breaks_the_count():
    # Moves of about 5 to 45 a day: half of that average is far above 111, so 111 never counts towards the end.
    kept = run([105, 111, 111, 111, 111, 105], 1)
    assert kept["now"]["day"] == 6 and kept["now"]["out"] == 4 and kept["now"]["away"] == 0


def test_the_study_seed_replaces_the_bars_up_to_the_cut():
    bars = series([105, 120, 120, 120, 105, 104])
    cut = bars.days[-3]
    seeded = stays.track(bars, 0, {"cut": cut, "low": ("2023-12-01", "1" * 40)})["low"]["now"]
    assert (seeded["start"], seeded["day"], seeded["out"]) == ("2023-12-01", 42, 0)
    plain = stays.track(bars, 0, {"cut": cut})["low"]["now"]
    assert plain["day"] == 2


def past(n, moves, end="2001-01-01", z=None):
    a = [round(m * 1000) for m in moves]
    return dict(s="2000-01-03", e=end, c=end, n=n, out=0, b5=2.0, bc=3.0, a5=-1.0, z=z or "1" * n, a=a,
                q=[100000 + v for v in a], d=[str(date(2000, 1, 3) + timedelta(days=i)) for i in range(len(a))],
                r=["baf"] * n)


def test_split_measures_from_the_first_close_in_the_zone_at_day_n():
    long = past(6, [0, 0, 0, 1, -5, -5, 0, 0, 0, 5, 9, 9, 9, 9, 9, 9], z="110111")
    s = stays.split([stays._paths(p, False) for p in (long, dict(past(2, [0] * 12)), dict(past(3, [0] * 13)))], 3, "low", False)
    assert (s["shorter"], s["reached"]) == (1, 2)
    first = next(c for c in s["cases"] if c["days"] == 6)
    assert first["date"] == "2000-01-06"          # day 3 closed outside, so day 4 is the entry
    assert first["d5"] == pytest.approx(100 * (0 - 1) / 101, abs=1e-6)
    assert first["far"] == pytest.approx(100 * (-5 - 1) / 101, abs=1e-6)
    assert s["inside"]["med"] == 2.0 and s["after"]["down"] == 1


def test_regime_needs_five_closes_and_uses_his_curve_bands():
    days = dates(70)
    up = [(d, float(i)) for i, d in enumerate(days)]
    turn = up[:-1] + [(days[-1], -100.0)]
    at = stays.regime(dict(vix=up, dollar=turn, curve=[(days[-1], 50.0)]))
    assert at(days[-1]) == "axf"
    assert stays.regime(dict(vix=[], dollar=[], curve=[(days[-1], -1.0)]))(days[-1]) == "nni"
    assert stays.regime(dict(vix=[], dollar=[], curve=[(days[-1], 50.1)]))(days[-1]) == "nns"


def book(**change):
    base = dict(name="Silver futures", asset_class="Commodity", unit="%", start_year=1975, source="London fixing to August 2000, then futures",
                atr_ratio=0.0, low=[past(2, [0] * 12)] * 9 + [past(8, [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 5, 5, 5, 5])], high=[],
                season={}, evidence={"low": {"since": {"both": 2003, "crowd": 2003}, "both": [["2008-10-30", -10.07, 22.26], ["2018-08-31", -2.2, -2.6]], "crowd": []}})
    return dict(base, **change)


def edition(tmp_path, tail, curve_lag=0, **change):
    bars = series(tail)
    asof = bars.days[-1]
    history = dict(cut=bars.days[-len(tail) - 1], markets={"SILVER_FUT": book(season={asof[5:]: [51, 31, .21, 34, .53]}, **change)})
    row = dict(tab="technicals", label="SILVER_FUT · Daily", signal="EXTREME LOW", score=99, obs_date=asof, x=dict(instrument="SILVER"))
    other = dict(row, label="EURUSD", x=dict(instrument="EURUSD"))
    (tmp_path / "desk_attention.json").write_text(json.dumps(dict(as_of=asof, built_at=asof + "T10:00:00+08:00", rows=[row, other])))
    cftc = json.dumps(dict(rows=[dict(key="SILVER", d=asof, g=dict(nc=dict(p3y=0.0, net=11837)))])).encode()

    def fetch(url, **_):
        if "analogs" in url:
            raise OSError("offline")
        return cftc
    stays.mark(tmp_path, datetime.now(UTC), history=history, collect=lambda markets, now: {"SILVER_FUT": bars},
               macro=lambda now: dict(vix=[], dollar=[], curve=[(bars.days[-1 - curve_lag], 19.0)]), fetch=fetch)
    return json.loads((tmp_path / "desk_attention.json").read_text())["rows"]


def test_the_card_names_the_rare_fact_first_and_no_price(tmp_path):
    rows = edition(tmp_path, [105.0] * 6)
    say, card = rows[0]["plain"], rows[0]["stay"]
    assert say.startswith("Silver has spent 6 sessions in the bottom tenth of its 52-week range, since ")
    assert "without one close outside it. 9 of 10 such stays since 1975 ended sooner." in say
    assert "plain" not in rows[1] and "stay" not in rows[1]
    assert (card["left"]["n"], card["right"]["n"], card["day"]) == (9, 1, 6)
    assert card["regime"][0] == ["2s10s flat (19 bp)", "1 of 1 case, 1 up after 10 sessions"]
    assert "105" not in json.dumps(card)


def test_a_mix_is_named_only_in_stays_of_a_month(tmp_path):
    long = [past(30, [0] * 40)]
    rows = edition(tmp_path, [105.0] * 25, low=[past(2, [0] * 12)] * 9 + long)
    assert "nearest" not in rows[0]["plain"]
    assert "Speculators are near their smallest net long in silver futures in three years and the season turns up: " \
        "that mix has come up only twice before since 2003, in 2008 and 2018." in rows[0]["plain"]
    assert "30 October 2008: −10.1% after 10 sessions, +22.3% after 60." in rows[0]["stay"]["combo"][1]
    (tmp_path / "b").mkdir()
    assert "mix" not in edition(tmp_path / "b", [105.0] * 6)[0]["plain"]


def test_fewer_than_four_in_five_says_nothing(tmp_path):
    rows = edition(tmp_path, [105.0] * 6, low=[past(2, [0] * 12)] * 7 + [past(8, [0] * 18)] * 2)
    assert "plain" not in rows[0]


def hourly(day, hours):
    """Bars of the session of ``day``, by hours since 17:00 New York the evening before. The close is the hour / 10."""
    start = datetime.fromisoformat(day + "T17:00:00-05:00").timestamp() - 86400
    return [(start + 3600 * h, 9, 1, h / 10) for h in hours]


def test_hourly_bars_close_at_seventeen_new_york():
    bars = hourly("2026-12-22", range(24)) + hourly("2026-12-23", range(24)) + hourly("2026-12-24", [0, 1, 2])
    got = stays_feed.sessions(bars, date(2026, 12, 23), 4)
    assert got.days == ["2026-12-22", "2026-12-23"] and got.close == [2.3, 2.3]


def test_a_session_without_its_closing_hours_is_not_a_close():
    full = [b for d in ("21", "22", "23") for b in hourly("2026-12-" + d, range(24))]
    due = date(2026, 12, 24)
    assert stays_feed.sessions(full + hourly("2026-12-24", range(10)), due, 4).days[-1] == "2026-12-23"
    assert stays_feed.sessions(full + hourly("2026-12-24", range(20)), due, 4).days[-1] == "2026-12-23"
    assert stays_feed.sessions(full + hourly("2026-12-24", range(21)), due, 4).days[-1] == "2026-12-24"    # early close
    assert "2026-12-22" not in stays_feed.sessions(hourly("2026-12-21", range(24)) + hourly("2026-12-22", range(18))
                                                   + hourly("2026-12-23", range(24)), due, 4).days


def test_the_frozen_file_has_no_levels_and_every_rare_path():
    history = stays.load()
    assert history["cut"] == "2026-12-24"
    for name, market in history["markets"].items():
        for side in ("low", "high"):
            lengths = sorted((s["n"] for s in market[side]), reverse=True)
            for s in market[side]:
                assert not {"close", "price", "level"} & set(s)
                if s["n"] >= 2 and sum(n < s["n"] for n in lengths) >= .8 * len(lengths):
                    assert "a" in s, (name, side, s["s"])


def test_the_frozen_file_repeats_the_study_at_its_cut():
    """Silver on day 41 of 24 December, against the study's own table (research/c23/today.json on PR #1083)."""
    book = stays.load()["markets"]["SILVER_FUT"]
    at = book["at_cut"]
    got = stays.split([stays._paths(p, False) for p in book[at["side"]]], len(at["z"]), at["side"], False)
    five, ten = got["h5"], got["h10"]
    assert (at["s"], len(at["z"]), got["shorter"], got["reached"]) == ("2026-10-28", 41, 87, 19)
    assert (five["up"], five["down"], ten["up"], ten["down"], ten["flat"]) == (12, 7, 9, 9, 1)
    assert (five["mean"], five["low"], ten["mean"], ten["low"]) == pytest.approx((.25, -7.3, .63, -11.1), abs=.05)


def test_a_stay_that_ends_after_the_cut_joins_the_past_ones():
    bars = series([105, 104, 103, 120, 120, 120, 121, 122, 123, 124, 125])
    cut = bars.days[-10]        # the second close in the zone
    done = stays.track(bars, 0, {"cut": cut, "low": (bars.days[-11], "11")})["low"]["finished"]
    assert [(s["day"], s["last"], s["ended"]) for s in done] == [(3, bars.days[-9], bars.days[-6])]
    closed = stays.close_of(bars, done[0], "%", lambda day: "baf")
    assert (closed["n"], closed["d"][0], closed["b5"]) == (3, bars.days[-11], pytest.approx(100 * (122 / 103 - 1)))
    assert stays.case(dict(closed, live=True), 3, "low", False)["d5"] == pytest.approx(100 * (122 / 103 - 1))


def test_a_cut_on_a_day_the_market_was_shut_still_seeds():
    bars = series([105, 104])
    late = str(date.fromisoformat(bars.days[-1]) + timedelta(days=1))
    now = stays.track(bars, 0, {"cut": late, "low": ("2023-12-01", "1" * 9)})["low"]["now"]
    assert (now["day"], now["last"]) == (9, bars.days[-1])


def test_a_count_behind_the_card_says_so(tmp_path):
    row = dict(places=[dict(date="2026-12-28")])
    assert stays.behind(row, "2026-12-24", "2026-12-29") == 1        # 25 December was shut, then a weekend
    assert stays.behind(row, "2026-12-28", "2026-12-29") == 0
    assert stays.behind({}, "2026-12-24", "2026-12-26") == 0
    assert stays.behind({}, "2026-12-23", "2026-12-26") == 1
    rows = edition(tmp_path, [105.0] * 6)
    f = dict(rows[0]["stay"])
    assert f["late"] == 0


def test_a_late_sentence_names_its_last_close():
    f = dict(name="The dollar index (DXY)", side="high", n=10, since=1975, asof="2026-12-23", late=1, crowd=None, season=None, mix=None,
             company={}, split=dict(shorter=9), now=dict(day=65, out=0, start="2026-09-23", away=0))
    assert stays.sentence(f).startswith("By its close of 23 December, the dollar index (DXY) had spent 65 sessions in the top tenth")


def test_a_late_regime_input_shows_its_date(tmp_path):
    line = edition(tmp_path, [105.0] * 6, curve_lag=2)[0]["stay"]["regime"][0][0]
    assert line.startswith("2s10s flat (19 bp) on ") and line.endswith(", its latest reading")


def test_an_old_positioning_report_is_dated_in_the_sentence():
    f = dict(name="Silver", side="low", n=10, since=1975, asof="2026-12-23", crowd=dict(words="are near their smallest net long in silver futures in three years", turn=True, date="2026-12-07"),
             season=None, mix=None, company={}, split=dict(shorter=9), now=dict(day=41, out=0, start="2026-10-28", away=0))
    assert "Speculators on 7 December, the latest report, were near their smallest net long" in stays.sentence(f)
    f["crowd"]["date"] = "2026-12-14"
    assert "Speculators are near" in stays.sentence(f)


def test_a_basket_day_needs_every_currency(monkeypatch):
    def feed(symbol, *_):
        days = ["2026-12-21", "2026-12-22"] + ([] if symbol == "USDJPY=X" else ["2026-12-23"])
        last = 9 if symbol == "USDINR=X" else 15
        return [(datetime.fromisoformat(f"{d}T{h:02d}:00:00-05:00").timestamp(), 2, 1, 1.5) for d in days for h in range(last + 1)]
    monkeypatch.setattr(stays_feed, "_yahoo", feed)
    got = stays_feed.basket(datetime(2026, 12, 24, 3, tzinfo=UTC))
    assert [d for d, _ in got] == ["2026-12-21", "2026-12-22"]          # no yen on the 23rd, so no basket that day


def test_a_companion_behind_the_card_is_not_counted(monkeypatch):
    bars = series([105.0] * 6)
    old = stays_feed.Bars(bars.days[:-1], bars.close[:-1], None, None)
    history = dict(cut=bars.days[-7], markets={m: book() for m in ("EURUSD", "EURGBP", "EURJPY", "EURCHF")})
    feed = dict(EURUSD=bars, EURGBP=bars, EURJPY=old, EURCHF=old)
    facts = stays.study(history, feed, {}, ["EURUSD"], None, lambda url, **_: b"{}")
    assert facts["EURUSD"]["company"]["weak"] == ("EUR", [("USD", 6), ("GBP", 6)], 2)


def test_the_analogs_date_is_the_markets_own_last_close():
    # Gaps of 1, 3 and a long one of 20 days, as analogs/paths.py packs them.
    spec = dict(start="2026-01-01", count=4, breaks=[20], gaps="E/A=")
    assert stays.last_date(spec) == "2026-01-25"
    with pytest.raises(ValueError):
        stays.last_date(dict(spec, count=9))


def test_a_new_year_without_a_treasury_file_keeps_the_years_before_it(monkeypatch):
    from urllib.error import HTTPError

    def get(url):
        year = url.split(".csv/")[1][:4]
        if year == "2027":
            raise HTTPError(url, 404, "Not Found", None, None)
        return f"Date,2 Yr,10 Yr\n12/31/{year},4.00,5.00\n".encode()
    monkeypatch.setattr(stays_feed, "get", get)
    stays_feed._curve.cache_clear()
    assert stays_feed.treasury(("10 Yr",), date(2027, 1, 1)).days == ["2025-12-31", "2026-12-31"]
    stays_feed._curve.cache_clear()
    with pytest.raises(HTTPError):   # by now the file must be there
        stays_feed.treasury(("10 Yr",), date(2027, 1, 8))
    stays_feed._curve.cache_clear()
