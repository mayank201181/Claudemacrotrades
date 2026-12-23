"""C17 rates. Generated inputs only, including quote scales, clocks and source outages."""
from datetime import UTC, date, datetime
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import openpyxl
import pandas as pd
import pytest

from history import accuracy_rates, curves, engine, extensions, feed_tapes, sources
from history.accuracy import Book
from hybrid import us_inflation as us
from technicals import audit, chart_archive, data, feeds, publish, real_rates as rates, sdr_feed

STAMP = pd.Timestamp("2026-12-19T03:00:00.123456Z")
START, END = date(2026, 1, 1), date(2026, 12, 18)
REAL = b"Date,30 YR,5 YR,10 YR,20 YR,7 YR\n12/17/2026,,0,-0.10,1,1\n12/18/2026,0,2.2,1.10,1,0\n"
NOM = b"date,2 yr,5 yr,7 yr,10 yr,20 yr,30 yr\n12/17/2026,1,1,0,0,1,0\n12/18/2026,1,2.1,,1.10,1,1\n"
TIPS = b"observation_date,DFII10\n2026-12-16,.\n2026-12-17,-0.10\n2026-12-19,9\n"
INFLATION = b"DATE,T10YIE\n2026-12-17,0.10\n2026-12-18,0\n"


def archive(url, **kwargs):
    if url.startswith(us.FRED):
        return TIPS if url.endswith("DFII10") else INFLATION
    raw = REAL if "par-real-" in url else NOM
    if url.endswith("2026.csv"):
        return raw
    if url.endswith("2027.csv"):
        raise FileNotFoundError
    return raw.splitlines(keepends=True)[0]


@pytest.fixture(scope="module")
def registry():
    return {s["id"]: s for s in extensions.universe()}


def test_same_date_pair_whole_bp_and_fallback(monkeypatch):
    monkeypatch.setattr(rates.transport, "get_bytes", archive)
    result = rates._download(END)
    assert result["split"] == {"2026-12-17": [-10, 10, "FRED"], "2026-12-18": [110, 0, "US Treasury"]}
    assert result["par5"] == {"2026-12-17": 100, "2026-12-18": 210}
    assert us.treasury(archive, True, START, date(2027, 1, 1))[10] == {"2026-12-17": -10, "2026-12-18": 110}
    # Disagreement, holiday, missing leg, newer observation, partial feed.
    assert not us.ten_year({"a": 1}, {"a": 2}, {"a": 4}, {"a": 1})
    assert not us.ten_year({"a": 1}, {}, {"a": 4}, {"a": 2})
    assert not us.ten_year({"a": 1}, {"b": 2}, {"a": 1}, {"b": 2})
    assert us.ten_year({"a": 0}, {"a": 0}, {}, {}) == {"a": [0, 0, "FRED"]}
    with pytest.raises(ValueError):
        us.fred(TIPS, "T10YIE", END)
    with pytest.raises(ValueError):
        us.treasury(lambda url: NOM, True, START, END)
    with pytest.raises(FileNotFoundError):
        us.treasury(archive, True, START, date(2028, 1, 3))


@pytest.mark.parametrize("cell", [b"NaN", b"inf", b"1.001", b"100", b"1\n2026-12-17,2"])
def test_fred_refuses_non_bp_and_ambiguous_quotes(cell):
    with pytest.raises(ValueError):
        us.fred(b"DATE,DFII10\n2026-12-17," + cell, "DFII10", END)


