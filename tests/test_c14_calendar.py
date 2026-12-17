"""Synthetic public calendar fixtures, no outcomes or external calls."""
from datetime import datetime, timedelta
import json

from attention.calendar_events import events_for, load
from attention.calendar_markets import banks_for

NOW = datetime.fromisoformat("2026-12-18T06:30+08:00")


def _write(tmp_path, rows, stamp=NOW):
    countries = tmp_path / "countries"
    countries.mkdir(exist_ok=True)
    (countries / "countries.json").write_text(json.dumps({"cal": rows, "fetch_utc": stamp.isoformat()}))


def test_bank_mapping():
    for name, expected in {
        "AUDJPY": {"AU", "JP"}, "USDJPY": {"US", "JP"}, "AU10Y": {"AU"}, "GOLD": {"US"},
        "ACGB10Y": {"AU"}, "SPX": {"US"}, "VIX": {"US"}, "EUR10Y_AAA": {"EA"},
        "France|cpi_yoy": {"EA"}, "KOSPI_SPX": {"KR", "US"}, "USDTHB__ASX200": {"US", "TH", "AU"},
        "NZDCAD": {"NZ", "CA"}, "unknown": set(), "US_JP_2Y": {"US", "JP"},
    }.items():
        assert banks_for({"x": {"instrument": name}}) == expected
    assert banks_for({"tab": "cftc", "id": "JPY"}) == {"US", "JP"}
    country = {"tab": "countries", "id": "Australia|wages"}
    assert banks_for(country) == {"AU", "US"}
    assert banks_for({**country, "fwd": {"role": "yield"}}) == {"AU"}
    assert banks_for({**country, "role": "equity", "id": "Australia|fx_fix"}) == {"AU", "US"}


def test_speeches_decisions_and_eligible_releases(tmp_path):
    _write(tmp_path, [
        {"c": "Australia", "d": "2026-12-22", "k": "data", "ev": "Consumer Price Index, Australia"},
        {"c": "Australia", "d": "2026-12-22", "k": "data", "ev": "Producer Price Indexes, Australia"},
        {"c": "Australia", "d": "2026-12-22", "k": "speech", "ev": "Speech by RBA Governor"},
        {"c": "Australia", "d": "2026-12-22", "k": "speech", "ev": "Speech by RBA Deputy Governor"},
        {"c": "Australia", "d": "2026-12-24", "k": "cb", "ev": "Minutes"},
        {"c": "Japan", "d": "2026-12-18", "k": "cb", "ev": "Monetary policy decision"},
        {"c": "Japan", "d": "2026-12-18", "k": "data", "ev": "CPI", "t": "06:30"},
        {"c": "United States", "d": "2026-12-23", "t": "21:30", "k": "data", "ev": "Personal Income and Outlays"},
        {"c": "United States", "d": "2026-12-23", "t": "21:30", "k": "data", "ev": "GDP (Third Estimate)"},
        {"c": "United States", "d": "2026-12-31", "k": "cb", "ev": "FOMC"},
        {"c": "United States", "d": "2027-01-01", "k": "data", "ev": "Employment Situation"},
        {"c": "Australia", "d": 12, "k": "data", "ev": "CPI"},
        None,
    ])
    events = load(tmp_path, NOW)
    assert {x["what"] for x in events_for({"id": "AUDJPY"}, events, NOW)} == {
        "BoJ (time?)", "AU CPI", "RBA speech"}
    assert [x["what"] for x in events_for({"id": "USDJPY"}, events, NOW)] == [
        "BoJ (time?)", "US PCE", "FOMC"]
    assert not events_for({"id": "JP10Y"}, events, NOW + timedelta(hours=4))
    assert len(events_for({"id": "ACGB"}, events, NOW)) == 2


def test_dedup_clock_and_staleness(tmp_path):
    _write(tmp_path, [
        {"c": "Japan", "d": "2026-12-18", "k": "data", "ev": "CPI"},
        {"c": "Japan", "d": "2026-12-18", "k": "cb", "ev": "Monetary policy decision"},
    ])
    (tmp_path / "events").mkdir()
    (tmp_path / "events/next48h.json").write_text(json.dumps({
        "built_sgt": NOW.isoformat(), "events": [
            {"country": "Japan", "date": "2026-12-18", "time_sgt": "05:30", "kind": "data", "event": "CPI"},
            {"country": "Japan", "date": "2026-12-18", "time_sgt": "11:00", "kind": "cb", "event": "BoJ"},
        ]}))
    assert events_for({"id": "JGB10Y"}, load(tmp_path, NOW), NOW) == [
        {"kind": "meeting", "what": "BoJ", "when": "2026-12-18"}]
    for delta in (timedelta(days=2), -timedelta(hours=1)):
        _write(tmp_path, [{"c": "Canada", "d": "2026-12-23", "k": "cb", "ev": "BoC"}], NOW - delta)
        assert not events_for({"id": "TSX"}, load(tmp_path, NOW), NOW)


