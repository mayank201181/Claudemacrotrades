"""python -m pytest -q tests/test_desk_health.py (desk health watchdog, 13 Dec 2026)."""
from datetime import UTC, datetime, timedelta

import pytest

from scripts import desk_health as h


def test_expected_session_waits_for_the_morning_jobs():
    # Tue 06:30 SGT: Monday's close is not yet due; 07:30 SGT it is.
    assert h.expected_session(datetime(2026, 12, 14, 22, 30, tzinfo=UTC)).isoformat() == "2026-12-11"
    assert h.expected_session(datetime(2026, 12, 14, 23, 30, tzinfo=UTC)).isoformat() == "2026-12-14"
    # Sunday: Friday.
    assert h.expected_session(datetime(2026, 12, 13, 2, 0, tzinfo=UTC)).isoformat() == "2026-12-11"


def test_cftc_expected_report():
    doc = {"meta": {"report_date": "2026-12-08", "lagging": []}}
    # Fri 11 Dec 23:00 UTC: release 20:30 + 6 h not passed, the 1 Dec report is still the bar.
    assert h.cftc_tab(doc, datetime(2026, 12, 11, 23, 0, tzinfo=UTC))["expected"] == "2026-12-01"
    # Twice weekly from 14 Dec 2026: Monday 14 Dec positions out Wed 16 Dec, Wednesday 16 Dec out Fri 18 Dec.
    assert h.cftc_tab(doc, datetime(2026, 12, 16, 23, 0, tzinfo=UTC))["status"] == "ok"
    assert h.cftc_tab(doc, datetime(2026, 12, 17, 3, 0, tzinfo=UTC))["expected"] == "2026-12-14"
    t = h.cftc_tab(doc, datetime(2026, 12, 19, 8, 0, tzinfo=UTC))
    assert t["expected"] == "2026-12-16" and t["status"] == "fail" and t["repair"] == "cftc.yml"


def test_market_tab_known_lags_are_not_alarms():
    rep = {"series": [
        dict(id="EURUSD", last="2026-12-11", calendar="FX", status="fresh", lag_sessions=0, reason="previous_close"),
        dict(id="UK10Y", last="2026-12-09", calendar="GBP", status="stale", lag_sessions=2, reason="source_lag"),
        dict(id="EU2Y", last="2026-12-10", calendar="XECB", status="stale", lag_sessions=1, reason="ecb_curve_publication"),
        dict(id="USDBRL", last="2026-12-08", calendar="FX", status="stale", lag_sessions=3, reason="no_new_fx_observation"),
        dict(id="USDJPY", last="2026-12-10", calendar="FX", status="stale", lag_sessions=1, reason="no_new_fx_observation"),
    ]}
    from datetime import date
    t = h.market_tab("hybrid", rep, date(2026, 12, 11))
    assert t["status"] == "warn" and t["repair"] is None
    assert [x.split()[0] for x in t["stale_unexplained"]] == ["USDBRL", "USDJPY"]
    t = h.market_tab("hybrid", rep, date(2026, 12, 14))
    assert t["status"] == "fail" and t["repair"] == "hybrid.yml"


def test_repair_guards(monkeypatch):
    now = datetime(2026, 12, 14, 23, 30, tzinfo=UTC)
    posted = []
    monkeypatch.setattr(h, "post", lambda url, token, payload: posted.append(url) or 204)
    monkeypatch.setattr(h, "runs", lambda wf, token: [] if wf != "drivers.yml" else
                        [dict(status="in_progress", created_at="2026-12-14T23:20:00Z")])
    tabs = [dict(branch="technicals", repair="technicals.yml", as_of="2026-12-11"),
            dict(branch="drivers", repair="drivers.yml", as_of="2026-12-11"),
            dict(branch="hybrid", repair=None, as_of="2026-12-14"),
            dict(branch="vol", repair=None, as_of="2026-12-11")]
    prev = {"repairs": [dict(sgt_date="2026-12-15", workflow="technicals.yml", result="dispatched")] * 3}
    log = h.repair(tabs, now, "t", prev)
    got = {x["workflow"]: x["result"] for x in log[3:]}
    assert got["technicals.yml"] == "cap reached"
    assert got["drivers.yml"].startswith("skipped")
    assert got["vol.yml"] == "dispatched" and len(posted) == 1