def test_us_history_matched_nodes_in_percent_and_swap_spread_in_bp(registry, monkeypatch):
    monkeypatch.setattr(curves.transport, "get_bytes", archive)
    ctx = sources.Context([], str(START), str(END), True)
    def read(key):
        return {r[0]: r[-1] for r in curves.fetch(ctx, registry[key], str(START), str(END))["primary"]}
    assert read("CRV_US_REAL_10Y") == {"2026-12-17": -0.1, "2026-12-18": 1.1}
    assert read("CRV_US_BE_10Y") == {"2026-12-17": 0.1, "2026-12-18": 0}
    assert read("CRV_US_BE_5Y") == {"2026-12-17": 1, "2026-12-18": -0.1}
    assert read("CRV_US_BE_30Y") == {"2026-12-18": 1}
    assert read("CRV_US_BE_7Y") == {"2026-12-17": -1}
    ctx.tapes = {"sdr": feed_tapes._Tape({"USDSOFR": {"2026-12-16": 70, "2026-12-17": 92.25}})}
    ctx.tape_warnings = {"sdr": []}
    spread = sources.fetch(ctx, registry[rates.SPREAD], str(START), str(END))["primary"]
    assert spread == [["2026-12-17", None, None, None, -7.75]]
    ctx.tapes["sdr"].below_depth = {"USDSOFR"}
    with pytest.raises(ValueError, match="No qualifying USD SOFR spread leg"):
        sources.fetch(ctx, registry[rates.SPREAD], str(START), str(END))


def boe_book(day, x):
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        for kind, value in (("Real", x), ("Inflation", -x), ("Nominal", 9)):
            book = openpyxl.Workbook()
            book.active.title = "2. forward curve"
            book.active.append(["years:", 10])
            book.active.append([day, 99])
            sheet = book.create_sheet("4. spot curve")
            sheet.append(["years:", 10, 5.000000001, 3, 7, 15, 20, 25, 2.2])
            sheet.append([day, value, 0, None, value, value, value, value, 99])
            stream = BytesIO()
            book.save(stream)
            archive.writestr(f"folder/GLC {kind} daily data.xlsx", stream.getvalue())
    return output.getvalue()


def test_boe_rpi_linked_spot_only_latest_overlay_and_uk_pause(registry, monkeypatch):
    old = boe_book(datetime(2026, 12, 16), -0.2)
    latest = boe_book(datetime(2026, 12, 17), -0.4)
    def get(url, timeout):
        if url.endswith("latest-yield-curve-data.zip"):
            return latest
        assert url.endswith(("glcrealddata.zip", "glcinflationddata.zip"))
        return old
    monkeypatch.setattr(curves.transport, "get_bytes", get)
    ctx = sources.Context([], str(START), str(END), True)
    for family, sign in (("REAL", -1), ("BE", 1)):
        spec = registry[f"CRV_UK_{family}_10Y"]
        points = curves.fetch(ctx, spec, str(START), str(END))["primary"]
        assert [(r[0], r[-1]) for r in points] == [("2026-12-16", sign*.2), ("2026-12-17", sign*.4)]
        panel = curves.boe(ctx, family)
        assert set(panel) == {5, 7, 10, 15, 20, 25}
        assert panel[5]["2026-12-17"] == 0
        assert spec["unit"] == "%" and "RPI" in spec["convention"]
        now = datetime(2026, 12, 23, 22, tzinfo=UTC)
        item = engine.freshness(dict(engine.blank(spec), last="2026-12-17"), *engine.observation(spec, now), now=now)
        assert item["raw_lag"] > 0 and item["release"]["due"] == "2026-12-17" and item["stale"] == 0
    def latest_only(url, timeout):
        if "latest-" in url:
            return latest
        raise OSError
    monkeypatch.setattr(curves.transport, "get_bytes", latest_only)
    ctx = sources.Context([], str(START), str(END), True)
    out = curves.fetch(ctx, spec, str(START), str(END))
    assert len(out["primary"]) == 1 and out["warnings"] == ["boe_archive_unavailable"]


