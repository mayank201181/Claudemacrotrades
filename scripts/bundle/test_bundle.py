"""Offline test of bundle.py: stubbed data branches and a temp project-files root (no network)."""
import datetime as dt
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bundle  # noqa: E402

DESKPACK = bundle.deskpack  # the real function, before tests stub it

DATA = {
    "trend-data/labels.json": {"run_date": "2026-12-15", "n_stale": 1, "rows": [
        {"asset": "USDJPY", "primary": "Up", "short": "Trend up", "short_days": 49, "momentum": "Momentum up",
         "read": "Trend intact", "last_date": "2026-12-14", "stale": False, "changes": []},
        {"asset": "AS51", "primary": "Down", "short": "Trend up", "short_days": 8, "momentum": "Momentum turned",
         "read": "fading", "last_date": "2026-12-11", "stale": True, "sessions_behind": 1, "changes": ["flipped down"]}],
        "reversals": [{"line": "AS51: momentum turned down"}]},
    "technicals-data/index.json": {"as_of": "2026-12-14", "columns": ["asset", "id", "bars", "n", "hit", "mean", "label",
                                                                      "stop", "target", "marker"],
                                   "catalog": [{"id": 1, "name": "MACD signal cross", "timeframe": "D", "direction": "short"},
                                               {"id": 2, "name": "MACD signal cross, against SMA 200", "timeframe": "D",
                                                "direction": "short"}],
                                   "live": [["DAX", 1, 0, 10, 0.5, 1, "NO EDGE", 1, 2, "new"],
                                            ["DAX", 2, 0, 10, 0.5, 1, "NO EDGE", 1, 2, "new"],
                                            ["SPX", 1, 3, 10, 0.5, 1, "NO EDGE", 1, 2, None]]},
    "vol-data/brief.json": {"as_of": "2026-12-10", "iv_high": [
        {"symbol": "USDJPY", "tenor": 21, "reading": "USDJPY 1M 12.00% IV ranks at the 95.0 percentile.", "date": "2026-12-09"}],
        "travelling_more": [
        {"symbol": "KOSPI", "tenor": 21, "recent": 24.8, "full": 7.0, "change_pct": 254, "end": "2026-12-10"}]},
    "hybrid-data/brief.json": {"as_of": "2026-12-14", "unusual_now": [{"reading": "Over 3M, STI fell 16%.", "end": "2026-12-11"}]},
    "hybrid-data/evolving/corr_shift.json": {"as_of": "2026-12-14", "pairs": 10, "significant": 1,
                                             "email": [{"title": "1. Daily correlation", "lines": ["MOVE / US5Y: rho flipped"]}]},
    "drivers-data/laggards.json": {"built_at": "2026-12-14T22:11:13+00:00", "expected_session": "2026-12-11", "fx": [
        {"label": "USDSGD", "flag": "laggard", "horizon": "3m", "direction": "USD up",
         "h": {"1w": {"z": -0.7}, "1m": {"z": -1.5}, "3m": {"z": -3.4}}, "trigger": {"status": "TRIGGERED", "date": "2026-12-14"}, "obs_date": "2026-12-14"},
        {"label": "USDJPY", "flag": "", "h": {}}], "rates": {"1Y": []}},
}


TA = ("TA 2026-12-15T03:07:57+00:00 | legend\nChanges 1/1 as of 2026-12-15T03:07:57+00:00 | YYMMDD bars\n"
      "261214 GBPUSD Short trend up to down\nAsset YYMMDD/lag primary/short/mom\nGBPUSD 261214/0 +/-/-1\n"
      "AU10Y 261209/3 -/-/-2\nWTI 261211/0* +/+/1\nKOSPI 261211/1~ +/+/1\nNZ10Y . unavailable\n")
bundle.get_text = lambda path, timeout=60: TA


