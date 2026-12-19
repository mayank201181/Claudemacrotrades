"""Public weekly context passes unchanged through the five readers."""
import datetime as dt
import types

from scripts.bundle import bundle
from scripts.deskpack import deskpack


def _edition():
    now = dt.datetime(2026, 12, 17, 0, tzinfo=dt.timezone.utc)
    day = (now.date()-dt.timedelta(days=1)).isoformat()
    data = {
        "cutoff": now.isoformat(), "as_of": now.date().isoformat(),
        "universe": [dict(symbol=k, clock="US", last=day) for k in ("BASKET", "VIX", "US10Y")],
        "clocks": {"US": [[now.timestamp(), day], [now.timestamp()+1, now.date().isoformat()]]},
        "regimes": {"through": now.date().isoformat(), "observed": {"VIX": day, "US10Y": day}},
        "analog_context": dict(appearances=40, distinct=20, adjacent=6, regimes=dict(
            day=day, n=5, median=0., split=[2, -.1, 1, .2, 2, 0., 1, .1, 0, None, 2, .3]))
    }
    return now, data


def test_compact_source_checked_regime_output_once_in_bundle(monkeypatch):
    now, idx = _edition()
    monkeypatch.setattr(deskpack, "get", lambda path, timeout: idx)
    text = deskpack.analog_line(now)
    line = text.splitlines()[1]
    assert len(line) <= 240 and "P2 ANALOGS" in line and "2026-12-16" in line
    assert "SPX +60 sessions" in line and "VIX -0.10/2 +0.20/1 +0.00/2" in line
    assert "UST10y RV21 +0.10/1 —/0 +0.30/2" in line
    fake = types.SimpleNamespace(main=lambda: print("T TA SUMMARY\nomit\nR DESK REFERENCE\n"+text))
    monkeypatch.setattr(bundle, "_deskpack_module", lambda: fake)
    assert bundle.deskpack().count(line) == 1
    assert "max stale by 1d" in deskpack.analog_line(now + dt.timedelta(seconds=2))
    assert "P2" not in deskpack.analog_line(now - dt.timedelta(seconds=1))
    idx["regimes"]["observed"]["US10Y"] = now.date().isoformat()
    assert "P2" not in deskpack.analog_line(now)


def test_malformed_split_preserves_prior_text(monkeypatch):
    now, idx = _edition()
    monkeypatch.setattr(deskpack, "get", lambda path, timeout: idx)
    prior = deskpack.analog_line(now).splitlines()[0]
    for bad in (True, 6, -1, .5, "1"):
        idx["analog_context"]["regimes"]["split"][0] = bad
        assert deskpack.analog_line(now) == prior
    del idx["regimes"]
    assert deskpack.analog_line(now) == prior