def test_vol_is_not_rerun_for_a_holiday_row_in_hybrid(monkeypatch):
    monkeypatch.setattr(h, "runs", lambda wf, token: [])
    monkeypatch.setattr(h, "post", lambda *a: 204)
    now = datetime(2027, 1, 2, 9, 30, tzinfo=UTC)
    tabs = [dict(branch="hybrid", repair=None, as_of="2027-01-01", expected="2026-12-31"),
            dict(branch="vol", repair=None, as_of="2026-12-31", expected="2026-12-31")]
    assert h.repair(tabs, now, "t", None) == [] and tabs[1]["repair"] is None
    tabs[1]["as_of"] = "2026-12-30"
    assert [x["result"] for x in h.repair(tabs, now, "t", None)] == ["dispatched"]


def test_repair_survives_a_failed_fetch(monkeypatch):
    monkeypatch.setattr(h, "runs", lambda wf, token: [])
    monkeypatch.setattr(h, "post", lambda *a: 204)
    tabs = [dict(branch="hybrid", status="fail", error="URLError", repair=None),
            dict(branch="vol", repair=None, as_of="2026-12-11")]
    assert h.repair(tabs, datetime(2026, 12, 14, 23, 30, tzinfo=UTC), "t", None) == []


def test_trend_recomputed_at_check_time():
    from datetime import date
    doc = {"rows": [dict(asset="USDJPY", cls="fx", last_date="2026-12-14", stale=False),
                    dict(asset="EURUSD", cls="fx", last_date="2026-12-14", stale=False),
                    dict(asset="NKY", cls="equity", last_date="2026-12-15", stale=False)]}
    t = h.trend_tab(doc, date(2026, 12, 15))
    assert t["status"] == "fail" and t["repair"] == "trendlabels.yml" and t["as_of"] == "2026-12-14"
    assert h.trend_tab(doc, date(2026, 12, 14))["status"] == "ok"


def test_one_thin_onshore_pair_does_not_date_the_trend_tab():
    from datetime import date
    def tab(inr, eur="2026-12-24"):
        return h.trend_tab({"rows": [dict(asset="EURUSD", cls="fx", last_date=eur),
                                     dict(asset="USDINR", cls="fx", last_date=inr)]}, date(2026, 12, 24))
    t = tab("2026-12-23")
    assert t["status"] == "warn" and t["repair"] is None and t["stale"] == ["USDINR 2026-12-23"]
    assert tab("2026-12-22")["status"] == "fail"          # two sessions behind is a fault
    assert tab("2026-12-24", "2026-12-23")["status"] == "fail"


def test_refresh_once_when_many_lines_missed_the_close(monkeypatch):
    from datetime import date
    rows = [dict(id="EURUSD", last="2026-12-14", calendar="FX", status="fresh", lag_sessions=0, reason="previous_close")]
    rows += [dict(id=f"P{i}", last="2026-12-11", calendar="FX", status="stale", lag_sessions=1,
                  reason="no_new_fx_observation") for i in range(12)]
    t = h.market_tab("hybrid", {"series": rows}, date(2026, 12, 14))
    assert t["status"] == "warn" and t["repair"] is None and t["refresh"] == "hybrid.yml" and t["late_close"] == 12
    t9 = h.market_tab("hybrid", {"series": rows[:10]}, date(2026, 12, 14))
    assert t9["refresh"] is None
    posted = []
    monkeypatch.setattr(h, "post", lambda url, token, payload: posted.append(url) or 204)
    monkeypatch.setattr(h, "runs", lambda wf, token: [])
    tabs = [t]
    # 07:40 SGT: too early.
    assert h.repair(tabs, datetime(2026, 12, 14, 23, 40, tzinfo=UTC), "t", None) == []
    log = h.repair(tabs, datetime(2026, 12, 15, 1, 0, tzinfo=UTC), "t", None)
    assert log[0]["why"] == "refresh" and log[0]["result"] == "dispatched" and len(posted) == 1
    # Once per Singapore day.
    assert h.repair(tabs, datetime(2026, 12, 15, 3, 0, tzinfo=UTC), "t", {"repairs": log}) == log


def test_vol_refresh_waits_for_a_hybrid_dispatched_in_the_same_round(monkeypatch):
    monkeypatch.setattr(h, "post", lambda *a: 204)
    monkeypatch.setattr(h, "runs", lambda wf, token: [])
    tabs = [dict(branch="hybrid", refresh="hybrid.yml", as_of="2026-12-14"),
            dict(branch="vol", refresh="vol.yml", as_of="2026-12-14")]
    log = h.repair(tabs, datetime(2026, 12, 15, 1, 0, tzinfo=UTC), "t", None)
    got = {x["workflow"]: x["result"] for x in log}
    assert got == {"hybrid.yml": "dispatched", "vol.yml": "skipped: Hybrid still running"}
    log2 = h.repair(tabs, datetime(2026, 12, 15, 1, 30, tzinfo=UTC), "t", {"repairs": log})
    assert [x["result"] for x in log2[2:]] == ["dispatched"] and log2[2]["workflow"] == "vol.yml"


