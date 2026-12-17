"""Offline as-of calendar checks. The event study does not need a network connection."""
from datetime import date
import json

import pytest

from attention.score import session_age
from research.c14.calendar_build import _combine, _resolve
from research.c14.calendar_events import PIN, events_for, load
from research.c14.calendar_markets import banks_for


@pytest.fixture(scope="module")
def schedule():
    return load()


def test_schedule_has_only_forward_records(schedule):
    _, indexed = schedule
    dates = json.loads(PIN.read_text())["dates"]
    assert all(known < when and src and (not stop or known < stop <= when)
               for _, _, known, when, _, src, stop in dates)
    assert all(0 <= session_age(day, when) <= 10 and day < when
               for (_, _, day), rows in indexed.items() for when, _ in rows)
    assert all(date.fromisoformat(day).isoformat() == day for _, _, day in indexed)


def test_original_fomc_dates_and_prospective_cancellation(schedule):
    def meeting(day):
        return events_for({"id": "SPX"}, schedule, day)["meeting"]
    # The March 3 emergency cut could not be tagged in advance.
    assert meeting("2020-03-02") is False
    assert meeting("2020-03-03") is False
    assert meeting("2020-03-04") == ("2020-03-18", "FOMC")  # exactly 10 weekdays
    assert meeting("2020-03-13") == ("2020-03-18", "FOMC")
    assert meeting("2020-03-16") is False  # cancellation announced on Sunday
    assert meeting("2020-03-18") is False


def test_prior_statements_and_coverage_gaps(schedule):
    for market, day, target, label in [
        ("FTSE", "2009-07-01", "2009-07-09", "BoE"),
        ("TSX", "2001-01-18", "2001-01-23", "BoC"),
        ("ACGB10Y", "2007-04-02", "2007-04-03", "RBA"),
        ("JGB10Y", "2010-11-01", "2010-11-05", "BoJ"),
        ("NIFTY", "2007-07-26", "2007-07-31", "RBI"),
        ("USDTHB", "2009-06-19", "2009-06-24", "FOMC"),
    ]:
        assert events_for({"id": market}, schedule, day)["meeting"] == (target, label)
    # A known U.S. positive counts on the pair. A negative requires both legs.
    assert events_for({"id": "USDTHB"}, schedule, "2009-07-06")["meeting"] is None
    assert events_for({"id": "SPX"}, schedule, "2009-07-06")["meeting"] is False
    assert events_for({"id": "SPX"}, schedule, "2013-09-27")["data"] == ("2013-10-04", "US payrolls")
    assert events_for({"id": "SPX"}, schedule, "2013-10-07")["data"] is None


def test_announcement_clock_and_later_c13_entry(tmp_path):
    data = {
        "monitored": [["US", "data", "2024-04-01", "2024-04-30"]],
        "dates": [
            ["US", "data", "2024-04-01", "2024-04-08", "US jobs", "x", ""],
            ["US", "data", "2024-04-06", "2024-04-09", "US CPI", "y", ""],
            ["US", "data", "2024-04-01", "2024-04-22", "US GDP", "z", ""],
        ],
    }
    path = tmp_path / "cal.json"
    path.write_text(json.dumps(data))
    cal = load(path)
    row = {"id": "GLD"}
    assert events_for(row, cal, "2024-04-05")["data"] == ("2024-04-08", "US jobs")
    # Friday publication and Monday settlement. Exclude Monday's event.
    # Saturday's calendar addition is still unknown. The 10-day test stays
    # anchored to Friday, excluding the 22nd even though entry is later.
    assert events_for(row, cal, "2024-04-05", after="2024-04-08")["data"] is False
    assert events_for(row, cal, "2024-04-08")["data"] == ("2024-04-09", "US CPI")
    data["dates"][0][2] = "2024-04-08"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="Bad as-of"):
        load(path)


