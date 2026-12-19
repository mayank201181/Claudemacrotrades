"""Synthetic inputs only. Exercise direct quote review without I/O to publishers."""
import csv
from datetime import date, timedelta
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from history import accuracy_fx, extensions
from history.accuracy import Book, summary
from history.fx_review import observed_hours, offline, _sessions
from history.store import digest, pack
from scripts.freshness import is_session


def review(last=7.5, *, active=True, previous=None, alt=4, full=False, mixed=False, quarantine=False):
    prior = previous if previous is not None else [8 if i % 5 == 0 else 3 for i in range(120)]
    start = date(2000, 1, 3)
    days = [str(d) for n in range(2*len(prior)+10)
            if is_session("FX", d := start + timedelta(days=n))][:len(prior)+1]
    values = [1+g/10000 for g in [*prior, last]]
    specs, meta, data, cuts = {}, {}, {}, {}
    for k in ("EURGBP", "EURUSD", "GBPUSD"):
        f = "nyhour" if mixed and k == "GBPUSD" else "duka"
        specs[k] = dict(id=k, feed=f, second_feed="nyhour", asset_class="FX", calendar="FX", unit="price")
        meta[k] = dict(expected=days[-1], calendar="FX")
        vals = values if k == "EURGBP" else [1]*len(days)
        data[k] = dict(d=days, o=vals, c=vals)
        other = 1 + alt/10000 if k == "EURGBP" else 1
        cuts[k] = {"o":{days[-1]:other}, "c":{days[-1]:other}}
    if quarantine:
        meta["EURUSD"]["quarantine"] = [dict(date=days[-1], action="verified_yahoo")]
    if not active:
        cuts["GBPUSD"]["c"][days[-1]] = None
    b = Book(specs, meta, data, full=full, asof=days[-1])
    b.fx_cuts = cuts
    accuracy_fx.run(b)
    return b, b.fx_review[0]


def test_pre_window_calibration_separate_sides_no_lookahead_and_no_raw_prices():
    b, row = review()
    assert row["pair"] == "EURGBP" and row["basis"] == "bid"
    assert row["close"]["n"] == row["open"]["n"] == 20
    assert row["close"]["confirmed"] == 1
    assert row["close"]["flagged"] + 1 == row["close"]["before"]
    assert row["close"]["max"] == pytest.approx(8)
    assert 0 < row["close"]["extension"] <= 3
    assert row == review(full=True)[1]
    assert row["close"]["n"] == b.results()["EURGBP"]["fx_triangle_close"]["n"]
    assert "EURGBP" not in summary(b) and "1.00075" not in json.dumps(row)
    # A last date with 59 prior observations is never its own 60th prior input.
    assert review(previous=[8 if i%5==0 else 3 for i in range(59)])[1]["close"]["confirmed"] == 0


@pytest.mark.parametrize("kwargs", [
    dict(last=-7.5, alt=-4), dict(alt=40), dict(alt=7), dict(active=False), dict(mixed=True),
    dict(quarantine=True), dict(previous=[8]*120), dict(previous=[8]*3+[3]*117),
    dict(previous=[8,-3,3,-3]*30), dict(last=3000, alt=4),
])
def test_keep_dislocations_unobserved_alternates_wrong_fixings_and_replacement_dates_flagged(kwargs):
    b, row = review(**kwargs)
    assert row["close"]["confirmed"] == 0
    assert row["close"]["flagged"] == row["close"]["before"] > 0
    assert b.results()["EURGBP"]["fx_triangle_close"]["failures"] == row["close"]["flagged"]


def test_open_and_close_cap_independent_and_alternate_required():
    _, row = review(active=False)
    assert not row["close"]["confirmed"] and row["open"]["confirmed"]
    _, row = review(previous=[14, 3, 3, 3, 3]*24, last=9.75, alt=5)
    assert not row["close"]["confirmed"] and row["open"]["extension"] == 5
    _, row = review(previous=[14, 3, 3, 3, 3]*24, last=9.25, alt=5)
    assert row["close"]["extension"] == 3


def test_known_carried_input_not_treated_as_a_quote_or_a_pass():
    b, row = review(mixed=True, active=False)
    assert row["close"]["carry"] == 1 and row["close"]["n"] == 19
    assert row["open"]["n"] == 20 and not row["open"]["confirmed"]
    assert b.results()["EURGBP"]["fx_triangle_close"]["n"] == 19


def test_different_offsets_around_dst_and_no_lookahead_or_missing_hour_fill():
    t = pd.to_datetime(["2020-03-06 21:00","2020-03-08 21:00","2020-03-09 20:00",
                        "2020-03-09 20:01","2020-03-09 21:00"], utc=True)
    df = pd.DataFrame(dict(open=[2,3,4,5,6],close=[3,4,None,7,8],high=[8]*5,low=[1]*5),index=t)
    cuts = observed_hours(df,t[-1],ZoneInfo("America/New_York"))
    assert cuts == {"o":{"2020-03-09":3}, "c":{"2020-03-06":3,"2020-03-09":None}}
    assert len(_sessions("FX", "2020-01-02")) == 20
    assert "2019-12-25" not in _sessions("FX", "2020-01-02")


