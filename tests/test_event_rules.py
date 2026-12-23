"""Generated histories only. No network."""
import datetime as dt
import json

import numpy as np
import pandas as pd
import pytest

from analogs import event_rules as er
from scripts.bundle import bundle


def series(values, start="2000-01-03"):
    return pd.Series(np.asarray(values, float), index=pd.bdate_range(start, periods=len(values)))


def test_cases_need_a_quiet_gap_and_outcomes_count_forward():
    flag = pd.Series(False, index=range(300))
    flag[[10, 12, 74, 138, 250]] = True
    assert er.first_cases(flag) == [10, 138, 250]  # 74 is 62 sessions after 12
    x = np.array([100., 110, 99])
    assert er.outcome(x, 0, 2) == 99 / 100 - 1
    assert er.outcome(x, 1, 2) is None


def test_setups_never_use_later_closes():
    rng = np.random.default_rng(4)
    s = series(100 * np.exp(np.cumsum(rng.normal(0, .02, 1500))))
    full, cut = er.setups(s), er.setups(s.iloc[:1200])
    for name in full:
        a, b = full[name].iloc[:1200], cut[name]
        # The unfinished last month is the one permitted difference.
        keep = a.index < a.index[-1].to_period("M").to_timestamp()
        assert (a[keep] == b[keep]).all(), name


def test_half_recovery_waits_for_the_fall_and_uses_the_running_low():
    v = [100.] * 260 + [89, 80, 85, 89.9, 90, 95]
    f = er.setups(series(v))["Fell 10% from the high, then won back half"]
    assert np.flatnonzero(f).tolist() == [264]


def test_fed_direction_keeps_the_last_move_and_lags_a_day():
    days = pd.date_range("2020-01-01", periods=400)
    dff = pd.Series(np.r_[np.full(100, 1.), np.full(150, 1.25), np.full(150, 1.)], index=days)
    d = er.fed_direction(dff, days)
    assert np.isnan(d.iloc[90]) and d.iloc[102] != 1 and d.iloc[103] == 1
    assert d.iloc[240] == 1 and d.iloc[399] == -1


def test_live_case_is_not_scored(monkeypatch):
    v = np.r_[np.full(600, 100.), 106, np.full(400, 106.), 113]
    dff = pd.Series(1., index=pd.date_range("1999-01-01", "2010-01-01"))
    row = next(r for r in er.study("SPX", series(v), dff) if r["setup"].startswith("Up 5%"))
    assert row["live"] and len(row["cases"]) == 1 and row["all"]["12m"]["n"] == 1
    out = er.text([row], {"built_sgt": "Tue 22 Dec 2026 06:10", "failed": ["HSI (X)"], "asof": {"SPX": "2026-12-21"},
                         "next_due": {"SPX": "2026-12-22T21:30Z"}})
    assert "[anecdote]" in out and "HSI (X)" in out and "no finished case" in out


def test_unfinished_bar_is_dropped(monkeypatch):
    stamps = [int(pd.Timestamp(d, tz="America/New_York").timestamp()) for d in ("2026-12-18 09:30", "2026-12-21 09:30")]
    doc = {"chart": {"result": [{"timestamp": stamps, "indicators": {"quote": [{"close": [1., 2.]}]}}]}}
    monkeypatch.setattr(er, "fetch", lambda *a, **k: json.dumps(doc).encode())
    at = lambda h: dt.datetime(2026, 12, 21, h, tzinfo=dt.timezone.utc)
    assert len(er.closes("^GSPC", "16:30", "America/New_York", at(20))) == 1
    assert len(er.closes("^GSPC", "16:30", "America/New_York", at(22))) == 2


def blank_day(monkeypatch, previous, quote_at="2026-12-23 16:00", blank=("2026-12-22",)):
    """A daily file with blank closes, plus the quote and 5-minute bars that should fill them."""
    ny = lambda d: int(pd.Timestamp(d, tz="America/New_York").timestamp())
    daily = {"2026-12-18": 98., "2026-12-21": 100., "2026-12-22": 97., "2026-12-23": 99.}
    result = lambda bars, meta: json.dumps({"chart": {"result": [{
        "meta": meta, "timestamp": [ny(d) for d in bars],
        "indicators": {"quote": [{"close": list(bars.values())}]}}]}}).encode()
    meta = {"regularMarketTime": ny(quote_at), "regularMarketPrice": 99., "previousClose": previous}

    def fetch(url, **k):
        if "interval=5m" in url:
            return result({f"{d} 15:55": v * 1.0005 for d, v in daily.items()}, meta)
        return result({f"{d} 09:30": None if d in blank else v for d, v in daily.items()}, meta)
    monkeypatch.setattr(er, "fetch", fetch)
    now = dt.datetime(2026, 12, 23, 22, 10, tzinfo=dt.timezone.utc)
    return er.closes("^SOX", "16:30", "America/New_York", now, "XNYS")