def test_no_retroactive_revision_or_gap_filling():
    records = [
        ("US", "data", "2024-04-01", "2024-04-09", "US CPI", "pin:1", "", "a"),
        ("US", "data", "2024-04-03", "2024-04-10", "US CPI", "pin:2", "", "b"),
        ("US", "data", "2024-04-05", "2024-04-11", "US CPI", "USCAL-x", "", ""),
        ("US", "data", "2024-04-06", "2024-04-10", "US CPI", "pin:3", "", "c"),
    ]
    a, b, c = _resolve(records)
    assert a[-1] == b[2] and b[-1] == c[2] and c[-1] == ""
    assert _combine({("US", "data"): [("2021-01-01", "2021-01-10"), ("2021-01-11", "2021-01-19"),
                                      ("2021-01-21", "2021-01-31")]}) == [
        ["US", "data", "2021-01-01", "2021-01-19"], ["US", "data", "2021-01-21", "2021-01-31"]]


def test_issuer_mapping_keeps_hybrid_legs_separate():
    hybrid = {"instrument": "USDCAD_NKY", "outcome": "NKY", "role": "leg_b"}
    assert banks_for(hybrid) == {"JP"}
    assert banks_for({**hybrid, "role": "joint"}) == {"US", "CA", "JP"}
    assert banks_for({"instrument": "CAD", "tab": "cftc"}) == {"US", "CA"}
    assert banks_for({"instrument": "Japan|cpi_yoy", "tab": "countries", "role": "fx"}) == {"US", "JP"}
    assert banks_for({"instrument": "Japan|fx_usd", "tab": "countries", "role": "yield"}) == {"US", "JP"}
    assert banks_for({"instrument": "Japan|cpi_yoy", "tab": "countries", "role": "yield"}) == {"JP"}


def test_published_mixed_feeds_and_revised_clocks(schedule):
    # The same future activity must not turn into a negative when the
    # publisher has an alternate title or a blank consensus field.
    for symbol, day, kind, expected in [
        ("CSI300", "2026-08-19", "meeting", ("2026-08-20", "LPR")),
        ("SMI", "2025-07-25", "data", ("2025-08-05", "CH CPI")),
        ("SMI", "2025-08-01", "data", ("2025-08-04", "CH CPI")),
        ("OMX30", "2026-06-10", "meeting", ("2026-06-17", "Riksbank")),
        ("TAIEX", "2026-06-10", "meeting", ("2026-06-18", "CBC")),
        ("OSEBX", "2026-05-08", "data", ("2026-05-11", "NO CPI")),
    ]:
        assert events_for({"id": symbol}, schedule, day)[kind] == expected
    # On the first date of the new vintage an old US shutdown date goes
    # away. The caller can still recover its originally scheduled version.
    _, index = schedule
    for title, previous, new, day_before, effective in [
        ("US CPI", "2025-10-15", "2025-10-24", "2025-10-13", "2025-10-14"),
        ("US payrolls", "2025-12-05", "2025-12-16", "2025-11-24", "2025-11-25"),
        ("US CPI", "2025-12-10", "2025-12-18", "2025-11-24", "2025-11-25"),
    ]:
        assert (previous, title) not in index.get(("US", "data", effective), ())
        rows = json.loads(PIN.read_text())["dates"]
        assert any(r[3] == previous and r[4] == title and r[2] <= day_before < r[6] == effective for r in rows)
        assert any(r[3] == new and r[4] == title and r[2] == effective for r in rows)


def test_country_activity_does_not_imply_both_kinds_are_observable():
    from research.c14.calendar_snapshots import _supported

    code = {"KEYS": {
        "ff": {("JPY", "BOJ Policy Rate"): "JP_BOJ"},
        "investing": {("SEK", "Interest Rate Decision"): "SE_RIKS"},
        "wallstreetcn": {("", "中国CPI同比"): "CN_CPI"},
    }, "BANKS": {"JP_BOJ", "SE_RIKS"}}
    covered = _supported(code)
    assert covered["wallstreetcn"] == {("CN", "data")}
    assert ("CN", "meeting") in covered["ff"]  # explicitly named one-year LPR
    assert ("SE", "meeting") in covered["investing"]
    assert ("SE", "meeting") not in covered["ff"]
    assert ("SE", "data") in covered["investing"]  # explicitly named CPIF
