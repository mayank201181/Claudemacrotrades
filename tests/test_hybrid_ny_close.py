"""Clock migration must replace old observations and every dependent snapshot."""
from datetime import date
import json

import pytest

from hybrid import cache, collect, daily, fx_sources, ny_fx
from vol import sources as vol_sources


def test_ny_migration_replaces_legacy_cache_and_records_real_cut(tmp_path, monkeypatch):
    pair, missing = "EURUSD", "USDMYR"
    legacy_day, noon, close = "2025-03-03", "2025-03-04", "2025-03-05"
    symbols = {pair, missing}
    for sym in symbols:
        cache.store_series(tmp_path, sym, {legacy_day: 99., close: 88.})
        cache.save_meta(tmp_path, sym, {"bridge_dates": [close], "rows": 2})
    official = {pair: {noon: 1.13}}
    monkeypatch.setattr(fx_sources, "official_history", lambda *_: official)
    monkeypatch.setattr(vol_sources, "fx_universe", lambda: symbols)

    def build(cache_root, tech_root, requested, as_of, observed):
        assert sorted(symbols) == requested and official is observed
        return {pair: {noon: ny_fx.Bar(None, None, None, 1.13, ny_fx.H10),
                       close: ny_fx.Bar(1.1, 1.2, 1.05, 1.15, ny_fx.YAHOO)}, missing: {}}

    monkeypatch.setattr(ny_fx, "build", build)
    rows = {row["symbol"]: row for row in fx_sources.fetch_fx(tmp_path, date.fromisoformat(close))}
    assert cache.read_prices(tmp_path, pair) == {noon: 1.13, close: 1.15}
    assert cache.read_prices(tmp_path, missing) == {}
    assert "bridge_dates" not in cache.read_meta(tmp_path, pair)
    assert rows[pair]["source"] == ny_fx.YAHOO
    assert rows[pair]["fx_coverage"]["h10_ranges"] == [[noon, noon]]
    assert rows[pair]["fx_coverage"]["ny17_pct"] == 50
    assert rows[missing]["fx_coverage"] == ny_fx.coverage({})
    receipt = json.loads((tmp_path / "ny17/manifest.json").read_text())
    assert receipt == dict(as_of=close, fx_history=fx_sources.FX_HISTORY, symbols=sorted(symbols))


@pytest.mark.parametrize("as_of,last,stale", [
    ("2026-12-25", "2026-12-24", False),  # spot FX has no session on 25 December or 1 January
    ("2027-01-01", "2026-12-31", False),
    ("2026-12-25", "2026-12-23", True),
    ("2026-12-28", "2026-12-24", True),
])
def test_closed_fx_day_leaves_the_close_before_it_current(tmp_path, monkeypatch, as_of, last, stale):
    panel = {last: ny_fx.Bar(1.1, 1.2, 1.05, 1.15, ny_fx.DUKA)}
    monkeypatch.setattr(fx_sources, "official_history", lambda *_: {})
    monkeypatch.setattr(vol_sources, "fx_universe", lambda: {"EURUSD"})
    monkeypatch.setattr(ny_fx, "build", lambda *_: {"EURUSD": panel})
    [row] = fx_sources.fetch_fx(tmp_path, date.fromisoformat(as_of))
    assert (row["stale"], row["status"], row["as_of"]) == (stale, "stale" if stale else "ok", as_of)
    ny_fx._write_panel(tmp_path, "EURUSD", panel)
    monkeypatch.setattr(vol_sources.b, "ny_label", lambda now: None)
    vol_sources.refresh_ny_fx(tmp_path / "vol", tmp_path, "EURUSD", date.fromisoformat(as_of), None)
    meta = json.loads((tmp_path / "vol/metadata/EURUSD.json").read_text())
    assert (meta["stale"], meta["status"]) == (stale, "stale" if stale else "ok")


def test_incomplete_ny_migration_cannot_fall_back_to_legacy_inputs(tmp_path, monkeypatch):
    cache.store_series(tmp_path, "EURUSD", {"2025-03-04": 1.13})
    monkeypatch.setattr(fx_sources, "official_history", lambda *_: {})
    monkeypatch.setattr(vol_sources, "fx_universe", lambda: {"EURUSD", "USDJPY"})
    monkeypatch.setattr(ny_fx, "build", lambda *_: {"EURUSD": {}})
    monkeypatch.setattr(collect.market_sources, "fetch_markets", lambda *_: [])
    with pytest.raises(fx_sources.FXHistoryError) as error:
        collect.collect(tmp_path, "2025-03-05")
    assert "inventory" in str(error.value.__cause__)
    assert not (tmp_path / "ny17/manifest.json").exists()


@pytest.mark.parametrize("version", [None, "ny17-v1"])
def test_prior_publication_can_be_reused_only_on_the_same_clock(tmp_path, monkeypatch, version):
    prior = {"as_of": "2025-03-05", "settings": {}}
    if version:
        prior["settings"]["fx_history"] = version
    previous = tmp_path / "previous"
    previous.mkdir()
    (previous / "hybrid.json").write_text(json.dumps(prior))

    class Collected(Exception):
        pass

    def check(cache_path, as_of, previous_index, deadline):
        assert previous_index == (prior if version else {})
        raise Collected

    monkeypatch.setattr(collect, "collect", check)
    with pytest.raises(Collected):
        daily.run(tmp_path / "cache", previous, tmp_path / "out", "2025-03-05", 1, 10)


def test_official_cache_excludes_bridge_and_withdrawn_weekly_date(tmp_path, monkeypatch):
    pair = "EURUSD"
    old, withdrawn, current = "2025-02-28", "2025-03-04", "2025-03-07"
    cache.store_series(tmp_path, pair, {"2025-02-27": 25.})
    cache.store_series(tmp_path / "h10_official", pair, {old: 1.15, withdrawn: 1.16})
    monkeypatch.setattr(fx_sources, "H10", {pair: "DEXUSEU"})
    monkeypatch.setattr(fx_sources, "H10_EXTRA", {})
    monkeypatch.setattr(fx_sources, "board_release", lambda: ({"EMU MEMBERS": {current: 1.17}}, current))
    monkeypatch.setattr(fx_sources, "fred_one", lambda *_: {withdrawn: 1.16, current: 1.175})
    result = fx_sources.official_history(tmp_path, date.fromisoformat(current))
    assert result[pair] == {old: 1.15, current: 1.17}
    assert cache.read_prices(tmp_path / "h10_official", pair) == result[pair]
