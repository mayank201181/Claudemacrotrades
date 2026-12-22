"""Offline checks using generated clocks. Never invoke a workflow or a data reader."""
from datetime import UTC, datetime, timedelta

import pytest

from scripts import desk_health as health

YEAR = 20261216 // 10000
YEAR_END = datetime(YEAR, 12, 31, tzinfo=UTC)
UTC_DAY = timedelta(days=1)


def source(branch, at):
    if branch == "analogs":
        return dict(cutoff=at.isoformat(), universe=[{"rev": "synthetic"}])
    if branch == "technicals-h4":
        return dict(generated_utc=at.isoformat(), assets={"A": {}})
    return dict(asof=at.date().isoformat(), generated=at.isoformat(), series=[{}])


def publication(branch, built, at, *, h4_repair=False):
    row = health.publication_tab(branch, source(branch, built), at)
    # Main #643 added the H4 watchdog after the C07 base. Check both contracts.
    expected = "technicals_h4.yml" if h4_repair and hasattr(health, "H4_REFRESH") else None
    assert row["repair"] == expected and not row.get("refresh")
    return row["status"]


def test_publication_clocks_are_independent_and_only_h4_can_request_repair():
    sunday = YEAR_END + timedelta(days=(6 - YEAR_END.weekday()) % 7)
    start = sunday.replace(hour=2, minute=37)
    due = start + timedelta(minutes=75)
    assert publication("analogs", start - 7 * UTC_DAY, due - timedelta(seconds=1)) == "ok"
    assert publication("analogs", start - 7 * UTC_DAY, due) == "fail"
    assert publication("analogs", start, due) == "ok"
    for current, hours in [(sunday - UTC_DAY, 30), (sunday, 30), (sunday.replace(hour=23), 3)]:
        limit = current - timedelta(hours=hours)
        assert publication("technicals-h4", limit, current, h4_repair=hours == 3) == "ok"
        assert publication("technicals-h4", limit - timedelta(seconds=1), current, h4_repair=True) == "fail"
        with pytest.raises(ValueError, match="Future 4H"):
            publication("technicals-h4", current + timedelta(seconds=1), current)
    # The new year includes a desk holiday and a weekend. Only the pending release matters.
    next_day = YEAR_END + UTC_DAY
    assert publication("seasonality", YEAR_END - UTC_DAY, next_day) == "ok"
    assert publication("seasonality", YEAR_END - UTC_DAY, next_day.replace(hour=1)) == "fail"
    assert publication("seasonality", YEAR_END, sunday) == "ok"


def test_missing_publications_fail_without_repair_or_publisher_details(monkeypatch):
    def refused(*args):
        raise OSError("not-for-redistribution")

    monkeypatch.setattr(health, "get", refused)
    monkeypatch.setattr(health, "remote", refused)
    monkeypatch.setenv("CHECK_FLOWS", "false")
    doc = health.check(YEAR_END)
    assert {row["tab"] for row in doc["tabs"]} == set(doc["monitored"])
    assert all(row["status"] == "fail" and row["repair"] is None for row in doc["tabs"])
    assert "not-for-redistribution" not in str(doc)


def test_cot_missing_market_warns_even_when_other_markets_are_current():
    day = health.cftc_tab({"meta": {}}, YEAR_END)["expected"]
    meta = dict(report_date=day, lagging=[])
    assert health.cftc_tab({"meta": meta}, YEAR_END)["status"] == "ok"
    row = health.cftc_tab({"meta": dict(meta, missing=["TEST"])}, YEAR_END)
    assert row["status"] == "warn" and row["missing"] == ["TEST"] and row["repair"] is None


def test_a_dated_equity_row_cannot_replace_missing_fx(monkeypatch):
    day = YEAR_END.date()
    equity = dict(last=day.isoformat(), id="INDEX", calendar="XNYS", status="fresh")
    with pytest.raises(ValueError, match="No dated FX"):
        health.market_tab("drivers", dict(series=[equity]), day)
    with pytest.raises(ValueError, match="No dated FX"):
        health.trend_tab(dict(rows=[dict(asset="INDEX", cls="equities", last_date=equity["last"])]), day)
    with pytest.raises(ValueError):
        health.countries_tab(dict(fetch_utc=YEAR_END.isoformat(), rows=[]), {}, YEAR_END, day)
    monkeypatch.setattr(health, "get", lambda *args: {"meta": {"report_date": day.isoformat()}, "rows": []})
    monkeypatch.setattr(health, "remote", lambda *args: {})
    doc = health.check(YEAR_END)
    cftc = next(x for x in doc["tabs"] if x["branch"] == "cftc")
    assert cftc["status"] == "fail" and cftc["repair"] is None


@pytest.mark.parametrize("fn", [health.alt_tab, health.asiaflows_tab])
def test_empty_or_future_collection_cannot_count_as_current(fn):
    with pytest.raises(ValueError):
        fn(dict(built_at=YEAR_END.isoformat(), series=[]), YEAR_END)
    with pytest.raises(ValueError):
        fn(dict(built_at=(YEAR_END + UTC_DAY).isoformat(), series=[{}]), YEAR_END)


def test_skipped_run_does_not_clear_last_failed_main_run(monkeypatch):
    def job(conclusion, branch="main"):
        return dict(head_branch=branch, status="completed", conclusion=conclusion,
                    created_at=YEAR_END.isoformat(), html_url="fixture")

    monkeypatch.setattr(health, "runs", lambda wf, _: [
        job("success", "test"), job("skipped"), job("failure" if wf == "technicals.yml" else "success")])
    errors = health.failing_runs(None)
    assert len(errors) == 1 and errors[0].startswith("technicals.yml: last run failure")


def test_asia_flows_follow_each_print_without_marking_the_tab():
    built = YEAR_END
    row = dict(id="kr", as_of="2026-12-30", overdue=0, next_print_at=(built + timedelta(hours=1)).isoformat(),
               context=[dict(expires_at=(built + timedelta(hours=3)).isoformat())])
    def tab(hours, **kw):
        return health.asiaflows_tab(dict(built_at=built.isoformat(), series=[dict(row, **kw)]), built + timedelta(hours=hours))
    assert tab(.5)["repair"] is None
    assert tab(1)["repair"] == "asiaflows.yml" and tab(1)["status"] == "ok"
    assert tab(3, next_print_at=None)["repair"] == "asiaflows.yml"
    assert tab(1, next_print_at=None, overdue=1)["repair"] is None          # a late source waits two hours
    late = tab(2, next_print_at=None, overdue=1)
    assert late["repair"] == "asiaflows.yml" and late["status"] == "warn"