def test_rate_identity_checks_match_the_displayed_units(registry):
    values = {"CRV_US_GOV_5Y": 1, "CRV_US_REAL_5Y": -.25, "CRV_US_BE_5Y": 1.25,
              "USD5YSOFR": 91, rates.SPREAD: -9}
    specs = {k: registry[k] for k in values}
    days = ["2026-12-16", "2026-12-17"]
    meta = {k: dict(v, first=days[0], last=days[1], rows=2, status="ok") for k, v in specs.items()}
    bars = {k: dict(d=days, c=[v, v], rolls=[], id=k, o=[None]*2, h=[None]*2, l=[None]*2)
            for k, v in values.items()}
    bars["CRV_US_BE_5Y"]["c"][1] *= -1
    bars[rates.SPREAD]["c"][1] *= -1
    book = Book(specs, meta, bars, full=True)
    accuracy_rates.run(book)
    result = book.results()
    assert "swap_spread" not in result.get("CRV_US_REAL_5Y", {})
    for key in ("CRV_US_BE_5Y", rates.SPREAD):
        check = result[key]["rate_identity"]
        assert check["failures"] == 1 and check["date"] == days[1] and check["n"] == 2


def test_utc_tape_cutoff_depth_and_sign_no_synthetic_close(tmp_path, monkeypatch):
    receipt = dict(as_of=STAMP.isoformat(), first_report="2025-01-02", last_report="2026-12-17",
                   series={"USDSOFR": {"passes": True, "records": [
                       ["2026-12-15", None, None, None, 123, 4],
                       ["2026-12-16", None, None, None, 0, 2],
                       ["2026-12-17", None, None, None, 97.25, 3],
                       ["2026-12-18", None, None, None, 123, 5]]}})
    monkeypatch.setattr(sdr_feed, "prepare", lambda *args, **kwargs: tmp_path / "fake.json.gz")
    monkeypatch.setattr(sdr_feed, "_read_json", lambda path: receipt)
    monkeypatch.setattr(rates, "_snapshot", lambda *args: {"par5": {f"2026-12-{d}": 100 for d in (16, 17, 18)}})
    series, source = rates.get_closes(rates.SPREAD, tmp_path, STAMP, "replay")
    assert series.to_dict() == {pd.Timestamp("2026-12-17"): -2.75} and source == rates.TAPE
    receipt["last_report"] = "2026-12-18"           # It holds New York's 18th until 19:00.
    series, _ = rates.get_closes(rates.SPREAD, tmp_path, STAMP, "replay")
    assert series.to_dict() == {pd.Timestamp("2026-12-17"): -2.75, pd.Timestamp("2026-12-18"): 23}
    assert rates.clock(pd.Timestamp("2026-03-09T20:59Z")) == date(2026, 3, 6)
    assert rates.clock(pd.Timestamp("2026-03-09T21:00Z")) == date(2026, 3, 9)
    assert rates.expiry(END) == "2026-12-21T22:00:00+00:00"
    assert rates.next_tape(END) == "2026-12-22T00:00:00+00:00"
    with pytest.raises(ValueError):
        rates.get_closes(rates.SPREAD, tmp_path, STAMP - pd.Timedelta(minutes=1), "replay")
    receipt["series"]["USDSOFR"]["passes"] = False
    with pytest.raises(ValueError):
        rates.get_closes(rates.SPREAD, tmp_path, STAMP, "replay")


def test_scheduled_comparisons_zero_missing_and_strict_public_scalars():
    daily = pd.DataFrame({"close": [-1., 0., 0.]}, index=pd.to_datetime(["2026-11-18","2026-12-11","2026-12-18"]))
    move = rates.moves("T10YIE", "FRED", daily)
    meta = dict(id="T10YIE", daily=str(END), rate_move=move)
    assert move["change_5_bp"] == 0 and move["change_21_bp"] == 1
    assert rates.valid_moves(meta, STAMP)
    assert not rates.valid_moves(meta, "2026-12-18T21:59:59Z")
    for bad in ({"close": 123}, {"series": [1]}, {"base_5": "2026-12-10"}, {"source": "unknown"},
                {"change_5_bp": True}, {"change_5_bp": float("nan")}, {"expires_utc": "2027-01-01"}):
        assert not rates.valid_moves(dict(meta, rate_move=move | bad))
    daily.index = pd.to_datetime(["2026-11-17", "2026-12-10", "2026-12-18"])
    spread = rates.moves(rates.SPREAD, rates.TAPE, daily)
    assert spread["change_5_bp"] is None and spread["change_21_bp"] is None and "spread_bp" not in spread


