"""Offline checks for the 4H + Trend statistics digest (no network)."""
from technicals import h4_digest as d


def test_render_price_free_sorted_and_bounded():
    h4 = {"generated_utc": "2026-12-15T07:52:13+00:00", "assets": {
        "EURUSD": {"current": True, "confluence": {"strength": -50, "bull_raw": 2, "bear_raw": 6, "fresh_s1": 1,
                                                   "fresh_s5": 3}, "trend": {"p": -1, "s": -1, "s_bars": 4, "flipped": True}},
        "SPX": {"current": True, "confluence": {"strength": 100, "bull_raw": 9, "bear_raw": 0, "fresh_s1": 0,
                                                "fresh_s5": 1}, "trend": {"p": 1, "s": 1, "s_bars": 30}},
        "NKY": {"current": False, "confluence": {"strength": 10}}}}
    labels = {"run_date": "2026-12-15", "rows": [
        {"asset": "UST5Y", "last_date": "2026-12-14", "stats": {
            "unit": "bp", "kind": "counter", "close_vs_ma20": -10.6, "pct": 22, "p95": 28.05, "episodes": 14,
            "realigned": 6, "flipped": 8, "held": 0, "held_n": 6, "attention": 6.5}},
        {"asset": "USDJPY", "last_date": "2026-12-11", "stale": True, "sessions_behind": 1, "expected": "2026-12-14",
         "stats": {
            "unit": "%", "kind": "aligned", "direction": "up", "gap": 1.17, "pct": 56, "p90": 2.16, "max": None,
            "n": 255, "attention": 2.3}}]}
    t = d.render(h4, labels)
    lines = t.splitlines()
    assert lines[0].startswith("4H + TREND STATS built 2026-12-15 07:52 UTC")
    assert lines[2].startswith("SPX +100") and lines[3] == "EURUSD -50 2/6 1/3 -/-4!"
    assert "4H not current: NKY" in t
    assert "UST5Y 2026-12-14 att 6.5 COUNTER close vs MA20 -10.60bp p22" in t and "6/14 realigned, 8 flipped first" in t
    assert "1 of 2 rows STALE" in t
    assert "USDJPY 2026-12-11 STALE 1 session behind (expected 2026-12-14) att 2.3 ALIGNED up MA5-MA35 gap 1.17% p56 (P90 2.16%, n 255)" in t
    assert t.index("UST5Y") < t.index("USDJPY") and len(t.encode()) < d.LIMIT


def test_oversized_statistics_never_raise():
    h4 = {"generated_utc": "2026-12-15T07:52:13+00:00", "assets": {
        f"A{i}": {"current": True, "confluence": {"strength": i}, "trend": {"p": 1, "s": 1, "s_bars": 3}} for i in range(5)}}
    row = {"stale": True, "sessions_behind": 1, "expected": "2026-12-14", "last_date": "2026-12-11", "stats": {
        "unit": "bp", "kind": "counter", "close_vs_ma20": -10.6, "pct": 22, "p95": 28.05, "episodes": 14,
        "realigned": 6, "flipped": 8, "held": 0, "held_n": 6, "attention": 6.5}}
    labels = {"rows": [dict(row, asset=f"LONGASSETNAME{i:03d}") for i in range(200)]}
    t = d.render(h4, labels)
    assert len(t.encode()) < d.LIMIT and "4H + TREND STATS" in t
    assert "5 quieter 4H rows omitted" in t and "lowest-attention statistics rows omitted" in t
