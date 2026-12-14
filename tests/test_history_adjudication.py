"""Generated, dimensionless perturbations only. No saved quote fixtures."""
from copy import deepcopy
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

import pytest

from history import accuracy, adjudication
from history.review_evidence import Evidence, controls, publisher_dates


def build(key="LAB", n=70, **kwargs):
    start = date(2004, 2, 2)
    days = [d.isoformat() for i in range(n*2)
            if (d := start + timedelta(days=i)).weekday() < 5][:n]
    spec = dict(id=key, calendar="FX", **kwargs)
    meta = dict(spec, first=days[0], last=days[-1], expected=days[-1], rows=n)
    data = {key: dict(d=days, c=[len(key)]*n, rolls=[], **{f: [None]*n for f in "ohl"})}
    return accuracy.Book({key: spec}, {key: meta}, data), days


def review(b, key="LAB"):
    row = dict(b.meta[key], accuracy=b.index_record(key))
    adjudication.apply(b, [row])
    return row


def test_every_raw_check_keeps_unproved_findings_private():
    b, d = build()
    for code in accuracy.CODES:
        b.record("LAB", code, d[0], len(code), reason="missing_leg")
        b.record("LAB", code, d[-1], len(code), reason="missing_leg")
    rows = [review(b)]
    counts = adjudication.totals(rows)
    for scope in ("recent", "older", "full"):
        assert counts[scope] == {k: {"UNRESOLVED": 1} for k in accuracy.CODES}
    assert list(adjudication.unresolved(rows)) == [
        ("LAB", k, t) for k in sorted(accuracy.CODES) for t in (d[0], d[-1])]
    counts["recent"]["LAB"] = {"FIXED": 1}
    public = adjudication.public_summary(counts)
    assert "LAB" not in public and d[0] not in public and d[-1] not in public


def test_ledger_counts_verified_repairs_once_and_keeps_unreleased_sessions():
    b, d = build()
    b.meta["LAB"]["quarantine"] = [
        dict(date=d[0], action="verified_cross"), dict(date=d[1], action="kept_verified"),
        dict(date=d[-1], action="quarantine")]
    b.masked = {"LAB": [d[-1]]}
    before = deepcopy(b.data)
    series = [review(b)]
    assert b.data == before
    groups = adjudication.totals(series)
    assert groups["older"]["integrity"] == {"FIXED": 1}
    assert groups["recent"] == {"coverage": {"FIXED": 1}, "integrity": {"UNRESOLVED": 1}}
    assert list(adjudication.unresolved(series)) == [("LAB", "integrity", d[-1])]
    b.record("LAB", "integrity", d[0], 1, reason="unit_step")
    assert adjudication.totals([review(b)])["older"]["integrity"] == {"UNRESOLVED": 1}


def test_partial_replay_and_unreadable_upgrade_keep_precise_dates():
    b, d = build()
    for day in d[-3:]:
        b.record("LAB", "secondary", day, 1, reason="close_mismatch")
    prior = review(b)
    inc = accuracy.Book(b.specs, b.meta, b.data, full=False, previous={"LAB": prior})
    inc.record("LAB", "secondary", d[-3])
    row = review(inc)
    assert [v[-1] for v in adjudication.unresolved([row])] == d[-2:]
    inc.record("LAB", "secondary", d[-1])
    assert [v[-1] for v in adjudication.unresolved([review(inc)])] == [d[-2]]
    # An old index can supply only its original worst date.
    del prior["accuracy"]["verdicts"]
    unreadable = accuracy.Book(b.specs, b.meta, {}, previous={"LAB": prior})
    adjudication.apply(unreadable, [prior])
    assert [v[-1] for v in adjudication.unresolved([prior])] == [d[-3]]


def test_recount_requires_fingerprint_and_never_overrides_other_coverage_errors():
    b, d = build()
    b.record("LAB", "coverage", d[-1], 1, reason="gap_count")
    b.gap_counts["LAB"] = 0
    assert list(adjudication.unresolved([review(b)]))
    b.pinned = {"LAB"}
    assert adjudication.totals([review(b)])["full"]["coverage"] == {"FIXED": 1}
    b.record("LAB", "coverage", d[-1], 2, reason="row_count")
    assert list(adjudication.unresolved([review(b)]))


def test_same_publisher_requires_exact_instrument_and_actual_weekday():
    b, days = build("DE10Y", source="Bundesbank", asset_class="Rates")
    day = days[-1]
    s, data = b.specs["DE10Y"], b.data["DE10Y"]
    panel = dict(primary=[[day, None, None, None, len(s["id"])]])
    publisher_dates(s, panel, data, b.revalidated, b.ranges)
    proof = Evidence(b)
    assert proof.decide("DE10Y", "calendar", day, "") == ("EXPLAINED", "official_holiday")
    assert not proof.decide("DE10Y", "calendar", days[0], "")
    weekend = str(date.fromisoformat(day) + timedelta(days=1))
    b.revalidated["DE10Y"].add(weekend)
    assert not proof.decide("DE10Y", "calendar", weekend, "")
    b.record("DE10Y", "integrity", day, 1, reason="unit_step")
    assert not proof.decide("DE10Y", "calendar", day, "")