def test_ta_summary_inlined():
    out = bundle.ta_summary(dt.date(2026, 12, 15))
    assert "2h TA SUMMARY" in out[0] and "newest bar 2026-12-14 (current)" in out[0]
    assert "4 assets stale at bundle time: AU10Y, WTI, KOSPI, NZ10Y" in out[0]
    assert "WTI 261211/0* +/+/1 | STALE by 1 weekday" in out[1]
    assert "GBPUSD 261214/0 +/-/-1\n" in out[1] + "\n" and "AU10Y 261209/3 -/-/-2 | STALE by 3 weekdays" in out[1]
    # the same file read the next morning: every row stale, whatever the build stamp says
    later = bundle.ta_summary(dt.date(2026, 12, 16))
    assert "newest bar 2026-12-14 (STALE by 1 weekday)" in later[0] and "GBPUSD 261214/0 +/-/-1 | STALE by 1 weekday" in later[1]


def test_christmas_and_new_year_are_no_sessions():
    for asof, today, want in (("2026-12-24", (2026, 12, 26), "current"), ("2026-12-24", (2026, 12, 28), "current"),
                              ("2026-12-24", (2026, 12, 29), "STALE by 1 weekday"), ("2026-12-23", (2026, 12, 28), "STALE by 1 weekday"),
                              ("2026-12-31", (2027, 1, 4), "current"), ("2026-12-30", (2027, 1, 5), "STALE by 2 weekdays")):
        assert bundle.fresh(asof, dt.date(*today)) == want, (asof, today)
    # Tokyo and Shanghai trade on Christmas Day: a row without that bar is late, and New York's is not (Codex, PR #875)
    row = DATA["trend-data/labels.json"]["rows"][0]
    data = {"trend-data/labels.json": dict(DATA["trend-data/labels.json"], run_date="2026-12-26", rows=[
        dict(row, asset=a, last_date=d) for a, d in (("NKY", "2026-12-24"), ("CSI300", "2026-12-25"), ("SPX", "2026-12-24"))])}
    bundle.get = lambda path, timeout=60: data[path]
    for day in (26, 27, 28):
        text = "\n".join(bundle.trend(dt.date(2026, 12, day)))
        assert "3 assets · 1 stale at bundle time" in text and "2026-12-24 STALE by 1 weekday" in text.split("NKY |")[1].split("\n")[0], day
    assert bundle.fresh("2026-12-24", dt.date(2026, 12, 29), "N225") == "STALE by 2 weekdays"


def test_build():
    bundle.get = lambda path, timeout=60: DATA[path]
    bundle.deskpack = lambda now: ["### 2g DESK PACK", "stub"]
    now = dt.datetime(2026, 12, 15, 6, 45, tzinfo=bundle.SGT)
    with tempfile.TemporaryDirectory() as root:
        os.makedirs(os.path.join(root, "study_leads/leads"))
        p = os.path.join(root, "study_leads/leads/study_leads_2026-12-15.txt")
        open(p, "w").write("LEAD L1 test")
        t = now.timestamp() - 600
        os.utime(p, (t, t))
        os.makedirs(os.path.join(root, "scanner"))
        old = os.path.join(root, "scanner/extremes_latest.md")
        open(old, "w").write("old scan")
        t = now.timestamp() - 3 * 86400
        os.utime(old, (t, t))
        text, failed = bundle.build(root, now)
    assert failed == [], failed
    assert "Section 2 status: all ok" in text
    assert "USDJPY | Up | Trend up (49)" in text and "2026-12-11 STALE by 1 weekday" in text
    assert "1 stale at bundle time" in text and "- AS51: momentum turned down" in text
    assert "DAX: MACD signal cross (D, short)" in text and "SPX:" not in text  # variants fold, only new signals
    assert "2c VOL (Vol tab) built as of 2026-12-10 (STALE by 2 weekdays)" in text
    assert "95.0 percentile. [observed 2026-12-09: STALE by 3 weekdays]" in text
    assert "USDSGD | LAGGARD | 3m | USD up | -0.7/-1.5/-3.4 | TRIGGERED (2026-12-14)" in text and "USDJPY | " not in text.split("2f LAGGARDS")[1].split("2g")[0]
    assert "(built today)" in text
    assert "(+254%) [through 2026-12-10: STALE by 2 weekdays]" in text
    assert "Over 3M, STI fell 16%. [through 2026-12-11: STALE by 1 weekday]" in text
    assert "LEAD L1 test" in text
    assert "3c EXTREMES SCANNER" in text and "OLDER THAN 30 H, not inlined" in text and "old scan" not in text
    assert "3j REACTION TABLE: HOW FAR MARKETS MOVE ON EACH RELEASE (C03): not found" in text
    assert text.rstrip().endswith("END INPUT BUNDLE 20261215")


