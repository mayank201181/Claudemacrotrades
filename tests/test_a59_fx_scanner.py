"""Scanner identity, history and offline regression checks."""
import datetime as dt
import runpy
import sys
from unittest.mock import patch

import pytest

from scripts.scanner import scanner as sc


def test_never_join_or_reopen_a_mixed_cnh_cache(tmp_path):
    asof = dt.datetime.now(dt.timezone.utc)
    data = [((asof.date() - dt.timedelta(days=i)).isoformat(), *([i] * 3))
            for i in range(600, 0, -1)]
    legacy = sc.cache_path(tmp_path, "USDCNH.ny17")
    sc.write_cache(legacy, data)
    symbol = next(symbol for label, symbol, *_ in sc.ASSETS if label == "USDCNH")
    calls = []

    def fetch(sym, full, now, **options):
        calls.append((sym, full))
        return (data[-30:] if sym == "CNY=X" else []), "fx60"

    def load(spec=symbol, enabled=True):
        return sc.load_fx(tmp_path, "USDCNH", spec, enabled, asof.timestamp())

    with patch.object(sc.time, "sleep"), patch.object(sc, "note") as note:
        with patch.object(sc, "fx_bars", fetch):
            assert not load()
            assert not load(enabled=False)
            assert calls == [("CNH=X", True)]
            assert note.called
        with patch.object(sc, "fx_bars", return_value=(data, "fx60")):
            assert load() == data
        calls.clear()
        with patch.object(sc, "fx_bars", fetch):
            assert load("CNH=X|CNY=X") == data
            assert calls == [("CNH=X", False)]
    assert sc.read_cache(legacy) == data


def test_offshore_build_can_use_its_own_complete_hourly_sessions():
    sessions = [((dt.date.today() - dt.timedelta(days=i)).isoformat(), *([i] * 3))
                for i in range(400, 0, -1)]
    with patch.object(sc, "yahoo_raw", return_value=[]), patch.object(sc.time, "sleep"), \
            patch.object(sc, "fx_ny_sessions", return_value=sessions), patch.object(sc, "note"):
        assert sc.fx_bars("CNH=X", True, 0) == (sessions[1:], "fx60")


def test_a16_rebuild_uses_both_routes_without_network():
    path = "scripts/tests_a16/test_feeders_a16.py"
    with patch.object(sys, "argv", [path]), patch("time.sleep"), \
            patch("urllib.request.urlopen", side_effect=OSError) as network, pytest.raises(SystemExit) as exc:
        runpy.run_path(path, run_name="__main__")
    assert exc.value.code == 0
    assert network.call_count == 0
