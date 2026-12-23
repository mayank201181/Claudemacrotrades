"""C17. All five readers receive the same dated, gated rate line through section 4."""
import datetime as dt
import io

from scripts.bundle import bundle
from scripts.deskpack import deskpack

NOW = dt.datetime(2026, 12, 18, 23, tzinfo=dt.timezone.utc)
TODAY = dt.date(2026, 12, 19)           # in Singapore


def snapshot():
    assets = []
    for key, weekly, monthly in (("DFII10", -4, 0), ("T10YIE", 2, 0), ("USD5YSPREAD", 0, -2)):
        tape = key == "USD5YSPREAD"
        observed = "2026-12-17" if tape else "2026-12-18"
        move = dict(as_of=observed, source="DTCC + US Treasury" if tape else "FRED",
                    base_5="2026-12-10" if tape else "2026-12-11", change_5_bp=weekly,
                    base_21="2026-11-17" if tape else "2026-11-18", change_21_bp=monthly,
                    expires_utc="2026-12-18T22:00:00Z" if tape else "2026-12-21T22:00:00Z")
        if tape:
            move.update(spread_bp=-3.75, next_tape_utc="2026-12-19T00:00:00Z")
        assets.append(dict(id=key, underlying=key, group="Rates", barType="close-only", last_bar_date=observed,
                           daily=observed, status="stale" if tape else "fresh", weeklyStatus="unavailable",
                           sessions_behind=int(tape), as_of="2026-12-18", rate_move=move))
    return dict(schema=1, build_id="a"*20, snapshot_utc="2026-12-18T22:30:00.123456+00:00",
                as_of="2026-12-18", assets=assets, confluence={"D": {a["id"]: {"available": 0} for a in assets}})


def test_standalone_technical_checks_and_bundle_use_one_dated_line(monkeypatch):
    doc = snapshot()
    def get(path, *args, **kwargs):
        if path == "technicals-data/indicators.json":
            return doc
        raise OSError
    monkeypatch.setattr(deskpack, "get", get)
    monkeypatch.setattr(deskpack, "open", lambda *args: io.StringIO(), raising=False)
    monkeypatch.setattr(bundle, "_deskpack_module", lambda: deskpack)
    line = deskpack.technical_checks(TODAY, NOW)
    assert len(line) <= 280 and "2026-12-18 FRED" in line
    assert "1w -2 (-4 real, +2 BE) vs 2026-12-11" in line and "1m +0 (+0 real, +0 BE)" in line
    assert "2026-12-17 -3.75bp, 1w +0bp" in line and "latest eligible DTCC day" in line and "STALE by 1 NY calendar day" in line
    published = bundle.deskpack(NOW)
    assert published.count("- " + line) == 1


def test_rate_line_gates_stamps_sources_and_baselines_independently():
    doc = snapshot()
    assert "older DTCC day" in deskpack.us_rate_line(doc, NOW + dt.timedelta(days=1))
    assert deskpack.us_rate_line(dict(doc, build_id=None), NOW) == "US rate split unavailable"
    assert deskpack.us_rate_line(doc, NOW - dt.timedelta(hours=2)) == "US rate split unavailable"
    doc["assets"][0]["rate_move"]["base_5"] = "2026-12-10"
    line = deskpack.us_rate_line(doc, NOW)
    assert "10Y split unavailable" in line and "-3.75bp" in line
    doc = snapshot()
    doc["assets"][0]["rate_move"]["source"] = "unknown\nBAD"
    doc["assets"][2]["rate_move"]["spread_bp"] = True
    line = deskpack.us_rate_line(doc, NOW)
    assert "BAD" not in line and line.count("unavailable") == 2
    doc = snapshot()
    doc["assets"][2]["rate_move"]["change_5_bp"] = None
    line = deskpack.us_rate_line(doc, NOW)
    assert "1m -2bp vs 2026-11-17" in line


def test_the_spread_of_a_new_york_day_waits_for_that_days_report():
    doc = snapshot()
    doc["assets"][2].update(daily="2026-12-18", last_bar_date="2026-12-18", status="fresh", sessions_behind=0)
    doc["assets"][2]["rate_move"].update(as_of="2026-12-18", base_5="2026-12-11", base_21="2026-11-18",
                                         expires_utc="2026-12-21T22:00:00Z", next_tape_utc="2026-12-22T00:00:00Z")
    for stamp, wanted in (("2026-12-18T23:59:59+00:00", "5Y swap spread unavailable"),
                          ("2026-12-19T00:30:00+00:00", "2026-12-18 -3.75bp")):
        doc.update(snapshot_utc=stamp, as_of=stamp[:10])
        for row in doc["assets"]:
            row["as_of"] = stamp[:10]
        line = deskpack.us_rate_line(doc, NOW + dt.timedelta(hours=3))
        assert wanted in line and "STALE" not in line