def test_frozen_trend_job():
    """A Thursday trend file read on Tuesday: every row stale, no turn flags printed as current."""
    data = dict(DATA)
    data["trend-data/labels.json"] = dict(DATA["trend-data/labels.json"], run_date="2026-12-10", rows=[
        dict(DATA["trend-data/labels.json"]["rows"][0], last_date="2026-12-10", stale=False)])
    bundle.get = lambda path, timeout=60: data[path]
    bundle.deskpack = lambda now: ["stub"]
    now = dt.datetime(2026, 12, 15, 6, 45, tzinfo=bundle.SGT)
    with tempfile.TemporaryDirectory() as root:
        text, _ = bundle.build(root, now)
    assert "job STALE by 3 weekdays" in text and "1 stale at bundle time" in text
    assert "2026-12-10 STALE by 2 weekdays" in text
    assert "TURN FLAGS: not printed" in text and "- AS51: momentum turned down" not in text


def test_deskpack_vol_dropped():
    """The embedded desk pack keeps Countries and the reference index but not its own Vol section."""
    import types
    fake = types.SimpleNamespace(main=lambda: print("0 INDEX\n1 COUNTRIES\nc row\n\n2 VOL (Vol tab)\nIV HIGH: old\n\n3 HYBRID\nh row"))
    real = bundle.importlib.util.module_from_spec
    bundle.importlib.util.module_from_spec = lambda spec: fake
    orig_exec = bundle.importlib.util.spec_from_file_location
    bundle.importlib.util.spec_from_file_location = lambda *a: types.SimpleNamespace(loader=types.SimpleNamespace(exec_module=lambda m: None))
    try:
        out = "\n".join(DESKPACK())
    finally:
        bundle.importlib.util.module_from_spec = real
        bundle.importlib.util.spec_from_file_location = orig_exec
    assert "c row" in out and "h row" in out and "IV HIGH: old" not in out and "see section 2c" in out


def test_failure_isolated():
    def boom(path, timeout=60):
        raise OSError("down")
    bundle.get = boom
    bundle.deskpack = lambda now: ["stub"]
    now = dt.datetime(2026, 12, 15, 6, 45, tzinfo=bundle.SGT)
    with tempfile.TemporaryDirectory() as root:
        text, failed = bundle.build(root, now)
    assert set(failed) == {"trend", "technicals", "vol", "hybrid", "laggards"}
    assert "Section 2 status: FAILED" in text and "END INPUT BUNDLE" in text


if __name__ == "__main__":
    test_build()
    test_deskpack_vol_dropped()
    test_frozen_trend_job()
    test_failure_isolated()
    print("ok")


def test_h4_digest_age_at_bundle_time():
    txt = ("4H + TREND STATS built 2026-12-15 22:12 UTC | x\nA 4-HOUR FRAME\nEURUSD -100 0/15 2/7 -/-66\n"
           "B TREND STATISTICS (daily TL1 rows; labels built 2026-12-14 03:10 UTC, run 2026-12-14; 0 of 1 rows STALE)\n")
    old = bundle.get_text
    bundle.get_text = lambda path, timeout=60: txt
    try:
        now = dt.datetime(2026, 12, 15, 22, 46, tzinfo=dt.timezone.utc)
        out = bundle.h4_digest(None, now)
        assert out[0].startswith("### 2i 4-HOUR") and "4H built 0.6 h ago (CURRENT)" in out[0] and "EURUSD -100" in out[1]
        assert "STALE: labels snapshot is old" in out[0]
        early = bundle.h4_digest(None, now - dt.timedelta(minutes=35))
        assert "STALE: build after cutoff" in early[0] and "EURUSD" not in early[1]
        out = bundle.h4_digest(None, now + dt.timedelta(hours=10))
        assert "STALE: 4H rows are old" in out[0]
    finally:
        bundle.get_text = old


