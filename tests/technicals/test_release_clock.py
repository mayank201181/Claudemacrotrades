"""The public clock follows the card, even if a failed native input was retained."""
import json
from pathlib import Path

import pandas as pd
import pytest

from technicals import audit, data, publish
from technicals.release_clock import CLOCK_KEYS, completed_week, due, row_clock


def test_clocks_and_short_exchange_week(tmp_path):
    now = pd.Timestamp("2026-12-24T23:00Z")
    daily, week = data.clock("SPX", now)
    day, friday = str(daily.date()), str(week.date())
    assert week > daily and completed_week("SPX", friday, day, day)
    prior = str((daily - pd.Timedelta(days=1)).date())
    assert not completed_week("SPX", friday, prior, prior)
    assert not completed_week("EURUSD", friday, day, day)
    assert due("SPX", friday, day) == day
    assert row_clock(friday, "SPX", prior, friday)["sessions_behind"] == 1
    with pytest.raises(ValueError, match="cutoff"):
        due("SPX", day, friday)

    sessions = data.exchange_calendar("XNYS", daily.year).sessions
    dates = sessions[sessions <= daily][-40:]
    sources, out = tmp_path / "private", tmp_path / "derived"
    bars = pd.DataFrame({"open": 2., "high": 4., "low": 1., "close": 3.}, index=dates)
    data.atomic_csv(bars.rename_axis("date"), sources / "bars/SPX.csv", index=True)
    row = dict(asset="SPX", asset_class="Indices", last=day, expected=day, last_week=friday,
               status="fresh", reason="")
    data.atomic_csv(pd.DataFrame([row]), sources / "coverage.csv")
    publish.publish(sources, out, Path("technicals/base_rates.csv"), day, now.isoformat())
    expected = dict(as_of=day, last_bar_date=day, sessions_behind=0)
    for path, get in [
        ("index.json", lambda doc: doc["assets"][0]),
        ("indicators.json", lambda doc: doc["assets"][0]),
        ("assets/SPX.json", lambda doc: doc),
        ("indicator-assets/SPX.json", lambda doc: doc),
        ("indicator-studies/rsi.json", lambda doc: doc["clocks"]["SPX"]),
    ]:
        file = out / path
        original = file.read_bytes()
        doc = json.loads(original)
        clock = get(doc)
        assert {k: clock[k] for k in CLOCK_KEYS} == expected
        clock["sessions_behind"] = False
        file.write_bytes(publish.encoded(doc))
        with pytest.raises(ValueError, match="clock"):
            audit.audit_output(out)
        file.write_bytes(original)
    audit.audit_output(out)


def test_comparison_sidecar_matches_the_generation(tmp_path):
    from technicals import comparisons

    now = pd.Timestamp(str(20261215), tz="UTC") - pd.Timedelta(hours=1)
    day, week = data.clock("EURUSD", now)
    dates = pd.bdate_range(end=day, periods=400)
    panel = pd.DataFrame({"open": 2., "high": 4., "low": 1., "close": 3.}, index=dates)
    private, out = tmp_path / "native", tmp_path / "release"
    data.atomic_csv(panel.rename_axis("date"), private / "bars/EURUSD.csv", index=True)
    row = dict(asset="EURUSD", asset_class="FX G10", last=str(day.date()), expected=str(day.date()),
               last_week=str(week.date()), status="fresh", reason="")
    data.atomic_csv(pd.DataFrame([row]), private / "coverage.csv")
    args = private, out, Path("technicals/base_rates.csv"), str(day.date()), now.isoformat()
    publish.publish(*args)
    path = out / "ta_comparisons.json"
    doc = comparisons.build(private, out)
    encoded = publish.encoded(doc)
    path.write_bytes(encoded)
    audit.audit_output(out)
    for bad in [dict(net=10), dict(prior_date=str(day.date())), dict(extension20=[110, 300]),
                dict(unknown=1), dict(new=["bogus"]), dict(close=[1, 2])]:
        changed = json.loads(encoded)
        changed["rows"]["EURUSD"]["D"].update(bad)
        path.write_bytes(publish.encoded(changed))
        with pytest.raises(ValueError):
            audit.audit_output(out)
    path.write_bytes(encoded)
    publish.publish(*args)  # validate and replace a completed release