def test_download_sends_token_to_the_api_only(monkeypatch):
    from scripts import freshness as f
    seen = []

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b"{}"
    monkeypatch.setenv("GH_TOKEN", "tok")
    monkeypatch.setattr(f.urllib.request, "urlopen", lambda req, timeout: seen.append(req) or R())
    f.download("https://api.github.com/repos/x/y/git/ref/heads/a")
    f.download("https://raw.githubusercontent.com/x/y/abc/file.json")
    assert seen[0].get_header("Authorization") == "Bearer tok"
    assert seen[1].get_header("Authorization") is None


class _Body:
    def __init__(self, body): self.body = body
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self): return self.body


def _outage(monkeypatch, api):
    """raw.githubusercontent.com is down, as on 26 Dec 2026 16:17-17:17 UTC; `api` answers for the GitHub API."""
    from urllib.error import HTTPError
    from scripts import freshness as f
    calls = []

    def urlopen(req, timeout):
        calls.append(req)
        code = 503 if req.full_url.startswith("https://raw.") else api
        if isinstance(code, int):
            raise HTTPError(req.full_url, code, "down", {}, None)
        return _Body(code)
    monkeypatch.setattr(f.urllib.request, "urlopen", urlopen)
    monkeypatch.setenv("GH_TOKEN", "tok")
    return calls


def test_raw_outage_reads_the_same_file_through_the_api(monkeypatch):
    calls = _outage(monkeypatch, b'{"seen": {"x": 1}}')
    assert h.last_report() == {"seen": {"x": 1}}
    assert calls[1].full_url == f"{h.API}/contents/health.json?ref=health-data"
    assert calls[1].get_header("Accept") == "application/vnd.github.raw+json"
    assert calls[0].get_header("Authorization") is None and calls[1].get_header("Authorization") == "Bearer tok"


def test_unreadable_last_report_stops_the_run_but_a_missing_one_does_not(monkeypatch):
    from urllib.error import HTTPError
    _outage(monkeypatch, 502)
    with pytest.raises(HTTPError):
        h.last_report()
    _outage(monkeypatch, 404)
    assert h.last_report() is None


def test_h4_rerun_before_it_expires(monkeypatch):
    # 17 Dec 2026: the 23:01 UTC edition expired at 02:01 UTC and the next scheduled run came at 03:12 UTC.
    doc = lambda built: {"generated_utc": built, "assets": [{"id": "EURUSD"}]}
    now = datetime(2026, 12, 17, 0, 30, tzinfo=UTC)
    t = h.publication_tab("technicals-h4", doc("2026-12-16T23:01:50+00:00"), now)
    assert t["status"] == "ok" and t["repair"] == "technicals_h4.yml"
    t = h.publication_tab("technicals-h4", doc("2026-12-17T00:01:00+00:00"), now)
    assert t["status"] == "ok" and t["repair"] is None
    t = h.publication_tab("technicals-h4", doc("2026-12-16T23:01:50+00:00"), datetime(2026, 12, 17, 2, 30, tzinfo=UTC))
    assert t["status"] == "fail" and t["repair"] == "technicals_h4.yml"
    # Saturday: no new 4-hour bars, an older edition is not re-run.
    t = h.publication_tab("technicals-h4", doc("2026-12-18T22:00:00+00:00"), datetime(2026, 12, 19, 6, 0, tzinfo=UTC))
    assert t["status"] == "ok" and t["repair"] is None
    # The hourly job gets a larger daily cap than the daily jobs.
    monkeypatch.setattr(h, "runs", lambda wf, token: [])
    monkeypatch.setattr(h, "post", lambda *a: 204)
    prev = {"repairs": [dict(sgt_date="2026-12-17", workflow="technicals_h4.yml", result="dispatched")] * 5}
    log = h.repair([dict(branch="technicals-h4", repair="technicals_h4.yml")], now, "t", prev)
    assert log[-1]["result"] == "dispatched"
    prev = {"repairs": [dict(sgt_date="2026-12-17", workflow="technicals_h4.yml", result="dispatched")] * 20}
    assert h.repair([dict(branch="technicals-h4", repair="technicals_h4.yml")], now, "t", prev)[-1]["result"] == "cap reached"


