"""Offline coverage and calendar checks on generated observations."""
import datetime as dt
import sys
from unittest.mock import patch

import pytest

from scripts.feeders import feeder
from scripts.marketpack import marketpack as mp


def test_participation_selects_dated_contract_before_ranking(tmp_path):
    now = dt.datetime(2027, 1, 4, 22, 38, tzinfo=dt.timezone.utc)
    with patch.object(mp, "NOW", now), patch.object(mp, "ROOTS", [mp.ROOTS[0]]), \
            patch.object(mp, "yahoo_chart", return_value=({}, [])):
        root, suffix, months, _ = mp.ROOTS[0]
        old, new, expired = mp.candidates(root, suffix, months)
        def quote(sym, days, oi):
            stamp = (now - dt.timedelta(days=days, hours=2)).timestamp()
            return dict(symbol=sym, regularMarketTime=stamp, openInterest=oi, regularMarketPrice=oi / 2)

        rows = {old: quote(old, 10, 4), new: quote(new, 0, 1),
                expired: dict(quote(expired, 0, 2), expireDate=quote(old, 5, 1)["regularMarketTime"])}
        with patch.object(mp, "FUT_Q", {"q": rows}):
            assert mp.fut_contract(root) == new
            lines, n = mp.section_b(tmp_path)
            assert n == 1 and any(new in l and "2027-01-04" in l for l in lines)
            rows[new].pop("regularMarketTime")
            lines, n = mp.section_b(tmp_path)
            assert n == 0 and any("stale by 5" in l for l in lines)  # 1 January is no session
            assert old not in (tmp_path / "oi_history.csv").read_text()


def make_pack(tmp_path, count):
    argv = ["pack", "--out", str(tmp_path), "--skip", "B,D,E,F,G,H,I,J"]
    with patch.object(sys, "argv", argv), patch.object(mp, "section_a", return_value=([], count)):
        mp.main()


def test_no_assets_exit_without_replacing_prior_pack(tmp_path):
    with pytest.raises(SystemExit) as ex:
        make_pack(tmp_path, 0)
    assert ex.value.code and not (tmp_path / "market_pack_latest.md").exists()


def test_feeder_rejects_zero_coverage_even_from_old_builder(tmp_path):
    spec = feeder.FEEDS["marketpack"]
    path = tmp_path / spec["out"]
    path.parent.mkdir()
    def build(*args):
        path.write_text("A status: 0/60 assets\n" + "." * spec["min_bytes"])
        return True, [], ""

    with patch.object(feeder, "ROOT", str(tmp_path)), patch.object(feeder, "build_plain", side_effect=build) as b, \
            patch.object(feeder.time, "sleep"):
        assert feeder.cmd_build("marketpack", str(tmp_path / "staged")) == 1
        assert b.call_count == 2 and not (tmp_path / "staged").exists()
        assert feeder.rows("marketpack")[-1]["event"] == "build_failed"


def test_unavailable_comparison_cannot_agree(tmp_path):
    with patch.object(mp, "A_CHECK", [("X", "px", "Y", "day", None, None, 0)]), \
            patch.object(mp, "yahoo_chart", side_effect=TimeoutError):
        make_pack(tmp_path, 1)
    text = (tmp_path / "market_pack_latest.md").read_text()
    assert "SELF-CHECK n/a" in text and "A self-check: 0/1" in text and "1 unavailable" in text


def test_rates_do_not_pass_if_foreign_legs_are_missing(tmp_path):
    with patch.object(mp, "_ust2y", return_value={"2026-12-10": 1}), \
            patch.object(mp, "_ecb2y", side_effect=TimeoutError), patch.object(mp, "_jgb2y", return_value={}), \
            patch.object(mp, "_bars", return_value={}), patch.object(mp, "_cftc_usd", side_effect=TimeoutError), \
            patch.object(mp, "get", side_effect=AssertionError):
        lines, _ = mp.section_i(tmp_path, [])
    summary = next(s for s in lines if s.startswith("RATES AS-OF:"))
    assert "FRESH" not in summary and all(s in summary for s in ("MISSING", "JPY", "EUR"))


def test_annual_archive_missing_at_roll():
    now = dt.datetime(2027, 1, 4, 22, 38, tzinfo=dt.timezone.utc)
    def read(url, **kwargs):
        if "2027.csv" in url:
            raise FileNotFoundError
        day = "01/04/2027" if url == mp.TREASURY_MONTH else "12/31/2026"
        return f'Date,"2 Yr"\n{day},1\n'.encode()
    with patch.object(mp, "NOW", now), patch.object(mp, "get", side_effect=read):
        assert sorted(mp._ust2y()) == ["2026-12-31", "2027-01-04"]


def test_official_rows_from_the_rbi_list_and_from_rss():
    rows = mp._rbi_rows(b'{"items": [{"title": " Made-up auction ", "slug": "press-releases/a-1", "date_iso": "2027-01-04T18:06:00"},'
                        b' {"title": "Made-up day", "slug": "press-releases/b-2", "date_iso": "2027-01-04T11:00:00"},'
                        b' {"nid": 7, "title": "no page yet", "slug": null, "date_iso": "2027-01-04T12:00:00"}, {"title": "no date", "slug": "c", "date_iso": null}]}')
    assert [(t, w.astimezone(dt.timezone.utc).strftime("%d %H:%M"), u, d) for t, w, u, d in rows] == [
        ("Made-up auction", "04 12:36", "https://www.rbi.org.in/press-releases/a-1", False),
        ("Made-up day", "04 05:30", "https://www.rbi.org.in/press-releases/b-2", True),
        ("no page yet", "04 06:30", "https://www.rbi.org.in/press-releases#7", False)]
    rss = (b"<rss><channel><item><title>Made-up JGB &amp;amp; purchase</title><link> https://x/1 </link><pubDate>Mon, 04 Jan 2027 09:00:00 +0900</pubDate></item>"
           b"<item><title>no date</title></item></channel></rss>")
    assert [(t, w.hour, u, d) for t, w, u, d in mp._rss_rows(rss)] == [("Made-up JGB & purchase", 9, "https://x/1", False)]