def test_confirmed_shock_requires_independent_dates_and_follow_through():
    key = "USDZAR"
    b, d = build(key, asset_class="FX", source="test")
    b.data[key]["c"][-2:] = [2*len(key)]*2
    b.ecb_controls = {"USD": dict.fromkeys(d, len("x")), "ZAR": b.col(key).copy()}
    def result():
        return Evidence(b).decide(key, "jumps", d[-2], "unconfirmed_move")
    assert result() == ("EXPLAINED", "official_move")
    b.ecb_controls["ZAR"][d[-1]] = len(key)
    assert result() is None
    del b.ecb_controls["ZAR"][d[-2]]
    assert result() is None


def test_ecb_control_file_ignores_missing_and_rejects_repeated_dates():
    def make(n):
        buffer = BytesIO()
        with ZipFile(buffer, "w") as z:
            z.writestr("eurofxref-hist.csv", "Date,USD,JPY\n" +
                       f"2004-02-04,{len('USD')},N/A\n"*n)
        return controls(buffer.getvalue())
    assert set(make(1)) == {"EUR", "USD"}
    with pytest.raises(ValueError, match="Duplicate"):
        make(2)


def test_fred_republication_can_locate_a_difference_but_never_verify_a_repair():
    b, days = build("VIX", feed="yahoo", second_feed="cboe", symbol="^VIX", second_symbol="VIX")
    day = days[-1]
    b.secondary["VIX"] = {day: len("control")}
    b.cboe_controls = deepcopy(b.secondary)
    assert Evidence(b).decide("VIX", "secondary", day, "") == ("UNRESOLVED", "primary_outlier")
    b.cboe_controls["VIX"][day] = b.col("VIX")[day]
    assert Evidence(b).decide("VIX", "secondary", day, "") == ("UNRESOLVED", "alternate_outlier")


def test_range_needs_both_extremes_and_matching_venue():
    b, days = build("ETF", feed="yahoo", second_feed="cboe")
    d = days[-1]
    for f in "hl":
        b.data["ETF"][f][-1] = len(f)
    proof = Evidence(b)
    b.ranges["ETF"] = {d: (len("h"), len("other"))}
    assert not proof.decide("ETF", "intraday_range", d, "")
    b.ranges["ETF"][d] = (len("h"), len("l"))
    assert proof.decide("ETF", "intraday_range", d, "") == ("EXPLAINED", "checked_range")


def test_sparse_tenor_needs_explicit_tape_evidence():
    b, days = build("NODE", feed="swap_curve")
    d = days[-2]
    b.data["NODE"]["c"][-2] = None
    evidence = Evidence(b)
    assert not evidence.decide("NODE", "curve_gap", d, "")
    b.thin = {"NODE": {d}}
    assert evidence.decide("NODE", "curve_gap", d, "") == ("EXPLAINED", "sparse_tenor")
    assert not evidence.decide("NODE", "curve_kink", d, "")


def test_desk_health_import_without_external_packages():
    subprocess.run([sys.executable, "-S", "-c", "from history.diagnostics import PUBLISHERS"],
                   check=True, cwd=Path(__file__).parents[1])


@pytest.mark.parametrize("key,source,stamp,code", [
    ("IORB", "FRED", "2026-12-06", "seven_day_fix"),
    ("BAMLH0A0HYM2", "FRED", "2023-12-31", "month_end_accrual"),
    ("BAMLH0A0HYM2", "FRED", "2023-12-30", None),
    ("CRV_JP_GOV_5Y", "Japan MoF", "1989-01-28", "saturday_session"),
    ("CRV_JP_GOV_5Y", "Japan MoF", "1989-02-04", None),
    ("CRV_JP_GOV_5Y", "Japan MoF", "1989-01-29", None),
])
def test_calendar_exceptions_need_exact_release_and_historical_schedule(key, source, stamp, code):
    b, _ = build(key, source=source, symbol=key)
    evidence = Evidence(b)
    assert not evidence.decide(key, "calendar", stamp, "")
    b.revalidated[key] = {stamp}
    result = evidence.decide(key, "calendar", stamp, "")
    assert result == (("EXPLAINED", code) if code else None)


@pytest.mark.parametrize("term,first,end,resume", [
    ("20", "1987-01-01", "1993-09-30", "1993-10-01"),
    ("30", "2002-02-18", "2006-02-08", "2006-02-09"),
])
def test_documented_suspension_cannot_hide_a_missed_release(term, first, end, resume):
    key = f"CRV_US_GOV_{term}Y"
    b, _ = build(key, source="US Treasury", symbol=term+" yr")
    evidence = Evidence(b)
    b.gap_list[key].append([first, end, 1])
    assert evidence.decide(key, "gaps", resume, "") == ("EXPLAINED", "suspended_tenor")
    assert evidence.decide(key, "curve_gap", first, "") == ("EXPLAINED", "suspended_tenor")
    assert not evidence.decide(key, "curve_gap", resume, "")
    b.gap_list[key][0][0] = "1970-01-01"
    assert not evidence.decide(key, "gaps", resume, "")


def test_tenor_gap_only_for_explicitly_nontrading_bnm_benchmark():
    from history.malaysia_benchmarks import _panel
    day = "2004-04-01"
    empty = f"instrument,tenure,date,volume,close\nmgs,5y,{day},,\n"
    seen = {"5y": set()}
    _panel(empty.encode(), nontrading=seen)
    assert not seen["5y"]
    _panel(empty.replace(",,", ",0,").encode(), nontrading=seen)
    assert seen["5y"] == {day}