def test_seasonality_is_published_once_history_has_a_newer_session():
    # 22 Dec 2026: History finished the 21 Dec session at 07:24 SGT; the publisher's schedule had not run by 09:34.
    def tabs(season, hist, **extra):
        return [dict(branch="seasonality", as_of=season, repair=None),
                dict(branch="history", as_of=hist, repair=None, **extra)]
    waiting = tabs("2026-12-18", "2026-12-21")
    h.publish_waiting_seasonality(waiting)
    assert waiting[0]["repair"] == "seasonality.yml" and waiting[1]["repair"] is None
    for case in (tabs("2026-12-21", "2026-12-21"), tabs(None, "2026-12-21"), tabs("2026-12-18", None),
                 tabs("2026-12-18", "2026-12-21", error="Last History run failed")):
        h.publish_waiting_seasonality(case)
        assert case[0]["repair"] is None
    h.publish_waiting_seasonality([dict(branch="history", as_of="2026-12-21")])


def test_moves_is_held_to_the_session_history_should_carry():
    def doc(asof, rows=1):
        return dict(built_at="2026-12-22T23:35:00+00:00", asof=asof, rows=[{"id": "EURUSD"}] * rows)
    evening, later = datetime(2026, 12, 23, 0, 30, tzinfo=UTC), datetime(2026, 12, 23, 1, 5, tzinfo=UTC)
    assert h.publication_tab("moves", doc("2026-12-21"), evening)["status"] == "ok"  # 19:30 New York, due at 20:00
    late = h.publication_tab("moves", doc("2026-12-21"), later)
    assert (late["tab"], late["status"], late["expected"], late["repair"]) == ("Moves", "fail", "2026-12-22", None)
    assert h.publication_tab("moves", doc("2026-12-22"), later)["status"] == "ok"
    with pytest.raises(ValueError):
        h.publication_tab("moves", doc("2026-12-22", rows=0), later)


def test_a_period_stamped_by_its_first_day_is_not_called_overdue(monkeypatch):
    # 26 Dec 2026: November payrolls (stamped 1 November) and Q3 GDP (stamped 1 July) were listed as overdue.
    monkeypatch.setattr(h, "release_lags", lambda: {("US", "jobs"): 4.0, ("US", "gdp"): 30.0, ("US", "end"): 4.0})
    monkeypatch.setattr(h, "market_tab", lambda *a: dict(stale_unexplained=[]))
    block = sorted(h.CORE_BLOCKS)[0]
    row = lambda i, f, d: dict(c="US", i=i, f=f, d=d, st="ok", b=block)
    rows = [row("jobs", "monthly", "2026-11-01"), row("gdp", "quarterly", "2026-07-01")]

    def late(now, extra=()):
        now = datetime.fromisoformat(now)
        doc = dict(rows=rows + list(extra), fetch_utc=now.isoformat())
        return [x.split()[0] for x in h.countries_tab(doc, {}, now, now.date())["overdue"]]

    assert late("2026-12-26T02:00:00+00:00", [row("end", "monthly", "2026-10-31")]) == ["US/end"]
    assert late("2027-01-25T02:00:00+00:00") == ["US/jobs"]
    assert late("2027-02-20T02:00:00+00:00") == ["US/jobs", "US/gdp"]


def test_money_due_is_rerun_after_two_missed_editions():
    now = datetime(2026, 12, 28, 2, 30, tzinfo=UTC)
    doc = dict(built_at="2026-12-27T23:05:00Z", rows=[{}], sources=dict(tw=dict(state="ok"), jp=dict(state="carried")))
    tab = h.flowcal_tab(doc, now)
    assert (tab["status"], tab["repair"], tab["stale"]) == ("warn", None, ["jp carried"])
    tab = h.flowcal_tab(doc, now + timedelta(hours=11))
    assert (tab["status"], tab["repair"]) == ("fail", "flowcal.yml")
    with pytest.raises(ValueError):
        h.flowcal_tab(doc, now - timedelta(hours=4))
    with pytest.raises(ValueError):
        h.flowcal_tab({**doc, "rows": []}, now)


def test_bis_quarterly_credit_is_not_called_overdue_before_its_publisher_is_late():
    lags = h.release_lags()
    assert lags[("China", "private_credit_gdp")] == 165
    assert lags[("Germany", "house_prices_quarterly")] == 100
    assert ("Germany", "rail_freight") not in lags   # no checked lag: the 75-day default stays