def test_c09_odds_data_branch_then_fallback():
    md = "C09 ODDS NOW (Codex C09, snapshot as of 2026-12-17 close; grades A-D, no A exists)\nQ10 continuing\n"
    old = bundle.get_text
    now = dt.datetime(2026, 12, 18, 6, 46, tzinfo=bundle.SGT)
    try:
        bundle.get_text = lambda path, timeout=60: md
        out = bundle.c09_odds("/nonexistent", now)
        assert out[0].startswith("### 3m CODEX C09") and "through 2026-12-17 close: current" in out[0] and "Q10" in out[1]
        out = bundle.c09_odds("/nonexistent", now + dt.timedelta(days=12))
        assert "OLDER THAN 10 DAYS" in out[0] and len(out) == 1
        bundle.get_text = lambda path, timeout=60: "no date here"
        assert "no as-of date" in bundle.c09_odds("/nonexistent", now)[0]

        def boom(path, timeout=60):
            raise OSError("down")
        bundle.get_text = boom
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "codex", "c09"))
            with open(os.path.join(root, "codex", "c09", "odds_now.md"), "w") as f:
                f.write(md)
            out = bundle.c09_odds(root, dt.datetime.now(bundle.SGT))
        assert "project-file fallback" in out[0] and "Q10" in out[1]
    finally:
        bundle.get_text = old


def test_key_facts():
    with tempfile.TemporaryDirectory() as root:
        os.makedirs(os.path.join(root, "marketpack"))
        with open(os.path.join(root, "marketpack/market_pack_latest.md"), "w") as f:
            f.write("MARKET PACK — built Sat 19 Dec 2026 06:38 SGT · A 60\n"
                    "USDJPY 162.5 exp 2026-12-22: $1,471m · spot 161.78, +0.4% away\n"
                    "EURUSD 1.074 exp 2026-12-18: $3,181m · spot 1.0671, +0.6% away\n"
                    "USDJPY 159.5 exp 2026-12-23: $1,470m · spot 161.78, -1.4% away\n"
                    "AUDUSD 0.649 exp 2026-12-30: $510m · spot 0.6462, +0.4% away\n"
                    "EURGBP 0.8365 exp 2026-12-21: $1,401m\n"
                    "CREDIT: not available (HTTPError)\n"
                    "FUNDING: SOFR n/a% (n/a) vs IORB n/a%\n"
                    "CREDIT 2: IG OAS n/a% · HY 1m +28bp\n"
                    "DUE Mon 21 Dec 08:00 SGT · South Korea · Exports 1-20 Dec\n")
        now = dt.datetime(2026, 12, 19, 6, 46, tzinfo=bundle.SGT)
        out = "\n".join(bundle.key_facts(root, now))
        assert "USDJPY 162.5 exp 2026-12-22" in out
        assert "EURUSD 1.074" not in out      # expired
        assert "159.5" not in out             # too far from spot
        assert "AUDUSD" not in out            # too small
        assert "EURGBP" not in out            # no spot distance
        assert "FUNDING: not available" in out and "CREDIT: not available" in out
        assert "HY 1m +28bp" in out           # partial line kept
        assert "Exports 1-20 Dec" in out and "STALE" not in out
        assert "gfeed_flows_current" in out
        stale = "\n".join(bundle.key_facts(root, dt.datetime(2026, 12, 21, 6, 46, tzinfo=bundle.SGT)))
        assert "STALE" in stale
