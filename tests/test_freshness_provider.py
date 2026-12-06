"""A dashboard source label refers to the exact dated point used by the statistic."""

from datetime import date

import pytest

from scripts import freshness as f


@pytest.mark.parametrize("branch", ["vol", "hybrid"])
def test_noon_source_follows_exact_date_and_survives_a_quote_gap(branch):
    base = {
        "symbol": "AUDCHF", "fixing": "12:00 America/New_York",
        "bridge_sources": {"bridge-yahoo": ["2026-12-01"], "bridge-dukascopy": ["2026-12-02"]},
    }
    def check(day, **extra):
        result = f.spot_row(day, {**base, **extra}, branch)
        f.validate_report(dict(schema=1, branch=branch, as_of=day.isoformat(), series=[result]))
        return result
    tues = check(date(2026, 12, 2), last_date="2026-12-01")
    assert tues["source"] == tues["reason"] == "bridge-yahoo"
    wed = check(date(2026, 12, 3), last_date="2026-12-02")
    assert wed["source"] == wed["reason"] == "bridge-dukascopy"
    missing = check(date(2026, 12, 4), last_date="2026-12-02", bridge_status="no_quote")
    assert missing["source"] == "bridge-dukascopy"
    assert (missing["reason"], missing["lag_sessions"]) == ("missing_noon_observation", 1)
    official = check(date(2026, 12, 5), last_date="2026-12-04")
    assert official["reason"] == "previous_close" and "source" not in official


@pytest.mark.parametrize('branch', ['hybrid', 'vol'])
def test_ny_cut_preserves_exact_fallback_label_and_fx_calendar(branch):
    base = dict(symbol='EURUSD', last_date='2026-11-25', fx_history='ny17-v1',
                fixing='17:00 America/New_York plus occasional H.10 noon fallback')
    for source in ('ny17-dukascopy', 'ny17-yahoo', 'ny17-cross', 'ny17-technicals', 'h10-noon'):
        row = f.spot_row(date(2026, 11, 27), {**base, 'fx_coverage': {'latest_source': source}}, branch)
        assert (row['calendar'], row['expected']) == ('FX', '2026-11-26')
        assert (row['source'], row['reason'], row['lag_sessions']) == (source, 'no_new_fx_observation', 1)
        f.validate_report(dict(schema=1, branch=branch, as_of='2026-11-27', series=[row]))