def test_technical_replay_chart_and_release_audit(tmp_path, monkeypatch):
    root, out = tmp_path / "private", tmp_path / "public"
    days = sdr_feed.sdr_calendars.business_dates("USD", START, END)
    pairs = {str(d): [i % 51 - 25, i % 13, "FRED"] for i, d in enumerate(days)}
    calls = []
    def acquire(end):
        calls.append(end)
        return {"split": pairs, "par5": {d: 100 for d in pairs}}
    monkeypatch.setattr(rates, "_download", acquire)
    monkeypatch.setattr(rates, "_swaps", lambda *args: {str(d): i % 25 + 90 for i, d in enumerate(days[:-1])})
    monkeypatch.setattr(sdr_feed, "prepare", lambda *args, **kwargs: None)
    symbols = sorted(rates.SYMBOLS)
    with pytest.raises(ValueError):
        rates.get_closes("DFII10", root, STAMP, "replay")
    rows = data.run(root, STAMP, "refresh", symbols=symbols)
    assert data.run(root, STAMP, "replay", symbols=symbols) == rows and calls == [END]
    before = STAMP - pd.Timedelta(microseconds=1)
    with pytest.raises(ValueError):
        rates.get_closes("DFII10", root, before, "replay")
    data.atomic_csv(pd.DataFrame(rows), root / "coverage.csv")
    publish.publish(root, out, Path(publish.__file__).with_name("base_rates.csv"), str(STAMP.date()),
                    STAMP.isoformat(), expected_assets=symbols)
    public = out / "indicators.json"
    doc = json.loads(public.read_bytes())
    for row, asset in zip(rows, doc["assets"], strict=True):
        assert feeds.assets()[row["asset"]][0] == asset["group"] == "Rates"
        assert row["unit"] == "bp" and asset["barType"] == "close-only"
        assert asset["sessions_behind"] == int(asset["id"] == rates.SPREAD)
        assert rates.valid_moves(asset, STAMP)
        private = chart_archive.make_shard(root, out, row, asset)
        assert len(private["bars"]["D"]) == row["rows"]
        for frame in private["bars"].values():
            assert all(r[1:4] == [None]*3 for r in frame)
    doc["assets"][0]["rate_move"]["extra_scalar"] = 123
    public.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="invalid rate comparison"):
        audit.audit_output(out)


@pytest.mark.parametrize("warm", [False, True])
def test_trend_refresh_and_retry_preserve_its_previous_universe(tmp_path, monkeypatch, warm):
    from scripts.trendlabels import ta_sources as src

    if warm:
        (tmp_path / "raw" / "sdr-prints" / f"v{sdr_feed.sdr_prints.VERSION}").mkdir(parents=True)
    calls = []

    def empty(*args, symbols, **kwargs):
        calls.append(set(symbols))
        return []

    # All-dark first pass forces the missing-classes retry. Neither pass
    # may initiate a second year's worth of DTCC reports on a cold cache.
    monkeypatch.setattr(src.data, "run", empty)
    monkeypatch.setattr(src.time, "sleep", lambda _: None)
    monkeypatch.setattr(src.fx_tail, "complete", lambda *args: None)
    monkeypatch.setattr(src.sovereign_tail, "complete", lambda *args: None)
    assert src.histories(tmp_path, STAMP, set()) == {}
    assert len(calls) == 2
    for keys in calls:
        assert "US10Y" in keys and keys.isdisjoint(rates.SYMBOLS)
        assert bool(set(sdr_feed.ASSETS) & keys) is warm
    # Even a shared cache carrying all three rows must not change Trend.
    cache = {key: object() for key in (*rates.SYMBOLS, "US10Y")}
    frames, classes, origins = src.canonical(cache, {}, {"rows": []})
    assert frames == {"UST10Y": cache["US10Y"]}
    assert origins == {"UST10Y": "technicals"}
    assert set(classes).isdisjoint(rates.SYMBOLS)