def test_blank_sessions_are_filled_from_the_quote(monkeypatch):
    assert blank_day(monkeypatch, 97.).tolist() == [98, 100, 97, 99]
    assert blank_day(monkeypatch, 97., blank=("2026-12-22", "2026-12-23")).tolist() == [98, 100, 97, 99]


@pytest.mark.parametrize("kw", [
    {"previous": 100.},                                                 # repeats the close before the blank
    {"previous": 95.},                                                  # far from that day's own prices
    {"previous": None},
    {"previous": 97., "blank": ("2026-12-21",)},                        # older than the quote's previous close
    {"previous": 97., "blank": ("2026-12-23",), "quote_at": "2026-12-23 14:00"},  # the feed stopped before the close
])
def test_unconfirmed_blank_withholds_the_market(monkeypatch, kw):
    with pytest.raises(ValueError, match="no confirmed close"):
        blank_day(monkeypatch, **kw)


def test_bundle_section_withholds_old_text(monkeypatch):
    monkeypatch.setattr(bundle, "get_text", lambda *a, **k: (
        "X — built Tue 22 Dec 2026 06:10 SGT, body\n\nSPX · Up · last 2026-12-21 · closes to 2026-12-21 · next close due "
        "2026-12-22T21:30Z\n  All cases: seen\n"))
    monkeypatch.setattr(bundle, "get", lambda *a, **k: {"summary": {
        "as_of": "2026-12-21", "n": 4, "sessions": 28, "through": "2027-01-29", "median": 1.5, "low": -2.0, "note": "N.",
        "cases": [{"label": "Flat or higher", "n": 4, "final": 1.5}]}})
    now = dt.datetime(2026, 12, 22, 6, 46)
    out = "\n".join(bundle.event_analogs(now.date(), now))
    assert "body" in out and "All cases: seen" in out and "WITHHELD" not in out and "4 past dates" in out
    # The next morning's build failed: the file is 24.6 hours old but Tuesday's close is due.
    next_day = "\n".join(bundle.event_analogs((now + dt.timedelta(days=1)).date(), now + dt.timedelta(days=1)))
    assert "WITHHELD" in next_day and "SPX · Up" in next_day and "All cases" not in next_day
    late = now + dt.timedelta(days=2)
    assert "OLDER THAN 30 H" in "\n".join(bundle.event_analogs(late.date(), late))
    def down(*a, **k):
        raise OSError
    monkeypatch.setattr(bundle, "get_text", down)
    monkeypatch.setattr(bundle, "get", down)
    assert "not available" in "\n".join(bundle.event_analogs(now.date(), now))


def test_stale_history_is_withheld(monkeypatch):
    at = lambda d, h: dt.datetime(2026, 12, d, h, tzinfo=dt.timezone.utc)
    nyse = ("XNYS", "16:30", "America/New_York")
    assert str(er.expected_session(*nyse, at(21, 20)).date()) == "2026-12-18"
    assert str(er.expected_session(*nyse, at(21, 22)).date()) == "2026-12-21"
    assert str(er.expected_session(*nyse, at(26, 12)).date()) == "2026-12-24"
    fresh = series(np.full(1200, 100.), "2022-01-03")
    monkeypatch.setattr(er, "closes", lambda *a, **k: fresh)
    monkeypatch.setattr(er, "fetch", lambda *a, **k: b"DATE,DFF\n2020-01-01,1.5\n2020-01-02,1.5")
    monkeypatch.setattr(er, "expected_session", lambda code, *a: fresh.index[-1] + pd.Timedelta(days=int(code == "XTKS")))
    out = er.build()
    assert "NIKKEI" not in out["meta"]["asof"] and "SPX" in out["meta"]["asof"]
    assert any(f.startswith("NIKKEI (stale") for f in out["meta"]["failed"])


def test_next_due_skips_the_holiday():
    assert er.next_due("XNYS", "16:30", "America/New_York", pd.Timestamp("2026-12-24")) == "2026-12-28T21:30Z"


def test_unpublished_holidays_fall_back_to_weekdays():
    mumbai = ("XBOM", "16:15", "Asia/Kolkata")
    assert er.next_due(*mumbai, pd.Timestamp("2026-12-22")) == "2026-12-23T10:45Z"
    assert er.next_due("XBOM", "16:15", "Asia/Kolkata", pd.Timestamp("2049-12-31")) == "2050-01-03T10:45Z"
    late = dt.datetime(2050, 1, 3, 12, tzinfo=dt.timezone.utc)
    assert str(er.expected_session(*mumbai, late).date()) == "2050-01-03"