def test_verified_2027_calendar_and_singapore_dates(tmp_path):
    now = datetime.fromisoformat("2027-01-20T06:30+08:00")
    events = load(tmp_path, now)
    dates = {item["what"]: item["when"] for item in events_for({"id": "AUDUSD"}, events, now)}
    assert dates["FOMC"] == "2027-01-28"  # issuer date Jan 27
    assert dates["AU CPI"] == "2027-01-27"
    assert dates["AU jobs"] == "2027-01-21"
    assert not {"PBoC", "LPR"} & {x["what"] for x in events}  # rule-derived LPR


def test_china_one_year_fixing_requires_a_published_date(tmp_path):
    _write(tmp_path, [
        {"c": "China", "d": "2026-12-21", "k": "cb", "ev": "China loan prime rate (date rule-derived)"},
        {"c": "China", "d": "2026-12-22", "k": "data", "ev": "5-y Loan Prime Rate"},
        {"c": "China", "d": "2026-12-23", "k": "data", "ev": "1-y Loan Prime Rate"},
    ])
    assert events_for({"id": "CSI300"}, load(tmp_path, NOW), NOW) == [
        {"kind": "meeting", "what": "LPR", "when": "2026-12-23"}]


def test_non_bank_officials_do_not_create_a_policy_event(tmp_path):
    _write(tmp_path, [
        {"c": "France", "d": "2026-12-22", "k": "other", "ev": "President delivers speech"},
        {"c": "China", "d": "2026-12-22", "k": "speech", "ev": "Chinese President Speech"},
        {"c": "United States", "d": "2026-12-22", "k": "other", "ev": "Senate Banking Committee Chair Remarks"},
        {"c": "Euro area", "d": "2026-12-23", "k": "other", "ev": "European Central Bank President Speaks"},
    ])
    assert events_for({"id": "EURUSD"}, load(tmp_path, NOW), NOW) == [
        {"kind": "meeting", "what": "ECB speech", "when": "2026-12-23"}]
    assert not events_for({"id": "CSI300"}, load(tmp_path, NOW), NOW)


def test_explicit_roles_and_published_decisions_only(tmp_path):
    def event(kind, title, **extra):
        return {"c": "United States", "d": "2026-12-22", "k": kind, "ev": title, **extra}

    _write(tmp_path, [
        event("speech", "Fed Vice Chair Speaks", t="07:00"),
        event("cb", "Fed Governor Remarks", t="09:00"),
        event("other", "Boston Fed President Speech", t="10:00"),
        event("speech", "Fed Chair Powell Testifies", t="11:00"),
        event("cb", "FOMC meeting", t="12:00"),
        event("cb", "FOMC meeting minutes", t="13:00"),
        event("cb", "Federal Reserve survey", t="14:00"),
        event("cb", "FOMC", status="POSTPONED", d="2026-12-23", t="15:00"),
        event("data", "GDP", proxy=True),
        event("data", "CPI", t="01:00-05:00"),
        event("data", "CPI", d="20261221"),
        event("data", "CPI", status="CHECK OUTCOME"),
        {"c": "United Kingdom", "d": "2026-12-22", "k": "speech", "ev": "BOE Gov Bailey Speaks"},
    ])
    events = load(tmp_path, NOW)
    assert [(e["what"], e["time_sgt"]) for e in events] == [
        ("FOMC speech", "11:00"), ("FOMC", "12:00"), ("BoE speech", None)]


def test_withdrawal_supersedes_other_fresh_and_standing_sources(tmp_path):
    _write(tmp_path, [{"c": "Japan", "d": "2026-12-18", "k": "data", "ev": "CPI"}])
    (tmp_path / "events").mkdir()
    path = tmp_path / "events/next48h.json"
    path.write_text(json.dumps({
        "built_sgt": NOW.isoformat(), "events": [
            {"country": "Japan", "date": "2026-12-18", "time_sgt": "05:30", "kind": "data", "event": "CPI",
             "status": "CHECK OUTCOME"}]}))
    assert not events_for({"id": "JGB10Y"}, load(tmp_path, NOW), NOW)
    now = datetime.fromisoformat("2027-01-20T06:30+08:00")
    _write(tmp_path, [{"c": "United States", "d": "2027-01-28", "k": "cb",
                       "ev": "FOMC", "status": "POSTPONED"}], now)
    assert not any(e["what"] == "FOMC" for e in load(tmp_path, now))