def test_no_overlap_when_thin_or_missing_and_private_offline_csv(tmp_path, monkeypatch, capsys):
    b, _ = review()
    entries = []
    for k, spec in b.specs.items():
        spec.update(source="Example", symbol=k)
        d = dict(b.data[k], id=k)
        d.update(h=d["o"],l=d["o"])
        body = pack(d)
        sha = digest(body)
        path = tmp_path / "series" / k / (sha+".gz")
        path.parent.mkdir(parents=True)
        path.write_bytes(body)
        entries.append(dict(spec,first=d["d"][0],last=d["d"][-1],rows=len(d["d"]),
                            sha256=sha,bytes=len(body)))
    monkeypatch.setattr(extensions,"universe",lambda:list(b.specs.values()))
    (tmp_path/"index.gz").write_bytes(pack(dict(asof=b.asof,series=entries)))
    out = tmp_path/"report.csv"
    offline(tmp_path,out)
    assert not capsys.readouterr().out and out.stat().st_mode & 0o077 == 0
    with out.open() as f:
        row, = csv.DictReader(f)
        assert row["pair"]=="EURGBP" and row["close_n"]=="20"
    assert "1.00075" not in out.read_text()
    with pytest.raises(ValueError):
        offline(tmp_path,out)
    path.write_bytes(pack({}))
    with pytest.raises(ValueError,match="integrity"):
        offline(tmp_path,tmp_path/"other.csv")
    git = tmp_path/"lab"
    git.mkdir()
    (git/".git").touch()
    with pytest.raises(ValueError,match="outside Git"):
        offline(tmp_path,git/"report.csv")
    thin = Book(b.specs,b.meta,{},asof=b.asof)
    accuracy_fx.run(thin)
    assert thin.fx_review[0]["close"]["cause"] == "no_overlap"
    assert thin.fx_review[0]["open"]["max"] is None


def test_all_live_direct_keys_included_and_missing_registry_legs_excluded():
    spots = {s["id"]: s for s in extensions.universe() if s.get("asset_class") == "FX"
             and s.get("feed") in {"duka", "nyhour"}}
    book = Book(spots, {}, {}, asof="2001-01-05")
    accuracy_fx.run(book)
    # USDTRY left the desk on 19 Dec 2026, so the TRY crosses have no USD leg to review against.
    assert {r["pair"] for r in book.fx_review} == {k for k in spots if "USD" not in k and "TRY" not in k}
    assert all(r["left"] in spots and r["right"] in spots for r in book.fx_review)
    assert all(r["close"]["n"] == 0 for r in book.fx_review)
    missing = Book({"EURGBP": spots["EURGBP"]}, {}, {}, asof=book.asof)
    accuracy_fx.run(missing)
    assert not missing.fx_review


def test_capture_precedes_hour_fill_but_does_not_change_ingestion(monkeypatch):
    from history import sources

    ctx = sources.Context([], "", "", False)
    ctx.now = pd.Timestamp("2020-03-10T01:00Z")
    t = pd.date_range("2020-03-08 21:00", periods=24, freq="h", tz="UTC")
    df = pd.DataFrame({k: [2.5]*23 + [None] for k in sources.feeds.OHLC}, index=t)
    response = json.dumps({"chart": {"result": [{"meta": {"dataGranularity": "60m"}}]}})
    monkeypatch.setattr(sources.feeds, "fetch", lambda *args: response)
    monkeypatch.setattr(sources.feeds, "yahoo_frame", lambda *args, **kwargs: (df, "UTC"))
    day = date(2020, 3, 9)
    rows = sources._ny(ctx, "EURGBP", "nyhour", day, day)
    assert ctx.fx_cuts["EURGBP"] == {"o": {str(day): 2.5}, "c": {str(day): None}}
    assert rows[0][-1] == 2.5  # existing acquisition still applies its quiet-hour rule


def test_private_report_in_full_and_append_and_no_quotes_in_summary(tmp_path, monkeypatch):
    import runpy
    from history.run import refresh
    from history.store import unpack

    summary_path = tmp_path/"counts"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary_path))
    lab = runpy.run_path(str(Path(__file__).with_name("test_history_engine.py")))
    store, provider = lab["Memory"](), lab["Lab"]()
    specs = [dict(lab["spec"](0), id=k, feed="duka", second_feed="nyhour")
             for k in ("EURGBP", "EURUSD", "GBPUSD")]
    for mode, ident in (("full", "1-1"), ("append", "2-1")):
        refresh(store, specs, provider, mode, ident, lab["NOW"])
        report = unpack(store.index)["accuracy_report"]
        pair, = report["fx_review"]
        assert pair["pair"] == "EURGBP" and pair["close"]["n"] == pair["open"]["n"] == 20
        assert pair["close"]["flagged"] == pair["close"]["before"] == 20
        assert pair == store.audit[ident]["accuracy"]["fx_review"][0]
        assert "EURGBP" not in summary_path.read_text()



def test_invalid_candle_or_partial_alternate_never_corroborates():
    ticks = pd.to_datetime(["2020-03-06 21:00", "2020-03-08 21:00", "2020-03-09 20:00"], utc=True)
    df = pd.DataFrame(dict(open=[2, 3, 4], close=[3, 4, 6], high=[None, 2, 5], low=[1]*3), index=ticks)
    cuts = observed_hours(df, ticks[-1] + timedelta(hours=1), ZoneInfo("America/New_York"))
    assert cuts == {"o": {"2020-03-09": None}, "c": {"2020-03-06": None, "2020-03-09": None}}


def test_latest_missing_cut_and_extra_holiday_never_backfill_twentieth_sample():
    lab, _ = review()
    expected = "2020-01-10"
    valid = sorted(_sessions("FX", expected))
    days = sorted([str(date.fromisoformat(valid[0]) - timedelta(days=4)), *valid[:-1], "2020-01-01"])
    meta = {key: dict(expected=expected, calendar="FX") for key in lab.specs}
    data = {key: dict(d=days, c=[2]*len(days)) for key in lab.specs}
    for full in (True, False):
        book = Book(lab.specs, meta, data, full=full, asof=expected)
        accuracy_fx.run(book)
        row, = book.fx_review
        assert row["close"]["n"] == 19
        assert row["open"]["cause"] == "no_overlap"
